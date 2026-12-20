"""Wire-level regressions for the Hall Home portal entry volume.

The 1602 client peeks Home whenever the player merely LOOKS at the Home
portal, so a peek must never open the portal or join Home. Entry happens only
when the feet are inside the portal stand block (default (64,65,64)); adjacent
and diagonal blocks, and the portal exit you arrive on when returning to the
Hall, must not trigger. Runs the real server process against disposable
geometry fixtures and never touches live saves.
"""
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

from _re.test_server_protocol import Wire, synthetic_server_environment

ROOT = Path(__file__).resolve().parent
PLAYER = "00000000000000000000000000000002"
HOME = {"kind": "home", "owner": PLAYER}
HALL = {"kind": "hall"}
INSIDE = [64.5, 65.5, 64.5]
OUTSIDE = [70.0, 65.0, 64.0]


class HomePortal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        reference = Path(self.tmp.name) / "reference.jsonl"
        reference.write_text("", encoding="utf-8")
        self.reference = reference
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.extra_env = {}
        self.start_server()

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_REFERENCE_CAPTURE=str(self.reference),
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
                   PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture_env)
        env.update(self.extra_env)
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
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.wire.until("welcome")

    def stop_server(self):
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()

    def tearDown(self):
        self.stop_server()
        self.tmp.cleanup()

    def join(self, realm):
        self.wire.send({"type": "join", "realm": realm})
        return self.wire.until("joined")

    def pose(self, position):
        self.wire.send({"type": "pose", "position": position, "yaw": 0.0})

    def flush(self):
        """Collect every frame up to a pong (the server is sequential)."""
        self.wire.send({"type": "ping", "nonce": 12345})
        seen = list(self.wire.pending)
        self.wire.pending.clear()
        while True:
            msg = self.wire.recv()
            seen.append(msg)
            if msg["type"] == "pong":
                return seen

    def peek_home(self, request=7):
        self.wire.send({"type": "peek_realm", "realm": HOME, "request": request})
        return self.flush()

    def assert_no_home_entry(self, seen):
        types = [m["type"] for m in seen]
        self.assertIn("realm_peek", types)
        self.assertNotIn("home_portal_opened", types)
        self.assertFalse([m for m in seen if m["type"] == "joined"
                          and m["realm"].get("kind") == "home"],
                         "peek must not join Home")

    def test_peek_from_hall_never_enters_home(self):
        self.join(HALL)
        for position in (OUTSIDE, [65.5, 65.0, 64.5], [64.5, 65.0, 65.5],
                         [63.5, 65.0, 63.5], [64.5, 66.5, 64.5]):
            self.pose(position)
            self.assert_no_home_entry(self.peek_home())

    def test_inside_portal_block_enters_home(self):
        self.join(HALL)
        self.pose(OUTSIDE)
        self.pose(INSIDE)
        opened = self.wire.until("home_portal_opened")
        self.assertEqual(opened["owner"], PLAYER)
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], HOME)

    def test_adjacent_and_diagonal_blocks_do_not_enter(self):
        self.join(HALL)
        for position in ([63.2, 65.5, 64.5], [65.2, 65.5, 64.5],
                         [64.5, 65.5, 63.2], [64.5, 65.5, 65.2],
                         [65.2, 65.5, 65.2], [63.2, 65.5, 63.2]):
            self.pose(position)
            seen = self.flush()
            self.assertFalse([m for m in seen if m["type"] == "joined"],
                             f"position {position} must not enter Home")
            self.assertNotIn("home_portal_opened", [m["type"] for m in seen])

    def test_portal_exit_does_not_bounce_until_leaving(self):
        self.join(HOME)
        self.join(HALL)
        self.pose(INSIDE)
        seen = self.flush()
        self.assertNotIn("joined", [m["type"] for m in seen],
                         "arriving on the portal exit must not bounce into Home")
        self.pose(OUTSIDE)
        self.pose(INSIDE)
        self.assertEqual(self.wire.until("joined")["realm"], HOME)

    def test_explicit_join_inside_keeps_home_portal_opened(self):
        self.join(HALL)
        self.pose(INSIDE)  # disarmed on Hall entry: no automatic open
        self.flush()
        self.wire.send({"type": "join", "realm": HOME})
        self.assertEqual(self.wire.until("home_portal_opened")["owner"], PLAYER)
        self.assertEqual(self.wire.until("joined")["realm"], HOME)

    def test_mirror_glow_255_still_joins_home(self):
        self.join(HALL)
        self.wire.send({"type": "mirror_glow", "charge": 255})
        self.assertEqual(self.wire.until("joined")["realm"], HOME)

    def test_portal_volume_is_configurable(self):
        self.stop_server()
        self.extra_env = {"PEBBLE_HOME_PORTAL_MIN": "70,65,60",
                          "PEBBLE_HOME_PORTAL_MAX": "71,66,61"}
        self.start_server()
        self.join(HALL)
        self.pose(OUTSIDE)
        self.pose([70.5, 65.5, 60.5])
        self.assertEqual(self.wire.until("joined")["realm"], HOME)


if __name__ == "__main__":
    unittest.main()
