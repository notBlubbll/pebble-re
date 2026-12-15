"""Add `.speed 1-5` walking-speed scaling to the 1207 client.

The chat hook at `0x140038e29` (the `/` check after the `.god`/`.heal` hook and
before the `/` dispatcher and `summon-unlocker` dot hook) recognizes
`.speed <1-5>` / `/speed <1-5>`, stores the multiplier in a 16-byte vector in
the `.tls` section padding, prints `Speed set.`, and consumes the line.

The movement hook at `0x14022ebcc` scales the local movement-input vector
(`client+0x8660`, two floats) by that factor before the client's normal
acceleration/velocity integration, so walking and sprinting both scale without
touching saved state or server data.

The cave lives in writable `.tls` padding; the section's virtual size is raised
to its raw size and it is marked executable. Exact 2026121207 build only
(SHA-256 8ade...).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
CHAT_HOOK = 0x140038E29
CHAT_ORIGINAL = bytes.fromhex("803b2f0f8471290000")  # cmp byte [rbx],'/' ; je 0x14003b7a3
SPEED_HOOK = 0x14022EBCC
SPEED_ORIGINAL = bytes.fromhex("f20f10af60860000")    # movsd xmm5, [rdi+0x8660]
SPEED_RESUME = 0x14022EBD4
SPEED_HOOK_OFFSET = 0xB5
TLS_SECTION = b".tls"
STUB_ADDRESS = 0x1426E0010                           # .tls VA + old virtual size
STUB = bytes.fromhex(
    "4883ff080f829d0000008a033c2e74083c2f0f858f0000008a43010c203c730f85820000008a43"
    "020c203c7075798a43030c203c6575708a43040c203c6575678a43050c203c64755e8a43063c2074"
    "043c0975530fb6430783e83183f80477474883ff08740f8a4b0880f920740780f9097402eb32ff"
    "c0f30f2ac0f30f11055d000000f30f110559000000488d153700000041b80d000000488b4c2468"
    "e8bec5b3fde9a8e695fd803b2f0f84e3b695fde96d8d95fdf20f10af608600000f592d1c000000"
    "e9fbeab4fdc2a7615370656564207365742e909090909090909090900000803f0000803f000080"
    "3f0000803f"
)
SPEED_VEC_OFFSET = 0xE0
FIXUPS = (
    (0x9D, 0x9E, 0x14021C670),   # call local chat printer
    (0xA2, 0xA3, 0x14003E75F),   # chat epilogue (consumed)
    (0xAA, 0xAC, 0x14003B7A3),   # non-speed slash command -> dispatcher
    (0xB0, 0xB1, 0x140038E32),   # non-speed plain chat -> original formatter / summon hook
    (0xC4, 0xC5, SPEED_RESUME),  # resume movement after scaled input load
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    stub = bytearray(STUB)
    for _pos, disp_at, target in FIXUPS:
        struct.pack_into("<i", stub, disp_at, target - (address + disp_at + 4))
    return bytes(stub)


def make_chat_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", CHAT_HOOK, address) + b"\x90" * (len(CHAT_ORIGINAL) - 5)


def make_speed_jump(address=STUB_ADDRESS):
    return (relative(b"\xe9", SPEED_HOOK, address + SPEED_HOOK_OFFSET)
            + b"\x90" * (len(SPEED_ORIGINAL) - 5))


def _section(pe):
    tls = next((s for s in pe.sections if s.Name.rstrip(b"\0") == TLS_SECTION), None)
    if tls is None:
        raise ValueError("tls section not found")
    return tls


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    tls = _section(pe)
    old_size = tls.Misc_VirtualSize
    spare = tls.SizeOfRawData - old_size
    cave = tls.PointerToRawData + old_size
    stub_address = IMAGE_BASE + tls.VirtualAddress + old_size
    if stub_address != STUB_ADDRESS:
        raise ValueError("unexpected .tls padding address")
    stub = make_stub(stub_address)
    if len(stub) > spare:
        raise ValueError("speed stub does not fit .tls padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty .tls padding is unavailable")
    chat = pe.get_offset_from_rva(CHAT_HOOK - IMAGE_BASE)
    speed = pe.get_offset_from_rva(SPEED_HOOK - IMAGE_BASE)
    if source[chat:chat + len(CHAT_ORIGINAL)] != CHAT_ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    if source[speed:speed + len(SPEED_ORIGINAL)] != SPEED_ORIGINAL:
        raise ValueError("unexpected original speed hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    header = tls.get_file_offset()
    struct.pack_into("<I", result, header + 8, tls.SizeOfRawData)
    chars = struct.unpack_from("<I", result, header + 0x24)[0]
    struct.pack_into("<I", result, header + 0x24, chars | 0x20000000)
    result[chat:chat + len(CHAT_ORIGINAL)] = make_chat_jump(stub_address)
    result[speed:speed + len(SPEED_ORIGINAL)] = make_speed_jump(stub_address)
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
