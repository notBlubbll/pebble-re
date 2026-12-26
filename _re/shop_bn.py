"""Binary Ninja headless shop investigation for Pebble.exe (read-only)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib

PATH = r"C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decompiled")

NEEDLES = [
    b"shop_ask", b"shop_state", b"shop_grants",
    b"struct ShopGrant with 3 elements",
    b"struct ShopView with 5 elements",
    b"struct ShopDaily with 5 elements",
    b"struct ShopProduct with 10 elements",
    b"struct variant ServerMessage::ShopGrants with 1 element",
    b"struct variant ServerMessage::ShopState with 1 element",
]


def all_data(bv, needle, limit=50):
    out = []
    addr = bv.start
    while len(out) < limit:
        addr = bv.find_next_data(addr, needle)
        if addr is None:
            break
        out.append(addr)
        addr += 1
    return out


def main():
    with bnlib.open_session(PATH) as s:
        bv = s.bv
        print("functions:", len(bv.functions), flush=True)
        funcs = {}
        for needle in NEEDLES:
            for va in all_data(bv, needle):
                refs = list(bv.get_code_refs(va))
                drefs = list(bv.get_data_refs(va))
                print(f"{needle!r} @ {va:#x}: code_refs={[hex(r.address) for r in refs]} data_refs={[hex(d) for d in drefs]}", flush=True)
                for r in refs:
                    fn = bv.get_function_at(r.address) or next(iter(bv.get_functions_containing(r.address)), None)
                    if fn is not None:
                        funcs.setdefault(fn.start, (fn, set()))[1].add(needle.decode())
        print("\nfunctions:", flush=True)
        for start in sorted(funcs):
            fn, names = funcs[start]
            print(f"  {start:#x} {fn.name} refs={sorted(names)}", flush=True)
            safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in fn.name)
            path = os.path.join(OUT, f"shop_{safe}__{start:x}.c")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(f"// {fn.name} @ {start:#x} refs={sorted(names)}\n")
                fh.write(str(fn.hlil))
            print("    wrote", path, flush=True)


if __name__ == "__main__":
    main()
