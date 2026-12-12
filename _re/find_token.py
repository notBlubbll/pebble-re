import os, glob

needle = b"44739deb"
root = os.path.expandvars(r"%APPDATA%\Pebble")
for dirpath, dirs, files in os.walk(root):
    for f in files:
        p = os.path.join(dirpath, f)
        try:
            if os.path.getsize(p) > 50_000_000:
                continue
            data = open(p, "rb").read()
        except Exception:
            continue
        i = data.find(needle)
        if i >= 0:
            print(p, hex(i))
            print(repr(data[max(0, i - 80):i + 80]))
