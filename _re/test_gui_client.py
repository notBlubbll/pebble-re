"""Offline and loopback tests for the minimal GUI client protocol/network."""
import base64
import gzip
import json
import math
import os
import queue
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from client.protocol import (
    BUILD, CellsError, Cell, PacketDecoder, ProtocolError, RealmBounds,
    decode_cells_base64, decode_cells_bytes, decode_progress_pages,
    encode_cells, encode_frame, encode_progress_pages, pack_look, pack_motion,
    pack_cells_base64, parse_address, realm_dimension, realm_hall, realm_home,
    unpack_look, unpack_motion,
)
from client.terrain import (
    AIR, DIRT, GRASS, HALL_BASE_Y, HALL_SPAWN, HOTBAR, SEA_LEVEL, STONE,
    Terrain, WATER, block_name, fold_seed, from_pebble_state, hall_column,
    is_solid,
)
from client.net import (
    ConnectionConfig, NetClient, looks_like_reconnect_token,
    parse_name_credentials, resolve_hello_credentials, website_login,
)

ROOT = Path(__file__).resolve().parent.parent


class ProtocolTests(unittest.TestCase):
    def test_packet_decoder_handles_partial_and_multiple_frames(self):
        a = encode_frame({"type": "ping", "nonce": 1})
        b = encode_frame({"type": "pong", "nonce": 2})
        decoder = PacketDecoder()
        decoder.feed(a[:2])
        self.assertIsNone(decoder.next_packet())
        decoder.feed(a[2:] + b)
        self.assertEqual(decoder.next_packet(), {"type": "ping", "nonce": 1})
        self.assertEqual(decoder.next_packet(), {"type": "pong", "nonce": 2})
        self.assertIsNone(decoder.next_packet())

    def test_packet_decoder_rejects_oversized_and_malformed(self):
        decoder = PacketDecoder()
        decoder.feed(struct.pack(">I", 0x4001))
        with self.assertRaisesRegex(ProtocolError, "too large"):
            decoder.next_packet()
        decoder = PacketDecoder()
        payload = b"not json"
        decoder.feed(struct.pack(">I", len(payload)) + payload)
        with self.assertRaisesRegex(ProtocolError, "invalid protocol message"):
            decoder.next_packet()
        with self.assertRaises(ProtocolError):
            encode_frame({"type": "chat", "text": "x" * 17000})

    def test_parse_address_schemes_and_defaults(self):
        self.assertEqual(parse_address("tls://pebbleworlds.com:28443"),
                         (True, "pebbleworlds.com", 28443))
        self.assertEqual(parse_address("127.0.0.1:28443"), (False, "127.0.0.1", 28443))
        self.assertEqual(parse_address("pebbleworlds.com"), (False, "pebbleworlds.com", 28443))
        self.assertEqual(parse_address("tcp://[::1]:1234"), (False, "::1", 1234))
        with self.assertRaises(ValueError):
            parse_address("ftp://example.com:1")

    def test_realm_bounds_wrap_and_unwrap(self):
        bounds = RealmBounds.square(384)
        self.assertEqual(bounds.to_wire([-1, 65, 384]), [383, 65, 0])
        self.assertEqual(bounds.to_wire([0, 129, 0]), None)
        self.assertEqual(bounds.from_wire([383, 65, 0]), [-1, 65, 0])
        self.assertEqual(bounds.pose_to_wire([-0.5, 140.0, 383.5]), [383.5, 128.0, 383.5])
        self.assertEqual(bounds.pose_to_wire([62.25, 67.0, 158.5]), [62.25, 67.0, 158.5])

    def test_cells_record_layout_and_base64(self):
        cells = [Cell(1, 2, 3, 4), Cell(62, 158, 67, 3206)]
        payload = pack_cells_base64(cells)
        self.assertEqual(decode_cells_base64(payload), cells)
        # Known seven-byte layout: x u16, z u16, y u8, state u16, all LE.
        raw = encode_cells([Cell(0x0102, 0x0304, 0x05, 0x0607)])
        self.assertEqual(raw, struct.pack("<HHBH", 0x0102, 0x0304, 0x05, 0x0607))
        with self.assertRaises(CellsError):
            decode_cells_bytes(b"\x00" * 6)
        with self.assertRaises(CellsError):
            decode_cells_base64("!!!")

    def test_extended_hall_cells_use_y_high_bit_and_two_byte_extension(self):
        # Official Hall extended record: x=86, z=63, y=64|0x80, state=6144,
        # extension=0xffdf (bytes 56 00 3f 00 c0 00 18 df ff).
        raw = bytes.fromhex("56003f00c00018dfff")
        self.assertEqual(decode_cells_bytes(raw),
                         [Cell(86, 63, 64, 6144, 0xFFDF)])
        self.assertEqual(encode_cells([Cell(86, 63, 64, 6144, 0xFFDF)]), raw)
        # Mixed ordinary + extended stream (5389 bytes modulo 7 != 0).
        mixed = (struct.pack("<HHBH", 16, 55, 64, 6720) + raw
                 + struct.pack("<HHBH", 16, 56, 64, 15760))
        cells = decode_cells_bytes(mixed)
        self.assertEqual([(c.x, c.y, c.z, c.state, c.extra) for c in cells], [
            (16, 64, 55, 6720, None),
            (86, 64, 63, 6144, 0xFFDF),
            (16, 64, 56, 15760, None),
        ])
        self.assertEqual(encode_cells(cells), mixed)
        # Truncated extended extension is rejected cleanly.
        with self.assertRaises(CellsError):
            decode_cells_bytes(bytes.fromhex("56003f00c00018df"))

    def test_progress_gzip_pages_roundtrip(self):
        profile = {"health": 20, "mana": 7,
                   "inventory": {"main": [{"id": 1, "n": 5}, {}], "sel": 0}}
        pages = encode_progress_pages(profile, "save_progress", chunk_bytes=100)
        for page in pages:
            self.assertEqual(page["type"], "save_progress")
            self.assertIn("index", page)
            self.assertEqual(page["total"], len(pages))
        decoded = decode_progress_pages(
            {page["index"]: page["data"] for page in pages}, pages[0]["total"])
        self.assertEqual(decoded, profile)
        self.assertIsNone(decode_progress_pages({}, 0))
        with self.assertRaises(ValueError):
            decode_progress_pages({0: "AA=="}, 1)

    def test_look_pack_matches_documented_character(self):
        char = {"eye_shape": 2, "ear_size": 2, "nose_size": 2, "eye_color": 3,
                "hair_color": 4, "skin_color": 3, "hair_type": 4, "shirt_color": 2,
                "boot_color": 4, "brows": 0, "mouth": 4, "beard": 0}
        self.assertEqual(pack_look(char), 277493994)
        self.assertEqual(unpack_look(277493994), char)
        self.assertEqual(pack_look({"eye_shape": 1, **{k: v for k, v in char.items()
                                                      if k != "eye_shape"}}), 277493993)

    def test_motion_pack_roundtrip_matches_1207_layout(self):
        from client.protocol import motion_time_code
        self.assertEqual(motion_time_code(0), 1)
        self.assertEqual(motion_time_code(65534), 65535)
        self.assertEqual(motion_time_code(65535), 1)
        self.assertEqual(motion_time_code(123456), (123456 % 65535) + 1)
        state = {
            "on_ground": False, "sneak": True, "sprint": False, "moving": True,
            "block": True, "use": True, "swinging": True, "fly": True,
            "swim": True, "dead": False, "held_item": 298,
            "swing_counter": 0xAB, "hurt_counter": 0x5, "pose_stage": 2,
        }
        value = pack_motion(state, 0x12345, -0.5)
        self.assertTrue(0 <= value < 2 ** 64)
        # Field offsets verified against encoder 0x1402f33f0 and serializer
        # 0x141124500.
        self.assertEqual((value >> 48) & 0xFFFF, motion_time_code(0x12345))
        self.assertEqual(value & 0xFF, 0xAB)
        self.assertEqual((value >> 8) & 0xFF,
                         1 | 4 | 8 | 16 | 32 | 64 | 128)
        self.assertEqual((value >> 16) & 0xFF, (-29) & 0xFF)
        self.assertEqual((value >> 36) & 0xF, 5)
        self.assertEqual((value >> 40) & 1, 0)
        self.assertEqual((value >> 41) & 1, 0)
        flags2 = (value >> 42) & 0x3F
        self.assertEqual(flags2, 1 | 2 | 4 | (2 << 3))
        info = unpack_motion(value)
        self.assertEqual(info["time_code"], motion_time_code(0x12345))
        self.assertEqual(info["counter"], 0xAB)
        self.assertTrue(info["sneak"] and info["moving"] and info["block"])
        self.assertTrue(info["use"] and info["swinging"])
        self.assertTrue(info["holding_item_right"] and info["holding_item_left"])
        self.assertEqual(info["head_pitch"], -29)
        self.assertAlmostEqual(info["pitch"], math.radians(-29))
        self.assertEqual(info["hurt_counter"], 5)
        self.assertFalse(info["on_ground"])
        self.assertTrue(info["fly"] and info["swim"])
        self.assertEqual(info["pose_stage"], 2)
        # Pitch clamps to [-90, 90] as an int8.
        self.assertEqual(unpack_motion(pack_motion({"head_pitch": 300}))["head_pitch"], 90)
        self.assertEqual(unpack_motion(pack_motion({"head_pitch": -300}))["head_pitch"], -90)

    def test_motion_decodes_real_1207_capture_values(self):
        # Minecart-riding capture motion 0xa77e000000e6001f (session-
        # 20261215-121058.log): ordinary idle flags, no invented ride bit.
        riding = unpack_motion(0xA77E000000E6001F)
        self.assertEqual(riding["time_code"], 0xA77E)
        self.assertEqual(riding["counter"], 0x1F)
        self.assertEqual(riding["flags"], 0)
        self.assertEqual(riding["head_pitch"], -26)
        self.assertEqual(riding["held"], (0, 0, 0))
        self.assertEqual(riding["flags2"], 0)
        self.assertTrue(riding["on_ground"])
        self.assertFalse(riding["dead"])
        # Dead/void capture motion 0x5ecb053000fa0000: dead bit 40 set,
        # hurt counter 3, airborne bit in flags2.
        dead = unpack_motion(0x5ECB053000FA0000)
        self.assertEqual(dead["time_code"], 0x5ECB)
        self.assertEqual(dead["head_pitch"], -6)
        self.assertEqual(dead["hurt_counter"], 3)
        self.assertTrue(dead["dead"])
        self.assertFalse(dead["active"])
        self.assertEqual(dead["flags2"], 1)
        self.assertFalse(dead["on_ground"])
        # Riding state has no dedicated motion bit; pack must match idle.
        base = {"on_ground": True, "held_item": 0}
        self.assertEqual(pack_motion({**base, "ride": True}, 1000, 0.0),
                         pack_motion(base, 1000, 0.0))
        self.assertEqual(pack_motion({"held_item": 298}, 1000, 0.0) & (1 << 15), 1 << 15)
        self.assertEqual(pack_motion({"held_item": 310,
                                      "held": {"id": 310, "data": 2743}}, 1000, 0.0)
                         >> 24 & 0xFFF, 0xCAA)

    def test_realm_helpers(self):
        self.assertEqual(realm_home("abc"), {"kind": "home", "owner": "abc"})
        self.assertEqual(realm_hall(), {"kind": "hall"})
        self.assertEqual(realm_dimension("book-1"),
                         {"kind": "dimension", "key": "book-1"})

    def test_server_mode_preset_labels(self):
        from client.app import CUSTOM_PRESET_LABEL, SERVER_PRESETS
        presets = dict(SERVER_PRESETS)
        self.assertEqual(presets["Pebble Official Profile"],
                         "tls://pebbleworlds.com:28443")
        self.assertEqual(presets["Pebble Proxy"], "127.0.0.1:28443")
        self.assertEqual(presets["Pebble Custom"], "127.0.0.1:28444")
        self.assertIsNone(presets[CUSTOM_PRESET_LABEL])

    def test_join_leave_color_matches_official_speed_notice(self):
        from client.app import JOIN_LEAVE_COLOR, JOIN_LEAVE_SHADOW
        self.assertEqual(JOIN_LEAVE_COLOR, "#96dc78")  # rgb(150,220,120)
        self.assertEqual(JOIN_LEAVE_SHADOW, "#25371e")  # rgb(37,55,30)


