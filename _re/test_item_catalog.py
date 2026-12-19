"""Synthetic tests plus optional read-only checks of an installed build."""
import hashlib
import os
import struct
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
DOC = os.path.join(ROOT, "docs", "items", "ITEMS.md")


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

    def test_numeric_render_labels_slots_inferred(self):
        text = ic.render_numeric([{"item": 256, "id": "stick", "name": "Stick", "at": 0x1410AEAA8}])
        self.assertIn("inferred", text)
        self.assertIn("not established", text)

    def test_direct_record_numeric_cell(self):
        g = {"ids": [(0, "stick")], "name": "Stick", "off": 0}
        self.assertEqual(ic.numeric_cell(g, {}, {"stick"}, direct={"stick": [256]}),
                         "256 (static record)")
        self.assertEqual(ic.numeric_cell(g, {}, {"stick"}, direct={"stick": [256, 257]}), "?")
        self.assertEqual(ic.numeric_cell(g, {"stick": [256]}, {"stick"}, direct={"stick": [256, 257]}), "?")


@unittest.skipIf(ic.capstone is None, "capstone not installed")
class DirectRecordTests(unittest.TestCase):
    def disassemble(self, code, start):
        md = ic.capstone.Cs(ic.capstone.CS_ARCH_X86, ic.capstone.CS_MODE_64)
        md.detail = True
        return list(md.disasm(code, start))

    def fixture(self, *, invalidating_write=False, jump_over_definition=False, name_len=5,
                vector=False, vector_r8=False, mid_record=b"", post_record=b""):
        base, start, target = 0x140000000, 0x1410aea71, 0x141200000
        code = bytearray()

        def lea(reg, address):
            prefix = b"\x48\x8d" + {"rbx": b"\x1d", "rdx": b"\x15", "rcx": b"\x0d", "rax": b"\x05"}[reg]
            code.extend(prefix + struct.pack("<i", address - (start + len(code) + 7)))

        if jump_over_definition:
            code.extend(b"\x74\x07")  # path bypasses the following seven-byte LEA
        lea("rbx" if vector else "rax", target)
        if vector:
            code.extend(bytes.fromhex("e8 00 00 00 00 48 8b 44 24 40"))
            if vector_r8:
                code.extend(bytes.fromhex("4c 6b c7 38 4a 89 1c 00 4a c7 44 00 08 05 00 00 00"))
            else:
                code.extend(bytes.fromhex("48 6b cf 38 48 89 1c 08 48 c7 44 08 08 05 00 00 00"))
            code.extend(mid_record)
            lea("rcx" if vector_r8 else "rdx", target + 5)
            code.extend(bytes.fromhex("4a 89 4c 00 10 4a c7 44 00 18" if vector_r8
                                     else "48 89 54 08 10 48 c7 44 08 18"))
            code.extend(struct.pack("<I", name_len))
            code.extend((b"\x48\xb9" if vector_r8 else b"\x48\xba") + struct.pack("<Q", 0x1000000400100))
            code.extend(bytes.fromhex("4a 89 4c 00 28" if vector_r8 else "48 89 54 08 28"))
        else:
            if invalidating_write:
                code.extend(bytes.fromhex("31 c0"))  # xor eax,eax kills the pointer
            code.extend(bytes.fromhex("48 89 03 48 c7 43 08 05 00 00 00"))
            code.extend(mid_record)
            lea("rax", target + 5)
            code.extend(bytes.fromhex("48 89 43 10 48 c7 43 18"))
            code.extend(struct.pack("<I", name_len))
            code.extend(b"\x48\xb8" + struct.pack("<Q", 0x1000000400100))
            code.extend(bytes.fromhex("48 89 43 28"))
        code.extend(post_record)
        data = b"stickStick"
        return self.disassemble(bytes(code), start), data, base, [(".rdata", target - base, len(data), 0, len(data))]

    def test_fixed_record_uses_exact_lengths(self):
        records = ic.direct_records(*self.fixture())
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in records], [(256, "stick", "Stick")])

    def test_unmodelled_register_write_discards_record(self):
        self.assertEqual(ic.direct_records(*self.fixture(invalidating_write=True)), [])

    def test_invalid_length_discards_record(self):
        self.assertEqual(ic.direct_records(*self.fixture(name_len=99)), [])

    def test_nonvolatile_pointer_survives_call(self):
        records = ic.direct_records(*self.fixture(vector=True))
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in records], [(256, "stick", "Stick")])

    def test_vector_r8_index_allows_rcx_as_field_register(self):
        records = ic.direct_records(*self.fixture(vector=True, vector_r8=True))
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in records], [(256, "stick", "Stick")])

    def test_vector_r8_index_clobber_discards_record(self):
        self.assertEqual(ic.direct_records(*self.fixture(vector=True, vector_r8=True,
                                                       mid_record=bytes.fromhex("49 ff c0"))), [])

    def test_outside_jump_into_nonvolatile_window_discards_record(self):
        self.assertEqual(ic.direct_records(*self.fixture(vector=True, jump_over_definition=True)), [])

    def test_fixed_record_does_not_cross_a_branch_or_call(self):
        for code in ("75 00", "e8 00 00 00 00"):
            with self.subTest(code=code):
                self.assertEqual(ic.direct_records(*self.fixture(mid_record=bytes.fromhex(code))), [])

    def test_partial_and_non_mov_overwrites_invalidate_fixed_fields(self):
        for code in ("c6 43 01 ff", "c6 43 09 00", "48 ff 43 08"):
            with self.subTest(code=code):
                self.assertEqual(ic.direct_records(*self.fixture(mid_record=bytes.fromhex(code))), [])

    def test_partial_overwrite_invalidates_vector_field(self):
        self.assertEqual(ic.direct_records(*self.fixture(vector=True, mid_record=bytes.fromhex("c6 44 08 09 00"))), [])

    def test_fixed_base_register_clobber_discards_record(self):
        self.assertEqual(ic.direct_records(*self.fixture(mid_record=bytes.fromhex("48 83 c3 38"))), [])

    def test_after_id_overwrite_discards_record(self):
        for vector, code in ((False, "c6 43 01 ff"), (True, "c6 44 08 09 00")):
            with self.subTest(vector=vector):
                self.assertEqual(ic.direct_records(*self.fixture(vector=vector, post_record=bytes.fromhex(code))), [])

    def empty_fixture(self, pointer=1, length=0, post_record=b""):
        code = bytes.fromhex("48 8b 44 24 40 48 6b cf 38")
        code += bytes.fromhex("48 c7 04 08") + struct.pack("<I", pointer)
        code += bytes.fromhex("48 c7 44 08 08") + struct.pack("<I", length)
        code += bytes.fromhex("48 c7 44 08 10") + struct.pack("<I", pointer)
        code += bytes.fromhex("48 c7 44 08 18") + struct.pack("<I", length)
        code += b"\x48\xba" + struct.pack("<Q", 0x100000001012b)
        code += bytes.fromhex("48 89 54 08 28") + post_record
        return self.disassemble(code, 0x1410b0000), b"", 0x140000000, []

    def test_empty_direct_records_are_opt_in_and_exact(self):
        fixture = self.empty_fixture()
        self.assertEqual(ic.direct_records(*fixture), [])
        rows = ic.direct_records(*fixture, include_empty=True)
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in rows], [(299, "", "")])
        self.assertEqual(ic.direct_records(*self.empty_fixture(pointer=2), include_empty=True), [])
        self.assertEqual(ic.direct_records(*self.empty_fixture(length=1), include_empty=True), [])
        self.assertEqual(ic.direct_records(*self.empty_fixture(post_record=bytes.fromhex("c6 44 08 09 01")),
                                           include_empty=True), [])

    def test_installed_binary_record_examples(self):
        if not os.path.exists(EXE_1207):
            self.skipTest("1207 binary not present")
        data = read_bytes(EXE_1207)
        self.assertTrue(ic.check_build(data))
        base, secs = ic.pe_sections(data)
        rows = ic.direct_records(ic.disassemble_init(data, base, secs), data, base, secs)
        self.assertEqual(len(rows), 178)
        by_id = {r["item"]: (r["id"], r["name"]) for r in rows}
        for number, expected in {264: ("bow", "Bow"), 265: ("backpack", "Backpack"),
                                 285: ("bone_ring", "Bone Ring"), 325: ("armor_stand", "Armor Stand"),
                                 500: ("magic_mirror", "Magic Mirror"),
                                 649: ("eyeball", "Eyeball")}.items():
            self.assertEqual(by_id[number], expected)
        all_rows = ic.direct_records(ic.disassemble_init(data, base, secs), data, base, secs, include_empty=True)
        self.assertEqual({r["item"] for r in all_rows if not r["id"] and r["item"] <= 356},
                         {299, 313, 314, 317, 318, 319, 338})
        self.assertEqual({r["item"] for r in all_rows if 256 <= r["item"] <= 356}, set(range(256, 357)))
        partial = ic.direct_records(ic.disassemble_init(data, base, secs), data, base, secs,
                                    include_blank_display=True)
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in partial if not r["name"]],
                         [(561, "retired_red_shell_cart", ""), (562, "retired_green_shell_cart", "")])


