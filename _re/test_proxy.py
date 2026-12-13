"""Exercise proxy frame rewrites without contacting the upstream service."""
import ast
import json
from pathlib import Path
import socket
import struct
import threading
import unittest


def load_pump(transparent=False, inject_operator=True, inject_supporter=False):
    path = Path(__file__).with_name("proxy.py")
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "pump")
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    context = {"json": json, "struct": struct, "socket": socket, "TRANSPARENT": transparent,
               "INJECT_OPERATOR": inject_operator,
               "INJECT_SUPPORTER": inject_supporter,
               "FORCED_MODE": "creative", "record": lambda *_: None, "log": lambda *_: None}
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


if __name__ == "__main__":
    unittest.main()
