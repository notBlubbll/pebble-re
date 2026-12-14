"""Test the /v bridge's machine code in isolation, never a running client."""
import struct
import unittest

from mods.mitm.commands import v_bridge_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R15, UC_X86_REG_RSI, UC_X86_REG_RSP, UC_X86_REG_RIP
except ImportError:
    Uc = None


class BridgeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected_before_pe_parsing(self):
        with self.assertRaisesRegex(ValueError, 'exact supported'):
            bridge.patch_image(b'not a Pebble executable')

    def test_relative_hook_round_trip(self):
        target = 0x141E802F0
        code = bridge.relative(b'\xe9', bridge.HOOK, target)
        self.assertEqual(bridge.HOOK + len(code) + struct.unpack('<i', code[1:])[0], target)
        self.assertLess(len(bridge.make_stub(target)), 272)


@unittest.skipIf(Uc is None, 'unicorn package not installed')
class BridgeCodeTests(unittest.TestCase):
    def run_stub(self, text, connected=True):
        stub = 0x141E802F0
        client, stack, input_ptr, connection = 0x30000000, 0x40001000, 0x50000000, 0x60000000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (client, 0x10000),
                              (stack - 0x1000, 0x3000), (input_ptr, 0x1000),
                              (bridge.SEND & ~0xfff, 0x1000), (bridge.CONNECTED & ~0xfff, 0x2000),
                              (bridge.DONE & ~0xfff, 0x1000)):
            machine.mem_map(address, size)
        machine.mem_write(stub, bridge.make_stub(stub))
        machine.mem_write(client + 0x39c8, struct.pack('<I', 1 if connected else 0xffffffff))
        machine.mem_write(input_ptr, text)
        machine.reg_write(UC_X86_REG_RSI, client)
        machine.reg_write(UC_X86_REG_R15, connection)
        machine.reg_write(UC_X86_REG_RAX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {'sends': []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.SEND:
                event = uc.reg_read(UC_X86_REG_RDX)
                observed['sends'].append((uc.reg_read(UC_X86_REG_RCX), bytes(uc.mem_read(event, 16))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack('<Q', uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (bridge.CONNECTED, bridge.OFFLINE, bridge.DONE):
                observed['end'] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=100)
        return observed

    def test_v_submits_suspected_ping_and_exits(self):
        for text in (b'/v', b'/V'):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result['end'], bridge.DONE)
                self.assertEqual(result['sends'], [(0x60000000, struct.pack('<QQ', 0x48, bridge.TRIGGER_NONCE))])

    def test_unrelated_and_offline_follow_original_branches(self):
        for text in (b'/r', b'/v more', b'/gm 2', b'hi'):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result, {'sends': [], 'end': bridge.CONNECTED})
        self.assertEqual(self.run_stub(b'/v', connected=False), {'sends': [], 'end': bridge.OFFLINE})


if __name__ == '__main__':
    unittest.main()
