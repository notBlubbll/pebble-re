"""Offline tests for the unattended driver helpers."""
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from mods.clientside.src import verify_ingame as v


class SessionStateTests(unittest.TestCase):
    def test_fast_by_default(self):
        self.assertFalse(v.detect_session_state())
        self.assertEqual(v.detect_session_state().mode, "fast")

    def test_logonui_means_slow(self):
        self.assertTrue(v.detect_session_state(logonui_present=True))

    def test_disconnected_query_user_row(self):
        text = (" USERNAME    SESSIONNAME    ID  STATE   IDLE TIME  LOGON TIME\n"
                ">user        console        1   Disc    13:00     12/23/2026\n")
        self.assertTrue(v.detect_session_state(query_user_output=text))

    def test_connected_query_user_row_is_fast(self):
        text = (" USERNAME    SESSIONNAME    ID  STATE   IDLE TIME  LOGON TIME\n"
                ">user        console        1   Active  none      12/23/2026\n")
        self.assertFalse(v.detect_session_state(query_user_output=text))

    def test_slow_join_to_pose(self):
        self.assertTrue(v.detect_session_state(join_to_first_pose_seconds=95.0))
        self.assertFalse(v.detect_session_state(join_to_first_pose_seconds=1.0))

    def test_boundary_ten_seconds_is_fast(self):
        self.assertFalse(v.detect_session_state(join_to_first_pose_seconds=10.0))

    def test_printed_line(self):
        slow = v.detect_session_state(logonui_present=True)
        self.assertIn("session disconnected/locked", slow.line)
        fast = v.detect_session_state()
        self.assertIn("session connected", fast.line)


class BlackImageTests(unittest.TestCase):
    def test_known_size_is_black(self):
        data = b"x" * 5501
        self.assertTrue(v.is_black_image(data))

    def test_non_black_png(self):
        # Build a tiny non-black PNG.
        import io
        # Use zlib to craft a 1x1 red pixel PNG manually.
        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        raw = b"\x00\xff\x00\x00"
        idat = zlib.compress(raw)
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
               chunk(b"IDAT", idat) + chunk(b"IEND", b""))
        self.assertFalse(v.is_black_image(png))

    def test_all_zero_png_is_black(self):
        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))
        ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
        raw = b"\x00\x00\x00\x00"
        idat = zlib.compress(raw)
        png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
               chunk(b"IDAT", idat) + chunk(b"IEND", b""))
        self.assertTrue(v.is_black_image(png))

    def test_missing_file_is_not_black(self):
        self.assertFalse(v.is_black_image("/no/such/file.png"))


class CommandDeliveredTests(unittest.TestCase):
    class Line:
        def __init__(self, text):
            self.text = text

    def test_delivered(self):
        lines = [self.Line('12:00:00.000 C>S 1: {"type":"channel_chat","text":"/enter-creative","global":true}')]
        self.assertTrue(v.command_delivered(lines, "/enter-creative"))
        self.assertTrue(v.command_delivered_line(lines[0], "/enter-creative"))

    def test_not_delivered(self):
        lines = [self.Line('{"type":"channel_chat","text":"hello"}')]
        self.assertFalse(v.command_delivered(lines, "/enter-creative"))

    def test_empty(self):
        self.assertFalse(v.command_delivered([], "/x"))


class SlowFlagTests(unittest.TestCase):
    def test_join_argv_adds_slow_only_when_asked(self):
        from mods.clientside.src import bglogin
        self.assertNotIn("--slow", bglogin.join_argv([], "C:/saves", "u"))
        self.assertIn("--slow", bglogin.join_argv([], "C:/saves", "u", slow=True))


if __name__ == "__main__":
    unittest.main()
PY