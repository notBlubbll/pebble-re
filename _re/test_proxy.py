"""Exercise proxy frame rewrites without contacting the upstream service."""
import ast
import base64
import gzip
import json
import os
from pathlib import Path
import socket
import struct
import tempfile
import threading
import time
import unittest

from _re.item_max_stack import MAX_STACK as ITEM_MAX_STACK
from _re.block_names import lookup as lookup_block_name
from _re.hub_template import HubTemplate, TemplateError


def join_notice_text(name, joined, action):
    sign = "+" if joined else "-"
    sign_color = "a" if joined else "c"
    return f"\u00a78[\u00a7{sign_color}{sign}\u00a78] \u00a7f{name} \u00a77{action}"


def load_pump(transparent=False, inject_operator=True, inject_supporter=False,
              drop_reply="all", drop_upstream=True, drop_plain=False,
              join_notice="error", notice_delay=0.0, ghost=False,
              reconnect_interval=0.0, paintings_file=None, ignored_file="",
              hub_template_file=""):
    path = Path(__file__).with_name("proxy.py")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    wanted = {"pump", "test_area_cells", "test_area_edits", "parse_cheat_command",
              "parse_dupe_command", "parse_item_spec", "parse_summon_command",
              "parse_ct_command", "make_stack", "item_label", "join_leave_text",
              "parse_tpa_command", "resolve_player_query", "select_pending_teleport",
              "parse_time_command", "format_clock_value",
              "update_clock_sample", "clock_ticks_for_time", "day_target_time",
              "day_lock_in_hall",
              "realm_info_text", "load_ignored_users", "save_ignored_users",
              "parse_ignore_command", "is_ignored_chat", "parse_block_spot",
              "decode_save_pages",
              "armor_from_outfit", "canonical_slot", "set_inventory_slot", "encode_progress_frames",
              "held_stack_from_save", "grant_extra", "resolve_realm_query",
              "record_painting", "parse_hub_template_command",
              "resolve_hub_template_path", "hub_template_load",
              "hub_template_active", "current_seed_text",
              "next_drop_id", "drop_replies", "held_item", "item_max_stack",
              "local_server_command",
              "fetch_online_json", "owner_online_names", "owner_warning_packet",
              "send_local_packet", "start_owner_warning_poller"}
    constants = {"GRANT_SPECS", "FORCED_MODE"}
    body = [node for node in tree.body
            if (isinstance(node, ast.FunctionDef) and node.name in wanted)
            or (isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id in constants
                        for target in node.targets))]
    module = ast.fix_missing_locations(ast.Module(body=body, type_ignores=[]))
    context = {"json": json, "struct": struct, "socket": socket, "time": time,
               "math": __import__("math"),
               "JOIN_NOTICE": join_notice,
               "TRANSPARENT": transparent, "INJECT_OPERATOR": inject_operator,
               "NOTICE_DELAY": notice_delay, "threading": threading, "HALL_SNAPSHOT": False, "HALL_TEST": True,
               "GHOST_KEEPALIVE": ghost, "GHOST_INTERVAL": 0.02,
               "RECONNECT_INTERVAL": reconnect_interval,
               "INJECT_SUPPORTER": inject_supporter,
               "DAY_LOCK_INTERVAL": 120.0,
               "DIMENSION_LOOKUP_REQUEST_BASE": 1_000_000,
               "OWNER_WARNING_ENABLED": True,
               "OWNER_WARNING_URL": "https://pebbleworlds.com/api/online",
               "OWNER_WARNING_INTERVAL": 300.0,
               "OWNER_WARNING_TIMEOUT": 10.0,
               "OWNER_WARNING_NAME": "pebble",
               "random": __import__("random"),
               "record": lambda *_: None, "log": lambda *_: None,
               "DROP_UPSTREAM": drop_upstream, "DROP_REPLY": drop_reply,
               "DROP_REPLY_MODES": ("styled", "error", "self"),
               "DROP_MAX_ITEM": 65535, "DROP_MAX_COUNT": 64,
               "DROP_NAMES": {1: "Stone", 256: "Stick", 315: "Minecart"},
               "_drop_counter": [0],
               "DROP_PLAIN": drop_plain, "DROP_AHEAD": 3.0,
               "CHEATS_ID": "c" * 32, "CHEATS_STYLE": "pebble", "REPLY_PREFIX": "", "zlib": __import__("zlib"),
               "LIVE_CREATIVE_IDS": frozenset({1,2,3,4,5,6,7,8,10,35,36,41,42,45,
                                              50,55,56,57,89,91,96,105,106,107,108,206}),
               "base64": base64, "gzip": gzip,
               "GIVE_HEADS": (".give", "/give", ".g", "/g", "give", "g"),
               "DROP_HEADS": (".d", ".drop", "/d", "/drop", "d", "drop"),
               "SUMMON_HEADS": (".s", "/s", ".summon", "/summon"),
               "CT_COUNT": 1, "CT_INTERVAL": 0.1, "CT_IDS": set(),
               "CT_IDS_FILE": None,
               "PAINTINGS_FILE": paintings_file or "", "PAINTINGS_SEEN": set(),
               "PENDING_CLONE_SAVES": {},
               "IGNORED_FILE": ignored_file or "", "IGNORED_USERS": set(),
               "lookup_block_name": lookup_block_name,
               "HubTemplate": HubTemplate, "TemplateError": TemplateError,
               "HUB_TEMPLATE_FILE": hub_template_file,
               "HUB_TEMPLATE_LOCK": threading.Lock(),
               "os": os,
               "ITEM_MAX_STACK": ITEM_MAX_STACK}
    exec(compile(module, str(path), "exec"), context)
    if ignored_file:
        context["IGNORED_USERS"].update(context["load_ignored_users"](ignored_file))
    return context


def open_session():
    return {"joined_at": time.time(), "notice_open": True}


def read_frame(sock):
    def exact(n):
        data = b""
        while len(data) < n:
            part = sock.recv(n - len(data))
            if not part:
                raise EOFError("frame ended early")
            data += part
        return data
    return json.loads(exact(struct.unpack(">I", exact(4))[0]))


