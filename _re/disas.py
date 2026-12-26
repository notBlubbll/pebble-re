"""Disassemble a VA range of Pebble.exe with capstone (read-only, tiny memory).

    python _re/disas.py 0x140b49650 0x140b49d23
"""
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re")
from peoff import PE
import capstone

pe = PE(r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe")
start = int(sys.argv[1], 0)
end = int(sys.argv[2], 0)
off = pe.va2off(start)
if off is None:
    raise SystemExit(f"{start:#x} not mapped")
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = False
code = pe.data[off:off + (end - start)]
for insn in md.disasm(code, start):
    print(f"{insn.address:#x}  {insn.mnemonic} {insn.op_str}")
