"""Offline tests for the 1602 `.back` / `.kill` chat stub; never a running client."""
import struct
import unittest

from mods.clientside.src import back_command_1207 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_R10,
                                   UC_X86_REG_RDI, UC_X86_REG_R15, UC_X86_REG_RSP,
                                   UC_X86_REG_RIP, UC_X86_REG_RBX, UC_X86_REG_RSI)
except ImportError:
    Uc = None


class BackCommandValidationTests(unittest.TestCase):
    def test_wrong_build_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact supported"):
            bridge.patch_image(b"not a Pebble executable")

    def test_cave_budget_and_hook_jump(self):
        code, data = bridge.make_stub()
        self.assertEqual(bridge.STUB_ADDRESS, 0x1427B5278)
        self.assertEqual(bridge.DATA_ADDRESS, 0x1427B58E0)
        self.assertLessEqual(len(code), bridge.STUB_LIMIT)
        self.assertLessEqual(len(data), bridge.DATA_LIMIT)
        hook = bridge.make_hook_jump()
        self.assertEqual(len(hook), len(bridge.CHAT_ORIGINAL))
        self.assertEqual(hook[0], 0xE9)
        self.assertEqual(bridge.CHAT_HOOK + 5 + struct.unpack("<i", hook[1:])[0],
                         bridge.STUB_ADDRESS)

    def test_kill_calls_past_the_god_mode_entry(self):
        code, _data = bridge.make_stub()
        targets = []
        for i in range(len(code) - 5):
            if code[i] in (0xE8, 0xE9):
                rel = struct.unpack_from("<i", code, i + 1)[0]
                targets.append(bridge.STUB_ADDRESS + i + 5 + rel)
        self.assertIn(bridge.DAMAGE_RESUME, targets)
        self.assertNotIn(0x1402A2BD0, targets)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class BackCommandCodeTests(unittest.TestCase):
    CLIENT = 0x30000000
    STACK = 0x40001000
    TEXT = 0x50000000
    FORMATTER = bridge.FORMATTER
    PRINTER = bridge.PRINTER
    EPILOGUE = bridge.EPILOGUE
    DAMAGE = bridge.DAMAGE_RESUME

    def run_stub(self, text, death_tag=0xFFFFFFFFFFFFFFFE, death_len=0,
                 death_ptr=0, current_tag=0xFFFFFFFFFFFFFFFF, current_len=0,
                 current_ptr=0, health=20, dead=0, fly=(0, 0)):
        stub = bridge.STUB_ADDRESS
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((stub & ~0xFFF, 0x2000), (self.CLIENT, 0x20000),
                              (self.STACK - 0x1000, 0x4000), (self.TEXT, 0x1000),
                              (self.FORMATTER & ~0xFFF, 0x2000),
                              (bridge.CHAT_RESUME & ~0xFFF, 0x2000),
                              (self.PRINTER & ~0xFFF, 0x2000),
                              (self.EPILOGUE & ~0xFFF, 0x2000),
                              (self.DAMAGE & ~0xFFF, 0x2000)):
            machine.mem_map(address, size)
        code, data = bridge.make_stub()
        machine.mem_write(stub, code)
        machine.mem_write(bridge.DATA_ADDRESS, data)
        machine.mem_write(self.TEXT, text)
        machine.mem_write(self.TEXT + 0x400, b"hall")
        machine.mem_write(self.TEXT + 0x410, b"home")
        machine.mem_write(self.CLIENT + bridge.DEATH_POS,
                          struct.pack("<3f", 10.0, 20.0, 30.0))
        machine.mem_write(self.CLIENT + bridge.DEATH_REALM_LEN,
                          struct.pack("<Q", death_tag))
        machine.mem_write(self.CLIENT + bridge.DEATH_REALM_PTR,
                          struct.pack("<Q", death_ptr))
        machine.mem_write(self.CLIENT + bridge.DEATH_REALM_LEN + 0x10,
                          struct.pack("<Q", 0))
        machine.mem_write(self.CLIENT + bridge.REALM_TAG,
                          struct.pack("<Q", current_tag))
        machine.mem_write(self.CLIENT + bridge.REALM_LEN,
                          struct.pack("<Q", current_len))
        machine.mem_write(self.CLIENT + bridge.REALM_PTR,
                          struct.pack("<Q", current_ptr))
        machine.mem_write(self.CLIENT + bridge.HEALTH, struct.pack("<i", health))
        machine.mem_write(self.CLIENT + bridge.DEAD, bytes([dead]))
        machine.mem_write(self.CLIENT + bridge.FLY_CAPABILITY, bytes([fly[0]]))
        machine.mem_write(self.CLIENT + bridge.FLY_TOGGLE, bytes([fly[1]]))
        # Recorded realm payload word (record length lives at +0x10, pointer +0x18).
        machine.mem_write(self.CLIENT + bridge.DEATH_REALM_PTR + 8,
                          struct.pack("<Q", 0))
        machine.mem_write(self.STACK + 0x70, struct.pack("<Q", self.CLIENT))
        machine.reg_write(UC_X86_REG_R15, self.TEXT)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        observed = {"prints": [], "calls": [], "end": None}

        def on_instruction(uc, address, size, _user):
            if address == self.PRINTER:
                rcx = uc.reg_read(UC_X86_REG_RCX)
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append((rcx, bytes(uc.mem_read(rdx, r8))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == self.DAMAGE:
                rsp = uc.reg_read(UC_X86_REG_RSP)
                observed["calls"].append({
                    "client": uc.reg_read(UC_X86_REG_RCX),
                    "amount": struct.unpack("<i", struct.pack("<I", uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF))[0],
                    "pos": uc.reg_read(UC_X86_REG_R8),
                    "cause": uc.reg_read(UC_X86_REG_R9),
                    "arg6": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x20, 8)))[0],
                    "arg7": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0],
                    "rsp_mod16": rsp % 16,
                })
                # Emulate the function epilogue: it pops r13/r14/r15 and
                # returns to the cleanup slot the stub placed at +0x18.
                cleanup = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
                uc.mem_write(self.CLIENT + bridge.FLY_CAPABILITY, b"\x00")
                uc.mem_write(self.CLIENT + bridge.FLY_TOGGLE, b"\x00")
                uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
                uc.reg_write(UC_X86_REG_RIP, cleanup)
            elif address == self.FORMATTER:
                observed["end"] = "formatter"
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == bridge.CHAT_RESUME:
                uc.emu_stop()
            elif address == self.EPILOGUE:
                observed["end"] = "epilogue"
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=2000)
        observed["position"] = struct.unpack(
            "<3f", bytes(machine.mem_read(self.CLIENT + bridge.POSITION, 12)))
        observed["previous"] = struct.unpack(
            "<3f", bytes(machine.mem_read(self.CLIENT + bridge.PREVIOUS, 12)))
        observed["velocity"] = struct.unpack(
            "<2f", bytes(machine.mem_read(self.CLIENT + bridge.VELOCITY, 8)))
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        observed["fly"] = tuple(machine.mem_read(self.CLIENT + bridge.FLY_CAPABILITY, 2))
        return observed

    def test_no_death_replies_and_keeps_position(self):
        for text in (b".back", b"/back", b".BACK", b".back "):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], "epilogue")
                self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_NONE])
                self.assertEqual(result["position"], (0.0, 0.0, 0.0))

    def test_same_realm_none_snaps_to_the_death_point(self):
        result = self.run_stub(b".back", death_tag=0xFFFFFFFFFFFFFFFF)
        self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_OK])
        self.assertEqual(result["position"], (10.0, 20.5, 30.0))
        self.assertEqual(result["previous"], (10.0, 20.5, 30.0))
        self.assertEqual(result["velocity"], (0.0, 0.0))
        self.assertEqual(result["rsp"], self.STACK)

    def test_same_realm_key_snaps(self):
        key = self.TEXT + 0x400
        result = self.run_stub(b".back", death_tag=4, death_len=4, death_ptr=key,
                               current_tag=0, current_len=4, current_ptr=key)
        self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_OK])
        self.assertEqual(result["position"], (10.0, 20.5, 30.0))

    def test_other_realm_refuses(self):
        cases = [
            dict(death_tag=4, death_len=4, death_ptr=self.TEXT + 0x400,
                 current_tag=0, current_len=4, current_ptr=self.TEXT + 0x410),
            dict(death_tag=0xFFFFFFFFFFFFFFFF, current_tag=0),
            dict(death_tag=4, death_len=4, death_ptr=self.TEXT + 0x400,
                 current_tag=0xFFFFFFFFFFFFFFFF),
        ]
        for case in cases:
            with self.subTest(**case):
                result = self.run_stub(b".back", **case)
                self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_OTHER])
                self.assertEqual(result["position"], (0.0, 0.0, 0.0))

    def test_non_commands_continue_to_the_formatter(self):
        for text in (b"", b"hello", b".backx", b"back", b".tp 1 2 3",
                     b".killx"):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], "formatter")
                self.assertEqual(result["prints"], [])

    def test_kill_calls_damage_with_lethal_amount_and_restores_fly(self):
        result = self.run_stub(b".kill", health=7, fly=(1, 1))
        self.assertEqual(result["end"], "epilogue")
        self.assertEqual(len(result["calls"]), 1)
        call = result["calls"][0]
        self.assertEqual(call["client"], self.CLIENT)
        self.assertEqual(call["amount"], 1007)
        self.assertEqual(call["arg6"], 4)
        self.assertEqual(call["arg7"], bridge.CAUSE_INDEX)
        self.assertEqual(call["rsp_mod16"], 0)
        self.assertEqual(result["fly"], (1, 1))
        self.assertEqual(result["rsp"], self.STACK)

    def test_kill_while_dead_does_nothing(self):
        result = self.run_stub(b".kill", dead=1)
        self.assertEqual(result["calls"], [])
        self.assertEqual(result["end"], "epilogue")


