"""Emulate one 1207 coordinate-wrap routine using disposable synthetic state.

This test does not start, attach to, or alter the game. It checks only the
bounded routine, not its callers, real movement, or multiplayer behavior.
Requires the optional unicorn package and the hash-pinned 1207 executable.
"""
import importlib.util
import struct
import unittest

from _re import entity_catalog, item_catalog


CODE = 0x1401CD000
CODE_SIZE = 0x2000
ENTRY = 0x1401CDDC0
CLIENT = 0x40000000
RECORDS = 0x50000000
STACK = 0x60000000
STOP = STACK + 0x200
REGION_SIZE = 0x10000


def code_bytes(data):
    """Read only the code pages from the exact known build."""
    if not item_catalog.check_build(data):
        raise ValueError("wrong executable SHA256; expected build 2026121207")
    base, sections = item_catalog.pe_sections(data)
    _name, rva, _virtual_size, raw, size = item_catalog.section(sections, ".text")
    offset = CODE - base - rva
    if base != 0x140000000 or offset < 0 or offset + CODE_SIZE > size:
        raise ValueError("code pages are outside the file-backed text section")
    return data[raw + offset:raw + offset + CODE_SIZE]


class BuildPinTests(unittest.TestCase):
    def test_wrong_executable_fails_closed(self):
        with self.assertRaises(ValueError):
            code_bytes(b"not the pinned executable")


@unittest.skipUnless(importlib.util.find_spec("unicorn"), "optional unicorn package not installed")
@unittest.skipUnless(entity_catalog.DEFAULT_EXE.is_file(), "1207 executable not installed")
class CoordinateWrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
        from unicorn.x86_const import UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RSP

        cls.rcx, cls.rip, cls.rsp = UC_X86_REG_RCX, UC_X86_REG_RIP, UC_X86_REG_RSP
        cls.uc = Uc(UC_ARCH_X86, UC_MODE_64)
        cls.uc.mem_map(CODE, CODE_SIZE)
        cls.uc.mem_write(CODE, code_bytes(entity_catalog.DEFAULT_EXE.read_bytes()))
        for address in (CLIENT, RECORDS, STACK):
            cls.uc.mem_map(address, REGION_SIZE)

    def put_float(self, address, value):
        self.uc.mem_write(address, struct.pack("<f", value))

    def get_float(self, address):
        return struct.unpack("<f", self.uc.mem_read(address, 4))[0]

    def fixture(self, x, z, *, size=156, flag=1, count=0):
        self.uc.mem_write(CLIENT, bytes(REGION_SIZE))
        self.uc.mem_write(RECORDS, bytes(REGION_SIZE))
        self.uc.mem_write(CLIENT + 0x9564, struct.pack("<i", size))
        self.uc.mem_write(CLIENT + 0x957f, bytes([flag]))
        self.uc.mem_write(CLIENT + 0x7788, struct.pack("<QQ", RECORDS, count))
        for offset, value in ((0xe628, x), (0xe62c, 123.0), (0xe630, z),
                              (0xe634, 13.0), (0xe63c, 17.0)):
            self.put_float(CLIENT + offset, value)
        for index in range(count):
            for offset, value in ((0x30, 10.0), (0x38, 30.0),
                                  (0x3c, 20.0), (0x44, 40.0)):
                self.put_float(RECORDS + index * 0x88 + offset, value + index)
        self.uc.mem_write(STACK + 0x8000, struct.pack("<Q", STOP))
        self.uc.reg_write(self.rsp, STACK + 0x8000)
        self.uc.reg_write(self.rcx, CLIENT)
        self.uc.emu_start(ENTRY, STOP, count=5000)
        self.assertEqual(self.uc.reg_read(self.rip), STOP)

    def check_shift(self, x, z, dx, dz, *, size=156, flag=1, count=0):
        self.fixture(x, z, size=size, flag=flag, count=count)
        values = tuple(self.get_float(CLIENT + o)
                       for o in (0xe628, 0xe62c, 0xe630, 0xe634, 0xe63c))
        self.assertEqual(values, (x + dx, 123.0, z + dz, 13.0 + dx, 17.0 + dz))
        offsets = tuple(struct.unpack("<i", self.uc.mem_read(CLIENT + o, 4))[0]
                        for o in (0x956c, 0x9574))
        self.assertEqual(offsets, (dx, dz))
        for index in range(count):
            record = tuple(self.get_float(RECORDS + index * 0x88 + o)
                           for o in (0x30, 0x38, 0x3c, 0x44))
            self.assertEqual(record, (10.0 + index + dx, 30.0 + index + dz,
                                      20.0 + index + dx, 40.0 + index + dz))

    def test_boundaries_and_interior(self):
        for x, z, dx, dz in ((-0.5, 2496.5, 2496, -2496),
                             (0, 2496, 0, -2496),
                             (2495.5, 0.5, 0, 0),
                             (2496, -0.5, -2496, 2496)):
            with self.subTest(x=x, z=z):
                self.check_shift(x, z, dx, dz)

    def test_record_array_paths(self):
        for count in (0, 1, 2, 3, 4, 5, 8):
            with self.subTest(count=count):
                self.check_shift(-0.5, 2496.5, 2496, -2496, count=count)

    def test_flag_must_equal_one(self):
        for flag in (0, 2):
            with self.subTest(flag=flag):
                self.check_shift(-0.5, 2496.5, 0, 0, flag=flag, count=5)

    def test_only_one_period_is_applied_per_call(self):
        self.check_shift(-2497, 4993, 2496, -2496, count=5)

    def test_other_size_uses_size_times_sixteen(self):
        self.check_shift(-0.5, 16, 16, -16, size=1, count=1)


if __name__ == "__main__":
    unittest.main()
