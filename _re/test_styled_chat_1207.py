"""Emulation tests for the styled-chat stub on every pinned build (no game run)."""
import struct
import unittest

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_R12, UC_X86_REG_R14,
    UC_X86_REG_RSP,
)

from mods.clientside.src import builds
from mods.clientside.src import styled_chat_1207 as bridge

# Per build: mapped ranges for the emulation, the cave layout the stub is
# assembled for, and the chat Vec field offsets.
CFG = {
    "1602": {
        "regions": ((0x142620000, 0x20000), (0x14031E000, 0x2000),
                    (0x141777000, 0x2000), (0x30000000, 0x10000),
                    (0x50000000, 0x20000)),
        "stub": 0x14262DF00, "stub_end": 0x14262E120,
        "extra": 0x14262E2F0, "extra_end": 0x14262E440,
        "gradient": 0x14278ED7F, "gradient_end": 0x14278F038,
        "vec_cap": 0x13848, "vec_ptr": 0x13850, "vec_len": 0x13858,
        "style_slot": 0x210,
        "style_resume": 0x1407F28F3,
        "roundf": 0x1422A2B28, "palette_resume": 0x1404C0D25,
    },
    "2001": {
        "regions": ((0x142600000, 0x200000), (0x140387000, 0x2000),
                    (0x141AA4000, 0x2000), (0x30000000, 0x10000),
                    (0x50000000, 0x20000)),
        "stub": 0x14270FD60, "stub_end": 0x14270FD60 + 544,
        "extra": 0x142710150, "extra_end": 0x142710150 + 258,
        "gradient": 0x142FBC47F, "gradient_end": 0x142FBC47F + 697,
        "vec_cap": 0x19200, "vec_ptr": 0x19208, "vec_len": 0x19210,
        "style_slot": 0x210,
        "style_resume": 0x140AE5903,
        "roundf": 0x1425E0CB0, "palette_resume": 0x1406A97C5,
    },
    "2103": {
        "regions": ((0x142EC3000, 0x2000), (0x14038E000, 0x2000),
                    (0x141AE7000, 0x2000), (0x30000000, 0x10000),
                    (0x50000000, 0x20000)),
        "stub": 0x142EC3A48, "stub_end": 0x142EC3A48 + 544,
        "extra": 0x142EC3E38, "extra_end": 0x142EC3E38 + 258,
        "gradient": 0x1430213FF, "gradient_end": 0x1430213FF + 697,
        "vec_cap": 0x19108, "vec_ptr": 0x19110, "vec_len": 0x19118,
        "style_slot": 0x1F0,
        "style_resume": 0x140D504B6,
        "roundf": 0x142644528, "palette_resume": 0x1406B22F4,
    },
    "2301": {
        "regions": ((0x142ED5000, 0x2000), (0x14038D000, 0x2000),
                    (0x141AE8000, 0x2000), (0x30000000, 0x10000),
                    (0x50000000, 0x20000)),
        "stub": 0x142ED5350, "stub_end": 0x142ED5350 + 544,
        "extra": 0x142ED5740, "extra_end": 0x142ED5740 + 258,
        "gradient": 0x14300743F, "gradient_end": 0x14300743F + 697,
        "vec_cap": 0x192C0, "vec_ptr": 0x192C8, "vec_len": 0x192D0,
        "style_slot": 0x1F0,
        "style_resume": 0x140C8D306,
        "roundf": 0x1426254F0, "palette_resume": 0x1406B7F64,
    },
    "2801": {
        "regions": ((0x143745000, 0x2000), (0x140434000, 0x2000),
                    (0x14228F000, 0x2000), (0x30000000, 0x10000),
                    (0x50000000, 0x20000)),
        "stub": 0x1437453C8, "stub_end": 0x1437453C8 + 544,
        "extra": 0x1437457B8, "extra_end": 0x1437457B8 + 258,
        "gradient": 0x143895B3F, "gradient_end": 0x143895B3F + 697,
        "vec_cap": 0x1A970, "vec_ptr": 0x1A978, "vec_len": 0x1A980,
        "style_slot": 0x1F0,
        "style_resume": 0x141A366C6,
        "roundf": 0x142DCC070, "palette_resume": 0x14083BA04,
    },
}


