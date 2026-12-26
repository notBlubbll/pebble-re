import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib

ADDRS = [0x142157c70, 0x1421d208a, 0x141f40b88, 0x141f1a10c, 0x141f40f3d, 0x1421565a6]

def main():
    with bnlib.open_session(sys.argv[1], update_analysis=True) as s:
        bv = s.bv
        funcs = {}
        for a in ADDRS:
            print("=== refs to %#x" % a)
            for r in bv.get_code_refs(a):
                f = bv.get_function_at(r.address)
                print("   from %#x  func %s @%#x" % (r.address, f.name if f else "?", f.start if f else 0))
                if f:
                    funcs[f.start] = f
            for r in bv.get_data_refs(a):
                print("   data ref %#x" % r)
        print("### FUNCS", len(funcs))
        for st, f in funcs.items():
            try:
                il = f.hlil
            except Exception as e:
                print("## %#x failed %s" % (st, e)); continue
            print("### %#x %s" % (st, f.name))
            if il:
                print("\n".join(str(x) for x in il.instructions))

if __name__ == "__main__":
    main()
