"""Test the /summon connected-session bridge machine code in isolation."""
import struct
import unittest

from mods.clientside.src import summon_unlock_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                   UC_X86_REG_R9, UC_X86_REG_RDI, UC_X86_REG_RBX,
                                   UC_X86_REG_RSI, UC_X86_REG_R15,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP)
except ImportError:
    Uc = None


class SummonBridgeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stub_fits_the_rdata_padding_and_relative_jumps_round_trip(self):
        stub = bridge.make_stub()
        self.assertLessEqual(len(stub), 0x1F0)
        for _pos, disp_at, target in bridge.FIXUPS:
            opcode = stub[disp_at - 1]
            self.assertIn(opcode, (0xE8, 0xE9))
            got = bridge.STUB_ADDRESS + disp_at + 4 + struct.unpack_from("<i", stub, disp_at)[0]
            self.assertEqual(got, target)

    def test_dot_stub_fits_the_rdata_padding_and_relative_jumps_round_trip(self):
        stub = bridge.make_dot_stub()
        self.assertEqual(bridge.DOT_STUB_ADDRESS, bridge.STUB_ADDRESS + 0x40)
        self.assertLessEqual(bridge.DOT_STUB_OFFSET + len(stub), 0x1F0)
        for pos, disp_at, target in bridge.DOT_FIXUPS:
            self.assertIn(stub[pos], (0xE8, 0xE9, 0x4C))
            got = bridge.DOT_STUB_ADDRESS + disp_at + 4 + struct.unpack_from("<i", stub, disp_at)[0]
            self.assertEqual(got, target)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class SummonBridgeCodeTests(unittest.TestCase):
    def run_stub(self, command, token_count=4):
        stub = bridge.STUB_ADDRESS
        client, stack = 0x30000000, 0x40001000
        strings, tokens = 0x50000000, 0x50001000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (0x140065000, 0xC000),
                              (client, 0x10000), (stack - 0x1000, 0x4000),
                              (strings, 0x2000),
                              (bridge.SUMMON_SYNC_HELPER & ~0xfff, 0x2000),
                              (bridge.SEND & ~0xfff, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(stub, bridge.make_stub(stub))
        machine.mem_write(bridge.SUMMON_SYNC_HELPER,
                          bridge.make_sync_helper(bridge.SUMMON_SYNC_HELPER))
        machine.mem_write(strings, command)
        tokens_data = [(strings, len(command))]
        # The remaining slices only need distinct pointers and lengths; the
        # bridge forwards the array verbatim to the handler.
        for index in range(1, token_count):
            ptr = strings + 0x100 * index
            machine.mem_write(ptr, b"arg%d" % index)
            tokens_data.append((ptr, 4))
        machine.mem_write(tokens, b"".join(struct.pack("<QQ", *pair) for pair in tokens_data))
        machine.mem_write(stack + 0x188, struct.pack("<Q", tokens))
        machine.reg_write(UC_X86_REG_RDI, strings)
        machine.reg_write(UC_X86_REG_RBX, len(command))
        machine.reg_write(UC_X86_REG_RSI, client)
        machine.reg_write(UC_X86_REG_R15, token_count)
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"calls": [], "sends": []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.SEND:
                event = uc.reg_read(UC_X86_REG_RDX)
                observed["sends"].append((uc.reg_read(UC_X86_REG_RCX),
                                          bytes(uc.mem_read(event, 16))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == 0x1400651D0:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                argc = uc.reg_read(UC_X86_REG_R8)
                got = []
                for index in range(argc):
                    ptr, length = struct.unpack("<QQ", bytes(uc.mem_read(rdx + index * 16, 16)))
                    got.append(bytes(uc.mem_read(ptr, length)))
                observed["calls"].append((uc.reg_read(UC_X86_REG_RCX), argc,
                                          uc.reg_read(UC_X86_REG_R9), got))
                # Return from the handler to the bridge's continuation.
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (0x14006C761, 0x140069A01):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=400)
        self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)
        return observed

    def test_summon_calls_the_local_handler_with_the_argument_slices(self):
        result = self.run_stub(b"/summon")
        self.assertEqual(result["end"], 0x14006C761)
        self.assertEqual(result["sends"], [
            (0x30000680, struct.pack("<QQ", 0x48, bridge.SUMMON_SYNC_NONCE))])
        self.assertEqual(len(result["calls"]), 1)
        client, argc, r9, tokens = result["calls"][0]
        self.assertEqual(client, 0x30000000)
        self.assertEqual(argc, 3)
        self.assertEqual(r9, 0)
        self.assertEqual(tokens, [b"arg1", b"arg2", b"arg3"])

    def test_other_length_seven_commands_keep_the_unavailable_arm(self):
        for command in (b"/friend", b"/unmute", b"/friends", b"/summo"):
            with self.subTest(command=command):
                result = self.run_stub(command)
                self.assertEqual(result, {"calls": [], "sends": [],
                                          "end": 0x140069A01})


MOB_NAMES = (
    "pig skeleton red_skeleton goblin mage trader frog snowman sneak sneak_chest "
    "sneak_stone sneak_bomb sneak_greenshell sneak_redshell jelly fire_jelly "
    "water_jelly gold_jelly ghost lava_monster skull fire_bat bat pot_snapper "
    "snapper potling angler angler_pup flying_fish peeper bounder thornback "
    "spiderling gazer lurker item"
).split()


@unittest.skipIf(Uc is None, "unicorn package not installed")
class DotSummonBridgeCodeTests(unittest.TestCase):
    def run_stub(self, text):
        stub = bridge.DOT_STUB_ADDRESS
        client, stack, input_ptr = 0x30000000, 0x40001000, 0x50000000
        strings, table = 0x50002000, 0x141F36000
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xfff, 0x2000), (0x140065000, 0xC000),
                              (0x140DEE000, 0x2000), (0x140038000, 0x2000),
                              (0x14003E000, 0x2000), (client, 0x10000),
                              (stack - 0x1000, 0x4000), (input_ptr, 0x4000),
                              (table, 0x2000),
                              (bridge.SUMMON_SYNC_HELPER & ~0xfff, 0x2000),
                              (bridge.SEND & ~0xfff, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(stub, bridge.make_dot_stub(stub))
        machine.mem_write(bridge.SUMMON_SYNC_HELPER,
                          bridge.make_sync_helper(bridge.SUMMON_SYNC_HELPER))
        machine.mem_write(input_ptr, text)
        entries = []
        for index, name in enumerate(MOB_NAMES):
            ptr = strings + index * 32
            machine.mem_write(ptr, name.encode())
            entries.append(struct.pack("<QQ", ptr, len(name)))
        machine.mem_write(table + 0x6B0, b"".join(entries))
        machine.mem_write(stack + 0x68, struct.pack("<Q", client))
        machine.reg_write(UC_X86_REG_RBX, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"summon": [], "fallback": 0, "end": None, "sends": []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.SEND:
                event = uc.reg_read(UC_X86_REG_RDX)
                observed["sends"].append((uc.reg_read(UC_X86_REG_RCX),
                                          bytes(uc.mem_read(event, 16))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == 0x1400651D0:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                argc = uc.reg_read(UC_X86_REG_R8)
                got = []
                for index in range(argc):
                    ptr, length = struct.unpack("<QQ", bytes(uc.mem_read(rdx + index * 16, 16)))
                    got.append(bytes(uc.mem_read(ptr, length)))
                observed["summon"].append((uc.reg_read(UC_X86_REG_RCX), argc, got))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == 0x140DEEFD0:
                observed["fallback"] += 1
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (0x140038E3D, 0x14003E75F):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=4000)
        self.assertEqual(machine.reg_read(UC_X86_REG_RSP), stack)
        return observed

    def test_dot_s_mob_names_call_the_local_summon_handler(self):
        cases = {
            b".s pig": [b"pig"],
            b".S Fire_Jelly": [b"Fire_Jelly"],
            b".s jelly": [b"jelly"],
            b".s skeleton 1 2 3": [b"skeleton", b"1", b"2", b"3"],
            b".s\tghost\tgreen": [b"ghost", b"green"],
            b".s": [],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], 0x14003E75F)
                self.assertEqual(result["fallback"], 0)
                self.assertEqual(len(result["summon"]), 1)
                self.assertEqual(result["sends"], [
                    (0x30000680, struct.pack("<QQ", 0x48, bridge.SUMMON_SYNC_NONCE))])
                client, argc, tokens = result["summon"][0]
                self.assertEqual(client, 0x30000000)
                self.assertEqual(argc, len(expected))
                self.assertEqual(tokens, expected)

    def test_dot_s_numeric_mob_ids_call_the_local_summon_handler(self):
        cases = {
            b".s 0": [b"sneak_bomb"],
            b".s 3 1 2 3": [b"sneak_greenshell", b"1", b"2", b"3"],
            b".s 8": [b"sneak"],
            b".s 25": [b"bat"],
            b".s 26": [b"pig"],
            b".s 27": [b"skeleton"],
            b".s 32": [b"frog"],
            b".s 33": [b"snowman"],
            b".s 34": [b"sneak_chest"],
            b".s 99": [b"99"],
            b".s 1234": [b"1234"],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], 0x14003E75F)
                self.assertEqual(result["fallback"], 0)
                self.assertEqual(len(result["summon"]), 1)
                client, argc, tokens = result["summon"][0]
                self.assertEqual(client, 0x30000000)
                self.assertEqual(argc, len(expected))
                self.assertEqual(tokens, expected)

    def test_dot_s_item_specs_and_other_chat_keep_the_original_path(self):
        for text in (b"", b"hello", b".tp 1 2 3", b".sx pig", b".s item 256 2",
                     b".s 212:34 3", b".s Stone 3", b".s unknown_mob"):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], 0x140038E3D)
                self.assertEqual(result["fallback"], 1)
                self.assertEqual(result["summon"], [])
                self.assertEqual(result["sends"], [])


if __name__ == "__main__":
    unittest.main()
