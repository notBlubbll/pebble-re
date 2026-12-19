"""Check 1602 mob-kind names with isolated CPU emulation.

Emulates the 1602 mob-kind name getter at 0x140C79D10 with synthetic records
and verifies docs/src/entities/ENTITIES.md against the 27 kinds (kind 8 has both the
normal sneak name and the sneak_chest variant). It never starts or attaches to
the game. Requires the optional unicorn package and the hash-pinned binary.
"""
import argparse
from collections import defaultdict
import re
import struct
import sys
from pathlib import Path

try:
    from . import entity_catalog, item_catalog
except ImportError:
    import entity_catalog
    import item_catalog


class KindError(ValueError):
    """Wrong input, unavailable emulator, or unexpected getter behavior."""


GETTER = 0x140C79D10
RETURN = 0x50000000
STACK = 0x30000000
RECORD = 0x40000000
DOCUMENT = Path(__file__).resolve().parent.parent / "docs" / "entities" / "ENTITIES.md"
MARKER = "<!-- ENTITY-TABLE:summon1602 -->"


class Matcher:
    """Execute the 1602 mob-kind name getter on synthetic mob records."""

    def __init__(self, data):
        # This also checks the binary hash and the documented string tables.
        self.tables = entity_catalog.extract_tables(data)
        try:
            import unicorn
            from unicorn import x86_const as x86
        except ImportError as exc:
            raise KindError("install the optional unicorn package to check kind names") from exc
        self.unicorn = unicorn
        self.x86 = x86
        self.uc = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        base, sections = item_catalog.pe_sections(data)
        if base != 0x140000000:
            raise KindError("unexpected image base")
        self.uc.mem_map(base, 0x2C00000)
        for name in (".text", ".rdata"):
            _name, rva, _virtual_size, raw, size = item_catalog.section(sections, name)
            self.uc.mem_write(base + rva, data[raw:raw + size])
        self.uc.mem_map(STACK, 0x10000)
        self.uc.mem_map(RECORD, 0x1000)
        self.uc.mem_map(RETURN, 0x1000)

    def name_for(self, kind, *, sneak_chest=False):
        if not 0 <= kind < 27:
            raise KindError("mob kind must be in 0..26")
        self.uc.mem_write(RECORD, bytes(0x400))
        if sneak_chest:
            if kind != 8:
                raise KindError("sneak_chest variant only applies to kind 8")
            self.uc.mem_write(RECORD + 0xA8, struct.pack("<I", 1))
        self.uc.mem_write(RECORD + 0x318, bytes([kind]))
        rsp = STACK + 0x8000
        self.uc.mem_write(rsp, struct.pack("<Q", RETURN))
        for reg in (self.x86.UC_X86_REG_RAX, self.x86.UC_X86_REG_RDX,
                    self.x86.UC_X86_REG_R8, self.x86.UC_X86_REG_R9):
            self.uc.reg_write(reg, 0)
        self.uc.reg_write(self.x86.UC_X86_REG_RCX, RECORD)
        self.uc.reg_write(self.x86.UC_X86_REG_RSP, rsp)
        try:
            self.uc.emu_start(GETTER, RETURN, count=1000)
        except self.unicorn.UcError as exc:
            raise KindError(f"getter emulation failed for kind {kind}: {exc}") from exc
        if self.uc.reg_read(self.x86.UC_X86_REG_RIP) != RETURN:
            raise KindError(f"getter did not return for kind {kind}")
        pointer = self.uc.reg_read(self.x86.UC_X86_REG_RAX)
        length = self.uc.reg_read(self.x86.UC_X86_REG_RDX)
        if not (0x140000000 <= pointer < 0x143000000 and 1 <= length <= 128):
            raise KindError(f"unexpected getter result for kind {kind}")
        try:
            name = bytes(self.uc.mem_read(pointer, length)).decode("ascii")
        except (UnicodeDecodeError, self.unicorn.UcError) as exc:
            raise KindError(f"invalid getter name for kind {kind}") from exc
        if not re.fullmatch(r"[a-z0-9_]+", name):
            raise KindError(f"unexpected getter name for kind {kind}: {name!r}")
        return name

    def groups(self):
        groups = defaultdict(list)
        for kind in range(27):
            groups[kind].append(self.name_for(kind))
            if kind == 8:
                groups[kind].append(self.name_for(kind, sneak_chest=True))
        return dict(sorted(groups.items()))


def format_groups(groups):
    return "\n".join(f"{value} {' '.join(names)}" for value, names in groups.items())


def document_groups(document, marker=MARKER):
    if document.count(marker) != 1:
        raise KindError("missing or duplicate mob-kind marker")
    match = re.search(re.escape(marker) + r"\s*\`\`\`text\s*\n(.*?)\n\`\`\`", document, re.DOTALL)
    if not match:
        raise KindError("missing mob-kind document block")
    lines = []
    for line in match.group(1).splitlines():
        parts = line.split()
        if parts:
            lines.append(" ".join(parts))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=entity_catalog.DEFAULT_EXE)
    parser.add_argument("--doc", type=Path, default=DOCUMENT)
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    try:
        matcher = Matcher(args.exe.read_bytes())
        groups = matcher.groups()
        if len(groups) != 27 or sum(len(v) for v in groups.values()) != 28:
            raise KindError("expected 27 kinds and 28 names")
        document = args.doc.read_text(encoding="utf-8")
        if document_groups(document) != format_groups(groups):
            raise KindError("document differs from emulated getter names")
        entity_catalog.verify_document(document, matcher.tables)
    except (OSError, KindError, entity_catalog.CatalogError) as exc:
        print(f"entity kind check failed: {exc}", file=sys.stderr)
        return 1
    print(f"27 mob kinds and 28 names (including sneak_chest) match the document")
    print("43 death-cause, 159 model-key, 9 MobRules and 28 mob-kind entries match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
