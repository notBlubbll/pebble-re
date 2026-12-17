"""Offline tests for the 1602 `.speed 1-5` chat/movement hooks."""
import struct
import unittest

from mods.clientside.src import speed_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RDI, UC_X86_REG_RSI, UC_X86_REG_R15,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RCX,
                                   UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_XMM0)
except ImportError:
    Uc = None

MSG_SPEED = b"\xc2\xa7aSpeed set."


class SpeedValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stub_fits_tls_padding(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x142B66010)
        self.assertLessEqual(len(bridge.make_stub()), 0x1F0)
        self.assertEqual(len(bridge.make_stub()), len(bridge.STUB))
        self.assertEqual(bridge.make_stub(), bridge.STUB)

    def test_hook_jumps_land_on_the_expected_stub_entries(self):
        chat = bridge.make_chat_jump()
        self.assertEqual(len(chat), len(bridge.CHAT_ORIGINAL))
        self.assertEqual(chat[0], 0xE9)
        self.assertEqual(bridge.CHAT_HOOK + 5 + struct.unpack("<i", chat[1:5])[0],
                         bridge.STUB_ADDRESS)
        stat = bridge.make_stat_jump()
        self.assertEqual(len(stat), len(bridge.STAT_ORIGINAL))
        self.assertEqual(stat[0], 0xE9)
        self.assertEqual(bridge.STAT_HOOK + 5 + struct.unpack("<i", stat[1:5])[0],
                         bridge.STUB_ADDRESS + bridge.STAT_HOOK_OFFSET)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class SpeedCodeTests(unittest.TestCase):
    def _machine(self):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((bridge.STUB_ADDRESS & ~0xfff, 0x2000),
                              (0x30000000, 0x20000),
                              (0x40000000, 0x4000),
                              (0x50000000, 0x1000),
                              (bridge.PRINTER & ~0xfff, 0x2000),
                              (bridge.EPILOGUE & ~0xfff, 0x2000),
                              (bridge.SLASH_TARGET & ~0xfff, 0x2000),
                              (bridge.DOT_HOOK & ~0xfff, 0x2000),
                              (bridge.STAT_RESUME & ~0xfff, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub())
        return machine

    def _run_chat(self, text, admin=True):
        machine = self._machine()
        stub = bridge.STUB_ADDRESS
        client, input_ptr, stack = 0x30000000, 0x50000000, 0x40001000
        machine.mem_write(input_ptr, text)
        machine.mem_write(client + bridge.CREATIVE_OFFSET, bytes([1 if admin else 0]))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.reg_write(UC_X86_REG_R15, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": [], "end": None}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.PRINTER:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (bridge.EPILOGUE, bridge.SLASH_TARGET, bridge.DOT_HOOK):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=2000)
        observed["speed"] = struct.unpack(
            "<f", bytes(machine.mem_read(stub + bridge.SPEED_VEC_OFFSET, 4)))[0]
        return observed

    def test_dot_and_slash_speed_set_the_multiplier_and_consume_the_line(self):
        for text, factor in ((b".speed 1", 1.0), (b".speed 5", 5.0),
                             (b"/speed 2", 2.0), (b".SPEED 4", 4.0),
                             (b".speed 3 ", 3.0)):
            with self.subTest(text=text):
                self.assertEqual(self._run_chat(text),
                                 {"prints": [MSG_SPEED], "end": bridge.EPILOGUE,
                                  "speed": factor})

    def test_invalid_speed_and_other_chat_keep_the_original_path(self):
        cases = {
            b"hello": bridge.DOT_HOOK,
            b".speed": bridge.DOT_HOOK,
            b".speed 0": bridge.DOT_HOOK,
            b".speed 6": bridge.DOT_HOOK,
            b".speedx 3": bridge.DOT_HOOK,
            b".speed  3": bridge.DOT_HOOK,
            b"/speed 9": bridge.SLASH_TARGET,
            b"/give 1": bridge.SLASH_TARGET,
        }
        for text, end in cases.items():
            with self.subTest(text=text):
                result = self._run_chat(text)
                self.assertEqual(result, {"prints": [], "end": end, "speed": 1.0})

    def test_non_admin_speed_command_falls_through(self):
        for text, end in ((b".speed 2", bridge.DOT_HOOK),
                          (b"/speed 2", bridge.SLASH_TARGET)):
            with self.subTest(text=text):
                result = self._run_chat(text, admin=False)
                self.assertEqual(result, {"prints": [], "end": end, "speed": 1.0})

    def _run_stat(self, realm, factor=1.0, xmm0=1.0, last_realm=None):
        machine = self._machine()
        stub = bridge.STUB_ADDRESS
        client = 0x30000000
        machine.mem_write(client + bridge.REALM_OFFSET, struct.pack("<I", realm))
        machine.mem_write(client + bridge.SPEED_STAT_OFFSET, struct.pack("<f", 1.0))
        machine.mem_write(stub + bridge.SPEED_VEC_OFFSET, struct.pack("<f", factor))
        if last_realm is not None:
            machine.mem_write(stub + bridge.LAST_REALM_OFFSET,
                              struct.pack("<I", last_realm))
        machine.reg_write(UC_X86_REG_RSI, client)
        machine.reg_write(UC_X86_REG_RSP, 0x40001000)
        machine.reg_write(UC_X86_REG_XMM0,
                          int.from_bytes(struct.pack("<f", xmm0) + b"\0" * 12, "little"))
        observed = {"end": None}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.STAT_RESUME:
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub + bridge.STAT_HOOK_OFFSET, 0, count=100)
        self.assertEqual(observed["end"], bridge.STAT_RESUME)
        stored = struct.unpack(
            "<f", bytes(machine.mem_read(client + bridge.SPEED_STAT_OFFSET, 4)))[0]
        new_factor = struct.unpack(
            "<f", bytes(machine.mem_read(stub + bridge.SPEED_VEC_OFFSET, 4)))[0]
        last = struct.unpack(
            "<I", bytes(machine.mem_read(stub + bridge.LAST_REALM_OFFSET, 4)))[0]
        return stored, new_factor, last

    def test_stat_hook_auto_applies_2x_in_hall_and_restores_1x_outside(self):
        stored, factor, last = self._run_stat(realm=1, factor=1.0, xmm0=1.0,
                                              last_realm=0xFFFFFFFF)
        self.assertAlmostEqual(stored, 2.0, places=5)
        self.assertAlmostEqual(factor, 2.0, places=5)
        self.assertEqual(last, 1)
        stored, factor, last = self._run_stat(realm=0, factor=2.0, xmm0=1.0,
                                              last_realm=1)
        self.assertAlmostEqual(stored, 1.0, places=5)
        self.assertAlmostEqual(factor, 1.0, places=5)
        self.assertEqual(last, 0)

    def test_stat_hook_multiplies_and_keeps_manual_factor_until_realm_change(self):
        stored, factor, last = self._run_stat(realm=1, factor=3.0, xmm0=1.25,
                                              last_realm=1)
        self.assertAlmostEqual(stored, 3.75, places=5)
        self.assertAlmostEqual(factor, 3.0, places=5)
        self.assertEqual(last, 1)
        stored, factor, last = self._run_stat(realm=1, factor=2.0, xmm0=1.0,
                                              last_realm=0)
        self.assertAlmostEqual(stored, 2.0, places=5)
        self.assertAlmostEqual(factor, 2.0, places=5)
        self.assertEqual(last, 1)


if __name__ == "__main__":
    unittest.main()