class ProxyRewrites(unittest.TestCase):
    def test_supporter_cosmetics_are_local_and_survive_updates(self):
        ctx = load_pump(inject_operator=True, inject_supporter=True)
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, open_session()))
        worker.start()
        try:
            for message in ({"type": "welcome", "player": {"id": "me"}},
                            {"type": "name_styles", "players": [{"id": "me", "style": "plain"},
                                                                 {"id": "other", "style": "plain"}]}):
                body = json.dumps(message).encode()
                sender.sendall(struct.pack(">I", len(body)) + body)
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            messages = [read_frame(receiver) for _ in range(5)]
            self.assertEqual(messages[1], {"type": "operator", "op": True})
            self.assertEqual(messages[2]["players"][0], {"id": "me", "style": "gold"})
            self.assertEqual(messages[3]["players"][0], {"id": "me", "cape": "gold"})
            self.assertEqual(messages[4]["players"], [{"id": "me", "style": "gold"},
                                                      {"id": "other", "style": "plain"}])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_operator_injection_can_be_disabled_independently(self):
        for message, expected in (
            ({"type": "operator", "op": False}, [{"type": "operator", "op": False}]),
            ({"type": "welcome"}, [{"type": "welcome"}]),
        ):
            with self.subTest(message=message):
                ctx = load_pump(inject_operator=False)
                sender, src = socket.socketpair()
                dst, receiver = socket.socketpair()
                for sock in (sender, src, dst, receiver):
                    sock.settimeout(3)
                worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C"))
                worker.start()
                try:
                    body = json.dumps(message).encode()
                    sender.sendall(struct.pack(">I", len(body)) + body)
                    sender.shutdown(socket.SHUT_WR)
                    worker.join(timeout=3)
                    self.assertFalse(worker.is_alive())
                    self.assertEqual([read_frame(receiver) for _ in expected], expected)
                    with self.assertRaises(EOFError):
                        read_frame(receiver)
                finally:
                    for sock in (sender, src, dst, receiver):
                        sock.close()

    def exchange(self, tag, message, transparent=False, response_to_source=False,
                 join_notice="error", session=None):
        ctx = load_pump(transparent, join_notice=join_notice)
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                 args=(src, dst, tag, None, session if session is not None else {}))
        worker.start()
        try:
            data = json.dumps(message).encode()
            sender.sendall(struct.pack(">I", len(data)) + data)
            result = read_frame(sender if response_to_source else receiver)
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            return result, ctx
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_joined_editable_only_in_enforced_mode(self):
        msg = {"type": "joined", "realm": {"kind": "hall"}, "editable": False, "seed": None}
        out, _ = self.exchange("S>C", msg)
        self.assertTrue(out["editable"])
        out, _ = self.exchange("S>C", msg, transparent=True)
        self.assertEqual(out, msg)

    def test_transparent_mode_adds_no_frames_or_gameplay_rewrites(self):
        cases = (
            ("S>C", {"type": "welcome", "player": {"id": "synthetic"}}),
            ("S>C", {"type": "joined", "editable": False}),
            ("S>C", {"type": "operator", "op": False}),
            ("S>C", {"type": "game_mode", "mode": "survival"}),
            ("C>S", {"type": "hello", "version": 4, "build": 2026121207}),
            ("C>S", {"type": "chat", "text": "/creative"}),
        )
        for direction, message in cases:
            with self.subTest(direction=direction, message=message):
                ctx = load_pump(transparent=True, inject_operator=True, inject_supporter=True)
                sender, src = socket.socketpair()
                dst, receiver = socket.socketpair()
                for sock in (sender, src, dst, receiver):
                    sock.settimeout(3)
                worker = threading.Thread(target=ctx["pump"], args=(src, dst, direction))
                worker.start()
                try:
                    body = json.dumps(message).encode()
                    sender.sendall(struct.pack(">I", len(body)) + body)
                    sender.shutdown(socket.SHUT_WR)
                    worker.join(timeout=3)
                    self.assertFalse(worker.is_alive())
                    self.assertEqual(read_frame(receiver), message)
                    with self.assertRaises(EOFError):
                        read_frame(receiver)
                    self.assertEqual(ctx["FORCED_MODE"], "survival")
                finally:
                    for sock in (sender, src, dst, receiver):
                        sock.close()

    def test_fresh_session_dot_c_enters_creative_then_toggles(self):
        ctx = load_pump()
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                   args=(src, dst, "C>S", None, {}))
        worker.start()
        try:
            sender.sendall(encode({"type": "chat", "text": ".c"}))
            self.assertEqual(read_frame(sender),
                             {"type": "game_mode", "mode": "creative"})
            self.assertEqual(ctx["FORCED_MODE"], "creative")
            sender.sendall(encode({"type": "chat", "text": ".c"}))
            self.assertEqual(read_frame(sender),
                             {"type": "game_mode", "mode": "survival"})
            self.assertEqual(ctx["FORCED_MODE"], "survival")
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(read_all(receiver), [])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_painting_shared_is_recorded_once(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "paintings.jsonl"
        painting = {"id": list(range(16)), "author": "Painter",
                    "draft": {"dimensions": [1, 1], "title": "Test Art",
                              "palette": [1, 2, 3]}}
        ctx = load_pump(paintings_file=str(path))
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, open_session()))
        worker.start()
        try:
            for _ in range(2):
                sender.sendall(encode({"type": "painting_shared", "painting": painting}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(read_frame(receiver)["painting"], painting)
            self.assertEqual(read_frame(receiver)["painting"], painting)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["painting"], painting)

    def test_join_leave_becomes_the_plain_notice_line(self):
        message = {"type": "join_leave", "name": "Someone", "joined": True}
        out, _ = self.exchange("S>C", message, session=open_session())
        self.assertEqual(out, {"type": "error", "message": join_notice_text("Someone", True, "joined the server")})
        out, _ = self.exchange("S>C", message, join_notice="styled",
                               session=open_session())
        self.assertEqual(out, {"type": "styled_chat",
                               "from": {"id": "f" * 32, "name": "",
                                        "realm": {"kind": "hall"}},
                               "text": join_notice_text("Someone", True, "joined the server"),
                               "global": True, "style": "plain"})
        out, _ = self.exchange("S>C", message, join_notice="off",
                               session=open_session())
        self.assertEqual(out, message)

    def test_join_leave_mirrors_first_server_and_realm_wording(self):
        cases = (
            ({"joined": True, "first": True}, join_notice_text("Someone", True, "joined for the first time!")),
            ({"joined": True}, join_notice_text("Someone", True, "joined the server")),
            ({"joined": False}, join_notice_text("Someone", False, "left the server")),
            ({"joined": True, "realm": {"kind": "hall"}},
             join_notice_text("Someone", True, "joined the Hall")),
            ({"joined": False, "realm": {"kind": "hall"}},
             join_notice_text("Someone", False, "left the Hall")),
            ({"joined": True, "realm": {"kind": "home", "owner": "a" * 32}},
             join_notice_text("Someone", True, "joined your world")),
            ({"joined": False, "realm": {"kind": "home", "owner": "b" * 32}},
             join_notice_text("Someone", False, "left this world")),
            ({"joined": True, "realm": {"kind": "dimension", "key": "book-x"}},
             join_notice_text("Someone", True, "joined this world")),
            ({"joined": True, "first": True, "realm": {"kind": "hall"}},
             join_notice_text("Someone", True, "joined for the first time!")),
        )
        for fields, expected in cases:
            with self.subTest(fields=fields):
                session = dict(open_session(), player={"id": "a" * 32, "name": "Me"})
                message = dict({"type": "join_leave", "name": "Someone"}, **fields)
                out, _ = self.exchange("S>C", message, session=session)
                self.assertEqual(out, {"type": "error", "message": expected})

    def test_first_join_sends_global_welcome_once(self):
        ctx = load_pump()
        session = {"ingame": True, "joined_at": time.time(), "notice_open": True,
                   "player": {"id": "a" * 32, "name": "Me"}, "look": 12345}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        upstream_sock, upstream_peer = socket.socketpair()
        for sock in (sender, src, dst, receiver, upstream_sock, upstream_peer):
            sock.settimeout(3)
        session["upstream_sock"] = upstream_sock
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "join_leave", "name": "Moltexion",
                                   "joined": True, "first": True}))
            sender.sendall(encode({"type": "join_leave", "name": "Moltexion",
                                   "joined": True, "first": True}))
            sender.sendall(encode({"type": "join_leave", "name": "Someone",
                                   "joined": True}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            upstream_sock.shutdown(socket.SHUT_WR)
            sent = read_all(upstream_peer)
            self.assertEqual(sent, [{"type": "channel_chat",
                                     "text": "Welcome, Moltexion!",
                                     "global": True, "look": 12345}])
            got = read_all(receiver)
            self.assertEqual(got[0], {"type": "error",
                                      "message": join_notice_text("Moltexion", True, "joined for the first time!")})
        finally:
            for sock in (sender, src, dst, receiver, upstream_sock, upstream_peer):
                sock.close()

    def test_duplicate_join_leave_event_prints_only_once(self):
        ctx = load_pump()
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, open_session()))
        worker.start()
        try:
            sender.sendall(encode({"type": "join_leave", "name": "Someone",
                                   "joined": False}))
            sender.sendall(encode({"type": "join_leave", "name": "Someone",
                                   "joined": False, "realm": {"kind": "hall"}}))
            sender.sendall(encode({"type": "join_leave", "name": "Someone",
                                   "joined": True}))
            sender.sendall(encode({"type": "join_leave", "name": "Someone",
                                   "joined": True, "realm": {"kind": "hall"}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(read_frame(receiver),
                             {"type": "error", "message": join_notice_text("Someone", False, "left the server")})
            self.assertEqual(read_frame(receiver),
                             {"type": "error", "message": join_notice_text("Someone", True, "joined the server")})
            with self.assertRaises(EOFError):
                read_frame(receiver)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_hall_load_pushes_the_all_blocks_area(self):
        ctx = load_pump()
        client, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (client, src, dst, receiver):
            sock.settimeout(3)
        session = {"hall_pending": True, "hall_spawn": None, "hall_edits_sent": False,
                   "hall_realm": {"kind": "hall"}, "hall_revision": 10,
                   "realm": {"kind": "hall"}, "player": {"id": "a" * 32}}
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "C>S", None, session), daemon=True)
        worker.start()
        try:
            client.sendall(encode({"type": "pose", "position": [10.0, 65.0, 20.0],
                                   "yaw": 0.0}))
            batches = [read_frame(client) for _ in range(4)]
            self.assertTrue(all(b["type"] == "blocks_changed" for b in batches))
            self.assertEqual(sum(len(b["edits"]) for b in batches), 328)
            first = batches[0]["edits"][0]
            self.assertEqual(first, {"position": [10, 64, 40], "state": 1 << 6})
            self.assertTrue(session["hall_edits_sent"])
        finally:
            for sock in (client, src, dst, receiver):
                sock.close()
            worker.join(timeout=3)

    def _dual(self, ctx, session):
        server_tx, s_src = socket.socketpair()
        s_dst, client_rx = socket.socketpair()
        client_tx, c_src = socket.socketpair()
        c_dst, server_rx = socket.socketpair()
        worker_s = threading.Thread(target=ctx["pump"],
                                    args=(s_src, s_dst, "S>C", None, session), daemon=True)
        worker_c = threading.Thread(target=ctx["pump"],
                                    args=(c_src, c_dst, "C>S", None, session), daemon=True)
        worker_s.start()
        worker_c.start()
        socks = (server_tx, s_src, s_dst, client_rx, client_tx, c_src, c_dst, server_rx)
        return server_tx, client_rx, client_tx, server_rx, socks, (worker_s, worker_c)

    def _wait_type(self, sock, kind):
        while True:
            out = read_frame(sock)
            if out.get("type") == kind:
                return out

    def test_hub_template_commands(self):
        ctx = load_pump()
        parse = ctx["parse_hub_template_command"]
        self.assertEqual(parse("/hub-template"), ("status", ""))
        self.assertEqual(parse(".hub-template on"), ("on", ""))
        self.assertEqual(parse(".hub-template new My Hub"), ("new", "My Hub"))
        self.assertEqual(parse("/hub-template load \"my file.json\""),
                         ("load", "my file.json"))
        self.assertEqual(parse(".hub-template copy"), ("snapshot", ""))
        self.assertEqual(parse(".hub-template bogus"), ("unknown", "bogus"))
        self.assertIsNone(parse(".hub"))

    def test_hub_template_overrides_hall_snapshot_and_saves_edits(self):
        from _re import hub_template as ht
        with tempfile.TemporaryDirectory() as tmp:
            template_path = Path(tmp) / "hub_template.json"
            ht.HubTemplate([(10, 64, 20, 4 << 6), (10, 65, 20, 0)],
                           name="hub", enabled=True, revision=1).save(template_path)
            ctx = load_pump(inject_operator=False, drop_reply="error",
                            hub_template_file=str(template_path))
            session = {}
            server_tx, client_rx, client_tx, server_rx, socks, workers = self._dual(ctx, session)
            for sock in (client_rx, server_rx):
                sock.settimeout(2)
            try:
                server_tx.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                          "seed": None, "revision": 10,
                                          "editable": False}))
                joined = self._wait_type(client_rx, "joined")
                self.assertTrue(joined["editable"])
                client_tx.sendall(encode({"type": "get_block_snapshot",
                                          "realm": {"kind": "hall"}}))
                snap = self._wait_type(client_rx, "block_snapshot_cells")
                self.assertEqual(snap["revision"], 10)
                self.assertTrue(snap["complete"])
                cells = ht.decode_cells_base64(snap["cells"])
                self.assertEqual([cell[:4] for cell in cells],
                                 [(10, 64, 20, 4 << 6), (10, 65, 20, 0)])
                request = self._wait_type(server_rx, "get_block_snapshot")
                self.assertEqual(request["realm"], {"kind": "hall"})
                official_raw = ht.encode_cells([(99, 64, 99, 1 << 6)])
                server_tx.sendall(encode({
                    "type": "block_snapshot_cells", "realm": {"kind": "hall"},
                    "revision": 10,
                    "cells": base64.b64encode(official_raw).decode("ascii"),
                    "complete": True}))
                server_tx.sendall(encode({
                    "type": "blocks_changed", "realm": {"kind": "hall"},
                    "revision": 11, "by": "x",
                    "edits": [{"position": [1, 2, 3], "state": 0}]}))
                server_tx.sendall(encode({
                    "type": "realm_props", "realm": {"kind": "hall"},
                    "entries": []}))
                deadline = time.time() + 2
                while not session.get("hall_upstream_snapshot_raw") and time.time() < deadline:
                    time.sleep(0.01)
                self.assertEqual(session.get("hall_upstream_snapshot_raw"), official_raw)

                client_tx.sendall(encode({
                    "type": "edit_blocks", "realm": {"kind": "hall"},
                    "edits": [{"position": [10, 65, 20], "state": 5 << 6}]}))
                changed = self._wait_type(client_rx, "blocks_changed")
                self.assertEqual(changed["revision"], 11)
                self.assertEqual(changed["edits"],
                                 [{"position": [10, 65, 20], "state": 5 << 6}])
                saved = ht.HubTemplate.load(template_path)
                self.assertEqual(saved.cells[(10, 65, 20)], 5 << 6)
                self.assertEqual(saved.revision, 11)

                # Local edits are not forwarded upstream.
                server_rx.settimeout(0.15)
                with self.assertRaises((socket.timeout, TimeoutError, OSError)):
                    read_frame(server_rx)

                client_tx.sendall(encode({"type": "chat", "text": "/hub-template status"}))
                status = self._wait_type(client_rx, "error")
                self.assertIn("Hub template: hub [on]", status["message"])

                # Disabling restores the cached official snapshot; enabling
                # pushes the saved template snapshot again.
                client_tx.sendall(encode({"type": "chat", "text": "/hub-template off"}))
                restored = self._wait_type(client_rx, "block_snapshot_cells")
                self.assertEqual(ht.decode_cells_base64(restored["cells"]),
                                 [(99, 64, 99, 1 << 6, None)])
                off_reply = self._wait_type(client_rx, "error")
                self.assertIn("Hub template off", off_reply["message"])
                client_tx.sendall(encode({"type": "chat", "text": "/hub-template on"}))
                pushed = self._wait_type(client_rx, "block_snapshot_cells")
                pushed_cells = ht.decode_cells_base64(pushed["cells"])
                self.assertEqual(pushed_cells[0][:4], (10, 64, 20, 4 << 6))
                on_reply = self._wait_type(client_rx, "error")
                self.assertIn("Hub template on", on_reply["message"])
            finally:
                for sock in socks:
                    sock.close()
                for worker in workers:
                    worker.join(timeout=3)

    def test_join_notice_waits_for_the_configured_delay(self):
        ctx = load_pump(notice_delay=0.4, inject_operator=False)
        session = {}
        server_tx, client_rx, client_tx, server_rx, socks, workers = self._dual(ctx, session)
        for sock in (client_rx, server_rx):
            sock.settimeout(2)
        try:
            server_tx.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                      "revision": 1}))
            self._wait_type(client_rx, "joined")
            client_tx.sendall(encode({"type": "pose", "position": [1.0, 65.0, 1.0],
                                      "yaw": 0.0}))
            self._wait_type(server_rx, "pose")
            start = time.time()
            server_tx.sendall(encode({"type": "join_leave", "name": "Someone",
                                      "joined": True}))
            out = self._wait_type(client_rx, "error")
            self.assertEqual(out, {"type": "error", "message": join_notice_text("Someone", True, "joined the server")})
            self.assertGreaterEqual(time.time() - start, 0.35)
        finally:
            for sock in socks:
                sock.close()
            for worker in workers:
                worker.join(timeout=3)

    def test_notices_while_joining_are_dropped_for_good(self):
        ctx = load_pump(notice_delay=0.3, inject_operator=False, inject_supporter=False)
        session = {}
        server_tx, client_rx, client_tx, server_rx, socks, workers = self._dual(ctx, session)
        for sock in (client_rx, server_rx):
            sock.settimeout(0.5)
        try:
            # Before joined: the notice is dropped and never queued.
            server_tx.sendall(encode({"type": "join_leave", "name": "MrGreaterThan",
                                      "joined": False}))
            server_tx.sendall(encode({"type": "ping", "nonce": 10}))
            self._wait_type(client_rx, "ping")
            self.assertEqual(session.get("notice_queue") or [], [])
            # Join, arm with the first pose, then get kicked inside the window.
            server_tx.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                      "revision": 1}))
            self._wait_type(client_rx, "joined")
            client_tx.sendall(encode({"type": "pose", "position": [1.0, 65.0, 1.0],
                                      "yaw": 0.0}))
            self._wait_type(server_rx, "pose")
            server_tx.sendall(encode({"type": "join_leave", "name": "Someone",
                                      "joined": True}))
            server_tx.sendall(encode({"type": "leaving", "why": "kicked"}))
            self._wait_type(client_rx, "leaving")
            with self.assertRaises((TimeoutError, OSError)):
                while True:
                    read_frame(client_rx)
            self.assertEqual(session.get("notice_queue"), [])
            self.assertFalse(session.get("ingame"))
            # A fresh join + pose restarts the delay; a notice inside it is held
            # and only delivered once the window opens.
            server_tx.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                      "revision": 2}))
            self._wait_type(client_rx, "joined")
            client_tx.sendall(encode({"type": "pose", "position": [1.0, 65.0, 1.0],
                                      "yaw": 0.0}))
            self._wait_type(server_rx, "pose")
            server_tx.sendall(encode({"type": "join_leave", "name": "Someone",
                                      "joined": False}))
            client_rx.settimeout(2)
            out = self._wait_type(client_rx, "error")
            self.assertEqual(out, {"type": "error", "message": join_notice_text("Someone", False, "left the server")})
        finally:
            for sock in socks:
                sock.close()
            for worker in workers:
                worker.join(timeout=3)

    def test_ghost_reconnects_upstream_and_resumes_relay(self):
        ctx = load_pump(ghost=True, reconnect_interval=0.05, inject_operator=False,
                        inject_supporter=False, notice_delay=0.0, drop_reply="cheats")
        old_proxy, old_server = socket.socketpair()
        new_proxy, new_server = socket.socketpair()
        client_rx, client_tx = socket.socketpair()
        attempts = []

        def factory():
            attempts.append(time.monotonic())
            return new_proxy if len(attempts) >= 1 else None

        session = {
            "ingame": True, "client_gone": False,
            "hello": {"type": "hello", "version": 4, "name": "Me",
                      "invite": None, "reconnect": "oldtoken", "build": 2026121207},
            "reconnect_token": "tok1",
            "last_join": {"type": "join", "realm": {"kind": "hall"}},
            "player": {"id": "a" * 32, "name": "Me"},
            "realm": {"kind": "hall"},
            "reconnect_upstream": factory,
        }
        worker = threading.Thread(target=ctx["pump"],
                                  args=(old_proxy, client_rx, "S>C", None, session),
                                  daemon=True)
        worker.start()
        try:
            old_server.close()
            new_server.settimeout(2)
            hello = read_frame(new_server)
            self.assertEqual(hello["type"], "hello")
            self.assertEqual(hello["reconnect"], "tok1")
            self.assertIsNone(hello["invite"])
            new_server.sendall(encode({"type": "welcome", "version": 4,
                                       "player": {"id": "a" * 32, "name": "Me",
                                                  "realm": {"kind": "hall"}},
                                       "reconnect": "tok2"}))
            join = read_frame(new_server)
            self.assertEqual(join, {"type": "join", "realm": {"kind": "hall"}})
            new_server.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                       "revision": 2, "editable": False}))
            new_server.sendall(encode({"type": "styled_chat",
                                       "from": {"id": "b" * 32, "name": "B",
                                                "realm": {"kind": "hall"}},
                                       "text": "after reconnect", "global": True,
                                       "style": "plain"}))
            client_tx.settimeout(2)
            first = read_frame(client_tx)
            self.assertEqual(first, {"type": "styled_chat",
                                     "from": {"id": "f" * 32, "name": "CHEATS",
                                              "realm": {"kind": "hall"}},
                                     "text": "Reconnected!", "global": False,
                                     "style": "pebble"})
            out = read_frame(client_tx)
            self.assertEqual(out["type"], "styled_chat")
            self.assertEqual(out["text"], "after reconnect")
            seen = [first["type"], out["type"]]
            self.assertNotIn("welcome", seen)
            self.assertNotIn("joined", seen)
            self.assertEqual(session["reconnect_token"], "tok2")
            self.assertFalse(session.get("ghost"))
            self.assertFalse(session.get("reconnecting"))
            self.assertGreaterEqual(len(attempts), 1)
            # Close the new upstream and ensure the pump can still read it.
            client_tx.close()
            new_server.close()
        finally:
            for sock in (old_proxy, old_server, new_proxy, new_server, client_rx, client_tx):
                try:
                    sock.close()
                except Exception:
                    pass
            worker.join(timeout=3)

    def test_reconnect_join_rejection_falls_back_to_hall(self):
        ctx = load_pump(ghost=True, reconnect_interval=0.05, inject_operator=False,
                        inject_supporter=False, notice_delay=0.0, drop_reply="cheats")
        old_proxy, old_server = socket.socketpair()
        new_proxy, new_server = socket.socketpair()
        client_rx, client_tx = socket.socketpair()

        session = {
            "ingame": True, "client_gone": False,
            "hello": {"type": "hello", "version": 4, "name": "Me",
                      "invite": None, "reconnect": "oldtoken", "build": 2026121207},
            "reconnect_token": "tok1",
            "last_join": {"type": "join",
                          "realm": {"kind": "dimension", "key": "book-xyz"}},
            "player": {"id": "a" * 32, "name": "Me"},
            "realm": {"kind": "dimension", "key": "book-xyz"},
            "reconnect_upstream": lambda: new_proxy,
        }
        worker = threading.Thread(target=ctx["pump"],
                                  args=(old_proxy, client_rx, "S>C", None, session),
                                  daemon=True)
        worker.start()
        try:
            old_server.close()
            new_server.settimeout(2)
            self.assertEqual(read_frame(new_server)["type"], "hello")
            new_server.sendall(encode({"type": "welcome", "version": 4,
                                       "player": {"id": "a" * 32, "name": "Me",
                                                  "realm": {"kind": "hall"}},
                                       "reconnect": "tok2"}))
            self.assertEqual(read_frame(new_server),
                             {"type": "join", "realm": {"kind": "dimension",
                                                        "key": "book-xyz"}})
            new_server.sendall(encode({"type": "error",
                                       "message": "Update Pebble to enter this dimension."}))
            self.assertEqual(read_frame(new_server),
                             {"type": "join", "realm": {"kind": "hall"}})
            new_server.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                       "revision": 3, "editable": False}))
            client_tx.settimeout(2)
            notice = read_frame(client_tx)
            self.assertEqual(notice["text"], "Reconnected!")
            self.assertEqual(notice["type"], "styled_chat")
            self.assertEqual(session["realm"], {"kind": "hall"})
            self.assertEqual(session["last_join"],
                             {"type": "join", "realm": {"kind": "hall"}})
            self.assertFalse(session.get("reconnecting"))
            self.assertFalse(session.get("ghost"))
            self.assertFalse(session.get("reconnect_fallback"))
        finally:
            for sock in (old_proxy, old_server, new_proxy, new_server, client_rx, client_tx):
                try:
                    sock.close()
                except Exception:
                    pass
            worker.join(timeout=3)

    def test_progress_rejection_is_answered_with_progress_saved(self):
        out, _ = self.exchange("S>C", {"type": "progress_rejected",
                                       "reason": "invalid account checkpoint"})
        self.assertEqual(out, {"type": "progress_saved"})

    def test_save_progress_is_forwarded_until_the_server_rejects(self):
        ctx = load_pump(notice_delay=0.0)
        session = {}
        server_tx, client_rx, client_tx, server_rx, socks, workers = self._dual(ctx, session)
        for sock in (client_rx, server_rx):
            sock.settimeout(2)
        try:
            # Before a rejection the save pages go upstream.
            client_tx.sendall(encode({"type": "save_progress", "index": 0, "total": 2,
                                      "data": "AAAA"}))
            self._wait_type(server_rx, "save_progress")
            # The rejection is answered with progress_saved (plus the one-time notice);
            # later autosaves stay local and are acked at the end of each batch.
            server_tx.sendall(encode({"type": "progress_rejected",
                                      "reason": "invalid account checkpoint"}))
            got = []
            while not any(f.get("type") == "progress_saved" for f in got):
                got.append(read_frame(client_rx))
            self.assertIn({"type": "progress_saved"}, got)
            self.assertTrue(session.get("save_rejected"))
            client_tx.sendall(encode({"type": "save_progress", "index": 0, "total": 2,
                                      "data": "AAAA"}))
            client_tx.sendall(encode({"type": "save_progress", "index": 1, "total": 2,
                                      "data": "BBBB"}))
            self._wait_type(client_rx, "progress_saved")
            with self.assertRaises((TimeoutError, OSError)):
                read_frame(server_rx)
        finally:
            for sock in socks:
                sock.close()
            for worker in workers:
                worker.join(timeout=3)

    def test_server_kick_is_suppressed_and_client_stays_in_game(self):
        ctx = load_pump(notice_delay=0.0, ghost=True, inject_operator=False,
                        inject_supporter=False)
        session = {}
        server_tx, client_rx, client_tx, server_rx, socks, workers = self._dual(ctx, session)
        for sock in (client_rx, server_rx):
            sock.settimeout(2)
        seen = []
        def wait(kind, limit=40):
            for _ in range(limit):
                out = read_frame(client_rx)
                seen.append(out.get("type"))
                if out.get("type") == kind:
                    return out
            self.fail(f"no {kind} in {seen}")
        try:
            server_tx.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                      "revision": 1}))
            wait("joined")
            server_tx.sendall(encode({"type": "poses_moving",
                                      "players": [{"id": "a" * 32, "position": [1.0, 2.0, 3.0],
                                                   "yaw": 0.0}], "motions": []}))
            wait("poses_moving")
            # The official server kicks; the client must never see it.
            server_tx.sendall(encode({"type": "leaving", "why": "kicked"}))
            client_tx.sendall(encode({"type": "ping", "nonce": 12345}))
            pong = wait("pong")
            self.assertEqual(pong, {"type": "pong", "nonce": 12345})
            self.assertNotIn("leaving", seen)
            self.assertTrue(session.get("ghost"))
            self.assertTrue(session.get("ingame"))
            # Keepalive frames keep flowing on their own.
            wait("poses_moving")
            # Client traffic stays local: no ping or save reaches upstream.
            client_tx.sendall(encode({"type": "save_progress", "index": 0,
                                      "total": 2, "data": "AAAA"}))
            client_tx.sendall(encode({"type": "save_progress", "index": 1,
                                      "total": 2, "data": "BBBB"}))
            wait("progress_saved")
            server_rx.settimeout(0.3)
            with self.assertRaises((TimeoutError, OSError)):
                read_frame(server_rx)
            # Leaving to the title still works and ends the ghost session.
            client_tx.sendall(encode({"type": "leaving", "why": "title"}))
            for worker in workers:
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())
        finally:
            for sock in socks:
                sock.close()

    def test_upstream_disconnect_enters_ghost_keepalive(self):
        ctx = load_pump(notice_delay=0.0, ghost=True, inject_operator=False,
                        inject_supporter=False)
        session = {}
        server_tx, client_rx, client_tx, server_rx, socks, workers = self._dual(ctx, session)
        for sock in (client_rx,):
            sock.settimeout(2)
        try:
            server_tx.sendall(encode({"type": "joined", "realm": {"kind": "hall"},
                                      "revision": 1}))
            while read_frame(client_rx).get("type") != "joined":
                pass
            server_tx.sendall(encode({"type": "poses_moving",
                                      "players": [{"id": "a" * 32, "position": [1.0, 2.0, 3.0],
                                                   "yaw": 0.0}], "motions": []}))
            while read_frame(client_rx).get("type") != "poses_moving":
                pass
            # Upstream vanishes (official server dropped the connection).
            server_tx.close()
            client_tx.sendall(encode({"type": "ping", "nonce": 777}))
            got_pose = False
            pong = None
            for _ in range(80):
                out = read_frame(client_rx)
                if out.get("type") == "poses_moving":
                    got_pose = True
                if out.get("type") == "pong":
                    pong = out
                if got_pose and pong is not None:
                    break
            self.assertTrue(got_pose)
            self.assertEqual(pong, {"type": "pong", "nonce": 777})
            self.assertTrue(session.get("ghost"))
        finally:
            for sock in socks:
                sock.close()
            for worker in workers:
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())

    def test_death_notice_becomes_the_plain_line(self):
        message = {"type": "death_notice",
                   "victim": {"id": "a" * 32, "name": "Blubbll", "realm": {"kind": "hall"}},
                   "cause": "skeleton"}
        out, _ = self.exchange("S>C", message, session=open_session())
        self.assertEqual(out, {"type": "error", "message": "Blubbll was slain by skeleton"})
        out, _ = self.exchange("S>C", dict(message, cause="fall"), session=open_session())
        self.assertEqual(out, {"type": "error", "message": "Blubbll died (fall)"})

    def test_join_leave_supporter_shape_is_opt_in(self):
        ctx = load_pump(join_notice="supporter")
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, open_session()))
        worker.start()
        try:
            sender.sendall(encode({"type": "join_leave", "name": "Someone", "joined": False}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            out = read_frame(receiver)
            self.assertEqual(out["type"], "supporter_chat")
            self.assertEqual(out["text"], join_notice_text("Someone", False, "left the server"))
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_gamemode_commands_are_intercepted(self):
        for command, mode in (("/gamemode survival", "survival"), ("/gm 1", "creative"),
                              ("/creative", "creative"), ("/spectator", "spectator"),
                              (".creative", "creative"), (".survival", "survival"),
                              (".spectator", "spectator"),
                              (".gamemode survival", "survival"), (".gm 1", "creative")):
            with self.subTest(command=command):
                out, ctx = self.exchange("C>S", {"type": "chat", "text": command}, response_to_source=True)
                self.assertEqual(out, {"type": "game_mode", "mode": mode})
                self.assertEqual(ctx["FORCED_MODE"], mode)
        out, ctx = self.exchange("C>S", {"type": "set_game_mode", "mode": "creative"},
                                 response_to_source=True)
        self.assertEqual(out, {"type": "game_mode", "mode": "creative"})
        self.assertEqual(ctx["FORCED_MODE"], "creative")
        original = {"type": "set_game_mode", "mode": "survival"}
        out, _ = self.exchange("C>S", original, transparent=True)
        self.assertEqual(out, original)
        original = {"type": "chat", "text": "/creative"}
        out, _ = self.exchange("C>S", original, transparent=True)
        self.assertEqual(out, original)


def encode(message):
    body = json.dumps(message).encode()
    return struct.pack(">I", len(body)) + body


def read_all(sock):
    """Every complete frame currently queued, then stop at EOF or a short idle."""
    out = []
    sock.settimeout(0.5)
    while True:
        try:
            out.append(read_frame(sock))
        except (EOFError, socket.timeout, OSError):
            return out


class CheatCommands(unittest.TestCase):
    """`.g` gives into the inventory, `.d` drops into the world, `.dupe` replays."""

    def run_pump(self, messages, session=None, **context):
        ctx = load_pump(**context)
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        args = (src, dst, "C>S", None, {} if session is None else session)
        worker = threading.Thread(target=ctx["pump"], args=args)
        worker.start()
        try:
            for message in messages:
                sender.sendall(encode(message))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive(), "pump did not finish")
            return ctx, read_all(receiver), read_all(sender)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_dot_d_drops_three_blocks_ahead(self):
        messages = [{"type": "join", "realm": {"kind": "home", "owner": "a" * 32}},
                    {"type": "pose_motion", "position": [1.5, 64.0, 2.5],
                     "yaw": 0.0, "motion": 1},
                    {"type": "chat", "text": ".d 1"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        self.assertEqual([m["type"] for m in upstream],
                         ["join", "pose_motion", "throw_ground_item"])
        drop = upstream[-1]
        self.assertEqual(drop["realm"], {"kind": "home", "owner": "a" * 32})
        self.assertEqual(drop["item"]["stack"], {"id": 1, "n": 1})
        self.assertEqual(drop["item"]["p"], [1.5, 64.0, -0.5])   # yaw 0 = -z
        self.assertNotIn(".d", json.dumps(upstream))
        self.assertEqual(replies[0]["from"]["name"], "CHEATS")
        self.assertEqual(replies[0]["text"], "Dropped 1 Stone")

    def test_dot_g_requests_an_inventory_stack(self):
        for command in (".give 1", "/give 1", ".g 1", "/g 1"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual(upstream, [{"type": "creative_stack", "item": 1, "count": 1}])
                self.assertEqual(replies[0]["text"], "Gave 1 Stone")

    def test_dot_g_count_and_name(self):
        for command in (".give 256 5", "/give 256 5", ".g 256 5", "/g 256 5"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual(upstream[-1],
                                 {"type": "creative_stack", "item": 256, "count": 5})
                self.assertEqual(replies[0]["text"], "Gave 5 Stick")

    def test_yaw_turns_the_drop_direction(self):
        messages = [{"type": "pose_motion", "position": [0.0, 64.0, 0.0],
                     "yaw": 1.5707963267948966, "motion": 1},
                    {"type": "chat", "text": ".d 1"}]
        _, upstream, _ = self.run_pump(messages, drop_reply="cheats")
        spot = upstream[-1]["item"]["p"]
        self.assertAlmostEqual(spot[0], -3.0, places=6)
        self.assertAlmostEqual(spot[1], 64.0, places=6)
        self.assertAlmostEqual(spot[2], 0.0, places=6)

    def test_plain_forms_need_the_opt_in(self):
        for text in ("g 1", "d 1", "drop 1"):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}])
                self.assertEqual([m["type"] for m in upstream], ["chat"])
                self.assertEqual(replies, [])
        _, upstream, _ = self.run_pump([{"type": "chat", "text": "g 1"}],
                                       drop_plain=True, drop_reply="cheats")
        self.assertEqual(upstream[-1], {"type": "creative_stack", "item": 1, "count": 1})

    def test_slash_forms_still_work_for_forwarding_clients(self):
        for command in ("/give 1", "/g 1", ".give 1", ".g 1"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual([m["type"] for m in upstream], ["creative_stack"])
                self.assertEqual(replies[0]["text"], "Gave 1 Stone")
        for command in ("/drop 1", "/d 1", ".drop 1", ".d 1"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual([m["type"] for m in upstream], ["throw_ground_item"])
                self.assertEqual(replies[0]["text"], "Dropped 1 Stone")

    def test_unknown_dot_commands_never_reach_the_server(self):
        for text in (".d dirt 10", ".nope", "."):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}],
                                                     drop_reply="cheats")
                self.assertEqual(upstream, [])
                self.assertEqual(replies[0]["from"]["name"], "CHEATS")
                self.assertIn("Unknown cheat command", replies[0]["text"])
                self.assertIn("/give", replies[0]["text"])
                self.assertIn("/g alias", replies[0]["text"])
                self.assertIn("/d /drop", replies[0]["text"])
                self.assertNotIn(".g/.d", replies[0]["text"])

    def test_local_server_dot_commands_get_a_local_reply(self):
        for command in (".pos1", ".pos2", ".set stone", ".undo 2",
                        ".lock", ".flat", ".up 3"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual(upstream, [])
                head = command.split()[0]
                self.assertEqual(replies[0]["text"],
                                 f"{head} is a local-server command.")

    def test_proxy_native_dot_commands_still_run(self):
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".d 343"}], drop_reply="cheats")
        self.assertEqual(upstream[-1]["type"], "throw_ground_item")
        self.assertEqual(upstream[-1]["item"]["stack"]["id"], 343)
        self.assertTrue(replies[0]["text"].startswith("Dropped "))
        _, upstream, replies = self.run_pump([{"type": "chat", "text": ".hub"}],
                                             drop_reply="cheats")
        self.assertFalse(any(m.get("type") in ("chat", "channel_chat")
                             for m in upstream))
        self.assertEqual(replies[0]["text"], "Joining Hall")
        _, upstream, replies = self.run_pump([{"type": "chat", "text": ".realm"}],
                                             drop_reply="cheats")
        self.assertEqual(upstream, [])
        self.assertTrue(replies)

    def test_double_slash_is_forwarded_verbatim(self):
        for text in ("//pos1", "//set stone", "//replace stone dirt"):
            with self.subTest(text=text):
                message = {"type": "chat", "text": text}
                _, upstream, replies = self.run_pump([message])
                self.assertEqual(upstream, [message])
                self.assertEqual(replies, [])

    def test_help_lists_slash_prefixed_commands(self):
        for command in ("/help", ".help"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual(upstream, [])
                text = "\n".join(reply["text"] for reply in replies)
                for expected in ("/give <item>", "/g alias", "/d|/drop", "/id", "/s <mob|id>",
                                 "/go|/goto", "/home", "/realm|/dimension", "/random",
                                 "/time set", "/time add", "/day", "/day-on",
                                 "/day-off", "/night", "/fly",
                                 "/speed <1-5>", "/creative", "/godmode",
                                 "/god alias", "/gold <n>", "/help",
                                 "//<command>"):
                    self.assertIn(expected, text)
                self.assertNotIn(".g ", text)
                self.assertNotIn(".help", text)

    def test_invalid_speed_falls_back_to_the_proxy_hint(self):
        for command in ("/speed 9", ".speed 9", ".speed"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual(upstream, [])
                self.assertEqual(replies[0]["text"], "Use /speed <1-5>.")

    def test_invalid_dot_forms_are_swallowed(self):
        for text in (".g", ".g abc", ".g 0", ".d 1 999", ".dupe 0",
                     "/g", "/nope", "/s 1 2 3 4"):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}],
                                                     drop_reply="cheats")
                self.assertEqual(upstream, [])
                self.assertIn("Unknown cheat command", replies[0]["text"])

    def test_cheats_reply_is_styled_and_has_no_head(self):
        session = {"player": {"id": "a" * 32, "name": "Me"}, "look": 4242}
        _, _, replies = self.run_pump([{"type": "chat", "text": ".d 1"}],
                                      session=session, drop_reply="cheats")
        self.assertEqual(replies[0]["from"], {"id": "f" * 32, "name": "CHEATS",
                                              "realm": {"kind": "hall"}})
        self.assertEqual(replies[0]["style"], "pebble")
        self.assertNotIn("look", replies[0])
        self.assertEqual(replies[0]["text"], "Dropped 1 Stone")

    def test_give_refusal_error_from_server_falls_back_to_drop(self):
        ctx = load_pump(drop_reply="cheats", inject_operator=False)
        session = {}
        server_tx, s_src = socket.socketpair()
        s_dst, client_rx = socket.socketpair()
        client_tx, c_src = socket.socketpair()
        c_dst, server_rx = socket.socketpair()
        socks = (server_tx, s_src, s_dst, client_rx, client_tx, c_src, c_dst, server_rx)
        for sock in (server_tx, server_rx, client_tx, client_rx):
            sock.settimeout(3)
        w_s = threading.Thread(target=ctx["pump"], args=(s_src, s_dst, "S>C", None, session),
                               daemon=True)
        w_c = threading.Thread(target=ctx["pump"], args=(c_src, c_dst, "C>S", None, session),
                               daemon=True)
        w_s.start()
        w_c.start()

        def until(sock, kind):
            while True:
                frame = read_frame(sock)
                if frame.get("type") == kind:
                    return frame

        try:
            client_tx.sendall(encode({"type": "pose_motion", "position": [3.0, 64.0, 4.0],
                                      "yaw": 0.0, "motion": 1}))
            until(server_rx, "pose_motion")
            client_tx.sendall(encode({"type": "chat", "text": ".g 3 2"}))
            self.assertEqual(until(server_rx, "creative_stack"),
                             {"type": "creative_stack", "item": 3, "count": 2})
            # C>S-pump replies use its client source socket (the simulator
            # splits the two pump ends into separate socketpairs).
            self.assertEqual(read_frame(client_tx)["text"], "Gave 2 Dirt")
            # The server's refusal for that synthetic creative_stack becomes a
            # real drop + correction reply, and the raw error is suppressed.
            server_tx.sendall(encode({"type": "error",
                                      "message": "That stack is unavailable in live creative mode."}))
            # The S>C pump writes synthetic upstream traffic on its src socket,
            # so the drop arrives on the server-side sender end.
            drop = until(server_tx, "throw_ground_item")
            self.assertEqual(drop["realm"], {"kind": "hall"})
            self.assertEqual(drop["item"]["stack"], {"id": 3, "n": 2})
            self.assertEqual(drop["item"]["p"], [3.0, 64.0, 4.0])
            self.assertEqual(read_frame(client_rx)["text"],
                             "Dropped 2 Dirt at your feet (give refused)")
            # The refused id is now cached: a second .g 3 drops directly and
            # never sends another creative_stack, nor prints a false Gave line.
            client_tx.sendall(encode({"type": "chat", "text": ".g 3"}))
            drop2 = until(server_rx, "throw_ground_item")
            self.assertEqual(drop2["item"]["stack"], {"id": 3, "n": 1})
            self.assertEqual(read_frame(client_tx)["text"],
                             "Dropped 1 Dirt at your feet (give refused)")
            # With no synthetic .g pending, the same server error is passed
            # through unchanged.
            server_tx.sendall(encode({"type": "error",
                                      "message": "That stack is unavailable in live creative mode."}))
            self.assertEqual(read_frame(client_rx),
                             {"type": "error",
                              "message": "That stack is unavailable in live creative mode."})
        finally:
            for sock in socks:
                try:
                    sock.close()
                except OSError:
                    pass
            for worker in (w_s, w_c):
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())

    def test_give_falls_back_to_a_drop_at_your_feet(self):
        messages = [{"type": "pose_motion", "position": [3.0, 64.0, 4.0],
                     "yaw": 1.0, "motion": 1},
                    {"type": "chat", "text": ".g 209"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        self.assertEqual(upstream[-1]["type"], "throw_ground_item")
        self.assertEqual(upstream[-1]["item"]["p"], [3.0, 64.0, 4.0])
        self.assertEqual(replies[0]["text"],
                         "Dropped 1 Bells at your feet (give refused)")
        _, upstream, replies = self.run_pump([{"type": "chat", "text": ".g 8"}],
                                             drop_reply="cheats")
        self.assertEqual(upstream[-1], {"type": "creative_stack", "item": 8, "count": 1})
        self.assertEqual(replies[0]["text"], "Gave 1 Glass")

    def test_drop_uses_throw_with_item_max_stack_and_clamps_count(self):
        messages = [{"type": "pose_motion", "position": [1.0, 64.0, 2.0],
                     "yaw": 0.0, "motion": 1},
                    {"type": "chat", "text": ".d 568 20"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["type"], "throw_ground_item")
        self.assertEqual(drop["item"]["stack"], {"id": 568, "n": 16})
        self.assertEqual(drop["item"]["max"], 16)
        self.assertEqual(replies[0]["text"], "Dropped 16 item 568")
        _, upstream, replies = self.run_pump(
            [{"type": "pose_motion", "position": [1.0, 64.0, 2.0], "yaw": 0.0, "motion": 1},
             {"type": "chat", "text": ".d 343 2"}], drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["item"]["stack"], {"id": 343, "n": 1})
        self.assertNotIn("max", drop["item"])

    def test_item_data_suffix_gives_mintfrost(self):
        messages = [{"type": "pose_motion", "position": [3.0, 64.0, 4.0],
                     "yaw": 1.0, "motion": 1},
                    {"type": "chat", "text": ".g 212:34"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["type"], "throw_ground_item")
        self.assertEqual(drop["item"]["stack"], {"id": 212, "n": 1, "data": 34})
        self.assertEqual(drop["item"]["p"], [3.0, 64.0, 4.0])
        self.assertEqual(drop["item"]["max"], 64)
        self.assertEqual(replies[0]["text"],
                         "Dropped 1 Mintfrost at your feet (give refused)")

    def test_namespaced_shop_grants_work_as_item_specs(self):
        messages = [{"type": "pose_motion", "position": [3.0, 64.0, 4.0],
                     "yaw": 1.0, "motion": 1},
                    {"type": "chat", "text": "/g cape:Snowfall"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["type"], "throw_ground_item")
        self.assertEqual(drop["item"]["stack"], {"id": 297, "n": 1, "mat": 3})
        self.assertEqual(replies[0]["text"],
                         "Dropped 1 Snowfall Cape at your feet (give refused)")
        _, upstream, _ = self.run_pump(
            [{"type": "chat", "text": "/g cosmetic:elf_boots"}], drop_reply="cheats")
        self.assertEqual(upstream[-1], {"type": "creative_stack", "item": 635, "count": 1})
        for command, item_id in (("/d item:christmas_tree", 645),
                                 ("/g item:present", 229)):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], drop_reply="cheats")
                self.assertEqual(upstream[-1]["type"], "throw_ground_item")
                self.assertEqual(upstream[-1]["item"]["stack"]["id"], item_id)
                self.assertIn("Dropped 1", replies[0]["text"])

    def test_drop_keeps_item_data(self):
        messages = [{"type": "pose_motion", "position": [1.0, 64.0, 2.0],
                     "yaw": 0.0, "motion": 1},
                    {"type": "chat", "text": ".d 212:34 3"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["item"]["stack"], {"id": 212, "n": 3, "data": 34})
        self.assertEqual(drop["item"]["p"], [1.0, 64.0, -1.0])
        self.assertEqual(replies[0]["text"], "Dropped 3 Mintfrost")
        _, _, replies = self.run_pump([{"type": "chat", "text": ".d 200"}],
                                      drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "Dropped 1 White Stone Bricks")

    def test_summon_mirrors_summon_item_in_front_and_with_coords(self):
        messages = [{"type": "pose_motion", "position": [1.0, 64.0, 2.0],
                     "yaw": 0.0, "motion": 1},
                    {"type": "chat", "text": ".s 212:34 3"}]
        _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["type"], "throw_ground_item")
        self.assertEqual(drop["item"]["stack"], {"id": 212, "n": 3, "data": 34})
        self.assertEqual(drop["item"]["p"], [1.0, 64.0, -1.0])
        self.assertEqual(drop["item"]["max"], 64)
        self.assertEqual(replies[0]["text"], "Dropped 3 x Mintfrost")
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".s item 256 5 10 20 30"}],
            drop_reply="cheats")
        drop = upstream[-1]
        self.assertEqual(drop["item"]["stack"], {"id": 256, "n": 5})
        self.assertEqual(drop["item"]["p"], [10.5, 20.1, 30.5])
        self.assertEqual(replies[0]["text"], "Dropped 5 x Stick")
        _, upstream, _ = self.run_pump(
            [{"type": "pose_motion", "position": [5.0, 64.0, 6.0],
              "yaw": 0.0, "motion": 1},
             {"type": "chat", "text": ".s 1 1 ~ ~1 ~"}],
            drop_reply="cheats")
        self.assertEqual(upstream[-1]["item"]["p"], [5.5, 65.1, 6.5])

    def test_summon_splits_count_into_stack_sized_entities(self):
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".s 343 9"}], drop_reply="cheats")
        self.assertEqual(len(upstream), 9)
        self.assertTrue(all(m["item"]["stack"] == {"id": 343, "n": 1} for m in upstream))
        self.assertTrue(all("max" not in m["item"] for m in upstream))
        self.assertEqual(len({m["item"]["id"] for m in upstream}), 9)
        self.assertEqual(replies[0]["text"], "Dropped 9 x item 343")
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".s minecart 3"}], drop_reply="cheats")
        self.assertEqual([m["item"]["stack"] for m in upstream],
                         [{"id": 315, "n": 1}] * 3)
        self.assertEqual(replies[0]["text"], "Dropped 3 x Minecart")
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".s 1 100"}], drop_reply="cheats")
        self.assertEqual([m["item"]["stack"]["n"] for m in upstream], [64, 36])
        self.assertEqual(replies[0]["text"], "Dropped 100 x Stone")
        for text in (".s", ".s nope", ".s 1 2 3", ".s 1 2 3 4"):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}],
                                                     drop_reply="cheats")
                self.assertEqual(upstream, [])
                self.assertIn("Unknown cheat command", replies[0]["text"])

    def test_ct_parses_toggle_options_and_defaults(self):
        ctx = load_pump()
        parse = ctx["parse_ct_command"]
        self.assertEqual(parse(".ct"), ("toggle",))
        self.assertEqual(parse("/ct"), ("toggle",))
        self.assertEqual(parse("/ct 1 2 0.5"), ("start", 1, 2, 0, 0.5, None))
        self.assertEqual(parse(".CT on"), ("toggle",))
        self.assertEqual(parse(".ct off"), ("off",))
        self.assertEqual(parse(".ct stop"), ("off",))
        self.assertEqual(parse(".ct 212:34"), ("start", 212, 1, 34, 0.1, None))
        self.assertEqual(parse(".ct 1 3 0.5"), ("start", 1, 3, 0, 0.5, None))
        self.assertEqual(parse(".ct 1 10 20 30"),
                         ("start", 1, 1, 0, 0.1, (10.5, 20.1, 30.5)))
        self.assertEqual(parse(".ct 1 3 0.5 10 20 30"),
                         ("start", 1, 3, 0, 0.5, (10.5, 20.1, 30.5)))
        self.assertEqual(parse(".ct 1 5 10 20 30"),
                         ("start", 1, 5, 0, 0.1, (10.5, 20.1, 30.5)))
        self.assertEqual(parse(".ct 1 0.5 10 20 30"),
                         ("start", 1, 1, 0, 0.5, (10.5, 20.1, 30.5)))
        self.assertEqual(parse(".ct 1 10 20 30", [5.0, 64.0, 6.0]),
                         ("start", 1, 1, 0, 0.1, (10.5, 20.1, 30.5)))
        self.assertEqual(parse(".ct 1 ~ ~1 ~", [5.0, 64.0, 6.0]),
                         ("start", 1, 1, 0, 0.1, (5.5, 65.1, 6.5)))
        for text in (".ct nope", ".ct 1 0", ".ct 1 2 0", ".ct 1 2 0.1 1 2 3 4",
                     ".ct 1 2 0.1 x y z", ".ct 1 x y z"):
            with self.subTest(text=text):
                self.assertIsNone(parse(text))

    def test_ct_spawns_periodically_and_stops(self):
        ctx = load_pump(drop_reply="cheats")
        session = {"realm": {"kind": "home", "owner": "a" * 32},
                   "last_pose": [1.0, 64.0, 2.0], "last_yaw": 0.0,
                   "player": {"id": "a" * 32, "name": "Me"}, "ingame": True}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(2)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "C>S", None, session),
                                  daemon=True)
        worker.start()
        try:
            sender.sendall(encode({"type": "chat", "text": ".ct 1 2 0.1 10 20 30"}))
            reply = read_frame(sender)
            self.assertIn("2 x Stone every 0.1s at (10.5, 20.1, 30.5)", reply["text"])
            first = [read_frame(receiver), read_frame(receiver)]
            self.assertEqual([m["type"] for m in first], ["throw_ground_item"] * 2)
            self.assertTrue(all(m["item"]["stack"] == {"id": 1, "n": 1} for m in first))
            self.assertTrue(all(m["item"]["p"] == [10.5, 20.1, 30.5] for m in first))
            self.assertEqual(len({m["item"]["id"] for m in first}), 2)
            self.assertTrue(all(m["item"]["id"] in ctx["CT_IDS"] for m in first))
            second = [read_frame(receiver), read_frame(receiver)]
            self.assertEqual(len({m["item"]["id"] for m in second}), 2)
            self.assertNotEqual({m["item"]["id"] for m in first},
                                {m["item"]["id"] for m in second})
            sender.sendall(encode({"type": "chat", "text": ".ct stop"}))
            self.assertIn("stopped", read_frame(sender)["text"])
            # Drain anything already in flight, then confirm the loop stopped.
            receiver.settimeout(0.15)
            try:
                while True:
                    read_frame(receiver)
            except (EOFError, OSError):
                pass
            receiver.settimeout(0.3)
            with self.assertRaises((TimeoutError, OSError)):
                read_frame(receiver)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()
            worker.join(timeout=3)
        self.assertFalse(session.get("ct_running"))

    def test_ct_hides_only_synthetic_ground_items_client_side(self):
        ctx = load_pump()
        ctx["CT_IDS"].update({1234, 5678})
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, open_session()))
        worker.start()
        try:
            frames = [
                {"type": "ground_news", "realm": {"kind": "hall"},
                 "items": [{"id": 1234, "stack": {"id": 1, "n": 1}},
                           {"id": 999, "stack": {"id": 1, "n": 1}}], "gone": []},
                {"type": "ground_news", "realm": {"kind": "hall"},
                 "items": [{"id": 1234, "stack": {"id": 1, "n": 1}}], "gone": []},
                {"type": "ground_news", "realm": {"kind": "hall"},
                 "items": [], "gone": [1234]},
                {"type": "ground_news", "realm": {"kind": "hall"},
                 "items": [], "gone": [1234, 999]},
                {"type": "ground_dropped", "realm": {"kind": "hall"},
                 "id": 1234, "seq": 1},
                {"type": "ground_dropped", "realm": {"kind": "hall"},
                 "id": 999, "seq": 2},
                {"type": "ground_items", "realm": {"kind": "hall"},
                 "items": [{"id": 5678, "stack": {"id": 1, "n": 1}},
                           {"id": 999, "stack": {"id": 1, "n": 1}}], "next": None},
            ]
            for frame in frames:
                sender.sendall(encode(frame))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            got = read_all(receiver)
            self.assertEqual([m["type"] for m in got],
                             ["ground_news", "ground_news", "ground_dropped",
                              "ground_items"])
            self.assertEqual(got[0]["items"], [{"id": 999, "stack": {"id": 1, "n": 1}}])
            self.assertEqual(got[1]["gone"], [999])
            self.assertEqual(got[2]["id"], 999)
            self.assertEqual(got[3]["items"], [{"id": 999, "stack": {"id": 1, "n": 1}}])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_reconnect_command_forces_upstream_reconnect(self):
        ctx = load_pump(drop_reply="cheats")
        upstream_sock, upstream_peer = socket.socketpair()
        session = {"ingame": True, "realm": {"kind": "hall"},
                   "player": {"id": "a" * 32, "name": "Me"},
                   "upstream_sock": upstream_sock}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver, upstream_sock, upstream_peer):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "C>S", None, session),
                                  daemon=True)
        worker.start()
        try:
            sender.sendall(encode({"type": "chat", "text": ".reconnect"}))
            reply = read_frame(sender)
            self.assertIn("Reconnecting", reply["text"])
            self.assertTrue(session.get("ghost"))
            self.assertEqual(session.get("reconnect_next"), 0.0)
            self.assertEqual(upstream_peer.recv(1), b"")
        finally:
            for sock in (sender, src, dst, receiver, upstream_sock, upstream_peer):
                try:
                    sock.close()
                except Exception:
                    pass
            worker.join(timeout=3)

    def test_notice_mode_is_a_death_notice(self):
        _, _, replies = self.run_pump([{"type": "chat", "text": ".d 1"}],
                                      drop_reply="notice")
        self.assertEqual(replies[0]["type"], "death_notice")
        self.assertEqual(replies[0]["victim"]["name"], "CHEATS")
        self.assertEqual(replies[0]["cause"], "CHEATS: Dropped 1 Stone")

    def test_reply_modes(self):
        for mode, expected in (("notice", "death_notice"), ("cheats", "styled_chat"),
                               ("styled", "styled_chat"), ("error", "error")):
            with self.subTest(mode=mode):
                _, _, replies = self.run_pump([{"type": "chat", "text": ".d 1"}],
                                              drop_reply=mode)
                self.assertEqual([m["type"] for m in replies], [expected])
        session = {"player": {"id": "a" * 32, "name": "Me"}}
        _, _, replies = self.run_pump([{"type": "chat", "text": ".d 1"}],
                                      session=session, drop_reply="self")
        self.assertEqual([m["type"] for m in replies], ["styled_chat"])
        self.assertEqual(replies[0]["from"]["id"], "a" * 32)

    def test_self_reply_carries_the_known_look(self):
        session = {"player": {"id": "b" * 32, "name": "Me"}, "look": 12345}
        _, _, replies = self.run_pump([{"type": "chat", "text": ".d 1"}],
                                      session=session, drop_reply="self")
        self.assertEqual(replies[0]["look"], 12345)

    def test_drop_upstream_can_be_disabled(self):
        for text in (".d 1", ".g 1"):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}],
                                                     drop_reply="error", drop_upstream=False)
                self.assertEqual(upstream, [])
                self.assertEqual([m["type"] for m in replies], ["error"])

    def test_dupe_replays_the_last_drop(self):
        dropped = {"type": "drop_ground_item", "realm": {"kind": "hall"},
                   "item": {"id": 5, "stack": {"id": 1, "n": 1}, "p": [0, 64, 0],
                            "v": [0, 0, 0], "delay": 0.33, "held": True,
                            "carried": {"record": "abc"}}}
        _, upstream, replies = self.run_pump([dropped, {"type": "chat", "text": ".dupe 3"}],
                                             drop_reply="cheats")
        self.assertEqual([m["type"] for m in upstream],
                         ["drop_ground_item"] + ["throw_ground_item"] * 3)
        self.assertNotIn(".dupe", json.dumps(upstream))
        replayed = upstream[1:]
        self.assertTrue(all(m["item"]["carried"] == {"record": "abc"} for m in replayed))
        self.assertTrue(all(m["item"]["stack"] == {"id": 1, "n": 1} for m in replayed))
        self.assertEqual(len({m["item"]["id"] for m in replayed}), 3)
        self.assertEqual(replies[0]["text"], "Duped 3 Stone")

    def test_dupe_drops_the_exact_held_stack_with_all_metadata(self):
        for held, name in (
            ({"id": 209, "n": 3, "data": 1}, "Bells"),
            ({"id": 347, "n": 1, "data": 3947}, "item 347"),
            ({"id": 8, "n": 64, "data": 0, "mat": 65501, "trim": 77},
             "Glass"),
        ):
            with self.subTest(held=held):
                save = {"inventory": {"main": [held], "sel": 0}}
                blob = gzip.compress(json.dumps(save).encode())
                pages = [{"type": "save_progress", "index": 0, "total": 1,
                          "data": base64.b64encode(blob).decode()}]
                messages = ([{"type": "pose_motion", "position": [2.0, 64.0, 3.0],
                              "yaw": 0.0, "motion": 1}]
                            + pages + [{"type": "chat", "text": ".dupe 2"}])
                _, upstream, replies = self.run_pump(messages, drop_reply="cheats")
                self.assertFalse(any(m["type"] == "creative_stack" for m in upstream))
                drops = [m for m in upstream if m["type"] == "throw_ground_item"]
                self.assertEqual(len(drops), 2)
                for drop in drops:
                    self.assertEqual(drop["item"]["p"], [2.0, 64.0, 3.0])
                    self.assertEqual(drop["item"]["stack"], held)
                self.assertEqual(len({d["item"]["id"] for d in drops}), 2)
                self.assertEqual(replies[0]["text"], f"Duped 2 {name}")

    def test_id_reports_the_selected_held_item(self):
        for held, expected in (
            ({"id": 209, "n": 3, "data": 1},
             "Held: Bells (id 209, meta 1, count 3)"),
            ({"id": 2, "n": 64, "data": 0},
             "Held: Cobblestone (id 2, meta 0, count 64)"),
            ({"id": 347, "n": 1, "data": 3947},
             "Held: item 347 (id 347, meta 3947, count 1)"),
        ):
            with self.subTest(held=held):
                save = {"inventory": {"main": [held], "sel": 0}}
                blob = gzip.compress(json.dumps(save).encode())
                page = {"type": "save_progress", "index": 0, "total": 1,
                        "data": base64.b64encode(blob).decode()}
                for command in (".id", "/id"):
                    with self.subTest(command=command):
                        _, upstream, replies = self.run_pump(
                            [page, {"type": "chat", "text": command}],
                            drop_reply="cheats")
                        self.assertEqual(upstream, [page])
                        self.assertEqual(replies[0]["text"], expected)
        save = {"inventory": {"main": [{"id": 0, "n": 0, "data": 0}], "sel": 0}}
        blob = gzip.compress(json.dumps(save).encode())
        page = {"type": "save_progress", "index": 0, "total": 1,
                "data": base64.b64encode(blob).decode()}
        _, _, replies = self.run_pump([page, {"type": "chat", "text": "/id"}],
                                      drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "Held: empty")
        _, _, replies = self.run_pump([{"type": "chat", "text": ".id"}],
                                      drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "No complete save data received yet.")

    def test_id_prefers_live_outfit_held_id_over_stale_save_selection(self):
        main = [
            {"id": 1, "n": 1, "data": 0},
            {"id": 256, "n": 1, "data": 0},
            {"id": 315, "n": 1, "data": 0},
        ]
        save = {"inventory": {"main": main, "sel": 1}}
        blob = gzip.compress(json.dumps(save).encode())
        page = {"type": "save_progress", "index": 0, "total": 1,
                "data": base64.b64encode(blob).decode()}
        outfit = {"type": "outfit",
                  "outfit": {"held": {"id": 315}, "armor": [], "look": 1}}
        _, _, replies = self.run_pump(
            [page, outfit, {"type": "chat", "text": "/id"}], drop_reply="cheats")
        self.assertEqual(replies[0]["text"],
                         "Held: Minecart (id 315, meta 0, count 1)")
        empty_outfit = {"type": "outfit",
                        "outfit": {"held": {}, "armor": [], "look": 1}}
        _, _, replies = self.run_pump(
            [page, empty_outfit, {"type": "chat", "text": "/id"}], drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "Held: empty")

    def test_go_joins_cached_dimension_by_title_and_key(self):
        session = {
            "dimensions": {
                "book-b3e62ff39abc2657": {"key": "book-b3e62ff39abc2657",
                                           "title": "Song For Deep Time"},
                "book-b3e62fd13e4ad48b": {"key": "book-b3e62fd13e4ad48b",
                                           "title": "chudland"},
                "book-b3e62f80d5207709": {"key": "book-b3e62f80d5207709",
                                           "title": "Notch"},
            },
            "player": {"id": "a" * 32, "name": "Me"},
        }
        for command in ('.go "Song For Deep Time"', '.goto "Song For Deep Time"',
                        '/goto "Song For Deep Time"', '.join "Song For Deep Time"',
                        '/join "Song For Deep Time"', '.realm "Song For Deep Time"',
                        '/realm "Song For Deep Time"', '.dimension "Song For Deep Time"'):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}],
                    session=session, drop_reply="cheats")
                self.assertEqual(upstream, [{"type": "join", "realm": {
                    "kind": "dimension", "key": "book-b3e62ff39abc2657"}}])
                self.assertEqual(replies[0]["text"], "Joining Song For Deep Time")
        for command in (".realm notch", "/realm notch", ".goto Notch", "/goto Notch",
                        ".join Notch", "/join Notch"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}],
                    session=session, drop_reply="cheats")
                self.assertEqual(upstream, [{"type": "join", "realm": {
                    "kind": "dimension", "key": "book-b3e62f80d5207709"}}])
                self.assertEqual(replies[0]["text"], "Joining Notch")
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".go chud"}], session=session, drop_reply="cheats")
        self.assertEqual(upstream, [{"type": "join", "realm": {
            "kind": "dimension", "key": "book-b3e62fd13e4ad48b"}}])
        self.assertEqual(replies[0]["text"], "Joining chudland")
        _, go_upstream, go_replies = self.run_pump(
            [{"type": "chat", "text": ".go hall"}], session=session, drop_reply="cheats")
        self.assertEqual(go_upstream, [{"type": "join", "realm": {"kind": "hall"}}])
        self.assertEqual(go_replies[0]["text"], "Joining Hall")
        for command in (".hub", "/hub"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session, drop_reply="cheats")
                self.assertEqual(upstream, go_upstream)
                self.assertEqual(replies, go_replies)
        home_upstream, home_replies = self.run_pump(
            [{"type": "chat", "text": ".go home"}], session=session, drop_reply="cheats")[1:]
        self.assertEqual(home_upstream, [{"type": "join", "realm": {
            "kind": "home", "owner": "a" * 32}}])
        self.assertEqual(home_replies[0]["text"], "Joining Home")
        for command in (".home", "/home"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session, drop_reply="cheats")
                self.assertEqual(upstream, home_upstream)
                self.assertEqual(replies, home_replies)
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".go nope"}], session=session, drop_reply="cheats")
        self.assertEqual(len(upstream), 1)
        self.assertEqual(upstream[0]["type"], "lookup_dimensions")
        self.assertEqual(upstream[0]["names"], ["nope"])
        self.assertEqual(replies, [])

    def test_realm_and_goto_lookup_uncached_dimensions_on_demand(self):
        cases = (
            (".realm Balls", "Joining Balls", True),
            ("/goto Balls", "Joining Balls", True),
            (".realm Nobody", "Unknown player: Nobody", False),
            (".goto Nobody", "Unknown realm: Nobody", False),
        )
        for command, expected, found in cases:
            with self.subTest(command=command):
                session = {
                    "player": {"id": "a" * 32, "name": "Me"},
                    "realm": {"kind": "hall"},
                }
                ctx, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session,
                    drop_reply="cheats")
                self.assertEqual(replies, [])
                self.assertEqual(len(upstream), 1)
                lookup = upstream[0]
                self.assertEqual(lookup["type"], "lookup_dimensions")
                self.assertEqual(lookup["names"],
                                 [command.split(None, 1)[1].casefold()])
                request_id = lookup["request"]
                self.assertGreaterEqual(request_id, 1_000_000)
                self.assertIn(request_id, session["pending_dimension_lookups"])
                up_send, up_recv = socket.socketpair()
                sender, src = socket.socketpair()
                dst, receiver = socket.socketpair()
                for sock in (up_send, up_recv, sender, src, dst, receiver):
                    sock.settimeout(3)
                session["upstream_sock"] = up_send
                session.pop("client_gone", None)
                worker = threading.Thread(target=ctx["pump"],
                                          args=(src, dst, "S>C", None, session))
                worker.start()
                try:
                    dims = ([{"key": "book-b3e62f6926d3864f", "title": "Balls",
                              "seed": 7, "terrain": 8}] if found else [])
                    sender.sendall(encode({
                        "type": "dimension_entries", "request": request_id,
                        "dimensions": dims}))
                    sender.shutdown(socket.SHUT_WR)
                    worker.join(timeout=3)
                    self.assertFalse(worker.is_alive())
                    joins = read_all(up_recv)
                    if found:
                        self.assertEqual(joins, [{"type": "join", "realm": {
                            "kind": "dimension",
                            "key": "book-b3e62f6926d3864f"}}])
                        self.assertEqual(session["dimensions"][
                            "book-b3e62f6926d3864f"]["title"], "Balls")
                        self.assertEqual(session["dimension_seeds"][
                            "book-b3e62f6926d3864f"], {"seed": 7, "terrain": 8})
                    else:
                        self.assertEqual(joins, [])
                    client_frames = read_all(receiver)
                    self.assertEqual([f["text"] for f in client_frames], [expected])
                    self.assertEqual(read_all(sender), [])
                    self.assertEqual(session["pending_dimension_lookups"], {})
                finally:
                    for sock in (up_send, up_recv, sender, src, dst, receiver):
                        sock.close()

    def test_random_command_joins_a_realm_from_the_realms_list(self):
        cases = (
            ({"realm": {"kind": "hall"},
              "realm_list": ["book-a"],
              "dimensions": {"book-a": {"key": "book-a", "title": "Alpha"}}},
             {"type": "join", "realm": {"kind": "dimension", "key": "book-a"}},
             "Joining Alpha"),
            ({"realm": {"kind": "dimension", "key": "book-a"},
              "realm_list": ["book-a", "book-b"],
              "dimensions": {"book-a": {"key": "book-a", "title": "Alpha"},
                             "book-b": {"key": "book-b", "title": "Beta"}}},
             {"type": "join", "realm": {"kind": "dimension", "key": "book-b"}},
             "Joining Beta"),
            ({"realm": {"kind": "hall"},
              "realm_list": ["book-c"],
              "dimensions": {}},
             {"type": "join", "realm": {"kind": "dimension", "key": "book-c"}},
             "Joining book-c"),
            ({"realm": {"kind": "hall"}, "realm_list": []},
             None, "No realms in the realm list yet."),
        )
        for session, expected_join, expected_text in cases:
            for command in (".random", "/random"):
                with self.subTest(command=command, expected=expected_text):
                    _, upstream, replies = self.run_pump(
                        [{"type": "chat", "text": command}],
                        session=dict(session), drop_reply="cheats")
                    self.assertEqual(upstream,
                                     [] if expected_join is None else [expected_join])
                    self.assertEqual(replies[0]["text"], expected_text)

    def test_owner_warning_poller_sends_local_warning_when_pebble_online(self):
        ctx = load_pump()
        self.assertEqual(ctx["owner_online_names"](
            {"online": [{"name": "Pebble", "style": "plain"},
                        {"name": "other", "style": "plain"}]}, "pebble"),
            ["Pebble"])
        self.assertEqual(ctx["owner_online_names"](
            {"online": [{"name": "other"}]}, "pebble"), [])
        self.assertIsNone(ctx["owner_warning_packet"]({"online": []}))
        self.assertEqual(ctx["owner_warning_packet"](
            {"online": [{"name": "pebble", "style": "plain"}]}),
            {"type": "error", "message": "Owner warning: pebble is online!"})
        self.assertIsNone(ctx["owner_warning_packet"]({"bad": "shape"}))

        ctx["OWNER_WARNING_INTERVAL"] = 0.05
        ctx["fetch_online_json"] = lambda: {
            "online": [{"name": "Pebble", "style": "plain"},
                       {"name": "other", "style": "plain"}]}
        session = {}
        sender, receiver = socket.socketpair()
        for sock in (sender, receiver):
            sock.settimeout(3)
        session["client_out"] = sender
        try:
            thread = ctx["start_owner_warning_poller"](session, sender)
            self.assertIsNotNone(thread)
            self.assertEqual(read_frame(receiver), {
                "type": "error",
                "message": "Owner warning: Pebble is online!"})
            session["client_gone"] = True
            session["owner_warning_stop"].set()
            thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
        finally:
            sender.close()
            receiver.close()

    def test_dimension_directory_populates_go_cache(self):
        ctx = load_pump()
        session = {}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "dimension_directory", "dimensions": [
                {"key": "book-abc", "title": "Test Realm", "seed": 1, "terrain": 8}]}))
            sender.sendall(encode({"type": "realms", "dimensions": ["book-xyz"]}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            self.assertEqual(session["dimensions"]["book-abc"]["title"], "Test Realm")
            self.assertIn("book-xyz", session["dimensions"])
            self.assertEqual(session["realm_list"], ["book-xyz"])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_clone_copies_exact_outfit_armor_into_progress(self):
        save = {"location": {"realm": {"kind": "hall"}},
                "inventory": {"main": [{"id": 1, "n": 1, "data": 0}],
                              "armor": [{"id": 0, "n": 0, "data": 0}] * 4}}
        blob = gzip.compress(json.dumps(save).encode())
        page = {"type": "save_progress", "index": 0, "total": 1,
                "data": base64.b64encode(blob).decode()}
        session = {
            "realm": {"kind": "hall"},
            "player": {"id": "a" * 32, "name": "Me"},
            "welcome_body": b'{"type":"welcome","version":4}',
            "players_by_name": {
                "mememaid": {"id": "b" * 32, "name": "Mememaid",
                             "realm": {"kind": "hall"}},
                "b" * 32: {"id": "b" * 32, "name": "Mememaid",
                           "realm": {"kind": "hall"}},
            },
            "outfits_by_id": {
                "b" * 32: {"armor": [
                    {"id": 281, "trim": 2727436689, "mat": 2106},
                    {"id": 282, "trim": 2812027411, "mat": 2106},
                    {},
                    {"id": 284, "data": 3},
                ], "look": 2302772454},
            },
        }
        ctx, upstream, replies = self.run_pump(
            [page, {"type": "chat", "text": ".clone mememaid"}],
            session=session, drop_reply="cheats")
        self.assertEqual(upstream, [page])
        self.assertEqual([m["type"] for m in replies], ["styled_chat"])
        self.assertEqual(replies[0]["text"], "Cloning Mememaid's armor (reconnecting...)")
        self.assertFalse(session.get("clone_reconnect"))
        queued = ctx["PENDING_CLONE_SAVES"]["a" * 32]
        self.assertEqual(queued["inventory"]["armor"], [
            {"id": 281, "n": 1, "data": 0, "trim": 2727436689, "mat": 2106},
            {"id": 282, "n": 1, "data": 0, "trim": 2812027411, "mat": 2106},
            {"id": 0, "n": 0, "data": 0},
            {"id": 284, "n": 1, "data": 3},
        ])
        self.assertEqual(queued["inventory"]["main"], save["inventory"]["main"])
        # Missing target/outfit/save are reported cleanly.
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": ".clone nobody"}], session=session,
            drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "Unknown player: nobody")
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": ".clone mememaid"}], session=session,
            drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "No complete save data received yet.")

    def test_setslot_sets_armor_and_equipment_slots(self):
        save = {"location": {"realm": {"kind": "hall"}},
                "inventory": {"main": [{"id": 1, "n": 1, "data": 0},
                                       {"id": 3, "n": 5, "data": 0}], "sel": 1,
                              "armor": [{"id": 0, "n": 0, "data": 0}] * 4,
                              "ring": {"id": 0, "n": 0, "data": 0}}}
        blob = gzip.compress(json.dumps(save).encode())
        page = {"type": "save_progress", "index": 0, "total": 1,
                "data": base64.b64encode(blob).decode()}
        session = {
            "realm": {"kind": "hall"},
            "player": {"id": "a" * 32, "name": "Me"},
        }
        ctx, upstream, replies = self.run_pump(
            [page, {"type": "chat", "text": "/setslot head 2"}],
            session=session, drop_reply="cheats")
        self.assertEqual(upstream, [page])
        self.assertEqual([m["type"] for m in replies], ["styled_chat"])
        self.assertEqual(replies[0]["text"],
                         "Set head slot to Cobblestone (2) (reconnecting...)")
        self.assertNotIn("clone_reconnect", session)
        queued = ctx["PENDING_CLONE_SAVES"]["a" * 32]
        self.assertEqual(queued["inventory"]["armor"][0],
                         {"id": 2, "n": 1, "data": 0})
        self.assertEqual(queued["inventory"]["armor"][1:],
                         [{"id": 0, "n": 0, "data": 0}] * 3)
        self.assertEqual(queued["inventory"]["main"], save["inventory"]["main"])
        # Other slot kinds and clear work too; item names / data suffixes parse.
        for command, check in (
            (".setslot chest 282", lambda inv: inv["armor"][1] == {"id": 282, "n": 1, "data": 0}),
            (".setslot hand 3:2", lambda inv: inv["main"][1] == {"id": 3, "n": 1, "data": 2}),
            (".setslot ring 305", lambda inv: inv["ring"] == {"id": 305, "n": 1, "data": 0}),
            (".setslot head clear", lambda inv: inv["armor"][0] == {"id": 0, "n": 0, "data": 0}),
            (".setslot 1 2", lambda inv: inv["armor"][0] == {"id": 2, "n": 1, "data": 0}),
            ("/setslot 2 282", lambda inv: inv["armor"][1] == {"id": 282, "n": 1, "data": 0}),
            (".setslot 3 283", lambda inv: inv["armor"][2] == {"id": 283, "n": 1, "data": 0}),
            (".setslot 4 284", lambda inv: inv["armor"][3] == {"id": 284, "n": 1, "data": 0}),
            (".setslot 5 3:2", lambda inv: inv["main"][1] == {"id": 3, "n": 1, "data": 2}),
            (".setslot 6 305", lambda inv: inv["ring"] == {"id": 305, "n": 1, "data": 0}),
            (".setslot 7 306", lambda inv: inv["shield"] == {"id": 306, "n": 1, "data": 0}),
            (".setslot 8 307", lambda inv: inv["cape"] == {"id": 307, "n": 1, "data": 0}),
            (".setslot 9 308", lambda inv: inv["lantern"] == {"id": 308, "n": 1, "data": 0}),
            (".setslot 10 309", lambda inv: inv["backpack"] == {"id": 309, "n": 1, "data": 0}),
            (".setslot 11 310", lambda inv: inv["quiver"] == {"id": 310, "n": 1, "data": 0}),
            (".setslot 12 311", lambda inv: inv["cart"] == {"id": 311, "n": 1, "data": 0}),
            (".setslot 13 312", lambda inv: inv["pouch"] == {"id": 312, "n": 1, "data": 0}),
            (".setslot 13 clear", lambda inv: inv["pouch"] == {"id": 0, "n": 0, "data": 0}),
        ):
            with self.subTest(command=command):
                ctx, _, replies = self.run_pump(
                    [page, {"type": "chat", "text": command}],
                    session=session, drop_reply="cheats")
                self.assertEqual(replies[0]["type"], "styled_chat")
                self.assertIn("(reconnecting...)", replies[0]["text"])
                inv = ctx["PENDING_CLONE_SAVES"]["a" * 32]["inventory"]
                self.assertTrue(check(inv))
        # Invalid forms report cleanly and do not queue a save.
        for command, expected in (
            (".setslot head", "Use .setslot <slot> <item|clear>"),
            (".setslot nose 2", "Unknown slot: nose"),
            (".setslot 14 2", "Unknown slot: 14"),
            (".setslot head nope", "Unknown item: nope"),
        ):
            with self.subTest(command=command):
                ctx, _, replies = self.run_pump(
                    [page, {"type": "chat", "text": command}],
                    session=session, drop_reply="cheats")
                self.assertEqual(replies[0]["text"], expected)
                self.assertNotIn("a" * 32, ctx["PENDING_CLONE_SAVES"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/setslot head 2"}],
            session=session, drop_reply="cheats")
        self.assertEqual(replies[0]["text"], "No complete save data received yet.")
        # Pending slot edits use the same login-progress replacement path.
        pending = {"inventory": {"main": [], "armor": [
            {"id": 2, "n": 1, "data": 0},
            {"id": 0, "n": 0, "data": 0},
            {"id": 0, "n": 0, "data": 0},
            {"id": 0, "n": 0, "data": 0}]}}
        ctx = load_pump(inject_operator=False)
        own_id = "a" * 32
        ctx["PENDING_CLONE_SAVES"][own_id] = pending
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None,
                                                            {"player": {"id": own_id}}))
        worker.start()
        try:
            sender.sendall(encode({"type": "progress", "index": 0, "total": 1,
                                   "data": base64.b64encode(b"old").decode()}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            pages = [m for m in read_all(receiver) if m.get("type") == "progress"]
            self.assertEqual(len(pages), 1)
            applied = json.loads(gzip.decompress(base64.b64decode(pages[0]["data"])))
            self.assertEqual(applied, pending)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_clone_pending_save_replaces_login_progress_pages(self):
        ctx = load_pump(inject_operator=False)
        own_id = "a" * 32
        pending = {"location": {"realm": {"kind": "hall"}},
                   "inventory": {"main": [], "armor": [
                       {"id": 281, "n": 1, "data": 0, "mat": 2106},
                       {"id": 0, "n": 0, "data": 0},
                       {"id": 0, "n": 0, "data": 0},
                       {"id": 0, "n": 0, "data": 0}]}}
        ctx["PENDING_CLONE_SAVES"][own_id] = pending
        session = {"player": {"id": own_id, "name": "Me"}}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "progress", "index": 0, "total": 2,
                                   "data": base64.b64encode(b"old0").decode()}))
            sender.sendall(encode({"type": "progress", "index": 1, "total": 2,
                                   "data": base64.b64encode(b"old1").decode()}))
            sender.sendall(encode({"type": "joined", "realm": {"kind": "hall"}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            got = read_all(receiver)
            pages = [m for m in got if m.get("type") == "progress"]
            self.assertEqual(len(pages), 1)
            self.assertEqual(pages[0]["index"], 0)
            self.assertEqual(pages[0]["total"], 1)
            cloned = json.loads(gzip.decompress(base64.b64decode(pages[0]["data"])))
            self.assertEqual(cloned, pending)
            self.assertEqual([m["type"] for m in got], ["progress", "joined"])
            self.assertNotIn(own_id, ctx["PENDING_CLONE_SAVES"])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_outfits_frame_populates_clone_cache(self):
        ctx = load_pump()
        session = {}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "outfits", "players": [{
                "id": "b" * 32,
                "outfit": {"armor": [{"id": 281}, {}, {}, {}], "look": 1}}]}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            read_frame(receiver)
            self.assertEqual(session["outfits_by_id"]["b" * 32]["armor"][0]["id"], 281)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_ignore_command_persists_and_lists_users(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ignored-users.json")
            ctx = load_pump(drop_reply="cheats", ignored_file=path)
            session = {"realm": {"kind": "hall"},
                       "player": {"id": "a" * 32, "name": "Me"}}
            _, upstream, replies = self.run_pump(
                [{"type": "chat", "text": ".ignore Mememaid"}],
                session=session, drop_reply="cheats", ignored_file=path)
            self.assertEqual(upstream, [])
            self.assertIn("Ignoring Mememaid", replies[0]["text"])
            stored = json.loads(Path(path).read_text(encoding="utf-8"))
            self.assertEqual(stored, {"ignored": ["mememaid"]})
            # A fresh proxy context reloads the file and lists it.
            _, _, replies = self.run_pump(
                [{"type": "chat", "text": ".ignore"}],
                session=session, drop_reply="cheats", ignored_file=path)
            self.assertEqual(replies[0]["text"], "Ignored users: mememaid")
            # Adding again is idempotent; unignore removes and persists.
            _, _, replies = self.run_pump(
                [{"type": "chat", "text": ".ignore MEMEMAID"}],
                session=session, drop_reply="cheats", ignored_file=path)
            self.assertIn("Already ignoring", replies[0]["text"])
            _, _, replies = self.run_pump(
                [{"type": "chat", "text": ".unignore mememaid"}],
                session=session, drop_reply="cheats", ignored_file=path)
            self.assertIn("No longer ignoring", replies[0]["text"])
            self.assertEqual(json.loads(Path(path).read_text(encoding="utf-8")),
                             {"ignored": []})

    def test_ignored_user_chat_text_is_replaced_with_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "ignored-users.json")
            Path(path).write_text(json.dumps({"ignored": ["mememaid"]}),
                                  encoding="utf-8")
            ctx = load_pump(ignored_file=path, drop_reply="cheats")
            sender, src = socket.socketpair()
            dst, receiver = socket.socketpair()
            for sock in (sender, src, dst, receiver):
                sock.settimeout(3)
            worker = threading.Thread(target=ctx["pump"],
                                      args=(src, dst, "S>C", None, open_session()))
            worker.start()
            try:
                frames = [
                    {"type": "styled_chat",
                     "from": {"id": "b" * 32, "name": "Mememaid",
                              "realm": {"kind": "hall"}},
                     "text": "secret message", "global": True},
                    {"type": "styled_chat",
                     "from": {"id": "c" * 32, "name": "SomeoneElse",
                              "realm": {"kind": "hall"}},
                     "text": "visible", "global": True},
                    {"type": "supporter_chat",
                     "from": {"id": "b" * 32, "name": "MEMEMAID"},
                     "text": "also hidden"},
                ]
                for frame in frames:
                    sender.sendall(encode(frame))
                sender.shutdown(socket.SHUT_WR)
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())
                got = read_all(receiver)
                self.assertEqual([m.get("text") for m in got],
                                 ["<blocked>", "visible", "<blocked>"])
                self.assertEqual(got[0]["from"]["name"], "Mememaid")
                self.assertEqual(got[0]["type"], "styled_chat")
            finally:
                for sock in (sender, src, dst, receiver):
                    sock.close()

    def test_realm_command_joins_the_players_current_realm(self):
        session = {"players_by_name": {
            "astra": {"id": "b" * 32, "name": "AstraFortuna",
                      "realm": {"kind": "home", "owner": "b" * 32}},
            "b" * 32: {"id": "b" * 32, "name": "AstraFortuna",
                       "realm": {"kind": "home", "owner": "b" * 32}},
        }}
        for command in (".realm astra", "/realm astra",
                        ".dimension astra", "/dimension astra"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session,
                    drop_reply="cheats")
                self.assertEqual(upstream, [{"type": "join",
                                             "realm": {"kind": "home", "owner": "b" * 32}}])
                self.assertEqual(replies[0]["text"], "Joining AstraFortuna's realm")
        for command in (".goto astra", "/goto astra"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session,
                    drop_reply="cheats")
                self.assertEqual(upstream, [{"type": "join",
                                             "realm": {"kind": "home", "owner": "b" * 32}}])
                self.assertEqual(replies[0]["text"], "Joining AstraFortuna")
        for command in (".realm nobody", "/dimension nobody"):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session,
                    drop_reply="cheats")
                self.assertEqual(len(upstream), 1)
                self.assertEqual(upstream[0]["type"], "lookup_dimensions")
                self.assertEqual(upstream[0]["names"], ["nobody"])
                self.assertEqual(replies, [])

    def test_time_and_day_commands_update_local_clock(self):
        clock = {"time": 50000.0, "sky": 0, "left": 100.0,
                 "spell": True, "spell_left": 50.0}
        session = {
            "realm": {"kind": "dimension", "key": "book-x"},
            "player": {"id": "a" * 32, "name": "Me"},
            "clock": dict(clock), "clock_time": 50000.0,
            "server_clock_time": 50000.0,
            "clock_realm": {"kind": "dimension", "key": "book-x"},
        }
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": "/day"}], session=session, drop_reply="cheats")
        self.assertEqual(upstream, [])
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 49000.0)
        self.assertTrue(clocks[0]["snap"])
        self.assertIn("Time set to 49000.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        self.assertEqual(session["clock_offset"], -1000.0)
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": ".time set noon"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(clocks[0]["clock"]["time"], 54000.0)
        self.assertIn("Time set to 54000.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/time add 500"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(clocks[0]["clock"]["time"], 54500.0)
        self.assertIn("Added 500 to the time.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/time"}], session=session, drop_reply="cheats")
        self.assertEqual([r for r in replies if r.get("type") == "clock"], [])
        self.assertIn("Day 2, time 6500.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/time set nope"}], session=session,
            drop_reply="cheats")
        self.assertIn("Usage: /time set <day|noon|night|midnight|number>",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        # /night is the night shortcut too.
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/night"}], session=session, drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(clocks[0]["clock"]["time"], 61000.0)

    def test_time_command_sends_matching_ticks_for_realm_clock(self):
        clock = {"time": 17079.666666666664, "ticks": 50339, "sky": 0,
                 "left": 3883.1313, "spell": True, "spell_left": 112.0035}
        session = {
            "realm": {"kind": "dimension", "key": "book-x"},
            "player": {"id": "a" * 32, "name": "Me"},
            "clock": dict(clock), "clock_time": clock["time"],
            "clock_ticks": clock["ticks"], "clock_slope": 1.0 / 3.0,
            "clock_lead": True,
            "clock_realm": {"kind": "dimension", "key": "book-x"},
        }
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": "/day"}], session=session, drop_reply="cheats")
        self.assertEqual(upstream, [])
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 1000.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 2100)
        self.assertTrue(clocks[0]["lead"])
        self.assertTrue(clocks[0]["snap"])
        self.assertEqual(session["clock_time"], 1000.0)
        self.assertEqual(session["clock_ticks"], 2100)
        self.assertEqual(session["clock_offset"], 0.0)
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/time set noon"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 6000.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 17100)
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/time add 500"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 6500.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 18600)

    def test_follower_server_clock_rewrites_ticks_with_local_offset(self):
        ctx = load_pump(inject_operator=False)
        session = {"clock_offset": -5000.0, "clock_tick_offset": -15000,
                   "realm": {"kind": "dimension", "key": "book-x"}}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "clock",
                                   "realm": {"kind": "dimension", "key": "book-x"},
                                   "lead": False, "snap": False,
                                   "clock": {"time": 10000.0, "ticks": 30000, "sky": 0,
                                             "left": 10.0, "spell": False,
                                             "spell_left": 0.0}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            out = read_frame(receiver)
            self.assertEqual(out["type"], "clock")
            self.assertEqual(out["clock"]["time"], 5000.0)
            self.assertEqual(out["clock"]["ticks"], 15000)
            self.assertEqual(session["server_clock_time"], 10000.0)
            self.assertEqual(session["server_clock_ticks"], 30000)
            self.assertEqual(session["clock_time"], 5000.0)
            self.assertEqual(session["clock_ticks"], 15000)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_day_lock_commands_toggle_forever_day(self):
        clock = {"time": 17079.666666666664, "ticks": 50339, "sky": 0,
                 "left": 3883.1313, "spell": True, "spell_left": 112.0035}
        session = {
            "realm": {"kind": "dimension", "key": "book-x"},
            "player": {"id": "a" * 32, "name": "Me"},
            "clock": dict(clock), "clock_time": clock["time"],
            "clock_ticks": clock["ticks"], "clock_slope": 1.0 / 3.0,
            "clock_lead": True, "day_lock": True,
            "clock_realm": {"kind": "dimension", "key": "book-x"},
        }
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": "/day-off"}], session=session,
            drop_reply="cheats")
        self.assertEqual(upstream, [])
        self.assertFalse(session["day_lock"])
        self.assertIn("Day lock off.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/day-on"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 1000.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 2100)
        self.assertTrue(session["day_lock"])
        self.assertEqual(session["day_lock_target_time"], 1000.0)
        self.assertIn("Day lock on.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/night"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 13000.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 38100)
        self.assertFalse(session["day_lock"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/day"}], session=session,
            drop_reply="cheats")
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(len(clocks), 1)
        self.assertEqual(clocks[0]["clock"]["time"], 1000.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 2100)
        self.assertTrue(session["day_lock"])
        self.assertIn("Time set to 1000.",
                      [r.get("text") for r in replies if r.get("type") == "styled_chat"])
        _, _, replies = self.run_pump(
            [{"type": "chat", "text": "/time set noon"}], session=session,
            drop_reply="cheats")
        self.assertFalse(session["day_lock"])
        clocks = [r for r in replies if r.get("type") == "clock"]
        self.assertEqual(clocks[0]["clock"]["time"], 6000.0)
        self.assertEqual(clocks[0]["clock"]["ticks"], 17100)

    def test_day_lock_default_rewrites_join_clock_to_day(self):
        ctx = load_pump(inject_operator=False)
        session = {"day_lock": True, "ingame": True, "clock_lead": True,
                   "clock_slope": 1.0 / 3.0,
                   "clock_realm": {"kind": "dimension", "key": "book-x"}}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "clock",
                                   "realm": {"kind": "dimension", "key": "book-x"},
                                   "lead": True, "snap": True,
                                   "clock": {"time": 17120.0, "ticks": 50460, "sky": 0,
                                             "left": 10.0, "spell": False,
                                             "spell_left": 0.0}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            out = read_frame(receiver)
            self.assertEqual(out["type"], "clock")
            self.assertEqual(out["clock"]["time"], 1000.0)
            self.assertEqual(out["clock"]["ticks"], 2100)
            self.assertTrue(out["snap"])
            self.assertEqual(session["day_lock_target_time"], 1000.0)
            self.assertEqual(session["day_lock_target_ticks"], 2100)
            self.assertEqual(session["clock_time"], 1000.0)
            self.assertEqual(session["clock_ticks"], 2100)
            self.assertEqual(session["clock_sample_time"], 17120.0)
            self.assertEqual(session["clock_sample_ticks"], 50460)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_day_lock_periodically_resyncs_clock(self):
        ctx = load_pump(inject_operator=False)
        session = {
            "day_lock": True, "ingame": True, "clock_lead": True,
            "clock_slope": 1.0 / 3.0, "clock_time": 1000.0, "clock_ticks": 2100,
            "day_lock_target_time": 1000.0, "day_lock_target_ticks": 2100,
            "day_lock_last_sent": 0.0,
            "clock_realm": {"kind": "dimension", "key": "book-x"},
            "clock": {"time": 1000.0, "ticks": 2100, "sky": 0,
                      "left": 10.0, "spell": False, "spell_left": 0.0},
        }
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "poses_moving", "players": [],
                                   "motions": []}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            first = read_frame(receiver)
            second = read_frame(receiver)
            self.assertEqual(first["type"], "poses_moving")
            self.assertEqual(second["type"], "clock")
            self.assertEqual(second["clock"]["time"], 1000.0)
            self.assertEqual(second["clock"]["ticks"], 2100)
            self.assertTrue(second["snap"])
            self.assertGreater(session["day_lock_last_sent"], 0.0)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_day_lock_skips_hall_and_throttles_resync_to_120s(self):
        ctx = load_pump(inject_operator=False)
        base = {
            "day_lock": True, "ingame": True, "clock_lead": True,
            "clock_slope": 1.0 / 3.0, "clock_time": 1000.0, "clock_ticks": 2100,
            "day_lock_target_time": 1000.0, "day_lock_target_ticks": 2100,
            "day_lock_last_sent": 0.0,
            "clock": {"time": 1000.0, "ticks": 2100, "sky": 0,
                      "left": 10.0, "spell": False, "spell_left": 0.0},
        }
        def run(session, messages):
            sender, src = socket.socketpair()
            dst, receiver = socket.socketpair()
            for sock in (sender, src, dst, receiver):
                sock.settimeout(3)
            worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
            worker.start()
            try:
                for message in messages:
                    sender.sendall(encode(message))
                sender.shutdown(socket.SHUT_WR)
                worker.join(timeout=3)
                self.assertFalse(worker.is_alive())
                return read_all(receiver)
            finally:
                for sock in (sender, src, dst, receiver):
                    sock.close()
        hall = dict(base, realm={"kind": "hall"}, clock_realm={"kind": "hall"})
        frames = run(hall, [
            {"type": "clock", "realm": {"kind": "hall"}, "lead": True, "snap": True,
             "clock": {"time": 17120.0, "ticks": 50460, "sky": 0,
                       "left": 10.0, "spell": False, "spell_left": 0.0}},
            {"type": "poses_moving", "players": [], "motions": []},
        ])
        self.assertEqual([f["type"] for f in frames], ["clock", "poses_moving"])
        self.assertEqual(frames[0]["clock"]["time"], 17120.0)
        recent = dict(base, clock_realm={"kind": "dimension", "key": "book-x"},
                      day_lock_last_sent=time.monotonic() - 60)
        frames = run(recent, [{"type": "poses_moving", "players": [], "motions": []}])
        self.assertEqual([f["type"] for f in frames], ["poses_moving"])
        due = dict(base, clock_realm={"kind": "dimension", "key": "book-x"},
                   day_lock_last_sent=time.monotonic() - 121)
        frames = run(due, [{"type": "poses_moving", "players": [], "motions": []}])
        self.assertEqual([f["type"] for f in frames], ["poses_moving", "clock"])
        self.assertEqual(frames[1]["clock"]["time"], 1000.0)

    def test_day_lock_handles_home_clock_null_and_client_time(self):
        ctx = load_pump(inject_operator=False)
        session = {"day_lock": True, "ingame": True}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "clock",
                                   "realm": {"kind": "home", "owner": "a" * 32},
                                   "lead": True, "clock": None, "snap": True}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            out = read_frame(receiver)
            self.assertEqual(out["clock"], None)
            self.assertEqual(session["clock_realm"],
                             {"kind": "home", "owner": "a" * 32})
            self.assertTrue(session["clock_lead"])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()
        session = {"day_lock": True, "clock_realm": {"kind": "home", "owner": "a" * 32},
                   "clock_lead": True}
        _, _, replies = self.run_pump(
            [{"type": "clock", "clock": {"time": 217000.0, "sky": 0,
                                         "left": 10.0, "spell": False,
                                         "spell_left": 0.0}}],
            session=session, drop_reply="cheats")
        self.assertEqual(replies, [])
        self.assertEqual(session["clock_time"], 217000.0)
        self.assertEqual(session["day_lock_target_time"], 217000.0)

    def test_server_clock_frames_follow_local_time_offset(self):
        ctx = load_pump(inject_operator=False)
        session = {"clock_offset": 5000.0, "realm": {"kind": "dimension", "key": "book-x"}}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "clock",
                                   "realm": {"kind": "dimension", "key": "book-x"},
                                   "lead": False, "snap": False,
                                   "clock": {"time": 10000.0, "sky": 0, "left": 10.0,
                                             "spell": False, "spell_left": 0.0}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            out = read_frame(receiver)
            self.assertEqual(out["type"], "clock")
            self.assertEqual(out["clock"]["time"], 15000.0)
            self.assertEqual(session["server_clock_time"], 10000.0)
            self.assertEqual(session["clock_time"], 15000.0)
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_tpa_sends_vanilla_teleport_request(self):
        target_id = "d" * 32
        session = {"players_by_name": {
            "derpyy": {"id": target_id, "name": "Derpyy", "realm": {"kind": "hall"}},
            target_id: {"id": target_id, "name": "Derpyy", "realm": {"kind": "hall"}},
        }}
        for command in (".tpa derpy", "/tpa Derpyy", ".tpa " + target_id):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session,
                    drop_reply="cheats")
                self.assertEqual(upstream, [{"type": "teleport_request",
                                             "player": target_id}])
                self.assertEqual(replies[0]["text"],
                                 "Teleport request sent to Derpyy.")
        for command, expected in ((".tpa", "Use /tpa <player>."),
                                  ("/tpa nobody", "Unknown player: nobody")):
            with self.subTest(command=command):
                _, upstream, replies = self.run_pump(
                    [{"type": "chat", "text": command}], session=session,
                    drop_reply="cheats")
                self.assertEqual(upstream, [])
                self.assertEqual(replies[0]["text"], expected)

    def test_tpa_accept_and_deny_use_pending_requests(self):
        ctx = load_pump()
        session = {}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "teleport_request", "from": {
                "id": "d" * 32, "name": "Derpyy", "realm": {"kind": "hall"}}}))
            sender.sendall(encode({"type": "teleport_request", "from": {
                "id": "e" * 32, "name": "Eddend", "realm": {"kind": "home", "owner": "e" * 32}}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            got = read_all(receiver)
            self.assertEqual([m["type"] for m in got],
                             ["teleport_request", "teleport_request"])
            self.assertIn("d" * 32, session["teleport_requests"])
            self.assertIn("e" * 32, session["teleport_requests"])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".tpaccept derpy"}], session=session,
            drop_reply="cheats")
        self.assertEqual(upstream, [{"type": "teleport_accept", "player": "d" * 32}])
        self.assertEqual(replies[0]["text"], "Accepted teleport request from Derpyy.")
        self.assertNotIn("d" * 32, session["teleport_requests"])
        self.assertIn("e" * 32, session["teleport_requests"])
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": "/tpdeny"}], session=session,
            drop_reply="cheats")
        self.assertEqual(upstream, [])
        self.assertEqual(replies[0]["text"], "Denied teleport request from Eddend.")
        self.assertEqual(session["teleport_requests"], {})
        _, upstream, replies = self.run_pump(
            [{"type": "chat", "text": "/tpaccept"}], session=session,
            drop_reply="cheats")
        self.assertEqual(upstream, [])
        self.assertEqual(replies[0]["text"], "No pending teleport request.")

    def test_realm_command_without_arguments_reports_current_world(self):
        cases = (
            ({"realm": {"kind": "hall"}}, "Realm: the Hall"),
            ({"realm": {"kind": "home", "owner": "b" * 32},
              "player": {"id": "b" * 32, "name": "Me"}}, "Realm: your home"),
            ({"realm": {"kind": "home", "owner": "b" * 32},
              "player": {"id": "a" * 32, "name": "Me"},
              "players_by_name": {"b" * 32: {"name": "AstraFortuna"}}},
             "Realm: AstraFortuna's home"),
            ({"realm": {"kind": "dimension", "key": "book-xyz"},
              "dimensions": {"book-xyz": {"key": "book-xyz", "title": "Song For Deep Time"}}},
             "Realm: Song For Deep Time (book-xyz)"),
            ({"realm": {"kind": "dimension", "key": "book-unknown"}},
             "Realm: dimension book-unknown"),
        )
        for session, expected in cases:
            for command in (".realm", "/realm", ".dimension", "/dimension"):
                with self.subTest(expected=expected, command=command):
                    _, upstream, replies = self.run_pump(
                        [{"type": "chat", "text": command}], session=session,
                        drop_reply="cheats")
                    self.assertEqual(upstream, [])
                    self.assertEqual(replies[0]["text"], expected)

    def test_seed_command_reports_current_world_seed(self):
        cases = (
            ({"realm": {"kind": "hall"}}, "Seed: none (the Hall has no seed)."),
            ({"realm": {"kind": "home", "owner": "a" * 32},
              "world_seed": 12345}, "Seed: 12345"),
            ({"realm": {"kind": "home", "owner": "a" * 32},
              "home_seed": 42}, "Seed: 42"),
            ({"realm": {"kind": "dimension", "key": "book-x"},
              "world_seed": 777}, "Seed: 777"),
            ({"realm": {"kind": "dimension", "key": "book-x"},
              "dimension_seeds": {"book-x": {"seed": 888, "terrain": 9}}},
             "Seed: 888"),
            ({"realm": {"kind": "dimension", "key": "book-x"}},
             "Seed: unknown (no seed received yet)."),
            ({}, "Seed: unknown (not in a world)."),
        )
        for session, expected in cases:
            for command in (".seed", "/seed", " /SEED "):
                with self.subTest(expected=expected, command=command):
                    _, upstream, replies = self.run_pump(
                        [{"type": "chat", "text": command}], session=session,
                        drop_reply="cheats")
                    self.assertEqual(upstream, [])
                    self.assertEqual(replies[0]["text"], expected)

    def test_welcome_joined_and_dimension_frames_store_seed(self):
        ctx = load_pump(inject_operator=False)
        session = {}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({
                "type": "welcome", "player": {"id": "a" * 32, "name": "Me"},
                "home_seed": 42, "home_terrain": 8}))
            sender.sendall(encode({
                "type": "joined", "realm": {"kind": "home", "owner": "a" * 32},
                "seed": 99, "terrain": 8, "revision": 1, "editable": True}))
            sender.sendall(encode({
                "type": "dimension_directory", "dimensions": [
                    {"key": "book-x", "title": "X", "seed": 123, "terrain": 9}]}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
            read_all(receiver)
            self.assertEqual(session["home_seed"], 42)
            self.assertEqual(session["home_terrain"], 8)
            self.assertEqual(session["world_seed"], 99)
            self.assertEqual(session["world_terrain"], 8)
            self.assertEqual(session["dimension_seeds"]["book-x"],
                             {"seed": 123, "terrain": 9})
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_dimension_added_populates_realm_title_cache(self):
        ctx = load_pump()
        session = {}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "dimension_added", "dimension": {
                "key": "book-new", "title": "Fresh Dimension", "seed": 1, "terrain": 9}}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            read_frame(receiver)
            self.assertEqual(session["dimensions"]["book-new"],
                             {"key": "book-new", "title": "Fresh Dimension"})
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_roster_and_friends_populate_realm_targets(self):
        ctx = load_pump()
        session = {}
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"],
                                  args=(src, dst, "S>C", None, session))
        worker.start()
        try:
            sender.sendall(encode({"type": "roster", "players": [
                {"id": "c" * 32, "name": "Cobson",
                 "realm": {"kind": "dimension", "key": "book-0123456789abcdef"}}]}))
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            read_frame(receiver)
            self.assertEqual(session["players_by_name"]["cobson"]["realm"],
                             {"kind": "dimension", "key": "book-0123456789abcdef"})
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_dupe_without_a_drop_says_so(self):
        _, upstream, replies = self.run_pump([{"type": "chat", "text": ".dupe"}],
                                             drop_reply="cheats")
        self.assertEqual(upstream, [])
        self.assertIn("no held item", replies[0]["text"])

    def test_dupe_uses_the_held_hotbar_slot(self):
        save = {"inventory": {"main": [{"id": 1, "n": 7, "data": 1},
                                       {"id": 256, "n": 3, "data": 2}],
                              "sel": 1}}
        blob = gzip.compress(json.dumps(save).encode())
        half = len(blob) // 2
        pages = [{"type": "save_progress", "index": 0, "total": 2,
                  "data": base64.b64encode(blob[:half]).decode()},
                 {"type": "save_progress", "index": 1, "total": 2,
                  "data": base64.b64encode(blob[half:]).decode()}]
        _, upstream, replies = self.run_pump(pages + [{"type": "chat", "text": ".dupe 2"}],
                                             drop_reply="cheats")
        drops = [m for m in upstream if m["type"] == "throw_ground_item"]
        self.assertEqual(len(drops), 2)
        self.assertTrue(all(d["item"]["stack"] == {"id": 256, "n": 3, "data": 2}
                            for d in drops))
        self.assertEqual(replies[0]["text"], "Duped 2 Stick")


if __name__ == "__main__":
    unittest.main()
