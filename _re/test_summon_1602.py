"""Offline tests for the 1602 summon-1602 mob/critter stub."""
import struct
import unittest

from mods.clientside.src import summon_1602 as bridge

try:
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RSP, UC_X86_REG_R15, UC_X86_REG_RDI,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                   UC_X86_REG_R9, UC_X86_REG_R10, UC_X86_REG_RIP,
                                   UC_X86_REG_RBX, UC_X86_REG_RSI)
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


CLIENT_2001 = 0x20000000
TEXT_2001 = 0x21000000
STACK_2001 = 0x30008000


def run_stub_2001(text, image_base=0x140000000):
    """Emulate the 2001 handler with the spawn/send/router calls faked.

    `image_base` relocates the whole image: every reference in the stub is
    rip-relative or rel32, so the same bytes must keep working at any base.
    """
    shift = image_base - 0x140000000
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    machine.mem_map(image_base, 0x3400000)
    machine.mem_map(CLIENT_2001, 0x20000)
    machine.mem_map(TEXT_2001, 0x1000)
    machine.mem_map(0x30000000, 0x10000)
    machine.mem_write(bridge._2001_STUB + shift, bridge._STUB_2001)
    machine.mem_write(bridge._2001_TABLE + shift, bridge.make_table())
    machine.mem_write(TEXT_2001, text)
    machine.reg_write(UC_X86_REG_RSP, STACK_2001)
    machine.reg_write(UC_X86_REG_RBX, CLIENT_2001)
    machine.reg_write(UC_X86_REG_RSI, TEXT_2001)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.mem_write(CLIENT_2001 + bridge._2001_POSITION,
                      struct.pack("<3f", 10.0, 64.0, 20.0))
    calls = []
    fallback = []

    def hook(mu, address, _size, _user):
        if address in (bridge._2001_SPAWN + shift, bridge._2001_SEND + shift):
            call_rsp = mu.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", mu.mem_read(call_rsp, 8))[0]
            regs = {"rcx": mu.reg_read(UC_X86_REG_RCX),
                    "rdx": mu.reg_read(UC_X86_REG_RDX),
                    "r8": mu.reg_read(UC_X86_REG_R8),
                    "r9": mu.reg_read(UC_X86_REG_R9)}
            if address == bridge._2001_SPAWN + shift:
                regs["pos"] = struct.unpack("<3f", mu.mem_read(regs["r9"], 12))
            else:
                regs["payload"] = struct.unpack("<2Q", mu.mem_read(regs["rdx"], 16))
            calls.append((address - shift, regs))
            mu.reg_write(UC_X86_REG_RSP, call_rsp + 8)
            mu.reg_write(UC_X86_REG_RIP, ret)
        elif address == bridge._2001_SHARED_ROUTER + shift:
            calls.append((address - shift, {}))
            mu.emu_stop()
        elif address == bridge._2001_MISS_ROUTER + shift:
            fallback.append((mu.reg_read(UC_X86_REG_RSI),
                             mu.reg_read(UC_X86_REG_RDI)))
            mu.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(bridge._2001_STUB + shift, 0, count=5000)
    return calls, fallback


@unittest.skipIf(Uc is None, "unicorn is not installed")
class Summon2001StubTests(unittest.TestCase):
    def test_stub_and_table_fit_their_caves(self):
        self.assertEqual(bridge._2001_STUB, 0x14270FF80)
        self.assertEqual(bridge._2001_TABLE, 0x142E0AE97)
        self.assertLessEqual(len(bridge._STUB_2001), 0x1CD)
        self.assertLessEqual(len(bridge.make_table()), 0x1E9)

    def test_dot_s_spawns_and_sends_the_sync_ping(self):
        calls, fallback = run_stub_2001(b".s Jelly")
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2001_SPAWN)
        regs = calls[0][1]
        self.assertEqual(regs["rcx"], CLIENT_2001 + bridge._2001_CONTAINER)
        self.assertEqual(regs["rdx"], CLIENT_2001 + bridge._2001_REGISTRY)
        self.assertEqual(regs["r8"], 4)
        self.assertEqual(regs["pos"], (11.5, 64.0, 21.5))
        self.assertEqual(calls[1][0], bridge._2001_SEND)
        self.assertEqual(calls[1][1]["rcx"], CLIENT_2001 + bridge._2001_CONNECTION)
        self.assertEqual(calls[1][1]["payload"], (0x69, 0x53594E43))
        self.assertEqual(calls[2][0], bridge._2001_SHARED_ROUTER)

    def test_summon_and_slash_prefixes(self):
        for text, kind in ((b".summon potling", 15), (b"/summon 26", 26),
                           (b"/s bat", 25), (b".s\tjelly", 4)):
            with self.subTest(text=text):
                calls, fallback = run_stub_2001(text)
                self.assertEqual(fallback, [])
                self.assertEqual(calls[0][1]["r8"], kind)

    def test_numeric_kind_is_bounded(self):
        self.assertEqual(run_stub_2001(b".s 27")[1], [(TEXT_2001, len(b".s 27"))])
        calls, _ = run_stub_2001(b".s 0")
        self.assertEqual(calls[0][1]["r8"], 0)

    def test_critters_and_unknown_names_fall_through(self):
        for text in (b".s pig", b".s horse", b".s item 1", b".s nope", b".s"):
            with self.subTest(text=text):
                calls, fallback = run_stub_2001(text)
                self.assertEqual(calls, [])
                self.assertEqual(fallback, [(TEXT_2001, len(text))])

    def test_relocated_image_base_keeps_the_handler(self):
        # Every reference in the stub is rip-relative or rel32, so the same
        # patch bytes must work at any loader-chosen base.
        base = 0x7FF700000000
        calls, fallback = run_stub_2001(b".summon potling", image_base=base)
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2001_SPAWN)
        self.assertEqual(calls[0][1]["rcx"], CLIENT_2001 + bridge._2001_CONTAINER)
        self.assertEqual(calls[0][1]["r8"], 15)
        self.assertEqual(calls[1][1]["payload"], (0x69, 0x53594E43))
        calls, fallback = run_stub_2001(b".s item 1", image_base=base)
        self.assertEqual(calls, [])
        self.assertEqual(fallback, [(TEXT_2001, len(b".s item 1"))])


if __name__ == "__main__":
    unittest.main()
