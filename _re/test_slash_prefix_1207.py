"""Offline tests for the 1602 `/` custom-command prefix hook."""
import json
from pathlib import Path
import struct
import unittest

from mods.clientside.src import slash_prefix_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RDI, UC_X86_REG_R15,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RCX,
                                   UC_X86_REG_RDX, UC_X86_REG_R8, UC_X86_REG_RSI,
                                   UC_X86_REG_RBX)
except ImportError:
    Uc = None

MSG_SPAWN = b"\xc2\xa7aRespawned."
MSG_GOLD = b"\xc2\xa7aGold set."
MSG_FLY = b"\xc2\xa7aFlying."
MSG_LAND = b"\xc2\xa77Landed."
MSG_NOCAP = b"\xc2\xa7cYou can't fly here."
MSG_ALREADY = b"\xc2\xa7aAlready in the Hub."
HALL_SPAWN = bridge.DEFAULT_HALL_SPAWN
#: The 2103 native override manifest (the per-build hook tables).
NATIVE_MANIFEST_2103 = (Path(__file__).resolve().parents[1] / "mods" / "native"
                       / "pebble_native" / "manifest" / "slash_prefix-2103.json")


class SlashPrefixValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stubs_fit_the_section_and_tail_budgets(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x142B5E640)
        self.assertEqual(bridge.SPAWN_STUB_ADDRESS, 0x142B6525C)
        self.assertEqual(bridge.GOLD_STUB_ADDRESS, 0x142B65359)
        self.assertEqual(bridge.CLEAR_STUB_ADDRESS, 0x142B8EB00)
        self.assertEqual(bridge.WE_STUB_ADDRESS, 0x142B75580)
        self.assertEqual(bridge.HELPER_ADDRESS, 0x142B8EC60)
        self.assertEqual(bridge.REPLACE_STUB_ADDRESS, 0x142B8EB98)
        self.assertLessEqual(len(bridge.make_stub()), 0x1C0)
        self.assertLessEqual(len(bridge.make_spawn_stub()) + len(bridge.make_gold_stub()), 0x1A4)
        self.assertLessEqual(len(bridge.make_clear_stub()), 0x200)
        self.assertLessEqual(len(bridge.make_we_stub()), 0x80)
        # The //replace router sits in the gap between the clear stub and the
        # helper in the .reloc mapped zero tail.
        self.assertLessEqual(bridge.REPLACE_STUB_ADDRESS + len(bridge.make_replace_stub()),
                             bridge.TRAMPOLINE_ADDRESS)
        self.assertLessEqual(bridge.TRAMPOLINE_ADDRESS + len(bridge.TRAMPOLINE),
                             bridge.HELPER_ADDRESS)
        self.assertEqual(len(bridge.make_replace_jump()), len(bridge.REPLACE_ORIGINAL))
        self.assertEqual(len(bridge.make_helper()), 0x3A0)
        # The /hall token check sits in the gap before the /fly handler.
        self.assertLessEqual(bridge.HALL_CHECK_OFFSET + len(bridge.make_hall_check()),
                             bridge.FLY_ADDRESS - bridge.HELPER_ADDRESS)
        self.assertEqual(bridge.make_stub(), bridge.STUB)
        self.assertEqual(bridge.make_spawn_stub(), bridge.SPAWN_STUB)
        self.assertEqual(bridge.make_gold_stub(), bridge.GOLD_STUB)
        self.assertEqual(bridge.make_clear_stub(), bridge.CLEAR_STUB)
        self.assertEqual(bridge.make_we_stub(), bridge.WE_STUB)

    def test_hook_jumps_land_on_the_expected_entries(self):
        hook = bridge.make_hook_jump()
        self.assertEqual(len(hook), len(bridge.ORIGINAL))
        self.assertEqual(hook[0], 0xE9)
        self.assertEqual(hook[5:], b"\x90" * 3)
        self.assertEqual(bridge.HOOK + 5 + struct.unpack("<i", hook[1:5])[0],
                         bridge.STUB_ADDRESS)
        tick = bridge.make_tick_jump()
        self.assertEqual(len(tick), len(bridge.TICK_ORIGINAL))
        self.assertEqual(tick[0], 0xE9)
        self.assertEqual(tick[5:], b"\x90" * 3)
        self.assertEqual(bridge.TICK_HOOK + 5 + struct.unpack("<i", tick[1:5])[0],
                         bridge.HELPER_ADDRESS + bridge.TICK_OFFSET)

    def test_hub_facing_is_plus_half_pi(self):
        # The client's native Hall spawn faces -pi/2 (0x1f7b780); /hub
        # deliberately turns the player 180 degrees to the old helper's +pi/2.
        self.assertEqual(bridge.HALL_SPAWN_YAW, 1.5707964)
        self.assertEqual(bridge.HALL_SPAWN_PITCH, 0.0)

    def test_helper_embeds_hall_spawn(self):
        helper = bridge.make_helper((11.0, 22.0, 33.0))
        self.assertEqual(struct.unpack_from("<fff", helper, bridge.HALL_SPAWN_OFFSET),
                         (11.0, 22.0, 33.0))

    def test_routing_variants_have_the_same_size(self):
        self.assertEqual(len(bridge.make_stub(bridge.ROUTING_SERVER)),
                         len(bridge.STUB))
        self.assertNotEqual(bridge.make_stub(bridge.ROUTING_SERVER), bridge.STUB)
        self.assertEqual(bridge.make_stub(bridge.ROUTING_LOCAL), bridge.STUB)
        self.assertLessEqual(len(bridge.make_replace_stub(bridge.ROUTING_SERVER)),
                             bridge.HELPER_ADDRESS - bridge.REPLACE_STUB_ADDRESS)

    def test_unknown_routing_is_rejected(self):
        with self.assertRaises(ValueError):
            bridge.make_stub("bogus")
        with self.assertRaises(ValueError):
            bridge.make_replace_stub("bogus")


