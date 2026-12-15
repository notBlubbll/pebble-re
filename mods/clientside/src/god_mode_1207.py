"""Add a `.god` toggle that makes the local client ignore all damage (1207).

Two hooks share one small code cave in the `.data` section padding:

- `0x140038e24`, the connected plain-chat path (after `tp-command`'s hook and
  before the `/` dispatcher / `summon-unlocker` dot hook): `.god` and `/god`
  toggle a one-byte flag in the cave, print `God mode enabled.` or
  `God mode disabled.` locally, and consume the line without sending it to the
  proxy or server.
- `0x1401fe480`, the local damage/death function: when the flag is set it
  returns immediately before the prologue, so health, knockback, hurt cooldown,
  death state and death notices are untouched. When clear it replays the three
  overwritten pushes and jumps back to `0x1401fe486`.

The flag lives in writable `.data` padding; the section's virtual size is raised
to its raw size and it is marked executable so the stub can run there. Exact
2026121207 build only (SHA-256 8ade...).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
CHAT_HOOK = 0x140038E24
CHAT_ORIGINAL = bytes.fromhex("4885ff7409")       # test rdi,rdi ; je 0x140038e32
DAMAGE_HOOK = 0x1401FE480
DAMAGE_ORIGINAL = bytes.fromhex("415741564155")   # push r15 ; push r14 ; push r13
DAMAGE_RESUME = 0x1401FE486
DATA_SECTION = b".data"
STUB_ADDRESS = 0x141F182A0                        # .data VA + old virtual size
STUB = bytes.fromhex(
    "4885ff74794883ff0472788a033c2e74043c2f756e8a43010c203c6775658a43020c203c6f755c"
    "8a43030c203c6475534883ff04740d8a43043c2074063c097402eb4080357c00000001803d75"
    "00000000740f488d154300000041b814000000eb0d488d154800000041b815000000488b4c24"
    "68e8574330fee9416412fee90f0b12fee9010b12fe803d3700000000750b415741564155e94a"
    "612efec3c2a761476f64206d6f646520656e61626c65642ec2a763476f64206d6f6465206469"
    "7361626c65642e00"
)
DAMAGE_OFFSET = 0x88
FLAG_OFFSET = 0xC6
FIXUPS = (
    (0x74, 0x75, 0x14021C670),   # call local chat printer
    (0x79, 0x7A, 0x14003E75F),   # chat epilogue (consumed)
    (0x7E, 0x7F, 0x140038E32),   # empty text -> original formatter / summon hook
    (0x83, 0x84, 0x140038E29),   # non-.god text -> original slash/plain path
    (0x97, 0x98, DAMAGE_RESUME), # replay original pushes then resume damage fn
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
    return relative(b"\xe9", CHAT_HOOK, address)


def make_damage_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", DAMAGE_HOOK, address + DAMAGE_OFFSET) + b"\x90"


def _section(pe):
    data = next((s for s in pe.sections if s.Name.rstrip(b"\0") == DATA_SECTION), None)
    if data is None:
        raise ValueError("data section not found")
    return data


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    data = _section(pe)
    old_size = data.Misc_VirtualSize
    spare = data.SizeOfRawData - old_size
    cave = data.PointerToRawData + old_size
    stub_address = IMAGE_BASE + data.VirtualAddress + old_size
    if stub_address != STUB_ADDRESS:
        raise ValueError("unexpected .data padding address")
    stub = make_stub(stub_address)
    if len(stub) > spare:
        raise ValueError("god-mode stub does not fit .data padding")
    if source[cave:cave + spare] != bytes(spare):
        raise ValueError("expected empty .data padding is unavailable")
    chat = pe.get_offset_from_rva(CHAT_HOOK - IMAGE_BASE)
    damage = pe.get_offset_from_rva(DAMAGE_HOOK - IMAGE_BASE)
    if source[chat:chat + len(CHAT_ORIGINAL)] != CHAT_ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    if source[damage:damage + len(DAMAGE_ORIGINAL)] != DAMAGE_ORIGINAL:
        raise ValueError("unexpected original damage hook instructions")
    result = bytearray(source)
    result[cave:cave + len(stub)] = stub
    header = data.get_file_offset()
    struct.pack_into("<I", result, header + 8, data.SizeOfRawData)
    chars = struct.unpack_from("<I", result, header + 0x24)[0]
    struct.pack_into("<I", result, header + 0x24, chars | 0x20000000)
    result[chat:chat + len(CHAT_ORIGINAL)] = make_chat_jump(stub_address)
    result[damage:damage + len(DAMAGE_ORIGINAL)] = make_damage_jump(stub_address)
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
