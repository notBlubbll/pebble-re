"""Wire-level checks for private Creative Home flat worlds and inventory slots."""
import base64
import gzip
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
PLAYER = "00000000000000000000000000000002"
OTHER = "00000000000000000000000000000001"
HALL = {"kind": "hall"}
HUB_DIM = {"kind": "dimension", "key": "zhub"}
HOME = {"kind": "home", "owner": PLAYER}
FLAT = "flat-" + PLAYER
FLAT_OTHER = "flat-" + OTHER
FLAT_REALM = {"kind": "dimension", "key": FLAT}

NORMAL_SAVE = {"marker": "normal", "inventory": {"main": [{"id": 1, "n": 1}]},
               "location": {"realm": HOME, "feet": [0, 64, 0]}}
CREATIVE_SAVE = {"marker": "creative", "inventory": {"main": [{"id": 2, "n": 1}]},
                 "location": {"realm": FLAT_REALM, "feet": [0, 65, 0]}}


def gzip_payload(payload):
    return gzip.compress(json.dumps(payload, separators=(",", ":")).encode())


def decode_pages(pages):
    if not pages or pages[0].get("total") == 0:
        return None
    blob = b"".join(base64.b64decode(page["data"]) for page in pages)
    return json.loads(gzip.decompress(blob))


