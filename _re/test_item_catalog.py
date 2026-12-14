"""Synthetic tests plus optional read-only checks of an installed build."""
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import item_catalog as ic  # noqa: E402

EXE_1207 = os.path.join(os.environ.get("APPDATA", ""), "Pebble", "updates", "2026121207", "Pebble", "Pebble.exe")
EXE_REPO = os.path.join(ROOT, "Pebble.exe")
DOC = os.path.join(ROOT, "docs", "ITEMS.md")


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


class BuildPinTests(unittest.TestCase):
    def test_hash_constant_is_1207(self):
        self.assertEqual(ic.BUILD, "2026121207")
        self.assertEqual(len(ic.BUILD_SHA256), 64)

    def test_check_build_rejects_other_bytes(self):
        self.assertFalse(ic.check_build(b"not a pebble build"))
        self.assertFalse(ic.check_build(b""))

    def test_check_build_accepts_1207_when_available(self):
        if not os.path.exists(EXE_1207):
            self.skipTest("1207 binary not present")
        self.assertTrue(ic.check_build(read_bytes(EXE_1207)))


class GroupingTests(unittest.TestCase):
    def groups(self, toks):
        return ic.group_tokens([(i, t) for i, t in toks])

    def test_group_splits_at_title_case(self):
        g = self.groups([(0, "stick"), (5, "Stick"), (10, "coal")])
        self.assertEqual([t for _o, t in g[0]["ids"]], ["stick"])
        self.assertEqual(g[0]["name"], "Stick")
        self.assertEqual([t for _o, t in g[1]["ids"]], ["coal"])
        self.assertEqual(g[1]["name"], "")

    def test_multi_id_group_is_ambiguous_and_never_classified(self):
        g = {"ids": [(0, "genie_bottle_full"), (11, "grass_seeds")],
             "name": "Grass Seeds", "off": 11}
        known = {"genie_bottle_full", "grass_seeds"}
        ambiguous, reason = ic.group_ambiguity(g, known)
        self.assertTrue(ambiguous)
        self.assertIn("multiple", reason)
        slot, _why = ic.classify_group(g, known)
        self.assertEqual(slot, "unassigned")

    def test_merge_tail_detected(self):
        name = "Copper TrophypoppyPoppyallium"
        self.assertGreater(ic.merge_index(name, {"poppy"}), 0)
        g = {"ids": [(0, "trophy_copper")], "name": name, "off": 0}
        self.assertTrue(ic.group_ambiguity(g, {"poppy", "trophy_copper"})[0])

    def test_camel_case_merge_detected(self):
        g = {"ids": [(0, "chocolate_bar")], "name": "Chocolate BarneonYellow Neon Light", "off": 0}
        self.assertTrue(ic.group_ambiguity(g, {"chocolate_bar"})[0])

    def test_single_item_classification_is_inferred_not_indexed(self):
        g = {"ids": [(0, "iron_helmet")], "name": "Iron Helmet", "off": 0}
        slot, why = ic.classify_group(g, {"iron_helmet"})
        self.assertIn("armor slot", slot)
        self.assertIn("inferred", why)
        self.assertNotIn("[0]", slot)

    def test_bottle_named_item_is_not_put_in_bottles(self):
        g = {"ids": [(0, "fairy_bottle")], "name": "Fairy in a Bottle", "off": 0}
        slot, why = ic.classify_group(g, {"fairy_bottle"})
        self.assertEqual(slot, "unassigned")
        self.assertIn("unverified", why)

    def test_shell_cart_is_not_put_in_cart_slot(self):
        g = {"ids": [(0, "retired_red_shell_cart")], "name": "Retired Cart", "off": 0}
        slot, _why = ic.classify_group(g, {"retired_red_shell_cart"})
        self.assertEqual(slot, "unassigned")

    def test_unlit_lantern_is_inferred_only(self):
        g = {"ids": [(0, "unlit_lantern")], "name": "Unlit Lantern", "off": 0}
        slot, why = ic.classify_group(g, {"unlit_lantern"})
        self.assertNotIn("verified", slot.lower())
        self.assertIn("inferred", why)
        self.assertIn("placeholder", why)

    def test_garbage_filter(self):
        self.assertTrue(ic.is_garbage("item ids out of order", []))
        self.assertTrue(ic.is_garbage("IX B", []))
        self.assertTrue(ic.is_garbage("", []))
        self.assertTrue(ic.is_garbage("", [(0, "item ids out of order")]))
        self.assertTrue(ic.is_garbage("", [(0, "aX B")]))
        self.assertFalse(ic.is_garbage("Stick", [(0, "stick")]))

    def test_single_character_id_without_name_is_not_a_crash(self):
        g = {"ids": [(0, "a")], "name": "", "off": None}
        self.assertEqual(ic.classify_group(g, {"a"})[0], "unassigned")


