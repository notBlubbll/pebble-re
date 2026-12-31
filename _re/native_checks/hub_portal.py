"""Differential check for ``hub_portal.*`` (build 2103).

Assembly oracle: the real instruction block at each hook site, run in unicorn.
It is the *unpatched* code path, so the check asserts its result first - it
must leave the Hall realm key (``"hall"``, length 4) - and then returns the
documented post-hook contract (in a Home world ``"zhub"``, length 4, skip exit;
every other realm unchanged).  The native side runs
``pebble_test_hub_portal_dest`` from ``pebble_native.dll``, which executes the
compiled Rust handler with the hook-site register/frame state.

Sites (client realm discriminant ``[client+0x6D00]``, Home = 0):

* 0 ``hub_portal.record_a``  ``0x1402FC922``, length word ``[rsp+0x720]``
* 1 ``hub_portal.record_b``  ``0x1402FA102``, length word ``[rsp+0xf0]``

The instruction bytes are the 2103 image's (disassembled, see the module docs);
the hook's displaced instruction is ``c7 00 68 61 6c 6c`` at both sites.
``zhub`` is exactly as long as ``hall``, so the length store at the resume runs
on both paths.
"""
import ctypes
import struct

from _re.native_checks.common import map_memory

REALM_OFFSET = 0x6D00
HOME, HALL, DIMENSION = 0, 1, 2

CODE = 0x10000000
STACK = 0x20000000
KEY = 0x30000000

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
}


def _realm(data):
    return bytes(data[:4]).rstrip(b"\0").decode()


def _assembly(site):
    def run(realm):
        from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
        from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RSP

        spec = SITES[site]
        hook, stop = spec["hook"], spec["stop"]
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        map_memory(machine, hook & ~0xFFF, 0x2000)
        map_memory(machine, STACK, 0x2000)
        map_memory(machine, KEY, 0x1000)
        machine.mem_write(hook, spec["block"])
        machine.mem_write(KEY, b"hall")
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
        length = struct.unpack("<Q", machine.mem_read(
            STACK + spec["len_slot"], 8))[0]
        # The oracle: the unpatched path leaves the Hall reference.
        assert (original, length) == ("hall", 4), (site, original, length)
        home = realm == HOME
        return {"realm": "zhub" if home else "hall",
                "len": 4, "action": 1 if home else 0}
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


def _preview_expected(key):
    # The original code takes the Hall branch (`je`) on the Hall key; the hook
    # falls through to the ordinary preview path instead, and never touches any
    # other key.
    return {"action": 1 if key == b"hall" else 0}


def _preview_native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_hub_portal_preview
    entry.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    entry.restype = ctypes.c_uint32

    def run(key):
        buf = ctypes.create_string_buffer(bytes(key), 4)
        out = ctypes.c_uint32(0)
        entry(ctypes.cast(buf, ctypes.c_void_p), ctypes.byref(out))
        return {"action": int(out.value)}
    return run


# --------------------------------------------------------------------------- #
# Build 2301: realm 0xB510, client [rsp+0x40], length words 0x640 / 0x140.
# --------------------------------------------------------------------------- #

REALM_OFFSET_2301 = 0xB510
SITES_2301 = {
    0: {
        "hook": 0x1402FB77C, "stop": 0x1402FB7A2, "len_slot": 0x640,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c784244006000004000000"
            "4889842448060000"
            "48c784245006000004000000"),
    },
    1: {
        "hook": 0x1402F8EE2, "stop": 0x1402F8F08, "len_slot": 0x140,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c784244001000004000000"
            "4889842448010000"
            "48c784245001000004000000"),
    },
}


def _assembly_2301(site):
    def run(realm):
        from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
        from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RSP

        spec = SITES_2301[site]
        hook, stop = spec["hook"], spec["stop"]
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        map_memory(machine, hook & ~0xFFF, 0x2000)
        map_memory(machine, STACK, 0x2000)
        map_memory(machine, KEY, 0x1000)
        machine.mem_write(hook, spec["block"])
        machine.mem_write(KEY, b"hall")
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
        length = struct.unpack("<Q", machine.mem_read(
            STACK + spec["len_slot"], 8))[0]
        assert (original, length) == ("hall", 4), (site, original, length)
        home = realm == HOME
        return {"realm": "zhub" if home else "hall",
                "len": 4, "action": 1 if home else 0}
    return run


