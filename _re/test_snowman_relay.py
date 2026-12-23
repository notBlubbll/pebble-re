"""Offline tests for ``_re.snowman_relay.pump_frames``: fake sockets, no game."""
import json
import struct
import threading
import unittest

from _re import snowman_relay as relay

POTLING_CYCLE = "\u0001\u0011CA#00000000"


class FakeSocket:
    def __init__(self, chunks=()):
        self.chunks = list(chunks)
        self.sent = []

    def recv(self, _size):
        return self.chunks.pop(0) if self.chunks else b""

    def sendall(self, data):
        self.sent.append(data)


def frame(message):
    payload = json.dumps(message, separators=(",", ":")).encode("utf-8")
    return struct.pack(">I", len(payload)) + payload


def messages(sock):
    out, data = [], b"".join(sock.sent)
    while len(data) >= 4:
        size = struct.unpack(">I", data[:4])[0]
        out.append(json.loads(data[4:4 + size].decode("utf-8")))
        data = data[4 + size:]
    return out


def hall():
    return frame({"type": "joined", "realm": {"kind": "hall"}})


def home():
    return frame({"type": "joined", "realm": {"kind": "home"}})


class PumpFramesTests(unittest.TestCase):
    def pump(self, frames, **options):
        source = FakeSocket([b"".join(frames)])
        sink = FakeSocket()
        relay.pump_frames(source, sink, None, {"peeks": {}, "chats": []},
                          threading.Lock(), **options)
        return messages(sink)

    def test_snowman_marker_follows_the_hall_join(self):
        out = self.pump([home(), hall()])
        self.assertEqual(out, [
            {"type": "joined", "realm": {"kind": "home"}},
            {"type": "joined", "realm": {"kind": "hall"}},
            {"type": "error", "message": relay.SNOWMAN_MARKER}])

    def test_no_marker_relays_only(self):
        out = self.pump([hall()], inject_marker=False)
        self.assertEqual(out, [{"type": "joined", "realm": {"kind": "hall"}}])

    def test_extra_markers_are_sent_once_after_the_hall_join(self):
        out = self.pump([home(), hall(), hall()],
                        inject_marker=False, extra_markers=(POTLING_CYCLE,))
        self.assertEqual([message["type"] for message in out],
                         ["joined", "joined", "error", "joined"])
        self.assertEqual(out[2], {"type": "error", "message": POTLING_CYCLE})

    def test_extra_markers_and_the_snowman_marker_together(self):
        out = self.pump([hall()], inject_marker=True, extra_markers=(POTLING_CYCLE,))
        self.assertEqual(out, [
            {"type": "joined", "realm": {"kind": "hall"}},
            {"type": "error", "message": relay.SNOWMAN_MARKER},
            {"type": "error", "message": POTLING_CYCLE}])

    def test_extra_markers_wait_for_the_hall(self):
        out = self.pump([home(), frame({"type": "clock", "time": 18000})],
                        inject_marker=False, extra_markers=(POTLING_CYCLE,))
        self.assertEqual([message["type"] for message in out], ["joined", "clock"])


class DecodeMarkersTests(unittest.TestCase):
    def test_python_escapes_are_decoded(self):
        self.assertEqual(relay.decode_markers(["\\u0001\\u0011CA#00000000"]),
                         (POTLING_CYCLE,))

    def test_plain_text_is_kept(self):
        self.assertEqual(relay.decode_markers(["\u0001\u0010snowman"]),
                         (relay.SNOWMAN_MARKER,))


if __name__ == "__main__":
    unittest.main()
