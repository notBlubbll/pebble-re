"""VA <-> file offset helpers for Pebble.exe (PE32+)."""
import struct

IMAGE_BASE = 0x140000000


class PE:
    def __init__(self, path="Pebble.exe"):
        self.data = open(path, "rb").read()
        d = self.data
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        coff = pe + 4
        nsec = struct.unpack_from("<H", d, coff + 2)[0]
        optsz = struct.unpack_from("<H", d, coff + 16)[0]
        opt = coff + 20
        magic = struct.unpack_from("<H", d, opt)[0]
        dd = opt + (112 if magic == 0x20B else 96)
        self.image_base = struct.unpack_from("<Q", d, opt + 24)[0]
        self.sections = []
        so = opt + optsz
        for _ in range(nsec):
            name = d[so:so + 8].rstrip(b"\0").decode()
            vs, va, rs, rp = struct.unpack_from("<IIII", d, so + 8)
            self.sections.append((name, va, vs, rp, rs))
            so += 40

    def r2o(self, rva):
        for name, va, vs, rp, rs in self.sections:
            if va <= rva < va + max(vs, rs):
                return rva - va + rp
        return None

    def va2off(self, va):
        return self.r2o(va - self.image_base)

    def off2va(self, off):
        for name, va, vs, rp, rs in self.sections:
            if rp <= off < rp + rs:
                return va + (off - rp) + self.image_base
        return None

    def read_va(self, va, n):
        o = self.va2off(va)
        return None if o is None else self.data[o:o + n]

    def cstr(self, va, maxlen=200):
        o = self.va2off(va)
        if o is None:
            return None
        end = self.data.index(b"\0", o)
        return self.data[o:end][:maxlen]


if __name__ == "__main__":
    pe = PE()
    for s in pe.sections:
        print(s[0], hex(s[1]), hex(s[2]), hex(s[3]), hex(s[4]))
    for va in (0x14214664e, 0x14214656b, 0x1421466e5, 0x1421466eb, 0x14214640c,
               0x1421466f5, 0x1421466f9, 0x14212c199):
        print(hex(va), "->", pe.va2off(va) and hex(pe.va2off(va)), repr(pe.cstr(va, 12)))
