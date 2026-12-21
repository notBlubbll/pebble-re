"""Build-2001 acceptance: hello build, pre-login ping, world version, saves.

The 2001 client (2026122001) must be served exactly like 1602 while 1602
clients keep working. Each test runs its own server on a free port with a
throwaway state directory.
"""
import base64
import gzip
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
BUILD_1602 = 2026121602
BUILD_2001 = 2026122001


def encode_pages(payload, chunk=7500, page_type="progress"):
    blob = gzip.compress(json.dumps(payload, separators=(",", ":")).encode())
    total = max(1, (len(blob) + chunk - 1) // chunk)
    return [{"type": page_type, "index": i, "total": total,
             "data": base64.b64encode(blob[i * chunk:(i + 1) * chunk]).decode()}
            for i in range(total)]


def decode_pages(pages):
    blob = b"".join(base64.b64decode(page["data"]) for page in
                    sorted(pages, key=lambda p: p["index"]))
    return json.loads(gzip.decompress(blob))


def snapshot_2001():
    """A synthetic 2001 progress payload: Snapshot 24 with home_seed, Book 21
    with dungeon_maps instead of visited, plus the new PlayerSave fields."""
    return {
        "location": {"realm": {"kind": "home"}, "feet": [1.0, 2.0, 3.0],
                     "yaw": 0.0, "pitch": 0.0},
        "inventory": {"main": [], "coins": 0},
        "book": {
            "list": [{"key": "r-test", "book_destinations": {}, "dungeon_maps": {},
                      "elapsed_ticks": 1}],
            "came": {}, "return_doors": {}, "bed": None,
            "lost": {"list": [], "next": 0, "shelves": {}},
            "book_destinations": {}, "elapsed_ticks": 1, "realm_ticks": {},
            "trim_rewards": [], "explored": [], "pencil_quest": {},
            "greeter": None, "goblin_warned": False, "achievements": [],
            "primitive_surface": {}, "field_atlas": {}, "favourites": [],
            "camera": None, "lurkers_seen": [], "dungeon_maps": {},
        },
        "balloon_posts": [], "carvings": [], "fence_lines": [], "leads": [],
        "home_seed": 9463094174888386366,
        "chest_commit": {}, "chest_live": {},
    }


def snapshot_1602():
    payload = snapshot_2001()
    payload.pop("home_seed")
    for field in ("balloon_posts", "carvings", "fence_lines", "leads"):
        payload.pop(field)
    payload["book"].pop("dungeon_maps")
    payload["book"]["visited"] = []
    return payload


def decode_homes_list(frame):
    """Decoder for the 2001 `homes` frame, written from the decompiled evidence.

    Mirrors serde's derived Deserialize for ServerMessage::Homes { list: List }
    in the 2001 binary: List is a struct with the 5 named fields
    active/worlds/slots/used/test (a JSON object, or a 5-element array),
    Entry a struct with world/kind/locked, Kind an externally tagged unit enum
    ("first" | "old" | "extra"). Raises ValueError where serde would error.
    """
    if not isinstance(frame, dict) or frame.get("type") != "homes":
        raise ValueError("not a homes frame")
    raw = frame["list"]

    def struct(value, fields):
        if isinstance(value, dict):
            unknown = set(value) - set(fields)
            if unknown:
                raise ValueError(f"unknown field {sorted(unknown)[0]!r}")
            missing = [f for f in fields if f not in value]
            if missing:
                raise ValueError(f"missing field {missing[0]!r}")
            return [value[f] for f in fields]
        if isinstance(value, list):
            if len(value) != len(fields):
                raise ValueError(f"invalid length {len(value)}, expected struct "
                                 f"with {len(fields)} elements")
            return value
        raise ValueError("expected a struct")

    def uint(value):
        if type(value) is not int or not 0 <= value < 2**32:
            raise ValueError(f"expected u32, got {value!r}")
        return value

    def boolean(value):
        if type(value) is not bool:
            raise ValueError(f"expected bool, got {value!r}")
        return value

    active, worlds, slots, used, test = struct(raw, ("active", "worlds", "slots", "used", "test"))
    if not isinstance(worlds, list):
        raise ValueError("worlds is not a sequence")
    entries = []
    for entry in worlds:
        world, kind, locked = struct(entry, ("world", "kind", "locked"))
        if kind not in ("first", "old", "extra"):
            raise ValueError(f"unknown variant {kind!r}")
        entries.append((uint(world), kind, boolean(locked)))
    return {"active": uint(active), "worlds": entries, "slots": uint(slots),
            "used": uint(used), "test": boolean(test)}


def new_2001_names():
    """Keys of the server's NEW_2001_MESSAGES decision table (single source)."""
    import ast
    tree = ast.parse((ROOT / "server.py").read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "NEW_2001_MESSAGES"):
            return [key.value for key in node.value.keys]
    raise AssertionError("NEW_2001_MESSAGES not found in server.py")


class Build2001(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        fixture_env = synthetic_server_environment(self.tmp.name)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ, PEBBLE_PORT=str(self.port), PEBBLE_STATE_DIR=self.tmp.name,
                   PEBBLE_CAPTURE_DIR=self.tmp.name,
                   PEBBLE_LEGACY_PLAYER="Test", PEBBLE_GUEST_MIRROR="0",
                   PEBBLE_SERVER_MIRROR="1", PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="",
                   PEBBLE_UNTAGGED_CHAT="", PEBBLE_ADMIN_API_PORT="",
                   PEBBLE_ADMIN_API_TOKEN_FILE="", PEBBLE_SYNC_SIM="0",
                   PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
                   PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0",
                   PEBBLE_WORLD_VERSION="39")
        env.update(fixture_env)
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

    def tearDown(self):
        self.wire.close()
        self.proc.terminate()
        self.proc.wait(timeout=5)
        self.proc.stderr.close()
        self.tmp.cleanup()

    def hello(self, build, name="Test"):
        self.wire.send({"type": "hello", "version": 4, "name": name, "build": build})
        return self.wire.until("welcome")

    def test_pre_login_ping_gets_pong_and_keeps_the_connection(self):
        self.wire.send({"type": "ping", "nonce": 7})
        pong = self.wire.until("pong")
        self.assertEqual(pong["nonce"], 7)
        # PB record nonces are answered with the +1 pong.
        record = int.from_bytes(b"PBHOME\x00\x03", "big")
        self.wire.send({"type": "ping", "nonce": record})
        self.assertEqual(self.wire.until("pong")["nonce"], record + 1)
        # The same connection can still log in afterwards.
        welcome = self.hello(BUILD_2001, name="Fresh")
        self.assertEqual(welcome["version"], 4)

    def test_2001_build_is_accepted(self):
        welcome = self.hello(BUILD_2001, name="Fresh")
        self.assertIn("player", welcome)
        self.wire.send({"type": "join", "realm": {"kind": "hall"}})
        joined = self.wire.until("joined")
        self.assertEqual(joined["realm"], {"kind": "hall"})

    def test_world_version_39_for_2001_and_33_for_1602(self):
        welcome = self.hello(BUILD_2001, name="Fresh")
        self.assertEqual(welcome["home_terrain"], 39)
        self.wire.send({"type": "join", "realm": {"kind": "home", "owner": welcome["player"]["id"]}})
        self.assertEqual(self.wire.until("joined")["terrain"], 39)

        other = Wire(self.port)
        self.addCleanup(other.close)
        other.send({"type": "hello", "version": 4, "name": "Peer", "build": BUILD_1602})
        welcome = other.until("welcome")
        self.assertEqual(welcome["home_terrain"], 33)
        other.send({"type": "join", "realm": {"kind": "home", "owner": welcome["player"]["id"]}})
        self.assertEqual(other.until("joined")["terrain"], 33)

    def round_trip(self, payload):
        for page in encode_pages(payload):
            self.wire.send(dict(page, type="save_progress"))
        self.wire.until("progress_saved")
        self.wire.send({"type": "get_progress"})
        pages = []
        while True:
            msg = self.wire.recv()
            if msg["type"] != "progress":
                continue
            pages.append(msg)
            if len(pages) == msg["total"]:
                break
        return decode_pages(pages)

    def test_2001_save_round_trips(self):
        self.hello(BUILD_2001)
        payload = snapshot_2001()
        stored = self.round_trip(payload)
        self.assertEqual(stored, payload)
        self.assertIn("home_seed", stored)
        self.assertNotIn("visited", stored["book"])
        self.assertIn("dungeon_maps", stored["book"])

    def test_get_homes_is_answered(self):
        self.hello(BUILD_2001, name="Fresh")
        self.wire.send({"type": "get_homes"})
        homes = self.wire.until("homes")
        # `list` is the List struct, not an array: an empty array makes the
        # 2001 client fail with "invalid length 0, expected struct List with
        # 5 elements" and drop the connection.
        self.assertEqual(list(homes), ["type", "list"])
        self.assertEqual(list(homes["list"]),
                         ["active", "worlds", "slots", "used", "test"])
        entry = homes["list"]["worlds"][0]
        self.assertEqual(list(entry), ["world", "kind", "locked"])
        self.assertEqual(homes["list"]["active"], entry["world"])
        self.assertEqual(entry["kind"], "first")
        self.assertIs(entry["locked"], False)
        self.assertEqual(homes["list"]["used"], len(homes["list"]["worlds"]))
        self.assertLessEqual(homes["list"]["used"], homes["list"]["slots"])
        self.assertIs(homes["list"]["test"], False)
        for key in ("active", "slots", "used"):
            self.assertIs(type(homes["list"][key]), int)
            self.assertTrue(0 <= homes["list"][key] < 2**32)
        self.assertIs(type(entry["world"]), int)
        self.assertTrue(0 <= entry["world"] < 2**32)
        decoded = decode_homes_list(homes)
        self.assertEqual(decoded["active"], decoded["worlds"][0][0])
        # The old reply was a bare array: serde rejects it with
        # "invalid length 0, expected struct List with 5 elements".
        with self.assertRaises(ValueError):
            decode_homes_list({"type": "homes", "list": []})
        with self.assertRaises(ValueError):
            decode_homes_list({"type": "homes", "list": {"active": 0}})

    def test_edit_blocks_with_o_is_accepted(self):
        welcome = self.hello(BUILD_2001, name="Fresh")
        owner = welcome["player"]["id"]
        home = {"kind": "home", "owner": owner}
        self.wire.send({"type": "join", "realm": home})
        self.wire.until("joined")
        self.wire.send({"type": "edit_blocks", "realm": home,
                        "edits": [{"position": [5, 70, 5], "state": 256, "o": 0}]})
        changed = self.wire.until("blocks_changed")
        self.assertEqual(changed["edits"], [{"position": [5, 70, 5], "state": 256}])

    def test_every_2001_frame_gets_an_explicit_decision(self):
        self.hello(BUILD_2001, name="Fresh")
        names = new_2001_names()
        self.assertTrue(names)
        for name in names:
            if name == "get_homes":
                continue
            self.wire.send({"type": name})
        self.wire.send({"type": "ping", "nonce": 11})
        self.wire.until("pong")
        logs = sorted(Path(self.tmp.name).glob("server-*.log"))
        text = logs[-1].read_text(encoding="utf-8", errors="replace")
        for name in names:
            if name == "get_homes":
                continue
            self.assertNotIn(f"(unhandled {name})", text)
            self.assertRegex(text, rf"2001 (notify|request|persisted): {name}")

    def test_1602_save_still_round_trips(self):
        self.hello(BUILD_1602)
        payload = snapshot_1602()
        self.assertEqual(self.round_trip(payload), payload)


if __name__ == "__main__":
    unittest.main()
