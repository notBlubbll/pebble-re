"""Add `.godmode` (alias `.god`) damage immunity and `.heal` commands (1207).

Two hooks share one small code cave in the `.data` section padding:

- `0x140038e24`, the connected plain-chat path (after `tp-command`'s hook and
  before the `/` dispatcher / `summon-unlocker` dot hook): `.godmode`/`/godmode`
  (and the `.god`/`/god` alias) toggle a one-byte flag in the cave and print
  `God mode enabled.` / `God mode disabled.` locally; `.heal`/`/heal` compute
  max health with `0x1400c61d0`, write it to `client+0xe67c`, print `Healed.`,
  and consume the line without sending it to the proxy or server. Both bypass
  the `/heal` dispatcher gates.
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
    "4885ff747a4883ff04726f8a030c013c2f75678b030d202020202500ffffff3d00676f6475314883ff04"
    "74588a43043c2076514883ff0872418b43040d202020203d6d6f646575324883ff0874368a43083c2076"
    "2feb234883ff05721d3d0068656175168a43040c203c6c750d4883ff0574168a43053c20760fe90a0b12"
    "fee90e0b12fee916000000e94c00000090909090909090909090909090909090908035b200000001803d"
    "ab00000000740f488d156f00000041b814000000eb0d488d157400000041b815000000488b4c2468e8fb"
    "4230fee9e56312fe488b4c2468e84cde1afe488b4c246889817ce60000488d155800000041b80a000000"
    "e8cf4230fee9b96312fee9870a12fee9790a12fe803d4100000000750b415741564155e9c2602efec3c2"
    "a761476f64206d6f646520656e61626c65642ec2a763476f64206d6f64652064697361626c65642ec2a7"
    "614865616c65642e00"
)
DAMAGE_OFFSET = 0x8E       # realm-aware check, then falls into flag check at 0x110
FLAG_OFFSET = 0x158
REALM_OFFSET = 0x3BC8      # dword: 1 == Hall (hub)
REALM_CHECK = bytes.fromhex(
    "83b9c83b000001"  # cmp dword [rcx+0x3bc8], 1
    "7579"            # jne stub+0x110 (normal god-mode flag check)
    "c3"              # ret (auto god mode in the Hall)
)
FIXUPS = (
    (0x7A, 0x7B, 0x140038E29),   # non-command text -> original slash/plain path
    (0x7F, 0x80, 0x140038E32),   # empty text -> original formatter / summon hook
    (0x84, 0x85, STUB_ADDRESS + 0x9F), # toggle code
    (0x89, 0x8A, STUB_ADDRESS + 0xDA), # heal code
    (0xD0, 0xD1, 0x14021C670),   # call local chat printer (god on/off)
    (0xD5, 0xD6, 0x14003E75F),   # chat epilogue (god consumed)
    (0xDF, 0xE0, 0x1400C61D0),   # max-health computation for .heal
    (0xFC, 0xFD, 0x14021C670),   # call local chat printer (healed)
    (0x101, 0x102, 0x14003E75F), # chat epilogue (heal consumed)
    (0x106, 0x107, 0x140038E32), # empty text -> original formatter / summon hook
    (0x10B, 0x10C, 0x140038E29), # non-command text -> original slash/plain path
    (0x11F, 0x120, DAMAGE_RESUME), # replay original pushes then resume damage fn
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    stub = bytearray(STUB)
    for _pos, disp_at, target in FIXUPS:
        struct.pack_into("<i", stub, disp_at, target - (address + disp_at + 4))
    # Reuse the old unreachable NOP padding at +0x8e for the Hall check.
    if stub[0x8E:0x8E + len(REALM_CHECK)] != bytes([0x90]) * len(REALM_CHECK):
        raise ValueError("unexpected damage-hook padding in stub")
    stub[0x8E:0x8E + len(REALM_CHECK)] = REALM_CHECK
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
