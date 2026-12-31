"""Differential check for the whole 1602 `.tp` chain (tp-command).

Assembly oracle: the real chain in unicorn - the player stub
(``tp_player_1207.make_player_stub``) at its cave, falling into the coordinate
stub (``tp_bridge_1207.make_stub``) at the .reloc tail - with the teleport
routine and the chat printer faked, exactly like ``_re/test_tp_player_1207.py``
and ``_re/test_tp_bridge_1207.py``.

Native side: ``pebble_test_tp_command`` from ``pebble_native.dll``: the same
decision and effects with the game calls recorded into its ``Outcome``.

The client image is one shared layout (roster, remote render entry, pose,
connection state) built at a caller-chosen base address, so both runners see
identical fields and only the pointers differ.
"""
import ctypes
import struct

from mods.clientside.src import tp_bridge_1207 as tp
from mods.clientside.src import tp_player_1207 as player, native_mods
from _re.native_checks.common import map_memory, map_regions

CLIENT_SIZE = 0x20000
# Offsets inside the client image (all pointers point back into it).
ROSTER = 0x10000
ID_AT = 0x18000
NAME_AT = 0x19000
REMOTE = 0x1A000
ENTRY = REMOTE + 0x10
ENTRY_ID_AT = 0x1B000

POSITION = 0x14550


def build_image(base, players=(("alice", "a" * 32),), remote_id="a" * 32,
                remote_count=1, connected=True):
    """The client buffer both runners get, with pointers written for ``base``."""
    image = bytearray(CLIENT_SIZE)

    def put(offset, data):
        image[offset:offset + len(data)] = data

    def qword(offset, value):
        put(offset, struct.pack("<Q", value))

    put(0x8328, struct.pack("<i", 1 if connected else -1))
    qword(0xAC00, base + ROSTER)
    qword(0xAC08, len(players))
    for index, (name, ident) in enumerate(players):
        record = ROSTER + index * 0x50
        qword(record + 0x20, len(ident))
        qword(record + 0x28, base + ID_AT + index * 0x40)
        qword(record + 0x40, base + NAME_AT + index * 0x40)
        qword(record + 0x48, len(name))
        put(ID_AT + index * 0x40, ident.encode())
        put(NAME_AT + index * 0x40, name.encode())
    qword(0x1180, base + ENTRY)
    qword(0x1188, remote_count)
    put(REMOTE, struct.pack("<3f", 11.0, 22.0, 33.0))
    qword(ENTRY + 0x58, base + ENTRY_ID_AT)
    qword(ENTRY + 0x60, len(remote_id))
    put(ENTRY_ID_AT, remote_id.encode())
    return image


def _options(players=(("alice", "a" * 32),), remote_id="a" * 32, remote_count=1,
             connected=True):
    return {"players": players, "remote_id": remote_id,
            "remote_count": remote_count, "connected": connected}


