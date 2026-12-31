"""Differential check for the 1602 `.back` / `.kill` stub (back-command).

Assembly oracle: the real stub (``back_command_1207.make_stub``) in unicorn,
exactly like ``_re/test_back_command_1207.py`` - the chat formatter, the chat
printer and the damage entry are faked, and the damage function's epilogue is
emulated by returning to the cleanup slot the stub placed on its frame.

Native side: ``pebble_test_back_command`` from ``pebble_native.dll``: the same
decision with the printer recorded and the damage entry run against the
module's own probe, so the real entry frame (alignment included) is exercised.
"""
import ctypes
import struct

from mods.clientside.src import back_command_1207 as bridge, native_mods
from _re.native_checks.common import map_memory, map_regions

CLIENT_SIZE = 0x20000
DEATH_KEY_AT = 0x18000
CURRENT_KEY_AT = 0x19000
TAG_NONE = 0xFFFFFFFFFFFFFFFE
NO_TAG = 0xFFFFFFFFFFFFFFFF


def build_client(base, death_tag=TAG_NONE, death_key=None, current_tag=NO_TAG,
                 current_key=None, health=20, dead=0, fly=(0, 0)):
    image = bytearray(CLIENT_SIZE)

    def put(offset, data):
        image[offset:offset + len(data)] = data

    def qword(offset, value):
        put(offset, struct.pack("<Q", value))

    put(bridge.DEATH_POS, struct.pack("<3f", 10.0, 20.0, 30.0))
    qword(bridge.DEATH_REALM_LEN, death_tag)
    if death_key is not None:
        qword(bridge.DEATH_REALM_PTR, base + DEATH_KEY_AT)
        put(DEATH_KEY_AT, death_key)
    qword(bridge.REALM_TAG, current_tag)
    if current_key is not None:
        qword(bridge.REALM_LEN, len(current_key))
        qword(bridge.REALM_PTR, base + CURRENT_KEY_AT)
        put(CURRENT_KEY_AT, current_key)
    put(bridge.HEALTH, struct.pack("<i", health))
    put(bridge.DEAD, bytes([dead]))
    put(bridge.FLY_CAPABILITY, bytes([fly[0]]))
    put(bridge.FLY_TOGGLE, bytes([fly[1]]))
    return image


def _read_pose(memory):
    """The fields the stub may write, from a ``read(offset, size)`` callable."""
    def floats(offset, count):
        return struct.unpack(f"<{count}f", memory(offset, count * 4))
    return {"position": floats(bridge.POSITION, 3),
            "previous": floats(bridge.PREVIOUS, 3),
            "velocity": floats(bridge.VELOCITY, 2),
            "fly": tuple(memory(bridge.FLY_CAPABILITY, 2))}


def _options(death_tag=TAG_NONE, death_key=None, current_tag=NO_TAG,
             current_key=None, health=20, dead=0, fly=(0, 0)):
    return {"death_tag": death_tag, "death_key": death_key,
            "current_tag": current_tag, "current_key": current_key,
            "health": health, "dead": dead, "fly": fly}


