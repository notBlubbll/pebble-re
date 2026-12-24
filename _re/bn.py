"""One-shot CLI over bnlib. For repeated queries use bn_server.py instead.

    <install>\\plugins\\python\\python.exe _re\\bn.py hlil Pebble.exe 0x140001020
    ... bn.py funcs Pebble.exe gpu
    ... bn.py strings Pebble.exe PEBBLE_GPU
    ... bn.py xrefs Pebble.exe 0x140ab7de0
    ... bn.py dump Pebble.exe _re\\decompiled 0x140ab7de0 0x140b0dfe0
    ... bn.py status
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib


ADDR_COMMANDS = ("hlil", "mlil", "disasm", "xrefs")


def parse_addr(cmd, arg):
    """Parse the first argument as an address only for address commands."""
    if cmd not in ADDR_COMMANDS:
        return None
    if not arg:
        raise ValueError(f"{cmd} needs an address")
    return int(arg[0], 0)


def parse_dump_args(arg):
    """Split `dump` arguments into (output directory, address list)."""
    if not arg:
        raise ValueError("dump needs an output directory")
    return arg[0], [int(a, 0) for a in arg[1:]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["hlil", "mlil", "disasm", "funcs", "xrefs", "strings", "dump", "status"])
    ap.add_argument("target", nargs="?")
    ap.add_argument("arg", nargs="*")
    ap.add_argument("--no-analysis", action="store_true")
    args = ap.parse_args()

    if args.cmd == "status":
        print("install:", bnlib.BN_INSTALL)
        print("license:", bnlib.license_email())
        return 0

    if not args.target:
        ap.error("target required")
    addr = parse_addr(args.cmd, args.arg)

    with bnlib.open_session(args.target, update_analysis=not args.no_analysis) as s:
        if args.cmd in ("hlil", "mlil"):
            print(s.decompile(addr, args.cmd))
        elif args.cmd == "disasm":
            print(s.disasm(addr))
        elif args.cmd == "funcs":
            print("\n".join(s.funcs(args.arg[0] if args.arg else None)))
        elif args.cmd == "xrefs":
            print("\n".join(s.xrefs(addr)) or "(no refs)")
        elif args.cmd == "strings":
            print("\n".join(s.strings(args.arg[0])))
        elif args.cmd == "dump":
            out_dir, addrs = parse_dump_args(args.arg)
            for path in s.dump(out_dir, addrs):
                print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
