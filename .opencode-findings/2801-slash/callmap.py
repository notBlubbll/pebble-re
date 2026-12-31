"""Map 2301 call sites (by target) in a function to their 2801 twins."""
import difflib
import re
import struct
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


def call_target(insn):
    if insn.mnemonic == 'call':
        try:
            return int(insn.op_str, 16)
        except ValueError:
            return None
    return None


def main():
    old_lo, old_hi, new_lo, new_hi = (int(x, 16) for x in sys.argv[1:5])
    old = disasm(EXE2301, old_lo, old_hi)
    new = disasm(EXE2801, new_lo, new_hi)
    on = [norm(i) for i in old]
    nn = [norm(i) for i in new]
    sm = difflib.SequenceMatcher(None, on, nn, autojunk=False)
    blocks = sm.get_matching_blocks()
    for t in sys.argv[5:]:
        target = int(t, 16)
        sites = [i for i, ins in enumerate(old) if call_target(ins) == target]
        print('target %s: %d 2301 call sites' % (hex(target), len(sites)))
        for oi in sites:
            found = None
            for b in blocks:
                if b.size and b.a <= oi < b.a + b.size:
                    found = new[b.b + (oi - b.a)]
                    break
            if found is None:
                print('  %s UNMAPPED' % hex(old[oi].address))
            else:
                print('  %s -> %s %s %s' % (hex(old[oi].address), hex(found.address),
                                               found.mnemonic, found.op_str))


if __name__ == '__main__':
    main()
