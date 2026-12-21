"""Differential check for the summon-1602 `.s <mob>` decision logic.

Assembly oracle: the real `summon_1602.STUB` in unicorn, with the mob/critter
spawners and the connection send faked exactly like
``_re/test_summon_1602.py``, recording every argument the stub passes.

Native side: ``pebble_test_summon_1602`` from ``pebble_native.dll`` - the same
parse/spawn decision with the game effects recorded into its ``Outcome``
struct instead of executed.  The hook itself is not registered yet (the hook
site is mid-function; see ``docs/tooling/NATIVE_MODS.md`` section 6.4), so
this compares the decision logic 1:1 in the meantime.
"""
import ctypes
import struct

from mods.clientside.src import summon_1602 as bridge
from _re.native_checks.common import map_memory

CLIENT = 0x10000000
TEXT = 0x10100000
STACK = 0x10200000
POSITION = (10.0, 64.0, 20.0)


class Outcome(ctypes.Structure):
    """Mirror of `summon::Outcome` in the Rust module."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("kind", ctypes.c_uint32),
        ("pos", ctypes.c_float * 3),
        ("target", ctypes.c_uint64),
        ("registry", ctypes.c_uint64),
        ("ping", ctypes.c_uint64 * 2),
        ("connection", ctypes.c_uint64),
        ("resume_rcx", ctypes.c_uint64),
        ("resume_rdx", ctypes.c_uint64),
        ("consumed", ctypes.c_uint32),
    ]


def _assembly(text):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R9, UC_X86_REG_RCX,
                                   UC_X86_REG_RDX, UC_X86_REG_RDI,
                                   UC_X86_REG_RIP, UC_X86_REG_RSP,
                                   UC_X86_REG_R15)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((bridge.STUB_ADDRESS & ~0xFFF, 0x1000),
                          (bridge.TABLE_ADDRESS & ~0xFFF, 0x1000),
                          (bridge.SPAWN & ~0xFFF, 0x2000),
                          (bridge.SPAWN_CRITTER & ~0xFFF, 0x2000),
                          (bridge.SEND & ~0xFFF, 0x2000),
                          (bridge.EPILOGUE & ~0xFFF, 0x2000),
                          (bridge.RESUME & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000),
                          (TEXT, 0x1000), (STACK - 0x8000, 0x10000)):
        map_memory(machine, address, size)
    machine.mem_write(bridge.STUB_ADDRESS, bridge.STUB)
    machine.mem_write(bridge.TABLE_ADDRESS, bridge.make_table())
    machine.mem_write(TEXT, text)
    machine.mem_write(CLIENT + bridge.POSITION_OFFSET,
                      struct.pack("<3f", *POSITION))
    machine.mem_write(STACK + 0x70, struct.pack("<Q", CLIENT))
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_R15, TEXT)
    machine.reg_write(UC_X86_REG_RDI, len(text))

    observed = Outcome()

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def hook(mu, address, _size, _user):
        if address in (bridge.SPAWN, bridge.SPAWN_CRITTER):
            observed.path = 1 if address == bridge.SPAWN else 2
            observed.target = mu.reg_read(UC_X86_REG_RCX)
            kind = mu.reg_read(UC_X86_REG_R8 if address == bridge.SPAWN
                               else UC_X86_REG_RDX)
            if address == bridge.SPAWN:
                pos = mu.reg_read(UC_X86_REG_R9)
                observed.registry = mu.reg_read(UC_X86_REG_RDX)
            else:
                kind &= 0x7F
                pos = mu.reg_read(UC_X86_REG_R8)
            observed.kind = kind
            observed.pos[:] = struct.unpack("<3f", bytes(mu.mem_read(pos, 12)))
            fake_ret(mu)
        elif address == bridge.SEND:
            payload = mu.reg_read(UC_X86_REG_RDX)
            observed.ping[0], observed.ping[1] = struct.unpack(
                "<2Q", bytes(mu.mem_read(payload, 16)))
            observed.connection = mu.reg_read(UC_X86_REG_RCX)
            fake_ret(mu)
        elif address == bridge.EPILOGUE:
            observed.consumed = 1
            mu.emu_stop()
        elif address == bridge.RESUME:
            observed.resume_rcx = mu.reg_read(UC_X86_REG_RCX)
            observed.resume_rdx = mu.reg_read(UC_X86_REG_RDX)
            mu.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(bridge.STUB_ADDRESS, 0, count=5000)
    return _fields(observed, CLIENT, TEXT)


def _fields(outcome, client, line):
    """Compare pointer fields as offsets: the two runners use different bases."""
    return {"path": outcome.path, "kind": outcome.kind,
            "pos": tuple(outcome.pos) if outcome.path else (),
            "target_off": outcome.target - client if outcome.target else 0,
            "registry_off": outcome.registry - client if outcome.registry else 0,
            "ping": (outcome.ping[0], outcome.ping[1]),
            "connection_off": outcome.connection - client if outcome.connection else 0,
            "resume_rcx_off": outcome.resume_rcx - line if outcome.resume_rcx else 0,
            "resume_rdx": outcome.resume_rdx,
            "consumed": outcome.consumed}


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_summon_1602
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text):
        client = ctypes.create_string_buffer(bridge.POSITION_OFFSET + 12)
        struct.pack_into("<3f", client, bridge.POSITION_OFFSET, *POSITION)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.cast(client, ctypes.c_void_p), ctypes.byref(out))
        return _fields(out, ctypes.addressof(client), ctypes.addressof(line))

    return run


def _cases():
    cases = [("plain dot-s", b".s pig"),
             ("tab separator", b".s\tjelly"),
             ("leading spaces", b".s    ghost"),
             ("numeric kind 0", b".s 0"),
             ("numeric kind 26", b".s 26"),
             ("numeric kind 27", b".s 27"),
             ("numeric wrap", b".s 4294967297"),
             ("unknown name", b".s nope"),
             ("item form", b".s item 1"),
             ("not dot-s", b".x pig"),
             ("too short", b".s"),
             ("empty token", b".s   "),
             ("trailing args", b".s horse now"),
             ("uppercase", b".s SNEAK_BOMB"),
             ("slash not dot", b"/s pig")]
    for kind, name in bridge.NAMES + bridge.CRITTER_NAMES:
        cases.append((f"name {name}", b".s " + name.encode("ascii")))
    import random
    rng = random.Random(0x1602)
    alphabet = b".s \t0123456789pig_XYZhorse"
    for index in range(50):
        line = bytes(rng.choice(alphabet) for _ in range(rng.randrange(0, 16)))
        cases.append((f"fuzz {index}", line))
    return cases


HOOKS = {
    "summon_1602.dot_s": {
        "cases": _cases(),
        "assembly": _assembly,
        "native": _native,
        "compare": ("path", "kind", "pos", "target_off", "registry_off", "ping",
                    "connection_off", "resume_rcx_off", "resume_rdx", "consumed"),
    },
}
