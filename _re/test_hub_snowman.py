"""Tests for the server-steered Hub snowman (Python parity server).

Unit part: the deterministic walk of ``_re/hub_snowman.py`` (the same golden
sequence the C# server asserts in
``tests/ZnwPbServer.Tests/Program.cs``).

Wire part: a client joining OUR Hub receives the S marker and, once the
snowman starts walking, M markers whose positions stay on the Hub deck.

Run:  python _re/test_hub_snowman.py            (from the pebble-re root)
The golden walk uses the real Hub snapshot when it is available
(``PEBBLE_HUB_CELLS`` or ``mods/znw/worlds/hub/hall_cells.txt``); it is
skipped otherwise.
"""
import base64
import json
import math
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
sys.path.insert(0, str(ROOT))

import hub_snowman as snow  # noqa: E402

PLAYER = "00000000000000000000000000000002"
HALL = {"kind": "hall"}
SPAWN = [70.7053, 65.0, 64.4698]


def hub_snapshot_path():
    candidates = [os.environ.get("PEBBLE_HUB_CELLS"),
                  ROOT.parent / "mods" / "znw" / "worlds" / "hub" / "hall_cells.txt"]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    return None


def cell(x, y, z, state):
    return struct.pack("<HHBH", x, z, y, state)


def platform_snapshot():
    """A 7x7 plank deck at y=64 around the Hub spawn (air at 65 and 66)."""
    raw = b""
    for x in range(67, 74):
        for z in range(61, 68):
            raw += cell(x, 64, z, 64)
    return raw


