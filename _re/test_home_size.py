"""Wire tests for joined.home_size; isolated local server, never live saves.

The server subprocess uses a temporary state/capture root and synthetic Hall
and Home cells, like _re/test_server_protocol.py.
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

ROOT = Path(__file__).resolve().parent
PLAYER = "00000000000000000000000000000002"
HOME = {"kind": "home", "owner": PLAYER}
HALL = {"kind": "hall"}
DIM = {"kind": "dimension", "key": "book-0123456789abcdef"}


class HomeSizeWire(unittest.TestCase):
    def free_port(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def start_server(self, home_size):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.port = self.free_port()
        env = dict(os.environ, PEBBLE_PORT=str(self.port),
                   PEBBLE_STATE_DIR=self.tmp.name, PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(synthetic_server_environment(self.tmp.name))
        env.pop("PEBBLE_HOME_SIZE", None)  # the test controls it explicitly
        if home_size is not None:
            env["PEBBLE_HOME_SIZE"] = home_size
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.addCleanup(self.stop_server)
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
        if getattr(self, "wire", None) is not None:
            self.wire.close()
            self.wire = None
        if getattr(self, "proc", None) is not None and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)
        if getattr(self, "proc", None) is not None:
            self.proc.stderr.close()
            self.proc = None

    def join(self, realm):
        self.wire.send({"type": "join", "realm": realm})
        msg = self.wire.until("joined")
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x484F4D45})
        self.wire.wait_pong(0x484F4D45)
        return msg

    def check(self, home_size, expected):
        self.start_server(home_size)
        for realm in (HOME, HALL, DIM):
            with self.subTest(setting=home_size, realm=realm["kind"]):
                msg = self.join(realm)
                if expected is None:
                    self.assertNotIn("home_size", msg)
                else:
                    self.assertEqual(msg.get("home_size"), expected)

    def test_default_is_streamed(self):
        self.check(None, "streamed")

    def test_legacy(self):
        self.check("legacy", "legacy")

    def test_wide(self):
        self.check("wide", "wide")

    def test_streamed(self):
        self.check("streamed", "streamed")

    def test_none_omits_the_field(self):
        self.check("none", None)

    def test_empty_omits_the_field(self):
        self.check("", None)


if __name__ == "__main__":
    unittest.main()