def _assembly(text, options):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RCX, UC_X86_REG_RDX, UC_X86_REG_R8,
                                   UC_X86_REG_R9, UC_X86_REG_RDI, UC_X86_REG_R15,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP)

    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((bridge.STUB_ADDRESS & ~0xFFF, 0x2000),
                          (bridge.DATA_ADDRESS & ~0xFFF, 0x2000),
                          (client, CLIENT_SIZE), (stack - 0x1000, 0x4000),
                          (text_at, 0x1000),
                          (bridge.FORMATTER & ~0xFFF, 0x2000),
                          (bridge.CHAT_RESUME & ~0xFFF, 0x2000),
                          (bridge.PRINTER & ~0xFFF, 0x2000),
                          (bridge.EPILOGUE & ~0xFFF, 0x2000),
                          (bridge.DAMAGE_RESUME & ~0xFFF, 0x2000)):
        map_memory(machine, address, size)
    code, data = bridge.make_stub()
    machine.mem_write(bridge.STUB_ADDRESS, code)
    machine.mem_write(bridge.DATA_ADDRESS, data)
    machine.mem_write(client, bytes(build_client(client, **options)))
    machine.mem_write(text_at, bytes(text))
    machine.mem_write(stack + 0x70, struct.pack("<Q", client))
    machine.reg_write(UC_X86_REG_R15, text_at)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"prints": [], "damage": None, "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == bridge.PRINTER:
            rcx = uc.reg_read(UC_X86_REG_RCX)
            rdx = uc.reg_read(UC_X86_REG_RDX)
            r8 = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append((rcx - client, bytes(uc.mem_read(rdx, r8))))
            fake_ret(uc)
        elif address == bridge.DAMAGE_RESUME:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            r8 = uc.reg_read(UC_X86_REG_R8)
            r9 = uc.reg_read(UC_X86_REG_R9)
            observed["damage"] = {
                "client": uc.reg_read(UC_X86_REG_RCX) - client,
                "amount": uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF,
                "arg5": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x20, 8)))[0],
                "arg6": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0],
                "rsp_mod16": rsp % 16,
                "zero": bytes(uc.mem_read(r8, 16)),
                "cause": bytes(uc.mem_read(r9, 4)),
            }
            # The damage function's epilogue: pops r13/r14/r15 and returns to
            # the cleanup slot at [rsp+0x18].
            cleanup = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
            uc.mem_write(client + bridge.FLY_CAPABILITY, b"\x00")
            uc.mem_write(client + bridge.FLY_TOGGLE, b"\x00")
            uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
            uc.reg_write(UC_X86_REG_RIP, cleanup)
        elif address == bridge.FORMATTER:
            observed["end"] = "formatter"
            fake_ret(uc)
        elif address == bridge.CHAT_RESUME:
            if observed["end"] is None:
                observed["end"] = "resume"
            uc.emu_stop()
        elif address == bridge.EPILOGUE:
            observed["end"] = "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(bridge.STUB_ADDRESS, 0, count=4000)
    result = {"path": 0 if observed["end"] == "formatter" else 1,
              "msg": observed["prints"][0][1] if observed["prints"] else b"",
              "damage_client": 0, "damage_amount": 0, "damage_arg5": 0,
              "damage_arg6": 0, "damage_rsp_mod16": 0,
              "damage_zero": bytes(16), "damage_cause": bytes(4)}
    if observed["damage"]:
        result.update({f"damage_{name}": value
                       for name, value in observed["damage"].items()})
    result.update(_read_pose(lambda offset, size: bytes(machine.mem_read(client + offset, size))))
    return result


