"""Offline tests for the `/` custom-command prefix hook (1207)."""
import struct
import unittest

from mods.clientside.src import slash_prefix_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RCX,
                                   UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RSI)
except ImportError:
    Uc = None

MSG_SPAWN = b"\xc2\xa7aRespawned."
MSG_GOLD = b"\xc2\xa7aGold set."


class SlashPrefixValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stubs_fit_the_section_padding(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x1426D8E64)
        self.assertEqual(bridge.SPAWN_STUB_ADDRESS, 0x1426DF25C)
        self.assertEqual(bridge.GOLD_STUB_ADDRESS, 0x1426DF340)
        self.assertEqual(bridge.CLEAR_STUB_ADDRESS, 0x1426DF3A6)
        self.assertEqual(bridge.WE_STUB_ADDRESS, 0x1426EF580)
        self.assertLessEqual(len(bridge.make_stub()), 0x19C)
        self.assertLessEqual(len(bridge.make_spawn_stub()) + len(bridge.make_gold_stub())
                             + len(bridge.make_clear_stub()), 0x1A4)
        self.assertLessEqual(len(bridge.make_we_stub()), 0x80)
        self.assertLessEqual(len(bridge.make_helper()), 0x1B8)
        self.assertEqual(bridge.make_stub(), bridge.STUB)
        self.assertEqual(bridge.make_spawn_stub(), bridge.SPAWN_STUB)
        self.assertEqual(bridge.make_gold_stub(), bridge.GOLD_STUB)
        self.assertEqual(bridge.make_clear_stub(), bridge.CLEAR_STUB)
        self.assertEqual(bridge.make_we_stub(), bridge.WE_STUB)

    def test_hook_jump_lands_on_the_main_stub(self):
        hook = bridge.make_hook_jump()
        self.assertEqual(len(hook), len(bridge.ORIGINAL))
        self.assertEqual(hook[0], 0xE9)
        self.assertEqual(hook[5:], b"\x90" * 3)
        self.assertEqual(bridge.HOOK + 5 + struct.unpack("<i", hook[1:5])[0],
                         bridge.STUB_ADDRESS)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class SlashPrefixCodeTests(unittest.TestCase):
    def _machine(self):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in (
                (0x1426D8000, 0x2000), (0x1426DF000, 0x2000),
                (0x1426EF000, 0x2000),
                (bridge.HELPER_ADDRESS & ~0xFFF, 0x2000),
                (0x30000000, 0x10000), (0x40000000, 0x4000),
                (0x50000000, 0x1000),
                (0x140038000, 0x2000), (0x14003E000, 0x2000),
                (0x140068000, 0x2000), (0x14021C000, 0x2000),
                (0x14022C000, 0x2000),
                (0x140268000, 0x2000), (0x142218000, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub())
        machine.mem_write(bridge.SPAWN_STUB_ADDRESS, bridge.make_spawn_stub())
        machine.mem_write(bridge.GOLD_STUB_ADDRESS, bridge.make_gold_stub())
        machine.mem_write(bridge.CLEAR_STUB_ADDRESS, bridge.make_clear_stub())
        machine.mem_write(bridge.WE_STUB_ADDRESS, bridge.make_we_stub())
        machine.mem_write(bridge.HELPER_ADDRESS, bridge.make_helper())
        machine.mem_write(0x142218338, b"/clearchat\0")
        return machine

    def _run_chat(self, text, spawn=(12.5, 65.0, 34.5), realm=0):
        machine = self._machine()
        client, input_ptr, stack = 0x30000000, 0x50000000, 0x40001000
        machine.mem_write(input_ptr, text)
        machine.mem_write(client + 0xEADC, struct.pack("<fff", *spawn))
        machine.mem_write(client + 0xE628, struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + 0xE634, struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + 0xE640, struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + 0x3BC8, struct.pack("<i", realm))
        machine.mem_write(client + 0x5EC9, b"\x01")
        machine.mem_write(client + 0x70C0, struct.pack("<I", 7))
        machine.mem_write(client + 0x80, b"\xaa" * 0x348)
        machine.mem_write(stack + 0x68, struct.pack("<Q", client))
        machine.mem_write(stack + 0xF8, struct.pack("<Q", len(text)))
        machine.reg_write(UC_X86_REG_RAX, client)
        machine.reg_write(UC_X86_REG_RBX, input_ptr)
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": [], "modes": [], "dispatches": [], "end": None}

        def on_instruction(uc, address, size, userdata):
            if address in (0x140038E17, 0x14003E75F):
                observed["end"] = address
                uc.emu_stop()
            elif address == 0x1400685E0:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["dispatches"].append(
                    (uc.reg_read(UC_X86_REG_RCX), rdx, r8,
                     bytes(uc.mem_read(rdx, r8))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == 0x140268CE0:
                observed["modes"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX) & 0xFF,
                                          uc.reg_read(UC_X86_REG_R8) & 0xFF))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == 0x14021C670:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(bridge.STUB_ADDRESS, 0, count=4000)
        observed["text"] = bytes(machine.mem_read(input_ptr, len(text) + 4))
        observed["rdi"] = machine.reg_read(UC_X86_REG_RDI)
        observed["rbx"] = machine.reg_read(UC_X86_REG_RBX)
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        observed["client"] = client
        observed["stack"] = stack
        observed["input"] = input_ptr
        observed["pos"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0xE628, 12)))
        observed["prev"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0xE634, 12)))
        observed["vel"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0xE640, 12)))
        observed["spawn"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0xEADC, 12)))
        observed["hall_spawn"] = struct.unpack("<fff", bytes(machine.mem_read(
            bridge.HELPER_ADDRESS + bridge.HELPER_HALL_SPAWN_OFFSET, 12)))
        observed["pending"] = struct.unpack("<H", bytes(machine.mem_read(
            bridge.HELPER_ADDRESS + bridge.HELPER_PENDING_OFFSET, 2)))[0]
        observed["spectator_flag"] = bytes(machine.mem_read(client + 0x5EC9, 1))[0]
        observed["cleared_state"] = set(bytes(machine.mem_read(client + 0x80, 0x348)))
        observed["coins"] = struct.unpack(
            "<I", bytes(machine.mem_read(client + 0x70C0, 4)))[0]
        return observed

    def test_single_slash_is_forwarded_to_dot_path(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/speed 2", b".speed 2"), (b"/hub", b".hub"),
                               (b"/home", b".home"),
                               (b"/goto Notch", b".goto Notch"),
                               (b"/dimension astra", b".dimension astra"),
                               (b"/id", b".id"), (b"/s pig", b".s pig"),
                               (b"/godmode", b".godmode"), (b"/god", b".god"),
                               (b"/creative", b".creative"), (b"/", b".")
                               ):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
                self.assertEqual(got["rbx"], got["input"])
                self.assertEqual(got["rsp"], got["stack"])

    def test_double_slash_strips_one_slash_for_vanilla(self):
        for text, expected in ((b"//foo", b"/foo"), (b"//tp 1 2 3", b"/tp 1 2 3"),
                               (b"//setblock 1 2 3 stone", b"/setblock 1 2 3 stone"),
                               (b"//pos10", b"/pos10"), (b"//", b"/")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
                self.assertEqual(got["rbx"], got["input"])

    def test_double_slash_worldedit_commands_go_to_dot_path(self):
        for text, expected in ((b"//pos1", b".pos1"), (b"//pos2", b".pos2"),
                               (b"//POS1", b".POS1"), (b"//set stone", b".set stone"),
                               (b"//SET Oak_Planks", b".SET Oak_Planks"),
                               (b"//set", b".set")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
                self.assertEqual(got["rbx"], got["input"])

    def test_summon_token_is_rewritten_to_dot_s(self):
        for text, expected in ((b"/summon pig", b".s pig"),
                               (b"/SUMMON item 1", b".s item 1"),
                               (b"/summon", b".s")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
        got = self._run_chat(b"/summonize")
        self.assertEqual(got["end"], 0x140038E17)
        self.assertEqual(got["text"][:10], b".summonize")
        self.assertEqual(got["rdi"], 10)

    def test_c_and_s_force_local_mode(self):
        for text, mode in ((b"/c", 1), (b"/C", 1), (b"/s", 0), (b"/S", 0)):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003E75F)
                self.assertEqual(got["modes"], [(got["client"], mode, 0)])
                self.assertEqual(got["spectator_flag"], 0)
                self.assertEqual(got["rsp"], got["stack"])
                self.assertEqual(got["rbx"], got["input"])

    def test_fly_is_left_as_a_slash_command_for_the_stock_handler(self):
        for text in (b"/fly", b"/FLY", b"/Fly"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(text)], text)
                self.assertEqual(got["rdi"], len(text))
                self.assertEqual(got["rbx"], got["input"])

    def test_clearchat_is_left_as_a_vanilla_slash_command(self):
        for text in (b"/clearchat", b"/CLEARCHAT", b"/ClearChat"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(text)], text)
                self.assertEqual(got["rdi"], len(text))
                self.assertEqual(got["rbx"], got["input"])
                self.assertEqual(got["dispatches"], [])

    def test_cc_and_cls_aliases_dispatch_clearchat(self):
        for text in (b"/cc", b"/CC", b"/cls", b"/CLS"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003E75F)
                self.assertEqual(got["dispatches"],
                                 [(got["client"], 0x142218338, 10, b"/clearchat")])
                self.assertEqual(got["rbx"], got["input"])
                self.assertEqual(got["rsp"], got["stack"])

    def test_alias_requires_exact_command(self):
        for text, expected in ((b"/cc extra", b".cc extra"),
                               (b"/cls ", b".cls ")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
                self.assertEqual(got["rbx"], got["input"])
                self.assertEqual(got["dispatches"], [])

    def test_gold_sets_the_client_coins_field(self):
        for text, coins in ((b"/gold 123", 123), (b"/gold 0", 0),
                            (b"/GOLD 250", 250), (b"/gold 999 ", 999)):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003E75F)
                self.assertEqual(got["prints"], [MSG_GOLD])
                self.assertEqual(got["coins"], coins)
                self.assertEqual(got["rsp"], got["stack"])

    def test_spawn_restores_client_spawn_point(self):
        for text in (b"/spawn", b"/SPAWN"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003E75F)
                self.assertEqual(got["prints"], [MSG_SPAWN])
                self.assertEqual(got["pos"], (12.5, 65.0, 34.5))
                self.assertEqual(got["prev"], (12.5, 65.0, 34.5))
                self.assertEqual(got["vel"], (0.0, 0.0, 0.0))
                self.assertEqual(got["spawn"], (12.5, 65.0, 34.5))
                self.assertEqual(got["cleared_state"], {0})
                self.assertEqual(got["rsp"], got["stack"])
                self.assertEqual(got["rbx"], got["input"])

    def test_spawn_uses_configured_hall_spawn_in_the_hall(self):
        expected = struct.unpack("<3f", struct.pack("<3f", *bridge.DEFAULT_HALL_SPAWN))
        got = self._run_chat(b"/spawn", spawn=(12.5, 65.0, 34.5), realm=1)
        self.assertEqual(got["end"], 0x14003E75F)
        self.assertEqual(got["prints"], [MSG_SPAWN])
        self.assertEqual(got["pos"], expected)
        self.assertEqual(got["spawn"], expected)
        self.assertEqual(got["cleared_state"], {0})

    def test_setspawn_and_spawnpoint_update_client_and_hall_spawn(self):
        for text, expected in ((b"/setspawn", b".setspawn"),
                               (b"/SETSPAWN", b".SETSPAWN"),
                               (b"/setSpawn", b".setSpawn"),
                               (b"/spawnpoint", b".spawnpoint"),
                               (b"/SpawnPoint", b".SpawnPoint")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
                self.assertEqual(got["spawn"], (1.0, 2.0, 3.0))
                self.assertEqual(got["hall_spawn"], (1.0, 2.0, 3.0))
                self.assertEqual(got["pos"], (1.0, 2.0, 3.0))

    def test_hub_rewrites_to_dot_hub_and_arms_the_tick_teleport(self):
        for text in (b"/hub", b"/HUB", b"/Hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, spawn=(12.5, 65.0, 34.5), realm=2)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:4], b"." + text[1:])
                self.assertEqual(got["rdi"], 4)
                self.assertEqual(got["pending"], 0xFFFF)
                self.assertEqual(got["spawn"], (12.5, 65.0, 34.5))
                self.assertEqual(got["pos"], (1.0, 2.0, 3.0))

    def test_tick_hook_teleports_pending_hub_when_hall_position_is_overwritten(self):
        expected = struct.unpack("<3f", struct.pack("<3f", *bridge.DEFAULT_HALL_SPAWN))
        for pending, realm, start, should_teleport in (
                (0xFFFF, 1, (67.5, 65.0, 64.5), True),
                (0xFFFF, 2, (67.5, 65.0, 64.5), False),
                (0x0000, 1, (67.5, 65.0, 64.5), False)):
            with self.subTest(pending=pending, realm=realm):
                machine = self._machine()
                client, stack = 0x30000000, 0x40001000
                machine.mem_write(client + 0xE628, struct.pack("<fff", *start))
                machine.mem_write(client + 0xE634, struct.pack("<fff", 4.0, 5.0, 6.0))
                machine.mem_write(client + 0xE640, struct.pack("<fff", 7.0, 8.0, 9.0))
                machine.mem_write(client + 0x3BC8, struct.pack("<i", realm))
                machine.mem_write(client + 0xE2C0, struct.pack("<Q", 0x1122334455667788))
                machine.mem_write(bridge.HELPER_ADDRESS + bridge.HELPER_PENDING_OFFSET,
                                  struct.pack("<H", pending))
                machine.reg_write(UC_X86_REG_RSI, client)
                machine.reg_write(UC_X86_REG_RSP, stack)
                stopped = {"at": None}

                def stop(uc, address, size, userdata):
                    if address == bridge.TICK_RESUME:
                        stopped["at"] = address
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, stop)
                machine.emu_start(bridge.HELPER_ADDRESS + bridge.HELPER_TICK_OFFSET,
                                  0, count=500)
                self.assertEqual(stopped["at"], bridge.TICK_RESUME)
                self.assertEqual(machine.reg_read(UC_X86_REG_RCX), 0x1122334455667788)
                pos = struct.unpack("<fff", bytes(machine.mem_read(client + 0xE628, 12)))
                prev = struct.unpack("<fff", bytes(machine.mem_read(client + 0xE634, 12)))
                vel = struct.unpack("<fff", bytes(machine.mem_read(client + 0xE640, 12)))
                now_pending = struct.unpack("<H", bytes(machine.mem_read(
                    bridge.HELPER_ADDRESS + bridge.HELPER_PENDING_OFFSET, 2)))[0]
                if should_teleport:
                    self.assertEqual(pos, expected)
                    self.assertEqual(prev, expected)
                    self.assertEqual(vel, (0.0, 0.0, 0.0))
                    self.assertEqual(now_pending, 0)
                else:
                    self.assertEqual(pos, start)
                    self.assertEqual(prev, (4.0, 5.0, 6.0))
                    self.assertEqual(vel, (7.0, 8.0, 9.0))
                    self.assertEqual(now_pending, pending)

    def test_other_chat_keeps_the_original_path(self):
        for text in (b"", b"hello", b".god", b".s pig"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x140038E17)
                self.assertEqual(got["text"][:len(text)], text)
                self.assertEqual(got["rdi"], len(text))
                self.assertEqual(got["rbx"], got["input"])


if __name__ == "__main__":
    unittest.main()
