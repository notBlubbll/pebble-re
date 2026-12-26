"""Targeted scan for RIP-relative references to shop strings (read-only, fast).

Instead of disassembling the whole .text, scan for the LEA/MOV encodings that can
carry a RIP-relative disp32, decode them, and map each hit to its .pdata function.
"""
import struct

import capstone
import pefile

PATH = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
pe = pefile.PE(PATH, fast_load=True)
base = pe.OPTIONAL_HEADER.ImageBase
data = open(PATH, "rb").read()
secs = []
for s in pe.sections:
    secs.append((s.Name.rstrip(b"\0").decode("latin1"), base + s.VirtualAddress,
                 s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData, s.Misc_VirtualSize))


def off_to_va(off):
    for name, va, rva, raw, rawsize, vsize in secs:
        if raw <= off < raw + rawsize:
            return va + (off - raw)
    return None


def va_to_off(va):
    for name, sva, rva, raw, rawsize, vsize in secs:
        if sva <= va < sva + max(vsize, rawsize):
            return raw + (va - sva)
    return None


pdata = next((s for s in secs if s[0] == ".pdata"), None)
funcs = []
if pdata:
    _, pva, prva, praw, prsize, pvsize = pdata
    for i in range(0, min(prsize, pvsize), 12):
        b, e, u = struct.unpack_from("<III", data, praw + i)
        if b:
            funcs.append((base + b, base + e, base + u))
funcs.sort()
print("pdata functions:", len(funcs))


def func_at(va):
    lo, hi = 0, len(funcs) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        b, e, _ = funcs[mid]
        if va < b:
            hi = mid - 1
        elif va >= e:
            lo = mid + 1
        else:
            return funcs[mid]
    return None


needles = [
    b"shop_ask", b"shop_state", b"shop_grants",
    b"struct ShopGrant with 3 elements",
    b"struct ShopView with 5 elements",
    b"struct ShopDaily with 5 elements",
    b"struct ShopProduct with 10 elements",
    b"struct variant ServerMessage::ShopGrants with 1 element",
    b"struct variant ServerMessage::ShopState with 1 element",
]
targets = {}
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
print("target strings:")
for va, names in sorted(targets.items()):
    print(f"  {va:#x} {names}")

text = next(s for s in secs if s[0] == ".text")
tva, traw, trsize = text[1], text[3], text[4]
code = data[traw:traw + trsize]
md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
hits = []
# REX.W (48/4c/49/4d) + opcode 8d/8b/89/8c? then modrm with RIP base.
for i in range(len(code) - 7):
    if code[i] not in (0x48, 0x4C, 0x49, 0x4D):
        continue
    op = code[i + 1]
    if op not in (0x8D, 0x8B, 0x89, 0x8C, 0x03, 0x2B):
        continue
    modrm = code[i + 2]
    if (modrm & 0xC7) != 0x05:
        continue
    disp = struct.unpack_from("<i", code, i + 3)[0]
    insn_va = tva + i
    tgt = insn_va + 7 + disp
    if tgt in targets:
        fn = func_at(insn_va)
        insn = next(md.disasm(code[i:i + 10], insn_va), None)
        hits.append((insn_va, tgt, fn, insn, targets[tgt]))

print(f"\nhits: {len(hits)}")
for insn_va, tgt, fn, insn, names in hits:
    ftext = f"{fn[0]:#x}-{fn[1]:#x}" if fn else "?"
    itext = f"{insn.mnemonic} {insn.op_str}" if insn else "?"
    print(f"  {insn_va:#x} -> {tgt:#x} {names}  fn={ftext}  [{itext}]")