class StyledChatStubTests(unittest.TestCase):
    def table(self, build):
        return builds.mod_table(bridge, build)

    def test_allocator_thunks_are_alloc_dealloc_realloc(self):
        # Traced in the 2301 exe: 0x141AE8C60 -> GetProcessHeap + HeapAlloc,
        # 0x141AE8C70 -> GetProcessHeap + HeapFree, 0x141AE8C80 ->
        # GetProcessHeap + HeapReAlloc.  The 2103 triple is 0x141AE7E30/E40/E50
        # (same order).  The stub allocates and frees - it must never call the
        # realloc entry with (size, align) / (ptr, size, align).
        table = self.table("2301")
        self.assertEqual(table.ALLOC, 0x141AE8C60)
        self.assertEqual(table.DEALLOC, 0x141AE8C70)
        # Three distinct thunks, 0x10 apart, alloc < dealloc < realloc.
        triple = (table.ALLOC, table.DEALLOC, 0x141AE8C80)
        self.assertEqual(len(set(triple)), 3)
        self.assertEqual(triple[1] - triple[0], 0x10)
        self.assertEqual(triple[2] - triple[1], 0x10)
        table_2103 = self.table("2103")
        self.assertEqual(table_2103.DEALLOC - table_2103.ALLOC, 0x10)
        table_2801 = self.table("2801")
        self.assertEqual(table_2801.ALLOC, 0x14228F830)
        self.assertEqual(table_2801.DEALLOC, 0x14228F840)
        triple_2801 = (table_2801.ALLOC, table_2801.DEALLOC, 0x14228F850)
        self.assertEqual(len(set(triple_2801)), 3)
        self.assertEqual(triple_2801[1] - triple_2801[0], 0x10)
        self.assertEqual(triple_2801[2] - triple_2801[1], 0x10)

    def test_stub_fits_rdata_cave(self):
        for build, cfg in CFG.items():
            with self.subTest(build=build):
                table = self.table(build)
                self.assertEqual(table.STUB_ADDRESS, cfg["stub"])
                self.assertEqual(len(table.STUB), 544)
                self.assertEqual(table.STUB_ADDRESS + len(table.STUB), cfg["stub_end"])
                self.assertEqual(table.STUB_EXTRA_ADDRESS, cfg["extra"])
                self.assertEqual(len(table._STUB_EXTRA), 258)
                self.assertLessEqual(table.STUB_EXTRA_ADDRESS + len(table._STUB_EXTRA),
                                     cfg["extra_end"])
                self.assertEqual(table.GRADIENT_CAVE_ADDRESS, cfg["gradient"])
                self.assertEqual(len(table.GRADIENT_CODE), 697)
                self.assertEqual(table.GRADIENT_CAVE_ADDRESS + len(table.GRADIENT_CODE),
                                 cfg["gradient_end"])
                self.assertEqual(sorted(bridge.GRADIENT_PALETTES), [2, 3, 4, 5, 6])

    def _run(self, text_bytes, style, build):
        cfg = CFG[build]
        table = self.table(build)
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for base, size in cfg["regions"]:
            machine.mem_map(base, size)
        machine.mem_write(table.STUB_ADDRESS, table.STUB)
        machine.mem_write(table.STUB_EXTRA_ADDRESS, table._STUB_EXTRA)
        machine.mem_write(table.ALLOC, b"\xc3")
        machine.mem_write(table.DEALLOC, b"\xc3")
        machine.mem_write(table.RESUME, b"\xc3")
        client = 0x50000000
        chat = 0x30001000
        machine.mem_write(client + cfg["vec_ptr"], struct.pack("<Q", chat))
        machine.mem_write(client + cfg["vec_cap"], struct.pack("<Q", 4))
        machine.mem_write(client + cfg["vec_len"], struct.pack("<Q", 0))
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
            if address == table.ALLOC:
                size = uc.reg_read(UC_X86_REG_RCX)
                pointer = heap[0]
                heap[0] += (size + 15) & ~15
                allocs.append(size)
                uc.reg_write(UC_X86_REG_RAX, pointer)
            elif address == table.RESUME:
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_code)
        stack = 0x50018000
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_R14, client)
        machine.reg_write(UC_X86_REG_R12, 0)
        machine.emu_start(table.STUB_ADDRESS, 0, count=100000)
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

    def _each(self, text_bytes, style):
        for build in CFG:
            with self.subTest(build=build):
                yield build, self._run(text_bytes, style, build)

    def test_own_and_other_lines_keep_yellow_name_prefix(self):
        for style in (1, 0):
            for build, (name, text, selector, allocs) in self._each(
                    "WireGuest \u00bb hello from remote".encode(), style):
                self.assertEqual(name, "\u00a7eWireGuest".encode(), build)
                self.assertEqual(text, "\u00a7eWireGuest\u00a78>> \u00a7fhello from remote".encode(), build)
                self.assertEqual(selector, bytes([1, style, 0]), build)
                self.assertEqual(allocs, [len("\u00a7eWireGuest".encode()),
                                          len(text)], build)

    def test_pebble_style_keeps_from_name_plain_for_gradient(self):
        raw = "CHEATS \u00bb unknown cheat command: .s".encode()
        for build, (name, text, selector, allocs) in self._each(raw, 2):
            self.assertEqual(name, b"CHEATS", build)
            self.assertEqual(text, b"CHEATS\xc2\xa78>> \xc2\xa7funknown cheat command: .s", build)
            self.assertEqual(selector, bytes([1, 2, 0]), build)
            self.assertEqual(allocs, [len(b"CHEATS"), len(text)], build)

    def test_pebble_style_short_name_allocates_exactly(self):
        for build, (name, text, selector, allocs) in self._each("A \u00bb x".encode(), 2):
            self.assertEqual(name, b"A", build)
            self.assertEqual(text, b"A\xc2\xa78>> \xc2\xa7fx", build)
            self.assertEqual(selector, bytes([1, 2, 0]), build)
            self.assertEqual(allocs, [1, len(text)], build)

    def test_pebble_style_empty_text_is_clean_gradient_line(self):
        raw = "Enjoy your time here :) \u00bb ".encode()
        expected = "Enjoy your time here :)".encode()
        for build, (name, text, selector, allocs) in self._each(raw, 2):
            self.assertEqual(name, expected, build)
            self.assertEqual(text, expected, build)
            self.assertEqual(selector, bytes([1, 2, 0xff]), build)
            self.assertEqual(allocs, [len(expected), len(expected)], build)

    def test_gradient_sentinel_selects_palette_and_is_stripped(self):
        for build, (name, text, selector, allocs) in self._each(
                "\ue0003BlueGuest \u00bb hello".encode(), 2):
            self.assertEqual(name, b"BlueGuest", build)
            self.assertEqual(text, b"BlueGuest\xc2\xa78>> \xc2\xa7fhello", build)
            self.assertEqual(selector, bytes([1, 3, 0]), build)
            self.assertEqual(allocs, [len(b"BlueGuest"), len(text)], build)

    def test_gradient_sentinel_empty_text_keeps_palette_and_clean_line(self):
        for build, (name, text, selector, allocs) in self._each(
                "\ue0004Enjoy your time here :) \u00bb ".encode(), 2):
            expected = "Enjoy your time here :)".encode()
            self.assertEqual(name, expected, build)
            self.assertEqual(text, expected, build)
            self.assertEqual(selector, bytes([1, 4, 0xff]), build)
            self.assertEqual(allocs, [len(expected), len(expected)], build)

    def test_plain_and_gold_still_get_yellow_prefix(self):
        for style in (0, 1):
            for build, (name, text, selector, allocs) in self._each(
                    "WireGuest \u00bb hi".encode(), style):
                self.assertEqual(name, b"\xc2\xa7eWireGuest", build)
                self.assertEqual(text, b"\xc2\xa7eWireGuest\xc2\xa78>> \xc2\xa7fhi", build)
                self.assertEqual(selector, bytes([1, style, 0]), build)

    def test_gradient_style_hook_stores_selector(self):
        for build, cfg in CFG.items():
            with self.subTest(build=build):
                table = self.table(build)
                cave = table.GRADIENT_CAVE_ADDRESS
                resume = cfg["style_resume"]
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                machine.mem_map(cave & ~0xfff, 0x3000)
                machine.mem_map(table.GRADIENT_SELECTOR_ADDRESS & ~0xfff, 0x1000)
                machine.mem_map(resume & ~0xfff, 0x1000)
                machine.mem_write(cave, table.GRADIENT_CODE)
                machine.mem_write(table.GRADIENT_SELECTOR_ADDRESS, b"\x00")
                # The resume page is a landing pad only: a `ret` there keeps
                # the block translatable (a zero page runs off its end).
                machine.mem_write(resume, b"\xc3")
                stack = cave + 0x2000
                machine.reg_write(UC_X86_REG_RSP, stack)
                machine.mem_write(stack + cfg["style_slot"], b"\x05")
                reached = []

                def on_code(uc, address, _size, _user):
                    if address == resume:
                        reached.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, on_code)
                machine.emu_start(cave, 0, count=20)
                self.assertEqual(bytes(machine.mem_read(table.GRADIENT_SELECTOR_ADDRESS, 1)), b"\x05")
                self.assertEqual(reached, [resume])

    def test_gradient_palette_stub_computes_palette_color(self):
        from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_RIP, UC_X86_REG_XMM0
        for build, cfg in CFG.items():
            with self.subTest(build=build):
                table = self.table(build)
                cave = table.GRADIENT_CAVE_ADDRESS
                roundf = cfg["roundf"]
                resume = cfg["palette_resume"]
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                machine.mem_map(cave & ~0xfff, 0x3000)
                machine.mem_map(table.GRADIENT_SELECTOR_ADDRESS & ~0xfff, 0x1000)
                machine.mem_map(roundf & ~0xfff, 0x1000)
                machine.mem_map(resume & ~0xfff, 0x1000)
                machine.mem_write(resume, b"\xc3")   # landing pad, see above
                machine.mem_write(cave, table.GRADIENT_CODE)
                machine.mem_write(table.GRADIENT_SELECTOR_ADDRESS, b"\x03")
                if build == "1602":
                    machine.mem_map(0x142372000, 0x1000)
                    for address, value in ((0x142372530, 1.0), (0x14237253C, 255.0)):
                        machine.mem_write(address, struct.pack("<f", value))
                machine.reg_write(UC_X86_REG_RSP, cave + 0x2000)
                machine.reg_write(UC_X86_REG_XMM0, int.from_bytes(struct.pack("<f", 0.5) + bytes(12), "little"))
                calls = []

                def on_code(uc, address, _size, _user):
                    if address == roundf:
                        raw = uc.reg_read(UC_X86_REG_XMM0).to_bytes(16, "little")
                        value = round(struct.unpack("<f", raw[:4])[0])
                        uc.reg_write(UC_X86_REG_XMM0, int.from_bytes(struct.pack("<f", float(value)) + bytes(12), "little"))
                        calls.append(value)
                        rsp = uc.reg_read(UC_X86_REG_RSP)
                        ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                        uc.reg_write(UC_X86_REG_RIP, ret)
                    elif address == resume:
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, on_code)
                machine.emu_start(cave + 0x41, 0, count=2000)
                # palette 3 (blue->cyan) at t=0.5: b=0xff, g=0xac, r=0x18, a=1
                self.assertEqual(machine.reg_read(UC_X86_REG_EAX) & 0xffffffff, 0xFFAC1801)
                self.assertEqual(calls, [24.0, 172.0, 255.0])

    def test_printer_trampoline_fills_plain_style_and_copies(self):
        """The printer trampoline zeroes entry+0x38..0x3b, then runs the original copy.

        Emulated at the preferred base and shifted by a whole-image delta: the
        trampoline only uses rel32, so ASLR relocation must not change it.
        """
        from unicorn.x86_const import (
            UC_X86_REG_R8, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RIP,
        )
        for build, shift in (("2001", 0), ("2001", 0x10000000),
                             ("2103", 0), ("2103", 0x10000000),
                             ("2301", 0), ("2301", 0x10000000),
                             ("2801", 0), ("2801", 0x10000000)):
            with self.subTest(build=build, shift=hex(shift)):
                table = self.table(build)
                tramp = table.PRINTER_TRAMPOLINE_ADDRESS + shift
                memcpy = table.MEMCPY + shift
                back = table.PRINTER_COPY_HOOK + 5 + shift
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address in (tramp, memcpy, back):
                    machine.mem_map(address & ~0xfff, 0x1000)
                machine.mem_map(0x50017000, 0x2000)
                machine.mem_write(tramp, table.PRINTER_TRAMPOLINE)
                machine.mem_write(memcpy, b"\xc3")
                machine.mem_write(back, b"\xc3")
                stack = 0x50018000
                machine.mem_write(stack + 0x78, b"\xde" * 8)
                machine.reg_write(UC_X86_REG_RSP, stack)
                machine.reg_write(UC_X86_REG_RCX, 0x30001000)
                machine.reg_write(UC_X86_REG_RDX, 0xDEAD)
                machine.reg_write(UC_X86_REG_R8, 0xBEEF)
                reached = []

                def on_code(uc, address, _size, _user):
                    if address == back:
                        reached.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, on_code)
                machine.emu_start(tramp, 0, count=100)
                self.assertEqual(reached, [back])
                self.assertEqual(struct.unpack("<I", machine.mem_read(stack + 0x78, 4))[0],
                                 0x00FF0000)
                self.assertEqual(bytes(machine.mem_read(stack + 0x7C, 4)), b"\xde" * 4)
                self.assertEqual(machine.reg_read(UC_X86_REG_RDX), stack + 0x40)
                self.assertEqual(machine.reg_read(UC_X86_REG_R8) & 0xFFFFFFFF, 0xB8)
                self.assertEqual(machine.reg_read(UC_X86_REG_RCX), 0x30001000)

    def test_name_limit_patches_use_each_builds_sites_and_displacements(self):
        expected = {
            "2301": [(0x1403DCED9, 0x810), (0x1403DD15B, 0x810),
                     (0x1403DD418, 0x810), (0x1403DD9F9, 0x420)],
            "2801": [(0x140484BD3, 0x940), (0x140484983, 0x940),
                     (0x14048501D, 0x940), (0x140485D4A, 0x3D00)],
        }
        for build, rows in expected.items():
            table = self.table(build)
            patches = table.NAME_LIMIT_PATCHES
            self.assertEqual(len(patches), len(rows), build)
            for (want_va, want_disp), (got_va, original, patch) in zip(rows, patches):
                self.assertEqual(got_va, want_va, build)
                self.assertEqual(original,
                                 b"\x48\xc7\x84\x24" + struct.pack("<I", want_disp)
                                 + struct.pack("<I", 0x18), build)
                self.assertEqual(patch,
                                 original[:8] + struct.pack("<I", 0x40), build)

    def test_2801_color_parse_patch_is_the_two_byte_utf8_path(self):
        # 2301 NOPed a `74 16 je`; 2801 has the flag test per UTF-8 length and
        # U+00A7 (C2 A7) reaches the 2-byte path: `75 18 jne` -> `eb 18 jmp`.
        table = self.table("2801")
        self.assertEqual(table.COLOR_PARSE_VA, 0x14216BDA6)
        self.assertEqual(table.COLOR_PARSE_ORIGINAL, bytes.fromhex("7518"))
        self.assertEqual(table.COLOR_PARSE_PATCH, bytes.fromhex("eb18"))
        self.assertEqual(len(table.COLOR_PARSE_ORIGINAL),
                         len(table.COLOR_PARSE_PATCH))
        self.assertEqual(self.table("2301").COLOR_PARSE_ORIGINAL,
                         bytes.fromhex("7416"))
        self.assertEqual(self.table("2301").COLOR_PARSE_PATCH,
                         b"\x90\x90")


if __name__ == "__main__":
    unittest.main()