if __name__ == "__main__":
    unittest.main()


@unittest.skipIf(Uc is None, "unicorn package not installed")
class BackCommand2001Tests(unittest.TestCase):
    """The 2001 table: hook on the dispatcher result at 0x1400793BF."""

    T = bridge._B2001

    CLIENT = 0x30000000
    STACK = 0x40001000
    TEXT = 0x50000000
    CAUSE = 0x142702000

    def run_stub(self, text, al=0, death_tag=0xFFFFFFFFFFFFFFFE, death_len=0,
                 death_ptr=0, current_tag=0xFFFFFFFFFFFFFFFF, current_len=0,
                 current_ptr=0, health=20, dead=0, fly=(0, 0)):
        h = self.T
        stub = h["STUB_ADDRESS"]
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = {}
        for address, size in ((stub & ~0xFFF, 0x2000),
                              (0x1433C5000, 0x2000),
                              (0x1433CD000, 0x1000),
                              (h["DATA_ADDRESS"] & ~0xFFF, 0x1000),
                              (self.CLIENT, 0x20000),
                              (self.STACK - 0x1000, 0x4000),
                              (self.TEXT, 0x1000),
                              (self.CAUSE, 0x1000),
                              (h["PRINTER"] & ~0xFFF, 0x2000),
                              (h["EPILOGUE"] & ~0xFFF, 0x2000),
                              (h["CHAT_RESUME"] & ~0xFFF, 0x2000),
                              (h["DAMAGE_RESUME"] & ~0xFFF, 0x2000)):
            page = address & ~0xFFF
            pages[page] = max(pages.get(page, 0), size)
        for page, size in pages.items():
            machine.mem_map(page, size)
        code, data = bridge._make_stub_2001(stub)
        machine.mem_write(stub, code)
        from mods.clientside.src import slash_prefix_1207 as slash
        machine.mem_write(slash.SHARED_ROUTER_ADDRESS, slash._SHARED_ROUTER_2001)
        machine.mem_write(h["DATA_ADDRESS"], data)
        machine.mem_write(self.CAUSE + 0x975, b"void")
        machine.mem_write(self.TEXT, text)
        machine.mem_write(self.TEXT + 0x400, b"hall")
        machine.mem_write(self.TEXT + 0x410, b"home")
        machine.mem_write(self.CLIENT + h["DEATH_POS"],
                          struct.pack("<3f", 10.0, 20.0, 30.0))
        machine.mem_write(self.CLIENT + h["DEATH_REALM_LEN"],
                          struct.pack("<Q", death_tag))
        machine.mem_write(self.CLIENT + h["DEATH_REALM_PTR"],
                          struct.pack("<Q", death_ptr))
        machine.mem_write(self.CLIENT + h["REALM_TAG"],
                          struct.pack("<Q", current_tag))
        machine.mem_write(self.CLIENT + h["REALM_LEN"],
                          struct.pack("<Q", current_len))
        machine.mem_write(self.CLIENT + h["REALM_PTR"],
                          struct.pack("<Q", current_ptr))
        machine.mem_write(self.CLIENT + h["HEALTH"], struct.pack("<i", health))
        machine.mem_write(self.CLIENT + h["DEAD"], bytes([dead]))
        machine.mem_write(self.CLIENT + h["FLY_CAPABILITY"], bytes([fly[0]]))
        machine.mem_write(self.CLIENT + h["FLY_TOGGLE"], bytes([fly[1]]))
        machine.reg_write(UC_X86_REG_RBX, self.CLIENT)
        machine.reg_write(UC_X86_REG_RSI, self.TEXT)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RAX, al)
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        observed = {"prints": [], "calls": [], "end": None}

        def on_instruction(uc, address, size, _user):
            if address == h["PRINTER"]:
                rcx = uc.reg_read(UC_X86_REG_RCX)
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append((rcx, bytes(uc.mem_read(rdx, r8))))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == h["DAMAGE_RESUME"]:
                rsp = uc.reg_read(UC_X86_REG_RSP)
                observed["calls"].append({
                    "client": uc.reg_read(UC_X86_REG_RCX),
                    "amount": struct.unpack("<i", struct.pack("<I", uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF))[0],
                    "pos": uc.reg_read(UC_X86_REG_R8),
                    "cause_ptr": uc.reg_read(UC_X86_REG_R9),
                    "cause": bytes(uc.mem_read(uc.reg_read(UC_X86_REG_R9), 4)),
                    "arg9": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x40, 8)))[0],
                    "arg10": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x48, 8)))[0],
                    "rsp_mod16": rsp % 16,
                })
                # the function epilogue pops r13/r14/r15, then returns to +0x18
                cleanup = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
                machine.mem_write(self.CLIENT + h["FLY_CAPABILITY"], b"\x00")
                machine.mem_write(self.CLIENT + h["FLY_TOGGLE"], b"\x00")
                uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
                uc.reg_write(UC_X86_REG_RIP, cleanup)
            elif address == h["CHAT_RESUME"]:
                observed["end"] = "resume"
                observed["resume"] = (uc.reg_read(UC_X86_REG_RBX),
                                      uc.reg_read(UC_X86_REG_RSI),
                                      uc.reg_read(UC_X86_REG_RDI))
                uc.emu_stop()
            elif address == h["EPILOGUE"]:
                observed["end"] = "epilogue"
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(stub, 0, count=3000)
        observed["position"] = struct.unpack(
            "<3f", bytes(machine.mem_read(self.CLIENT + h["POSITION"], 12)))
        observed["previous"] = struct.unpack(
            "<3f", bytes(machine.mem_read(self.CLIENT + h["PREVIOUS"], 12)))
        observed["velocity"] = struct.unpack(
            "<2f", bytes(machine.mem_read(self.CLIENT + h["VELOCITY"], 8)))
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        observed["fly"] = tuple(machine.mem_read(self.CLIENT + h["FLY_CAPABILITY"], 2))
        return observed

    def test_2001_layout_and_hook(self):
        h = self.T
        self.assertEqual(h["DEATH_POS"], 0x19648)
        self.assertEqual(h["DEATH_REALM_LEN"], 0x19658)
        self.assertEqual(h["DEATH_REALM_PTR"], 0x19660)
        self.assertEqual(h["REALM_TAG"], 0xEB50)
        self.assertEqual(h["DAMAGE_RESUME"], 0x140300766)
        hook = bridge._make_hook_jump_2001()
        self.assertEqual(len(hook), len(h["CHAT_ORIGINAL"]))
        self.assertEqual(hook[0], 0xE9)
        self.assertEqual(h["CHAT_HOOK"] + 5 + struct.unpack("<i", hook[1:5])[0],
                         h["STUB_ADDRESS"])
        code, data = bridge._make_stub_2001(h["STUB_ADDRESS"])
        self.assertLessEqual(len(code), h["STUB_LIMIT"])
        self.assertLessEqual(len(data), h["DATA_LIMIT"])

    def test_2001_kill_calls_past_the_god_mode_entry(self):
        code, _data = bridge._make_stub_2001(self.T["STUB_ADDRESS"])
        targets = []
        for i in range(len(code) - 5):
            if code[i] in (0xE8, 0xE9):
                rel = struct.unpack_from("<i", code, i + 1)[0]
                targets.append(self.T["STUB_ADDRESS"] + i + 5 + rel)
        self.assertIn(self.T["DAMAGE_RESUME"], targets)
        self.assertNotIn(self.T["DAMAGE_ENTRY"], targets)

    def test_2001_no_death_replies_and_keeps_position(self):
        for text in (b".back", b"/back", b".BACK", b".back "):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], "epilogue")
                self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_NONE])
                self.assertEqual(result["position"], (0.0, 0.0, 0.0))

    def test_2001_same_realm_none_snaps_to_the_death_point(self):
        result = self.run_stub(b".back", death_tag=0xFFFFFFFFFFFFFFFF)
        self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_OK])
        self.assertEqual(result["position"], (10.0, 20.5, 30.0))
        self.assertEqual(result["previous"], (10.0, 20.5, 30.0))
        self.assertEqual(result["velocity"], (0.0, 0.0))
        self.assertEqual(result["rsp"], self.STACK)

    def test_2001_same_realm_key_snaps(self):
        key = self.TEXT + 0x400
        result = self.run_stub(b".back", death_tag=4, death_len=4, death_ptr=key,
                               current_tag=0, current_len=4, current_ptr=key)
        self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_OK])
        self.assertEqual(result["position"], (10.0, 20.5, 30.0))

    def test_2001_other_realm_refuses(self):
        cases = [
            dict(death_tag=4, death_len=4, death_ptr=self.TEXT + 0x400,
                 current_tag=0, current_len=4, current_ptr=self.TEXT + 0x410),
            dict(death_tag=0xFFFFFFFFFFFFFFFF, current_tag=0),
            dict(death_tag=4, death_len=4, death_ptr=self.TEXT + 0x400,
                 current_tag=0xFFFFFFFFFFFFFFFF),
        ]
        for case in cases:
            with self.subTest(**case):
                result = self.run_stub(b".back", **case)
                self.assertEqual([msg for _c, msg in result["prints"]], [bridge.MSG_OTHER])
                self.assertEqual(result["position"], (0.0, 0.0, 0.0))

    def test_2001_non_commands_resume_with_registers_intact(self):
        for text in (b"", b"hello", b".backx", b"back", b".tp 1 2 3", b".killx"):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], "resume")
                self.assertEqual(result["prints"], [])
                self.assertEqual(result["resume"], (self.CLIENT, self.TEXT, len(text)))

    def test_2001_handled_dispatcher_result_goes_to_the_epilogue(self):
        result = self.run_stub(b".back", al=1)
        self.assertEqual(result["end"], "epilogue")
        self.assertEqual(result["prints"], [])

    def test_2001_kill_calls_damage_with_lethal_amount_and_restores_fly(self):
        result = self.run_stub(b".kill", health=7, fly=(1, 1))
        self.assertEqual(result["end"], "epilogue")
        self.assertEqual(len(result["calls"]), 1)
        call = result["calls"][0]
        self.assertEqual(call["client"], self.CLIENT)
        self.assertEqual(call["amount"], 1007)
        self.assertEqual(call["cause"], b"void")
        self.assertEqual(call["arg9"], 4)
        self.assertEqual(call["arg10"], 31)
        self.assertEqual(call["rsp_mod16"], 0)
        self.assertEqual(result["fly"], (1, 1))
        self.assertEqual(result["rsp"], self.STACK)

    def test_2001_kill_while_dead_does_nothing(self):
        result = self.run_stub(b".kill", dead=1)
        self.assertEqual(result["calls"], [])
        self.assertEqual(result["end"], "epilogue")
