"""Add `.speed 1-5` speed-stat scaling and automatic Hall speed to the 2026121602 client.

The chat hook at `0x14003FB72` (the `/` check after the `.godmode`/`.god`/`.heal`
hook) recognizes `.speed <1-5>` / `/speed <1-5>` (case-insensitive, optional
trailing space/tab), stores the multiplier in a 16-byte vector in the `.tls`
padding, prints `Speed set.`, and consumes the line. Valid commands are
admin-only: the hook checks `client+0xB550` (the creative/operator mode byte);
non-admins fall through so the local server can reply.

The stat hook at `0x1402D92A9` replaces the client's per-tick primary speed-stat
store (`movss [rsi+0x145EC], xmm0`, returned by helper `0x1402B7310` after the
Boots of Swiftness bonus and 0.25-1.5 clamp) with a multiply by that factor
before the store. The companion store `[rsi+0x145F0], xmm1` at `0x1402D92B1` is
left untouched.

The stat hook also watches the realm discriminant at `client+0x8570`
(1 = Hall). On entering the Hall it sets the factor to 2x for everyone; when
leaving to Home/a dimension it restores 1x. A manual admin `.speed N` stays in
effect until the next realm change.

The cave lives in writable `.tls` padding; the section's virtual size is raised
to its raw size and it is marked executable. Exact 2026121602 build only
(SHA-256 ddda...23bd).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
CHAT_HOOK = 0x14003FB72
CHAT_ORIGINAL = bytes.fromhex("41803f2f0f842d1b0000")  # cmp byte [r15],'/' ; je 0x1400416a9
STAT_HOOK = 0x1402D92A9
STAT_ORIGINAL = bytes.fromhex("f30f1186ec450100")       # movss [rsi+0x145ec], xmm0
STAT_RESUME = 0x1402D92B1
STAT_HOOK_OFFSET = 0x140
SPEED_VEC_OFFSET = 0xF0
LAST_REALM_OFFSET = 0xF4
CREATIVE_OFFSET = 0xB550
REALM_OFFSET = 0x8570
SPEED_STAT_OFFSET = 0x145EC
PRINTER = 0x1402C37B0
EPILOGUE = 0x140046DB7
SLASH_TARGET = 0x1400416A9
DOT_HOOK = 0x14003FB7C
TLS_SECTION = b".tls"
STUB_ADDRESS = 0x142B66010                             # .tls VA + old virtual size
STUB = bytes.fromhex(
    "4883ff080f829b000000418a073c2e74083c2f0f858c000000418b47010d202020203d73706565757c410fb6470583c8203c"
    "64757041807f0620756941807f0731726241807f0735775b4883ff08740c418a47083c2074043c0975494c8b5c24704180bb"
    "50b5000000743a410fb6470783e830f30f2ac04c8d1d72000000909090f3410f1103488d156b00000090909041b80d000000"
    "488b4c2470e800d775fde9020d4efd41803f2f7405e9bc9a4dfde9e4b54dfd00000000000000000000000000000000000000"
    "000000000000000000000000000000000000000000000000000000000000000000000000000000000000803fffffffffc2a7"
    "615370656564207365742e000000000000000000000000000000000000000000000000000000000000000000000000000000"
    "0000000000000000000000000000000000000000415241534c8d1da5ffffff909090448b9670850000453b53047422458953"
    "044c8d1d8affffff90909041c7030000803f4183fa01750741c703000000404c8d1d6cffffff909090f3410f1013415b415a"
    "f30f59d0f30f1196ec450100e9003177fd"
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("speed stub is assembled for the fixed .tls padding address")
    return STUB


def make_chat_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", CHAT_HOOK, address) + b"\x90" * (len(CHAT_ORIGINAL) - 5)


def make_stat_jump(address=STUB_ADDRESS):
    return (relative(b"\xe9", STAT_HOOK, address + STAT_HOOK_OFFSET)
            + b"\x90" * (len(STAT_ORIGINAL) - 5))


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    tls = next((s for s in pe.sections if s.Name.rstrip(b"\0") == TLS_SECTION), None)
    if tls is None:
        raise ValueError("tls section not found")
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
    stat = pe.get_offset_from_rva(STAT_HOOK - IMAGE_BASE)
    if source[chat:chat + len(CHAT_ORIGINAL)] != CHAT_ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    if source[stat:stat + len(STAT_ORIGINAL)] != STAT_ORIGINAL:
        raise ValueError("unexpected original speed-stat hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    header = tls.get_file_offset()
    struct.pack_into("<I", result, header + 8, tls.SizeOfRawData)
    chars = struct.unpack_from("<I", result, header + 0x24)[0]
    struct.pack_into("<I", result, header + 0x24, chars | 0x20000000)
    result[chat:chat + len(CHAT_ORIGINAL)] = make_chat_jump(stub_address)
    result[stat:stat + len(STAT_ORIGINAL)] = make_stat_jump(stub_address)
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