class RenderingTests(unittest.TestCase):
    def test_replace_blocks_preserves_outside_and_crlf(self):
        doc = "before\r\n<!-- A:BEGIN -->\r\nold\r\n<!-- A:END -->\r\nafter\r\n"
        out = ic.replace_blocks(doc, [("<!-- A:BEGIN -->", "<!-- A:END -->", "| x |")])
        self.assertTrue(out.startswith("before\r\n"))
        self.assertTrue(out.endswith("after\r\n"))
        self.assertIn("\r\n| x |\r\n", out)
        self.assertNotIn("old", out)

    def test_replace_blocks_missing_marker(self):
        with self.assertRaises(ic.BuildError):
            ic.replace_blocks("no markers", [("<!-- A:BEGIN -->", "<!-- A:END -->", "x")])

    def test_render_catalog_filters_garbage(self):
        groups = [
            {"ids": [(0, "stick")], "name": "Stick", "off": 0},
            {"ids": [], "name": "IX B", "off": 3},
            {"ids": [], "name": "item ids out of order", "off": 5},
            {"ids": [(6, "item ids out of order")], "name": "", "off": None},
        ]
        text = ic.render_catalog(groups, {}, {"stick"}, {"stick"})
        self.assertIn("Stick", text)
        self.assertNotIn("IX B", text)
        self.assertNotIn("item ids out of order", text)

    def test_absent_asset_tree_is_unknown_not_missing(self):
        groups = [{"ids": [(0, "stick")], "name": "Stick", "off": 0}]
        self.assertIn("| stick | ? |", ic.render_catalog(groups, {}, {"stick"}, None))
        self.assertIn("| stick | - |", ic.render_catalog(groups, {}, {"stick"}, set()))


class FakeIns:
    def __init__(self, address, mnemonic, op_str, size=7):
        self.address = address
        self.mnemonic = mnemonic
        self.op_str = op_str
        self.size = size


def lea(address, reg, target, size=7):
    return FakeIns(address, "lea", "%s, [rip + %#x]" % (reg, target - (address + size)), size)


def record_ins():
    return [
        lea(0x1000, "rbx", 0x20000),
        FakeIns(0x1007, "mov", "qword ptr [rax + rcx], rbx"),
        lea(0x100E, "rdx", 0x20005),
        FakeIns(0x1015, "mov", "qword ptr [rax + rcx + 0x10], rdx"),
        FakeIns(0x101C, "movabs", "rdx, 0x105"),
        FakeIns(0x1026, "mov", "qword ptr [rax + rcx + 0x28], rdx"),
    ]


