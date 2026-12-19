"""Check relative Markdown links and #anchors in the documentation.

Scans every ``*.md`` under ``docs/`` and ``mods/``, the root-level ``*.md``
files and the generated ``_re/decompiled/rust/INDEX.md``, resolves each
relative link target, and verifies that the target file (or directory) exists
and that ``#fragment`` anchors match a heading in the target document.
External URLs are not fetched.

Exit code is non-zero when at least one link is broken. Run from the repo
root (or anywhere - paths are derived from this file):

    python _re/check_doc_links.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent

LINK_RE = re.compile(r"\[[^\]]*\]\(\s*(<[^>]+>|[^)\s]+)(?:\s+[^)]*)?\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")


def iter_docs():
    for folder in ("docs", "mods"):
        base = ROOT / folder
        if base.is_dir():
            for path in sorted(base.rglob("*.md")):
                yield path
    for path in sorted(ROOT.glob("*.md")):
        yield path
    rust_index = ROOT / "_re" / "decompiled" / "rust" / "INDEX.md"
    if rust_index.is_file():
        yield rust_index


def iter_links(text):
    """Yield (line_number, target) for Markdown links, skipping code fences."""
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in LINK_RE.finditer(line):
            target = match.group(1)
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            yield lineno, target


def slugify(heading: str) -> str:
    """Approximate GitHub's heading anchor."""
    text = heading.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    seen: dict[str, int] = {}
    result: set[str] = set()
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = HEADING_RE.match(line)
        if not match:
            continue
        base = slugify(match.group(2))
        count = seen.get(base, 0)
        seen[base] = count + 1
        result.add(base if count == 0 else f"{base}-{count}")
    return result


_anchor_cache: dict[Path, set[str]] = {}


def known_anchors(path: Path) -> set[str]:
    resolved = path.resolve()
    if resolved not in _anchor_cache:
        _anchor_cache[resolved] = anchors(path)
    return _anchor_cache[resolved]


def check_file(path: Path) -> list[str]:
    problems: list[str] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for lineno, target in iter_links(text):
        if not target or SCHEME_RE.match(target) or target.startswith("//"):
            continue
        if target.startswith("#"):
            target_path, _, fragment = path.name, "", target[1:]
            resolved = path
        else:
            raw_path, sep, fragment = target.partition("#")
            raw_path = unquote(raw_path)
            resolved = (path.parent / raw_path).resolve()
            if not resolved.exists():
                problems.append(f"{path.relative_to(ROOT)}:{lineno}: missing target {target!r}")
                continue
            if not sep or resolved.is_dir() or resolved.suffix.lower() != ".md":
                continue
        if fragment and resolved.suffix.lower() == ".md":
            if fragment not in known_anchors(resolved):
                problems.append(
                    f"{path.relative_to(ROOT)}:{lineno}: missing anchor #{fragment} in "
                    f"{resolved.relative_to(ROOT)}"
                )
    return problems


def main() -> int:
    problems: list[str] = []
    checked = 0
    for path in iter_docs():
        checked += 1
        problems.extend(check_file(path))
    if problems:
        print(f"check_doc_links: {len(problems)} broken link(s) in {checked} files")
        for problem in problems:
            print("  " + problem)
        return 1
    print(f"check_doc_links: OK ({checked} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
