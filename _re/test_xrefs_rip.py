"""Tests for `_re.xrefs_rip` (bounded xref scan).

    python -m _re.test_xrefs_rip

The synthetic tests need only this module. The real-exe test runs when the build 2001
client is present at its usual place (or `PEBBLE_EXE` points at a PE) and checks the
one static caller of the 2001 command dispatcher.
"""
import os
import struct
import time
import unittest

from _re import xrefs_rip as x

IMAGE_BASE = 0x140000000
SECTION_VA = 0x140001000
WANTED = {0x142000000 - SECTION_VA - 4: 0x142000000}
TARGET = 0x142000000


def disp(offset, target, va=SECTION_VA, trailing=0):
    """int32 that resolves to `target` from a 4-byte field at `offset` of the section."""
    return struct.pack("<i", target - (va + offset + 4 + trailing))


class HitTests(unittest.TestCase):
    def test_rip_relative_displacement_is_found_at_every_alignment(self):
        for pad in range(4):
            off = 10 + pad + 3
            raw = b"\x90" * (10 + pad) + b"\x48\x8b\x05" + disp(off, TARGET) + b"\x90" * 8
            self.assertEqual(x.riprel_hits(raw, SECTION_VA, WANTED), [(off, TARGET)])

    def test_direct_call_rel32_is_found(self):
        raw = b"\x90" * 5 + b"\xe8" + disp(6, TARGET) + b"\x90" * 4
        self.assertEqual(x.riprel_hits(raw, SECTION_VA, WANTED), [(6, TARGET)])

    def test_displacement_followed_by_an_immediate_is_found(self):
        for trailing in (1, 4):
            raw = b"\xc7\x05" + disp(2, TARGET, trailing=trailing) + b"\x00" * trailing + b"\x90" * 4
            self.assertEqual(x.riprel_hits(raw, SECTION_VA, WANTED), [(2, TARGET)])

    def test_unrelated_bytes_are_not_reported(self):
        self.assertEqual(x.riprel_hits(b"\x00" * 64, SECTION_VA, WANTED), [])

    def test_short_buffers_do_not_raise(self):
        for size in range(0, 12):
            self.assertEqual(x.riprel_hits(b"\x00" * size, SECTION_VA, WANTED), [])

    def test_pure_python_fallback_matches_numpy(self):
        if x.numpy is None:
            self.skipTest("numpy not installed")
        raw = (b"\x90" * 7 + b"\x48\x8b\x05" + disp(10, TARGET)          # mov rax, [rip+d] at 7
               + b"\xc7\x05" + disp(16, TARGET, trailing=4) + b"\x00" * 4  # mov dword [rip+d], imm32 at 14
               + b"\xe8" + disp(25, TARGET) + b"\x00" * 40)             # call at 24
        saved = x.numpy
        try:
            x.numpy = None
            plain = x.riprel_hits(raw, SECTION_VA, WANTED)
        finally:
            x.numpy = saved
        self.assertEqual(plain, [(10, TARGET), (16, TARGET), (25, TARGET)])
        self.assertEqual(x.riprel_hits(raw, SECTION_VA, WANTED), plain)


@unittest.skipUnless(x.capstone, "capstone not installed")
class DecodeTests(unittest.TestCase):
    def test_caller_is_decoded_from_the_function_start(self):
        raw = b"\x90" + b"\xe8" + disp(2, TARGET) + b"\xc3"
        funcs = [(0x1000, 0x1000 + len(raw))]
        ins = x.enclosing_instruction(raw, SECTION_VA, 2, funcs, [0x1000], IMAGE_BASE, TARGET)
        self.assertIsNotNone(ins)
        self.assertEqual((ins.address, ins.size, ins.mnemonic), (SECTION_VA + 1, 5, "call"))
        self.assertEqual(x.reference_kind(ins, TARGET), "call")
        self.assertIsNone(x.reference_kind(ins, TARGET + 1))
        self.assertIsNone(x.enclosing_instruction(raw, SECTION_VA, 2, funcs, [0x1000], IMAGE_BASE, TARGET + 4))

    def test_rip_operand_and_trailing_immediate(self):
        raw = (b"\x48\x8b\x05" + disp(3, TARGET)                          # at 0, size 7
               + b"\xc7\x05" + disp(9, TARGET, trailing=4) + b"\x00" * 4   # at 7, size 10
               + b"\xc3")
        funcs = [(0x1000, 0x1000 + len(raw))]
        for off, start, size in ((3, 0, 7), (9, 7, 10)):
            ins = x.enclosing_instruction(raw, SECTION_VA, off, funcs, [0x1000], IMAGE_BASE, TARGET)
            self.assertEqual((ins.address - SECTION_VA, ins.size), (start, size))
            self.assertEqual(x.reference_kind(ins, TARGET), "rip")

    def test_window_fallback_without_a_pdata_entry(self):
        raw = b"\x90\x90\x90" + b"\x48\x8d\x0d" + disp(6, TARGET) + b"\xc3"
        ins = x.enclosing_instruction(raw, SECTION_VA, 6, [], [], IMAGE_BASE, TARGET)
        self.assertIsNotNone(ins)
        self.assertEqual((ins.address - SECTION_VA, ins.mnemonic), (3, "lea"))
        self.assertEqual(x.reference_kind(ins, TARGET), "rip")
        self.assertIsNone(x.enclosing_instruction(raw, SECTION_VA, 6, [], [], IMAGE_BASE, TARGET + 4))

    def test_conditional_jump(self):
        raw = b"\x0f\x84" + disp(2, TARGET) + b"\x90" * 8
        funcs = [(0x1000, 0x1000 + len(raw))]
        ins = x.enclosing_instruction(raw, SECTION_VA, 2, funcs, [0x1000], IMAGE_BASE, TARGET)
        self.assertEqual((ins.mnemonic, x.reference_kind(ins, TARGET)), ("je", "jmp"))


EXE = os.environ.get("PEBBLE_EXE") or r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe"


@unittest.skipUnless(os.path.exists(EXE) and x.pefile and x.capstone, "no PE to scan")
class RealExeTests(unittest.TestCase):
    def test_dispatcher_caller_is_found_quickly(self):
        dispatcher = 0x1403F6350  # 2001 command dispatcher; its one static caller is the chat-submit hook site
        started = time.time()
        results = x.scan(EXE, [dispatcher])
        calls = sorted(row["va"] for row in results[dispatcher] if row["kind"] == "call")
        self.assertEqual(calls, [0x1400793BA])
        self.assertEqual(results[dispatcher][0]["func"], 0x140079310)
        self.assertLess(time.time() - started, 120)


if __name__ == "__main__":
    unittest.main()