class Wire:
    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.sock.settimeout(5)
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

    def recv(self, timeout=5):
        self.sock.settimeout(timeout)
        n = struct.unpack(">I", self.exact(4))[0]
        return json.loads(self.exact(n))

    def until(self, name, timeout=5):
        deadline = time.monotonic() + timeout
        for index, msg in enumerate(self.pending):
            if msg["type"] == name:
                del self.pending[:index]
                return self.pending.pop(0)
        self.pending.clear()
        while time.monotonic() < deadline:
            try:
                msg = self.recv(max(0.05, deadline - time.monotonic()))
            except socket.timeout:
                break
            if msg["type"] == name:
                return msg
        return None

    def close(self):
        self.sock.close()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def boot(root, hall_raw):
    state = Path(root) / "state"
    state.mkdir()
    legacy = state / "legacy.json"
    home = state / "home-cells.txt"
    hub = state / "hub-cells.txt"
    legacy.write_text(json.dumps({"player_id": PLAYER, "home_seed": 42}), encoding="utf-8")
    home.write_text(base64.b64encode(cell(1, 2, 3, 4)).decode(), encoding="utf-8")
    hub.write_text(base64.b64encode(hall_raw).decode(), encoding="utf-8")
    port = free_port()
    env = dict(os.environ, PEBBLE_PORT=str(port), PEBBLE_STATE_DIR=str(state),
               PEBBLE_CAPTURE_DIR=str(state), PEBBLE_LEGACY_CONFIG=str(legacy),
               PEBBLE_HOME_CELLS=str(home), PEBBLE_HALL_CELLS=str(hub),
               PEBBLE_REAL_HALL_CELLS="", PEBBLE_LEGACY_PLAYER="Test",
               PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
               PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="Test",
               PEBBLE_UNTAGGED_CHAT="", PEBBLE_PEBBLE_STYLE_USERS="",
               PEBBLE_ADMIN_API_PORT="", PEBBLE_ADMIN_API_TOKEN_FILE="",
               PEBBLE_SYNC_SIM="1", PEBBLE_HUB_SNOWMAN="1",
               PEBBLE_HUB_SNOWMAN_SEED="0x5eed5eed5eed5eed",
               PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
               PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0")
    proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    for _ in range(100):
        try:
            probe = socket.create_connection(("127.0.0.1", port), timeout=1)
            probe.close()
            return port, proc
        except OSError:
            if proc.poll() is not None:
                raise AssertionError(proc.stderr.read().decode())
            time.sleep(.05)
    raise AssertionError("server did not start")


class MarkerFormat(unittest.TestCase):
    def test_spawn_bytes(self):
        self.assertEqual(snow.message(0x13, 0x5E0A0001, (70.5, 65.0, 64.5), 0),
                         "\u0001\u00135e0a0001000011a000001040000010200000")

    def test_waypoint_bytes_have_no_yaw(self):
        self.assertEqual(snow.message(0x14, 0x5E0A0001, (-1.0, 65.0, 64.5)),
                         "\u0001\u00145e0a0001ffffffc00000104000001020")

    def test_remove_bytes(self):
        self.assertEqual(snow.message(0x15, 7), "\u0001\u001500000007")


class Deck(unittest.TestCase):
    def setUp(self):
        self.path = hub_snapshot_path()
        if self.path is None:
            self.skipTest("no Hub snapshot (set PEBBLE_HUB_CELLS)")
        self.walkable = snow.walkable_cells(base64.b64decode(self.path.read_bytes()))

    def test_the_spawn_component(self):
        self.assertEqual(len(self.walkable), 899)
        start = snow.nearest(self.walkable, SPAWN[0], SPAWN[2])
        component = snow.reachable(self.walkable, start)
        self.assertEqual(len(component), 815)
        self.assertTrue(all(41 <= x <= 80 and 41 <= z <= 69 for x, z in component))

    def test_golden_walk_matches_the_csharp_server(self):
        start = snow.start_cell(self.walkable, SPAWN)
        self.assertEqual(start, (66, 64))
        sim = snow.HubSnowmanSim(0x5EED5EED5EED5EED)
        sim.configure(self.walkable, start)
        trace = snow.walk_trace(sim, 300)
        self.assertEqual(sim.cycles, 5)
        # The waypoint stream (tick:cell): the pacing is the point - the next
        # waypoint only after the estimated arrival (plus the 0.8 s idempotent
        # repeats), never a per-tick position stream.
        sent = " ".join(f"{index + 1}:{cell[0]},{cell[1]}"
                        for index, (_x, _z, _yaw, _phase, cell) in enumerate(trace)
                        if cell is not None)
        self.assertEqual(sent,
                         "20:68,64 28:68,64 30:68,61 38:68,61 47:68,61 62:68,56 71:68,56 "
                         "80:68,56 89:68,56 91:68,54 100:68,54 104:67,54 124:67,59 133:67,59 "
                         "142:67,59 151:67,59 153:67,64 162:67,64 170:67,64 178:67,64 185:67,66 "
                         "193:67,66 197:68,66 216:69,66 220:69,63 228:69,63 236:69,63 251:74,63 "
                         "259:74,63 267:74,63 275:74,63 280:74,62 288:75,62 296:75,61")
        golden = {
            24: (67.3, 64.5, math.pi / 2),
            49: (68.5, 61.7, math.pi),
            74: (68.5, 59.42, math.pi),
            99: (68.5, 55.42, math.pi),
            124: (67.5, 54.66, 0.0),
            149: (67.5, 58.66, 0.0),
            174: (67.5, 62.66, 0.0),
            199: (67.66, 66.5, math.pi / 2),
            224: (69.5, 66.06, math.pi),
            249: (69.5, 63.5, math.pi),
            274: (73.34, 63.5, math.pi / 2),
            299: (75.5, 61.66, math.pi),
        }
        for index, (x, z, yaw) in golden.items():
            sample = trace[index]
            self.assertAlmostEqual(sample[0], x, places=4)
            self.assertAlmostEqual(sample[1], z, places=4)
            self.assertAlmostEqual(sample[2], yaw, places=4)
        self.assertTrue(any(t[3] == "pausing" for t in trace),
                        "the walk pauses at the destination")

    def test_a_nearby_player_holds_the_next_waypoint(self):
        start = snow.start_cell(self.walkable, SPAWN)
        sim = snow.HubSnowmanSim(0x5EED5EED5EED5EED)
        sim.configure(self.walkable, start)
        for _ in range(25):
            sim.tick()
        sim.take_waypoint()
        close = [(sim.x + 1.0, sim.z)]
        held = (sim.x, sim.z)
        during = 0
        for _ in range(20):                       # 2 s next to the player
            sim.tick(players=close)
            during += sim.take_waypoint() is not None
        self.assertEqual(sim.phase, "holding")
        self.assertEqual(during, 0, "no waypoint while a player is within 3 blocks")
        self.assertEqual((sim.x, sim.z), held, "the held snowman does not drift")
        sim.tick()                               # the player is gone
        self.assertNotEqual(sim.phase, "holding",
                            "the hold ends 2 s after the player leaves")
        for _ in range(80):                      # 8 s next to the player
            sim.tick(players=close)
            self.assertLessEqual(sim.hold_spent, snow.HOLD_MAX)

    def test_paths_stay_on_the_component(self):
        start = snow.nearest(self.walkable, SPAWN[0], SPAWN[2])
        component = snow.reachable(self.walkable, start)
        goal = sorted(c for c in component if c[0] == 80 or c[1] == 69)[0]
        sim = snow.HubSnowmanSim()
        sim.configure(self.walkable, start)
        path = sim.find_path(start, goal)
        self.assertGreater(len(path), 1)
        self.assertEqual(path[0], start)
        self.assertEqual(path[-1], goal)
        for before, after in zip(path, path[1:]):
            self.assertEqual(abs(before[0] - after[0]) + abs(before[1] - after[1]), 1)
            self.assertIn(after, component)


class WireTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.port, self.proc = boot(self.tmp.name, platform_snapshot())
        self.wire = Wire(self.port)
        self.wire.send({"type": "hello", "version": 4, "name": "SnowWire"})
        self.wire.until("welcome")

    def tearDown(self):
        self.wire.close()
        self.proc.kill()
        self.proc.wait()
        self.tmp.cleanup()

    def markers(self, seconds):
        found = []
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                msg = self.wire.recv(max(0.05, deadline - time.monotonic()))
            except socket.timeout:
                break
            if msg.get("type") == "error":
                found.append(msg["message"])
        return found

    def test_hub_client_gets_spawn_then_waypoints(self):
        self.wire.send({"type": "join", "realm": HALL})
        self.assertIsNotNone(self.wire.until("joined", 5))
        messages = self.markers(4.0)
        spawns = [m for m in messages if m[1] == "\u0013"]
        walks = [m for m in messages if m[1] == "\u0014"]
        self.assertTrue(spawns, "the joining client gets S")
        self.assertTrue(walks, "the snowman gets waypoints once it walks")
        self.assertLess(len(walks), len(messages),
                        "waypoints are paced, not a 10 Hz position stream")
        for text in walks:
            body = text[2:]
            self.assertEqual(int(body[:8], 16), snow.ACTOR_ID)
            self.assertEqual(len(body), 32, "a waypoint carries no yaw")
            x = int(body[8:16], 16)
            y = int(body[16:24], 16)
            z = int(body[24:32], 16)
            if x >= 0x80000000:
                x -= 0x100000000
            if y >= 0x80000000:
                y -= 0x100000000
            if z >= 0x80000000:
                z -= 0x100000000
            self.assertEqual(y, 65 * 64, "the snowman stays on the deck height")
            self.assertGreaterEqual(x / 64.0, 67.0)
            self.assertLessEqual(x / 64.0, 74.0)
            self.assertGreaterEqual(z / 64.0, 61.0)
            self.assertLessEqual(z / 64.0, 68.0)


if __name__ == "__main__":
    unittest.main()
