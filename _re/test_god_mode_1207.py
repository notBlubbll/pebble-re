"""Offline tests for the 1602 `.godmode`/`.god` toggle and damage-immunity hook."""
import struct
import unittest

from mods.clientside.src import god_mode_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_RDI, UC_X86_REG_RSI,
                                   UC_X86_REG_RBX, UC_X86_REG_R11, UC_X86_REG_R15,
                                   UC_X86_REG_R14, UC_X86_REG_R13, UC_X86_REG_RSP,
                                   UC_X86_REG_RIP)
except ImportError:
    Uc = None

from mods.clientside.src import builds

MSG_ON = b"\xc2\xa7aGod mode enabled."
MSG_OFF = b"\xc2\xa7cGod mode disabled."
MSG_HEAL = b"\xc2\xa7aHealed."


class GodModeValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_stub_fits_the_tail_budget(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x142B8E910)
        self.assertEqual(bridge.DAMAGE_OFFSET, 0x13C)
        self.assertEqual(bridge.FLAG_OFFSET, 0x19B)
        self.assertLessEqual(len(bridge.make_stub()), 0x1F0)
        self.assertEqual(len(bridge.make_stub()), len(bridge.STUB))
        self.assertEqual(bridge.make_stub(), bridge.STUB)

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
                              (0x30000000, 0x20000),
                              (0x40000000, 0x4000),
                              (0x50000000, 0x1000),
                              (bridge.PRINTER & ~0xfff, 0x2000),
                              (bridge.MAX_HEALTH & ~0xfff, 0x2000),
                              (bridge.EPILOGUE & ~0xfff, 0x2000),
                              (bridge.SPEED_HOOK & ~0xfff, 0x2000),
                              (bridge.DAMAGE_RESUME & ~0xfff, 0x2000),
                              (0x60000000, 0x1000)):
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
        machine.mem_write(client + bridge.HEALTH_OFFSET, struct.pack("<i", health))
        machine.mem_write(stack + 0x70, struct.pack("<Q", client))
        machine.reg_write(UC_X86_REG_R15, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": [], "end": None, "max_health_calls": []}

        def on_instruction(uc, address, size, userdata):
            if address == bridge.PRINTER:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.MAX_HEALTH:
                observed["max_health_calls"].append(uc.reg_read(UC_X86_REG_RCX))
                uc.reg_write(UC_X86_REG_RAX, max_health)
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (bridge.EPILOGUE, bridge.SPEED_HOOK, bridge.DOT_HOOK):
                observed["end"] = address
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=2000)
        observed["flag"] = bytes(machine.mem_read(stub + bridge.FLAG_OFFSET, 1))[0]
        observed["health"] = struct.unpack(
            "<i", bytes(machine.mem_read(client + bridge.HEALTH_OFFSET, 4)))[0]
        return observed

    def test_godmode_and_god_alias_toggle_and_consume_the_chat_line(self):
        base = {"max_health_calls": [], "health": 5}
        for text in (b".godmode", b"/godmode", b"/GODMODE", b".GODMODE",
                     b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   "):
            with self.subTest(text=text):
                on = self._run_chat(text)
                self.assertEqual(on, dict(base, prints=[MSG_ON],
                                          end=bridge.EPILOGUE, flag=1))
        for text in (b".godmode", b"/GODMODE", b".god", b"/god"):
            with self.subTest(text=text, flag=1):
                off = self._run_chat(text, flag=1)
                self.assertEqual(off, dict(base, prints=[MSG_OFF],
                                           end=bridge.EPILOGUE, flag=0))

    def test_dot_heal_sets_max_health_and_consumes_the_chat_line(self):
        base = {"prints": [MSG_HEAL], "end": bridge.EPILOGUE, "flag": 0,
                "max_health_calls": [0x30000000], "health": 28}
        for text in (b".heal", b"/heal", b".HEAL", b".heal now"):
            with self.subTest(text=text):
                self.assertEqual(self._run_chat(text, health=5), base)

    def test_other_chat_keeps_the_original_path(self):
        cases = {
            b"hello": bridge.SPEED_HOOK,
            b".godfoo": bridge.SPEED_HOOK,
            b".godmod": bridge.SPEED_HOOK,
            b".godmodex": bridge.SPEED_HOOK,
            b".godmodefoo": bridge.SPEED_HOOK,
            b".healx": bridge.SPEED_HOOK,
            b".tp 1 2 3": bridge.SPEED_HOOK,
            b"": bridge.DOT_HOOK,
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
            if address in (bridge.DAMAGE_RESUME, ret_target):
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


@unittest.skipIf(Uc is None, "unicorn package not installed")
class GodMode2001CodeTests(unittest.TestCase):
    """Emulate the 2001 table's stub with the 2001 register contract.

    Chat entry (0x140079466): rsi = text, rdi = len, rbx = client.
    Damage entry (0x140300760): rcx = client.
    """

    BUILD = "2001"
    ROUTER_ADDRESS = 0x1433C5BD4
    ROUTER_BYTES = None                   # from slash's 2001 table
    SLOT_ADDRESS = 0x1433CD1B2
    SHIFT = 0

    def setUp(self):
        self.t = builds.mod_table(bridge, self.BUILD)
        if self.t is None:
            self.skipTest(f"no {self.BUILD} table")
        self.stub_address = self.t.STUB_ADDRESS

    def _router_bytes(self):
        if self.ROUTER_BYTES is not None:
            return self.ROUTER_BYTES
        from mods.clientside.src import slash_prefix_1207 as slash
        return slash._SHARED_ROUTER_2001

    def _machine(self):
        shift = self.SHIFT
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = {}
        slot = () if self.SLOT_ADDRESS is None else ((self.SLOT_ADDRESS + shift, 0x1000),)
        for address, size in ((self.stub_address + shift, 0x2000),
                              (self.ROUTER_ADDRESS + shift, 0x2000),
                              *slot,
                              (0x30000000, 0x20000),
                              (0x40000000, 0x4000),
                              (0x50000000, 0x1000),
                              (self.t.PRINTER + shift, 0x2000),
                              (self.t.MAX_HEALTH + shift, 0x2000),
                              (self.t.EPILOGUE + shift, 0x2000),
                              (self.t.CHAT_NEXT + shift, 0x2000),
                              (self.t.DAMAGE_RESUME + shift, 0x2000),
                              (0x60000000, 0x1000)):
            page = address & ~0xfff
            pages[page] = max(pages.get(page, 0), size)
        for address in sorted(pages):
            size = pages[address]
            higher = [page for page in pages if page > address]
            if higher:                       # never overlap the next mapped page
                size = min(size, min(higher) - address)
            machine.mem_map(address, size)
        machine.mem_write(self.stub_address + shift,
                          self.t.make_stub(self.stub_address))
        machine.mem_write(self.ROUTER_ADDRESS + shift, self._router_bytes())
        return machine

    def _run_chat(self, text, flag=0, health=5, max_health=28):
        shift = self.SHIFT
        machine = self._machine()
        stub = self.stub_address + shift
        client = 0x30000000
        input_ptr, stack = 0x50000000, 0x40001000
        machine.mem_write(input_ptr, text)
        machine.mem_write(stub + self.t.FLAG_OFFSET, bytes([flag]))
        machine.mem_write(client + self.t.HEALTH_OFFSET, struct.pack("<i", health))
        machine.reg_write(UC_X86_REG_RSI, input_ptr)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": [], "end": None, "max_health_calls": []}

        def on_instruction(uc, address, size, userdata):
            if address == self.t.PRINTER + shift:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == self.t.MAX_HEALTH + shift:
                observed["max_health_calls"].append(uc.reg_read(UC_X86_REG_RCX))
                uc.reg_write(UC_X86_REG_RAX, max_health)
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address in (self.t.EPILOGUE + shift, self.t.CHAT_NEXT + shift):
                observed["end"] = address - shift
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=2000)
        observed["flag"] = bytes(machine.mem_read(stub + self.t.FLAG_OFFSET, 1))[0]
        observed["health"] = struct.unpack(
            "<i", bytes(machine.mem_read(client + self.t.HEALTH_OFFSET, 4)))[0]
        return observed

    def test_godmode_and_god_alias_toggle_and_consume_the_chat_line(self):
        base = {"max_health_calls": [], "health": 5}
        for text in (b".godmode", b"/godmode", b"/GODMODE", b".GODMODE",
                     b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   "):
            with self.subTest(text=text):
                on = self._run_chat(text)
                self.assertEqual(on, dict(base, prints=[MSG_ON],
                                          end=self.t.EPILOGUE, flag=1))
        for text in (b".godmode", b"/GODMODE", b".god", b"/god"):
            with self.subTest(text=text, flag=1):
                off = self._run_chat(text, flag=1)
                self.assertEqual(off, dict(base, prints=[MSG_OFF],
                                           end=self.t.EPILOGUE, flag=0))

    def test_dot_heal_sets_max_health_and_consumes_the_chat_line(self):
        base = {"prints": [MSG_HEAL], "end": self.t.EPILOGUE, "flag": 0,
                "max_health_calls": [0x30000000], "health": 28}
        for text in (b".heal", b"/heal", b".HEAL", b".heal now"):
            with self.subTest(text=text):
                self.assertEqual(self._run_chat(text, health=5), base)

    def test_other_chat_replays_the_displaced_instruction(self):
        base = {"prints": [], "flag": 0, "max_health_calls": [], "health": 5}
        for text in (b"hello", b".godfoo", b".godmod", b".godmodex",
                     b".godmodefoo", b".healx", b".tp 1 2 3", b""):
            with self.subTest(text=text):
                self.assertEqual(self._run_chat(text),
                                 dict(base, end=self.t.CHAT_NEXT))

    def _run_damage(self, flag, realm=0):
        shift = self.SHIFT
        machine = self._machine()
        entry = self.stub_address + self.t.DAMAGE_OFFSET + shift
        stack, ret_target = 0x40001000, 0x60000000
        client = 0x30000000
        machine.mem_write(self.stub_address + shift + self.t.FLAG_OFFSET, bytes([flag]))
        machine.mem_write(client + self.t.REALM_OFFSET, struct.pack("<i", realm))
        machine.mem_write(stack, struct.pack("<Q", ret_target))
        machine.reg_write(UC_X86_REG_RSP, stack)
        machine.reg_write(UC_X86_REG_RCX, client)
        machine.reg_write(UC_X86_REG_R15, 0x11111111)
        machine.reg_write(UC_X86_REG_R14, 0x22222222)
        machine.reg_write(UC_X86_REG_R13, 0x33333333)
        observed = {"end": None}

        def on_instruction(uc, address, size, userdata):
            if address in (self.t.DAMAGE_RESUME + shift, ret_target):
                observed["end"] = ret_target if address == ret_target else address - shift
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(entry, 0, count=100)
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        observed["stack"] = [struct.unpack("<Q", bytes(machine.mem_read(stack - 8 * i, 8)))[0]
                             for i in (0, 1, 2, 3)]
        return observed

    def test_damage_hook_returns_early_when_enabled_and_replays_prologue_otherwise(self):
        off = self._run_damage(0)
        self.assertEqual(off["end"], self.t.DAMAGE_RESUME)
        self.assertEqual(off["rsp"], 0x40001000 - 24)
        self.assertEqual(off["stack"], [0x60000000, 0x11111111, 0x22222222, 0x33333333])
        on = self._run_damage(1)
        self.assertEqual(on["end"], 0x60000000)
        self.assertEqual(on["rsp"], 0x40001000 + 8)

    def test_hall_realm_is_always_damage_immune(self):
        for flag in (0, 1):
            with self.subTest(flag=flag):
                hall = self._run_damage(flag, realm=1)
                self.assertEqual(hall["end"], 0x60000000)
                self.assertEqual(hall["rsp"], 0x40001000 + 8)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class GodMode2103CodeTests(GodMode2001CodeTests):
    """The 2103 table: chat hook 0x140078A46, damage hook 0x1403079B0."""

    BUILD = "2103"
    # The real 2103 handler return router (.xdata + 0x80) and its site slot.
    # 0x143463D98 is slash-prefix's T-chat routing stub on 2103, not the router.
    ROUTER_ADDRESS = 0x1434328E8
    SLOT_ADDRESS = 0x14343A1B2

    def _router_bytes(self):
        from mods.clientside.src import slash_prefix_1207 as slash
        return slash._SHARED_ROUTER_2103

    def test_2103_layout(self):
        t = self.t
        self.assertEqual(t.CHAT_HOOK, 0x140078A46)
        self.assertEqual(t.CHAT_NEXT, 0x140078A4E)
        self.assertEqual(t.DAMAGE_HOOK, 0x1403079B0)
        self.assertEqual(t.DAMAGE_RESUME, 0x1403079B6)
        self.assertEqual(t.REALM_OFFSET, 0x6D00)
        self.assertEqual(t.HEALTH_OFFSET, 0x19D90)
        self.assertEqual(t.MAX_HEALTH, 0x1400E94F0)
        self.assertLessEqual(len(t.make_stub(t.STUB_ADDRESS)), 0x1F0)

    def test_2103_relocated_base(self):
        # Every reference in the stub is rel32 or inside the stub: the same
        # bytes must work when the whole image is mapped elsewhere.
        self.SHIFT = 0x7FF700000000 - 0x140000000
        on = self._run_chat(b".godmode")
        self.assertEqual(on["end"], self.t.EPILOGUE)
        self.assertEqual(on["flag"], 1)
        heal = self._run_chat(b".heal", health=5)
        self.assertEqual(heal["health"], 28)
        self.assertEqual(heal["max_health_calls"], [0x30000000])
        damage = self._run_damage(0, realm=0)
        self.assertEqual(damage["end"], self.t.DAMAGE_RESUME)
        self.assertEqual(damage["rsp"], 0x40001000 - 24)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class GodMode2301CodeTests(GodMode2001CodeTests):
    """The 2301 table: chat hook 0x140078FC6, damage hook 0x140306950."""

    BUILD = "2301"
    # slash-prefix's 2301 handler return router (xdata_padding + 0x80).  The
    # real router is not ported in this worktree, so the test uses a model of
    # site 0 that returns to the chat epilogue.
    ROUTER_ADDRESS = 0x143419F38
    SLOT_ADDRESS = None

    def _router_bytes(self):
        return (b"\xe9" + struct.pack(
            "<i", self.t.EPILOGUE - (self.ROUTER_ADDRESS + 5)))

    def test_2301_layout(self):
        t = self.t
        self.assertEqual(t.CHAT_HOOK, 0x140078FC6)
        self.assertEqual(t.CHAT_NEXT, 0x140078FCE)
        self.assertEqual(t.DAMAGE_HOOK, 0x140306950)
        self.assertEqual(t.DAMAGE_RESUME, 0x140306956)
        self.assertEqual(t.REALM_OFFSET, 0xB510)
        self.assertEqual(t.HEALTH_OFFSET, 0x19F48)
        self.assertEqual(t.MAX_HEALTH, 0x1400E93F0)
        self.assertLessEqual(len(t.make_stub(t.STUB_ADDRESS)), 0x1F0)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class GodMode2801CodeTests(GodMode2001CodeTests):
    """The 2801 table: chat hook 0x14008A466, damage hook 0x1403AA330."""

    BUILD = "2801"
    # slash-prefix's 2801 handler return router (xdata_padding + 0x80).  The
    # real router is not ported in this worktree, so the test models site 0
    # returning to the chat epilogue.
    ROUTER_ADDRESS = 0x143D05E64
    SLOT_ADDRESS = None

    def _router_bytes(self):
        return (b"\xe9" + struct.pack(
            "<i", self.t.EPILOGUE - (self.ROUTER_ADDRESS + 5)))

    def test_2801_layout(self):
        t = self.t
        self.assertEqual(t.CHAT_HOOK, 0x14008A466)
        self.assertEqual(t.CHAT_ORIGINAL, bytes.fromhex("488d8424a0010000"))
        self.assertEqual(t.CHAT_NEXT, 0x14008A46E)
        self.assertEqual(t.DAMAGE_HOOK, 0x1403AA330)
        self.assertEqual(t.DAMAGE_ORIGINAL, bytes.fromhex("415741564155"))
        self.assertEqual(t.DAMAGE_RESUME, 0x1403AA336)
        self.assertEqual(t.STUB_ADDRESS, 0x142DCD850)
        self.assertEqual(t.DAMAGE_OFFSET, 0x13C)
        self.assertEqual(t.FLAG_OFFSET, 0x19B)
        self.assertEqual(t.REALM_OFFSET, 0x40D0)
        self.assertEqual(t.HEALTH_OFFSET, 0x1BCAC)
        self.assertEqual(t.MAX_HEALTH, 0x1401084A0)
        self.assertEqual(t.PRINTER, 0x1403C5F60)
        self.assertEqual(t.EPILOGUE, 0x14008A808)
        self.assertEqual(t.LOCAL_ROWS[0][3], 0x14372DE5C)
        self.assertLessEqual(len(t.make_stub(t.STUB_ADDRESS)), 0x1F0)

    def test_2801_manifests_match_the_table(self):
        from mods.clientside.src import native_mods
        hooks = {hook["id"]: hook
                 for hook in native_mods.load_manifest(build="2801")["hooks"]}
        damage = hooks["god_mode.damage"]
        chat = hooks["god_mode.chat"]
        self.assertEqual(int(damage["hook_va"], 16), self.t.DAMAGE_HOOK)
        self.assertEqual(damage["original"], self.t.DAMAGE_ORIGINAL.hex())
        self.assertEqual(int(damage["resume_va"], 16), self.t.DAMAGE_RESUME)
        self.assertEqual(damage["entry"], "function")
        self.assertEqual(int(chat["hook_va"], 16), self.t.CHAT_HOOK)
        self.assertEqual(chat["original"], self.t.CHAT_ORIGINAL.hex())
        self.assertEqual(int(chat["resume_va"], 16), self.t.CHAT_NEXT)
        self.assertEqual(int(chat["skip_va"], 16), self.t.EPILOGUE)
        self.assertEqual(chat["entry"], "jmp")
        self.assertEqual(native_mods.hook_slots(chat),
                         [("PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT", 0x28)])

    def test_2801_stub_replays_its_own_chat_original(self):
        import hashlib
        self.assertIn(bridge._H2801["CHAT_ORIGINAL"], bridge._STUB_2801)
        self.assertNotIn(bridge._H2301["CHAT_ORIGINAL"], bridge._STUB_2801)
        # The 2301 (and older) stubs stay byte-identical: they still replay
        # `lea rax,[rsp+0x190]`.
        self.assertEqual(
            hashlib.sha256(bridge._STUB_2301).hexdigest(),
            "96f36c4a190635c1d6374cacb8462ee8a61c58b86eeef218327c2c232c33065b")
        self.assertEqual(
            hashlib.sha256(bridge._STUB_2001).hexdigest(),
            "a66f703893189055194c5922b083cdb87731d7d438cf8bd41b6c572f4f24d96b")
        self.assertEqual(
            hashlib.sha256(bridge._STUB_2103).hexdigest(),
            "e072393ff317aede4856908eaab76ad06fe18eb3fe86a8d5ee7753c0e29167fe")


class GodMode2801ExeTests(unittest.TestCase):
    """The 2801 table against the real 2801 exe when present."""

    def setUp(self):
        import hashlib
        import pefile
        self.exe = builds.by_id("2801").find_exe()
        if self.exe is None:
            self.skipTest("build 2801 is not installed")
        self.data = self.exe.read_bytes()
        if hashlib.sha256(self.data).hexdigest() != bridge._H2801["SOURCE_SHA256"]:
            self.skipTest("build 2801 exe is a different file")
        self.pe = pefile.PE(data=self.data, fast_load=True)

    def _bytes(self, va, length):
        off = self.pe.get_offset_from_rva(va - bridge.IMAGE_BASE)
        return self.data[off:off + length]

    def test_2801_originals_match_the_exe(self):
        for hook_key, original_key in (("CHAT_HOOK", "CHAT_ORIGINAL"),
                                        ("DAMAGE_HOOK", "DAMAGE_ORIGINAL")):
            with self.subTest(hook=hook_key):
                h = bridge._H2801
                self.assertEqual(
                    self._bytes(h[hook_key], len(h[original_key])),
                    h[original_key])
        # The real entry is 0x1403AA330; 0x1403AA320 is a 2-byte ud2 function
        # in front of it (the drift candidate - never hook it).
        self.assertEqual(self._bytes(0x1403AA320, 2), b"\x0f\x0b")
        self.assertEqual(self._bytes(0x1403AA330, 6), b"\x41\x57\x41\x56\x41\x55")
        # The 2801 lea is [rsp+0x1a0], not 2301's [rsp+0x190].
        self.assertEqual(self._bytes(0x14008A466, 8),
                         bytes.fromhex("488d8424a0010000"))

    def test_2801_caves_are_zero_in_the_file(self):
        # text_padding's file-backed head and the god-mode rows in
        # rdata_padding are zero; the stub itself sits in the mapped tail.
        self.assertEqual(self._bytes(0x142DCD4D0, 0x130), b"\x00" * 0x130)
        self.assertEqual(self._bytes(0x14372DE5C, 0x30), b"\x00" * 0x30)


if __name__ == "__main__":
    unittest.main()
