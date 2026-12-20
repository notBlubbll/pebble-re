"""Differential check for ``chat_notice.immune``.

Assembly oracle: the Hall snowman hit-immunity stub of the chat-notice Python
mod; native side: ``pebble_test_chat_notice_immune`` from ``pebble_native.dll``.
"""
import ctypes
import struct

from _re.native_checks.common import map_memory

CLIENT_ADDRESS = 0x30000000
ACTOR_ADDRESS = 0x31000000
STACK_ADDRESS = 0x40001000
FAKE_ACTOR_HIT_RESULT = 0x5A


def _chat_notice_module():
    from mods.clientside.src import chat_notice_1207

    return chat_notice_1207


def _unicorn_chat_notice(realm, kind):
    chat_notice = _chat_notice_module()
    from unicorn import Uc, UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_64
    from unicorn.x86_const import (UC_X86_REG_RAX, UC_X86_REG_RCX, UC_X86_REG_RSP,
                                  UC_X86_REG_RSI)

    machine = Uc(UC_ARCH_X86, UC_MODE_64)
    for address, size in ((chat_notice.IMMUNE_STUB_ADDRESS & ~0xFFF, 0x2000),
                          (chat_notice.ACTOR_HIT & ~0xFFF, 0x2000),
                          (chat_notice.IMMUNE_RESUME & ~0xFFF, 0x2000),
                          (CLIENT_ADDRESS, 0x10000), (ACTOR_ADDRESS, 0x1000),
                          (STACK_ADDRESS - 0x1000, 0x4000)):
        map_memory(machine, address, size)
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
    chat_notice = _chat_notice_module()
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
