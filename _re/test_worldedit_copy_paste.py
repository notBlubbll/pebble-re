"""Wire-level tests for the private-server `//copy` / `//paste` WorldEdit commands.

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
HOME = {"kind": "home", "owner": PLAYER}
DIMENSION = {"kind": "dimension", "key": "copypaste-test"}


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


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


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


class WorldEditCopyPaste(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.fixture_env = synthetic_server_environment(self.tmp.name)
        self.port = free_port()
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

    def restart_server(self):
        self.stop_server()
        self.port = free_port()
        self.start_server()

    def tearDown(self):
        self.stop_server()
        self.tmp.cleanup()

    def join(self, realm, pose=(0.0, 64.0, 0.0)):
        self.wire.send({"type": "join", "realm": realm})
        msg = self.wire.until("joined")
        if pose is not None:
            self.wire.send({"type": "pose", "position": list(pose), "yaw": 0.0})
            self.wire.send({"type": "ping", "nonce": 0x4A4F494E})
            self.wire.wait_pong(0x4A4F494E)
        return msg

    def reply(self, wire=None):
        msg = (wire or self.wire).until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]

    def place(self, cells, realm=HOME):
        """Write (x, y, z, state[, material]) cells into a realm and drain the acks."""
        edits = []
        for cell in cells:
            edit = {"position": list(cell[:3]), "state": cell[3]}
            if len(cell) > 4 and cell[4] is not None:
                edit["material"] = cell[4]
            edits.append(edit)
        self.wire.send({"type": "edit_blocks", "realm": realm, "edits": edits})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["by"], PLAYER)
        return changed

    def pose(self, x, y, z):
        self.wire.send({"type": "pose", "position": [x, y, z], "yaw": 0})
        self.wire.send({"type": "ping", "nonce": 0x504F5345})
        self.wire.wait_pong(0x504F5345)

    def corners(self, pos1, pos2):
        self.pos1, self.pos2 = pos1, pos2
        self.pose(pos1[0] + .2, pos1[1] + .8, pos1[2] + .1)
        self.command("//pos1")
        self.assertEqual(self.reply(), f"Position 1 set to ({pos1[0]}, {pos1[1]}, {pos1[2]}).")
        self.pose(pos2[0] + .9, pos2[1] + .2, pos2[2] + .1)
        self.command("//pos2")
        self.assertEqual(self.reply(), f"Position 2 set to ({pos2[0]}, {pos2[1]}, {pos2[2]}).")

    def command(self, text, wire=None):
        (wire or self.wire).send({"type": "channel_chat", "text": text, "global": True})

    def copy(self, origin=None):
        """Stand at `origin` (default: pos1) so the clipboard is anchored there, then //copy."""
        origin = origin or getattr(self, "pos1", (0, 64, 0))
        self.pose(origin[0] + .5, origin[1] + .5, origin[2] + .5)
        self.command("//copy")

    def edits(self, realm_dir):
        path = Path(self.tmp.name) / realm_dir / "edits.json"
        return json.loads(path.read_text(encoding="utf-8"))["edits"]

    def home_edits(self):
        return self.edits("home_" + PLAYER)

    def hall_edits(self):
        return self.edits("hall")

    def dimension_edits(self):
        return self.edits("realm_copypaste-test")

    def clipboard(self):
        return json.loads((Path(self.tmp.name) / f"clipboard-{PLAYER}.json")
                          .read_text(encoding="utf-8"))

    def test_copy_then_paste_places_cells_relative_to_the_player(self):
        self.join(HOME)
        self.place([(10, 70, 10, 64), (11, 70, 10, 320), (12, 70, 10, 128, 56320)])
        before = self.home_edits()
        self.corners((10, 70, 10), (12, 70, 10))
        self.copy()
        self.assertEqual(self.reply(), "Copied 3 block(s) (3x1x1) to the clipboard.")
        self.assertEqual(self.home_edits(), before)   # copying does not touch the world
        clip = self.clipboard()
        self.assertEqual((clip["version"], clip["origin"], clip["min"], clip["size"]),
                         (1, [10, 70, 10], [10, 70, 10], [3, 1, 1]))
        self.assertEqual(sum(run[2] for run in clip["cells"]), 3)
        self.pose(20.5, 80.0, 30.5)
        self.command("//paste")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [
            {"position": [20, 80, 30], "state": 64},
            {"position": [21, 80, 30], "state": 320},
            {"position": [22, 80, 30], "state": 128, "material": 56320},
        ])
        self.assertEqual(self.reply(), "Pasted 3 block(s).")
        saved = self.home_edits()
        self.assertEqual(saved["20,80,30"], 64)
        self.assertEqual(saved["21,80,30"], 320)
        self.assertEqual(saved["22,80,30"], {"state": 128, "material": 56320})

    def test_clipboard_is_run_length_encoded(self):
        self.join(HOME)
        self.place([(30, 70, 30, 64), (31, 70, 30, 64),
                    (30, 70, 31, 64), (31, 70, 31, 64)])
        self.corners((30, 70, 30), (31, 70, 31))
        self.copy()
        self.reply()
        self.assertEqual(self.clipboard()["cells"], [[64, None, 4]])

    def test_paste_skip_air_flag(self):
        self.join(HOME)
        self.place([(10, 70, 10, 64)])
        self.corners((10, 70, 10), (11, 70, 11))   # 2x1x2: one stone, three air
        self.copy()
        self.reply()
        self.pose(40.5, 70.5, 40.5)
        self.command("//paste -a")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [40, 70, 40], "state": 64}])
        self.assertEqual(self.reply(), "Pasted 1 block(s) (skipped 3 air).")

    def test_paste_at_original_position_flag(self):
        self.join(HOME)
        self.place([(5, 70, 5, 64), (6, 70, 5, 320)])
        self.corners((5, 70, 5), (6, 70, 5))
        self.copy()
        self.reply()
        self.place([(5, 70, 5, 128)])              # overwrite the original spot
        self.pose(50.5, 70.5, 50.5)
        self.command("//paste -o")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [
            {"position": [5, 70, 5], "state": 64},
            {"position": [6, 70, 5], "state": 320},
        ])
        self.assertEqual(self.reply(), "Pasted 2 block(s).")

    def test_undo_restores_overwritten_cells_with_material(self):
        self.join(HOME)
        self.place([(10, 70, 10, 64)])
        self.corners((10, 70, 10), (10, 70, 10))
        self.copy()
        self.reply()
        self.place([(30, 70, 30, 13600, 56320)])
        self.pose(30.2, 70.8, 30.2)
        self.command("//paste")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [30, 70, 30], "state": 64}])
        self.command("//undo")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"],
                         [{"position": [30, 70, 30], "state": 13600, "material": 56320}])
        self.assertEqual(self.reply(), "Undid 1 edit(s) (1 block(s)).")
        self.assertEqual(self.home_edits()["30,70,30"], {"state": 13600, "material": 56320})

    def test_clipboard_works_across_realms(self):
        self.join(HOME)
        self.place([(1, 70, 1, 64), (2, 70, 1, 320)])
        self.corners((1, 70, 1), (2, 70, 1))
        self.copy()
        self.reply()
        self.join(DIMENSION)
        self.pose(12.5, 70.5, 12.5)
        self.command("//paste")
        changed = self.wire.until("blocks_changed")
        self.assertEqual((changed["realm"]["kind"], changed["realm"]["key"]),
                         ("dimension", "copypaste-test"))
        self.assertEqual({tuple(e["position"]): e["state"] for e in changed["edits"]},
                         {(12, 70, 12): 64, (13, 70, 12): 320})
        self.assertEqual(self.dimension_edits()["12,70,12"], 64)

    def test_clipboard_survives_a_server_restart(self):
        self.join(HOME)
        self.place([(3, 70, 3, 64), (4, 70, 3, 320)])
        self.corners((3, 70, 3), (4, 70, 3))
        self.copy()
        self.reply()
        self.restart_server()
        self.join(HOME)
        self.pose(50.5, 70.5, 50.5)
        self.command("//paste")
        changed = self.wire.until("blocks_changed")
        self.assertEqual({tuple(e["position"]): e["state"] for e in changed["edits"]},
                         {(50, 70, 50): 64, (51, 70, 50): 320})

    def test_non_admin_is_refused(self):
        other = Wire(self.port)
        try:
            other.send({"type": "hello", "version": 4, "name": "Visitor"})
            other.until("welcome")
            other.send({"type": "join", "realm": HALL})
            other.until("joined")
            for text in ("//copy", "//paste"):
                other.send({"type": "channel_chat", "text": text, "global": True})
                self.assertEqual(self.reply(other), "WorldEdit is admin-only.")
        finally:
            other.close()

    def test_missing_corners_and_clipboard_replies(self):
        self.join(HOME)
        self.copy()
        self.assertEqual(self.reply(),
                         "Set both positions in this realm first with //pos1 and //pos2.")
        self.command("//paste")
        self.assertEqual(self.reply(), "Nothing to paste. Use //copy first.")
        # Corners are realm-scoped: a selection made in Home does not work in the Hall.
        self.corners((1, 70, 1), (2, 70, 2))
        self.join(HALL)
        self.copy()
        self.assertEqual(self.reply(),
                         "Set both positions in this realm first with //pos1 and //pos2.")

    def test_paste_needs_a_position_unless_original(self):
        self.join(HOME)
        self.place([(1, 70, 1, 64)])
        self.corners((1, 70, 1), (1, 70, 1))
        self.copy()
        self.reply()
        self.join(DIMENSION, pose=None)            # a realm switch clears the pose
        self.command("//paste")
        self.assertEqual(self.reply(), "Position is not available yet.")
        self.command("//paste -o")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 70, 1], "state": 64}])

    def test_hall_rejects_forbidden_blocks_from_the_clipboard(self):
        self.join(HOME)
        self.place([(7, 70, 7, 9 << 6), (8, 70, 7, 304 << 6)])
        self.corners((7, 70, 7), (8, 70, 7))
        self.copy()
        self.reply()
        self.join(HALL)
        self.pose(10.5, 70.5, 10.5)
        self.command("//paste")
        self.assertEqual(self.reply(), "Block id 9 is not allowed in the Hall "
                                       "(bedrock/ids >=304 reset the client).")
        self.assertFalse((Path(self.tmp.name) / "hall" / "edits.json").exists())
        # A second clipboard with only id 304 is rejected the same way.
        self.join(HOME)
        self.place([(9, 70, 9, 304 << 6)])
        self.corners((9, 70, 9), (9, 70, 9))
        self.copy()
        self.reply()
        self.join(HALL)
        self.pose(11.5, 70.5, 11.5)
        self.command("//paste")
        self.assertEqual(self.reply(), "Block id 304 is not allowed in the Hall "
                                       "(bedrock/ids >=304 reset the client).")

    def test_selection_too_large_is_refused(self):
        self.join(HOME)
        self.corners((0, 0, 0), (64, 64, 64))
        self.copy()
        self.assertEqual(self.reply(), "Selection too large: 274625 blocks "
                                       "(max 262144).")

    def test_oversized_clipboard_is_refused_on_paste(self):
        self.join(HOME)
        path = Path(self.tmp.name) / f"clipboard-{PLAYER}.json"
        path.write_text(json.dumps({"version": 1, "origin": [0, 0, 0],
                                    "min": [0, 0, 0], "size": [65, 65, 65],
                                    "cells": [[0, None, 274625]]}), encoding="utf-8")
        self.command("//paste")
        self.assertEqual(self.reply(), "Selection too large: 274625 blocks "
                                       "(max 262144).")

    def test_raw_double_slash_chat_and_dot_forms(self):
        self.join(HOME)
        self.place([(2, 70, 2, 64)])
        self.corners((2, 70, 2), (2, 70, 2))
        self.wire.send({"type": "chat", "text": "//copy"})
        self.assertEqual(self.reply(), "Copied 1 block(s) (1x1x1) to the clipboard.")
        self.pose(60.5, 70.5, 60.5)
        self.wire.send({"type": "chat", "text": "//paste"})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [60, 70, 60], "state": 64}])
        self.assertEqual(self.reply(), "Pasted 1 block(s).")
        self.command(".paste -o")
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [2, 70, 2], "state": 64}])
        self.assertEqual(self.reply(), "Pasted 1 block(s).")

    def test_paste_flag_errors(self):
        self.join(HOME)
        self.place([(1, 70, 1, 64)])
        self.corners((1, 70, 1), (1, 70, 1))
        self.copy()
        self.reply()
        for text in ("//paste -x", "//paste extra", "//paste -"):
            with self.subTest(text=text):
                self.command(text)
                self.assertEqual(self.reply(), "Use //paste [-a] [-o].")
        self.command("//paste -ao")              # combined flags are accepted
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [1, 70, 1], "state": 64}])
        self.assertEqual(self.reply(), "Pasted 1 block(s).")


if __name__ == "__main__":
    unittest.main()