def _native_2301(site):
    def make(dll):
        lib = ctypes.WinDLL(str(dll))
        entry = lib.pebble_test_hub_portal_dest_2301
        entry.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                          ctypes.POINTER(DestOutcome)]
        entry.restype = ctypes.c_uint32

        def run(realm):
            client = ctypes.create_string_buffer(REALM_OFFSET_2301 + 4)
            struct.pack_into("<I", client, REALM_OFFSET_2301, realm)
            out = DestOutcome()
            entry(ctypes.cast(client, ctypes.c_void_p), site,
                  ctypes.byref(out))
            return {"realm": _realm(out.realm), "len": out.len,
                    "action": out.action}
        return run
    return make


# --------------------------------------------------------------------------- #
# Build 2801: realm 0x40D0, client [rsp+0x40], length words 0x7A0 / 0x140.
# --------------------------------------------------------------------------- #

REALM_OFFSET_2801 = 0x40D0
SITES_2801 = {
    # record_a: the higher site in the 2801 portal-block function.
    0: {
        "hook": 0x14038CC91, "stop": 0x14038CCB7, "len_slot": 0x7A0,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c78424a007000004000000"
            "48898424a8070000"
            "48c78424b007000004000000"),
    },
    # record_b: the lower site.
    1: {
        "hook": 0x140389D92, "stop": 0x140389DB8, "len_slot": 0x140,
        "block": bytes.fromhex(
            "c70068616c6c"
            "48c784244001000004000000"
            "4889842448010000"
            "48c784245001000004000000"),
    },
}


def _assembly_2801(site):
    def run(realm):
        from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
        from unicorn.x86_const import UC_X86_REG_RAX, UC_X86_REG_RSP

        spec = SITES_2801[site]
        hook, stop = spec["hook"], spec["stop"]
        machine = Uc(UC_ARCH_X86, UC_MODE_64)
        map_memory(machine, hook & ~0xFFF, 0x2000)
        map_memory(machine, STACK, 0x2000)
        map_memory(machine, KEY, 0x1000)
        machine.mem_write(hook, spec["block"])
        machine.mem_write(KEY, b"hall")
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
        length = struct.unpack("<Q", machine.mem_read(
            STACK + spec["len_slot"], 8))[0]
        assert (original, length) == ("hall", 4), (site, original, length)
        home = realm == HOME
        return {"realm": "zhub" if home else "hall",
                "len": 4, "action": 1 if home else 0}
    return run


def _native_2801(site):
    def make(dll):
        lib = ctypes.WinDLL(str(dll))
        entry = lib.pebble_test_hub_portal_dest_2801
        entry.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                          ctypes.POINTER(DestOutcome)]
        entry.restype = ctypes.c_uint32

        def run(realm):
            client = ctypes.create_string_buffer(REALM_OFFSET_2801 + 4)
            struct.pack_into("<I", client, REALM_OFFSET_2801, realm)
            out = DestOutcome()
            entry(ctypes.cast(client, ctypes.c_void_p), site,
                  ctypes.byref(out))
            return {"realm": _realm(out.realm), "len": out.len,
                    "action": out.action}
        return run
    return make


HOOKS = {
    "hub_portal.record_a": {
        "cases": _cases(), "assembly": _assembly(0),
        "native": _native(0), "compare": ("realm", "len", "action"),
    },
    "hub_portal.record_b": {
        "cases": _cases(), "assembly": _assembly(1),
        "native": _native(1), "compare": ("realm", "len", "action"),
    },
    "hub_portal.preview_hall": {
        "cases": [("key hall", b"hall"), ("key zhub", b"zhub"),
                  ("key other", b"zzzz")],
        "expected": _preview_expected, "native": _preview_native,
        "compare": ("action",),
    },
    "hub_portal.record_a@2301": {
        "cases": _cases(), "assembly": _assembly_2301(0),
        "native": _native_2301(0), "compare": ("realm", "len", "action"),
    },
    "hub_portal.record_b@2301": {
        "cases": _cases(), "assembly": _assembly_2301(1),
        "native": _native_2301(1), "compare": ("realm", "len", "action"),
    },
    "hub_portal.preview_hall@2301": {
        "cases": [("key hall", b"hall"), ("key zhub", b"zhub"),
                  ("key other", b"zzzz")],
        "expected": _preview_expected, "native": _preview_native,
        "compare": ("action",),
    },
    "hub_portal.record_a@2801": {
        "cases": _cases(), "assembly": _assembly_2801(0),
        "native": _native_2801(0), "compare": ("realm", "len", "action"),
    },
    "hub_portal.record_b@2801": {
        "cases": _cases(), "assembly": _assembly_2801(1),
        "native": _native_2801(1), "compare": ("realm", "len", "action"),
    },
    "hub_portal.preview_hall@2801": {
        "cases": [("key hall", b"hall"), ("key zhub", b"zhub"),
                  ("key other", b"zzzz")],
        "expected": _preview_expected, "native": _preview_native,
        "compare": ("action",),
    },
}
