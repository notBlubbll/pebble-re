"""Differential check for the god-mode chat half (`.godmode`/`.god`/`.heal`).

Assembly oracle: the chat section of ``god_mode_1207``'s stub in unicorn,
exactly like ``_re/test_god_mode_1207.py`` - the max-health routine and the
chat printer are faked, the flag byte lives at ``STUB_ADDRESS + FLAG_OFFSET``
and the client at ``[rsp+0x70]``.

Native side: ``pebble_test_god_mode_chat`` from ``pebble_native.dll`` - the
same decision with the game calls recorded into its ``Outcome`` struct.

The hook itself is not registered yet (the hook site is mid-function, see
``docs/tooling/NATIVE_MODS.md`` section 6.4); this compares the chat logic 1:1
in the meantime.
"""
import ctypes
import gc
import struct

from mods.clientside.src import god_mode_1207 as bridge
from _re.native_checks.common import map_memory

CLIENT = 0x11000000
INPUT = 0x11100000
STACK = 0x11200000
MAX_HEALTH_RESULT = 28

MESSAGES = (b"\xc2\xa7aGod mode enabled.", b"\xc2\xa7cGod mode disabled.",
            b"\xc2\xa7aHealed.")


class Outcome(ctypes.Structure):
    """Mirror of `god_mode_chat::Outcome` in the Rust module."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("flag", ctypes.c_ubyte),
        ("health", ctypes.c_int32),
        ("max_health_client", ctypes.c_uint64),
        ("print", ctypes.c_uint32),
        ("print_client", ctypes.c_uint64),
        ("print_len", ctypes.c_uint64),
    ]


def _assembly(text, flag=0, health=5):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RIP, UC_X86_REG_RSP,
                                   UC_X86_REG_R8, UC_X86_REG_RDI,
                                   UC_X86_REG_R15)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((bridge.STUB_ADDRESS & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000),
                          (INPUT, 0x1000),
                          (bridge.PRINTER & ~0xFFF, 0x2000),
                          (bridge.MAX_HEALTH & ~0xFFF, 0x2000),
                          (bridge.EPILOGUE & ~0xFFF, 0x2000),
                          (bridge.SPEED_HOOK & ~0xFFF, 0x2000),
                          (bridge.DOT_HOOK & ~0xFFF, 0x2000)):
        map_memory(machine, address, size)
    machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub())
    machine.mem_write(bridge.STUB_ADDRESS + bridge.FLAG_OFFSET, bytes([flag]))
    machine.mem_write(CLIENT + bridge.HEALTH_OFFSET, struct.pack("<i", health))
    machine.mem_write(INPUT, bytes(text) + b"\0")
    machine.mem_write(STACK + 0x70, struct.pack("<Q", CLIENT))
    machine.reg_write(UC_X86_REG_R15, INPUT)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, STACK)

    observed = Outcome()

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, userdata):
        if address == bridge.PRINTER:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            text_printed = bytes(uc.mem_read(rdx, length))
            observed.print = next(
                (index for index, message in enumerate(MESSAGES, start=1)
                 if message == text_printed), 0)
            observed.print_client = uc.reg_read(UC_X86_REG_RCX)
            observed.print_len = length
            fake_ret(uc)
        elif address == bridge.MAX_HEALTH:
            observed.max_health_client = uc.reg_read(UC_X86_REG_RCX)
            uc.reg_write(UC_X86_REG_RAX, MAX_HEALTH_RESULT)
            fake_ret(uc)
        elif address == bridge.EPILOGUE:
            observed.path = 2 if observed.print == 1 else (
                3 if observed.print == 2 else 4)
            uc.emu_stop()
        elif address == bridge.SPEED_HOOK:
            observed.path = 1
            uc.emu_stop()
        elif address == bridge.DOT_HOOK:
            observed.path = 0
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(bridge.STUB_ADDRESS, 0, count=2000)
    observed.flag = bytes(machine.mem_read(bridge.STUB_ADDRESS + bridge.FLAG_OFFSET, 1))[0]
    observed.health = struct.unpack(
        "<i", bytes(machine.mem_read(CLIENT + bridge.HEALTH_OFFSET, 4)))[0]
    result = {"path": observed.path, "flag": observed.flag,
              "health": observed.health,
              "max_health_client": (observed.max_health_client - CLIENT
                                    if observed.max_health_client else 0),
              "print": observed.print,
              "print_client": (observed.print_client - CLIENT
                               if observed.print_client else 0),
              "print_len": observed.print_len}
    del machine
    gc.collect()  # unicorn engines are only released by the collector
    return result


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_god_mode_chat
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, flag=0, health=5):
        client = ctypes.create_string_buffer(bridge.HEALTH_OFFSET + 4)
        struct.pack_into("<i", client, bridge.HEALTH_OFFSET, health)
        line = ctypes.create_string_buffer(bytes(text))
        flag_byte = ctypes.c_ubyte(flag)
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.cast(client, ctypes.c_void_p), ctypes.byref(flag_byte),
              MAX_HEALTH_RESULT, ctypes.byref(out))
        return {"path": out.path, "flag": out.flag, "health": out.health,
                "max_health_client": (out.max_health_client - ctypes.addressof(client)
                                      if out.max_health_client else 0),
                "print": out.print,
                "print_client": (out.print_client - ctypes.addressof(client)
                                 if out.print_client else 0),
                "print_len": out.print_len}

    return run


def _cases():
    cases = []
    for text in (b".godmode", b"/godmode", b"/GODMODE", b".GODMODE",
                 b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   "):
        cases.append((f"toggle on {text!r}", text, 0, 5))
    for text in (b".godmode", b"/GODMODE", b".god", b"/god"):
        cases.append((f"toggle off {text!r}", text, 1, 5))
    for text in (b".heal", b"/heal", b".HEAL", b".heal now"):
        cases.append((f"heal {text!r}", text, 0, 5))
    for text in (b"hello", b".godfoo", b".godmod", b".godmodex", b".godmodefoo",
                 b".healx", b".tp 1 2 3", b".", b"/", b".godmode", b".heal"):
        cases.append((f"pass {text!r}", text, 0, 5))
    cases.append(("empty line", b"", 0, 5))
    cases.append(("heal with odd flag", b".heal", 7, 5))
    cases.append(("toggle with odd flag", b".god", 0xFE, 5))
    import random
    rng = random.Random(0x1207)
    alphabet = b"./godGODmhealHEALtx \t01"
    for index in range(50):
        line = bytes(rng.choice(alphabet) for _ in range(rng.randrange(0, 14)))
        cases.append((f"fuzz {index}", line, rng.randrange(0, 4), 5))
    return cases


HOOKS = {
    "god_mode.chat": {
        "cases": _cases(),
        "assembly": _assembly,
        "native": _native,
        "compare": ("path", "flag", "health", "max_health_client", "print",
                    "print_client", "print_len"),
    },
}
