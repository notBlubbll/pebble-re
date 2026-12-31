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


_VALUES_2001 = {
    "stub": bridge._2001_STUB, "code": bridge._STUB_2001, "table": bridge._2001_TABLE,
    "spawn": bridge._2001_SPAWN, "send": bridge._2001_SEND, "critter": 0x140A889A0,
    "shared": bridge._2001_SHARED_ROUTER, "miss": bridge._2001_MISS_ROUTER,
    "position": bridge._2001_POSITION, "container": bridge._2001_CONTAINER,
    "registry": bridge._2001_REGISTRY, "connection": bridge._2001_CONNECTION,
    "ping": bridge._2001_PING, "critter_manager": 0x18AB8,
}


def _values_2103():
    from mods.clientside.src import builds, slash_prefix_1207

    slash = builds.mod_table(slash_prefix_1207, "2103", "slash-prefix")
    return {
        "stub": bridge._2103_STUB, "code": bridge._STUB_2103,
        "table": bridge._2103_TABLE,
        "spawn": bridge._2103_SPAWN, "send": bridge._2103_SEND,
        "critter": 0x140B57440,
        "shared": slash.SHARED_ROUTER_ADDRESS, "miss": slash.MISS_ROUTER_ADDRESS,
        "position": bridge._2103_POSITION, "container": bridge._2103_CONTAINER,
        "registry": bridge._2103_REGISTRY, "connection": bridge._2103_CONNECTION,
        "ping": bridge._2103_PING, "critter_manager": 0x186E8,
        "image_size": 0x3500000,
    }


_VALUES_2103 = _values_2103()


def _values_2801():
    from mods.clientside.src import builds, slash_prefix_1207

    slash = builds.mod_table(slash_prefix_1207, "2801", "slash-prefix")
    return {
        "stub": bridge._2801_STUB, "code": bridge._STUB_2801,
        "table": bridge._2801_TABLE,
        "table_bytes": bridge._make_table_2801(),
        "spawn": bridge._2801_SPAWN, "send": bridge._2801_SEND,
        "critter": bridge._2801_CRITTER_SPAWN,
        "shared": slash.SHARED_ROUTER_ADDRESS, "miss": slash.MISS_ROUTER_ADDRESS,
        "position": bridge._2801_POSITION, "container": bridge._2801_CONTAINER,
        "registry": bridge._2801_REGISTRY, "connection": bridge._2801_CONNECTION,
        "ping": bridge._2801_PING, "critter_manager": bridge._2801_CRITTER_MANAGER,
        "image_size": 0x3E00000,
    }


_VALUES_2801 = _values_2801()


def run_stub_2001(text, image_base=0x140000000, values=None):
    """Emulate the 2001 (or 2103) handler with the spawn/send/router calls faked.

    `image_base` relocates the whole image: every reference in the stub is
    rip-relative or rel32, so the same bytes must keep working at any base.
    """
    v = _VALUES_2001 if values is None else values
    shift = image_base - 0x140000000
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    machine.mem_map(image_base, v.get("image_size", 0x3400000))
    machine.mem_map(CLIENT_2001, 0x20000)
    machine.mem_map(TEXT_2001, 0x1000)
    machine.mem_map(0x30000000, 0x10000)
    machine.mem_write(v["stub"] + shift, v["code"])
    machine.mem_write(v["table"] + shift, v.get("table_bytes", bridge.make_table()))
    machine.mem_write(TEXT_2001, text)
    machine.reg_write(UC_X86_REG_RSP, STACK_2001)
    machine.reg_write(UC_X86_REG_RBX, CLIENT_2001)
    machine.reg_write(UC_X86_REG_RSI, TEXT_2001)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.mem_write(CLIENT_2001 + v["position"],
                      struct.pack("<3f", 10.0, 64.0, 20.0))
    calls = []
    fallback = []

    def hook(mu, address, _size, _user):
        if address in (v["spawn"] + shift, v["send"] + shift, v["critter"] + shift):
            call_rsp = mu.reg_read(UC_X86_REG_RSP)
            ret = struct.unpack("<Q", mu.mem_read(call_rsp, 8))[0]
            regs = {"rcx": mu.reg_read(UC_X86_REG_RCX),
                    "rdx": mu.reg_read(UC_X86_REG_RDX),
                    "r8": mu.reg_read(UC_X86_REG_R8),
                    "r9": mu.reg_read(UC_X86_REG_R9)}
            if address == v["spawn"] + shift:
                regs["pos"] = struct.unpack("<3f", mu.mem_read(regs["r9"], 12))
            elif address == v["critter"] + shift:
                regs["pos"] = struct.unpack("<3f", mu.mem_read(regs["r8"], 12))
            else:
                regs["payload"] = struct.unpack("<2Q", mu.mem_read(regs["rdx"], 16))
            calls.append((address - shift, regs))
            mu.reg_write(UC_X86_REG_RSP, call_rsp + 8)
            mu.reg_write(UC_X86_REG_RIP, ret)
        elif address == v["shared"] + shift:
            calls.append((address - shift, {}))
            mu.emu_stop()
        elif address == v["miss"] + shift:
            fallback.append((mu.reg_read(UC_X86_REG_RSI),
                             mu.reg_read(UC_X86_REG_RDI)))
            mu.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(v["stub"] + shift, 0, count=5000)
    return calls, fallback