class MaterialLoopTests(unittest.TestCase):
    def synthetic_materials(self):
        kinds = [0] * 3 + [1] * 29 + [4, 2] + [4] * 4 + [3] * 16
        rows = [{"index": i, "kind": kind, "token": "x%d" % i, "name": "X%d" % i}
                for i, kind in enumerate(kinds)]
        for i, token in ((0, "iron"), (1, "gold"), (2, "copper"), (33, "sulfur")):
            rows[i]["token"] = token
        rows[33]["name"] = "Sulfur"
        return rows

    def run_model(self, rows):
        return ic.material_loop_records(rows, ("gold_ingot", "Gold Ingot"),
                                        ("copper_ingot", "Copper Ingot"))

    def test_loop_rank_and_named_exceptions(self):
        rows, named = self.run_model(self.synthetic_materials())
        self.assertEqual([r["item"] for r in named], [387, 441, 442])
        self.assertEqual((rows[0]["first"], rows[0]["second"], rows[0]["third"]), (None, 392, 440))
        self.assertEqual((rows[3]["first"], rows[3]["second"], rows[3]["third"]), (357, 395, 443))
        self.assertEqual(rows[32]["first"], 386)
        self.assertEqual(rows[33]["first"], 387)
        self.assertEqual((rows[53]["second"], rows[53]["third"]), (439, 487))
        all_ids = [r[k] for r in rows for k in ("first", "second", "third") if r[k] is not None]
        self.assertEqual(len(all_ids), 131)
        self.assertEqual(set(all_ids), set(range(357, 488)))

    def test_changed_category_or_material_rejected(self):
        rows = self.synthetic_materials()
        rows[32]["kind"] = 2
        with self.assertRaises(ic.BuildError):
            self.run_model(rows)
        rows = self.synthetic_materials()
        rows[33]["token"] = "other"
        with self.assertRaises(ic.BuildError):
            self.run_model(rows)

    def test_installed_binary_material_tables(self):
        if not os.path.exists(EXE_1207):
            self.skipTest("1207 binary not present")
        data = read_bytes(EXE_1207)
        self.assertTrue(ic.check_build(data))
        base, secs = ic.pe_sections(data)
        rows, named = ic.extract_material_records(data, base, secs)
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in named],
                         [(387, "sulfur", "Sulfur"), (441, "gold_ingot", "Gold Ingot"),
                          (442, "copper_ingot", "Copper Ingot")])
        self.assertEqual(rows[3]["material"], "tin")
        self.assertEqual(rows[53]["material"], "desichalkos")


