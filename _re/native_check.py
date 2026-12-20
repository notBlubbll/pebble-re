"""Differential harness for native mod ports: assembly stub vs compiled Rust.

For one hook it runs the same scenario twice and compares the observable
effects:

(a) the hand-assembled stub in unicorn, with the called game functions faked
    exactly like the existing ``_re/test_<mod>_1207.py`` oracle;
(b) the compiled Rust handler from ``pebble_native.dll`` via ctypes, with the
    same fake original routed through a CFUNCTYPE callback.

A port agent adds one entry to ``HOOKS`` with the two runners and the case
list.  See ``docs/tooling/NATIVE_MODS.md``.

    python -m _re.native_check
    python -m _re.native_check --hook chat_notice.immune --keep
"""
import argparse
import ctypes
import struct
import sys

from mods.clientside.src import chat_notice_1207 as chat_notice
from mods.clientside.src import native_mods

# --------------------------------------------------------------------------
# chat_notice.immune
# --------------------------------------------------------------------------
CLIENT_ADDRESS = 0x30000000
ACTOR_ADDRESS = 0x31000000
STACK_ADDRESS = 0x40001000
FAKE_ACTOR_HIT_RESULT = 0x5A


def _map(machine, address, size):
    try:
        machine.mem_map(address, size)
    except Exception:
        pass  # already mapped (overlapping page)


def _unicorn_chat_notice(realm, kind):
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RSP,
                                  UC_X86_REG_RSI)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((chat_notice.IMMUNE_STUB_ADDRESS & ~0xFFF, 0x2000),
                          (chat_notice.ACTOR_HIT & ~0xFFF, 0x2000),
                          (chat_notice.IMMUNE_RESUME & ~0xFFF, 0x2000),
                          (CLIENT_ADDRESS, 0x10000), (ACTOR_ADDRESS, 0x1000),
                          (STACK_ADDRESS - 0x1000, 0x4000)):
        _map(machine, address, size)
    machine.mem_write(chat_notice.IMMUNE_STUB_ADDRESS,
                      chat_notice.make_immune_stub())
    machine.mem_write(chat_notice.ACTOR_HIT, b"\xc3")  # ret; hooked below
    machine.mem_write(CLIENT_ADDRESS + chat_notice.REALM_OFFSET,
                      struct.pack("<I", realm))
    machine.mem_write(ACTOR_ADDRESS + 0x2E2, bytes([kind]))
    machine.reg_write(UC_X86_REG_RSP, STACK_ADDRESS)
    machine.reg_write(UC_X86_REG_RSI, CLIENT_ADDRESS)
    machine.reg_write(UC_X86_REG_RCX, ACTOR_ADDRESS)
    seen = {"calls": 0, "resumed": False}

    def on_instruction(uc, address, size, userdata):
        if address == chat_notice.ACTOR_HIT:
            seen["calls"] += 1
            uc.reg_write(UC_X86_REG_RAX, FAKE_ACTOR_HIT_RESULT)
        elif address == chat_notice.IMMUNE_RESUME:
            seen["resumed"] = True
            uc.emu_stop()

    machine.hook_add(UC_HOOK_CODE, on_instruction)
    machine.emu_start(chat_notice.IMMUNE_STUB_ADDRESS, 0, count=50)
    return {"called": seen["calls"], "al": machine.reg_read(UC_X86_REG_RAX) & 0xFF,
            "resumed": seen["resumed"],
            "client": bytes(machine.mem_read(CLIENT_ADDRESS,
                                            chat_notice.REALM_OFFSET + 4)),
            "actor": bytes(machine.mem_read(ACTOR_ADDRESS, 0x2E3))}


def _native_chat_notice(lib, realm, kind):
    callback_type = ctypes.CFUNCTYPE(ctypes.c_ubyte, ctypes.c_void_p, ctypes.c_void_p)
    calls = {"n": 0}

    def fake(actor, client):
        calls["n"] += 1
        return FAKE_ACTOR_HIT_RESULT

    callback = callback_type(fake)
    entry = lib.pebble_test_chat_notice_immune
    entry.argtypes = [ctypes.c_void_p, ctypes.c_void_p, callback_type]
    entry.restype = ctypes.c_ubyte
    client = ctypes.create_string_buffer(chat_notice.REALM_OFFSET + 4)
    actor = ctypes.create_string_buffer(0x2E2 + 1)
    struct.pack_into("<I", client, chat_notice.REALM_OFFSET, realm)
    struct.pack_into("<B", actor, 0x2E2, kind)
    result = entry(ctypes.cast(actor, ctypes.c_void_p),
                   ctypes.cast(client, ctypes.c_void_p), callback)
    return {"called": calls["n"], "al": result,
            "client": bytes(client.raw), "actor": bytes(actor.raw)}


def _chat_notice_loader(dll):
    lib = ctypes.WinDLL(str(dll))
    return lambda realm, kind: _native_chat_notice(lib, realm, kind)


HOOKS = {
    "chat_notice.immune": {
        "manifest_id": "chat_notice.immune",
        "cases": [
            # (label, realm, actor kind)
            ("hall kind 0 (immune)", 1, 0),
            ("hall kind 1", 1, 1),
            ("hall kind 255", 1, 255),
            ("outside hall kind 0", 0, 0),
            ("other realm kind 0", 2, 0),
            ("realm 0x101 kind 0", 0x101, 0),
        ],
        "assembly": _unicorn_chat_notice,
        "native": _chat_notice_loader,
        "compare": ("called", "al", "client", "actor"),
    },
}


def _run(hook_name, dll):
    spec = HOOKS[hook_name]
    assembly = spec["assembly"]
    native = spec["native"](dll)
    failures = 0
    print(f"{hook_name}: {len(spec['cases'])} case(s), compare {spec['compare']}")
    header = f"  {'case':28} {'field':10} {'assembly':12} {'native':12} result"
    print(header)
    for case in spec["cases"]:
        label, realm, kind = case
        expected = assembly(realm, kind)
        actual = native(realm, kind)
        for field in spec["compare"]:
            ok = expected[field] == actual[field]
            failures += not ok
            print(f"  {label:28} {field:10} {str(expected[field])[:12]:12} "
                  f"{str(actual[field])[:12]:12} {'PASS' if ok else 'FAIL'}")
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hook", action="append", default=[],
                        choices=sorted(HOOKS), help="hook to check (repeatable)")
    parser.add_argument("--dll", type=str, default=None,
                        help=f"pebble_native.dll (default: {native_mods.DLL})")
    args = parser.parse_args(argv)
    hooks = args.hook or sorted(HOOKS)
    dll = native_mods.build_dll(args.dll) if args.dll else native_mods.build_dll()
    failures = sum(_run(hook, dll) for hook in hooks)
    print("result:", "PASS" if failures == 0 else f"FAIL ({failures} field mismatch(es))")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
