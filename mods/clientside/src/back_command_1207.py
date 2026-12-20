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
Exact 2026121602 build only (SHA-256 ddda...23bd).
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
