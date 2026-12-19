r"""decode_progress.py - decode/encode the Pebble player-progress save.

Wire shape (both directions use the same page fields)::

    {"type": "progress" | "save_progress", "index": i, "total": n,
     "data": "<base64>"}

The base64-decoded ``data`` of consecutive pages are consecutive slices of
ONE gzip stream, split at arbitrary compressed-byte boundaries (the official
server used 7500-byte pages).  Concatenate the decoded pages in ``index``
order first, then gunzip once; a page on its own is not a gzip member.
After decompression the payload is serde_json text (normally one JSON
object; concatenated documents and multi-member gzip are tolerated).

Usage::

    python _re/decode_progress.py pages.json                # -> pretty JSON
    python _re/decode_progress.py save.bin --raw            # decompressed text
    python _re/decode_progress.py pages.json --summary      # schema outline
    python _re/decode_progress.py saved.json --encode --page-bytes 7500
    python _re/decode_progress.py blob.txt --decode --output out.json

The input may be a JSON array of page frames (what the Python server stores),
a single frame, JSONL frames, raw gzip bytes, or base64 text of the
concatenated stream.  This tool never writes to a game server or client.
"""
import argparse
import base64
import gzip
import json
import sys
import zlib


# ---------------------------------------------------------------- decoding
def load_pages(source):
    """Return the page frames from *source* (path, bytes or text).

    Accepts the stored JSON array, one frame object, JSONL, or plain
    base64 text of the concatenated stream (returned as one pseudo page).
    """
    if isinstance(source, (bytes, bytearray)):
        raw = bytes(source)
    else:
        with open(source, "rb") as f:
            raw = f.read()

    text = None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        pass

    if text is not None:
        stripped = text.strip()
        try:
            obj = json.loads(stripped)
            if isinstance(obj, list):
                return obj
            if isinstance(obj, dict):
                return [obj]
        except ValueError:
            frames = []
            for line in stripped.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    frames.append(json.loads(line))
                except ValueError:
                    frames = None
                    break
            if frames:
                return frames
            # plain base64 text
            compact = "".join(stripped.split())
            if compact and all(c.isalnum() or c in "+/=_-" for c in compact):
                return [{"type": "progress", "index": 0, "total": 1, "data": compact}]
    # raw binary gzip
    return [{"type": "progress", "index": 0, "total": 1, "data": None, "raw": raw}]


def _b64(data):
    # accept standard and URL-safe alphabets, with or without padding
    data = data.strip()
    pad = "=" * (-len(data) % 4)
    try:
        return base64.b64decode(data + pad, validate=True)
    except Exception:
        return base64.urlsafe_b64decode(data + pad)


def assemble_pages(pages):
    """Concatenate the decoded page payloads in index order."""
    def key(p):
        return int(p.get("index", 0)) if isinstance(p, dict) else 0

    out = []
    for page in sorted(pages, key=key):
        if isinstance(page, str):
            out.append(_b64(page))
        elif page.get("raw") is not None:
            out.append(bytes(page["raw"]))
        else:
            out.append(_b64(str(page.get("data", ""))))
    return b"".join(out)


def gunzip_all(blob):
    """Decompress every gzip member in *blob*; trailing junk is reported.

    A single member holding the whole save is the normal case; multiple
    members are accepted for robustness (the client is a .NET GZipStream,
    which writes one member).
    """
    out = []
    rest = blob
    while rest:
        if rest[:2] != b"\x1f\x8b":
            if out:
                # trailing non-gzip bytes after complete members
                out.append(b"")
                sys.stderr.write(
                    "warning: %d trailing non-gzip bytes ignored\n" % len(rest))
                break
            raise ValueError("data is not gzip (magic %r)" % rest[:2].hex())
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        out.append(d.decompress(rest))
        out.append(d.flush())
        rest = d.unused_data
    return b"".join(out)


def parse_json_documents(text):
    """Parse one or more concatenated JSON documents."""
    docs = []
    idx = 0
    dec = json.JSONDecoder()
    while True:
        while idx < len(text) and text[idx].isspace():
            idx += 1
        if idx >= len(text):
            break
        obj, idx = dec.raw_decode(text, idx)
        docs.append(obj)
    return docs


def decode_blob(blob):
    """gzip -> JSON documents (list)."""
    text = gunzip_all(blob).decode("utf-8")
    return parse_json_documents(text)


def decode_file(path):
    pages = load_pages(path)
    return decode_blob(assemble_pages(pages))


# ---------------------------------------------------------------- encoding
def encode_progress(obj, page_bytes=7500, page_type="progress", mtime=0):
    """JSON object -> gzip -> N-byte pages -> progress frame dicts."""
    payload = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode()
    compressed = gzip.compress(payload, mtime=mtime)
    chunks = [compressed[i:i + page_bytes]
              for i in range(0, len(compressed), page_bytes)] or [b""]
    total = len(chunks)
    return [{
        "type": page_type,
        "index": i,
        "total": total,
        "data": base64.b64encode(chunk).decode(),
    } for i, chunk in enumerate(chunks)]


# ---------------------------------------------------------------- summary
def _tname(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "int"
    if isinstance(v, float):
        return "float"
    if isinstance(v, str):
        return "str"
    if v is None:
        return "null"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "obj"
    return type(v).__name__


def outline(v, depth=0, max_depth=3):
    """Yield 'path: type' lines describing a JSON value's shape."""
    lines = []

    def walk(x, d, path):
        t = _tname(x)
        if isinstance(x, dict):
            lines.append("%s: obj(%d)" % (path, len(x)))
            if d < max_depth:
                for k, val in x.items():
                    walk(val, d + 1, path + "." + k)
        elif isinstance(x, list):
            kinds = sorted({_tname(i) for i in x})
            lines.append("%s: list(%d) of %s" % (path, len(x), kinds))
            if x and d < max_depth:
                walk(x[0], d + 1, path + "[0]")
        else:
            lines.append("%s: %s" % (path, t))

    walk(v, depth, "$")
    return lines


# ---------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Decode/encode Pebble progress save pages (gzip JSON).")
    ap.add_argument("input", help="pages JSON, frame JSON, JSONL, gzip blob or base64 text")
    ap.add_argument("-o", "--output", help="write result here instead of stdout")
    ap.add_argument("--raw", action="store_true",
                    help="print the decompressed text instead of parsed JSON")
    ap.add_argument("--summary", action="store_true",
                    help="print a schema outline instead of the full JSON")
    ap.add_argument("--encode", action="store_true",
                    help="input is JSON; emit progress page frames")
    ap.add_argument("--page-bytes", type=int, default=7500,
                    help="compressed bytes per page when encoding (default 7500)")
    ap.add_argument("--page-type", default="progress",
                    help="frame type when encoding (default progress)")
    args = ap.parse_args(argv)

    if args.encode:
        with open(args.input, "r", encoding="utf-8") as f:
            obj = json.load(f)
        frames = encode_progress(obj, page_bytes=args.page_bytes,
                                 page_type=args.page_type)
        text = json.dumps(frames, indent=2)
    else:
        pages = load_pages(args.input)
        blob = assemble_pages(pages)
        data = gunzip_all(blob)
        if args.raw:
            text = data.decode("utf-8", "replace")
        else:
            docs = parse_json_documents(data.decode("utf-8"))
            doc = docs[0] if len(docs) == 1 else docs
            if args.summary:
                text = "\n".join(outline(doc))
            else:
                text = json.dumps(doc, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
        print("wrote %s (%d chars)" % (args.output, len(text)), file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
