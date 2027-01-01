"""Isolated wire-level regressions for the local server; never touches live saves."""
import base64
import gzip
import hashlib
import http.client
import json
import math
import os
from pathlib import Path
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
import unittest

from _re.local_auth import GuestLogin, ThreadingHTTPServer
from _re.friends import FriendStore

ROOT = Path(__file__).resolve().parent
PLAYER = "00000000000000000000000000000002"
HOME = {"kind": "home", "owner": PLAYER}
HALL = {"kind": "hall"}
HUB_DIM = {"kind": "dimension", "key": "zhub"}
DIM = {"kind": "dimension", "key": "book-b3e62f0123456789"}
DIM_SEED = 0xb3e62f0123456789
FLAT = "flat-" + PLAYER


def join_notice_text(name, joined, action):
    sign = "+" if joined else "-"
    sign_color = "a" if joined else "c"
    return f"\u00a78[\u00a7{sign_color}{sign}\u00a78] \u00a7f{name} \u00a77{action}"


def synthetic_server_environment(directory):
    """Create disposable identity and geometry fixtures, never read real saves."""
    root = Path(directory)
    legacy = root / "legacy.json"
    home = root / "home-cells.txt"
    hall = root / "hall-cells.txt"
    legacy.write_text(json.dumps({"player_id": PLAYER, "home_seed": 42}), encoding="utf-8")
    home.write_text(base64.b64encode(struct.pack("<HHBH", 1, 2, 3, 4)).decode(), encoding="utf-8")
    hall.write_text(base64.b64encode(b"\x01\x02").decode(), encoding="utf-8")
    return {"PEBBLE_LEGACY_CONFIG": str(legacy), "PEBBLE_HOME_CELLS": str(home),
            "PEBBLE_HALL_CELLS": str(hall)}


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
        assert n <= 16384, n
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

    def close(self):
        self.sock.close()


