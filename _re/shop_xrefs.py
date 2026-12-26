"""Find code xrefs to shop-related strings in Pebble.exe via capstone (read-only)."""
import sys

import capstone
import pefile

PATH = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
pe = pefile.PE(PATH, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
secs = []
for s in pe.sections:
    name = s.Name.rstrip(b"\0").decode("latin1")
    secs.append((name, base + s.VirtualAddress, s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData, s.Misc_VirtualSize))
text = next(s for s in secs if s[0] == ".text")
data = open(PATH, "rb").read()


def off_to_va(off):
    for name, va, rva, raw, rawsize, vsize in secs:
        if raw <= off < raw + rawsize:
            return va + (off - raw)
    return None


targets = {}
needles = [
    b"shop_ask", b"shop_state", b"shop_grants", b"ShopGrant", b"ShopView",
    b"ShopDaily", b"ShopProduct", b"struct ShopGrant with 3 elements",
    b"struct ShopView with 5 elements", b"struct ShopDaily with 5 elements",
    b"struct ShopProduct with 10 elements",
    b"struct variant ServerMessage::ShopGrants with 1 element",
    b"struct variant ServerMessage::ShopState with 1 element",
]
for n in needles:
    start = 0
    while True:
        i = data.find(n, start)
        if i < 0:
            break
        va = off_to_va(i)
        if va is not None:
            targets.setdefault(va, []).append(n.decode())
        start = i + 1

print("string VAs:")
for va, names in sorted(targets.items()):
    print(f"  {va:#x}  {names}")

text_va, text_raw, text_size = text[1], text[3], text[4]
code = data[text_raw:text_raw + text_size]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
md.detail = True
hits = []
for insn in md.disasm(code, text_va):
    for op in insn.operands:
        tgt = None
        if op.type == capstone.x86.X86_OP_MEM and op.mem.base == capstone.x86.X86_REG_RIP:
            tgt = insn.address + insn.size + op.mem.disp
        elif op.type == capstone.x86.X86_OP_IMM:
            tgt = op.imm
        if tgt in targets:
            hits.append((insn.address, tgt, insn.mnemonic + " " + insn.op_str, targets[tgt]))

print(f"\nxrefs ({len(hits)}):")
for addr, tgt, text_, names in hits:
    print(f"  {addr:#x} -> {tgt:#x} {names}  [{text_}]")
