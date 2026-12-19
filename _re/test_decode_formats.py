"""Synthetic round-trip tests for the progress and PBW1 decoders.

Run with ``python -m _re.test_decode_formats`` from the repo root.
No game client or server is started or touched; the real-file checks are
read-only, structure-only and skip when the sample is absent.

Set ``PEBBLE_PROGRESS_SAMPLE`` to a stored progress page file (or the default
local test-server path is used when it exists) and ``PEBBLE_PBW_SAMPLE`` to a
world.bin.gz for the optional integration checks.
"""
import base64
import gzip
import json
import os
import struct
import tempfile
import unittest

from _re import decode_pbw, decode_progress

DEFAULT_PROGRESS_SAMPLE = (
    r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\local-profile"
    r"\test-server-state\progress-a4baae40d69a21f45fbd2ae9262bc2c9.json"
)


def sample_progress():
    return os.environ.get("PEBBLE_PROGRESS_SAMPLE") or DEFAULT_PROGRESS_SAMPLE


def make_pages(obj, page_bytes):
    return decode_progress.encode_progress(obj, page_bytes=page_bytes)


class ProgressRoundTripTests(unittest.TestCase):
    def test_roundtrip_small_pages(self):
        obj = {"location": {"realm": {"kind": "home", "owner": "a" * 32},
                            "feet": [1.5, 64.0, -2.25], "yaw": 1.0, "pitch": 0.5},
               "inventory": {"main": [{"id": 3, "n": 64, "data": 0}], "sel": 2},
               "home_time": 12.5, "flag": True, "none": None}
        pages = make_pages(obj, page_bytes=17)
        self.assertGreater(len(pages), 1)
        # page metadata
        for i, p in enumerate(pages):
            self.assertEqual(p["index"], i)
            self.assertEqual(p["total"], len(pages))
            self.assertEqual(p["type"], "progress")
        blob = decode_progress.assemble_pages(pages)
        docs = decode_progress.decode_blob(blob)
        self.assertEqual(docs, [obj])

    def test_roundtrip_unicode_and_float_precision(self):
        obj = {"title": "Grüße – タイル", "v": [1.1, 2.2, 3.3], "n": 2 ** 63 - 1}
        pages = make_pages(obj, page_bytes=5)
        docs = decode_progress.decode_blob(decode_progress.assemble_pages(pages))
        self.assertEqual(docs, [obj])

    def test_pages_are_slices_of_one_gzip_stream(self):
        obj = {"x": "y" * 100}
        pages = make_pages(obj, page_bytes=9)
        # a single page is not a complete gzip member
        first = base64.b64decode(pages[0]["data"])
        with self.assertRaises(Exception):
            gzip.decompress(first)

    def test_out_of_order_pages_sorted_by_index(self):
        obj = {"k": list(range(200))}
        pages = make_pages(obj, page_bytes=13)
        shuffled = pages[::-1]
        docs = decode_progress.decode_blob(
            decode_progress.assemble_pages(shuffled))
        self.assertEqual(docs, [obj])

    def test_multi_member_gzip(self):
        a = gzip.compress(b'{"a":1}', mtime=0)
        b = gzip.compress(b'{"b":2}', mtime=0)
        docs = decode_progress.decode_blob(a + b)
        self.assertEqual(docs, [{"a": 1}, {"b": 2}])

    def test_concatenated_json_documents(self):
        blob = gzip.compress(b'{"a":1}{"b":2}\n[3]', mtime=0)
        self.assertEqual(decode_progress.decode_blob(blob),
                         [{"a": 1}, {"b": 2}, [3]])

    def test_raw_gzip_input(self):
        obj = {"raw": True}
        blob = gzip.compress(json.dumps(obj).encode(), mtime=0)
        with tempfile.NamedTemporaryFile(delete=False, suffix=".gz") as f:
            f.write(blob)
            path = f.name
        try:
            self.assertEqual(decode_progress.decode_file(path), [obj])
        finally:
            os.unlink(path)

    def test_base64_text_input(self):
        obj = {"b64": 1}
        blob = gzip.compress(json.dumps(obj).encode(), mtime=0)
        text = base64.b64encode(blob).decode()
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt") as f:
            f.write(text)
            path = f.name
        try:
            self.assertEqual(decode_progress.decode_file(path), [obj])
        finally:
            os.unlink(path)

    def test_plain_base64_page_array(self):
        obj = {"plain": True}
        pages = make_pages(obj, page_bytes=6)
        blob = b"".join(base64.b64decode(p["data"]) for p in pages)
        strings = [base64.b64encode(blob[i:i + 6]).decode()
                   for i in range(0, len(blob), 6)]
        self.assertEqual(decode_progress.decode_blob(
            decode_progress.assemble_pages(strings)), [obj])

    def test_stored_page_file(self):
        obj = {"stored": True}
        pages = make_pages(obj, page_bytes=11)
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".json") as f:
            json.dump(pages, f)
            path = f.name
        try:
            self.assertEqual(decode_progress.decode_file(path), [obj])
        finally:
            os.unlink(path)

    def test_not_gzip(self):
        with self.assertRaises(ValueError):
            decode_progress.gunzip_all(b"plain text")


