"""Wire tests for realm props and placed player heads (Python parity server).

Mirrors the C# checks: editor echo, peer relay, list, clear, durability across
a restart stand-in, head ack/relay/list/idempotent retry, Hall and Home
rejections and the take path.
"""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

from _re.test_server_protocol import HALL, HOME, Wire, synthetic_server_environment

ROOT = Path(__file__).resolve().parent
PROP = "{\"kind\":\"Items\",\"slots\":[]}"


class RealmPropsHeads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.proc = None
        self.start_server()
        self.wires = []
        self.a = self.connect("Test")
        self.b = self.connect("OfflineTest2")

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_LEGACY_PLAYER="Test",
                   PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test,OfflineTest2", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture)
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                probe = Wire(self.port)
                probe.close()
                return
            except OSError:
                if self.proc.poll() is not None:
                    self.fail(self.proc.stderr.read().decode())
                time.sleep(.05)
        self.fail("server did not start")

    def stop_server(self):
        for wire in self.wires:
            try:
                wire.close()
            except OSError:
                pass
        self.wires.clear()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()

    def restart(self):
        self.stop_server()
        self.start_server()
        self.a = self.connect("Test")
        self.b = self.connect("OfflineTest2")

    def tearDown(self):
        try:
            self.stop_server()
        finally:
            self.tmp.cleanup()

    def connect(self, name):
        wire = Wire(self.port)
        self.wires.append(wire)
        wire.send({"type": "hello", "version": 4, "name": name})
        wire.until("welcome")
        return wire

    def join(self, wire, realm):
        wire.send({"type": "join", "realm": realm})
        msg = wire.until("joined")
        # Drain the notice window so later frames cannot race the pong.
        wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        wire.send({"type": "ping", "nonce": 0x50524F50})
        wire.wait_pong(0x50524F50)
        return msg

    def wait_pong(self, wire, nonce):
        wire.send({"type": "ping", "nonce": nonce})
        wire.wait_pong(nonce)

    # ---- props ----------------------------------------------------------

    def test_prop_edit_echo_relay_list_clear_and_durability(self):
        self.join(self.a, HOME)
        self.join(self.b, HOME)
        pos = [40, 70, 40]
        self.a.send({"type": "edit_realm_prop", "realm": HOME, "position": pos,
                     "expected": 0, "prop": PROP, "clear": False})
        echo = self.a.until("realm_prop_changed")
        peer = self.b.until("realm_prop_changed")
        self.assertEqual((echo["realm"], echo["position"], echo["prop"], echo["clear"]),
                         (HOME, pos, PROP, False))
        self.assertEqual(peer["by"], echo["by"])
        self.a.send({"type": "get_realm_props", "realm": HOME, "after": None})
        listed = self.a.until("realm_props")
        self.assertEqual(listed["entries"], [{"position": pos, "prop": PROP}])
        self.assertIsNone(listed["next"])

        # A restart stand-in: a new process reloads the per-realm STATE file.
        self.restart()
        self.join(self.a, HOME)
        self.a.send({"type": "get_realm_props", "realm": HOME, "after": None})
        self.assertEqual(self.a.until("realm_props")["entries"],
                         [{"position": pos, "prop": PROP}])

        self.a.send({"type": "edit_realm_prop", "realm": HOME, "position": pos,
                     "expected": 0, "prop": None, "clear": True})
        cleared = self.a.until("realm_prop_changed")
        self.assertTrue(cleared["clear"])
        self.assertIsNone(cleared["prop"])
        self.a.send({"type": "get_realm_props", "realm": HOME, "after": None})
        self.assertEqual(self.a.until("realm_props")["entries"], [])

    # ---- heads ----------------------------------------------------------

    def test_head_place_ack_relay_list_idempotent_retry_and_take(self):
        self.join(self.a, HOME)
        self.join(self.b, HOME)
        pos = [41, 70, 41]
        frame = {"type": "place_player_head", "realm": HOME, "request": 4242,
                 "position": pos, "yaw": 3, "height": 1, "seal": None}
        self.a.send(frame)
        ack = self.a.until("player_head_placed")
        relay = self.b.until("placed_player_head")
        self.assertEqual((ack["request"], ack["position"], ack["owner"]),
                         (4242, pos, ack["owner"]))
        self.assertEqual(relay["head"]["position"], pos)
        self.b.send({"type": "get_player_heads", "realm": HOME, "after": None})
        heads = self.b.until("player_heads")
        self.assertEqual(len(heads["heads"]), 1)
        self.assertEqual((heads["heads"][0]["position"], heads["heads"][0]["yaw"],
                          heads["heads"][0]["height"]), (pos, 3, 1))

        # The same request is retried until a reply arrives; retrying must not
        # duplicate the stored head.
        self.a.send(frame)
        self.assertEqual(self.a.until("player_head_placed")["request"], 4242)
        self.b.send({"type": "get_player_heads", "realm": HOME, "after": None})
        self.assertEqual(len(self.b.until("player_heads")["heads"]), 1)

        self.b.send({"type": "take_player_head", "realm": HOME, "request": 4245,
                     "position": pos})
        self.assertEqual(self.b.until("player_head_taken")["request"], 4245)
        self.b.send({"type": "get_player_heads", "realm": HOME, "after": None})
        self.assertEqual(self.b.until("player_heads")["heads"], [])

    def test_head_rejections_use_the_captured_reasons(self):
        self.join(self.a, HALL)
        self.a.send({"type": "place_player_head", "realm": HALL,
                     "request": 2286527319, "position": [67, 65, 71],
                     "yaw": 14, "height": 0, "seal": None})
        hall = self.a.until("player_head_edit_rejected")
        self.assertEqual(hall["request"], 2286527319)
        self.assertIn("editable", hall["reason"])

        self.join(self.a, HOME)
        self.a.send({"type": "place_player_head", "realm": HOME, "request": 4244,
                     "position": [41, 70], "yaw": 0, "height": 0, "seal": None})
        home = self.a.until("player_head_edit_rejected")
        self.assertEqual((home["request"], home["reason"]),
                         (4244, "Invalid player head placement."))

    def test_heads_survive_restart(self):
        self.join(self.a, HOME)
        self.a.send({"type": "place_player_head", "realm": HOME, "request": 7,
                     "position": [42, 70, 42], "yaw": 0, "height": 0, "seal": None})
        self.a.until("player_head_placed")
        self.restart()
        self.join(self.a, HOME)
        self.a.send({"type": "get_player_heads", "realm": HOME, "after": None})
        heads = self.a.until("player_heads")["heads"]
        self.assertEqual([h["position"] for h in heads], [[42, 70, 42]])


if __name__ == "__main__":
    unittest.main()
