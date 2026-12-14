"""Exercise proxy frame rewrites without contacting the upstream service."""
import ast
import json
from pathlib import Path
import socket
import struct
import threading
import time
import unittest


def load_pump(transparent=False, inject_operator=True, inject_supporter=False,
              drop_reply="all", drop_upstream=True, drop_plain=False):
    path = Path(__file__).with_name("proxy.py")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    wanted = {"pump", "parse_drop_command", "next_drop_id", "drop_replies"}
    body = [node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in wanted]
    module = ast.fix_missing_locations(ast.Module(body=body, type_ignores=[]))
    context = {"json": json, "struct": struct, "socket": socket, "time": time,
               "TRANSPARENT": transparent, "INJECT_OPERATOR": inject_operator,
               "INJECT_SUPPORTER": inject_supporter,
               "FORCED_MODE": "creative", "record": lambda *_: None, "log": lambda *_: None,
               "DROP_UPSTREAM": drop_upstream, "DROP_REPLY": drop_reply,
               "DROP_REPLY_MODES": ("styled", "error", "self"),
               "DROP_MAX_ITEM": 65535, "DROP_MAX_COUNT": 64,
               "DROP_NAMES": {1: "stone", 256: "stick"}, "_drop_counter": [0],
               "DROP_PLAIN": drop_plain}
    exec(compile(module, str(path), "exec"), context)
    return context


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
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, "S>C"))
        worker.start()
        try:
            for message in ({"type": "welcome", "player": {"id": "me"}},
                            {"type": "name_styles", "players": [{"id": "me", "style": "plain"},
                                                                 {"id": "other", "style": "plain"}]}):
                body = json.dumps(message).encode()
                sender.sendall(struct.pack(">I", len(body)) + body)
            sender.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            messages = [read_frame(receiver) for _ in range(6)]
            self.assertEqual(messages[1], {"type": "operator", "op": True})
            self.assertEqual(messages[2], {"type": "game_mode", "mode": "creative"})
            self.assertEqual(messages[3]["players"][0], {"id": "me", "style": "gold"})
            self.assertEqual(messages[4]["players"][0], {"id": "me", "cape": "gold"})
            self.assertEqual(messages[5]["players"], [{"id": "me", "style": "gold"},
                                                      {"id": "other", "style": "plain"}])
        finally:
            for sock in (sender, src, dst, receiver):
                sock.close()

    def test_operator_injection_can_be_disabled_independently(self):
        for message, expected in (
            ({"type": "operator", "op": False}, [{"type": "operator", "op": False}]),
            ({"type": "welcome"}, [{"type": "welcome"}, {"type": "game_mode", "mode": "creative"}]),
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

    def exchange(self, tag, message, transparent=False, response_to_source=False):
        ctx = load_pump(transparent)
        sender, src = socket.socketpair()
        dst, receiver = socket.socketpair()
        for sock in (sender, src, dst, receiver):
            sock.settimeout(3)
        worker = threading.Thread(target=ctx["pump"], args=(src, dst, tag))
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
                    self.assertEqual(ctx["FORCED_MODE"], "creative")
                finally:
                    for sock in (sender, src, dst, receiver):
                        sock.close()

    def test_gamemode_commands_are_intercepted(self):
        for command, mode in (("/gamemode survival", "survival"), ("/gm 1", "creative"),
                              ("/creative", "creative"), ("/spectator", "spectator")):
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


class DropCommand(unittest.TestCase):
    """`/g` and `/drop` are proxy-local: one synthetic drop, no chat upstream."""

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

    def test_g_is_swallowed_and_emits_one_drop_request(self):
        messages = [{"type": "join", "realm": {"kind": "home", "owner": "a" * 32}},
                    {"type": "pose", "position": [1.5, 64.0, 2.5], "yaw": 0.0},
                    {"type": "chat", "text": "/g 1"}]
        _, upstream, replies = self.run_pump(messages)
        self.assertEqual([m["type"] for m in upstream],
                         ["join", "pose", "drop_ground_item"])
        drop = upstream[-1]
        self.assertEqual(drop["realm"], {"kind": "home", "owner": "a" * 32})
        self.assertEqual(drop["item"]["stack"], {"id": 1, "n": 1})
        self.assertEqual(drop["item"]["p"], [1.5, 64.0, 2.5])
        self.assertNotIn("/g", json.dumps(upstream))
        self.assertEqual([m["type"] for m in replies], ["styled_chat", "error"])
        self.assertEqual([m.get("text") or m.get("message") for m in replies],
                         ["Dropped 1(stone)", "Dropped 1(stone)"])

    def test_drop_alias_and_count(self):
        _, upstream, replies = self.run_pump([{"type": "chat", "text": "/drop 256 3"}])
        self.assertEqual(upstream[-1]["item"]["stack"], {"id": 256, "n": 3})
        self.assertIn("Dropped 3(stick)", [m.get("text") for m in replies])

    def test_reply_modes(self):
        for mode, expected in (("styled", "styled_chat"), ("error", "error")):
            with self.subTest(mode=mode):
                _, _, replies = self.run_pump([{"type": "chat", "text": "/g 1"}],
                                              drop_reply=mode)
                self.assertEqual([m["type"] for m in replies], [expected])
        session = {"player": {"id": "a" * 32, "name": "Me"}}
        _, _, replies = self.run_pump([{"type": "chat", "text": "/g 1"}],
                                      session=session, drop_reply="self")
        self.assertEqual([m["type"] for m in replies], ["styled_chat"])
        self.assertEqual(replies[0]["from"]["id"], "a" * 32)

    def test_self_reply_carries_the_known_look(self):
        session = {"player": {"id": "b" * 32, "name": "Me"}, "look": 12345}
        _, _, replies = self.run_pump([{"type": "chat", "text": "/g 1"}],
                                      session=session, drop_reply="self")
        self.assertEqual(replies[0]["look"], 12345)

    def test_invalid_forms_are_forwarded_as_chat(self):
        for text in ("/g", "/g abc", "/g 0", "/g 1 999"):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}])
                self.assertEqual([m["type"] for m in upstream], ["chat"])
                self.assertEqual(upstream[0]["text"], text)
                self.assertEqual(replies, [])

    def test_drop_upstream_can_be_disabled(self):
        _, upstream, replies = self.run_pump([{"type": "chat", "text": "/g 1"}],
                                             drop_reply="error", drop_upstream=False)
        self.assertEqual(upstream, [])
        self.assertEqual([m["type"] for m in replies], ["error"])

    def test_plain_g_requires_the_opt_in(self):
        message = {"type": "chat", "text": "g 1"}
        _, upstream, replies = self.run_pump([message])
        self.assertEqual(upstream, [message])
        self.assertEqual(replies, [])
        _, upstream, replies = self.run_pump([message], drop_plain=True, drop_reply="styled")
        self.assertEqual([m["type"] for m in upstream], ["drop_ground_item"])
        self.assertNotIn("g 1", json.dumps(upstream))
        self.assertEqual(replies[0]["text"], "Dropped 1(stone)")

    def test_command_aliases(self):
        for text in ("/g 1", "/drop 1", "/d 1"):
            with self.subTest(text=text):
                _, upstream, replies = self.run_pump([{"type": "chat", "text": text}],
                                                     drop_reply="styled")
                self.assertEqual([m["type"] for m in upstream], ["drop_ground_item"])
                self.assertEqual(replies[0]["text"], "Dropped 1(stone)")
        for text in ("g 1", "drop 1", "d 1"):
            with self.subTest(text=text, plain=True):
                _, upstream, _ = self.run_pump([{"type": "chat", "text": text}],
                                               drop_plain=True, drop_reply="styled")
                self.assertEqual([m["type"] for m in upstream], ["drop_ground_item"])

    def test_plain_dot_c_toggles_the_local_view(self):
        ctx, upstream, replies = self.run_pump(
            [{"type": "chat", "text": ".c"}, {"type": "chat", "text": ".c"}])
        self.assertEqual(upstream, [])          # the command is never forwarded
        self.assertEqual([m["mode"] for m in replies], ["survival", "creative"])
        self.assertEqual(ctx["FORCED_MODE"], "creative")

    def test_dot_c_is_not_swallowed_in_transparent_mode(self):
        message = {"type": "chat", "text": ".c"}
        _, upstream, replies = self.run_pump([message], transparent=True)
        self.assertEqual(upstream, [message])
        self.assertEqual(replies, [])

    def test_pose_motion_moves_the_drop_anchor(self):
        messages = [{"type": "pose_motion", "position": [7.0, 64.0, -2.0],
                     "yaw": 0.0, "motion": 1},
                    {"type": "chat", "text": "/g 1"}]
        _, upstream, _ = self.run_pump(messages, drop_reply="styled")
        self.assertEqual(upstream[-1]["item"]["p"], [7.0, 64.0, -2.0])


if __name__ == "__main__":
    unittest.main()
