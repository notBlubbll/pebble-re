"""Differential check for the ported slash-prefix hooks.

Assembly oracle: ``slash_prefix_1207``'s own 1602 stubs in unicorn, run the
same way as ``_re/test_slash_prefix_1207.py``.

Native side: ``pebble_test_slash_prefix_router`` / ``pebble_test_slash_prefix_tick``
from ``pebble_native.dll`` - the same decisions with the game calls replaced by
the observable state.

Two hooks:

* ``slash_prefix.router`` - the ``//replace``/``//copy``/``//paste`` router at
  ``REPLACE_HOOK`` (``make_replace_stub``).
* ``slash_prefix.tick`` - the bounded Hall-spawn snap, the tick code of the
  helper template, entered at ``TICK_ADDRESS`` with ``rsi`` = client.
"""
import ctypes
import struct

from mods.clientside.src import slash_prefix_1207 as bridge
from _re.native_checks.common import map_memory

# 1602 client-field offsets (the module keeps them inside its template).
POSITION_OFFSET = 0x14550
PREVIOUS_OFFSET = 0x1455C
VELOCITY_OFFSET = 0x14568
YAW_OFFSET = 0x14574
PITCH_OFFSET = 0x14578
REALM_OFFSET = 0x8570

CLIENT = 0x30000000
INPUT = 0x50000000
STACK = 0x40001000
RCX_VALUE = 0x1234


# --------------------------------------------------------------------------- #
# //replace | //copy | //paste router
# --------------------------------------------------------------------------- #

