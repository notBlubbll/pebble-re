"""Add `.godmode` (alias `.god`) damage immunity and `.heal` commands (2026121602).

Two hooks share one small code cave in the mapped zero tail of `.reloc`:
- `0x14003FB6D`, the connected plain-chat path (after tp-command's hook):
  `.godmode`/`/godmode` (and `.god`/`/god`) toggle a one-byte flag and print
  `God mode enabled.` / `God mode disabled.`; `.heal`/`/heal` call the
  client's max-health routine `0x1400CF400`, write `client+0x145A4`, print
  `Healed.`, and consume the line. Commands are case-insensitive and may have
  trailing spaces or words.
- `0x1402A2BD0`, the local damage/death function: return immediately when the
  flag is set or the realm discriminant `client+0x8570` is 1 (Hall); otherwise
  replay the three overwritten pushes and resume at `0x1402A2BD6`.

Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
CHAT_HOOK = 0x14003FB6D
CHAT_ORIGINAL = bytes.fromhex("4885ff740a")       # test rdi,rdi ; je 0x14003fb7c
DAMAGE_HOOK = 0x1402A2BD0
DAMAGE_ORIGINAL = bytes.fromhex("415741564155")   # push r15 ; push r14 ; push r13
DAMAGE_RESUME = 0x1402A2BD6
TAIL_ADDRESS = 0x142B8E800                        # mapped zero tail of .reloc
STUB_OFFSET = 0x110
STUB_ADDRESS = TAIL_ADDRESS + STUB_OFFSET
DAMAGE_OFFSET = 0x13C
FLAG_OFFSET = 0x19B
REALM_OFFSET = 0x8570
HEALTH_OFFSET = 0x145A4
MAX_HEALTH = 0x1400CF400
PRINTER = 0x1402C37B0
EPILOGUE = 0x140046DB7
SPEED_HOOK = 0x14003FB72
DOT_HOOK = 0x14003FB7C
STUB = bytes.fromhex(
    "4885ff0f842e010000418a073c2e74083c2f0f851a0100004883ff087243418b47010d202020203d676f646d7533418b4704"
    "0d202020203d6d6f646575234883ff080f84a5000000418a47083c200f84990000003c090f8491000000e9d10000004883ff"
    "047233410fb747010d20200000663d676f7523410fb6470383c8203c6475174883ff047464418a47043c20745c3c097458e9"
    "980000004883ff050f828e000000418b47010d202020203d6865616c757e4883ff05740c418a47053c2074043c09756c488b"
    "4c2470e8200a54fd488b4c24708981a4450100488d15af00000090909041b80a000000eb364c8d1da7000000909090418033"
    "0141803b007412488d156000000090909041b814000000eb10488d156200000090909041b815000000488b4c2470e8734d73"
    "fde975834bfde92b114bfde930114bfd4c8d1d5800000090909083b97085000001741141803b00750b415741564155e96641"
    "71fdc300000000000000c2a761476f64206d6f646520656e61626c65642ec2a763476f64206d6f64652064697361626c6564"
    "2ec2a7614865616c65642e00"
)


_2001_SHA256 = "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816"

#: 2001 addresses, client fields and hook sites (see the 2001 command findings).
_H2001 = {
    "SOURCE_SHA256": _2001_SHA256,
    # chat hook: the plain-chat path entry after the '/' test in the 2001
    # chat-submit function 0x140079310 (rsi = text, rdi = len, rbx = client).
    "CHAT_HOOK": 0x140079466,
    "CHAT_ORIGINAL": bytes.fromhex("488d842490010000"),   # lea rax,[rsp+0x190]
    "CHAT_NEXT": 0x14007946E,                              # mov [rsp+0x3c0],rax
    # damage hook: the player damage/death function (mob damage core is
    # 0x140AC82F0), prologue push r15/r14/r13, rcx = client at entry.
    "DAMAGE_HOOK": 0x140300760,
    "DAMAGE_ORIGINAL": bytes.fromhex("415741564155"),
    "DAMAGE_RESUME": 0x140300766,
    "STUB_ADDRESS": 0x1433F6910,            # .reloc mapped tail +0x110 (caves.py)
    "DAMAGE_OFFSET": 0x13C,
    "FLAG_OFFSET": 0x19A,
    "REALM_OFFSET": 0x6DC0,
    "HEALTH_OFFSET": 0x19DF0,
    # max-health getter: called with rcx=client, result compared against
    # [client+0x19DF0] at 0x140078A9C / 0x1402418B2 / 0x1403859EE / 0x14038CDCB.
    "MAX_HEALTH": 0x1400E96C0,
    "PRINTER": 0x1403243D0,
    "EPILOGUE": 0x140079808,
}


class _Emit:
    """Tiny x86-64 emitter with label fixups (2001 stubs)."""

    LEA = {"rax": "488d05", "rcx": "488d0d", "rdx": "488d15", "rbx": "488d1d",
           "rsi": "488d35", "rdi": "488d3d", "r8": "4c8d05", "r9": "4c8d0d",
           "r10": "4c8d15", "r11": "4c8d1d", "r12": "4c8d25", "r13": "4c8d2d",
           "r14": "4c8d35", "r15": "4c8d3d"}

    def __init__(self, address):
        self.address = address
        self.code = bytearray()
        self.labels = {}
        self.fixups = []                   # (offset, size, label)

    def emit(self, hexstr):
        self.code.extend(bytes.fromhex(hexstr.replace(" ", "")))

    def raw(self, data):
        self.code.extend(data)

    def label(self, name):
        if name in self.labels:
            raise ValueError(f"duplicate label {name}")
        self.labels[name] = len(self.code)

    def jmp(self, label):
        self.code.append(0xE9)
        self.fixups.append((len(self.code), 4, label))
        self.code.extend(b"\x00" * 4)

    def jcc(self, opcode, label):
        self.emit("0f " + opcode)
        self.fixups.append((len(self.code), 4, label))
        self.code.extend(b"\x00" * 4)

    def jcc8(self, opcode, label):
        self.code.append(int(opcode, 16))
        self.fixups.append((len(self.code), 1, label))
        self.code.append(0)

    def call(self, target):
        self.code.append(0xE8)
        if isinstance(target, str):
            self.fixups.append((len(self.code), 4, target))
            self.code.extend(b"\x00" * 4)
        else:
            self.code.extend(struct.pack("<i", target - (self.address + len(self.code) + 4)))

    def lea(self, reg, label):
        self.emit(self.LEA[reg])
        self.fixups.append((len(self.code), 4, label))
        self.code.extend(b"\x00" * 4)

    def pad_to(self, offset, fill=0x90):
        if len(self.code) > offset:
            raise ValueError(f"2001 stub overflows at 0x{offset:x} "
                             f"(length 0x{len(self.code):x})")
        self.code.extend(bytes([fill]) * (offset - len(self.code)))

    def finish(self, absolute=None):
        absolute = dict(absolute or {})
        for offset, size, label in self.fixups:
            if label in self.labels:
                target = self.address + self.labels[label]
            else:
                target = absolute[label]
            displacement = target - (self.address + offset + size)
            if size == 1 and not -0x80 <= displacement <= 0x7F:
                raise ValueError(f"short branch to {label} out of range")
            self.code[offset:offset + size] = struct.pack("<i" if size == 4 else "<b", displacement)
        return bytes(self.code)


from .slash_prefix_1207 import LOCAL_ROWS as _SLASH_LOCAL_ROWS  # noqa: E402
from .slash_prefix_1207 import SHARED_ROUTER_ADDRESS as _SHARED_ROUTER  # noqa: E402
from .slash_prefix_1207 import _H2103 as _SLASH_H2103  # noqa: E402
from .slash_prefix_1207 import _H2801 as _SLASH_H2801  # noqa: E402

_SLASH_2103_ROUTER = _SLASH_H2103["SHARED_ROUTER_ADDRESS"]

_2103_SHA256 = "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada"

#: 2103 addresses, client fields and hook sites (see
#: .opencode-findings/2103/port-gods.md and docs/tooling/OFFSETS.md).
#: Every entry was re-derived from the 2103 pseudocode/bytes, never copied.
_H2103 = {
    "SOURCE_SHA256": _2103_SHA256,
    # chat hook: the plain-chat display path of chat-submit 0x1400788F0,
    # right before the 8-byte `lea rax,[rsp+0x190]` (0x140078A46) that ends
    # exactly at slash-prefix's declined-dot mark hook (0x140078A4E).
    "CHAT_HOOK": 0x140078A46,
    "CHAT_ORIGINAL": bytes.fromhex("488d842490010000"),   # lea rax,[rsp+0x190]
    "CHAT_NEXT": 0x140078A4E,                              # mov [rsp+0x3c0],rax
    # damage hook: the player damage/death function, prologue push r15/r14/r13,
    # rcx = client at entry (0x1403079B0).
    "DAMAGE_HOOK": 0x1403079B0,
    "DAMAGE_ORIGINAL": bytes.fromhex("415741564155"),
    "DAMAGE_RESUME": 0x1403079B6,
    "STUB_ADDRESS": 0x143463B10,            # reloc_tail 0x143463A00 + 0x110 (caves.py)
    "DAMAGE_OFFSET": 0x13C,
    "FLAG_OFFSET": 0x19B,
    "REALM_OFFSET": 0x6D00,                  # 2001 0x6DC0, -0xC0 (damage pseudocode)
    "HEALTH_OFFSET": 0x19D90,                # 2001 0x19DF0, -0x60
    # max-health getter: the 2103 twin of 2001's 0x1400E96C0, at the same
    # `mov edi,[rsi+health]; mov rcx,rsi; call; cmp edi,eax` site
    # (0x140077FE3..) as 2001's 0x140078A93.. site.
    "MAX_HEALTH": 0x1400E94F0,
    "PRINTER": 0x14032BDB0,                  # 2001 0x1403243D0, same display call
    "EPILOGUE": 0x140078DE8,                 # `je/jne` target of both chat hooks
    # shared handler return router: .xdata + 0x80 (slash-prefix 2103 layout).
    # 0x143463D98 is NOT the router on 2103: that is slash-prefix's T-chat
    # routing stub (mov rsi,rax ; mov rdi,rdx ; jmp 0x140078991), so jumping
    # there re-enters the dispatcher call with the handler's registers.
    "SHARED_ROUTER": _SLASH_2103_ROUTER,
    "LOCAL_ROWS": (
        (_SLASH_LOCAL_ROWS["godmode"], b"godmode", 0x143463B10, 0x142EC53AC),
        (_SLASH_LOCAL_ROWS["god"], b"god", 0x143463B10, 0x142EC53AC),
        (_SLASH_LOCAL_ROWS["heal"], b"heal", 0x143463B10, 0x142EC53AC),
    ),
}


_2301_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"

#: 2301 addresses, client fields and hook sites (see
#: .opencode-findings/2301/god-back.md).  Every entry was re-derived from the
#: 2301 bytes/disassembly, never copied from 2103.
_H2301 = {
    "SOURCE_SHA256": _2301_SHA256,
    # chat hook: the plain-chat display path of chat-submit 0x140078E70,
    # right before the 8-byte `lea rax,[rsp+0x190]` (0x140078FC6) that ends
    # exactly at slash-prefix's declined-dot mark hook (0x140078FCE).
    "CHAT_HOOK": 0x140078FC6,
    "CHAT_ORIGINAL": bytes.fromhex("488d842490010000"),   # lea rax,[rsp+0x190]
    "CHAT_NEXT": 0x140078FCE,                              # mov [rsp+0x3c0],rax
    # damage hook: the player damage/death function, prologue push r15/r14/r13,
    # rcx = client at entry (0x140306950).
    "DAMAGE_HOOK": 0x140306950,
    "DAMAGE_ORIGINAL": bytes.fromhex("415741564155"),
    "DAMAGE_RESUME": 0x140306956,
    "STUB_ADDRESS": 0x142626CD0,            # text_padding + 0x380 (mapped tail)
    "DAMAGE_OFFSET": 0x13C,
    "FLAG_OFFSET": 0x19B,
    # realm discriminant: the Option tag the damage function compares with -1
    # (0x140309675) and whose key/ptr/len sit at +0x10/+0x18/+0x20; 2103 0x6D00.
    "REALM_OFFSET": 0xB510,
    # player health: `sub dword [rsi+0x19f48], ebp` at 0x140308DF7.
    "HEALTH_OFFSET": 0x19F48,
    # max-health getter: the 2301 twin of 2103's 0x1400E94F0 (identical prologue).
    "MAX_HEALTH": 0x1400E93F0,
    "PRINTER": 0x14032B0A0,                  # 2103 0x14032BDB0, same display call
    "EPILOGUE": 0x140079368,                 # `je/jne` target of both chat hooks
    # shared handler return router: xdata_padding 0x143419EB8 + 0x80
    # (docs/builds/2301/pins.md "local-command-router").
    "SHARED_ROUTER": 0x143419F38,
    "LOCAL_ROWS": (
        (_SLASH_LOCAL_ROWS["godmode"], b"godmode", 0x142626CD0, 0x142E392B4),
        (_SLASH_LOCAL_ROWS["god"], b"god", 0x142626CD0, 0x142E392B4),
        (_SLASH_LOCAL_ROWS["heal"], b"heal", 0x142626CD0, 0x142E392B4),
    ),
}


_2801_SHA256 = "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2"

#: 2801 addresses, client fields and hook sites (see
#: docs/builds/2801/pins-chat-b.md).  Every entry was re-derived from the
#: 2801 bytes/disassembly, never copied from 2301.
_H2801 = {
    "SOURCE_SHA256": _2801_SHA256,
    # chat hook: the plain-chat display path of chat-submit 0x14008A310
    # (`mov rbx,rcx` at 0x14008A384 holds the client), right before the
    # 8-byte `lea rax,[rsp+0x1a0]` (0x14008A466) that ends exactly at
    # slash-prefix's declined-dot mark hook (0x14008A46E).
    "CHAT_HOOK": 0x14008A466,
    "CHAT_ORIGINAL": bytes.fromhex("488d8424a0010000"),   # lea rax,[rsp+0x1a0]
    "CHAT_NEXT": 0x14008A46E,                              # mov [rsp+0x420],rax
    # damage hook: the player damage/death function 0x1403AA330 (the real
    # entry; 0x1403AA320 is a 2-byte ud2 function in front of it), prologue
    # push r15/r14/r13, rcx = client at entry, frame 0x2D8.
    "DAMAGE_HOOK": 0x1403AA330,
    "DAMAGE_ORIGINAL": bytes.fromhex("415741564155"),
    "DAMAGE_RESUME": 0x1403AA336,
    "STUB_ADDRESS": 0x142DCD850,            # text_padding 0x142DCD4D0 + 0x380
    "DAMAGE_OFFSET": 0x13C,
    "FLAG_OFFSET": 0x19B,
    # realm discriminant: kind u32, Hall = 1 (offsets.md 2301 0xB510 ->
    # 2801 0x40D0, 74 supports).
    "REALM_OFFSET": 0x40D0,
    # player health (`mov eax,[rsi+0x1bcac]` at 0x1403aabc6).
    "HEALTH_OFFSET": 0x1BCAC,
    # max-health getter: 2301 0x1400E93F0, same `sub rsp,0x128` frame.
    "MAX_HEALTH": 0x1401084A0,
    "PRINTER": 0x1403C5F60,                 # 2301 0x14032B0A0
    "EPILOGUE": 0x14008A808,                # `je/jne` target of both chat hooks
    # shared handler return router: xdata_padding 0x143D05DE4 + 0x80
    # (slash_prefix._H2801["SHARED_ROUTER_ADDRESS"]).
    "SHARED_ROUTER": _SLASH_H2801["SHARED_ROUTER_ADDRESS"],
    "LOCAL_ROWS": (
        (_SLASH_LOCAL_ROWS["godmode"], b"godmode", 0x142DCD850, 0x14372DE5C),
        (_SLASH_LOCAL_ROWS["god"], b"god", 0x142DCD850, 0x14372DE5C),
        (_SLASH_LOCAL_ROWS["heal"], b"heal", 0x142DCD850, 0x14372DE5C),
    ),
}


_MSG_ENABLED = b"\xc2\xa7aGod mode enabled."
_MSG_DISABLED = b"\xc2\xa7cGod mode disabled."
_MSG_HEALED = b"\xc2\xa7aHealed."


def _build_stub(h, shared_router):
    """One build's god-mode stub: chat entry, damage entry, flag and messages.

    Chat entry contract (the chat-submit function): rsi = text, rdi = len,
    rbx = client.  Damage entry: rcx = client.  The flag byte sits at
    ``FLAG_OFFSET`` inside the stub (the mapped tail is writable at runtime).
    """
    a = _Emit(h["STUB_ADDRESS"])
    a.emit("4885ff")                       # test rdi,rdi
    a.jcc("84", "replay_chat")
    a.emit("8a06")                         # mov al,[rsi]
    a.emit("3c2e")                         # cmp al,'.'
    a.jcc8("74", "check_godmode")
    a.emit("3c2f")                         # cmp al,'/'
    a.jcc("85", "replay_chat")
    a.label("check_godmode")
    a.emit("4883ff08")                     # cmp rdi,8
    a.jcc8("72", "check_god")
    a.emit("8b4601")                       # mov eax,[rsi+1]
    a.emit("0d20202020")                   # or eax,0x20202020
    a.emit("3d676f646d")                   # cmp eax,'godm'
    a.jcc8("75", "check_god")
    a.emit("8b4604")                       # mov eax,[rsi+4]
    a.emit("0d20202020")
    a.emit("3d6d6f6465")                   # cmp eax,'mode'
    a.jcc8("75", "check_god")
    a.emit("4883ff08")                     # cmp rdi,8
    a.jcc("84", "toggle")
    a.emit("8a4608")                       # mov al,[rsi+8]
    a.emit("3c20"); a.jcc("84", "toggle")
    a.emit("3c09"); a.jcc("84", "toggle")
    a.jmp("replay_chat")
    a.label("check_god")
    a.emit("4883ff04")                     # cmp rdi,4
    a.jcc8("72", "check_heal")
    a.emit("0fb74601")                     # movzx eax,word [rsi+1]
    a.emit("0d20200000")                   # or eax,0x2020
    a.emit("663d676f")                     # cmp ax,'go'
    a.jcc8("75", "check_heal")
    a.emit("0fb64603")                     # movzx eax,byte [rsi+3]
    a.emit("83c820")                       # or eax,0x20
    a.emit("3c64")                         # cmp al,'d'
    a.jcc8("75", "check_heal")
    a.emit("4883ff04")
    a.jcc("84", "toggle")
    a.emit("8a4604")                       # mov al,[rsi+4]
    a.emit("3c20"); a.jcc("84", "toggle")
    a.emit("3c09"); a.jcc("84", "toggle")
    a.jmp("replay_chat")
    a.label("check_heal")
    a.emit("4883ff05")                     # cmp rdi,5
    a.jcc("82", "replay_chat")
    a.emit("8b4601")                       # mov eax,[rsi+1]
    a.emit("0d20202020")
    a.emit("3d6865616c")                   # cmp eax,'heal'
    a.jcc("85", "replay_chat")
    a.emit("4883ff05")
    a.jcc8("74", "heal")
    a.emit("8a4605")                       # mov al,[rsi+5]
    a.emit("3c20"); a.jcc8("74", "heal")
    a.emit("3c09"); a.jcc("85", "replay_chat")
    a.label("heal")
    a.emit("4889d9")                       # mov rcx,rbx
    a.call(h["MAX_HEALTH"])
    a.emit("8983" + struct.pack("<I", h["HEALTH_OFFSET"]).hex())  # mov [rbx+health],eax
    a.lea("rdx", "msg_heal")
    a.emit("41b80a000000")                 # mov r8d,10
    a.jmp("print")
    a.label("toggle")
    a.lea("r11", "flag")
    a.emit("41803301")                     # xor byte [r11],1
    a.emit("41803b00")                     # cmp byte [r11],0
    a.jcc8("74", "disabled")
    a.lea("rdx", "msg_on")
    a.emit("41b814000000")                 # mov r8d,20
    a.jmp("print")
    a.label("disabled")
    a.lea("rdx", "msg_off")
    a.emit("41b815000000")                 # mov r8d,21
    a.label("print")
    a.emit("4889d9")                       # mov rcx,rbx
    a.call(h["PRINTER"])
    a.jmp("epilogue")
    a.label("replay_chat")
    a.emit(h["CHAT_ORIGINAL"].hex())       # the displaced lea (per build)
    a.jmp("chat_next")
    a.pad_to(h["DAMAGE_OFFSET"])
    a.label("damage")
    a.lea("r11", "flag")
    a.emit("83b9" + struct.pack("<I", h["REALM_OFFSET"]).hex() + "01")  # cmp dword [rcx+realm],1
    a.jcc8("74", "return")
    a.emit("41803b00")                     # cmp byte [r11],0
    a.jcc8("75", "return")
    a.emit("4157")                         # push r15
    a.emit("4156")                         # push r14
    a.emit("4155")                         # push r13
    a.jmp("damage_resume")
    a.label("return")
    a.emit("c3")                           # ret
    a.label("msg_on"); a.raw(_MSG_ENABLED)
    a.label("msg_off"); a.raw(_MSG_DISABLED)
    a.label("msg_heal"); a.raw(_MSG_HEALED)
    a.pad_to(h["FLAG_OFFSET"])
    a.label("flag")
    a.emit("00")
    # Return routing: the same stub serves the command chain (site 0, return
    # to the chat epilogue) and the plain-chat send site (site 1, return to
    # the send function's cleanup instead of sending the line).
    a.label("epilogue")
    a.jmp("shared_router")
    return a.finish({"chat_epilogue": h["EPILOGUE"], "chat_next": h["CHAT_NEXT"],
                     "damage_resume": h["DAMAGE_RESUME"],
                     "shared_router": shared_router})


_STUB_2001 = _build_stub(_H2001, _SHARED_ROUTER)
_STUB_2103 = _build_stub(_H2103, _H2103["SHARED_ROUTER"])
_STUB_2301 = _build_stub(_H2301, _H2301["SHARED_ROUTER"])
_STUB_2801 = _build_stub(_H2801, _H2801["SHARED_ROUTER"])


def make_stub_2001(address=_H2001["STUB_ADDRESS"]):
    if address != _H2001["STUB_ADDRESS"]:
        raise ValueError("2001 god-mode stub is assembled for the fixed .reloc tail address")
    return _STUB_2001


def _make_chat_jump(h):
    return relative(b"\xe9", h["CHAT_HOOK"], h["STUB_ADDRESS"]) + b"\x90" * (
        len(h["CHAT_ORIGINAL"]) - 5)


def _make_damage_jump(h):
    return relative(b"\xe9", h["DAMAGE_HOOK"], h["STUB_ADDRESS"] + h["DAMAGE_OFFSET"]) + b"\x90"


def make_chat_jump_2001(address=_H2001["STUB_ADDRESS"]):
    return _make_chat_jump(_H2001)


def make_damage_jump_2001(address=_H2001["STUB_ADDRESS"]):
    return _make_damage_jump(_H2001)


def make_stub_2103(address=_H2103["STUB_ADDRESS"]):
    if address != _H2103["STUB_ADDRESS"]:
        raise ValueError("2103 god-mode stub is assembled for the fixed .reloc tail address")
    return _STUB_2103


def make_chat_jump_2103(address=_H2103["STUB_ADDRESS"]):
    return _make_chat_jump(_H2103)


def make_damage_jump_2103(address=_H2103["STUB_ADDRESS"]):
    return _make_damage_jump(_H2103)


def make_stub_2301(address=_H2301["STUB_ADDRESS"]):
    if address != _H2301["STUB_ADDRESS"]:
        raise ValueError("2301 god-mode stub is assembled for the fixed .reloc tail address")
    return _STUB_2301


def make_chat_jump_2301(address=_H2301["STUB_ADDRESS"]):
    return _make_chat_jump(_H2301)


def make_damage_jump_2301(address=_H2301["STUB_ADDRESS"]):
    return _make_damage_jump(_H2301)


def make_stub_2801(address=_H2801["STUB_ADDRESS"]):
    if address != _H2801["STUB_ADDRESS"]:
        raise ValueError("2801 god-mode stub is assembled for the fixed text_padding address")
    return _STUB_2801


def make_chat_jump_2801(address=_H2801["STUB_ADDRESS"]):
    return _make_chat_jump(_H2801)


def make_damage_jump_2801(address=_H2801["STUB_ADDRESS"]):
    return _make_damage_jump(_H2801)


from .slash_prefix_1207 import LOCAL_ROWS as _SLASH_LOCAL_ROWS
from .slash_prefix_1207 import SEND_CLEANUP as _SEND_CLEANUP
from .slash_prefix_1207 import SLOT_SITE as _SLOT_SITE


BUILDS = {
    "2001": {
        "SOURCE_SHA256": _2001_SHA256,
        "CHAT_HOOK": _H2001["CHAT_HOOK"],
        "CHAT_ORIGINAL": _H2001["CHAT_ORIGINAL"],
        "CHAT_NEXT": _H2001["CHAT_NEXT"],
        "DAMAGE_HOOK": _H2001["DAMAGE_HOOK"],
        "DAMAGE_ORIGINAL": _H2001["DAMAGE_ORIGINAL"],
        "DAMAGE_RESUME": _H2001["DAMAGE_RESUME"],
        "STUB_ADDRESS": _H2001["STUB_ADDRESS"],
        "DAMAGE_OFFSET": _H2001["DAMAGE_OFFSET"],
        "FLAG_OFFSET": _H2001["FLAG_OFFSET"],
        "REALM_OFFSET": _H2001["REALM_OFFSET"],
        "HEALTH_OFFSET": _H2001["HEALTH_OFFSET"],
        "MAX_HEALTH": _H2001["MAX_HEALTH"],
        "PRINTER": _H2001["PRINTER"],
        "EPILOGUE": _H2001["EPILOGUE"],
        # Claimed in slash-prefix's pre-dispatch local-command table: the
        # dispatcher treats dot commands as server commands and returns
        # "handled", so the plain-chat hook never sees .godmode/.god/.heal.
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["godmode"], b"godmode", _H2001["STUB_ADDRESS"]),
            (_SLASH_LOCAL_ROWS["god"], b"god", _H2001["STUB_ADDRESS"]),
            (_SLASH_LOCAL_ROWS["heal"], b"heal", _H2001["STUB_ADDRESS"]),
        ),
        "make_stub": make_stub_2001,
        "make_chat_jump": make_chat_jump_2001,
        "make_damage_jump": make_damage_jump_2001,
    },
    "2103": {
        "SOURCE_SHA256": _H2103["SOURCE_SHA256"],
        "CHAT_HOOK": _H2103["CHAT_HOOK"],
        "CHAT_ORIGINAL": _H2103["CHAT_ORIGINAL"],
        "CHAT_NEXT": _H2103["CHAT_NEXT"],
        "DAMAGE_HOOK": _H2103["DAMAGE_HOOK"],
        "DAMAGE_ORIGINAL": _H2103["DAMAGE_ORIGINAL"],
        "DAMAGE_RESUME": _H2103["DAMAGE_RESUME"],
        "STUB_ADDRESS": _H2103["STUB_ADDRESS"],
        "DAMAGE_OFFSET": _H2103["DAMAGE_OFFSET"],
        "FLAG_OFFSET": _H2103["FLAG_OFFSET"],
        "REALM_OFFSET": _H2103["REALM_OFFSET"],
        "HEALTH_OFFSET": _H2103["HEALTH_OFFSET"],
        "MAX_HEALTH": _H2103["MAX_HEALTH"],
        "PRINTER": _H2103["PRINTER"],
        "EPILOGUE": _H2103["EPILOGUE"],
        "LOCAL_ROWS": _H2103["LOCAL_ROWS"],
        "make_stub": make_stub_2103,
        "make_chat_jump": make_chat_jump_2103,
        "make_damage_jump": make_damage_jump_2103,
    },
    "2301": {
        "SOURCE_SHA256": _H2301["SOURCE_SHA256"],
        "CHAT_HOOK": _H2301["CHAT_HOOK"],
        "CHAT_ORIGINAL": _H2301["CHAT_ORIGINAL"],
        "CHAT_NEXT": _H2301["CHAT_NEXT"],
        "DAMAGE_HOOK": _H2301["DAMAGE_HOOK"],
        "DAMAGE_ORIGINAL": _H2301["DAMAGE_ORIGINAL"],
        "DAMAGE_RESUME": _H2301["DAMAGE_RESUME"],
        "STUB_ADDRESS": _H2301["STUB_ADDRESS"],
        "DAMAGE_OFFSET": _H2301["DAMAGE_OFFSET"],
        "FLAG_OFFSET": _H2301["FLAG_OFFSET"],
        "REALM_OFFSET": _H2301["REALM_OFFSET"],
        "HEALTH_OFFSET": _H2301["HEALTH_OFFSET"],
        "MAX_HEALTH": _H2301["MAX_HEALTH"],
        "PRINTER": _H2301["PRINTER"],
        "EPILOGUE": _H2301["EPILOGUE"],
        "LOCAL_ROWS": _H2301["LOCAL_ROWS"],
        "make_stub": make_stub_2301,
        "make_chat_jump": make_chat_jump_2301,
        "make_damage_jump": make_damage_jump_2301,
    },
    "2801": {
        "SOURCE_SHA256": _H2801["SOURCE_SHA256"],
        "CHAT_HOOK": _H2801["CHAT_HOOK"],
        "CHAT_ORIGINAL": _H2801["CHAT_ORIGINAL"],
        "CHAT_NEXT": _H2801["CHAT_NEXT"],
        "DAMAGE_HOOK": _H2801["DAMAGE_HOOK"],
        "DAMAGE_ORIGINAL": _H2801["DAMAGE_ORIGINAL"],
        "DAMAGE_RESUME": _H2801["DAMAGE_RESUME"],
        "STUB_ADDRESS": _H2801["STUB_ADDRESS"],
        "DAMAGE_OFFSET": _H2801["DAMAGE_OFFSET"],
        "FLAG_OFFSET": _H2801["FLAG_OFFSET"],
        "REALM_OFFSET": _H2801["REALM_OFFSET"],
        "HEALTH_OFFSET": _H2801["HEALTH_OFFSET"],
        "MAX_HEALTH": _H2801["MAX_HEALTH"],
        "PRINTER": _H2801["PRINTER"],
        "EPILOGUE": _H2801["EPILOGUE"],
        "LOCAL_ROWS": _H2801["LOCAL_ROWS"],
        "make_stub": make_stub_2801,
        "make_chat_jump": make_chat_jump_2801,
        "make_damage_jump": make_damage_jump_2801,
    },
}


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("god-mode stub is assembled for the fixed .reloc tail address")
    return STUB


def make_chat_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", CHAT_HOOK, address)


def make_damage_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", DAMAGE_HOOK, address + DAMAGE_OFFSET) + b"\x90"


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    reloc = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc"), None)
    if reloc is None:
        raise ValueError("reloc section not found")
    tail_va = IMAGE_BASE + reloc.VirtualAddress + reloc.SizeOfRawData
    if tail_va != TAIL_ADDRESS:
        raise ValueError("unexpected mapped tail address")
    stub_address = tail_va + STUB_OFFSET
    stub = make_stub(stub_address)
    chat = pe.get_offset_from_rva(CHAT_HOOK - IMAGE_BASE)
    damage = pe.get_offset_from_rva(DAMAGE_HOOK - IMAGE_BASE)
    if source[chat:chat + len(CHAT_ORIGINAL)] != CHAT_ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    if source[damage:damage + len(DAMAGE_ORIGINAL)] != DAMAGE_ORIGINAL:
        raise ValueError("unexpected original damage hook instructions")
    offset = reloc.PointerToRawData + reloc.SizeOfRawData + STUB_OFFSET
    result = bytearray(source)
    if len(result) < offset + len(stub):
        result.extend(bytes(offset + len(stub) - len(result)))
    result[offset:offset + len(stub)] = stub
    result[chat:chat + len(CHAT_ORIGINAL)] = make_chat_jump(stub_address)
    result[damage:damage + len(DAMAGE_ORIGINAL)] = make_damage_jump(stub_address)
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="unmodified 2026121602 Pebble.exe")
    parser.add_argument("output", type=Path, help="new output file; must not already exist")
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")
    try:
        modified = patch_image(args.source.read_bytes())
        if len(modified) > args.source.stat().st_size:
            from . import pbmod
            modified = pbmod.make_copy_loadable(modified)
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}; no existing executable was replaced.")


if __name__ == "__main__":
    main()
