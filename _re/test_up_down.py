"""Wire-level checks for /up and /down vertical teleports; never touches live saves."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from _re.test_server_protocol import HALL, Wire, synthetic_server_environment

ROOT = Path(__file__).resolve().parent


class UpDownHarness(unittest.TestCase):
    extra_env = {}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        self.reference = Path(self.tmp.name) / "reference.jsonl"
        self.reference.write_text("", encoding="utf-8")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_REFERENCE_CAPTURE=str(self.reference),
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
                   PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="Test,OfflineTest2",
                   PEBBLE_UNTAGGED_CHAT="", PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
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

    def tearDown(self):
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()
        self.tmp.cleanup()

    def join(self, pose=True):
        self.wire.send({"type": "join", "realm": HALL})
        msg = self.wire.until("joined")
        if pose:
            # First pose arms the per-client notice window (delay is 0 in tests);
            # wait for its pong before the next command can race this pose.
            self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
            self.wire.send({"type": "ping", "nonce": 0x4A4F494E})
            self.wire.wait_pong(0x4A4F494E)
        return msg

    def reply(self):
        msg = self.wire.until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]


class UpDownCommands(UpDownHarness):
    def test_up_and_down_move_from_the_latest_position(self):
        self.join()
        self.wire.send({"type": "pose", "position": [10.5, 65.0, 20.25], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": ".up 5", "global": True})
        self.assertEqual(self.wire.until("teleported")["target"], [10.5, 70.0, 20.25])
        self.assertEqual(self.reply(), "Teleported to 10.500, 70.000, 20.250.")
        self.wire.send({"type": "chat", "text": ".down 3"})
        self.assertEqual(self.wire.until("teleported")["target"], [10.5, 67.0, 20.25])
        self.assertEqual(self.reply(), "Teleported to 10.500, 67.000, 20.250.")
        self.wire.send({"type": "channel_chat", "text": "/up 2", "global": True})
        self.assertEqual(self.wire.until("teleported")["target"], [10.5, 69.0, 20.25])
        self.assertEqual(self.reply(), "Teleported to 10.500, 69.000, 20.250.")
        self.wire.send({"type": "chat", "text": "/down 4"})
        self.assertEqual(self.wire.until("teleported")["target"], [10.5, 65.0, 20.25])
        self.assertEqual(self.reply(), "Teleported to 10.500, 65.000, 20.250.")

    def test_usage_replies(self):
        self.join()
        self.wire.send({"type": "pose", "position": [1.0, 2.0, 3.0], "yaw": 0})
        cases = [(".up", "/up"), (".up abc", "/up"), (".up 0", "/up"), (".up -2", "/up"),
                 (".up 1025", "/up"), (".up 1.5", "/up"), (".up 5 6", "/up"),
                 ("/down", "/down"), ("/down nope", "/down"), ("/down 0", "/down"),
                 ("/down -1", "/down"), ("/down 2048", "/down")]
        for text, head in cases:
            self.wire.send({"type": "chat", "text": text})
            self.assertEqual(self.reply(), f"Use {head} <blocks> (1-1024).", text)

    def test_limits_accept_one_and_1024(self):
        self.join()
        self.wire.send({"type": "pose", "position": [1.0, 2.0, 3.0], "yaw": 0})
        self.wire.send({"type": "chat", "text": ".up 1"})
        self.assertEqual(self.wire.until("teleported")["target"], [1.0, 3.0, 3.0])
        self.assertEqual(self.reply(), "Teleported to 1.000, 3.000, 3.000.")
        self.wire.send({"type": "chat", "text": "/down 1024"})
        self.assertEqual(self.wire.until("teleported")["target"], [1.0, -1021.0, 3.0])
        self.assertEqual(self.reply(), "Teleported to 1.000, -1021.000, 3.000.")

    def test_no_position_reply(self):
        self.join(pose=False)
        self.wire.send({"type": "chat", "text": ".up 5"})
        self.assertEqual(self.reply(), "Position is not available yet.")
        self.wire.send({"type": "chat", "text": "/down 3"})
        self.assertEqual(self.reply(), "Position is not available yet.")


class UpDownCommandsNonAdmin(UpDownHarness):
    extra_env = {"PEBBLE_ADMIN_USERS": ""}

    def test_up_down_share_tp_gating(self):
        self.join()
        self.wire.send({"type": "pose", "position": [4.0, 5.0, 6.0], "yaw": 0})
        self.wire.send({"type": "chat", "text": ".tp 4 9 6"})
        self.assertEqual(self.wire.until("teleported")["target"], [4.0, 9.0, 6.0])
        self.assertEqual(self.reply(), "Teleported to 4.000, 9.000, 6.000.")
        self.wire.send({"type": "chat", "text": ".up 4"})
        self.assertEqual(self.wire.until("teleported")["target"], [4.0, 13.0, 6.0])
        self.assertEqual(self.reply(), "Teleported to 4.000, 13.000, 6.000.")


if __name__ == "__main__":
    unittest.main()
