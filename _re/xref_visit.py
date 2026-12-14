r"""xref_visit.py — find rel32 branch/call xrefs to target VAs in .text.

Usage: python xref_visit.py 0x1402acc61 0x14006c145 ...
Scans whole .text for E8 (call), E9 (jmp), 0F 84/85/8c/8d/8e/8f (jcc) whose
rel32 resolves to a target. Prints site VA + surrounding bytes.

The exe is taken from PEBBLE_EXE, else the newest %APPDATA%\Pebble\updates build.
"""
import os
import sys
import struct
import pefile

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

targets = {int(a, 16) for a in sys.argv[1:]}
sec = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".text")
base_va = IMAGE_BASE + sec.VirtualAddress
off = sec.PointerToRawData
code = data[off:off + sec.SizeOfRawData]

hits = []
for i in range(len(code) - 5):
    b = code[i]
    rel = None
    if b in (0xE8, 0xE9):
        rel = struct.unpack_from("<i", code, i + 1)[0]
        site = base_va + i
        tgt = site + 5 + rel
        if tgt in targets:
            hits.append((site, "call" if b == 0xE8 else "jmp", tgt))
    elif b == 0x0F and code[i + 1] in (0x84, 0x85, 0x8c, 0x8d, 0x8e, 0x8f):
        rel = struct.unpack_from("<i", code, i + 2)[0]
        site = base_va + i
        tgt = site + 6 + rel
        if tgt in targets:
            hits.append((site, f"jcc{code[i+1]:02x}", tgt))

for site, kind, tgt in sorted(hits):
    ctx = code[site - base_va:site - base_va + 12].hex(" ")
    print(f"{site:#012x} {kind:8} -> {tgt:#x}   ctx: {ctx}")
print(f"total {len(hits)} xrefs for {sorted(hex(t) for t in targets)}")
