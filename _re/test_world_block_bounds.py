"""Bounded 1207 block-access checks using disposable synthetic world state.

These checks stop before accessing a block array or performing a write. They
do not start or attach to the game, establish seam synchronization, or test
server/build-height rules. Requires unicorn and the hash-pinned 1207 binary.
"""
import importlib.util
import struct
import unittest

from _re import entity_catalog, item_catalog


READ_CODE = 0x1402DF000
READ_ENTRY = 0x1402DF2B0
READ_ACCEPT = 0x1402DF389
READ_REJECT = 0x1402DF3CF
WRITE_CODE = 0x1407D5000
WRITE_ENTRY = 0x1407D5C70
WRITE_ACCEPT = 0x1407D5D97
WRITE_REJECT = 0x1407D70C1
CODE_SIZE = 0x3000
WORLD = 0x40000000
POSITION = 0x50000000
STACK = 0x60000000
SIZE = 0x10000


def code_pages(data, address):
    if not item_catalog.check_build(data):
        raise ValueError("wrong executable SHA256; expected build 2026121207")
    base, sections = item_catalog.pe_sections(data)
    _name, rva, _virtual_size, raw, size = item_catalog.section(sections, ".text")
    offset = address - base - rva
    if base != 0x140000000 or offset < 0 or offset + CODE_SIZE > size:
        raise ValueError("code pages are outside the file-backed text section")
    return data[raw + offset:raw + offset + CODE_SIZE]


class BuildPinTests(unittest.TestCase):
    def test_wrong_executable_fails_closed(self):
        with self.assertRaises(ValueError):
            code_pages(b"not the pinned executable", READ_CODE)


@unittest.skipUnless(importlib.util.find_spec("unicorn"), "optional unicorn package not installed")
@unittest.skipUnless(entity_catalog.DEFAULT_EXE.is_file(), "1207 executable not installed")
class BlockAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import unicorn
        from unicorn import x86_const as x86

        cls.unicorn = unicorn
        cls.x86 = x86
        data = entity_catalog.DEFAULT_EXE.read_bytes()
        cls.uc = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        for address in (READ_CODE, WRITE_CODE):
            cls.uc.mem_map(address, CODE_SIZE)
            cls.uc.mem_write(address, code_pages(data, address))
        for address in (WORLD, POSITION, STACK):
            cls.uc.mem_map(address, SIZE)
        for address in (READ_REJECT, WRITE_REJECT):
            cls.uc.hook_add(unicorn.UC_HOOK_CODE, cls.stop, begin=address, end=address)

    @staticmethod
    def stop(uc, _address, _size, _user_data):
        uc.emu_stop()

    def fixture(self, x, y, z, *, flag, size=156):
        uc, reg = self.uc, self.x86
        uc.mem_write(WORLD, bytes(SIZE))
        uc.mem_write(WORLD + 0xc74, struct.pack("<i", size))
        uc.mem_write(WORLD + 0xc8f, bytes([flag]))
        # Bypass the optional loaded-chunk guard; its behavior is not tested.
        uc.mem_write(WORLD + 0x908, struct.pack("<q", -1))
        uc.mem_write(POSITION, struct.pack("<iii", x, y, z))
        for name in ("RAX", "RBX", "RCX", "RDX", "RSI", "RDI", "RBP",
                     "R8", "R9", "R10", "R11", "R12", "R13", "R14", "R15"):
            uc.reg_write(getattr(reg, "UC_X86_REG_" + name), 0)
        uc.reg_write(reg.UC_X86_REG_EFLAGS, 2)
        uc.reg_write(reg.UC_X86_REG_RSP, STACK + 0x8000)
        uc.reg_write(reg.UC_X86_REG_RCX, WORLD)
        uc.reg_write(reg.UC_X86_REG_RDX, POSITION)

    def read_index(self, x, y, z, *, flag, size=156):
        self.fixture(x, y, z, flag=flag, size=size)
        self.uc.emu_start(READ_ENTRY, READ_ACCEPT, count=1000)
        rip = self.uc.reg_read(self.x86.UC_X86_REG_RIP)
        self.assertIn(rip, (READ_ACCEPT, READ_REJECT))
        if rip == READ_REJECT:
            return None
        return self.uc.reg_read(self.x86.UC_X86_REG_RAX)

    def write_position(self, x, y, z, *, flag, size=156):
        self.fixture(x, y, z, flag=flag, size=size)
        self.uc.emu_start(WRITE_ENTRY, WRITE_ACCEPT, count=1000)
        rip = self.uc.reg_read(self.x86.UC_X86_REG_RIP)
        self.assertIn(rip, (WRITE_ACCEPT, WRITE_REJECT))
        if rip == WRITE_REJECT:
            return None
        rsp = self.uc.reg_read(self.x86.UC_X86_REG_RSP)
        return struct.unpack("<iii", self.uc.mem_read(rsp + 0x38, 12))

    def test_vertical_bounds_in_both_paths_and_flag_modes(self):
        for flag in (0, 1, 2):
            for y in (-1, 0, 127, 128, 250):
                with self.subTest(flag=flag, y=y):
                    valid = 0 <= y < 128
                    self.assertEqual(self.read_index(2, y, 3, flag=flag) is not None, valid)
                    self.assertEqual(self.write_position(2, y, 3, flag=flag) is not None, valid)

    def test_bounded_world_rejects_outside_xz(self):
        for x, z in ((-1, 0), (0, -1), (2496, 0), (0, 2496)):
            with self.subTest(x=x, z=z):
                self.assertIsNone(self.read_index(x, 0, z, flag=0))
                self.assertIsNone(self.write_position(x, 0, z, flag=0))

    def test_nonzero_flag_wraps_writes_and_read_chunk_indices(self):
        period = 156 * 16
        for flag in (1, 2):
            for x, y, z in ((-1, 0, period), (period, 127, -1),
                            (-period - 2, 33, 2 * period + 7), (0, 64, 0)):
                with self.subTest(flag=flag, x=x, y=y, z=z):
                    normalized = (x % period, y, z % period)
                    self.assertEqual(self.write_position(x, y, z, flag=flag), normalized)
                    self.assertEqual(self.read_index(x, y, z, flag=flag),
                                     self.read_index(*normalized, flag=0))
                    # Read accessor uses low four X/Z bits within each chunk.
                    self.assertEqual((x & 15, z & 15),
                                     (normalized[0] & 15, normalized[2] & 15))

    def test_another_size_and_nonwrapping_interior(self):
        self.assertEqual(self.write_position(-1, 3, 16, flag=1, size=1), (15, 3, 0))
        self.assertEqual(self.read_index(-1, 3, 16, flag=1, size=1),
                         self.read_index(15, 3, 0, flag=0, size=1))
        self.assertEqual(self.write_position(15, 127, 0, flag=0, size=1), (15, 127, 0))


if __name__ == "__main__":
    unittest.main()
