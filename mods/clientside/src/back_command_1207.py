"""Add `.back`/`/back` and `.kill`/`/kill` on the 2026121602 client.

Hooks the chat-formatter call at `0x14003FB82` (the tail of the connected
chat-submit chain, after the summon hook) and matches two 5-byte commands:

- `back`: reads the client's own DeathOrigin record at `client+0x13E40`
  (written by the normal death path: eyes position at `+0x0`, realm key length
  at `+0x10`, realm key pointer at `+0x18`; tag `-2` means no death).  When the
  recorded realm matches the current realm (`client+0x1CC0` tag, key at
  `+0x1CD8`/`+0x1CE0`) it snaps position/previous-position to the recorded
  death point (+0.5 y, like the stock 1207 `/back`), zeroes velocity and
  prints `Back to where you died.`.  A death in another realm prints
  `You died in another world. Go back there first, then /back.`; a missing
  record prints `No death to go back to.`.
- `kill`: calls the client's own damage/death function at `0x1402A2BD6`
  (past the entry, so god mode's early return cannot suppress an explicit
  kill) with lethal damage and the `void` death cause, after clearing the
  hurt cooldown and the creative-fly guards for the one call; the fly flags
  are restored when it returns.  Everything else is the normal death path:
  death screen, `died` frame, grave.

The stub lives in zero `.rdata` padding (`0x1427B5278` code + slots,
`0x1427B58E0` messages; memory mode makes the touched pages executable; on-disk
`--copy` builds need `.rdata` marked executable, which the default
`styled-chat-format` mod already does).
Exact 2026121602 build only (SHA-256 ddda...23bd) plus the 2001 table at the end
of this module (DeathOrigin `client+0x19648`, realm `0xEB50`/`0xEB70`/`0xEB78`,
hook `0x1400793BF`, damage `0x140300766`).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

from . import position_snap_1207 as position_snap

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
CHAT_HOOK = 0x14003FB82
CHAT_ORIGINAL = bytes.fromhex("e819b66d00")   # call 0x14071B1A0 (chat formatter)
CHAT_RESUME = 0x14003FB87
FORMATTER = 0x14071B1A0
EPILOGUE = 0x140046DB7
PRINTER = 0x1402C37B0
DAMAGE_RESUME = 0x1402A2BD6

# Client fields (2026121602).
DEATH_POS = 0x13E40
DEATH_REALM_LEN = 0x13E50
DEATH_REALM_PTR = 0x13E58
REALM_TAG = 0x1CC0
REALM_LEN = 0x1CD8
REALM_PTR = 0x1CE0
POSITION = 0x14550
PREVIOUS = 0x1455C
VELOCITY = 0x14568
HEALTH = 0x145A4
HURT_COOLDOWN = 0x145AC
DEAD = 0x1460C
FLY_CAPABILITY = 0x14DF5
FLY_TOGGLE = 0x14DF6
CLIENT_SLOT = 0x70                 # [rsp+0x70] on the chat path

STUB_ADDRESS = 0x1427B5278         # zero .rdata padding (code + writable slots)
STUB_LIMIT = 0x300
DATA_ADDRESS = 0x1427B58E0         # second zero .rdata run (messages)
DATA_LIMIT = 0x2D8
TAG_NONE = 0xFFFFFFFFFFFFFFFE      # -2: no death recorded
MAX_REALM_KEY = 0x1000

MSG_OK = b"\xc2\xa7aBack to where you died."
MSG_NONE = b"\xc2\xa77No death to go back to."
MSG_OTHER = b"\xc2\xa7cYou died in another world. Go back there first, then /back."
CAUSE = b"void"
CAUSE_INDEX = 31                  # death-cause table entry "void"


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


class Builder:
    """Tiny x86-64 emitter with relative and absolute fixups."""

    def __init__(self, address):
        self.address = address
        self.code = bytearray()
        self.labels = {}
        self.fixups = []          # (offset, size, label, kind) kind rel/abs

    def emit(self, hexstr):
        self.code.extend(bytes.fromhex(hexstr.replace(" ", "")))

    def label(self, name):
        if name in self.labels:
            raise ValueError(f"duplicate label {name}")
        self.labels[name] = len(self.code)

    def jmp(self, label):
        self.code.append(0xE9)
        self.fixups.append((len(self.code), 4, label, "rel"))
        self.code.extend(b"\x00" * 4)

    def jcc(self, opcode, label):
        self.emit(f"0f {opcode}")
        self.fixups.append((len(self.code), 4, label, "rel"))
        self.code.extend(b"\x00" * 4)

    def lea_rdx(self, label):
        self.emit("488d15")
        self.fixups.append((len(self.code), 4, label, "rel"))
        self.code.extend(b"\x00" * 4)

    def lea_r8(self, label):
        self.emit("4c8d05")
        self.fixups.append((len(self.code), 4, label, "rel"))
        self.code.extend(b"\x00" * 4)

    def lea_r9(self, label):
        self.emit("4c8d0d")
        self.fixups.append((len(self.code), 4, label, "rel"))
        self.code.extend(b"\x00" * 4)

    def call(self, target):
        self.code.append(0xE8)
        self.code.extend(struct.pack("<i", target - (self.address + len(self.code) + 4)))

    def finish(self, extra_labels):
        labels = {name: self.address + offset for name, offset in self.labels.items()}
        labels.update(extra_labels)
        for offset, size, label, kind in self.fixups:
            target = labels[label]
            if kind == "abs":
                self.code[offset:offset + 4] = struct.pack("<I", target)
            else:
                displacement = target - (self.address + offset + size)
                self.code[offset:offset + 4] = struct.pack("<i", displacement)
        return bytes(self.code)


def make_stub(address=STUB_ADDRESS):
    """Return `(code, data)` for the back/kill stub at `address`."""
    if address != STUB_ADDRESS:
        raise ValueError("back-command stub is assembled for the fixed .rdata address")
    b = Builder(address)
    # r15 = command text, rdi = length, [rsp+0x70] = client.
    b.emit("4883ff05")                 # cmp rdi, 5
    b.jcc("82", "no_match")            # jb no_match
    b.emit("418b4701")                 # mov eax, [r15+1]
    b.emit("0d20202020")               # or eax, 0x20202020
    b.emit("3d6261636b")               # cmp eax, 'back'
    b.jcc("84", "back")                # je back
    b.emit("3d6b696c6c")               # cmp eax, 'kill'
    b.jcc("84", "kill")                # je kill
    b.jmp("no_match")
    b.label("back")
    b.emit("410fb607")                 # movzx eax, byte [r15]
    b.emit("3c2e")                     # cmp al, '.'
    b.jcc("84", "back_args")           # je back_args
    b.emit("3c2f")                     # cmp al, '/'
    b.jcc("85", "no_match")            # jne no_match
    b.label("back_args")
    b.emit("4883ff05")                 # cmp rdi, 5
    b.jcc("84", "do_back")             # je do_back
    b.emit("418a4705")                 # mov al, [r15+5]
    b.emit("3c20")                     # cmp al, ' '
    b.jcc("84", "do_back")             # je do_back
    b.emit("3c09")                     # cmp al, 9
    b.jcc("85", "no_match")            # jne no_match
    b.label("do_back")
    b.emit("4c8b442470")               # mov r8, [rsp+0x70]      client
    b.emit("498b80503e0100")           # mov rax, [r8+0x13e50]   recorded realm len
    b.emit("483dfeffffff")            # cmp rax, -2
    b.jcc("84", "no_death")            # je no_death
    b.emit("4885c0")                   # test rax, rax
    b.jcc("8e", "rec_none")            # jle rec_none
    b.emit("483d00100000")             # cmp rax, 0x1000
    b.jcc("87", "other_realm")         # ja other_realm
    # record has a realm key: compare with the current one
    b.emit("4983b8c01c0000ff")         # cmp qword [r8+0x1cc0], -1
    b.jcc("84", "other_realm")         # je other_realm
    b.emit("493b80d81c0000")           # cmp rax, [r8+0x1cd8]
    b.jcc("85", "other_realm")         # jne other_realm
    b.emit("498b88583e0100")           # mov rcx, [r8+0x13e58]
    b.emit("498b90e01c0000")           # mov rdx, [r8+0x1ce0]
    b.label("compare")
    b.emit("448a09")                   # mov r9b, [rcx]
    b.emit("443a0a")                   # cmp r9b, [rdx]
    b.jcc("85", "other_realm")         # jne other_realm
    b.emit("48ffc1")                   # inc rcx
    b.emit("48ffc2")                   # inc rdx
    b.emit("48ffc8")                   # dec rax
    b.jcc("85", "compare")             # jne compare
    b.jmp("snap")
    b.label("rec_none")
    b.emit("4983b8c01c0000ff")         # cmp qword [r8+0x1cc0], -1
    b.jcc("85", "other_realm")         # jne other_realm
    b.label("snap")
    b.code.extend(position_snap.make_snap(DEATH_POS))
    b.emit("4c89c1")                   # mov rcx, r8
    b.lea_rdx("msg_ok")
    b.emit("41b8")
    b.code.extend(struct.pack("<I", len(MSG_OK)))  # mov r8d, len
    b.call(PRINTER)
    b.jmp("done")
    b.label("no_death")
    b.emit("4c89c1")                   # mov rcx, r8
    b.lea_rdx("msg_none")
    b.emit("41b8")
    b.code.extend(struct.pack("<I", len(MSG_NONE)))
    b.call(PRINTER)
    b.jmp("done")
    b.label("other_realm")
    b.emit("4c89c1")                   # mov rcx, r8
    b.lea_rdx("msg_other")
    b.emit("41b8")
    b.code.extend(struct.pack("<I", len(MSG_OTHER)))
    b.call(PRINTER)
    b.jmp("done")
    b.label("kill")
    b.emit("410fb607")                 # movzx eax, byte [r15]
    b.emit("3c2e")                     # cmp al, '.'
    b.jcc("84", "kill_args")           # je kill_args
    b.emit("3c2f")                     # cmp al, '/'
    b.jcc("85", "no_match")            # jne no_match
    b.label("kill_args")
    b.emit("4883ff05")                 # cmp rdi, 5
    b.jcc("84", "do_kill")             # je do_kill
    b.emit("418a4705")                 # mov al, [r15+5]
    b.emit("3c20")                     # cmp al, ' '
    b.jcc("84", "do_kill")             # je do_kill
    b.emit("3c09")                     # cmp al, 9
    b.jcc("85", "no_match")            # jne no_match
    b.label("do_kill")
    b.emit("4c8b542470")               # mov r10, [rsp+0x70]
    b.emit("4180ba0c46010000")         # cmp byte [r10+0x1460c], 0
    b.jcc("85", "kill_done")           # jne kill_done
    # save the chat stack pointer and the client in our writable slots
    b.emit("488925")                  # mov [rip+save_rsp], rsp
    b.fixups.append((len(b.code), 4, "save_rsp", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("4c8915")
    b.fixups.append((len(b.code), 4, "save_client", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("418a82f54d0100")           # mov al, [r10+0x14df5]
    b.emit("8805")
    b.fixups.append((len(b.code), 4, "save_fly1", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("418a82f64d0100")           # mov al, [r10+0x14df6]
    b.emit("8805")
    b.fixups.append((len(b.code), 4, "save_fly2", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("41c682f54d010000")         # mov byte [r10+0x14df5], 0
    b.emit("41c682f64d010000")         # mov byte [r10+0x14df6], 0
    b.emit("41c782ac45010000000000")   # mov dword [r10+0x145ac], 0
    b.emit("4883e4f0")                 # and rsp, -16
    b.emit("4883ec40")                 # sub rsp, 0x40
    # 0x1402A2BD6 expects the three entry pushes already done, so its
    # epilogue pops r13/r14/r15 from here and returns to kill_return.
    b.emit("4c892c24")                 # mov [rsp], r13
    b.emit("4c89742408")               # mov [rsp+8], r14
    b.emit("4c897c2410")               # mov [rsp+0x10], r15
    b.emit("488d05")
    b.fixups.append((len(b.code), 4, "kill_return", "rel"))
    b.code.extend(b"\x00" * 4)         # lea rax, [rip+kill_return]
    b.emit("4889442418")               # mov [rsp+0x18], rax
    b.emit("48c744242004000000")       # mov qword [rsp+0x20], 4
    b.emit("48c7442428")              # mov qword [rsp+0x28], 31
    b.code.extend(struct.pack("<I", CAUSE_INDEX))
    b.lea_r9("cause")
    b.lea_r8("zero_vec")
    b.emit("4c89d1")                   # mov rcx, r10
    b.emit("418b92a4450100")           # mov edx, [r10+0x145a4]
    b.emit("81c2e8030000")             # add edx, 1000
    b.emit("e9")
    b.code.extend(struct.pack("<i", DAMAGE_RESUME - (address + len(b.code) + 4)))
    b.label("kill_return")
    b.emit("488b25")
    b.fixups.append((len(b.code), 4, "save_rsp", "rel"))
    b.code.extend(b"\x00" * 4)         # mov rsp, [rip+save_rsp]
    b.emit("4c8b15")
    b.fixups.append((len(b.code), 4, "save_client", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("8a0d")
    b.fixups.append((len(b.code), 4, "save_fly1", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("41888af54d0100")           # mov [r10+0x14df5], cl
    b.emit("8a0d")
    b.fixups.append((len(b.code), 4, "save_fly2", "rel"))
    b.code.extend(b"\x00" * 4)
    b.emit("41888af64d0100")           # mov [r10+0x14df6], cl
    b.label("kill_done")
    b.jmp("done")
    b.label("no_match")
    b.emit("4c89f9")                   # mov rcx, r15
    b.emit("4889fa")                   # mov rdx, rdi
    b.call(FORMATTER)
    b.emit("e9")
    b.code.extend(struct.pack("<i", CHAT_RESUME - (address + len(b.code) + 4)))
    b.label("done")
    b.emit("e9")
    b.code.extend(struct.pack("<i", EPILOGUE - (address + len(b.code) + 4)))

    data, data_offsets = make_data(len(b.code))
    absolute = {name: DATA_ADDRESS + offset for name, offset in data_offsets.items()}
    code = b.finish(absolute)
    return code, data


def make_data(code_length):
    """The message/slot block: offsets relative to `DATA_ADDRESS`."""
    out = bytearray()
    offsets = {}

    def place(name, payload, align=4):
        while (DATA_ADDRESS + len(out)) % align:
            out.append(0)
        offsets[name] = len(out)
        out.extend(payload)

    place("zero_vec", b"\x00" * 16, align=16)
    place("save_rsp", b"\x00" * 8, align=8)
    place("save_client", b"\x00" * 8, align=8)
    place("save_fly1", b"\x00", align=1)
    place("save_fly2", b"\x00", align=1)
    place("cause", CAUSE)
    place("msg_ok", MSG_OK)
    place("msg_none", MSG_NONE)
    place("msg_other", MSG_OTHER)
    return bytes(out), offsets


def make_hook_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", CHAT_HOOK, address)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    code, data = make_stub(STUB_ADDRESS)
    if len(code) > STUB_LIMIT:
        raise ValueError("back-command code does not fit its reserved cave")
    if len(data) > DATA_LIMIT:
        raise ValueError("back-command data does not fit its reserved cave")
    offset = pe.get_offset_from_rva(STUB_ADDRESS - IMAGE_BASE)
    if source[offset:offset + STUB_LIMIT] != bytes(STUB_LIMIT):
        raise ValueError("expected empty .rdata padding is unavailable")
    data_offset = pe.get_offset_from_rva(DATA_ADDRESS - IMAGE_BASE)
    if source[data_offset:data_offset + DATA_LIMIT] != bytes(DATA_LIMIT):
        raise ValueError("expected empty .rdata data padding is unavailable")
    hook = pe.get_offset_from_rva(CHAT_HOOK - IMAGE_BASE)
    if source[hook:hook + len(CHAT_ORIGINAL)] != CHAT_ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    result = bytearray(source)
    result[offset:offset + len(code)] = code
    result[data_offset:data_offset + len(data)] = data
    jump = make_hook_jump()
    result[hook:hook + len(CHAT_ORIGINAL)] = jump + b"\x90" * (len(CHAT_ORIGINAL) - len(jump))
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
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}; no existing executable was replaced.")


if __name__ == "__main__":
    main()


# --------------------------------------------------------------------------- #
# build 2001
#
# The 2001 chat-submit function 0x140079310 trims the line, runs the inline
# dot-commands and calls the slash dispatcher 0x1403F6350; the back-command
# hook sits on the dispatcher result at 0x1400793BF (`test al,al; jne
# 0x140079808`, 8 bytes).  rax/rsi = text, rdi = length, rbx = client; a
# non-zero al means the dispatcher already consumed the line, so the stub
# replays the original branch before matching anything.
#
# 2001 client fields (all from the 2001 decompilation):
#   DeathOrigin record 0x19648 (position +0, realm tag/len +0x10, realm
#   pointer +0x18, -2 = no death)  - written by the damage/death function
#   0x140300760 from the current realm and cleared to -2 elsewhere;
#   current realm Option at 0xEB50 (tag), key pointer +0xEB70, key length
#   +0xEB78; position 0x19D9C, previous 0x19DA8, velocity 0x19DB4.
# Damage/death entry 0x140300760, three entry pushes end at 0x140300766.
# --------------------------------------------------------------------------- #
from .slash_prefix_1207 import _Asm as _Asm2001  # noqa: E402
from .slash_prefix_1207 import _H2103 as _SLASH_H2103  # noqa: E402
from .slash_prefix_1207 import LOCAL_ROWS as _SLASH_LOCAL_ROWS  # noqa: E402
from .slash_prefix_1207 import SHARED_ROUTER_ADDRESS as _SHARED_ROUTER  # noqa: E402

#: 2103's handler return router (.xdata + 0x80). 0x143463D98 is slash-prefix's
#: T-chat routing stub on 2103, not the router.
_SHARED_ROUTER_2103 = _SLASH_H2103["SHARED_ROUTER_ADDRESS"]
#: 2301's handler return router: xdata_padding 0x143419EB8 + 0x80
#: (docs/builds/2301/pins.md "local-command-router").
_SHARED_ROUTER_2301 = 0x143419F38
#: 2801's handler return router: xdata_padding 0x143D05DE4 + 0x80 =
#: 0x143D05E64 (slash_prefix_1207._H2801["SHARED_ROUTER_ADDRESS"]).
_SHARED_ROUTER_2801 = 0x143D05E64

_B2001 = {
    "SOURCE_SHA256": "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816",
    # chat chain
    "CHAT_HOOK": 0x1400793BF,
    "CHAT_ORIGINAL": bytes.fromhex("84c00f8541040000"),   # test al,al ; jne 0x140079808
    "CHAT_RESUME": 0x1400793C7,
    "EPILOGUE": 0x140079808,
    "PRINTER": 0x1403243D0,
    # damage/death
    "DAMAGE_ENTRY": 0x140300760,
    "DAMAGE_RESUME": 0x140300766,
    # client fields
    "DEATH_POS": 0x19648,
    "DEATH_REALM_LEN": 0x19658,
    "DEATH_REALM_PTR": 0x19660,
    "REALM_TAG": 0xEB50,
    "REALM_LEN": 0xEB78,
    "REALM_PTR": 0xEB70,
    "POSITION": 0x19D9C,
    "PREVIOUS": 0x19DA8,
    "VELOCITY": 0x19DB4,
    "HEALTH": 0x19DF0,
    "HURT_COOLDOWN": 0x19DF8,
    "DEAD": 0x19E58,
    "FLY_CAPABILITY": 0x1A3E9,
    "FLY_TOGGLE": 0x1A3EA,
    "STUB_ADDRESS": 0x1430DAE73,       # .rdata zero run (0x303)
    "STUB_LIMIT": 0x303,
    "DATA_ADDRESS": 0x142FBC740,       # free tail of the .rdata gradient run
    "DATA_LIMIT": 0xC0,                # ends at the tp player stub (0x142FBC800)
    # the "void" death-cause string (entry 31 of the 43-entry table 0x1427029C8)
    "CAUSE": 0x142702975,
    "CAUSE_INDEX": 31,
}
_LABELS2001 = {}


def _b2001_mov_rip(a, opcode, label):
    """Emit a rip-relative instruction whose disp32 is `label`."""
    a.emit(opcode)
    a.fixups.append((len(a.code), 4, label))
    a.code.extend(b"\x00" * 4)


def _snap(a, h):
    """Snap the record position at [rbx+DEATH_POS] into the player fields.

    rbx = client.  Writes position, previous position and velocity, adding
    +0.5 to y (the stock `/back` lift).
    """
    pos, vel = h["POSITION"], h["VELOCITY"]
    src = h["DEATH_POS"]
    # movss xmm1/xmm2/xmm3, [rbx+DEATH_POS+0/4/8]
    for offset, opcode in ((0, "f30f108b"), (4, "f30f1093"), (8, "f30f109b")):
        a.emit(opcode + struct.pack("<I", src + offset).hex())
    a.emit("b80000003f")               # mov eax, 0x3f000000 (0.5f)
    a.emit("660f6ec0")                 # movd xmm0, eax
    a.emit("f30f58d0")                 # addss xmm2, xmm0
    # position (+0) and previous position (+0xC) share the 12-byte layout
    for offset, opcode in ((0, "f30f118b"), (4, "f30f1193"), (8, "f30f119b"),
                           (0xC, "f30f118b"), (0x10, "f30f1193"),
                           (0x14, "f30f119b")):
        a.emit(opcode + struct.pack("<I", pos + offset).hex())
    a.emit("0f57c0")                   # xorps xmm0, xmm0
    a.emit("0f1183" + struct.pack("<I", vel).hex())          # movlps [rbx+vel], xmm0
    a.emit("f30f1183" + struct.pack("<I", vel + 8).hex())    # movss [rbx+vel+8], xmm0


def _print(a, h, label, length):
    a.emit("4889d9")                   # mov rcx, rbx
    a.lea("rdx", label)
    a.emit("41b8" + struct.pack("<I", length).hex())   # mov r8d, length
    a.call(h["PRINTER"])
    a.jmp("epilogue")


def _make_stub(address, h, data, data_offsets, shared_router):
    if address != h["STUB_ADDRESS"]:
        raise ValueError("back-command stub is assembled for the fixed cave address")
    labels = {}
    a = _Asm2001(address)
    a.emit("84c0")                     # test al, al
    a.jcc("85", "epilogue")            # jne epilogue (dispatcher handled it)
    a.label("table_entry")              # entry used by slash-prefix's local table
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc("82", "resume")              # jb resume
    a.emit("8b4601")                   # mov eax, [rsi+1]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d6261636b")               # cmp eax, 'back'
    a.jcc("84", "back")               # je back
    a.emit("3d6b696c6c")               # cmp eax, 'kill'
    a.jcc("84", "kill")               # je kill
    a.jmp("resume")

    # --- /back ------------------------------------------------------------- #
    a.label("back")
    a.emit("0fb606")                   # movzx eax, byte [rsi]
    a.emit("3c2e")                     # cmp al, '.'
    a.jcc("84", "back_args")          # je
    a.emit("3c2f")                     # cmp al, '/'
    a.jcc("85", "resume")             # jne resume
    a.label("back_args")
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc("84", "do_back")            # je
    a.emit("8a4605")                   # mov al, [rsi+5]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "do_back")            # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc("85", "resume")             # jne resume
    a.label("do_back")
    a.emit("488b83" + struct.pack("<I", h["DEATH_REALM_LEN"]).hex())   # mov rax, [rbx+rec.realm]
    a.emit("483dfeffffff")             # cmp rax, -2
    a.jcc("84", "no_death")           # je no_death
    a.emit("4885c0")                   # test rax, rax
    a.jcc("8e", "rec_none")           # jle rec_none
    a.emit("483d00100000")             # cmp rax, 0x1000
    a.jcc("87", "other_realm")        # ja other_realm
    a.emit("4883bb" + struct.pack("<I", h["REALM_TAG"]).hex() + "ff")  # cmp qword [rbx+realm], -1
    a.jcc("84", "other_realm")        # je other_realm
    a.emit("483b83" + struct.pack("<I", h["REALM_LEN"]).hex())         # cmp rax, [rbx+realm.len]
    a.jcc("85", "other_realm")        # jne other_realm
    a.emit("488b8b" + struct.pack("<I", h["DEATH_REALM_PTR"]).hex())   # mov rcx, [rbx+rec.ptr]
    a.emit("488b93" + struct.pack("<I", h["REALM_PTR"]).hex())         # mov rdx, [rbx+realm.ptr]
    a.label("compare")
    a.emit("448a09")                   # mov r9b, [rcx]
    a.emit("443a0a")                   # cmp r9b, [rdx]
    a.jcc("85", "other_realm")        # jne
    a.emit("48ffc1")                   # inc rcx
    a.emit("48ffc2")                   # inc rdx
    a.emit("48ffc8")                   # dec rax
    a.jcc("85", "compare")            # jne compare
    a.jmp("snap")
    a.label("rec_none")
    a.emit("4883bb" + struct.pack("<I", h["REALM_TAG"]).hex() + "ff")  # cmp qword [rbx+realm], -1
    a.jcc("85", "other_realm")        # jne other_realm
    a.label("snap")
    _snap(a, h)
    _print(a, h, "msg_ok", len(MSG_OK))
    a.label("no_death")
    _print(a, h, "msg_none", len(MSG_NONE))
    a.label("other_realm")
    _print(a, h, "msg_other", len(MSG_OTHER))

    # --- /kill ------------------------------------------------------------- #
    a.label("kill")
    a.emit("0fb606")                   # movzx eax, byte [rsi]
    a.emit("3c2e")                     # cmp al, '.'
    a.jcc("84", "kill_args")          # je
    a.emit("3c2f")                     # cmp al, '/'
    a.jcc("85", "resume")             # jne resume
    a.label("kill_args")
    a.emit("4883ff05")                 # cmp rdi, 5
    a.jcc("84", "do_kill")            # je
    a.emit("8a4605")                   # mov al, [rsi+5]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "do_kill")            # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc("85", "resume")             # jne resume
    a.label("do_kill")
    a.emit("80bb" + struct.pack("<I", h["DEAD"]).hex() + "00")   # cmp byte [rbx+dead], 0
    a.jcc("85", "epilogue")           # jne epilogue
    _b2001_mov_rip(a, "488925", "save_rsp")          # mov [rip+save_rsp], rsp
    _b2001_mov_rip(a, "48891d", "save_client")       # mov [rip+save_client], rbx
    a.emit("8a83" + struct.pack("<I", h["FLY_CAPABILITY"]).hex())  # mov al, [rbx+fly1]
    _b2001_mov_rip(a, "8805", "save_fly1")           # mov [rip+save_fly1], al
    a.emit("8a83" + struct.pack("<I", h["FLY_TOGGLE"]).hex())      # mov al, [rbx+fly2]
    _b2001_mov_rip(a, "8805", "save_fly2")           # mov [rip+save_fly2], al
    a.emit("c683" + struct.pack("<I", h["FLY_CAPABILITY"]).hex() + "00")  # mov byte [..], 0
    a.emit("c683" + struct.pack("<I", h["FLY_TOGGLE"]).hex() + "00")
    a.emit("c783" + struct.pack("<I", h["HURT_COOLDOWN"]).hex() + "00000000")
    a.emit("4883e4f0")                 # and rsp, -16
    a.emit("4883ec50")                 # sub rsp, 0x50
    # 0x140300766 expects the three entry pushes (r15, r14, r13) done.
    a.emit("4c892c24")                 # mov [rsp], r13
    a.emit("4c89742408")               # mov [rsp+8], r14
    a.emit("4c897c2410")               # mov [rsp+0x10], r15
    a.emit("488d05")                  # lea rax, [rip+kill_return]
    a.fixups.append((len(a.code), 4, "kill_return"))
    a.code.extend(b"\x00" * 4)
    a.emit("4889442418")               # mov [rsp+0x18], rax
    for slot in (0x20, 0x28, 0x30, 0x38):
        a.emit("48c74424" + format(slot, "02x") + "00000000")   # mov qword [rsp+slot], 0
    a.emit("48c7442440" + struct.pack("<I", 4).hex())           # cause length
    a.emit("48c7442448" + struct.pack("<I", h["CAUSE_INDEX"]).hex())  # cause kind
    a.lea("r8", "zero_vec")
    a.lea("r9", "cause_abs")
    a.emit("4889d9")                   # mov rcx, rbx
    a.emit("8b93" + struct.pack("<I", h["HEALTH"]).hex())       # mov edx, [rbx+health]
    a.emit("81c2e8030000")             # add edx, 1000
    a.emit("e9" + struct.pack("<i", h["DAMAGE_RESUME"] - (address + len(a.code) + 5)).hex())
    a.label("kill_return")
    _b2001_mov_rip(a, "488b25", "save_rsp")          # mov rsp, [rip+save_rsp]
    _b2001_mov_rip(a, "488b1d", "save_client")       # mov rbx, [rip+save_client]
    _b2001_mov_rip(a, "8a0d", "save_fly1")           # mov cl, [rip+save_fly1]
    a.emit("888b" + struct.pack("<I", h["FLY_CAPABILITY"]).hex())  # mov [rbx+fly1], cl
    _b2001_mov_rip(a, "8a0d", "save_fly2")           # mov cl, [rip+save_fly2]
    a.emit("888b" + struct.pack("<I", h["FLY_TOGGLE"]).hex())      # mov [rbx+fly2], cl
    a.jmp("epilogue")

    # --- shared exits ------------------------------------------------------- #
    a.label("resume")
    a.jmp("resume_abs")
    a.label("epilogue")
    a.jmp("shared_router")
    labels.update(a.labels)
    return a.finish({"resume_abs": h["CHAT_RESUME"],
                     "epilogue_abs": h["EPILOGUE"],
                     "cause_abs": h["CAUSE"],
                     "zero_vec": h["DATA_ADDRESS"],
                     "shared_router": shared_router,
                     "save_rsp": h["DATA_ADDRESS"] + data_offsets["save_rsp"],
                     "save_client": h["DATA_ADDRESS"] + data_offsets["save_client"],
                     "save_fly1": h["DATA_ADDRESS"] + data_offsets["save_fly1"],
                     "save_fly2": h["DATA_ADDRESS"] + data_offsets["save_fly2"],
                     "msg_ok": h["DATA_ADDRESS"] + data_offsets["msg_ok"],
                     "msg_none": h["DATA_ADDRESS"] + data_offsets["msg_none"],
                     "msg_other": h["DATA_ADDRESS"] + data_offsets["msg_other"]}), data, labels


def _make_data_2001():
    out = bytearray()
    offsets = {}

    def place(name, payload, align=8):
        while (len(out) + 0) % align:
            out.append(0)
        offsets[name] = len(out)
        out.extend(payload)

    place("zero_vec", b"\x00" * 0x20, align=16)
    place("save_rsp", b"\x00" * 8)
    place("save_client", b"\x00" * 8)
    place("save_fly1", b"\x00", align=1)
    place("save_fly2", b"\x00", align=1)
    place("msg_ok", MSG_OK)
    place("msg_none", MSG_NONE)
    place("msg_other", MSG_OTHER)
    return bytes(out), offsets


_DATA2001, _DATA2001_OFFSETS = _make_data_2001()


def _make_stub_2001(address):
    code, data, labels = _make_stub(address, _B2001, _DATA2001, _DATA2001_OFFSETS,
                                    _SHARED_ROUTER)
    _LABELS2001.update(labels)
    return code, data


_make_stub_2001(_B2001["STUB_ADDRESS"])
_B2001["TABLE_ENTRY"] = _B2001["STUB_ADDRESS"] + _LABELS2001["table_entry"]


def _make_hook_jump_2001():
    return (relative(b"\xe9", _B2001["CHAT_HOOK"], _B2001["STUB_ADDRESS"])
            + b"\x90" * (len(_B2001["CHAT_ORIGINAL"]) - 5))


# --------------------------------------------------------------------------- #
# build 2103
#
# The chat chain kept its shape (chat-submit 0x1400788F0; the dispatcher call
# 0x14007899A; the dispatcher result hook 0x14007899F; epilogue 0x140078DE8).
# The back/kill client fields all moved by the deltas the damage pseudocode
# shows: player block -0x60, realm Option -0x3D0, DeathOrigin record -0x60.
# The "void" death cause is still index 31 of the same 16-byte &str table
# (now at 0x142786F28, string at 0x142786ED5).
# --------------------------------------------------------------------------- #
_2103_SHA256 = "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada"

_B2103 = {
    "SOURCE_SHA256": _2103_SHA256,
    # chat chain
    "CHAT_HOOK": 0x14007899F,
    "CHAT_ORIGINAL": bytes.fromhex("84c00f8541040000"),   # test al,al ; jne epilogue
    "CHAT_RESUME": 0x1400789A7,
    "EPILOGUE": 0x140078DE8,
    "PRINTER": 0x14032BDB0,
    # damage/death
    "DAMAGE_ENTRY": 0x1403079B0,
    "DAMAGE_RESUME": 0x1403079B6,
    # client fields
    "DEATH_POS": 0x195E8,
    "DEATH_REALM_LEN": 0x195F8,
    "DEATH_REALM_PTR": 0x19600,
    "REALM_TAG": 0xE780,
    "REALM_LEN": 0xE7A8,
    "REALM_PTR": 0xE7A0,
    "POSITION": 0x19D3C,
    "PREVIOUS": 0x19D48,
    "VELOCITY": 0x19D54,
    "HEALTH": 0x19D90,
    "HURT_COOLDOWN": 0x19D98,
    "DEAD": 0x19DF8,
    "FLY_CAPABILITY": 0x1A389,
    "FLY_TOGGLE": 0x1A38A,
    "STUB_ADDRESS": 0x14313FD33,       # .rdata zero run (0x303)
    "STUB_LIMIT": 0x303,
    "DATA_ADDRESS": 0x1430216C0,       # 16-aligned: the 2001 data offsets hold
    "DATA_LIMIT": 0xC0,
    "CAUSE": 0x142786ED5,              # "void", index 31 of the table at 0x142786F28
    "CAUSE_INDEX": 31,
}
_LABELS2103 = {}
#: The data block is address-independent and its base is 16-aligned on 2103,
#: so the 2001 offsets (and bytes) are reused verbatim.
_DATA2103, _DATA2103_OFFSETS = _DATA2001, _DATA2001_OFFSETS


def _make_stub_2103(address):
    code, data, labels = _make_stub(address, _B2103, _DATA2103, _DATA2103_OFFSETS,
                                    _SHARED_ROUTER_2103)   # shared handler router
    _LABELS2103.update(labels)
    return code, data


_make_stub_2103(_B2103["STUB_ADDRESS"])
_B2103["TABLE_ENTRY"] = _B2103["STUB_ADDRESS"] + _LABELS2103["table_entry"]


def _make_hook_jump_2103():
    return (relative(b"\xe9", _B2103["CHAT_HOOK"], _B2103["STUB_ADDRESS"])
            + b"\x90" * (len(_B2103["CHAT_ORIGINAL"]) - 5))


# --------------------------------------------------------------------------- #
# build 2301
#
# Same chat chain shape, shifted +0x580 (hook 0x140078F1F, resume
# 0x140078F27, epilogue 0x140079368).  The death record and the realm key
# were re-derived from the 2301 damage function (0x140306950):
#   DeathOrigin record 0x197A0 (position +0, realm len +0x10, realm ptr +0x18)
#   current realm Option 0x29E0 (tag), key pointer 0x2A00, key length 0x2A08
#   player block 0x19EF4/0x19F00/0x19F0C (position/previous/velocity),
#   health 0x19F48, hurt cooldown 0x19F50, dead 0x19FB0, fly 0x1A541/0x1A542.
# The "void" death cause is still index 31 of the same &str table.
# --------------------------------------------------------------------------- #
_2301_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"

_B2301 = {
    "SOURCE_SHA256": _2301_SHA256,
    # chat chain
    "CHAT_HOOK": 0x140078F1F,
    "CHAT_ORIGINAL": bytes.fromhex("84c00f8541040000"),   # test al,al ; jne epilogue
    "CHAT_RESUME": 0x140078F27,
    "EPILOGUE": 0x140079368,
    "PRINTER": 0x14032B0A0,
    # damage/death
    "DAMAGE_ENTRY": 0x140306950,
    "DAMAGE_RESUME": 0x140306956,
    # client fields
    "DEATH_POS": 0x197A0,
    "DEATH_REALM_LEN": 0x197B0,
    "DEATH_REALM_PTR": 0x197B8,
    "REALM_TAG": 0x29E0,
    "REALM_LEN": 0x2A08,
    "REALM_PTR": 0x2A00,
    "POSITION": 0x19EF4,
    "PREVIOUS": 0x19F00,
    "VELOCITY": 0x19F0C,
    "HEALTH": 0x19F48,
    "HURT_COOLDOWN": 0x19F50,
    "DEAD": 0x19FB0,
    "FLY_CAPABILITY": 0x1A541,
    "FLY_TOGGLE": 0x1A542,
    "STUB_ADDRESS": 0x143127703,       # .rdata zero run (0x303)
    "STUB_LIMIT": 0x303,
    "DATA_ADDRESS": 0x143007700,       # 16-aligned: the 2001 data offsets hold
    "DATA_LIMIT": 0xC0,
    "CAUSE": 0x142DEEF0D,              # "void", index 31 of the table at 0x142DEEF60
    "CAUSE_INDEX": 31,
}
_LABELS2301 = {}
#: The data block is address-independent and its base is 16-aligned on 2301,
#: so the 2001 offsets (and bytes) are reused verbatim.
_DATA2301, _DATA2301_OFFSETS = _DATA2001, _DATA2001_OFFSETS


def _make_stub_2301(address):
    code, data, labels = _make_stub(address, _B2301, _DATA2301, _DATA2301_OFFSETS,
                                    _SHARED_ROUTER_2301)   # shared handler router
    _LABELS2301.update(labels)
    return code, data


_make_stub_2301(_B2301["STUB_ADDRESS"])
_B2301["TABLE_ENTRY"] = _B2301["STUB_ADDRESS"] + _LABELS2301["table_entry"]


def _make_hook_jump_2301():
    return (relative(b"\xe9", _B2301["CHAT_HOOK"], _B2301["STUB_ADDRESS"])
            + b"\x90" * (len(_B2301["CHAT_ORIGINAL"]) - 5))


# --------------------------------------------------------------------------- #
# build 2801
# --------------------------------------------------------------------------- #
#
# The chat-submit function is 0x14008A310 (2301 0x140078E70 + 0x114A0): the
# hook is 0x14008A3BF (`test al,al; jne 0x14008A808`), resume 0x14008A3C7,
# epilogue 0x14008A808, printer 0x1403C5F60.  The 2801 chat function keeps the
# client in rbx (`mov rbx,rcx` at 0x14008A384) and never writes [rsp+0x70]
# before the hooks; the shared 2001+ stub template reads rbx as the client.
#
# The damage/death function is 0x1403AA330 (2301 0x140306950), entered past
# its three entry pushes at 0x1403AA336 (same 0x40/0x48 kill-arg frame).
# Offsets from the 2801 damage function 0x1403AA330, the DeathOrigin writer
# 0x1400520E0 (_re/decompiled/zword/2801/death_origin_2801.c) and the 2801
# read path at 0x140103BCC..0x140103C1D / 0x140103F71:
#   DeathOrigin realm String 0x10090 (first word / ptr 0x10098; stock reader
#   compares its third word 0x100A0 and ptr 0x10098), position 0x100B8
#   (y +4, z +0x100C0), floats 0x100C4/0x100C8, byte 0x100CC;
#   current realm Option 0xFD00 (tag), key pointer 0xFD20, key length 0xFD28;
#   player block 0x1BC50/0x1BC5C/0x1BC68 (position/previous/velocity),
#   health 0x1BCAC, hurt cooldown 0x1BCB4, dead 0x1BD14, fly
#   0x1C299/0x1C29A.  The "void" death cause is index 31 of the 16-byte &str
#   table 0x142EBDFC0 (string 0x142EBDE7D, length 4).
_2801_SHA256 = "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2"

_B2801 = {
    "SOURCE_SHA256": _2801_SHA256,
    # chat chain
    "CHAT_HOOK": 0x14008A3BF,
    "CHAT_ORIGINAL": bytes.fromhex("84c00f8541040000"),   # test al,al ; jne 0x14008A808
    "CHAT_RESUME": 0x14008A3C7,
    "EPILOGUE": 0x14008A808,
    "PRINTER": 0x1403C5F60,
    # damage/death
    "DAMAGE_ENTRY": 0x1403AA330,
    "DAMAGE_RESUME": 0x1403AA336,
    # client fields
    "DEATH_POS": 0x100B8,
    "DEATH_REALM_LEN": 0x10090,
    "DEATH_REALM_PTR": 0x10098,
    "REALM_TAG": 0xFD00,
    "REALM_LEN": 0xFD28,
    "REALM_PTR": 0xFD20,
    "POSITION": 0x1BC50,
    "PREVIOUS": 0x1BC5C,
    "VELOCITY": 0x1BC68,
    "HEALTH": 0x1BCAC,
    "HURT_COOLDOWN": 0x1BCB4,
    "DEAD": 0x1BD14,
    "FLY_CAPABILITY": 0x1C299,
    "FLY_TOGGLE": 0x1C29A,
    "STUB_ADDRESS": 0x1439B4573,       # rdata_back_stub (caves.py)
    "STUB_LIMIT": 0x303,
    "DATA_ADDRESS": 0x143895E00,       # rdata_back_data (caves.py, 16-aligned)
    "DATA_LIMIT": 0xC0,
    "CAUSE": 0x142EBDE7D,              # "void", index 31 of the table at 0x142EBDFC0
    "CAUSE_INDEX": 31,
}
_LABELS2801 = {}
#: The data block is address-independent and its base is 16-aligned on 2801
#: (0x143895E00), so the 2001 offsets (and bytes) are reused verbatim.
_DATA2801, _DATA2801_OFFSETS = _DATA2001, _DATA2001_OFFSETS


def _make_stub_2801(address):
    code, data, labels = _make_stub(address, _B2801, _DATA2801, _DATA2801_OFFSETS,
                                     _SHARED_ROUTER_2801)   # shared handler router
    _LABELS2801.update(labels)
    return code, data


_make_stub_2801(_B2801["STUB_ADDRESS"])
_B2801["TABLE_ENTRY"] = _B2801["STUB_ADDRESS"] + _LABELS2801["table_entry"]


def _make_hook_jump_2801():
    return (relative(b"\xe9", _B2801["CHAT_HOOK"], _B2801["STUB_ADDRESS"])
            + b"\x90" * (len(_B2801["CHAT_ORIGINAL"]) - 5))


BUILDS = {
    "2001": {
        "SOURCE_SHA256": _B2001["SOURCE_SHA256"],
        "CHAT_HOOK": _B2001["CHAT_HOOK"],
        "CHAT_ORIGINAL": _B2001["CHAT_ORIGINAL"],
        "CHAT_RESUME": _B2001["CHAT_RESUME"],
        "EPILOGUE": _B2001["EPILOGUE"],
        "PRINTER": _B2001["PRINTER"],
        "DAMAGE_RESUME": _B2001["DAMAGE_RESUME"],
        "DEATH_POS": _B2001["DEATH_POS"],
        "DEATH_REALM_LEN": _B2001["DEATH_REALM_LEN"],
        "DEATH_REALM_PTR": _B2001["DEATH_REALM_PTR"],
        "REALM_TAG": _B2001["REALM_TAG"],
        "REALM_LEN": _B2001["REALM_LEN"],
        "REALM_PTR": _B2001["REALM_PTR"],
        "POSITION": _B2001["POSITION"],
        "PREVIOUS": _B2001["PREVIOUS"],
        "VELOCITY": _B2001["VELOCITY"],
        "HEALTH": _B2001["HEALTH"],
        "HURT_COOLDOWN": _B2001["HURT_COOLDOWN"],
        "DEAD": _B2001["DEAD"],
        "FLY_CAPABILITY": _B2001["FLY_CAPABILITY"],
        "FLY_TOGGLE": _B2001["FLY_TOGGLE"],
        "STUB_ADDRESS": _B2001["STUB_ADDRESS"],
        "STUB_LIMIT": _B2001["STUB_LIMIT"],
        "DATA_ADDRESS": _B2001["DATA_ADDRESS"],
        "DATA_LIMIT": _B2001["DATA_LIMIT"],
        "TABLE_ENTRY": _B2001["TABLE_ENTRY"],
        # Claimed in slash-prefix's pre-dispatch local-command table.  The
        # dispatcher consumes dot commands (returns "handled"), so the
        # post-dispatch chat hook at 0x1400793BF never sees them.
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["back"], b"back", _B2001["TABLE_ENTRY"]),
            (_SLASH_LOCAL_ROWS["kill"], b"kill", _B2001["TABLE_ENTRY"]),
        ),
        "make_stub": _make_stub_2001,
        "make_data": _make_data_2001,
        "make_hook_jump": _make_hook_jump_2001,
    },
    "2103": {
        "SOURCE_SHA256": _B2103["SOURCE_SHA256"],
        "CHAT_HOOK": _B2103["CHAT_HOOK"],
        "CHAT_ORIGINAL": _B2103["CHAT_ORIGINAL"],
        "CHAT_RESUME": _B2103["CHAT_RESUME"],
        "EPILOGUE": _B2103["EPILOGUE"],
        "PRINTER": _B2103["PRINTER"],
        "DAMAGE_RESUME": _B2103["DAMAGE_RESUME"],
        "DEATH_POS": _B2103["DEATH_POS"],
        "DEATH_REALM_LEN": _B2103["DEATH_REALM_LEN"],
        "DEATH_REALM_PTR": _B2103["DEATH_REALM_PTR"],
        "REALM_TAG": _B2103["REALM_TAG"],
        "REALM_LEN": _B2103["REALM_LEN"],
        "REALM_PTR": _B2103["REALM_PTR"],
        "POSITION": _B2103["POSITION"],
        "PREVIOUS": _B2103["PREVIOUS"],
        "VELOCITY": _B2103["VELOCITY"],
        "HEALTH": _B2103["HEALTH"],
        "HURT_COOLDOWN": _B2103["HURT_COOLDOWN"],
        "DEAD": _B2103["DEAD"],
        "FLY_CAPABILITY": _B2103["FLY_CAPABILITY"],
        "FLY_TOGGLE": _B2103["FLY_TOGGLE"],
        "STUB_ADDRESS": _B2103["STUB_ADDRESS"],
        "STUB_LIMIT": _B2103["STUB_LIMIT"],
        "DATA_ADDRESS": _B2103["DATA_ADDRESS"],
        "DATA_LIMIT": _B2103["DATA_LIMIT"],
        "TABLE_ENTRY": _B2103["TABLE_ENTRY"],
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["back"], b"back", _B2103["TABLE_ENTRY"], 0x142EC53AC),
            (_SLASH_LOCAL_ROWS["kill"], b"kill", _B2103["TABLE_ENTRY"], 0x142EC53AC),
        ),
        "make_stub": _make_stub_2103,
        "make_data": _make_data_2001,
        "make_hook_jump": _make_hook_jump_2103,
    },
    "2301": {
        "SOURCE_SHA256": _B2301["SOURCE_SHA256"],
        "CHAT_HOOK": _B2301["CHAT_HOOK"],
        "CHAT_ORIGINAL": _B2301["CHAT_ORIGINAL"],
        "CHAT_RESUME": _B2301["CHAT_RESUME"],
        "EPILOGUE": _B2301["EPILOGUE"],
        "PRINTER": _B2301["PRINTER"],
        "DAMAGE_RESUME": _B2301["DAMAGE_RESUME"],
        "DEATH_POS": _B2301["DEATH_POS"],
        "DEATH_REALM_LEN": _B2301["DEATH_REALM_LEN"],
        "DEATH_REALM_PTR": _B2301["DEATH_REALM_PTR"],
        "REALM_TAG": _B2301["REALM_TAG"],
        "REALM_LEN": _B2301["REALM_LEN"],
        "REALM_PTR": _B2301["REALM_PTR"],
        "POSITION": _B2301["POSITION"],
        "PREVIOUS": _B2301["PREVIOUS"],
        "VELOCITY": _B2301["VELOCITY"],
        "HEALTH": _B2301["HEALTH"],
        "HURT_COOLDOWN": _B2301["HURT_COOLDOWN"],
        "DEAD": _B2301["DEAD"],
        "FLY_CAPABILITY": _B2301["FLY_CAPABILITY"],
        "FLY_TOGGLE": _B2301["FLY_TOGGLE"],
        "STUB_ADDRESS": _B2301["STUB_ADDRESS"],
        "STUB_LIMIT": _B2301["STUB_LIMIT"],
        "DATA_ADDRESS": _B2301["DATA_ADDRESS"],
        "DATA_LIMIT": _B2301["DATA_LIMIT"],
        "TABLE_ENTRY": _B2301["TABLE_ENTRY"],
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["back"], b"back", _B2301["TABLE_ENTRY"], 0x142E392B4),
            (_SLASH_LOCAL_ROWS["kill"], b"kill", _B2301["TABLE_ENTRY"], 0x142E392B4),
        ),
        "make_stub": _make_stub_2301,
        "make_data": _make_data_2001,
        "make_hook_jump": _make_hook_jump_2301,
    },
    "2801": {
        "SOURCE_SHA256": _B2801["SOURCE_SHA256"],
        "CHAT_HOOK": _B2801["CHAT_HOOK"],
        "CHAT_ORIGINAL": _B2801["CHAT_ORIGINAL"],
        "CHAT_RESUME": _B2801["CHAT_RESUME"],
        "EPILOGUE": _B2801["EPILOGUE"],
        "PRINTER": _B2801["PRINTER"],
        "DAMAGE_RESUME": _B2801["DAMAGE_RESUME"],
        "DEATH_POS": _B2801["DEATH_POS"],
        "DEATH_REALM_LEN": _B2801["DEATH_REALM_LEN"],
        "DEATH_REALM_PTR": _B2801["DEATH_REALM_PTR"],
        "REALM_TAG": _B2801["REALM_TAG"],
        "REALM_LEN": _B2801["REALM_LEN"],
        "REALM_PTR": _B2801["REALM_PTR"],
        "POSITION": _B2801["POSITION"],
        "PREVIOUS": _B2801["PREVIOUS"],
        "VELOCITY": _B2801["VELOCITY"],
        "HEALTH": _B2801["HEALTH"],
        "HURT_COOLDOWN": _B2801["HURT_COOLDOWN"],
        "DEAD": _B2801["DEAD"],
        "FLY_CAPABILITY": _B2801["FLY_CAPABILITY"],
        "FLY_TOGGLE": _B2801["FLY_TOGGLE"],
        "STUB_ADDRESS": _B2801["STUB_ADDRESS"],
        "STUB_LIMIT": _B2801["STUB_LIMIT"],
        "DATA_ADDRESS": _B2801["DATA_ADDRESS"],
        "DATA_LIMIT": _B2801["DATA_LIMIT"],
        "TABLE_ENTRY": _B2801["TABLE_ENTRY"],
        "LOCAL_ROWS": (
            (_SLASH_LOCAL_ROWS["back"], b"back", _B2801["TABLE_ENTRY"], 0x14372DE5C),
            (_SLASH_LOCAL_ROWS["kill"], b"kill", _B2801["TABLE_ENTRY"], 0x14372DE5C),
        ),
        "make_stub": _make_stub_2801,
        "make_data": _make_data_2001,
        "make_hook_jump": _make_hook_jump_2801,
    },
}
