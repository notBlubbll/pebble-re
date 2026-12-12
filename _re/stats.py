import json, re, collections

rows = [l for l in open(r".\_re\extracted\embedded_tables.jsonl", encoding="utf-8") if l.strip()]
cat = collections.Counter()
for l in rows:
    m = re.search(r'"category":\s?"([a-z]+)"', l)
    if m:
        cat[m.group(1)] += 1
    elif l.startswith('["ore-'):
        cat["ore-table"] += 1
    elif '"id": "gear-effect' in l:
        cat["gear-effect"] += 1
print("categories:", cat.most_common(25))
print("total rows:", len(rows))

c = collections.Counter()
for l in open(r".\_re\extracted\source_modules.txt"):
    m = re.match(r"\s*\d+\s+src/([^/]+)/", l)
    c[m.group(1) if m else "src/*.rs (root)"] += 1
print("\nmodule groups:")
for k, v in c.most_common():
    print(f"{v:4d}  {k}")
