"""Differential check for ``god_mode.damage``.

Assembly oracle: the damage section of ``god_mode_1207``'s stub, run in
unicorn exactly like ``_re/test_god_mode_1207.py`` (realm dword at
``client+0x8570``, flag byte in the stub's tail, three displaced pushes, resume
at ``DAMAGE_RESUME`` or ``ret`` to the caller).

Native side: ``pebble_test_god_mode_damage`` from ``pebble_native.dll`` with the
flag passed directly, compared against the hook entry the launcher will install
(the manifest's ``original``/``resume_va`` must match the Python stub's).

Build 2103 runs the same check against its own stub (``_STUB_2103``, realm at
``client+0x6D00``, flag at ``0x143463B10+0x19B``) at the preferred and a
relocated image base; build 2301 against ``_STUB_2301`` (realm at
``client+0xB510``). ``god_mode.flag-address`` compares, per build, the flag
address the DLL reads with the Python stub's ``STUB_ADDRESS + FLAG_OFFSET``.
"""
import ctypes
import struct

from mods.clientside.src import god_mode_1207 as bridge, native_mods
from _re.native_checks.common import map_memory

HOOK_ID = "god_mode.damage"
CLIENT = 0x30000000
STACK = 0x40001000
RETURN_SENTINEL = 0x60000000
FAKE_ORIGINAL_RESULT = 0x5A
PUSHED = {"r15": 0x11111111, "r14": 0x22222222, "r13": 0x33333333}
RELOC_DELTA = 0x40000000


def _assembly(flag, realm):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_R13, UC_X86_REG_R14,
                                  UC_X86_REG_R15, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((bridge.STUB_ADDRESS & ~0xFFF, 0x2000),
                          (bridge.DAMAGE_RESUME & ~0xFFF, 0x2000),
                          (CLIENT, 0x10000), (STACK - 0x1000, 0x4000),
                          (RETURN_SENTINEL & ~0xFFF, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(bridge.STUB_ADDRESS, bridge.make_stub())
    machine.mem_write(bridge.STUB_ADDRESS + bridge.FLAG_OFFSET, bytes([flag]))
    machine.mem_write(CLIENT + bridge.REALM_OFFSET, struct.pack("<i", realm))
    machine.mem_write(STACK, struct.pack("<Q", RETURN_SENTINEL))
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RCX, CLIENT)
    machine.reg_write(UC_X86_REG_R15, PUSHED["r15"])
    machine.reg_write(UC_X86_REG_R14, PUSHED["r14"])
    machine.reg_write(UC_X86_REG_R13, PUSHED["r13"])
    seen = {"path": None}

    def on_instruction(uc, address, size, userdata):
        if address == bridge.DAMAGE_RESUME:
            seen["path"] = "continue"
            uc.emu_stop()
        elif address == RETURN_SENTINEL:
            seen["path"] = "abort"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(bridge.STUB_ADDRESS + bridge.DAMAGE_OFFSET, 0, count=100)
    return {"path": seen["path"], "original": bridge.DAMAGE_ORIGINAL,
            "resume": bridge.DAMAGE_RESUME}


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    callback_type = ctypes.CFUNCTYPE(ctypes.c_ubyte, ctypes.c_void_p)
    entry = lib.pebble_test_god_mode_damage
    entry.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, callback_type]
    entry.restype = ctypes.c_ubyte
    hook = next(h for h in native_mods.load_manifest()["hooks"]
                if h["id"] == HOOK_ID)

    def run(flag, realm):
        def fake_original(_client):
            return FAKE_ORIGINAL_RESULT

        callback = callback_type(fake_original)
        client = ctypes.create_string_buffer(bridge.REALM_OFFSET + 4)
        struct.pack_into("<i", client, bridge.REALM_OFFSET, realm)
        result = entry(ctypes.cast(client, ctypes.c_void_p), flag, callback)
        return {"path": "continue" if result == FAKE_ORIGINAL_RESULT else "abort",
                "original": bytes.fromhex(hook["original"]),
                "resume": int(hook["resume_va"], 16)}

    return run


# --------------------------------------------------------------------------- #
# Build 2103
# --------------------------------------------------------------------------- #

