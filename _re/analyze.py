import re, collections, glob, os

path = max(glob.glob(r".\_re\captures\session-*.log"), key=os.path.getmtime)
c = collections.Counter()
dirs = collections.Counter()
for l in open(path, encoding="utf-8", errors="replace"):
    m = re.search(r" ([CS]>[SC]) (\d+): ", l)
    if m:
        dirs[m.group(1)] += 1
    t = re.search(r'"type":"([a-z_]+)"', l)
    if t:
        c[t.group(1)] += 1
print("file:", path, "size:", os.path.getsize(path))
print("frames by dir:", dict(dirs))
print("types:")
for k, v in c.most_common(80):
    print(f"{v:5d} {k}")
