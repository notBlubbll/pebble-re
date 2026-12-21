#!/usr/bin/env python3
"""Classify every pinned client artifact against a new Pebble build.

The client mods are pinned to one exact build: byte patches carry a VA and the
original bytes, native hooks carry ``hook_va``/``original``/``resume_va``, and
several mods write into fixed data caves.  When a new build lands, every one of
those addresses has to be re-derived.  This tool does the mechanical part:

* it loads the merged patch plan exactly as the launcher's ``--dry-run`` does
  (built-in mods plus znw extra mods through ``build_pbmod.default_mods`` and
  ``native_mods.load_manifest``), always from the *plan* build (the pinned 1602
  exe by default, because the mod builders read the PE they patch), and
* for every byte patch, native hook site and named data pin it reports
  ``unchanged`` (original bytes still at the recorded VA), ``moved`` (unique
  candidate VAs in the new image) or ``not found`` (the bytes changed).

Relocation matches the original byte sequence with rip-relative displacements,
``rel32``/``rel8`` branch targets and 64-bit immediates normalized, requires the
normalized match to be unique, and resolves candidates against the new image
base.  When a mod records an anchor (``anchor``/``anchor_va`` on a patch, or a
nearby string that still exists in the new image) it is used to disambiguate;
a mod's own relocation delta is used for zero-filled cave patches that cannot
be byte-matched at all.

It also prints the exe identity (SHA-256, size, PE timestamp, image base) and
whether the message-name pool or the surrounding string inventory changed.

Usage (from the repo root)::

    python -m _re.build_drift <new.exe>
    python -m _re.build_drift <new.exe> --json drift.json --md drift.md
    python -m _re.build_drift <new.exe> --plan-exe <pinned.exe> --no-extra-mods

The tool never modifies the executables it reads.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# --------------------------------------------------------------------------- #
# the 1602 pins that are not part of a mod's patch list
# --------------------------------------------------------------------------- #
#: ``(mod, name, va, size)`` - the chat-notice extension block (marker table,
#: shared ``ret`` and the Hall gate) documented in znw's mods/chat_notice and
#: mods/hub_snowman READMEs.
DATA_PINS = [
    ("chat_notice", "EXT_MARKER_TABLE", 0x14262E818, 0x80),
    ("chat_notice", "EXT_MARKER_RET", 0x14262E898, 1),
    ("hub_snowman", "HALL_GATE", 0x14262E8A0, 15),
]

#: VA of the concatenated message-name pool in 1602 (near the documented
#: ``0x14237db48``); the run is expanded to its printable boundaries.
MESSAGE_POOL_HINT = 0x14237DB48

BUILD_NUMBER_RE = re.compile(rb"2026[0-9]{6}")


# --------------------------------------------------------------------------- #
# PE image access
# --------------------------------------------------------------------------- #
@dataclass
class Section:
    name: str
    va: int
    raw_offset: int
    raw_size: int
    virtual_size: int

    @property
    def mapped_size(self) -> int:
        # PE images map the final page of a section even when VirtualSize
        # stops earlier; the mods rely on that padding (memory-mode caves).
        virtual = (self.virtual_size + 0xFFF) & ~0xFFF
        return max(self.raw_size, virtual)


class Image:
    """A read-only PE image with VA -> file-offset mapping and searching."""

    def __init__(self, path=None, *, data=None, image_base=None, sections=None,
                 timestamp=0):
        if path is not None:
            self.path = Path(path)
            self.data = self.path.read_bytes()
            import pefile
            pe = pefile.PE(data=self.data, fast_load=True)
            self.image_base = pe.OPTIONAL_HEADER.ImageBase
            self.timestamp = pe.FILE_HEADER.TimeDateStamp
            self.size_of_headers = pe.OPTIONAL_HEADER.SizeOfHeaders
            self.sections = [
                Section(s.Name.rstrip(b"\0").decode("latin1"),
                        self.image_base + s.VirtualAddress,
                        s.PointerToRawData, s.SizeOfRawData, s.Misc_VirtualSize)
                for s in pe.sections
            ]
        else:
            self.path = None
            self.data = bytes(data)
            self.image_base = int(image_base)
            self.timestamp = timestamp
            self.size_of_headers = 0
            self.sections = [Section(*s) for s in (sections or [])]
        self.sha256 = hashlib.sha256(self.data).hexdigest()
        self.size = len(self.data)

    # -- identity ---------------------------------------------------------- #
    def build_label(self) -> str | None:
        """The clientside build registry id for this image, or None if unknown."""
        try:
            return _registry().by_sha256(self.sha256).id
        except ValueError:
            return None

    def identity(self) -> dict:
        return {"path": str(self.path) if self.path else "(in-memory)",
                "sha256": self.sha256, "size": self.size,
                "build": self.build_label() or "unknown",
                "pe_timestamp": self.timestamp,
                "pe_timestamp_utc": (self._timestamp_text()),
                "image_base": self.image_base}

    def _timestamp_text(self) -> str:
        if not self.timestamp:
            return "-"
        import datetime
        return datetime.datetime.fromtimestamp(
            self.timestamp, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # -- address mapping --------------------------------------------------- #
    def section_for_va(self, va: int) -> Section | None:
        for section in self.sections:
            if section.va <= va < section.va + section.mapped_size:
                return section
        return None

    def va_to_offset(self, va: int) -> int | None:
        """File offset for a VA, or None when the VA is a mapped zero tail."""
        section = self.section_for_va(va)
        if section is None:
            if 0 <= va - self.image_base < self.size_of_headers:
                return va - self.image_base
            return None
        delta = va - section.va
        if delta < section.raw_size:
            return section.raw_offset + delta
        return None

    def offset_to_va(self, offset: int) -> int | None:
        for section in self.sections:
            if section.raw_offset <= offset < section.raw_offset + section.raw_size:
                return section.va + (offset - section.raw_offset)
        if 0 <= offset < self.size_of_headers:
            return self.image_base + offset
        return None

    def is_mapped(self, va: int) -> bool:
        return self.section_for_va(va) is not None or \
            0 <= va - self.image_base < self.size_of_headers

    def read(self, va: int, size: int) -> bytes:
        """Bytes at a VA; mapped zero tails read as zeros, unmapped raises."""
        out = bytearray()
        cur = va
        remaining = size
        while remaining:
            section = self.section_for_va(cur)
            if section is None:
                if 0 <= cur - self.image_base < self.size_of_headers:
                    take = min(remaining, self.size_of_headers - (cur - self.image_base))
                    out += self.data[cur - self.image_base:cur - self.image_base + take]
                    cur += take
                    remaining -= take
                    continue
                raise ValueError(f"0x{cur:x} is not mapped")
            delta = cur - section.va
            if delta < section.raw_size:
                take = min(remaining, section.raw_size - delta)
                out += self.data[section.raw_offset + delta:
                                 section.raw_offset + delta + take]
            else:
                take = min(remaining, section.mapped_size - delta)
                out += bytes(take)
            cur += take
            remaining -= take
        return bytes(out)

    # -- searching --------------------------------------------------------- #
    def segments(self):
        """``(va, bytes)`` for every section's file-backed data."""
        for section in self.sections:
            if section.raw_size:
                yield section.va, self.data[section.raw_offset:
                                            section.raw_offset + section.raw_size]

    def find(self, needle: bytes, start: int = 0, end: int | None = None) -> int | None:
        """First VA of ``needle`` in the mapped file data (not zero tails)."""
        for va, blob in self.segments():
            if end is not None and va >= end:
                continue
            pos = blob.find(needle)
            if pos != -1:
                hit = va + pos
                if hit >= start and (end is None or hit < end):
                    return hit
        return None

    def find_all(self, needle: bytes, limit: int = 1000) -> list[int]:
        hits = []
        for va, blob in self.segments():
            pos = blob.find(needle)
            while pos != -1:
                hits.append(va + pos)
                if len(hits) >= limit:
                    return hits
                pos = blob.find(needle, pos + 1)
        return hits


