"""Check the documented 1207 client help and multiplayer name tables.

These strings are evidence of table contents, not proof that a command is
available or has a particular effect in a given session. No game code runs.
"""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import sys

try:
    from _re import entity_catalog as base
except ModuleNotFoundError:  # direct execution: python _re/command_catalog.py
    import entity_catalog as base

HELP_OFFSET = 0x1F370B0
HELP_COUNT = 78
MULTIPLAYER_OFFSET = 0x2215F48
MULTIPLAYER_COUNT = 13
ROOT = Path(__file__).resolve().parent.parent


class CatalogError(ValueError):
    pass


def read_pairs(data, offset, count):
    """Decode bounded ASCII (pointer, length) pairs inside file-backed .rdata."""
    start = base.RDATA_OFFSET
    end = start + base.RDATA_SIZE
    if end > len(data) or offset < start or count < 0 or offset + 16 * count > end:
        raise CatalogError("table is outside file-backed .rdata")
    values = []
    for i in range(count):
        address, length = struct.unpack_from("<QQ", data, offset + 16 * i)
        position = address - base.VA_MINUS_FILE_OFFSET
        if not 1 <= length <= 256 or position < start or position + length > end:
            raise CatalogError(f"invalid string range at entry {i}")
        try:
            text = data[position:position + length].decode("ascii")
        except UnicodeDecodeError as exc:
            raise CatalogError(f"non-ASCII string at entry {i}") from exc
        if not all(32 <= ord(ch) < 127 for ch in text):
            raise CatalogError(f"control character at entry {i}")
        values.append(text)
    return values


def extract(data):
    if hashlib.sha256(data).hexdigest() != base.BUILD_SHA256:
        raise CatalogError("wrong executable SHA256; expected build 2026121207")
    fields = read_pairs(data, HELP_OFFSET, HELP_COUNT * 2)
    pairs = list(zip(fields[::2], fields[1::2]))
    names = read_pairs(data, MULTIPLAYER_OFFSET, MULTIPLAYER_COUNT)
    if not all(syntax.startswith("/") for syntax, _ in pairs):
        raise CatalogError("invalid help syntax")
    if not all(re.fullmatch(r"/[a-z]+", name) for name in names):
        raise CatalogError("invalid multiplayer name")
    return pairs, names


def blocks(pairs, names):
    return {
        "help": [f"{i:02d}  {syntax} - {description}"
                 for i, (syntax, description) in enumerate(pairs)],
        "multiplayer": names,
    }


def verify_document(document, pairs, names):
    for name, expected in blocks(pairs, names).items():
        marker = f"<!-- COMMAND-TABLE:{name} -->"
        if document.count(marker) != 1:
            raise CatalogError(f"missing or duplicate marker: {name}")
        match = re.search(re.escape(marker) + r"\s*```text\s*\n(.*?)\n```",
                          document, flags=re.DOTALL)
        if not match or match.group(1).splitlines() != expected:
            raise CatalogError(f"document differs from binary table: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=base.DEFAULT_EXE)
    parser.add_argument("--doc", type=Path, default=ROOT / "docs" / "mods" / "COMMANDS.md")
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    try:
        pairs, names = extract(args.exe.read_bytes())
        verify_document(args.doc.read_text(encoding="utf-8"), pairs, names)
    except (OSError, CatalogError) as exc:
        print(f"command catalogue check failed: {exc}", file=sys.stderr)
        return 1
    print(f"help: {len(pairs)} entries match; multiplayer: {len(names)} names match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