class LateLoopTests(unittest.TestCase):
    def test_installed_late_loop_records(self):
        if not os.path.exists(EXE_1207):
            self.skipTest("1207 binary not present")
        data = read_bytes(EXE_1207)
        self.assertTrue(ic.check_build(data))
        base, secs = ic.pe_sections(data)
        named, empty = ic.extract_late_records(data, base, secs)
        self.assertEqual(len(named), 33)
        by_id = {r["item"]: (r["id"], r["name"]) for r in named}
        for number, expected in {574: ("poppy", "Poppy"), 586: ("sunflower", "Sunflower"),
                                 600: ("crude_pickaxe", "Crude Pickaxe"),
                                 608: ("copper_hoe", "Copper Hoe"),
                                 632: ("santa_hat", "Santa Hat"),
                                 636: ("candy_cane_pickaxe", "Candy Cane"),
                                 638: ("wizard_hat", "Wizard Hat"),
                                 643: ("snow_boots", "Snowman Base")}.items():
            self.assertEqual(by_id[number], expected)
        self.assertNotIn(637, by_id)
        self.assertEqual([(r["item"], r["id"], r["name"]) for r in empty], [(637, "", "")])

    @unittest.skipIf(ic.capstone is None, "capstone not installed")
    def test_installed_record_accounting_has_no_gaps_or_overlaps(self):
        if not os.path.exists(EXE_1207):
            self.skipTest("1207 binary not present")
        data = read_bytes(EXE_1207)
        self.assertTrue(ic.check_build(data))
        base, secs = ic.pe_sections(data)
        direct = ic.direct_records(ic.disassemble_init(data, base, secs), data, base, secs,
                                   include_empty=True, include_blank_display=True)
        materials, material_named = ic.extract_material_records(data, base, secs)
        late_named, late_empty = ic.extract_late_records(data, base, secs)
        material_ids = {r[k] for r in materials for k in ("first", "second", "third") if r[k] is not None}
        named_material_ids = {r["item"] for r in material_named}
        groups = [
            {r["item"] for r in direct if r["id"] and r["name"]} | named_material_ids
            | {r["item"] for r in late_named},
            {r["item"] for r in direct if not r["id"]} | (material_ids - named_material_ids)
            | {r["item"] for r in late_empty},
            {r["item"] for r in direct if r["id"] and not r["name"]},
            set(range(512, 553)),  # reviewed runtime-derived fields remain unknown
        ]
        self.assertEqual([len(group) for group in groups], [214, 137, 2, 41])
        self.assertEqual(sum(map(len, groups)), len(set().union(*groups)))
        self.assertEqual(set().union(*groups), set(range(256, 650)))

    def test_unbacked_late_table_refused(self):
        with self.assertRaises(ic.BuildError):
            ic.extract_late_records(b"", 0x140000000, [])


