"""Disassemble a small window of the 2301 client (or any PE) with capstone.

usage: python disx.py <exe> <va> <byte-count>

Only the requested window is decoded and capstone's `detail` stays off: a whole
section with detail on retained every instruction and took 18.9 GB on 2026-12-21.
"""
import struct
import sys


def main():
    path, va, count = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3])
    import capstone
    data = open(path, 'rb').read()
    pe = struct.unpack_from('<I', data, 0x3C)[0]
    nsec = struct.unpack_from('<H', data, pe + 6)[0]
    opt = struct.unpack_from('<H', data, pe + 20)[0]
    base = struct.unpack_from('<Q', data, pe + 24 + 24)[0]
    so = pe + 24 + opt
    off = None
    for _ in range(nsec):
        vsize, sva, rsize, raw = struct.unpack_from('<IIII', data, so + 8)
        if base + sva <= va < base + sva + vsize:
            off = raw + va - base - sva
            break
        so += 40
    if off is None:
        raise SystemExit('va not in any section')
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    code = data[off:off + count]
    for insn in md.disasm(code, va):
        print('%x  %-8s %s' % (insn.address, insn.mnemonic, insn.op_str))


if __name__ == '__main__':
    main()
