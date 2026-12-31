"""Make a separate 2026121602 client where `.tp x y z` and `/tp x y z` teleport locally.

Hooks the connected chat-submit path at 0x14003FB60, before the client either
dispatches slash text or builds plain chat, and calls the client's existing
coordinate-teleport routine 0x14006F1C0 with the three parsed arguments. The
routine accepts `~`/`^` relative coordinates and applies the client's own
bounds/flooring. Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
HOOK = 0x14003FB60
CONNECTED = 0x14003FB6D
OFFLINE = 0x140041696
TELEPORT = 0x14006F1C0
DONE = 0x140046DB7
ORIGINAL = bytes.fromhex("83b828830000ff0f84291b0000")
STUB_ADDRESS = 0x142B8E800  # mapped zero tail of .reloc (memory mode)
STUB = bytes.fromhex("83b828830000ff0f84892e4bfd4885ff0f8457134bfd41803f2e740a41803f2f0f8547134bfd4883ff050f823d134bfd418a4f0180c92080f9740f852d134bfd418a4f0280c92080f9700f851d134bfd418a4f0380f920740980f9090f850b134bfd4883ec504d8d47034d8d0c3f4531d24d39c8737d418a0880f920740580f909750549ffc0ebe94d89c349ffc04d39c8730d418a0880f920740580f90975eb4c89c14c29d94c89d248c1e2044c895c142048894c142841ffc24183fa0372b14d39c87312418a0880f920740580f909752149ffc0ebe94889c1488d54242041b803000000e8d6084efd4883c450e9c4844bfd4883c450e971124bfd")


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


# --------------------------------------------------------------------------- #
# build 2001: the chat chain was refactored; the hook sits on
# 0x1400793A2 (test rdx,rdx; je) where rax = text, rdx = length and
# rbx = client.  Evidence: .opencode-findings/2001-commands-anchors.md.
# --------------------------------------------------------------------------- #
from .slash_prefix_1207 import _Asm  # noqa: E402  (shared command-family emitter)

_TP2001 = {
    "HOOK": 0x1400793A2,
    "ORIGINAL": bytes.fromhex("4885d20f845d040000"),   # test rdx,rdx ; je 0x140079808
    "STUB_ADDRESS": 0x1433F6800,                      # .reloc mapped tail + 0
    "TELEPORT": 0x14007C050,
    "EPILOGUE": 0x140079808,
    "FALL": 0x1400793AB,
}


def _make_stub(h):
    """Parse `.tp x y z` / `/tp x y z` and call the client's teleport routine."""
    at = h["STUB_ADDRESS"]
    a = _Asm(at)
    a.emit("50")                       # push rax (text)
    a.emit("52")                       # push rdx (len)
    a.emit("4883fa05")                 # cmp rdx, 5
    a.jcc("82", "fall")                # jb fall
    a.emit("4989c2")                   # mov r10, rax
    a.emit("4989d3")                   # mov r11, rdx
    a.emit("418b02")                   # mov eax, [r10]
    a.emit("0d20202020")               # or eax, 0x20202020
    a.emit("3d2e747020")               # cmp eax, '.tp '
    a.jcc("84", "prefix")              # je
    a.emit("3d2f747020")               # cmp eax, '/tp '
    a.jcc("85", "fall")                # jne fall
    a.label("prefix")
    a.emit("4983c204")                 # add r10, 4
    a.emit("4983eb04")                 # sub r11, 4
    a.emit("4883ec40")                 # sub rsp, 0x40
    a.emit("4989e0")                   # mov r8, rsp
    a.emit("4531c9")                   # xor r9d, r9d
    a.label("skip_ws")
    a.emit("4d85db")                   # test r11, r11
    a.jcc("84", "fall_clean")          # jz
    a.emit("418a02")                   # mov al, [r10]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "adv")                 # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc("84", "adv")                 # je
    a.jmp("token")
    a.label("adv")
    a.emit("49ffc2")                   # inc r10
    a.emit("49ffcb")                   # dec r11
    a.jmp("skip_ws")
    a.label("token")
    a.emit("4d8910")                   # mov [r8], r10
    a.emit("31c9")                     # xor ecx, ecx
    a.label("scan")
    a.emit("4d85db")                   # test r11, r11
    a.jcc("84", "end_token")           # jz
    a.emit("418a02")                   # mov al, [r10]
    a.emit("3c20")                     # cmp al, ' '
    a.jcc("84", "end_token")           # je
    a.emit("3c09")                     # cmp al, 9
    a.jcc("84", "end_token")           # je
    a.emit("49ffc2")                   # inc r10
    a.emit("49ffcb")                   # dec r11
    a.emit("48ffc1")                   # inc rcx
    a.jmp("scan")
    a.label("end_token")
    a.emit("49894808")                 # mov [r8+8], rcx
    a.emit("4983c010")                 # add r8, 0x10
    a.emit("41ffc1")                   # inc r9d
    a.emit("4183f903")                 # cmp r9d, 3
    a.jcc("84", "have3")               # je
    a.jmp("skip_ws")
    a.label("have3")
    a.emit("4889d9")                   # mov rcx, rbx
    a.emit("4889e2")                   # mov rdx, rsp
    a.emit("41b803000000")             # mov r8d, 3
    a.call(h["TELEPORT"])
    a.emit("4883c440")                 # add rsp, 0x40
    a.emit("5a")                       # pop rdx
    a.emit("58")                       # pop rax
    a.jmp("epilogue")
    a.label("fall_clean")
    a.emit("4883c440")                 # add rsp, 0x40
    a.label("fall")
    a.emit("5a")                       # pop rdx
    a.emit("58")                       # pop rax
    a.emit("4885d2")                   # test rdx, rdx
    a.jcc("84", "epilogue")            # je
    a.jmp("fall_abs")
    a.label("epilogue")
    a.jmp("epilogue_abs")
    return a.finish({"fall_abs": h["FALL"], "epilogue_abs": h["EPILOGUE"]})