class CliTests(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, "item_catalog.py"), *args],
                              capture_output=True, text=True)

    def test_check_does_not_modify_doc(self):
        if not os.path.exists(EXE_1207) or not os.path.exists(DOC):
            self.skipTest("1207 binary or docs/src/items/ITEMS.md not present")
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

    def test_update_refuses_incomplete_numeric_extraction_before_writing(self):
        if not os.path.exists(EXE_1207) or ic.capstone is None:
            self.skipTest("1207 binary or capstone not available")
        with tempfile.TemporaryDirectory() as temp:
            doc = os.path.join(temp, "items.md")
            with open(doc, "w", encoding="utf-8") as f:
                f.write("preserve")
            with patch.object(ic, "direct_records", return_value=[]):
                with self.assertRaisesRegex(SystemExit, "expected 178 direct records"):
                    ic.main(["--exe", EXE_1207, "--update", doc])
            self.assertEqual(read_bytes(doc), b"preserve")

    def test_update_is_idempotent_without_assets_when_binary_available(self):
        if not os.path.exists(EXE_1207) or ic.capstone is None:
            self.skipTest("1207 binary or capstone not available")
        with tempfile.TemporaryDirectory() as temp:
            doc = os.path.join(temp, "items.md")
            with open(doc, "wb") as f:
                f.write(b"before\n<!-- NUMERIC-IDS:BEGIN -->\n<!-- NUMERIC-IDS:END -->\n"
                        b"<!-- ITEM-CATALOG:BEGIN -->\n<!-- ITEM-CATALOG:END -->\n"
                        b"<!-- MATERIAL-IDS:BEGIN -->\n<!-- MATERIAL-IDS:END -->\n"
                        b"<!-- EMPTY-IDS:BEGIN -->\n<!-- EMPTY-IDS:END -->\n"
                        b"<!-- BLANK-DISPLAY-IDS:BEGIN -->\n<!-- BLANK-DISPLAY-IDS:END -->\nafter\n")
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
