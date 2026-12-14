r"""find_str.py — find ASCII literal in exe, print VAs + xrefs (rel32 lea). Usage: python find_str.py mirror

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
needle = sys.argv[1].encode()
sec = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".text")
base_va = IMAGE_BASE + sec.VirtualAddress
off = sec.PointerToRawData
code = data[off:off + sec.SizeOfRawData]


def sec_name(s):
    return s.Name.rstrip(b"\0").decode(errors="replace")


# literal occurrences in whole file
pos = 0
locs = []
while True:
    i = data.find(needle, pos)
    if i < 0:
        break
    locs.append(i)
    pos = i + 1
print(f"literal '{sys.argv[1]}' at file offsets:", [hex(l) for l in locs[:20]])
for l in locs[:20]:
    for s in pe.sections:
        if s.PointerToRawData <= l < s.PointerToRawData + s.SizeOfRawData:
            print(f"  section {sec_name(s)} va {IMAGE_BASE + s.VirtualAddress + (l - s.PointerToRawData):#x}")

# xrefs: lea reg,[rip+disp32] targeting any literal VA outside .text
lit_vas = set()
for l in locs:
    for s in pe.sections:
        if s.PointerToRawData <= l < s.PointerToRawData + s.SizeOfRawData and s.Name.rstrip(b"\0") != b".text":
            lit_vas.add(IMAGE_BASE + s.VirtualAddress + (l - s.PointerToRawData))
hits = 0
for i in range(len(code) - 7):
    if code[i] in (0x48, 0x49, 0x4c, 0x4d) and code[i + 1] == 0x8d:  # lea with any REX prefix
        rel = struct.unpack_from("<i", code, i + 3)[0]
        site = base_va + i
        tgt = site + 7 + rel
        if tgt in lit_vas:
            print(f"  lea xref {site:#x} -> {tgt:#x}")
            hits += 1
print(f"{hits} lea xrefs")
