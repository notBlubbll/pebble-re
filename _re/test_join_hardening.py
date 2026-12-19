"""Join hardening: y=0 overlay cells are never applied, stored or served.

A y=0 cell in a non-Hall overlay resets the 1602 client right after the first
snapshot page (live: a Home join with an air edit at [243, 0, 160]).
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

from _re.test_server_protocol import HALL, HOME, PLAYER, Wire, synthetic_server_environment

ROOT = Path(__file__).resolve().parent


class JoinHardening(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start_server()

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_LEGACY_PLAYER="Test",
                   PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="0", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture_env)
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
        msg = self.wire.until("joined")
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x4A4F494E})
        self.wire.wait_pong(0x4A4F494E)
        return msg

    def read_snapshot(self):
        data = b""
        while True:
            msg = self.wire.until("block_snapshot_cells")
            data += base64.b64decode(msg["cells"])
            if msg["complete"]:
                return data

    def request_snapshot(self):
        self.wire.send({"type": "get_block_snapshot"})
        return self.read_snapshot()

    def decoded(self, data):
        return {(x, y, z) for x, z, y, _state in struct.iter_unpack("<HHBH", data)}

    def home_edits_path(self):
        return Path(self.tmp.name) / ("home_" + PLAYER) / "edits.json"

    def test_home_edit_batch_drops_y0_cells(self):
        self.join(HOME)
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": [
            {"position": [10, 64, 10], "state": 64},
            {"position": [243, 0, 160], "state": 0},
            {"position": [11, 64, 10], "state": 64},
        ]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual([tuple(e["position"]) for e in changed["edits"]],
                         [(10, 64, 10), (11, 64, 10)])
        stored = json.loads(self.home_edits_path().read_text(encoding="utf-8"))["edits"]
        self.assertEqual(sorted(stored), ["10,64,10", "11,64,10"])
        cells = self.decoded(self.request_snapshot())
        self.assertNotIn(0, {pos[1] for pos in cells})
        self.assertIn((10, 64, 10), cells)
        self.assertIn((11, 64, 10), cells)

    def test_home_snapshot_never_serves_stored_y0_row(self):
        path = self.home_edits_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"revision": 7, "edits": {
            "243,0,160": 0, "12,64,12": 32}}), encoding="utf-8")
        self.join(HOME)
        cells = self.decoded(self.request_snapshot())
        self.assertNotIn(0, {pos[1] for pos in cells})
        self.assertIn((12, 64, 12), cells)

    def test_hall_edit_behaviour_unchanged(self):
        self.join(HALL)
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": [
            {"position": [123, 65, 45], "state": 2501},
        ]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual([tuple(e["position"]) for e in changed["edits"]],
                         [(123, 65, 45)])
        # The synthetic Hall fixture is undecodable: raw bytes are preserved
        # and the edit is appended as an ordinary cell, exactly as before.
        data = self.request_snapshot()
        self.assertTrue(data.startswith(base64.b64decode(
            (Path(self.tmp.name) / "hall-cells.txt").read_text().strip())))
        self.assertTrue(data.endswith(struct.pack("<HHBH", 123, 45, 65, 2501)))


if __name__ == "__main__":
    unittest.main()
