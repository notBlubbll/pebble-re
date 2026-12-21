"""Offline tests for _re/build_drift.py - never touches a real game process."""
import os
import struct
import unittest
from pathlib import Path

from _re import build_drift

BASE = 0x140000000


def make_image(blob: bytes, section_va: int = 0x1000) -> build_drift.Image:
    return build_drift.Image(data=blob, image_base=BASE,
                             sections=[("test", BASE + section_va, 0, len(blob), len(blob))])


def lea_rip(disp: int) -> bytes:
    return b"\x48\x8d\x05" + struct.pack("<i", disp)


def call_rel32(delta: int) -> bytes:
    return b"\xe8" + struct.pack("<i", delta)


class NormalizeTests(unittest.TestCase):
    def test_masks_rip_relative_and_rel32(self):
        code = lea_rip(0x1234) + b"\x48\x89\xc1" + call_rel32(0x99)
        _pattern, mask, fields = build_drift.normalize(code, BASE + 0x1000)
        self.assertEqual(mask[3:7], b"\x00" * 4)       # lea disp32
        self.assertEqual(mask[11:15], b"\x00" * 4)     # call rel32
        kinds = [field.kind for field in fields]
        self.assertIn("rip", kinds)
        self.assertIn("branch", kinds)

    def test_masks_rel8_branch(self):
        _pattern, mask, _fields = build_drift.normalize(b"\x75\x47", BASE + 0x1000)
        self.assertEqual(mask, b"\xff\x00")

    def test_masks_imm64(self):
        code = b"\x48\xb8" + struct.pack("<Q", 0x123456789)
        _pattern, mask, fields = build_drift.normalize(code, BASE + 0x1000)
        self.assertEqual(mask[2:10], b"\x00" * 8)
        self.assertEqual(fields[0].kind, "imm64")

    def test_plain_bytes_stay_fixed(self):
        code = b"\x55\x48\x89\xe5\x90"
        _pattern, mask, _fields = build_drift.normalize(code, BASE + 0x1000)
        self.assertEqual(mask, b"\xff" * len(code))


class RelocationTests(unittest.TestCase):
    def test_shifted_site_is_relocated(self):
        code = lea_rip(0x1111) + call_rel32(0x2222) + b"\x90" * 8
        plan = make_image(b"\xcc" * 0x10 + code)
        old_va = BASE + 0x1010
        # the same code, moved by 0x40, with its displacements re-targeted
        moved = lea_rip(0x2222) + call_rel32(0x3333) + b"\x90" * 8
        new = make_image(b"\xcc" * 0x50 + moved)
        pattern, mask, _fields = build_drift.normalize(code, old_va)
        self.assertEqual(build_drift.find_masked(new, pattern, mask), [old_va + 0x40])

    def test_match_patch_reports_moved(self):
        code = lea_rip(0x1111) + call_rel32(0x2222) + b"\x90" * 8
        plan = make_image(b"\xcc" * 0x10 + code)
        new = make_image(b"\xcc" * 0x50 + lea_rip(0x2222) + call_rel32(0x3333) + b"\x90" * 8)
        drift = build_drift._match_patch(plan, new, BASE + 0x1010, None, code, [], {}, None)
        self.assertEqual(drift.status, "moved")
        self.assertEqual(drift.candidates[0], BASE + 0x1050)

    def test_match_patch_reports_unchanged(self):
        code = b"\x55\x48\x89\xe5\x90"
        plan = make_image(b"\xcc" * 0x10 + code)
        drift = build_drift._match_patch(plan, plan, BASE + 0x1010, None, code, [], {}, None)
        self.assertEqual(drift.status, "unchanged")

    def test_match_patch_reports_not_found(self):
        plan = make_image(b"\xcc" * 0x10 + b"\x55\x48\x89\xe5\x90")
        new = make_image(b"\xcc" * 0x40)
        drift = build_drift._match_patch(plan, new, BASE + 0x1010, None,
                                        b"\x55\x48\x89\xe5\x90", [], {}, None)
        self.assertEqual(drift.status, "not_found")

    def test_context_vote_survives_a_local_change(self):
        code = (b"\x55\x48\x89\xe5" + bytes(range(0x10, 0x28)) + b"\x75\x10"
                + bytes(range(0x30, 0x48)) + b"\x5d\xc3")
        plan = make_image(b"\xcc" * 0x10 + code)
        # same neighbourhood at +0x100, but the branch displacement changed
        changed = code[:28] + b"\x75\x20" + code[30:]
        new = make_image(b"\xcc" * 0x110 + changed)
        vote = build_drift._context_vote(plan, new, BASE + 0x1010, b"\x75\x10")
        self.assertIsNotNone(vote)
        self.assertEqual(vote[0], BASE + 0x1110)


