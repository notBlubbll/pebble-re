"""Wire-level tests for `/hall`: read-only peek at the real Hall.

`/hub` keeps joining OUR customized Hall; `/hall` joins a Hall-shaped realm
backed by the captured official overlay under a separate storage key, and its
Hub portal resolves back into OUR Hub.
"""
import base64
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parent
PLAYER = "00000000000000000000000000000002"
HALL = {"kind": "hall"}
HUB_DIM = {"kind": "dimension", "key": "zhub"}


def cell(x, y, z, state):
    return struct.pack("<HHBH", x, z, y, state)


HUB_RAW = cell(1, 64, 1, 64) + cell(2, 64, 1, 128)
REAL_RAW = cell(5, 64, 5, 192) + cell(6, 64, 5, 256)


def decode_cells(raw):
    cells, offset = {}, 0
    while offset < len(raw):
        x, z, y, state = struct.unpack_from("<HHBH", raw, offset)
        offset += 7
        if y & 0x80:
            y &= 0x7F
            offset += 2
        cells[(x, y, z)] = state
    return cells


class Wire:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.sock.settimeout(3)
        self.pending = []

    def send(self, obj):
        data = json.dumps(obj, separators=(",", ":")).encode()
        self.sock.sendall(struct.pack(">I", len(data)) + data)

    def exact(self, n):
        data = b""
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise EOFError("server disconnected")
            data += chunk
        return data

    def recv(self):
        n = struct.unpack(">I", self.exact(4))[0]
        return json.loads(self.exact(n))

    def until(self, name):
        for index, msg in enumerate(self.pending):
            if msg["type"] == name:
                del self.pending[:index]
                return self.pending.pop(0)
        self.pending.clear()
        while True:
            msg = self.recv()
            if msg["type"] == name:
                return msg

    def wait_pong(self, nonce):
        while True:
            msg = self.recv()
            if msg["type"] == "pong" and msg.get("nonce") == nonce:
                return
            self.pending.append(msg)

    def drain(self, idle=0.3):
        """Collect frames until the stream has been idle for `idle` seconds."""
        out = []
        end = time.time() + idle
        while time.time() < end:
            try:
                out.append(self.recv())
            except socket.timeout:
                break
            end = time.time() + 0.1
        return out

    def close(self):
        self.sock.close()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def boot(root, name, overrides=None):
    """Start a server in its own state dir and log in a Test guest."""
    state = Path(root) / name
    state.mkdir()
    legacy = state / "legacy.json"
    home = state / "home-cells.txt"
    hub = state / "hub-cells.txt"
    real = state / "real-hall-cells.txt"
    legacy.write_text(json.dumps({"player_id": PLAYER, "home_seed": 42}), encoding="utf-8")
    home.write_text(base64.b64encode(cell(1, 2, 3, 4)).decode(), encoding="utf-8")
    hub.write_text(base64.b64encode(HUB_RAW).decode(), encoding="utf-8")
    real.write_text(base64.b64encode(REAL_RAW).decode(), encoding="utf-8")
    port = free_port()
    env = dict(os.environ, PEBBLE_PORT=str(port), PEBBLE_STATE_DIR=str(state),
               PEBBLE_CAPTURE_DIR=str(state),
               PEBBLE_LEGACY_CONFIG=str(legacy),
               PEBBLE_HOME_CELLS=str(home), PEBBLE_HALL_CELLS=str(hub),
               PEBBLE_REAL_HALL_CELLS=str(real),
               PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
               PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
               PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
               PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
               PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
               PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
               PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
    env.update(overrides or {})
    proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for _ in range(100):
        try:
            wire = Wire(port)
            break
        except OSError:
            if proc.poll() is not None:
                raise AssertionError(proc.stderr.read().decode())
            time.sleep(.05)
    else:
        raise AssertionError("server did not start")
    wire.send({"type": "hello", "version": 4, "name": "Test"})
    wire.until("welcome")
    return wire, proc


class HallCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.servers = []
        self.wire, self.proc = self.start()

    def start(self, overrides=None, name=None):
        wire, proc = boot(self.tmp.name, name or f"s{len(self.servers)}", overrides)
        self.servers.append((wire, proc))
        return wire, proc

    def tearDown(self):
        for wire, proc in self.servers:
            wire.close()
            proc.terminate()
            proc.wait(timeout=5)
            proc.stderr.close()
        self.tmp.cleanup()

    def settle(self):
        """Arm the notice window so queued replies are delivered."""
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x48414C4C})
        self.wire.wait_pong(0x48414C4C)

    def notice(self):
        self.settle()
        msg = self.wire.until("error")
        self.assertEqual(msg["message"][:2], "\x01\x02", msg)
        return msg["message"][3:]

    def join(self, command, realm=HALL):
        self.wire.send({"type": "chat", "text": command})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], realm)
        return joined

    def snapshot(self, realm=HALL):
        self.wire.send({"type": "get_block_snapshot", "realm": realm})
        data = b""
        while True:
            msg = self.wire.until("block_snapshot_cells")
            self.assertEqual(msg["realm"], realm)
            data += base64.b64decode(msg["cells"])
            if msg["complete"]:
                return data

    def test_hall_joins_real_hall_and_hub_stays_ours(self):
        joined = self.join(".hall")
        self.assertIsNone(joined["seed"])
        self.assertNotIn("terrain", joined)
        self.assertFalse(joined["editable"])
        # No teleport before the client loads the realm: it drops the connection.
        signs = self.wire.until("signs")
        self.assertEqual(signs["entries"], [])
        self.assertEqual(self.notice(), "Joining the real Hall")
        self.assertEqual(self.snapshot(), REAL_RAW)
        # The server sends no teleport at all: the spawn snap is client-side.
        self.wire.send({"type": "ping", "nonce": 0x4E4F5450})
        self.wire.wait_pong(0x4E4F5450)
        self.assertNotIn("teleported", [m["type"] for m in self.wire.pending])
        self.wire.pending.clear()

        self.join(".hub", HUB_DIM)
        self.assertEqual(self.notice(), "Joining the Hub")
        self.assertEqual(self.snapshot(HUB_DIM), HUB_RAW)

        # Slash form without the slash-prefix mod reaches the same command.
        self.join("/hall")
        self.assertEqual(self.notice(), "Joining the real Hall")

    def test_real_hall_overlay_only(self):
        # Configured overlay: exactly its cells.
        self.join(".hall")
        self.notice()
        self.assertEqual(self.snapshot(), REAL_RAW)

        # No overlay configured: EMPTY, never our Hub base.
        wire, _proc = self.start({"PEBBLE_REAL_HALL_CELLS": ""}, name="empty")
        wire.send({"type": "chat", "text": ".hall"})
        self.assertEqual(wire.until("joined")["realm"], HALL)
        wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        wire.send({"type": "ping", "nonce": 0x454D5054})
        wire.wait_pong(0x454D5054)
        wire.send({"type": "get_block_snapshot", "realm": HALL})
        page = wire.until("block_snapshot_cells")
        self.assertEqual((page["complete"], page["cells"]), (True, ""))
        self.assertEqual(decode_cells(base64.b64decode(page["cells"])), {})

    def test_real_hall_is_read_only(self):
        self.join(".hall")
        self.notice()
        sent = [{"position": [5, 64, 5], "state": 0}]
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": sent})
        ack = self.wire.until("blocks_changed")
        self.assertEqual((ack["by"], ack["edits"]), (PLAYER, sent))
        fix = self.wire.until("blocks_changed")
        self.assertEqual(fix["by"], "")
        self.assertEqual(fix["edits"], [{"position": [5, 64, 5], "state": 192}])
        self.assertEqual(self.notice(), "The real Hall is read-only.")

        self.join(".hub", HUB_DIM)
        self.notice()
        hub_raw = self.snapshot(HUB_DIM)
        self.assertNotIn((5, 64, 5), decode_cells(hub_raw))
        self.assertFalse((Path(self.tmp.name) / "s0" / "realm_hall_real-hall" / "edits.json").exists())

    def test_realm_descriptions_and_aliases(self):
        self.join(".hall")
        self.notice()
        self.wire.send({"type": "chat", "text": ".realm"})
        self.assertEqual(self.notice(),
                         "Realm: the real Hall (official snapshot, read-only)")
        # Already in the real Hall: the join is a no-op, no second joined.
        self.wire.send({"type": "chat", "text": ".realm real hall"})
        self.settle()
        duplicate_joined = [m for m in self.wire.pending if m["type"] == "joined"]
        self.assertEqual(self.notice(), "Joining the real Hall")
        self.assertFalse(duplicate_joined, "a duplicate join must not replay joined")
        self.wire.send({"type": "chat", "text": ".hall now"})
        self.assertEqual(self.notice(), "Use /hall")

    def test_hub_portal_from_real_hall_resolves_to_our_hub(self):
        self.join(".hall")
        self.notice()
        # The portal lead the client sees in the real Hall names {"kind":"hall"}.
        self.wire.send({"type": "peek_realm", "request": 1, "realm": HALL,
                        "after": None, "cached": None})
        peek = self.wire.until("realm_peek")
        self.assertEqual(peek["realm"], HALL)
        positions = [e["position"] for e in peek["page"]["edits"]]
        self.assertIn([1, 64, 1], positions)          # marker only in our Hub base
        self.assertNotIn([5, 64, 5], positions)       # never the real Hall overlay
        self.assertLessEqual(len(positions), 64)
        self.assertIsNone(peek["page"]["next"])

        # Walking into the portal joins OUR Hub, not the real Hall again.
        self.wire.send({"type": "join", "realm": HALL})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], HALL)
        self.assertTrue(joined["editable"])
        self.assertEqual(self.snapshot(), HUB_RAW)

        # Explicit commands still work from the real Hall.
        self.join(".hall")
        self.notice()
        self.wire.send({"type": "chat", "text": ".home"})
        home = self.wire.until("joined")
        self.assertEqual(home["realm"], {"kind": "home", "owner": PLAYER})

    def test_hall_peek_from_dimension_is_bounded_hub(self):
        self.wire.send({"type": "join", "realm": {"kind": "dimension", "key": "book-test"}})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"]["kind"], "dimension")
        self.wire.send({"type": "peek_realm", "request": 42, "realm": HALL,
                        "after": None, "cached": None})
        peek = self.wire.until("realm_peek")
        self.assertEqual((peek["request"], peek["realm"]), (42, HALL))
        positions = [e["position"] for e in peek["page"]["edits"]]
        self.assertIn([1, 64, 1], positions)          # OUR Hub content
        self.assertNotIn([5, 64, 5], positions)       # not the real Hall overlay
        self.assertIsNone(peek["page"]["next"])

    def test_unknown_peek_in_real_hall_terminates(self):
        self.join(".hall")
        self.notice()
        self.wire.send({"type": "peek_realm", "request": 9,
                        "realm": {"kind": "dimension", "key": "no-such-dimension"},
                        "after": None, "cached": None})
        peek = self.wire.until("realm_peek")
        self.assertEqual(peek["request"], 9)
        self.assertIsNone(peek["page"]["next"])

    def test_no_snowman_marker_in_real_hall(self):
        self.join(".hall")
        self.notice()
        self.wire.send({"type": "client_info", "platform": "test"})
        self.wire.send({"type": "pose", "position": [70.0, 65.0, 64.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x534E4F57})
        self.wire.wait_pong(0x534E4F57)
        snowmen = [m for m in self.wire.pending
                   if m.get("type") == "error" and "snowman" in (m.get("message") or "")]
        self.assertEqual(snowmen, [])
        self.wire.pending.clear()


if __name__ == "__main__":
    unittest.main()