class ServerProtocol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        self.home_cells = Path(self.tmp.name) / "home-cells.txt"
        self.hall_cells = Path(self.tmp.name) / "hall-cells.txt"
        self.reference = Path(self.tmp.name) / "reference.jsonl"
        self.world = {"key": DIM["key"], "title": "Test realm", "seed": DIM_SEED, "terrain": 9,
                      "custom": {"kind": "void", "id": "test"}}
        self.book = {"seal": [1] * 16, "destination": self.world, "author": "Test", "pages": ["Test realm"]}
        self.product = {"id": "wizard_hat", "name": "Wizard Hat", "cost": 150,
                        "item": "cosmetic:wizard_hat", "n": 1, "bundle": False,
                        "items": ["cosmetic:wizard_hat"], "names": ["Wizard Hat"],
                        "group": "Hats", "new": False}
        records = [{"type": "dimension_directory", "dimensions": [self.world]},
                   {"type": "shared_book", "book": self.book},
                   {"type": "shop_state", "view": {"products": [self.product]}}]
        with self.reference.open("w", encoding="utf-8") as f:
            for msg in records:
                f.write(json.dumps({"dir": "S>C", "b64": base64.b64encode(json.dumps(msg).encode()).decode()}) + "\n")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start_server()

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_REFERENCE_CAPTURE=str(self.reference),
                     PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                    PEBBLE_ADMIN_USERS="Test,OfflineTest2", PEBBLE_UNTAGGED_CHAT="",
                    PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                    PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                     PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                     PEBBLE_SERVER_GREETING="0",
                     PEBBLE_SHARED_BOOKS="1",
                     PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture_env)
        env.update(getattr(self, "extra_env", {}))
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        import time
        for _ in range(100):
            try:
                self.wire = Wire(self.port)
                break
            except OSError:
                if self.proc.poll() is not None:
                    self.fail(self.proc.stderr.read().decode())
                time.sleep(.05)
        else:
            self.fail("server did not start")
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.welcome = self.wire.until("welcome")

    def stop_server(self):
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()

    def tearDown(self):
        self.stop_server()
        self.tmp.cleanup()

    def join_edit(self):
        """Join OUR Hub as the admin-editable hall (the /edit path)."""
        self.join(HALL)
        self.wire.send({"type": "chat", "text": ".edit"})
        msg = self.wire.until("joined")
        # Consume the command notice but keep the join payload frames (signs,
        # portal snapshot, operator, clock) available to the test.
        kept = []
        while True:
            frame = self.wire.recv()
            if frame["type"] == "error":
                self.assertTrue("Joining the Hub in edit mode" in frame.get("message", ""), frame)
                break
            kept.append(frame)
        self.wire.pending = self.wire.pending + kept
        return msg

    def join(self, realm):
        self.wire.send({"type": "join", "realm": realm})
        msg = self.wire.until("joined")
        # First pose arms the per-client notice window (delay is 0 in tests);
        # wait for its pong so the next connection cannot race this pose.
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x4A4F494E})
        self.wire.wait_pong(0x4A4F494E)
        return msg

    def reply(self, wire=None):
        msg = (wire or self.wire).until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]

    def snapshot(self, realm):
        self.wire.send({"type": "get_block_snapshot", "realm": realm})
        data = b""
        while True:
            msg = self.wire.until("block_snapshot_cells")
            self.assertEqual(msg["realm"], realm)
            data += base64.b64decode(msg["cells"])
            if msg["complete"]:
                return msg["revision"], data

    def chat_line(self, wire):
        msg = wire.until("styled_chat")
        self.assertEqual(msg["type"], "styled_chat")
        self.assertIn("from", msg)
        style = msg.get("style")
        if style == "gold":
            return f"\u00a7e{msg['from']['name']} \u00a78>> \u00a7f{msg['text']}"
        return f"\u00a7e{msg['from']['name']} \u00a78>> \u00a7f{msg['text']}"

    def progress(self):
        self.wire.send({"type": "get_progress"})
        pages = []
        while True:
            msg = self.wire.until("progress")
            pages.append(msg)
            if len(pages) == msg["total"]:
                return gzip.decompress(b"".join(base64.b64decode(p["data"]) for p in pages))

    def test_login_credentials_are_not_logged(self):
        self.wire.send({"type": "hello", "version": 4, "name": "Test",
                        "invite": "synthetic-invite-secret", "reconnect": "synthetic-reconnect-secret"})
        welcome = self.wire.until("welcome")
        self.wire.send({"type": "ping", "nonce": 99})
        self.wire.until("pong")
        logs = "".join(path.read_text(encoding="utf-8") for path in Path(self.tmp.name).glob("server-*.log"))
        self.assertNotIn("synthetic-invite-secret", logs)
        self.assertNotIn("synthetic-reconnect-secret", logs)
        self.assertNotIn(welcome["reconnect"], logs)
        self.assertIn("<redacted>", logs)

    def test_guest_http_ticket_connects_to_local_game_server(self):
        auth = ThreadingHTTPServer(("127.0.0.1", 0), GuestLogin)
        worker = threading.Thread(target=auth.serve_forever, daemon=True)
        worker.start()
        other = None
        try:
            conn = http.client.HTTPConnection("127.0.0.1", auth.server_port, timeout=3)
            try:
                conn.request("POST", "/api/game-login", json.dumps({
                    "username": "FreshGuest", "password": "synthetic-only"}))
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                ticket = json.loads(response.read())
            finally:
                conn.close()
            other = Wire(self.port)
            other.send({"type": "hello", "version": 4, "name": ticket["username"],
                        "invite": ticket["ticket"]})
            welcome = other.until("welcome")
            # A ticket hello (invite, no reconnect) is welcomed in the Hall like
            # every hello; its remembered-realm push is the token-less branch
            # covered by test_last_realm_is_reported_and_restored.
            self.assertEqual(welcome["player"]["realm"], HALL)
            self.assertEqual(welcome["player"]["name"], "FreshGuest")
            self.assertNotEqual(welcome["player"]["id"], PLAYER)
            other.send({"type": "join", "realm": HALL})
            # The Hub Hall alias is read-only unless /edit was used.
            self.assertFalse(other.until("joined")["editable"])
        finally:
            if other:
                other.close()
            auth.shutdown()
            worker.join()
            auth.server_close()

    def test_empty_ground_snapshot_includes_terminal_cursor(self):
        self.join(HOME)
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("ground_items"),
                         {"type": "ground_items", "realm": HOME, "items": [], "next": None})

    def test_1602_ground_variants_are_logged_and_ignored(self):
        self.join(HOME)
        for variant in (
                {"type": "portal_ground_item", "realm": HOME, "maker": 1,
                 "reverse": False},
                {"type": "throw_ground_coins", "realm": HOME, "coins": 5}):
            self.wire.send(variant)
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("ground_items"),
                         {"type": "ground_items", "realm": HOME, "items": [], "next": None})

    def test_1602_take_ground_items_claims_partial_full_and_retry(self):
        self.join(HOME)
        item = {"id": 123456789, "stack": {"id": 5, "n": 5},
                "p": [1.0, 2.0, 3.0], "delay": 0.0}
        self.wire.send({"type": "drop_ground_item", "realm": HOME, "item": item})
        self.wire.until("ground_dropped")
        self.assertEqual(self.wire.until("ground_news")["items"][0]["id"], item["id"])
        self.wire.send({"type": "take_ground_items", "realm": HOME,
                        "claims": [[10, item["id"], 2]]})
        partial_news = self.wire.until("ground_news")
        self.assertEqual(partial_news["items"][0]["stack"], {"id": 5, "n": 3})
        self.assertEqual(partial_news["gone"], [])
        partial = self.wire.until("ground_taken")
        self.assertEqual((partial["request"], partial["stack"]), (10, {"id": 5, "n": 2}))
        # Retrying the same claim request resends the same response without
        # taking more items.
        self.wire.send({"type": "take_ground_items", "realm": HOME,
                        "claims": [[10, item["id"], 2]]})
        self.assertEqual(self.wire.until("ground_taken"), partial)
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("ground_items")["items"][0]["stack"],
                         {"id": 5, "n": 3})
        self.wire.send({"type": "take_ground_items", "realm": HOME,
                        "claims": [[11, item["id"], 5]]})
        gone = self.wire.until("ground_news")
        self.assertEqual((gone["items"], gone["gone"]), ([], [item["id"]]))
        self.assertEqual(self.wire.until("ground_taken")["stack"], {"id": 5, "n": 3})
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("ground_items")["items"], [])

    def test_ground_item_drop_settle_release_partial_take_and_retry(self):
        self.join(HOME)
        item = {"id": 123456789, "stack": {"id": 5, "n": 10},
                "p": [1.0, 2.0, 3.0], "v": [0.0, -1.0, 0.0],
                "delay": 1.6, "held": True, "max": 64}
        self.wire.send({"type": "drop_ground_item", "realm": HOME, "item": item})
        dropped = self.wire.until("ground_dropped")
        self.assertEqual((dropped["id"], type(dropped["seq"])), (item["id"], int))
        news = self.wire.until("ground_news")
        self.assertEqual(news["items"][0]["id"], item["id"])
        self.assertEqual(news["items"][0]["v"], item["v"])
        # Retrying the same drop is idempotent and returns the same seq.
        self.wire.send({"type": "drop_ground_item", "realm": HOME, "item": item})
        self.assertEqual(self.wire.until("ground_dropped")["seq"], dropped["seq"])
        self.assertEqual(self.wire.until("ground_news")["items"][0]["id"], item["id"])
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        snap = self.wire.until("ground_items")
        self.assertEqual([it["id"] for it in snap["items"]], [item["id"]])
        self.assertIsNone(snap["next"])
        # Settling clears velocity but keeps held until released.
        self.wire.send({"type": "settle_ground_item", "realm": HOME,
                        "id": item["id"], "p": [1.5, 1.0, 3.5]})
        settled = self.wire.until("ground_news")["items"][0]
        self.assertEqual(settled["p"], [1.5, 1.0, 3.5])
        self.assertNotIn("v", settled)
        self.assertTrue(settled["held"])
        self.wire.send({"type": "release_ground_items", "realm": HOME,
                        "ids": [item["id"]]})
        released = self.wire.until("ground_news")["items"][0]
        self.assertNotIn("held", released)
        # Partial pickup leaves the remainder and reports the taken stack.
        self.wire.send({"type": "take_ground_item", "realm": HOME,
                        "request": 7, "id": item["id"], "n": 3, "lost": False})
        partial_news = self.wire.until("ground_news")
        self.assertEqual(partial_news["items"][0]["stack"], {"id": 5, "n": 7})
        self.assertEqual(partial_news["gone"], [])
        taken = self.wire.until("ground_taken")
        self.assertEqual((taken["request"], taken["stack"]), (7, {"id": 5, "n": 3}))
        # Retrying the same request resends the same ground_taken without
        # taking more items.
        self.wire.send({"type": "take_ground_item", "realm": HOME,
                        "request": 7, "id": item["id"], "n": 3, "lost": False})
        self.assertEqual(self.wire.until("ground_taken"), taken)
        self.wire.send({"type": "ping", "nonce": 202})
        while True:
            msg = self.wire.recv()
            self.assertNotEqual(msg["type"], "ground_news")
            if msg["type"] == "pong" and msg["nonce"] == 202:
                break
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        snap = self.wire.until("ground_items")
        self.assertEqual(snap["items"][0]["stack"], {"id": 5, "n": 7})
        # Full pickup removes the item and broadcasts the gone id.
        self.wire.send({"type": "take_ground_item", "realm": HOME,
                        "request": 8, "id": item["id"], "n": 7, "lost": False})
        gone = self.wire.until("ground_news")
        self.assertEqual((gone["items"], gone["gone"]), ([], [item["id"]]))
        self.assertEqual(self.wire.until("ground_taken")["stack"], {"id": 5, "n": 7})
        self.wire.send({"type": "get_ground_items", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("ground_items")["items"], [])

    def test_ground_drop_and_pickup_sync_between_players(self):
        self.join(HOME)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            item = {"id": 987654321, "stack": {"id": 3, "n": 2},
                    "p": [4.0, 5.0, 6.0], "v": [0.0, 0.0, 0.0],
                    "delay": 1.6, "held": True}
            self.wire.send({"type": "throw_ground_item", "realm": HOME, "item": item})
            self.wire.until("ground_dropped")
            self.assertEqual(self.wire.until("ground_news")["items"][0]["id"], item["id"])
            self.assertEqual(other.until("ground_news")["items"][0]["id"], item["id"])
            other.send({"type": "take_ground_item", "realm": HOME,
                        "request": 1, "id": item["id"], "n": 2, "lost": False})
            self.assertEqual(self.wire.until("ground_news")["gone"], [item["id"]])
            self.assertEqual(other.until("ground_taken")["stack"], {"id": 3, "n": 2})
        finally:
            other.close()

    def test_published_painting_is_stored_pushed_and_returned(self):
        self.join(HALL)
        draft = {"dimensions": [1, 1], "title": "Test Painting",
                 "palette": [1, 2, 3]}
        self.wire.send({"type": "publish_painting", "painting": draft})
        shared = self.wire.until("painting_shared")
        painting = shared["painting"]
        self.assertEqual(painting["author"], "Test")
        self.assertEqual(painting["draft"], draft)
        self.assertNotIn("realm", painting)
        self.assertEqual(len(painting["id"]), 16)
        recent = self.wire.until("recent_paintings")
        self.assertEqual(recent["ids"], [painting["id"]])
        saved = json.loads((Path(self.tmp.name) / "paintings.json").read_text(encoding="utf-8"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["realm"], HALL)
        self.assertEqual(saved[0]["author"], "Test")
        self.assertEqual(saved[0]["id"], painting["id"])
        self.assertTrue(saved[0]["draft"]["palette"].startswith("zlib:"))
        self.assertEqual(
            list(zlib.decompress(base64.b64decode(saved[0]["draft"]["palette"][5:]))),
            draft["palette"])
        self.wire.send({"type": "get_paintings"})
        self.assertEqual(self.wire.until("painting_shared")["painting"], painting)
        self.assertEqual(self.wire.until("recent_paintings")["ids"], [painting["id"]])
        self.join(DIM)
        draft2 = {"dimensions": [1, 1], "title": "Dimension Painting",
                  "palette": [4, 5, 6]}
        self.wire.send({"type": "publish_painting", "painting": draft2})
        shared2 = self.wire.until("painting_shared")
        self.assertNotIn("realm", shared2["painting"])
        self.wire.until("recent_paintings")
        saved = json.loads((Path(self.tmp.name) / "paintings.json").read_text(encoding="utf-8"))
        self.assertEqual([p["realm"] for p in saved], [DIM, HALL])

    def test_creative_stack_is_ignored_without_an_error(self):
        # The grant is not persisted, but the client must not get an error toast
        # for a stack it already created locally.
        self.wire.send({"type": "creative_stack", "item": 3, "count": 64})
        self.wire.send({"type": "ping", "nonce": 17})
        self.assertEqual(self.wire.until("pong")["nonce"], 17)

    def test_prelogin_probe_is_answered(self):
        # The 2103 client probes a server before login: a short-lived
        # connection that carries only the fixed PBSTATS record request
        # (captured 2026-12-23: ping 0x5042535441545301 ->
        # {"players_7d":160,"dimensions":5513,"blocks_mined":2565111} ->
        # close). It is NOT a pong: the record is a JSON object with no type
        # field and exactly three integers in that order.
        probe = Wire(self.port)
        try:
            probe.send({"type": "ping", "nonce": 0x5042535441545301})
            record = probe.recv()
            self.assertEqual(list(record), ["players_7d", "dimensions", "blocks_mined"])
            self.assertTrue(all(type(value) is int for value in record.values()), record)
            # The real server closes right after the record.
            with self.assertRaises(EOFError):
                probe.exact(4)
        finally:
            probe.close()

    def test_prelogin_ping_is_still_a_pong(self):
        # Any other anonymous ping keeps the normal pong (no "Log in first.").
        probe = Wire(self.port)
        try:
            probe.send({"type": "ping", "nonce": 0x504247524E440003})
            self.assertEqual(probe.until("pong")["nonce"], 0x504247524E440004)
        finally:
            probe.close()

    def test_record_dimensions_is_the_directory_and_breaks_are_not_recounted(self):
        # `dimensions` is the dimension directory the client is shown, not a
        # count of every realm ever created; blocks_mined counts breaks (a cell
        # becoming air). The client repeats its edits after a reconnect, and
        # air sent again for a cell that is already air is not another break.
        probe = Wire(self.port)
        try:
            probe.send({"type": "ping", "nonce": 0x5042535441545301})
            record = probe.recv()
        finally:
            probe.close()
        self.wire.send({"type": "list_realms"})
        listed = self.wire.until("realms")["dimensions"]
        # The directory plus this client's private Creative Home.
        self.assertEqual(record["dimensions"], len(listed) - 1)

        def blocks():
            status = Path(self.tmp.name) / "server-status.json"
            return json.loads(status.read_text(encoding="utf-8"))["blocks_mined"]

        self.join(HOME)
        before = blocks()
        edit = {"position": [321, 70, 65], "state": 0}
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [edit]})
        self.wire.until("blocks_changed")
        after = blocks()
        self.assertEqual(after - before, 1)
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [edit]})
        self.wire.until("blocks_changed")
        self.assertEqual(blocks(), after)

    def test_v4_record_ping_nonces_advance_one_version(self):
        self.join(HALL)
        for ping, pong in (
                (0x504247524E440003, 0x504247524E440004),  # PBGRND
                (0x5042475257480003, 0x5042475257480004),  # PBGRWH
                (0x5042475252570001, 0x5042475252570002),  # PBGRRW
                (0x50424D4F544E0003, 0x50424D4F544E0004),  # PBMOTN
                (0x50424D4F4253000B, 0x50424D4F4253000C),  # PBMOBS
                (0x5042434853540003, 0x5042434853540004),  # PBCHST
                (0x50424C5349474E07, 0x50424C5349474E08),  # PBLSIGN
                (0x5042535441545301, 0x5042535441545302),  # PBSTATS in session is not the probe
                (0x5042484541520001, 0x5042484541520001),  # PBHEAR echo
                (0x5042544553540003, 0x5042544553540003),  # PBTEST echo (TestRealm off)
                (17, 17)):
            with self.subTest(ping=hex(ping)):
                self.wire.send({"type": "ping", "nonce": ping})
                self.assertEqual(self.wire.until("pong")["nonce"], pong)

    def test_test_realm_owner_probe_pong_follows_the_test_realm_flag(self):
        # Unproven live (mirrors C# PongNonce): at sign-in the client asks
        # about its private Test world with ping PBTEST\0\x03. The official
        # server echoes it for ordinary accounts (captured 2026-12-24: 8 pings,
        # 8 identical pongs); with the profile's TestRealm flag on it is
        # answered nonce+1 (PBTEST\0\x04), the client's /test owner signal.
        self.stop_server()
        self.extra_env = {"PEBBLE_MOD_TEST_REALM": "1"}
        self.start_server()
        self.join(HALL)
        self.wire.send({"type": "ping", "nonce": 0x5042544553540003})
        self.assertEqual(self.wire.until("pong")["nonce"], 0x5042544553540004)
        # The other echo-only tags stay echoed with the flag on.
        for ping in (0x5042484541520001, 0x504250434C4B0001, 0x50424D5553450001):
            with self.subTest(ping=hex(ping)):
                self.wire.send({"type": "ping", "nonce": ping})
                self.assertEqual(self.wire.until("pong")["nonce"], ping)
        # With the flag on, the switch batch is accepted too.
        self.wire.send({"type": "switch_test_realm", "index": 0, "total": 1, "data": "x"})
        self.assertEqual(self.wire.until("test_realm_changing"), {"type": "test_realm_changing"})

    def test_sync_fix_isolation_toggles_disable_pickup_pitch_and_mob_fixes(self):
        self.stop_server()
        self.extra_env = {
            "PEBBLE_SYNC_PICKUP": "0", "PEBBLE_SYNC_PITCH": "0",
            "PEBBLE_SYNC_MOB": "0", "PEBBLE_SYNC_SIM": "1",
            "PEBBLE_JOIN_NOTICE": "styled",
        }
        self.start_server()
        self.join(HALL)
        # The three v4 record requests are echoed unchanged; unrelated tags
        # still advance one version.
        for ping in (0x504247524E440003, 0x50424D4F544E0003, 0x50424D4F4253000B):
            self.wire.send({"type": "ping", "nonce": ping})
            self.assertEqual(self.wire.until("pong")["nonce"], ping)
        self.wire.send({"type": "ping", "nonce": 0x5042434853540003})
        self.assertEqual(self.wire.until("pong")["nonce"], 0x5042434853540004)

        # Pickup sync is isolated: take_ground_item is ignored and the item stays.
        item = {"id": 555001, "stack": {"id": 3, "n": 1},
                "p": [1.0, 2.0, 3.0], "delay": 0.0}
        self.wire.send({"type": "drop_ground_item", "realm": HALL, "item": item})
        self.wire.until("ground_dropped")
        self.wire.until("ground_news")
        self.wire.send({"type": "take_ground_item", "realm": HALL,
                        "request": 1, "id": item["id"], "n": 1, "lost": False})
        self.wire.send({"type": "ping", "nonce": 901})
        while True:
            msg = self.wire.recv()
            self.assertNotIn(msg["type"], ("ground_news", "ground_taken"))
            if msg["type"] == "pong" and msg["nonce"] == 901:
                break
        self.wire.send({"type": "get_ground_items", "realm": HALL, "after": None})
        self.assertEqual([it["id"] for it in self.wire.until("ground_items")["items"]],
                         [item["id"]])

        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "ping", "nonce": 902})
            while True:
                msg = other.recv()
                if msg["type"] == "pong" and msg["nonce"] == 902:
                    break
            # Pitch sync is isolated: pose_motion is downgraded to legacy poses.
            self.wire.send({"type": "pose_motion", "position": [4.0, 5.0, 6.0],
                            "yaw": 0.5, "motion": 42})
            relayed = other.until("poses")
            self.assertEqual(relayed["players"][0]["id"], PLAYER)
            self.assertNotIn("motions", relayed)
            # Mob sync is isolated: mob_frame is not relayed.
            other.send({"type": "mob_frame", "frame": {"t": 9, "town": True}})
            self.wire.send({"type": "ping", "nonce": 903})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg["type"], "mob_frame")
                if msg["type"] == "pong" and msg["nonce"] == 903:
                    break
        finally:
            other.close()

    def test_put_work_is_reassembled_idempotent_and_acknowledged(self):
        payload = json.dumps({"what": "Book", "title": "sub-test", "pages": ["hello"]},
                             separators=(",", ":"))
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        blob = gzip.compress(payload.encode())
        split = len(blob) // 2
        local = 987654

        def send_work(index, total, data):
            self.wire.send({"type": "put_work", "local": local, "index": index,
                            "total": total, "data": data})

        def public_id(hash_hex):
            return list(hashlib.sha256(
                f"znw-work:{PLAYER}:{local}:{hash_hex}".encode("utf-8")).digest()[:16])

        path = Path(self.tmp.name) / f"works-{PLAYER}.json"
        send_work(0, 2, base64.b64encode(blob[:split]).decode())
        # Nothing is answered before the last chunk.
        self.wire.send({"type": "ping", "nonce": 7001})
        self.assertEqual(self.wire.until("pong")["nonce"], 7001)
        self.assertFalse(any(m["type"] == "work_ready" for m in self.wire.pending))
        send_work(1, 2, base64.b64encode(blob[split:]).decode())
        ready = self.wire.until("work_ready")
        self.assertEqual(list(ready), ["type", "local", "work", "hash"])
        self.assertEqual(ready, {"type": "work_ready", "local": local,
                                 "work": public_id(digest),
                                 "hash": list(bytes.fromhex(digest))})
        record = json.loads(path.read_text(encoding="utf-8"))["works"][str(local)]
        self.assertEqual(record["payload"], payload)
        revision = record["revision"]
        # The client resends the same record until it is acknowledged; an
        # identical resend is answered again with the same work id and hash.
        send_work(0, 2, base64.b64encode(blob[:split]).decode())
        send_work(1, 2, base64.b64encode(blob[split:]).decode())
        self.assertEqual(self.wire.until("work_ready"), ready)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["works"][str(local)]["revision"],
                         revision)
        changed = json.dumps({"what": "Book", "title": "sub-test-2"})
        changed_digest = hashlib.sha256(changed.encode("utf-8")).hexdigest()
        send_work(0, 1, base64.b64encode(gzip.compress(changed.encode())).decode())
        ready2 = self.wire.until("work_ready")
        self.assertEqual(ready2["local"], local)
        self.assertEqual(ready2["hash"], list(bytes.fromhex(changed_digest)))
        self.assertEqual(ready2["work"], public_id(changed_digest))
        self.assertNotEqual(ready2["work"], ready["work"])
        record = json.loads(path.read_text(encoding="utf-8"))["works"][str(local)]
        self.assertEqual(record["payload"], changed)
        self.assertEqual(record["revision"], revision + 1)
        # A malformed frame is not answered and must not overwrite the stored work.
        send_work(0, 1, "not base64!!")
        self.wire.send({"type": "ping", "nonce": 7002})
        self.assertEqual(self.wire.until("pong")["nonce"], 7002)
        self.assertFalse(any(m["type"] == "work_ready" for m in self.wire.pending))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["works"][str(local)]["payload"],
                         changed)

    def test_put_work_dropped_at_limit_is_not_answered(self):
        payload = "{}"
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        works = {str(i): {"revision": 1, "hash": digest, "payload": payload}
                 for i in range(1, 257)}
        self.stop_server()
        path = Path(self.tmp.name) / f"works-{PLAYER}.json"
        path.write_text(json.dumps({"works": works}), encoding="utf-8")
        self.start_server()
        data = base64.b64encode(gzip.compress(payload.encode())).decode()
        # A new work over the limit is dropped and not acknowledged.
        self.wire.send({"type": "put_work", "local": 257, "index": 0, "total": 1,
                        "data": data})
        self.wire.send({"type": "ping", "nonce": 7010})
        self.assertEqual(self.wire.until("pong")["nonce"], 7010)
        self.assertFalse(any(m["type"] == "work_ready" for m in self.wire.pending))
        self.assertNotIn("257", json.loads(path.read_text(encoding="utf-8"))["works"])
        logs = "".join(p.read_text(encoding="utf-8") for p in Path(self.tmp.name).glob("server-*.log"))
        self.assertIn("put_work dropped (work=257): per-player work limit reached", logs)
        # An identical resend of an existing work is still answered.
        self.wire.send({"type": "put_work", "local": 1, "index": 0, "total": 1,
                        "data": data})
        ready = self.wire.until("work_ready")
        self.assertEqual(ready["local"], 1)
        self.assertEqual(ready["hash"], list(bytes.fromhex(digest)))

    def test_test_realm_pages_are_rejected_once_without_mutating_progress(self):
        payload = b'{"inventory":{"main":["synthetic stone"]}}'
        self.wire.send({"type": "save_progress", "index": 0, "total": 1,
                        "data": base64.b64encode(gzip.compress(payload)).decode()})
        self.wire.until("progress_saved")
        self.join(HOME)
        for i in range(3):
            self.wire.send({"type": "switch_test_realm", "index": i, "total": 3,
                            "data": "synthetic-private-snapshot"})
        self.wire.send({"type": "ping", "nonce": 51})
        rejected = []
        while True:
            msg = self.wire.recv()
            self.assertNotIn(msg["type"], ("test_realm_changing", "joined", "progress_saved"))
            if msg["type"] == "test_realm_rejected":
                rejected.append(msg)
            if msg["type"] == "pong" and msg["nonce"] == 51:
                break
        self.assertEqual(len(rejected), 1)
        self.assertIn("not implemented", rejected[0]["reason"])
        self.assertEqual(self.progress(), payload)
        self.wire.send({"type": "get_signs"})
        self.assertEqual(self.wire.until("signs")["realm"], HOME)
        logs = "".join(path.read_text(encoding="utf-8") for path in Path(self.tmp.name).glob("server-*.log"))
        self.assertNotIn("synthetic-private-snapshot", logs)
        self.assertIn("<redacted>", logs)

    def test_test_realm_retry_and_stray_page_are_rejected(self):
        self.wire.send({"type": "switch_test_realm", "index": 0, "total": 3, "data": "a"})
        self.wire.until("test_realm_rejected")
        # A fresh first page starts a new attempt even if the last was incomplete.
        self.wire.send({"type": "switch_test_realm", "index": 0, "total": 1, "data": "b"})
        self.wire.until("test_realm_rejected")
        self.wire.send({"type": "switch_test_realm", "index": 2, "total": 3, "data": "c"})
        self.wire.until("test_realm_rejected")
        self.wire.send({"type": "ping", "nonce": 52})
        self.assertEqual(self.wire.until("pong")["nonce"], 52)

    def test_forwarded_home_command_returns_to_own_home(self):
        self.join(HALL)
        self.wire.send({"type": "chat", "text": "/home"})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], HOME)
        self.assertTrue(joined["editable"])

    def test_server_mirror_capability_is_enabled_and_configurable(self):
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.assertTrue(self.wire.until("welcome")["mirror"])
        self.stop_server()
        self.extra_env = {"PEBBLE_SERVER_MIRROR": "0"}
        self.start_server()
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.assertFalse(self.wire.until("welcome")["mirror"])

    def test_login_registers_private_friend_directory_and_survives_restart(self):
        path = str(Path(self.tmp.name) / "friends.sqlite3")
        self.assertEqual(FriendStore(path).find_name("test"), (PLAYER, "Test"))
        self.stop_server()
        self.start_server()
        self.assertEqual(FriendStore(path).find_name("test"), (PLAYER, "Test"))

    def test_abrupt_disconnect_cleans_roster_and_allows_reconnect(self):
        other = Wire(self.port)
        other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
        friend_id = other.until("welcome")["player"]["id"]
        other.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("HH", 1, 0))
        other.close()
        while all(p["id"] != friend_id for p in self.wire.until("roster")["players"]):
            pass
        while any(p["id"] == friend_id for p in self.wire.until("roster")["players"]):
            pass
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            self.assertEqual(other.until("welcome")["player"]["id"], friend_id)
        finally:
            other.close()

    def test_friend_invite_accept_list_and_remove_on_wire(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            friend_id = other.until("welcome")["player"]["id"]
            self.assertEqual(other.until("friends_page")["players"], [])
            self.assertEqual(self.wire.until("friends_page")["players"], [])
            other.send({"type": "friend_accept", "player": PLAYER})
            self.assertIn("unavailable", other.until("error")["message"])
            self.wire.send({"type": "friend_invite", "player": friend_id})
            self.assertEqual(other.until("friend_invite")["from"]["id"], PLAYER)
            self.wire.send({"type": "friend_accept", "player": friend_id})
            self.assertIn("unavailable", self.wire.until("error")["message"])
            other.send({"type": "friend_accept", "player": PLAYER})
            self.assertEqual(other.until("friend_added")["player"]["id"], PLAYER)
            self.assertEqual(self.wire.until("friend_added")["player"]["id"], friend_id)
            for wire, expected in ((self.wire, friend_id), (other, PLAYER)):
                wire.send({"type": "friends_page"})
                page = wire.until("friends_page")
                self.assertTrue(page["first"])
                self.assertEqual([p["id"] for p in page["players"]], [expected])
            self.wire.send({"type": "friend_remove", "player": friend_id})
            self.assertEqual(self.wire.until("friend_removed")["player"], friend_id)
            self.assertEqual(other.until("friend_removed")["player"], PLAYER)
            self.wire.send({"type": "friends_page"})
            self.assertEqual(self.wire.until("friends_page")["players"], [])
        finally:
            other.close()

    def test_offline_invitation_persists_until_recipient_accepts(self):
        other = Wire(self.port)
        other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
        friend_id = other.until("welcome")["player"]["id"]
        other.send({"type": "ping", "nonce": 220})
        other.until("pong")
        while all(p["id"] != friend_id for p in self.wire.until("roster")["players"]):
            pass
        other.close()
        # Wait for removal from the live roster before sending the invitation.
        while True:
            roster = self.wire.until("roster")
            if all(p["id"] != friend_id for p in roster["players"]):
                break
        self.wire.send({"type": "friend_invite", "player": friend_id})
        self.wire.send({"type": "ping", "nonce": 221})
        self.wire.until("pong")
        self.stop_server()
        self.start_server()
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            self.assertEqual(other.until("welcome")["player"]["id"], friend_id)
            self.assertEqual(other.until("friend_invite")["from"]["id"], PLAYER)
            other.send({"type": "friend_accept", "player": PLAYER})
            self.assertEqual(other.until("friend_added")["player"]["id"], PLAYER)
            self.assertEqual(self.wire.until("friend_added")["player"]["id"], friend_id)
            self.stop_server()
            self.start_server()
            self.wire.until("friends_page")
            other.close()
            other = Wire(self.port)
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            self.assertEqual([p["id"] for p in other.until("friends_page")["players"]], [PLAYER])
            other.send({"type": "ping", "nonce": 222})
            other.until("pong")
            while all(p["id"] != friend_id for p in self.wire.until("roster")["players"]):
                pass
            other.close()
            while any(p["id"] == friend_id for p in self.wire.until("roster")["players"]):
                pass
            self.wire.send({"type": "friends_page"})
            offline = self.wire.until("friends_page")["players"]
            self.assertEqual([p["id"] for p in offline], [friend_id])
            self.assertEqual(offline[0]["realm"], HALL)
        finally:
            other.close()

    def test_join_leave_notifications_only_for_other_clients(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            notice = self.wire.until("styled_chat")
            self.assertEqual((notice["from"]["name"], notice["text"], notice["style"], notice["global"]),
                             ("", join_notice_text("RegularGuest", True, "joined the server"), "plain", True))
            other.send({"type": "ping", "nonce": 91})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 91:
                    break
            duplicate = Wire(self.port)
            try:
                duplicate.send({"type": "hello", "version": 4, "name": "RegularGuest"})
                self.assertIn("already in use", duplicate.until("error")["message"])
            finally:
                duplicate.close()
            # Repeated hello on the same guest connection must not reannounce.
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "ping", "nonce": 92})
            other.until("pong")
            self.wire.send({"type": "ping", "nonce": 93})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 93:
                    break
        finally:
            other.close()
        notice = self.wire.until("styled_chat")
        self.assertEqual((notice["from"]["name"], notice["text"], notice["style"], notice["global"]),
                         ("", join_notice_text("RegularGuest", False, "left the server"), "plain", True))

    def test_join_notice_defaults_to_the_local_colored_injection_marker(self):
        # The clientside chat-notice mod intercepts this marker and prints the
        # line locally with color code 7 (lightgray).
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            notice = self.wire.until("error")
            self.assertEqual(notice["message"],
                             "" + "7" + join_notice_text("RegularGuest", True, "joined the server"))
            self.wire.send({"type": "ping", "nonce": 94})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 94:
                    break
        finally:
            other.close()
        self.assertEqual(self.wire.until("error")["message"],
                         "" + "7" + join_notice_text("RegularGuest", False, "left the server"))

    def test_custom_greeting_for_new_and_returning_players(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SERVER_GREETING": "1",
                          "PEBBLE_GREETING_REPEAT_SECONDS": "1"}
        self.start_server()
        greeting = {"type": "styled_chat",
                    "from": {"id": "f" * 32,
                             "name": "\ue0003Enjoy your time here :)",
                             "realm": {"kind": "hall"}},
                    "text": "", "global": True, "style": "pebble"}
        fresh = Wire(self.port)
        try:
            fresh.send({"type": "hello", "version": 4, "name": "FreshGuest"})
            fresh.until("welcome")
            fresh.send({"type": "join", "realm": HALL})
            fresh.until("joined")
            fresh.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
            fresh.send({"type": "ping", "nonce": 81})
            fresh.wait_pong(81)
            self.assertEqual(fresh.until("error")["message"],
                             "\x01\x02" + "1" + "Welcome to our server!")
            self.assertEqual(fresh.until("styled_chat"), greeting)
        finally:
            fresh.close()
        deadline = time.time() + 3
        while True:
            again = Wire(self.port)
            again.send({"type": "hello", "version": 4, "name": "FreshGuest"})
            reply = again.recv()
            while reply["type"] not in ("welcome", "error"):
                reply = again.recv()
            if reply["type"] == "welcome":
                break
            again.close()
            if time.time() > deadline:
                self.fail(reply)
            time.sleep(0.05)
        try:
            again.send({"type": "join", "realm": HALL})
            again.until("joined")
            again.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
            again.send({"type": "ping", "nonce": 82})
            again.wait_pong(82)
            # A reconnect inside the window is not greeted again.
            self.assertFalse(any(m.get("type") == "styled_chat" for m in again.pending))
            self.assertFalse(any(m.get("type") == "error" for m in again.pending))
        finally:
            again.close()
        time.sleep(1.1)
        later = Wire(self.port)
        try:
            later.send({"type": "hello", "version": 4, "name": "FreshGuest"})
            later.until("welcome")
            later.send({"type": "join", "realm": HALL})
            later.until("joined")
            later.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
            later.send({"type": "ping", "nonce": 85})
            later.wait_pong(85)
            # Offline longer than the window: a new greeting.
            self.assertEqual(later.until("styled_chat"), greeting)
        finally:
            later.close()

    def test_custom_greeting_style_selects_gradient_palette(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SERVER_GREETING": "1",
                          "PEBBLE_GREETING_STYLE": "blue_cyan"}
        self.start_server()
        fresh = Wire(self.port)
        try:
            fresh.send({"type": "hello", "version": 4, "name": "StyleGuest"})
            fresh.until("welcome")
            fresh.send({"type": "join", "realm": HALL})
            fresh.until("joined")
            fresh.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
            fresh.send({"type": "ping", "nonce": 84})
            fresh.wait_pong(84)
            self.assertEqual(fresh.until("error")["message"],
                             "\x01\x02" + "1" + "Welcome to our server!")
            self.assertEqual(fresh.until("styled_chat"),
                             {"type": "styled_chat",
                              "from": {"id": "f" * 32,
                                       "name": "\ue0003Enjoy your time here :)",
                                       "realm": {"kind": "hall"}},
                              "text": "", "global": True, "style": "pebble"})
        finally:
            fresh.close()

    def test_join_notice_color_override_and_delay_window(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_JOIN_NOTICE": "lightgray",
                          "PEBBLE_JOIN_NOTICE_COLOR": "a",
                          "PEBBLE_JOIN_NOTICE_DELAY": "0.3"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            # The notice is queued during the 0.3s window; a ping pong sent now
            # arrives before it.
            self.wire.send({"type": "ping", "nonce": 71})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "error")
                if msg.get("type") == "pong" and msg.get("nonce") == 71:
                    break
            time.sleep(0.4)
            notice = self.wire.until("error")
            self.assertEqual(notice["message"],
                             "" + "a" + join_notice_text("RegularGuest", True, "joined the server"))
        finally:
            other.close()

    def test_notice_arriving_before_first_pose_is_queued(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_JOIN_NOTICE": "styled",
                          "PEBBLE_JOIN_NOTICE_DELAY": "0.3"}
        self.start_server()
        self.join(HALL)
        time.sleep(0.4)
        other = Wire(self.port)
        third = None
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            self.wire.until("styled_chat")  # OfflineTest2 joined
            third = Wire(self.port)
            third.send({"type": "hello", "version": 4, "name": "OfflineTest3"})
            third.until("welcome")
            other.send({"type": "ping", "nonce": 501})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 501:
                    break
            other.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
            other.send({"type": "ping", "nonce": 502})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 502:
                    break
            time.sleep(0.4)
            self.assertEqual(other.until("styled_chat")["text"],
                             join_notice_text("OfflineTest3", True, "joined the server"))
        finally:
            if third is not None:
                third.close()
            other.close()

    def test_hall_join_pushes_signs_and_accepts_hall_edits(self):
        self.join_edit()
        self.assertEqual(self.wire.until("signs"),
                         {"type": "signs", "realm": HALL,
                          "revision": 0, "entries": [], "next": None})
        self.wire.send({"type": "get_chests", "realm": HALL, "after": None})
        self.assertEqual(self.wire.until("chests")["type"], "chests")
        self.assertEqual(self.wire.until("signs"),
                         {"type": "signs", "realm": HALL,
                          "revision": 0, "entries": [], "next": None})
        pos = [20, 66, 20]
        sign = {"facing": 5, "mount": 0, "elevation": 0,
                "front": ["hall", "", "", ""], "back": ["", "", "", ""]}
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 0, "sign": sign})
        changed = self.wire.until("sign_changed")
        self.assertEqual(changed, {"type": "sign_changed", "realm": HALL,
                                   "by": PLAYER,
                                   "entry": {"position": pos, "revision": 1,
                                             "sign": sign}})
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 1, "sign": None})
        changed = self.wire.until("sign_changed")
        self.assertEqual(changed["entry"], {"position": pos, "revision": 2,
                                            "sign": None})

    def test_hub_signs_broadcast_persist_across_restart_and_real_hall_rejects(self):
        self.join_edit()
        first = self.wire.until("signs")
        self.assertEqual(first, {"type": "signs", "realm": HALL,
                                 "revision": 0, "entries": [], "next": None})
        # A second Hub client receives the live broadcast.
        peer = Wire(self.port)
        peer.send({"type": "hello", "version": 4, "name": "Peer"})
        peer.until("welcome")
        peer.send({"type": "join", "realm": HALL})
        peer.until("joined")
        peer.until("signs")
        pos = [21, 66, 21]
        sign = {"facing": 3, "mount": 0, "elevation": 0,
                "front": ["hub sign", "", "", ""], "back": ["", "", "", ""]}
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 0, "sign": sign})
        changed = self.wire.until("sign_changed")
        peer_changed = peer.until("sign_changed")
        expected_entry = {"position": pos, "revision": 1, "sign": sign}
        self.assertEqual(changed, {"type": "sign_changed", "realm": HALL,
                                   "by": PLAYER, "entry": expected_entry})
        self.assertEqual(peer_changed["entry"], expected_entry)
        peer.close()
        # The Hub sign survives a server restart and is pushed on the next join.
        self.stop_server()
        self.start_server()
        self.join_edit()
        replay = self.wire.until("signs")
        self.assertEqual(replay["revision"], 1)
        self.assertEqual(replay["entries"], [expected_entry])
        # Another player joining and leaving does not disturb the stored sign.
        peer = Wire(self.port)
        peer.send({"type": "hello", "version": 4, "name": "Peer"})
        peer.until("welcome")
        peer.send({"type": "join", "realm": HALL})
        peer.until("joined")
        self.assertEqual(peer.until("signs")["entries"], [expected_entry])
        peer.close()
        # A relog (close and reconnect with the same account) still gets it.
        self.wire.close()
        self.wire = Wire(self.port)
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.wire.until("welcome")
        self.join_edit()
        self.assertEqual(self.wire.until("signs")["entries"], [expected_entry])
        # The real Hall stays read-only: no sign edit is accepted there.
        self.wire.send({"type": "chat", "text": ".hall"})
        self.wire.until("joined")
        self.wire.until("signs")
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 1, "sign": sign})
        notice = rejected = None
        while notice is None or rejected is None:
            frame = self.wire.recv()
            if frame["type"] == "error" and "read-only" in (frame.get("message") or ""):
                notice = frame
            elif frame["type"] == "sign_rejected":
                rejected = frame
        self.assertTrue(notice["message"].startswith("\x01\x02"))
        self.assertIn("The real Hall is read-only.", notice["message"])
        self.assertEqual(rejected["reason"], "invalid")

    def test_hub_untracked_expected_zero_edits_and_deletes_existing_sign(self):
        """The 1602 client sends expected 0 for existing signs in the Hub.

        Revisions are not tracked for Hall-kind realms, so OUR Hub treats
        expected 0 as "unknown" (last writer wins, every player may edit signs
        there anyway) while a non-zero expected is still checked.
        """
        self.join_edit()
        self.wire.until("signs")
        pos = [23, 66, 23]
        sign = {"facing": 2, "mount": 0, "elevation": 0,
                "front": ["first", "", "", ""], "back": ["", "", "", ""]}
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 0, "sign": sign})
        self.assertEqual(self.wire.until("sign_changed")["entry"],
                         {"position": pos, "revision": 1, "sign": sign})
        edited = dict(sign, front=["second", "", "", ""])
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 0, "sign": edited})
        self.assertEqual(self.wire.until("sign_changed")["entry"],
                         {"position": pos, "revision": 2, "sign": edited})
        # A non-zero expected is still checked against the stored revision.
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 1, "sign": sign})
        rejected = self.wire.until("sign_rejected")
        self.assertEqual(rejected["reason"], "stale")
        self.assertEqual(rejected["entry"]["revision"], 2)
        # Untracked delete.
        self.wire.send({"type": "edit_sign", "realm": HALL, "position": pos,
                        "expected": 0, "sign": None})
        self.assertEqual(self.wire.until("sign_changed")["entry"],
                         {"position": pos, "revision": 3, "sign": None})

    def test_home_keeps_revision_checks_for_expected_zero(self):
        self.join(HOME)
        self.wire.send({"type": "get_signs", "realm": HOME, "after": None})
        self.wire.until("signs")
        pos = [13, 71, 13]
        sign = {"facing": 5, "mount": 2, "elevation": 0,
                "front": ["hello", "", "", ""], "back": ["", "", "", ""]}
        self.wire.send({"type": "edit_sign", "realm": HOME, "position": pos,
                        "expected": 0, "sign": sign})
        self.wire.until("sign_changed")
        self.wire.send({"type": "edit_sign", "realm": HOME, "position": pos,
                        "expected": 0, "sign": dict(sign, front=["x", "", "", ""])})
        self.assertEqual(self.wire.until("sign_rejected")["reason"], "stale")

    def test_signs_crud_sync_reject_delete_and_persist(self):
        self.join(HOME)
        self.wire.send({"type": "get_signs", "realm": HOME, "after": None})
        signs = self.wire.until("signs")
        self.assertEqual(signs, {"type": "signs", "realm": HOME,
                                 "revision": 0, "entries": [], "next": None})
        pos = [12, 71, 12]
        sign = {"facing": 5, "mount": 2, "elevation": 0,
                "front": ["hello", "", "", ""], "back": ["", "", "", ""],
                "front_size": "large", "front_bold": True}
        self.wire.send({"type": "edit_sign", "realm": HOME, "position": pos,
                        "expected": 0, "sign": sign})
        changed = self.wire.until("sign_changed")
        self.assertEqual(changed["realm"], HOME)
        self.assertEqual(changed["by"], PLAYER)
        self.assertEqual(changed["entry"], {"position": pos, "revision": 1,
                                            "sign": sign})
        self.wire.send({"type": "get_signs", "realm": HOME, "after": None})
        signs = self.wire.until("signs")
        self.assertEqual(signs["revision"], 1)
        self.assertEqual(signs["entries"], [{"position": pos, "revision": 1,
                                             "sign": sign}])

        updated = dict(sign, front=["world", "", "", ""], front_bold=False,
                       back_size="regular", back_bold=True)
        self.wire.send({"type": "edit_sign", "realm": HOME, "position": pos,
                        "expected": 1, "sign": updated})
        changed = self.wire.until("sign_changed")
        self.assertEqual(changed["entry"], {"position": pos, "revision": 2,
                                            "sign": updated})
        self.wire.send({"type": "edit_sign", "realm": HOME, "position": pos,
                        "expected": 1, "sign": sign})
        rejected = self.wire.until("sign_rejected")
        self.assertEqual(rejected["reason"], "stale")
        self.assertEqual(rejected["entry"], {"position": pos, "revision": 2,
                                             "sign": updated})
        self.wire.send({"type": "edit_sign", "realm": HOME, "position": [1, 2],
                        "expected": 0, "sign": sign})
        self.assertEqual(self.wire.until("sign_rejected")["reason"], "invalid")

        self.stop_server()
        self.start_server()
        self.join(HOME)
        self.wire.send({"type": "get_signs", "realm": HOME, "after": None})
        signs = self.wire.until("signs")
        self.assertEqual(signs["revision"], 2)
        self.assertEqual(signs["entries"], [{"position": pos, "revision": 2,
                                             "sign": updated}])

        self.wire.send({"type": "edit_sign", "realm": HOME, "position": pos,
                        "expected": 2, "sign": None})
        changed = self.wire.until("sign_changed")
        self.assertEqual(changed["entry"], {"position": pos, "revision": 3,
                                            "sign": None})
        self.wire.send({"type": "get_signs", "realm": HOME, "after": None})
        signs = self.wire.until("signs")
        self.assertEqual(signs["revision"], 3)
        self.assertEqual(signs["entries"], [])

    def test_vehicle_state_persists_across_restart(self):
        self.join(HOME)
        vehicle = {"id": 424242,
                   "state": {"kind": "cart",
                             "stack": {"id": 315, "n": 1, "data": 0},
                             "p": [1.0, 2.0, 3.0], "yaw": 0.5},
                   "held": False}
        self.wire.send({"type": "place_vehicle", "realm": HOME, "vehicle": vehicle})
        self.wire.until("vehicle_placed")
        self.wire.until("vehicle_news")
        moved_state = dict(vehicle["state"], p=[4.0, 2.0, 5.0], yaw=1.5)
        self.wire.send({"type": "move_vehicle", "realm": HOME, "id": 424242,
                        "state": moved_state})
        self.assertEqual(self.wire.until("vehicle_moved")["state"], moved_state)
        self.stop_server()
        self.start_server()
        self.join(HOME)
        self.wire.send({"type": "get_vehicles", "realm": HOME, "after": None})
        vehicles = self.wire.until("vehicles")["vehicles"]
        self.assertEqual(len(vehicles), 1)
        self.assertEqual(vehicles[0]["state"], moved_state)
        self.assertEqual(vehicles[0]["state"]["stack"], vehicle["state"]["stack"])
        self.wire.send({"type": "take_vehicle", "realm": HOME, "request": 5,
                        "id": 424242})
        self.wire.until("vehicle_news")
        taken = self.wire.until("vehicle_taken")
        self.assertEqual(taken["stack"], vehicle["state"]["stack"])
        self.stop_server()
        self.start_server()
        self.join(HOME)
        self.wire.send({"type": "get_vehicles", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("vehicles")["vehicles"], [])

    def test_boat_vehicle_kind_persists_like_cart(self):
        self.join(HOME)
        boat = {"id": 777001,
                "state": {"kind": 1, "stack": {"id": 558, "n": 1},
                          "p": [10.5, 63.88, 12.5], "yaw": 0.25}}
        self.wire.send({"type": "place_vehicle", "realm": HOME, "vehicle": boat})
        placed = self.wire.until("vehicle_placed")
        self.assertEqual((placed["realm"], placed["id"]), (HOME, 777001))
        self.assertEqual(self.wire.until("vehicle_news")["vehicles"],
                         [dict(boat, held=True)])
        self.wire.send({"type": "ride_vehicle", "realm": HOME, "id": 777001,
                        "on": True, "state": None})
        self.assertEqual(self.wire.until("vehicle_ride")["ok"], True)
        news = self.wire.until("vehicle_news")
        self.assertEqual(news["vehicles"][0]["rider"], PLAYER)
        self.wire.send({"type": "ride_vehicle", "realm": HOME, "id": 777001,
                        "on": False})
        self.assertNotIn("rider", self.wire.until("vehicle_news")["vehicles"][0])
        self.assertIsNone(self.wire.until("vehicle_moved")["state"])
        moved = dict(boat["state"], p=[10.2, 63.88, 8.5],
                     v=[-0.1, 0.0, -6.5])
        self.wire.send({"type": "move_vehicle", "realm": HOME, "id": 777001,
                        "state": moved})
        self.assertEqual(self.wire.until("vehicle_moved")["state"], moved)
        self.stop_server()
        self.start_server()
        self.join(HOME)
        self.wire.send({"type": "get_vehicles", "realm": HOME, "after": None})
        vehicles = self.wire.until("vehicles")["vehicles"]
        self.assertEqual(len(vehicles), 1)
        self.assertEqual(vehicles[0]["state"], moved)
        self.assertNotIn("rider", vehicles[0])
        self.wire.send({"type": "take_vehicle", "realm": HOME, "request": 9,
                        "id": 777001})
        self.wire.until("vehicle_news")
        self.assertEqual(self.wire.until("vehicle_taken")["stack"],
                         boat["state"]["stack"])

    def test_vehicle_rider_clears_on_realm_leave(self):
        self.join(HOME)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            vehicle = {"id": 424242,
                       "state": {"kind": 0,
                                 "stack": {"id": 315, "n": 1},
                                 "p": [1.0, 2.0, 3.0],
                                 "cell": [1, 2, 3]}}
            self.wire.send({"type": "place_vehicle", "realm": HOME, "vehicle": vehicle})
            for wire in (self.wire, other):
                wire.until("vehicle_placed")
                wire.until("vehicle_news")
            self.wire.send({"type": "ride_vehicle", "realm": HOME, "id": 424242,
                            "on": True, "state": None})
            self.assertEqual(self.wire.until("vehicle_ride")["ok"], True)
            news = self.wire.until("vehicle_news")
            self.assertEqual(news["vehicles"][0]["rider"], PLAYER)
            other.until("vehicle_news")
            self.wire.send({"type": "join", "realm": HALL})
            self.wire.until("joined")
            cleared = other.until("vehicle_news")
            self.assertEqual(len(cleared["vehicles"]), 1)
            self.assertNotIn("rider", cleared["vehicles"][0])
            other.send({"type": "get_vehicles", "realm": HOME, "after": None})
            self.assertNotIn("rider", other.until("vehicles")["vehicles"][0])
        finally:
            other.close()

    def test_vehicle_frames_relay_to_peers_and_serve_the_snapshot(self):
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other_id = other.until("welcome")["player"]["id"]
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            vehicle = {"id": 424242,
                       "state": {"kind": "cart",
                                 "stack": {"id": 315, "n": 1, "data": 0},
                                 "p": [1.0, 2.0, 3.0], "yaw": 0.5},
                       "held": False}
            other.send({"type": "place_vehicle", "realm": HALL, "vehicle": vehicle})
            for wire in (self.wire, other):
                placed = wire.until("vehicle_placed")
                self.assertEqual((placed["realm"], placed["id"],
                                  type(placed["seq"])), (HALL, 424242, int))
                news = wire.until("vehicle_news")
                self.assertEqual(news["vehicles"], [vehicle])
                self.assertEqual(news["gone"], [])
            other.send({"type": "get_vehicles", "realm": HALL, "after": None})
            self.assertEqual(other.until("vehicles")["vehicles"], [vehicle])
            moved_state = dict(vehicle["state"], p=[4.0, 2.0, 5.0], yaw=1.5)
            other.send({"type": "move_vehicle", "realm": HALL, "id": 424242,
                        "state": moved_state})
            moved = self.wire.until("vehicle_moved")
            self.assertEqual((moved["realm"], moved["id"], moved["by"], moved["state"]),
                             (HALL, 424242, other_id, moved_state))
            self.assertEqual(other.until("vehicle_moved")["state"], moved_state)
            ride_state = dict(moved_state, p=[6.0, 2.0, 7.0])
            other.send({"type": "ride_vehicle", "realm": HALL, "id": 424242,
                        "on": True, "state": ride_state})
            self.assertEqual(other.until("vehicle_ride"),
                             {"type": "vehicle_ride", "realm": HALL,
                              "id": 424242, "ok": True})
            news = self.wire.until("vehicle_news")
            self.assertEqual(news["vehicles"][0]["rider"], other_id)
            self.assertEqual(news["vehicles"][0]["state"], ride_state)
            other.until("vehicle_news")
            other.send({"type": "ride_vehicle", "realm": HALL, "id": 424242,
                        "on": False})
            news = self.wire.until("vehicle_news")
            self.assertNotIn("rider", news["vehicles"][0])
            self.assertIsNone(self.wire.until("vehicle_moved")["state"])
            other.until("vehicle_news")
            other.until("vehicle_moved")
            other.send({"type": "get_vehicles", "realm": HALL, "after": None})
            stored = other.until("vehicles")["vehicles"][0]
            self.assertEqual(stored["state"], ride_state)
            other.send({"type": "take_vehicle", "realm": HALL, "request": 77,
                        "id": 424242})
            news = self.wire.until("vehicle_news")
            self.assertEqual((news["vehicles"], news["gone"]), ([], [424242]))
            other.until("vehicle_news")
            taken = other.until("vehicle_taken")
            self.assertEqual((taken["realm"], taken["request"], taken["id"],
                              taken["stack"], type(taken["seq"])),
                             (HALL, 77, 424242, vehicle["state"]["stack"], int))
            other.send({"type": "get_vehicles", "realm": HALL, "after": None})
            self.assertEqual(other.until("vehicles")["vehicles"], [])
        finally:
            other.close()

    def test_reconnect_within_grace_suppresses_server_leave_and_rejoin(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_NOTICE_GRACE_SECONDS": "0.7", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            self.assertEqual(self.wire.until("styled_chat")["text"],
                         join_notice_text("RegularGuest", True, "joined the server"))
            other.close()
            while len(self.wire.until("roster")["players"]) != 1:
                pass
            other = Wire(self.port)
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            self.wire.send({"type": "ping", "nonce": 94})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 94:
                    break
        finally:
            other.close()
        self.assertEqual(self.wire.until("styled_chat")["text"],
                         join_notice_text("RegularGuest", False, "left the server"))

    def test_realm_join_sends_no_extra_world_entry_notice(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            self.wire.until("styled_chat")  # "RegularGuest joined the server"
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.wire.send({"type": "ping", "nonce": 95})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 95:
                    break
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "ping", "nonce": 96})
            other.until("pong")
            self.wire.send({"type": "ping", "nonce": 97})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                if msg.get("type") == "pong" and msg.get("nonce") == 97:
                    break
        finally:
            other.close()

    def test_configured_admin_style_and_operator_are_separate(self):
        style = self.wire.until("name_styles")
        self.assertIn({"id": PLAYER, "style": "pebble"}, style["players"])
        self.assertTrue(self.wire.until("operator")["op"])
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            ident = other.until("welcome")["player"]["id"]
            styles = other.until("name_styles")
            self.assertIn({"id": ident, "style": "pebble"}, styles["players"])
            self.assertFalse(other.until("operator")["op"])
            other.send({"type": "set_game_mode", "mode": "creative"})
            self.assertEqual(other.until("game_mode")["mode"], "creative")
            other.send({"type": "chat", "text": "/gamemode survival"})
            self.assertEqual(other.until("game_mode")["mode"], "survival")
            other.send({"type": "chat", "text": "/creative"})
            self.assertEqual(other.until("game_mode")["mode"], "creative")
            for invalid in (None, True, 5, "invalid", []):
                other.send({"type": "set_game_mode", "mode": invalid})
                self.assertIn("survival", other.until("error")["message"])
            other.send({"type": "chat", "text": "/op"})
            self.assertFalse(other.until("operator")["op"])
        finally:
            other.close()

    def test_supporter_admin_grant_sends_frames_and_persists(self):
        self.join(HALL)
        self.wire.send({"type": "chat", "text": ".supporter Test supporter"})
        frames = []
        while True:
            frame = self.wire.recv()
            if frame["type"] == "error":
                self.assertIn("Gave supporter supporter to Test", frame["message"])
                break
            frames.append(frame)
        # The only supporter frames the 2103 client accepts: supporter_reward
        # (sets the client's supporter state) and a valid TierCape value. No
        # tier_cape for the gold membership (TierCape is early_days/pebble)
        # and no shop_grants (an unresolved grant drops the connection).
        self.assertTrue(any(f["type"] == "supporter_reward" for f in frames), frames)
        self.assertFalse(any(f["type"] == "tier_cape" for f in frames), frames)
        self.assertFalse(any(f["type"] == "shop_grants" for f in frames), frames)
        stored = json.loads((Path(self.tmp.name) / "supporters.json").read_text(encoding="utf-8"))
        self.assertEqual(stored[PLAYER]["tier"], "supporter")

        # A reconnect replays the same presentation frames.
        self.wire.send({"type": "join", "realm": HALL})
        self.wire.send({"type": "ping", "nonce": 0x53555050})
        frames = []
        while True:
            frame = self.wire.recv()
            if frame["type"] == "pong" and frame.get("nonce") == 0x53555050:
                break
            frames.append(frame)
        self.assertTrue(any(f["type"] == "supporter_reward" for f in frames), frames)

        # The tier capes carry the only valid TierCape values.
        self.wire.send({"type": "chat", "text": ".supporter Test early_days"})
        frames = []
        while True:
            frame = self.wire.recv()
            if frame["type"] == "error":
                self.assertIn("Gave early_days supporter to Test", frame["message"])
                break
            frames.append(frame)
        self.assertTrue(any(f["type"] == "tier_cape" and f.get("cape") == "early_days"
                            for f in frames), frames)
        self.assertFalse(any(f["type"] == "shop_grants" for f in frames), frames)

        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "chat", "text": ".supporter Test all"})
            self.assertIn("admin-only", other.until("error")["message"])
        finally:
            other.close()

        self.wire.send({"type": "chat", "text": ".supporter off Test"})
        self.assertIn("Supporter off for Test", self.reply())
        stored = json.loads((Path(self.tmp.name) / "supporters.json").read_text(encoding="utf-8"))
        self.assertNotIn(PLAYER, stored)

    def test_pebble_style_does_not_grant_operator(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_PEBBLE_STYLE_USERS": "regularguest"}
        self.start_server()
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            ident = other.until("welcome")["player"]["id"]
            styles = other.until("name_styles")
            self.assertIn({"id": ident, "style": "pebble"}, styles["players"])
            self.assertFalse(other.until("operator")["op"])
            other.send({"type": "set_game_mode", "mode": "creative"})
            self.assertEqual(other.until("game_mode")["mode"], "creative")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "channel_chat", "text": "style test", "global": True})
            self.assertEqual(self.chat_line(other),
                             "§eRegularGuest §8>> §fstyle test")
        finally:
            other.close()

    def test_overhead_styles_are_relative_to_viewer(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other_id = other.until("welcome")["player"]["id"]
            while True:
                styles = self.wire.until("name_styles")["players"]
                if len(styles) == 2:
                    break
            self.assertEqual({p["id"]: p["style"] for p in styles},
                             {PLAYER: "pebble", other_id: "gold"})
            styles = other.until("name_styles")["players"]
            self.assertEqual({p["id"]: p["style"] for p in styles},
                             {PLAYER: "gold", other_id: "pebble"})
        finally:
            other.close()

    def test_admin_game_mode_command_aliases_persist(self):
        self.join(HALL)
        for command, expected in (("/survival", "survival"), ("/creative", "creative"),
                                  ("/gm 2", "spectator"), ("/gamemode creative", "creative")):
            self.wire.send({"type": "chat", "text": command})
            self.assertEqual(self.wire.until("game_mode")["mode"], expected)
        self.stop_server()
        self.start_server()
        self.join(HALL)
        self.wire.send({"type": "ping", "nonce": 77})
        while True:
            msg = self.wire.recv()
            self.assertNotEqual(msg.get("type"), "game_mode")
            if msg.get("type") == "pong" and msg.get("nonce") == 77:
                break
        saved = json.loads((Path(self.tmp.name) / "player.json")
                           .read_text(encoding="utf-8"))
        self.assertEqual(saved["mode"], "creative")

    def test_dot_gamemode_aliases_after_slash_prefix_rewrite(self):
        self.join(HALL)
        for command, expected in ((".gamemode 2", "spectator"),
                                  (".gm 1", "creative"),
                                  (".gamemode survival", "survival"),
                                  (".creative", "creative"),
                                  (".survival", "survival"),
                                  (".spectator", "spectator")):
            with self.subTest(command=command):
                self.wire.send({"type": "channel_chat", "text": command,
                                "global": True})
                self.assertEqual(self.wire.until("game_mode")["mode"], expected)

    def test_fresh_session_dot_c_enters_creative(self):
        self.join(HALL)
        for expected in ("creative", "survival", "creative"):
            self.wire.send({"type": "channel_chat", "text": ".c", "global": True})
            self.assertEqual(self.wire.until("game_mode")["mode"], expected)
        saved = json.loads((Path(self.tmp.name) / "player.json")
                           .read_text(encoding="utf-8"))
        self.assertEqual(saved["mode"], "creative")
        self.wire.close()
        for _ in range(50):
            wire = Wire(self.port)
            wire.send({"type": "hello", "version": 4, "name": "Test"})
            try:
                msg = wire.recv()
            except (EOFError, OSError):
                wire.close()
                time.sleep(.1)
                continue
            if msg.get("type") == "welcome":
                self.wire = wire
                break
            wire.close()
            time.sleep(.1)
        else:
            self.fail("could not reconnect")
        self.join(HALL)
        self.assertFalse([m for m in self.wire.pending if m.get("type") == "game_mode"])
        self.wire.send({"type": "ping", "nonce": 78})
        while True:
            msg = self.wire.recv()
            self.assertNotEqual(msg.get("type"), "game_mode")
            if msg.get("type") == "pong" and msg.get("nonce") == 78:
                break
        for expected in ("creative", "survival"):
            self.wire.send({"type": "channel_chat", "text": ".c", "global": True})
            self.assertEqual(self.wire.until("game_mode")["mode"], expected)

    def test_game_mode_numbers_and_names_agree(self):
        """The client's own numbering: 0 survival, 1 creative, 2 spectator."""
        self.join(HALL)
        for command, expected in (
                ("/gamemode 0", "survival"), ("/gamemode survival", "survival"),
                ("/gamemode 1", "creative"), ("/gamemode creative", "creative"),
                ("/gamemode 2", "spectator"), ("/gamemode spectator", "spectator"),
                (".gamemode 0", "survival"), (".gamemode 1", "creative"),
                (".gamemode 2", "spectator"), (".gm 0", "survival"),
                (".gm 1", "creative"), (".gm 2", "spectator")):
            with self.subTest(command=command):
                if command.startswith("."):
                    self.wire.send({"type": "channel_chat", "text": command,
                                    "global": True})
                else:
                    self.wire.send({"type": "chat", "text": command})
                self.assertEqual(self.wire.until("game_mode")["mode"], expected)

    def test_gamemode_name_and_number_frames_are_identical(self):
        self.join(HALL)
        frames = {}
        for command, kind in (("/gamemode 1", "chat"),
                              (".gamemode creative", "channel_chat"),
                              ("/gamemode 0", "chat"),
                              (".gamemode survival", "channel_chat"),
                              ("/gamemode 2", "chat"),
                              (".gamemode spectator", "channel_chat")):
            payload = {"type": kind, "text": command}
            if kind == "channel_chat":
                payload["global"] = True
            self.wire.send(payload)
            frames[command] = self.wire.until("game_mode")
        for pair in (("/gamemode 1", ".gamemode creative"),
                     ("/gamemode 0", ".gamemode survival"),
                     ("/gamemode 2", ".gamemode spectator")):
            self.assertEqual(frames[pair[0]], frames[pair[1]], pair)

    def test_set_game_mode_accepts_numbers_and_names(self):
        self.join(HALL)
        for value, expected in ((0, "survival"), ("survival", "survival"),
                                (1, "creative"), ("creative", "creative"),
                                (2, "spectator"), ("spectator", "spectator")):
            with self.subTest(value=value):
                self.wire.send({"type": "set_game_mode", "mode": value})
                self.assertEqual(self.wire.until("game_mode")["mode"], expected)

    def test_non_admin_mode_change_persists_only_for_self(self):
        self.join(HALL)
        original = json.loads((Path(self.tmp.name) / "player.json")
                              .read_text(encoding="utf-8")).get("mode", "creative")
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other_id = other.until("welcome")["player"]["id"]
            self.assertFalse(other.until("operator")["op"])
            other.send({"type": "set_game_mode", "mode": "spectator", "player": PLAYER})
            self.assertEqual(other.until("game_mode")["mode"], "spectator")
        finally:
            other.close()
        self.stop_server()
        self.start_server()
        self.join(HALL)
        self.wire.send({"type": "ping", "nonce": 78})
        while True:
            msg = self.wire.recv()
            self.assertNotEqual(msg.get("type"), "game_mode")
            if msg.get("type") == "pong" and msg.get("nonce") == 78:
                break
        self.assertEqual(json.loads((Path(self.tmp.name) / "player.json")
                                    .read_text(encoding="utf-8")).get("mode", "creative"),
                         original)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "ping", "nonce": 79})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "game_mode")
                if msg.get("type") == "pong" and msg.get("nonce") == 79:
                    break
            self.assertEqual(json.loads((Path(self.tmp.name) / f"player-{other_id}.json")
                                        .read_text(encoding="utf-8"))["mode"], "spectator")
        finally:
            other.close()

    def test_global_chat_reaches_peers_and_world_chat_stays_in_realm(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        other = Wire(self.port)
        try:
            self.join(HALL)
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            self.assertEqual(self.wire.until("styled_chat")["text"],
                             join_notice_text("OfflineTest2", True, "joined the server"))
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.wire.send({"type": "channel_chat", "text": "hello global", "global": True, "look": 123})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fhello global")
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fhello global")
            self.wire.send({"type": "chat", "text": "/global explicit global"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fexplicit global")
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fexplicit global")
            self.wire.send({"type": "chat", "text": "/world explicit world"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fexplicit world")
            self.wire.send({"type": "chat", "text": "untagged world chat"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §funtagged world chat")
            self.wire.send({"type": "channel_chat", "text": ".world dot world chat",
                            "global": True})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fdot world chat")
            self.wire.send({"type": "channel_chat", "text": "hall only", "global": False, "look": 123})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fhall only")
            other.send({"type": "ping", "nonce": 81})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "error")
                if msg.get("type") == "pong" and msg.get("nonce") == 81:
                    break
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            self.wire.send({"type": "channel_chat", "text": "same realm", "global": False, "look": 123})
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fsame realm")
            self.wire.send({"type": "ping", "nonce": 80})
            self.wire.until("pong")
            self.wire.send({"type": "channel_chat", "text": "private", "global": False,
                            "friends": True, "look": 123})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fprivate")
            self.wire.send({"type": "ping", "nonce": 83})
            self.wire.until("pong")
            other.send({"type": "ping", "nonce": 82})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "error")
                if msg.get("type") == "pong" and msg.get("nonce") == 82:
                    break
        finally:
            other.close()

    def test_dot_channel_commands_route_world_global_and_friends(self):
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".world dot world",
                        "global": True})
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §fdot world")
        self.wire.send({"type": "channel_chat", "text": ".global dot global",
                        "global": False})
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §fdot global")
        self.wire.send({"type": "channel_chat", "text": ".friends dot friends",
                        "global": True})
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §fdot friends")

    def test_dot_channel_commands_in_real_wire_form(self):
        # The clientside slash-prefix mod rewrites `/x` to `.x` on submit, so
        # real players' commands arrive with a dot in a channel_chat frame.
        self.join(HALL)
        wire_form = {"type": "channel_chat", "global": True, "look": 111288641}
        self.wire.send(dict(wire_form, text=".trade hello"))
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Trade] hello")
        self.wire.send(dict(wire_form, text=".help x"))
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Help] x")
        self.wire.send(dict(wire_form, text=".leave trade"))
        self.assertEqual(self.reply(), "Left trade.")
        self.wire.send(dict(wire_form, text=".join trade"))
        self.assertEqual(self.reply(), "Joined trade.")
        self.wire.send(dict(wire_form, text=".leave trade"))
        self.assertEqual(self.reply(), "Left trade.")
        self.wire.send(dict(wire_form, text=".join nosuchchannel"))
        self.assertEqual(self.reply(), "Unknown realm: nosuchchannel")
        self.wire.send(dict(wire_form, text=".channel local"))
        self.assertEqual(self.reply(), "Speaking channel set to local.")
        self.wire.send(dict(wire_form, text=".channels"))
        channels = self.reply()
        self.assertTrue(channels.startswith("Channels: "), channels)
        self.assertIn("trade", channels)
        self.assertIn("staff", channels)
        self.wire.send(dict(wire_form, text=".chlist"))
        self.assertTrue(self.reply().startswith("Channels: "))
        self.wire.send(dict(wire_form, text=".zzz x"))
        self.assertEqual(self.reply(), "unknown cheat command: .zzz")
        self.wire.send(dict(wire_form, text=".home"))
        self.assertEqual(self.wire.until("joined")["realm"], HOME)
        self.assertEqual(self.reply(), "Joining Home")
        self.wire.send(dict(wire_form, text=".hub"))
        self.assertEqual(self.wire.until("joined")["realm"], HALL)
        self.assertEqual(self.reply(), "Joining the Hub")

    def test_slash_channel_commands_still_work(self):
        self.join(HALL)
        wire_form = {"type": "channel_chat", "global": True, "look": 111288641}
        self.wire.send(dict(wire_form, text="/trade hello"))
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Trade] hello")
        self.wire.send(dict(wire_form, text="/help x"))
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Help] x")
        self.wire.send(dict(wire_form, text="/local y"))
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §fy")
        self.wire.send(dict(wire_form, text="/staff admin line"))
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Staff] admin line")
        self.wire.send(dict(wire_form, text="/leave trade"))
        self.assertEqual(self.reply(), "Left trade.")
        self.wire.send(dict(wire_form, text="/join trade"))
        self.assertEqual(self.reply(), "Joined trade.")
        self.wire.send(dict(wire_form, text="/channel local"))
        self.assertEqual(self.reply(), "Speaking channel set to local.")
        self.wire.send(dict(wire_form, text="/channels"))
        self.assertTrue(self.reply().startswith("Channels: "))
        self.wire.send(dict(wire_form, text="/chlist"))
        self.assertTrue(self.reply().startswith("Channels: "))
        self.wire.send(dict(wire_form, text="/join nosuchchannel"))
        self.assertEqual(self.reply(),
                         "Unknown channel 'nosuchchannel'. Use /channels.")

    def test_staff_command_refused_for_non_admin_in_both_forms(self):
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "ping", "nonce": 311})
            other.until("pong")
            for text in (".staff x", "/staff x"):
                other.send({"type": "channel_chat", "text": text,
                            "global": True, "look": 111288641})
                self.assertEqual(self.reply(other), "That channel is admin-only.")
        finally:
            other.close()

    def test_untagged_chat_feature_commands_accept_both_forms(self):
        self.join(HALL)
        self.wire.send({"type": "chat", "text": ".trade untagged"})
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Trade] untagged")
        self.wire.send({"type": "chat", "text": "/trade slashed"})
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §f[Trade] slashed")
        self.wire.send({"type": "chat", "text": ".leave trade"})
        self.assertEqual(self.reply(), "Left trade.")
        self.wire.send({"type": "chat", "text": "/join trade"})
        self.assertEqual(self.reply(), "Joined trade.")
        self.wire.send({"type": "chat", "text": ".join nosuchchannel"})
        self.assertEqual(self.reply(), "Unknown realm: nosuchchannel")
        self.wire.send({"type": "chat", "text": ".zzz x"})
        self.assertEqual(self.reply(), "unknown cheat command: .zzz")

    def test_untagged_chat_global_requires_explicit_opt_in(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_UNTAGGED_CHAT": "global", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            self.assertEqual(self.wire.until("styled_chat")["text"],
                             join_notice_text("OfflineTest2", True, "joined the server"))
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.wire.send({"type": "chat", "text": "fallback global"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §ffallback global")
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §ffallback global")
            self.wire.send({"type": "channel_chat", "text": "private", "global": False,
                            "friends": True})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fprivate")
            self.wire.send({"type": "ping", "nonce": 85})
            self.wire.until("pong")
            other.send({"type": "ping", "nonce": 84})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "error")
                if msg.get("type") == "pong" and msg.get("nonce") == 84:
                    break
        finally:
            other.close()

    def test_tagged_friend_chat_reaches_only_accepted_friends_across_realms(self):
        self.join(HALL)
        clients = []
        try:
            for name, realm in (("OfflineTest2", HOME), ("RegularGuest", HALL)):
                wire = Wire(self.port)
                clients.append(wire)
                wire.send({"type": "hello", "version": 4, "name": name})
                ident = wire.until("welcome")["player"]["id"]
                wire.send({"type": "join", "realm": realm})
                wire.until("joined")
                wire.send({"type": "ping", "nonce": 201})
                wire.until("pong")
                if name == "OfflineTest2":
                    friend_id = ident
            self.wire.send({"type": "ping", "nonce": 202})
            self.wire.until("pong")
            for wire in clients:
                wire.send({"type": "ping", "nonce": 207})
                wire.until("pong")
            self.wire.send({"type": "friend_invite", "player": friend_id})
            self.assertEqual(clients[0].until("friend_invite")["from"]["id"], PLAYER)
            clients[0].send({"type": "friend_accept", "player": PLAYER})
            self.assertEqual(clients[0].until("friend_added")["player"]["id"], PLAYER)
            self.assertEqual(self.wire.until("friend_added")["player"]["id"], friend_id)
            self.wire.send({"type": "channel_chat", "text": "friends secret", "global": False,
                            "friends": True})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §ffriends secret")
            self.wire.send({"type": "ping", "nonce": 203})
            self.wire.until("pong")
            self.assertEqual(self.chat_line(clients[0]),
                             "§eTest §8>> §ffriends secret")
            clients[1].send({"type": "ping", "nonce": 204})
            while True:
                message = clients[1].recv()
                self.assertNotEqual(message.get("type"), "error")
                if message.get("type") == "pong" and message.get("nonce") == 204:
                    break
            self.wire.send({"type": "chat", "text": "/friends explicit private"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fexplicit private")
            self.assertEqual(self.chat_line(clients[0]),
                             "§eTest §8>> §fexplicit private")
            clients[1].send({"type": "ping", "nonce": 208})
            while True:
                message = clients[1].recv()
                self.assertNotEqual(message.get("type"), "error")
                if message.get("type") == "pong" and message.get("nonce") == 208:
                    break
            self.wire.send({"type": "friend_remove", "player": friend_id})
            self.assertEqual(self.wire.until("friend_removed")["player"], friend_id)
            self.assertEqual(clients[0].until("friend_removed")["player"], PLAYER)
            self.wire.send({"type": "channel_chat", "text": "after removal", "global": True,
                            "friends": True})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fafter removal")
            self.wire.send({"type": "ping", "nonce": 205})
            self.wire.until("pong")
            for client in clients:
                client.send({"type": "ping", "nonce": 206})
                while True:
                    message = client.recv()
                    self.assertNotEqual(message.get("type"), "error")
                    if message.get("type") == "pong" and message.get("nonce") == 206:
                        break
        finally:
            for client in clients:
                client.close()

    def test_friend_chat_fails_closed_when_friend_database_is_unavailable(self):
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            for wire in (self.wire, other):
                wire.send({"type": "ping", "nonce": 208})
                wire.until("pong")
            db = sqlite3.connect(str(Path(self.tmp.name) / "friends.sqlite3"))
            try:
                with db:
                    db.execute("DROP TABLE friendships")
            finally:
                db.close()
            self.wire.send({"type": "channel_chat", "text": "must stay private", "global": True,
                            "friends": True})
            self.assertIn("unavailable", self.wire.until("error")["message"])
            self.wire.send({"type": "chat", "text": "/friends must stay private too"})
            self.assertIn("unavailable", self.wire.until("error")["message"])
            other.send({"type": "ping", "nonce": 209})
            while True:
                message = other.recv()
                self.assertNotEqual(message.get("type"), "error")
                if message.get("type") == "pong" and message.get("nonce") == 209:
                    break
        finally:
            other.close()

    def test_friend_chat_relationship_survives_server_restart(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            friend_id = other.until("welcome")["player"]["id"]
            store = FriendStore(str(Path(self.tmp.name) / "friends.sqlite3"))
            store.invite(PLAYER, friend_id)
            store.accept(PLAYER, friend_id)
        finally:
            other.close()
        self.stop_server()
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            self.assertEqual(other.until("welcome")["player"]["id"], friend_id)
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.wire.send({"type": "ping", "nonce": 210})
            self.wire.until("pong")
            other.send({"type": "ping", "nonce": 211})
            other.until("pong")
            self.wire.send({"type": "channel_chat", "text": "after restart", "global": False,
                            "friends": True})
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fafter restart")
        finally:
            other.close()

    def test_fallback_chat_uses_known_client_appearance(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_UNTAGGED_CHAT": "global", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            self.wire.until("styled_chat")
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.wire.send({"type": "outfit", "outfit": {"look": 123456}})
            self.wire.send({"type": "chat", "text": "with avatar"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fwith avatar")
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fwith avatar")
            self.wire.send({"type": "publish_head_look", "look": 42})
            self.wire.send({"type": "publish_head_look", "look": True})
            self.wire.send({"type": "chat", "text": "updated avatar"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fupdated avatar")
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fupdated avatar")
        finally:
            other.close()

    def test_chat_appearance_persists_per_player_without_guessing(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_UNTAGGED_CHAT": "global", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            friend_id = other.until("welcome")["player"]["id"]
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            for wire in (self.wire, other):
                wire.send({"type": "ping", "nonce": 309})
                wire.until("pong")
            other.send({"type": "chat", "text": "unknown look"})
            self.assertEqual(self.chat_line(self.wire),
                             "§eRegularGuest §8>> §funknown look")
            self.assertEqual(self.chat_line(other),
                             "§eRegularGuest §8>> §funknown look")
            self.wire.send({"type": "channel_chat", "text": "own look", "global": True, "look": 0})
            self.assertEqual(self.chat_line(self.wire),
                             "§eTest §8>> §fown look")
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §fown look")
            other.send({"type": "publish_head_look", "look": 4321})
            other.send({"type": "ping", "nonce": 310})
            other.until("pong")
        finally:
            other.close()
        self.stop_server()
        self.start_server()
        self.join(HALL)
        self.wire.send({"type": "chat", "text": "stored look"})
        self.assertEqual(self.chat_line(self.wire),
                         "§eTest §8>> §fstored look")
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            self.assertEqual(other.until("welcome")["player"]["id"], friend_id)
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            self.wire.send({"type": "ping", "nonce": 311})
            self.wire.until("pong")
            other.send({"type": "chat", "text": "other look"})
            self.assertEqual(self.chat_line(other),
                             "§eRegularGuest §8>> §fother look")
            self.assertEqual(self.chat_line(self.wire),
                             "§eRegularGuest §8>> §fother look")
        finally:
            other.close()

    def test_player_head_look_uses_only_published_values_and_persists(self):
        self.join(HALL)
        unknown = "f" * 32
        def lookup(owner):
            self.wire.send({"type": "get_player_head_look", "owner": owner})
            return self.wire.until("player_head_look")
        self.assertEqual(lookup(unknown), {"type": "player_head_look", "owner": unknown, "look": None})
        self.wire.send({"type": "channel_chat", "text": "reported but not published", "global": True, "look": 123})
        self.chat_line(self.wire)
        self.assertIsNone(lookup(PLAYER)["look"])
        self.wire.send({"type": "publish_head_look", "look": 0})
        self.assertEqual(lookup(PLAYER)["look"], 0)
        self.wire.send({"type": "outfit", "outfit": {"look": 456}})
        self.assertEqual(lookup(PLAYER)["look"], 0)
        self.wire.send({"type": "publish_head_look", "look": True})
        self.assertEqual(lookup(PLAYER)["look"], 0)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other_id = other.until("welcome")["player"]["id"]
            other.send({"type": "publish_head_look", "owner": PLAYER, "look": 987})
            other.send({"type": "ping", "nonce": 315})
            other.until("pong")
            self.assertEqual(lookup(other_id)["look"], 987)
            self.assertEqual(lookup(PLAYER)["look"], 0)
        finally:
            other.close()
        self.wire.send({"type": "get_player_head_look", "owner": "../not-an-id"})
        self.assertIn("Invalid", self.wire.until("error")["message"])
        self.stop_server()
        self.start_server()
        self.assertEqual(lookup(PLAYER)["look"], 0)
        self.assertEqual(lookup(other_id)["look"], 987)
        self.assertIsNone(lookup(unknown)["look"])

    def test_captured_outfit_is_relayed_and_sent_to_late_joiners(self):
        self.join(HALL)
        self.wire.send({"type": "ping", "nonce": 312})
        self.wire.until("pong")
        other = Wire(self.port)
        late = None
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.until("outfits")
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            other.until("outfits")
            outfit = {"look": 9876, "held": {"id": 3, "data": 17},
                      "armor": [{}, {"id": 4, "mat": 5}, {}, {}], "left": True}
            self.wire.send({"type": "outfit", "id": "f" * 32, "outfit": outfit})
            update = other.until("outfits")
            self.assertEqual(update["players"], [{"id": PLAYER, "outfit": outfit}])
            self.wire.send({"type": "channel_chat", "text": "outfit look", "global": True})
            self.assertEqual(self.chat_line(other),
                             "§eTest §8>> §foutfit look")
            self.wire.send({"type": "outfit", "outfit": {"look": True}})
            self.wire.send({"type": "outfit", "outfit": {"look": 2, "held": {"id": 2**16}}})
            self.wire.send({"type": "ping", "nonce": 313})
            self.wire.until("pong")
            other.send({"type": "ping", "nonce": 314})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg["type"], "outfits")
                if msg["type"] == "pong" and msg["nonce"] == 314:
                    break
            late = Wire(self.port)
            late.send({"type": "hello", "version": 4, "name": "LateGuest"})
            late.until("welcome")
            self.assertEqual(late.until("outfits")["players"], [{"id": PLAYER, "outfit": outfit}])
        finally:
            other.close()
            if late:
                late.close()

    def test_loopback_admin_api_auth_and_message_variants(self):
        self.stop_server()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            api_port = sock.getsockname()[1]
        token = "synthetic-test-token-" + "a" * 32
        token_file = Path(self.tmp.name) / "admin-token.txt"
        token_file.write_text(token, encoding="utf-8")
        self.extra_env = {"PEBBLE_ADMIN_API_PORT": str(api_port),
                          "PEBBLE_ADMIN_API_TOKEN_FILE": str(token_file)}
        self.start_server()
        self.join(HALL)

        def request(method, path, body=None, headers=None):
            conn = http.client.HTTPConnection("127.0.0.1", api_port, timeout=3)
            try:
                conn.request(method, path, body, headers or {})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()

        auth = {"Authorization": "Bearer " + token}
        self.assertEqual(request("GET", "/v1/status")[0], 401)
        self.assertEqual(request("GET", "/v1/status", headers={**auth, "Origin": "https://example.invalid"})[0], 403)
        status, payload = request("GET", "/v1/status", headers=auth)
        self.assertEqual((status, payload["players"], payload["online"]),
                         (200, ["Test"], 1))
        for path in ("/v1/online", "/api/online"):
            status, payload = request("GET", path, headers=auth)
            self.assertEqual(status, 200)
            self.assertEqual(payload["online"],
                             [{"name": "Test", "style": "pebble"}])
            self.assertEqual(payload["counts"],
                             {"online": 1, "guests": 0, "bots": 0})
            self.assertIn("users", payload)
            self.assertIn("active", payload)
            self.assertIn("latest", payload)
        status, payload = request("POST", "/v1/chat", json.dumps({"text": "server notice"}), auth)
        self.assertEqual((status, payload["sent"], payload["rendering_verified"]), (200, 1, False))
        self.assertEqual(self.wire.until("error")["message"], "server notice")
        status, payload = request("POST", "/v1/chat", json.dumps({"text": "visible chat", "kind": "chat"}), auth)
        msg = self.wire.until("styled_chat")
        self.assertEqual((status, payload["sent"], msg["from"]["name"], msg["style"]), (200, 1, "", "plain"))
        style_sentinels = {"blue_cyan": "\ue0003", "sunset": "\ue0004",
                           "emerald": "\ue0005", "red_gold": "\ue0006"}
        for style in ("gold", "pebble", *style_sentinels):
            status, payload = request("POST", "/v1/chat", json.dumps({"text": "style test", "kind": "chat", "style": style}), auth)
            msg = self.wire.until("styled_chat")
            wire_style = "pebble" if style in ("pebble", *style_sentinels) else style
            wire_name = style_sentinels.get(style, "")
            self.assertEqual((status, payload["sent"], msg["from"]["name"], msg["style"]),
                             (200, 1, wire_name, wire_style))
        status, payload = request("POST", "/v1/chat", json.dumps({
            "text": "", "kind": "chat", "style": "blue_cyan",
            "from_name": "Enjoy your time here :)"}), auth)
        msg = self.wire.until("styled_chat")
        self.assertEqual((status, payload["sent"], msg["text"], msg["style"],
                          msg["from"]["name"]),
                         (200, 1, "", "pebble", "\ue0003Enjoy your time here :)"))
        self.assertEqual(request("POST", "/v1/chat", json.dumps({"text": "", "kind": "notice"}), auth)[0], 400)
        self.assertEqual(request("POST", "/v1/chat", json.dumps({"text": "test", "kind": "chat", "style": "red"}), auth)[0], 400)
        self.assertEqual(request("POST", "/v1/chat", json.dumps({"text": "test", "kind": "senderless"}), auth)[0], 400)
        status, payload = request("POST", "/v1/chat", json.dumps({"text": "test", "kind": "senderless", "player": "Test"}), auth)
        msg = self.wire.until("styled_chat")
        self.assertEqual((status, payload["sent"], "from" in msg), (200, 1, False))

    def test_realm_clock_mob_frames_and_authority_handoff(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SYNC_SIM": "1", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        # The Hub has no client authority: no player is named and every client
        # follows the server-authored clock.
        self.assertEqual(self.wire.until("mob_roles")["authority"], "")
        join_clock = self.wire.until("clock")
        self.assertFalse(join_clock["lead"])
        self.assertTrue(join_clock["snap"])
        self.assertIsInstance(join_clock["clock"], dict)
        clock = {"time": 100.5, "sky": 0, "left": 4.0, "spell": False, "spell_left": 0.0}
        self.wire.send({"type": "clock", "clock": clock})
        self.wire.send({"type": "ping", "nonce": 119})
        self.assertEqual(self.wire.until("pong")["nonce"], 119)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other_id = other.until("welcome")["player"]["id"]
            self.wire.until("styled_chat")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            roles = other.until("mob_roles")
            self.assertEqual((roles["authority"], set(roles["peers"])), ("", {PLAYER, other_id}))
            follower_clock = other.until("clock")
            self.assertEqual((follower_clock["lead"], follower_clock["snap"]), (False, True))
            self.assertIsInstance(follower_clock["clock"], dict)
            self.wire.until("mob_roles")
            # A Hub client's clock and mob_frame are not relayed: the server
            # owns the Hub's clock and creatures.
            other.send({"type": "clock", "clock": dict(clock, time=999.0)})
            other.send({"type": "mob_frame", "frame": {"t": 99, "town": True}})
            self.wire.send({"type": "ping", "nonce": 120})
            while True:
                msg = self.wire.recv()
                self.assertNotIn(msg.get("type"), ("mob_frame",))
                if msg.get("type") == "clock":
                    self.assertNotEqual(msg["clock"]["time"], 999.0)
                if msg.get("type") == "pong" and msg.get("nonce") == 120:
                    break
            hit = {"i": 1, "damage": 2, "from": [1.0, 2.0, 3.0]}
            other.send({"type": "mob_hit", "hit": hit})
            hit_msg = self.wire.until("mob_hit")
            self.assertEqual((hit_msg["realm"], hit_msg["by"], hit_msg["hit"]), (HALL, other_id, hit))
            # A hit on a Hub potling id is dropped (the potlings are invulnerable).
            other.send({"type": "mob_hit",
                        "hit": {"i": 0x70000A01, "damage": 2, "from": [1.0, 2.0, 3.0]}})
            self.wire.send({"type": "ping", "nonce": 122})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "mob_hit")
                if msg.get("type") == "pong" and msg.get("nonce") == 122:
                    break
            # Leaving the Hub never hands authority to the remaining player.
            self.join(HOME)
            self.assertEqual(other.until("mob_roles")["authority"], "")
            remaining_clock = other.until("clock")
            self.assertFalse(remaining_clock["lead"])
            # Outside the Hub the relay is unchanged: both join Home and the
            # single authority's frame is relayed.
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            other.send({"type": "ping", "nonce": 121})
            while True:
                msg = other.recv()
                if msg.get("type") == "pong" and msg.get("nonce") == 121:
                    break
            self.wire.send({"type": "mob_frame", "frame": {
                "t": 3, "full": True, "town": True, "folk": "Rk9MSw==",
                "shops": [{"p": [1, 2, 3], "k": 6}]}})
            home_frame = other.until("mob_frame")
            self.assertEqual(home_frame["frame"]["folk"], "Rk9MSw==")
            self.assertEqual(home_frame["frame"]["shops"], [{"p": [1, 2, 3], "k": 6}])
            self.assertIs(home_frame["frame"]["full"], True)
        finally:
            other.close()

    def test_potling_travel_window_notice_and_reset(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SYNC_SIM": "1", "PEBBLE_HUB_POTLINGS": "1"}
        self.start_server()
        self.join(HALL)

        def marker(wire, prefix, limit=300):
            for _ in range(limit):
                msg = wire.recv()
                text = msg.get("message") or ""
                if text.startswith(prefix):
                    return text
            self.fail(f"no {prefix!r} marker")

        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 65.0, 10.0], "yaw": 0.0})
            other.send({"type": "join", "realm": DIM})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 65.0, 10.0], "yaw": 0.0})
            # Leaving the Hub carries one potling to the destination.
            spawn = marker(other, "\x01\x16S")
            self.assertEqual(len(spawn), 1 + 1 + 1 + 32)
            # A second transit inside the 24 h window only leaves a notice.
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "join", "realm": DIM})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 65.0, 10.0], "yaw": 0.0})
            notice = None
            for _ in range(300):
                msg = other.recv()
                text = msg.get("message") or ""
                self.assertFalse(text.startswith("\x01\x16S"), "a second potling was spawned")
                if "already had one today" in text:
                    notice = text
                    break
            self.assertIsNotNone(notice, "the blocked player gets the peek notice")
            # The admin reset clears the window and the next transit grants again.
            self.wire.send({"type": "chat", "text": ".potling reset OfflineTest2"})
            reset = None
            for _ in range(300):
                msg = self.wire.recv()
                text = msg.get("message") or ""
                if "Potling window reset" in text:
                    reset = text
                    break
            self.assertIsNotNone(reset, "the admin reset is acknowledged")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "join", "realm": DIM})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 65.0, 10.0], "yaw": 0.0})
            self.assertTrue(marker(other, "\x01\x16S").startswith("\x01\x16S"),
                            "after a reset the potling travels again")
        finally:
            other.close()

    def test_mob_frame_notes_shots_and_living_relay(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SYNC_SIM": "1", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        self.wire.until("mob_roles")
        self.wire.until("clock")
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other_id = other.until("welcome")["player"]["id"]
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.until("mob_roles")
            self.wire.until("mob_roles")
            note = {"note": "hurt", "dmg": 2, "from": [1.0, 2.0, 3.0],
                    "cause": "skull"}
            frame = {"t": 5, "town": True, "mobs": "abc",
                     "notes": [["peer-id", [note]]]}
            self.wire.send({"type": "mob_frame", "frame": frame})
            # The Hub has no client authority: a Hub mob_frame is not relayed.
            other.send({"type": "ping", "nonce": 213})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "mob_frame")
                if msg.get("type") == "pong" and msg.get("nonce") == 213:
                    break
            shots = [{"kind": "arrow", "position": [1.0, 2.0, 3.0],
                      "velocity": [0.0, 1.0, 0.0]}]
            self.wire.send({"type": "shots", "shots": shots})
            shot_msg = other.until("shots")
            self.assertEqual((shot_msg["realm"], shot_msg["by"], shot_msg["shots"]),
                             (HALL, PLAYER, shots))
            lives = [{"id": 4, "kind": 0, "kit": 0, "p": [1.0, 2.0, 3.0],
                      "dungeon": False}]
            self.wire.send({"type": "living_mobs", "realm": HALL, "lives": lives})
            self.wire.send({"type": "mob_fell", "realm": HALL, "mob": 4,
                            "p": [1.0, 2.0, 3.0], "burnt": False,
                            "killer": other_id})
            self.wire.send({"type": "ping", "nonce": 211})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg["type"], "error")
                if msg["type"] == "pong" and msg["nonce"] == 211:
                    break
            hit = {"i": 4, "damage": 3, "from": [1.0, 2.0, 3.0],
                   "knock": 1.0, "by": 0}
            other.send({"type": "mob_hit", "hit": hit})
            hit_msg = self.wire.until("mob_hit")
            self.assertEqual((hit_msg["by"], hit_msg["hit"]), (other_id, hit))
        finally:
            other.close()

    def test_killall_command_broadcasts_marker_to_realm(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SYNC_SIM": "1", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        self.wire.until("mob_roles")
        self.wire.until("clock")
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.until("mob_roles")
            other.until("clock")
            self.wire.until("mob_roles")
            lives = [{"id": 4, "kind": 0, "kit": 0, "p": [1.0, 2.0, 3.0],
                      "dungeon": False}]
            self.wire.send({"type": "living_mobs", "realm": HALL, "lives": lives})
            # slash-prefix turns /killall into .killall on channel_chat.
            self.wire.send({"type": "channel_chat", "text": ".killall", "global": True})
            self.assertEqual(self.wire.until("error")["message"], "\x01\x04killall")
            self.assertEqual(other.until("error")["message"], "\x01\x04killall")
            self.assertEqual(self.reply(), "Killed all mobs.")
            # Untagged /killall and channel_chat /killall also reach the handler.
            self.wire.send({"type": "chat", "text": "/killall"})
            self.assertEqual(self.wire.until("error")["message"], "\x01\x04killall")
            self.assertEqual(other.until("error")["message"], "\x01\x04killall")
            self.assertEqual(self.reply(), "Killed all mobs.")
            other.send({"type": "channel_chat", "text": "/killall", "global": True})
            self.assertEqual(self.wire.until("error")["message"], "\x01\x04killall")
            self.assertEqual(other.until("error")["message"], "\x01\x04killall")
            self.assertEqual(self.reply(other), "Killed all mobs.")
        finally:
            other.close()

    def test_hub_keeps_authority_and_non_hub_promotes_follower(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SYNC_SIM": "1", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        self.join(HALL)
        self.assertEqual(self.wire.until("mob_roles")["authority"], "")
        self.wire.until("clock")
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other_id = other.until("welcome")["player"]["id"]
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            roles = other.until("mob_roles")
            self.assertEqual(roles["authority"], "")
            self.wire.until("mob_roles")
            # The 1602 client asks for simulation authority after a join, but
            # the Hub has no authority to hand out: no roles are resent.
            other.send({"type": "ping", "nonce": 0x53594E43})
            other.send({"type": "ping", "nonce": 88})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "mob_roles")
                if msg.get("type") == "pong" and msg.get("nonce") == 88:
                    break
            # A Hub mob_frame is not relayed either.
            self.wire.send({"type": "mob_frame", "frame": {"t": 7, "town": True, "mobs": "pig"}})
            other.send({"type": "ping", "nonce": 89})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("type"), "mob_frame")
                if msg.get("type") == "pong" and msg.get("nonce") == 89:
                    break
            # Outside the Hub the authority handoff still happens.
            self.join(HOME)
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            other.pending.clear()
            other.send({"type": "ping", "nonce": 78})
            while True:
                msg = other.recv()
                if msg.get("type") == "pong" and msg.get("nonce") == 78:
                    break
            self.wire.pending.clear()
            self.wire.send({"type": "ping", "nonce": 79})
            while True:
                msg = self.wire.recv()
                if msg.get("type") == "pong" and msg.get("nonce") == 79:
                    break
            other.send({"type": "ping", "nonce": 0x53594E43})
            promoted = other.until("mob_roles")
            self.assertEqual(promoted["authority"], other_id)
            promoted_clock = other.until("clock")
            self.assertTrue(promoted_clock["lead"])
            old_roles = self.wire.until("mob_roles")
            self.assertEqual(old_roles["authority"], other_id)
            other.send({"type": "mob_frame", "frame": {"t": 3, "town": True, "folk": "Rk9MSw=="}})
            home_frame = self.wire.until("mob_frame")
            self.assertEqual(home_frame["frame"]["folk"], "Rk9MSw==")
        finally:
            other.close()

    def test_pvp_hits_relay_immediately_with_hit_payload_and_death_credit(self):
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other_id = other.until("welcome")["player"]["id"]
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "pose", "position": [5.0, 64.0, 5.0], "yaw": 0.0})
            hit = {"damage": 3, "from": [1.25, 2.5, 3.75], "ranged": True, "effect": 7}
            self.wire.send({"type": "player_hit", "target": other_id, "hit": hit})
            hurt = other.until("player_hurt")
            self.assertEqual(hurt, {"type": "player_hurt", "realm": HALL,
                                    "by": PLAYER, "hit": hit})
            # Rapid follow-up hits are relayed too (no 0.5s throttle).
            second = {"damage": 6, "from": [4.0, 5.0, 6.0]}
            self.wire.send({"type": "player_hit", "target": other_id, "hit": second})
            self.assertEqual(other.until("player_hurt")["hit"], second)
            # The relay preserves the attacker-reported origin, not the pose.
            other.send({"type": "player_hit", "target": PLAYER,
                        "hit": {"damage": 2, "from": [9.0, 8.0, 7.0]}})
            back = self.wire.until("player_hurt")
            self.assertEqual((back["by"], back["hit"]),
                             (other_id, {"damage": 2, "from": [9.0, 8.0, 7.0]}))
            # Death credits the last attacker and rejects hits while dead.
            other.send({"type": "died", "cause": "player"})
            slain = self.wire.until("player_slain")
            self.assertEqual(slain["victim"],
                             {"id": other_id, "name": "OfflineTest2", "realm": HALL})
            self.assertEqual(slain["by"],
                             {"id": PLAYER, "name": "Test", "realm": HALL})
            self.wire.send({"type": "player_hit", "target": other_id,
                            "hit": {"damage": 1, "from": [1.0, 2.0, 3.0]}})
            self.wire.send({"type": "ping", "nonce": 311})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "player_hurt")
                if msg.get("type") == "pong" and msg.get("nonce") == 311:
                    break
            other.send({"type": "respawned"})
            other.send({"type": "ping", "nonce": 312})
            other.until("pong")
            self.wire.send({"type": "player_hit", "target": other_id,
                            "hit": {"damage": 1, "from": [1.0, 2.0, 3.0]}})
            self.assertEqual(other.until("player_hurt")["hit"]["damage"], 1)
        finally:
            other.close()

    def test_death_notice_goes_only_to_peers_and_once_until_respawn(self):
        # The dying client prints its own "slain by" line from the kill it
        # simulated, so the server must not echo a styled_chat copy.
        self.join(HALL)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "RegularGuest"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            self.wire.send({"type": "died", "cause": "skeleton"})
            notice = other.until("error")
            self.assertEqual(notice["message"], "Test was slain by skeleton")
            self.wire.send({"type": "ping", "nonce": 112})
            while True:
                msg = self.wire.recv()
                self.assertNotEqual(msg.get("type"), "styled_chat")
                self.assertNotEqual(msg.get("message"), "Test was slain by skeleton")
                if msg.get("type") == "pong" and msg.get("nonce") == 112:
                    break
            self.wire.send({"type": "died", "cause": "skeleton"})
            other.send({"type": "ping", "nonce": 113})
            while True:
                msg = other.recv()
                self.assertNotEqual(msg.get("message"), "Test was slain by skeleton")
                if msg.get("type") == "pong" and msg.get("nonce") == 113:
                    break
            self.wire.send({"type": "respawned"})
            self.wire.send({"type": "died", "cause": "fall"})
            self.assertEqual(other.until("error")["message"], "Test died (fall)")
        finally:
            other.close()

    def test_two_guests_have_isolated_progress_and_rosters(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            second_id = other.until("welcome")["player"]["id"]
            self.assertEqual(second_id, "00000000000000000000000000000001")
            self.assertNotEqual(second_id, PLAYER)
            roster = other.until("roster")
            self.assertEqual({p["id"] for p in roster["players"]}, {PLAYER, second_id})
            roster = self.wire.until("roster")
            while len(roster["players"]) != 2:
                roster = self.wire.until("roster")
            for wire, value in ((self.wire, "first"), (other, "second")):
                data = gzip.compress(json.dumps({"test": value}).encode())
                wire.send({"type": "save_progress", "index": 0, "total": 1,
                           "data": base64.b64encode(data).decode()})
                wire.until("progress_saved")
            self.assertEqual(json.loads(self.progress()), {"test": "first"})
            other.send({"type": "get_progress"})
            page = other.until("progress")
            self.assertEqual(json.loads(gzip.decompress(base64.b64decode(page["data"]))), {"test": "second"})
            self.join(DIM)
            other.send({"type": "join", "realm": DIM})
            other.until("joined")
            self.wire.send({"type": "pose", "position": [1.0, 2.0, 3.0], "yaw": 0.5})
            pose = other.until("poses")
            while not pose["players"]:
                pose = other.until("poses")
            self.assertEqual(pose["players"][0]["id"], PLAYER)
            self.assertEqual(pose["players"][0]["position"], [1.0, 2.0, 3.0])
        finally:
            other.close()
        self.stop_server()
        self.start_server()
        self.assertEqual(json.loads(self.progress()), {"test": "first"})
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            self.assertEqual(other.until("welcome")["player"]["id"], second_id)
            other.send({"type": "get_progress"})
            page = other.until("progress")
            self.assertEqual(json.loads(gzip.decompress(base64.b64decode(page["data"]))), {"test": "second"})
            duplicate = Wire(self.port)
            try:
                duplicate.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
                self.assertEqual(duplicate.until("error")["message"], "Guest name already in use.")
            finally:
                duplicate.close()
        finally:
            other.close()

    def test_new_players_receive_empty_progress_and_distinct_persistent_homes(self):
        clients = []
        info = []
        try:
            for name in ("FreshOne", "FreshTwo"):
                wire = Wire(self.port)
                clients.append(wire)
                wire.send({"type": "hello", "version": 4, "name": name})
                welcome = wire.until("welcome")
                ident = welcome["player"]["id"]
                wire.send({"type": "get_progress"})
                self.assertEqual(wire.until("progress"),
                                 {"type": "progress", "index": 0, "total": 0, "data": ""})
                wire.send({"type": "join", "realm": {"kind": "home", "owner": ident}})
                joined = wire.until("joined")
                self.assertEqual((joined["seed"], joined["terrain"]),
                                 (welcome["home_seed"], welcome["home_terrain"]))
                info.append((name, ident, welcome["home_seed"]))
            self.assertNotEqual(info[0][1], info[1][1])
            self.assertNotEqual(info[0][2], info[1][2])
            clients[0].send({"type": "join", "realm": {"kind": "home", "owner": info[1][1]}})
            self.assertEqual(clients[0].until("joined")["seed"], info[1][2])
            clients[1].send({"type": "join", "realm": {"kind": "home", "owner": info[0][1]}})
            self.assertEqual(clients[1].until("joined")["seed"], info[0][2])
        finally:
            for wire in clients:
                wire.close()
        self.stop_server()
        self.start_server()
        again = Wire(self.port)
        try:
            again.send({"type": "hello", "version": 4, "name": info[0][0]})
            self.assertEqual(again.until("welcome")["home_seed"], info[0][2])
        finally:
            again.close()

    def test_terrain_version_defaults_for_new_worlds_and_keeps_existing(self):
        # The official server migrated every world to terrain 33 (Dec-18/20
        # captures). New Homes and dimensions follow it; existing worlds keep
        # the version they were generated with.
        self.wire.send({"type": "join", "realm": HOME})
        self.assertEqual(self.wire.until("joined")["terrain"], 8)
        fresh = Wire(self.port)
        try:
            fresh.send({"type": "hello", "version": 4, "name": "TerrainFresh"})
            welcome = fresh.until("welcome")
            self.assertEqual(welcome["home_terrain"], 33)
            ident = welcome["player"]["id"]
            fresh.send({"type": "join", "realm": {"kind": "home", "owner": ident}})
            home = fresh.until("joined")
            self.assertEqual((home["seed"], home["terrain"]),
                             (welcome["home_seed"], 33))
            fresh.send({"type": "join", "realm": DIM})
            self.assertEqual(fresh.until("joined")["terrain"], 9)
            fresh.send({"type": "join",
                        "realm": {"kind": "dimension", "key": "book-00000000000000aa"}})
            self.assertEqual(fresh.until("joined")["terrain"], 33)
        finally:
            fresh.close()
        self.stop_server()
        self.start_server()
        again = Wire(self.port)
        try:
            again.send({"type": "hello", "version": 4, "name": "TerrainFresh"})
            self.assertEqual(again.until("welcome")["home_terrain"], 33)
        finally:
            again.close()
        # The legacy fixture Home was saved with terrain 8 and still joins as 8.
        self.wire.send({"type": "join", "realm": HOME})
        self.assertEqual(self.wire.until("joined")["terrain"], 8)

    def test_existing_profiles_keep_legacy_seed_without_resetting_data(self):
        legacy_seed = self.join(HOME)["seed"]
        cases = [("OldProgress", "progress"), ("OldPlayer", "player"), ("OldEdits", "edits")]
        for name, kind in cases:
            ident = hashlib.sha256(("pebble-local-guest:" + name.casefold()).encode()).hexdigest()[:32]
            if kind == "progress":
                payload = gzip.compress(b'{"previous":"inventory"}')
                path = Path(self.tmp.name) / f"progress-{ident}.json"
                original = [{"type": "progress", "index": 0, "total": 1,
                             "data": base64.b64encode(payload).decode()}]
            elif kind == "player":
                path = Path(self.tmp.name) / f"player-{ident}.json"
                original = {"mode": "survival"}
            else:
                path = Path(self.tmp.name) / f"edits-home_{ident}.json"
                original = {"revision": 1, "edits": {"1,2,3": 4}}
            path.write_text(json.dumps(original), encoding="utf-8")
            wire = Wire(self.port)
            try:
                wire.send({"type": "hello", "version": 4, "name": name})
                self.assertEqual(wire.until("welcome")["home_seed"], legacy_seed)
                wire.send({"type": "join", "realm": {"kind": "home", "owner": ident}})
                self.assertEqual(wire.until("joined")["seed"], legacy_seed)
                if kind == "player":
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["mode"], "survival")
                else:
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8")), original)
            finally:
                wire.close()

    def test_unknown_legacy_seed_does_not_rewrite_existing_progress(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_LEGACY_CONFIG": str(Path(self.tmp.name) / "missing-config.json")}
        self.start_server()
        name = "ExistingWithoutSeed"
        ident = hashlib.sha256(("pebble-local-guest:" + name.casefold()).encode()).hexdigest()[:32]
        progress = Path(self.tmp.name) / f"progress-{ident}.json"
        original = [{"type": "progress", "index": 0, "total": 1,
                     "data": base64.b64encode(gzip.compress(b'{"inventory":[]}')).decode()}]
        progress.write_text(json.dumps(original), encoding="utf-8")
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": name})
            with self.assertRaises(EOFError):
                other.recv()
            self.assertEqual(json.loads(progress.read_text(encoding="utf-8")), original)
            self.assertFalse((Path(self.tmp.name) / f"player-{ident}.json").exists())
        finally:
            other.close()

    def test_motion_and_legacy_pose_relay_only_to_same_realm(self):
        self.join(HOME)
        same, elsewhere = Wire(self.port), Wire(self.port)
        try:
            for wire, name, realm in ((same, "SameRealm", HOME), (elsewhere, "Elsewhere", DIM)):
                wire.send({"type": "hello", "version": 4, "name": name})
                wire.until("welcome")
                wire.send({"type": "join", "realm": realm})
                wire.until("joined")

            def processed(nonce):
                self.wire.send({"type": "ping", "nonce": nonce})
                self.wire.until("pong")

            def no_movement_before_pong(wire, nonce):
                wire.send({"type": "ping", "nonce": nonce})
                while True:
                    msg = wire.recv()
                    self.assertNotIn(msg["type"], ("poses", "poses_moving"))
                    if msg["type"] == "pong" and msg["nonce"] == nonce:
                        break

            # Drain connection-time snapshots before checking the movement relays.
            for wire in (self.wire, same, elsewhere):
                wire.send({"type": "ping", "nonce": 700})
                wire.until("pong")

            for nonce, motion in ((701, 0), (702, 2**64 - 1)):
                self.wire.send({"type": "pose_motion", "position": [1.0, 2.0, 3.0],
                                "yaw": -0.5, "motion": motion})
                own = self.wire.until("poses_moving")
                processed(nonce)
                msg = same.until("poses_moving")
                self.assertEqual(own, msg)
                self.assertEqual(msg["players"], [{"id": PLAYER, "position": [1.0, 2.0, 3.0],
                                                   "yaw": (-0.5) % math.tau}])
                self.assertEqual(msg["motions"], [motion])
                no_movement_before_pong(elsewhere, nonce)

            self.wire.send({"type": "pose", "position": [4.0, 5.0, 6.0], "yaw": -1.25})
            no_movement_before_pong(self.wire, 703)
            self.assertEqual(same.until("poses")["players"],
                             [{"id": PLAYER, "position": [4.0, 5.0, 6.0],
                               "yaw": (-1.25) % math.tau}])
            no_movement_before_pong(elsewhere, 703)

            for motion in (None, True, -1, 2**64, "1"):
                self.wire.send({"type": "pose_motion", "position": [1, 2, 3], "motion": motion})
            for yaw in (None, True, "1", float("nan"), float("inf"), 10**400):
                self.wire.send({"type": "pose_motion", "position": [1, 2, 3], "motion": 1, "yaw": yaw})
            no_movement_before_pong(self.wire, 704)
            no_movement_before_pong(same, 704)
            no_movement_before_pong(elsewhere, 704)
        finally:
            same.close()
            elsewhere.close()

    def test_teleport_request_and_accept_across_realms(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            target_id = other.until("welcome")["player"]["id"]
            self.join(DIM)
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 20.0, 30.0], "yaw": 1.0})
            other.send({"type": "ping", "nonce": 31})
            other.until("pong")
            self.wire.send({"type": "teleport_request", "player": target_id})
            request = other.until("teleport_request")
            self.assertEqual(request["from"]["id"], PLAYER)
            self.wire.send({"type": "teleport_request", "player": target_id})
            self.assertIn("already", self.wire.until("error")["message"])
            other.send({"type": "teleport_accept", "player": PLAYER})
            self.assertEqual(self.wire.until("joined")["realm"], HOME)
            self.assertEqual(self.wire.until("teleported")["target"]["id"], target_id)
            other.send({"type": "teleport_accept", "player": PLAYER})
            self.assertIn("no longer", other.until("error")["message"])
        finally:
            other.close()

    def test_dot_tpa_chat_commands(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            target_id = other.until("welcome")["player"]["id"]
            self.join(DIM)
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 20.0, 30.0], "yaw": 1.0})
            self.wire.send({"type": "channel_chat", "text": ".tpa OfflineTest2",
                            "global": True, "look": 0})
            notice = self.reply()
            self.assertIn("Teleport request sent", notice)
            request = other.until("teleport_request")
            self.assertEqual(request["from"]["id"], PLAYER)
            other.send({"type": "channel_chat", "text": ".tpaccept",
                        "global": True, "look": 0})
            self.assertEqual(self.wire.until("joined")["realm"], HOME)
            self.assertEqual(self.wire.until("teleported")["target"]["id"], target_id)
        finally:
            other.close()

    def test_dot_tpahere_moves_accepter_to_requester(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            self.join(DIM)
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            other.send({"type": "pose", "position": [10.0, 20.0, 30.0], "yaw": 1.0})
            other.send({"type": "ping", "nonce": 32})
            other.until("pong")
            self.wire.send({"type": "channel_chat", "text": ".tpahere OfflineTest2",
                            "global": True, "look": 0})
            notice = self.reply()
            self.assertIn("Teleport request sent", notice)
            request = other.until("teleport_request")
            self.assertEqual(request["from"]["id"], PLAYER)
            other.send({"type": "channel_chat", "text": ".tpaccept",
                        "global": True, "look": 0})
            self.assertEqual(other.until("joined")["realm"], DIM)
            poses = other.until("poses")
            self.assertEqual(poses["players"][0]["id"], PLAYER)
            self.assertEqual(poses["players"][0]["position"], [0.0, 64.0, 0.0])
            self.assertEqual(other.until("teleported")["target"]["id"], PLAYER)
        finally:
            other.close()

    def test_dot_tp_player_is_server_side_same_realm_only(self):
        peer, stranger = Wire(self.port), Wire(self.port)

        def collect(wire, nonce):
            """Frame types received up to a pong; includes already buffered ones."""
            types = [msg["type"] for msg in wire.pending]
            wire.pending.clear()
            wire.send({"type": "ping", "nonce": nonce})
            while True:
                msg = wire.recv()
                types.append(msg["type"])
                if msg["type"] == "pong" and msg.get("nonce") == nonce:
                    return types

        def notice(wire, expected):
            while True:
                msg = wire.until("error")
                text = msg["message"][3:] if msg["message"].startswith("\x01\x02") else msg["message"]
                if text == expected:
                    return

        try:
            for wire, name in ((peer, "TpPeer"), (stranger, "TpOther")):
                wire.send({"type": "hello", "version": 4, "name": name})
                wire.until("welcome")
            self.join(DIM)
            peer.send({"type": "join", "realm": DIM})
            peer.until("joined")
            peer.send({"type": "pose", "position": [10.0, 20.0, 30.0], "yaw": 0.0})
            collect(peer, 41)
            stranger.send({"type": "join", "realm": HOME})
            stranger.until("joined")
            stranger.send({"type": "pose", "position": [1.0, 2.0, 3.0], "yaw": 0.0})
            collect(stranger, 42)
            # Drain the join notices so the "no tpa frame" check is exact.
            collect(self.wire, 43)

            self.wire.send({"type": "channel_chat", "text": ".tp TpPeer",
                            "global": True, "look": 0})
            moved = self.wire.until("teleported")
            self.assertEqual(moved["target"], [10.0, 20.0, 30.0])
            notice(self.wire, "Teleported to TpPeer.")
            self.assertNotIn("teleport_request", collect(peer, 44))

            self.wire.send({"type": "channel_chat", "text": ".tp Tp",
                            "global": True, "look": 0})
            notice(self.wire, "Several players match 'Tp': TpOther, TpPeer.")

            self.wire.send({"type": "channel_chat", "text": ".tp Nobody",
                            "global": True, "look": 0})
            notice(self.wire, "No player named Nobody.")

            self.wire.send({"type": "channel_chat", "text": ".tp TpOther",
                            "global": True, "look": 0})
            notice(self.wire, "TpOther is not in this world.")

            self.wire.send({"type": "channel_chat", "text": ".tp Test",
                            "global": True, "look": 0})
            notice(self.wire, "You cannot teleport to yourself.")
            self.assertNotIn("teleported", collect(self.wire, 45))

            # The slash form reaches the server through the same path.
            self.wire.send({"type": "channel_chat", "text": "/tp TpPeer",
                            "global": True, "look": 0})
            moved = self.wire.until("teleported")
            self.assertEqual(moved["target"], [10.0, 20.0, 30.0])
            notice(self.wire, "Teleported to TpPeer.")

            # Coordinates keep their old meaning.
            self.wire.send({"type": "channel_chat", "text": ".tp 5 6 7",
                            "global": True, "look": 0})
            moved = self.wire.until("teleported")
            self.assertEqual(moved["target"], [5.0, 6.0, 7.0])
            notice(self.wire, "Teleported to 5.000, 6.000, 7.000.")
            self.assertNotIn("teleport_request", collect(peer, 46))
        finally:
            peer.close()
            stranger.close()

    def test_home_to_home_switch_reconnects_and_redirects(self):
        # A pushed Home -> Home join does not make the 2103 client rebuild its
        # world, so the server reconnects and redirects the client's own join.
        self.join(HOME)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "HomeSwitchB"})
            other_id = other.until("welcome")["player"]["id"]
            other_home = {"kind": "home", "owner": other_id}
            other.send({"type": "join", "realm": other_home})
            seed_b = other.until("joined")["seed"]
            other.send({"type": "pose", "position": [40.0, 70.0, 40.0], "yaw": 0.0})
            other.send({"type": "ping", "nonce": 6})
            other.wait_pong(6)
            self.wire.send({"type": "channel_chat", "text": ".go HomeSwitchB",
                            "global": True, "look": 0})
            # The server drops this connection instead of pushing joined.
            with self.assertRaises((EOFError, ConnectionResetError, OSError)):
                while True:
                    self.wire.recv()
            self.wire.close()
            self.wire = Wire(self.port)
            self.wire.send({"type": "hello", "version": 4, "name": "Test"})
            self.wire.until("welcome")
            # The client joins the realm it remembers; pending_realm redirects.
            self.wire.send({"type": "join", "realm": HOME})
            redirected = self.wire.until("joined")
            self.assertEqual(redirected["realm"], other_home)
            self.assertEqual(redirected["seed"], seed_b)
            # The first pose in the visited Home is moved next to the owner.
            self.wire.send({"type": "pose", "position": [39.0, 70.0, 40.0], "yaw": 0.0})
            self.assertEqual(self.wire.until("teleported")["target"], [40.0, 70.0, 40.0])
            # The redirected join confirms the realm: .tp works and lands on the
            # target pose.
            self.wire.send({"type": "ping", "nonce": 7})
            self.wire.wait_pong(7)
            self.wire.send({"type": "channel_chat", "text": ".tp HomeSwitchB",
                            "global": True, "look": 0})
            self.assertEqual(self.wire.until("teleported")["target"], [40.0, 70.0, 40.0])
        finally:
            other.close()

    def test_progress_switch_and_edits_survive_restart(self):

        payload = json.dumps({"inventory": {"main": ["stone"]},
                              "location": {"realm": HOME},
                              "noise": base64.b64encode(os.urandom(25000)).decode()}).encode()
        zipped = gzip.compress(payload)
        chunks = [zipped[i:i + 7500] for i in range(0, len(zipped), 7500)]
        self.assertGreater(len(chunks), 1)
        for i, chunk in enumerate(chunks):
            self.wire.send({"type": "save_progress", "index": i, "total": len(chunks),
                            "data": base64.b64encode(chunk).decode()})
        self.wire.until("progress_saved")
        self.assertEqual(self.progress(), payload)

        home = self.join(HOME)
        self.assertEqual(home["realm"], HOME)
        edit = {"position": [123, 65, 456], "state": 2501}
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [edit]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["revision"], home["revision"] + 1)
        self.assertIn(struct.pack("<HHBH", 123, 456, 65, 2501), self.snapshot(HOME)[1])

        hall = self.join(HALL)
        self.assertIsNone(hall["seed"])
        self.assertFalse(hall["editable"])
        joined = self.join(DIM)
        self.assertEqual((joined["seed"], joined["terrain"]), (DIM_SEED, 9))
        self.assertEqual(self.snapshot(DIM)[1], b"")
        self.assertEqual(self.join(HOME)["revision"], changed["revision"])
        self.stop_server()
        self.start_server()
        self.assertEqual(self.progress(), payload)
        self.assertEqual(self.join(HOME)["revision"], changed["revision"])
        self.assertIn(struct.pack("<HHBH", 123, 456, 65, 2501), self.snapshot(HOME)[1])

    def test_stored_block_progress_upload_is_accepted(self):
        # The profile-save native mod gzips the client's progress JSON with
        # stored deflate blocks (no compressor available in the DLL). The
        # server must accept that stream exactly like a compressed one.
        import zlib
        payload = json.dumps({"inventory": {"main": [{"id": 3, "n": 2}]},
                              "book": {"list": []}}).encode()
        stream = bytearray(b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03")
        for start in range(0, len(payload), 65535):
            chunk = payload[start:start + 65535]
            last = start + 65535 >= len(payload)
            stream.append(1 if last else 0)
            stream += struct.pack("<HH", len(chunk), len(chunk) ^ 0xFFFF)
            stream += chunk
        stream += struct.pack("<II", zlib.crc32(payload) & 0xFFFFFFFF,
                              len(payload) & 0xFFFFFFFF)
        pages = [bytes(stream[i:i + 7500]) for i in range(0, len(stream), 7500)]
        for i, page in enumerate(pages):
            self.wire.send({"type": "save_progress", "index": i, "total": len(pages),
                            "data": base64.b64encode(page).decode()})
        self.wire.until("progress_saved")
        self.assertEqual(self.progress(), payload)

    def test_invalid_progress_does_not_replace_previous(self):
        good = gzip.compress(b'{"inventory":{"main":[1]}}')
        self.wire.send({"type": "save_progress", "index": 0, "total": 1,
                        "data": base64.b64encode(good).decode()})
        self.wire.until("progress_saved")
        self.wire.send({"type": "save_progress", "index": 0, "total": 1,
                        "data": base64.b64encode(b"broken").decode()})
        self.wire.until("error")
        self.assertEqual(self.progress(), gzip.decompress(good))

    def test_opt_in_guest_mirror_never_overwrites_saved_progress(self):
        progress = {"inventory": {"main": [{"id": 3, "n": 4, "data": 0},
                                           {"id": 0, "n": 0, "data": 0}]}}
        raw = json.dumps(progress).encode()
        self.wire.send({"type": "save_progress", "index": 0, "total": 1,
                        "data": base64.b64encode(gzip.compress(raw)).decode()})
        self.wire.until("progress_saved")
        self.stop_server()
        self.extra_env = {"PEBBLE_GUEST_MIRROR": "1"}
        self.start_server()
        received = json.loads(self.progress())
        self.assertEqual(received["inventory"]["main"][0], {"id": 3, "n": 4, "data": 0})
        self.assertEqual(received["inventory"]["main"][1], {"id": 500, "n": 1, "data": 0})
        for main in ([{"id": 3, "n": 4, "data": 0}],
                     [{"id": 500, "n": 1, "data": 0}, {"id": 0, "n": 0, "data": 0}]):
            payload = {"inventory": {"main": main}}
            self.wire.send({"type": "save_progress", "index": 0, "total": 1,
                            "data": base64.b64encode(gzip.compress(json.dumps(payload).encode())).decode()})
            self.wire.until("progress_saved")
            self.assertEqual(json.loads(self.progress()), payload)
        # Restore the original file before checking that login injection alone
        # never wrote the mirror into server-side persistence.
        self.wire.send({"type": "save_progress", "index": 0, "total": 1,
                        "data": base64.b64encode(gzip.compress(raw)).decode()})
        self.wire.until("progress_saved")
        self.stop_server()
        self.extra_env = {"PEBBLE_GUEST_MIRROR": "0"}
        self.start_server()
        self.assertEqual(json.loads(self.progress()), progress)

    def test_interrupted_progress_is_replaced_by_new_upload(self):
        old = gzip.compress(b'{"inventory":["old"]}')
        new = gzip.compress(b'{"inventory":["new"]}')
        def page(i, total, data):
            self.wire.send({"type": "save_progress", "index": i, "total": total,
                            "data": base64.b64encode(data).decode()})
        page(0, 2, old[:10])
        page(0, 2, new[:10])
        page(1, 2, new[10:])
        self.wire.until("progress_saved")
        self.assertEqual(self.progress(), gzip.decompress(new))

    def test_material_edit_round_trips_extended_snapshot_and_survives_restart(self):
        home = self.join(HOME)
        edit = {"position": [124, 65, 457], "state": 2501,
                "material": 24576, "w": False}
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [edit]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["revision"], home["revision"] + 1)
        self.assertEqual(changed["edits"], [edit])
        expected = struct.pack("<HHBH", 124, 457, 65 | 0x80, 2501) + struct.pack("<H", 24576)
        self.assertIn(expected, self.snapshot(HOME)[1])
        self.wire.send({"type": "peek_realm", "realm": HOME, "request": 3})
        portal = self.wire.until("home_portal_opened")
        self.assertEqual(portal["request"], 3)
        self.assertEqual(portal["owner"], PLAYER)
        peek = self.wire.until("realm_peek")
        self.assertIn({"position": [124, 65, 457], "state": 2501, "material": 24576},
                      peek["page"]["edits"])
        self.stop_server()
        self.start_server()
        self.assertEqual(self.join(HOME)["revision"], changed["revision"])
        self.assertIn(expected, self.snapshot(HOME)[1])

    def test_home_peek_cached_revision_answers_unchanged(self):
        self.join(HOME)
        edit = {"position": [124, 65, 457], "state": 2501}
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [edit]})
        self.wire.until("blocks_changed")
        self.wire.send({"type": "peek_realm", "realm": HOME, "request": 1,
                        "after": None, "cached": None})
        self.wire.until("home_portal_opened")
        page = self.wire.until("realm_peek")["page"]
        # Official page shape and key order (captured server frames).
        self.assertEqual(list(page), ["seed", "terrain", "revision", "unchanged", "edits", "next"])
        self.assertFalse(page["unchanged"])
        self.assertIn(edit, page["edits"])
        self.assertIsNone(page["next"])
        # A repeated peek with the cached [seed, revision] is ONE terminal
        # page; restarting the sequence would make the preview re-download
        # every edit on each peek while the portal stays in view.
        self.wire.send({"type": "peek_realm", "realm": HOME, "request": 2,
                        "after": None, "cached": [page["seed"], page["revision"]]})
        again = self.wire.until("realm_peek")["page"]
        self.assertTrue(again["unchanged"])
        self.assertEqual(again["edits"], [])
        self.assertIsNone(again["next"])
        self.assertEqual(again["seed"], page["seed"])
        self.assertEqual(again["terrain"], page["terrain"])
        self.assertEqual(again["revision"], page["revision"])
        # A stale revision or a different seed is a fresh page sequence.
        for cached in ([page["seed"], page["revision"] + 1],
                       [page["seed"] + 1, page["revision"]]):
            self.wire.send({"type": "peek_realm", "realm": HOME, "request": 3,
                            "after": None, "cached": cached})
            stale = self.wire.until("realm_peek")["page"]
            self.assertFalse(stale["unchanged"])
            self.assertIn(edit, stale["edits"])

    def test_dimension_edits_are_isolated_and_survive_restart(self):
        self.join(DIM)
        self.wire.send({"type": "edit_blocks", "realm": DIM,
                        "edits": [{"position": [123, 65, 456], "state": 2501}]})
        changed = self.wire.until("blocks_changed")
        self.assertIn(struct.pack("<HHBH", 123, 456, 65, 2501), self.snapshot(DIM)[1])
        self.join(HOME)
        self.assertNotIn(struct.pack("<HHBH", 123, 456, 65, 2501), self.snapshot(HOME)[1])
        self.stop_server()
        self.start_server()
        self.assertEqual(self.join(DIM)["revision"], changed["revision"])
        self.assertIn(struct.pack("<HHBH", 123, 456, 65, 2501), self.snapshot(DIM)[1])

    def test_real_capture_progress_round_trip(self):
        capture = ROOT / "captures" / "session-20261213-041729.jsonl"
        if not capture.exists():
            self.skipTest("private capture not present")
        pages = []
        with capture.open(encoding="utf-8") as f:
            for line in f:
                record = json.loads(line)
                if record["dir"] != "C>S":
                    continue
                msg = json.loads(base64.b64decode(record["b64"]))
                if msg.get("type") != "save_progress":
                    continue
                if msg["index"] == 0:
                    pages = []
                pages.append(msg)
                if len(pages) == msg["total"]:
                    break
        self.assertGreater(len(pages), 1)
        original = gzip.decompress(b"".join(base64.b64decode(p["data"]) for p in pages))
        for page in pages:
            self.wire.send(page)
        self.wire.until("progress_saved")
        self.assertEqual(self.progress(), original)

    def test_progress_ack_only_on_complete_save(self):
        blob = gzip.compress(b'{"inventory":[]}')
        self.wire.send({"type": "save_progress", "index": 0, "total": 2,
                        "data": base64.b64encode(blob[:8]).decode()})
        self.wire.send({"type": "ping", "nonce": 42})
        while True:
            msg = self.wire.recv()
            self.assertNotEqual(msg["type"], "progress_saved")
            if msg["type"] == "pong":
                break
        self.wire.send({"type": "save_progress", "index": 1, "total": 2,
                        "data": base64.b64encode(blob[8:]).decode()})
        self.wire.until("progress_saved")
        self.assertEqual(self.progress(), b'{"inventory":[]}')

    def test_legacy_get_blocks_receives_snapshot(self):
        self.join(HOME)
        self.wire.send({"type": "get_blocks", "realm": HOME, "after": None})
        msg = self.wire.until("block_snapshot_cells")
        self.assertEqual(msg["realm"], HOME)
        self.assertTrue(msg["complete"])
        self.assertTrue(base64.b64decode(msg["cells"]))

    def test_hall_snapshot_and_unsupported_preview_keep_connection_alive(self):
        hall = self.join(HALL)
        self.assertIsNone(hall["seed"])
        self.assertFalse(hall["editable"])
        revision, cells = self.snapshot(HALL)
        self.assertEqual(revision, hall["revision"])
        self.assertEqual(cells, base64.b64decode(self.hall_cells.read_text().strip()))
        self.assertTrue(cells)
        # The Hall preview is one bounded Hub page: the full 675k-cell Hub
        # would never finish paging, so the server sends a single page that
        # always terminates (empty when the base cannot be decoded).
        self.wire.send({"type": "peek_realm", "realm": HALL, "request": 10, "after": None})
        preview = self.wire.until("realm_peek")
        self.assertEqual(preview["request"], 10)
        self.assertIsNone(preview["page"]["next"])
        self.wire.send({"type": "ping", "nonce": 17})
        self.assertEqual(self.wire.until("pong")["nonce"], 17)
        self.assertEqual(self.join(HOME)["realm"], HOME)

    def test_hall_edits_persist_in_additional_snapshot_pages(self):
        hall = self.join_edit()
        original = base64.b64decode(self.hall_cells.read_text().strip())
        edit = {"position": [123, 65, 456], "state": 2501}
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [edit]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["revision"], hall["revision"] + 1)
        self.assertEqual(self.snapshot(HALL)[1], original + struct.pack("<HHBH", 123, 456, 65, 2501))
        self.stop_server()
        self.start_server()
        self.assertEqual(self.join_edit()["revision"], changed["revision"])
        self.assertEqual(self.snapshot(HALL)[1], original + struct.pack("<HHBH", 123, 456, 65, 2501))

    def test_sorted_hall_snapshot_fast_path_merges_edits(self):
        self.stop_server()
        cells = [(0, 64, 0, 64), (1, 64, 0, 192), (2, 64, 0, 64)]
        raw = b"".join(struct.pack("<HHBH", x, z, y, state)
                       for x, y, z, state in cells)
        self.hall_cells.write_text(base64.b64encode(raw).decode(), encoding="utf-8")
        self.start_server()
        self.join_edit()
        revision, data = self.snapshot(HALL)
        self.assertEqual(data, raw)
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [1, 64, 0], "state": 13600},
            {"position": [1, 64, 1], "state": 64},
        ]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["revision"], revision + 1)
        _revision, merged = self.snapshot(HALL)
        decoded = {(x, y, z): state for x, z, y, state in
                   struct.iter_unpack("<HHBH", merged)}
        self.assertEqual(decoded, {
            (0, 64, 0): 64, (1, 64, 0): 13600,
            (1, 64, 1): 64, (2, 64, 0): 64})
        self.assertEqual([(x, y, z) for x, z, y, _state in
                          struct.iter_unpack("<HHBH", merged)],
                         sorted(decoded))

    def test_ordinary_hall_snapshot_is_sorted_and_merges_edits(self):
        self.stop_server()
        cells = [(2, 64, 2, 64), (0, 64, 0, 192), (1, 65, 1, 6528)]
        raw = b"".join(struct.pack("<HHBH", x, z, y, state)
                       for x, y, z, state in cells)
        self.hall_cells.write_text(base64.b64encode(raw).decode(), encoding="utf-8")
        self.start_server()
        self.join_edit()
        revision, data = self.snapshot(HALL)
        ordered = sorted(cells, key=lambda cell: (cell[0], cell[1], cell[2]))
        expected = b"".join(struct.pack("<HHBH", x, z, y, state)
                            for x, y, z, state in ordered)
        self.assertEqual(data, expected)
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [0, 64, 0], "state": 13600},
            {"position": [3, 64, 3], "state": 64},
        ]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["revision"], revision + 1)
        _revision, merged = self.snapshot(HALL)
        decoded, keys = {}, []
        for x, z, y, state in struct.iter_unpack("<HHBH", merged):
            decoded[(x, y, z)] = state
            keys.append((x, y, z))
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(decoded[(0, 64, 0)], 13600)
        self.assertEqual(decoded[(3, 64, 3)], 64)
        self.assertEqual(len(decoded), 4)

    def test_day_lock_skips_hall_and_throttles_other_realms(self):
        self.join(HALL)
        self.assertNotIn("clock", [m["type"] for m in self.wire.pending])
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x444159})
        self.wire.wait_pong(0x444159)
        self.assertNotIn("clock", [m["type"] for m in self.wire.pending])
        self.wire.send({"type": "channel_chat", "text": ".day", "global": True})
        self.assertEqual(self.wire.until("clock")["clock"]["time"], 1000.0)
        self.assertIn("Time set to 1000", self.reply())
        self.join(HOME)
        self.assertEqual(self.wire.until("clock")["clock"]["time"], 1000.0)
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x44415A})
        self.wire.wait_pong(0x44415A)
        self.assertNotIn("clock", [m["type"] for m in self.wire.pending])

    def test_dot_time_commands_send_clock_and_notices(self):
        self.join(HOME)
        self.assertEqual(self.wire.until("clock")["clock"]["time"], 1000.0)
        self.wire.send({"type": "channel_chat", "text": ".time set noon",
                        "global": True})
        clock = self.wire.until("clock")
        self.assertEqual(clock["clock"]["time"], 6000.0)
        self.assertEqual(clock["clock"]["ticks"], 18000)
        notice = self.reply()
        self.assertIn("Time set to 6000", notice)
        self.wire.send({"type": "channel_chat", "text": ".day", "global": True})
        clock = self.wire.until("clock")
        self.assertEqual(clock["clock"]["time"], 1000.0)
        notice = self.reply()
        self.assertIn("Time set to 1000", notice)

    def test_seed_command_reports_current_realm_seed(self):
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".seed", "global": True})
        self.assertEqual(self.reply(),
                         "Seed: none (the Hall has no seed).")
        self.wire.send({"type": "channel_chat", "text": ".realm Test realm", "global": True})
        self.wire.until("joined")
        self.reply()
        self.wire.send({"type": "channel_chat", "text": ".seed", "global": True})
        self.assertEqual(self.reply(), f"Seed: {DIM_SEED}")
        self.wire.send({"type": "channel_chat", "text": "/seed", "global": True})
        self.assertEqual(self.reply(), f"Seed: {DIM_SEED}")
        self.wire.send({"type": "chat", "text": "/seed"})
        self.assertEqual(self.reply(), f"Seed: {DIM_SEED}")
        self.wire.send({"type": "channel_chat", "text": ".home", "global": True})
        self.wire.until("joined")
        self.reply()
        self.wire.send({"type": "channel_chat", "text": ".seed", "global": True})
        self.assertEqual(self.reply(), "Seed: 42")

    def test_realm_edits_are_stored_in_per_realm_folders(self):
        self.join_edit()
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [1, 2, 3], "state": 64}]})
        self.wire.until("blocks_changed")
        hall_path = Path(self.tmp.name) / "hall" / "edits.json"
        self.assertTrue(hall_path.is_file())
        self.assertIn("1,2,3", json.loads(hall_path.read_text(encoding="utf-8"))["edits"])

        self.join(HOME)
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [
            {"position": [4, 5, 6], "state": 64}]})
        self.wire.until("blocks_changed")
        home_path = Path(self.tmp.name) / f"home_{PLAYER}" / "edits.json"
        self.assertTrue(home_path.is_file())
        self.assertIn("4,5,6", json.loads(home_path.read_text(encoding="utf-8"))["edits"])

        self.join(DIM)
        self.wire.send({"type": "edit_blocks", "realm": DIM, "edits": [
            {"position": [7, 8, 9], "state": 64}]})
        self.wire.until("blocks_changed")
        dim_path = Path(self.tmp.name) / f"realm_{DIM['key']}" / "edits.json"
        self.assertTrue(dim_path.is_file())
        self.assertIn("7,8,9", json.loads(dim_path.read_text(encoding="utf-8"))["edits"])

    def test_pos_and_tp_commands_work_on_chat_and_channel_chat(self):
        self.join(HALL)
        self.wire.send({"type": "pose", "position": [10.5, 65.0, 20.25], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": "/pos", "global": True})
        self.assertEqual(self.reply(),
                         "Position: 10.500, 65.000, 20.250")
        self.wire.send({"type": "channel_chat", "text": ".pos", "global": True})
        self.assertEqual(self.reply(),
                         "Position: 10.500, 65.000, 20.250")
        self.wire.send({"type": "channel_chat", "text": "/coords", "global": True})
        self.assertEqual(self.reply(),
                         "Position: 10.500, 65.000, 20.250")
        self.wire.send({"type": "channel_chat", "text": ".coords", "global": True})
        self.assertEqual(self.reply(),
                         "Position: 10.500, 65.000, 20.250")
        self.wire.send({"type": "channel_chat", "text": "/tp 20 70 30", "global": True})
        self.assertEqual(self.wire.until("teleported")["target"], [20.0, 70.0, 30.0])
        self.assertEqual(self.reply(),
                         "Teleported to 20.000, 70.000, 30.000.")
        self.wire.send({"type": "chat", "text": "/pos"})
        self.assertEqual(self.reply(),
                         "Position: 20.000, 70.000, 30.000")
        self.wire.send({"type": "chat", "text": "/coords"})
        self.assertEqual(self.reply(),
                         "Position: 20.000, 70.000, 30.000")
        self.wire.send({"type": "chat", "text": ".coords"})
        self.assertEqual(self.reply(),
                         "Position: 20.000, 70.000, 30.000")
        self.wire.send({"type": "chat", "text": "/tp ~ ~1 ~-2"})
        self.assertEqual(self.wire.until("teleported")["target"], [20.0, 71.0, 28.0])
        self.assertEqual(self.reply(),
                         "Teleported to 20.000, 71.000, 28.000.")
        self.wire.send({"type": "chat", "text": "/tp bad"})
        self.assertEqual(self.reply(), "No player named bad.")
        self.wire.send({"type": "chat", "text": "/tp 1"})
        self.assertEqual(self.reply(),
                         "Use /tp <x> <y> <z> (~ for here)")

    def test_setspawn_saves_realm_spawn_and_confirms(self):
        self.join(HALL)
        self.wire.send({"type": "pose", "position": [70.7053, 65.0, 64.4698], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": ".setSpawn", "global": True})
        self.assertEqual(self.reply(),
                         "Hall spawn set to 70.705, 65.000, 64.470.")
        path = Path(self.tmp.name) / "hall" / "spawn.json"
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                         {"position": [70.7053, 65.0, 64.4698]})
        self.wire.send({"type": "chat", "text": "/spawnpoint"})
        self.assertEqual(self.reply(),
                         "Hall spawn set to 70.705, 65.000, 64.470.")
        self.wire.send({"type": "channel_chat", "text": "/setspawn", "global": True})
        self.assertEqual(self.reply(),
                         "Hall spawn set to 70.705, 65.000, 64.470.")

    def test_chest_grave_creation_sync_and_mining(self):
        self.join(HOME)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "OfflineTest2"})
            other.until("welcome")
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            top = [10, 65, 10]
            bottom = [10, 64, 10]
            self.wire.send({"type": "open_chest", "realm": HOME, "request": 123,
                            "cells": [top, bottom]})
            opened = self.wire.until("chest_opened")
            self.assertEqual(opened["request"], 123)
            self.assertEqual(opened["stores"], [
                {"position": bottom, "items": None},
                {"position": top, "items": None}])
            items = [{"slot": 0, "id": 3, "n": 3}]
            self.wire.send({"type": "chest_part", "realm": HOME, "request": 123,
                            "store": {"position": top, "items": items}})
            self.wire.send({"type": "chest_part", "realm": HOME, "request": 123,
                            "store": {"position": bottom, "items": []}})
            self.wire.send({"type": "close_chest", "realm": HOME, "request": 123,
                            "changed": True})
            self.assertEqual(self.wire.until("chest_prepared")["request"], 123)
            changed = self.wire.until("chests_changed")
            self.assertEqual(changed["entries"], [
                {"position": bottom, "filled": False, "open": False},
                {"position": top, "filled": True, "open": False}])
            self.assertEqual(self.wire.until("chest_committed")["request"], 123)
            grave_state = 237 * 64 + 15
            self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [
                {"position": top, "state": grave_state}]})
            blocks = self.wire.until("blocks_changed")
            self.assertEqual(blocks["edits"], [{"position": top, "state": grave_state}])
            self.assertEqual(self.wire.until("grave_owned")["cells"], [top])
            # Non-owners do not see the gravestone at all.
            self.assertEqual(other.until("blocks_changed")["edits"],
                             [{"position": top, "state": 0}])
            other.send({"type": "get_block_snapshot", "realm": HOME})
            raw_cells = b""
            while True:
                snap_msg = other.until("block_snapshot_cells")
                raw_cells += base64.b64decode(snap_msg["cells"])
                if snap_msg["complete"]:
                    break
            other_cells = {(x, y, z): state for x, z, y, state in
                           struct.iter_unpack("<HHBH", raw_cells)}
            self.assertNotIn(tuple(top), other_cells)
            self.wire.send({"type": "get_chests", "realm": HOME, "after": None})
            self.assertEqual(self.wire.until("grave_owned")["cells"], [top])
            snapshot = self.wire.until("chests")
            self.assertEqual(snapshot["entries"], changed["entries"])
            self.assertIsNone(snapshot["next"])
            other.send({"type": "get_chests", "realm": HOME, "after": None})
            self.assertEqual(other.until("grave_owned")["cells"], [])
            self.assertEqual(other.until("chests")["entries"], [])
            # Non-owners can open a grave but see it empty and cannot change it.
            other.send({"type": "open_chest", "realm": HOME, "request": 124,
                        "cells": [top, bottom]})
            other_opened = other.until("chest_opened")
            self.assertEqual(other_opened["stores"], [
                {"position": bottom, "items": []},
                {"position": top, "items": []}])
            other.send({"type": "chest_part", "realm": HOME, "request": 124,
                        "store": {"position": top,
                                  "items": [{"slot": 0, "id": 9, "n": 1}]}})
            other.send({"type": "close_chest", "realm": HOME, "request": 124,
                        "changed": True})
            other.until("chest_prepared")
            other.until("chest_committed")
            self.wire.until("chests_changed")
            self.wire.send({"type": "get_chests", "realm": HOME, "after": None})
            self.assertEqual(self.wire.until("grave_owned")["cells"], [top])
            self.assertEqual(self.wire.until("chests")["entries"], changed["entries"])
            # A non-owner cannot break or replace someone else's gravestone;
            # their view stays air while the owner keeps the gravestone state.
            other.send({"type": "edit_blocks", "realm": HOME, "edits": [
                {"position": top, "state": 0}]})
            denied = other.until("blocks_changed")
            self.assertEqual(denied["edits"], [{"position": top, "state": 0}])
            self.assertEqual(self.wire.until("blocks_changed")["edits"],
                             [{"position": top, "state": grave_state}])
            # The owned grave set did not change, so grave_owned is not resent.
            self.wire.sock.settimeout(0.5)
            try:
                with self.assertRaises(socket.timeout):
                    self.wire.until("grave_owned")
            finally:
                self.wire.sock.settimeout(3)
            # Breaking the gravestone (data 15 has shape bits) must not be
            # mistaken for placing a full block on a halfblock.
            self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [
                {"position": top, "state": 0}]})
            blocks = self.wire.until("blocks_changed")
            self.assertEqual(blocks["edits"], [{"position": top, "state": 0}])
            self.assertEqual(other.until("blocks_changed")["edits"],
                             [{"position": top, "state": 0}])
            removed = self.wire.until("chests_changed")
            self.assertEqual({tuple(e["position"]) for e in removed["entries"]},
                             {tuple(top), tuple(bottom)})
            self.assertTrue(all(not e["filled"] and not e["open"]
                                for e in removed["entries"]))
            self.assertEqual(self.wire.until("grave_owned")["cells"], [])
            chests = json.loads((Path(self.tmp.name) / ("home_" + PLAYER) / "chests.json")
                                .read_text(encoding="utf-8"))
            self.assertEqual(chests["cells"], {})
        finally:
            other.close()

    def test_live_chest_open_edit_and_shut(self):
        self.join(HOME)
        pos = [2, 65, 2]
        self.wire.send({"type": "open_live_chest", "realm": HOME,
                        "request": 55, "cells": [pos]})
        opened = self.wire.until("chest_opened")
        self.assertEqual(opened["stores"], [{"position": pos, "items": None}])
        self.wire.send({"type": "edit_chest", "realm": HOME, "game": 1,
                        "edit": 1, "position": pos, "slot": 0, "expected": 0,
                        "item": {"slot": 0, "id": 5, "n": 10}})
        self.assertEqual(self.wire.until("chest_edited"),
                         {"type": "chest_edited", "realm": HOME, "edit": 1, "kept": True})
        self.wire.send({"type": "shut_live_chest", "realm": HOME, "request": 55})
        shut = self.wire.until("chests_changed")
        self.assertEqual(shut["entries"],
                         [{"position": pos, "filled": True, "open": False}])
        self.wire.send({"type": "get_chests", "realm": HOME, "after": None})
        self.wire.until("grave_owned")
        self.assertEqual(self.wire.until("chests")["entries"], shut["entries"])
        self.wire.send({"type": "edit_chest", "realm": HOME, "game": 1,
                        "edit": 2, "position": pos, "slot": 0, "expected": 1,
                        "item": {"slot": 0}})
        self.wire.until("chest_edited")
        self.wire.send({"type": "get_chests", "realm": HOME, "after": None})
        self.wire.until("grave_owned")
        self.assertEqual(self.wire.until("chests")["entries"],
                         [{"position": pos, "filled": False, "open": False}])

    def test_backfill_existing_grave_from_progress(self):
        self.stop_server()
        progress = {
            "graves": [{"realm": HOME, "position": [5, 65, 5],
                        "state": 237 * 64 + 13, "box_id": 1}],
            "inventory": {"containers": {"1": [
                {"id": 8, "n": 64, "data": 0},
                {"id": 0, "n": 0, "data": 0},
                {"id": 355, "n": 1, "data": 7}]}}}
        blob = gzip.compress(json.dumps(progress).encode("utf-8"))
        pages = [{"type": "progress", "index": 0, "total": 1,
                  "data": base64.b64encode(blob).decode("ascii")}]
        (Path(self.tmp.name) / ("progress-" + PLAYER + ".json")).write_text(
            json.dumps(pages), encoding="utf-8")
        self.start_server()
        self.join(HOME)
        top, bottom = [5, 65, 5], [5, 64, 5]
        self.wire.send({"type": "get_chests", "realm": HOME, "after": None})
        self.assertEqual(self.wire.until("grave_owned")["cells"], [top])
        self.assertEqual(self.wire.until("chests")["entries"], [
            {"position": bottom, "filled": False, "open": False},
            {"position": top, "filled": True, "open": False}])
        revision, raw = self.snapshot(HOME)
        cells = dict(((x, y, z), state) for x, z, y, state in
                     struct.iter_unpack("<HHBH", raw))
        self.assertEqual(cells.get((5, 65, 5)), 237 * 64 + 13)
        self.wire.send({"type": "open_chest", "realm": HOME, "request": 9,
                        "cells": [top, bottom]})
        opened = self.wire.until("chest_opened")
        self.assertEqual(opened["stores"], [
            {"position": bottom, "items": []},
            {"position": top, "items": [
                {"slot": 0, "id": 8, "n": 64},
                {"slot": 2, "id": 355, "n": 1, "data": 7}]}])

    def test_random_remaining_authority_on_leader_leave(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SYNC_SIM": "1", "PEBBLE_JOIN_NOTICE": "styled"}
        self.start_server()
        # A non-Hub realm: the Hub names no authority any more.
        self.join(HOME)
        self.assertEqual(self.wire.until("mob_roles")["authority"], PLAYER)
        self.wire.until("clock")
        peers = []
        try:
            peer_ids = []
            for name in ("OfflineTest2", "OfflineTest3"):
                w = Wire(self.port)
                peers.append((w, name))
                w.send({"type": "hello", "version": 4, "name": name})
                ident = w.until("welcome")["player"]["id"]
                peer_ids.append(ident)
                w.send({"type": "join", "realm": HOME})
                w.until("joined")
                roles = w.until("mob_roles")
                self.assertEqual(roles["authority"], PLAYER)
                self.assertEqual(roles["peers"], sorted(roles["peers"]))
            remaining = sorted(peer_ids)
            self.join(DIM)
            seen = []
            for w, _name in peers:
                while True:
                    roles = w.until("mob_roles")
                    if roles["authority"] != PLAYER:
                        break
                seen.append(roles["authority"])
                self.assertEqual(roles["peers"], sorted(roles["peers"]))
                self.assertEqual(roles["peers"], remaining)
            self.assertTrue(all(a in remaining for a in seen), seen)
            self.assertEqual(len(set(seen)), 1)
        finally:
            for w, _name in peers:
                w.close()

    def test_placing_block_on_halfblock_targets_cell_above(self):
        self.join_edit()
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [2, 65, 3], "state": 528}]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [2, 65, 3], "state": 528}])
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [2, 65, 3], "state": 512}]})
        # The client confirms its pending batch only when blocks_changed
        # with its own by echoes the exact edits it sent, so the server
        # acknowledges first and then sends the corrected world state.
        ack = self.wire.until("blocks_changed")
        self.assertEqual(ack["by"], PLAYER)
        self.assertEqual(ack["edits"], [
            {"position": [2, 65, 3], "state": 512}])
        changed = self.wire.until("blocks_changed")
        self.assertNotEqual(changed["by"], PLAYER)
        self.assertEqual(changed["edits"], [
            {"position": [2, 65, 3], "state": 528},
            {"position": [2, 66, 3], "state": 512}])
        path = Path(self.tmp.name) / "hall" / "edits.json"
        saved = json.loads(path.read_text(encoding="utf-8"))["edits"]
        self.assertEqual(saved["2,65,3"], 528)
        self.assertEqual(saved["2,66,3"], 512)

    def test_speed_fallback_notice(self):
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".speed 2", "global": True})
        self.assertEqual(self.reply(),
                         "Speed is handled by the clientside mod.")
        self.wire.send({"type": "channel_chat", "text": ".speed 9", "global": True})
        self.assertEqual(self.reply(),
                         "Use /speed <1-5>.")

    def test_worldedit_pos_and_set_commands(self):
        self.join_edit()
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [1, 2, 3], "state": 13600, "material": 56320}]})
        self.wire.until("blocks_changed")
        self.wire.send({"type": "pose", "position": [1.2, 2.8, 3.1], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": "//pos1", "global": True})
        self.assertEqual(self.reply(),
                         "Position 1 set to (1, 2, 3).")
        self.wire.send({"type": "pose", "position": [2.9, 3.2, 4.1], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": ".pos2", "global": True})
        self.assertEqual(self.reply(),
                         "Position 2 set to (2, 3, 4).")
        self.wire.send({"type": "channel_chat", "text": "//set stone", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["realm"], HALL)
        self.assertEqual(len(changed["edits"]), 8)
        self.assertEqual({tuple(e["position"]) for e in changed["edits"]},
                         {(x, y, z) for x in (1, 2) for y in (2, 3) for z in (3, 4)})
        self.assertTrue(all(e["state"] == 64 for e in changed["edits"]))
        self.assertEqual(self.reply(),
                         "Set 8 block(s) to Stone (64).")
        self.wire.send({"type": "channel_chat", "text": "//set poppy", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertTrue(all(e["state"] == 13600 for e in changed["edits"]))
        self.assertEqual(self.reply(),
                         "Set 8 block(s) to Poppy (13600).")
        # Numeric arguments are block IDs, not packed states.
        self.wire.send({"type": "channel_chat", "text": "//set 220", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertTrue(all(e["state"] == 14080 for e in changed["edits"]))
        self.assertEqual(self.reply(),
                         "Set 8 block(s) to 220 (14080).")
        self.wire.send({"type": "channel_chat", "text": "//set 1", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertTrue(all(e["state"] == 64 for e in changed["edits"]))
        self.assertEqual(self.reply(),
                         "Set 8 block(s) to Stone (64).")
        # Undo restores the previous edit, then earlier edits in LIFO order.
        self.wire.send({"type": "channel_chat", "text": "//undo", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertTrue(all(e["state"] == 14080 for e in changed["edits"]))
        self.assertEqual(self.reply(),
                         "Undid 1 edit(s) (8 block(s)).")
        self.wire.send({"type": "chat", "text": "//undo"})
        changed = self.wire.until("blocks_changed")
        self.assertTrue(all(e["state"] == 13600 for e in changed["edits"]))
        self.assertEqual(self.reply(),
                         "Undid 1 edit(s) (8 block(s)).")
        self.wire.send({"type": "chat", "text": "//undo 2"})
        changed = self.wire.until("blocks_changed")
        self.assertTrue(all(e["state"] == 64 for e in changed["edits"]))
        changed = self.wire.until("blocks_changed")
        by_pos = {tuple(e["position"]): e for e in changed["edits"]}
        self.assertEqual(by_pos[(1, 2, 3)]["state"], 13600)
        self.assertEqual(by_pos[(1, 2, 3)]["material"], 56320)
        self.assertEqual(by_pos[(2, 2, 3)]["state"], 0)
        self.assertNotIn("material", by_pos[(2, 2, 3)])
        self.assertEqual(self.reply(),
                         "Undid 2 edit(s) (16 block(s)).")
        self.wire.send({"type": "channel_chat", "text": "//undo", "global": True})
        self.assertEqual(self.reply(),
                         "Nothing to undo.")
        saved = json.loads((Path(self.tmp.name) / "hall" / "edits.json")
                           .read_text(encoding="utf-8"))["edits"]
        self.assertEqual(saved, {"1,2,3": {"state": 13600, "material": 56320}})
        self.wire.send({"type": "channel_chat", "text": "//set bedrock", "global": True})
        self.assertEqual(self.reply(),
                         "Block id 9 is not allowed in the Hall (bedrock/ids >=304 reset the client).")
        self.wire.send({"type": "chat", "text": "//set nope"})
        self.assertEqual(self.reply(), "Unknown block: nope")
        self.wire.send({"type": "chat", "text": "//undo nope"})
        self.assertEqual(self.reply(),
                         "Use //undo [count].")

    def test_dot_realm_and_realms_commands(self):
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".realm", "global": True})
        self.assertEqual(self.reply(), "Realm: the Hall")
        self.wire.send({"type": "channel_chat", "text": ".realm nope", "global": True})
        self.assertEqual(self.reply(), "Unknown realm: nope")
        self.wire.send({"type": "channel_chat", "text": ".realms Test", "global": True})
        self.assertEqual(self.wire.until("realms")["dimensions"], [DIM["key"], FLAT])
        directory = self.wire.until("dimension_directory")
        self.assertEqual(directory["dimensions"][0]["key"], DIM["key"])
        header = self.reply()
        self.assertIn("Realms matching 'test'", header)
        notice = self.reply()
        self.assertIn("Test realm", notice)
        self.assertTrue(notice.startswith("- "), notice)
        self.wire.send({"type": "channel_chat", "text": ".realm Test realm", "global": True})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], DIM)
        self.assertEqual(self.reply(), "Joining Test realm")
        self.wire.send({"type": "channel_chat", "text": ".realm", "global": True})
        self.assertEqual(self.reply(),
                         f"Realm: Test realm ({DIM['key']})")
        self.wire.send({"type": "channel_chat", "text": ".dimension hall", "global": True})
        self.assertEqual(self.wire.until("joined")["realm"], HALL)
        self.assertEqual(self.reply(), "Joining Hall")

    def test_day_and_time_slash_commands_via_chat_and_channel_chat(self):
        self.join(HOME)
        self.assertEqual(self.wire.until("clock")["clock"]["time"], 1000.0)
        self.wire.send({"type": "chat", "text": "/day"})
        clock = self.wire.until("clock")
        self.assertEqual(clock["clock"]["time"], 1000.0)
        self.assertIn("Time set to 1000", self.reply())
        self.wire.send({"type": "channel_chat", "text": "/night", "global": True})
        clock = self.wire.until("clock")
        self.assertEqual(clock["clock"]["time"], 13000.0)
        self.assertIn("Time set to 13000", self.reply())
        self.wire.send({"type": "channel_chat", "text": ".day-on", "global": True})
        clock = self.wire.until("clock")
        self.assertEqual(clock["clock"]["time"], 1000.0)
        self.assertEqual(self.reply(), "Day lock on.")

    def test_dot_go_goto_join_visit_home_and_random(self):
        self.join(HALL)
        for command in (".go Test realm", ".goto Test realm", ".join Test realm"):
            with self.subTest(command=command):
                self.wire.send({"type": "channel_chat", "text": command, "global": True})
                self.assertEqual(self.wire.until("joined")["realm"], DIM)
                self.assertEqual(self.reply(),
                                 "Joining Test realm")
                # Back to the Hall so the next alias performs a real join too:
                # a join for the realm the session is already in is a no-op.
                self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".home", "global": True})
        self.assertEqual(self.wire.until("joined")["realm"], HOME)
        self.assertEqual(self.reply(), "Joining Home")
        self.wire.send({"type": "channel_chat", "text": ".visit Test", "global": True})
        self.assertEqual(self.reply(), "That is your own Home.")
        self.wire.send({"type": "channel_chat", "text": ".visit Nobody", "global": True})
        self.assertEqual(self.reply(),
                         "No online player named Nobody.")
        self.wire.send({"type": "channel_chat", "text": ".random", "global": True})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"]["kind"], "dimension")
        self.assertEqual(self.reply(), "Joining Test realm")
        self.wire.send({"type": "channel_chat", "text": ".go nope", "global": True})
        self.assertEqual(self.reply(), "Unknown realm: nope")

    def test_where_command_reports_worlds_without_leaking_homes(self):
        def where_reply():
            while True:
                text = self.reply()
                if "joined the server" in text or "left the server" in text:
                    continue
                return text

        self.join(HOME)
        self.wire.send({"type": "channel_chat", "text": ".where", "global": True})
        self.assertEqual(where_reply(), "You are in a private world.")
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".where", "global": True})
        self.assertEqual(where_reply(), "You are in the Hub.")
        self.wire.send({"type": "chat", "text": ".hall"})
        self.wire.until("joined")
        self.assertEqual(where_reply(), "Joining the real Hall")
        self.wire.send({"type": "channel_chat", "text": ".where", "global": True})
        self.assertEqual(where_reply(), "You are in the Hall.")
        self.join(HALL)

        other = Wire(self.port)
        ghost = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "WhereGuest"})
            other_id = other.until("welcome")["player"]["id"]
            ghost.send({"type": "hello", "version": 4, "name": "WhereGhost"})
            ghost.until("welcome")
            ghost.send({"type": "join", "realm": HALL})
            ghost.until("joined")

            other.send({"type": "join", "realm": DIM})
            other.until("joined")
            self.wire.send({"type": "channel_chat", "text": ".where WhereGue", "global": True})
            self.assertEqual(where_reply(),
                             "WhereGuest is in the public world Test realm.")

            other.send({"type": "join", "realm": {"kind": "home", "owner": other_id}})
            other.until("joined")
            self.wire.send({"type": "channel_chat", "text": ".where " + other_id, "global": True})
            self.assertEqual(where_reply(), "WhereGuest is in a private world.")
            self.wire.send({"type": "channel_chat", "text": ".where WhereGuest", "global": True})
            reply = where_reply()
            self.assertEqual(reply, "WhereGuest is in a private world.")
            self.assertNotIn(other_id, reply)
            self.assertNotIn("home", reply)

            self.wire.send({"type": "channel_chat", "text": ".where WhereG", "global": True})
            self.assertEqual(where_reply(),
                             "Several players match 'WhereG': WhereGhost, WhereGuest.")
            self.wire.send({"type": "channel_chat", "text": ".where Nobody", "global": True})
            self.assertEqual(where_reply(), "Nobody is not online.")
        finally:
            other.close()
            ghost.close()

    def test_hub_and_home_replies_are_headless_command_lines(self):
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".home", "global": True})
        self.assertEqual(self.wire.until("joined")["realm"], HOME)
        self.assertEqual(self.wire.until("error"),
                         {"type": "error", "message": "\x01\x027Joining Home"})
        self.wire.send({"type": "channel_chat", "text": ".hub", "global": True})
        self.assertEqual(self.wire.until("joined")["realm"], HALL)
        self.assertEqual(self.wire.until("error"),
                         {"type": "error", "message": "\x01\x027Joining the Hub"})
        self.wire.send({"type": "channel_chat", "text": ".seed", "global": True})
        self.assertEqual(self.wire.until("error"),
                         {"type": "error",
                          "message": "\x01\x027Seed: none (the Hall has no seed)."})
        # Command replies never carry the legacy CHEATS sender name.
        self.wire.send({"type": "ping", "nonce": 0x48454144})
        self.wire.wait_pong(0x48454144)
        self.assertFalse([m for m in self.wire.pending
                          if m["type"] == "styled_chat"
                          and m.get("from", {}).get("name") == "CHEATS"])

    def test_command_notice_modes(self):
        seed_none = "Seed: none (the Hall has no seed)."
        cases = [
            ({"PEBBLE_COMMAND_NOTICE": "cheats"}, "styled_chat",
             {"type": "styled_chat",
              "from": {"id": "f" * 32, "name": "CHEATS", "realm": HALL},
              "text": seed_none, "global": False, "style": "pebble"}),
            ({"PEBBLE_COMMAND_NOTICE": "styled"}, "styled_chat",
             {"type": "styled_chat",
              "from": {"id": "f" * 32, "name": "", "realm": {"kind": "hall"}},
              "text": seed_none, "global": False, "style": "plain"}),
            ({"PEBBLE_COMMAND_NOTICE": "error"}, "error",
             {"type": "error", "message": seed_none}),
            ({"PEBBLE_COMMAND_NOTICE_COLOR": "a"}, "error",
             {"type": "error", "message": "\x01\x02a" + seed_none}),
            # Invalid values fall back to the local line and color 7.
            ({"PEBBLE_COMMAND_NOTICE_COLOR": "zz"}, "error",
             {"type": "error", "message": "\x01\x027" + seed_none}),
            ({"PEBBLE_COMMAND_NOTICE": "bogus", "PEBBLE_COMMAND_NOTICE_COLOR": "a"}, "error",
             {"type": "error", "message": "\x01\x02a" + seed_none}),
        ]
        for env, frame_type, frame in cases:
            with self.subTest(env=env):
                self.stop_server()
                self.extra_env = env
                self.start_server()
                self.join(HALL)
                self.wire.send({"type": "channel_chat", "text": ".seed", "global": True})
                self.assertEqual(self.wire.until(frame_type), frame)
                if env.get("PEBBLE_COMMAND_NOTICE") == "cheats":
                    # Already in the read-only Hub: /hub is only the notice,
                    # so there is no second joined frame and no reload.
                    mark = len(self.wire.pending)
                    self.wire.send({"type": "channel_chat", "text": ".hub", "global": True})
                    self.wire.send({"type": "ping", "nonce": 0x48554200})
                    self.wire.wait_pong(0x48554200)
                    frames = self.wire.pending[mark:]
                    self.assertIn({"type": "styled_chat",
                                   "from": {"id": "f" * 32, "name": "CHEATS", "realm": HALL},
                                   "text": "Already in the Hub.", "global": False,
                                   "style": "pebble"}, frames)
                    self.assertEqual([m for m in frames if m["type"] == "joined"], [])

    def test_hub_and_edit_switch_replies(self):
        self.join(HALL)                                  # read-only Hub
        mark = len(self.wire.pending)
        self.wire.send({"type": "chat", "text": ".hub"})
        self.wire.send({"type": "ping", "nonce": 0x48554210})
        self.wire.wait_pong(0x48554210)
        frames = self.wire.pending[mark:]
        self.assertIn({"type": "error", "message": "\x01\x027Already in the Hub."}, frames)
        self.assertEqual([m for m in frames if m["type"] == "joined"], [])
        # /edit re-opens the editable view of the one Hub record ...
        self.wire.send({"type": "chat", "text": ".edit"})
        edit = self.wire.until("joined")
        self.assertEqual(edit["realm"], HALL)
        self.assertTrue(edit["editable"])
        self.wire.until("error")
        # ... and /hub reloads it read-only, without a teleport.
        self.wire.send({"type": "chat", "text": ".hub"})
        back = self.wire.until("joined")
        self.assertEqual(back["realm"], HALL)
        self.assertFalse(back["editable"])
        self.assertEqual(self.wire.until("error"),
                         {"type": "error", "message": "\x01\x027Joining the Hub"})

    def test_rejoin_reenters_the_current_realm_and_resets_a_dead_session(self):
        # Alive: re-enter on the same connection with a fresh joined (the
        # duplicate-join suppression must not swallow it).
        self.join(HALL)
        self.wire.send({"type": "channel_chat", "text": ".rejoin", "global": True})
        self.assertEqual(self.reply(), "Rejoining Hub")
        self.assertEqual(self.wire.until("joined")["realm"], HALL)
        # Idempotent.
        self.wire.send({"type": "channel_chat", "text": ".rejoin", "global": True})
        self.assertEqual(self.wire.until("joined")["realm"], HALL)
        # Dead: a fresh joined does not clear the 2103 death screen in game, so
        # the connection is reset and the client resumes with its token.
        self.wire.send({"type": "died", "cause": "test_fall"})
        self.wire.send({"type": "channel_chat", "text": ".rejoin", "global": True})
        # The notice is best effort: an abortive close can discard queued data.
        try:
            self.assertEqual(self.reply(), "Rejoining Hub")
        except (EOFError, ConnectionResetError):
            pass
        with self.assertRaises((EOFError, ConnectionResetError)):
            self.wire.recv()
        self.wire.close()
        # What the client's own reconnect does: a new connection with the same
        # account. welcome reports the remembered realm.
        self.wire = Wire(self.port)
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.assertEqual(self.wire.until("welcome")["player"]["realm"], HALL)
        self.wire.send({"type": "join", "realm": HALL})
        self.assertEqual(self.wire.until("joined")["realm"], HALL)
        # Home is remembered across joins too.
        self.join(HOME)
        self.assertEqual(json.loads((Path(self.tmp.name) / "player.json").read_text(
            encoding="utf-8"))["last_realm"], "home:" + PLAYER)

    def test_msg_reaches_only_the_two_sessions_and_r_replies(self):
        def notice(wire):
            while True:
                text = wire.until("error").get("message", "")
                if "joined the server" in text or "left the server" in text:
                    continue
                return text[3:] if text.startswith("\x01\x02") else text

        self.join(HALL)
        other = Wire(self.port)
        third = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "MsgOther"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            third.send({"type": "hello", "version": 4, "name": "MsgThird"})
            third.until("welcome")
            third.send({"type": "join", "realm": HALL})
            third.until("joined")

            self.wire.send({"type": "channel_chat", "text": ".msg MsgOther hello", "global": True})
            self.assertEqual(notice(self.wire), "you -> MsgOther: hello")
            self.assertEqual(notice(other), "Test -> you: hello")
            third.send({"type": "ping", "nonce": 0x4D534731})
            third.wait_pong(0x4D534731)
            self.assertFalse([m for m in third.pending if "hello" in m.get("message", "")])

            other.send({"type": "channel_chat", "text": ".r back", "global": True})
            self.assertEqual(notice(other), "you -> Test: back")
            self.assertEqual(notice(self.wire), "MsgOther -> you: back")

            # Prefix, aliases and the slash router reach the same command.
            self.wire.send({"type": "channel_chat", "text": ".w MsgOt prefix", "global": True})
            self.assertEqual(notice(self.wire), "you -> MsgOther: prefix")
            self.assertEqual(notice(other), "Test -> you: prefix")
            self.wire.send({"type": "chat", "text": "/msg MsgOther slash"})
            self.assertEqual(notice(self.wire), "you -> MsgOther: slash")
            self.assertEqual(notice(other), "Test -> you: slash")

            self.wire.send({"type": "channel_chat", "text": ".msg Test x", "global": True})
            self.assertEqual(notice(self.wire), "You cannot message yourself.")
            self.wire.send({"type": "channel_chat", "text": ".msg NobodyHere x", "global": True})
            self.assertEqual(notice(self.wire), "NobodyHere is not online")
            self.wire.send({"type": "channel_chat", "text": ".msg Msg x", "global": True})
            self.assertEqual(notice(self.wire),
                             "Several players match 'Msg': MsgOther, MsgThird.")
            self.wire.send({"type": "channel_chat", "text": ".msg MsgOther", "global": True})
            self.assertEqual(notice(self.wire), "Use /msg <player> <message>")
            third.send({"type": "channel_chat", "text": ".r x", "global": True})
            self.assertEqual(notice(third), "No one to reply to.")
        finally:
            other.close()
            third.close()

    def test_reconnect_token_replaces_a_stale_connection(self):
        # After a server close the client opens several reconnect attempts at
        # once; a hello carrying its reconnect token must take the account over
        # instead of looping on the duplicate-name error.
        first = Wire(self.port)
        first.send({"type": "hello", "version": 4, "name": "ReconnectGuest"})
        first.until("welcome")
        second = Wire(self.port)
        try:
            second.send({"type": "hello", "version": 4, "name": "ReconnectGuest",
                         "reconnect": "token"})
            self.assertEqual(second.until("welcome")["player"]["name"], "ReconnectGuest")
            closed = False
            for _ in range(50):
                try:
                    first.recv()
                except (EOFError, ConnectionResetError):
                    closed = True
                    break
            self.assertTrue(closed)
        finally:
            second.close()
            first.close()

    def test_last_realm_is_reported_and_restored(self):
        self.join(DIM)
        self.stop_server()
        self.start_server()
        # A token-less sign-in is welcomed in the Hub (the 2103 client drops a
        # welcome that names another realm) and moved to the remembered realm
        # right after its first join.
        self.assertEqual(self.welcome["player"]["realm"], HALL)
        self.assertEqual(self.join(HALL)["realm"], HALL)
        moved = self.wire.until("joined")
        self.assertEqual(moved["realm"], DIM)
        # The Hub always restores read-only: /edit is never remembered.
        self.join_edit()
        self.stop_server()
        self.start_server()
        self.assertEqual(self.welcome["player"]["realm"], HALL)
        self.assertFalse(self.join(HALL)["editable"])

    def test_token_hello_is_welcomed_in_hall_and_joins_its_remembered_realm(self):
        # The official server always welcomes in the Hall (235/235 captured
        # welcome frames, reconnects included); the client chooses its realm
        # in its own join. An in-world auto-reconnect joins the realm it
        # stands in, which is the remembered one, so it is not moved again.
        self.join(HOME)
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "Test",
                        "reconnect": self.welcome["reconnect"]})
            self.assertEqual(other.until("welcome")["player"]["realm"], HALL)
            other.send({"type": "join", "realm": HOME})
            self.assertEqual(other.until("joined")["realm"], HOME)
            other.send({"type": "ping", "nonce": 0x544F4B31})
            other.wait_pong(0x544F4B31)
            self.assertFalse([m for m in other.pending if m.get("type") == "error"
                              and "Joining" in m.get("message", "")])
        finally:
            other.close()

    def test_menu_sign_in_moves_to_the_remembered_realm_after_a_first_join_elsewhere(self):
        # Remembered dimension, but the menu client's first join is its Home:
        # the server moves it to the remembered realm exactly once. A ticket
        # hello (invite, no reconnect) takes this same branch.
        self.join(DIM)
        self.stop_server()
        self.start_server()
        self.assertEqual(self.welcome["player"]["realm"], HALL)
        self.wire.send({"type": "join", "realm": HOME})
        self.assertEqual(self.wire.until("joined")["realm"], HOME)
        self.assertEqual(self.wire.until("joined")["realm"], DIM)
        self.assertEqual(self.reply(), "Joining dimension " + DIM["key"])
        # Exactly once: a later join is not moved again.
        self.join(HOME)
        self.wire.send({"type": "ping", "nonce": 0x4F4E4345})
        self.wire.wait_pong(0x4F4E4345)
        self.assertFalse([m for m in self.wire.pending if m.get("type") == "error"
                          and "Joining" in m.get("message", "")])

    def test_last_realm_falls_back_when_it_no_longer_resolves(self):
        ident = self.welcome["player"]["id"]
        self.join(DIM)
        self.stop_server()
        path = Path(self.tmp.name) / ("player.json" if ident == PLAYER else f"player-{ident}.json")
        record = json.loads(path.read_text(encoding="utf-8"))
        record["last_realm"] = "dimension:gone-realm-key"
        path.write_text(json.dumps(record), encoding="utf-8")
        self.start_server()
        self.assertEqual(self.welcome["player"]["realm"], HALL)

    def test_reference_worlds_shop_and_leaderboard(self):
        self.wire.send({"type": "list_realms"})
        self.assertEqual(self.wire.until("realms")["dimensions"], [DIM["key"], FLAT])

        directory = self.wire.until("dimension_directory")["dimensions"]
        self.assertEqual(directory[0], self.world)
        self.assertEqual(directory[-1]["key"], FLAT)
        self.wire.send({"type": "lookup_dimensions", "request": 7, "names": [DIM["key"]]})
        entries = self.wire.until("dimension_entries")
        self.assertEqual(entries["request"], 7)
        self.assertEqual(entries["dimensions"], [self.world])
        self.wire.send({"type": "get_shared_books"})
        self.assertEqual(self.wire.until("shared_book")["book"], self.book)
        self.wire.send({"type": "peek_realm", "realm": DIM, "request": 9, "after": None})
        self.assertEqual(self.wire.until("realm_peek")["page"]["terrain"], 9)
        self.wire.send({"type": "shop_ask", "act": "Look"})
        view = self.wire.until("shop_state")["view"]
        self.assertEqual(view["products"], [self.product])
        self.assertFalse(view["daily"]["ready"])
        self.wire.send({"type": "leaderboard", "standing": {"worth": 25, "worlds": 1}})
        self.assertEqual(self.wire.until("leaderboard")["rows"][0]["standing"]["worth"], 25)
        self.wire.send({"type": "leaderboard", "standing": {"worth": -1, "worlds": 1}})
        self.assertEqual(self.wire.until("leaderboard")["rows"][0]["standing"]["worth"], 25)
        # The official server's rows carry the player's head look (captured
        # 2026-12-15); ours reports the published head look.
        self.wire.send({"type": "publish_head_look", "look": 4242})
        self.wire.send({"type": "leaderboard"})
        self.assertEqual(self.wire.until("leaderboard")["rows"][0]["look"], 4242)
        self.wire.send({"type": "get_auction"})
        self.assertGreater(self.wire.until("auction_board")["now"], 0)
        self.stop_server()
        self.start_server()
        self.wire.send({"type": "leaderboard"})
        row = self.wire.until("leaderboard")["rows"][0]
        self.assertEqual(row["standing"], {"worth": 25, "worlds": 1})
        self.assertTrue(row["online"])
        self.assertEqual(row["look"], 4242)
        self.wire.send({"type": "list_realms"})
        self.assertEqual(self.wire.until("realms")["dimensions"], [DIM["key"], FLAT])

    def test_auction_list_buy_cancel_and_claim(self):
        self.join(HALL)
        buyer = Wire(self.port)
        try:
            buyer.send({"type": "hello", "version": 4, "name": "Buyer"})
            buyer.until("welcome")
            buyer.send({"type": "join", "realm": HALL})
            buyer.until("joined")

            self.wire.send({"type": "get_auction"})
            board = self.wire.until("auction_board")
            self.assertEqual(board["lots"], [])
            self.assertEqual(board["receipts"], [])

            item = {"id": 45, "n": 64, "data": 0, "trim": 0, "mat": 0,
                    "armor_style": None, "surface_style": 0}
            list_id = list(range(16))
            list_order = {"type": "auction_order", "order": {
                "id": list_id, "action": {"action": "list", "item": item,
                                           "price": 64, "hours": 12}}}
            self.wire.send(list_order)
            board = self.wire.until("auction_board")
            buyer.until("auction_board")
            self.assertEqual(len(board["lots"]), 1)
            lot = board["lots"][0]
            self.assertNotEqual(lot["id"], list_id)
            self.assertEqual(lot["seller"], "Test")
            self.assertEqual(lot["item"], item)
            self.assertEqual(lot["price"], 64)
            self.assertTrue(lot["mine"])
            self.assertLessEqual(abs(lot["ends"] - board["now"] - 600), 1)
            self.assertEqual(board["receipts"],
                             [{"id": list_id, "item": None, "coins": 0}])

            self.wire.send(list_order)
            again = self.wire.until("auction_board")
            buyer.until("auction_board")
            self.assertEqual(again["lots"], board["lots"])
            self.assertEqual(again["receipts"], board["receipts"])

            self.wire.send({"type": "auction_claimed", "receipts": [list_id]})
            self.assertEqual(self.wire.until("auction_board")["receipts"], [])
            self.wire.send({"type": "auction_claimed", "receipts": [list_id]})
            self.assertEqual(self.wire.until("auction_board")["receipts"], [])

            buy_id = list(range(16, 32))
            buy_order = {"type": "auction_order", "order": {
                "id": buy_id, "action": {"action": "buy", "lot": lot["id"],
                                          "price": 64}}}
            buyer.send(buy_order)
            buyer_board = buyer.until("auction_board")
            seller_board = self.wire.until("auction_board")
            self.assertEqual(seller_board["lots"], [])
            self.assertEqual(seller_board["receipts"],
                             [{"id": lot["id"], "item": None, "coins": 64}])
            self.assertEqual(buyer_board["receipts"],
                             [{"id": buy_id, "item": item, "coins": 0}])

            buyer.send(buy_order)
            buyer_again = buyer.until("auction_board")
            seller_again = self.wire.until("auction_board")
            self.assertEqual(seller_again["receipts"], seller_board["receipts"])
            self.assertEqual(buyer_again["receipts"], buyer_board["receipts"])

            self.wire.send({"type": "auction_claimed", "receipts": [lot["id"]]})
            self.assertEqual(self.wire.until("auction_board")["receipts"], [])
            buyer.send({"type": "auction_claimed", "receipts": [buy_id]})
            self.assertEqual(buyer.until("auction_board")["receipts"], [])

            second_item = {"id": 3, "n": 64, "data": 0, "trim": 0, "mat": 0,
                           "armor_style": None, "surface_style": 0}
            list_id2 = list(range(32, 48))
            self.wire.send({"type": "auction_order", "order": {
                "id": list_id2, "action": {"action": "list", "item": second_item,
                                            "price": 3, "hours": 1}}})
            board = self.wire.until("auction_board")
            buyer.until("auction_board")
            lot2 = board["lots"][0]
            self.wire.send({"type": "auction_claimed", "receipts": [list_id2]})
            self.assertEqual(self.wire.until("auction_board")["receipts"], [])

            cancel_id = list(range(48, 64))
            cancel_order = {"type": "auction_order", "order": {
                "id": cancel_id, "action": {"action": "cancel", "lot": lot2["id"]}}}
            self.wire.send(cancel_order)
            board = self.wire.until("auction_board")
            buyer.until("auction_board")
            self.assertEqual(board["lots"], [])
            self.assertEqual(board["receipts"],
                             [{"id": cancel_id, "item": second_item, "coins": 0}])
            self.wire.send(cancel_order)
            again = self.wire.until("auction_board")
            buyer.until("auction_board")
            self.assertEqual(again["receipts"], board["receipts"])
            self.wire.send({"type": "auction_claimed", "receipts": [cancel_id]})
            self.assertEqual(self.wire.until("auction_board")["receipts"], [])
        finally:
            buyer.close()

    def test_auction_expiry_moves_lot_to_seller_receipt(self):
        self.join(HALL)
        item = {"id": 45, "n": 64, "data": 0, "trim": 0, "mat": 0,
                "armor_style": None, "surface_style": 0}
        list_id = list(range(64, 80))
        self.wire.send({"type": "auction_order", "order": {
            "id": list_id, "action": {"action": "list", "item": item,
                                       "price": 64, "hours": 12}}})
        board = self.wire.until("auction_board")
        lot = board["lots"][0]
        self.wire.send({"type": "auction_claimed", "receipts": [list_id]})
        self.assertEqual(self.wire.until("auction_board")["receipts"], [])

        self.stop_server()
        state_path = Path(self.tmp.name) / "auction.json"
        state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(len(state["lots"]), 1)
        state["lots"][0]["ends"] = int(time.time()) - 1
        state_path.write_text(json.dumps(state), encoding="utf-8")
        self.start_server()
        self.join(HALL)

        self.wire.send({"type": "get_auction"})
        board = self.wire.until("auction_board")
        self.assertEqual(board["lots"], [])
        self.assertEqual(board["receipts"],
                         [{"id": lot["id"], "item": item, "coins": 0}])
        self.wire.send({"type": "auction_claimed", "receipts": [lot["id"]]})
        self.assertEqual(self.wire.until("auction_board")["receipts"], [])

    # ---- placed portals -------------------------------------------------

    PORTAL = {"id": 9223372036854775808, "tint": [150, 150, 162],
              "shape": {"kind": "stand", "stands": [[1169, 98, 1200]], "axis": 0}}
    PORTAL_LEAD = {"realm": {"kind": "hall"}, "open_both": True,
                   "exit_open_both": False}

    def other_client(self, name="Other"):
        other = Wire(self.port)
        other.send({"type": "hello", "version": 4, "name": name})
        other.until("welcome")
        return other

    def place_portal(self, wire=None, portal=None, lead=None):
        wire = wire or self.wire
        wire.send({"type": "portal_opened", "portal": portal or self.PORTAL,
                   "fresh": True})
        wire.send({"type": "portal_lead", "id": (portal or self.PORTAL)["id"],
                   "lead": lead or self.PORTAL_LEAD})
        wire.send({"type": "ping", "nonce": 0x504F5254})
        wire.wait_pong(0x504F5254)

    def drain_portal(self, wire, nonce=0x504F5255):
        wire.send({"type": "ping", "nonce": nonce})
        wire.wait_pong(nonce)

    def portal_frames_since(self, wire, start):
        return [m for m in wire.pending[start:]
                if m.get("type", "").startswith("portal_")]

    def other_in_home(self):
        other = self.other_client()
        other.send({"type": "join", "realm": HOME})
        other.until("joined")
        return other

    def rejoin_home(self, wire):
        """Leave and re-enter Home so the realm entry (and its replay) happens again."""
        wire.send({"type": "join", "realm": DIM})
        wire.until("joined")
        mark = len(wire.pending)
        wire.send({"type": "join", "realm": HOME})
        wire.until("joined")
        self.drain_portal(wire)
        return [m for m in self.portal_frames_since(wire, mark)
                if m["type"] == "portal_opened"]

    def test_owner_gets_no_portal_replay_on_rejoin(self):
        self.join(HOME)
        self.place_portal()
        self.assertEqual(self.rejoin_home(self.wire), [])

    def test_placed_portal_is_restored_for_second_client(self):
        self.join(HOME)
        self.place_portal()
        other = self.other_client()
        try:
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.assertEqual(other.until("portal_opened")["player"], PLAYER)
            self.assertEqual(other.until("portal_lead")["id"], self.PORTAL["id"])
        finally:
            other.close()

    def test_one_snapshot_per_realm_entry(self):
        self.join(HOME)
        self.place_portal()
        other = self.other_client()
        try:
            mark = len(other.pending)
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.drain_portal(other)
            first = [m for m in self.portal_frames_since(other, mark)
                     if m["type"] == "portal_opened"]
            self.assertEqual(len(first), 1)
            # The client sends a redundant join right after a portal crossing;
            # the official server answers it with nothing, so neither the realm
            # nor its portals may be replayed.
            mark = len(other.pending)
            other.send({"type": "join", "realm": HOME})
            self.drain_portal(other)
            frames = other.pending[mark:]
            self.assertEqual([m for m in frames if m["type"] == "joined"], [])
            self.assertEqual(self.portal_frames_since(other, mark), [])
        finally:
            other.close()

    def test_owner_reannouncements_are_idempotent(self):
        self.join(HOME)
        self.place_portal()
        self.rejoin_home(self.wire)  # no own-portal replay
        self.wire.send({"type": "portal_opened", "portal": self.PORTAL,
                        "fresh": False})
        self.wire.send({"type": "portal_lead", "id": self.PORTAL["id"],
                        "lead": self.PORTAL_LEAD})
        self.drain_portal(self.wire)
        other = self.other_in_home()
        try:
            mark = len(other.pending)
            self.drain_portal(other)
            opened = [m for m in self.portal_frames_since(other, mark)
                      if m["type"] == "portal_opened"]
            self.assertEqual(len(opened), 1)
            self.assertEqual(opened[0]["portal"], self.PORTAL)
        finally:
            other.close()

    def test_live_portal_open_relays_to_other_players_only(self):
        self.join(HOME)
        other = self.other_in_home()
        try:
            mark = len(self.wire.pending)
            self.place_portal()
            relayed = other.until("portal_opened")
            self.assertEqual(relayed["player"], PLAYER)
            self.assertEqual(relayed["portal"], self.PORTAL)
            self.assertTrue(relayed["fresh"])
            self.assertEqual(self.portal_frames_since(self.wire, mark), [])
        finally:
            other.close()

    def test_book_portal_leads_to_its_dimension(self):
        """A portal bound to a book dimension: relay, entry, directory, restart."""
        seed = 0xb3e62f0a1b2c3d4e
        dim = f"book-{seed:016x}"
        lead = {"realm": {"kind": "dimension", "key": dim},
                "exit": {"kind": "stand", "stands": [[64, 65, 64]], "axis": 1},
                "open_both": True, "exit_open_both": False}
        self.join(HOME)
        self.place_portal(lead=lead)
        other = self.other_in_home()
        try:
            self.assertEqual(other.until("portal_lead")["lead"]["realm"],
                             {"kind": "dimension", "key": dim})
            # The visitor crosses the portal: the client sends join.
            other.send({"type": "join", "realm": {"kind": "dimension", "key": dim}})
            joined = other.until("joined")
            self.assertEqual(joined["realm"], {"kind": "dimension", "key": dim})
            self.assertEqual(joined["seed"], seed)
            self.assertTrue(joined["editable"])
            # The dimension is in the directory and answers about/tower_book.
            other.send({"type": "list_realms"})
            directory = other.until("dimension_directory")["dimensions"]
            self.assertIn(dim, [d["key"] for d in directory])
            other.send({"type": "about_dimension", "key": dim, "traits": []})
            self.assertEqual(other.until("dimension_about")["key"], dim)
            other.send({"type": "tower_book", "seed": seed})
            shared = other.until("shared_book")["book"]
            self.assertEqual(shared["destination"]["key"], dim)
            self.assertEqual(len(shared["seal"]), 16)
            # The world row and the portal persist across a server restart.
            self.stop_server()
            self.start_server()
            self.assertEqual(self.join({"kind": "dimension", "key": dim})["seed"], seed)
        finally:
            other.close()

    def test_placed_portal_survives_server_restart(self):
        self.join(HOME)
        self.place_portal()
        self.stop_server()
        self.start_server()
        other = self.other_in_home()
        try:
            opened = other.until("portal_opened")
            self.assertEqual((opened["player"], opened["portal"], opened["fresh"]),
                             (PLAYER, self.PORTAL, False))
            self.assertEqual(other.until("portal_lead")["lead"], self.PORTAL_LEAD)
        finally:
            other.close()

    def test_visitor_cannot_close_owner_portal(self):
        self.join(HOME)
        self.place_portal()
        other = self.other_in_home()
        try:
            other.until("portal_opened")
            other.send({"type": "portal_closed", "id": self.PORTAL["id"]})
            self.drain_portal(other)
            self.assertEqual(self.rejoin_home(other)[0]["player"], PLAYER)
        finally:
            other.close()

    def test_claimed_portal_close_removes_it(self):
        self.join(HOME)
        self.place_portal()
        self.wire.send({"type": "portal_closed", "id": self.PORTAL["id"]})
        self.drain_portal(self.wire)
        other = self.other_in_home()
        try:
            mark = len(other.pending)
            self.drain_portal(other)
            self.assertEqual(self.portal_frames_since(other, mark), [])
        finally:
            other.close()

    def test_rejected_replay_close_is_ignored_until_claimed(self):
        self.join(HOME)
        self.place_portal()
        self.stop_server()
        self.start_server()
        other = self.other_in_home()
        try:
            other.until("portal_opened")  # replay, but do not claim it
            other.send({"type": "portal_closed", "id": self.PORTAL["id"]})
            self.drain_portal(other)
            self.assertEqual(self.rejoin_home(other)[0]["player"], PLAYER)
        finally:
            other.close()

    def test_portal_state_is_scoped_per_realm(self):
        self.join(HOME)
        self.place_portal()
        other = self.other_client()
        try:
            other.send({"type": "join", "realm": DIM})
            other.until("joined")
            mark = len(other.pending)
            self.drain_portal(other)
            self.assertEqual(self.portal_frames_since(other, mark), [])
            other.send({"type": "join", "realm": HOME})
            other.until("joined")
            self.assertEqual(other.until("portal_opened")["player"], PLAYER)
        finally:
            other.close()

    def test_book_dimension_registry(self):
        """A book dimension from an uploaded save becomes a real realm."""
        from _re import hub_portals
        self.join(HALL)
        seed = 0xb3e62f123456789a
        dim = f"book-{seed:016x}"
        progress = {
            "book": {
                "list": [{"key": f"r-{seed:016x}", "name": "Ashen Crown", "seed": seed}],
                "lost": {"list": [{"dim": f"r-{seed:016x}", "author": "Bookwright"}]},
            }
        }
        for page in hub_portals.encode_progress_pages(progress):
            self.wire.send({"type": "save_progress", "index": page["index"],
                            "total": page["total"], "data": page["data"]})
        self.wire.until("progress_saved")
        added = self.wire.until("dimension_added")["dimension"]
        self.assertEqual(added["key"], dim)
        self.assertEqual(added["title"], "Ashen Crown")
        self.assertEqual(added["seed"], seed)

        self.wire.send({"type": "list_realms"})
        directory = self.wire.until("dimension_directory")["dimensions"]
        entry = [d for d in directory if d["key"] == dim]
        self.assertEqual(len(entry), 1, "book dimension missing from the directory")
        self.assertEqual(entry[0]["title"], "Ashen Crown")

        self.wire.send({"type": "about_dimension", "key": dim, "traits": []})
        about = self.wire.until("dimension_about")
        self.assertEqual(about["key"], dim)
        self.assertIn("Ashen Crown", about["about"])
        self.assertEqual(about["by"], "Bookwright")

        self.wire.send({"type": "tower_book", "seed": seed})
        shared = self.wire.until("shared_book")["book"]
        self.assertEqual(shared["destination"]["key"], dim)
        self.assertEqual(shared["author"], "Bookwright")
        self.assertEqual(len(shared["seal"]), 16)
        # From build 2001 the frame carries the 16-byte `reference` next to
        # `book` (the seed big-endian, then half the digest): without it the
        # client's decoder fails and the connection closes (2026-12-23,
        # 2026-12-25). An older build gets the book alone.
        for build, wants_reference in ((2026122301, True), (2026121602, False)):
            wire = Wire(self.port)
            try:
                wire.send({"type": "hello", "version": 4, "name": "Twr%d" % (build % 1000),
                           "build": build})
                self.assertEqual(wire.until("welcome")["type"], "welcome", build)
                wire.send({"type": "tower_book", "seed": seed})
                frame = wire.until("shared_book")
            finally:
                wire.close()
            self.assertEqual(frame["book"]["destination"]["key"], dim, build)
            self.assertEqual("reference" in frame, wants_reference, build)
            if wants_reference:
                digest = hashlib.sha256(("pebble-book:" + dim).encode()).digest()
                self.assertEqual(frame["reference"],
                                 list(seed.to_bytes(8, "big")) + list(digest[:8]))

        # The client polls get_shared_books every few seconds; each poll is
        # answered with one shared_book from the registry (captured shape).
        self.wire.send({"type": "get_shared_books"})
        polled = self.wire.until("shared_book")["book"]
        self.assertEqual(polled["destination"]["key"], dim)
        self.assertEqual(polled["seal"], shared["seal"])
        self.wire.send({"type": "get_shared_books"})
        self.assertEqual(self.wire.until("shared_book")["book"]["destination"]["key"], dim)

        joined = self.join({"kind": "dimension", "key": dim})
        self.assertEqual(joined["seed"], seed)
        self.assertTrue(joined["editable"])

    def test_shared_books_never_serve_invalid_registry_entries(self):
        """One valid and three invalid entries: only the valid one is served.

        The invalid classes are the ones that dropped the 2103 client on
        2026-12-23: an untagged key, a registry seed that differs from the key,
        and a destination with an unknown terrain version.
        """
        self.stop_server()
        valid = "book-b3e62f0000000123"
        untagged = "book-00000000000000aa"
        mismatch = "book-b3e62f0000000456"
        terrain = "book-b3e62f0000000789"
        registry = {
            valid: {"key": valid, "seed": 0xb3e62f0000000123, "title": "Valid"},
            untagged: {"key": untagged, "seed": 170, "title": "Untagged"},
            mismatch: {"key": mismatch, "seed": 0xb3e62f0000000457, "title": "Mismatch"},
            terrain: {"key": terrain, "seed": 0xb3e62f0000000789, "title": "Terrain"},
        }
        (Path(self.tmp.name) / "book_dimensions.json").write_text(
            json.dumps(registry), encoding="utf-8")
        # The reference capture gives the third key a terrain version no
        # client build knows.
        record = {"type": "dimension_directory", "dimensions": [
            {"key": terrain, "title": "Terrain", "seed": 0xb3e62f0000000789, "terrain": 999}]}
        with self.reference.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"dir": "S>C", "b64": base64.b64encode(
                json.dumps(record).encode()).decode()}) + "\n")
        self.start_server()
        served = []
        announcements = []
        for _ in range(4):
            self.wire.send({"type": "get_shared_books"})
            while True:
                msg = self.wire.recv()
                if msg["type"] == "dimension_added":
                    announcements.append(msg["dimension"]["key"])
                elif msg["type"] == "shared_book":
                    key = msg["book"]["destination"]["key"]
                    # The client must have been told about the destination
                    # before the book that points at it.
                    self.assertIn(key, announcements, (key, announcements))
                    served.append(key)
                    break
        self.assertEqual(served, [valid] * 4, served)

    def test_shared_books_are_off_by_default(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_SHARED_BOOKS": "0"}
        self.start_server()
        self.wire.send({"type": "get_shared_books"})
        self.wire.send({"type": "ping", "nonce": 7})
        seen = []
        while True:
            msg = self.wire.recv()
            seen.append(msg["type"])
            if msg["type"] == "pong":
                break
        self.assertNotIn("shared_book", seen)
        self.assertNotIn("dimension_added", seen)

    def test_real_capture_world_and_shop_frames(self):
        capture = ROOT / "captures" / "session-20261213-041729.jsonl"
        if not capture.exists():
            self.skipTest("private capture not present")
        self.stop_server()
        self.reference = capture
        self.start_server()
        self.wire.send({"type": "list_realms"})
        self.assertEqual(len(self.wire.until("realms")["dimensions"]), 65)
        self.assertEqual(len(self.wire.until("dimension_directory")["dimensions"]), 65)
        self.wire.send({"type": "get_shared_books"})
        self.assertIn("destination", self.wire.until("shared_book")["book"])
        self.wire.send({"type": "shop_ask", "act": "Look"})
        view = self.wire.until("shop_state")["view"]
        self.assertEqual(len(view["products"]), 18)


if __name__ == "__main__":
    unittest.main()
