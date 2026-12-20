"""Wire-level checks for the player profile RESET (`reset_profile`).

Captured official flow (docs/protocol/PROTOCOL.md): the client sends
``{"type":"reset_profile","confirmation":"RESET"}``, the server wipes the game
profile, answers ``{"type":"profile_reset"}`` and closes the connection; the
client reconnects with the same token into a brand-new Home.
"""
import base64
import gzip
import hashlib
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
NAME = "ResetTester"
OTHER = "ResetOther"
DIM = {"kind": "dimension", "key": "book-0123456789abcdef"}


def ident(name):
    return hashlib.sha256(("pebble-local-guest:" + name.casefold()).encode()).hexdigest()[:32]


def home_of(name):
    return {"kind": "home", "owner": ident(name)}


def gzip_payload(payload):
    return gzip.compress(json.dumps(payload, separators=(",", ":")).encode())


class ResetProfile(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name)
        self.reference = self.state / "reference.jsonl"
        # One reference dimension with its own terrain version (9): a reset must
        # never rewrite the terrain metadata of other realms.
        self.reference.write_text(json.dumps({
            "dir": "S>C",
            "b64": base64.b64encode(json.dumps({
                "type": "dimension_directory",
                "dimensions": [{"key": DIM["key"], "title": "Test realm",
                                "seed": 42, "terrain": 9}],
            }).encode()).decode(),
        }) + "\n", encoding="utf-8")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.extra = []
        self.start_server()
        self.wire = self.connect(NAME)
        self.welcome = self.wire.until("welcome")

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_REFERENCE_CAPTURE=str(self.reference),
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(synthetic_server_environment(self.tmp.name))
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

    def tearDown(self):
        for wire in self.extra:
            try:
                wire.close()
            except OSError:
                pass
        try:
            self.wire.close()
        except OSError:
            pass
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()
        self.tmp.cleanup()

    def connect(self, name):
        wire = Wire(self.port)
        self.extra.append(wire)
        wire.send({"type": "hello", "version": 4, "name": name})
        return wire

    def join(self, wire, realm):
        wire.send({"type": "join", "realm": realm})
        return wire.until("joined")

    def ping(self, wire):
        nonce = (int(time.time() * 1000) % 1000000) | 0x400000
        wire.send({"type": "ping", "nonce": nonce})
        wire.wait_pong(nonce)

    def reply(self, wire):
        msg = wire.until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]

    def upload_progress(self, wire, payload):
        zipped = gzip_payload(payload)
        chunks = [zipped[i:i + 7500] for i in range(0, len(zipped), 7500)]
        for i, chunk in enumerate(chunks):
            wire.send({"type": "save_progress", "index": i, "total": len(chunks),
                       "data": base64.b64encode(chunk).decode()})
        wire.until("progress_saved")

    def populate_home(self, wire, name):
        """Write every per-account Home store a reset has to erase."""
        home = home_of(name)
        self.join(wire, home)
        wire.send({"type": "edit_blocks", "realm": home, "edits": [
            {"position": [5, 70, 5], "state": 64}]})
        wire.until("blocks_changed")
        sign = {"facing": 5, "mount": 0, "elevation": 0,
                "front": ["reset", "", "", ""], "back": ["", "", "", ""]}
        wire.send({"type": "edit_sign", "realm": home, "position": [6, 70, 5],
                   "expected": 0, "sign": sign})
        wire.until("sign_changed")
        wire.send({"type": "edit_realm_prop", "realm": home, "position": [8, 70, 5],
                   "expected": 0, "prop": "{\"kind\":\"Items\"}", "clear": False})
        wire.until("realm_prop_changed")
        wire.send({"type": "place_player_head", "realm": home, "request": 2,
                   "position": [9, 70, 5], "yaw": 0, "height": 0, "seal": None})
        wire.until("player_head_placed")
        top = [7, 70, 7]
        wire.send({"type": "open_chest", "realm": home, "request": 1, "cells": [top]})
        wire.until("chest_opened")
        wire.send({"type": "chest_part", "realm": home, "request": 1,
                   "store": {"position": top, "items": [{"slot": 0, "id": 3, "n": 3}]}})
        wire.send({"type": "close_chest", "realm": home, "request": 1, "changed": True})
        wire.until("chest_prepared")
        wire.until("chests_changed")
        wire.until("chest_committed")
        wire.send({"type": "place_vehicle", "realm": home, "vehicle": {
            "id": 424242, "state": {"kind": 1, "p": [1.0, 2.0, 3.0], "yaw": 0.5},
            "held": False}})
        wire.until("vehicle_placed")
        wire.until("vehicle_news")
        item = {"id": 555001, "stack": {"id": 3, "n": 1},
                "p": [1.0, 2.0, 3.0], "delay": 0.0}
        wire.send({"type": "drop_ground_item", "realm": home, "item": item})
        wire.until("ground_dropped")
        wire.until("ground_news")
        wire.send({"type": "pose", "position": [10.0, 70.0, 10.0], "yaw": 0.0})
        wire.send({"type": "channel_chat", "text": ".setspawn", "global": True})
        self.assertIn("Spawn point set", self.reply(wire))
        self.upload_progress(wire, {"inventory": {"main": [{"id": 1, "n": 1}]},
                                    "location": {"realm": home, "feet": [5.0, 70.0, 5.0]}})

    def test_reset_wipes_profile_keeps_account_realms_and_other_players(self):
        me = ident(NAME)
        other = ident(OTHER)
        home = home_of(NAME)

        # Another player's profile must survive the reset untouched.
        other_wire = self.connect(OTHER)
        other_wire.until("welcome")
        self.join(other_wire, home_of(OTHER))
        other_wire.send({"type": "edit_blocks", "realm": home_of(OTHER),
                         "edits": [{"position": [3, 70, 3], "state": 64}]})
        other_wire.until("blocks_changed")
        self.upload_progress(other_wire, {"inventory": {"main": [{"id": 2, "n": 1}]}})

        self.populate_home(self.wire, NAME)

        # A dimension realm is not part of the Home profile.
        dim_joined = self.join(self.wire, DIM)
        self.assertEqual(dim_joined["terrain"], 9)
        self.wire.send({"type": "edit_blocks", "realm": DIM,
                        "edits": [{"position": [9, 70, 9], "state": 64}]})
        self.wire.until("blocks_changed")
        self.wire.send({"type": "edit_realm_prop", "realm": DIM,
                        "position": [10, 70, 9], "expected": 0,
                        "prop": "{\"kind\":\"Items\"}", "clear": False})
        self.wire.until("realm_prop_changed")
        self.join(self.wire, home)

        # Per-account files the wire flow does not write directly.
        player_path = self.state / f"player-{me}.json"
        player = json.loads(player_path.read_text(encoding="utf-8"))
        player.update({"inventory_slot": "creative",
                       "pending_realm": {"kind": "dimension", "key": DIM["key"]},
                       "mode_before_creative": "survival"})
        player_path.write_text(json.dumps(player), encoding="utf-8")
        creative_pages = [{"type": "progress", "index": 0, "total": 1,
                           "data": base64.b64encode(gzip_payload({"marker": "creative"})).decode()}]
        (self.state / f"progress-{me}-creative.json").write_text(
            json.dumps(creative_pages), encoding="utf-8")
        (self.state / f"clipboard-{me}.json").write_text(
            json.dumps({"version": 1, "origin": [0, 0, 0], "min": [0, 0, 0],
                        "size": [1, 1, 1], "cells": [[64, None, 1]]}), encoding="utf-8")
        self.assertTrue((self.state / f"home_{me}" / "edits.json").is_file())
        self.assertTrue((self.state / f"home_{me}" / "props.json").is_file())
        self.assertTrue((self.state / f"home_{me}" / "heads.json").is_file())

        # Wrong confirmation: nothing is wiped and the connection stays open.
        self.wire.send({"type": "reset_profile", "confirmation": "reset"})
        self.ping(self.wire)
        self.assertFalse([m for m in self.wire.pending if m.get("type") == "profile_reset"])
        self.assertTrue((self.state / f"home_{me}" / "edits.json").is_file())
        self.assertTrue(player_path.is_file())
        self.assertTrue((self.state / f"progress-{me}.json").is_file())

        # RESET: profile_reset, then the server closes the connection.
        self.wire.send({"type": "reset_profile", "confirmation": "RESET"})
        self.assertEqual(self.wire.until("profile_reset"), {"type": "profile_reset"})
        with self.assertRaises((EOFError, OSError)):
            self.wire.recv()

        # The Home profile is gone; the account, dimensions and other players stay.
        self.assertFalse((self.state / f"home_{me}").exists())
        self.assertFalse((self.state / f"home_{me}" / "props.json").exists())
        self.assertFalse((self.state / f"home_{me}" / "heads.json").exists())
        dim_props = json.loads((self.state / "realm_book-0123456789abcdef" / "props.json")
                               .read_text(encoding="utf-8"))["entries"]
        self.assertIn([10, 70, 9], [entry["position"] for entry in dim_props])
        for name in (f"progress-{me}.json", f"progress-{me}-creative.json",
                     f"player-{me}.json", f"clipboard-{me}.json"):
            self.assertFalse((self.state / name).exists(), name)
        self.assertTrue((self.state / f"home_{other}" / "edits.json").is_file())
        self.assertTrue((self.state / f"progress-{other}.json").is_file())
        dim_edits = json.loads((self.state / "realm_book-0123456789abcdef" / "edits.json")
                              .read_text(encoding="utf-8"))["edits"]
        self.assertIn("9,70,9", dim_edits)

        # Reconnect: fresh welcome seed, empty progress, fresh Home at revision 0.
        wire = self.connect(NAME)
        welcome = wire.until("welcome")
        self.assertNotEqual(welcome["home_seed"], self.welcome["home_seed"])
        self.assertEqual(welcome["home_terrain"], 33)
        wire.send({"type": "get_progress"})
        self.assertEqual(wire.until("progress"),
                         {"type": "progress", "index": 0, "total": 0, "data": ""})
        joined = self.join(wire, home)
        self.assertEqual(joined["seed"], welcome["home_seed"])
        self.assertEqual(joined["terrain"], 33)
        self.assertEqual(joined["revision"], 0)
        wire.send({"type": "get_block_snapshot", "realm": home})
        snapshot = wire.until("block_snapshot_cells")
        self.assertEqual(snapshot["revision"], 0)
        self.assertEqual(snapshot["cells"], "")
        wire.send({"type": "get_signs", "realm": home})
        self.assertEqual(wire.until("signs")["entries"], [])
        wire.send({"type": "get_realm_props", "realm": home, "after": None})
        self.assertEqual(wire.until("realm_props")["entries"], [])
        wire.send({"type": "get_player_heads", "realm": home, "after": None})
        self.assertEqual(wire.until("player_heads")["heads"], [])
        wire.send({"type": "get_chests", "realm": home})
        wire.until("grave_owned")
        self.assertEqual(wire.until("chests")["entries"], [])
        wire.send({"type": "get_vehicles", "realm": home})
        self.assertEqual(wire.until("vehicles")["vehicles"], [])
        wire.send({"type": "get_ground_items", "realm": home, "after": None})
        self.assertEqual(wire.until("ground_items")["items"], [])

        # The dimension's own terrain metadata and edits are untouched.
        dim_joined = self.join(wire, DIM)
        self.assertEqual(dim_joined["terrain"], 9)

    def test_reset_replaces_the_legacy_seed_of_the_fixed_account(self):
        # "Test" is the legacy fixed identity; its first Home uses the
        # configured legacy seed (42), but a reset must hand it a new world.
        fixed = "00000000000000000000000000000002"
        wire = self.connect("Test")
        welcome = wire.until("welcome")
        self.assertEqual(welcome["home_seed"], 42)
        self.assertEqual(welcome["home_terrain"], 8)
        self.join(wire, {"kind": "home", "owner": fixed})
        wire.send({"type": "reset_profile", "confirmation": "RESET"})
        self.assertEqual(wire.until("profile_reset"), {"type": "profile_reset"})
        with self.assertRaises((EOFError, OSError)):
            wire.recv()
        again = self.connect("Test")
        welcome = again.until("welcome")
        self.assertNotEqual(welcome["home_seed"], 42)
        self.assertEqual(welcome["home_terrain"], 33)
        joined = self.join(again, {"kind": "home", "owner": fixed})
        self.assertEqual(joined["seed"], welcome["home_seed"])
        self.assertEqual(joined["terrain"], 33)
        self.assertEqual(joined["revision"], 0)


if __name__ == "__main__":
    unittest.main()
