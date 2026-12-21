"""Client-side command-gate unlocks for Pebble build 2026121602.

Creates a separate patched executable. Never edits the source, never overwrites
an output file, and refuses any build other than the exact supported one.

What it changes (all same-length byte edits, each asserted against the original):

  dispatcher gates            /day, /night, /time, /weather, /visit and the
                              operator command block stop rejecting the local
                              session
  creative-inventory gates    the 14-condition local state gate in
                              0x1403B70E0 is bypassed (the rewritten 1602
                              creative give path), and the two hard-denied
                              item ids (MINECART 314, WIZARD_HAT 637) are
                              allowed; the 749-entry catalogue is range checked
                              natively, so the old 206-entry whitelist jump is
                              gone.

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

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000

NOP2 = b"\x90\x90"
NOP6 = b"\x90" * 6

# (name, VA, exact original bytes, replacement bytes)
SCALAR_PATCHES = [
    # --- command dispatcher 0x14006CF30 (build 2026121602) -----------------
    # Operator command block entry: "cmp al,1 / jne 0x14006D2A6".
    ("operator-block-creative", 0x14006D25D, b"\x75\x47", NOP2),
    # "cmp byte [rcx+0xb552],0 / je 0x14006D2A6": same, for the operator flag.
    ("operator-block-flag", 0x14006D266, b"\x74\x3e", NOP2),
    # /day and /night: "cmp byte [r12+0xb550],1 / je 0x14006D564" -> jmp.
    ("day-night-creative", 0x14006D532, b"\x74\x30", b"\xeb\x30"),
    # /time and /weather: "cmp byte [r12+0xb550],0 / je skip" -> fall through.
    ("time-weather-mode", 0x14006D562, b"\x74\x31", NOP2),
    # /time and /weather: "cmp byte [r12+0x8130],1 / jne skip" -> fall through.
    ("time-weather-permission", 0x14006D56D, b"\x75\x26", NOP2),
    # /visit: "cmp byte [r12+0x8568],0 / je 0x14006ECD5" (mirror requirement).
    ("visit-mirror", 0x14006D8EF, b"\x0f\x84\xe0\x13\x00\x00", NOP6),
    # Inside a connected test realm the dispatcher takes a restricted branch.
    # "je 0x14006D664" -> unconditional jmp: always run the local chain.
    ("local-dispatch-in-test-realm", 0x14006D58F, b"\x0f\x84\xcf\x00\x00\x00",
     b"\xe9\xd0\x00\x00\x00\x90"),
    # /time set: "test dil,dil / je <refusal>" -> fall through.
    ("time-set-permission", 0x1400E4984, b"\x74\x31", NOP2),
    # --- creative inventory give path 0x1403B70E0 (build 2026121602) --------
    # The rewritten function has the same 14-branch local-state gate cluster;
    # all branches target the silent deny block 0x1403B71DC. NOP them all so
    # the item path runs without the live-world/test-realm/state conditions.
    ("creative-inventory-gate-1", 0x1403B7135, b"\x0f\x85\xa1\x00\x00\x00", NOP6),
    ("creative-inventory-gate-2", 0x1403B7142, b"\x0f\x84\x94\x00\x00\x00", NOP6),
    ("creative-inventory-gate-3", 0x1403B714F, b"\x0f\x85\x87\x00\x00\x00", NOP6),
    ("creative-inventory-gate-4", 0x1403B715C, b"\x75\x7e", NOP2),
    ("creative-inventory-gate-5", 0x1403B7168, b"\x75\x72", NOP2),
    ("creative-inventory-gate-6", 0x1403B7174, b"\x75\x66", NOP2),
    ("creative-inventory-gate-7", 0x1403B7180, b"\x75\x5a", NOP2),
    ("creative-inventory-gate-8", 0x1403B7189, b"\x75\x51", NOP2),
    ("creative-inventory-gate-9", 0x1403B7192, b"\x75\x48", NOP2),
    ("creative-inventory-gate-10", 0x1403B719E, b"\x75\x3c", NOP2),
    ("creative-inventory-gate-11", 0x1403B71AA, b"\x74\x30", NOP2),
    ("creative-inventory-gate-12", 0x1403B71B3, b"\x75\x27", NOP2),
    ("creative-inventory-gate-13", 0x1403B71BC, b"\x74\x1e", NOP2),
    ("creative-inventory-gate-14", 0x1403B71C5, b"\x74\x15", NOP2),
    # Two hard-denied catalogue ids: 314 MINECART and 637 WIZARD_HAT.
    ("creative-inventory-hard-deny-1", 0x1403B722D, b"\x74\xad", NOP2),
    ("creative-inventory-hard-deny-2", 0x1403B7236, b"\x74\xa4", NOP2),
]

# 1602 creative-inventory anchors (the old 1207 sub_1402f3010 / 206-entry
# jump table is gone; the rewritten 0x60-byte catalogue holds ids 1..749).
CREATIVE_INVENTORY_FUNCTION = 0x1403B70E0
CREATIVE_INVENTORY_CATALOGUE = 0x142576F98
CREATIVE_INVENTORY_ITEM_COUNT = 749
CREATIVE_INVENTORY_GATES = [
    0x1403B7135, 0x1403B7142, 0x1403B714F, 0x1403B715C, 0x1403B7168,
    0x1403B7174, 0x1403B7180, 0x1403B7189, 0x1403B7192, 0x1403B719E,
    0x1403B71AA, 0x1403B71B3, 0x1403B71BC, 0x1403B71C5,
]


# The private test realm handler gates on the owner byte client+0x8030.
# Skipping the branch lets /test run its local scenario.
TEST_REALM_PATCHES = [
    ("test-realm-owner-gate", 0x14016B790, b"\x75\x14", NOP2),
]


# Magic Mirror capability gates used by /tpa, /visit, /home and the friends
# panel (field.mirror_capability = client+0x8568, field.home_mirror_state =
# client+0x8570).  The /visit dispatcher gate is in SCALAR_PATCHES already.
TPA_PATCHES = [
    ("tpa-mirror-gate", 0x1400E655E, b"\x74\x0a", NOP2),
    ("tpa-send-helper-mirror-gate", 0x1400E6A72, b"\x75\x18", b"\xeb\x18"),
    ("visit-helper-mirror-gate", 0x1400E6C1D,
     b"\x80\xb9\x68\x85\x00\x00\x01\x75\x22", b"\x90" * 9),
    ("home-mirror-gate", 0x14006E1F7, b"\x74\x19", b"\xeb\x19"),
    ("friends-panel-mirror-flag", 0x14036DDAE,
     b"\x0f\xb6\xae\x68\x85\x00\x00", b"\xbd\x01\x00\x00\x00\x90\x90"),
    ("friends-panel-mirror-gate", 0x1403717CB,
     b"\x80\xb9\x68\x85\x00\x00\x00", b"\x80\xb9\x68\x85\x00\x00\xff"),
]


def patch_image(source, expect_sha256=SOURCE_SHA256, with_test_realm=False):
    """Return (patched_bytes, [applied patch names]).

    `expect_sha256` exists only so a previously staged build (for example one
    that already carries the /v trigger) can be extended. Every original byte
    at every patch site is still asserted below.
    """
    if hashlib.sha256(source).hexdigest() != expect_sha256:
        raise ValueError("source does not match the expected build")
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

    if with_test_realm:
        for name, va, original, replacement in TEST_REALM_PATCHES:
            write_va(va, replacement, original)
            applied.append(name)

    return bytes(result), applied


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path, help="unmodified 2026121602 Pebble.exe")
    parser.add_argument("output", type=Path, nargs="?",
                        help="new output file; must not already exist")
    parser.add_argument("--list", action="store_true", help="list the patches and exit")
    parser.add_argument("--dry-run", action="store_true",
                        help="verify the source and every original byte, write nothing")
    parser.add_argument("--source-sha256", default=SOURCE_SHA256,
                        help="expected source hash when extending an already staged build")
    parser.add_argument("--with-test-realm", action="store_true",
                        help="also skip the /test owner gate (unverified realm switch)")
    args = parser.parse_args()

    if args.list:
        for name, va, original, replacement in SCALAR_PATCHES:
            print(f"{name:38} {va:#x}  {original.hex()} -> {replacement.hex()}")
        for name, va, original, replacement in TEST_REALM_PATCHES:
            print(f"{name:38} {va:#x}  {original.hex()} -> {replacement.hex()}  (--with-test-realm)")
        return

    if not args.dry_run and args.output is None:
        parser.error("an output path is required unless --list or --dry-run is used")
    if args.output is not None and args.source.resolve() == args.output.resolve():
        parser.error("source and output must be different files")

    try:
        modified, applied = patch_image(args.source.read_bytes(), args.source_sha256,
                                        args.with_test_realm)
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