class NumericTests(unittest.TestCase):
    def test_block_local_record_yields_candidate(self):
        out = ic.numeric_candidates(record_ins(), 0x20000, {0: "stick", 5: "Stick"})
        self.assertEqual(len(out), 1)
        self.assertEqual((out[0]["item"], out[0]["id"], out[0]["name"]), (0x105, "stick", "Stick"))

    def test_unmodelled_write_invalidates_register(self):
        ins = record_ins()
        ins.insert(1, FakeIns(0x1007, "xor", "rbx, rbx"))
        # xor writes rbx, so the id literal can no longer be trusted
        self.assertEqual(ic.numeric_candidates(ins, 0x20000, {0: "stick", 5: "Stick"}), [])

    def test_unmodelled_lea_invalidates_register(self):
        ins = record_ins()
        ins.insert(1, FakeIns(0x1007, "lea", "rbx, [rax + rcx]"))
        self.assertEqual(ic.numeric_candidates(ins, 0x20000, {0: "stick", 5: "Stick"}), [])

    def test_call_invalidates_caller_saved_register(self):
        ins = record_ins()
        idx = next(i for i, x in enumerate(ins)
                   if x.op_str.startswith("qword ptr [rax + rcx + 0x10]"))
        ins.insert(idx, FakeIns(ins[idx - 1].address, "call", "0x1234"))
        # rdx (the name literal) is caller-saved, so the record must be dropped
        self.assertEqual(ic.numeric_candidates(ins, 0x20000, {0: "stick", 5: "Stick"}), [])

    def test_capstone_required(self):
        with self.assertRaises(ic.BuildError):
            ic.disassemble_init(b"\0" * 64, 0x140000000, [], capstone_module=None)

    def test_no_manual_anchor_injection(self):
        self.assertEqual(ic.numeric_candidates([], 0x1422043F8, {}), [])

    def test_reviewed_hint_is_separate_from_candidates(self):
        g = {"ids": [(0, "magic_mirror")], "name": "Magic Mirror", "off": 0}
        self.assertEqual(ic.numeric_cell(g, {}, {"magic_mirror"}), "?")
        self.assertEqual(ic.numeric_cell(g, {}, {"magic_mirror"}, ic.REVIEWED_ITEM_HINTS),
                         "500 (reviewed)")
        self.assertEqual(ic.numeric_candidates([], 0x1422043F8, {}), [])

    def test_numeric_cell_ambiguous(self):
        g = {"ids": [(0, "a"), (1, "b")], "name": "X", "off": 1}
        self.assertEqual(ic.numeric_cell(g, {"a": [5]}, {"a", "b"}), "?")

    def test_numeric_cell_candidate_is_marked(self):
        g = {"ids": [(0, "canvas")], "name": "Canvas", "off": 0}
        self.assertEqual(ic.numeric_cell(g, {"canvas": [339]}, {"canvas"}), "~339?")

    def test_numeric_render_labels_candidate(self):
        text = ic.render_numeric([{"item": 256, "id": "stick", "name": "Stick", "at": 0x1410AEAA8}])
        self.assertIn("candidate", text)
        self.assertNotIn("verified", text)


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, "item_catalog.py"), *args],
                              capture_output=True, text=True)

    def test_check_does_not_modify_doc(self):
        if not os.path.exists(EXE_1207) or not os.path.exists(DOC):
            self.skipTest("1207 binary or docs/ITEMS.md not present")
        if ic.capstone is None:
            self.skipTest("capstone not installed")
        before = hashlib.sha256(read_bytes(DOC)).hexdigest()
        r = self.run_cli("--exe", EXE_1207, "--check")
        after = hashlib.sha256(read_bytes(DOC)).hexdigest()
        self.assertEqual(before, after)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_check_refuses_wrong_build(self):
        if not os.path.exists(EXE_REPO):
            self.skipTest("repository Pebble.exe not present")
        r = self.run_cli("--exe", EXE_REPO, "--check")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("refusing", r.stderr)
        self.assertIn("not build 2026121207", r.stderr)

    def test_update_refuses_wrong_build_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = os.path.join(temp, "other.exe")
            doc = os.path.join(temp, "items.md")
            with open(exe, "wb") as f:
                f.write(b"not the pinned build")
            with open(doc, "wb") as f:
                f.write(b"preserve")
            r = self.run_cli("--exe", exe, "--update", doc)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("not build 2026121207", r.stderr)
            self.assertEqual(read_bytes(doc), b"preserve")

    def test_check_and_update_cannot_be_combined(self):
        with tempfile.TemporaryDirectory() as temp:
            doc = os.path.join(temp, "items.md")
            with open(doc, "w", encoding="utf-8") as f:
                f.write("preserve")
            r = self.run_cli("--exe", "unused", "--check", "--update", doc)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(read_bytes(doc), b"preserve")

    def test_update_refuses_missing_capstone_before_writing(self):
        with tempfile.TemporaryDirectory() as temp:
            exe = os.path.join(temp, "synthetic.exe")
            doc = os.path.join(temp, "items.md")
            with open(exe, "wb") as f:
                f.write(b"synthetic")
            with open(doc, "w", encoding="utf-8") as f:
                f.write("preserve")
            with patch.object(ic, "check_build", return_value=True), patch.object(ic, "capstone", None):
                with self.assertRaisesRegex(SystemExit, "capstone is required"):
                    ic.main(["--exe", exe, "--update", doc])
            self.assertEqual(read_bytes(doc), b"preserve")

    def test_update_is_idempotent_without_assets_when_binary_available(self):
        if not os.path.exists(EXE_1207) or ic.capstone is None:
            self.skipTest("1207 binary or capstone not available")
        with tempfile.TemporaryDirectory() as temp:
            doc = os.path.join(temp, "items.md")
            with open(doc, "wb") as f:
                f.write(b"before\n<!-- NUMERIC-IDS:BEGIN -->\n<!-- NUMERIC-IDS:END -->\n"
                        b"<!-- ITEM-CATALOG:BEGIN -->\n<!-- ITEM-CATALOG:END -->\nafter\n")
            args = ("--exe", EXE_1207, "--assets", temp, "--update", doc)
            first = self.run_cli(*args)
            self.assertEqual(first.returncode, 0, first.stderr)
            generated = read_bytes(doc)
            self.assertIn(b"500 (reviewed)", generated)
            self.assertIn(b"| stick | ? |", generated)
            self.assertTrue(generated.startswith(b"before\n"))
            self.assertTrue(generated.endswith(b"after\n"))
            second = self.run_cli(*args)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(read_bytes(doc), generated)


if __name__ == "__main__":
    unittest.main()
