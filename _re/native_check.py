"""Differential harness for native mod ports: assembly stub vs compiled Rust.

For one hook it runs the same scenario twice and compares the observable
effects:

(a) the hand-assembled stub in unicorn, with the called game functions faked
    exactly like the existing ``_re/test_<mod>_1207.py`` oracle (or, for a hook
    with no assembly counterpart, an ``expected`` runner computes the answer);
(b) the compiled Rust handler from ``pebble_native.dll`` via ctypes.

One file per hook, discovered automatically:

* ``_re/native_checks/<mod>.py`` for pebble-re-owned native mods;
* ``<znw_pb-server>/mods/<mod>/native/native_check*.py`` for server-owned ones
  (discovered through the same extra-mod roots as the DLL build).

Each file defines ``HOOKS = {"<hook id>": {...}}`` with ``cases`` (``(label,
*inputs)`` tuples), ``native`` (``dll -> runner(*inputs) -> dict``),
``assembly`` or ``expected`` (``*inputs -> dict``) and ``compare`` (field
names).  Port agents never edit this file or another mod's check.

    python -m _re.native_check                 # every discovered hook
    python -m _re.native_check --all
    python -m _re.native_check --hook chat_notice.immune
"""
import argparse
import importlib
import importlib.util
from pathlib import Path
import sys

from mods.clientside.src import native_mods

CHECKS_DIR = Path(__file__).resolve().parent / "native_checks"
# Shared helpers, not hook definitions.
SKIP_FILES = {"__init__.py", "common.py"}


def _import_file(name, path):
    """Import one check file by absolute path under a synthetic module name."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"{path}: not a loadable Python module")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def check_sources(environ=None):
    """``[(module name, path, source label)]`` in discovery order."""
    sources = []
    if CHECKS_DIR.is_dir():
        for path in sorted(CHECKS_DIR.glob("*.py")):
            if path.name in SKIP_FILES:
                continue
            sources.append((f"_re.native_checks.{path.stem}", path,
                            f"pebble-re: _re/native_checks/{path.name}"))
    for mod_dir, origin in native_mods.native_mod_dirs(environ):
        for path in sorted((mod_dir / "native").glob("native_check*.py")):
            sources.append((f"pebble_native_check_{mod_dir.name}_{path.stem}", path,
                            f"{origin}: mods/{mod_dir.name}/native/{path.name}"))
    return sources


def discover(environ=None):
    """``{hook id: spec}`` from every discovered check file."""
    hooks = {}
    for name, path, source in check_sources(environ):
        module = (importlib.import_module(name) if name.startswith("_re.native_checks.")
                  else _import_file(name, path))
        entries = getattr(module, "HOOKS", {})
        if not isinstance(entries, dict):
            raise SystemExit(f"{path}: HOOKS must be a dict of hook id -> spec")
        for hook_id, spec in entries.items():
            if hook_id in hooks:
                raise SystemExit(f"duplicate native check for {hook_id} ({source})")
            spec = dict(spec)
            spec.setdefault("source", source)
            hooks[hook_id] = spec
    return hooks


def _run(hook_name, spec, dll):
    native = spec["native"](dll)
    assembly = spec.get("assembly")
    expected_fn = spec.get("expected")
    if assembly is None and expected_fn is None:
        raise SystemExit(f"{hook_name}: needs an 'assembly' or 'expected' runner")
    failures = 0
    print(f"{hook_name}: {len(spec['cases'])} case(s), compare {spec['compare']} "
          f"[{spec.get('source', '?')}]")
    print(f"  {'case':28} {'field':10} {'expected':12} {'native':12} result")
    for case in spec["cases"]:
        label, *inputs = case
        expected = assembly(*inputs) if assembly else expected_fn(*inputs)
        actual = native(*inputs)
        for field in spec["compare"]:
            ok = expected.get(field) == actual.get(field)
            failures += not ok
            print(f"  {label:28} {field:10} {str(expected.get(field))[:12]:12} "
                  f"{str(actual.get(field))[:12]:12} {'PASS' if ok else 'FAIL'}")
    return failures


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--hook", action="append", default=[],
                        help="hook to check (repeatable; default: every discovered hook)")
    parser.add_argument("--all", action="store_true",
                        help="run every discovered hook (the default)")
    parser.add_argument("--dll", type=str, default=None,
                        help=f"pebble_native.dll (default: {native_mods.DLL})")
    args = parser.parse_args(argv)
    hooks = discover()
    if not hooks:
        print("no native checks discovered")
        return 0
    unknown = [hook for hook in args.hook if hook not in hooks]
    if unknown:
        parser.error(f"unknown hook(s): {', '.join(unknown)}; "
                     f"known: {', '.join(sorted(hooks))}")
    selected = args.hook or sorted(hooks)
    dll = Path(args.dll) if args.dll else native_mods.build_dll()
    failures = sum(_run(hook, hooks[hook], dll) for hook in selected)
    print("result:", "PASS" if failures == 0 else f"FAIL ({failures} field mismatch(es))")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