@unittest.skipIf(Uc is None, "unicorn package not installed")
class SlashPrefixCodeTests(unittest.TestCase):
    def _machine(self, routing="local"):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in (
                (bridge.STUB_ADDRESS & ~0xFFF, 0x2000),
                (bridge.SPAWN_STUB_ADDRESS & ~0xFFF, 0x2000),
                (bridge.WE_STUB_ADDRESS & ~0xFFF, 0x2000),
                (bridge.HELPER_ADDRESS & ~0xFFF, 0x2000),
                (0x30000000, 0x20000), (0x40000000, 0x4000),
                (0x50000000, 0x1000),
                (0x14003F000, 0x2000), (0x140046000, 0x2000),
                (0x14006C000, 0x2000), (0x1402C3000, 0x2000),
                (0x1402D9000, 0x2000), (0x14031E000, 0x2000),
                (0x142511000, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub(routing))
        machine.mem_write(bridge.SPAWN_STUB_ADDRESS, bridge.make_spawn_stub())
        machine.mem_write(bridge.GOLD_STUB_ADDRESS, bridge.make_gold_stub())
        machine.mem_write(bridge.CLEAR_STUB_ADDRESS, bridge.make_clear_stub())
        machine.mem_write(bridge.WE_STUB_ADDRESS, bridge.make_we_stub())
        machine.mem_write(bridge.HELPER_ADDRESS, bridge.make_helper())
        machine.mem_write(bridge.TRAMPOLINE_ADDRESS, bridge.TRAMPOLINE)
        machine.mem_write(bridge.CLEARCHAT_STR, b"/clearchat\0")
        return machine

    def _run_chat(self, text, spawn=(12.5, 65.0, 34.5), realm=0, fly_cap=1,
                  routing="local", flag=0):
        machine = self._machine(routing)
        client, input_ptr, stack = 0x30000000, 0x50000000, 0x40001000
        machine.mem_write(input_ptr, text)
        machine.mem_write(client + 0x1474C, struct.pack("<fff", *spawn))
        machine.mem_write(client + 0x14404, struct.pack("<fff", *spawn))
        machine.mem_write(client + 0x14550, struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + 0x1455C, struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + 0x14568, struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + 0x8570, struct.pack("<i", realm))
        machine.mem_write(bridge.HELPER_ADDRESS + bridge.HUB_FLAG_OFFSET, bytes([flag]))
        machine.mem_write(client + 0xB551, b"\x01")
        machine.mem_write(client + 0xB550, b"\x01")
        machine.mem_write(client + 0x12F68, struct.pack("<I", 7))
        machine.mem_write(client + 0x80, b"\xaa" * 0x348)
        machine.mem_write(client + 0x14DF5, bytes([fly_cap]))
        machine.mem_write(client + 0x1460B, b"\x00")
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.mem_write(stack + 0x670, struct.pack("<Q", 0))
        machine.mem_write(stack + 0x680, struct.pack("<Q", len(text)))
        machine.reg_write(UC_X86_REG_RAX, client)
        machine.reg_write(UC_X86_REG_R15, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": [], "modes": [], "dispatches": [], "end": None}

        def fake_ret(uc):
            rsp = uc.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, ret)

        def on_instruction(uc, address, size, userdata):
            if address == 0x14003FB60:
                observed["end"] = address
                uc.emu_stop()
            elif address == bridge.EPILOGUE or address == 0x140046DB7:
                observed["end"] = address
                uc.emu_stop()
            elif address == bridge.PRINTER:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                fake_ret(uc)
            elif address == 0x14031E5D0:
                observed["modes"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX) & 0xFF,
                                          uc.reg_read(UC_X86_REG_R8) & 0xFF))
                fake_ret(uc)
            elif address == 0x14006CF30:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["dispatches"].append(
                    (uc.reg_read(UC_X86_REG_RCX), rdx, r8,
                     bytes(uc.mem_read(rdx, r8))))
                fake_ret(uc)

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(bridge.STUB_ADDRESS, 0, count=4000)
        observed["text"] = bytes(machine.mem_read(input_ptr, len(text) + 4))
        observed["rdi"] = machine.reg_read(UC_X86_REG_RDI)
        observed["r15"] = machine.reg_read(UC_X86_REG_R15)
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        observed["client"] = client
        observed["stack"] = stack
        observed["input"] = input_ptr
        observed["pos"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0x14550, 12)))
        observed["prev"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0x1455C, 12)))
        observed["vel"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0x14568, 12)))
        observed["spawn"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0x1474C, 12)))
        observed["respawn"] = struct.unpack("<fff", bytes(machine.mem_read(client + 0x14404, 12)))
        observed["hall_spawn"] = struct.unpack("<fff", bytes(machine.mem_read(
            bridge.HELPER_ADDRESS + bridge.HALL_SPAWN_OFFSET, 12)))
        observed["pending"] = struct.unpack("<H", bytes(machine.mem_read(
            bridge.HELPER_ADDRESS + bridge.PENDING_OFFSET, 2)))[0]
        observed["hub_flag"] = bytes(machine.mem_read(
            bridge.HELPER_ADDRESS + bridge.HUB_FLAG_OFFSET, 1))[0]
        observed["spectator_flag"] = bytes(machine.mem_read(client + 0xB551, 1))[0]
        observed["cleared_state"] = set(bytes(machine.mem_read(client + 0x80, 0x348)))
        observed["coins"] = struct.unpack(
            "<I", bytes(machine.mem_read(client + 0x12F68, 4)))[0]
        observed["fly_toggle"] = bytes(machine.mem_read(client + 0x1460B, 1))[0]
        return observed

    def test_single_slash_is_forwarded_to_dot_path(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/speed 2", b".speed 2"),
                               (b"/where", b".where"), (b"/where Test", b".where Test"),
                               (b"/home", b".home"), (b"/goto Notch", b".goto Notch"),
                               (b"/dimension astra", b".dimension astra"),
                               (b"/id", b".id"), (b"/s pig", b".s pig"),
                               (b"/godmode", b".godmode"), (b"/god", b".god"),
                               (b"/creative", b".creative"), (b"/", b".")
                               ):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
                self.assertEqual(got["r15"], got["input"])
                self.assertEqual(got["rsp"], got["stack"])

    def test_double_slash_strips_one_slash_for_vanilla(self):
        for text, expected in ((b"//foo", b"/foo"), (b"//tp 1 2 3", b"/tp 1 2 3"),
                               (b"//setblock 1 2 3 stone", b"/setblock 1 2 3 stone"),
                               (b"//pos10", b"/pos10"), (b"//undone", b"/undone"),
                               (b"//replace stone", b"/replace stone"),
                               (b"//copy", b"/copy"), (b"//paste -a", b"/paste -a"),
                               (b"//", b"/")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))

    def test_double_slash_worldedit_commands_go_to_dot_path(self):
        for text, expected in ((b"//pos1", b".pos1"), (b"//pos2", b".pos2"),
                               (b"//POS1", b".POS1"), (b"//set stone", b".set stone"),
                               (b"//SET Oak_Planks", b".SET Oak_Planks"),
                               (b"//set", b".set"), (b"//undo", b".undo"),
                               (b"//UNDO", b".UNDO"), (b"//undo 2", b".undo 2")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))

    def test_server_routing_leaves_double_slash_untouched(self):
        for text in (b"//pos1", b"//pos2", b"//set stone", b"//undo 2",
                     b"//replace stone dirt", b"//copy", b"//paste -a",
                     b"//foo", b"//pos10", b"//"):
            with self.subTest(text=text):
                got = self._run_chat(text, routing="server")
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(text)], text)
                self.assertEqual(got["rdi"], len(text))

    def test_server_routing_keeps_single_slash_prefix(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/pos1", b".pos1"), (b"/hub", b".hub")):
            with self.subTest(text=text):
                got = self._run_chat(text, routing="server")
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))

    def _replace_machine(self, routing="local"):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((0x140041000, 0x2000), (0x14003F000, 0x2000),
                              (bridge.REPLACE_STUB_ADDRESS & ~0xFFF, 0x2000),
                              (0x40000000, 0x4000), (0x50000000, 0x1000)):
            machine.mem_map(address, size)
        machine.mem_write(bridge.REPLACE_HOOK, bridge.make_replace_jump())
        machine.mem_write(bridge.REPLACE_STUB_ADDRESS,
                          bridge.make_replace_stub(routing))
        return machine

    def _run_replace(self, text, routing="local"):
        machine = self._replace_machine(routing)
        input_ptr, stack = 0x50000000, 0x40001000
        machine.mem_write(input_ptr, text + b"\0")
        machine.mem_write(stack + 0x70, struct.pack("<Q", 0x1234))
        machine.reg_write(UC_X86_REG_R15, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        ends = []
        def hook(uc, address, size, userdata):
            if address in (bridge.CHAT_PATH, bridge.REPLACE_RESUME):
                ends.append(address)
                uc.emu_stop()
        machine.hook_add(UC_HOOK_CODE, hook)
        machine.emu_start(bridge.REPLACE_HOOK, 0, count=200)
        return {"end": ends[0] if ends else None,
                "text": bytes(machine.mem_read(input_ptr, len(text) + 1)),
                "rcx": machine.reg_read(UC_X86_REG_RCX),
                "rdi": machine.reg_read(UC_X86_REG_RDI)}

    def test_worldedit_router_routes_replace_copy_and_paste(self):
        for text, expected in ((b"/replace stone oak_planks", b".replace stone oak_planks"),
                               (b"/replace 1:0 45:22", b".replace 1:0 45:22"),
                               (b"/REPLACE", b".REPLACE"),
                               (b"/replace", b".replace"),
                               (b"/copy", b".copy"),
                               (b"/copy 1 2 3", b".copy 1 2 3"),
                               (b"/COPY", b".COPY"),
                               (b"/paste -a", b".paste -a"),
                               (b"/PASTE", b".PASTE"),
                               (b"/paste -ao", b".paste -ao")):
            with self.subTest(text=text):
                got = self._run_replace(text)
                self.assertEqual(got["end"], bridge.CHAT_PATH)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(text))

    def test_worldedit_router_leaves_other_slash_commands_alone(self):
        for text in (b"/replacex", b"/replace-me", b"/copyx", b"/copy-me",
                     b"/pasted", b"/paste-me", b"/cop", b"/pas", b"/set stone",
                     b"/pos10", b"/foo", b"/undone"):
            with self.subTest(text=text):
                got = self._run_replace(text)
                self.assertEqual(got["end"], bridge.REPLACE_RESUME)
                self.assertEqual(got["rcx"], 0x1234)
                self.assertEqual(got["text"][:len(text)], text)

    def test_server_routing_worldedit_router_is_inert(self):
        for text in (b"/replace stone oak", b"/copy", b"/paste -a", b"/replacex",
                     b"/set stone"):
            with self.subTest(text=text):
                got = self._run_replace(text, routing="server")
                self.assertEqual(got["end"], bridge.REPLACE_RESUME)
                self.assertEqual(got["rcx"], 0x1234)
                self.assertEqual(got["text"][:len(text)], text)

    def test_summon_token_is_rewritten_to_dot_s(self):
        for text, expected in ((b"/summon pig", b".s pig"),
                               (b"/SUMMON item 1", b".s item 1"),
                               (b"/summon", b".s")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["rdi"], len(expected))
        got = self._run_chat(b"/summonize")
        self.assertEqual(got["text"][:len(b".summonize")], b".summonize")

    def test_creative_and_survival_mode_commands(self):
        for text, mode in ((b"/c", 1), (b"/C", 1), (b"/s", 0), (b"/S", 0)):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], bridge.EPILOGUE)
                self.assertEqual(got["modes"], [(0x30000000, mode, 0)])
                self.assertEqual(got["spectator_flag"], 0)

    def test_fly_command_toggles_and_reports_capability(self):
        got = self._run_chat(b"/fly")
        self.assertEqual(got["end"], bridge.EPILOGUE)
        self.assertEqual(got["fly_toggle"], 1)
        self.assertEqual(got["prints"], [MSG_FLY])
        got = self._run_chat(b"/fly")
        # the second run starts from a fresh machine with toggle 0, so test landed via pre-set below
        machine = self._machine()
        client, input_ptr, stack = 0x30000000, 0x50000000, 0x40001000
        machine.mem_write(input_ptr, b"/fly")
        machine.mem_write(client + 0x14DF5, b"\x01")
        machine.mem_write(client + 0x1460B, b"\x01")
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.mem_write(stack + 0x680, struct.pack("<Q", 4))
        machine.reg_write(UC_X86_REG_R15, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, 4)
        machine.reg_write(UC_X86_REG_RSP, stack)
        prints = []
        end = []
        def hook(uc, address, size, userdata):
            if address == bridge.PRINTER:
                prints.append(bytes(uc.mem_read(uc.reg_read(UC_X86_REG_RDX), uc.reg_read(UC_X86_REG_R8))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.EPILOGUE:
                end.append(address); uc.emu_stop()
        machine.hook_add(UC_HOOK_CODE, hook)
        machine.emu_start(bridge.STUB_ADDRESS, 0, count=1000)
        self.assertEqual(end, [bridge.EPILOGUE])
        self.assertEqual(prints, [MSG_LAND])
        self.assertEqual(bytes(machine.mem_read(client + 0x1460B, 1)), b"\x00")
        got = self._run_chat(b"/fly", fly_cap=0)
        self.assertEqual(got["prints"], [MSG_NOCAP])
        self.assertEqual(got["fly_toggle"], 0)

    def test_gold_sets_coins_and_prints(self):
        for text, amount in ((b"/gold 123", 123), (b"/GOLD 45x", 45), (b"/gold 0", 0)):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], bridge.EPILOGUE)
                self.assertEqual(got["coins"], amount)
                self.assertEqual(got["prints"], [MSG_GOLD])

    def test_spawn_teleports_to_client_or_hall_spawn(self):
        got = self._run_chat(b"/spawn")
        self.assertEqual(got["end"], bridge.EPILOGUE)
        self.assertEqual(got["pos"], (12.5, 65.0, 34.5))
        self.assertEqual(got["prev"], (12.5, 65.0, 34.5))
        self.assertEqual(got["vel"], (0.0, 0.0, 0.0))
        self.assertEqual(got["cleared_state"], {0})
        self.assertEqual(got["prints"], [MSG_SPAWN])
        got = self._run_chat(b"/spawn", realm=1)
        for a, b in zip(got["pos"], HALL_SPAWN):
            self.assertAlmostEqual(a, b, places=3)
        for a, b in zip(got["spawn"], HALL_SPAWN):
            self.assertAlmostEqual(a, b, places=3)

    def test_setspawn_and_spawnpoint_update_client_and_hall_spawn(self):
        for text, expected in ((b"/setspawn", b".setspawn"),
                               (b"/SPAWNPOINT", b".SPAWNPOINT")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(expected)], expected)
                self.assertEqual(got["spawn"], (1.0, 2.0, 3.0))
                self.assertEqual(got["respawn"], (1.0, 2.0, 3.0))
                self.assertEqual(got["hall_spawn"], (1.0, 2.0, 3.0))

    def test_hub_arms_pending_snap_and_becomes_dot_hub(self):
        got = self._run_chat(b"/hub")
        self.assertEqual(got["end"], 0x14003FB60)
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["pending"], bridge.ARM_TICKS)

    def test_hall_arms_pending_snap_and_becomes_dot_hall(self):
        for text in (b"/hall", b"/HALL", b"/Hall"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                # Like /hub, only the first byte is rewritten; the server
                # lowercases dot commands.
                self.assertEqual(got["text"][:5].lower(), b".hall")
                self.assertEqual(got["pending"], bridge.ARM_TICKS)

    def test_hall_token_must_match_exactly(self):
        for text in (b"/hallx", b"/hal", b"/hubx", b"/hell"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["pending"], 0)

    def test_double_slash_hall_is_left_to_vanilla(self):
        got = self._run_chat(b"//hall")
        self.assertEqual(got["text"][:5], b"/hall")
        self.assertEqual(got["pending"], 0)

    def test_hub_arm_value_is_bounded(self):
        self.assertLessEqual(bridge.ARM_TICKS, 0x1000)
        helper = bridge.make_helper()
        self.assertEqual(struct.unpack_from("<H", helper, bridge.ARM_OFFSET)[0],
                         bridge.ARM_TICKS)

    def test_hub_in_our_hub_is_swallowed(self):
        for text in (b"/hub", b"/HUB", b".hub", b".HUB"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=1, flag=1)
                self.assertEqual(got["end"], bridge.EPILOGUE)
                self.assertEqual(got["prints"], [MSG_ALREADY])
                # no join, no reload, no snap, no facing change
                self.assertEqual(got["pending"], 0)
                self.assertEqual(got["hub_flag"], 1)

    def test_hub_outside_our_hub_still_arms(self):
        for text, realm, flag in ((b"/hub", 0, 1), (b"/hub", 1, 0),
                                  (b"/hub", 1, 2), (b"/hub", 2, 0),
                                  (b".hub", 0, 0)):
            with self.subTest(text=text, realm=realm, flag=flag):
                got = self._run_chat(text, realm=realm, flag=flag)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["pending"], bridge.ARM_TICKS)
                self.assertEqual(got["hub_flag"], 1)

    def test_hall_marks_the_real_hall_and_arms(self):
        got = self._run_chat(b"/hall", realm=1, flag=1)
        self.assertEqual(got["end"], 0x14003FB60)
        self.assertEqual(got["pending"], bridge.ARM_TICKS)
        self.assertEqual(got["hub_flag"], 2)

    def test_tick_helper_tracks_the_realm_flag(self):
        machine = self._machine()
        client = 0x30000000
        flag_at = bridge.HELPER_ADDRESS + bridge.HUB_FLAG_OFFSET
        machine.mem_write(bridge.HELPER_ADDRESS + bridge.PENDING_OFFSET, struct.pack("<H", 5))
        machine.mem_write(client + 0x8570, struct.pack("<i", 1))
        # a Hall entry without a command (portal) counts as OUR Hub
        self._run_ticks(machine, client, 1)
        self.assertEqual(bytes(machine.mem_read(flag_at, 1)), b"\x01")
        # the /hall marker survives ticks, even with the counter idle
        machine.mem_write(flag_at, b"\x02")
        self._run_ticks(machine, client, 2)
        self.assertEqual(bytes(machine.mem_read(flag_at, 1)), b"\x02")
        # leaving the Hall clears it
        machine.mem_write(client + 0x8570, struct.pack("<i", 0))
        self._run_ticks(machine, client, 1)
        self.assertEqual(bytes(machine.mem_read(flag_at, 1)), b"\x00")

    def test_clear_chat_and_aliases(self):
        got = self._run_chat(b"/clearchat")
        self.assertEqual(got["end"], 0x14003FB60)
        self.assertEqual(got["text"][:10], b"/clearchat")
        for text in (b"/cc", b"/cls", b"/CC", b"/CLS"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], bridge.EPILOGUE)
                self.assertEqual(got["dispatches"],
                                 [(0x30000000, bridge.CLEARCHAT_STR, 10, b"/clearchat")])

    def test_non_slash_text_is_untouched(self):
        for text in (b"", b"hello", b".tp 1 2 3"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], 0x14003FB60)
                self.assertEqual(got["text"][:len(text)], text)
                self.assertEqual(got["rdi"], len(text))

    def _run_ticks(self, machine, client, ticks, stack=0x40001000):
        machine.reg_write(UC_X86_REG_RSI, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        for _ in range(ticks):
            machine.emu_start(bridge.TICK_ADDRESS, bridge.TICK_RESUME, count=200)
            self.assertEqual(machine.reg_read(UC_X86_REG_RIP), bridge.TICK_RESUME)

    def _pending(self, machine):
        return struct.unpack("<H", bytes(machine.mem_read(
            bridge.HELPER_ADDRESS + bridge.PENDING_OFFSET, 2)))[0]

    def test_tick_helper_snaps_once_then_disarms(self):
        machine = self._machine()
        client = 0x30000000
        machine.mem_write(bridge.HELPER_ADDRESS + bridge.PENDING_OFFSET, struct.pack("<H", 5))
        machine.mem_write(client + 0x8570, struct.pack("<i", 1))
        machine.mem_write(client + 0x14550, struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + 0x1455C, struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + 0x14568, struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + 0x14574, struct.pack("<f", 0.25))
        machine.mem_write(client + 0x14578, struct.pack("<f", 0.5))
        self._run_ticks(machine, client, 1)
        pos = struct.unpack("<fff", bytes(machine.mem_read(client + 0x14550, 12)))
        for a, b in zip(pos, HALL_SPAWN):
            self.assertAlmostEqual(a, b, places=3)
        self.assertEqual(struct.unpack("<fff", bytes(machine.mem_read(client + 0x14568, 12))),
                         (0.0, 0.0, 0.0))
        # the snap tick restores the Hall-spawn facing exactly once
        self.assertAlmostEqual(
            struct.unpack("<f", bytes(machine.mem_read(client + 0x14574, 4)))[0],
            bridge.HALL_SPAWN_YAW, places=6)
        self.assertEqual(
            struct.unpack("<f", bytes(machine.mem_read(client + 0x14578, 4)))[0],
            bridge.HALL_SPAWN_PITCH)
        self.assertEqual(self._pending(machine), 0)
        # with the counter cleared a later tick must not touch the player: the
        # look direction belongs to the player again (the old freeze regression)
        machine.mem_write(client + 0x14550, struct.pack("<fff", 9.0, 9.0, 9.0))
        machine.mem_write(client + 0x14574, struct.pack("<f", 0.25))
        machine.mem_write(client + 0x14578, struct.pack("<f", 0.5))
        self._run_ticks(machine, client, 1)
        self.assertEqual(struct.unpack("<fff", bytes(machine.mem_read(client + 0x14550, 12))),
                         (9.0, 9.0, 9.0))
        self.assertEqual(struct.unpack("<f", bytes(machine.mem_read(client + 0x14574, 4)))[0], 0.25)
        self.assertEqual(struct.unpack("<f", bytes(machine.mem_read(client + 0x14578, 4)))[0], 0.5)

    def test_tick_helper_counter_drains_and_expires(self):
        machine = self._machine()
        client = 0x30000000
        machine.mem_write(bridge.HELPER_ADDRESS + bridge.PENDING_OFFSET, struct.pack("<H", 3))
        machine.mem_write(client + 0x8570, struct.pack("<i", 1))
        machine.mem_write(client + 0x14550, struct.pack("<fff", *HALL_SPAWN))
        machine.mem_write(client + 0x14574, struct.pack("<f", 0.25))
        machine.mem_write(client + 0x14578, struct.pack("<f", 0.5))
        # standing on the spawn point drains the counter one tick at a time
        # without a snap, so the look direction is left alone
        for expected in (2, 1, 0):
            self._run_ticks(machine, client, 1)
            self.assertEqual(self._pending(machine), expected)
            self.assertEqual(struct.unpack("<f", bytes(machine.mem_read(client + 0x14574, 4)))[0], 0.25)
            self.assertEqual(struct.unpack("<f", bytes(machine.mem_read(client + 0x14578, 4)))[0], 0.5)
        # expired: stepping away no longer snaps the player back
        machine.mem_write(client + 0x14550, struct.pack("<fff", 1.0, 2.0, 3.0))
        self._run_ticks(machine, client, 1)
        self.assertEqual(struct.unpack("<fff", bytes(machine.mem_read(client + 0x14550, 12))),
                         (1.0, 2.0, 3.0))

    def test_tick_helper_leaves_look_alone_when_not_armed(self):
        machine = self._machine()
        client = 0x30000000
        machine.mem_write(client + 0x8570, struct.pack("<i", 1))
        machine.mem_write(client + 0x14574, struct.pack("<f", 0.25))
        machine.mem_write(client + 0x14578, struct.pack("<f", 0.5))
        self._run_ticks(machine, client, 3)
        self.assertEqual(struct.unpack("<f", bytes(machine.mem_read(client + 0x14574, 4)))[0], 0.25)
        self.assertEqual(struct.unpack("<f", bytes(machine.mem_read(client + 0x14578, 4)))[0], 0.5)

    def test_tick_helper_ignores_other_realms(self):
        machine = self._machine()
        client = 0x30000000
        machine.mem_write(bridge.HELPER_ADDRESS + bridge.PENDING_OFFSET, struct.pack("<H", 5))
        machine.mem_write(client + 0x8570, struct.pack("<i", 0))
        machine.mem_write(client + 0x14550, struct.pack("<fff", 1.0, 2.0, 3.0))
        self._run_ticks(machine, client, 1)
        self.assertEqual(self._pending(machine), 5)
        self.assertEqual(struct.unpack("<fff", bytes(machine.mem_read(client + 0x14550, 12))),
                         (1.0, 2.0, 3.0))


@unittest.skipIf(Uc is None, "unicorn package not installed")
class SlashPrefix2001Tests(unittest.TestCase):
    """Emulate the 2001 chain (build 2001 table) with stubbed client calls."""

    H = bridge._H2001
    CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000

    def _machine(self, routing="local"):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in (
                (0x1433C0000, 0x40000),
                (0x1431DC000, 0x2000),
                (0x142E00000, 0x20000),
                (0x140079000, 0x2000), (0x140324000, 0x2000),
                (0x140387000, 0x2000), (0x1403F6000, 0x4000),
                (0x1417E3000, 0x2000), (0x14033B000, 0x2000),
                (0x1426A0000, 0x10000),
                (self.CLIENT, 0x20000), (self.TEXT, 0x4000), (0x40000000, 0x4000)):
            machine.mem_map(address, size)
        machine.mem_write(self.H["STUB_ADDRESS"], bridge._make_main_stub_2001(routing))
        machine.mem_write(bridge.LOCAL_SCAN_ADDRESS, bridge._LOCAL_SCAN_2001)
        machine.mem_write(bridge.MISS_ROUTER_ADDRESS, bridge._MISS_ROUTER_2001)
        machine.mem_write(bridge.SEND_REPLAY_ADDRESS, bridge._SEND_REPLAY_2001)
        machine.mem_write(bridge.SHARED_ROUTER_ADDRESS, bridge._SHARED_ROUTER_2001)
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"], bridge._make_spawn_stub_2001())
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"] + len(bridge._make_spawn_stub_2001()),
                          bridge._make_gold_jump_2001())
        machine.mem_write(self.H["WE_STUB_ADDRESS"], bridge._make_we_stub_2001())
        machine.mem_write(self.H["CLEAR_STUB_ADDRESS"], bridge._make_clear_stub_2001())
        machine.mem_write(self.H["REPLACE_STUB_ADDRESS"], bridge._make_router_2001(routing))
        machine.mem_write(self.H["TRAMPOLINE_ADDRESS"], bridge._make_trampoline_2001())
        machine.mem_write(self.H["HELPER_ADDRESS"], bridge._make_helper_2001())
        machine.mem_write(self.H["CLEARCHAT_STR"], b"/clearchat\0")
        return machine

    def _run_chat(self, text, realm=0, flag=0, fly_cap=1, position=(1.0, 2.0, 3.0),
                  spawn=(12.5, 65.0, 34.5), hub_flag=None):
        machine = self._machine()
        client, input_ptr, stack = self.CLIENT, self.TEXT, self.STACK
        machine.mem_write(input_ptr, text + b"\0" * 4)
        machine.mem_write(client + self.H["SPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["RESPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", *position))
        machine.mem_write(client + self.H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + self.H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", realm))
        machine.mem_write(client + self.H["COINS"], struct.pack("<I", 7))
        machine.mem_write(client + self.H["FLY_CAP"], bytes([fly_cap]))
        machine.mem_write(client + self.H["FLY_TOGGLE"], b"\x00")
        helper = self.H["HELPER_ADDRESS"]
        machine.mem_write(helper + bridge._H2001_DATA["hub_flag"],
                          bytes([flag if hub_flag is None else hub_flag]))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        observed = {"prints": [], "modes": [], "dispatches": [], "end": None}

        def fake_ret(uc):
            rsp = uc.reg_read(UC_X86_REG_RSP)
            target = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, target)

        def on_instruction(uc, address, size, userdata):
            if address == self.H["RESUME"]:
                observed["end"] = "resume"
                uc.emu_stop()
            elif address == self.H["EPILOGUE"]:
                observed["end"] = "epilogue"
                uc.emu_stop()
            elif address == self.H["TRIM"]:
                uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))
                uc.reg_write(UC_X86_REG_RDX, uc.reg_read(UC_X86_REG_RDX))
                fake_ret(uc)
            elif address == self.H["PRINTER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                fake_ret(uc)
            elif address == self.H["MODE_APPLY"]:
                observed["modes"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX),
                                          uc.reg_read(UC_X86_REG_R8)))
                fake_ret(uc)
            elif address == self.H["DISPATCHER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["dispatches"].append(bytes(uc.mem_read(rdx, r8)))
                uc.reg_write(UC_X86_REG_RAX, 0)
                fake_ret(uc)

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.reg_write(UC_X86_REG_RCX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.emu_start(self.H["STUB_ADDRESS"], 0, count=20000)
        observed["text"] = bytes(machine.mem_read(input_ptr, len(text) + 4))
        observed["position"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        observed["spawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["SPAWN"], 12)))
        observed["respawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["RESPAWN"], 12)))
        observed["coins"] = struct.unpack(
            "<I", bytes(machine.mem_read(client + self.H["COINS"], 4)))[0]
        observed["fly_toggle"] = bytes(machine.mem_read(client + self.H["FLY_TOGGLE"], 1))[0]
        observed["hub_flag"] = bytes(machine.mem_read(
            helper + bridge._H2001_DATA["hub_flag"], 1))[0]
        observed["pending"] = struct.unpack("<H", bytes(machine.mem_read(
            helper + bridge._H2001_DATA["pending"], 2)))[0]
        observed["look"] = (struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
                            struct.unpack("<f", bytes(machine.mem_read(client + self.H["PITCH"], 4)))[0])
        return observed

    def test_2001_table_is_declared_and_fits(self):
        table = bridge.BUILDS["2001"]["slash-prefix"]
        self.assertEqual(table["SOURCE_SHA256"],
                         "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816")
        self.assertLessEqual(len(bridge._make_main_stub_2001()), 0xAC)
        self.assertLessEqual(len(bridge._make_we_stub_2001()), 0x80)
        self.assertLessEqual(len(bridge._make_clear_stub_2001()),
                             bridge._H2001["REPLACE_STUB_ADDRESS"]
                             - bridge._H2001["CLEAR_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_router_2001()),
                             bridge._H2001["TRAMPOLINE_ADDRESS"]
                             - bridge._H2001["REPLACE_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_trampoline_2001()),
                             bridge._H2001["HELPER_ADDRESS"]
                             - bridge._H2001["TRAMPOLINE_ADDRESS"])
        self.assertEqual(len(bridge._make_tick_jump_2001()), 7)
        self.assertEqual(len(bridge._make_replace_jump_2001()), 6)

    def test_2001_single_slash_becomes_dot(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/home", b".home"), (b"/", b".")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2001_double_slash_strips_one(self):
        for text, expected in ((b"//foo", b"/foo"), (b"//tp 1 2 3", b"/tp 1 2 3"),
                               (b"//pos1", b".pos1"), (b"//set stone", b".set stone"),
                               (b"//undo 2", b".undo 2")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2001_plain_text_is_untouched(self):
        for text in (b"", b"hello", b".tp 1 2 3"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(text)], text)

    def test_2001_hub_and_hall_arm_the_snap(self):
        got = self._run_chat(b"/hub")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b"/hall")
        self.assertEqual(got["text"][:5], b".hall")
        self.assertEqual(got["hub_flag"], 2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2001_hub_in_our_hub_is_swallowed(self):
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=1, flag=1)
                self.assertEqual(got["end"], "epilogue")
                self.assertEqual(got["prints"], [b"\xc2\xa7aAlready in the Hub."])
                self.assertEqual(got["pending"], 0)

    def test_2001_spawn_uses_the_stored_spawn(self):
        got = self._run_chat(b"/spawn")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["position"], (12.5, 65.0, 34.5))
        self.assertEqual(got["prints"], [b"\xc2\xa7aRespawned."])
        # The /hub facing (2026-12-30, the user: "make /spawn actually rotate the same
        # way as our /hub does"): yaw +pi/2 as the snap tick writes it, pitch 0.
        self.assertEqual(struct.pack("<f", got["look"][0]), bytes.fromhex("db0fc93f"))
        self.assertEqual(got["look"][1], 0.0)

    def test_2001_fly_and_gold_and_modes(self):
        got = self._run_chat(b"/fly")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["fly_toggle"], 1)
        self.assertEqual(got["prints"], [b"\xc2\xa7aFlying."])
        got = self._run_chat(b"/fly", fly_cap=0)
        self.assertEqual(got["prints"], [b"\xc2\xa7cYou can't fly here."])
        got = self._run_chat(b"/gold 123")
        self.assertEqual(got["coins"], 123)
        self.assertEqual(got["prints"], [b"\xc2\xa7aGold set."])
        self.assertEqual(self._run_chat(b"/c")["modes"], [(self.CLIENT, 1, 0)])
        self.assertEqual(self._run_chat(b"/s")["modes"], [(self.CLIENT, 0, 0)])

    def test_2001_summon_and_clearchat_aliases(self):
        got = self._run_chat(b"/summon pig")
        self.assertEqual(got["text"][:6], b".s pig")
        got = self._run_chat(b"/clearchat")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["dispatches"], [])
        for text in (b"/cc", b"/cls"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "epilogue")
                self.assertEqual(got["dispatches"], [b"/clearchat"])

    def test_2001_router_routes_replace_copy_paste(self):
        for text, expected in ((b"/replace stone", b".replace stone"),
                               (b"/copy", b".copy"), (b"/paste -a", b".paste -a"),
                               (b"/REPLACE", b".REPLACE")):
            with self.subTest(text=text):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address, size in ((bridge._H2001["REPLACE_STUB_ADDRESS"] & ~0xFFF, 0x2000),
                                      (0x40000000, 0x4000), (self.TEXT, 0x4000),
                                      (bridge._H2001["CHAT_PATH"] & ~0xFFF, 0x2000)):
                    machine.mem_map(address, size)
                machine.mem_write(bridge._H2001["REPLACE_STUB_ADDRESS"],
                                  bridge._make_router_2001())
                machine.mem_write(self.TEXT, text + b"\0")
                machine.reg_write(UC_X86_REG_RSP, 0x40001000)
                machine.reg_write(UC_X86_REG_RAX, self.TEXT)
                machine.reg_write(UC_X86_REG_RDX, len(text))
                ends = []

                def hook(uc, address, size, userdata):
                    if address in (bridge._H2001["CHAT_PATH"], bridge._H2001["REPLACE_RESUME"]):
                        ends.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, hook)
                machine.emu_start(bridge._H2001["REPLACE_STUB_ADDRESS"], 0, count=500)
                self.assertEqual(ends, [bridge._H2001["CHAT_PATH"]])
                self.assertEqual(bytes(machine.mem_read(self.TEXT, len(expected))), expected)
        # a non-WorldEdit slash command is replayed and resumed
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((bridge._H2001["REPLACE_STUB_ADDRESS"] & ~0xFFF, 0x2000),
                              (0x40000000, 0x4000), (self.TEXT, 0x4000),
                              (bridge._H2001["REPLACE_RESUME"] & ~0xFFF, 0x2000)):
            machine.mem_map(address, size)
        machine.mem_write(bridge._H2001["REPLACE_STUB_ADDRESS"], bridge._make_router_2001())
        machine.mem_write(self.TEXT, b"/foo\0")
        machine.reg_write(UC_X86_REG_RSP, 0x40001000)
        machine.reg_write(UC_X86_REG_RAX, self.TEXT)
        machine.reg_write(UC_X86_REG_RDX, 4)
        ends = []

        def hook2(uc, address, size, userdata):
            if address in (bridge._H2001["CHAT_PATH"], bridge._H2001["REPLACE_RESUME"]):
                ends.append(address)
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, hook2)
        machine.emu_start(bridge._H2001["REPLACE_STUB_ADDRESS"], 0, count=500)
        self.assertEqual(ends, [bridge._H2001["REPLACE_RESUME"]])
        self.assertEqual(bytes(machine.mem_read(self.TEXT, 4)), b"/foo")

    def test_2001_tick_snaps_to_the_hall_spawn_once(self):
        machine = self._machine()
        client, helper = self.CLIENT, self.H["HELPER_ADDRESS"]
        machine.mem_write(helper + bridge._H2001_DATA["hub_flag"], b"\x00")
        machine.mem_write(helper + bridge._H2001_DATA["pending"],
                          struct.pack("<H", 5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", 1))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.reg_write(UC_X86_REG_R15, client)
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        ends = []

        def hook(uc, address, size, userdata):
            if address == self.H["TICK_RESUME"]:
                ends.append(address)
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, hook)
        machine.emu_start(bridge._h2001_at("tick"), 0, count=2000)
        self.assertEqual(ends, [self.H["TICK_RESUME"]])
        spawn = bridge.DEFAULT_HALL_SPAWN
        position = struct.unpack("<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        for a, b in zip(position, spawn):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(
            struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
            bridge.HALL_SPAWN_YAW, places=6)
        self.assertEqual(struct.unpack("<H", bytes(machine.mem_read(
            helper + bridge._H2001_DATA["pending"], 2)))[0], 0)


class SlashPrefix2103Tests(unittest.TestCase):
    """Emulate the 2103 chain (build 2103 table) with stubbed client calls."""

    H = bridge._H2103
    CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000
    #: Helper-piece indices emulated as unpatched zeros (the native tick
    #: supersedes some of them; see the exclusion test).
    ZERO_PIECES = ()

    def _machine(self, routing="local"):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = set()
        addresses = [self.H["STUB_ADDRESS"], self.H["SHARED_ROUTER_ADDRESS"],
                     self.H["ROUTE_STUB_ADDRESS"], self.H["CLEAR_STUB_ADDRESS"],
                     self.H["REPLACE_STUB_ADDRESS"], self.H["TRAMPOLINE_ADDRESS"],
                     self.H["DECLINE_MARK_STUB_ADDRESS"], self.H["DECLINE_CALL_STUB_ADDRESS"],
                     self.H["DECLINE_CLIENT_ADDRESS"], self.H["DECLINE_FLAG_ADDRESS"],
                     self.H["DECLINE_LEN_ADDRESS"], self.H["SPAWN_STUB_ADDRESS"],
                     self.H["WE_STUB_ADDRESS"], self.H["LOCAL_SCAN_ADDRESS"],
                     self.H["MISS_ROUTER_ADDRESS"], self.H["LOCAL_TABLE_ADDRESS"],
                     self.H["HELPER_DATA_ADDRESS"], self.H["SLOT_CLIENT"],
                     self.H["SLOT_SITE"], self.H["SLOT_CONT"],
                     self.H["DISPATCH_STUB_ADDRESS"]] + [a for a, _d in bridge._HELPER_2103_PIECES]
        for address in addresses:
            pages.add(address & ~0xFFF)
        for address in (self.H["TRIM"], self.H["PRINTER"], self.H["MODE_APPLY"],
                        self.H["DISPATCHER"], self.H["RESUME"], self.H["EPILOGUE"],
                        self.H["TICK_RESUME"], self.H["ROUTE_CHAT"],
                        self.H["ROUTE_COMMAND"], self.H["DECLINE_CLEANUP"],
                        self.H["CLEARCHAT_STR"]):
            pages.add(address & ~0xFFF)
        for page in sorted(pages):
            machine.mem_map(page, 0x1000)
        machine.mem_map(self.CLIENT, 0x20000)
        machine.mem_map(self.TEXT, 0x4000)
        machine.mem_map(0x40000000, 0x4000)
        for index, (address, blob) in enumerate(bridge._HELPER_2103_PIECES):
            machine.mem_write(address, bytes(len(blob))
                              if index in self.ZERO_PIECES else blob)
        machine.mem_write(self.H["HELPER_DATA_ADDRESS"], bytes(bridge._HELPER_2103_DATA_BLOCK))
        machine.mem_write(self.H["STUB_ADDRESS"], bridge._make_main_stub_2103(routing))
        machine.mem_write(self.H["LOCAL_SCAN_ADDRESS"], bridge._LOCAL_SCAN_2103)
        machine.mem_write(self.H["MISS_ROUTER_ADDRESS"], bridge._MISS_ROUTER_2103)
        machine.mem_write(self.H["SEND_REPLAY_ADDRESS"], bridge._SEND_REPLAY_2103)
        machine.mem_write(self.H["SHARED_ROUTER_ADDRESS"], bridge._SHARED_ROUTER_2103)
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"], bridge._make_spawn_stub_2103())
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"] + len(bridge._make_spawn_stub_2103()),
                          bridge._make_gold_jump_2103())
        machine.mem_write(self.H["WE_STUB_ADDRESS"], bridge._make_we_stub_2103())
        machine.mem_write(self.H["CLEAR_STUB_ADDRESS"], bridge._make_clear_stub_2103())
        machine.mem_write(self.H["REPLACE_STUB_ADDRESS"], bridge._make_router_2103(routing))
        machine.mem_write(self.H["TRAMPOLINE_ADDRESS"], bridge._make_trampoline_2103())
        machine.mem_write(self.H["CLEARCHAT_STR"], b"/clearchat\0")
        return machine

    def _run_chat(self, text, realm=0, flag=0, fly_cap=1, position=(1.0, 2.0, 3.0),
                  spawn=(12.5, 65.0, 34.5), hub_flag=None):
        machine = self._machine()
        client, input_ptr, stack = self.CLIENT, self.TEXT, self.STACK
        machine.mem_write(input_ptr, text + b"\0" * 4)
        machine.mem_write(client + self.H["SPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["RESPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", *position))
        machine.mem_write(client + self.H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + self.H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", realm))
        machine.mem_write(client + self.H["COINS"], struct.pack("<I", 7))
        machine.mem_write(client + self.H["FLY_CAP"], bytes([fly_cap]))
        machine.mem_write(client + self.H["FLY_TOGGLE"], b"\x00")
        data = self.H["HELPER_DATA_ADDRESS"]
        machine.mem_write(data + bridge._H2103_DATA["hub_flag"],
                          bytes([flag if hub_flag is None else hub_flag]))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        observed = {"prints": [], "modes": [], "dispatches": [], "end": None}

        def fake_ret(uc):
            rsp = uc.reg_read(UC_X86_REG_RSP)
            target = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, target)

        def on_instruction(uc, address, size, userdata):
            if address == self.H["RESUME"]:
                observed["end"] = "resume"
                uc.emu_stop()
            elif address == self.H["EPILOGUE"]:
                observed["end"] = "epilogue"
                uc.emu_stop()
            elif address == self.H["TRIM"]:
                uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))
                fake_ret(uc)
            elif address == self.H["PRINTER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                fake_ret(uc)
            elif address == self.H["MODE_APPLY"]:
                observed["modes"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX),
                                          uc.reg_read(UC_X86_REG_R8)))
                fake_ret(uc)
            elif address == self.H["DISPATCHER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["dispatches"].append(bytes(uc.mem_read(rdx, r8)))
                uc.reg_write(UC_X86_REG_RAX, 0)
                fake_ret(uc)

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.reg_write(UC_X86_REG_RCX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.emu_start(self.H["STUB_ADDRESS"], 0, count=20000)
        observed["text"] = bytes(machine.mem_read(input_ptr, len(text) + 4))
        observed["position"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        observed["spawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["SPAWN"], 12)))
        observed["respawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["RESPAWN"], 12)))
        observed["coins"] = struct.unpack(
            "<I", bytes(machine.mem_read(client + self.H["COINS"], 4)))[0]
        observed["fly_toggle"] = bytes(machine.mem_read(client + self.H["FLY_TOGGLE"], 1))[0]
        observed["hub_flag"] = bytes(machine.mem_read(
            data + bridge._H2103_DATA["hub_flag"], 1))[0]
        observed["pending"] = struct.unpack("<H", bytes(machine.mem_read(
            data + bridge._H2103_DATA["pending"], 2)))[0]
        observed["look"] = (struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
                            struct.unpack("<f", bytes(machine.mem_read(client + self.H["PITCH"], 4)))[0])
        return observed

    def test_2103_table_is_declared_and_fits(self):
        table = bridge.BUILDS["2103"]["slash-prefix"]
        self.assertEqual(table["SOURCE_SHA256"],
                         "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada")
        self.assertLessEqual(len(bridge._make_main_stub_2103()), 0xAC)
        self.assertLessEqual(len(bridge._make_we_stub_2103()), 0x80)
        self.assertLessEqual(len(bridge._make_clear_stub_2103()),
                             bridge._H2103["REPLACE_STUB_ADDRESS"]
                             - bridge._H2103["CLEAR_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_router_2103()),
                             bridge._H2103["TRAMPOLINE_ADDRESS"]
                             - bridge._H2103["REPLACE_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_trampoline_2103()),
                             bridge._H2103["DECLINE_MARK_STUB_ADDRESS"]
                             - bridge._H2103["TRAMPOLINE_ADDRESS"])
        self.assertEqual(len(bridge._make_tick_jump_2103()), 7)
        self.assertEqual(len(bridge._make_replace_jump_2103()), 6)
        self.assertEqual(sum(len(d) for _a, d in bridge._HELPER_2103_PIECES)
                         + len(bridge._HELPER_2103_DATA_BLOCK), table["HELPER_SIZE"])

    def test_2103_single_slash_becomes_dot(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/home", b".home"), (b"/", b".")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2103_double_slash_strips_one(self):
        for text, expected in ((b"//foo", b"/foo"), (b"//tp 1 2 3", b"/tp 1 2 3"),
                               (b"//pos1", b".pos1"), (b"//set stone", b".set stone"),
                               (b"//undo 2", b".undo 2")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2103_plain_text_is_untouched(self):
        for text in (b"", b"hello", b".tp 1 2 3"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(text)], text)

    def test_2103_hub_and_hall_arm_the_snap(self):
        got = self._run_chat(b"/hub")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b"/hall")
        self.assertEqual(got["text"][:5], b".hall")
        self.assertEqual(got["hub_flag"], 2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2103_edit_arms_outside_the_hub_and_forwards_inside(self):
        # /edit and .edit keep the line and arm the arrival snap outside the
        # Hub (a Home -> edit join lands on the Hub spawn).
        for text in (b".edit", b"/edit"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["pending"], bridge._ARM_TICKS)
                self.assertEqual(got["prints"], [])
        # Inside OUR Hub the line is still forwarded to the server (it may
        # re-open edit mode) but no snap is armed: the player stays put.
        got = self._run_chat(b".edit", realm=2, flag=1)
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["pending"], 0)
        self.assertEqual(got["prints"], [])
        got = self._run_chat(b".hub", realm=1, flag=1)
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["prints"], [])
        self.assertEqual(got["pending"], 0)

    def test_2103_hub_in_our_hub_is_forwarded_without_a_snap(self):
        # The server owns the reply: /hub in the read-only Hub answers
        # "Already in the Hub." and /hub in /edit reloads the Hub read-only.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=1, flag=1)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:4], b".hub")
                self.assertEqual(got["prints"], [])
                self.assertEqual(got["pending"], 0)

    def test_2103_hub_dimension_counts_as_our_hub(self):
        # The native tick sets the same Hub flag in the Hub DIMENSION (realm
        # 2, key "hub"), so there too the line is forwarded without a snap.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=2, flag=1)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:4], b".hub")
                self.assertEqual(got["prints"], [])
                self.assertEqual(got["pending"], 0)
        # Another dimension (flag 0) arms the snap like any other realm.
        got = self._run_chat(b"/hub", realm=2, flag=0)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        # The real Hall (flag 2) still arms: /hub must leave it.
        got = self._run_chat(b"/hub", realm=1, flag=2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2103_spawn_uses_the_stored_spawn(self):
        got = self._run_chat(b"/spawn")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["position"], (12.5, 65.0, 34.5))
        self.assertEqual(got["prints"], [b"\xc2\xa7aRespawned."])
        # The /hub facing (2026-12-30, the user: "make /spawn actually rotate the same
        # way as our /hub does"): yaw +pi/2 as the snap tick writes it, pitch 0.
        self.assertEqual(struct.pack("<f", got["look"][0]), bytes.fromhex("db0fc93f"))
        self.assertEqual(got["look"][1], 0.0)

    def test_2103_fly_and_gold_and_modes(self):
        got = self._run_chat(b"/fly")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["fly_toggle"], 1)
        self.assertEqual(got["prints"], [b"\xc2\xa7aFlying."])
        got = self._run_chat(b"/fly", fly_cap=0)
        self.assertEqual(got["prints"], [b"\xc2\xa7cYou can't fly here."])
        got = self._run_chat(b"/gold 123")
        self.assertEqual(got["coins"], 123)
        self.assertEqual(got["prints"], [b"\xc2\xa7aGold set."])
        self.assertEqual(self._run_chat(b"/c")["modes"], [(self.CLIENT, 1, 0)])
        self.assertEqual(self._run_chat(b"/s")["modes"], [(self.CLIENT, 0, 0)])

    def test_2103_summon_and_clearchat_aliases(self):
        got = self._run_chat(b"/summon pig")
        self.assertEqual(got["text"][:6], b".s pig")
        got = self._run_chat(b"/clearchat")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["dispatches"], [])
        for text in (b"/cc", b"/cls"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "epilogue")
                self.assertEqual(got["dispatches"], [b"/clearchat"])

    def test_2103_router_routes_replace_copy_paste(self):
        for text, expected in ((b"/replace stone", b".replace stone"),
                               (b"/copy", b".copy"), (b"/paste -a", b".paste -a"),
                               (b"/REPLACE", b".REPLACE")):
            with self.subTest(text=text):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address, size in ((bridge._H2103["REPLACE_STUB_ADDRESS"] & ~0xFFF, 0x2000),
                                      (0x40000000, 0x4000), (self.TEXT, 0x4000),
                                      (bridge._H2103["CHAT_PATH"] & ~0xFFF, 0x2000)):
                    machine.mem_map(address, size)
                machine.mem_write(bridge._H2103["REPLACE_STUB_ADDRESS"],
                                  bridge._make_router_2103())
                machine.mem_write(self.TEXT, text + b"\0")
                machine.reg_write(UC_X86_REG_RSP, 0x40001000)
                machine.reg_write(UC_X86_REG_RAX, self.TEXT)
                machine.reg_write(UC_X86_REG_RDX, len(text))
                ends = []

                def hook(uc, address, size, userdata):
                    if address in (bridge._H2103["CHAT_PATH"], bridge._H2103["REPLACE_RESUME"]):
                        ends.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, hook)
                machine.emu_start(bridge._H2103["REPLACE_STUB_ADDRESS"], 0, count=500)
                self.assertEqual(ends, [bridge._H2103["CHAT_PATH"]])
                self.assertEqual(bytes(machine.mem_read(self.TEXT, len(expected))), expected)

    def test_2103_tick_snaps_to_the_hall_spawn_once(self):
        machine = self._machine()
        client, data = self.CLIENT, self.H["HELPER_DATA_ADDRESS"]
        machine.mem_write(data + bridge._H2103_DATA["hub_flag"], b"\x00")
        machine.mem_write(data + bridge._H2103_DATA["pending"], struct.pack("<H", 5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", 1))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.reg_write(UC_X86_REG_R15, client)
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        ends = []

        def hook(uc, address, size, userdata):
            if address == self.H["TICK_RESUME"]:
                ends.append(address)
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, hook)
        machine.emu_start(bridge._h2103_at("tick"), 0, count=2000)
        self.assertEqual(ends, [self.H["TICK_RESUME"]])
        spawn = bridge.DEFAULT_HALL_SPAWN
        position = struct.unpack("<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        for a, b in zip(position, spawn):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(
            struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
            bridge.HALL_SPAWN_YAW, places=6)
        self.assertEqual(struct.unpack("<H", bytes(machine.mem_read(
            data + bridge._H2103_DATA["pending"], 2)))[0], 0)

    def _tick_only_pieces(self):
        """Helper-piece indices the native tick supersedes (from the manifest)."""
        manifest = json.loads(NATIVE_MANIFEST_2103.read_text(encoding="utf-8"))
        hook = next(entry for entry in manifest if entry["id"] == "slash_prefix.tick")
        excluded = {patch for _mod, patch in hook["exclude_patches"]}
        self.assertIn("tick-hook", excluded)
        indices = {index for index in range(len(bridge._HELPER_2103_PIECES))
                   if f"spawn-helper-{index}" in excluded}
        self.assertTrue(indices)
        # The helper is one instruction stream placed piece by piece: the tick
        # entry sits in one piece and every piece placed after it holds only
        # tick code, while the pieces up to it carry the dispatch, /hub, /hall,
        # /fly and /spawn code the chat stub still jumps to.
        tick_at = bridge._HELPER_2103_OFFSETS["tick"]
        owner = next(index for index, (address, blob)
                     in enumerate(bridge._HELPER_2103_PIECES)
                     if address <= tick_at < address + len(blob))
        # When the tick starts exactly at a piece boundary that whole piece is
        # tick code (the guard grew into the previous piece), so it is excluded
        # too; otherwise the owner piece still holds chat code before the tick.
        first = owner if tick_at == bridge._HELPER_2103_PIECES[owner][0] else owner + 1
        self.assertEqual(indices, set(range(first, len(bridge._HELPER_2103_PIECES))))
        return indices

    def test_2103_native_tick_superseded_pieces_are_not_needed_by_chat(self):
        """Zeroing the pieces the native tick replaces changes nothing else.

        The helper is one instruction stream split over the caves; the tick is
        its tail.  With the native tick selected those tail pieces are not
        written, so every other chat-chain path must be byte-identical.
        """
        tick_only = self._tick_only_pieces()
        try:
            for text in (b"/hub", b"/hall", b"/fly", b"/spawn", b"/summon pig",
                         b"/cc", b"/foo", b"//set stone", b".hub"):
                with self.subTest(text=text):
                    self.ZERO_PIECES = ()
                    expected = self._run_chat(text)
                    self.ZERO_PIECES = tick_only
                    self.assertEqual(self._run_chat(text), expected)
        finally:
            self.ZERO_PIECES = ()


class SlashPrefix2301Tests(unittest.TestCase):
    """Emulate the 2301 chain (build 2301 table) with stubbed client calls."""

    H = bridge._H2301
    CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000
    #: Helper-piece indices emulated as unpatched zeros (the native tick
    #: supersedes some of them; see the exclusion test).
    ZERO_PIECES = ()

    def _machine(self, routing="local"):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = set()
        addresses = [self.H["STUB_ADDRESS"], self.H["SHARED_ROUTER_ADDRESS"],
                     self.H["ROUTE_STUB_ADDRESS"], self.H["CLEAR_STUB_ADDRESS"],
                     self.H["REPLACE_STUB_ADDRESS"], self.H["TRAMPOLINE_ADDRESS"],
                     self.H["DECLINE_MARK_STUB_ADDRESS"], self.H["DECLINE_CALL_STUB_ADDRESS"],
                     self.H["DECLINE_CLIENT_ADDRESS"], self.H["DECLINE_FLAG_ADDRESS"],
                     self.H["DECLINE_LEN_ADDRESS"], self.H["SPAWN_STUB_ADDRESS"],
                     self.H["WE_STUB_ADDRESS"], self.H["LOCAL_SCAN_ADDRESS"],
                     self.H["MISS_ROUTER_ADDRESS"], self.H["LOCAL_TABLE_ADDRESS"],
                     self.H["HELPER_DATA_ADDRESS"], self.H["SLOT_CLIENT"],
                     self.H["SLOT_SITE"], self.H["SLOT_CONT"],
                     self.H["DISPATCH_STUB_ADDRESS"]] + [a for a, _d in bridge._HELPER_2301_PIECES]
        for address in addresses:
            pages.add(address & ~0xFFF)
        for address in (self.H["TRIM"], self.H["PRINTER"], self.H["MODE_APPLY"],
                        self.H["DISPATCHER"], self.H["RESUME"], self.H["EPILOGUE"],
                        self.H["TICK_RESUME"], self.H["ROUTE_CHAT"],
                        self.H["ROUTE_COMMAND"], self.H["DECLINE_CLEANUP"],
                        self.H["CLEARCHAT_STR"]):
            pages.add(address & ~0xFFF)
        for page in sorted(pages):
            machine.mem_map(page, 0x1000)
        machine.mem_map(self.CLIENT, 0x20000)
        machine.mem_map(self.TEXT, 0x4000)
        machine.mem_map(0x40000000, 0x4000)
        for index, (address, blob) in enumerate(bridge._HELPER_2301_PIECES):
            machine.mem_write(address, bytes(len(blob))
                              if index in self.ZERO_PIECES else blob)
        machine.mem_write(self.H["HELPER_DATA_ADDRESS"], bytes(bridge._HELPER_2301_DATA_BLOCK))
        machine.mem_write(self.H["STUB_ADDRESS"], bridge._make_main_stub_2301(routing))
        machine.mem_write(self.H["LOCAL_SCAN_ADDRESS"], bridge._LOCAL_SCAN_2301)
        machine.mem_write(self.H["MISS_ROUTER_ADDRESS"], bridge._MISS_ROUTER_2301)
        machine.mem_write(self.H["SEND_REPLAY_ADDRESS"], bridge._SEND_REPLAY_2301)
        machine.mem_write(self.H["SHARED_ROUTER_ADDRESS"], bridge._SHARED_ROUTER_2301)
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"], bridge._make_spawn_stub_2301())
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"] + len(bridge._make_spawn_stub_2301()),
                          bridge._make_gold_jump_2301())
        machine.mem_write(self.H["WE_STUB_ADDRESS"], bridge._make_we_stub_2301())
        machine.mem_write(self.H["CLEAR_STUB_ADDRESS"], bridge._make_clear_stub_2301())
        machine.mem_write(self.H["REPLACE_STUB_ADDRESS"], bridge._make_router_2301(routing))
        machine.mem_write(self.H["TRAMPOLINE_ADDRESS"], bridge._make_trampoline_2301())
        machine.mem_write(self.H["CLEARCHAT_STR"], b"/clearchat\0")
        return machine

    def _run_chat(self, text, realm=0, flag=0, fly_cap=1, position=(1.0, 2.0, 3.0),
                  spawn=(12.5, 65.0, 34.5), hub_flag=None):
        machine = self._machine()
        client, input_ptr, stack = self.CLIENT, self.TEXT, self.STACK
        machine.mem_write(input_ptr, text + b"\0" * 4)
        machine.mem_write(client + self.H["SPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["RESPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", *position))
        machine.mem_write(client + self.H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + self.H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", realm))
        machine.mem_write(client + self.H["COINS"], struct.pack("<I", 7))
        machine.mem_write(client + self.H["FLY_CAP"], bytes([fly_cap]))
        machine.mem_write(client + self.H["FLY_TOGGLE"], b"\x00")
        data = self.H["HELPER_DATA_ADDRESS"]
        machine.mem_write(data + bridge._H2301_DATA["hub_flag"],
                          bytes([flag if hub_flag is None else hub_flag]))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        observed = {"prints": [], "modes": [], "dispatches": [], "end": None}

        def fake_ret(uc):
            rsp = uc.reg_read(UC_X86_REG_RSP)
            target = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, target)

        def on_instruction(uc, address, size, userdata):
            if address == self.H["RESUME"]:
                observed["end"] = "resume"
                uc.emu_stop()
            elif address == self.H["EPILOGUE"]:
                observed["end"] = "epilogue"
                uc.emu_stop()
            elif address == self.H["TRIM"]:
                uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))
                fake_ret(uc)
            elif address == self.H["PRINTER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                fake_ret(uc)
            elif address == self.H["MODE_APPLY"]:
                observed["modes"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX),
                                          uc.reg_read(UC_X86_REG_R8)))
                fake_ret(uc)
            elif address == self.H["DISPATCHER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["dispatches"].append(bytes(uc.mem_read(rdx, r8)))
                uc.reg_write(UC_X86_REG_RAX, 0)
                fake_ret(uc)

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.reg_write(UC_X86_REG_RCX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.emu_start(self.H["STUB_ADDRESS"], 0, count=20000)
        observed["text"] = bytes(machine.mem_read(input_ptr, len(text) + 4))
        observed["position"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        observed["spawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["SPAWN"], 12)))
        observed["respawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["RESPAWN"], 12)))
        observed["coins"] = struct.unpack(
            "<I", bytes(machine.mem_read(client + self.H["COINS"], 4)))[0]
        observed["fly_toggle"] = bytes(machine.mem_read(client + self.H["FLY_TOGGLE"], 1))[0]
        observed["hub_flag"] = bytes(machine.mem_read(
            data + bridge._H2301_DATA["hub_flag"], 1))[0]
        observed["pending"] = struct.unpack("<H", bytes(machine.mem_read(
            data + bridge._H2301_DATA["pending"], 2)))[0]
        observed["look"] = (struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
                            struct.unpack("<f", bytes(machine.mem_read(client + self.H["PITCH"], 4)))[0])
        return observed

    def test_2301_table_is_declared_and_fits(self):
        table = bridge.BUILDS["2301"]["slash-prefix"]
        self.assertEqual(table["SOURCE_SHA256"],
                         "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9")
        self.assertLessEqual(len(bridge._make_main_stub_2301()), 0xAC)
        self.assertLessEqual(len(bridge._make_we_stub_2301()), 0x80)
        self.assertLessEqual(len(bridge._make_clear_stub_2301()),
                             bridge._H2301["REPLACE_STUB_ADDRESS"]
                             - bridge._H2301["CLEAR_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_router_2301()),
                             bridge._H2301["TRAMPOLINE_ADDRESS"]
                             - bridge._H2301["REPLACE_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_trampoline_2301()),
                             0x14344B000 - bridge._H2301["TRAMPOLINE_ADDRESS"])
        self.assertEqual(len(bridge._make_tick_jump_2301()), 7)
        self.assertEqual(len(bridge._make_replace_jump_2301()), 6)
        self.assertEqual(sum(len(d) for _a, d in bridge._HELPER_2301_PIECES)
                         + len(bridge._HELPER_2301_DATA_BLOCK), table["HELPER_SIZE"])

    def test_2301_single_slash_becomes_dot(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/home", b".home"), (b"/", b".")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2301_double_slash_strips_one(self):
        for text, expected in ((b"//foo", b"/foo"), (b"//tp 1 2 3", b"/tp 1 2 3"),
                               (b"//pos1", b".pos1"), (b"//set stone", b".set stone"),
                               (b"//undo 2", b".undo 2")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2301_plain_text_is_untouched(self):
        for text in (b"", b"hello", b".tp 1 2 3"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(text)], text)

    def test_2301_hub_and_hall_arm_the_snap(self):
        got = self._run_chat(b"/hub")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b"/hall")
        self.assertEqual(got["text"][:5], b".hall")
        self.assertEqual(got["hub_flag"], 2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2301_edit_arms_outside_the_hub_and_forwards_inside(self):
        # /edit and .edit keep the line and arm the arrival snap outside the
        # Hub (a Home -> edit join lands on the Hub spawn).
        for text in (b".edit", b"/edit"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["pending"], bridge._ARM_TICKS)
                self.assertEqual(got["prints"], [])
        # Inside OUR Hub the line is still forwarded to the server (it may
        # re-open edit mode) but no snap is armed: the player stays put.
        got = self._run_chat(b".edit", realm=2, flag=1)
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["pending"], 0)
        self.assertEqual(got["prints"], [])
        got = self._run_chat(b".hub", realm=1, flag=1)
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["prints"], [])
        self.assertEqual(got["pending"], 0)

    def test_2301_hub_in_our_hub_is_forwarded_without_a_snap(self):
        # The server owns the reply: /hub in the read-only Hub answers
        # "Already in the Hub." and /hub in /edit reloads the Hub read-only.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=1, flag=1)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:4], b".hub")
                self.assertEqual(got["prints"], [])
                self.assertEqual(got["pending"], 0)

    def test_2301_hub_dimension_counts_as_our_hub(self):
        # The native tick sets the same Hub flag in the Hub DIMENSION (realm
        # 2, key "hub"), so there too the line is forwarded without a snap.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=2, flag=1)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:4], b".hub")
                self.assertEqual(got["prints"], [])
                self.assertEqual(got["pending"], 0)
        # Another dimension (flag 0) arms the snap like any other realm.
        got = self._run_chat(b"/hub", realm=2, flag=0)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        # The real Hall (flag 2) still arms: /hub must leave it.
        got = self._run_chat(b"/hub", realm=1, flag=2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2301_spawn_uses_the_stored_spawn(self):
        got = self._run_chat(b"/spawn")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["position"], (12.5, 65.0, 34.5))
        self.assertEqual(got["prints"], [b"\xc2\xa7aRespawned."])
        # The /hub facing (2026-12-30, the user: "make /spawn actually rotate the same
        # way as our /hub does"): yaw +pi/2 as the snap tick writes it, pitch 0.
        self.assertEqual(struct.pack("<f", got["look"][0]), bytes.fromhex("db0fc93f"))
        self.assertEqual(got["look"][1], 0.0)
        # In the Hub the same command uses the Hall spawn point - and the same facing.
        got = self._run_chat(b"/spawn", realm=1)
        self.assertEqual(struct.pack("<fff", *got["position"]), struct.pack("<fff", *bridge.DEFAULT_HALL_SPAWN))
        self.assertEqual(struct.pack("<f", got["look"][0]), bytes.fromhex("db0fc93f"))
        self.assertEqual(got["look"][1], 0.0)

    def test_2301_fly_and_gold_and_modes(self):
        got = self._run_chat(b"/fly")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["fly_toggle"], 1)
        self.assertEqual(got["prints"], [b"\xc2\xa7aFlying."])
        got = self._run_chat(b"/fly", fly_cap=0)
        self.assertEqual(got["prints"], [b"\xc2\xa7cYou can't fly here."])
        got = self._run_chat(b"/gold 123")
        self.assertEqual(got["coins"], 123)
        self.assertEqual(got["prints"], [b"\xc2\xa7aGold set."])
        # `/c` (exactly) is the server's `.c` on 2301: rewritten and resumed so
        # the server toggles the mode and answers with game_mode. The client's
        # local mode apply is a creative the server never learns about (dev
        # 2026-12-27: "/edit then /c didnt put me in creative edit mode").
        got = self._run_chat(b"/c")
        self.assertEqual((got["end"], got["text"][:2], got["modes"]),
                         ("resume", b".c", []))
        got = self._run_chat(b"/C")
        # Only the slash is rewritten; the server folds the command's case.
        self.assertEqual((got["end"], got["text"][:2], got["modes"]),
                         ("resume", b".C", []))
        self.assertEqual(self._run_chat(b"/s")["modes"], [(self.CLIENT, 0, 0)])

    def test_2301_summon_and_clearchat_aliases(self):
        got = self._run_chat(b"/summon pig")
        self.assertEqual(got["text"][:6], b".s pig")
        got = self._run_chat(b"/clearchat")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["dispatches"], [])
        for text in (b"/cc", b"/cls"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "epilogue")
                self.assertEqual(got["dispatches"], [b"/clearchat"])

    def test_2301_router_routes_replace_copy_paste(self):
        for text, expected in ((b"/replace stone", b".replace stone"),
                               (b"/copy", b".copy"), (b"/paste -a", b".paste -a"),
                               (b"/REPLACE", b".REPLACE")):
            with self.subTest(text=text):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address, size in ((bridge._H2301["REPLACE_STUB_ADDRESS"] & ~0xFFF, 0x2000),
                                      (0x40000000, 0x4000), (self.TEXT, 0x4000),
                                      (bridge._H2301["CHAT_PATH"] & ~0xFFF, 0x2000)):
                    machine.mem_map(address, size)
                machine.mem_write(bridge._H2301["REPLACE_STUB_ADDRESS"],
                                  bridge._make_router_2301())
                machine.mem_write(self.TEXT, text + b"\0")
                machine.reg_write(UC_X86_REG_RSP, 0x40001000)
                machine.reg_write(UC_X86_REG_RAX, self.TEXT)
                machine.reg_write(UC_X86_REG_RDX, len(text))
                ends = []

                def hook(uc, address, size, userdata):
                    if address in (bridge._H2301["CHAT_PATH"], bridge._H2301["REPLACE_RESUME"]):
                        ends.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, hook)
                machine.emu_start(bridge._H2301["REPLACE_STUB_ADDRESS"], 0, count=500)
                self.assertEqual(ends, [bridge._H2301["CHAT_PATH"]])
                self.assertEqual(bytes(machine.mem_read(self.TEXT, len(expected))), expected)

    def test_2301_tick_snaps_to_the_hall_spawn_once(self):
        machine = self._machine()
        client, data = self.CLIENT, self.H["HELPER_DATA_ADDRESS"]
        machine.mem_write(data + bridge._H2301_DATA["hub_flag"], b"\x00")
        machine.mem_write(data + bridge._H2301_DATA["pending"], struct.pack("<H", 5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", 1))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.reg_write(UC_X86_REG_R15, client)
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        ends = []

        def hook(uc, address, size, userdata):
            if address == self.H["TICK_RESUME"]:
                ends.append(address)
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, hook)
        machine.emu_start(bridge._h2301_at("tick"), 0, count=2000)
        self.assertEqual(ends, [self.H["TICK_RESUME"]])
        spawn = bridge.DEFAULT_HALL_SPAWN
        position = struct.unpack("<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        for a, b in zip(position, spawn):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(
            struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
            bridge.HALL_SPAWN_YAW, places=6)
        self.assertEqual(struct.unpack("<H", bytes(machine.mem_read(
            data + bridge._H2301_DATA["pending"], 2)))[0], 0)

    def test_2301_client_fields_are_pinned(self):
        """Every 2301 client field, ported from its own instruction."""
        h = bridge._H2301
        self.assertEqual(h["POSITION"], 0x19EF4)
        self.assertEqual(h["PREVIOUS"], 0x19F00)
        self.assertEqual(h["VELOCITY"], 0x19F0C)
        self.assertEqual(h["YAW"], 0x19F18)
        self.assertEqual(h["PITCH"], 0x19F1C)
        self.assertEqual(h["SPAWN"], 0x19FFC)       # drive 0x14010f38d / 0x1402ab992
        self.assertEqual(h["SPAWN_Z"], 0x1A004)
        self.assertEqual(h["RESPAWN"], 0x19E04)     # drive 0x14003f8ea
        self.assertEqual(h["REALM"], 0xB510)         # 0x1400eedec
        self.assertEqual(h["REALM_KEY_PTR"], 0xB520)  # 0x1400eee1b
        self.assertEqual(h["REALM_KEY_LEN"], 0xB528)  # 0x1400eee11
        self.assertEqual(h["COINS"], 0x1958)         # 0x1400462d2
        self.assertEqual(h["FLY_CAP"], 0x1A541)      # 0x140047de9
        self.assertEqual(h["FLY_TOGGLE"], 0x19FAF)

    def test_2301_helper_pieces_sit_in_their_caves(self):
        caves = [address for address, _capacity in self.H["HELPER_CAVES"]]
        spans = []
        for address, blob in bridge._HELPER_2301_PIECES:
            self.assertIn(address, caves)
            capacity = dict(self.H["HELPER_CAVES"])[address]
            self.assertLessEqual(len(blob), capacity)
            spans.append((address, address + len(blob)))
        spans.sort()
        for (start, stop), (next_start, _next_stop) in zip(spans, spans[1:]):
            self.assertLessEqual(stop, next_start)

    def test_2301_stubs_fit_their_slots(self):
        h = bridge._H2301
        self.assertLessEqual(len(bridge._make_main_stub_2301()), 0x80)
        self.assertLessEqual(len(bridge._make_shared_router_2301()), 0x1A)
        self.assertLessEqual(len(bridge._make_route_stub_2301()), 0x12)
        self.assertLessEqual(len(bridge._make_clear_stub_2301()),
                             h["REPLACE_STUB_ADDRESS"] - h["CLEAR_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_router_2301()),
                             h["TRAMPOLINE_ADDRESS"] - h["REPLACE_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_trampoline_2301()),
                             0x39)
        self.assertLessEqual(len(bridge._make_decline_mark_stub_2301()), 0x38)
        self.assertLessEqual(len(bridge._make_decline_call_stub_2301()), 0x38)
        self.assertLessEqual(len(bridge._make_dispatch_stub_2301()), 0x13)
        self.assertLessEqual(len(bridge._make_spawn_stub_2301()), 0xB7)
        self.assertLessEqual(len(bridge._make_gold_jump_2301()), 5)
        self.assertLessEqual(len(bridge._LOCAL_SCAN_2301), 0x74)
        self.assertLessEqual(len(bridge._MISS_ROUTER_2301), 0x6)
        self.assertEqual(len(bridge._make_tick_jump_2301()), 7)
        self.assertEqual(len(bridge._make_replace_jump_2301()), 6)


class SlashPrefix2801Tests(unittest.TestCase):
    """Emulate the 2801 chain (build 2801 table) with stubbed client calls."""

    H = bridge._H2801
    CLIENT, TEXT, STACK = 0x30000000, 0x50000000, 0x40001000
    #: Helper-piece indices emulated as unpatched zeros (the native tick
    #: supersedes some of them; see the exclusion test).
    ZERO_PIECES = ()

    def _machine(self, routing="local"):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = set()
        addresses = [self.H["STUB_ADDRESS"], self.H["SHARED_ROUTER_ADDRESS"],
                     self.H["ROUTE_STUB_ADDRESS"], self.H["CLEAR_STUB_ADDRESS"],
                     self.H["REPLACE_STUB_ADDRESS"], self.H["TRAMPOLINE_ADDRESS"],
                     self.H["DECLINE_MARK_STUB_ADDRESS"], self.H["DECLINE_CALL_STUB_ADDRESS"],
                     self.H["DECLINE_CLIENT_ADDRESS"], self.H["DECLINE_FLAG_ADDRESS"],
                     self.H["DECLINE_LEN_ADDRESS"], self.H["SPAWN_STUB_ADDRESS"],
                     self.H["WE_STUB_ADDRESS"], self.H["LOCAL_SCAN_ADDRESS"],
                     self.H["MISS_ROUTER_ADDRESS"], self.H["LOCAL_TABLE_ADDRESS"],
                     self.H["HELPER_DATA_ADDRESS"], self.H["SLOT_CLIENT"],
                     self.H["SLOT_SITE"], self.H["SLOT_CONT"],
                     self.H["DISPATCH_STUB_ADDRESS"]] + [a for a, _d in bridge._HELPER_2801_PIECES]
        for address in addresses:
            pages.add(address & ~0xFFF)
        for address in (self.H["TRIM"], self.H["PRINTER"], self.H["MODE_APPLY"],
                        self.H["DISPATCHER"], self.H["RESUME"], self.H["EPILOGUE"],
                        self.H["TICK_RESUME"], self.H["ROUTE_CHAT"],
                        self.H["ROUTE_COMMAND"], self.H["DECLINE_CLEANUP"],
                        self.H["CLEARCHAT_STR"]):
            pages.add(address & ~0xFFF)
        for page in sorted(pages):
            machine.mem_map(page, 0x1000)
        # Unicorn translates a hooked block until it hits the end of the
        # mapped region: a block starting in the last 0x100 bytes of a 0x1000
        # mapping (the 2801 PRINTER is at 0x1403C5F60, 0xA0 bytes before the
        # page end) tries to fetch the next page and fails with
        # UC_ERR_FETCH_UNMAPPED even though the hook would have redirected it.
        # Map the following page too so every slot page has a readable
        # successor.
        for page in sorted(pages):
            if page + 0x1000 not in pages:
                machine.mem_map(page + 0x1000, 0x1000)
        machine.mem_map(self.CLIENT, 0x20000)
        machine.mem_map(self.TEXT, 0x4000)
        machine.mem_map(0x40000000, 0x4000)
        for index, (address, blob) in enumerate(bridge._HELPER_2801_PIECES):
            machine.mem_write(address, bytes(len(blob))
                              if index in self.ZERO_PIECES else blob)
        machine.mem_write(self.H["HELPER_DATA_ADDRESS"], bytes(bridge._HELPER_2801_DATA_BLOCK))
        machine.mem_write(self.H["STUB_ADDRESS"], bridge._make_main_stub_2801(routing))
        machine.mem_write(self.H["LOCAL_SCAN_ADDRESS"], bridge._LOCAL_SCAN_2801)
        machine.mem_write(self.H["MISS_ROUTER_ADDRESS"], bridge._MISS_ROUTER_2801)
        machine.mem_write(self.H["SEND_REPLAY_ADDRESS"], bridge._SEND_REPLAY_2801)
        machine.mem_write(self.H["SHARED_ROUTER_ADDRESS"], bridge._SHARED_ROUTER_2801)
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"], bridge._make_spawn_stub_2801())
        machine.mem_write(self.H["SPAWN_STUB_ADDRESS"] + len(bridge._make_spawn_stub_2801()),
                          bridge._make_gold_jump_2801())
        machine.mem_write(self.H["WE_STUB_ADDRESS"], bridge._make_we_stub_2801())
        machine.mem_write(self.H["CLEAR_STUB_ADDRESS"], bridge._make_clear_stub_2801())
        machine.mem_write(self.H["REPLACE_STUB_ADDRESS"], bridge._make_router_2801(routing))
        machine.mem_write(self.H["TRAMPOLINE_ADDRESS"], bridge._make_trampoline_2801())
        machine.mem_write(self.H["CLEARCHAT_STR"], b"/clearchat\0")
        return machine

    def _run_chat(self, text, realm=0, flag=0, fly_cap=1, position=(1.0, 2.0, 3.0),
                  spawn=(12.5, 65.0, 34.5), hub_flag=None):
        machine = self._machine()
        client, input_ptr, stack = self.CLIENT, self.TEXT, self.STACK
        machine.mem_write(input_ptr, text + b"\0" * 4)
        machine.mem_write(client + self.H["SPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["RESPAWN"], struct.pack("<fff", *spawn))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", *position))
        machine.mem_write(client + self.H["PREVIOUS"], struct.pack("<fff", 4.0, 5.0, 6.0))
        machine.mem_write(client + self.H["VELOCITY"], struct.pack("<fff", 7.0, 8.0, 9.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", realm))
        machine.mem_write(client + self.H["COINS"], struct.pack("<I", 7))
        machine.mem_write(client + self.H["FLY_CAP"], bytes([fly_cap]))
        machine.mem_write(client + self.H["FLY_TOGGLE"], b"\x00")
        data = self.H["HELPER_DATA_ADDRESS"]
        machine.mem_write(data + bridge._H2801_DATA["hub_flag"],
                          bytes([flag if hub_flag is None else hub_flag]))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        observed = {"prints": [], "modes": [], "dispatches": [], "end": None}

        def fake_ret(uc):
            rsp = uc.reg_read(UC_X86_REG_RSP)
            target = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
            uc.reg_write(UC_X86_REG_RSP, rsp + 8)
            uc.reg_write(UC_X86_REG_RIP, target)

        def on_instruction(uc, address, size, userdata):
            if address == self.H["RESUME"]:
                observed["end"] = "resume"
                uc.emu_stop()
            elif address == self.H["EPILOGUE"]:
                observed["end"] = "epilogue"
                uc.emu_stop()
            elif address == self.H["TRIM"]:
                uc.reg_write(UC_X86_REG_RAX, uc.reg_read(UC_X86_REG_RCX))
                fake_ret(uc)
            elif address == self.H["PRINTER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                fake_ret(uc)
            elif address == self.H["MODE_APPLY"]:
                observed["modes"].append((uc.reg_read(UC_X86_REG_RCX),
                                          uc.reg_read(UC_X86_REG_RDX),
                                          uc.reg_read(UC_X86_REG_R8)))
                fake_ret(uc)
            elif address == self.H["DISPATCHER"]:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["dispatches"].append(bytes(uc.mem_read(rdx, r8)))
                uc.reg_write(UC_X86_REG_RAX, 0)
                fake_ret(uc)

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.reg_write(UC_X86_REG_RCX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.emu_start(self.H["STUB_ADDRESS"], 0, count=20000)
        observed["text"] = bytes(machine.mem_read(input_ptr, len(text) + 4))
        observed["position"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        observed["spawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["SPAWN"], 12)))
        observed["respawn"] = struct.unpack(
            "<fff", bytes(machine.mem_read(client + self.H["RESPAWN"], 12)))
        observed["coins"] = struct.unpack(
            "<I", bytes(machine.mem_read(client + self.H["COINS"], 4)))[0]
        observed["fly_toggle"] = bytes(machine.mem_read(client + self.H["FLY_TOGGLE"], 1))[0]
        observed["hub_flag"] = bytes(machine.mem_read(
            data + bridge._H2801_DATA["hub_flag"], 1))[0]
        observed["pending"] = struct.unpack("<H", bytes(machine.mem_read(
            data + bridge._H2801_DATA["pending"], 2)))[0]
        observed["look"] = (struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
                            struct.unpack("<f", bytes(machine.mem_read(client + self.H["PITCH"], 4)))[0])
        return observed

    def test_2801_table_is_declared_and_fits(self):
        table = bridge.BUILDS["2801"]["slash-prefix"]
        self.assertEqual(table["SOURCE_SHA256"],
                         "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2")
        self.assertLessEqual(len(bridge._make_main_stub_2801()), 0xAC)
        self.assertLessEqual(len(bridge._make_we_stub_2801()), 0x80)
        self.assertLessEqual(len(bridge._make_clear_stub_2801()),
                             bridge._H2801["REPLACE_STUB_ADDRESS"]
                             - bridge._H2801["CLEAR_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_router_2801()),
                             bridge._H2801["TRAMPOLINE_ADDRESS"]
                             - bridge._H2801["REPLACE_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_trampoline_2801()),
                             0x143D3C000 - bridge._H2801["TRAMPOLINE_ADDRESS"])
        self.assertEqual(len(bridge._make_tick_jump_2801()), 7)
        self.assertEqual(len(bridge._make_replace_jump_2801()), 6)
        self.assertEqual(sum(len(d) for _a, d in bridge._HELPER_2801_PIECES)
                         + len(bridge._HELPER_2801_DATA_BLOCK), table["HELPER_SIZE"])

    def test_2801_single_slash_becomes_dot(self):
        for text, expected in ((b"/foo", b".foo"), (b"/tp 1 2 3", b".tp 1 2 3"),
                               (b"/home", b".home"), (b"/", b".")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2801_double_slash_strips_one(self):
        for text, expected in ((b"//foo", b"/foo"), (b"//tp 1 2 3", b"/tp 1 2 3"),
                               (b"//pos1", b".pos1"), (b"//set stone", b".set stone"),
                               (b"//undo 2", b".undo 2")):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(expected)], expected)

    def test_2801_plain_text_is_untouched(self):
        for text in (b"", b"hello", b".tp 1 2 3"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:len(text)], text)

    def test_2801_hub_and_hall_arm_the_snap(self):
        got = self._run_chat(b"/hub")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b".hub")
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        got = self._run_chat(b"/hall")
        self.assertEqual(got["text"][:5], b".hall")
        self.assertEqual(got["hub_flag"], 2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2801_edit_arms_outside_the_hub_and_forwards_inside(self):
        # /edit and .edit keep the line and arm the arrival snap outside the
        # Hub (a Home -> edit join lands on the Hub spawn).
        for text in (b".edit", b"/edit"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["pending"], bridge._ARM_TICKS)
                self.assertEqual(got["prints"], [])
        # Inside OUR Hub the line is still forwarded to the server (it may
        # re-open edit mode) but no snap is armed: the player stays put.
        got = self._run_chat(b".edit", realm=2, flag=1)
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["pending"], 0)
        self.assertEqual(got["prints"], [])
        got = self._run_chat(b".hub", realm=1, flag=1)
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["text"][:4], b".hub")
        self.assertEqual(got["prints"], [])
        self.assertEqual(got["pending"], 0)

    def test_2801_hub_in_our_hub_is_forwarded_without_a_snap(self):
        # The server owns the reply: /hub in the read-only Hub answers
        # "Already in the Hub." and /hub in /edit reloads the Hub read-only.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=1, flag=1)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:4], b".hub")
                self.assertEqual(got["prints"], [])
                self.assertEqual(got["pending"], 0)

    def test_2801_hub_dimension_counts_as_our_hub(self):
        # The native tick sets the same Hub flag in the Hub DIMENSION (realm
        # 2, key "hub"), so there too the line is forwarded without a snap.
        for text in (b"/hub", b".hub"):
            with self.subTest(text=text):
                got = self._run_chat(text, realm=2, flag=1)
                self.assertEqual(got["end"], "resume")
                self.assertEqual(got["text"][:4], b".hub")
                self.assertEqual(got["prints"], [])
                self.assertEqual(got["pending"], 0)
        # Another dimension (flag 0) arms the snap like any other realm.
        got = self._run_chat(b"/hub", realm=2, flag=0)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)
        # The real Hall (flag 2) still arms: /hub must leave it.
        got = self._run_chat(b"/hub", realm=1, flag=2)
        self.assertEqual(got["pending"], bridge._ARM_TICKS)

    def test_2801_spawn_uses_the_stored_spawn(self):
        got = self._run_chat(b"/spawn")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["position"], (12.5, 65.0, 34.5))
        self.assertEqual(got["prints"], [b"\xc2\xa7aRespawned."])
        # The /hub facing (2026-12-30, the user: "make /spawn actually rotate the same
        # way as our /hub does"): yaw +pi/2 as the snap tick writes it, pitch 0.
        self.assertEqual(struct.pack("<f", got["look"][0]), bytes.fromhex("db0fc93f"))
        self.assertEqual(got["look"][1], 0.0)
        # In the Hub the same command uses the Hall spawn point - and the same facing.
        got = self._run_chat(b"/spawn", realm=1)
        self.assertEqual(struct.pack("<fff", *got["position"]), struct.pack("<fff", *bridge.DEFAULT_HALL_SPAWN))
        self.assertEqual(struct.pack("<f", got["look"][0]), bytes.fromhex("db0fc93f"))
        self.assertEqual(got["look"][1], 0.0)

    def test_2801_fly_and_gold_and_modes(self):
        got = self._run_chat(b"/fly")
        self.assertEqual(got["end"], "epilogue")
        self.assertEqual(got["fly_toggle"], 1)
        self.assertEqual(got["prints"], [b"\xc2\xa7aFlying."])
        got = self._run_chat(b"/fly", fly_cap=0)
        self.assertEqual(got["prints"], [b"\xc2\xa7cYou can't fly here."])
        got = self._run_chat(b"/gold 123")
        self.assertEqual(got["coins"], 123)
        self.assertEqual(got["prints"], [b"\xc2\xa7aGold set."])
        # `/c` (exactly) is the server's `.c` on 2801: rewritten and resumed so
        # the server toggles the mode and answers with game_mode. The client's
        # local mode apply is a creative the server never learns about (dev
        # 2026-12-27: "/edit then /c didnt put me in creative edit mode").
        got = self._run_chat(b"/c")
        self.assertEqual((got["end"], got["text"][:2], got["modes"]),
                         ("resume", b".c", []))
        got = self._run_chat(b"/C")
        # Only the slash is rewritten; the server folds the command's case.
        self.assertEqual((got["end"], got["text"][:2], got["modes"]),
                         ("resume", b".C", []))
        self.assertEqual(self._run_chat(b"/s")["modes"], [(self.CLIENT, 0, 0)])

    def test_2801_summon_and_clearchat_aliases(self):
        got = self._run_chat(b"/summon pig")
        self.assertEqual(got["text"][:6], b".s pig")
        got = self._run_chat(b"/clearchat")
        self.assertEqual(got["end"], "resume")
        self.assertEqual(got["dispatches"], [])
        for text in (b"/cc", b"/cls"):
            with self.subTest(text=text):
                got = self._run_chat(text)
                self.assertEqual(got["end"], "epilogue")
                self.assertEqual(got["dispatches"], [b"/clearchat"])

    def test_2801_router_routes_replace_copy_paste(self):
        for text, expected in ((b"/replace stone", b".replace stone"),
                               (b"/copy", b".copy"), (b"/paste -a", b".paste -a"),
                               (b"/REPLACE", b".REPLACE")):
            with self.subTest(text=text):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address, size in ((bridge._H2801["REPLACE_STUB_ADDRESS"] & ~0xFFF, 0x2000),
                                      (0x40000000, 0x4000), (self.TEXT, 0x4000),
                                      (bridge._H2801["CHAT_PATH"] & ~0xFFF, 0x2000)):
                    machine.mem_map(address, size)
                machine.mem_write(bridge._H2801["REPLACE_STUB_ADDRESS"],
                                  bridge._make_router_2801())
                machine.mem_write(self.TEXT, text + b"\0")
                machine.reg_write(UC_X86_REG_RSP, 0x40001000)
                machine.reg_write(UC_X86_REG_RAX, self.TEXT)
                machine.reg_write(UC_X86_REG_RDX, len(text))
                ends = []

                def hook(uc, address, size, userdata):
                    if address in (bridge._H2801["CHAT_PATH"], bridge._H2801["REPLACE_RESUME"]):
                        ends.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, hook)
                machine.emu_start(bridge._H2801["REPLACE_STUB_ADDRESS"], 0, count=500)
                self.assertEqual(ends, [bridge._H2801["CHAT_PATH"]])
                self.assertEqual(bytes(machine.mem_read(self.TEXT, len(expected))), expected)

    def test_2801_decline_mark_skips_the_local_dot_echo(self):
        """The 2801 mark stub sets the forward flag, saves the length and
        jumps to the epilogue instead of the stock `<Player> .xyz` printer."""
        h = self.H
        stub = bridge._make_decline_mark_stub_2801()
        self.assertLessEqual(len(stub), 0x38)
        for text, want_flag in ((b".hub", 1), (b"hello", 0)):
            with self.subTest(text=text):
                machine = self._machine()
                machine.mem_write(self.TEXT, text + b"\0" * 4)
                machine.mem_write(self.STACK + h["DECLINE_TEXT_SLOT"],
                                   struct.pack("<Q", self.TEXT))
                machine.mem_write(self.STACK + h["DECLINE_LEN_SLOT"],
                                   struct.pack("<Q", len(text)))
                machine.mem_write(h["DECLINE_MARK_STUB_ADDRESS"], stub)
                machine.mem_write(h["DECLINE_FLAG_ADDRESS"], b"\x00")
                machine.mem_write(h["DECLINE_LEN_ADDRESS"], bytes(8))
                ends, prints = [], []

                def on_instruction(uc, address, size, userdata):
                    if address in (h["EPILOGUE"], h["DECLINE_MARK_RESUME"]):
                        ends.append(address)
                        uc.emu_stop()
                    elif address == h["PRINTER"]:
                        prints.append(bytes(uc.mem_read(
                            uc.reg_read(UC_X86_REG_RDX),
                            uc.reg_read(UC_X86_REG_R8))))

                machine.hook_add(UC_HOOK_CODE, on_instruction)
                machine.reg_write(UC_X86_REG_RSP, self.STACK)
                machine.emu_start(h["DECLINE_MARK_STUB_ADDRESS"], 0, count=500)
                self.assertEqual(ends, [h["EPILOGUE"]])
                self.assertEqual(prints, [])
                self.assertEqual(
                    machine.mem_read(h["DECLINE_FLAG_ADDRESS"], 1)[0], want_flag)
                saved_len = struct.unpack("<Q", bytes(machine.mem_read(
                    h["DECLINE_LEN_ADDRESS"], 8)))[0]
                self.assertEqual(saved_len, len(text) if want_flag else 0)

    def test_2801_tick_snaps_to_the_hall_spawn_once(self):
        machine = self._machine()
        client, data = self.CLIENT, self.H["HELPER_DATA_ADDRESS"]
        machine.mem_write(data + bridge._H2801_DATA["hub_flag"], b"\x00")
        machine.mem_write(data + bridge._H2801_DATA["pending"], struct.pack("<H", 5))
        machine.mem_write(client + self.H["REALM"], struct.pack("<i", 1))
        machine.mem_write(client + self.H["POSITION"], struct.pack("<fff", 1.0, 2.0, 3.0))
        machine.mem_write(client + self.H["YAW"], struct.pack("<f", 0.25))
        machine.mem_write(client + self.H["PITCH"], struct.pack("<f", 0.5))
        machine.reg_write(UC_X86_REG_R15, client)
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        ends = []

        def hook(uc, address, size, userdata):
            if address == self.H["TICK_RESUME"]:
                ends.append(address)
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, hook)
        machine.emu_start(bridge._h2801_at("tick"), 0, count=2000)
        self.assertEqual(ends, [self.H["TICK_RESUME"]])
        spawn = bridge.DEFAULT_HALL_SPAWN
        position = struct.unpack("<fff", bytes(machine.mem_read(client + self.H["POSITION"], 12)))
        for a, b in zip(position, spawn):
            self.assertAlmostEqual(a, b, places=3)
        self.assertAlmostEqual(
            struct.unpack("<f", bytes(machine.mem_read(client + self.H["YAW"], 4)))[0],
            bridge.HALL_SPAWN_YAW, places=6)
        self.assertEqual(struct.unpack("<H", bytes(machine.mem_read(
            data + bridge._H2801_DATA["pending"], 2)))[0], 0)

    def test_2801_client_fields_are_pinned(self):
        """Every 2801 client field, ported from its own instruction."""
        h = bridge._H2801
        self.assertEqual(h["POSITION"], 0x1BC50)    # 0x140105802 / 0x14008ca10
        self.assertEqual(h["PREVIOUS"], 0x1BC5C)    # 0x140105802
        self.assertEqual(h["VELOCITY"], 0x1BC68)     # 0x140105882 / 0x14008ce1d
        self.assertEqual(h["YAW"], 0x1BC74)          # 0x14010560c / 0x1404afe01
        self.assertEqual(h["PITCH"], 0x1BC78)        # 0x140105748
        self.assertEqual(h["SPAWN"], 0x1BD6C)       # 0x140075034 / 0x1405140e3
        self.assertEqual(h["SPAWN_Z"], 0x1BD74)     # 0x14007502c / 0x1405140d9
        self.assertEqual(h["RESPAWN"], 0x1BB1C)     # 0x14004b32a
        self.assertEqual(h["REALM"], 0x40D0)         # 0x140127e57
        self.assertEqual(h["REALM_KEY_PTR"], 0x40E0)  # 0x140134339
        self.assertEqual(h["REALM_KEY_LEN"], 0x40E8)  # 0x140134330
        self.assertEqual(h["RESPAWN_Z"], 0x1BB24)   # 0x14004b332
        self.assertEqual(h["COINS"], 0x19B50)        # coin add 0x1400533b0
        self.assertEqual(h["FLY_CAP"], 0x1C299)      # 0x1401c1e51 / 0x140434600
        self.assertEqual(h["FLY_TOGGLE"], 0x1BD13)   # 0x1401058a5

    def test_2801_helper_pieces_sit_in_their_caves(self):
        caves = [address for address, _capacity in self.H["HELPER_CAVES"]]
        spans = []
        for address, blob in bridge._HELPER_2801_PIECES:
            self.assertIn(address, caves)
            capacity = dict(self.H["HELPER_CAVES"])[address]
            self.assertLessEqual(len(blob), capacity)
            spans.append((address, address + len(blob)))
        spans.sort()
        for (start, stop), (next_start, _next_stop) in zip(spans, spans[1:]):
            self.assertLessEqual(stop, next_start)

    def test_2801_stubs_fit_their_slots(self):
        h = bridge._H2801
        self.assertLessEqual(len(bridge._make_main_stub_2801()), 0x80)
        self.assertLessEqual(len(bridge._make_shared_router_2801()), 0x1A)
        self.assertLessEqual(len(bridge._make_route_stub_2801()), 0x13)
        # The route stub ends where the helper stream's .xdata run starts.
        self.assertEqual(h["ROUTE_STUB_ADDRESS"] + len(bridge._make_route_stub_2801()),
                         h["HELPER_CAVES"][1][0])
        self.assertLessEqual(len(bridge._make_clear_stub_2801()),
                             h["REPLACE_STUB_ADDRESS"] - h["CLEAR_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_router_2801()),
                             h["TRAMPOLINE_ADDRESS"] - h["REPLACE_STUB_ADDRESS"])
        self.assertLessEqual(len(bridge._make_trampoline_2801()),
                             0x39)
        self.assertLessEqual(len(bridge._make_decline_mark_stub_2801()), 0x38)
        self.assertLessEqual(len(bridge._make_decline_call_stub_2801()), 0x38)
        self.assertLessEqual(len(bridge._make_dispatch_stub_2801()), 0x13)
        self.assertLessEqual(len(bridge._make_spawn_stub_2801()), 0xB7)
        self.assertLessEqual(len(bridge._make_gold_jump_2801()), 5)
        self.assertLessEqual(len(bridge._LOCAL_SCAN_2801), 0x74)
        self.assertLessEqual(len(bridge._MISS_ROUTER_2801), 0x6)
        self.assertEqual(len(bridge._make_tick_jump_2801()), 7)
        self.assertEqual(len(bridge._make_replace_jump_2801()), 6)


    def test_2801_route_stub_widens_to_dot_and_slash(self):
        """The chat-route stub accepts '.' and '/' (r12 is the text pointer on 2801)."""
        from unicorn.x86_const import UC_X86_REG_R12
        h = bridge._H2801
        for text, expect in ((b"/foo", h["ROUTE_COMMAND"]),
                              (b".foo", h["ROUTE_COMMAND"]),
                              (b"hello", h["ROUTE_CHAT"])):
            with self.subTest(text=text):
                machine = Uc(UC_ARCH_X86, UC_MODE_64)
                for address in {h["ROUTE_STUB_ADDRESS"] & ~0xFFF,
                                 h["ROUTE_COMMAND"] & ~0xFFF,
                                 h["ROUTE_CHAT"] & ~0xFFF,
                                 self.TEXT}:
                    machine.mem_map(address, 0x1000)
                machine.mem_write(h["ROUTE_STUB_ADDRESS"], bridge._make_route_stub_2801())
                machine.mem_write(self.TEXT, text + b"\0")
                machine.reg_write(UC_X86_REG_R12, self.TEXT)
                ends = []

                def hook(uc, address, size, userdata):
                    if address in (h["ROUTE_COMMAND"], h["ROUTE_CHAT"]):
                        ends.append(address)
                        uc.emu_stop()

                machine.hook_add(UC_HOOK_CODE, hook)
                machine.emu_start(h["ROUTE_STUB_ADDRESS"], 0, count=100)
                self.assertEqual(ends, [expect])

if __name__ == "__main__":
    unittest.main()
