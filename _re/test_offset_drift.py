"""Unit tests for the offset drift tool's parsing and verdicts (no exe needed)."""
import unittest

from _re import offset_drift


class DisplacementTests(unittest.TestCase):
    def test_simple_base_plus_displacement(self):
        self.assertEqual(offset_drift._displacements("qword ptr [rsp + 0x40]"),
                         [("rsp", 0x40)])
        self.assertEqual(offset_drift._displacements("dword ptr [r15 + 0x19f90]"),
                         [("r15", 0x19F90)])

    def test_base_minus_displacement_is_signed(self):
        self.assertEqual(offset_drift._displacements("byte ptr [rax - 0x8]"),
                         [("rax", -8)])

    def test_rip_relative_is_ignored(self):
        self.assertEqual(offset_drift._displacements("qword ptr [rip + 0x1234]"), [])

    def test_index_scaled_form_is_ignored_but_no_crash(self):
        self.assertEqual(offset_drift._displacements(
            "xmmword ptr [r13 + rax*4 + 0x20]"), [])


class VerdictTests(unittest.TestCase):
    def setUp(self):
        self.result = {
            "moves": {"0xf820": {"0x3a80": 685}},
            "unchanged": {"0x4c0": 336, "0x1f0": 2255},
        }

    def test_unchanged(self):
        self.assertEqual(offset_drift.verdict(self.result, 0x4C0),
                         "unchanged (336 sites)")

    def test_moved(self):
        self.assertEqual(offset_drift.verdict(self.result, 0xF820),
                         "moved: 0x3a80 (685)")

    def test_not_covered(self):
        self.assertEqual(offset_drift.verdict(self.result, 0xDEAD), "not covered")

    def test_both_halves_are_reported(self):
        # A small displacement can stay put in one struct and move in another:
        # the verdict must not hide the move behind the unchanged count.
        result = {"moves": {"0x1f0": {"0x220": 1}}, "unchanged": {"0x1f0": 2255}}
        self.assertEqual(offset_drift.verdict(result, 0x1F0),
                         "unchanged (2255 sites); moved: 0x220 (1)")


if __name__ == "__main__":
    unittest.main()
