"""Export only title strings from an approved private inventory for publication."""
import argparse
import json
from pathlib import Path
import re


SENSITIVE = re.compile(
    r"(?i)(?:https?://|www\.|\b[^\s@]+@[^\s@]+\.[a-z]{2,}\b|"
    r"(?<![a-f0-9])[a-f0-9]{32,}(?![a-f0-9])|"
    r"\b(?:password|passwd|secret|token|api[_ -]?key|webhook|credential)\b\s*[:=]|"
    r"[\x00-\x08\x0b\x0c\x0e-\x1f])"
)


def public_titles(inventory):
    """Fail closed on obvious secrets or malformed inventory, without logging them."""
    rows = inventory.get("titles") if isinstance(inventory, dict) else None
    if not isinstance(rows, list):
        raise ValueError("invalid inventory")
    titles = []
    for index, row in enumerate(rows):
        title = row.get("title") if isinstance(row, dict) else None
        if not isinstance(title, str) or SENSITIVE.search(title):
            raise ValueError(f"title at index {index} requires manual privacy review")
        titles.append(title)
    if len(titles) != len(set(titles)):
        raise ValueError("duplicate titles in inventory")
    return titles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path, help="new output file; existing files are never overwritten")
    args = parser.parse_args()
    with args.inventory.open(encoding="utf-8") as stream:
        titles = public_titles(json.load(stream))
    # Approval is needed: heuristics cannot guarantee free text contains no secrets.
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(titles, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(f"Exported {len(titles)} titles to {args.output}")


if __name__ == "__main__":
    main()
