"""Wire-level regressions for the 1602 messages that used to be unhandled.

Covers `mirror_glow`, `take_player_head` and `watch_realms`: each message is
accepted without disconnecting, produces the frames the official server was
captured sending (or documented silence), and is never logged as unhandled.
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
HALL = {"kind": "hall"}


class UnhandledMessages(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
                   PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_ADMIN_API_PORT="", PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture_env)
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                self.wire, self.player_id = self.connect("Test")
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
        logs = sorted(Path(self.tmp.name).glob("server-*.log"),
                      key=lambda p: p.stat().st_mtime)
        text = logs[-1].read_text(encoding="utf-8", errors="replace") if logs else ""
        for name in ("mirror_glow", "take_player_head", "watch_realms"):
            self.assertNotIn(f"(unhandled {name})", text)
        self.tmp.cleanup()

    def connect(self, name):
        wire = Wire(self.port)
        wire.send({"type": "hello", "version": 4, "name": name})
        welcome = wire.until("welcome")
        return wire, welcome["player"]["id"]

    def join(self, wire, realm):
        wire.send({"type": "join", "realm": realm})
        return wire.until("joined")

    def pose(self, wire, position):
        wire.send({"type": "pose", "position": position, "yaw": 0.0})
        wire.send({"type": "ping", "nonce": 7})
        wire.wait_pong(7)

    def drain_until_pong(self, wire, nonce):
        seen = []
        while True:
            msg = wire.recv()
            if msg["type"] == "pong" and msg.get("nonce") == nonce:
                return seen
            seen.append(msg["type"])

    def test_mirror_glow_relays_charge_to_realm_peers(self):
        peer, _ = self.connect("Peer")
        self.addCleanup(peer.close)
        self.join(self.wire, HALL)
        self.join(peer, HALL)
        self.pose(peer, [3.0, 65.0, 4.0])
        self.pose(self.wire, [1.0, 65.0, 2.0])
        self.wire.send({"type": "mirror_glow", "charge": 33})
        glow = peer.until("mirror_glow")
        self.assertEqual(glow["realm"], HALL)
        self.assertEqual(glow["charge"], 33)
        self.assertEqual(glow["feet"], [1.0, 65.0, 2.0])

    def test_mirror_glow_full_charge_still_joins_home(self):
        self.join(self.wire, HALL)
        self.wire.send({"type": "mirror_glow", "charge": 255})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], {"kind": "home", "owner": self.player_id})

    def test_mirror_glow_rejects_malformed_charge(self):
        self.join(self.wire, HALL)
        self.wire.send({"type": "mirror_glow", "charge": "255"})
        self.wire.send({"type": "ping", "nonce": 31})
        seen = self.drain_until_pong(self.wire, 31)
        self.assertNotIn("joined", seen)

    def test_watch_realms_streams_and_stops_watched_poses(self):
        peer, peer_id = self.connect("Peer")
        self.addCleanup(peer.close)
        self.join(self.wire, HALL)
        self.join(peer, HALL)
        self.pose(self.wire, [1.0, 65.0, 1.0])
        self.pose(peer, [10.0, 65.0, 10.0])
        self.wire.send({"type": "watch_realms", "realms": [HALL]})
        snap = self.wire.until("watched_poses")
        self.assertEqual(snap["realm"], HALL)
        self.assertIn(peer_id, [p["id"] for p in snap["players"]])
        self.assertEqual(len(snap["motions"]), len(snap["players"]))
        self.pose(peer, [11.0, 65.0, 11.0])
        upd = self.wire.until("watched_poses")
        by_id = {p["id"]: p for p in upd["players"]}
        self.assertEqual(by_id[peer_id]["position"], [11.0, 65.0, 11.0])
        # Unwatching stops the stream: drain whatever was already queued, then
        # make sure a fresh peer pose produces no watched_poses before the pong.
        self.wire.send({"type": "watch_realms", "realms": []})
        self.wire.send({"type": "ping", "nonce": 98})
        self.drain_until_pong(self.wire, 98)
        self.pose(peer, [12.0, 65.0, 12.0])
        self.wire.send({"type": "ping", "nonce": 99})
        self.assertNotIn("watched_poses", self.drain_until_pong(self.wire, 99))

    def test_watch_realms_rejects_malformed_list(self):
        self.join(self.wire, HALL)
        self.wire.send({"type": "watch_realms", "realms": [{"kind": "moon"}]})
        error = self.wire.until("error")
        self.assertEqual(error["message"], "Invalid realm watch list.")

    def test_take_player_head_is_rejected_with_official_shape(self):
        self.join(self.wire, HALL)
        request = 123456789
        self.wire.send({"type": "take_player_head", "realm": HALL,
                        "request": request, "position": [88, 69, 64]})
        rejected = self.wire.until("player_head_edit_rejected")
        self.assertEqual(rejected["realm"], HALL)
        self.assertEqual(rejected["request"], request)
        self.assertEqual(rejected["reason"],
                         "Join an editable world before placing or taking a player head.")

    def test_take_player_head_in_home_reports_missing_head(self):
        self.join(self.wire, {"kind": "home", "owner": self.player_id})
        self.wire.send({"type": "take_player_head", "realm": {"kind": "home", "owner": self.player_id},
                        "request": 5, "position": [10, 65, 10]})
        rejected = self.wire.until("player_head_edit_rejected")
        self.assertEqual(rejected["reason"], "No player head is placed there.")


if __name__ == "__main__":
    unittest.main()
