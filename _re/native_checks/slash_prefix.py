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
from _re.native_checks.common import map_memory, map_regions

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


# --------------------------------------------------------------------------- #
# Build 2103 - the same two hooks at the 2103 addresses and offsets
# --------------------------------------------------------------------------- #
#
# Every case runs twice: at the preferred image base and with the stub, the
# helper and its data block relocated by RELOC_DELTA (the stub's internal
# references are rel32, so a correct oracle and a correct handler must not care;
# the native seam receives the relocated helper/chat addresses as plain
# pointers, which is exactly what an ASLR-relocated client hands it).

RELOC_DELTA = 0x40000000
H = bridge._H2103
DATA_2103 = bridge._H2103_DATA
CLIENT_SIZE_2103 = H["PITCH"] + 4
HELPER_SIZE_2103 = bridge._H2103_DATA["hub_flag"] + 1


class RouterOutcome2103(ctypes.Structure):
    """Mirror of `slash_prefix::RouterOutcome2103`."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("rax", ctypes.c_uint64),
        ("rsi", ctypes.c_uint64),
        ("rdi", ctypes.c_uint64),
        ("slot", ctypes.c_uint64),
    ]


def _router_fields(path, rax, rsi, rdi, text_at, text):
    """Address-independent observables: pointers are reported relative to the
    text buffer (0 = the text pointer), so the preferred and the relocated run
    compare equal and the assembly (fixed mapping) can be compared with the
    native buffer (a host allocation).

    On the hit path ``rax`` is not a contract: the chat target's first
    instruction reloads it, so only the resume value (the text pointer) is
    reported."""
    return {"path": path,
            "rax": rax - text_at if path == 0 else None,
            "rsi": rsi - text_at,
            "rdi": rdi,
            "text": text}


def _canonical_hits(text):
    """The canonical 1602 stub's boundary-checked decision for the same text."""
    return _router_assembly(text)["path"] == 1


def _router_assembly_2103(text, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RDI,
                                  UC_X86_REG_RDX, UC_X86_REG_RSI,
                                  UC_X86_REG_RSP)

    delta = RELOC_DELTA if relocated else 0
    stub = H["REPLACE_STUB_ADDRESS"] + delta
    chat = H["CHAT_PATH"] + delta
    resume = H["REPLACE_RESUME"] + delta
    text_at = INPUT
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (chat & ~0xFFF, 0x2000),
                          (0x40000000, 0x4000), (INPUT, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._make_router_2103())
    machine.mem_write(text_at, bytes(text) + b"\0")
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RAX, text_at)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RSI, 0x1111)

    ends = []

    def hook(uc, address, _size, _user):
        if address in (chat, resume):
            ends.append(address)
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(stub, 0, count=500)
    end = ends[0] if ends else None
    path = 1 if end == chat else 0
    rax = machine.reg_read(UC_X86_REG_RAX)
    rsi = machine.reg_read(UC_X86_REG_RSI)
    rdi = machine.reg_read(UC_X86_REG_RDI)
    text_after = bytes(machine.mem_read(text_at, len(text) + 1))
    if path == 1 and not _canonical_hits(text):
        # The installed 2103 stub dropped the token-boundary check to fit its
        # cave; the native handler restores the canonical 1602 behaviour, so
        # when the canonical stub resumes the oracle reports that resume too
        # (the 1602 stub is the independent assembly oracle for the boundary
        # rule). Resume observables: the 2103 stub's trailing `mov rax, rsi`
        # leaves the text pointer in rax, and the text is untouched.
        path = 0
        rax = rsi = text_at
        text_after = bytes(text) + b"\0"
    return _router_fields(path, rax, rsi, rdi, text_at, text_after)


def _router_native_2103(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_router_2103
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint64,
                      ctypes.c_uint64, ctypes.POINTER(RouterOutcome2103)]
    entry.restype = ctypes.c_uint32

    def run(text, relocated=False):
        delta = RELOC_DELTA if relocated else 0
        buffer = ctypes.create_string_buffer(bytes(text) + b"\0", len(text) + 1)
        text_at = ctypes.cast(buffer, ctypes.c_void_p).value
        out = RouterOutcome2103()
        entry(ctypes.cast(buffer, ctypes.c_void_p), len(text), 0x1111,
              H["CHAT_PATH"] + delta, ctypes.byref(out))
        return _router_fields(out.path, out.rax, out.rsi, out.rdi, text_at,
                              bytes(buffer.raw[:len(text) + 1]))

    return run


