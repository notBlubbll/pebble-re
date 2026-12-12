import re, os, json, collections

EXE = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
OUT = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\extracted"
os.makedirs(OUT, exist_ok=True)
data = open(EXE, "rb").read()

def printable(blob: bytes) -> str:
    txt = blob.decode("latin-1")
    out = []
    for ch in txt:
        o = ord(ch)
        out.append(ch if (o in (9, 10) or 32 <= o < 127) else "\x00")
    return re.sub(r"\x00{2,}", "\n", "".join(out))

# ---- 1. WGSL shader modules -------------------------------------------------
anchors = [m.start() for m in re.finditer(rb"@(vertex|fragment|compute)\b", data)]
anchors += [m.start() for m in re.finditer(rb"fn (vs|fs|cs)_[a-z0-9_]+\s*\(", data)]
anchors = sorted(set(anchors))

clusters = []
for a in anchors:
    if clusters and a - clusters[-1][-1] < 24000:
        clusters[-1].append(a)
    else:
        clusters.append([a])

manifest = []
for i, cl in enumerate(clusters):
    lo = max(0, cl[0] - 2500)
    hi = min(len(data), cl[-1] + 2500)
    blob = data[lo:hi]
    txt = printable(blob)
    path = os.path.join(OUT, f"shader_{i:02d}_0x{lo:x}.wgsl")
    with open(path, "w", encoding="utf-8", errors="replace") as f:
        f.write(f"// extracted bytes 0x{lo:x}..0x{hi:x} of Pebble.exe\n")
        f.write(txt)
    manifest.append({"file": os.path.basename(path), "offset": hex(lo), "entrypoints": len(cl)})

print("shader clusters:", len(clusters), "anchors:", len(anchors))

# ---- 2. embedded JSON tables ------------------------------------------------
json_lines = []
for m in re.finditer(rb'\{"id":\s?"[^"\n]{1,120}"', data):
    start = m.start()
    end = data.find(b"\n", start)
    if end < 0:
        continue
    line = data[start:end].decode("latin-1", "replace")
    if line.count('"') >= 6 and len(line) > 40:
        json_lines.append(line.strip())
# ore table rows
for m in re.finditer(rb'\["ore-[^\]\n]{20,400}\]', data):
    json_lines.append(m.group(0).decode("latin-1", "replace").strip())

seen = set()
uniq = [l for l in json_lines if not (l in seen or seen.add(l))]
with open(os.path.join(OUT, "embedded_tables.jsonl"), "w", encoding="utf-8") as f:
    f.write("\n".join(uniq))
print("json rows:", len(uniq))

# ---- 3. source-file map from panic locations -------------------------------
src = collections.Counter(m.group(1).decode() for m in re.finditer(rb"(src/[a-z0-9_/]+\.rs)", data))
with open(os.path.join(OUT, "source_modules.txt"), "w", encoding="utf-8") as f:
    for name, n in sorted(src.items()):
        f.write(f"{n:4d}  {name}\n")
print("source modules:", len(src))

json.dump(manifest, open(os.path.join(OUT, "shaders_manifest.json"), "w"), indent=1)
print("done ->", OUT)
