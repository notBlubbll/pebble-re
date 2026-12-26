import binaryninja as bn
import sys

EXE = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
OUT = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\bn_cmds.txt"

bv = bn.load(EXE)
print("loaded", bv.arch, bv.platform, file=open(OUT, "w"))
bv.update_analysis_and_wait()

KEYS = ("gamemode", "That command is unavailable", "help [page", "/help", "unknown command",
        "commands also opens", "op_teleport", "teleport_accept")

lines = []
fns = set()
for s in bv.get_strings():
    v = s.value
    if any(k in v for k in KEYS):
        lines.append(f"\nSTRING {s.start:#x} len={len(v)}: {v[:120]!r}")
        for ref in bv.get_code_refs(s.start):
            f = ref.function
            lines.append(f"  ref {ref.address:#x} fn={f.name if f else None} {f.start:#x}" if f else f"  ref {ref.address:#x} (no fn)")
            if f:
                fns.add(f)

lines.append(f"\n== {len(fns)} functions ==")
for f in sorted(fns, key=lambda x: x.start):
    lines.append(f"\n######## {f.name} @ {f.start:#x}")
    try:
        lines.append(str(f.hlil))
    except Exception as e:
        lines.append(f"hlil failed: {e!r}")

open(OUT, "w", encoding="utf-8").write("\n".join(lines))
print("done", len(fns))