# --------------------------------------------------------------------------- #
# x86-64 normalization
# --------------------------------------------------------------------------- #
try:  # capstone is the only optional dependency; a fixed-width fallback follows
    from capstone import Cs, CS_ARCH_X86, CS_MODE_64, CS_GRP_CALL, CS_GRP_JUMP
    from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_REG_RIP
    _MD = Cs(CS_ARCH_X86, CS_MODE_64)
    _MD.detail = True
except Exception:  # pragma: no cover - capstone is installed in this repo's env
    _MD = None


@dataclass
class Field:
    """A normalized instruction field (rel32 target, rip displacement, imm64)."""
    offset: int
    size: int
    kind: str
    old_target: int | None = None


def normalize(code: bytes, va: int) -> tuple[bytes, bytes, list[Field]]:
    """Return ``(pattern, mask, fields)`` for a code fragment at ``va``.

    ``mask`` is 0xFF for significant bytes and 0x00 for bytes that relocate:
    branch immediates (``rel8``/``rel32``), rip-relative displacements and
    64-bit immediates.  Without capstone only the well-known ``E8``/``E9`` and
    ``0F 8x`` rel32 forms are masked.
    """
    mask = bytearray(b"\xff" * len(code))
    fields: list[Field] = []
    if _MD is not None:
        consumed = 0
        for insn in _MD.disasm(code, va):
            consumed = insn.address + insn.size - va
            rip = any(op.type == X86_OP_MEM and op.mem.base == X86_REG_RIP
                      for op in insn.operands)
            if rip:
                offset = insn.address + insn.size - 4 - va
                if 0 <= offset and offset + 4 <= len(code):
                    mask[offset:offset + 4] = b"\x00" * 4
                    fields.append(Field(offset, 4, "rip", None))
            branch = insn.group(CS_GRP_CALL) or insn.group(CS_GRP_JUMP)
            for op in insn.operands:
                if op.type != X86_OP_IMM:
                    continue
                if branch:
                    size = _branch_imm_size(insn)
                    if size is None:
                        continue
                    offset = insn.address + insn.size - size - va
                    if 0 <= offset and offset + size <= len(code):
                        mask[offset:offset + size] = b"\x00" * size
                        target = op.imm
                        fields.append(Field(offset, size, "branch", target))
                elif op.size == 8:
                    offset = insn.address + insn.size - 8 - va
                    if 0 <= offset and offset + 8 <= len(code):
                        mask[offset:offset + 8] = b"\x00" * 8
                        fields.append(Field(offset, 8, "imm64", None))
        if consumed < len(code):
            # undecodable tail: fall back to the opcode heuristics below
            _fallback_mask(code, consumed, mask, fields, va)
    else:  # pragma: no cover
        _fallback_mask(code, 0, mask, fields, va)
    return code, bytes(mask), fields


def _branch_imm_size(insn) -> int | None:
    """Encoded size of a branch immediate (capstone reports 8 for all of them)."""
    raw = bytes(insn.bytes)
    if raw and raw[0] in (0xE8, 0xE9):
        return 4
    if len(raw) >= 2 and raw[0] == 0x0F and 0x80 <= raw[1] <= 0x8F:
        return 4
    if raw and (raw[0] in (0xEB, 0xE3) or 0x70 <= raw[0] <= 0x7F):
        return 1
    return None


