"""patch_visit_helper.py — second /visit patch: bypass the mirror re-check inside
the visit helper 0x1400e00b0.

The friend's unlock_1207.py NOPs the dispatcher gate (0x14006a093), but the visit
helper re-reads the mirror capability:

    0x1400e00bd: 80 b9 c0 3b 00 00 01   cmp byte ptr [rcx + 0x3bc0], 1
    0x1400e00c4: 75 22                  jne 0x1400e00e8   (returns false)

With flag==0 the helper returns false and /visit prints "Finish the current
action before visiting." (misleading 42-char message). NOPing both instructions
makes the helper take the flag==1 path unconditionally.

Usage:
  python patch_visit_helper.py <patched.exe> [output]   (default: in-place)
"""
import sys
from pathlib import Path

VA = 0x1400E00BD
IMAGE_BASE = 0x140000000
ORIG = bytes.fromhex("80b9c03b000001" "7522")  # cmp byte[rcx+0x3bc0],1 ; jne +0x22
NEW = b"\x90" * len(ORIG)

def main():
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src
    data = bytearray(src.read_bytes())
    # .text: RVA = VA - image base; file offset via section table (single .text at 0x1000 typical)
    # locate by searching for the exact original bytes at the expected offset
    import pefile
    pe = pefile.PE(data=bytes(data), fast_load=True)
    off = pe.get_offset_from_rva(VA - IMAGE_BASE)
    cur = bytes(data[off:off + len(ORIG)])
    if cur != ORIG:
        sys.exit(f"unexpected bytes at {VA:#x}: {cur.hex()} != {ORIG.hex()} (already patched?)")
    data[off:off + len(NEW)] = NEW
    out.write_bytes(bytes(data))
    print(f"patched visit-helper mirror re-check at {VA:#x} -> {out}")

if __name__ == "__main__":
    main()
