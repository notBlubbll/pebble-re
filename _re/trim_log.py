import re, os

src = r".\_re\proxy.log"
out = r".\_re\captures\handshake.log"
os.makedirs(os.path.dirname(out), exist_ok=True)

lines = []
for l in open(src, encoding="utf-8", errors="replace"):
    l = l.rstrip("\n")
    if '"type":"progress"' in l:
        l = l[:120] + " …(gzip progress page)"
    if '"type":"roster"' in l:
        l = l[:260] + " …(roster truncated)"
    lines.append(l)

# keep the handshake and the join, cap the tail noise
keep = []
for l in lines:
    if '"poses_moving"' in l or '"type":"ping"' in l or '"type":"pong"' in l:
        continue
    keep.append(l)

open(out, "w", encoding="utf-8").write("\n".join(keep[:80]) + "\n")
print(len(keep), "lines ->", out)
