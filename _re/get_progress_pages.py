import json, re, gzip, base64

src = r".\_re\captures\session-20261212-224756.log"
pages, total = [], None
for l in open(src, encoding="utf-8", errors="replace"):
    m = re.search(r" S>C \d+: (\{\"type\":\"progress\".*)", l)
    if not m:
        continue
    try:
        obj = json.loads(m.group(1))
    except Exception:
        continue
    if total is None:
        total = obj["total"]
    if obj["total"] != total or obj["index"] != len(pages):
        break
    pages.append(obj)
    if len(pages) == total:
        break

open(r".\_re\progress_pages.json", "w", encoding="utf-8").write(json.dumps(pages))
print("pages:", len(pages), "total:", total)
for p in pages[:2]:
    raw = gzip.decompress(base64.b64decode(p["data"]))
    print(p["index"], len(raw), raw[:100])