class Outcome(ctypes.Structure):
    """Mirror of `back_command::Outcome` in the Rust module."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("msg", ctypes.c_ubyte * 96),
        ("msg_len", ctypes.c_uint32),
        ("damage_client", ctypes.c_uint64),
        ("damage_amount", ctypes.c_uint32),
        ("damage_arg5", ctypes.c_uint64),
        ("damage_arg6", ctypes.c_uint64),
        ("damage_arg5_hi", ctypes.c_uint64),
        ("damage_arg6_hi", ctypes.c_uint64),
        ("damage_rsp_mod16", ctypes.c_uint32),
        ("damage_zero", ctypes.c_ubyte * 16),
        ("damage_cause", ctypes.c_ubyte * 4),
    ]


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_back_command
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, options):
        buffer = (ctypes.c_ubyte * CLIENT_SIZE)()
        base = ctypes.addressof(buffer)
        ctypes.memmove(base, bytes(build_client(base, **options)), CLIENT_SIZE)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.cast(buffer, ctypes.c_void_p), ctypes.byref(out))
        result = {"path": out.path,
                  "msg": bytes(out.msg[:out.msg_len]),
                  "damage_client": (out.damage_client - base
                                    if out.damage_client else 0),
                  "damage_amount": out.damage_amount,
                  "damage_arg5": out.damage_arg5,
                  "damage_arg6": out.damage_arg6,
                  "damage_rsp_mod16": out.damage_rsp_mod16,
                  "damage_zero": bytes(out.damage_zero),
                  "damage_cause": bytes(out.damage_cause)}
        result.update(_read_pose(lambda offset, size: bytes(buffer[offset:offset + size])))
        return result

    return run


# --------------------------------------------------------------------------- #
# Build 2103
# --------------------------------------------------------------------------- #
#
# The 2103 stub is the same template with the 2103 field offsets, entered at
# 0x14313FD33 (rbx = client, rsi = text, rdi = length, al = dispatcher result).
# Its "epilogue" is the shared handler router (0x1434328E8, `.xdata + 0x80`);
# the check installs a `jmp chat epilogue` there exactly like the port's own
# unit test (the router stub belongs to slash-prefix, not to this hook).
# 0x143463D98 is slash-prefix's T-chat routing stub on 2103, not the router.

RELOC_DELTA = 0x40000000


def build_client_2103(base, death_tag=TAG_NONE, death_key=None,
                      current_tag=NO_TAG, current_key=None, health=20,
                      dead=0, fly=(0, 0)):
    b = bridge._B2103
    image = bytearray(CLIENT_SIZE)

    def put(offset, data):
        image[offset:offset + len(data)] = data

    def qword(offset, value):
        put(offset, struct.pack("<Q", value))

    put(b["DEATH_POS"], struct.pack("<3f", 10.0, 20.0, 30.0))
    qword(b["DEATH_REALM_LEN"], death_tag)
    if death_key is not None:
        qword(b["DEATH_REALM_PTR"], base + DEATH_KEY_AT)
        put(DEATH_KEY_AT, death_key)
    qword(b["REALM_TAG"], current_tag)
    if current_key is not None:
        qword(b["REALM_LEN"], len(current_key))
        qword(b["REALM_PTR"], base + CURRENT_KEY_AT)
        put(CURRENT_KEY_AT, current_key)
    put(b["HEALTH"], struct.pack("<i", health))
    put(b["DEAD"], bytes([dead]))
    put(b["FLY_CAPABILITY"], bytes([fly[0]]))
    put(b["FLY_TOGGLE"], bytes([fly[1]]))
    return image


def _read_pose_2103(memory):
    b = bridge._B2103

    def floats(offset, count):
        return struct.unpack(f"<{count}f", memory(offset, count * 4))
    return {"position": floats(b["POSITION"], 3),
            "previous": floats(b["PREVIOUS"], 3),
            "velocity": floats(b["VELOCITY"], 2),
            "fly": tuple(memory(b["FLY_CAPABILITY"], 2))}


def _assembly_2103(text, options, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_R9,
                                   UC_X86_REG_RDI, UC_X86_REG_RSI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP)

    b = bridge._B2103
    shift = RELOC_DELTA if relocated else 0
    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    stub = b["STUB_ADDRESS"] + shift
    data = b["DATA_ADDRESS"] + shift
    router = bridge._SHARED_ROUTER_2103 + shift
    printer = b["PRINTER"] + shift
    chat_resume = b["CHAT_RESUME"] + shift
    epilogue = b["EPILOGUE"] + shift
    damage_resume = b["DAMAGE_RESUME"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (data & ~0xFFF, 0x2000),
                          (router & ~0xFFF, 0x2000), (client, CLIENT_SIZE),
                          (stack - 0x1000, 0x4000), (text_at, 0x1000),
                          (printer & ~0xFFF, 0x2000),
                          (chat_resume & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000),
                          (damage_resume & ~0xFFF, 0x2000),
                          ((b["CAUSE"] + shift) & ~0xFFF, 0x2000)):
        map_memory(machine, address, size)
    machine.mem_write(b["CAUSE"] + shift, bridge.CAUSE)
    code, data_bytes = bridge._make_stub_2103(b["STUB_ADDRESS"])
    machine.mem_write(stub, code)
    machine.mem_write(data, data_bytes)
    machine.mem_write(router, b"\xe9" + struct.pack("<i", epilogue - (router + 5)))
    machine.mem_write(client, bytes(build_client_2103(client, **options)))
    machine.mem_write(text_at, bytes(text))
    machine.mem_write(stack + 0x70, struct.pack("<Q", client))
    machine.reg_write(UC_X86_REG_RBX, client)
    machine.reg_write(UC_X86_REG_RSI, text_at)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"prints": [], "damage": None, "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == printer:
            rcx = uc.reg_read(UC_X86_REG_RCX)
            rdx = uc.reg_read(UC_X86_REG_RDX)
            r8 = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append((rcx - client, bytes(uc.mem_read(rdx, r8))))
            fake_ret(uc)
        elif address == damage_resume:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            r8 = uc.reg_read(UC_X86_REG_R8)
            r9 = uc.reg_read(UC_X86_REG_R9)
            observed["damage"] = {
                "client": uc.reg_read(UC_X86_REG_RCX) - client,
                "amount": uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF,
                "arg5": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x20, 8)))[0],
                "arg6": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0],
                "arg5_hi": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x40, 8)))[0],
                "arg6_hi": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x48, 8)))[0],
                "rsp_mod16": rsp % 16,
                "zero": bytes(uc.mem_read(r8, 16)),
                "cause": bytes(uc.mem_read(r9, 4)),
            }
            cleanup = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
            uc.mem_write(client + b["FLY_CAPABILITY"], b"\x00")
            uc.mem_write(client + b["FLY_TOGGLE"], b"\x00")
            uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
            uc.reg_write(UC_X86_REG_RIP, cleanup)
        elif address == chat_resume:
            if observed["end"] is None:
                observed["end"] = "resume"
            uc.emu_stop()
        elif address == epilogue:
            observed["end"] = "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub, 0, count=4000)
    result = {"path": 0 if observed["end"] == "resume" else 1,
              "msg": observed["prints"][0][1] if observed["prints"] else b"",
              "damage_client": 0, "damage_amount": 0, "damage_arg5": 0,
              "damage_arg6": 0, "damage_arg5_hi": 0, "damage_arg6_hi": 0,
              "damage_rsp_mod16": 0,
              "damage_zero": bytes(16), "damage_cause": bytes(4)}
    if observed["damage"]:
        result.update({f"damage_{name}": value
                       for name, value in observed["damage"].items()})
    result.update(_read_pose_2103(
        lambda offset, size: bytes(machine.mem_read(client + offset, size))))
    return result


def _native_2103(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_back_command_2103
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, options, relocated=False):
        shift = 0x1000 if relocated else 0
        buffer = (ctypes.c_ubyte * (CLIENT_SIZE + shift))()
        base = ctypes.addressof(buffer) + shift
        ctypes.memmove(base, bytes(build_client_2103(base, **options)),
                       CLIENT_SIZE)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.c_void_p(base), ctypes.byref(out))
        result = {"path": out.path,
                  "msg": bytes(out.msg[:out.msg_len]),
                  "damage_client": (out.damage_client - base
                                    if out.damage_client else 0),
                  "damage_amount": out.damage_amount,
                  "damage_arg5": out.damage_arg5,
                  "damage_arg6": out.damage_arg6,
                  "damage_arg5_hi": out.damage_arg5_hi,
                  "damage_arg6_hi": out.damage_arg6_hi,
                  "damage_rsp_mod16": out.damage_rsp_mod16,
                  "damage_zero": bytes(out.damage_zero),
                  "damage_cause": bytes(out.damage_cause)}
        result.update(_read_pose_2103(
            lambda offset, size: bytes(buffer[shift + offset:
                                              shift + offset + size])))
        return result

    return run


def _cases_2103():
    prepared = []
    for label, text, options in _cases():
        prepared.append((f"{label} @base", text, options, False))
        prepared.append((f"{label} @reloc", text, options, True))
    return prepared


def _cases():
    cases = []
    for text in (b".back", b"/back", b".BACK", b".back "):
        cases.append((f"no death {text!r}", text, _options()))
    cases.append(("same realm none", b".back",
                  _options(death_tag=NO_TAG, current_tag=NO_TAG)))
    cases.append(("same realm zero key", b".back",
                  _options(death_tag=0, current_tag=NO_TAG)))
    key = b"hall"
    cases.append(("same realm key", b".back",
                  _options(death_tag=len(key), death_key=key, current_tag=0,
                           current_key=key)))
    cases.append(("other realm key", b".back",
                  _options(death_tag=len(key), death_key=key, current_tag=0,
                           current_key=b"home")))
    cases.append(("record none, tagged realm", b".back",
                  _options(death_tag=NO_TAG, current_tag=0)))
    cases.append(("record key, no realm tag", b".back",
                  _options(death_tag=len(key), death_key=key,
                           current_tag=NO_TAG)))
    cases.append(("realm key too long", b".back",
                  _options(death_tag=0x1001, death_key=b"x" * 0x1001,
                           current_tag=0, current_key=b"x" * 0x1001)))
    cases.append(("negative record length", b".back",
                  _options(death_tag=0xFFFFFFFFFFFFFFFD, current_tag=NO_TAG)))
    for text in (b"", b"hello", b".backx", b"back", b".tp 1 2 3", b".killx",
                 b".back 1", b".kill\tx"):
        cases.append((f"pass {text!r}", text, _options()))
    cases.append(("kill", b".kill", _options(health=7, fly=(1, 1))))
    cases.append(("kill uppercase", b".KILL", _options(health=20, fly=(0, 1))))
    cases.append(("kill while dead", b".kill", _options(dead=1, health=7)))
    return cases


# --------------------------------------------------------------------------- #
# Build 2301
# --------------------------------------------------------------------------- #
#
# The same template with the 2301 field offsets, entered at 0x143127703
# (rbx = client, rsi = text, rdi = length, al = dispatcher result). The shared
# handler router is xdata_padding + 0x80 = 0x143419F38.

def build_client_2301(base, death_tag=TAG_NONE, death_key=None,
                      current_tag=NO_TAG, current_key=None, health=20,
                      dead=0, fly=(0, 0)):
    b = bridge._B2301
    image = bytearray(CLIENT_SIZE)

    def put(offset, data):
        image[offset:offset + len(data)] = data

    def qword(offset, value):
        put(offset, struct.pack("<Q", value))

    put(b["DEATH_POS"], struct.pack("<3f", 10.0, 20.0, 30.0))
    qword(b["DEATH_REALM_LEN"], death_tag)
    if death_key is not None:
        qword(b["DEATH_REALM_PTR"], base + DEATH_KEY_AT)
        put(DEATH_KEY_AT, death_key)
    qword(b["REALM_TAG"], current_tag)
    if current_key is not None:
        qword(b["REALM_LEN"], len(current_key))
        qword(b["REALM_PTR"], base + CURRENT_KEY_AT)
        put(CURRENT_KEY_AT, current_key)
    put(b["HEALTH"], struct.pack("<i", health))
    put(b["DEAD"], bytes([dead]))
    put(b["FLY_CAPABILITY"], bytes([fly[0]]))
    put(b["FLY_TOGGLE"], bytes([fly[1]]))
    return image


def _read_pose_2301(memory):
    b = bridge._B2301

    def floats(offset, count):
        return struct.unpack(f"<{count}f", memory(offset, count * 4))
    return {"position": floats(b["POSITION"], 3),
            "previous": floats(b["PREVIOUS"], 3),
            "velocity": floats(b["VELOCITY"], 2),
            "fly": tuple(memory(b["FLY_CAPABILITY"], 2))}


def _assembly_2301(text, options, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_R9,
                                   UC_X86_REG_RDI, UC_X86_REG_RSI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP)

    b = bridge._B2301
    shift = RELOC_DELTA if relocated else 0
    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    stub = b["STUB_ADDRESS"] + shift
    data = b["DATA_ADDRESS"] + shift
    router = bridge._SHARED_ROUTER_2301 + shift
    printer = b["PRINTER"] + shift
    chat_resume = b["CHAT_RESUME"] + shift
    epilogue = b["EPILOGUE"] + shift
    damage_resume = b["DAMAGE_RESUME"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    # chat_resume and epilogue are on adjacent pages: map_regions merges them.
    map_regions(machine, [(stub & ~0xFFF, 0x2000), (data & ~0xFFF, 0x2000),
                          (router & ~0xFFF, 0x2000), (client, CLIENT_SIZE),
                          (stack - 0x1000, 0x4000), (text_at, 0x1000),
                          (printer & ~0xFFF, 0x2000),
                          (chat_resume & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000),
                          (damage_resume & ~0xFFF, 0x2000),
                          ((b["CAUSE"] + shift) & ~0xFFF, 0x2000)])
    machine.mem_write(b["CAUSE"] + shift, bridge.CAUSE)
    code, data_bytes = bridge._make_stub_2301(b["STUB_ADDRESS"])
    machine.mem_write(stub, code)
    machine.mem_write(data, data_bytes)
    machine.mem_write(router, b"\xe9" + struct.pack("<i", epilogue - (router + 5)))
    machine.mem_write(client, bytes(build_client_2301(client, **options)))
    machine.mem_write(text_at, bytes(text))
    machine.mem_write(stack + 0x70, struct.pack("<Q", client))
    machine.reg_write(UC_X86_REG_RBX, client)
    machine.reg_write(UC_X86_REG_RSI, text_at)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"prints": [], "damage": None, "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == printer:
            rcx = uc.reg_read(UC_X86_REG_RCX)
            rdx = uc.reg_read(UC_X86_REG_RDX)
            r8 = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append((rcx - client, bytes(uc.mem_read(rdx, r8))))
            fake_ret(uc)
        elif address == damage_resume:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            r8 = uc.reg_read(UC_X86_REG_R8)
            r9 = uc.reg_read(UC_X86_REG_R9)
            observed["damage"] = {
                "client": uc.reg_read(UC_X86_REG_RCX) - client,
                "amount": uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF,
                "arg5": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x20, 8)))[0],
                "arg6": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0],
                "arg5_hi": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x40, 8)))[0],
                "arg6_hi": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x48, 8)))[0],
                "rsp_mod16": rsp % 16,
                "zero": bytes(uc.mem_read(r8, 16)),
                "cause": bytes(uc.mem_read(r9, 4)),
            }
            cleanup = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
            uc.mem_write(client + b["FLY_CAPABILITY"], b"\x00")
            uc.mem_write(client + b["FLY_TOGGLE"], b"\x00")
            uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
            uc.reg_write(UC_X86_REG_RIP, cleanup)
        elif address == chat_resume:
            if observed["end"] is None:
                observed["end"] = "resume"
            uc.emu_stop()
        elif address == epilogue:
            observed["end"] = "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub, 0, count=4000)
    result = {"path": 0 if observed["end"] == "resume" else 1,
              "msg": observed["prints"][0][1] if observed["prints"] else b"",
              "damage_client": 0, "damage_amount": 0, "damage_arg5": 0,
              "damage_arg6": 0, "damage_arg5_hi": 0, "damage_arg6_hi": 0,
              "damage_rsp_mod16": 0,
              "damage_zero": bytes(16), "damage_cause": bytes(4)}
    if observed["damage"]:
        result.update({f"damage_{name}": value
                       for name, value in observed["damage"].items()})
    result.update(_read_pose_2301(
        lambda offset, size: bytes(machine.mem_read(client + offset, size))))
    result.update(hook_va=b["CHAT_HOOK"], original=b["CHAT_ORIGINAL"].hex())
    return result


def _native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_back_command_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, options, relocated=False):
        shift = 0x1000 if relocated else 0
        buffer = (ctypes.c_ubyte * (CLIENT_SIZE + shift))()
        base = ctypes.addressof(buffer) + shift
        ctypes.memmove(base, bytes(build_client_2301(base, **options)),
                       CLIENT_SIZE)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.c_void_p(base), ctypes.byref(out))
        result = {"path": out.path,
                  "msg": bytes(out.msg[:out.msg_len]),
                  "damage_client": (out.damage_client - base
                                    if out.damage_client else 0),
                  "damage_amount": out.damage_amount,
                  "damage_arg5": out.damage_arg5,
                  "damage_arg6": out.damage_arg6,
                  "damage_arg5_hi": out.damage_arg5_hi,
                  "damage_arg6_hi": out.damage_arg6_hi,
                  "damage_rsp_mod16": out.damage_rsp_mod16,
                  "damage_zero": bytes(out.damage_zero),
                  "damage_cause": bytes(out.damage_cause)}
        result.update(_read_pose_2301(
            lambda offset, size: bytes(buffer[shift + offset:
                                              shift + offset + size])))
        hook = next(h for h in native_mods.load_manifest(build="2301")["hooks"]
                    if h["id"] == "back_command.chat")
        result.update(hook_va=int(hook["hook_va"], 16),
                      original=hook["original"])
        return result

    return run


def _cases_2301():
    prepared = []
    for label, text, options in _cases():
        prepared.append((f"{label} @base", text, options, False))
        prepared.append((f"{label} @reloc", text, options, True))
    return prepared


# --------------------------------------------------------------------------- #
# Build 2801
# --------------------------------------------------------------------------- #
#
# The same template with the 2801 field offsets and the 2801 register set:
# entered at 0x1439B4573 (rbx = client, rsi = text, rdi = length, al =
# dispatcher result).  The shared handler router is xdata_padding + 0x80 =
# 0x143D05E64.


def build_client_2801(base, death_tag=TAG_NONE, death_key=None,
                      current_tag=NO_TAG, current_key=None, health=20,
                      dead=0, fly=(0, 0)):
    b = bridge._B2801
    image = bytearray(CLIENT_SIZE)

    def put(offset, data):
        image[offset:offset + len(data)] = data

    def qword(offset, value):
        put(offset, struct.pack("<Q", value))

    put(b["DEATH_POS"], struct.pack("<3f", 10.0, 20.0, 30.0))
    qword(b["DEATH_REALM_LEN"], death_tag)
    if death_key is not None:
        qword(b["DEATH_REALM_PTR"], base + DEATH_KEY_AT)
        put(DEATH_KEY_AT, death_key)
    qword(b["REALM_TAG"], current_tag)
    if current_key is not None:
        qword(b["REALM_LEN"], len(current_key))
        qword(b["REALM_PTR"], base + CURRENT_KEY_AT)
        put(CURRENT_KEY_AT, current_key)
    put(b["HEALTH"], struct.pack("<i", health))
    put(b["DEAD"], bytes([dead]))
    put(b["FLY_CAPABILITY"], bytes([fly[0]]))
    put(b["FLY_TOGGLE"], bytes([fly[1]]))
    return image


def _read_pose_2801(memory):
    b = bridge._B2801

    def floats(offset, count):
        return struct.unpack(f"<{count}f", memory(offset, count * 4))
    return {"position": floats(b["POSITION"], 3),
            "previous": floats(b["PREVIOUS"], 3),
            "velocity": floats(b["VELOCITY"], 2),
            "fly": tuple(memory(b["FLY_CAPABILITY"], 2))}


def _assembly_2801(text, options, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RBX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_R8, UC_X86_REG_R9,
                                   UC_X86_REG_RDI, UC_X86_REG_RSI,
                                   UC_X86_REG_RSP, UC_X86_REG_RIP)

    b = bridge._B2801
    shift = RELOC_DELTA if relocated else 0
    client, stack, text_at = 0x30000000, 0x40001000, 0x50000000
    stub = b["STUB_ADDRESS"] + shift
    data = b["DATA_ADDRESS"] + shift
    router = bridge._SHARED_ROUTER_2801 + shift
    printer = b["PRINTER"] + shift
    chat_resume = b["CHAT_RESUME"] + shift
    epilogue = b["EPILOGUE"] + shift
    damage_resume = b["DAMAGE_RESUME"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    # chat_resume and epilogue are on adjacent pages: map_regions merges them.
    map_regions(machine, [(stub & ~0xFFF, 0x2000), (data & ~0xFFF, 0x2000),
                          (router & ~0xFFF, 0x2000), (client, CLIENT_SIZE),
                          (stack - 0x1000, 0x4000), (text_at, 0x1000),
                          (printer & ~0xFFF, 0x2000),
                          (chat_resume & ~0xFFF, 0x2000),
                          (epilogue & ~0xFFF, 0x2000),
                          (damage_resume & ~0xFFF, 0x2000),
                          ((b["CAUSE"] + shift) & ~0xFFF, 0x2000)])
    machine.mem_write(b["CAUSE"] + shift, bridge.CAUSE)
    code, data_bytes = bridge._make_stub_2801(b["STUB_ADDRESS"])
    machine.mem_write(stub, code)
    machine.mem_write(data, data_bytes)
    machine.mem_write(router, b"\xe9" + struct.pack("<i", epilogue - (router + 5)))
    machine.mem_write(client, bytes(build_client_2801(client, **options)))
    machine.mem_write(text_at, bytes(text))
    machine.mem_write(stack + 0x70, struct.pack("<Q", client))
    machine.reg_write(UC_X86_REG_RBX, client)
    machine.reg_write(UC_X86_REG_RSI, text_at)
    machine.reg_write(UC_X86_REG_RDI, len(text))
    machine.reg_write(UC_X86_REG_RSP, stack)
    observed = {"prints": [], "damage": None, "end": None}

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def on_instruction(uc, address, size, _user):
        if address == printer:
            rcx = uc.reg_read(UC_X86_REG_RCX)
            rdx = uc.reg_read(UC_X86_REG_RDX)
            r8 = uc.reg_read(UC_X86_REG_R8)
            observed["prints"].append((rcx - client, bytes(uc.mem_read(rdx, r8))))
            fake_ret(uc)
        elif address == damage_resume:
            rsp = uc.reg_read(UC_X86_REG_RSP)
            r8 = uc.reg_read(UC_X86_REG_R8)
            r9 = uc.reg_read(UC_X86_REG_R9)
            observed["damage"] = {
                "client": uc.reg_read(UC_X86_REG_RCX) - client,
                "amount": uc.reg_read(UC_X86_REG_RDX) & 0xFFFFFFFF,
                "arg5": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x20, 8)))[0],
                "arg6": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x28, 8)))[0],
                "arg5_hi": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x40, 8)))[0],
                "arg6_hi": struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x48, 8)))[0],
                "rsp_mod16": rsp % 16,
                "zero": bytes(uc.mem_read(r8, 16)),
                "cause": bytes(uc.mem_read(r9, 4)),
            }
            cleanup = struct.unpack("<Q", bytes(uc.mem_read(rsp + 0x18, 8)))[0]
            uc.mem_write(client + b["FLY_CAPABILITY"], b"\x00")
            uc.mem_write(client + b["FLY_TOGGLE"], b"\x00")
            uc.reg_write(UC_X86_REG_RSP, rsp + 0x20)
            uc.reg_write(UC_X86_REG_RIP, cleanup)
        elif address == chat_resume:
            if observed["end"] is None:
                observed["end"] = "resume"
            uc.emu_stop()
        elif address == epilogue:
            observed["end"] = "epilogue"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub, 0, count=4000)
    result = {"path": 0 if observed["end"] == "resume" else 1,
              "msg": observed["prints"][0][1] if observed["prints"] else b"",
              "damage_client": 0, "damage_amount": 0, "damage_arg5": 0,
              "damage_arg6": 0, "damage_arg5_hi": 0, "damage_arg6_hi": 0,
              "damage_rsp_mod16": 0,
              "damage_zero": bytes(16), "damage_cause": bytes(4)}
    if observed["damage"]:
        result.update({f"damage_{name}": value
                       for name, value in observed["damage"].items()})
    result.update(_read_pose_2801(
        lambda offset, size: bytes(machine.mem_read(client + offset, size))))
    result.update(hook_va=b["CHAT_HOOK"], original=b["CHAT_ORIGINAL"].hex())
    return result


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_back_command_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32

    def run(text, options, relocated=False):
        shift = 0x1000 if relocated else 0
        buffer = (ctypes.c_ubyte * (CLIENT_SIZE + shift))()
        base = ctypes.addressof(buffer) + shift
        ctypes.memmove(base, bytes(build_client_2801(base, **options)),
                       CLIENT_SIZE)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(line, ctypes.c_void_p), len(text),
              ctypes.c_void_p(base), ctypes.byref(out))
        result = {"path": out.path,
                  "msg": bytes(out.msg[:out.msg_len]),
                  "damage_client": (out.damage_client - base
                                    if out.damage_client else 0),
                  "damage_amount": out.damage_amount,
                  "damage_arg5": out.damage_arg5,
                  "damage_arg6": out.damage_arg6,
                  "damage_arg5_hi": out.damage_arg5_hi,
                  "damage_arg6_hi": out.damage_arg6_hi,
                  "damage_rsp_mod16": out.damage_rsp_mod16,
                  "damage_zero": bytes(out.damage_zero),
                  "damage_cause": bytes(out.damage_cause)}
        result.update(_read_pose_2801(
            lambda offset, size: bytes(buffer[shift + offset:
                                              shift + offset + size])))
        hook = next(h for h in native_mods.load_manifest(build="2801")["hooks"]
                    if h["id"] == "back_command.chat")
        result.update(hook_va=int(hook["hook_va"], 16),
                      original=hook["original"])
        return result

    return run


def _cases_2801():
    return _cases_2301()


HOOKS = {
    "back_command.chat": {
        "cases": _cases(),
        "assembly": _assembly,
        "native": _native,
        "compare": ("path", "msg", "damage_client", "damage_amount",
                    "damage_arg5", "damage_arg6", "damage_rsp_mod16",
                    "damage_zero", "damage_cause",
                    "position", "previous", "velocity", "fly"),
    },
    "back_command.chat@2103": {
        "cases": _cases_2103(),
        "assembly": _assembly_2103,
        "native": _native_2103,
        # The 2103 kill frame carries the damage function's stack arguments at
        # [rsp+0x40]/[rsp+0x48] (the 1602 frame's 0x20 slots are not written).
        "compare": ("path", "msg", "damage_client", "damage_amount",
                    "damage_arg5_hi", "damage_arg6_hi", "damage_rsp_mod16",
                    "damage_zero", "damage_cause",
                    "position", "previous", "velocity", "fly"),
    },
    "back_command.chat@2301": {
        "cases": _cases_2301(),
        "assembly": _assembly_2301,
        "native": _native_2301,
        "compare": ("path", "msg", "damage_client", "damage_amount",
                    "damage_arg5_hi", "damage_arg6_hi", "damage_rsp_mod16",
                    "damage_zero", "damage_cause",
                    "position", "previous", "velocity", "fly",
                    "hook_va", "original"),
    },
    "back_command.chat@2801": {
        "cases": _cases_2801(),
        "assembly": _assembly_2801,
        "native": _native_2801,
        "compare": ("path", "msg", "damage_client", "damage_amount",
                    "damage_arg5_hi", "damage_arg6_hi", "damage_rsp_mod16",
                    "damage_zero", "damage_cause",
                    "position", "previous", "velocity", "fly",
                    "hook_va", "original"),
    },
}