_TP2001_STUB = _make_stub(_TP2001)

# 2103: chat-submit 0x1400788F0, hook 0x140078982 (`test rdx,rdx; je`), the
# teleport routine 0x14007B640 (same 394-line body as 2001's 0x14007C050),
# fall 0x14007898B, epilogue 0x140078DE8, stub at reloc_tail + 0.
_TP2103 = {
    "HOOK": 0x140078982,
    "ORIGINAL": bytes.fromhex("4885d20f845d040000"),   # test rdx,rdx ; je 0x140078de8
    "STUB_ADDRESS": 0x143463A00,                      # .reloc mapped tail + 0
    "TELEPORT": 0x14007B640,
    "EPILOGUE": 0x140078DE8,
    "FALL": 0x14007898B,
}
_TP2103_STUB = _make_stub(_TP2103)

# 2301: the same chat-submit chain shifted +0x580 (hook 0x140078F02, fall
# 0x140078F0B, epilogue 0x140079368); the teleport routine is 0x14007BBC0
# (identical prologue) and the stub starts the .reloc mapped tail.
_TP2301 = {
    "HOOK": 0x140078F02,
    "ORIGINAL": bytes.fromhex("4885d20f845d040000"),   # test rdx,rdx ; je 0x140079368
    "STUB_ADDRESS": 0x14344AC00,                      # .reloc mapped tail + 0
    "TELEPORT": 0x14007BBC0,
    "EPILOGUE": 0x140079368,
    "FALL": 0x140078F0B,
}
_TP2301_STUB = _make_stub(_TP2301)

# 2801: chat-submit 0x14008A310 (2301 0x140078E70 + 0x114A0); hook
# 0x14008A3A2 (`test rdx,rdx; je 0x14008A808`), fall 0x14008A3AB, epilogue
# 0x14008A808; teleport routine 0x14008D080 (2301 0x14007BBC0); stub at the
# .reloc mapped tail + 0 (caves.py reloc_tail; slash-prefix's helper starts at
# +0xEC, exactly where the 0xEC-byte stub ends).
_TP2801 = {
    "HOOK": 0x14008A3A2,
    "ORIGINAL": bytes.fromhex("4885d20f845d040000"),   # test rdx,rdx ; je 0x14008a808
    "STUB_ADDRESS": 0x143D3B800,                      # .reloc mapped tail + 0
    "TELEPORT": 0x14008D080,
    "EPILOGUE": 0x14008A808,
    "FALL": 0x14008A3AB,
}
_TP2801_STUB = _make_stub(_TP2801)

BUILDS = {
    "2001": {
        "SOURCE_SHA256": "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816",
        "HOOK": _TP2001["HOOK"],
        "ORIGINAL": _TP2001["ORIGINAL"],
        "STUB_ADDRESS": _TP2001["STUB_ADDRESS"],
        "STUB": _TP2001_STUB,
    },
    "2103": {
        "SOURCE_SHA256": "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
        "HOOK": _TP2103["HOOK"],
        "ORIGINAL": _TP2103["ORIGINAL"],
        "STUB_ADDRESS": _TP2103["STUB_ADDRESS"],
        "STUB": _TP2103_STUB,
    },
    "2301": {
        "SOURCE_SHA256": "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
        "HOOK": _TP2301["HOOK"],
        "ORIGINAL": _TP2301["ORIGINAL"],
        "STUB_ADDRESS": _TP2301["STUB_ADDRESS"],
        "STUB": _TP2301_STUB,
    },
    "2801": {
        "SOURCE_SHA256": "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
        "HOOK": _TP2801["HOOK"],
        "ORIGINAL": _TP2801["ORIGINAL"],
        "STUB_ADDRESS": _TP2801["STUB_ADDRESS"],
        "STUB": _TP2801_STUB,
    },
}


def make_stub(address=STUB_ADDRESS):
    if address == _TP2001["STUB_ADDRESS"]:
        return _TP2001_STUB
    if address == _TP2103["STUB_ADDRESS"]:
        return _TP2103_STUB
    if address == _TP2301["STUB_ADDRESS"]:
        return _TP2301_STUB
    if address == _TP2801["STUB_ADDRESS"]:
        return _TP2801_STUB
    if address != STUB_ADDRESS:
        raise ValueError("tp-command stub is assembled for the fixed .reloc tail address")
    return STUB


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
    if tail_va != STUB_ADDRESS:
        raise ValueError("unexpected mapped tail address")
    stub = make_stub(tail_va)
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    offset = reloc.PointerToRawData + reloc.SizeOfRawData
    result = bytearray(source)
    if len(result) < offset + len(stub):
        result.extend(bytes(offset + len(stub) - len(result)))
    result[offset:offset + len(stub)] = stub
    result[hook:hook + len(ORIGINAL)] = relative(b"\xe9", HOOK, tail_va) + b"\x90" * (len(ORIGINAL) - 5)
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
