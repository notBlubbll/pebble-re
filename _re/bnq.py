"""Ad-hoc BN queries: search decompiled HLIL for a literal, list refs."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib

def main():
    cmd = sys.argv[1]
    with bnlib.open_session(sys.argv[2], update_analysis=True) as s:
        bv = s.bv
        if cmd == "refs":
            a = int(sys.argv[3], 0)
            print("code refs:", [hex(r.address) for r in bv.get_code_refs(a)])
            print("data refs:", [hex(r) for r in bv.get_data_refs(a)])
        elif cmd == "hlilsearch":
            needle = sys.argv[3]
            n = 0
            for f in bv.functions:
                try:
                    il = f.hlil
                except Exception:
                    continue
                if il is None:
                    continue
                txt = "\n".join(str(x) for x in il.instructions)
                if needle in txt:
                    print("=== %s @%#x" % (f.name, f.start))
                    n += 1
                    if n >= int(sys.argv[4] if len(sys.argv) > 4 else 20):
                        break
        elif cmd == "disasm":
            a = int(sys.argv[3], 0)
            for _ in range(int(sys.argv[4])):
                t = bv.get_disassembly(a)
                if not t:
                    break
                print(hex(a), t)
                a += bv.get_instruction_length(a) or 1
        elif cmd == "funcs":
            q = sys.argv[3].lower()
            for f in bv.functions:
                if q in f.name.lower():
                    print(hex(f.start), f.name)
        elif cmd == "callers":
            a = int(sys.argv[3], 0)
            for r in bv.get_code_refs(a):
                f = bv.get_function_at(r.address)
                print(hex(r.address), f.name if f else "?")

if __name__ == "__main__":
    main()
