import struct
import unittest

from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_R8, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_RSP

from mods.clientside.src import online_list_style_1207 as bridge


class OnlineListStyleTests(unittest.TestCase):
    def test_layout_and_patches(self):
        self.assertEqual(bridge.WRAPPER_VA, 0x1422A3F70)
        self.assertEqual(len(bridge.WRAPPER), 98)
        self.assertLessEqual(bridge.WRAPPER_VA + len(bridge.WRAPPER),
                             0x1422A3F70 + 0x90)
        self.assertEqual(bridge.make_call_patch(), bytes.fromhex("e8165d1f02"))
        self.assertEqual(bridge.MAIN_COLOR_PATCH, bytes.fromhex("8b1dd68bb40190"))
        self.assertEqual(bridge.SHADOW_COLOR_PATCH, bytes.fromhex("448b3d648bb401"))
        self.assertEqual(bridge.make_globals_patch(), bytes.fromhex("ffffffff3f3f3fff"))
        self.assertEqual(bridge.DONATOR_ORANGE, 0xFF008CFF)
        self.assertEqual(bridge.DONATOR_SHADOW, 0xFF00233F)

    def _run(self, style):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for base, size in ((0x1422A3000, 0x2000),
                           (0x1400A0000, 0x10000),
                           (0x1407F0000, 0x4000),
                           (0x142330000, 0x20000),
                           (0x50000000, 0x20000)):
            machine.mem_map(base, size)
        machine.mem_write(bridge.WRAPPER_VA, bridge.WRAPPER)
        machine.mem_write(bridge.GLOBALS_VA, bridge.make_globals_patch())
        machine.mem_write(bridge.NAME_STYLE_VA, b"\xc3")
        caller_rsp = 0x50010000
        return_address = 0x1400AE25A
        machine.mem_write(caller_rsp + 0x20, struct.pack("<f", 12.5))
        machine.mem_write(caller_rsp + 0x28, b"\xff")
        machine.mem_write(caller_rsp + 0x30, bytes([style]))
        machine.mem_write(caller_rsp + 0x38, struct.pack("<I", 0x11223344))
        wrapper_rsp = caller_rsp - 8
        machine.mem_write(wrapper_rsp, struct.pack("<Q", return_address))
        machine.reg_write(UC_X86_REG_RSP, wrapper_rsp)
        machine.reg_write(UC_X86_REG_RCX, 0x50000000)
        machine.reg_write(UC_X86_REG_RDX, 0x50001000)
        machine.reg_write(UC_X86_REG_R8, 5)
        seen = []

        def on_code(uc, address, _size, _userdata):
            if address == bridge.NAME_STYLE_VA:
                esp = uc.reg_read(UC_X86_REG_RSP)
                self.assertEqual(esp % 16, 8)  # Windows x64 callee alignment
                seen.append((
                    struct.unpack("<f", uc.mem_read(esp + 0x28, 4))[0],
                    bytes(uc.mem_read(esp + 0x30, 1))[0],
                    bytes(uc.mem_read(esp + 0x38, 1))[0],
                    struct.unpack("<I", uc.mem_read(esp + 0x40, 4))[0],
                    struct.unpack("<I", uc.mem_read(bridge.MAIN_GLOBAL_VA, 4))[0],
                    struct.unpack("<I", uc.mem_read(bridge.SHADOW_GLOBAL_VA, 4))[0],
                ))
            elif address == return_address:
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_code)
        machine.emu_start(bridge.WRAPPER_VA, 0, count=10000)
        self.assertEqual(machine.reg_read(UC_X86_REG_RSP), caller_rsp)
        self.assertEqual(struct.unpack("<II", machine.mem_read(bridge.GLOBALS_VA, 8)),
                         (bridge.MAIN_DEFAULT, bridge.SHADOW_DEFAULT))
        return seen

    def test_pebble_style_draws_plain_path_with_donator_orange(self):
        seen = self._run(2)
        self.assertEqual(len(seen), 1)
        y, alpha, style, arg7, main, shadow = seen[0]
        self.assertEqual(y, 12.5)
        self.assertEqual(alpha, 0xFF)
        self.assertEqual(style, 0)
        self.assertEqual(arg7, 0x11223344)
        self.assertEqual(main, bridge.DONATOR_ORANGE)
        self.assertEqual(shadow, bridge.DONATOR_SHADOW)

    def test_gold_and_plain_styles_pass_through_unchanged(self):
        for style in (1, 0):
            seen = self._run(style)
            self.assertEqual(len(seen), 1)
            y, alpha, got_style, arg7, main, shadow = seen[0]
            self.assertEqual(y, 12.5)
            self.assertEqual(alpha, 0xFF)
            self.assertEqual(got_style, style)
            self.assertEqual(arg7, 0x11223344)
            self.assertEqual(main, bridge.MAIN_DEFAULT)
            self.assertEqual(shadow, bridge.SHADOW_DEFAULT)


if __name__ == "__main__":
    unittest.main()
