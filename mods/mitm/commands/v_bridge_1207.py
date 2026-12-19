"""Make a separate experimental 2026121602 client with a /v proxy trigger.

Never modifies the source executable or overwrites an output file. The trigger
is encoded as an experimental reserved ping nonce, which the opted-in proxy
recognizes. See docs/server/PROXY.md.
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

TRIGGER_NONCE = 0x504256414E495348

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
STUB_OFFSET = 0x318                             # PE header slack (mapped executable in memory mode)
HOOK = 0x14006CF7C
CONNECTED = 0x14006CF8B
OFFLINE = 0x14006E238
SEND = 0x1406BF720
DONE = 0x14006ECD5
ORIGINAL = bytes.fromhex("4183bc2428830000ff0f84ad120000")
STUB_ADDRESS = IMAGE_BASE + STUB_OFFSET
STUB = bytes.fromhex(
    "4183bc2428830000ff0f8411df06004883fa020f855acc06000fb70881c90020000081f92f76"
    "00000f8545cc060048c78424800000004800000049b84853494e415642504c89842488000000"
    "498d8c24f0410000488d942480000000e8a7f36b00e957e90600"
)
FIXUPS = (
    (0x0B, 0x14006E238), (0x15, 0x14006CF8B), (0x2A, 0x14006CF8B),
    (0x5D, 0x1406BF720), (0x62, 0x14006ECD5),
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    stub = bytearray(STUB)
    delta = address - STUB_ADDRESS
    for disp_at, target in FIXUPS:
        tgt = target + delta if STUB_ADDRESS <= target < STUB_ADDRESS + len(STUB) else target
        struct.pack_into("<i", stub, disp_at, tgt - (address + disp_at + 4))
    return bytes(stub)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    cave = STUB_OFFSET
    spare = pe.OPTIONAL_HEADER.SizeOfHeaders - cave
    stub_address = IMAGE_BASE + cave
    stub = make_stub(stub_address)
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if spare < len(stub) or source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty PE-header padding is unavailable")
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    result[hook:hook + len(ORIGINAL)] = relative(b"\xe9", HOOK, stub_address) + b"\x90" * (len(ORIGINAL) - 5)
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
    print("Experimental: use only with the opt-in proxy; invisibility is not verified.")


if __name__ == "__main__":
    main()
