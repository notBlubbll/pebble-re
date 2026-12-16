"""Offline tests for the `.godmode`/`.god` toggle and damage-immunity hook (1207)."""
import struct
import unittest

from mods.clientside.src import god_mode_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_R13,
                                   UC_X86_REG_R14, UC_X86_REG_R15, UC_X86_REG_RCX,
                                   UC_X86_REG_RDX, UC_X86_REG_R8)
except ImportError:
    Uc = None

MSG_ON = b"\xc2\xa7aGod mode enabled."
MSG_OFF = b"\xc2\xa7cGod mode disabled."
MSG_HEAL = b"\xc2\xa7aHealed."


class GodModeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stub_fits_the_data_padding_and_relative_jumps_round_trip(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x141F182A0)
        self.assertLessEqual(len(bridge.make_stub()), 0x160)
        self.assertEqual(len(bridge.make_stub()), len(bridge.STUB))
        self.assertEqual(bridge.make_stub()[:0x8E], bridge.STUB[:0x8E])
        self.assertEqual(bridge.make_stub()[0x8E:0x8E + len(bridge.REALM_CHECK)],
                         bridge.REALM_CHECK)
        self.assertLessEqual(0x8E + len(bridge.REALM_CHECK), 0x110)
        for pos, disp_at, target in bridge.FIXUPS:
            opcode = bridge.STUB[pos]
            self.assertIn(opcode, (0xE8, 0xE9))
            got = (bridge.STUB_ADDRESS + disp_at + 4
                   + struct.unpack_from("<i", bridge.STUB, disp_at)[0])
            self.assertEqual(got, target)

    def test_hook_jumps_land_on_the_expected_stub_entries(self):
        chat = bridge.make_chat_jump()
        self.assertEqual(len(chat), len(bridge.CHAT_ORIGINAL))
        self.assertEqual(chat[0], 0xE9)
        self.assertEqual(bridge.CHAT_HOOK + 5 + struct.unpack("<i", chat[1:])[0],
                         bridge.STUB_ADDRESS)
        damage = bridge.make_damage_jump()
        self.assertEqual(len(damage), len(bridge.DAMAGE_ORIGINAL))
        self.assertEqual(damage[0], 0xE9)
        self.assertEqual(damage[5], 0x90)
        self.assertEqual(bridge.DAMAGE_HOOK + 5 + struct.unpack("<i", damage[1:5])[0],
                         bridge.STUB_ADDRESS + bridge.DAMAGE_OFFSET)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class GodModeCodeTests(unittest.TestCase):
    def _machine(self):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((bridge.STUB_ADDRESS & ~0xfff, 0x2000),
                              (0x30000000, 0x10000),
                              (0x40000000, 0x4000),
                              (0x50000000, 0x1000),
                              (0x60000000, 0x1000),
                              (0x140038000, 0x2000),
                              (0x14003E000, 0x2000),
                              (0x1400C6000, 0x2000),
                              (0x1401FE000, 0x2000),
                              (0x14021C000, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub())
        return machine

    def _run_chat(self, text, flag=0, health=5, max_health=28):
        machine = self._machine()
        stub = bridge.STUB_ADDRESS
        client = 0x30000000
        input_ptr, stack = 0x50000000, 0x40001000
        machine.mem_write(input_ptr, text)
        machine.mem_write(stub + bridge.FLAG_OFFSET, bytes([flag]))
        machine.mem_write(client + 0xE67C, struct.pack("<i", health))
        machine.mem_write(stack + 0x68, struct.pack("<Q", client))
        machine.reg_write(UC_X86_REG_RBX, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": [], "end": None, "max_health_calls": []}

        def on_instruction(uc, address, size, userdata):
            if address == 0x14021C670:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == 0x1400C61D0:
                observed["max_health_calls"].append(uc.reg_read(UC_X86_REG_RCX))
                uc.reg_write(UC_X86_REG_RAX, max_health)
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (0x14003E75F, 0x140038E32, 0x140038E29):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=2000)
        observed["flag"] = bytes(machine.mem_read(stub + bridge.FLAG_OFFSET, 1))[0]
        observed["health"] = struct.unpack(
            "<i", bytes(machine.mem_read(client + 0xE67C, 4)))[0]
        return observed

    def test_godmode_and_god_alias_toggle_and_consume_the_chat_line(self):
        base = {"max_health_calls": [], "health": 5}
        for text in (b".godmode", b"/godmode", b"/GODMODE", b".GODMODE",
                     b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   "):
            with self.subTest(text=text):
                on = self._run_chat(text)
                self.assertEqual(on, dict(base, prints=[MSG_ON],
                                          end=0x14003E75F, flag=1))
        for text in (b".godmode", b"/GODMODE", b".god", b"/god"):
            with self.subTest(text=text, flag=1):
                off = self._run_chat(text, flag=1)
                self.assertEqual(off, dict(base, prints=[MSG_OFF],
                                           end=0x14003E75F, flag=0))

    def test_dot_heal_sets_max_health_and_consumes_the_chat_line(self):
        base = {"prints": [MSG_HEAL], "end": 0x14003E75F, "flag": 0,
                "max_health_calls": [0x30000000], "health": 28}
        for text in (b".heal", b"/heal", b".HEAL", b".heal now"):
            with self.subTest(text=text):
                self.assertEqual(self._run_chat(text, health=5), base)

    def test_other_chat_keeps_the_original_path(self):
        cases = {
            b"hello": 0x140038E29,
            b".godfoo": 0x140038E29,
            b".godmod": 0x140038E29,
            b".godmodex": 0x140038E29,
            b".godmodefoo": 0x140038E29,
            b".healx": 0x140038E29,
            b".tp 1 2 3": 0x140038E29,
            b"": 0x140038E32,
        }
        base = {"prints": [], "flag": 0, "max_health_calls": [], "health": 5}
        for text, end in cases.items():
            with self.subTest(text=text):
                result = self._run_chat(text)
                self.assertEqual(result, dict(base, end=end))

    def _run_damage(self, flag, realm=0):
        machine = self._machine()
        entry = bridge.STUB_ADDRESS + bridge.DAMAGE_OFFSET
        stack, ret_target = 0x40001000, 0x60000000
        client = 0x30000000
        machine.mem_write(bridge.STUB_ADDRESS + bridge.FLAG_OFFSET, bytes([flag]))
        machine.mem_write(client + bridge.REALM_OFFSET, struct.pack("<i", realm))
        machine.mem_write(stack, struct.pack("<Q", ret_target))
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_RCX, client)
        machine.reg_write(UC_X86_REG_R15, 0x11111111)
        machine.reg_write(UC_X86_REG_R14, 0x22222222)
        machine.reg_write(UC_X86_REG_R13, 0x33333333)
        observed = {"end": None}

        def on_instruction(uc, address, size, userdata):
            if address in (0x1401FE486, ret_target):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(entry, 0, count=100)
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        observed["stack"] = [struct.unpack("<Q", bytes(machine.mem_read(stack - 8 * i, 8)))[0]
                             for i in (0, 1, 2, 3)]
        return observed

    def test_damage_hook_returns_early_when_enabled_and_replays_prologue_otherwise(self):
        off = self._run_damage(0)
        self.assertEqual(off["end"], bridge.DAMAGE_RESUME)
        self.assertEqual(off["rsp"], 0x40001000 - 24)
        # [stack] is the return address; the pushes land below it.
        self.assertEqual(off["stack"], [0x60000000, 0x11111111, 0x22222222, 0x33333333])
        on = self._run_damage(1)
        self.assertEqual(on["end"], 0x60000000)
        self.assertEqual(on["rsp"], 0x40001000 + 8)
        self.assertEqual(on["stack"][0], 0x60000000)

    def test_hall_realm_is_always_damage_immune_and_other_realms_use_the_flag(self):
        for flag in (0, 1):
            with self.subTest(flag=flag, realm=1):
                hall = self._run_damage(flag, realm=1)
                self.assertEqual(hall["end"], 0x60000000)
                self.assertEqual(hall["rsp"], 0x40001000 + 8)
        home = self._run_damage(0, realm=0)
        self.assertEqual(home["end"], bridge.DAMAGE_RESUME)
        self.assertEqual(home["rsp"], 0x40001000 - 24)


if __name__ == "__main__":
    unittest.main()
