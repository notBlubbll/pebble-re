"""str_at.py — print NUL-terminated string(s) at VA(s). Usage: python str_at.py 0x141f3c47c ..."""
import sys, pefile
EXE = r"C:\Users\502ch\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe"
IMAGE_BASE = 0x140000000
pe = pefile.PE(EXE, fast_load=True)
data = open(EXE, "rb").read()
for a in sys.argv[1:]:
    va = int(a, 16)
    off = pe.get_offset_from_rva(va - IMAGE_BASE)
    end = data.index(b"\0", off)
    print(f"{va:#x}: {data[off:end]!r}")
