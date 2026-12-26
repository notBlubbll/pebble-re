"""Static shop string/embedded-JSON probe for Pebble.exe (read-only)."""
import json
import re
import sys

PATH = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
data = open(PATH, "rb").read()


def runs(off, before=600, after=900):
    s = max(0, off - before)
    e = min(len(data), off + after)
    out = []
    pos = s
    run = []
    run_start = s
    for b in data[s:e]:
        if 32 <= b < 127:
            if not run:
                run_start = pos
            run.append(chr(b))
        else:
            if run:
                out.append((run_start, "".join(run)))
                run = []
        pos += 1
    if run:
        out.append((run_start, "".join(run)))
    return out


def show(off, before=600, after=900):
    print(f"=== window around {off:#x} ===")
    for start, text in runs(off, before, after):
        print(f"{start:#x}  {text!r}")


def extract_shop_items():
    anchor = data.find(b'"spin": "/assets/shop/spin')
    if anchor < 0:
        print("shop-items anchor not found")
        return None
    end = data.find(b"products", anchor)
    region = data[max(0, anchor - 40000):end]
    dec = region.decode("latin1")
    for i in range(len(dec) - 1, -1, -1):
        if dec[i] == "{":
            try:
                obj = json.loads(dec[i:])
            except Exception:
                continue
            start = max(0, anchor - 40000) + i
            print(f"shop-items JSON start {start:#x}, end {end:#x}, keys={list(obj)}")
            return obj
    print("no valid JSON found")
    return None


if __name__ == "__main__":
    for spec in sys.argv[1:]:
        if spec == "items":
            obj = extract_shop_items()
            if obj:
                print(json.dumps(obj, indent=1)[:12000])
        else:
            show(int(spec, 0))
