#!/usr/bin/env python3
"""Apply `_re/rust_source_map.json` names/comments to a Binary Ninja database.

Every function that references a Rust panic `Location` static gets the name of
its first-party source site (`src_loadbar_rs_246`) plus a comment listing every
(source file:line:col, reference address) recorded for it. This turns an opaque
`sub_1405c0dc0` into a readable module label before decompiling.

Run with the BN interpreter (see AGENTS.md):

    <bn>\\plugins\\python\\python.exe _re\\bn_name_from_map.py --exe Pebble.exe --limit 20
    <bn>\\plugins\\python\\python.exe _re\\bn_name_from_map.py --exe Pebble.exe --save _re\\pebble-rustmap.bndb

Opening the 45 MB PE cold takes ~15 min; reusing a saved `.bndb` is fast:

    <bn>\\plugins\\python\\python.exe _re\\bn_name_from_map.py --exe _re\\pebble-rustmap.bndb --limit 0
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bnlib  # noqa: E402

DEFAULT_MAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rust_source_map.json")


def location_comment(info):
    lines = ["rust source map:"]
    for loc in info["locations"]:
        lines.append(f"  {loc['file']}:{loc['line']}:{loc['col']} (ref {loc['at']})")
    return "\n".join(lines)


def apply_map(session, mapping, limit=None, dry_run=False):
    """Rename/annotate functions. Returns (applied, skipped)."""
    applied = skipped = 0
    items = sorted(mapping["functions"].items(), key=lambda kv: int(kv[0], 16))
    for va, info in items:
        if limit is not None and applied >= limit:
            break
        addr = int(va, 16)
        func = session.bv.get_function_at(addr)
        if func is None:
            skipped += 1
            print(f"  skip {va}: no function at that address")
            continue
        if dry_run:
            print(f"  {va}  {func.name} -> {info['name']}")
        else:
            try:
                func.name = info["name"]
            except Exception as exc:  # noqa: BLE001 - duplicate names etc.
                print(f"  name failed {va}: {exc}")
                skipped += 1
                continue
            try:
                func.comment = location_comment(info)
            except Exception as exc:  # noqa: BLE001 - fall back to an address comment
                print(f"  comment via function failed {va}: {exc}; using address comment")
                session.bv.set_comment_at(addr, location_comment(info))
        applied += 1
    return applied, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exe", default=None,
                    help="PE or saved .bndb to open (default: Pebble.exe in the repo root)")
    ap.add_argument("--map", default=DEFAULT_MAP, help=f"map JSON (default: {DEFAULT_MAP})")
    ap.add_argument("--build", default=None,
                    help="registry build id (e.g. 2301): uses the build's exe "
                         "and _re/rust_source_map_<id>.json")
    ap.add_argument("--limit", type=int, default=None, help="rename at most N functions")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--save", default=None, help="save the database to this .bndb path")
    args = ap.parse_args(argv)
    if args.build:
        import os
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if repo not in sys.path:
            sys.path.insert(0, repo)
        from mods.clientside.src import builds
        build = builds.by_id(args.build)
        args.exe = args.exe or (str(build.find_exe()) if build.find_exe() else None)
        if args.map == DEFAULT_MAP:
            args.map = os.path.join("_re", f"rust_source_map_{build.id}.json")

    exe = args.exe or os.path.join(os.getcwd(), "Pebble.exe")
    if not os.path.isfile(exe):
        print(f"ERROR: {exe} not found", file=sys.stderr)
        return 2
    with open(args.map, encoding="utf-8") as fh:
        mapping = json.load(fh)

    update = not exe.lower().endswith(".bndb")
    session = bnlib.open_session(exe, update_analysis=update)
    try:
        applied, skipped = apply_map(session, mapping, args.limit, args.dry_run)
        print(f"applied={applied} skipped={skipped}")
        if args.save and not args.dry_run:
            print(f"saved: {session.save(args.save)}")
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
