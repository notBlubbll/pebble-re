"""Unblock `/summon` in connected sessions for the exact 2026121207 build.

In a connected realm the command dispatcher takes the common-command route at
0x140069553 for length-7 tokens; it only knows `/friend` and `/unmute`, so
`/summon` falls through to "That command is unavailable in this session."
The alternate local parser route already has a `/summon` handler (0x1400651d0)
and expects rcx=client, rdx=arg slices, r8=arg count. This hook intercepts the
unmatched length-7 path, checks `/summon`, calls that handler with the parsed
argument vector, and returns through the normal command epilogue. Everything
else still reaches the original unavailable-message arm.
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x14006957B
ORIGINAL = bytes.fromhex("0f8580040000")
STUB_ADDRESS = 0x1424BD610
STUB = bytes.fromhex(
    "813f2f73756d752e66817f046d6f7526807f066e75204889f1488b9424880100004883c2104d8d47ff4531c9e88f7bba"
    "fde91bf1bafde9b6c3bafd"
)
FIXUPS = (
    (44, 45, 0x1400651D0),
    (49, 50, 0x14006C761),
    (54, 55, 0x140069A01),
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    stub = bytearray(STUB)
    for _pos, disp_at, target in FIXUPS:
        struct.pack_into("<i", stub, disp_at, target - (address + disp_at + 4))
    return bytes(stub)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    rdata = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".rdata"), None)
    if rdata is None:
        raise ValueError("rdata section not found")
    old_size = rdata.Misc_VirtualSize
    spare = rdata.SizeOfRawData - old_size
    cave = rdata.PointerToRawData + old_size
    stub_address = IMAGE_BASE + rdata.VirtualAddress + old_size
    if stub_address != STUB_ADDRESS:
        raise ValueError("unexpected rdata padding address")
    stub = make_stub(stub_address)
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if spare < len(stub) or source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty rdata padding is unavailable")
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    struct.pack_into("<I", result, rdata.get_file_offset() + 8, rdata.SizeOfRawData)
    chars = struct.unpack_from("<I", result, rdata.get_file_offset() + 0x24)[0]
    struct.pack_into("<I", result, rdata.get_file_offset() + 0x24, chars | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = relative(b"\xe9", HOOK, stub_address) + b"\x90"
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        modified = patch_image(args.source.read_bytes())
        with args.output.open("xb") as out:
            out.write(modified)
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