def _fallback_mask(code: bytes, start: int, mask: bytearray,
                   fields: list[Field], va: int) -> None:
    i = start
    while i < len(code):
        if code[i] == 0xE8 and i + 5 <= len(code):
            mask[i + 1:i + 5] = b"\x00" * 4
            fields.append(Field(i + 1, 4, "branch", struct.unpack_from("<i", code, i + 1)[0] + va + i + 5))
            i += 5
            continue
        if code[i] == 0xE9 and i + 5 <= len(code):
            mask[i + 1:i + 5] = b"\x00" * 4
            fields.append(Field(i + 1, 4, "branch", struct.unpack_from("<i", code, i + 1)[0] + va + i + 5))
            i += 5
            continue
        if code[i] == 0x0F and i + 6 <= len(code) and 0x80 <= code[i + 1] <= 0x8F:
            mask[i + 2:i + 6] = b"\x00" * 4
            fields.append(Field(i + 2, 4, "branch", struct.unpack_from("<i", code, i + 2)[0] + va + i + 6))
            i += 6
            continue
        if code[i] == 0xEB:  # jmp rel8
            if i + 2 <= len(code):
                mask[i + 1] = 0
            i += 2
            continue
        i += 1


def masked_equal(chunk: bytes, pattern: bytes, mask: bytes) -> bool:
    for a, b, m in zip(chunk, pattern, mask):
        if a & m != b & m:
            return False
    return True


def fixed_anchor(pattern: bytes, mask: bytes) -> tuple[int, bytes]:
    """Longest fixed run in a masked pattern (at least the first 4 bytes)."""
    best_start, best_len = 0, 0
    i = 0
    while i < len(pattern):
        if mask[i]:
            j = i
            while j < len(pattern) and mask[j]:
                j += 1
            if j - i > best_len:
                best_start, best_len = i, j - i
            i = j
        else:
            i += 1
    if best_len >= 4:
        return best_start, pattern[best_start:best_start + best_len]
    # too many wildcards: anchor on the first fixed byte
    for i, m in enumerate(mask):
        if m:
            return i, pattern[i:i + 1]
    return 0, pattern[:1]


def find_masked(image: Image, pattern: bytes, mask: bytes,
                cap: int = 4096) -> list[int]:
    """All VAs whose bytes match ``pattern`` under ``mask``."""
    anchor_off, anchor = fixed_anchor(pattern, mask)
    hits: list[int] = []
    for va, blob in image.segments():
        pos = blob.find(anchor)
        while pos != -1:
            start = pos - anchor_off
            if start >= 0 and start + len(pattern) <= len(blob):
                if masked_equal(blob[start:start + len(pattern)], pattern, mask):
                    hits.append(va + start)
                    if len(hits) >= cap:
                        return hits
            pos = blob.find(anchor, pos + 1)
    return hits


# --------------------------------------------------------------------------- #
# plan loading (mirrors the launcher's --dry-run)
# --------------------------------------------------------------------------- #
def _registry():
    """The clientside build registry (REPO_ROOT is put on sys.path on demand)."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from mods.clientside.src import builds
    return builds


def default_plan_exe() -> Path | None:
    """The pinned default-build exe the plan builders expect, if it is on this machine."""
    explicit = os.environ.get("PEBBLE_PLAN_EXE")
    if explicit and Path(explicit).is_file():
        return Path(explicit)
    return _registry().by_id(_registry().DEFAULT_ID).find_exe()


def load_plan(source: bytes, routing: str = "server", extra: bool = True,
              environ=None):
    """The merged default mod roster, exactly as the launcher builds it."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from mods.clientside.src import build_pbmod
    return build_pbmod.default_mods(source, routing, extra_mods=extra,
                                   environ=environ)


def load_native_hooks(environ=None, build=None):
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from mods.clientside.src import native_mods
    return native_mods.select(["all"], native_mods.load_manifest(environ=environ, build=build))


# --------------------------------------------------------------------------- #
# analysis
# --------------------------------------------------------------------------- #
@dataclass
class Drift:
    kind: str                 # patch | native | data
    mod: str
    name: str
    status: str = ""          # unchanged | moved | ambiguous | not_found | cave
    old_va: int | None = None
    offset: int | None = None
    size: int = 0
    original: bytes = b""
    candidates: list[int] = field(default_factory=list)
    evidence: str = ""
    delta: int | None = None

    def to_dict(self) -> dict:
        return {"kind": self.kind, "mod": self.mod, "name": self.name,
                "status": self.status,
                "old_va": None if self.old_va is None else f"0x{self.old_va:x}",
                "offset": None if self.offset is None else self.offset,
                "size": self.size, "original": self.original.hex(),
                "candidates": [f"0x{va:x}" for va in self.candidates],
                "evidence": self.evidence,
                "delta": None if self.delta is None else f"{self.delta:+#x}"}


def _anchor_strings(image: Image, va: int, radius: int = 0x800,
                    min_len: int = 8, limit: int = 6) -> list[str]:
    """Printable strings near ``va`` in the plan image (candidate anchors)."""
    section = image.section_for_va(va)
    start = max(va - radius, section.va) if section else va - radius
    try:
        blob = image.read(start, radius * 2)
    except ValueError:
        return []
    found = re.findall(rb"[\x20-\x7e]{%d,}" % min_len, blob)
    result = []
    for raw in found:
        text = raw.decode("ascii")
        if text not in result:
            result.append(text)
    return result[:limit]