class CredentialsTests(unittest.TestCase):
    def test_name_colon_credentials_and_reconnect_shape(self):
        self.assertEqual(parse_name_credentials("femboi:*test-password*"),
                         ("femboi", "*test-password*"))
        self.assertEqual(parse_name_credentials("femboi", "*test-password*"),
                         ("femboi", "*test-password*"))
        self.assertEqual(parse_name_credentials("femboi:ignored", "explicit"),
                         ("femboi", "explicit"))
        self.assertTrue(looks_like_reconnect_token("a" * 64))
        self.assertFalse(looks_like_reconnect_token("*test-password*"))

    def test_resolve_hello_credentials_clears_stale_reconnect(self):
        token = "a" * 64
        invite = "pb_" + "b" * 64
        self.assertEqual(resolve_hello_credentials("femboi", token=token,
                                                   invite=invite),
                         (invite, None))
        seen = []
        def fake_login(name, password, web_url):
            seen.append((name, password, web_url))
            return "pb_" + "c" * 64
        self.assertEqual(
            resolve_hello_credentials("femboi", token=token,
                                      password="*test-password*",
                                      web_url="http://login.test",
                                      login_func=fake_login),
            ("pb_" + "c" * 64, None))
        self.assertEqual(seen, [("femboi", "*test-password*", "http://login.test")])
        self.assertEqual(resolve_hello_credentials("femboi", token=token),
                         (None, token))

    def test_website_login_posts_credentials_and_reads_ticket(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading
        received = {}
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                received["path"] = self.path
                received["body"] = json.loads(self.rfile.read(length))
                body = json.dumps({"username": "femboi",
                                   "ticket": "pb_" + "d" * 64}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            ticket = website_login(
                "femboi", "*test-password*",
                f"http://127.0.0.1:{server.server_port}", install="0" * 32)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(ticket, "pb_" + "d" * 64)
        self.assertEqual(received["path"], "/api/game-login")
        self.assertEqual(received["body"]["username"], "femboi")
        self.assertEqual(received["body"]["password"], "*test-password*")
        self.assertEqual(received["body"]["install"], "0" * 32)


class AppStateTests(unittest.TestCase):
    def _stub(self):
        from client.app import PebbleGuiApp
        app = PebbleGuiApp.__new__(PebbleGuiApp)
        app.players = {}
        app.vehicles = {}
        app.riding_vehicle = None
        app.roster = []
        app.friends = []
        app.realm = {"kind": "hall"}
        app.session = None
        app.joined = False
        app.last_packets = []
        app.packet_trace = False
        app.viewport_chat = []
        app.view_dirty = False
        app.logs = []
        app._log = lambda text, tag="info": app.logs.append((tag, text))
        app._add_viewport_chat = lambda *args, **kwargs: None
        app._mark_dirty = lambda: setattr(app, "view_dirty", True)
        return app

    def test_roster_prunes_absent_players_and_other_realm_positions(self):
        app = self._stub()
        app.players = {
            "alice": {"name": "Alice", "position": [1, 2, 3],
                      "realm": {"kind": "hall"}},
            "bob": {"name": "Bob", "position": [4, 5, 6],
                    "realm": {"kind": "home", "owner": "bob"}},
            "ghost": {"name": "Ghost", "position": [7, 8, 9]},
        }
        app._on_social("roster", {"type": "roster", "players": [
            {"id": "alice", "name": "Alice", "realm": {"kind": "hall"}},
            {"id": "bob", "name": "Bob",
             "realm": {"kind": "home", "owner": "bob"}},
        ]})
        self.assertNotIn("ghost", app.players)
        self.assertIn("position", app.players["alice"])
        self.assertNotIn("position", app.players["bob"])
        self.assertEqual({p["id"] for p in app.roster}, {"alice", "bob"})

    def test_join_leave_leave_removes_stale_player(self):
        app = self._stub()
        app.players = {"alice": {"name": "Alice", "position": [1, 2, 3]},
                       "bob": {"name": "Bob", "position": [4, 5, 6]}}
        app.roster = [{"id": "alice", "name": "Alice"},
                      {"id": "bob", "name": "Bob"}]
        app._handle_packet({"type": "join_leave", "name": "Alice",
                            "joined": False})
        self.assertNotIn("alice", app.players)
        self.assertEqual([p["id"] for p in app.roster], ["bob"])

    def test_on_pose_decodes_real_motion_and_marks_realm(self):
        app = self._stub()
        app._on_pose({"id": "p1", "position": [1.0, 2.0, 3.0], "yaw": 0.5},
                     0xA77E000000E6001F)
        entry = app.players["p1"]
        self.assertEqual(entry["realm"], {"kind": "hall"})
        self.assertEqual(entry["motion"], 0xA77E000000E6001F)
        self.assertEqual(entry["motion_info"]["head_pitch"], -26)
        self.assertEqual(entry["motion_info"]["counter"], 0x1F)
        self.assertTrue(entry["motion_info"]["on_ground"])
        # A legacy pose clears stale decoded motion so animations don't stick.
        app._on_pose({"id": "p1", "position": [2.0, 2.0, 3.0],
                      "yaw": 0.25}, None)
        self.assertIsNone(entry["motion_info"])

    def test_on_joined_clears_remote_positions_and_sends_pose_immediately(self):
        from client.app import PebbleGuiApp
        app = self._stub()
        app.players = {"old": {"name": "Old", "position": [9, 9, 9]}}
        app.vehicles = {"1": {"id": 1}}
        app.spawn = [0.0, 0.0, 0.0]
        app.pos = [0.0, 0.0, 0.0]
        app.vel = [0.0, 0.0, 0.0]
        app.on_ground = False
        app.hall_mode = False
        app._col_cache = {}
        app._clear_world = lambda: None
        app._set_terrain = lambda *args, **kwargs: None
        app._set_terrain_label = lambda: None
        app.last_pose = 99.0
        sent = []
        app._send_pose = lambda: sent.append(True)
        app._on_joined({"realm": {"kind": "hall"}, "seed": None,
                        "revision": 7, "editable": False})
        self.assertEqual(app.players, {})
        self.assertEqual(app.vehicles, {})
        self.assertTrue(app.joined)
        self.assertEqual(sent, [True])
        self.assertNotEqual(app.last_pose, 99.0)


class TerrainTests(unittest.TestCase):
    def test_deterministic_height_and_spawn(self):
        a = Terrain(42)
        b = Terrain(42)
        for x in range(-8, 9):
            for z in range(-8, 9):
                self.assertEqual(a.height(x, z), b.height(x, z))
        spawn = a.spawn_position()
        self.assertGreater(spawn[1], SEA_LEVEL)
        self.assertGreater(a.height(int(spawn[0]), int(spawn[2])), SEA_LEVEL + 1)

    def test_wire_state_bridge_and_column_edit_overlay(self):
        self.assertEqual(from_pebble_state(0), AIR)
        self.assertEqual(from_pebble_state(64), STONE)
        self.assertEqual(from_pebble_state(256), GRASS)
        self.assertEqual(from_pebble_state(9999), STONE)  # unknown stays visible
        self.assertEqual(from_pebble_state(13604), 23)  # Flower
        terrain = Terrain(42)
        x, z = 6, -6
        base_top, _block, _water = terrain.column_info(x, z)
        edits = {(x, z): {base_top + 2: 64}}
        top, block, water = terrain.column_info(x, z, edits)
        self.assertEqual((top, block, water), (base_top + 2, STONE, False))
        edits[(x, z)][base_top + 2] = 0
        top2, _block2, _water2 = terrain.column_info(x, z, edits)
        self.assertLessEqual(top2, base_top)

    def test_hall_flat_base_and_extended_overlay_column(self):
        # Official Hall players stand at y=65.0: the fallback floor is y=64.
        top, block, water = hall_column(50, 64)
        self.assertEqual((top, block, water), (HALL_BASE_Y, STONE, False))
        self.assertEqual(HALL_SPAWN[1], float(HALL_BASE_Y + 1))
        # Solid overlay cell above the floor raises the column.
        top2, block2, water2 = hall_column(29, 73, {67: 6720, 68: 0})
        self.assertEqual((top2, block2, water2), (67, 18, False))
        # Air edit removes the floor slab; no solid cell leaves the column air.
        top3, block3, water3 = hall_column(50, 64, {HALL_BASE_Y: 0})
        self.assertEqual((top3, block3, water3), (0, AIR, False))
        # Outside the hall region is void.
        self.assertEqual(hall_column(500, 500), (0, AIR, False))

    def test_water_columns_use_sea_level(self):
        terrain = Terrain(42)
        # Find a water column near the origin if one exists; otherwise use sea
        # level assumptions directly through the public column API.
        found = None
        for x in range(-40, 41):
            for z in range(-40, 41):
                if terrain.height(x, z) < SEA_LEVEL:
                    found = (x, z)
                    break
            if found:
                break
        if found is not None:
            top, block, water = terrain.column_info(*found)
            self.assertEqual(top, SEA_LEVEL)
            self.assertEqual(block, WATER)
            self.assertTrue(water)


class _LocalServer:
    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "legacy.json").write_text(json.dumps(
            {"player_id": "00000000000000000000000000000002", "home_seed": 42}),
            encoding="utf-8")
        raw = struct.pack("<HHBH", 1, 2, 3, 4)
        (root / "home-cells.txt").write_text(base64.b64encode(raw).decode(), encoding="utf-8")
        # Hall snapshot carries an extended cell (y flag 0x80 + 2-byte extra).
        hall_raw = encode_cells([Cell(16, 55, 64, 6720),
                                 Cell(86, 63, 64, 6144, 0xFFDF)])
        (root / "hall-cells.txt").write_text(base64.b64encode(hall_raw).decode(), encoding="utf-8")
        (root / "reference.jsonl").write_text("", encoding="utf-8")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ)
        env.update({
            "PEBBLE_PORT": str(self.port), "PEBBLE_STATE_DIR": self.tmp.name,
            "PEBBLE_CAPTURE_DIR": self.tmp.name,
            "PEBBLE_REFERENCE_CAPTURE": str(root / "reference.jsonl"),
            "PEBBLE_LEGACY_CONFIG": str(root / "legacy.json"),
            "PEBBLE_HOME_CELLS": str(root / "home-cells.txt"),
            "PEBBLE_HALL_CELLS": str(root / "hall-cells.txt"),
            "PEBBLE_GUEST_MIRROR": "0", "PEBBLE_SERVER_MIRROR": "1",
            "PEBBLE_ACCOUNT_DB": "", "PEBBLE_ADMIN_USERS": "OfflineTest,Test",
            "PEBBLE_UNTAGGED_CHAT": "", "PEBBLE_PEBBLE_STYLE_USERS": "",
            "PEBBLE_ADMIN_API_PORT": "", "PEBBLE_ADMIN_API_TOKEN_FILE": "",
            "PEBBLE_SYNC_SIM": "0", "PEBBLE_NOTICE_GRACE_SECONDS": "0.1",
            "PEBBLE_JOIN_NOTICE_DELAY": "0", "PEBBLE_LEGACY_PLAYER": "OfflineTest",
        })
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "_re.server"], cwd=str(ROOT), env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(120):
            if self.proc.poll() is not None:
                raise RuntimeError(self.proc.stderr.read().decode(errors="replace"))
            try:
                probe = socket.create_connection(("127.0.0.1", self.port), timeout=0.2)
                probe.close()
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("local server did not start")

    def close(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc.stderr.close()
        self.tmp.cleanup()


def _wait_packet(client, predicate, timeout=8.0, seen=None):
    """Wait for a packet; unmatched packets go into `seen` when supplied."""
    deadline = time.monotonic() + timeout
    seen = [] if seen is None else seen
    while time.monotonic() < deadline:
        try:
            kind, *payload = client.events.get(timeout=0.1)
        except queue.Empty:
            continue
        if kind == "packet":
            packet = payload[0]
            if predicate(packet):
                return packet
            seen.append(packet)
        elif kind == "error":
            seen.append({"type": "client_error", "message": payload[0]})
    raise AssertionError(f"timed out; saw {[p.get('type') for p in seen][:60]}")


class NetClientIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = _LocalServer()

    @classmethod
    def tearDownClass(cls):
        cls.server.close()

    def make_client(self, name="OfflineTest"):
        events = queue.Queue()
        cfg = ConnectionConfig(address=f"127.0.0.1:{self.server.port}", name=name,
                               token="0" * 64, world_size=384, auto_join=True)
        client = NetClient.open(cfg, events)
        self.addCleanup(client.close)
        return client, events

    def test_connect_join_snapshot_progress_and_chat_pose_edit(self):
        client, events = self.make_client("OfflineTest")
        self.assertEqual(client.info.player_id, "00000000000000000000000000000002")
        self.assertEqual(client.info.home_seed, 42)
        # `events` already holds the connected event queued by open().
        kind, actual, info = events.get(timeout=2)
        self.assertEqual(kind, "connected")
        self.assertIs(actual, client)
        seen = []
        joined = _wait_packet(client, lambda p: p.get("type") == "joined", seen=seen)
        self.assertEqual(joined["realm"], {"kind": "home", "owner": client.info.player_id})
        snapshot = _wait_packet(client, lambda p: p.get("type") == "block_snapshot_cells",
                                seen=seen)
        self.assertTrue(snapshot["complete"])
        self.assertEqual(len(decode_cells_base64(snapshot["cells"])), 1)
        # Progress sentinel for a fresh local guest (may arrive before or after
        # the snapshot, so check the retained packet list too).
        progress = next((p for p in seen if p.get("type") == "progress"
                         and p.get("total") == 0), None)
        if progress is None:
            progress = _wait_packet(client, lambda p: p.get("type") == "progress"
                                    and p.get("total") == 0, seen=seen)
        self.assertEqual(progress["data"], "")

        self.assertTrue(client.chat("gui integration hello", global_chat=False,
                                    look=277493994))
        chat = _wait_packet(client, lambda p: p.get("type") == "styled_chat"
                            and p.get("text") == "gui integration hello")
        self.assertEqual(chat["from"]["id"], client.info.player_id)
        self.assertEqual(chat["global"], False)
        self.assertEqual(chat["look"], 277493994)

        self.assertTrue(client.edit([(7, 53, 378, 64)]))
        changed = _wait_packet(client, lambda p: p.get("type") == "blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [7, 53, 378], "state": 64}])
        self.assertEqual(changed["by"], client.info.player_id)

        motion = pack_motion({"sneak": True, "on_ground": True, "held_item": 1},
                             3000, -0.25)
        self.assertTrue(client.pose([6.5, 51.0, 377.5], 0.25, motion))
        pose = _wait_packet(client, lambda p: p.get("type") == "poses_moving"
                            and any(pl.get("id") == client.info.player_id
                                    for pl in p.get("players", [])))
        ids = [pl["id"] for pl in pose["players"]]
        index = ids.index(client.info.player_id)
        self.assertEqual(pose["players"][index]["position"], [6.5, 51.0, 377.5])
        self.assertEqual(pose["motions"][index], motion)
        decoded = unpack_motion(motion)
        self.assertTrue(decoded["sneak"])
        self.assertEqual(decoded["head_pitch"], -14)
        self.assertTrue(decoded["holding_item_right"])

    def test_join_hall_and_second_client_chat_and_roster(self):
        a, _ = self.make_client("OfflineTest")
        _wait_packet(a, lambda p: p.get("type") == "joined")
        _wait_packet(a, lambda p: p.get("type") == "block_snapshot_cells")
        self.assertTrue(a.join(realm_hall()))
        _wait_packet(a, lambda p: p.get("type") == "joined"
                     and p.get("realm") == {"kind": "hall"})
        hall_snap_a = _wait_packet(
            a, lambda p: p.get("type") == "block_snapshot_cells"
            and p.get("realm") == {"kind": "hall"})
        cells_h = decode_cells_base64(hall_snap_a["cells"])
        self.assertEqual(len(cells_h), 2)
        self.assertIsNone(cells_h[0].extra)
        self.assertEqual((cells_h[1].x, cells_h[1].y, cells_h[1].z,
                          cells_h[1].state, cells_h[1].extra),
                         (86, 64, 63, 6144, 0xFFDF))
        b, _ = self.make_client("SecondGuest")
        _wait_packet(b, lambda p: p.get("type") == "joined")
        _wait_packet(b, lambda p: p.get("type") == "block_snapshot_cells")
        self.assertTrue(b.join(realm_hall()))
        joined_b = _wait_packet(b, lambda p: p.get("type") == "joined"
                                and p.get("realm") == {"kind": "hall"})
        self.assertEqual(joined_b["realm"], {"kind": "hall"})
        _wait_packet(b, lambda p: p.get("type") == "block_snapshot_cells"
                     and p.get("realm") == {"kind": "hall"})
        # a should receive b's world chat once both are in the Hall.
        self.assertTrue(b.chat("hello from the second client", global_chat=False))
        chat_a = _wait_packet(a, lambda p: p.get("type") == "styled_chat"
                              and p.get("text") == "hello from the second client")
        self.assertEqual(chat_a["from"]["name"], "SecondGuest")
        # Global chat also reaches both.
        self.assertTrue(a.chat("global ping", global_chat=True, look=277493994))
        chat_b = _wait_packet(b, lambda p: p.get("type") == "styled_chat"
                              and p.get("text") == "global ping")
        self.assertEqual(chat_b["from"]["id"], a.info.player_id)
        self.assertTrue(chat_b.get("global"))
        # Same-realm pose_motion is relayed with the real motion value.
        motion = pack_motion({"sneak": True, "on_ground": True,
                              "held_item": 1}, 5000, -0.2)
        self.assertTrue(a.pose([12.5, 65.0, 34.5], 1.25, motion))
        relayed = _wait_packet(
            b, lambda p: p.get("type") == "poses_moving"
            and any(pl.get("id") == a.info.player_id
                    for pl in p.get("players", [])))
        ids = [pl["id"] for pl in relayed["players"]]
        index = ids.index(a.info.player_id)
        self.assertEqual(relayed["players"][index]["position"],
                         [12.5, 65.0, 34.5])
        self.assertEqual(relayed["motions"][index], motion)
        # A leaving connection disappears from the roster (no ghost entry).
        a.close(graceful=False)
        roster = _wait_packet(
            b, lambda p: p.get("type") == "roster"
            and all(pl.get("id") != a.info.player_id
                    for pl in p.get("players", [])))
        self.assertNotIn(a.info.player_id,
                         {pl.get("id") for pl in roster["players"]})


if __name__ == "__main__":
    unittest.main()

