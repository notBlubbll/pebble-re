r"""str_at.py — print string(s) at VA(s).

Many client strings are passed with an explicit length and are NOT NUL-terminated,
so accept an optional length:
  python str_at.py 0x141f3c47c        # read to the next NUL (may run into the next string)
  python str_at.py 0x141f3c47c:42     # exact 42 bytes

The exe is taken from PEBBLE_EXE, else the newest %APPDATA%\Pebble\updates build.
"""
import os
import sys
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
for a in sys.argv[1:]:
    arg, _, ln = a.partition(":")
    va = int(arg, 16)
    off = pe.get_offset_from_rva(va - IMAGE_BASE)
    if ln:
        end = off + int(ln, 0)
    else:
        end = data.find(b"\0", off)
        if end < 0:
            end = len(data)
    print(f"{va:#x}: {data[off:end]!r}")
