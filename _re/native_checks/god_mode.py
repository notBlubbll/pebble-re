"""Differential check for ``god_mode.damage``.

Assembly oracle: the damage section of ``god_mode_1207``'s stub, run in
unicorn exactly like ``_re/test_god_mode_1207.py`` (realm dword at
``client+0x8570``, flag byte in the stub's tail, three displaced pushes, resume
at ``DAMAGE_RESUME`` or ``ret`` to the caller).

Native side: ``pebble_test_god_mode_damage`` from ``pebble_native.dll`` with the
flag passed directly, compared against the hook entry the launcher will install
(the manifest's ``original``/``resume_va`` must match the Python stub's).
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
}
