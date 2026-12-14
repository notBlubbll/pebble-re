"""Client-side command-gate unlocks for Pebble build 2026121207.

Creates a separate patched executable. Never edits the source, never overwrites
an output file, and refuses any build other than the exact supported one.

What it changes (all same-length byte edits, each asserted against the original):

  dispatcher gates            /day, /night, /time, /weather, /visit and the
                              operator command block stop rejecting the local
                              session
  creative-inventory gate     the 14-condition local state gate in
                              sub_1402f3010 stops printing "Live creative
                              inventory is unavailable right now."
  creative-inventory table    all 206 item ids route to the give arm instead of
                              "This item can't be created in a live world."

What it cannot do: grant server permissions. Every server-enforced command
(/tp, /op, /kick, ...) still sends the same request and the server still
decides. "That command is unavailable in this session." is the unknown-local-
command fallback and is deliberately left untouched: it is what an unrecognised
command prints, so redirecting it into a handler would run the wrong command.

See mods/clientside/README.md for the address-level evidence and the risks.
"""
import argparse
import hashlib
from pathlib import Path
import struct

import pefile

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000

NOP2 = b"\x90\x90"
NOP6 = b"\x90" * 6

# (name, VA, exact original bytes, replacement bytes)
SCALAR_PATCHES = [
    # --- command dispatcher sub_1400685e0 -----------------------------------
    # Operator command block entry: "cmp cl,1 / jne 0x140068bed". Not taking
    # the branch lets the block run without a server-granted creative byte.
    ("operator-block-creative", 0x140068BA4, b"\x75\x47", NOP2),
    # "cmp byte [rdx+0x5eca],0 / je 0x140068bed": same, for the operator flag.
    ("operator-block-flag", 0x140068BAD, b"\x74\x3e", NOP2),
    # /day and /night: "cmp byte [rax+0x5ec8],1 / je 0x140068ebb" -> jmp.
    ("day-night-creative", 0x140068E86, b"\x74\x33", b"\xeb\x33"),
    # /time and /weather: "cmp byte [rax+0x5ec8],0 / je skip" -> fall through.
    ("time-weather-mode", 0x140068EB9, b"\x74\x34", NOP2),
    # /time and /weather: "cmp byte [rax+0x3878],1 / jne skip" -> fall through.
    ("time-weather-permission", 0x140068EC7, b"\x75\x26", NOP2),
    # /visit: "cmp byte [rsi+0x3bc0],0 / je 0x140069a01" (mirror requirement).
    ("visit-mirror", 0x14006A093, b"\x0f\x84\x68\xf9\xff\xff", NOP6),
    # --- creative inventory sub_1402f3010 -----------------------------------
    # The 14 local-state gates that print
    # "Live creative inventory is unavailable right now."
    ("creative-inventory-gate-mode", 0x1402F306D, b"\x0f\x85\x2d\x02\x00\x00", NOP6),
    ("creative-inventory-gate-connected", 0x1402F307A, b"\x0f\x84\x20\x02\x00\x00", NOP6),
    ("creative-inventory-gate-reconnecting", 0x1402F3087, b"\x0f\x85\x13\x02\x00\x00", NOP6),
    ("creative-inventory-gate-4", 0x1402F3094, b"\x0f\x85\x06\x02\x00\x00", NOP6),
    ("creative-inventory-gate-5", 0x1402F30A4, b"\x0f\x85\xf6\x01\x00\x00", NOP6),
    ("creative-inventory-gate-6", 0x1402F30B4, b"\x0f\x85\xe6\x01\x00\x00", NOP6),
    ("creative-inventory-gate-7", 0x1402F30C4, b"\x0f\x85\xd6\x01\x00\x00", NOP6),
    ("creative-inventory-gate-8", 0x1402F30D1, b"\x0f\x85\xc9\x01\x00\x00", NOP6),
    ("creative-inventory-gate-9", 0x1402F30DE, b"\x0f\x85\xbc\x01\x00\x00", NOP6),
    ("creative-inventory-gate-10", 0x1402F30EE, b"\x0f\x85\xac\x01\x00\x00", NOP6),
    ("creative-inventory-gate-11", 0x1402F30FE, b"\x0f\x84\x9c\x01\x00\x00", NOP6),
    ("creative-inventory-gate-12", 0x1402F310B, b"\x0f\x85\x8f\x01\x00\x00", NOP6),
    ("creative-inventory-gate-13", 0x1402F3118, b"\x0f\x84\x82\x01\x00\x00", NOP6),
    # Last gate before the item table: the operator byte 0x5ecb.
    ("creative-inventory-gate-operator", 0x1402F3125, b"\x0f\x84\x75\x01\x00\x00", NOP6),
]

