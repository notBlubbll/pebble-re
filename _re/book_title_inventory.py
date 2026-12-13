"""Inventory captured book-dimension titles without copying private IDs.

The result is written exclusively under the gitignored captures directory.
It records titles observed in proxy text logs, not every possible game title.
"""
import collections
import datetime
import json
from pathlib import Path
import re


CAPTURES = Path(__file__).resolve().parent / "captures"
FRAME = re.compile(rb" (?:C>S|S>C) \d+: (\{.*)$")
BOOK_KEY = re.compile(r"book-[0-9a-f]{16}\Z")


def dimension_titles(value):
    """Return titles only from objects with an observed book-dimension key."""
    titles = []
    pending = [value]
    while pending:
        node = pending.pop()
        if isinstance(node, dict):
            key, title = node.get("key"), node.get("title")
            if (isinstance(key, str) and BOOK_KEY.fullmatch(key)
                    and isinstance(title, str)):
                titles.append(title)
            pending.extend(node.values())
        elif isinstance(node, list):
            pending.extend(node)
    return titles


def scan_log(path):
    """Read a fixed file-size snapshot so active logs cannot extend the scan."""
    titles = collections.Counter()
    with path.open("rb") as stream:
        end = stream.seek(0, 2)
        stream.seek(0)
        while stream.tell() < end:
            line = stream.readline()
            if stream.tell() > end:
                break
            if b"book-" not in line:
                continue
            match = FRAME.search(line)
            if not match:
                continue
            try:
                message = json.loads(match.group(1))
            except (ValueError, UnicodeDecodeError, RecursionError):
                continue
            titles.update(dimension_titles(message))
    return titles


def main():
    sources = sorted(p for p in CAPTURES.glob("session-*.log")
                     if p.is_file() and not p.is_symlink())
    handshake = CAPTURES / "handshake.log"
    if handshake.is_file() and not handshake.is_symlink():
        sources.append(handshake)
    by_title = collections.defaultdict(dict)
    for source in sources:
        for title, count in scan_log(source).items():
            by_title[title][source.name] = count

    report = {
        "scope": "Observed book-dimension titles in local proxy text logs; not all possible titles.",
        "sources_scanned": [source.name for source in sources],
        "titles": [{"title": title, "occurrences": sum(counts.values()),
                    "sources": counts}
                   for title, counts in sorted(by_title.items(), key=lambda item: (item[0].casefold(), item[0]))],
    }
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    output = CAPTURES / f"book-title-inventory-{stamp}.json"
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"Scanned {len(sources)} private logs; found {len(by_title)} distinct observed titles.")
    print(f"Private inventory: {output}")


if __name__ == "__main__":
    main()
