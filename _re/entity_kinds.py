"""Check 1207 summon-parser kind values with isolated CPU emulation.

This emulates bounded name matchers with synthetic ASCII inputs and a synthetic
stack. It never starts or attaches to the game. The two spawn-code namespaces
and death-cause labels are distinct; none is an established wire mob ID.
Requires the optional `unicorn` package and the hash-pinned installed binary.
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
    """Wrong input, unavailable emulator, or unexpected matcher behavior."""


ENTRY = 0x140EF8B05
STOP = 0x140EF97A5
LEGACY_ENTRY = 0x14006687C
LEGACY_OK = 0x140066A9D
LEGACY_FAIL = 0x1400668C9
DEATH_ENTRY = 0x140CB1000
STACK = 0x30000000
INPUT = 0x40000000
DOCUMENT = Path(__file__).resolve().parent.parent / "docs" / "ENTITIES.md"
MARKER = "<!-- ENTITY-KIND-PARSER -->"
LEGACY_MARKER = "<!-- ENTITY-LEGACY-KIND-PARSER -->"
ALIASES = {"keg": 0, "rooted_snapper": 14, "ground_snapper": 14, "eye": 24}
LEGACY = {"pig": 3, "skeleton": 4, "red_skeleton": 4, "goblin": 5,
          "mage": 6, "goblin_mage": 6}


class Matcher:
    """Execute the bounded 1207 matcher on already-lowercased ASCII names."""

    def __init__(self, data):
        # This also checks the binary hash and the source completion table.
        tables = entity_catalog.extract_tables(data)
        self.names = tables["summon"]
        self.death_names = tables["death_cause"]
        try:
            import unicorn
            from unicorn import x86_const as x86
        except ImportError as exc:
            raise KindError("install the optional unicorn package to check kind values") from exc
        self.unicorn = unicorn
        self.x86 = x86
        self.uc = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_64)
        base, sections = item_catalog.pe_sections(data)
        if base != 0x140000000:
            raise KindError("unexpected image base")
        self.uc.mem_map(base, 0x2700000)
        for name in (".text", ".rdata"):
            _name, rva, _virtual_size, raw, size = item_catalog.section(sections, name)
            self.uc.mem_write(base + rva, data[raw:raw + size])
        self.uc.mem_map(STACK, 0x10000)
        self.uc.mem_map(INPUT, 0x10000)
        self.registers = [getattr(x86, "UC_X86_REG_" + name) for name in (
            "RAX", "RBX", "RCX", "RDX", "RSI", "RDI", "RBP", "R8", "R9",
            "R10", "R11", "R12", "R13", "R14", "R15")]
        self.uc.hook_add(unicorn.UC_HOOK_CODE, self._stop_legacy_failure,
                         begin=LEGACY_FAIL, end=LEGACY_FAIL)

    @staticmethod
    def _stop_legacy_failure(uc, _address, _size, _user_data):
        uc.emu_stop()

    def _prepare(self, name, *, lowercase):
        try:
            raw = name.encode("ascii")
        except (AttributeError, UnicodeEncodeError) as exc:
            raise KindError("matcher input must be ASCII") from exc
        if (lowercase and raw != raw.lower()) or len(raw) > 64:
            raise KindError("matcher input must be ASCII of at most 64 bytes; spawn inputs must be lowercase")
        for reg in self.registers:
            self.uc.reg_write(reg, 0)
        self.uc.reg_write(self.x86.UC_X86_REG_EFLAGS, 2)
        rsp = STACK + 0x8000
        self.uc.mem_write(rsp - 0x100, bytes(0x200))
        self.uc.mem_write(INPUT + 0x8000, raw + bytes(32))
        self.uc.reg_write(self.x86.UC_X86_REG_RSP, rsp)
        return raw, rsp

    def match(self, name):
        raw, rsp = self._prepare(name, lowercase=True)
        # Result of the skipped lowercasing helper: allocated length, ptr, len.
        # Stop before cleanup, so zero allocated length is a synthetic fixture.
        self.uc.mem_write(rsp + 0x28, struct.pack("<QQQ", 0, INPUT + 0x8000, len(raw)))
        try:
            self.uc.emu_start(ENTRY, STOP, count=10000)
        except self.unicorn.UcError as exc:
            raise KindError(f"emulation failed for {name!r}: {exc}") from exc
        if self.uc.reg_read(self.x86.UC_X86_REG_RIP) != STOP:
            raise KindError(f"matcher did not reach its bounded exit for {name!r}")
        return self.uc.reg_read(self.x86.UC_X86_REG_RBX) & 0xff

    def match_legacy(self, name):
        """Match only the separate, post-lowercase legacy spawn branch."""
        raw, rsp = self._prepare(name, lowercase=True)
        self.uc.mem_write(rsp + 0x80, struct.pack("<QQQ", 0, INPUT + 0x8000, len(raw)))
        try:
            self.uc.emu_start(LEGACY_ENTRY, LEGACY_OK, count=10000)
        except self.unicorn.UcError as exc:
            raise KindError(f"legacy matcher failed for {name!r}: {exc}") from exc
        rip = self.uc.reg_read(self.x86.UC_X86_REG_RIP)
        if rip == LEGACY_FAIL:
            return None
        if rip != LEGACY_OK:
            raise KindError(f"legacy matcher did not reach a bounded exit for {name!r}")
        return self.uc.reg_read(self.x86.UC_X86_REG_RBP) & 0xff

    def match_death_cause(self, name):
        """Run the exact-input label matcher and return its output's second byte."""
        raw, rsp = self._prepare(name, lowercase=False)
        output = INPUT + 0x1000
        return_address = STACK
        self.uc.mem_write(output, b"\xa5\x5a")
        self.uc.mem_write(rsp, struct.pack("<Q", return_address))
        self.uc.reg_write(self.x86.UC_X86_REG_RCX, output)
        self.uc.reg_write(self.x86.UC_X86_REG_RDX, INPUT + 0x8000)
        self.uc.reg_write(self.x86.UC_X86_REG_R8, len(raw))
        try:
            self.uc.emu_start(DEATH_ENTRY, return_address, count=10000)
        except self.unicorn.UcError as exc:
            raise KindError(f"death-cause matcher failed for {name!r}: {exc}") from exc
        if self.uc.reg_read(self.x86.UC_X86_REG_RIP) != return_address:
            raise KindError(f"death-cause matcher did not return for {name!r}")
        tag, value = bytes(self.uc.mem_read(output, 2))
        if tag != 0:
            raise KindError(f"unexpected death-cause output tag {tag} for {name!r}")
        return value

    def completion_groups(self):
        groups = defaultdict(list)
        unmatched = []
        for name in self.names:
            value = self.match(name)
            if value == 0xff:
                unmatched.append(name)
            else:
                groups[value].append(name)
        return dict(sorted(groups.items())), unmatched