# 206-entry relative jump table consulted at 0x1402f313b. 26 entries reach the
# give arm (0x1402f314b); the other 180 reach the refusal at 0x1402f330e.
WHITELIST_TABLE = 0x141F2F214
WHITELIST_ENTRIES = 206
WHITELIST_GIVE_ARM = 0x1402F314B
WHITELIST_DENY_ARM = 0x1402F330E
WHITELIST_ALLOWED = 26


def _table(source, pe):
    offset = pe.get_offset_from_rva(WHITELIST_TABLE - IMAGE_BASE)
    raw = source[offset:offset + 4 * WHITELIST_ENTRIES]
    if len(raw) != 4 * WHITELIST_ENTRIES:
        raise ValueError("item table is truncated")
    return raw, [struct.unpack_from("<i", raw, 4 * i)[0] for i in range(WHITELIST_ENTRIES)]


def patch_image(source):
    """Return (patched_bytes, [applied patch names])."""
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    pe = pefile.PE(data=source, fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")

    result = bytearray(source)
    applied = []

    def write_va(va, data, original):
        offset = pe.get_offset_from_rva(va - IMAGE_BASE)
        current = bytes(result[offset:offset + len(original)])
        if current != original:
            raise ValueError(f"unexpected bytes at {va:#x}: {current.hex()} != {original.hex()}")
        result[offset:offset + len(data)] = data

    for name, va, original, replacement in SCALAR_PATCHES:
        write_va(va, replacement, original)
        applied.append(name)

    # Assert the table is the documented 26/180 split before rewriting it, so a
    # different build or a shifted table cannot be silently mangled.
    raw, deltas = _table(bytes(result), pe)
    give = sum(1 for d in deltas if (WHITELIST_TABLE + d) == WHITELIST_GIVE_ARM)
    deny = sum(1 for d in deltas if (WHITELIST_TABLE + d) == WHITELIST_DENY_ARM)
    if (give, deny) != (WHITELIST_ALLOWED, WHITELIST_ENTRIES - WHITELIST_ALLOWED):
        raise ValueError(f"unexpected item table split: {give} allowed, {deny} refused")
    write_va(WHITELIST_TABLE, struct.pack("<i", WHITELIST_GIVE_ARM - WHITELIST_TABLE)
             * WHITELIST_ENTRIES, raw)
    applied.append("creative-inventory-item-table")

    return bytes(result), applied


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="unmodified 2026121207 Pebble.exe")
    parser.add_argument("output", type=Path, nargs="?",
                        help="new output file; must not already exist")
    parser.add_argument("--list", action="store_true", help="list the patches and exit")
    parser.add_argument("--dry-run", action="store_true",
                        help="verify the source and every original byte, write nothing")
    args = parser.parse_args()

    if args.list:
        for name, va, original, replacement in SCALAR_PATCHES:
            print(f"{name:38} {va:#x}  {original.hex()} -> {replacement.hex()}")
        print(f"{'creative-inventory-item-table':38} {WHITELIST_TABLE:#x}  "
              f"{WHITELIST_ENTRIES} entries -> {WHITELIST_GIVE_ARM:#x}")
        return

    if not args.dry_run and args.output is None:
        parser.error("an output path is required unless --list or --dry-run is used")
    if args.output is not None and args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")

    try:
        modified, applied = patch_image(args.source.read_bytes())
    except (OSError, ValueError, pefile.PEFormatError) as exc:
        parser.exit(1, f"Not patched: {exc}\n")

    if args.dry_run:
        print(f"Verified {len(applied)} patches against {args.source}; nothing written.")
        return

    try:
        with args.output.open("xb") as out:
            out.write(modified)
    except OSError as exc:
        parser.exit(1, f"Not patched: {exc}\n")
    print(f"Created {args.output} with {len(applied)} patches; the original was not modified.")
    print("Local effects only. Server permissions and server-side validation are unchanged.")


if __name__ == "__main__":
    main()