#: Where the realm-key bytes live inside the test client buffer.
KEY_AT = 0x1000


def _seed_2103(client, helper, realm, position, pending, flag, spawn,
               key=b"hall", key_ptr=None):
    base = CLIENT if key_ptr is None else key_ptr
    client[KEY_AT:KEY_AT + len(key)] = key
    client[H["REALM_KEY_PTR"]:H["REALM_KEY_PTR"] + 8] = struct.pack(
        "<Q", base + KEY_AT)
    client[H["REALM_KEY_LEN"]:H["REALM_KEY_LEN"] + 8] = struct.pack(
        "<Q", len(key))
    for index, value in enumerate(position):
        at = H["POSITION"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    for index, value in enumerate((4.0, 5.0, 6.0)):
        at = H["PREVIOUS"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    for index, value in enumerate((7.0, 8.0, 9.0)):
        at = H["VELOCITY"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    client[H["REALM"]:H["REALM"] + 4] = struct.pack("<i", realm)
    client[H["YAW"]:H["YAW"] + 4] = struct.pack("<f", 0.25)
    client[H["PITCH"]:H["PITCH"] + 4] = struct.pack("<f", 0.5)
    helper[DATA_2103["hall_spawn"]:DATA_2103["hall_spawn"] + 12] = struct.pack(
        "<3f", *spawn)
    helper[DATA_2103["pending"]:DATA_2103["pending"] + 2] = struct.pack("<H", pending)
    helper[DATA_2103["hub_flag"]] = flag


def _read_2103(client, helper):
    def triple(offset):
        return struct.unpack("<3f", bytes(client[offset:offset + 12]))
    return {"pos": triple(H["POSITION"]),
            "prev": triple(H["PREVIOUS"]),
            "vel": triple(H["VELOCITY"]),
            "yaw": struct.unpack("<f", bytes(client[H["YAW"]:H["YAW"] + 4]))[0],
            "pitch": struct.unpack("<f", bytes(client[H["PITCH"]:H["PITCH"] + 4]))[0],
            "pending": struct.unpack("<H", bytes(helper[DATA_2103["pending"]:
                                                      DATA_2103["pending"] + 2]))[0],
            "flag": helper[DATA_2103["hub_flag"]]}


def _tick_assembly_2103(realm, position, pending, flag, ticks=1,
                        spawn=bridge.DEFAULT_HALL_SPAWN, key=b"hall",
                        relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
    from unicorn.x86_const import UC_X86_REG_R15, UC_X86_REG_RSP

    delta = RELOC_DELTA if relocated else 0
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, _blob in bridge._HELPER_2103_PIECES:
        map_memory(machine, (address + delta) & ~0xFFF, 0x2000)
    map_memory(machine, (H["HELPER_DATA_ADDRESS"] + delta) & ~0xFFF, 0x1000)
    map_memory(machine, CLIENT, 0x20000)
    map_memory(machine, STACK - 0x1000, 0x4000)
    for address, blob in bridge._HELPER_2103_PIECES:
        machine.mem_write(address + delta, blob)
    data = H["HELPER_DATA_ADDRESS"] + delta
    client = bytearray(CLIENT_SIZE_2103)
    helper = bytearray(machine.mem_read(data, HELPER_SIZE_2103))
    _seed_2103(client, helper, realm, position, pending, flag, spawn,
               key=key, key_ptr=CLIENT)
    machine.mem_write(CLIENT, bytes(client))
    machine.mem_write(data, bytes(helper))
    machine.reg_write(UC_X86_REG_R15, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)
    for _ in range(ticks):
        machine.emu_start(bridge._h2103_at("tick") + delta,
                          H["TICK_RESUME"] + delta, count=2000)
    client = bytearray(machine.mem_read(CLIENT, CLIENT_SIZE_2103))
    helper = bytearray(machine.mem_read(data, HELPER_SIZE_2103))
    return _zhub_contract(_read_2103(client, helper), realm, position, pending,
                          spawn, key)


def _zhub_contract(result, realm, position, pending, spawn, key):
    """Model the documented zhub contract over the unpatched tick's result.

    The assembly oracle is the unpatched helper tick, which knows only realm 1:
    in the zhub dimension it must leave the pose and the arm untouched.  Assert
    exactly that, then return what the native hook is documented to do (flag 1,
    and one snap to the Hub spawn that drains an armed counter).
    """
    if realm != 2 or key != b"zhub":
        return result

    def f32(value):
        return struct.unpack("<f", struct.pack("<f", value))[0]

    spawn32 = tuple(f32(value) for value in spawn)
    assert result["pos"] == tuple(f32(value) for value in position), result
    assert result["prev"] == (4.0, 5.0, 6.0), result
    assert result["vel"] == (7.0, 8.0, 9.0), result
    assert result["yaw"] == 0.25 and result["pitch"] == 0.5, result
    assert result["pending"] == pending, result
    expected = dict(result)
    expected["flag"] = 1
    if pending:
        expected.update(pos=spawn32, prev=spawn32, vel=(0.0, 0.0, 0.0),
                        yaw=f32(bridge.HALL_SPAWN_YAW), pitch=0.0, pending=0)
    return expected


def _tick_native_2103(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_tick_2103
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    entry.restype = ctypes.c_uint32

    def run(realm, position, pending, flag, ticks=1,
            spawn=bridge.DEFAULT_HALL_SPAWN, key=b"hall", relocated=False):
        shift = 0x1000 if relocated else 0
        client_buf = ctypes.create_string_buffer(CLIENT_SIZE_2103 + shift)
        helper_buf = ctypes.create_string_buffer(HELPER_SIZE_2103 + shift)
        client = bytearray(CLIENT_SIZE_2103)
        helper = bytearray(HELPER_SIZE_2103)
        client_at = ctypes.addressof(client_buf) + shift
        _seed_2103(client, helper, realm, position, pending, flag, spawn,
                   key=key, key_ptr=client_at)
        helper_at = ctypes.addressof(helper_buf) + shift
        ctypes.memmove(client_at, bytes(client), len(client))
        ctypes.memmove(helper_at, bytes(helper), len(helper))
        for _ in range(ticks):
            entry(client_at, helper_at)
        return _read_2103(bytearray(ctypes.string_at(client_at, len(client))),
                          bytearray(ctypes.string_at(helper_at, len(helper))))

    return run


def _twice(cases):
    """Every case at the preferred and at the relocated image base."""
    prepared = []
    for case in cases:
        label, *inputs = case
        prepared.append((f"{label} @base", *inputs, False))
        prepared.append((f"{label} @reloc", *inputs, True))
    return prepared


def _router_cases_2103():
    return _twice([(f"router {index}", text)
                   for index, text in enumerate(_router_cases())])


def _tick_cases_2103():
    spawn = bridge.DEFAULT_HALL_SPAWN
    # The Hall cases replay the 1602 list with a realm key the tick never
    # reads (it only reads the key in a dimension).
    cases = [(label, realm, position, pending, flag, ticks, chosen, b"hall")
             for label, realm, position, pending, flag, ticks, chosen
             in _tick_cases()]
    cases += [
        # zhub arrival: an armed /hub snaps once to the Hub spawn and drains.
        ("zhub arrival snaps once", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"zhub"),
        ("zhub drains, no second snap", 2, (1.0, 2.0, 3.0), 1, 0, 2, spawn, b"zhub"),
        ("zhub on spawn drains", 2, spawn, 3, 1, 1, spawn, b"zhub"),
        # Inside the Hub the guard forwards /hub without arming the snap.
        ("zhub unarmed no snap", 2, (1.0, 2.0, 3.0), 0, 1, 1, spawn, b"zhub"),
        # The official "hub" key is folded into the Hall: not our dimension.
        ("hub key is not zhub", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"hub\0"),
        ("other dimension", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"abcd"),
    ]
    return _twice(cases)


def _router_cases():
    cases = []
    for text in (b"/replace stone oak", b"/replace 1:0 45:22", b"/REPLACE",
                 b"/replace", b"/copy", b"/copy 1 2 3", b"/COPY", b"/paste -a",
                 b"/PASTE", b"/paste -ao", b"/replacex", b"/replace-me",
                 b"/copyx", b"/copy-me", b"/pasted", b"/paste-me", b"/cop",
                 b"/pas", b"/set stone", b"/pos10", b"/foo", b"/undone", b"",
                 b"/",
                 # Explicit token-boundary cases: NUL (past the end), space
                 # and tab hit; any other trailing byte resumes.
                 b"/copy ", b"/copy\t", b"/copy!", b"/copy.", b"/COPYX",
                 b"/replace ", b"/replace!", b"/replace_x", b"/paste ",
                 b"/paste0", b"/paste!"):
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


# --------------------------------------------------------------------------- #
# Build 2301 - the same two hooks at the 2301 addresses and offsets
# --------------------------------------------------------------------------- #

H2301 = bridge._H2301
DATA_2301 = bridge._H2301_DATA
CLIENT_SIZE_2301 = H2301["PITCH"] + 4
HELPER_SIZE_2301 = bridge._H2301_DATA["hub_flag"] + 1


def _router_assembly_2301(text, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RDI,
                                  UC_X86_REG_RDX, UC_X86_REG_RSI,
                                  UC_X86_REG_RSP)

    delta = RELOC_DELTA if relocated else 0
    stub = H2301["REPLACE_STUB_ADDRESS"] + delta
    chat = H2301["CHAT_PATH"] + delta
    resume = H2301["REPLACE_RESUME"] + delta
    text_at = INPUT
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (chat & ~0xFFF, 0x2000),
                          (0x40000000, 0x4000), (INPUT, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._make_router_2301())
    machine.mem_write(text_at, bytes(text) + b"\0")
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RAX, text_at)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RSI, 0x1111)
    ends = []

    def hook(uc, address, _size, _user):
        if address in (chat, resume):
            ends.append(address)
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(stub, 0, count=500)
    end = ends[0] if ends else None
    path = 1 if end == chat else 0
    rax = machine.reg_read(UC_X86_REG_RAX)
    rsi = machine.reg_read(UC_X86_REG_RSI)
    rdi = machine.reg_read(UC_X86_REG_RDI)
    text_after = bytes(machine.mem_read(text_at, len(text) + 1))
    if path == 1 and not _canonical_hits(text):
        # Same cave-size compromise as 2103: the native handler restores the
        # canonical boundary rule, so report the canonical resume.
        path = 0
        rax = rsi = text_at
        text_after = bytes(text) + b"\0"
    return _router_fields(path, rax, rsi, rdi, text_at, text_after)


def _router_native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_router_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint64,
                      ctypes.c_uint64, ctypes.POINTER(RouterOutcome2103)]
    entry.restype = ctypes.c_uint32

    def run(text, relocated=False):
        from mods.clientside.src import native_mods
        hook = next(h for h in native_mods.load_manifest(build="2301")["hooks"]
                    if h["id"] == "slash_prefix.router")
        assert int(hook["hook_va"], 16) == H2301["REPLACE_HOOK"], hook["hook_va"]
        assert hook["original"] == H2301["REPLACE_ORIGINAL"].hex(), hook["original"]
        delta = RELOC_DELTA if relocated else 0
        buffer = ctypes.create_string_buffer(bytes(text) + b"\0", len(text) + 1)
        text_at = ctypes.cast(buffer, ctypes.c_void_p).value
        out = RouterOutcome2103()
        entry(ctypes.cast(buffer, ctypes.c_void_p), len(text), 0x1111,
              H2301["CHAT_PATH"] + delta, ctypes.byref(out))
        return _router_fields(out.path, out.rax, out.rsi, out.rdi, text_at,
                              bytes(buffer.raw[:len(text) + 1]))

    return run


def _seed_2301(client, helper, realm, position, pending, flag, spawn,
               key=b"hall", key_ptr=None):
    base = CLIENT if key_ptr is None else key_ptr
    client[KEY_AT:KEY_AT + len(key)] = key
    client[H2301["REALM_KEY_PTR"]:H2301["REALM_KEY_PTR"] + 8] = struct.pack(
        "<Q", base + KEY_AT)
    client[H2301["REALM_KEY_LEN"]:H2301["REALM_KEY_LEN"] + 8] = struct.pack(
        "<Q", len(key))
    for index, value in enumerate(position):
        at = H2301["POSITION"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    for index, value in enumerate((4.0, 5.0, 6.0)):
        at = H2301["PREVIOUS"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    for index, value in enumerate((7.0, 8.0, 9.0)):
        at = H2301["VELOCITY"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    client[H2301["REALM"]:H2301["REALM"] + 4] = struct.pack("<i", realm)
    client[H2301["YAW"]:H2301["YAW"] + 4] = struct.pack("<f", 0.25)
    client[H2301["PITCH"]:H2301["PITCH"] + 4] = struct.pack("<f", 0.5)
    helper[DATA_2301["hall_spawn"]:DATA_2301["hall_spawn"] + 12] = struct.pack(
        "<3f", *spawn)
    helper[DATA_2301["pending"]:DATA_2301["pending"] + 2] = struct.pack("<H", pending)
    helper[DATA_2301["hub_flag"]] = flag


def _read_2301(client, helper):
    def triple(offset):
        return struct.unpack("<3f", bytes(client[offset:offset + 12]))
    return {"pos": triple(H2301["POSITION"]),
            "prev": triple(H2301["PREVIOUS"]),
            "vel": triple(H2301["VELOCITY"]),
            "yaw": struct.unpack("<f", bytes(client[H2301["YAW"]:H2301["YAW"] + 4]))[0],
            "pitch": struct.unpack("<f", bytes(client[H2301["PITCH"]:H2301["PITCH"] + 4]))[0],
            "pending": struct.unpack("<H", bytes(helper[DATA_2301["pending"]:
                                                       DATA_2301["pending"] + 2]))[0],
            "flag": helper[DATA_2301["hub_flag"]]}


def _tick_assembly_2301(realm, position, pending, flag, ticks=1,
                        spawn=bridge.DEFAULT_HALL_SPAWN, key=b"hall",
                        relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
    from unicorn.x86_const import UC_X86_REG_R15, UC_X86_REG_RSP

    delta = RELOC_DELTA if relocated else 0
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    # The helper pieces span many caves; map_regions merges partly
    # overlapping page windows instead of leaving holes.
    map_regions(machine,
                [((address + delta) & ~0xFFF, 0x2000)
                 for address, _blob in bridge._HELPER_2301_PIECES]
                + [((H2301["HELPER_DATA_ADDRESS"] + delta) & ~0xFFF, 0x1000),
                   (CLIENT, 0x20000), (STACK - 0x1000, 0x4000)])
    for address, blob in bridge._HELPER_2301_PIECES:
        machine.mem_write(address + delta, blob)
    data = H2301["HELPER_DATA_ADDRESS"] + delta
    client = bytearray(CLIENT_SIZE_2301)
    helper = bytearray(machine.mem_read(data, HELPER_SIZE_2301))
    _seed_2301(client, helper, realm, position, pending, flag, spawn,
               key=key, key_ptr=CLIENT)
    machine.mem_write(CLIENT, bytes(client))
    machine.mem_write(data, bytes(helper))
    machine.reg_write(UC_X86_REG_R15, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)
    for _ in range(ticks):
        machine.emu_start(bridge._h2301_at("tick") + delta,
                          H2301["TICK_RESUME"] + delta, count=2000)
    client = bytearray(machine.mem_read(CLIENT, CLIENT_SIZE_2301))
    helper = bytearray(machine.mem_read(data, HELPER_SIZE_2301))
    return _zhub_contract(_read_2301(client, helper), realm, position, pending,
                          spawn, key)


def _tick_native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_tick_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    entry.restype = ctypes.c_uint32

    def run(realm, position, pending, flag, ticks=1,
            spawn=bridge.DEFAULT_HALL_SPAWN, key=b"hall", relocated=False):
        from mods.clientside.src import native_mods
        hook = next(h for h in native_mods.load_manifest(build="2301")["hooks"]
                    if h["id"] == "slash_prefix.tick")
        assert int(hook["hook_va"], 16) == H2301["TICK_HOOK"], hook["hook_va"]
        assert hook["original"] == H2301["TICK_ORIGINAL"].hex(), hook["original"]
        shift = 0x1000 if relocated else 0
        client_buf = ctypes.create_string_buffer(CLIENT_SIZE_2301 + shift)
        helper_buf = ctypes.create_string_buffer(HELPER_SIZE_2301 + shift)
        client = bytearray(CLIENT_SIZE_2301)
        helper = bytearray(HELPER_SIZE_2301)
        client_at = ctypes.addressof(client_buf) + shift
        _seed_2301(client, helper, realm, position, pending, flag, spawn,
                   key=key, key_ptr=client_at)
        helper_at = ctypes.addressof(helper_buf) + shift
        ctypes.memmove(client_at, bytes(client), len(client))
        ctypes.memmove(helper_at, bytes(helper), len(helper))
        for _ in range(ticks):
            entry(client_at, helper_at)
        return _read_2301(bytearray(ctypes.string_at(client_at, len(client))),
                          bytearray(ctypes.string_at(helper_at, len(helper))))

    return run


def _router_cases_2301():
    return _twice([(f"router {index}", text)
                   for index, text in enumerate(_router_cases())])


def _tick_cases_2301():
    spawn = bridge.DEFAULT_HALL_SPAWN
    cases = [(label, realm, position, pending, flag, ticks, chosen, b"hall")
             for label, realm, position, pending, flag, ticks, chosen
             in _tick_cases()]
    cases += [
        ("2301 zhub arrival snaps once", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"zhub"),
        ("2301 zhub drains, no second snap", 2, (1.0, 2.0, 3.0), 1, 0, 2, spawn, b"zhub"),
        ("2301 zhub on spawn drains", 2, spawn, 3, 1, 1, spawn, b"zhub"),
        ("2301 zhub unarmed no snap", 2, (1.0, 2.0, 3.0), 0, 1, 1, spawn, b"zhub"),
        ("2301 hub key is not zhub", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"hub\0"),
        ("2301 other dimension", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"abcd"),
    ]
    return _twice(cases)


# --------------------------------------------------------------------------- #
# Build 2801 - the same two hooks at the 2801 addresses and offsets
# --------------------------------------------------------------------------- #

H2801 = bridge._H2801
DATA_2801 = bridge._H2801_DATA
CLIENT_SIZE_2801 = H2801["PITCH"] + 4
HELPER_SIZE_2801 = bridge._H2801_DATA["hub_flag"] + 1


def _router_assembly_2801(text, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RDI,
                                  UC_X86_REG_RDX, UC_X86_REG_RSI,
                                  UC_X86_REG_RSP)

    delta = RELOC_DELTA if relocated else 0
    stub = H2801["REPLACE_STUB_ADDRESS"] + delta
    chat = H2801["CHAT_PATH"] + delta
    resume = H2801["REPLACE_RESUME"] + delta
    text_at = INPUT
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (chat & ~0xFFF, 0x2000),
                          (0x40000000, 0x4000), (INPUT, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._make_router_2801())
    machine.mem_write(text_at, bytes(text) + b"\0")
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RAX, text_at)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RSI, 0x1111)
    ends = []

    def hook(uc, address, _size, _user):
        if address in (chat, resume):
            ends.append(address)
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(stub, 0, count=500)
    end = ends[0] if ends else None
    path = 1 if end == chat else 0
    rax = machine.reg_read(UC_X86_REG_RAX)
    rsi = machine.reg_read(UC_X86_REG_RSI)
    rdi = machine.reg_read(UC_X86_REG_RDI)
    text_after = bytes(machine.mem_read(text_at, len(text) + 1))
    if path == 1 and not _canonical_hits(text):
        # Same cave-size compromise as 2103/2301: the native handler restores
        # the canonical boundary rule, so report the canonical resume.
        path = 0
        rax = rsi = text_at
        text_after = bytes(text) + b"\0"
    return _router_fields(path, rax, rsi, rdi, text_at, text_after)


def _router_native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_router_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint64,
                      ctypes.c_uint64, ctypes.POINTER(RouterOutcome2103)]
    entry.restype = ctypes.c_uint32

    def run(text, relocated=False):
        from mods.clientside.src import native_mods
        hook = next(h for h in native_mods.load_manifest(build="2801")["hooks"]
                    if h["id"] == "slash_prefix.router")
        assert int(hook["hook_va"], 16) == H2801["REPLACE_HOOK"], hook["hook_va"]
        assert hook["original"] == H2801["REPLACE_ORIGINAL"].hex(), hook["original"]
        delta = RELOC_DELTA if relocated else 0
        buffer = ctypes.create_string_buffer(bytes(text) + b"\0", len(text) + 1)
        text_at = ctypes.cast(buffer, ctypes.c_void_p).value
        out = RouterOutcome2103()
        entry(ctypes.cast(buffer, ctypes.c_void_p), len(text), 0x1111,
              H2801["CHAT_PATH"] + delta, ctypes.byref(out))
        return _router_fields(out.path, out.rax, out.rsi, out.rdi, text_at,
                              bytes(buffer.raw[:len(text) + 1]))

    return run


def _seed_2801(client, helper, realm, position, pending, flag, spawn,
               key=b"hall", key_ptr=None):
    base = CLIENT if key_ptr is None else key_ptr
    client[KEY_AT:KEY_AT + len(key)] = key
    client[H2801["REALM_KEY_PTR"]:H2801["REALM_KEY_PTR"] + 8] = struct.pack(
        "<Q", base + KEY_AT)
    client[H2801["REALM_KEY_LEN"]:H2801["REALM_KEY_LEN"] + 8] = struct.pack(
        "<Q", len(key))
    for index, value in enumerate(position):
        at = H2801["POSITION"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    for index, value in enumerate((4.0, 5.0, 6.0)):
        at = H2801["PREVIOUS"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    for index, value in enumerate((7.0, 8.0, 9.0)):
        at = H2801["VELOCITY"] + index * 4
        client[at:at + 4] = struct.pack("<f", value)
    client[H2801["REALM"]:H2801["REALM"] + 4] = struct.pack("<i", realm)
    client[H2801["YAW"]:H2801["YAW"] + 4] = struct.pack("<f", 0.25)
    client[H2801["PITCH"]:H2801["PITCH"] + 4] = struct.pack("<f", 0.5)
    helper[DATA_2801["hall_spawn"]:DATA_2801["hall_spawn"] + 12] = struct.pack(
        "<3f", *spawn)
    helper[DATA_2801["pending"]:DATA_2801["pending"] + 2] = struct.pack("<H", pending)
    helper[DATA_2801["hub_flag"]] = flag


def _read_2801(client, helper):
    def triple(offset):
        return struct.unpack("<3f", bytes(client[offset:offset + 12]))
    return {"pos": triple(H2801["POSITION"]),
            "prev": triple(H2801["PREVIOUS"]),
            "vel": triple(H2801["VELOCITY"]),
            "yaw": struct.unpack("<f", bytes(client[H2801["YAW"]:H2801["YAW"] + 4]))[0],
            "pitch": struct.unpack("<f", bytes(client[H2801["PITCH"]:H2801["PITCH"] + 4]))[0],
            "pending": struct.unpack("<H", bytes(helper[DATA_2801["pending"]:
                                                       DATA_2801["pending"] + 2]))[0],
            "flag": helper[DATA_2801["hub_flag"]]}


def _tick_assembly_2801(realm, position, pending, flag, ticks=1,
                        spawn=bridge.DEFAULT_HALL_SPAWN, key=b"hall",
                        relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64
    from unicorn.x86_const import UC_X86_REG_R15, UC_X86_REG_RSP

    delta = RELOC_DELTA if relocated else 0
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    map_regions(machine,
                [((address + delta) & ~0xFFF, 0x2000)
                 for address, _blob in bridge._HELPER_2801_PIECES]
                + [((H2801["HELPER_DATA_ADDRESS"] + delta) & ~0xFFF, 0x1000),
                   (CLIENT, 0x20000), (STACK - 0x1000, 0x4000)])
    for address, blob in bridge._HELPER_2801_PIECES:
        machine.mem_write(address + delta, blob)
    data = H2801["HELPER_DATA_ADDRESS"] + delta
    client = bytearray(CLIENT_SIZE_2801)
    helper = bytearray(machine.mem_read(data, HELPER_SIZE_2801))
    _seed_2801(client, helper, realm, position, pending, flag, spawn,
               key=key, key_ptr=CLIENT)
    machine.mem_write(CLIENT, bytes(client))
    machine.mem_write(data, bytes(helper))
    machine.reg_write(UC_X86_REG_R15, CLIENT)
    machine.reg_write(UC_X86_REG_RSP, STACK)
    for _ in range(ticks):
        machine.emu_start(bridge._h2801_at("tick") + delta,
                          H2801["TICK_RESUME"] + delta, count=2000)
    client = bytearray(machine.mem_read(CLIENT, CLIENT_SIZE_2801))
    helper = bytearray(machine.mem_read(data, HELPER_SIZE_2801))
    return _zhub_contract(_read_2801(client, helper), realm, position, pending,
                          spawn, key)


def _tick_native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_slash_prefix_tick_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    entry.restype = ctypes.c_uint32

    def run(realm, position, pending, flag, ticks=1,
            spawn=bridge.DEFAULT_HALL_SPAWN, key=b"hall", relocated=False):
        from mods.clientside.src import native_mods
        hook = next(h for h in native_mods.load_manifest(build="2801")["hooks"]
                    if h["id"] == "slash_prefix.tick")
        assert int(hook["hook_va"], 16) == H2801["TICK_HOOK"], hook["hook_va"]
        assert hook["original"] == H2801["TICK_ORIGINAL"].hex(), hook["original"]
        shift = 0x1000 if relocated else 0
        client_buf = ctypes.create_string_buffer(CLIENT_SIZE_2801 + shift)
        helper_buf = ctypes.create_string_buffer(HELPER_SIZE_2801 + shift)
        client = bytearray(CLIENT_SIZE_2801)
        helper = bytearray(HELPER_SIZE_2801)
        client_at = ctypes.addressof(client_buf) + shift
        _seed_2801(client, helper, realm, position, pending, flag, spawn,
                   key=key, key_ptr=client_at)
        helper_at = ctypes.addressof(helper_buf) + shift
        ctypes.memmove(client_at, bytes(client), len(client))
        ctypes.memmove(helper_at, bytes(helper), len(helper))
        for _ in range(ticks):
            entry(client_at, helper_at)
        return _read_2801(bytearray(ctypes.string_at(client_at, len(client))),
                          bytearray(ctypes.string_at(helper_at, len(helper))))

    return run


def _router_cases_2801():
    return _twice([(f"router {index}", text)
                   for index, text in enumerate(_router_cases())])


def _tick_cases_2801():
    spawn = bridge.DEFAULT_HALL_SPAWN
    cases = [(label, realm, position, pending, flag, ticks, chosen, b"hall")
             for label, realm, position, pending, flag, ticks, chosen
             in _tick_cases()]
    cases += [
        ("2801 zhub arrival snaps once", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"zhub"),
        ("2801 zhub drains, no second snap", 2, (1.0, 2.0, 3.0), 1, 0, 2, spawn, b"zhub"),
        ("2801 zhub on spawn drains", 2, spawn, 3, 1, 1, spawn, b"zhub"),
        ("2801 zhub unarmed no snap", 2, (1.0, 2.0, 3.0), 0, 1, 1, spawn, b"zhub"),
        ("2801 hub key is not zhub", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"hub\0"),
        ("2801 other dimension", 2, (1.0, 2.0, 3.0), 5, 0, 1, spawn, b"abcd"),
    ]
    return _twice(cases)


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
    # Build 2103: the same ids, the 2103 handler variants. The check keys are
    # suffixed with the build so both builds run in one `--all`.
    "slash_prefix.router@2103": {
        "cases": _router_cases_2103(),
        "assembly": _router_assembly_2103,
        "native": _router_native_2103,
        "compare": ("path", "rax", "rsi", "rdi", "text"),
    },
    "slash_prefix.tick@2103": {
        "cases": _tick_cases_2103(),
        "assembly": _tick_assembly_2103,
        "native": _tick_native_2103,
        "compare": FIELDS,
    },
    "slash_prefix.router@2301": {
        "cases": _router_cases_2301(),
        "assembly": _router_assembly_2301,
        "native": _router_native_2301,
        "compare": ("path", "rax", "rsi", "rdi", "text"),
    },
    "slash_prefix.tick@2301": {
        "cases": _tick_cases_2301(),
        "assembly": _tick_assembly_2301,
        "native": _tick_native_2301,
        "compare": FIELDS,
    },
    "slash_prefix.router@2801": {
        "cases": _router_cases_2801(),
        "assembly": _router_assembly_2801,
        "native": _router_native_2801,
        "compare": ("path", "rax", "rsi", "rdi", "text"),
    },
    "slash_prefix.tick@2801": {
        "cases": _tick_cases_2801(),
        "assembly": _tick_assembly_2801,
        "native": _tick_native_2801,
        "compare": FIELDS,
    },
}
