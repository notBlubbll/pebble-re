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
from _re.native_checks.common import map_memory, map_regions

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


# --------------------------------------------------------------------------- #
# Build 2103
# --------------------------------------------------------------------------- #
#
# The hook site moved to the plain-chat display path 0x140078A46; the stub is
# `_STUB_2103`, the flag is at 0x143463B10+0x19B and the client at
# `[rsp+0x70]`.  Its epilogue jumps to the shared handler router at
# 0x143463D98, which in this check carries the same `jmp chat epilogue` the
# port's own unit test installs there (the router stub is slash-prefix's and is
# not part of this hook).

RELOC_DELTA = 0x40000000


def _assembly_2103(text, flag=0, health=5, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RIP, UC_X86_REG_RSI,
                                   UC_X86_REG_RDI, UC_X86_REG_RSP,
                                   UC_X86_REG_R8)

    h = bridge._H2103
    shift = RELOC_DELTA if relocated else 0
    stub = h["STUB_ADDRESS"] + shift
    router = h["SHARED_ROUTER"] + shift
    epilogue = h["EPILOGUE"] + shift
    chat_next = h["CHAT_NEXT"] + shift
    printer = h["PRINTER"] + shift
    max_health = h["MAX_HEALTH"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (router & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000),
                          (INPUT, 0x1000), (printer & ~0xFFF, 0x2000),
                          (max_health & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000),
                          (chat_next & ~0xFFF, 0x2000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._STUB_2103)
    machine.mem_write(stub + h["FLAG_OFFSET"], bytes([flag]))
    machine.mem_write(CLIENT + h["HEALTH_OFFSET"], struct.pack("<i", health))
    machine.mem_write(INPUT, bytes(text) + b"\0")
    machine.mem_write(STACK + 0x70, struct.pack("<Q", CLIENT))
    machine.mem_write(router, b"\xe9" + struct.pack("<i", epilogue - (router + 5)))
    machine.reg_write(UC_X86_REG_RSI, INPUT)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RBX, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)

    observed = Outcome()

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, userdata):
        if address == printer:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            text_printed = bytes(uc.mem_read(rdx, length))
            observed.print = next(
                (index for index, message in enumerate(MESSAGES, start=1)
                 if message == text_printed), 0)
            observed.print_client = uc.reg_read(UC_X86_REG_RCX)
            observed.print_len = length
            fake_ret(uc)
        elif address == max_health:
            observed.max_health_client = uc.reg_read(UC_X86_REG_RCX)
            uc.reg_write(UC_X86_REG_RAX, MAX_HEALTH_RESULT)
            fake_ret(uc)
        elif address == epilogue:
            observed.path = 2 if observed.print == 1 else (
                3 if observed.print == 2 else 4)
            uc.emu_stop()
        elif address == chat_next:
            observed.path = 1 if len(text) else 0
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub, 0, count=2000)
    observed.flag = bytes(machine.mem_read(stub + h["FLAG_OFFSET"], 1))[0]
    observed.health = struct.unpack(
        "<i", bytes(machine.mem_read(CLIENT + h["HEALTH_OFFSET"], 4)))[0]
    result = {"path": observed.path, "flag": observed.flag,
              "health": observed.health,
              "max_health_client": (observed.max_health_client - CLIENT
                                    if observed.max_health_client else 0),
              "print": observed.print,
              "print_client": (observed.print_client - CLIENT
                               if observed.print_client else 0),
              "print_len": observed.print_len}
    del machine
    gc.collect()
    return result


def _native_2103(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_god_mode_chat_2103
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32
    h = bridge._H2103

    def run(text, flag=0, health=5, relocated=False):
        shift = 0x1000 if relocated else 0
        client = ctypes.create_string_buffer(h["HEALTH_OFFSET"] + 4 + shift)
        struct.pack_into("<i", client, shift + h["HEALTH_OFFSET"], health)
        line = ctypes.create_string_buffer(bytes(text))
        flag_byte = ctypes.c_ubyte(flag)
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.addressof(client) + shift, ctypes.byref(flag_byte),
              MAX_HEALTH_RESULT, ctypes.byref(out))
        return {"path": out.path, "flag": out.flag, "health": out.health,
                "max_health_client": (out.max_health_client
                                      - ctypes.addressof(client) - shift
                                      if out.max_health_client else 0),
                "print": out.print,
                "print_client": (out.print_client - ctypes.addressof(client) - shift
                                 if out.print_client else 0),
                "print_len": out.print_len}

    return run


# --------------------------------------------------------------------------- #
# Build 2301
# --------------------------------------------------------------------------- #
#
# The hook site moved to 0x140078FC6 (same `lea rax,[rsp+0x190]`, text in rsi,
# length in rdi, client at `[rsp+0x70]`). The stub is `_STUB_2301` in
# `text_padding`; its flag (0x142626CD0+0x19B) is the byte `god_mode.damage`
# reads (see the `god_mode.flag-address` check).

