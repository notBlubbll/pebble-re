r"""disasm_visit.py — capstone disasm of /visit gate+arm and the mirror record arm.

Read-only over the installed exe. Usage:
  python disasm_visit.py <ranges...>   e.g. 0x14006a040:0x14006a1c0

The exe is taken from PEBBLE_EXE, else the newest %APPDATA%\Pebble\updates build.
"""
import os
import sys
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

IMAGE_BASE = 0x140000000


def find_exe():
    env = os.environ.get("PEBBLE_EXE")
    if env:
        return env
    root = os.path.join(os.environ.get("APPDATA", ""), "Pebble", "updates")
    builds = sorted((d for d in os.listdir(root) if d.isdigit()), key=int) if os.path.isdir(root) else []
    if not builds:
        sys.exit("no Pebble build found; set PEBBLE_EXE")
    return os.path.join(root, builds[-1], "Pebble", "Pebble.exe")


EXE = find_exe()

pe = pefile.PE(EXE, fast_load=True)
data = open(EXE, "rb").read()
md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = False

def disasm_range(start_va, end_va):
    rva_s = start_va - IMAGE_BASE
    off = pe.get_offset_from_rva(rva_s)
    code = data[off:off + (end_va - start_va)]
    print(f"\n=== {start_va:#x} .. {end_va:#x} ===")
    for ins in md.disasm(code, start_va):
        print(f"  {ins.address:#012x}: {ins.bytes.hex(' '):<24} {ins.mnemonic} {ins.op_str}")

ranges = sys.argv[1:]
if not ranges:
    ranges = ["0x14006a040:0x14006a1e0", "0x1402acb80:0x1402acd40"]
for r in ranges:
    a, b = r.split(":")
    disasm_range(int(a, 16), int(b, 16))