def _assembly_2103(flag, realm, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_R13, UC_X86_REG_R14,
                                  UC_X86_REG_R15, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    h = bridge._H2103
    shift = RELOC_DELTA if relocated else 0
    stub = h["STUB_ADDRESS"] + shift
    resume = h["DAMAGE_RESUME"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (resume & ~0xFFF, 0x2000),
                          (CLIENT, 0x10000), (STACK - 0x1000, 0x4000),
                          (RETURN_SENTINEL & ~0xFFF, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._STUB_2103)
    machine.mem_write(stub + h["FLAG_OFFSET"], bytes([flag]))
    machine.mem_write(CLIENT + h["REALM_OFFSET"], struct.pack("<i", realm))
    machine.mem_write(STACK, struct.pack("<Q", RETURN_SENTINEL))
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RCX, CLIENT)
    machine.reg_write(UC_X86_REG_R15, PUSHED["r15"])
    machine.reg_write(UC_X86_REG_R14, PUSHED["r14"])
    machine.reg_write(UC_X86_REG_R13, PUSHED["r13"])
    seen = {"path": None}

    def on_instruction(uc, address, size, userdata):
        if address == resume:
            seen["path"] = "continue"
            uc.emu_stop()
        elif address == RETURN_SENTINEL:
            seen["path"] = "abort"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub + h["DAMAGE_OFFSET"], 0, count=100)
    return {"path": seen["path"], "original": h["DAMAGE_ORIGINAL"],
            "resume": h["DAMAGE_RESUME"]}


def _native_2103(dll):
    lib = ctypes.WinDLL(str(dll))
    callback_type = ctypes.CFUNCTYPE(ctypes.c_ubyte, ctypes.c_void_p)
    entry = lib.pebble_test_god_mode_damage_2103
    entry.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, callback_type]
    entry.restype = ctypes.c_ubyte
    h = bridge._H2103
    hook = next(h_ for h_ in native_mods.load_manifest(build="2103")["hooks"]
                if h_["id"] == HOOK_ID)

    def run(flag, realm, relocated=False):
        def fake_original(_client):
            return FAKE_ORIGINAL_RESULT

        callback = callback_type(fake_original)
        shift = 0x1000 if relocated else 0
        client = ctypes.create_string_buffer(h["REALM_OFFSET"] + 4 + shift)
        struct.pack_into("<i", client, shift + h["REALM_OFFSET"], realm)
        result = entry(ctypes.addressof(client) + shift, flag, callback)
        return {"path": "continue" if result == FAKE_ORIGINAL_RESULT else "abort",
                "original": bytes.fromhex(hook["original"]),
                "resume": int(hook["resume_va"], 16)}

    return run


# --------------------------------------------------------------------------- #
# Build 2301
# --------------------------------------------------------------------------- #
#
# The damage function moved again (0x140306950, the same prologue and the same
# 35 call sites in 25 callers as 2103). Its stub now lives in `text_padding`
# (`bridge._STUB_2301`): the `.rdata` run it first used held a relocated
# pointer (docs/builds/2301/caves.md). Realm at ``client+0xB510``.

def _assembly_2301(flag, realm, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_R13, UC_X86_REG_R14,
                                  UC_X86_REG_R15, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    h = bridge._H2301
    shift = RELOC_DELTA if relocated else 0
    stub = h["STUB_ADDRESS"] + shift
    resume = h["DAMAGE_RESUME"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (resume & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000),
                          (RETURN_SENTINEL & ~0xFFF, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._STUB_2301)
    machine.mem_write(stub + h["FLAG_OFFSET"], bytes([flag]))
    machine.mem_write(CLIENT + h["REALM_OFFSET"], struct.pack("<i", realm))
    machine.mem_write(STACK, struct.pack("<Q", RETURN_SENTINEL))
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RCX, CLIENT)
    machine.reg_write(UC_X86_REG_R15, PUSHED["r15"])
    machine.reg_write(UC_X86_REG_R14, PUSHED["r14"])
    machine.reg_write(UC_X86_REG_R13, PUSHED["r13"])
    seen = {"path": None}

    def on_instruction(uc, address, size, userdata):
        if address == resume:
            seen["path"] = "continue"
            uc.emu_stop()
        elif address == RETURN_SENTINEL:
            seen["path"] = "abort"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub + h["DAMAGE_OFFSET"], 0, count=100)
    return {"path": seen["path"], "original": h["DAMAGE_ORIGINAL"],
            "resume": h["DAMAGE_RESUME"]}


