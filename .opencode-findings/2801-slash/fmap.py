"""Sequence-align a 2301 function with its 2801 twin; map addresses."""
import difflib
import json
import re
import sys
import pefile
import capstone

EXE2801 = r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe"
EXE2301 = r"C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe"


def disasm(path, lo, hi):
    data = open(path, 'rb').read()
    pe = pefile.PE(data=data, fast_load=True)
    off = pe.get_offset_from_rva(lo - pe.OPTIONAL_HEADER.ImageBase)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    return list(md.disasm(data[off:off + (hi - lo)], lo))


def norm(insn):
    s = insn.mnemonic + ' ' + insn.op_str
    s = re.sub(r'0x[0-9a-fA-F]+', '#', s)
    s = re.sub(r'\b\d+\b', '#', s)
    return s


def main():
    old_lo, old_hi, new_lo, new_hi = (int(x, 16) for x in sys.argv[1:5])
    old = disasm(EXE2301, old_lo, old_hi)
    new = disasm(EXE2801, new_lo, new_hi)
    on = [norm(i) for i in old]
    nn = [norm(i) for i in new]
    sm = difflib.SequenceMatcher(None, on, nn, autojunk=False)
    blocks = sm.get_matching_blocks()
    if len(sys.argv) > 5 and sys.argv[5] == '--blocks':
        for b in blocks:
            print('old %x..%x -> new %x..%x  (%d)' % (
                old[b.a].address, old[b.a + b.size - 1].address if b.size else 0,
                new[b.b].address if b.size else 0,
                new[b.b + b.size - 1].address if b.size else 0, b.size))
        return
    if len(sys.argv) > 5 and sys.argv[5] == '--range':
        lo, hi = int(sys.argv[6], 16), int(sys.argv[7], 16)
        for b in blocks:
            if not b.size:
                continue
            for k in range(b.size):
                ins = old[b.a + k]
                if lo <= ins.address < hi:
                    print('%x %-8s %-40s -> %x %s' % (
                        ins.address, ins.mnemonic, ins.op_str,
                        new[b.b + k].address, norm(new[b.b + k])))
        return
    if len(sys.argv) > 5:
        for a in sys.argv[5:]:
            t = int(a, 16)
            oi = next((i for i, ins in enumerate(old) if ins.address == t), None)
            if oi is None:
                print(hex(t), 'not in old function')
                continue
            found = None
            for b in blocks:
                if b.size and b.a <= oi < b.a + b.size:
                    found = new[b.b + (oi - b.a)]
                    break
            print(hex(t), old[oi].mnemonic, old[oi].op_str, '->',
                  (hex(found.address) + ' ' + found.mnemonic + ' ' + found.op_str) if found else 'UNMAPPED')


if __name__ == '__main__':
    main()
