"""Verify documented string tables against the pinned Pebble 1207 binary.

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

BUILD_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
RDATA_OFFSET = 0x1F16C00
RDATA_SIZE = 0x5A4800
VA_MINUS_FILE_OFFSET = 0x140002400
TABLES = {
    "summon": (0x1F342B0, 36),
    "death_cause": (0x1FB1B10, 42),
    "model_keys": (0x21BB878, 161),
    "mob_rules": (0x1FA2860, 9),
}
SUMMON_DUPLICATE_OFFSET = 0x22185C8
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EXE = Path(os.environ.get("APPDATA", "")) / "Pebble/updates/2026121207/Pebble/Pebble.exe"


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


def extract_tables(data):
    if hashlib.sha256(data).hexdigest() != BUILD_SHA256:
        raise CatalogError("wrong executable SHA256; expected build 2026121207")
    tables = {name: read_table(data, offset, count)
              for name, (offset, count) in TABLES.items()}
    duplicate = read_table(data, SUMMON_DUPLICATE_OFFSET, 36)
    if duplicate != tables["summon"]:
        raise CatalogError("summon table and completion copy differ")
    return tables


def document_table(document, name):
    marker = f"<!-- ENTITY-TABLE:{name} -->"
    if document.count(marker) != 1:
        raise CatalogError(f"missing or duplicate document marker for {name}")
    pattern = re.escape(marker) + r"\s*```text\s*\n(.*?)\n```"
    match = re.search(pattern, document, flags=re.DOTALL)
    if not match:
        raise CatalogError(f"missing document block for {name}")
    return match.group(1).split()


def verify_document(document, tables):
    for name, expected in tables.items():
        if document_table(document, name) != expected:
            raise CatalogError(f"document differs from binary table: {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=DEFAULT_EXE)
    parser.add_argument("--doc", type=Path, default=ROOT / "docs" / "ENTITIES.md")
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