def run_stub_2103(text, image_base=0x140000000):
    return run_stub_2001(text, image_base, values=_VALUES_2103)


def run_stub_2801(text, image_base=0x140000000):
    return run_stub_2001(text, image_base, values=_VALUES_2801)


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

    def test_unknown_names_fall_through(self):
        for text in (b".s item 1", b".s nope", b".s"):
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

    def test_critters_spawn_through_the_critter_collection(self):
        for text, kind in ((b".s pig", 3), (b".s horse", 7), (b".s deer", 8)):
            with self.subTest(text=text):
                calls, fallback = run_stub_2001(text)
                self.assertEqual(fallback, [])
                self.assertEqual(calls[0][0], _VALUES_2001["critter"])
                self.assertEqual(calls[0][1]["rcx"],
                                 CLIENT_2001 + _VALUES_2001["critter_manager"])
                self.assertEqual(calls[0][1]["rdx"], kind)
                self.assertEqual(calls[0][1]["pos"], (11.5, 64.0, 21.5))
                self.assertEqual(calls[1][0], bridge._2001_SEND)
                self.assertEqual(calls[2][0], bridge._2001_SHARED_ROUTER)


@unittest.skipIf(Uc is None, "unicorn is not installed")
class Summon2103StubTests(unittest.TestCase):
    def test_stub_and_table_fit_their_caves(self):
        self.assertLessEqual(len(bridge._STUB_2103), 0x1CD)
        self.assertLessEqual(len(bridge.make_table()), 0x1E9)

    def test_mob_spawns_and_sends_the_sync_ping(self):
        calls, fallback = run_stub_2103(b".s Jelly")
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2103_SPAWN)
        regs = calls[0][1]
        self.assertEqual(regs["rcx"], CLIENT_2001 + bridge._2103_CONTAINER)
        self.assertEqual(regs["rdx"], CLIENT_2001 + bridge._2103_REGISTRY)
        self.assertEqual(regs["r8"], 4)
        self.assertEqual(regs["pos"], (11.5, 64.0, 21.5))
        self.assertEqual(calls[1][0], bridge._2103_SEND)
        self.assertEqual(calls[1][1]["rcx"], CLIENT_2001 + bridge._2103_CONNECTION)
        self.assertEqual(calls[1][1]["payload"], (0x69, 0x53594E43))
        self.assertEqual(calls[2][0], _VALUES_2103["shared"])

    def test_critter_spawns_through_the_collection(self):
        calls, fallback = run_stub_2103(b".s pig")
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], _VALUES_2103["critter"])
        self.assertEqual(calls[0][1]["rcx"], CLIENT_2001 + _VALUES_2103["critter_manager"])
        self.assertEqual(calls[0][1]["rdx"], 3)
        self.assertEqual(calls[0][1]["pos"], (11.5, 64.0, 21.5))
        self.assertEqual(calls[1][0], bridge._2103_SEND)

    def test_relocated_image_base_keeps_the_handler(self):
        base = 0x7FF700000000
        calls, fallback = run_stub_2103(b".summon potling", image_base=base)
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2103_SPAWN)
        self.assertEqual(calls[0][1]["r8"], 15)
        calls, fallback = run_stub_2103(b".s pig", image_base=base)
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], _VALUES_2103["critter"])


