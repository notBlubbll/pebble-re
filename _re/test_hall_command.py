"""Wire-level tests for `/hall`: read-only peek at the real Hall.

`/hub` keeps joining OUR customized Hall; `/hall` joins a Hall-shaped realm
backed by the captured official snapshot under a separate storage key.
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


def cell(x, y, z, state):
    return struct.pack("<HHBH", x, z, y, state)


HUB_RAW = cell(1, 64, 1, 64) + cell(2, 64, 1, 128)
REAL_RAW = cell(5, 64, 5, 192) + cell(6, 64, 5, 256)


def decode_cells(raw):
    cells, offset = {}, 0
    while offset < len(raw):
        x, z, y, state = struct.unpack_from("<HHBH", raw, offset)
        offset += 7
        if y & 0x80:
            y &= 0x7F
            offset += 2
        cells[(x, y, z)] = state
    return cells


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


class HallCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        legacy = root / "legacy.json"
        home = root / "home-cells.txt"
        hub = root / "hub-cells.txt"
        real = root / "real-hall-cells.txt"
        legacy.write_text(json.dumps({"player_id": PLAYER, "home_seed": 42}), encoding="utf-8")
        home.write_text(base64.b64encode(cell(1, 2, 3, 4)).decode(), encoding="utf-8")
        hub.write_text(base64.b64encode(HUB_RAW).decode(), encoding="utf-8")
        real.write_text(base64.b64encode(REAL_RAW).decode(), encoding="utf-8")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_LEGACY_CONFIG=str(legacy),
                   PEBBLE_HOME_CELLS=str(home), PEBBLE_HALL_CELLS=str(hub),
                   PEBBLE_REAL_HALL_CELLS=str(real),
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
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

    def settle(self):
        """Arm the notice window so queued replies are delivered."""
        self.wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        self.wire.send({"type": "ping", "nonce": 0x48414C4C})
        self.wire.wait_pong(0x48414C4C)

    def notice(self):
        self.settle()
        msg = self.wire.until("error")
        self.assertEqual(msg["message"][:2], "\x01\x02", msg)
        return msg["message"][3:]

    def join(self, command):
        self.wire.send({"type": "chat", "text": command})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], HALL)
        return joined

    def snapshot(self):
        self.wire.send({"type": "get_block_snapshot", "realm": HALL})
        data = b""
        while True:
            msg = self.wire.until("block_snapshot_cells")
            self.assertEqual(msg["realm"], HALL)
            data += base64.b64decode(msg["cells"])
            if msg["complete"]:
                return data

    def test_hall_joins_real_hall_and_hub_stays_ours(self):
        joined = self.join(".hall")
        self.assertIsNone(joined["seed"])
        self.assertNotIn("terrain", joined)
        self.assertEqual(self.wire.until("teleported")["target"],
                         [70.7053, 65.0, 64.4698])
        self.assertEqual(self.notice(), "Joining the real Hall")
        self.assertEqual(self.snapshot(), REAL_RAW)

        self.join(".hub")
        self.assertEqual(self.notice(), "Joining Hall")
        self.assertEqual(self.snapshot(), HUB_RAW)

        # Slash form without the slash-prefix mod reaches the same command.
        self.join("/hall")
        self.assertEqual(self.notice(), "Joining the real Hall")

    def test_real_hall_is_read_only(self):
        self.join(".hall")
        self.notice()
        sent = [{"position": [5, 64, 5], "state": 0}]
        self.wire.send({"type": "edit_blocks", "realm": HALL, "edits": sent})
        ack = self.wire.until("blocks_changed")
        self.assertEqual((ack["by"], ack["edits"]), (PLAYER, sent))
        fix = self.wire.until("blocks_changed")
        self.assertEqual(fix["by"], "")
        self.assertEqual(fix["edits"], [{"position": [5, 64, 5], "state": 192}])
        self.assertEqual(self.notice(), "The real Hall is read-only.")

        self.join(".hub")
        self.notice()
        hub_raw = self.snapshot()
        self.assertNotIn((5, 64, 5), decode_cells(hub_raw))
        self.assertFalse((Path(self.tmp.name) / "realm_hall_real-hall" / "edits.json").exists())

    def test_realm_descriptions_and_aliases(self):
        self.join(".hall")
        self.notice()
        self.wire.send({"type": "chat", "text": ".realm"})
        self.assertEqual(self.notice(),
                         "Realm: the real Hall (official snapshot, read-only)")
        self.join(".realm real hall")
        self.assertEqual(self.notice(), "Joining the real Hall")
        self.wire.send({"type": "chat", "text": ".hall now"})
        self.assertEqual(self.notice(), "Use /hall")


if __name__ == "__main__":
    unittest.main()
