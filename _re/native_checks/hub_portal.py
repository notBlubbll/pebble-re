"""Differential check for ``hub_portal.*`` (build 2103).

Assembly oracle: the real instruction block at each hook site, run in unicorn.
It is the *unpatched* code path, so the check asserts its result first - it
must leave the Hall realm key (``"hall"``, length 4) - and then returns the
documented post-hook contract (in a Home world ``"hub"``, length 3, skip exit;
every other realm unchanged).  The native side runs
``pebble_test_hub_portal_dest`` from ``pebble_native.dll``, which executes the
compiled Rust handler with the hook-site register/frame state.

Sites (client realm discriminant ``[client+0x6D00]``, Home = 0):

* 0 ``hub_portal.record_a``  ``0x1402FC922``, length word ``[rsp+0x720]``
* 1 ``hub_portal.record_b``  ``0x1402FA102``, length word ``[rsp+0xf0]``
* 2 ``hub_portal.normalise`` ``0x1402CF70B``, ``rdx`` client, ``rsi`` out String

The instruction bytes are the 2103 image's (disassembled, see the module docs);
the hook's displaced instruction is ``c7 00 68 61 6c 6c`` at every site.
"""
import ctypes
import struct

from _re.native_checks.common import map_memory

REALM_OFFSET = 0x6D00
HOME, HALL, DIMENSION = 0, 1, 2

CODE = 0x10000000
STACK = 0x20000000
KEY = 0x30000000
OUT = 0x30001000

#: hook, stop (after the cap store), length word (rsp-relative) and the real
#: instruction block from the exe.
SITES = {
    0: {
        "hook": 0x1402FC922, "stop": 0x1402FC948, "len_slot": 0x720,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c784242007000004000000"
            "4889842428070000"
            "48c784243007000004000000"),
    },
    1: {
        "hook": 0x1402FA102, "stop": 0x1402FA128, "len_slot": 0xF0,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c78424f000000004000000"
            "48898424f8000000"
            "48c784240001000004000000"),
    },
    2: {
        "hook": 0x1402CF70B, "stop": 0x1402CF724, "len_slot": None,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c70604000000"
            "48894608"
            "48c7461004000000"),
    },
}


def _realm(data):
    return bytes(data[:4]).rstrip(b"\0").decode()


def _assembly(site):
    def run(realm):
        from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
        from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RDX,
                                      UC_X86_REG_RSP, UC_X86_REG_RSI)

        spec = SITES[site]
        hook, stop = spec["hook"], spec["stop"]
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        map_memory(machine, hook & ~0xFFF, 0x2000)
        map_memory(machine, STACK, 0x2000)
        map_memory(machine, KEY, 0x1000)
        map_memory(machine, OUT, 0x1000)
        machine.mem_write(hook, spec["block"])
        machine.mem_write(KEY, b"hall")
        if site == 2:
            machine.mem_write(OUT, struct.pack("<QQQ", 0, KEY, 4))
            machine.reg_write(UC_X86_REG_RSI, OUT)
            machine.reg_write(UC_X86_REG_RDX, STACK)  # frame holds client
        machine.mem_write(STACK + 0x40, struct.pack("<Q", STACK))
        machine.reg_write(UC_X86_REG_RSP, STACK)
        machine.reg_write(UC_X86_REG_RAX, KEY)

        seen = {}

        def on_code(uc, address, size, userdata):
            if address == stop:
                seen["done"] = True
                uc.emu_stop()

        machine.hook_add(UC_HOOK_CODE, on_code)
        machine.emu_start(hook, 0, count=50)
        assert seen.get("done"), f"site {site} did not reach {stop:#x}"
        original = _realm(machine.mem_read(KEY, 4))
        length = (struct.unpack("<Q", machine.mem_read(
            OUT if site == 2 else STACK + spec["len_slot"], 8))[0])
        # The oracle: the unpatched path leaves the Hall reference.
        assert (original, length) == ("hall", 4), (site, original, length)
        home = realm == HOME
        return {"realm": "hub" if home else "hall",
                "len": 3 if home else 4, "action": 1 if home else 0}
    return run


class DestOutcome(ctypes.Structure):
    _fields_ = [("realm", ctypes.c_ubyte * 8), ("len", ctypes.c_uint64),
                ("action", ctypes.c_uint32)]


def _native(site):
    def make(dll):
        lib = ctypes.WinDLL(str(dll))
        entry = lib.pebble_test_hub_portal_dest
        entry.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                          ctypes.POINTER(DestOutcome)]
        entry.restype = ctypes.c_uint32

        def run(realm):
            client = ctypes.create_string_buffer(REALM_OFFSET + 4)
            struct.pack_into("<I", client, REALM_OFFSET, realm)
            out = DestOutcome()
            entry(ctypes.cast(client, ctypes.c_void_p), site,
                  ctypes.byref(out))
            return {"realm": _realm(out.realm), "len": out.len,
                    "action": out.action}
        return run
    return make


def _cases():
    names = {HOME: "home", HALL: "hall", DIMENSION: "dimension", 0x101: "other"}
    return [(f"realm {names[realm]}", realm)
            for realm in (HOME, HALL, DIMENSION, 0x101)]


HOOKS = {
    "hub_portal.record_a": {
        "cases": _cases(), "assembly": _assembly(0),
        "native": _native(0), "compare": ("realm", "len", "action"),
    },
    "hub_portal.record_b": {
        "cases": _cases(), "assembly": _assembly(1),
        "native": _native(1), "compare": ("realm", "len", "action"),
    },
    "hub_portal.normalise": {
        "cases": _cases(), "assembly": _assembly(2),
        "native": _native(2), "compare": ("realm", "len", "action"),
    },
}
