"""Unit tests for _re/rust_panic_map.py (no binary needed except the last test).

Run from the repo root:
    python -m pytest _re/test_rust_panic_map.py -q
    python _re/test_rust_panic_map.py
"""
import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rust_panic_map as rpm  # noqa: E402


class SourcePathTests(unittest.TestCase):
    def test_accepts_rust_paths(self):
        for raw in (
            b"src/loadbar.rs",
            b"src/multiplayer/portal_use.rs",
            b"/deps/registry/src/index.crates.io-1949cf8c6b5b557f/fastrand-2.5.0/src/lib.rs",
            b"C:\\Users\\User\\.cargo\\registry\\src\\crate-1.0.0\\src\\lib.rs",
            b"/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/library/core\\src\\panic.rs",
        ):
            self.assertTrue(rpm.is_source_path(raw), raw)

    def test_rejects_non_paths(self):
        for raw in (b"", b"a.rs", b"file.rs", b"src/loadbar.rsx",
                    b"src/loadbar.rs\x00trailing", b"src/load\nbar.rs",
                    b"src/" + b"x" * 600 + b".rs"):
            self.assertFalse(rpm.is_source_path(raw), raw)


class LocationScanTests(unittest.TestCase):
    STR_VA = 0x142500000
    BASE = 0x140000000
    FILE = b"src/loadbar.rs"

    def _blob(self, ptr, length, line, col, pad=16):
        return (b"\x00" * pad
                + struct.pack("<QQII", ptr, length, line, col)
                + b"\x00" * 8)

    def test_finds_va_pointer_record(self):
        strings = self.FILE + b"\x00" * 32
        blob = self._blob(self.STR_VA, len(self.FILE), 246, 33)
        out = rpm.scan_locations(blob, 0x142600000, strings, self.STR_VA, self.BASE)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["file"], "src/loadbar.rs")
        self.assertEqual((out[0]["line"], out[0]["col"]), (246, 33))
        self.assertEqual(out[0]["form"], "va")
        self.assertEqual(out[0]["static"], 0x142600010)

    def test_finds_rva_pointer_record(self):
        strings = self.FILE + b"\x00" * 32
        blob = self._blob(self.STR_VA - self.BASE, len(self.FILE), 1, 1)
        out = rpm.scan_locations(blob, 0x142600000, strings, self.STR_VA, self.BASE)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["form"], "rva")

    def test_rejects_implausible_line_col_and_length(self):
        strings = self.FILE + b"\x00" * 32
        cases = [
            self._blob(self.STR_VA, len(self.FILE), 0, 33),        # line 0
            self._blob(self.STR_VA, len(self.FILE), 246, 0),       # col 0
            self._blob(self.STR_VA, len(self.FILE), 100000, 33),   # line too big
            self._blob(self.STR_VA, len(self.FILE) + 3, 246, 33),  # length not the path
            self._blob(self.STR_VA + 1, len(self.FILE), 246, 33),  # pointer mid-string
        ]
        for blob in cases:
            self.assertEqual(
                rpm.scan_locations(blob, 0x142600000, strings, self.STR_VA, self.BASE), [])


class PdataTests(unittest.TestCase):
    def test_parse_runtime_functions(self):
        text_va = 0x140001000
        raw = [
            (0x100, 0x180, 0x5000),
            (0x200, 0x250, 0x5020),
            (0, 0, 0),              # null entry: dropped
            (0x300, 0x100, 0x5040),  # end < begin: dropped
        ]
        data = b"".join(struct.pack("<III", *entry) for entry in raw)
        out = rpm.parse_pdata_bytes(data, text_va, text_va + 0x1000)
        self.assertEqual(out, [(text_va + 0x100, text_va + 0x180),
                               (text_va + 0x200, text_va + 0x250)])

    def test_function_lookup(self):
        entries = [(0x1000, 0x1100), (0x2000, 0x2100)]
        begins = [b for b, _ in entries]
        self.assertEqual(rpm.function_at(entries, begins, 0x1050), 0x1000)
        self.assertEqual(rpm.function_at(entries, begins, 0x2000), 0x2000)
        self.assertIsNone(rpm.function_at(entries, begins, 0x1500))


class NamingTests(unittest.TestCase):
    def test_first_party(self):
        self.assertEqual(rpm.format_location_name("src/loadbar.rs", 246),
                         "src_loadbar_rs_246")

    def test_registry_prefix_is_stripped(self):
        path = ("/deps/registry/src/index.crates.io-1949cf8c6b5b557f/"
                "fastrand-2.5.0/src/lib.rs")
        self.assertEqual(rpm.format_location_name(path, 483),
                         "fastrand_2_5_0_src_lib_rs_483")

    def test_rustc_prefix_is_stripped(self):
        path = ("/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/"
                "library/core\\src\\panic.rs")
        self.assertEqual(rpm.format_location_name(path, 12),
                         "library_core_src_panic_rs_12")

    def test_long_path_is_deterministic_and_bounded(self):
        path = "src/" + "very_long_module_name/" * 8 + "file.rs"
        a = rpm.format_location_name(path, 7)
        b = rpm.format_location_name(path, 7)
        self.assertEqual(a, b)
        self.assertLessEqual(len(a), 70)

    def test_classification(self):
        self.assertEqual(rpm.classify_source("src/game.rs"), "first-party")
        self.assertEqual(rpm.classify_source("lib.rs"), "first-party")
        self.assertEqual(
            rpm.classify_source("/deps/registry/src/index.crates.io-1949cf8c6b5b557f/serde-1.0.229/src/de.rs"),
            "crate")
        self.assertEqual(
            rpm.classify_source("/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/library/core/src/panic.rs"),
            "std")


class RipDispTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(rpm.parse_rip_disp("rax, [rip + 0x1234]"), 0x1234)
        self.assertEqual(rpm.parse_rip_disp("rcx, [rip - 0x20]"), -0x20)
        self.assertIsNone(rpm.parse_rip_disp("rax, rbx"))


class RealBinaryTests(unittest.TestCase):
    """Skipped unless the pinned 1602 client is present."""

    @unittest.skipUnless(
        os.path.isfile(rpm.DEFAULT_EXE) and rpm.sha256_file(rpm.DEFAULT_EXE) == rpm.EXPECTED_SHA256,
        "1602 client not present")
    def test_loadbar_location_is_mapped_to_a_function(self):
        pe = rpm.check_binary(rpm.DEFAULT_EXE, allow_mismatch=False)
        sections = rpm.section_data(pe)
        locations = rpm.collect_locations(sections, pe.OPTIONAL_HEADER.ImageBase)
        first_party = {loc["file"] for loc in locations
                       if rpm.classify_source(loc["file"]) == "first-party"}
        self.assertGreaterEqual(len(first_party), 300)

        loadbar = [loc for loc in locations
                   if loc["file"] == "src/loadbar.rs" and loc["line"] == 246 and loc["col"] == 33]
        self.assertTrue(loadbar, "src/loadbar.rs:246:33 Location not found")

        entries = rpm.parse_pdata(pe, sections)
        begins = [b for b, _ in entries]
        target = loadbar[0]["static"]
        # Decode only the function around the known loading-bar reference at
        # 0x1416f3936 instead of the whole .text (the full pass takes minutes).
        anchor = 0x1416F3936
        func_va = rpm.function_at(entries, begins, anchor)
        self.assertIsNotNone(func_va)
        refs = rpm.find_refs(
            sections,
            [(func_va, dict(entries)[func_va])],
            {target})
        self.assertIn(target, refs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
