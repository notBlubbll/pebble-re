"""Add `.godmode` (alias `.god`) damage immunity and `.heal` commands (2026121602).

Two hooks share one small code cave in the mapped zero tail of `.reloc`:
- `0x14003FB6D`, the connected plain-chat path (after tp-command's hook):
  `.godmode`/`/godmode` (and `.god`/`/god`) toggle a one-byte flag and print
  `God mode enabled.` / `God mode disabled.`; `.heal`/`/heal` call the
  client's max-health routine `0x1400CF400`, write `client+0x145A4`, print
  `Healed.`, and consume the line. Commands are case-insensitive and may have
  trailing spaces or words.
- `0x1402A2BD0`, the local damage/death function: return immediately when the
  flag is set or the realm discriminant `client+0x8570` is 1 (Hall); otherwise
  replay the three overwritten pushes and resume at `0x1402A2BD6`.

Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
CHAT_HOOK = 0x14003FB6D
CHAT_ORIGINAL = bytes.fromhex("4885ff740a")       # test rdi,rdi ; je 0x14003fb7c
DAMAGE_HOOK = 0x1402A2BD0
DAMAGE_ORIGINAL = bytes.fromhex("415741564155")   # push r15 ; push r14 ; push r13
DAMAGE_RESUME = 0x1402A2BD6
TAIL_ADDRESS = 0x142B8E800                        # mapped zero tail of .reloc
STUB_OFFSET = 0x110
STUB_ADDRESS = TAIL_ADDRESS + STUB_OFFSET
DAMAGE_OFFSET = 0x13C
FLAG_OFFSET = 0x19B
REALM_OFFSET = 0x8570
HEALTH_OFFSET = 0x145A4
MAX_HEALTH = 0x1400CF400
PRINTER = 0x1402C37B0
EPILOGUE = 0x140046DB7
SPEED_HOOK = 0x14003FB72
DOT_HOOK = 0x14003FB7C
STUB = bytes.fromhex(
    "4885ff0f842e010000418a073c2e74083c2f0f851a0100004883ff087243418b47010d202020203d676f646d7533418b4704"
    "0d202020203d6d6f646575234883ff080f84a5000000418a47083c200f84990000003c090f8491000000e9d10000004883ff"
    "047233410fb747010d20200000663d676f7523410fb6470383c8203c6475174883ff047464418a47043c20745c3c097458e9"
    "980000004883ff050f828e000000418b47010d202020203d6865616c757e4883ff05740c418a47053c2074043c09756c488b"
    "4c2470e8200a54fd488b4c24708981a4450100488d15af00000090909041b80a000000eb364c8d1da7000000909090418033"
    "0141803b007412488d156000000090909041b814000000eb10488d156200000090909041b815000000488b4c2470e8734d73"
    "fde975834bfde92b114bfde930114bfd4c8d1d5800000090909083b97085000001741141803b00750b415741564155e96641"
    "71fdc300000000000000c2a761476f64206d6f646520656e61626c65642ec2a763476f64206d6f64652064697361626c6564"
    "2ec2a7614865616c65642e00"
)


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("god-mode stub is assembled for the fixed .reloc tail address")
    return STUB


def make_chat_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", CHAT_HOOK, address)


def make_damage_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", DAMAGE_HOOK, address + DAMAGE_OFFSET) + b"\x90"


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
    if tail_va != TAIL_ADDRESS:
        raise ValueError("unexpected mapped tail address")
    stub_address = tail_va + STUB_OFFSET
    stub = make_stub(stub_address)
    chat = pe.get_offset_from_rva(CHAT_HOOK - IMAGE_BASE)
    damage = pe.get_offset_from_rva(DAMAGE_HOOK - IMAGE_BASE)
    if source[chat:chat + len(CHAT_ORIGINAL)] != CHAT_ORIGINAL:
        raise ValueError("unexpected original chat hook instructions")
    if source[damage:damage + len(DAMAGE_ORIGINAL)] != DAMAGE_ORIGINAL:
        raise ValueError("unexpected original damage hook instructions")
    offset = reloc.PointerToRawData + reloc.SizeOfRawData + STUB_OFFSET
    result = bytearray(source)
    if len(result) < offset + len(stub):
        result.extend(bytes(offset + len(stub) - len(result)))
    result[offset:offset + len(stub)] = stub
    result[chat:chat + len(CHAT_ORIGINAL)] = make_chat_jump(stub_address)
    result[damage:damage + len(DAMAGE_ORIGINAL)] = make_damage_jump(stub_address)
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
