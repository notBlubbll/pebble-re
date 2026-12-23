"""Wire tests for the Hub as a hidden dimension (`/hub`, `/edit`, alias, peek).

The Hub Hall alias ``{"kind":"hall"}`` and the hidden dimension
``{"kind":"dimension","key":"hub"}`` are ONE world record: edits made through
/edit are visible through /hub, the old Hall alias and the peek pages.
"""
import base64
import http.client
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
HUB_DIM = {"kind": "dimension", "key": "zhub"}
SPAWN = [70.7053, 65.0, 64.4698]


def cell(x, y, z, state):
    return struct.pack("<HHBH", x, z, y, state)


HUB_RAW = cell(1, 64, 1, 64) + cell(2, 64, 1, 128)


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

    def drain(self):
        while True:
            try:
                self.pending.append(self.recv())
            except socket.timeout:
                return

    def close(self):
        self.sock.close()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def boot(root, name, overrides=None):
    """Start one server; return its port and process."""
    state = Path(root) / name
    state.mkdir()
    legacy = state / "legacy.json"
    home = state / "home-cells.txt"
    hub = state / "hub-cells.txt"
    legacy.write_text(json.dumps({"player_id": PLAYER, "home_seed": 42}), encoding="utf-8")
    home.write_text(base64.b64encode(cell(1, 2, 3, 4)).decode(), encoding="utf-8")
    hub.write_text(base64.b64encode(HUB_RAW).decode(), encoding="utf-8")
    port = free_port()
    env = dict(os.environ, PEBBLE_PORT=str(port), PEBBLE_STATE_DIR=str(state),
               PEBBLE_CAPTURE_DIR=str(state), PEBBLE_LEGACY_CONFIG=str(legacy),
               PEBBLE_HOME_CELLS=str(home), PEBBLE_HALL_CELLS=str(hub),
               PEBBLE_REAL_HALL_CELLS="", PEBBLE_LEGACY_PLAYER="Test",
               PEBBLE_GUEST_MIRROR="0", PEBBLE_SERVER_MIRROR="1",
               PEBBLE_ACCOUNT_DB="", PEBBLE_ADMIN_USERS="Test",
               PEBBLE_UNTAGGED_CHAT="", PEBBLE_PEBBLE_STYLE_USERS="",
               PEBBLE_ADMIN_API_PORT="", PEBBLE_ADMIN_API_TOKEN_FILE="",
               PEBBLE_SYNC_SIM="1", PEBBLE_HUB_POTLINGS="1",
               PEBBLE_NOTICE_GRACE_SECONDS="0.1", PEBBLE_JOIN_NOTICE_DELAY="0",
               PEBBLE_SERVER_GREETING="0", PEBBLE_HUB_PORTAL_INTERVAL="0",
               PEBBLE_HUB_PEEK_PAGE="16")
    env.update(overrides or {})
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


def connect(port, name):
    wire = Wire(port)
    wire.send({"type": "hello", "version": 4, "name": name})
    wire.player_id = wire.until("welcome")["player"]["id"]
    return wire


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


