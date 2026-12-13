"""Verify the opt-in version shim using synthetic socket pairs only."""
import json
import socket
import struct
import threading
import unittest

from _re.legacy_version_proxy import rewrite_hello, serve_connection


def frame(body):
    return struct.pack(">I", len(body)) + body


def read_exact(sock, size):
    result = b""
    while len(result) < size:
        part = sock.recv(size - len(result))
        if not part:
            raise EOFError("truncated frame")
        result += part
    return result


def read_frame(sock):
    return read_exact(sock, struct.unpack(">I", read_exact(sock, 4))[0])


class LegacyVersionProxyTest(unittest.TestCase):
    def test_only_matching_hello_build_changes(self):
        message = {"type": "hello", "build": 2026121205, "version": 4,
                   "invite": "synthetic", "name": "Test", "extension": [1, 2]}
        new = json.loads(rewrite_hello(json.dumps(message).encode(), 2026121205, 2026121207))
        self.assertEqual(new, dict(message, build=2026121207))
        for original in (b'not json', b'[]', b'{"type":"hello","build":true}',
                         b'{"type":"hello","build":2026121206}',
                         b'{"type":"chat","build":2026121205}'):
            with self.subTest(original=original):
                self.assertEqual(rewrite_hello(original, 2026121205, 2026121207), original)

    def test_fragmented_handshake_and_subsequent_bidirectional_bytes(self):
        client, shim_client = socket.socketpair()
        shim_upstream, server = socket.socketpair()
        for sock in (client, shim_client, shim_upstream, server):
            sock.settimeout(3)
        worker = threading.Thread(target=serve_connection,
                                  args=(shim_client, shim_upstream, 2026121205, 2026121207))
        worker.start()
        try:
            hello = frame(b'{"type":"hello","version":4,"build":2026121205}')
            client.sendall(hello[:2])
            client.sendall(hello[2:] + frame(b'{"type":"other","build":2026121205}'))
            self.assertEqual(json.loads(read_frame(server))["build"], 2026121207)
            self.assertEqual(read_frame(server), b'{"type":"other","build":2026121205}')
            response = frame(b'{"type":"welcome","version":4}')
            server.sendall(response)
            self.assertEqual(read_exact(client, len(response)), response)
            client.shutdown(socket.SHUT_WR)
            server.shutdown(socket.SHUT_WR)
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
        finally:
            for sock in (client, shim_client, shim_upstream, server):
                sock.close()


if __name__ == "__main__":
    unittest.main()
