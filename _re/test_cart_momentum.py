"""Wire regressions for the official minecart dismount handshake.

The 1602 client keeps simulating a cart after its rider exits (it keeps
sending ``move_vehicle`` frames). The official server supports that by
re-broadcasting the parked vehicle in ``vehicle_news`` (with ``held:true``)
and then releasing network authority with a final ``vehicle_moved`` whose
``state`` is null; it does not answer a successful dismount with
``vehicle_ride``. The private servers must mirror that sequence or the
client stops the cart dead on exit.
"""
import json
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
VID = 424242
CART = {"kind": 0, "stack": {"id": 315, "n": 1}, "p": [12.0, 70.0, 12.0],
        "yaw": 0.5, "cell": [12, 70, 12]}


def drain(wire, predicate, limit=500):
    """Yield frames in arrival order up to (and including) the first match."""
    seen = []
    while wire.pending:
        msg = wire.pending.pop(0)
        seen.append(msg)
        if predicate(msg):
            return seen
    for _ in range(limit):
        msg = wire.recv()
        seen.append(msg)
        if predicate(msg):
            return seen
    raise AssertionError("expected frame not received")


def of_type(name):
    return lambda msg: msg.get("type") == name


class CartMomentum(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name, PEBBLE_REFERENCE_CAPTURE="",
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
                   PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="Test,Test2", PEBBLE_UNTAGGED_CHAT="",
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
        self.other = None
        self.wire.send({"type": "hello", "version": 4, "name": "Test"})
        self.wire.until("welcome")

    def tearDown(self):
        self.wire.close()
        if self.other is not None:
            self.other.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()
        self.tmp.cleanup()

    def join(self, wire, realm):
        wire.send({"type": "join", "realm": realm})
        wire.until("joined")
        wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        wire.send({"type": "ping", "nonce": 0x4A4F494E})
        wire.wait_pong(0x4A4F494E)

    def second_client(self):
        self.other = Wire(self.port)
        self.other.send({"type": "hello", "version": 4, "name": "Test2"})
        other_id = self.other.until("welcome")["player"]["id"]
        self.join(self.other, HOME)
        self.join(self.wire, HOME)
        return other_id

    def place_and_ride(self):
        self.wire.send({"type": "place_vehicle", "realm": HOME,
                        "vehicle": {"id": VID, "state": CART}})
        for wire in (self.wire, self.other):
            self.assertEqual(wire.until("vehicle_placed")["id"], VID)
            news = wire.until("vehicle_news")
            self.assertEqual(news["vehicles"], [{"id": VID, "state": CART, "held": True}])
        self.wire.send({"type": "ride_vehicle", "realm": HOME, "id": VID,
                        "on": True, "state": None})
        self.assertEqual(self.wire.until("vehicle_ride")["ok"], True)
        for wire in (self.wire, self.other):
            self.assertEqual(wire.until("vehicle_news")["vehicles"][0]["rider"], PLAYER)

    def test_dismount_matches_official_handshake_and_keeps_momentum(self):
        self.second_client()
        self.place_and_ride()
        moving = dict(CART, p=[13.0, 70.0, 12.5], along=0.25,
                      v=[0.5, 0.0, -2.0])
        self.wire.send({"type": "move_vehicle", "realm": HOME, "id": VID,
                        "state": moving})
        for wire in (self.wire, self.other):
            self.assertEqual(wire.until("vehicle_moved")["state"], moving)

        # Official dismount state carries position/rail offset but no velocity.
        parked = dict(CART, p=[13.0, 70.0, 12.5], along=0.25)
        self.wire.send({"type": "ride_vehicle", "realm": HOME, "id": VID,
                        "on": False, "state": parked})
        for wire in (self.wire, self.other):
            frames = drain(wire, lambda m: m.get("type") == "vehicle_moved"
                           and m.get("state") is None)
            self.assertEqual([m["type"] for m in frames if m["type"] == "vehicle_ride"], [])
            news = [m for m in frames if m["type"] == "vehicle_news"][-1]
            entry = news["vehicles"][0]
            self.assertEqual(entry["state"], parked)
            self.assertNotIn("rider", entry)
            self.assertIs(entry["held"], True)
            release = frames[-1]
            self.assertEqual((release["id"], release["by"]), (VID, PLAYER))

        # The riderless cart keeps its momentum: the client's next simulated
        # move is still relayed to everyone and persisted.
        rolled = dict(moving, p=[14.0, 70.0, 12.5], along=0.75,
                      v=[0.5, 0.0, -2.0])
        self.wire.send({"type": "move_vehicle", "realm": HOME, "id": VID,
                        "state": rolled})
        for wire in (self.wire, self.other):
            self.assertEqual(wire.until("vehicle_moved")["state"], rolled)
        self.wire.send({"type": "get_vehicles", "realm": HOME, "after": None})
        stored = self.wire.until("vehicles")["vehicles"][0]
        self.assertEqual(stored["state"], rolled)
        self.assertNotIn("rider", stored)

    def test_realm_leave_news_marks_vehicle_held(self):
        self.second_client()
        self.place_and_ride()
        self.wire.send({"type": "join", "realm": {"kind": "hall"}})
        self.wire.until("joined")
        cleared = self.other.until("vehicle_news")
        self.assertNotIn("rider", cleared["vehicles"][0])
        self.assertIs(cleared["vehicles"][0]["held"], True)


if __name__ == "__main__":
    unittest.main()