class CreativeHome(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.reference = Path(self.tmp.name) / "reference.jsonl"
        self.reference.write_text("", encoding="utf-8")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start_server()
        self.second = None

    def start_server(self):
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_REFERENCE_CAPTURE=str(self.reference),
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="",
                   PEBBLE_ADMIN_USERS="Test,OfflineTest2", PEBBLE_UNTAGGED_CHAT="",
                   PEBBLE_PEBBLE_STYLE_USERS="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
        env.update(synthetic_server_environment(self.tmp.name))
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

    def reconnect(self, name="Test"):
        """Connect again after the server forced a reconnect (cached token path)."""
        try:
            self.wire.close()
        except OSError:
            pass
        for _ in range(50):
            wire = Wire(self.port)
            wire.send({"type": "hello", "version": 4, "name": name})
            try:
                msg = wire.recv()
            except (EOFError, OSError):
                wire.close()
                time.sleep(.1)
                continue
            if msg.get("type") == "welcome":
                self.wire = wire
                return msg
            wire.close()
            time.sleep(.1)
        self.fail("could not reconnect")

    def connect(self, name):
        wire = Wire(self.port)
        wire.send({"type": "hello", "version": 4, "name": name})
        wire.until("welcome")
        return wire

    def tearDown(self):
        if self.second is not None:
            self.second.close()
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()
        self.tmp.cleanup()

    def join(self, wire, realm):
        wire.send({"type": "join", "realm": realm})
        msg = wire.until("joined")
        wire.send({"type": "pose", "position": [0.0, 64.0, 0.0], "yaw": 0.0})
        wire.send({"type": "ping", "nonce": 0x4A4F494E})
        wire.wait_pong(0x4A4F494E)
        return msg

    def say(self, text, wire=None):
        (wire or self.wire).send({"type": "channel_chat", "text": text, "global": True})

    def reply(self, wire=None):
        msg = (wire or self.wire).until("error")
        self.assertTrue(msg["message"].startswith("\x01\x02"), msg)
        return msg["message"][3:]

    def upload_progress(self, payload, wire=None):
        wire = wire or self.wire
        zipped = gzip_payload(payload)
        chunks = [zipped[i:i + 7500] for i in range(0, len(zipped), 7500)]
        for i, chunk in enumerate(chunks):
            wire.send({"type": "save_progress", "index": i, "total": len(chunks),
                       "data": base64.b64encode(chunk).decode()})
        wire.until("progress_saved")

    def download_progress(self, wire=None):
        wire = wire or self.wire
        wire.send({"type": "get_progress"})
        pages = []
        while True:
            page = wire.until("progress")
            pages.append(page)
            if page.get("total") == 0 or len(pages) == page["total"]:
                return decode_pages(pages)

    def saved_slot(self, slot="normal"):
        suffix = "-creative" if slot == "creative" else ""
        path = Path(self.tmp.name) / f"progress-{PLAYER}{suffix}.json"
        if not path.is_file():
            return None
        return decode_pages(json.loads(path.read_text(encoding="utf-8")))

    def enter_flat(self, arg=""):
        """`/flat`, then follow the forced reconnect and the pending join."""
        self.say(".flat" + (" " + arg if arg else ""))
        added = self.wire.until("dimension_added")["dimension"]
        notice = self.reply()
        self.assertIn("reconnecting", notice)
        self.reconnect()
        saved = self.download_progress()
        self.wire.send({"type": "join", "realm": HALL})
        joined = self.wire.until("joined")
        mode = self.wire.until("game_mode")["mode"]
        return added, joined, mode, saved

    def leave_flat(self, command=".hub"):
        self.say(command)
        notice = self.reply()
        self.assertIn("reconnecting", notice)
        self.reconnect()
        saved = self.download_progress()
        self.wire.send({"type": "join", "realm": FLAT_REALM})
        joined = self.wire.until("joined")
        mode = self.wire.until("game_mode")["mode"]
        return joined, mode, saved

    def test_flat_owner_join_payload_directory_and_realm_text(self):
        self.join(self.wire, HALL)
        added, joined, mode, saved = self.enter_flat()
        self.assertEqual(added["key"], FLAT)
        self.assertEqual(added["title"], "Your Creative Home")
        self.assertEqual(added["custom"]["kind"], "void")
        self.assertEqual(added["custom"]["id"], "creative-flat")
        self.assertEqual(joined["realm"], FLAT_REALM)
        self.assertEqual(joined["terrain"], 8)
        self.assertIsInstance(joined["seed"], int)
        self.assertTrue(joined["editable"])
        self.assertEqual(mode, "creative")
        self.assertIsNone(saved)  # first use: empty creative slot -> fresh save
        self.say(".realm")
        self.assertEqual(self.reply(), "Realm: Your Creative Home (flat)")
        self.say(".realms")
        self.assertIn(FLAT, self.wire.until("realms")["dimensions"])
        directory = self.wire.until("dimension_directory")["dimensions"]
        self.assertEqual(directory[-1]["key"], FLAT)
        header = self.reply()
        self.assertIn("Realms", header)
        lines = [self.reply() for _ in range(len(directory) + 3)]
        self.assertTrue(any("Creative Home" in line for line in lines), lines)

    def test_flat_slash_command_and_unknown_player(self):
        self.join(self.wire, HOME)
        self.say(".flat")  # subscribe the reconnect path first
        self.reply()
        self.reconnect()
        self.download_progress()
        self.wire.send({"type": "chat", "text": "/flat"})
        self.assertEqual(self.wire.until("joined")["realm"], FLAT_REALM)
        self.assertEqual(self.reply(), "Joining Your Creative Home")
        self.say(".flat Nobody")
        self.assertEqual(self.reply(), "No online player named Nobody.")

    def test_mode_switches_on_join_and_restores_on_leave(self):
        self.join(self.wire, HALL)
        self.say(".gamemode survival")
        self.assertEqual(self.wire.until("game_mode")["mode"], "survival")
        self.enter_flat()
        joined, mode, saved = self.leave_flat(".hub")
        self.assertEqual(joined["realm"], HUB_DIM)
        self.assertEqual(mode, "survival")

    def test_slot_swap_routes_saves_and_reconnects_both_ways(self):
        self.join(self.wire, HALL)
        self.upload_progress(NORMAL_SAVE)
        self.assertEqual(self.saved_slot(), NORMAL_SAVE)
        self.say(".gamemode survival")
        self.wire.until("game_mode")
        added, joined, mode, saved = self.enter_flat()
        self.assertEqual(joined["realm"], FLAT_REALM)
        self.assertEqual(mode, "creative")
        self.assertIsNone(saved)
        self.upload_progress(CREATIVE_SAVE)
        self.assertEqual(self.saved_slot("creative"), CREATIVE_SAVE)
        self.assertEqual(self.saved_slot(), NORMAL_SAVE)
        joined, mode, saved = self.leave_flat(".hub")
        self.assertEqual(joined["realm"], HUB_DIM)
        self.assertEqual(mode, "survival")
        self.assertEqual(saved, NORMAL_SAVE)

    def test_in_flight_save_completes_before_the_swap(self):
        self.join(self.wire, HALL)
        self.enter_flat()
        payload = {"marker": "in-flight", "inventory": {"main": []},
                   "blob": base64.b64encode(os.urandom(20000)).decode(),
                   "location": {"realm": FLAT_REALM}}
        zipped = gzip_payload(payload)
        chunks = [zipped[i:i + 7500] for i in range(0, len(zipped), 7500)]
        self.assertGreaterEqual(len(chunks), 2)
        total = len(chunks)
        # Start a multi-page batch: the swap notice must not close the socket
        # until the whole batch has been saved and acknowledged.
        self.wire.send({"type": "save_progress", "index": 0, "total": total,
                        "data": base64.b64encode(chunks[0]).decode()})
        self.say(".hub")
        notice = self.reply()
        self.assertIn("reconnecting", notice)
        for i, chunk in enumerate(chunks[1:], 1):
            self.wire.send({"type": "save_progress", "index": i, "total": total,
                            "data": base64.b64encode(chunk).decode()})
        self.wire.until("progress_saved")
        self.assertEqual(self.saved_slot("creative"), payload)
        self.reconnect()
        self.download_progress()
        self.wire.send({"type": "join", "realm": FLAT_REALM})
        self.assertEqual(self.wire.until("joined")["realm"], HUB_DIM)

    def test_visit_another_players_creative_home(self):
        self.join(self.wire, HALL)
        self.second = self.connect("OfflineTest2")
        self.join(self.second, HALL)
        self.say(".flat OfflineTest2")
        added = self.wire.until("dimension_added")["dimension"]
        self.reply()
        self.reconnect()
        self.download_progress()
        self.wire.send({"type": "join", "realm": HALL})
        joined = self.wire.until("joined")
        self.assertEqual(added["key"], FLAT_OTHER)
        self.assertEqual(added["title"], "OfflineTest2's Creative Home")
        self.assertEqual(joined["realm"], {"kind": "dimension", "key": FLAT_OTHER})
        self.assertEqual(self.wire.until("game_mode")["mode"], "creative")
        self.say(".realm")
        self.assertEqual(self.reply(), "Realm: OfflineTest2's Creative Home (flat)")

    def test_creative_home_is_private_to_its_owner(self):
        self.join(self.wire, HALL)
        self.second = self.connect("OfflineTest2")
        self.join(self.second, HALL)
        self.say(".realms")
        self.assertEqual(self.wire.until("realms")["dimensions"], [FLAT])
        self.second.send({"type": "channel_chat", "text": ".realms", "global": True})
        self.assertEqual(self.second.until("realms")["dimensions"], [FLAT_OTHER])
        self.second.send({"type": "lookup_dimensions", "request": 5, "names": [FLAT]})
        self.assertEqual(self.second.until("dimension_entries")["dimensions"], [])
        self.second.send({"type": "lookup_dimensions", "request": 6, "names": [FLAT_OTHER]})
        entries = self.second.until("dimension_entries")["dimensions"]
        self.assertEqual([entry["key"] for entry in entries], [FLAT_OTHER])


if __name__ == "__main__":
    unittest.main()