def _disambiguate(candidates: list[int], old_va: int, anchors: list[str],
                  anchor_hits: dict[str, list[int]],
                  mod_delta: int | None) -> tuple[list[int], str]:
    """Rank candidate VAs with anchors and the mod's own delta."""
    if len(candidates) <= 1:
        return candidates, ""
    hits = [hit for anchor in anchors for hit in anchor_hits.get(anchor, ())]
    scored = []
    for index, va in enumerate(candidates):
        score = 0
        if mod_delta is not None and va - old_va == mod_delta:
            score += 4
        if any(abs(hit - va) < 0x2000 for hit in hits):
            score += 2
        scored.append((score, abs(va - old_va), index, va))
    scored.sort(reverse=True)
    ranked = [item[3] for item in scored[:8]]
    if scored[0][0] > 0 and (len(scored) == 1 or scored[1][0] < scored[0][0]):
        return [ranked[0]], "disambiguated by " + (
            "mod delta" if mod_delta is not None and ranked[0] - old_va == mod_delta
            else "string anchor")
    return ranked, "ambiguous"


def find_anchor_hits(image: Image, anchors: set[str],
                     per_anchor: int = 20) -> dict[str, list[int]]:
    """VAs of every anchor string (bounded per anchor), in one pass."""
    ordered = sorted({a for a in anchors if len(a) >= 8}, key=len, reverse=True)
    if not ordered:
        return {}
    pattern = re.compile(b"|".join(re.escape(a.encode("ascii", "ignore"))
                                   for a in ordered))
    hits: dict[str, list[int]] = {}
    for va, blob in image.segments():
        for match in pattern.finditer(blob):
            text = match.group().decode("ascii", "ignore")
            bucket = hits.setdefault(text, [])
            if len(bucket) < per_anchor:
                bucket.append(va + match.start())
    return hits


def _mask_context(code: bytes, mask: bytearray) -> None:
    """Wildcard rel32/rip-relative-looking fields in surrounding bytes.

    The patch bytes themselves are masked by capstone; context bytes only need
    to be robust, so this linear scan catches the common relocating forms.
    """
    i = 0
    while i < len(code):
        b = code[i]
        if b in (0xE8, 0xE9) and i + 5 <= len(code):
            mask[i + 1:i + 5] = b"\x00" * 4
            i += 5
            continue
        if b == 0x0F and i + 6 <= len(code) and 0x80 <= code[i + 1] <= 0x8F:
            mask[i + 2:i + 6] = b"\x00" * 4
            i += 6
            continue
        if b == 0xEB and i + 2 <= len(code):
            mask[i + 1] = 0
            i += 2
            continue
        if b in (0x48, 0x49, 0x4C, 0x4D) and i + 3 <= len(code) \
                and code[i + 1] in (0x8D, 0x8B, 0x89, 0x8A, 0x8C, 0x03, 0x39, 0x3B) \
                and code[i + 2] & 0xC7 == 0x05:
            mask[i + 3:i + 7] = b"\x00" * 4
            i += 7
            continue
        if b == 0xFF and i + 2 <= len(code) and code[i + 1] & 0xC7 == 0x05:
            mask[i + 2:i + 6] = b"\x00" * 4
            i += 6
            continue
        if b in (0x8B, 0x8D, 0x89, 0x03, 0x39, 0x3B) and i + 2 <= len(code) \
                and code[i + 1] & 0xC7 == 0x05:
            mask[i + 2:i + 6] = b"\x00" * 4
            i += 6
            continue
        i += 1


CONTEXT = 16


def _context_window(plan: Image, va: int, original: bytes):
    """``(window, mask, before)`` around a patch, or None near an edge."""
    start = max(plan.image_base, va - CONTEXT)
    end = va + len(original) + CONTEXT
    try:
        window = plan.read(start, end - start)
    except ValueError:
        return None
    before = va - start
    pattern, patch_mask, _fields = normalize(original, va)
    mask = bytearray(b"\xff" * len(window))
    _mask_context(window, mask)
    mask[before:before + len(original)] = patch_mask
    return window, bytes(mask), before


