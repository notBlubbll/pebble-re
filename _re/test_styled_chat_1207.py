import struct
import unittest

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_R12, UC_X86_REG_R14,
    UC_X86_REG_RSP,
)

from mods.clientside.src import styled_chat_1207 as bridge


class StyledChatStubTests(unittest.TestCase):
    def test_stub_fits_rdata_cave(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x14262DF00)
        self.assertEqual(len(bridge.STUB), 544)
        self.assertEqual(bridge.STUB_ADDRESS + len(bridge.STUB), 0x14262E120)
        self.assertEqual(bridge.STUB_EXTRA_ADDRESS, 0x14262E2F0)
        self.assertEqual(len(bridge._STUB_EXTRA), 258)
        self.assertLessEqual(bridge.STUB_EXTRA_ADDRESS + len(bridge._STUB_EXTRA),
                             0x14262E440)
        self.assertEqual(bridge.GRADIENT_CAVE_ADDRESS, 0x14278ED7F)
        self.assertEqual(len(bridge.GRADIENT_CODE), 697)
        self.assertEqual(bridge.GRADIENT_CAVE_ADDRESS + len(bridge.GRADIENT_CODE),
                         0x14278F038)
        self.assertEqual(sorted(bridge.GRADIENT_PALETTES), [2, 3, 4, 5, 6])

    def _run(self, text_bytes, style):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for base, size in ((0x142620000, 0x20000),
                           (0x14031E000, 0x2000),
                           (0x141777000, 0x2000),
                           (0x30000000, 0x10000),
                           (0x50000000, 0x20000)):
            machine.mem_map(base, size)
        machine.mem_write(bridge.STUB_ADDRESS, bridge.STUB)
        machine.mem_write(bridge.STUB_EXTRA_ADDRESS, bridge._STUB_EXTRA)
        machine.mem_write(bridge.ALLOC, b"\xc3")
        machine.mem_write(bridge.DEALLOC, b"\xc3")
        machine.mem_write(bridge.RESUME, b"\xc3")
        client = 0x50000000
        chat = 0x30001000
        machine.mem_write(client + 0x13850, struct.pack("<Q", chat))
        machine.mem_write(client + 0x13848, struct.pack("<Q", 4))
        machine.mem_write(client + 0x13858, struct.pack("<Q", 0))
        old_text = 0x30002000
        old_name = 0x30002100
        machine.mem_write(old_text, text_bytes)
        machine.mem_write(old_name, b"oldname")
        machine.mem_write(chat, struct.pack("<QQQ", len(text_bytes), old_text,
                                            len(text_bytes)))
        machine.mem_write(chat + 0x18, struct.pack("<QQQ", 7, old_name, 7))
        machine.mem_write(chat + 0x38, bytes([0, style, 0]))
        heap = [0x50004000]
        allocs = []

        def on_code(uc, address, _size, _userdata):
            if address == bridge.ALLOC:
                size = uc.reg_read(UC_X86_REG_RCX)
                pointer = heap[0]
                heap[0] += (size + 15) & ~15
                allocs.append(size)
                uc.reg_write(UC_X86_REG_RAX, pointer)
            elif address == bridge.RESUME:
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_code)
        stack = 0x50018000
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_R14, client)
        machine.reg_write(UC_X86_REG_R12, 0)
        machine.emu_start(bridge.STUB_ADDRESS, 0, count=100000)
        self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)
        cap, pointer, length = struct.unpack("<QQQ", machine.mem_read(chat, 24))
        name_cap, name_pointer, name_length = struct.unpack(
            "<QQQ", machine.mem_read(chat + 0x18, 24))
        self.assertEqual(cap, length)
        self.assertEqual(name_cap, name_length)
        text = bytes(machine.mem_read(pointer, length))
        name = bytes(machine.mem_read(name_pointer, name_length))
        selector = bytes(machine.mem_read(chat + 0x38, 3))
        return name, text, selector, allocs

    def test_own_and_other_lines_keep_yellow_name_prefix(self):
        for style in (1, 0):
            name, text, selector, allocs = self._run(
                "WireGuest \u00bb hello from remote".encode(), style)
            self.assertEqual(name, "\u00a7eWireGuest".encode())
            self.assertEqual(text, "\u00a7eWireGuest\u00a78>> \u00a7fhello from remote".encode())
            self.assertEqual(selector, bytes([1, style, 0]))
            self.assertEqual(allocs, [len("\u00a7eWireGuest".encode()),
                                      len(text)])

    def test_pebble_style_keeps_from_name_plain_for_gradient(self):
        raw = "CHEATS \u00bb unknown cheat command: .s".encode()
        name, text, selector, allocs = self._run(raw, 2)
        self.assertEqual(name, b"CHEATS")
        self.assertEqual(text, b"CHEATS\xc2\xa78>> \xc2\xa7funknown cheat command: .s")
        self.assertEqual(selector, bytes([1, 2, 0]))
        self.assertEqual(allocs, [len(b"CHEATS"), len(text)])

    def test_pebble_style_short_name_allocates_exactly(self):
        name, text, selector, allocs = self._run("A \u00bb x".encode(), 2)
        self.assertEqual(name, b"A")
        self.assertEqual(text, b"A\xc2\xa78>> \xc2\xa7fx")
        self.assertEqual(selector, bytes([1, 2, 0]))
        self.assertEqual(allocs, [1, len(text)])

    def test_pebble_style_empty_text_is_clean_gradient_line(self):
        raw = "Enjoy your time here :) \u00bb ".encode()
        name, text, selector, allocs = self._run(raw, 2)
        expected = "Enjoy your time here :)".encode()
        self.assertEqual(name, expected)
        self.assertEqual(text, expected)
        self.assertEqual(selector, bytes([1, 2, 0xff]))
        self.assertEqual(allocs, [len(expected), len(expected)])

    def test_gradient_sentinel_selects_palette_and_is_stripped(self):
        name, text, selector, allocs = self._run(
            "\ue0003BlueGuest \u00bb hello".encode(), 2)
        self.assertEqual(name, b"BlueGuest")
        self.assertEqual(text, b"BlueGuest\xc2\xa78>> \xc2\xa7fhello")
        self.assertEqual(selector, bytes([1, 3, 0]))
        self.assertEqual(allocs, [len(b"BlueGuest"), len(text)])

    def test_gradient_sentinel_empty_text_keeps_palette_and_clean_line(self):
        name, text, selector, allocs = self._run(
            "\ue0004Enjoy your time here :) \u00bb ".encode(), 2)
        expected = "Enjoy your time here :)".encode()
        self.assertEqual(name, expected)
        self.assertEqual(text, expected)
        self.assertEqual(selector, bytes([1, 4, 0xff]))
        self.assertEqual(allocs, [len(expected), len(expected)])

    def test_plain_and_gold_still_get_yellow_prefix(self):
        for style in (0, 1):
            name, text, selector, allocs = self._run(
                "WireGuest \u00bb hi".encode(), style)
            self.assertEqual(name, b"\xc2\xa7eWireGuest")
            self.assertEqual(text, b"\xc2\xa7eWireGuest\xc2\xa78>> \xc2\xa7fhi")
            self.assertEqual(selector, bytes([1, style, 0]))


if __name__ == "__main__":
    unittest.main()
