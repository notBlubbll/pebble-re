"""Offline tests for the 1602 player-name `.tp` stub; never a running client."""
import struct
import unittest

from mods.clientside.src import tp_player_1207 as bridge
from mods.clientside.src import tp_bridge_1207 as tp

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                   UC_X86_REG_R11, UC_X86_REG_R15, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP)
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
                 remote_id="a" * 32, remote_count=1):
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        for address, size in ((bridge.PLAYER_STUB_ADDRESS & ~0xFFF, 0x2000),
                              (bridge.PLAYER_DATA_ADDRESS & ~0xFFF, 0x2000),
                              (self.CLIENT, 0x20000), (self.STACK - 0x1000, 0x4000),
                              (self.TEXT, 0x1000), (self.ROSTER, 0x10000),
                              (self.REMOTE, 0x10000),
                              (self.PRINTER & ~0xFFF, 0x2000),
                              (self.EPILOGUE & ~0xFFF, 0x2000),
                              (self.OLD_STUB & ~0xFFF, 0x2000)):
            machine.mem_map(address, size)
        code, data = bridge.make_player_stub()
        machine.mem_write(bridge.PLAYER_STUB_ADDRESS, code)
        machine.mem_write(bridge.PLAYER_DATA_ADDRESS, data)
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
            elif address == self.OLD_STUB:
                observed["end"] = "old_stub"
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
                     b".tpa alice"):
            with self.subTest(text=text):
                self.assertEqual(self.run_stub(text)["end"], "old_stub")


if __name__ == "__main__":
    unittest.main()
