"""patch_visit_helper.py — second /visit patch: bypass the mirror re-check inside
the visit helper 0x1400e00b0 (pdata 0x1400e00b0..0x1400e022c).

The friend's unlock_1207.py NOPs the dispatcher gate (the `je` at 0x14006a093), but
the visit helper re-reads the mirror capability:

    0x1400e00bd: 80 b9 c0 3b 00 00 01   cmp byte ptr [rcx + 0x3bc0], 1
    0x1400e00c4: 75 22                  jne 0x1400e00e8   (returns false)

With flag==0 the helper returns false and the caller prints "Finish the current
action before visiting." (0x141f3c47c, 42 chars). NOPing both instructions makes the
helper take the flag==1 path unconditionally.

Both patches are needed: unlock_1207.py alone gets you past the dispatcher, this one
past the helper. Apply to a COPY and launch with PEBBLE_HANDED_OFF=1.

Usage:
  python patch_visit_helper.py <original.exe> [output]   (default: in-place)
  python patch_visit_helper.py <original.exe> out.exe
"""
import sys
from pathlib import Path

import pefile

VA = 0x1400E00BD
IMAGE_BASE = 0x140000000
ORIG = bytes.fromhex("80b9c03b000001" "7522")  # cmp byte[rcx+0x3bc0],1 ; jne +0x22
NEW = b"\x90" * len(ORIG)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src
    data = bytearray(src.read_bytes())
    pe = pefile.PE(data=bytes(data), fast_load=True)
    # VA -> RVA -> file offset through the section table.
    off = pe.get_offset_from_rva(VA - IMAGE_BASE)
    cur = bytes(data[off:off + len(ORIG)])
    if cur != ORIG:
        sys.exit(f"unexpected bytes at {VA:#x}: {cur.hex()} != {ORIG.hex()} (already patched, or wrong build?)")
    data[off:off + len(NEW)] = NEW
    out.write_bytes(bytes(data))
    print(f"patched visit-helper mirror re-check at {VA:#x} (file offset {off:#x}) -> {out}")


if __name__ == "__main__":
    main()
