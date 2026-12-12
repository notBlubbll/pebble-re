import re, os

data = open(r".\Pebble.exe", "rb").read()
out = r".\_re\extracted\panic_anchors.txt"

def clean(b):
    return re.sub(r"\x00+", " | ", "".join(chr(c) if 32 <= c < 127 or c in (9, 10) else "\x00" for c in b))

lines = []
for m in re.finditer(rb"src/[a-z0-9_/]+\.rs", data):
    lo = max(0, m.start() - 160)
    hi = min(len(data), m.end() + 160)
    ctx = clean(data[lo:hi]).replace("\n", " ")
    lines.append(f"0x{m.start():08x}  {m.group(0).decode()}\n    {ctx}\n")

seen = set()
with open(out, "w", encoding="utf-8") as f:
    for l in lines:
        key = l.split("\n")[1]
        if key in seen:
            continue
        seen.add(key)
        f.write(l + "\n")
print("anchors:", len(seen), "->", out)