class CaveTests(unittest.TestCase):
    def test_zero_cave_placed_by_mod_delta(self):
        plan = make_image(bytes(0x100))
        new = make_image(b"\xcc" * 0x80 + bytes(0x180))
        row = build_drift.Drift(kind="patch", mod="m", name="cave", status="cave",
                                old_va=BASE + 0x1040, size=0x20,
                                original=bytes(0x20))
        build_drift._resolve_second_pass(plan, new, [row], 0x80)
        self.assertEqual(row.status, "moved")
        self.assertEqual(row.candidates, [BASE + 0x10C0])

    def test_zero_cave_not_free_at_shifted_address(self):
        plan = make_image(bytes(0x100))
        new = make_image(b"\xcc" * 0x100 + bytes(0x100))
        row = build_drift.Drift(kind="patch", mod="m", name="cave", status="cave",
                                old_va=BASE + 0x1040, size=0x20,
                                original=bytes(0x20))
        build_drift._resolve_second_pass(plan, new, [row], 0x40)
        self.assertEqual(row.status, "cave")


class ProtocolTests(unittest.TestCase):
    def test_pool_is_located_and_diffed(self):
        old = (b"hello build join list_realms publish_painting get_paintings"
               b" open_book chat text")
        new = (b"hello build join operator_realm key list_realms get_market"
               b" gallery get_paintings chat text")
        plan = make_image(b"\x00" * 0x20 + old + b"\x00" * 8)
        target = make_image(b"\x00" * 0x30 + new + b"\x00" * 8)
        old_pool = build_drift.message_pool(plan, BASE + 0x1020)
        self.assertEqual(old_pool[1], old.decode())
        diff = build_drift.protocol_diff(plan, target, hint=BASE + 0x1020)
        self.assertEqual(diff["new_pool"]["va"], f"0x{BASE + 0x1030:x}")
        joined = "".join((seg["new"] or seg["old"])
                        for seg in diff["pool_segments"] + diff["panic_segments"])
        self.assertIn("operator_realm", joined)

    def test_build_number_strings(self):
        plan = make_image(b"\x00" * 0x10 + b"2026121602" + b"\x00" * 8)
        target = make_image(b"\x00" * 0x20 + b"2026122001" + b"\x00" * 8)
        diff = build_drift.protocol_diff(plan, target, hint=BASE + 0x1010)
        self.assertEqual([e["text"] for e in diff["build_numbers"]["1602"]],
                         ["2026121602"])
        self.assertEqual([e["text"] for e in diff["build_numbers"]["new"]],
                         ["2026122001"])


@unittest.skipUnless(os.environ.get("PEBBLE_DRIFT_FULL"),
                     "set PEBBLE_DRIFT_FULL=1 to run the full pinned-build check")
class FullPinnedBuildTest(unittest.TestCase):
    """Every pinned artifact must be unchanged when target == plan build."""

    def test_everything_unchanged_on_the_pinned_build(self):
        exe = build_drift.default_plan_exe()
        if exe is None:
            self.skipTest("pinned 1602 exe not available")
        image = build_drift.Image(exe)
        report = build_drift.analyse(image, image)
        bad = {key: value for key, value in report["summary"].items()
               if key != "unchanged"}
        self.assertEqual(bad, {}, f"{exe}: {report['summary']}")


if __name__ == "__main__":
    unittest.main()
