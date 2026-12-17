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


def make_stub(address=STUB_ADDRESS):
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