def _context_vote(plan: Image, new: Image, va: int, original: bytes,
                  radius: int = 192, k: int = 12, max_mers: int = 10
                  ) -> tuple[int, int, int] | None:
    """Vote for the new location of a site from surviving fixed k-mers.

    Returns ``(candidate_va, votes, used_mers)`` when one candidate wins.
    """
    section = plan.section_for_va(va)
    start = max(va - radius, section.va) if section else va - radius
    end = va + len(original) + radius
    if section:
        end = min(end, section.va + section.mapped_size)
    try:
        window = plan.read(start, end - start)
    except ValueError:
        return None
    mask = bytearray(b"\xff" * len(window))
    _mask_context(window, mask)
    _pattern, patch_mask, _fields = normalize(original, va)
    before = va - start
    mask[before:before + len(original)] = patch_mask
    mers = []
    i = 0
    while i <= len(window) - k:
        if all(mask[i:i + k]):
            mer = window[i:i + k]
            if mer.count(0) < k // 2:
                mers.append((i, mer))
            i += k
        else:
            i += 1
    if not mers:
        return None
    step = max(1, len(mers) // max_mers)
    mers = mers[::step][:max_mers]
    votes: dict[int, int] = {}
    for i, mer in mers:
        for hit in new.find_all(mer, limit=64):
            candidate = hit - (i - before)
            if new.is_mapped(candidate):
                votes[candidate] = votes.get(candidate, 0) + 1
    if not votes:
        return None
    ranked = sorted(votes.items(), key=lambda item: (-item[1], abs(item[0] - va)))
    best, count = ranked[0]
    if count >= 2 and (len(ranked) == 1 or ranked[1][1] < count):
        return best, count, len(mers)
    return None


def _match_patch(plan: Image, new: Image, old_va: int | None, offset: int | None,
                 original: bytes, anchors: list[str],
                 anchor_hits: dict[str, int],
                 mod_delta: int | None) -> Drift:
    """Classify one byte patch (VA or raw offset) against the new image."""
    if old_va is None and offset is not None:
        old_va = plan.offset_to_va(offset)
    base = Drift(kind="patch", mod="", name="", status="not_found",
                 old_va=old_va, offset=offset, size=len(original),
                 original=original)
    if old_va is None:
        base.evidence = "raw offset is outside the mapped image"
        return base
    try:
        current = new.read(old_va, len(original))
    except ValueError:
        current = None
    if current == original:
        if original and not any(original):
            base.status = "unchanged"
            base.evidence = "zero-fill cave: still mapped and still zero (weak: bytes carry no identity)"
            base.delta = 0
        else:
            base.status = "unchanged"
            base.evidence = "original bytes at the recorded VA"
            base.delta = 0
        return base
    if not original or not any(original):
        base.status = "cave"
        base.evidence = ("zero-fill cave is no longer free at the recorded VA; "
                         "cannot be byte-matched - use the mod delta")
        return base
    pattern, mask, fields = normalize(original, old_va)
    context = _context_window(plan, old_va, original)
    if context is not None:
        window, window_mask, before = context
        window_hits = sorted({hit + before for hit in
                              find_masked(new, window, window_mask)})
        if len(window_hits) == 1:
            hit = window_hits[0]
            base.candidates = [hit]
            base.delta = hit - old_va
            base.status = "moved" if hit != old_va else "changed"
            base.evidence = (f"unique normalized match with ±{CONTEXT}-byte context"
                             if hit != old_va else
                             "same site, but normalized instruction fields differ")
            return base
    hits = find_masked(new, pattern, mask)
    if not hits:
        base.status = "not_found"
        base.evidence = "no normalized match in the new image (bytes changed)"
        return base
    hits, note = _disambiguate(hits, old_va, anchors, anchor_hits, mod_delta)
    base.candidates = hits
    base.delta = hits[0] - old_va if hits else None
    if len(hits) == 1:
        base.status = "moved" if hits[0] != old_va else "changed"
        movers = sum(1 for f in fields if f.kind in ("branch", "rip"))
        base.evidence = (f"unique normalized match ({movers} relocating field(s))"
                         + (f"; {note}" if note else ""))
    else:
        vote = _context_vote(plan, new, old_va, original)
        if vote is not None:
            best, count, used = vote
            base.status = "moved" if best != old_va else "changed"
            base.candidates = [best]
            base.delta = best - old_va
            base.evidence = (f"{len(hits)} normalized matches; context k-mer vote "
                             f"{count}/{used} placed it here")
        else:
            base.status = "ambiguous"
            base.evidence = f"{len(hits)} normalized matches, no anchor disambiguated them"
    return base


def _classify_mod(plan: Image, new: Image, mod: dict,
                  anchor_hits: dict[str, int]) -> list[Drift]:
    anchors_cache: dict[int, list[str]] = {}
    rows = []
    for patch in mod["patches"]:
        va = patch.get("va")
        offset = patch.get("offset")
        key = va if va is not None else offset
        anchors = anchors_cache.setdefault(
            key, _anchor_strings(plan, va) if va is not None else [])
        drift = _match_patch(plan, new, va, offset, patch["original"], anchors,
                             anchor_hits, None)
        drift.mod = mod["name"]
        drift.name = patch["name"]
        explicit = patch.get("anchor")
        if explicit and len(drift.candidates) > 1:
            raw = str(explicit).encode("ascii", "ignore")
            hit = new.find(raw)
            if hit is not None:
                drift.candidates.sort(key=lambda va: abs(hit - va))
                drift.evidence += f"; ranked by explicit anchor {explicit!r}"
        rows.append(drift)
    return rows


def _modal_delta(rows: list[Drift]) -> int | None:
    deltas = [row.delta for row in rows if row.delta is not None
              and row.status in ("unchanged", "moved")]
    if not deltas:
        return None
    counts = {}
    for delta in deltas:
        counts[delta] = counts.get(delta, 0) + 1
    return max(counts, key=lambda d: (counts[d], d == 0))


def _resolve_second_pass(plan: Image, new: Image, rows: list[Drift],
                         delta: int | None) -> None:
    """Second pass: place caves and rank ambiguous rows with the mod delta."""
    for row in rows:
        if row.old_va is None or delta is None:
            continue
        expected = row.old_va + delta
        if row.status == "ambiguous" and row.candidates:
            if expected in row.candidates:
                row.status = "moved" if delta else "changed"
                row.candidates = [expected]
                row.delta = delta
                row.evidence += f"; picked the mod-delta candidate ({delta:+#x})"
            else:
                row.candidates.sort(key=lambda va: abs(va - expected))
                row.evidence += f"; mod delta {delta:+#x} is not a candidate"
            continue
        if row.status != "cave":
            continue
        row.delta = delta
        row.candidates = [expected]
        try:
            current = new.read(expected, max(row.size, 1))
        except ValueError:
            row.evidence += "; the shifted address is not mapped"
            continue
        if not any(current):
            row.status = "moved" if delta else "unchanged"
            row.evidence = (f"zero-fill cave placed by the mod delta {delta:+#x}"
                            f" (not byte-matched)")
        else:
            row.evidence += f"; the shifted address {expected:#x} is not zero"


def analyse(target: Image, plan: Image, extra: bool = True,
            routing: str = "server", environ=None) -> dict:
    mods = load_plan(plan.data, routing, extra, environ)
    hooks = load_native_hooks(environ, build=plan.build_label())
    # collect every anchor first so one pass over the new image resolves them all
    anchors: set[str] = set()
    for mod in mods:
        for patch in mod["patches"]:
            if patch.get("va") is not None:
                anchors.update(_anchor_strings(plan, patch["va"]))
    anchor_hits = find_anchor_hits(target, anchors)
    rows: list[Drift] = []
    for mod in mods:
        mod_rows = _classify_mod(plan, target, mod, anchor_hits)
        delta = _modal_delta(mod_rows)
        _resolve_second_pass(plan, target, mod_rows, delta)
        rows.extend(mod_rows)

    native_rows = []
    for hook in hooks:
        original = bytes.fromhex(hook["original"])
        drift = _match_patch(plan, target, int(hook["hook_va"], 16), None,
                             original, [], {}, None)
        drift.kind = "native"
        drift.mod = hook.get("mod", "pebble_native")
        drift.name = hook["id"]
        resume = int(hook["resume_va"], 16) if hook.get("resume_va") else None
        if drift.status == "unchanged" and resume is not None:
            drift.evidence += f"; resume {resume:#x} = hook+{resume - int(hook['hook_va'], 16)}"
        native_rows.append(drift)

    data_rows = []
    pin_delta = None
    chat_rows = [row for row in rows if row.mod.startswith("chat_notice")]
    if chat_rows:
        pin_delta = _modal_delta(chat_rows)
    for mod, name, va, size in DATA_PINS:
        try:
            current = target.read(va, size)
        except ValueError:
            current = None
        row = Drift(kind="data", mod=mod, name=name, old_va=va, size=size,
                    original=plan.read(va, size))
        if current is not None and current == plan.read(va, size):
            row.status = "unchanged"
            row.delta = 0
            row.evidence = "same bytes at the recorded VA (cave: weak identity)"
        else:
            row.status = "cave"
            row.evidence = "cave bytes changed; searching zero runs"
        data_rows.append(row)
    _rank_zero_runs(target, data_rows, pin_delta)

    summary = {}
    for row in rows + native_rows + data_rows:
        summary[row.status] = summary.get(row.status, 0) + 1

    return {"target": target.identity(), "plan": plan.identity(),
            "extra_mods": extra, "routing": routing,
            "mods": [{"name": mod["name"], "version": mod.get("version", ""),
                      "origin": mod.get("origin", ""),
                      "patches": len(mod["patches"])} for mod in mods],
            "native_hooks": [hook["id"] for hook in hooks],
            "rows": [row.to_dict() for row in rows],
            "native": [row.to_dict() for row in native_rows],
            "data": [row.to_dict() for row in data_rows],
            "summary": summary,
            "protocol": protocol_diff(plan, target),
            "strings": string_inventory_diff(plan, target)}


def _zero_runs(image: Image, min_len: int) -> list[tuple[int, int, str]]:
    runs = []
    for section in image.sections:
        if not section.raw_size:
            continue
        blob = image.data[section.raw_offset:section.raw_offset + section.raw_size]
        for match in re.finditer(b"\x00{%d,}" % min_len, blob):
            runs.append((section.va + match.start(), match.end() - match.start(),
                         section.name))
    return runs


def _rank_zero_runs(image: Image, rows: list[Drift], delta: int | None) -> None:
    runs = _zero_runs(image, max((row.size for row in rows), default=0x10))
    for row in rows:
        if row.status == "unchanged":
            continue
        suitable = [(va, length) for va, length, _name in runs if length >= row.size]
        if not suitable:
            row.status = "not_found"
            row.evidence = "no zero run large enough in the new image"
            continue
        expected = row.old_va + (delta or 0)
        suitable.sort(key=lambda item: abs(item[0] - expected))
        row.candidates = [va for va, _ in suitable[:5]]
        row.delta = delta
        if delta is not None and suitable[0][0] == expected:
            row.status = "moved" if delta else "unchanged"
            row.evidence = (f"zero run at the delta-shifted address ({delta:+#x}); "
                            f"{len(suitable)} candidate(s) total")
        else:
            row.status = "ambiguous"
            row.evidence = (f"zero runs exist but none at the delta-shifted address"
                            f" {expected:#x} (nearest {suitable[0][0]:#x})")


# --------------------------------------------------------------------------- #
# protocol / string diff
# --------------------------------------------------------------------------- #
def printable_run(image: Image, va: int) -> tuple[int, str] | None:
    offset = image.va_to_offset(va)
    if offset is None:
        return None
    lo = offset
    while lo > 0 and 0x20 <= image.data[lo - 1] < 0x7F:
        lo -= 1
    hi = offset
    while hi < len(image.data) and 0x20 <= image.data[hi] < 0x7F:
        hi += 1
    start_va = image.offset_to_va(lo)
    if start_va is None:
        return None
    return start_va, image.data[lo:hi].decode("ascii")


def message_pool(image: Image, hint: int = MESSAGE_POOL_HINT) -> tuple[int, str] | None:
    return printable_run(image, hint)


def _locate_pool(image: Image, seed_pool: str) -> tuple[int, str] | None:
    """Find the pool in another image by a surviving seed and expand it."""
    for size in (48, 32, 24, 16):
        for start in range(0, len(seed_pool) - size, max(1, size // 2)):
            seed = seed_pool[start:start + size].encode("ascii", "ignore")
            if len(seed) < 16:
                continue
            hit = image.find(seed)
            if hit is not None:
                return printable_run(image, hit)
    return None


def protocol_vocabulary(path: Path | None = None) -> set[str]:
    """Snake_case names from the protocol doc's code blocks (1602 catalog)."""
    path = path or REPO_ROOT / "docs" / "protocol" / "PROTOCOL.md"
    if not path.is_file():
        return set()
    text = path.read_text(encoding="utf-8", errors="replace")
    names = set()
    for block in re.findall(r"```[^\n]*\n(.*?)```", text, re.S):
        names.update(re.findall(r"\b[a-z][a-z0-9_]{3,}\b", block))
    return names


def protocol_diff(plan: Image, new: Image,
                  hint: int = MESSAGE_POOL_HINT) -> dict:
    old_pool = message_pool(plan, hint)
    new_pool = _locate_pool(new, old_pool[1]) if old_pool else None
    result = {"old_pool": None, "new_pool": None, "pool_segments": [],
              "panic_segments": [], "panic_variants": [], "build_numbers": {},
              "vocabulary": {}}
    if old_pool:
        result["old_pool"] = {"va": f"0x{old_pool[0]:x}", "length": len(old_pool[1])}
    if new_pool:
        result["new_pool"] = {"va": f"0x{new_pool[0]:x}", "length": len(new_pool[1])}
    if old_pool and new_pool:
        a, b = old_pool[1], new_pool[1]
        matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            segment = {"tag": tag, "old": a[i1:i2], "new": b[j1:j2],
                       "old_range": [i1, i2], "new_range": [j1, j2]}
            text = segment["new"] or segment["old"]
            if " " in text and len(text) > 12:
                variants = re.findall(r"(?:Client|Server)Message::(\w+)", text)
                segment["variants"] = variants
                result["panic_segments"].append(segment)
            else:
                result["pool_segments"].append(segment)
        vocab = protocol_vocabulary()
        removed = sorted(n for n in vocab if n in a and n not in b)
        appeared = sorted(n for n in vocab if n not in a and n in b)
        result["vocabulary"] = {"checked": len(vocab),
                                "kept": sum(1 for n in vocab if n in a and n in b),
                                "removed": removed, "appeared": appeared}
        result["panic_variants"] = sorted(set(re.findall(
            r"the enum variant ((?:Client|Server)Message::\w+) cannot be serialized", b)))
    for label, image in (("1602", plan), ("new", new)):
        entries = []
        for match in BUILD_NUMBER_RE.finditer(image.data):
            va = image.offset_to_va(match.start())
            entries.append({"text": match.group().decode(),
                            "va": f"0x{va:x}" if va is not None else None})
        result["build_numbers"][label] = entries
    return result


def string_inventory(image: Image, min_len: int = 6) -> dict[bytes, int]:
    inventory = {}
    for va, blob in image.segments():
        for match in re.finditer(rb"[\x20-\x7e]{%d,}" % min_len, blob):
            inventory.setdefault(match.group(), va + match.start())
    return inventory


def string_inventory_diff(plan: Image, new: Image) -> dict:
    old = string_inventory(plan)
    new = string_inventory(new)
    old_only = sorted(set(old) - set(new))
    new_only = sorted(set(new) - set(old))
    return {"common": len(set(old) & set(new)), "old_only": len(old_only),
            "new_only": len(new_only),
            "old_only_sample": [s.decode("ascii") for s in old_only[:25]],
            "new_only_sample": [s.decode("ascii") for s in new_only[:25]]}


# --------------------------------------------------------------------------- #
# rendering
# --------------------------------------------------------------------------- #
STATUS_ORDER = ["unchanged", "moved", "ambiguous", "cave", "not_found"]


def _print_section(title: str, rows: list[dict], limit: int | None = None) -> None:
    print(f"\n== {title} ==")
    shown = rows if limit is None else rows[:limit]
    for row in shown:
        where = row["old_va"] or (f"off 0x{row['offset']:x}" if row["offset"] is not None else "?")
        cand = ", ".join(row["candidates"][:4])
        delta = f" delta {row['delta']}" if row["delta"] else ""
        print(f"  {row['status']:<10} {row['mod']}/{row['name']:<28} {where:>12}{delta}")
        if row["status"] != "unchanged":
            print(f"      {row['evidence']}" + (f" -> {cand}" if cand else ""))
    if limit is not None and len(rows) > limit:
        print(f"  ... {len(rows) - limit} more")


def render_text(report: dict, limit: int | None = None) -> None:
    for label, ident in (("target", report["target"]), ("plan", report["plan"])):
        print(f"{label}: {ident['path']}  [build {ident['build']}]")
        print(f"  sha256 {ident['sha256']}  size {ident['size']:,}  "
              f"PE timestamp {ident['pe_timestamp']} ({ident['pe_timestamp_utc']})  "
              f"image base 0x{ident['image_base']:x}")
    print(f"mods: {len(report['mods'])}  native hooks: {len(report['native_hooks'])}  "
          f"rows: {len(report['rows'])}")
    print("summary: " + "  ".join(f"{key}={value}" for key, value in
                                 sorted(report["summary"].items())))
    _print_section("byte patches", report["rows"], limit)
    _print_section("native hook sites", report["native"], limit)
    _print_section("pinned data / caves", report["data"], limit)
    proto = report["protocol"]
    print("\n== protocol ==")
    print(f"  message pool: 1602 {proto['old_pool']} -> new {proto['new_pool']}")
    for seg in proto["pool_segments"][:20]:
        print(f"  {seg['tag']:<7} old[{seg['old_range'][0]}:{seg['old_range'][1]}]"
              f" {seg['old']!r} -> new[{seg['new_range'][0]}:{seg['new_range'][1]}]"
              f" {seg['new']!r}")
    if len(proto["pool_segments"]) > 20:
        print(f"  ... {len(proto['pool_segments']) - 20} more pool segments")
    vocab = proto.get("vocabulary") or {}
    if vocab:
        print(f"  vocabulary: {vocab['kept']}/{vocab['checked']} documented names still present")
        if vocab["removed"]:
            print("  removed names: " + ", ".join(vocab["removed"]))
        if vocab["appeared"]:
            print("  names that appeared: " + ", ".join(vocab["appeared"]))
    if proto["panic_segments"]:
        print(f"  {len(proto['panic_segments'])} inserted panic-text segment(s)")
    if proto.get("panic_variants"):
        print("  panic messages for variants: " + ", ".join(proto["panic_variants"]))
    for label, entries in proto["build_numbers"].items():
        print(f"  build strings {label}: " +
              ", ".join(f"{e['text']} @ {e['va']}" for e in entries))
    strings = report["strings"]
    print(f"  strings: common {strings['common']}, only 1602 {strings['old_only']}, "
          f"only new {strings['new_only']}")


def render_markdown(report: dict) -> str:
    ident = report["target"]
    lines = ["# Build drift report", "",
             f"- target: `{ident['path']}`",
             f"- build: `{ident['build']}`",
             f"- sha256: `{ident['sha256']}`",
             f"- size: {ident['size']:,} bytes",
             f"- PE timestamp: {ident['pe_timestamp']} ({ident['pe_timestamp_utc']})",
             f"- image base: `0x{ident['image_base']:x}`",
             f"- plan build: `{report['plan']['path']}` (`{report['plan']['sha256'][:16]}…`)",
             f"- mods: {len(report['mods'])}  native hooks: {len(report['native_hooks'])}",
             f"- summary: " + " ".join(f"`{k}={v}`" for k, v in
                                        sorted(report["summary"].items())),
             ""]
    lines += ["## Byte patches", "",
              "| mod | patch | old VA | status | new VA candidate | evidence |",
              "|---|---|---:|---|---|---|"]
    for row in report["rows"]:
        lines.append(f"| {row['mod']} | {row['name']} | {row['old_va'] or ''} | "
                     f"{row['status']} | {', '.join(row['candidates'][:3])} | "
                     f"{row['evidence']} |")
    lines += ["", "## Native hook sites", "",
              "| mod | hook | old VA | status | new VA candidate | evidence |",
              "|---|---|---:|---|---|---|"]
    for row in report["native"]:
        lines.append(f"| {row['mod']} | {row['name']} | {row['old_va']} | "
                     f"{row['status']} | {', '.join(row['candidates'][:3])} | "
                     f"{row['evidence']} |")
    lines += ["", "## Pinned data / caves", "",
              "| mod | pin | old VA | status | new VA candidate | evidence |",
              "|---|---|---:|---|---|---|"]
    for row in report["data"]:
        lines.append(f"| {row['mod']} | {row['name']} | {row['old_va']} | "
                     f"{row['status']} | {', '.join(row['candidates'][:3])} | "
                     f"{row['evidence']} |")
    proto = report["protocol"]
    lines += ["", "## Protocol", "",
              f"- message-name pool: 1602 `{proto['old_pool']}` -> new `{proto['new_pool']}`",
              ""]
    for seg in proto["pool_segments"]:
        lines.append(f"- `{seg['tag']}` old `{seg['old']}` -> new `{seg['new']}`")
    vocab = proto.get("vocabulary") or {}
    if vocab:
        lines.append(f"- vocabulary: {vocab['kept']}/{vocab['checked']} documented names still present")
        if vocab["removed"]:
            lines.append("- removed names: " + ", ".join(f"`{n}`" for n in vocab["removed"]))
        if vocab["appeared"]:
            lines.append("- names that appeared: " + ", ".join(f"`{n}`" for n in vocab["appeared"]))
    if proto["panic_segments"]:
        lines.append("- inserted panic text: " + "; ".join(
            f"`{(seg['new'] or seg['old'])[:80]}`" for seg in proto["panic_segments"]))
    if proto.get("panic_variants"):
        lines.append("- panic messages adjacent for: " +
                     ", ".join(f"`{v}`" for v in proto["panic_variants"]))
    for label, entries in proto["build_numbers"].items():
        lines.append(f"- build strings {label}: " +
                     ", ".join(f"`{e['text']}` @ `{e['va']}`" for e in entries))
    strings = report["strings"]
    lines += ["", "## String inventory", "",
              f"- common: {strings['common']}",
              f"- only in 1602: {strings['old_only']}",
              f"- only in the new build: {strings['new_only']}",
              "- sample removed: " + ", ".join(f"`{s}`" for s in strings["old_only_sample"]),
              "- sample added: " + ", ".join(f"`{s}`" for s in strings["new_only_sample"]),
              ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Classify every pinned client artifact against a new Pebble build.")
    parser.add_argument("exe", help="the new Pebble.exe to check")
    parser.add_argument("--plan-exe", default=None,
                        help="the build the mod plan is pinned to (default: the "
                             "installed 1602 exe, or $PEBBLE_PLAN_EXE)")
    parser.add_argument("--no-extra-mods", action="store_true",
                        help="skip znw/PEBBLE_EXTRA_MODS mods")
    parser.add_argument("--routing", choices=("server", "local"), default="server",
                        help="WorldEdit routing used when building the plan "
                             "(launcher default: server)")
    parser.add_argument("--json", metavar="PATH", help="write the full report as JSON")
    parser.add_argument("--md", metavar="PATH", help="write the full report as Markdown")
    parser.add_argument("--limit", type=int, default=None,
                        help="print at most N rows per section")
    args = parser.parse_args(argv)

    target = Image(args.exe)
    plan_path = Path(args.plan_exe) if args.plan_exe else default_plan_exe()
    if plan_path is None or not plan_path.is_file():
        parser.error("the build the plan is pinned to was not found; pass --plan-exe")
    plan = Image(plan_path)
    if target.sha256 == plan.sha256:
        print("note: target and plan exe are the same file; everything should be unchanged",
              file=sys.stderr)
    report = analyse(target, plan, extra=not args.no_extra_mods,
                     routing=args.routing)
    render_text(report, args.limit)
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(f"\nwrote {args.json}")
    if args.md:
        Path(args.md).write_text(render_markdown(report) + "\n", encoding="utf-8")
        print(f"wrote {args.md}")
    bad = sum(value for key, value in report["summary"].items()
              if key in ("not_found", "ambiguous", "changed"))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
