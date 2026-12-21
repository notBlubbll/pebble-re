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

from mods.clientside.src import back_command_1207 as bridge
from _re.native_checks.common import map_memory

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
}