def _assembly_2301(text, flag=0, health=5, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RIP, UC_X86_REG_RSI,
                                   UC_X86_REG_RDI, UC_X86_REG_RSP,
                                   UC_X86_REG_R8)

    h = bridge._H2301
    shift = RELOC_DELTA if relocated else 0
    stub = h["STUB_ADDRESS"] + shift
    router = h["SHARED_ROUTER"] + shift
    epilogue = h["EPILOGUE"] + shift
    chat_next = h["CHAT_NEXT"] + shift
    printer = h["PRINTER"] + shift
    max_health = h["MAX_HEALTH"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    # On 2301 the chat continuation (0x140078FCE) and the chat epilogue
    # (0x140079368) sit on adjacent pages: one merged mapping covers both.
    map_regions(machine, ((stub & ~0xFFF, 0x2000), (router & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000),
                          (INPUT, 0x1000), (printer & ~0xFFF, 0x2000),
                          (max_health & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000),
                          (chat_next & ~0xFFF, 0x2000)))
    machine.mem_write(stub, bridge._STUB_2301)
    machine.mem_write(stub + h["FLAG_OFFSET"], bytes([flag]))
    machine.mem_write(CLIENT + h["HEALTH_OFFSET"], struct.pack("<i", health))
    machine.mem_write(INPUT, bytes(text) + b"\0")
    machine.mem_write(STACK + 0x70, struct.pack("<Q", CLIENT))
    machine.mem_write(router, b"\xe9" + struct.pack("<i", epilogue - (router + 5)))
    machine.reg_write(UC_X86_REG_RSI, INPUT)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RBX, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)

    observed = Outcome()

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, userdata):
        if address == printer:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            text_printed = bytes(uc.mem_read(rdx, length))
            observed.print = next(
                (index for index, message in enumerate(MESSAGES, start=1)
                 if message == text_printed), 0)
            observed.print_client = uc.reg_read(UC_X86_REG_RCX)
            observed.print_len = length
            fake_ret(uc)
        elif address == max_health:
            observed.max_health_client = uc.reg_read(UC_X86_REG_RCX)
            uc.reg_write(UC_X86_REG_RAX, MAX_HEALTH_RESULT)
            fake_ret(uc)
        elif address == epilogue:
            observed.path = 2 if observed.print == 1 else (
                3 if observed.print == 2 else 4)
            uc.emu_stop()
        elif address == chat_next:
            observed.path = 1 if len(text) else 0
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub, 0, count=2000)
    observed.flag = bytes(machine.mem_read(stub + h["FLAG_OFFSET"], 1))[0]
    observed.health = struct.unpack(
        "<i", bytes(machine.mem_read(CLIENT + h["HEALTH_OFFSET"], 4)))[0]
    result = {"path": observed.path, "flag": observed.flag,
              "health": observed.health,
              "max_health_client": (observed.max_health_client - CLIENT
                                    if observed.max_health_client else 0),
              "print": observed.print,
              "print_client": (observed.print_client - CLIENT
                               if observed.print_client else 0),
              "print_len": observed.print_len}
    del machine
    gc.collect()
    return result


def _native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_god_mode_chat_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32
    h = bridge._H2301

    def run(text, flag=0, health=5, relocated=False):
        shift = 0x1000 if relocated else 0
        client = ctypes.create_string_buffer(h["HEALTH_OFFSET"] + 4 + shift)
        struct.pack_into("<i", client, shift + h["HEALTH_OFFSET"], health)
        line = ctypes.create_string_buffer(bytes(text))
        flag_byte = ctypes.c_ubyte(flag)
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.addressof(client) + shift, ctypes.byref(flag_byte),
              MAX_HEALTH_RESULT, ctypes.byref(out))
        return {"path": out.path, "flag": out.flag, "health": out.health,
                "max_health_client": (out.max_health_client
                                      - ctypes.addressof(client) - shift
                                      if out.max_health_client else 0),
                "print": out.print,
                "print_client": (out.print_client - ctypes.addressof(client) - shift
                                 if out.print_client else 0),
                "print_len": out.print_len}

    return run


# --------------------------------------------------------------------------- #
# Build 2801
# --------------------------------------------------------------------------- #
#
# The hook site moved to 0x14008A466 (`lea rax,[rsp+0x1a0]`, text in rsi,
# length in rdi, client in rbx - the 2801 chat function never writes
# `[rsp+0x70]`).  The stub is `_STUB_2801` in `text_padding`; its flag
# (0x142DCD850+0x19B) is the byte `god_mode.damage` reads.