class RouterOutcome(ctypes.Structure):
    """Mirror of `slash_prefix::RouterOutcome`."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("rcx", ctypes.c_uint64),
        ("rax", ctypes.c_uint64),
    ]


def _router_assembly(text):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDI,
                                  UC_X86_REG_RSP, UC_X86_REG_R15)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((0x140041000, 0x2000), (0x14003F000, 0x2000),
                          (bridge.REPLACE_STUB_ADDRESS & ~0xFFF, 0x2000),
                          (0x40000000, 0x4000), (INPUT, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(bridge.REPLACE_HOOK, bridge.make_replace_jump())
    machine.mem_write(bridge.REPLACE_STUB_ADDRESS, bridge.make_replace_stub())
    machine.mem_write(INPUT, bytes(text) + b"\0")
    machine.mem_write(STACK + 0x70, struct.pack("<Q", RCX_VALUE))
    machine.reg_write(UC_X86_REG_R15, INPUT)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, STACK)

    ends = []

    def hook(uc, address, _size, _user):
        if address in (bridge.CHAT_PATH, bridge.REPLACE_RESUME):
            ends.append(address)
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(bridge.REPLACE_HOOK, 0, count=200)
    end = ends[0] if ends else None
    return {"path": 1 if end == bridge.CHAT_PATH else 0,
            "rcx": machine.reg_read(UC_X86_REG_RCX),
            "text": bytes(machine.mem_read(INPUT, len(text) + 1))}


def _router_native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_router
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint64,
                      ctypes.POINTER(RouterOutcome)]
    entry.restype = ctypes.c_uint32

    def run(text):
        buffer = ctypes.create_string_buffer(bytes(text) + b"\0", len(text) + 1)
        out = RouterOutcome()
        entry(ctypes.cast(buffer, ctypes.c_void_p), len(text), RCX_VALUE,
              ctypes.byref(out))
        return {"path": out.path, "rcx": out.rcx,
                "text": bytes(buffer.raw[:len(text) + 1])}

    return run


# --------------------------------------------------------------------------- #
# /hub | /hall snap (tick)
# --------------------------------------------------------------------------- #

CLIENT_SIZE = PITCH_OFFSET + 4
HELPER_SIZE = bridge.HUB_FLAG_OFFSET + 1

FIELDS = ("pos", "prev", "vel", "yaw", "pitch", "pending", "flag")


def _seed(client, helper, realm, position, pending, flag, spawn):
    for index, value in enumerate(position):
        client[POSITION_OFFSET + index * 4:
               POSITION_OFFSET + index * 4 + 4] = struct.pack("<f", value)
    for index, value in enumerate((4.0, 5.0, 6.0)):
        client[PREVIOUS_OFFSET + index * 4:
               PREVIOUS_OFFSET + index * 4 + 4] = struct.pack("<f", value)
    for index, value in enumerate((7.0, 8.0, 9.0)):
        client[VELOCITY_OFFSET + index * 4:
               VELOCITY_OFFSET + index * 4 + 4] = struct.pack("<f", value)
    client[REALM_OFFSET:REALM_OFFSET + 4] = struct.pack("<i", realm)
    client[YAW_OFFSET:YAW_OFFSET + 4] = struct.pack("<f", 0.25)
    client[PITCH_OFFSET:PITCH_OFFSET + 4] = struct.pack("<f", 0.5)
    helper[bridge.HALL_SPAWN_OFFSET:bridge.HALL_SPAWN_OFFSET + 12] = struct.pack(
        "<3f", *spawn)
    helper[bridge.PENDING_OFFSET:bridge.PENDING_OFFSET + 2] = struct.pack("<H", pending)
    helper[bridge.HUB_FLAG_OFFSET] = flag


def _read(client, helper):
    def triple(offset):
        return struct.unpack("<3f", bytes(client[offset:offset + 12]))
    return {"pos": triple(POSITION_OFFSET),
            "prev": triple(PREVIOUS_OFFSET),
            "vel": triple(VELOCITY_OFFSET),
            "yaw": struct.unpack("<f", bytes(client[YAW_OFFSET:
                                                     YAW_OFFSET + 4]))[0],
            "pitch": struct.unpack("<f", bytes(client[PITCH_OFFSET:
                                                       PITCH_OFFSET + 4]))[0],
            "pending": struct.unpack("<H", bytes(helper[bridge.PENDING_OFFSET:
                                                       bridge.PENDING_OFFSET + 2]))[0],
            "flag": helper[bridge.HUB_FLAG_OFFSET]}


def _tick_assembly(realm, position, pending, flag, ticks=1, spawn=bridge.DEFAULT_HALL_SPAWN):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
    from unicorn.x86_const import UC_X86_REG_RSI, UC_X86_REG_RSP

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((bridge.HELPER_ADDRESS & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000)):
        map_memory(machine, address, size)
    machine.mem_write(bridge.HELPER_ADDRESS, bridge.make_helper(spawn))
    client = bytearray(CLIENT_SIZE)
    helper = bytearray(machine.mem_read(bridge.HELPER_ADDRESS, HELPER_SIZE))
    _seed(client, helper, realm, position, pending, flag, spawn)
    machine.mem_write(CLIENT, bytes(client))
    machine.mem_write(bridge.HELPER_ADDRESS, bytes(helper))
    machine.reg_write(UC_X86_REG_RSI, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)
    for _ in range(ticks):
        machine.emu_start(bridge.TICK_ADDRESS, bridge.TICK_RESUME, count=200)
    client = bytearray(machine.mem_read(CLIENT, CLIENT_SIZE))
    helper = bytearray(machine.mem_read(bridge.HELPER_ADDRESS, HELPER_SIZE))
    return _read(client, helper)


def _tick_native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_tick
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    entry.restype = ctypes.c_uint32

    def run(realm, position, pending, flag, ticks=1, spawn=bridge.DEFAULT_HALL_SPAWN):
        client = ctypes.create_string_buffer(CLIENT_SIZE)
        helper = ctypes.create_string_buffer(HELPER_SIZE)
        _seed(client, helper, realm, position, pending, flag, spawn)
        for _ in range(ticks):
            entry(ctypes.cast(client, ctypes.c_void_p),
                  ctypes.cast(helper, ctypes.c_void_p))
        return _read(bytearray(client.raw), bytearray(helper.raw))

    return run


def _router_cases():
    cases = []
    for text in (b"/replace stone oak", b"/replace 1:0 45:22", b"/REPLACE",
                 b"/replace", b"/copy", b"/copy 1 2 3", b"/COPY", b"/paste -a",
                 b"/PASTE", b"/paste -ao", b"/replacex", b"/replace-me",
                 b"/copyx", b"/copy-me", b"/pasted", b"/paste-me", b"/cop",
                 b"/pas", b"/set stone", b"/pos10", b"/foo", b"/undone", b"",
                 b"/"):
        cases.append(text)
    import random
    rng = random.Random(0x1602)
    alphabet = b"/replacecopyPASE \t0129-_:x"
    for _ in range(60):
        cases.append(bytes(rng.choice(alphabet)
                           for _ in range(rng.randrange(0, 16))))
    return cases


def _tick_cases():
    spawn = bridge.DEFAULT_HALL_SPAWN
    cases = [
        ("snap once", 1, (1.0, 2.0, 3.0), 5, 0, 1),
        ("snap then idle", 1, (1.0, 2.0, 3.0), 1, 0, 2),
        ("on spawn drains", 1, spawn, 3, 0, 1),
        ("hall entry flag", 1, (1.0, 2.0, 3.0), 0, 2, 1),
        ("portal entry flag", 1, (1.0, 2.0, 3.0), 0, 0, 1),
        ("leave hall clears", 0, (1.0, 2.0, 3.0), 5, 2, 1),
        ("keep hub flag", 1, (1.0, 2.0, 3.0), 5, 1, 1),
        ("zero counter no write", 1, (1.0, 2.0, 3.0), 0, 1, 1),
        ("custom spawn", 1, (1.0, 2.0, 3.0), 5, 0, 1),
    ]
    # Give the custom-spawn case its own spawn.
    prepared = []
    for label, realm, position, pending, flag, ticks in cases:
        chosen = (11.0, 22.0, 33.0) if label == "custom spawn" else spawn
        prepared.append((label, realm, position, pending, flag, ticks, chosen))
    import random
    rng = random.Random(0x1602)
    for index in range(40):
        position = tuple(rng.choice((0.0, 1.0, 65.0, 70.7053, 64.4698, -3.0))
                         for _ in range(3))
        prepared.append((f"fuzz {index}", rng.choice((0, 1, 2)),
                         position, rng.choice((0, 1, 3, 5)),
                         rng.choice((0, 1, 2)), 1, spawn))
    return prepared


HOOKS = {
    "slash_prefix.router": {
        "cases": [("router", text) for text in _router_cases()],
        "assembly": _router_assembly,
        "native": _router_native,
        "compare": ("path", "rcx", "text"),
    },
    "slash_prefix.tick": {
        "cases": _tick_cases(),
        "assembly": _tick_assembly,
        "native": _tick_native,
        "compare": FIELDS,
    },
}
