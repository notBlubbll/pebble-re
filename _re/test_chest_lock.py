"""Isolated wire-level regressions for chest locks and explosion protection.

Same style as _re/test_server_protocol.py: spawns server.py with a disposable
state directory on a free port and speaks length-prefixed JSON frames.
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

from _re.test_server_protocol import (DIM, HALL, HOME, PLAYER, Wire,
                                      synthetic_server_environment)

ROOT = Path(__file__).resolve().parent
OTHER = "OfflineTest3"      # not an admin
ADMIN = "OfflineTest2"      # admin via PEBBLE_ADMIN_USERS
CHEST_STATE = 35 * 64 + 15  # ordinary Chest block


class ChestLockProtocol(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start_server()

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port),
                   PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test,OfflineTest2",
                   PEBBLE_UNTAGGED_CHAT="", PEBBLE_PEBBLE_STYLE_USERS="",
                   PEBBLE_ADMIN_API_PORT="", PEBBLE_ADMIN_API_TOKEN_FILE="",
                   PEBBLE_SYNC_SIM="0", PEBBLE_NOTICE_GRACE_SECONDS="0.1",
                   PEBBLE_JOIN_NOTICE_DELAY="0", PEBBLE_SERVER_GREETING="0",
                   PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(self.fixture_env)
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")],
                                     env=env, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.PIPE)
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

    def join(self, realm, wire=None):
        wire = wire or self.wire
        wire.send({"type": "join", "realm": realm})
        msg = wire.until("joined")
        wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        wire.send({"type": "ping", "nonce": 0x4A4F494E})
        wire.wait_pong(0x4A4F494E)
        return msg

    def other_client(self, name):
        wire = Wire(self.port)
        wire.send({"type": "hello", "version": 4, "name": name})
        wire.until("welcome")
        return wire

    def reply(self, wire=None):
        msg = (wire or self.wire).until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]

    def chat(self, text, wire=None):
        (wire or self.wire).send({"type": "channel_chat", "text": text,
                                  "global": True})

    def chests_path(self, realm):
        if realm["kind"] == "home":
            folder = "home_" + realm["owner"]
        elif realm["kind"] == "dimension":
            folder = "realm_" + realm["key"]
        else:
            folder = "hall"
        return Path(self.tmp.name) / folder / "chests.json"

    def chest_cells(self, realm):
        path = self.chests_path(realm)
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))["cells"]

    def open_live(self, pos, wire=None, realm=None):
        wire = wire or self.wire
        wire.send({"type": "open_live_chest",
                   "realm": realm or HOME,
                   "request": 1, "cells": [pos]})
        return wire.until("chest_opened")

    def seed(self, pos, items, wire=None, realm=None, request=1):
        wire = wire or self.wire
        wire.send({"type": "seed_chest", "realm": realm or HOME,
                   "request": request,
                   "store": {"position": pos, "items": items}})

    def test_seed_stores_rolled_loot_and_survives_restart_and_relog(self):
        self.join(HOME)
        pos = [5, 65, 5]
        # An unknown live chest answers null: the client rolls the loot.
        self.assertEqual(self.open_live(pos)["stores"],
                         [{"position": pos, "items": None}])
        items = [
            {"slot": 3, "id": 355, "n": 1, "data": 1073745595, "trim": 1224742205},
            {"slot": 6, "id": 557, "n": 4},
            {"slot": 9, "id": 497, "n": 4, "data": 58785792, "mat": 45,
             "origin": 9935238895954296960},
        ]
        self.seed(pos, items)
        changed = self.wire.until("chests_changed")
        self.assertEqual(changed["entries"],
                         [{"position": pos, "filled": True, "open": True}])
        # Re-opening never re-rolls a chest that has contents.
        self.assertEqual(self.open_live(pos)["stores"],
                         [{"position": pos, "items": items}])
        self.wire.send({"type": "shut_live_chest", "realm": HOME, "request": 1})
        self.wire.until("chests_changed")
        # Survives a restart (chests.json round trip, extras included).
        self.stop_server()
        self.start_server()
        self.join(HOME)
        self.assertEqual(self.open_live(pos)["stores"],
                         [{"position": pos, "items": items}])
        # A second client sees the stored contents, not a fresh roll.
        other = self.other_client(OTHER)
        try:
            self.join(HOME, other)
            other.send({"type": "open_live_chest", "realm": HOME,
                        "request": 9, "cells": [pos]})
            self.assertEqual(other.until("chest_opened")["stores"],
                             [{"position": pos, "items": items}])
        finally:
            other.close()
        self.wire.send({"type": "get_chests", "realm": HOME, "after": None})
        self.wire.until("grave_owned")
        entries = self.wire.until("chests")["entries"]
        self.assertIn({"position": pos, "filled": True, "open": True}, entries)

    def test_seed_requires_the_matching_open_request(self):
        self.join(HOME)
        pos = [12, 65, 12]
        self.open_live(pos)
        self.seed(pos, [{"slot": 0, "id": 5, "n": 1}], request=999)
        # No session with that request: the frame is dropped.
        self.assertEqual(self.chest_cells(HOME)["12,65,12"]["items"], [])
        self.seed(pos, [{"slot": 0, "id": 5, "n": 1}])
        self.wire.until("chests_changed")
        self.assertEqual(self.chest_cells(HOME)["12,65,12"]["items"],
                         [{"slot": 0, "id": 5, "n": 1}])

    def test_lock_blocks_open_and_seed_for_other_player(self):
        self.join(HOME)
        pos = [8, 65, 8]
        self.assertIsNone(self.open_live(pos)["stores"][0]["items"])
        self.chat(".lock 8 65 8")
        self.assertEqual(self.reply(), "Chest locked.")
        other = self.other_client(OTHER)
        try:
            self.join(HOME, other)
            other.send({"type": "open_live_chest", "realm": HOME,
                        "request": 3, "cells": [pos]})
            self.assertEqual(other.until("chest_opened")["stores"],
                             [{"position": pos, "items": []}])
            self.assertEqual(self.reply(other), "This chest is locked by Test.")
            other.send({"type": "seed_chest", "realm": HOME, "request": 3,
                        "store": {"position": pos,
                                  "items": [{"slot": 0, "id": 9, "n": 1}]}})
            self.assertEqual(self.reply(other), "This chest is locked by Test.")
            self.assertEqual(self.chest_cells(HOME)["8,65,8"]["items"], [])
        finally:
            other.close()
        # The locking player still sees and seeds the chest.
        seeded = [{"slot": 0, "id": 9, "n": 1}]
        self.seed(pos, seeded)
        self.wire.until("chests_changed")
        self.assertEqual(self.chest_cells(HOME)["8,65,8"]["items"], seeded)
        self.assertEqual(self.open_live(pos)["stores"],
                         [{"position": pos, "items": seeded}])

    def test_lock_toggle_persists_and_rejects_unknown_cell(self):
        self.join(HOME)
        pos = [2, 65, 2]
        self.open_live(pos)
        self.chat(".lock 2 65 2")
        self.assertEqual(self.reply(), "Chest locked.")
        cell = self.chest_cells(HOME)["2,65,2"]
        self.assertEqual(cell["lock"], {"id": PLAYER, "name": "Test"})
        # The lock survives a server restart with the realm chest data.
        self.stop_server()
        self.start_server()
        self.join(HOME)
        self.assertEqual(self.chest_cells(HOME)["2,65,2"]["lock"],
                         {"id": PLAYER, "name": "Test"})
        self.chat(".lock 2 65 2")
        self.assertEqual(self.reply(), "Chest unlocked.")
        self.assertIsNone(self.chest_cells(HOME)["2,65,2"]["lock"])
        self.chat(".lock 9 9 9")
        self.assertEqual(self.reply(), "There is no chest at 9, 9, 9.")

    def test_lock_targets_looked_at_and_nearest_chest(self):
        self.join(HOME)
        pos = [10, 65, 10]
        self.open_live(pos)
        # Eye at (10.5, 65.62, 13.5) looking north (-z, yaw 0) hits the chest.
        self.wire.send({"type": "pose_motion", "position": [10.5, 64.0, 13.5],
                        "yaw": 0.0, "motion": 0})
        self.chat(".lock")
        self.assertEqual(self.reply(), "Chest locked.")
        self.chat(".lock 10 65 10")
        self.assertEqual(self.reply(), "Chest unlocked.")
        # Facing away from 3 blocks out: the look ray misses, nearest wins.
        self.wire.send({"type": "pose_motion", "position": [13.5, 64.0, 10.5],
                        "yaw": -1.5707963, "motion": 0})
        self.chat(".lock")
        self.assertEqual(self.reply(), "Chest locked.")
        self.assertIsNotNone(self.chest_cells(HOME)["10,65,10"]["lock"])

    def test_other_player_refused_open_edit_and_break(self):
        self.join(HOME)
        pos = [3, 65, 3]
        self.open_live(pos)
        self.wire.send({"type": "edit_chest", "realm": HOME, "game": 1,
                        "edit": 1, "position": pos, "slot": 0, "expected": 0,
                        "item": {"slot": 0, "id": 5, "n": 2}})
        self.wire.until("chest_edited")
        self.wire.send({"type": "edit_blocks", "realm": HOME,
                        "edits": [{"position": pos, "state": CHEST_STATE}]})
        self.wire.until("blocks_changed")
        self.chat(".lock 3 65 3")
        self.assertEqual(self.reply(), "Chest locked.")
        other = self.other_client(OTHER)
        try:
            self.join(HOME, other)
            other.send({"type": "open_chest", "realm": HOME, "request": 7,
                        "cells": [pos]})
            opened = other.until("chest_opened")
            self.assertEqual(opened["stores"],
                             [{"position": pos, "items": []}])
            self.assertEqual(self.reply(other),
                             "This chest is locked by Test.")
            other.send({"type": "edit_chest", "realm": HOME, "game": 1,
                        "edit": 2, "position": pos, "slot": 0, "expected": 1,
                        "item": None})
            other.until("chest_edited")
            self.assertEqual(self.reply(other),
                             "This chest is locked by Test.")
            self.assertEqual(self.chest_cells(HOME)["3,65,3"]["items"],
                             [{"slot": 0, "id": 5, "n": 2}])
            other.send({"type": "edit_blocks", "realm": HOME,
                        "edits": [{"position": pos, "state": 0}]})
            ack = other.until("blocks_changed")
            self.assertEqual(ack["edits"], [{"position": pos, "state": 0}])
            fixed = other.until("blocks_changed")
            self.assertEqual(fixed["edits"],
                             [{"position": pos, "state": CHEST_STATE}])
            self.assertEqual(self.reply(other),
                             "This chest is locked by Test.")
            self.assertIn("3,65,3", self.chest_cells(HOME))
            # The Home visitor cannot lock a chest in someone else's Home.
            visitor_pos = [4, 65, 4]
            other.send({"type": "open_live_chest", "realm": HOME,
                        "request": 8, "cells": [visitor_pos]})
            other.until("chest_opened")
            self.chat(".lock 4 65 4", other)
            self.assertEqual(self.reply(other),
                             "Only the Home owner can lock chests here.")
        finally:
            other.close()
        # An admin can unlock the chest.
        admin = self.other_client(ADMIN)
        try:
            self.join(HOME, admin)
            self.chat(".lock 3 65 3", admin)
            self.assertEqual(self.reply(admin), "Chest unlocked.")
            self.assertIsNone(self.chest_cells(HOME)["3,65,3"]["lock"])
        finally:
            admin.close()

    def test_owner_can_open_and_remove_locked_chest(self):
        self.join(HOME)
        pos = [6, 65, 6]
        self.open_live(pos)
        self.wire.send({"type": "edit_blocks", "realm": HOME,
                        "edits": [{"position": pos, "state": CHEST_STATE}]})
        self.wire.until("blocks_changed")
        self.chat(".lock 6 65 6")
        self.assertEqual(self.reply(), "Chest locked.")
        opened = self.open_live(pos)
        self.assertEqual(opened["stores"], [{"position": pos, "items": []}])
        self.wire.send({"type": "edit_blocks", "realm": HOME,
                        "edits": [{"position": pos, "state": 0}]})
        self.wire.until("blocks_changed")
        self.wire.until("chests_changed")
        self.assertNotIn("6,65,6", self.chest_cells(HOME))

    def test_explosion_keeps_dimension_chest_and_contents(self):
        self.join(DIM)
        pos = [5, 65, 5]
        self.open_live(pos, realm=DIM)
        self.wire.send({"type": "edit_blocks", "realm": DIM,
                        "edits": [{"position": pos, "state": CHEST_STATE}]})
        self.wire.until("blocks_changed")
        blast = [{"position": p, "state": 0} for p in
                 (pos, [6, 65, 5], [4, 65, 5], [5, 66, 5], [5, 64, 5])]
        self.wire.send({"type": "edit_blocks", "realm": DIM, "edits": blast})
        self.wire.until("blocks_changed")  # ack of the sent batch
        fixed = self.wire.until("blocks_changed")
        self.assertIn({"position": pos, "state": CHEST_STATE}, fixed["edits"])
        self.assertEqual(self.reply(),
                         "Chests cannot be destroyed by explosions.")
        self.assertIn("5,65,5", self.chest_cells(DIM))
        # Still openable with its store intact.
        self.wire.send({"type": "open_live_chest", "realm": DIM,
                        "request": 2, "cells": [pos]})
        self.assertEqual(self.wire.until("chest_opened")["stores"],
                         [{"position": pos, "items": []}])
        # A manual break (a single chest edit) still removes it.
        self.wire.send({"type": "edit_blocks", "realm": DIM,
                        "edits": [{"position": pos, "state": 0}]})
        self.wire.until("blocks_changed")
        self.wire.until("chests_changed")
        self.assertNotIn("5,65,5", self.chest_cells(DIM))

    def test_explosion_cannot_remove_locked_chest(self):
        self.join(HOME)
        pos = [7, 65, 7]
        self.open_live(pos)
        self.wire.send({"type": "edit_blocks", "realm": HOME,
                        "edits": [{"position": pos, "state": CHEST_STATE}]})
        self.wire.until("blocks_changed")
        self.chat(".lock 7 65 7")
        self.assertEqual(self.reply(), "Chest locked.")
        blast = [{"position": p, "state": 0} for p in
                 (pos, [8, 65, 7], [6, 65, 7], [7, 66, 7])]
        self.wire.send({"type": "edit_blocks", "realm": HOME, "edits": blast})
        self.wire.until("blocks_changed")
        fixed = self.wire.until("blocks_changed")
        self.assertIn({"position": pos, "state": CHEST_STATE}, fixed["edits"])
        self.assertIn("7,65,7", self.chest_cells(HOME))


if __name__ == "__main__":
    unittest.main()
