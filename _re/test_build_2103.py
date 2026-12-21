"""Build-2103 acceptance: hello build, world version, homes, unknown frames.

Build 2026122103 shares the 2001 wire vocabulary exactly (see
docs/builds/2103/protocol-formats-saves.md): the same 190 ServerMessage tags,
the same ClientMessage tags, the same field tables and the same save struct
counts. These tests pin that a 2103 client is served like a 2001 client, that
older builds keep working, and that an unknown 2103 frame is logged instead of
being answered with a guessed shape.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from _re.test_server_protocol import Wire, synthetic_server_environment
from _re.test_build_2001 import (BUILD_2001, decode_homes_list, decode_pages,
                                encode_pages, snapshot_2001)

ROOT = Path(__file__).resolve().parent
BUILD_1602 = 2026121602
BUILD_2103 = 2026122103


class Build2103(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        fixture_env = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="",
                   PEBBLE_UNTAGGED_CHAT="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0",
                   PEBBLE_WORLD_VERSION="39")
        env.update(fixture_env)
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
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

    def tearDown(self):
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()
        self.tmp.cleanup()

    def hello(self, build, name="Test"):
        self.wire.send({"type": "hello", "version": 4, "name": name, "build": build})
        return self.wire.until("welcome")

    def log_text(self):
        logs = sorted(Path(self.tmp.name).glob("server-*.log"))
        return logs[-1].read_text(encoding="utf-8", errors="replace")

    def test_2103_build_is_accepted(self):
        welcome = self.hello(BUILD_2103, name="Fresh")
        self.assertEqual(welcome["version"], 4)
        self.assertIn("player", welcome)
        self.wire.send({"type": "join", "realm": {"kind": "hall"}})
        self.assertEqual(self.wire.until("joined")["realm"], {"kind": "hall"})

    def test_2001_and_1602_clients_still_work(self):
        for build, terrain in ((BUILD_2001, 39), (BUILD_1602, 33)):
            wire = Wire(self.port)
            self.addCleanup(wire.close)
            wire.send({"type": "hello", "version": 4, "name": f"Peer{build}", "build": build})
            self.assertEqual(wire.until("welcome")["home_terrain"], terrain)

    def test_2103_world_version_is_not_clamped(self):
        welcome = self.hello(BUILD_2103, name="Fresh")
        self.assertEqual(welcome["home_terrain"], 39)
        self.wire.send({"type": "join", "realm": {"kind": "home", "owner": welcome["player"]["id"]}})
        self.assertEqual(self.wire.until("joined")["terrain"], 39)

    def test_2103_get_homes_is_the_list_struct(self):
        self.hello(BUILD_2103, name="Fresh")
        self.wire.send({"type": "get_homes"})
        homes = self.wire.until("homes")
        self.assertEqual(list(homes), ["type", "list"])
        self.assertEqual(list(homes["list"]),
                         ["active", "worlds", "slots", "used", "test"])
        decoded = decode_homes_list(homes)
        self.assertEqual(decoded["active"], decoded["worlds"][0][0])
        self.assertEqual(decoded["used"], len(decoded["worlds"]))

    def test_2103_save_round_trips(self):
        self.hello(BUILD_2103)
        payload = snapshot_2001()
        for page in encode_pages(payload):
            self.wire.send(dict(page, type="save_progress"))
        self.wire.until("progress_saved")
        self.wire.send({"type": "get_progress"})
        pages = []
        while True:
            msg = self.wire.recv()
            if msg["type"] != "progress":
                continue
            pages.append(msg)
            if len(pages) == msg["total"]:
                break
        self.assertEqual(decode_pages(pages), payload)

    def test_unknown_2103_frame_is_logged_not_answered(self):
        self.hello(BUILD_2103, name="Fresh")
        self.wire.send({"type": "future_frame", "x": 1})
        # The connection stays usable and no reply frame is invented.
        self.wire.send({"type": "ping", "nonce": 5})
        self.assertEqual(self.wire.until("pong")["nonce"], 5)
        text = self.log_text()
        self.assertIn("2103 future_frame", text)
        self.assertNotIn("(unhandled future_frame)", text)


if __name__ == "__main__":
    unittest.main()