def build_pbw(size, records, magic=b"PBW1"):
    """records: list of ('uniform', state) or ('full', [4096 states])."""
    out = [struct.pack("<4sI", magic, size)]
    for kind, payload in records:
        if kind == "uniform":
            out.append(b"\x00" + struct.pack("<H", payload))
        else:
            out.append(b"\x01" + struct.pack("<4096H", *payload))
    return b"".join(out)


class PbwTests(unittest.TestCase):
    SIZE = 2  # 32 chunks

    def records(self):
        recs = []
        for i in range(self.SIZE * self.SIZE * decode_pbw.VERTICAL_CHUNKS):
            if i % 3 == 0:
                recs.append(("uniform", i * 7))
            else:
                states = [(i * 131 + j) & 0xFFFF for j in range(4096)]
                recs.append(("full", states))
        return recs

    def test_parse_header_and_directory(self):
        recs = self.records()
        data = build_pbw(self.SIZE, recs)
        self.assertEqual(decode_pbw.parse_header(data), self.SIZE)
        chunks = list(decode_pbw.iter_chunks(data))
        self.assertEqual(len(chunks), self.SIZE * self.SIZE * 8)
        for i, c in enumerate(chunks):
            self.assertEqual(c.index, i)
            self.assertEqual(c.y, i % 8)
            self.assertEqual(c.x, (i // 8) % self.SIZE)
            self.assertEqual(c.z, (i // 8) // self.SIZE)
            if i % 3 == 0:
                self.assertTrue(c.uniform)
                self.assertEqual(c.state, i * 7)
            else:
                self.assertFalse(c.uniform)
                self.assertEqual(c.states[0], (i * 131) & 0xFFFF)
                self.assertEqual(c.states[4095], (i * 131 + 4095) & 0xFFFF)
        self.assertEqual(decode_pbw.find_trailer(data, self.SIZE), 0)

    def test_get_chunk(self):
        recs = self.records()
        data = build_pbw(self.SIZE, recs)
        c = decode_pbw.get_chunk(data, self.SIZE, 1, 5, 0)
        target = (0 * self.SIZE + 1) * 8 + 5
        self.assertEqual(c.index, target)
        self.assertEqual(c.states[0], (target * 131) & 0xFFFF)

    def test_gzip_wrapped(self):
        data = gzip.compress(build_pbw(self.SIZE, self.records()), mtime=0)
        raw, was_gzip = decode_pbw.open_pbw(data)
        self.assertTrue(was_gzip)
        self.assertEqual(decode_pbw.parse_header(raw), self.SIZE)

    def test_summary(self):
        data = build_pbw(self.SIZE, self.records())
        s = decode_pbw.summarize(data)
        self.assertEqual(s["S"], self.SIZE)
        self.assertEqual(s["world_blocks"], 32)
        self.assertEqual(s["expected_chunks"], 32)
        self.assertEqual(s["parsed_chunks"], 32)
        self.assertEqual(s["uniform_chunks"], len(range(0, 32, 3)))
        self.assertEqual(s["full_chunks"], 32 - len(range(0, 32, 3)))

    def test_bad_magic(self):
        data = build_pbw(self.SIZE, self.records(), magic=b"PBW2")
        with self.assertRaises(decode_pbw.PbwError):
            decode_pbw.parse_header(data)

    def test_size_out_of_range(self):
        for size in (0, 257):
            data = struct.pack("<4sI", b"PBW1", size)
            with self.assertRaises(decode_pbw.PbwError):
                decode_pbw.parse_header(data)

    def test_truncated(self):
        data = build_pbw(self.SIZE, self.records())[:-10]
        with self.assertRaises(decode_pbw.PbwError):
            list(decode_pbw.iter_chunks(data))

    def test_trailer_reported(self):
        data = build_pbw(self.SIZE, self.records()) + b"junk"
        self.assertEqual(decode_pbw.find_trailer(data, self.SIZE), 4)


class RealFileIntegrationTests(unittest.TestCase):
    """Read-only, structure-only checks against real captures (skippable)."""

    def test_real_progress_pages(self):
        path = sample_progress()
        if not os.path.exists(path):
            self.skipTest("no stored progress sample")
        docs = decode_progress.decode_file(path)
        self.assertEqual(len(docs), 1)
        save = docs[0]
        self.assertIsInstance(save, dict)
        self.assertIn("inventory", save)
        self.assertIn("location", save)
        self.assertIsInstance(save["inventory"], dict)
        self.assertIsInstance(save["location"].get("feet"), list)

    def test_real_pbw(self):
        path = os.environ.get("PEBBLE_PBW_SAMPLE")
        if not path or not os.path.exists(path):
            self.skipTest("no PBW1 sample (set PEBBLE_PBW_SAMPLE)")
        data, _ = decode_pbw.open_pbw(path)
        s = decode_pbw.summarize(data, limit=64)
        self.assertGreaterEqual(s["S"], 1)
        self.assertLessEqual(s["S"], 256)


if __name__ == "__main__":
    unittest.main()
