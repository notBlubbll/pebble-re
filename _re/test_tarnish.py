"""Unit tests for _re/tarnish.py (the Tarnish CLI wrapper).

Run from the repo root:
    python -m pytest _re/test_tarnish.py -q
    python _re/test_tarnish.py

The integration tests need the extracted Pebble.exe and the Tarnish install;
they skip when those are missing.  The decompile integration test additionally
needs PEBBLE_TARNISH_INTEGRATION=1 because one call costs ~8 s.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tarnish as t  # noqa: E402


class ParseTests(unittest.TestCase):
    def test_parse_addr(self):
        self.assertEqual(t.parse_addr("0x140079310"), 0x140079310)
        self.assertEqual(t.parse_addr("140079310"), 0x140079310)

    def test_parse_addr_rejects(self):
        with self.assertRaises(SystemExit):
            t.parse_addr("not-hex")

    def test_parse_header(self):
        out = ("// sub_140079310 @ 0x140079310\n"
               "// source: src/commands.rs:30, 90\n\n"
               "fn sub_140079310(param_1: i64) -> &c_char\n")
        self.assertEqual(t.parse_header(out), ("sub_140079310", 0x140079310))

    def test_parse_header_absent(self):
        self.assertIsNone(t.parse_header("fn main() {}\n"))

    def test_default_out_uses_header(self):
        out = "// sub_1400788f0 @ 0x1400788f0\nfn sub_1400788f0() {}\n"
        path = t.default_out("2103", "0x1400788f0", out)
        self.assertEqual(path.parent, t.DECOMPILED / "2103" / "tarnish")
        self.assertEqual(path.name, "sub_1400788f0__0x1400788f0.c")

    def test_default_out_falls_back_to_argument(self):
        path = t.default_out("2001", "0x140079310", "no header here\n")
        self.assertEqual(path.name, "0x140079310__0x140079310.c")


class LocateTests(unittest.TestCase):
    def test_find_tarnish_env_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "tarnish.exe"
            fake.write_bytes(b"")
            old = os.environ.get("PEBBLE_TARNISH")
            os.environ["PEBBLE_TARNISH"] = str(fake)
            try:
                self.assertEqual(t.find_tarnish(), fake)
            finally:
                if old is None:
                    os.environ.pop("PEBBLE_TARNISH", None)
                else:
                    os.environ["PEBBLE_TARNISH"] = old

    def test_find_tarnish_env_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "tarnish.exe"
            fake.write_bytes(b"")
            old = os.environ.get("PEBBLE_TARNISH")
            os.environ["PEBBLE_TARNISH"] = tmp
            try:
                self.assertEqual(t.find_tarnish(), fake)
            finally:
                if old is None:
                    os.environ.pop("PEBBLE_TARNISH", None)
                else:
                    os.environ["PEBBLE_TARNISH"] = old

    def test_resolve_exe_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "Pebble.exe"
            fake.write_bytes(b"MZ")
            old_exes, old_env = t.EXES, os.environ.get("PEBBLE_2001_EXE")
            t.EXES = dict(t.EXES, **{"2001": fake})
            try:
                self.assertEqual(t.resolve_exe("2001"), fake)
            finally:
                t.EXES = old_exes
                if old_env is None:
                    os.environ.pop("PEBBLE_2001_EXE", None)
                else:
                    os.environ["PEBBLE_2001_EXE"] = old_env


def _have_runtime() -> bool:
    try:
        exe = t.resolve_exe("2001")
        t.find_tarnish()
    except SystemExit:
        return False
    return exe.is_file()


@unittest.skipUnless(_have_runtime(), "needs build-2001 exe and the Tarnish install")
class IntegrationTests(unittest.TestCase):
    def test_info_detects_rust(self):
        import subprocess
        here = Path(__file__).resolve().with_name("tarnish.py")
        proc = subprocess.run(
            [sys.executable, str(here), "info", "--build", "2001"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
        self.assertIn("language  Rust", proc.stdout)
        self.assertIn("format    PE 64-bit", proc.stdout)

    @unittest.skipUnless(os.environ.get("PEBBLE_TARNISH_INTEGRATION") == "1",
                         "set PEBBLE_TARNISH_INTEGRATION=1 (one call is ~8 s)")
    def test_decompile_chat_submit(self):
        import subprocess
        here = Path(__file__).resolve().with_name("tarnish.py")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "chat_submit.c"
            proc = subprocess.run(
                [sys.executable, str(here), "decompile", "--build", "2001",
                 "0x140079310", "--out", str(out)],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
            text = out.read_text(encoding="utf-8")
            self.assertIn("// sub_140079310 @ 0x140079310", text)
            self.assertIn("src/commands.rs", text)


if __name__ == "__main__":
    unittest.main()
