"""Differential check for the v-trigger `/v` bridge decision.

Assembly oracle: ``v_bridge_1207``'s 102-byte stub in unicorn - the connection
send is faked, the message buffer is read back from ``[rsp+0x80]`` and the
three exits (offline, connected dispatcher, done) are recorded.

Native side: ``pebble_test_v_trigger`` from ``pebble_native.dll`` - the same
decision with the send recorded into its ``Outcome`` struct.

The hook itself is not registered yet (the hook site is mid-function, see
``docs/tooling/NATIVE_MODS.md`` section 6.4); this compares the logic 1:1 in
the meantime.
"""
import ctypes
import struct

from mods.mitm.commands import v_bridge_1207 as bridge
from _re.native_checks.common import map_memory

CLIENT = 0x12000000
INPUT = 0x12100000
STACK = 0x12200000


class Outcome(ctypes.Structure):
    """Mirror of `v_trigger::Outcome` in the Rust module."""
    _fields_ = [
        ("path", ctypes.c_uint32),
        ("message", ctypes.c_uint64 * 2),
        ("connection", ctypes.c_uint64),
    ]


def _assembly(text, state=0):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_R12, UC_X86_REG_RAX,
                                   UC_X86_REG_RCX, UC_X86_REG_RDX,
                                   UC_X86_REG_RIP, UC_X86_REG_RSP)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((0x140000000, 0x1000),
                          (bridge.HOOK & ~0xFFF, 0x2000),
                          (bridge.OFFLINE & ~0xFFF, 0x2000),
                          (bridge.CONNECTED & ~0xFFF, 0x2000),
                          (bridge.DONE & ~0xFFF, 0x2000),
                          (bridge.SEND & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (INPUT, 0x1000),
                          (STACK - 0x1000, 0x4000)):
        map_memory(machine, address, size)
    machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub())
    machine.mem_write(INPUT, bytes(text) + b"\0")
    machine.mem_write(CLIENT + 0x8328, struct.pack("<i", state))
    machine.reg_write(UC_X86_REG_R12, CLIENT)
    machine.reg_write(UC_X86_REG_RAX, INPUT)
    machine.reg_write(UC_X86_REG_RDX, len(text))
    machine.reg_write(UC_X86_REG_RSP, STACK)

    observed = Outcome()

    def fake_ret(uc):
        rsp = uc.reg_read(UC_X86_REG_RSP)
        ret = struct.unpack("<Q", bytes(uc.mem_read(rsp, 8)))[0]
        uc.reg_write(UC_X86_REG_RSP, rsp + 8)
        uc.reg_write(UC_X86_REG_RIP, ret)

    def hook(mu, address, _size, _user):
        if address == bridge.SEND:
            payload = mu.reg_read(UC_X86_REG_RDX)
            observed.message[0], observed.message[1] = struct.unpack(
                "<2Q", bytes(mu.mem_read(payload, 16)))
            observed.connection = mu.reg_read(UC_X86_REG_RCX) - CLIENT
            fake_ret(mu)
        elif address == bridge.OFFLINE:
            observed.path = 0
            mu.emu_stop()
        elif address == bridge.CONNECTED:
            observed.path = 1
            mu.emu_stop()
        elif address == bridge.DONE:
            observed.path = 2
            mu.emu_stop()

    machine.hook_add(UC_HOOK_CODE, hook)
    machine.emu_start(bridge.STUB_ADDRESS, 0, count=500)
    return {"path": observed.path,
            "message": (observed.message[0], observed.message[1]),
            "connection": observed.connection}


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_v_trigger
    entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                      ctypes.POINTER(Outcome)]
    entry.restype = ctypes.c_uint32
    state_offset = 0x8328

    def run(text, state=0):
        client = ctypes.create_string_buffer(state_offset + 4)
        struct.pack_into("<i", client, state_offset, state)
        line = ctypes.create_string_buffer(bytes(text))
        out = Outcome()
        entry(ctypes.cast(client, ctypes.c_void_p), len(text),
              ctypes.cast(line, ctypes.c_void_p), ctypes.byref(out))
        return {"path": out.path,
                "message": (out.message[0], out.message[1]),
                "connection": out.connection}

    return run


def _cases():
    cases = [("send /v", b"/v", 0), ("send /V", b"/V", 0),
             ("send other state", b"/v", 2),
             ("send hall state", b"/v", 0x101),
             ("offline wins", b"/v", -1),
             ("offline non-token", b"hello", -1),
             ("connected long", b"/vv", 0),
             ("connected empty", b"", 0),
             ("connected /w", b"/w", 0),
             ("connected word", b"hello", 0)]
    import random
    rng = random.Random(0x1602)
    alphabet = b"/vVwx \t0"
    for index in range(50):
        line = bytes(rng.choice(alphabet) for _ in range(rng.randrange(0, 6)))
        cases.append((f"fuzz {index}", line, rng.choice((0, 1, 2, -1, 0x101))))
    return cases


HOOKS = {
    "v_trigger.vanish": {
        "cases": _cases(),
        "assembly": _assembly,
        "native": _native,
        "compare": ("path", "message", "connection"),
    },
}
