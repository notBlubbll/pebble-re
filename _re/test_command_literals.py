"""Checks for selected command-dispatch evidence in build 1207.

The binary checks are read-only and skipped when the pinned client is absent.
These checks establish the matched literals and branch targets, not availability
in every session or the behavior of the command handler.
"""
import struct
import unittest

from _re import entity_catalog, item_catalog


BASE_LITERAL = 0x6b6f6f6273736f74  # bytes: tossbook
IMMEDIATE = 0x00fffff8             # positive, not -8
TABLE = 0x141f1ba3c
HANDLER = 0x14006dbae


def computed_literal():
    return ((BASE_LITERAL + IMMEDIATE) & ((1 << 64) - 1)).to_bytes(8, "little")


class ImmediateTests(unittest.TestCase):
    def test_addition_carries_into_fourth_byte(self):
        self.assertEqual(computed_literal(), b"lostbook")
        self.assertNotEqual(computed_literal(), (BASE_LITERAL - 8).to_bytes(8, "little"))


@unittest.skipUnless(entity_catalog.DEFAULT_EXE.is_file(), "1207 executable not installed")
class DispatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not entity_catalog.DEFAULT_EXE.is_file():
            raise unittest.SkipTest("1207 executable not installed")
        cls.data = entity_catalog.DEFAULT_EXE.read_bytes()
        if not item_catalog.check_build(cls.data):
            raise unittest.SkipTest("1207 executable not installed")
        cls.base, cls.sections = item_catalog.pe_sections(cls.data)

    def read_va(self, address, size):
        for _name, rva, _virtual_size, raw, raw_size in self.sections:
            offset = address - self.base - rva
            if 0 <= offset and offset + size <= raw_size:
                return self.data[raw + offset:raw + offset + size]
        raise ValueError("range is outside file-backed PE sections")

    def jump_target(self, address):
        instruction = self.read_va(address, 6)
        self.assertEqual(instruction[:2], b"\x0f\x84")  # je rel32
        return address + 6 + struct.unpack("<i", instruction[2:])[0]

    def test_length_dispatch(self):
        for length, target in ((6, 0x14006aaf0), (8, 0x14006a92f), (9, 0x14006b0ae)):
            with self.subTest(length=length):
                rel = struct.unpack("<i", self.read_va(TABLE + (length - 1) * 4, 4))[0]
                self.assertEqual(TABLE + rel, target)

    def test_both_spellings_branch_to_the_same_handler(self):
        movabs = b"\x48\xb8" + struct.pack("<Q", BASE_LITERAL)
        add = b"\x48\x05" + struct.pack("<I", IMMEDIATE)
        self.assertEqual(self.read_va(0x14006a9d4, len(movabs)), movabs)
        self.assertEqual(self.read_va(0x14006a9e7, len(add)), add)
        self.assertEqual(self.read_va(0x14006a9ed, 3), b"\x49\x39\x06")
        self.assertEqual(self.jump_target(0x14006a9f8), HANDLER)
        self.assertEqual(self.read_va(0x14006b1ab, len(movabs) + len(add)), movabs + add)
        self.assertEqual(self.read_va(0x14006b1bb, 15), bytes.fromhex(
            "49 33 06 41 0f b6 4e 08 48 83 f1 73 48 09 c1"))
        self.assertEqual(self.jump_target(0x14006b1ca), HANDLER)

    def test_painting_match_and_stub(self):
        self.assertEqual(self.read_va(0x14006a955, 13), b"\x48\xb8painting\x49\x39\x06")
        self.assertEqual(self.jump_target(0x14006a962), 0x14006c1a7)
        self.assertEqual(self.read_va(0x14006c1aa, 3), b"\x4c\x89\xf9")  # rcx = r15
        self.assertEqual(self.read_va(0x14006c1ad, 5), bytes.fromhex("e8 de 41 14 01"))
        self.assertEqual(self.jump_target(0x14006c1b4), 0x14006b039)
        self.assertEqual(self.read_va(0x14006c1c0, 5), bytes.fromhex("e8 1b 7f 00 00"))

    def test_session_pointer_and_alternate_local_dispatch(self):
        # The realm-absent side reaches the shared command parser without
        # passing through the separately checked connected-realm gate.
        self.assertEqual(self.read_va(0x140068803, 7), bytes.fromhex("4c 8d be 80 06 00 00"))
        self.assertEqual(self.read_va(0x14006880a, 7), bytes.fromhex("83 be c8 39 00 00 ff"))
        self.assertEqual(self.jump_target(0x140068811), 0x140069e7e)
        self.assertEqual(self.read_va(0x140068a89, 8), bytes.fromhex("4c 89 bc 24 a0 01 00 00"))
        self.assertEqual(self.read_va(0x140068f41, 8), bytes.fromhex("48 8b 8c 24 a0 01 00 00"))
        self.assertEqual(self.read_va(0x1411b0399, 7), bytes.fromhex("80 b9 10 31 00 00 01"))
        self.assertEqual(0x680 + 0x3110, 0x3790)

    def test_selected_four_letter_matches(self):
        for address, literal, target in (
            (0x14006a6ec, b"wear", 0x14006bfe2),
            (0x14006a713, b"trim", 0x14006e3f4),
            (0x14006a7c1, b"fire", 0x14007111a),
        ):
            with self.subTest(literal=literal):
                self.assertEqual(self.read_va(address, 7), b"\x41\x81\x3e" + literal)
                self.assertEqual(self.jump_target(address + 7), target)

    def test_fly_handler_flag_and_toggle(self):
        self.assertEqual(self.read_va(0x14006e3b3, 7), bytes.fromhex("80 be 11 ee 00 00 00"))
        self.assertEqual(self.jump_target(0x14006e3ba), 0x14006e99a)
        self.assertEqual(self.read_va(0x14006e3cc, 3), bytes.fromhex("80 f1 01"))
        self.assertEqual(self.read_va(0x14006e3cf, 6), bytes.fromhex("88 8e e1 e6 00 00"))


if __name__ == "__main__":
    unittest.main()
