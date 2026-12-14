"""disasm_visit.py — capstone disasm of /visit gate+arm and the mirror record arm.

Read-only over the installed exe. Usage:
  python disasm_visit.py <ranges...>   e.g. 0x14006a040:0x14006a1c0
"""
import sys
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64

EXE = r"C:\Users\502ch\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe"
IMAGE_BASE = 0x140000000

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