def _native_2301(dll):
    lib = ctypes.WinDLL(str(dll))
    callback_type = ctypes.CFUNCTYPE(ctypes.c_ubyte, ctypes.c_void_p)
    entry = lib.pebble_test_god_mode_damage_2301
    entry.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, callback_type]
    entry.restype = ctypes.c_ubyte
    h = bridge._H2301
    hook = next(h_ for h_ in native_mods.load_manifest(build="2301")["hooks"]
                if h_["id"] == HOOK_ID)

    def run(flag, realm, relocated=False):
        def fake_original(_client):
            return FAKE_ORIGINAL_RESULT

        callback = callback_type(fake_original)
        shift = 0x1000 if relocated else 0
        client = ctypes.create_string_buffer(h["REALM_OFFSET"] + 4 + shift)
        struct.pack_into("<i", client, shift + h["REALM_OFFSET"], realm)
        result = entry(ctypes.addressof(client) + shift, flag, callback)
        return {"path": "continue" if result == FAKE_ORIGINAL_RESULT else "abort",
                "original": bytes.fromhex(hook["original"]),
                "resume": int(hook["resume_va"], 16)}

    return run


# --------------------------------------------------------------------------- #
# Build 2801
# --------------------------------------------------------------------------- #
#
# The damage function moved to 0x1403AA330 (the real entry; the drift
# candidate 0x1403aa320 is a 2-byte ud2 function in front of it).  Its stub
# moved to `text_padding + 0x380` (`bridge._STUB_2801`).  Realm at
# ``client+0x40D0``.

def _assembly_2801(flag, realm, relocated=False):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_R13, UC_X86_REG_R14,
                                  UC_X86_REG_R15, UC_X86_REG_RCX,
                                  UC_X86_REG_RSP)

    h = bridge._H2801
    shift = RELOC_DELTA if relocated else 0
    stub = h["STUB_ADDRESS"] + shift
    resume = h["DAMAGE_RESUME"] + shift
    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((stub & ~0xFFF, 0x2000), (resume & ~0xFFF, 0x2000),
                          (CLIENT, 0x20000), (STACK - 0x1000, 0x4000),
                          (RETURN_SENTINEL & ~0xFFF, 0x1000)):
        map_memory(machine, address, size)
    machine.mem_write(stub, bridge._STUB_2801)
    machine.mem_write(stub + h["FLAG_OFFSET"], bytes([flag]))
    machine.mem_write(CLIENT + h["REALM_OFFSET"], struct.pack("<i", realm))
    machine.mem_write(STACK, struct.pack("<Q", RETURN_SENTINEL))
    machine.reg_write(UC_X86_REG_RSP, STACK)
    machine.reg_write(UC_X86_REG_RCX, CLIENT)
    machine.reg_write(UC_X86_REG_R15, PUSHED["r15"])
    machine.reg_write(UC_X86_REG_R14, PUSHED["r14"])
    machine.reg_write(UC_X86_REG_R13, PUSHED["r13"])
    seen = {"path": None}

    def on_instruction(uc, address, size, userdata):
        if address == resume:
            seen["path"] = "continue"
            uc.emu_stop()
        elif address == RETURN_SENTINEL:
            seen["path"] = "abort"
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(stub + h["DAMAGE_OFFSET"], 0, count=100)
    return {"path": seen["path"], "original": h["DAMAGE_ORIGINAL"],
            "resume": h["DAMAGE_RESUME"]}


def _native_2801(dll):
    lib = ctypes.WinDLL(str(dll))
    callback_type = ctypes.CFUNCTYPE(ctypes.c_ubyte, ctypes.c_void_p)
    entry = lib.pebble_test_god_mode_damage_2801
    entry.argtypes = [ctypes.c_void_p, ctypes.c_ubyte, callback_type]
    entry.restype = ctypes.c_ubyte
    h = bridge._H2801
    hook = next(h_ for h_ in native_mods.load_manifest(build="2801")["hooks"]
                if h_["id"] == HOOK_ID)

    def run(flag, realm, relocated=False):
        def fake_original(_client):
            return FAKE_ORIGINAL_RESULT

        callback = callback_type(fake_original)
        shift = 0x1000 if relocated else 0
        client = ctypes.create_string_buffer(h["REALM_OFFSET"] + 4 + shift)
        struct.pack_into("<i", client, shift + h["REALM_OFFSET"], realm)
        result = entry(ctypes.addressof(client) + shift, flag, callback)
        return {"path": "continue" if result == FAKE_ORIGINAL_RESULT else "abort",
                "original": bytes.fromhex(hook["original"]),
                "resume": int(hook["resume_va"], 16)}

    return run