def _assembly(text, options):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_R15, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP,
                                   UC_X86_REG_RAX, UC_X86_REG_RCX,
                                   UC_X86_REG_RDX)

    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((player.PLAYER_STUB_ADDRESS & ~0xFFF, 0x2000),
                          (player.PLAYER_DATA_ADDRESS & ~0xFFF, 0x2000),
                          (tp.STUB_ADDRESS & ~0xFFF, 0x2000),
                          (client, CLIENT_SIZE), (stack - 0x1000, 0x4000),
                          (text_at, 0x1000),
                          (player.PRINTER & ~0xFFF, 0x2000),
                          (player.EPILOGUE & ~0xFFF, 0x2000),
                          (tp.CONNECTED & ~0xFFF, 0x2000),
                          (tp.OFFLINE & ~0xFFF, 0x2000),
                          (tp.TELEPORT & ~0xFFF, 0x2000),
                          (tp.DONE & ~0xFFF, 0x2000)):
        map_memory(machine, address, size)
    code, data = player.make_player_stub(player.PLAYER_STUB_ADDRESS)
    machine.mem_write(player.PLAYER_STUB_ADDRESS, code)
    machine.mem_write(player.PLAYER_DATA_ADDRESS, data)
    machine.mem_write(tp.STUB_ADDRESS, tp.make_stub())
    image = build_image(client, **options)
    machine.mem_write(client, bytes(image))
    machine.mem_write(text_at, bytes(text))
    machine.mem_write(stack + 0x70, struct.pack("<Q", client))
    machine.reg_write(UC_X86_REG_RAX, client)
    machine.reg_write(UC_X86_REG_R15, text_at)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"teleports": [], "prints": [], "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == tp.TELEPORT:
            slices = uc.reg_read(UC_X86_REG_RDX)
            argc = uc.reg_read(UC_X86_REG_R8)
            tokens = []
            for index in range(argc):
                pointer, length = struct.unpack(
                    "<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                tokens.append(bytes(uc.mem_read(pointer, length)))
            observed["teleports"].append((uc.reg_read(UC_X86_REG_RCX) - client,
                                          tokens))
            fake_ret(uc)
        elif address == player.PRINTER:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append(bytes(uc.mem_read(rdx, length)))
            fake_ret(uc)
        elif address in (tp.CONNECTED, tp.OFFLINE, tp.DONE):
            observed["end"] = address
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(player.PLAYER_STUB_ADDRESS, 0, count=4000)
    position = struct.unpack("<3f", bytes(machine.mem_read(client + POSITION, 12)))
    if observed["teleports"]:
        path = 2
    elif observed["prints"]:
        path = 3
    elif observed["end"] == tp.OFFLINE:
        path = 1
    else:
        path = 0
    return {"path": path,
            "tokens": observed["teleports"][0][1] if observed["teleports"] else [],
            "teleport_client": observed["teleports"][0][0] if observed["teleports"] else 0,
            "msg": observed["prints"][0] if observed["prints"] else b"",
            "position": position}


class Outcome(ctypes.Structure):
    """Mirror of `tp_command::Outcome` in the Rust module."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("teleport_client", ctypes.c_uint64),
        ("argc", ctypes.c_uint32),
        ("token_len", ctypes.c_uint32 * 3),
        ("token_data", ctypes.c_ubyte * 96),
        ("msg", ctypes.c_ubyte * 128),
        ("msg_len", ctypes.c_uint32),
    ]


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_tp_command
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, options):
        buffer = (ctypes.c_ubyte * CLIENT_SIZE)()
        base = ctypes.addressof(buffer)
        image = build_image(base, **options)
        ctypes.memmove(base, bytes(image), CLIENT_SIZE)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.cast(buffer, ctypes.c_void_p), ctypes.byref(out))
        tokens = []
        at = 0
        for index in range(out.argc):
            length = out.token_len[index]
            tokens.append(bytes(out.token_data[at:at + length]))
            at += length
        return {"path": out.path,
                "tokens": tokens,
                "teleport_client": (out.teleport_client - base
                                    if out.teleport_client else 0),
                "msg": bytes(out.msg[:out.msg_len]),
                "position": struct.unpack("<3f", bytes(buffer[POSITION:POSITION + 12]))}

    return run


# --------------------------------------------------------------------------- #
# Build 2103
# --------------------------------------------------------------------------- #
#
# Hook 0x140078982: rax = text, rdx = length, rbx = client.  The 2103 player
# stub only classifies the one-token form and falls through to the dispatcher
# (server-side `.tp <player>`); the coordinate stub calls 0x14007B640.

RELOC_DELTA = 0x40000000


def _assembly_2103(text, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP,
                                   UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RSI)

    shift = RELOC_DELTA if relocated else 0
    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    player_stub = player._TPP2103["PLAYER_STUB_ADDRESS"] + shift
    player_data = player._TPP2103["PLAYER_DATA_ADDRESS"] + shift
    coord_stub = player._TPP2103["COORD_STUB"] + shift
    teleport = 0x14007B640 + shift
    printer = player._TPP2103["PRINTER"] + shift
    epilogue = player._TPP2103["EPILOGUE"] + shift
    fall = player._TPP2103["FALL"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((player_stub & ~0xFFF, 0x2000),
                          (player_data & ~0xFFF, 0x2000),
                          (coord_stub & ~0xFFF, 0x2000),
                          (client, 0x10000), (stack - 0x1000, 0x4000),
                          (text_at, 0x1000), (printer & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000), (teleport & ~0xFFF, 0x2000),
                          (fall & ~0xFFF, 0x2000)):
        map_memory(machine, address, size)
    code, data = player._make_player_stub_2103(
        player._TPP2103["PLAYER_STUB_ADDRESS"])
    machine.mem_write(player_stub, code)
    machine.mem_write(player_data, data)
    machine.mem_write(coord_stub, tp._TP2103_STUB)
    machine.mem_write(text_at, bytes(text))
    machine.reg_write(UC_X86_REG_RAX, text_at)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RBX, client)
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"teleports": [], "prints": [], "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == teleport:
            slices = uc.reg_read(UC_X86_REG_RDX)
            argc = uc.reg_read(UC_X86_REG_R8)
            tokens = []
            for index in range(argc):
                pointer, length = struct.unpack(
                    "<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                tokens.append(bytes(uc.mem_read(pointer, length)))
            observed["teleports"].append((uc.reg_read(UC_X86_REG_RCX) - client,
                                          tokens))
            fake_ret(uc)
        elif address == printer:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append(bytes(uc.mem_read(rdx, length)))
            fake_ret(uc)
        elif address in (fall, epilogue):
            observed["end"] = "fall" if address == fall else "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(player_stub, 0, count=4000)
    if observed["teleports"]:
        path = 2
    elif observed["prints"]:
        path = 3
    elif observed["end"] == "epilogue":
        path = 1
    else:
        path = 0
    return {"path": path,
            "tokens": observed["teleports"][0][1] if observed["teleports"] else [],
            "teleport_client": observed["teleports"][0][0] if observed["teleports"] else 0,
            "msg": observed["prints"][0] if observed["prints"] else b""}


def _native_2103(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_tp_command_2103
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, relocated=False):
        shift = 0x1000 if relocated else 0
        buffer = ctypes.create_string_buffer(0x20000 + shift)
        base = ctypes.addressof(buffer) + shift
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.c_void_p(base), ctypes.byref(out))
        tokens = []
        at = 0
        for index in range(out.argc):
            length = out.token_len[index]
            tokens.append(bytes(out.token_data[at:at + length]))
            at += length
        return {"path": out.path, "tokens": tokens,
                "teleport_client": (out.teleport_client - base
                                    if out.teleport_client else 0),
                "msg": bytes(out.msg[:out.msg_len])}

    return run


def _cases_2103():
    texts = [b".tp 100 65 100", b"/tp ~5 ~ ~-3", b".tp ~ ~1 ~",
             b"/tp 10.5 ~ ~-2", b".TP  1\t2  3", b".tp 1 2 3   ",
             b".tp 1 2 3 4", b".tp 1 2", b".tp", b".tp  ", b".tp 1 2 3 x",
             b"", b"hello", b".tpa 1 2 3", b"/v", b".tp1 2 3", b".tp,1 2 3",
             b".tp\t", b"/tp alice bob", b".tp alice", b"/tp alice",
             b".TP ALICE", b".tp ali", b".tp alice  "]
    prepared = []
    for index, text in enumerate(texts):
        prepared.append((f"{index} {text!r} @base", text, False))
        prepared.append((f"{index} {text!r} @reloc", text, True))
    return prepared


def _cases():
    cases = []
    for text in (b".tp 100 65 100", b"/tp ~5 ~ ~-3", b".tp ~ ~1 ~",
                 b"/tp 10.5 ~ ~-2", b".TP  1\t2  3", b".tp 1 2 3   "):
        cases.append((f"coords {text!r}", text, _options()))
    for text in (b".tp 1 2 3 4", b".tp 1 2", b".tp", b".tp  ", b".tp 1 2 3 x",
                 b"", b"hello", b".tpa 1 2 3", b"/v", b".tp1 2 3", b".tp,1 2 3",
                 b".tp\t", b"/tp alice bob"):
        cases.append((f"pass {text!r}", text, _options()))
    for text in (b".tp alice", b"/tp alice", b".TP ALICE", b".tp ali",
                 b".tp alice  "):
        cases.append((f"player {text!r}", text, _options()))
    cases.append(("unknown name", b".tp bob", _options()))
    two = (("alice", "a" * 32), ("alex", "b" * 32))
    cases.append(("ambiguous prefix", b".tp al", _options(players=two)))
    cases.append(("two players, exact name", b".tp alice", _options(players=two)))
    cases.append(("id mismatch", b".tp alice", _options(remote_id="b" * 32)))
    cases.append(("several remotes", b".tp alice", _options(remote_count=2)))
    cases.append(("no remotes", b".tp alice", _options(remote_count=0)))
    cases.append(("no id", b".tp alice", _options(remote_id="")))
    cases.append(("offline coords", b".tp 1 2 3", _options(connected=False)))
    cases.append(("offline player", b".tp alice", _options(connected=False)))
    return cases


# --------------------------------------------------------------------------- #
# Build 2301
# --------------------------------------------------------------------------- #
#
# Hook 0x140078F02: rax = text, rdx = length, rbx = client.  The 2301 player
# stub only classifies the one-token form and falls through to the dispatcher;
# the coordinate stub calls 0x14007BBC0.


def _assembly_2301(text, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP,
                                   UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RSI)

    shift = RELOC_DELTA if relocated else 0
    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    player_stub = player._TPP2301["PLAYER_STUB_ADDRESS"] + shift
    player_data = player._TPP2301["PLAYER_DATA_ADDRESS"] + shift
    coord_stub = player._TPP2301["COORD_STUB"] + shift
    teleport = 0x14007BBC0 + shift
    printer = player._TPP2301["PRINTER"] + shift
    epilogue = player._TPP2301["EPILOGUE"] + shift
    fall = player._TPP2301["FALL"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    # fall and epilogue are on adjacent pages: map_regions merges them
    # instead of leaving a hole when the second mapping overlaps the first.
    map_regions(machine, [(player_stub & ~0xFFF, 0x2000),
                          (player_data & ~0xFFF, 0x2000),
                          (coord_stub & ~0xFFF, 0x2000),
                          (client, 0x10000), (stack - 0x1000, 0x4000),
                          (text_at, 0x1000), (printer & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000), (teleport & ~0xFFF, 0x2000),
                          (fall & ~0xFFF, 0x2000)])
    code, data = player._make_player_stub_2301(
        player._TPP2301["PLAYER_STUB_ADDRESS"])
    machine.mem_write(player_stub, code)
    machine.mem_write(player_data, data)
    machine.mem_write(coord_stub, tp._TP2301_STUB)
    machine.mem_write(text_at, bytes(text))
    machine.reg_write(UC_X86_REG_RAX, text_at)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RBX, client)
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"teleports": [], "prints": [], "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == teleport:
            slices = uc.reg_read(UC_X86_REG_RDX)
            argc = uc.reg_read(UC_X86_REG_R8)
            tokens = []
            for index in range(argc):
                pointer, length = struct.unpack(
                    "<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                tokens.append(bytes(uc.mem_read(pointer, length)))
            observed["teleports"].append((uc.reg_read(UC_X86_REG_RCX) - client,
                                          tokens))
            fake_ret(uc)
        elif address == printer:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append(bytes(uc.mem_read(rdx, length)))
            fake_ret(uc)
        elif address in (fall, epilogue):
            observed["end"] = "fall" if address == fall else "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(player_stub, 0, count=4000)
    if observed["teleports"]:
        path = 2
    elif observed["prints"]:
        path = 3
    elif observed["end"] == "epilogue":
        path = 1
    else:
        path = 0
    return {"path": path,
            "tokens": observed["teleports"][0][1] if observed["teleports"] else [],
            "teleport_client": observed["teleports"][0][0] if observed["teleports"] else 0,
            "msg": observed["prints"][0] if observed["prints"] else b"",
            "hook_va": tp._TP2301["HOOK"], "original": tp._TP2301["ORIGINAL"].hex()}


def _native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_tp_command_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, relocated=False):
        shift = 0x1000 if relocated else 0
        buffer = ctypes.create_string_buffer(0x20000 + shift)
        base = ctypes.addressof(buffer) + shift
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.c_void_p(base), ctypes.byref(out))
        tokens = []
        at = 0
        for index in range(out.argc):
            length = out.token_len[index]
            tokens.append(bytes(out.token_data[at:at + length]))
            at += length
        hook = next(h for h in native_mods.load_manifest(build="2301")["hooks"]
                    if h["id"] == "tp_command.chat")
        return {"path": out.path, "tokens": tokens,
                "teleport_client": (out.teleport_client - base
                                    if out.teleport_client else 0),
                "msg": bytes(out.msg[:out.msg_len]),
                "hook_va": int(hook["hook_va"], 16), "original": hook["original"]}

    return run


def _cases_2301():
    texts = [b".tp 100 65 100", b"/tp ~5 ~ ~-3", b".tp ~ ~1 ~",
             b"/tp 10.5 ~ ~-2", b".TP  1\t2  3", b".tp 1 2 3   ",
             b".tp 1 2 3 4", b".tp 1 2", b".tp", b".tp  ", b".tp 1 2 3 x",
             b"", b"hello", b".tpa 1 2 3", b"/v", b".tp1 2 3", b".tp,1 2 3",
             b".tp\t", b"/tp alice bob", b".tp alice", b"/tp alice",
             b".TP ALICE", b".tp ali", b".tp alice  "]
    prepared = []
    for index, text in enumerate(texts):
        prepared.append((f"{index} {text!r} @base", text, False))
        prepared.append((f"{index} {text!r} @reloc", text, True))
    return prepared


# --------------------------------------------------------------------------- #
# Build 2801
# --------------------------------------------------------------------------- #
#
# Hook 0x14008A3A2: rax = text, rdx = length, rbx = client (the 2801
# chat-submit function 0x14008A310).  The 2801 player stub only classifies the
# one-token form and falls through to the dispatcher; the coordinate stub
# calls 0x14008D080.


def _assembly_2801(text, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_R8, UC_X86_REG_RDI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP,
                                   UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RSI)

    shift = RELOC_DELTA if relocated else 0
    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    player_stub = player._TPP2801["PLAYER_STUB_ADDRESS"] + shift
    player_data = player._TPP2801["PLAYER_DATA_ADDRESS"] + shift
    coord_stub = player._TPP2801["COORD_STUB"] + shift
    teleport = 0x14008D080 + shift
    printer = player._TPP2801["PRINTER"] + shift
    epilogue = player._TPP2801["EPILOGUE"] + shift
    fall = player._TPP2801["FALL"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    # fall and epilogue are on adjacent pages: map_regions merges them
    # instead of leaving a hole when the second mapping overlaps the first.
    map_regions(machine, [(player_stub & ~0xFFF, 0x2000),
                          (player_data & ~0xFFF, 0x2000),
                          (coord_stub & ~0xFFF, 0x2000),
                          (client, 0x10000), (stack - 0x1000, 0x4000),
                          (text_at, 0x1000), (printer & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000), (teleport & ~0xFFF, 0x2000),
                          (fall & ~0xFFF, 0x2000)])
    code, data = player._make_player_stub_2801(
        player._TPP2801["PLAYER_STUB_ADDRESS"])
    machine.mem_write(player_stub, code)
    machine.mem_write(player_data, data)
    machine.mem_write(coord_stub, tp._TP2801_STUB)
    machine.mem_write(text_at, bytes(text))
    machine.reg_write(UC_X86_REG_RAX, text_at)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RBX, client)
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"teleports": [], "prints": [], "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == teleport:
            slices = uc.reg_read(UC_X86_REG_RDX)
            argc = uc.reg_read(UC_X86_REG_R8)
            tokens = []
            for index in range(argc):
                pointer, length = struct.unpack(
                    "<QQ", bytes(uc.mem_read(slices + index * 16, 16)))
                tokens.append(bytes(uc.mem_read(pointer, length)))
            observed["teleports"].append((uc.reg_read(UC_X86_REG_RCX) - client,
                                          tokens))
            fake_ret(uc)
        elif address == printer:
            rdx = uc.reg_read(UC_X86_REG_RDX)
            length = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append(bytes(uc.mem_read(rdx, length)))
            fake_ret(uc)
        elif address in (fall, epilogue):
            observed["end"] = "fall" if address == fall else "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(player_stub, 0, count=4000)
    if observed["teleports"]:
        path = 2
    elif observed["prints"]:
        path = 3
    elif observed["end"] == "epilogue":
        path = 1
    else:
        path = 0
    return {"path": path,
            "tokens": observed["teleports"][0][1] if observed["teleports"] else [],
            "teleport_client": observed["teleports"][0][0] if observed["teleports"] else 0,
            "msg": observed["prints"][0] if observed["prints"] else b"",
            "hook_va": tp._TP2801["HOOK"], "original": tp._TP2801["ORIGINAL"].hex()}


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_tp_command_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, relocated=False):
        shift = 0x1000 if relocated else 0
        buffer = ctypes.create_string_buffer(0x20000 + shift)
        base = ctypes.addressof(buffer) + shift
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.c_void_p(base), ctypes.byref(out))
        tokens = []
        at = 0
        for index in range(out.argc):
            length = out.token_len[index]
            tokens.append(bytes(out.token_data[at:at + length]))
            at += length
        hook = next(h for h in native_mods.load_manifest(build="2801")["hooks"]
                    if h["id"] == "tp_command.chat")
        return {"path": out.path, "tokens": tokens,
                "teleport_client": (out.teleport_client - base
                                    if out.teleport_client else 0),
                "msg": bytes(out.msg[:out.msg_len]),
                "hook_va": int(hook["hook_va"], 16), "original": hook["original"]}

    return run


def _cases_2801():
    return _cases_2301()


HOOKS = {
    "tp_command.chat": {
        "cases": _cases(),
        "assembly": _assembly,
        "native": _native,
        "compare": ("path", "tokens", "teleport_client", "msg", "position"),
    },
    "tp_command.chat@2103": {
        "cases": _cases_2103(),
        "assembly": _assembly_2103,
        "native": _native_2103,
        "compare": ("path", "tokens", "teleport_client", "msg"),
    },
    "tp_command.chat@2301": {
        "cases": _cases_2301(),
        "assembly": _assembly_2301,
        "native": _native_2301,
        "compare": ("path", "tokens", "teleport_client", "msg",
                    "hook_va", "original"),
    },
    "tp_command.chat@2801": {
        "cases": _cases_2801(),
        "assembly": _assembly_2801,
        "native": _native_2801,
        "compare": ("path", "tokens", "teleport_client", "msg",
                    "hook_va", "original"),
    },
}
