import re, json

data = open(r".\Pebble.exe", "rb").read()
out = r".\_re\extracted\embedded_tables.jsonl"

def scan(data, start, open_ch, close_ch):
    """Return end index of the balanced object/array starting at `start`."""
    depth = 0
    i = start
    in_str = False
    esc = False
    while i < len(data) and i - start < 4000:
        c = data[i]
        if in_str:
            if esc:
                esc = False
            elif c == 0x5C:  # backslash
                esc = True
            elif c == 0x22:  # quote
                in_str = False
        else:
            if c == 0x22:
                in_str = True
            elif c == open_ch:
                depth += 1
            elif c == close_ch:
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return None

rows = []
for m in re.finditer(rb'\{"id":', data):
    end = scan(data, m.start(), 0x7B, 0x7D)
    if end is None:
        continue
    raw = data[m.start():end + 1].decode("latin-1", "replace")
    try:
        json.loads(raw)
        rows.append(raw)
    except Exception:
        pass

for m in re.finditer(rb'\["ore-', data):
    end = scan(data, m.start(), 0x5B, 0x5D)
    if end is None:
        continue
    raw = data[m.start():end + 1].decode("latin-1", "replace")
    try:
        json.loads(raw)
        rows.append(raw)
    except Exception:
        pass

seen = set()
uniq = [r for r in rows if not (r in seen or seen.add(r))]
open(out, "w", encoding="utf-8").write("\n".join(uniq))
print("rows:", len(rows), "unique:", len(uniq))