def _assembly_2801(text, flag=0, health=5, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RIP, UC_X86_REG_RSI,
                                   UC_X86_REG_RDI, UC_X86_REG_RSP,
                                   UC_X86_REG_R8)

    h = bridge._H2801
    shift = RELOC_DELTA if relocated else 0
    stub = h["STUB_ADDRESS"] + shift
    router = h["SHARED_ROUTER"] + shift
    epilogue = h["EPILOGUE"] + shift
    chat_next = h["CHAT_NEXT"] + shift
    printer = h["PRINTER"] + shift
    max_health = h["MAX_HEALTH"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    map_regions(machine, ((stub & ~0xFFF, 0x2000), (router & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000),
                          (INPUT, 0x1000), (printer & ~0xFFF, 0x2000),
                          (max_health & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000),
                          (chat_next & ~0xFFF, 0x2000)))
    machine.mem_write(stub, bridge._STUB_2801)
    machine.mem_write(stub + h["FLAG_OFFSET"], bytes([flag]))
    machine.mem_write(CLIENT + h["HEALTH_OFFSET"], struct.pack("<i", health))
    machine.mem_write(INPUT, bytes(text) + b"\0")
    machine.mem_write(router, b"\xe9" + struct.pack("<i", epilogue - (router + 5)))
    machine.reg_write(UC_X86_REG_RSI, INPUT)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RBX, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)

    observed = Outcome()

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, userdata):
        if address == printer:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            text_printed = bytes(uc.mem_read(rdx, length))
            observed.print = next(
                (index for index, message in enumerate(MESSAGES, start=1)
                 if message == text_printed), 0)
            observed.print_client = uc.reg_read(UC_X86_REG_RCX)
            observed.print_len = length
            fake_ret(uc)
        elif address == max_health:
            observed.max_health_client = uc.reg_read(UC_X86_REG_RCX)
            uc.reg_write(UC_X86_REG_RAX, MAX_HEALTH_RESULT)
            fake_ret(uc)
        elif address == epilogue:
            observed.path = 2 if observed.print == 1 else (
                3 if observed.print == 2 else 4)
            uc.emu_stop()
        elif address == chat_next:
            observed.path = 1 if len(text) else 0
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub, 0, count=2000)
    observed.flag = bytes(machine.mem_read(stub + h["FLAG_OFFSET"], 1))[0]
    observed.health = struct.unpack(
        "<i", bytes(machine.mem_read(CLIENT + h["HEALTH_OFFSET"], 4)))[0]
    result = {"path": observed.path, "flag": observed.flag,
              "health": observed.health,
              "max_health_client": (observed.max_health_client - CLIENT
                                    if observed.max_health_client else 0),
              "print": observed.print,
              "print_client": (observed.print_client - CLIENT
                               if observed.print_client else 0),
              "print_len": observed.print_len}
    del machine
    gc.collect()
    return result


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_god_mode_chat_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(ctypes.c_ubyte), ctypes.c_int32,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32
    h = bridge._H2801

    def run(text, flag=0, health=5, relocated=False):
        shift = 0x1000 if relocated else 0
        client = ctypes.create_string_buffer(h["HEALTH_OFFSET"] + 4 + shift)
        struct.pack_into("<i", client, shift + h["HEALTH_OFFSET"], health)
        line = ctypes.create_string_buffer(bytes(text))
        flag_byte = ctypes.c_ubyte(flag)
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.addressof(client) + shift, ctypes.byref(flag_byte),
              MAX_HEALTH_RESULT, ctypes.byref(out))
        return {"path": out.path, "flag": out.flag, "health": out.health,
                "max_health_client": (out.max_health_client
                                      - ctypes.addressof(client) - shift
                                      if out.max_health_client else 0),
                "print": out.print,
                "print_client": (out.print_client - ctypes.addressof(client) - shift
                                 if out.print_client else 0),
                "print_len": out.print_len}

    return run


def _cases_2103():
    cases = []
    for text in (b".godmode", b"/godmode", b"/GODMODE", b".GODMODE",
                 b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   "):
        cases.append((f"toggle on {text!r}", text, 0, 5))
    for text in (b".godmode", b"/GODMODE", b".god", b"/god"):
        cases.append((f"toggle off {text!r}", text, 1, 5))
    for text in (b".heal", b"/heal", b".HEAL", b".heal now"):
        cases.append((f"heal {text!r}", text, 0, 5))
    for text in (b"hello", b".godfoo", b".godmod", b".godmodex", b".godmodefoo",
                 b".healx", b".tp 1 2 3", b".", b"/"):
        cases.append((f"pass {text!r}", text, 0, 5))
    cases.append(("empty line", b"", 0, 5))
    cases.append(("heal with odd flag", b".heal", 7, 5))
    cases.append(("toggle with odd flag", b".god", 0xFE, 5))
    prepared = []
    for label, text, flag, health in cases:
        prepared.append((f"{label} @base", text, flag, health, False))
        prepared.append((f"{label} @reloc", text, flag, health, True))
    return prepared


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
    "god_mode.chat@2103": {
        "cases": _cases_2103(),
        "assembly": _assembly_2103,
        "native": _native_2103,
        "compare": ("path", "flag", "health", "max_health_client", "print",
                    "print_client", "print_len"),
    },
    "god_mode.chat@2301": {
        "cases": _cases_2103(),
        "assembly": _assembly_2301,
        "native": _native_2301,
        "compare": ("path", "flag", "health", "max_health_client", "print",
                    "print_client", "print_len"),
    },
    "god_mode.chat@2801": {
        "cases": _cases_2103(),
        "assembly": _assembly_2801,
        "native": _native_2801,
        "compare": ("path", "flag", "health", "max_health_client", "print",
                    "print_client", "print_len"),
    },
}
