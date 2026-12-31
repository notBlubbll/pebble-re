"""Offline tests for the 1602 player-name `.tp` stub; never a running client."""
import struct
import unittest

from mods.clientside.src import tp_player_1207 as bridge
from mods.clientside.src import tp_bridge_1207 as tp

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                   UC_X86_REG_R11, UC_X86_REG_R15, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP, UC_X86_REG_RBX)
except ImportError:
    Uc = None


class TpPlayerValidationTests(unittest.TestCase):
    def test_cave_budgets(self):
        code, data = bridge.make_player_stub()
        self.assertEqual(bridge.PLAYER_STUB_ADDRESS, 0x1428ACB33)
        self.assertEqual(bridge.PLAYER_DATA_ADDRESS, 0x1427B5650)
        self.assertLessEqual(len(code), bridge.PLAYER_STUB_LIMIT)
        self.assertLessEqual(len(data), bridge.PLAYER_DATA_LIMIT)

    def test_hook_jump_lands_on_the_player_stub(self):
        jump = bridge.make_hook_jump()
        self.assertEqual(jump[0], 0xE9)
        self.assertEqual(bridge.HOOK + 5 + struct.unpack("<i", jump[1:])[0],
                         bridge.PLAYER_STUB_ADDRESS)


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpPlayerCodeTests(unittest.TestCase):
    CLIENT = 0x30000000
    STACK = 0x40001000
    TEXT = 0x50000000
    ROSTER = 0x31000000
    REMOTE = 0x32000000
    PRINTER = bridge.PRINTER
    EPILOGUE = bridge.EPILOGUE
    OLD_STUB = tp.STUB_ADDRESS

    def run_stub(self, text, players=(("alice", "a" * 32, 11.0, 22.0, 33.0),),
                 remote_id="a" * 32, remote_count=1, run_old_stub=False):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        spaces = [(bridge.PLAYER_STUB_ADDRESS & ~0xFFF, 0x2000),
                  (bridge.PLAYER_DATA_ADDRESS & ~0xFFF, 0x2000),
                  (self.CLIENT, 0x20000), (self.STACK - 0x1000, 0x4000),
                  (self.TEXT, 0x1000), (self.ROSTER, 0x10000),
                  (self.REMOTE, 0x10000),
                  (self.PRINTER & ~0xFFF, 0x2000),
                  (self.EPILOGUE & ~0xFFF, 0x2000),
                  (self.OLD_STUB & ~0xFFF, 0x2000)]
        if run_old_stub:
            spaces += [(tp.CONNECTED & ~0xFFF, 0x2000), (tp.OFFLINE & ~0xFFF, 0x2000),
                       (tp.TELEPORT & ~0xFFF, 0x2000), (tp.DONE & ~0xFFF, 0x2000)]
        pages = {}
        for address, size in spaces:
            page = address & ~0xFFF
            pages[page] = max(pages.get(page, 0), size)
        for page, size in pages.items():
            machine.mem_map(page, size)
        code, data = bridge.make_player_stub()
        machine.mem_write(bridge.PLAYER_STUB_ADDRESS, code)
        machine.mem_write(bridge.PLAYER_DATA_ADDRESS, data)
        if run_old_stub:
            machine.mem_write(self.OLD_STUB, tp.make_stub())
            machine.mem_write(self.CLIENT + 0x8328, struct.pack("<I", 1))
        machine.mem_write(self.TEXT, text)
        # roster records
        for index, (name, ident, _x, _y, _z) in enumerate(players):
            record = self.ROSTER + index * bridge.ROSTER_STRIDE
            id_at = self.ROSTER + 0x8000 + index * 0x40
            name_at = self.ROSTER + 0x9000 + index * 0x40
            machine.mem_write(id_at, ident.encode())
            machine.mem_write(name_at, name.encode())
            machine.mem_write(record + bridge.ROSTER_ID, struct.pack("<Q", len(ident)))
            machine.mem_write(record + bridge.ROSTER_ID_PTR, struct.pack("<Q", id_at))
            machine.mem_write(record + bridge.ROSTER_NAME, struct.pack("<Q", name_at))
            machine.mem_write(record + bridge.ROSTER_NAME_LEN, struct.pack("<Q", len(name)))
        machine.mem_write(self.CLIENT + bridge.ROSTER_PTR, struct.pack("<Q", self.ROSTER))
        machine.mem_write(self.CLIENT + bridge.ROSTER_COUNT, struct.pack("<Q", len(players)))
        # remote render entry: position at REMOTE, id String at REMOTE+0x10+0x58
        entry = self.REMOTE + 0x10
        if players:
            _name, _id, x, y, z = players[0]
            machine.mem_write(entry - 0x10, struct.pack("<3f", x, y, z))
            remote_at = self.ROSTER + 0xA000
            machine.mem_write(remote_at, remote_id.encode())
            machine.mem_write(entry + 0x58, struct.pack("<Q", remote_at))
            machine.mem_write(entry + 0x60, struct.pack("<Q", len(remote_id)))
        machine.mem_write(self.CLIENT + 0x1180, struct.pack("<Q", entry))
        machine.mem_write(self.CLIENT + 0x1188, struct.pack("<Q", remote_count))
        machine.mem_write(self.STACK + 0x70, struct.pack("<Q", self.CLIENT))
        machine.reg_write(UC_X86_REG_R15, self.TEXT)
        machine.reg_write(UC_X86_REG_RDI, len(text))
        machine.reg_write(UC_X86_REG_RSP, self.STACK)
        observed = {"prints": [], "end": None}

        def on_instruction(uc, address, size, _user):
            if address == self.PRINTER:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                r8 = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, r8)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == self.EPILOGUE:
                observed["end"] = "epilogue"
                uc.emu_stop()
            elif address == self.OLD_STUB and not run_old_stub:
                observed["end"] = "old_stub"
                observed["fall"] = (uc.reg_read(UC_X86_REG_RAX),
                                    uc.reg_read(UC_X86_REG_R15),
                                    uc.reg_read(UC_X86_REG_RDI),
                                    uc.reg_read(UC_X86_REG_RSP))
                uc.emu_stop()
            elif address == tp.CONNECTED:
                observed["end"] = "connected"
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(bridge.PLAYER_STUB_ADDRESS, 0, count=3000)
        observed["position"] = struct.unpack(
            "<3f", bytes(machine.mem_read(self.CLIENT + 0x14550, 12)))
        observed["rsp"] = machine.reg_read(UC_X86_REG_RSP)
        return observed

    def test_player_name_snaps_to_the_remote_pose(self):
        for text in (b".tp alice", b"/tp alice", b".TP ALICE"):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], "epilogue")
                self.assertEqual(result["prints"], [b"\xc2\xa7aTeleported to alice."])
                self.assertEqual(result["position"], (11.0, 22.5, 33.0))
                self.assertEqual(result["rsp"], self.STACK)

    def test_unique_prefix_matches(self):
        result = self.run_stub(b".tp ali")
        self.assertEqual(result["prints"], [b"\xc2\xa7aTeleported to alice."])
        self.assertEqual(result["end"], "epilogue")

    def test_unknown_or_ambiguous_name(self):
        self.assertEqual(self.run_stub(b".tp bob")["prints"],
                         [b"\xc2\xa7cNo player named bob."])
        two = (("alice", "a" * 32, 1.0, 2.0, 3.0), ("alex", "b" * 32, 4.0, 5.0, 6.0))
        self.assertEqual(self.run_stub(b".tp al", players=two)["prints"],
                         [b"\xc2\xa7cNo player named al."])

    def test_id_mismatch_or_several_remotes_refuses(self):
        self.assertEqual(self.run_stub(b".tp alice", remote_id="b" * 32)["prints"],
                         [b"alice is not in this world."])
        self.assertEqual(self.run_stub(b".tp alice", remote_count=2)["prints"],
                         [b"alice is not in this world."])

    def test_coordinate_forms_fall_through_to_the_old_stub(self):
        for text in (b".tp 1 2 3", b"/tp ~ ~1 ~", b".tp", b".tp  ", b"hello",
                     b".tpa alice", b"/hub"):
            with self.subTest(text=text):
                result = self.run_stub(text)
                self.assertEqual(result["end"], "old_stub")
                # the dispatcher's registers must reach the coordinate stub
                # exactly as the hook left them (rax = client, r15 = text,
                # rdi = length, rsp = the chat stack)
                self.assertEqual(result["fall"], (self.CLIENT, self.TEXT,
                                                  len(text), self.STACK))


    def test_hub_runs_through_the_real_coordinate_stub(self):
        # /hub is not a tp form: the player stub must hand it to the real
        # coordinate stub with the dispatcher's registers intact.  With the
        # clobbered rax this faults exactly like the 19:34 crash dump.
        for text in (b"/hub", b".hub", b"/hall", b"/back", b".back", b"/kill",
                     b".home", b"hello"):
            with self.subTest(text=text):
                result = self.run_stub(text, run_old_stub=True)
                self.assertEqual(result["end"], "connected")


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpPlayer2001Tests(unittest.TestCase):
    """The 2001 player stub never consumes the name form: the server owns it."""

    T = bridge._TPP2001
    MAKE_STUB = staticmethod(bridge._make_player_stub_2001)
    SHIFT = 0

    def run_stub(self, text):
        shift = self.SHIFT
        client, stack, input_ptr = 0x30000000, 0x40001000, 0x50000000
        code, data = self.MAKE_STUB(self.T["PLAYER_STUB_ADDRESS"])
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        pages = {}
        for address, size in ((self.T["PLAYER_STUB_ADDRESS"] + shift & ~0xFFF, 0x2000),
                              (self.T["PLAYER_DATA_ADDRESS"] + shift & ~0xFFF, 0x2000),
                              (client, 0x1000), (stack - 0x1000, 0x4000),
                              (input_ptr, 0x1000),
                              (self.T["PRINTER"] + shift & ~0xFFF, 0x2000),
                              (self.T["EPILOGUE"] + shift & ~0xFFF, 0x2000),
                              (self.T["FALL"] + shift & ~0xFFF, 0x2000),
                              (self.T["COORD_STUB"] + shift & ~0xFFF, 0x2000)):
            page = address & ~0xFFF
            pages[page] = max(pages.get(page, 0), size)
        for page, size in pages.items():
            machine.mem_map(page, size)
        machine.mem_write(self.T["PLAYER_STUB_ADDRESS"] + shift, code)
        machine.mem_write(self.T["PLAYER_DATA_ADDRESS"] + shift, data)
        machine.mem_write(input_ptr, text)
        machine.reg_write(UC_X86_REG_RAX, input_ptr)
        machine.reg_write(UC_X86_REG_RDX, len(text))
        machine.reg_write(UC_X86_REG_RBX, client)
        machine.reg_write(UC_X86_REG_RSP, stack)
        observed = {"prints": []}

        def on_instruction(uc, address, size, userdata):
            if address == self.T["PRINTER"] + shift:
                rdx = uc.reg_read(UC_X86_REG_RDX)
                length = uc.reg_read(UC_X86_REG_R8)
                observed["prints"].append(bytes(uc.mem_read(rdx, length)))
                rsp = uc.reg_read(UC_X86_REG_RSP)
                ret = struct.unpack("<Q", uc.mem_read(rsp, 8))[0]
                uc.reg_write(UC_X86_REG_RSP, rsp + 8)
                uc.reg_write(UC_X86_REG_RIP, ret)
            elif address == self.T["EPILOGUE"] + shift:
                observed["end"] = "epilogue"
                uc.emu_stop()
            elif address == self.T["FALL"] + shift:
                observed["end"] = "fall"
                uc.emu_stop()
            elif address == self.T["COORD_STUB"] + shift:
                observed["end"] = "coord"
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_instruction)
        machine.emu_start(self.T["PLAYER_STUB_ADDRESS"] + shift, 0, count=1000)
        observed["rax"] = machine.reg_read(UC_X86_REG_RAX)
        observed["rdx"] = machine.reg_read(UC_X86_REG_RDX)
        return observed

    def test_2001_table_and_budgets(self):
        table = bridge.BUILDS["2001"]
        self.assertEqual(table["PLAYER_STUB_ADDRESS"], 0x142FBC800)
        self.assertEqual(table["PLAYER_DATA_ADDRESS"], 0x14313F8D0)
        code, data = bridge._make_player_stub_2001(self.T["PLAYER_STUB_ADDRESS"])
        self.assertLessEqual(len(code), self.T["PLAYER_STUB_LIMIT"])
        self.assertLessEqual(len(data), self.T["PLAYER_DATA_LIMIT"])

    def test_2001_name_form_falls_through_without_a_reply(self):

        # `.tp 1` is also forwarded: the SERVER decides it is an incomplete
        # coordinate form and answers the usage line.
        for text in (b".tp Notch", b"/tp ZzzPeer", b".TP ALICE", b".tp 1"):
            with self.subTest(text=text):
                got = self.run_stub(text)
                self.assertEqual(got["end"], "fall")
                self.assertEqual(got["prints"], [])
                # the dispatcher must receive the line exactly as the hook did
                self.assertEqual(got["rax"], 0x50000000)
                self.assertEqual(got["rdx"], len(text))

    def test_2001_coordinate_forms_go_to_the_coordinate_stub(self):
        for text in (b".tp 1 2 3", b"/tp ~ ~1 ~", b".tp ^ ^ ^", b".tp",
                                          b".tp  ", b".tp alice bob", b"/hub", b"hello"):
            with self.subTest(text=text):

                got = self.run_stub(text)
                self.assertEqual(got["end"], "coord")
                self.assertEqual(got["rax"], 0x50000000)
                self.assertEqual(got["rdx"], len(text))


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpPlayer2103Tests(TpPlayer2001Tests):
    """The 2103 table: same classifier, hook 0x140078982, cave 0x143021780."""

    T = bridge._TPP2103
    MAKE_STUB = staticmethod(bridge._make_player_stub_2103)

    def test_2001_table_and_budgets(self):      # overrides the 2001 asserts
        t = bridge.BUILDS["2103"]
        self.assertEqual(t["PLAYER_STUB_ADDRESS"], 0x143021780)
        self.assertEqual(t["PLAYER_DATA_ADDRESS"], 0x1431A7890)
        self.assertEqual(t["HOOK"], 0x140078982)
        code, data = self.MAKE_STUB(self.T["PLAYER_STUB_ADDRESS"])
        self.assertLessEqual(len(code), self.T["PLAYER_STUB_LIMIT"])
        self.assertLessEqual(len(data), self.T["PLAYER_DATA_LIMIT"])

    def test_2103_relocated_base(self):
        self.SHIFT = 0x7FF700000000 - 0x140000000
        fall = self.run_stub(b".tp Notch")
        self.assertEqual(fall["end"], "fall")
        self.assertEqual(fall["rax"], 0x50000000)
        coord = self.run_stub(b".tp 1 2 3")
        self.assertEqual(coord["end"], "coord")
        self.assertEqual(coord["rdx"], len(b".tp 1 2 3"))


