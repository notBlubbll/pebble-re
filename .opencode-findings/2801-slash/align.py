"""Align an instruction window from a 2301 function into its 2801 twin."""
import re
import sys
import pefile
import capstone

EXE2801 = r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe"
EXE2301 = r"C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe"


def load(path):
    data = open(path, 'rb').read()
    pe = pefile.PE(data=data, fast_load=True)
    return data, pe


def func_bytes(path, lo, hi):
    data, pe = load(path)
    off = pe.get_offset_from_rva(lo - pe.OPTIONAL_HEADER.ImageBase)
    return data[off:off + (hi - lo)]


def disasm(path, lo, hi):
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    out = []
    for insn in md.disasm(func_bytes(path, lo, hi), lo):
        out.append(insn)
    return out


def norm(insn):
    s = insn.mnemonic + ' ' + insn.op_str
    s = re.sub(r'0x[0-9a-fA-F]+', '#', s)
    s = re.sub(r'\b\d+\b', '#', s)
    return s


def main():
    old_lo = int(sys.argv[1], 16)
    old_hi = int(sys.argv[2], 16)
    target = int(sys.argv[3], 16)
    new_lo = int(sys.argv[4], 16)
    new_hi = int(sys.argv[5], 16)
    before = int(sys.argv[6]) if len(sys.argv) > 6 else 10
    after = int(sys.argv[7]) if len(sys.argv) > 7 else 30
    old = disasm(EXE2301, old_lo, old_hi)
    new = disasm(EXE2801, new_lo, new_hi)
    idx = next(i for i, ins in enumerate(old) if ins.address == target)
    window = [norm(ins) for ins in old[max(0, idx - before): idx + after]]
    new_norm = [norm(ins) for ins in new]
    print('OLD window (first %d):' % len(window))
    for k, w in enumerate(window):
        print('  ', hex(old[max(0, idx - before) + k].address), w)
    # find best matching position: search for longest subwindow match
    # use k-gram votes: take first 8 normalized instrs as seed, then score
    best = []
    for start in range(0, len(new_norm) - len(window) + 1):
        score = sum(1 for a, b in zip(window, new_norm[start:start + len(window)]) if a == b)
        if score >= len(window) * 0.6:
            best.append((score, start))
    best.sort(reverse=True)
    print('Candidates in new function:')
    for score, start in best[:10]:
        print('  score %d/%d at %s' % (score, len(window), hex(new[start].address)))
    if best:
        score, start = best[0]
        print('Best alignment:')
        for k, w in enumerate(window):
            ins = new[start + k]
            mark = ' ' if w == new_norm[start + k] else '!'
            oldins = old[max(0, idx - before) + k]
            print('%s %x %-8s %-40s | %x %-8s %s' % (
                mark, oldins.address, oldins.mnemonic, oldins.op_str,
                ins.address, ins.mnemonic, ins.op_str))


if __name__ == '__main__':
    main()
