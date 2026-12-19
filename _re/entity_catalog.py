"""Verify documented 1602 string tables and mob-kind names against Pebble.

Table order is not a numeric type ID and string equality does not prove an
alias. This read-only checker deliberately does not inspect asset contents.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
import sys

BUILD_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
RDATA_OFFSET = 0x233A800
RDATA_SIZE = 0x5D4600
VA_MINUS_FILE_OFFSET = 0x140001800
TEXT_VA_MINUS_FILE_OFFSET = 0x140000C00
TABLES = {
    "death_cause": (0x255E4D0, 43),
    "model_keys": (0x25A5758, 159),
    "mob_rules": (0x2531470, 9),
}
MOB_KIND_JUMP_TABLE = 0x14258EDDC
MOB_GENERIC_TARGET = 0x140C79D5B
MOB_LEN_TABLE = 0x1425ADB48
MOB_PTR_TABLE = 0x1425ADB58
MOB_SNEAK_CHEST_BRANCH = 0x140C79D3C
ROOT = Path(__file__).resolve().parent.parent


def find_default_exe():
    env = os.environ.get("PEBBLE_EXE")
    if env:
        return Path(env)
    root = Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates"
    builds = sorted((p for p in root.iterdir() if p.is_dir() and p.name.isdigit()),
                    key=lambda p: int(p.name), reverse=True) if root.is_dir() else []
    for build in builds:
        candidate = build / "Pebble" / "Pebble.exe"
        if candidate.is_file():
            return candidate
    return Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Pebble" / "Pebble.exe"


DEFAULT_EXE = find_default_exe()


class CatalogError(ValueError):
    """Invalid input or document table."""


def read_table(data, offset, count, rdata_offset=RDATA_OFFSET,
               rdata_size=RDATA_SIZE, va_delta=VA_MINUS_FILE_OFFSET):
    """Decode bounded u64 pointer/length pairs wholly inside raw .rdata."""
    end = rdata_offset + rdata_size
    if rdata_offset < 0 or end > len(data) or offset < rdata_offset or count < 0:
        raise CatalogError("invalid section or table bounds")
    if offset + count * 16 > end:
        raise CatalogError("table extends beyond section")
    names = []
    for index in range(count):
        address, length = struct.unpack_from("<QQ", data, offset + index * 16)
        start = address - va_delta
        if not 1 <= length <= 128 or start < rdata_offset or start + length > end:
            raise CatalogError(f"invalid string range at entry {index}")
        try:
            name = data[start:start + length].decode("ascii")
        except UnicodeDecodeError as exc:
            raise CatalogError(f"non-ASCII string at entry {index}") from exc
        if not re.fullmatch(r"[a-z0-9_]+", name):
            raise CatalogError(f"unexpected string at entry {index}")
        names.append(name)
    if len(names) != len(set(names)):
        raise CatalogError("duplicate names in table")
    return names


def _read_rdata_name(data, address, length):
    if not 1 <= length <= 128:
        raise CatalogError("invalid mob-kind name length")
    start = address - VA_MINUS_FILE_OFFSET
    if start < RDATA_OFFSET or start + length > RDATA_OFFSET + RDATA_SIZE:
        raise CatalogError("mob-kind name outside .rdata")
    try:
        name = data[start:start + length].decode("ascii")
    except UnicodeDecodeError as exc:
        raise CatalogError("non-ASCII mob-kind name") from exc
    if not re.fullmatch(r"[a-z0-9_]+", name):
        raise CatalogError("unexpected mob-kind name")
    return name


def _direct_mob_kind_name(data, target):
    """Decode a getter arm of the form lea rax,[rip+d]; mov edx,n; ret."""
    start = target - TEXT_VA_MINUS_FILE_OFFSET
    if start < 0 or start + 13 > len(data):
        raise CatalogError("mob-kind getter arm outside .text")
    arm = data[start:start + 13]
    if arm[:3] != b"\x48\x8d\x05" or arm[7] != 0xBA or arm[12] != 0xC3:
        raise CatalogError(f"unexpected mob-kind getter arm at {target:#x}")
    disp = struct.unpack_from("<i", arm, 3)[0]
    length = struct.unpack_from("<I", arm, 8)[0]
    return _read_rdata_name(data, target + 7 + disp, length)


def _summon1602_names(data):
    table = MOB_KIND_JUMP_TABLE - VA_MINUS_FILE_OFFSET
    lengths = MOB_LEN_TABLE - VA_MINUS_FILE_OFFSET
    pointers = MOB_PTR_TABLE - VA_MINUS_FILE_OFFSET
    names = []
    for kind in range(27):
        rel = struct.unpack_from("<i", data, table + kind * 4)[0]
        target = MOB_KIND_JUMP_TABLE + rel
        if target == MOB_GENERIC_TARGET:
            index = kind - 15
            if not 0 <= index < 12:
                raise CatalogError(f"unexpected generic mob-kind target for kind {kind}")
            length = data[lengths + index]
            address = struct.unpack_from("<Q", data, pointers + index * 8)[0]
            names.append(_read_rdata_name(data, address, length))
        else:
            names.append(_direct_mob_kind_name(data, target))
        if kind == 8:
            names.append(_direct_mob_kind_name(data, MOB_SNEAK_CHEST_BRANCH))
    return names


def extract_tables(data):
    if hashlib.sha256(data).hexdigest() != BUILD_SHA256:
        raise CatalogError("wrong executable SHA256; expected build 2026121602")
    tables = {name: read_table(data, offset, count)
              for name, (offset, count) in TABLES.items()}
    tables["summon1602"] = _summon1602_names(data)
    return tables


def document_table(document, name):
    marker = f"<!-- ENTITY-TABLE:{name} -->"
    if document.count(marker) != 1:
        raise CatalogError(f"missing or duplicate document marker for {name}")
    pattern = re.escape(marker) + r"\s*\`\`\`text\s*\n(.*?)\n\`\`\`"
    match = re.search(pattern, document, flags=re.DOTALL)
    if not match:
        raise CatalogError(f"missing document block for {name}")
    if name == "summon1602":
        names = []
        for line in match.group(1).splitlines():
            parts = line.split()
            if not parts:
                continue
            if len(parts) < 2 or not parts[0].isdigit():
                raise CatalogError("invalid summon1602 document line")
            names.extend(parts[1:])
        return names
    return match.group(1).split()


def verify_document(document, tables):
    for name, expected in tables.items():
        if document_table(document, name) != expected:
            raise CatalogError(f"document differs from binary table: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--doc", type=Path, default=ROOT / "docs" / "entities" / "ENTITIES.md")
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    try:
        tables = extract_tables(args.exe.read_bytes())
        verify_document(args.doc.read_text(encoding="utf-8"), tables)
    except (OSError, CatalogError) as exc:
        print(f"entity catalogue check failed: {exc}", file=sys.stderr)
        return 1
    for name, values in tables.items():
        print(f"{name}: {len(values)} entries match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