@unittest.skipIf(Uc is None, "unicorn package not installed")
class TpPlayer2801Tests(TpPlayer2001Tests):
    """The 2801 table: same 2001+ classifier, hook 0x14008A3A2, cave 0x143895EC0."""

    T = bridge._TPP2801
    MAKE_STUB = staticmethod(bridge._make_player_stub_2801)

    def test_2001_table_and_budgets(self):      # overrides the 2001 asserts
        t = bridge.BUILDS["2801"]
        self.assertEqual(t["PLAYER_STUB_ADDRESS"], 0x143895EC0)
        self.assertEqual(t["PLAYER_DATA_ADDRESS"], 0x143A18FD0)
        self.assertEqual(t["HOOK"], 0x14008A3A2)
        code, data = self.MAKE_STUB(self.T["PLAYER_STUB_ADDRESS"])
        self.assertEqual(len(data), 0x29)
        self.assertLessEqual(len(code), self.T["PLAYER_STUB_LIMIT"])
        self.assertLessEqual(len(data), self.T["PLAYER_DATA_LIMIT"])

    def test_2801_layout(self):
        t = self.T
        self.assertEqual(t["HOOK"], 0x14008A3A2)
        self.assertEqual(t["PLAYER_STUB_ADDRESS"], 0x143895EC0)
        self.assertEqual(t["PLAYER_STUB_LIMIT"], 0x180)
        self.assertEqual(t["PLAYER_DATA_ADDRESS"], 0x143A18FD0)
        self.assertEqual(t["PLAYER_DATA_LIMIT"], 0x30)
        self.assertEqual(t["COORD_STUB"], 0x143D3B800)
        self.assertEqual(t["EPILOGUE"], 0x14008A808)
        self.assertEqual(t["FALL"], 0x14008A3AB)
        self.assertEqual(t["PRINTER"], 0x1403C5F60)
        self.assertEqual(t["MSG"], b"\xc2\xa7c.tp <player> is handled by the server.")

    def test_2801_hook_jump_lands_on_the_player_stub(self):
        jump = bridge._make_hook_jump_2801()
        self.assertEqual(len(jump), len(tp._TP2801["ORIGINAL"]))
        self.assertEqual(jump[0], 0xE9)
        self.assertEqual(jump[5:], b"\x90" * 4)
        self.assertEqual(self.T["HOOK"] + 5 + struct.unpack("<i", jump[1:5])[0],
                         self.T["PLAYER_STUB_ADDRESS"])

    def test_2801_relocated_base(self):
        self.SHIFT = 0x7FF700000000 - 0x140000000
        fall = self.run_stub(b".tp Notch")
        self.assertEqual(fall["end"], "fall")
        self.assertEqual(fall["rax"], 0x50000000)
        coord = self.run_stub(b".tp 1 2 3")
        self.assertEqual(coord["end"], "coord")
        self.assertEqual(coord["rdx"], len(b".tp 1 2 3"))


if __name__ == "__main__":
    unittest.main()
