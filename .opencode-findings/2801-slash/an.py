"""Scratch analysis helper for the 2801 slash-prefix port."""
import struct
import sys
import pefile

EXE2801 = r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe"
EXE2301 = r"C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe"


def load(path):
    data = open(path, 'rb').read()
    pe = pefile.PE(data=data, fast_load=True)
    return data, pe


def va_to_off(pe, va):
    return pe.get_offset_from_rva(va - pe.OPTIONAL_HEADER.ImageBase)


def cmd_bytes(path, va, n):
    data, pe = load(path)
    off = va_to_off(pe, va)
    b = data[off:off + n]
    print(hex(va), b.hex(), [b[i:i+8].hex() for i in range(0, len(b), 8)])


def cmd_dis(path, va, n):
    import capstone
    data, pe = load(path)
    off = va_to_off(pe, va)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    for insn in md.disasm(data[off:off + n], va):
        print('%x  %-8s %s' % (insn.address, insn.mnemonic, insn.op_str))
        if insn.mnemonic == 'ret':
            pass


def cmd_find_call(path, target, lo=0x140001000, hi=None):
    """Find e8 rel32 calls to target in .text."""
    data, pe = load(path)
    base = pe.OPTIONAL_HEADER.ImageBase
    text = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text')
    start = text.PointerToRawData
    raw = data[start:start + text.SizeOfRawData]
    hits = []
    i = 0
    while True:
        i = raw.find(b'\xe8', i)
        if i < 0:
            break
        rel = struct.unpack_from('<i', raw, i + 1)[0]
        insn_va = base + text.VirtualAddress + i
        if (insn_va + 5 + rel) == target:
            hits.append(insn_va)
        i += 1
    print(hex(target), [hex(h) for h in hits])


def cmd_find_bytes(path, hexbytes, lo=0x140001000, hi=None, limit=50):
    data, pe = load(path)
    base = pe.OPTIONAL_HEADER.ImageBase
    pat = bytes.fromhex(hexbytes)
    hits = []
    i = 0
    while True:
        i = data.find(pat, i)
        if i < 0:
            break
        try:
            va = base + pe.get_rva_from_offset(i)
        except Exception:
            va = None
        if va is not None and va >= lo:
            # only mapped inside a section
            hits.append((va, i))
        i += 1
        if len(hits) >= limit:
            break
    print(hexbytes, [hex(h[0]) for h in hits])


def cmd_find_str(path, s, limit=20):
    data, pe = load(path)
    base = pe.OPTIONAL_HEADER.ImageBase
    pat = s.encode() if isinstance(s, str) else s
    hits = []
    i = 0
    while True:
        i = data.find(pat, i)
        if i < 0:
            break
        try:
            va = base + pe.get_rva_from_offset(i)
            hits.append(va)
        except Exception:
            pass
        i += 1
    print(s, [hex(h) for h in hits[:limit]], 'total', len(hits))


def cmd_xrefs(path, va, limit=100):
    """Scan .text for rip-relative references to va (from instructions)."""
    import capstone
    data, pe = load(path)
    base = pe.OPTIONAL_HEADER.ImageBase
    text = next(s for s in pe.sections if s.Name.rstrip(b'\0') == b'.text')
    lo = base + text.VirtualAddress
    hi = lo + text.SizeOfRawData
    hits = []
    # scan for 4-byte disp that combined with following offset hits va.
    # For each candidate position p, the disp is at p, next instruction end = p+4 .. p+4+slack
    for p in range(text.PointerToRawData, text.PointerToRawData + text.SizeOfRawData - 4):
        disp = struct.unpack_from('<i', data, p)[0]
        va_after = base + pe.get_rva_from_offset(p) + 4
        if va_after + disp == va:
            # print context disassembly at p-4
            ctx = p - 4
            md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
            try:
                insns = list(md.disasm(data[ctx:ctx + 24], base + pe.get_rva_from_offset(ctx)))
            except Exception:
                insns = []
            txt = '; '.join('%x %s %s' % (i.address, i.mnemonic, i.op_str) for i in insns[:4])
            hits.append(txt)
            if len(hits) >= limit:
                break
    for h in hits:
        print(h)


def cmd_sections(path):
    data, pe = load(path)
    print('image base', hex(pe.OPTIONAL_HEADER.ImageBase))
    for s in pe.sections:
        print('%-8s VA=%#x VS=%#x RS=%#x raw=%#x ch=%#x endva=%#x' % (
            s.Name.rstrip(b'\0').decode(), s.VirtualAddress, s.Misc_VirtualSize,
            s.SizeOfRawData, s.PointerToRawData, s.Characteristics,
            pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress + s.Misc_VirtualSize))


if __name__ == '__main__':
    cmd = sys.argv[1]
    path = sys.argv[2]
    args = sys.argv[3:]
    if cmd == 'bytes':
        cmd_bytes(path, int(args[0], 16), int(args[1], 0))
    elif cmd == 'dis':
        cmd_dis(path, int(args[0], 16), int(args[1], 0))
    elif cmd == 'call':
        cmd_find_call(path, int(args[0], 16))
    elif cmd == 'find':
        cmd_find_bytes(path, args[0], limit=int(args[1]) if len(args) > 1 else 50)
    elif cmd == 'str':
        cmd_find_str(path, args[0])
    elif cmd == 'xrefs':
        cmd_xrefs(path, int(args[0], 16))
    elif cmd == 'sections':
        cmd_sections(path)