class HubDimension(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.procs = []
        self.wires = []
        self.port, self.proc = self.server("main")
        self.wire = self.client("Test")

    def server(self, name, overrides=None):
        port, proc = boot(self.tmp.name, name, overrides)
        self.procs.append(proc)
        return port, proc

    def client(self, name, port=None):
        wire = connect(port or self.port, name)
        self.wires.append(wire)
        return wire

    def tearDown(self):
        for wire in self.wires:
            wire.close()
        for proc in self.procs:
            proc.terminate()
            proc.wait(timeout=5)
            proc.stderr.close()
        self.tmp.cleanup()

    def snapshot(self, wire, realm):
        wire.send({"type": "get_block_snapshot", "realm": realm})
        data = b""
        while True:
            msg = wire.until("block_snapshot_cells")
            self.assertEqual(msg["realm"], realm)
            data += base64.b64decode(msg["cells"])
            if msg["complete"]:
                return decode_cells(data)

    def test_edit_is_admin_only(self):
        other = self.client("Other")
        other.send({"type": "chat", "text": ".edit"})
        other.send({"type": "ping", "nonce": 1})
        other.wait_pong(1)
        self.assertEqual(other.until("error")["message"], "\x01\x027Hub editing is admin-only.")
        self.assertFalse([m for m in other.pending if m["type"] == "joined"])

    def test_hub_and_edit_share_one_record(self):
        def no_teleport(wire):
            wire.send({"type": "ping", "nonce": 5})
            wire.wait_pong(5)
            return not [m for m in wire.pending if m["type"] == "teleported"]

        self.wire.send({"type": "chat", "text": ".edit"})
        joined = self.wire.until("joined")
        self.assertEqual((joined["realm"], joined["editable"]), (HALL, True))
        self.assertTrue(no_teleport(self.wire),
                        "no teleported after the zhub join (the 2103 client closes on it)")

        pos = [40, 70, 40]
        self.wire.send({"type": "edit_blocks", "realm": HALL,
                        "edits": [{"position": pos, "state": 128}]})
        self.assertEqual(self.wire.until("blocks_changed")["by"], PLAYER)

        other = self.client("Other")
        other.send({"type": "chat", "text": ".hub"})
        hub_joined = other.until("joined")
        self.assertEqual((hub_joined["realm"], hub_joined["editable"]), (HALL, False))
        self.assertTrue(no_teleport(other))
        self.assertIn(tuple(pos), self.snapshot(other, HUB_DIM))

        # /hub is read-only: the server acks the batch and corrects it.
        other.send({"type": "edit_blocks", "realm": HALL,
                    "edits": [{"position": [41, 70, 40], "state": 128}]})
        self.assertEqual(other.until("blocks_changed")["by"], other.player_id)
        fix = other.until("blocks_changed")
        self.assertEqual(fix["by"], "")
        self.assertEqual(fix["edits"], [{"position": [41, 70, 40], "state": 0}])
        self.assertEqual(other.until("error")["message"],
                         "\x01\x027The Hub is read-only here; use /edit.")

        # The old Hall alias (already this session's realm) serves the same
        # record and the same edit.
        self.assertIn(tuple(pos), self.snapshot(other, HALL))

    def test_portal_entry_flag(self):
        # Default: entering through a portal that names zhub is the ordinary
        # read-only dimension join.
        self.wire.send({"type": "join", "realm": HUB_DIM})
        joined = self.wire.until("joined")
        self.assertEqual((joined["realm"], joined["editable"]), (HUB_DIM, False))
        # Experimental flag: answer with the Hall-kind joined shape instead.
        port, _ = self.server("portal-hall", {"PEBBLE_HUB_PORTAL_ENTRY_JOINS_HALL": "1"})
        wire = self.client("Portal", port)
        wire.send({"type": "join", "realm": HUB_DIM})
        flagged = wire.until("joined")
        self.assertEqual((flagged["realm"], flagged["editable"]), (HALL, False))

    def test_hub_peek_pages(self):
        self.wire.send({"type": "peek_realm", "request": 1, "realm": HUB_DIM,
                        "after": None, "cached": None})
        page = self.wire.until("realm_peek")["page"]
        self.assertEqual(page["seed"], 0)
        self.assertEqual(len(page["edits"]), 2)   # tiny fixture map, page size 16
        self.assertIsNone(page["next"])

        # A cached [seed, revision] is one terminal unchanged page.
        self.wire.send({"type": "peek_realm", "request": 2, "realm": HUB_DIM,
                        "after": None, "cached": [0, page["revision"]]})
        cached = self.wire.until("realm_peek")["page"]
        self.assertEqual((cached["unchanged"], cached["edits"], cached["next"]),
                         (True, [], None))

    def test_hub_peek_nearest_first_and_cursor(self):
        port, _ = self.server("peek1", {"PEBBLE_HUB_PEEK_PAGE": "1"})
        wire = self.client("Peek", port)
        wire.send({"type": "peek_realm", "request": 3, "realm": HUB_DIM,
                   "after": None, "cached": None})
        first = wire.until("realm_peek")["page"]
        first_pos = first["edits"][0]["position"]
        self.assertEqual(len(first["edits"]), 1)
        self.assertEqual(first["next"], [1, -1, -1])
        wire.send({"type": "peek_realm", "request": 4, "realm": HUB_DIM,
                   "after": first["next"], "cached": None})
        second = wire.until("realm_peek")["page"]
        self.assertEqual(len(second["edits"]), 1)
        self.assertNotEqual(second["edits"][0]["position"], first_pos)
        dist = lambda p: (p[0] - SPAWN[0]) ** 2 + (p[1] - SPAWN[1]) ** 2 + (p[2] - SPAWN[2]) ** 2
        self.assertLessEqual(dist(first_pos), dist(second["edits"][0]["position"]))

    def test_hubportal_command(self):
        self.wire.send({"type": "join", "realm": HALL})
        self.wire.until("joined")
        self.wire.send({"type": "pose", "position": [10.5, 70.0, 10.5], "yaw": 1.5708})
        self.wire.send({"type": "chat", "text": ".hubportal"})
        opened = self.wire.until("portal_opened")
        lead = self.wire.until("portal_lead")
        self.assertEqual(opened["portal"]["shape"]["stands"], [[6, 70, 10]])
        self.assertEqual(lead["lead"]["realm"], HUB_DIM)
        self.assertEqual(lead["lead"]["exit"],
                         {"kind": "stand", "stands": [[64, 65, 64]], "axis": 1})
        self.assertEqual((lead["lead"]["open_both"], lead["lead"]["exit_open_both"]),
                         (True, False))
        self.assertEqual(self.wire.until("error")["message"],
                         "\x01\x027Hub portal opened at 6, 70, 10.")

        other = self.client("Other")
        other.send({"type": "chat", "text": ".hubportal 1 2 3"})
        other.send({"type": "ping", "nonce": 7})
        other.wait_pong(7)
        self.assertEqual(other.until("error")["message"],
                         "\x01\x027That command is admin-only.")

    def test_admin_api_peek_page_knob(self):
        token = "t" * 40
        token_file = Path(self.tmp.name) / "admin-token.txt"
        token_file.write_text(token, encoding="utf-8")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            api_port = sock.getsockname()[1]
        game_port, _proc = self.server("api", {"PEBBLE_ADMIN_API_PORT": str(api_port),
                                               "PEBBLE_ADMIN_API_TOKEN_FILE": str(token_file)})

        def request(method, path, body=None):
            conn = http.client.HTTPConnection("127.0.0.1", api_port, timeout=3)
            try:
                conn.request(method, path, body,
                             {"Authorization": "Bearer " + token})
                response = conn.getresponse()
                return response.status, json.loads(response.read())
            finally:
                conn.close()

        self.assertEqual(request("GET", "/v1/hub/peek_page"),
                         (200, {"peek_page_size": 16}))
        self.assertEqual(request("POST", "/v1/hub/peek_page",
                                 json.dumps({"size": 1024}))[0], 200)
        self.assertEqual(request("GET", "/v1/hub/peek_page")[1],
                         {"peek_page_size": 1024})
        self.assertEqual(request("POST", "/v1/hub/peek_page",
                                 json.dumps({"size": 0}))[0], 400)
        self.assertEqual(request("POST", "/v1/admin/grant",
                                 json.dumps({"name": "Other"}))[0], 200)
        self.assertIn("other", request("GET", "/v1/admin/list")[1]["admins"])
        other = self.client("Other", game_port)
        other.send({"type": "chat", "text": ".edit"})
        joined = other.until("joined")
        self.assertEqual((joined["realm"], joined["editable"]), (HALL, True))
        # Grants are in-memory: revoke takes effect immediately.
        self.assertEqual(request("POST", "/v1/admin/revoke",
                                 json.dumps({"name": "Other"}))[0], 200)
        self.assertNotIn("other", request("GET", "/v1/admin/list")[1]["admins"])

    def test_potling_cycle_reaches_every_ready_hub_client(self):
        """The Hub has no mob authority (docs/protocol/PROTOCOL.md): the cycle
        marker goes to every ready client, a late client gets the current cycle,
        and leaving hands nothing to the remaining client."""
        other = self.client("Other")
        for wire in (self.wire, other):
            wire.send({"type": "join", "realm": HALL})
            wire.until("joined")
            wire.send({"type": "client_info"})
            wire.send({"type": "pose", "position": [60.5, 65.0, 42.5], "yaw": 0.0})
        first = next_cycle(self.wire, 10)
        self.assertIsNotNone(first, "a ready Hub client gets the potling cycle")
        self.assertTrue(first["message"].startswith("\x01\x11CA#"), first["message"])
        second = next_cycle(other, 10)
        self.assertEqual(second["message"], first["message"],
                         "every ready client runs the same cycle")
        for wire in (self.wire, other):
            self.assertEqual(wire.until("mob_roles")["authority"], "",
                             "the Hub has no mob authority")

        # A client that joins later is sent the current cycle, so its ids match.
        late = self.client("Late")
        late.send({"type": "join", "realm": HALL})
        late.until("joined")
        late.send({"type": "client_info"})
        late.send({"type": "pose", "position": [60.5, 65.0, 42.5], "yaw": 0.0})
        third = next_cycle(late, 10)
        self.assertIsNotNone(third, "a late client gets the potling cycle")
        self.assertEqual(third["message"], first["message"],
                         "a late client gets the current cycle")

        # Leaving hands nothing over: the remaining client still follows the
        # server-authored clock and is no mob authority.
        self.wire.send({"type": "join", "realm": {"kind": "home", "owner": PLAYER}})
        self.wire.until("joined")
        self.assertFalse(other.until("clock")["lead"])
        self.assertEqual(other.until("mob_roles")["authority"], "")


def next_cycle(wire, timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        msg = wire.recv()
        wire.pending.append(msg)
        if (msg["type"] == "error"
                and (msg.get("message") or "").startswith("\x01\x11C")):
            return msg
    return None


if __name__ == "__main__":
    unittest.main()
