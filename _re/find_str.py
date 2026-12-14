"""find_str.py — find ASCII literal in exe, print VAs + xrefs (rel32 lea/cmp). Usage: python find_str.py mirror"""
import sys, struct
import pefile
EXE = r"C:\Users\502ch\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe"
IMAGE_BASE = 0x140000000
pe = pefile.PE(EXE, fast_load=True)
data = open(EXE, "rb").read()
needle = sys.argv[1].encode()
sec = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".text")
base_va = IMAGE_BASE + sec.VirtualAddress
off = sec.PointerToRawData
code = data[off:off + sec.SizeOfRawData]
# literal occurrences in whole file
pos = 0
locs = []
while True:
    i = data.find(needle, pos)
    if i < 0: break
    locs.append(i)
    pos = i + 1
print(f"literal '{sys.argv[1]}' at file offsets:", [hex(l) for l in locs[:20]])
for l in locs[:20]:
    for s in pe.sections:
        if s.PointerToRawData <= l < s.PointerToRawData + s.SizeOfRawData:
            print(f"  section {s.Name.rstrip(b'00').decode()} va {IMAGE_BASE + s.VirtualAddress + (l - s.PointerToRawData):#x}")
# xrefs: lea reg,[rip+disp32] targeting any literal VA
lit_vas = set()
for l in locs:
    for s in pe.sections:
        if s.PointerToRawData <= l < s.PointerToRawData + s.SizeOfRawData and s.Name.rstrip(b"\0") != b".text":
            lit_vas.add(IMAGE_BASE + s.VirtualAddress + (l - s.PointerToRawData))
hits = 0
for i in range(len(code) - 7):
    if code[i] == 0x48 or code[i] == 0x4c:  # lea with REX.W
        if code[i+1] == 0x8d:
            rel = struct.unpack_from("<i", code, i + 3)[0]
            site = base_va + i
            tgt = site + 7 + rel
            if tgt in lit_vas:
                print(f"  lea xref {site:#x} -> {tgt:#x}")
                hits += 1
print(f"{hits} lea xrefs")
