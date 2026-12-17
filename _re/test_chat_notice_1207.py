"""Offline tests for the 1602 clientside colored chat-notice injection hook."""
import struct
import unittest

from mods.clientside.src import chat_notice_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_RSP, UC_X86_REG_RIP,
                                   UC_X86_REG_RSI, UC_X86_REG_RDI)
except ImportError:
    Uc = None


class ChatNoticeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stub_fits_reloc_padding_and_hook_jump_round_trips(self):
        stub = bridge.make_stub()
        self.assertLessEqual(len(stub), 0x6C)
        self.assertEqual(bridge.STUB_ADDRESS, 0x142B8E794)
        self.assertEqual(len(bridge.make_hook_jump()), len(bridge.ORIGINAL))
        self.assertEqual(bridge.HOOK + 5 + struct.unpack_from(
            "<i", bridge.make_hook_jump(), 1)[0], bridge.STUB_ADDRESS)

    def test_helper_and_snowman_fit_shared_rdata_cave(self):
        self.assertEqual(len(bridge.make_helper()), len(bridge.HELPER))
        self.assertLessEqual(bridge.HELPER_ADDRESS + len(bridge.make_helper()),
                             bridge.SNOWMAN_HANDLER)
        self.assertLessEqual(bridge.SNOWMAN_HANDLER + len(bridge.make_snowman()),
                             0x14262E620)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class ChatNoticeCodeTests(unittest.TestCase):
    def run_stub(self, message, cap=0x100, realm=1):
        stub = bridge.STUB_ADDRESS
        client, stack = 0x30000000, 0x40001000
        msg = 0x50000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (client, 0x10000),
                              (stack - 0x1000, 0x4000), (msg, 0x1000),
                              (bridge.PRINTER & ~0xfff, 0x2000),
                              (bridge.DEALLOC & ~0xfff, 0x2000),
                              (bridge.NEXT_MESSAGE & ~0xfff, 0x2000),
                              (bridge.RESUME & ~0xfff, 0x2000),
                              (bridge.HELPER_ADDRESS & ~0xfff, 0x2000),
                              (bridge.SNOWMAN_HANDLER & ~0xfff, 0x2000)):
            try:
                machine.mem_map(address, size)
            except Exception:
                pass
        machine.mem_write(stub, bridge.make_stub())
        machine.mem_write(bridge.HELPER_ADDRESS, bridge.make_helper())
        machine.mem_write(bridge.SNOWMAN_HANDLER, bridge.make_snowman())
        machine.mem_write(msg, message)
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.mem_write(client + 0x8570, struct.pack("<I", realm))
        machine.mem_write(stack + 0x258, struct.pack("<Q", cap))  # cap
        machine.mem_write(stack + 0x260, struct.pack("<Q", msg))  # ptr
        machine.mem_write(stack + 0x268, struct.pack("<Q", len(message)))  # len
        machine.mem_write(stack + 0x1C0, struct.pack("<Q", 0x7777))
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_RSI, 0x1111111111111111)
        machine.reg_write(UC_X86_REG_RDI, 0x2222222222222222)
        observed = {"prints": [], "frees": [], "summons": []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.SNOWMAN_HANDLER:
                observed["summons"].append(uc.reg_read(UC_X86_REG_RCX))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.DEALLOC:
                observed["frees"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX),
                                          uc.reg_read(UC_X86_REG_R8)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.PRINTER:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(
                    (uc.reg_read(UC_X86_REG_RCX),
                     bytes(uc.mem_read(rdx, r8))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (bridge.NEXT_MESSAGE, bridge.RESUME):
                observed["end"] = address
                observed["rax"] = uc.reg_read(UC_X86_REG_RAX)
                observed["rsp"] = uc.reg_read(UC_X86_REG_RSP)
                observed["rsi"] = uc.reg_read(UC_X86_REG_RSI)
                observed["rdi"] = uc.reg_read(UC_X86_REG_RDI)
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=200)
        return observed

    def test_marked_message_prints_colored_local_chat_line(self):
        result = self.run_stub(b"\x01\x02" + b"7" + b"Alice joined the world")
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["prints"], [
            (0x30000000, b"\xc2\xa77Alice joined the world")])
        self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])
        self.assertEqual(result["rsp"], 0x40001000)
        self.assertEqual(result["rsi"], 0x1111111111111111)
        self.assertEqual(result["rdi"], 0x2222222222222222)

    def test_green_color_code_is_forwarded(self):
        result = self.run_stub(b"\x01\x02" + b"a" + b"Bob left the world")
        self.assertEqual(result["prints"], [
            (0x30000000, b"\xc2\xa7aBob left the world")])

    def test_unmarked_error_falls_back_to_original_handler(self):
        result = self.run_stub(b"plain error")
        self.assertEqual(result["end"], bridge.RESUME)
        self.assertEqual(result["prints"], [])
        self.assertEqual(result["rax"], 0x7777)
        self.assertEqual(result["rsp"], 0x40001000)

    def test_zero_capacity_string_is_not_freed(self):
        result = self.run_stub(b"\x01\x02" + b"7" + b"Notice", cap=0)
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["frees"], [])

    def test_snowman_marker_calls_local_snowman_handler_in_hall(self):
        result = self.run_stub(b"\x01\x03snowman")
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["prints"], [])
        self.assertEqual(result["summons"], [0x30000000])
        self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])
        self.assertEqual(result["rsp"], 0x40001000)
        self.assertEqual(result["rsi"], 0x1111111111111111)
        self.assertEqual(result["rdi"], 0x2222222222222222)

    def test_snowman_marker_skips_summon_outside_hall(self):
        result = self.run_stub(b"\x01\x03snowman", realm=0)
        self.assertEqual(result["end"], bridge.NEXT_MESSAGE)
        self.assertEqual(result["summons"], [])
        self.assertEqual(result["frees"], [(0x50000000, 0x100, 1)])


if __name__ == "__main__":
    unittest.main()