# --------------------------------------------------------------------------- #
# The flag address, every build
# --------------------------------------------------------------------------- #
#
# The game's local-command rows dispatch `.godmode`/`.god` to the Python stub,
# so the stub toggles the flag at `STUB_ADDRESS + FLAG_OFFSET`. The damage hook
# reads a hard-coded address; on 2301 it kept the stub's first `.rdata` address
# after the stub moved, and god mode silently stopped working (2026-12-23).
# This check compares the address the DLL exports with the Python table.

_FLAG_EXPORT = {
    "1602": ("PEBBLE_GOD_MODE_FLAG_VA", None),
    "2103": ("PEBBLE_GOD_MODE_FLAG_VA_2103", "_H2103"),
    "2301": ("PEBBLE_GOD_MODE_FLAG_VA_2301", "_H2301"),
    "2801": ("PEBBLE_GOD_MODE_FLAG_VA_2801", "_H2801"),
}


def flag_address_python(build):
    """``STUB_ADDRESS + FLAG_OFFSET`` of the Python mod for `build`."""
    name = _FLAG_EXPORT[build][1]
    if name is None:  # 1602: the module's own constants
        return bridge.STUB_ADDRESS + bridge.FLAG_OFFSET
    table = getattr(bridge, name)
    return table["STUB_ADDRESS"] + table["FLAG_OFFSET"]


def _flag_address_assembly(build):
    return {"flag_va": flag_address_python(build)}


def _flag_address_native(dll):
    lib = ctypes.WinDLL(str(dll))
    exported = {}
    for build, (name, _table) in _FLAG_EXPORT.items():
        exported[build] = ctypes.cast(getattr(lib, name),
                                      ctypes.POINTER(ctypes.c_uint64))[0]
    return lambda build: {"flag_va": exported[build]}


def _twice(cases):
    """Every case at the preferred and at the relocated image base."""
    prepared = []
    for case in cases:
        label, *inputs = case
        prepared.append((f"{label} @base", *inputs, False))
        prepared.append((f"{label} @reloc", *inputs, True))
    return prepared


HOOKS = {
    HOOK_ID: {
        "manifest_id": HOOK_ID,
        "cases": [
            # (label, flag, realm)
            ("flag off home", 0, 0),
            ("flag on home", 1, 0),
            ("flag off hall", 0, 1),
            ("flag on hall", 1, 1),
            ("flag off other realm", 0, 2),
            ("flag off realm 0x101", 0, 0x101),
        ],
        "assembly": _assembly,
        "native": _native,
        "compare": ("path", "original", "resume"),
    },
    "god_mode.damage@2103": {
        "cases": _twice([
            # (label, flag, realm)
            ("flag off home", 0, 0),
            ("flag on home", 1, 0),
            ("flag off hall", 0, 1),
            ("flag on hall", 1, 1),
            ("flag off other realm", 0, 2),
            ("flag off realm 0x101", 0, 0x101),
        ]),
        "assembly": _assembly_2103,
        "native": _native_2103,
        "compare": ("path", "original", "resume"),
    },
    "god_mode.damage@2301": {
        "cases": _twice([
            # (label, flag, realm)
            ("flag off home", 0, 0),
            ("flag on home", 1, 0),
            ("flag off hall", 0, 1),
            ("flag on hall", 1, 1),
            ("flag off other realm", 0, 2),
            ("flag off realm 0x101", 0, 0x101),
        ]),
        "assembly": _assembly_2301,
        "native": _native_2301,
        "compare": ("path", "original", "resume"),
    },
    "god_mode.damage@2801": {
        "cases": _twice([
            # (label, flag, realm)
            ("flag off home", 0, 0),
            ("flag on home", 1, 0),
            ("flag off hall", 0, 1),
            ("flag on hall", 1, 1),
            ("flag off other realm", 0, 2),
            ("flag off realm 0x101", 0, 0x101),
        ]),
        "assembly": _assembly_2801,
        "native": _native_2801,
        "compare": ("path", "original", "resume"),
    },
    "god_mode.flag-address": {
        "cases": [("1602", "1602"), ("2103", "2103"), ("2301", "2301"),
                   ("2801", "2801")],
        "assembly": _flag_address_assembly,
        "native": _flag_address_native,
        "compare": ("flag_va",),
    },
}
