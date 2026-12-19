"""Unit tests for _re/rust_module_map.py.

Run from the repo root:
    python -m pytest _re/test_rust_module_map.py -q
    python _re/test_rust_module_map.py
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rust_module_map as rmm  # noqa: E402
import rust_panic_map as rpm  # noqa: E402


class PrimaryFileTests(unittest.TestCase):
    def test_majority_file_wins(self):
        locs = [{"file": "src/a.rs", "line": 10}, {"file": "src/a.rs", "line": 4},
                {"file": "src/b.rs", "line": 1}]
        self.assertEqual(rmm.primary_file(locs), ("src/a.rs", [4, 10]))

    def test_tie_breaks_on_earliest_line_then_path(self):
        locs = [{"file": "src/b.rs", "line": 9}, {"file": "src/a.rs", "line": 3}]
        self.assertEqual(rmm.primary_file(locs), ("src/a.rs", [3]))
        locs = [{"file": "src/z.rs", "line": 3}, {"file": "src/a.rs", "line": 3}]
        self.assertEqual(rmm.primary_file(locs), ("src/a.rs", [3]))

    def test_empty(self):
        self.assertEqual(rmm.primary_file([]), (None, []))


class RunTests(unittest.TestCase):
    def test_consecutive_same_file_is_one_run(self):
        labelled = [(0x100, 0x140, "src/a.rs"), (0x200, 0x240, "src/a.rs"),
                    (0x300, 0x340, "src/a.rs")]
        self.assertEqual(rmm.build_runs(labelled), [("src/a.rs", 0x100, 0x340)])

    def test_other_file_splits_the_run(self):
        labelled = [(0x100, 0x140, "src/a.rs"), (0x200, 0x240, "src/b.rs"),
                    (0x300, 0x340, "src/a.rs")]
        self.assertEqual(rmm.build_runs(labelled),
                         [("src/a.rs", 0x100, 0x140), ("src/b.rs", 0x200, 0x240),
                          ("src/a.rs", 0x300, 0x340)])

    def test_third_party_breaks_but_gets_no_run(self):
        labelled = [(0x100, 0x140, "src/a.rs"),
                    (0x200, 0x240, "/deps/registry/src/index.crates.io-1949cf8c6b5b557f/serde-1.0.229/src/de.rs"),
                    (0x300, 0x340, "src/a.rs")]
        runs = rmm.build_runs(labelled)
        self.assertEqual(runs, [("src/a.rs", 0x100, 0x140), ("src/a.rs", 0x300, 0x340)])

    def test_unsorted_input(self):
        labelled = [(0x300, 0x340, "src/a.rs"), (0x100, 0x140, "src/a.rs")]
        self.assertEqual(rmm.build_runs(labelled), [("src/a.rs", 0x100, 0x340)])


class AttributeTests(unittest.TestCase):
    RUNS = [("src/a.rs", 0x100, 0x400), ("src/b.rs", 0x500, 0x600)]

    def test_inside_run_is_attributed(self):
        entries = [(0x100, 0x140), (0x200, 0x240), (0x300, 0x400)]
        got = rmm.attribute(entries, {0x100}, self.RUNS)
        self.assertEqual(got, {0x200: "src/a.rs", 0x300: "src/a.rs"})

    def test_outside_run_stays_unknown(self):
        entries = [(0x400, 0x440), (0x700, 0x740), (0x50, 0x80)]
        self.assertEqual(rmm.attribute(entries, set(), self.RUNS), {})

    def test_overlapping_run_boundary_is_not_attributed(self):
        # begins inside the run but ends past its end -> not strictly inside
        entries = [(0x3f0, 0x420), (0x90, 0x120)]
        self.assertEqual(rmm.attribute(entries, set(), self.RUNS), {})

    def test_labelled_function_is_never_inferred(self):
        entries = [(0x100, 0x140)]
        self.assertEqual(rmm.attribute(entries, {0x100}, self.RUNS), {})

    def test_exact_whole_run_span(self):
        entries = [(0x100, 0x400)]
        self.assertEqual(rmm.attribute(entries, set(), self.RUNS), {0x100: "src/a.rs"})


class BuildMapTests(unittest.TestCase):
    def test_labelled_plus_inferred(self):
        source_map = {"functions": {
            "0x100": {"end": "0x140", "locations": [{"file": "src/a.rs", "line": 10, "col": 1}]},
            "0x300": {"end": "0x340", "locations": [{"file": "src/a.rs", "line": 20, "col": 1}]},
        }}
        entries = [(0x100, 0x140), (0x200, 0x240), (0x300, 0x340), (0x800, 0x840)]
        result = rmm.build_module_map(source_map, entries)
        fns = result["functions"]
        self.assertEqual(sorted(fns), ["0x100", "0x200", "0x300"])
        self.assertEqual(fns["0x100"]["basis"], "panic")
        self.assertEqual(fns["0x100"]["lines"], [10])
        self.assertEqual(fns["0x200"]["basis"], "address")
        self.assertEqual(fns["0x200"]["file"], "src/a.rs")
        self.assertEqual(fns["0x200"]["va_end"], "0x240")
        self.assertEqual(fns["0x200"]["size"], 0x40)
        stats = result["stats"]
        self.assertEqual((stats["labelled_functions"], stats["inferred_functions"]), (2, 1))


class RealBinaryTests(unittest.TestCase):
    """Integration on the pinned 1602 client: coverage and run containment."""

    @unittest.skipUnless(
        os.path.isfile(rpm.DEFAULT_EXE) and rpm.sha256_file(rpm.DEFAULT_EXE) == rpm.EXPECTED_SHA256,
        "1602 client not present")
    def test_coverage_and_containment(self):
        import pefile

        pe = rpm.check_binary(rpm.DEFAULT_EXE, allow_mismatch=False)
        entries = rpm.parse_pdata(pe, rpm.section_data(pe))
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "rust_source_map.json"), encoding="utf-8") as fh:
            source_map = json.load(fh)
        self.assertEqual(source_map["stats"]["pdata_functions"], len(entries))

        result = rmm.build_module_map(source_map, entries)
        stats = result["stats"]
        self.assertGreaterEqual(stats["labelled_functions"], 6000)
        self.assertGreater(stats["inferred_functions"], 0)
        self.assertLessEqual(stats["attributed_functions"], len(entries))

        # every inferred function lies strictly inside a run of its file
        runs = rmm.build_runs([(int(v, 16), int(r["end"], 16), rmm.primary_file(r["locations"])[0])
                               for v, r in source_map["functions"].items()])
        run_end = {b: e for _, s, e in runs for b, en in entries if s <= b and en <= e}
        for va_s, rec in result["functions"].items():
            if rec["basis"] == "address":
                va = int(va_s, 16)
                self.assertIn(va, run_end)
                self.assertLessEqual(int(rec["va_end"], 16), run_end[va])


if __name__ == "__main__":
    unittest.main(verbosity=2)
