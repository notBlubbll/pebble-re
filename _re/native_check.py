"""Differential harness for native mod ports: assembly stub vs compiled Rust.

For one hook it runs the same scenario twice and compares the observable
effects:

(a) the hand-assembled stub in unicorn, with the called game functions faked
    exactly like the existing ``_re/test_<mod>_1207.py`` oracle;
(b) the compiled Rust handler from ``pebble_native.dll`` via ctypes, with the
    same fake original routed through a CFUNCTYPE callback.

A port agent adds one entry to ``HOOKS`` with the two runners and the case
list.  See ``docs/tooling/NATIVE_MODS.md``.

    python -m _re.native_check
    python -m _re.native_check --hook some.hook
"""
import argparse
import ctypes
import struct
import sys

from mods.clientside.src import native_mods

# --------------------------------------------------------------------------
# Hook entries
#
# A port agent adds one entry per hook:
#
#   "some.hook": {"manifest_id": "some.hook",
#                 "cases": [("label", arg1, arg2)],
#                 "assembly": runner_using_the_python_stub,
#                 "native": loader_returning_a_runner,
#                 "compare": ("field", ...)}
# --------------------------------------------------------------------------
HOOKS = {}


def _run(hook_name, dll):
    spec = HOOKS[hook_name]
    assembly = spec["assembly"]
    native = spec["native"](dll)
    failures = 0
    print(f"{hook_name}: {len(spec['cases'])} case(s), compare {spec['compare']}")
    header = f"  {'case':28} {'field':10} {'assembly':12} {'native':12} result"
    print(header)
    for case in spec["cases"]:
        label, realm, kind = case
        expected = assembly(realm, kind)
        actual = native(realm, kind)
        for field in spec["compare"]:
            ok = expected[field] == actual[field]
            failures += not ok
            print(f"  {label:28} {field:10} {str(expected[field])[:12]:12} "
                  f"{str(actual[field])[:12]:12} {'PASS' if ok else 'FAIL'}")
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hook", action="append", default=[],
                        choices=sorted(HOOKS), help="hook to check (repeatable)")
    parser.add_argument("--dll", type=str, default=None,
                        help=f"pebble_native.dll (default: {native_mods.DLL})")
    args = parser.parse_args(argv)
    hooks = args.hook or sorted(HOOKS)
    dll = native_mods.build_dll(args.dll) if args.dll else native_mods.build_dll()
    failures = sum(_run(hook, dll) for hook in hooks)
    print("result:", "PASS" if failures == 0 else f"FAIL ({failures} field mismatch(es))")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
