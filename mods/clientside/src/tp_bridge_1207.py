"""Make a separate 1207 client where `.tp x y z` and `/tp x y z` teleport locally.

Hooks the connected chat-submit path at 0x140038e17, before the client either
dispatches slash text or builds plain chat, and calls the client's existing
coordinate-teleport routine 0x140077e20 with the three parsed arguments. The
routine accepts `~`/`^` relative coordinates and applies the client's own
bounds/flooring, so the result matches the local /tp coordinate form with no
client-side state or permission gate. The client then streams its new pose
upstream like ordinary movement.

Never modifies the source executable or overwrites an output file. Exact
2026121207 build only (SHA-256 8ade...).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x140038E17
CONNECTED = 0x140038E24
OFFLINE = 0x14003B791
TELEPORT = 0x140077E20
DONE = 0x14003E75F
ORIGINAL = bytes.fromhex("83b8c8390000ff0f846d290000")

# Assembled at stub 0x141e802f0 (the text-section padding for this exact build).
# Entry: rax = client, rbx = text ptr, rdi = length, [rsp+0x68] = client.
# Keeps the original offline branch; in the connected branch it intercepts
# `.tp `/`/tp ` prefixes, splits the three arguments into 16-byte (ptr, len)
# slices on the stack, calls TELEPORT(client, slices, 3), then takes the chat
# epilogue. Empty text is left to the original path (rbx may be unset). Everything else falls through to the original connected path
# (which itself sends '/' to the dispatcher and the rest to plain chat).
STUB = bytes.fromhex(
    "83b8c8390000ff0f8494b41bfe4885ff0f841e8b1bfe8a0b80f92e740980f92f0f850e8b1bfe4883ff050f82048b1bfe"
    "8a4b0180c92080f9740f85f58a1bfe8a4b0280c92080f9700f85e68a1bfe8a4b0380f920740980f9090f85d58a1bfe48"
    "83ec304c8d43034c8d0c3b4531d24183fa03734e4d39c87349458a184180fb2074064180fb09750549ffc0ebe74c89d1"
    "48c1e1044c89040c4d39c87314458a184180fb20740b4180fb09740549ffc0ebe74d89c34c2b1c0c4c895c0c0841ffc2"
    "ebac4183fa0375194d39c8731d458a184180fb2074064180fb09750549ffc0ebe74883c430e94a8a1bfe488b8c249800"
    "00004889e241b803000000e8307a1ffe4883c430e966e31bfe"
)
FIXUPS = (
    (7, 9, 0x14003B791),
    (16, 18, 0x140038E24),
    (32, 34, 0x140038E24),
    (42, 44, 0x140038E24),
    (57, 59, 0x140038E24),
    (72, 74, 0x140038E24),
    (89, 91, 0x140038E24),
    (229, 230, 0x140038E24),
    (251, 252, 0x140077E20),
    (260, 261, 0x14003E75F),
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=0x141E802F0):
    stub = bytearray(STUB)
    for field, disp_at, target in FIXUPS:
        struct.pack_into("<i", stub, disp_at, target - (address + disp_at + 4))
    return bytes(stub)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    text = next((s for s in pe.sections if s.Name.rstrip(b"\0") == b".text"), None)
    if text is None or not (text.Characteristics & 0x20000000):
        raise ValueError("executable text section not found")
    old_size = text.Misc_VirtualSize
    spare = text.SizeOfRawData - old_size
    stub_address = IMAGE_BASE + text.VirtualAddress + old_size
    stub = make_stub(stub_address)
    cave = text.PointerToRawData + old_size
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if spare < len(stub) or source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty text-section padding is unavailable")
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    struct.pack_into("<I", result, text.get_file_offset() + 8, text.SizeOfRawData)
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


if __name__ == "__main__":
    main()
