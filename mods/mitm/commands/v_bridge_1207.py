"""Make a separate experimental 1207 client with a /v proxy trigger.

Never modifies the source executable or overwrites an output file. The trigger
is encoded as an experimental reserved ping nonce, which the opted-in proxy
recognizes. The 1207 event-to-wire mapping has not been verified in a real
client. This does not bypass server authorization. See docs/PROXY.md.
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

TRIGGER_NONCE = 0x504256414E495348

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x14006880A
CONNECTED = 0x140068817
OFFLINE = 0x140069E7E
SEND = 0x1411A1A70
DONE = 0x1400704D7
ORIGINAL = bytes.fromhex("83 be c8 39 00 00 ff 0f 84 67 16 00 00")


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address):
    code = bytearray()

    def emit(value):
        code.extend(value)

    def branch(opcode, target):
        emit(relative(opcode, address + len(code), target))

    # Preserve the original offline branch. In the connected branch r15 is
    # client+0x680, rax/rdx are the trimmed text pointer/length.
    emit(bytes.fromhex("83 be c8 39 00 00 ff"))
    branch(b"\x0f\x84", OFFLINE)
    emit(bytes.fromhex("48 83 fa 02"))                 # cmp rdx, 2
    branch(b"\x0f\x85", CONNECTED)
    emit(bytes.fromhex("0f b7 08 81 c9 00 20 00 00"))  # lowercase second ASCII byte
    emit(bytes.fromhex("81 f9 2f 76 00 00"))           # cmp ecx, '/v'
    branch(b"\x0f\x85", CONNECTED)
    emit(bytes.fromhex("48 c7 84 24 80 00 00 00 48 00 00 00"))
    emit(b"\x49\xb8" + struct.pack("<Q", TRIGGER_NONCE))  # mov r8, nonce
    emit(bytes.fromhex("4c 89 84 24 88 00 00 00"))
    emit(bytes.fromhex("48 8d 94 24 80 00 00 00 4c 89 f9"))
    branch(b"\xe8", SEND)                              # submit suspected ping variant 0x48
    branch(b"\xe9", DONE)                              # original dispatcher epilogue
    return bytes(code)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    # Keep the /v stub in the .reloc padding: tp-command uses the .text
    # padding, slash-prefix uses .pdata for its spawn/hub helper, and all
    # packages must be combinable in one patched client.
    reloc = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".reloc"), None)
    if reloc is None:
        raise ValueError("reloc section not found")
    old_size = reloc.Misc_VirtualSize
    spare = reloc.SizeOfRawData - old_size
    stub_address = IMAGE_BASE + reloc.VirtualAddress + old_size
    stub = make_stub(stub_address)
    cave = reloc.PointerToRawData + old_size
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if spare < len(stub) or source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty reloc-section padding is unavailable")
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    # Map the padding and mark .reloc executable so the stub can run.
    header = reloc.get_file_offset()
    struct.pack_into("<I", result, header + 8, reloc.SizeOfRawData)
    struct.pack_into("<I", result, header + 0x24, reloc.Characteristics | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = relative(b"\xe9", HOOK, stub_address) + b"\x90" * (len(ORIGINAL) - 5)
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="unmodified 2026121207 Pebble.exe")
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
    print("Experimental: use only with the opt-in proxy; invisibility is not verified.")


if __name__ == "__main__":
    main()