def format_groups(groups):
    return "\n".join(f"{value} {' '.join(names)}" for value, names in groups.items())


def document_groups(document, marker=MARKER):
    if document.count(marker) != 1:
        raise KindError("missing or duplicate kind-parser marker")
    match = re.search(re.escape(marker) + r"\s*```text\s*\n(.*?)\n```", document, re.DOTALL)
    if not match:
        raise KindError("missing kind-parser document block")
    return match.group(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=entity_catalog.DEFAULT_EXE)
    parser.add_argument("--doc", type=Path, default=DOCUMENT)
    parser.add_argument("--check", action="store_true", required=True)
    args = parser.parse_args()
    try:
        matcher = Matcher(args.exe.read_bytes())
        groups, unmatched = matcher.completion_groups()
        if len(groups) != 26:
            raise KindError(f"expected 26 distinct kinds, got {len(groups)}")
        document = args.doc.read_text(encoding="utf-8")
        if document_groups(document) != format_groups(groups):
            raise KindError("document differs from emulated matcher results")
        for name, expected in ALIASES.items():
            if matcher.match(name) != expected:
                raise KindError(f"alias result differs: {name}")
        for name in ("", "nonsense", "a" * 17):
            if matcher.match(name) != 0xff:
                raise KindError(f"negative control unexpectedly matched: {name!r}")
        for name, expected in LEGACY.items():
            if matcher.match_legacy(name) != expected:
                raise KindError(f"legacy matcher differs: {name}")
        legacy_groups = defaultdict(list)
        for name, value in LEGACY.items():
            legacy_groups[value].append(name)
        if document_groups(document, LEGACY_MARKER) != format_groups(legacy_groups):
            raise KindError("legacy document differs from emulated matcher results")
        for name in ("jelly", "trader", "nonsense"):
            if matcher.match_legacy(name) is not None:
                raise KindError(f"legacy negative control unexpectedly matched: {name}")
        for index, name in enumerate(matcher.death_names):
            if matcher.match_death_cause(name) != index:
                raise KindError(f"death-cause matcher differs: {name}")
        for name in ("", "PIG", "not_a_cause"):
            if matcher.match_death_cause(name) != 41:
                raise KindError(f"death-cause fallback differs: {name!r}")
    except (OSError, KindError, entity_catalog.CatalogError) as exc:
        print(f"entity kind check failed: {exc}", file=sys.stderr)
        return 1
    print(f"26 distinct constructor inputs match the document; {len(unmatched)} completion names do not match this parser")
    print("unmatched by this parser: " + ", ".join(unmatched))
    print("4 extra parser aliases and 3 negative controls match")
    print("6 separate spawn-branch names and 3 negative controls match")
    print("42 death-cause label values and 3 fallback controls match")
    return 0


if __name__ == "__main__":
    sys.exit(main())
