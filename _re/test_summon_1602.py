"""Offline tests for the 1602 summon-1602 mob/critter stub."""
import struct
import unittest

from mods.clientside.src import summon_1602 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_R15, UC_X86_REG_RDI,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                   UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_RIP)
except ImportError:
    Uc = None

CLIENT = 0x20000000
TEXT = 0x21000000


def run_stub(text):
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    machine.mem_map(0x140000000, 0x3000000)
    machine.mem_map(CLIENT, 0x20000)
    machine.mem_map(TEXT, 0x1000)
    machine.mem_map(0x30000000, 0x10000)
    machine.mem_write(bridge.STUB_ADDRESS, bridge.STUB)
    machine.mem_write(bridge.TABLE_ADDRESS, bridge.make_table())
    machine.mem_write(TEXT, text)
    rsp = 0x30008000
    machine.reg_write(UC_X86_REG_RSP, rsp)
    machine.reg_write(UC_X86_REG_R15, TEXT)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.mem_write(rsp + 0x70, struct.pack("<Q", CLIENT))
    machine.mem_write(CLIENT + bridge.POSITION_OFFSET,
                      struct.pack("<3f", 10.0, 64.0, 20.0))
    calls = []
    fallback = []

    def hook(mu, address, _size, _user):
        if address in (bridge.SPAWN, bridge.SPAWN_CRITTER, bridge.SEND):
            call_rsp = mu.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", mu.mem_read(call_rsp, 8))[0]
            regs = {"rcx": mu.reg_read(UC_X86_REG_RCX),
                    "rdx": mu.reg_read(UC_X86_REG_RDX),
                    "r8": mu.reg_read(UC_X86_REG_R8),
                    "r9": mu.reg_read(UC_X86_REG_R9)}
            if address == bridge.SPAWN_CRITTER:
                regs["pos"] = struct.unpack("<3f", mu.mem_read(regs["r8"], 12))
            calls.append((address, regs))
            mu.reg_write(UC_X86_REG_RSP, call_rsp + 8)
            mu.reg_write(UC_X86_REG_RIP, ret)
        elif address == bridge.EPILOGUE:
            calls.append((address, {}))
            mu.emu_stop()
        elif address == bridge.RESUME:
            fallback.append((mu.reg_read(UC_X86_REG_RCX),
                             mu.reg_read(UC_X86_REG_RDX)))
            mu.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(bridge.STUB_ADDRESS, 0, count=5000)
    return calls, fallback


class SummonStubTests(unittest.TestCase):
    def test_stub_and_table_fit_the_rdata_cave(self):
        self.assertEqual(bridge.STUB_ADDRESS, 0x14262E120)
        self.assertEqual(bridge.TABLE_ADDRESS, 0x14266A3C0)
        self.assertLessEqual(bridge.STUB_ADDRESS + len(bridge.STUB), 0x14262E440)
        self.assertLessEqual(len(bridge.make_table()), 0x1E8)

    def test_pig_spawns_through_the_critter_collection(self):
        calls, fallback = run_stub(b".s pig")
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge.SPAWN_CRITTER)
        regs = calls[0][1]
        self.assertEqual(regs["rcx"], CLIENT + bridge.CRITTER_MANAGER_OFFSET)
        self.assertEqual(regs["rdx"], 3)
        self.assertEqual(regs["pos"], (11.5, 64.0, 21.5))
        self.assertEqual(calls[1][0], bridge.SEND)
        self.assertEqual(calls[2][0], bridge.EPILOGUE)

    def test_critter_aliases_and_case_are_accepted(self):
        for text, kind in ((b".s horse", 7), (b".s deer", 8),
                           (b".s skeleton", 4), (b".s PIG", 3)):
            with self.subTest(text=text):
                calls, fallback = run_stub(text)
                self.assertEqual(fallback, [])
                self.assertEqual(calls[0][0], bridge.SPAWN_CRITTER)
                self.assertEqual(calls[0][1]["rdx"], kind)

    def test_known_mobs_still_use_the_mob_spawner(self):
        calls, fallback = run_stub(b".s Jelly")
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge.SPAWN)
        self.assertEqual(calls[0][1]["rcx"], CLIENT + bridge.CONTAINER_OFFSET)
        self.assertEqual(calls[0][1]["rdx"], CLIENT + bridge.REGISTRY_OFFSET)
        self.assertEqual(calls[0][1]["r8"], 4)

    def test_unknown_names_fall_through_for_the_proxy(self):
        for text in (b".s item 1", b".s nope"):
            with self.subTest(text=text):
                calls, fallback = run_stub(text)
                self.assertEqual(calls, [])
                self.assertEqual(fallback, [(TEXT, len(text))])


if __name__ == "__main__":
    unittest.main()
