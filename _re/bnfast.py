"""Fast one-shot BN decompile/disasm without full analysis.

Usage (BN interpreter):
  <bnpy> _re/bnfast.py hlil 0x140cfc76f
  <bnpy> _re/bnfast.py disasm 0x140cfc70d 60
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib

BIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Pebble.exe")


def main():
    cmd = sys.argv[1]
    addr = int(sys.argv[2], 0)
    bnlib.init()
    s = bnlib.Session(BIN, update_analysis=False)
    try:
        if cmd == "hlil":
            print(s.decompile(addr, "hlil"))
        elif cmd == "mlil":
            print(s.decompile(addr, "mlil"))
        elif cmd == "disasm":
            n = int(sys.argv[3]) if len(sys.argv) > 3 else 40
            print(s.disasm(addr, n))
        elif cmd == "func":
            f = s.bv.get_function_at(addr) or next(iter(s.bv.get_functions_containing(addr)), None)
            print(hex(f.start), f.name, "size", hex(f.total_length) if f else None)
        elif cmd == "callers":
            for r in s.bv.get_code_refs(addr):
                fn = s.bv.get_function_at(r.address)
                print(hex(r.address), fn.name if fn else "?")
    finally:
        s.close()


if __name__ == "__main__":
    main()