@unittest.skipIf(Uc is None, "unicorn is not installed")
class Summon2801StubTests(unittest.TestCase):
    def test_stub_and_table_fit_their_caves(self):
        self.assertEqual(bridge._2801_STUB, 0x1437455E8)
        self.assertEqual(bridge._2801_TABLE, 0x14372E243)
        self.assertLessEqual(len(bridge._STUB_2801), 0x1CD)
        self.assertEqual(len(bridge._make_table_2801()), 0x175)
        self.assertLessEqual(len(bridge._make_table_2801()), 0x175)
        table = bridge.BUILDS["2801"]
        self.assertEqual(table["LOCAL_ROWS"][0][0], 5)
        self.assertEqual(table["LOCAL_ROWS"][1][0], 6)
        self.assertEqual(table["LOCAL_ROWS"][0][2], bridge._2801_STUB)
        self.assertEqual(table["LOCAL_ROWS"][1][2], bridge._2801_STUB)

    def test_2801_table_shifts_the_critter_kinds_by_0x3f(self):
        # 2801 critter spawner 0x14213D410: 3 -> 0x42 ... 8 -> 0x47.
        from mods.clientside.src import builds

        table = builds.mod_table(bridge, "2801")
        raw = table.make_table()
        self.assertEqual(raw, bridge.make_table(0x3F))
        # pig (kind 3) -> 0x80 | 0x42 = 0xC2, deer (kind 8) -> 0x80 | 0x47 = 0xC7.
        self.assertIn(b"\x03\xc2pig", raw)
        self.assertIn(b"\x04\xc7deer", raw)
        # The 1602 table still has the unshifted kinds.
        self.assertIn(b"\x03\x83pig", bridge.make_table())

    def test_dot_s_spawns_and_sends_the_sync_ping(self):
        calls, fallback = run_stub_2801(b".s Jelly")
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2801_SPAWN)
        regs = calls[0][1]
        self.assertEqual(regs["rcx"], CLIENT_2001 + bridge._2801_CONTAINER)
        self.assertEqual(regs["rdx"], CLIENT_2001 + bridge._2801_REGISTRY)
        self.assertEqual(regs["r8"], 4)
        self.assertEqual(regs["pos"], (11.5, 64.0, 21.5))
        self.assertEqual(calls[1][0], bridge._2801_SEND)
        self.assertEqual(calls[1][1]["rcx"], CLIENT_2001 + bridge._2801_CONNECTION)
        self.assertEqual(calls[1][1]["payload"], (0x85, 0x53594E43))
        self.assertEqual(calls[2][0], _VALUES_2801["shared"])

    def test_summon_and_slash_prefixes(self):
        for text, kind in ((b".summon potling", 15), (b"/summon 26", 26),
                           (b"/s bat", 25), (b".s\tjelly", 4)):
            with self.subTest(text=text):
                calls, fallback = run_stub_2801(text)
                self.assertEqual(fallback, [])
                self.assertEqual(calls[0][1]["r8"], kind)

    def test_critter_spawns_with_the_shifted_kind(self):
        for text, kind in ((b".s pig", 0x42), (b".s horse", 0x46),
                           (b".s deer", 0x47), (b".s PIG", 0x42)):
            with self.subTest(text=text):
                calls, fallback = run_stub_2801(text)
                self.assertEqual(fallback, [])
                self.assertEqual(calls[0][0], bridge._2801_CRITTER_SPAWN)
                self.assertEqual(calls[0][1]["rcx"],
                                 CLIENT_2001 + bridge._2801_CRITTER_MANAGER)
                self.assertEqual(calls[0][1]["rdx"], kind)
                self.assertEqual(calls[0][1]["pos"], (11.5, 64.0, 21.5))
                self.assertEqual(calls[1][0], bridge._2801_SEND)
                self.assertEqual(calls[1][1]["payload"], (0x85, 0x53594E43))
                self.assertEqual(calls[2][0], _VALUES_2801["shared"])

    def test_unknown_names_fall_through(self):
        for text in (b".s item 1", b".s nope", b".s 27", b".s"):
            with self.subTest(text=text):
                calls, fallback = run_stub_2801(text)
                self.assertEqual(calls, [])
                self.assertEqual(fallback, [(TEXT_2001, len(text))])

    def test_relocated_image_base_keeps_the_handler(self):
        base = 0x7FF700000000
        calls, fallback = run_stub_2801(b".summon potling", image_base=base)
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2801_SPAWN)
        self.assertEqual(calls[0][1]["r8"], 15)
        self.assertEqual(calls[1][1]["payload"], (0x85, 0x53594E43))
        calls, fallback = run_stub_2801(b".s pig", image_base=base)
        self.assertEqual(fallback, [])
        self.assertEqual(calls[0][0], bridge._2801_CRITTER_SPAWN)
        self.assertEqual(calls[0][1]["rdx"], 0x42)


if __name__ == "__main__":
    unittest.main()
