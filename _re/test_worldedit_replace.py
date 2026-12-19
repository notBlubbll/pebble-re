"""Wire-level tests for the private-server `//replace` WorldEdit command.

Runs `_re/server.py` on a free port against disposable fixtures (never the
live saves) and speaks the length-prefixed JSON protocol directly.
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

ROOT = Path(__file__).resolve().parent
PLAYER = "00000000000000000000000000000002"
HALL = {"kind": "hall"}


def synthetic_server_environment(directory):
    """Create disposable identity and geometry fixtures, never read real saves."""
    root = Path(directory)
    legacy = root / "legacy.json"
    home = root / "home-cells.txt"
    hall = root / "hall-cells.txt"
    legacy.write_text(json.dumps({"player_id": PLAYER, "home_seed": 42}), encoding="utf-8")
    home.write_text(base64.b64encode(struct.pack("<HHBH", 1, 2, 3, 4)).decode(), encoding="utf-8")
    hall.write_text(base64.b64encode(b"\x01\x02").decode(), encoding="utf-8")
    return {"PEBBLE_LEGACY_CONFIG": str(legacy), "PEBBLE_HOME_CELLS": str(home),
            "PEBBLE_HALL_CELLS": str(hall)}


class Wire:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=3)
        self.sock.settimeout(3)
        self.pending = []

    def send(self, obj):
        data = json.dumps(obj, separators=(",", ":")).encode()
        self.sock.sendall(struct.pack(">I", len(data)) + data)

    def exact(self, n):
        data = b""
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise EOFError("server disconnected")
            data += chunk
        return data

    def recv(self):
        n = struct.unpack(">I", self.exact(4))[0]
        assert n <= 16384, n
        return json.loads(self.exact(n))

    def until(self, name):
        for index, msg in enumerate(self.pending):
            if msg["type"] == name:
                del self.pending[:index]
                return self.pending.pop(0)
        self.pending.clear()
        while True:
            msg = self.recv()
            if msg["type"] == name:
                return msg

    def wait_pong(self, nonce):
        while True:
            msg = self.recv()
            if msg["type"] == "pong" and msg.get("nonce") == nonce:
                return
            self.pending.append(msg)

    def close(self):
        self.sock.close()


class WorldEditReplace(unittest.TestCase):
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
                   PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test,OfflineTest2", PEBBLE_UNTAGGED_CHAT="",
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

    def reply(self, wire=None):
        msg = (wire or self.wire).until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]

    def place(self, cells):
        """Write (x, y, z, state[, material]) cells into the Hall and drain the acks."""
        edits = []
        for cell in cells:
            edit = {"position": list(cell[:3]), "state": cell[3]}
            if len(cell) > 4 and cell[4] is not None:
                edit["material"] = cell[4]
            edits.append(edit)
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": edits})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["by"], PLAYER)
        return changed

    def corners(self, pos1, pos2):
        self.wire.send({"type": "pose", "position": [pos1[0] + .2, pos1[1] + .8, pos1[2] + .1], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": "//pos1", "global": True})
        self.assertEqual(self.reply(), f"Position 1 set to ({pos1[0]}, {pos1[1]}, {pos1[2]}).")
        self.wire.send({"type": "pose", "position": [pos2[0] + .9, pos2[1] + .2, pos2[2] + .1], "yaw": 0})
        self.wire.send({"type": "channel_chat", "text": "//pos2", "global": True})
        self.assertEqual(self.reply(), f"Position 2 set to ({pos2[0]}, {pos2[1]}, {pos2[2]}).")

    def replace(self, text):
        self.wire.send({"type": "channel_chat", "text": text, "global": True})

    def hall_edits(self):
        path = Path(self.tmp.name) / "hall" / "edits.json"
        return json.loads(path.read_text(encoding="utf-8"))["edits"]

    def test_exact_id_data_source_only_matches_that_state(self):
        self.join(HALL)
        self.place([(1, 2, 3, 64), (1, 2, 4, 65), (2, 2, 3, 128)])
        self.corners((1, 2, 3), (2, 2, 4))
        self.replace("//replace 1:1 5:0")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 4], "state": 320}])
        self.assertEqual(self.reply(), "Replaced 1 block(s) with Sand (state 320).")
        saved = self.hall_edits()
        self.assertEqual(saved["1,2,4"], 320)
        self.assertEqual(saved["1,2,3"], 64)
        self.assertEqual(saved["2,2,3"], 128)

    def test_bare_id_source_matches_every_sub_value(self):
        self.join(HALL)
        self.place([(1, 2, 3, 64), (1, 2, 4, 65), (2, 2, 3, 128)])
        self.corners((1, 2, 3), (2, 2, 4))
        self.replace("//replace 1 6:0")
        changed = self.wire.until("blocks_changed")
        self.assertEqual({tuple(e["position"]) for e in changed["edits"]},
                         {(1, 2, 3), (1, 2, 4)})
        self.assertTrue(all(e["state"] == 384 for e in changed["edits"]))
        self.assertEqual(self.reply(), "Replaced 2 block(s) with Oak Planks (state 384).")
        saved = self.hall_edits()
        self.assertEqual((saved["1,2,3"], saved["1,2,4"], saved["2,2,3"]), (384, 384, 128))

    def test_names_and_material_metadata_are_ignored_for_matching(self):
        self.join(HALL)
        # Stone with material metadata still matches the plain `stone` source.
        self.place([(3, 2, 3, 64, 56320), (3, 2, 4, 128)])
        self.corners((3, 2, 3), (3, 2, 4))
        self.replace("//replace stone oak_planks")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [3, 2, 3], "state": 384}])
        self.assertEqual(self.reply(), "Replaced 1 block(s) with Oak Planks (state 384).")

    def test_multiple_sources_with_spaces_and_commas(self):
        self.join(HALL)
        self.place([(1, 2, 3, 64), (1, 2, 4, 65), (2, 2, 3, 128)])
        self.corners((1, 2, 3), (2, 2, 4))
        self.replace("//replace 1:0,2:0 45:22")
        changed = self.wire.until("blocks_changed")
        self.assertEqual({tuple(e["position"]): e["state"] for e in changed["edits"]},
                         {(1, 2, 3): 2902, (2, 2, 3): 2902})
        self.assertEqual(self.reply(), "Replaced 2 block(s) with Rail (state 2902).")
        self.replace("//replace 1:1 6")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 4], "state": 384}])
        # Both the previous replacement and the new one are separate undo entries.
        self.wire.send({"type": "channel_chat", "text": "//undo 2", "global": True})
        self.wire.until("blocks_changed")
        self.wire.until("blocks_changed")
        self.assertEqual(self.reply(), "Undid 2 edit(s) (3 block(s)).")

    def test_air_is_a_valid_source_and_destination(self):
        self.join(HALL)
        self.place([(1, 2, 3, 64)])
        self.corners((1, 2, 3), (1, 2, 4))
        # The other cell is unedited Hall air.
        self.replace("//replace air 1:0")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 4], "state": 64}])
        self.assertEqual(self.reply(), "Replaced 1 block(s) with Stone (state 64).")
        self.replace("//replace stone air")
        changed = self.wire.until("blocks_changed")
        self.assertEqual({tuple(e["position"]) for e in changed["edits"]},
                         {(1, 2, 3), (1, 2, 4)})
        self.assertTrue(all(e["state"] == 0 for e in changed["edits"]))
        self.assertEqual(self.reply(), "Replaced 2 block(s) with Air (state 0).")
        # Bare id 0 is the same source as `air`.
        self.place([(1, 2, 3, 64)])
        self.replace("//replace 0 2:0")
        changed = self.wire.until("blocks_changed")
        self.assertEqual({tuple(e["position"]) for e in changed["edits"]},
                         {(1, 2, 4)})

    def test_no_match_changes_nothing_and_pushes_no_undo(self):
        self.join(HALL)
        self.place([(1, 2, 3, 64)])
        self.corners((1, 2, 3), (1, 2, 4))
        before = self.hall_edits()
        self.replace("//replace 999 1:0")
        self.assertEqual(self.reply(), "No matching blocks in the selection.")
        self.assertEqual(self.hall_edits(), before)
        self.wire.send({"type": "channel_chat", "text": "//undo", "global": True})
        self.assertEqual(self.reply(), "Nothing to undo.")

    def test_undo_restores_state_and_material_metadata(self):
        self.join(HALL)
        self.place([(5, 2, 3, 13600, 56320)])
        self.corners((5, 2, 3), (5, 2, 3))
        self.replace("//replace poppy stone")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [5, 2, 3], "state": 64}])
        self.wire.send({"type": "channel_chat", "text": "//undo", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"],
                         [{"position": [5, 2, 3], "state": 13600, "material": 56320}])
        self.assertEqual(self.hall_edits()["5,2,3"], {"state": 13600, "material": 56320})

    def test_hex_and_state_sources_match_exactly(self):
        self.join(HALL)
        self.place([(1, 2, 3, 320), (1, 2, 4, 64)])
        self.corners((1, 2, 3), (1, 2, 4))
        self.replace("//replace 0x140 2:0")   # 0x140 == 320
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 3], "state": 128}])
        self.replace("//replace state:64 3:0")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 4], "state": 192}])

    def test_argument_errors(self):
        self.join(HALL)
        self.corners((1, 2, 3), (1, 2, 4))
        self.replace("//replace stone")
        self.assertEqual(self.reply(), "Use //replace <from> <to>.")
        self.replace("//replace nope stone")
        self.assertEqual(self.reply(), "Unknown block: nope")
        self.replace("//replace stone nope")
        self.assertEqual(self.reply(), "Unknown block: nope")
        # Empty comma parts are skipped, so this is a valid stone/id-1 -> 2.
        self.replace("//replace stone,,1 2")
        self.assertEqual(self.reply(), "No matching blocks in the selection.")

    def test_requires_corners_in_the_current_realm(self):
        self.join(HALL)
        self.replace("//replace stone dirt")
        self.assertEqual(self.reply(),
                         "Set both positions in this realm first with //pos1 and //pos2.")

    def test_hall_destination_restrictions(self):
        self.join(HALL)
        self.corners((1, 2, 3), (1, 2, 4))
        self.replace("//replace stone bedrock")
        self.assertEqual(self.reply(), "Block id 9 is not allowed in the Hall "
                                       "(bedrock/ids >=304 reset the client).")
        self.replace("//replace stone 304")
        self.assertEqual(self.reply(), "Block id 304 is not allowed in the Hall "
                                       "(bedrock/ids >=304 reset the client).")

    def test_non_admin_is_refused(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "Visitor"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            other.send({"type": "channel_chat", "text": "//replace stone dirt", "global": True})
            msg = other.until("error")
            self.assertEqual(msg["message"][3:], "WorldEdit is admin-only.")
        finally:
            other.close()

    def test_raw_double_slash_chat_and_dot_form(self):
        self.join(HALL)
        self.place([(1, 2, 3, 64)])
        self.corners((1, 2, 3), (1, 2, 3))
        self.wire.send({"type": "chat", "text": "//replace stone dirt"})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 3], "state": 192}])
        self.assertEqual(self.reply(), "Replaced 1 block(s) with Dirt (state 192).")
        self.wire.send({"type": "channel_chat", "text": ".replace dirt 1:0", "global": True})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 2, 3], "state": 64}])
        self.assertEqual(self.reply(), "Replaced 1 block(s) with Stone (state 64).")


if __name__ == "__main__":
    unittest.main()
