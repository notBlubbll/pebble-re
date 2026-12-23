"""Differential check for ``profile_save.encode``.

The native seam ``pebble_test_profile_save_encode`` (``pebble_native.dll``)
turns one progress JSON into the ``save_progress`` frames the mod sends: gzip
(stored deflate blocks) -> base64 -> 7500-character pages -> one
length-prefixed JSON frame per page.

The expected side is Python's gzip/base64 of the same JSON, and the answers are
compared *semantically*: the native frames are parsed like the server does, the
pages concatenated in index order and gunzipped, and the result must equal the
input. The gzip encoder may differ (stored blocks vs compressed, so the page
count is not comparable), but the decompressed bytes and the page shape are:
every page but the last is exactly ``PAGE_CHARS`` base64 characters.
"""
import base64
import ctypes
import gzip
import json

PAGE_CHARS = 7500


def _parse(frames: bytes):
    pages = {}
    lengths = []
    total = None
    pos = 0
    while pos < len(frames):
        size = int.from_bytes(frames[pos:pos + 4], "big")
        body = frames[pos + 4:pos + 4 + size]
        pos += 4 + size
        message = json.loads(body)
        assert message["type"] == "save_progress"
        index = message["index"]
        total = message["total"]
        assert index not in pages, "page sent twice"
        lengths.append(len(message["data"]))
        pages[index] = base64.b64decode(message["data"], validate=True)
    assert total is not None and len(pages) == total, "incomplete page set"
    blob = b"".join(pages[index] for index in range(total))
    return {
        "json": gzip.decompress(blob).decode("utf-8"),
        "page_shape": all(n == PAGE_CHARS for n in lengths[:-1])
                      and 0 < lengths[-1] <= PAGE_CHARS,
    }


def _expected(payload: bytes):
    # Reassemble the same way to prove the format the server will see.
    encoded = base64.b64encode(gzip.compress(payload, mtime=0))
    pages = [encoded[i:i + PAGE_CHARS] for i in range(0, len(encoded), PAGE_CHARS)]
    blob = b"".join(base64.b64decode(page) for page in pages)
    return {
        "json": gzip.decompress(blob).decode("utf-8"),
        "page_shape": all(len(page) == PAGE_CHARS for page in pages[:-1])
                      and 0 < len(pages[-1]) <= PAGE_CHARS,
    }


def _native(dll):
    lib = ctypes.WinDLL(str(dll))
    entry = lib.pebble_test_profile_save_encode
    entry.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                      ctypes.c_void_p, ctypes.c_size_t]
    entry.restype = ctypes.c_size_t
    out_cap = 8 * 1024 * 1024

    def run(payload: bytes):
        src = ctypes.create_string_buffer(payload, len(payload))
        out = ctypes.create_string_buffer(out_cap)
        written = entry(ctypes.cast(src, ctypes.c_void_p), len(payload),
                        ctypes.cast(out, ctypes.c_void_p), out_cap)
        assert written != 0, "native encoder rejected the payload"
        return _parse(out.raw[:written])

    return run


CASES = [
    ("tiny", b'{"a":1}'),
    ("unicode", b'{"name":"Bl\xc3\xbcb\xc3\xbcl","x":[1,2,3]}'),
    ("one-page-edge", json.dumps({"k": "v" * 5000}, separators=(",", ":")).encode()),
    ("many-pages", json.dumps({"book": {"list": list(range(4000))}},
                              separators=(",", ":")).encode()),
    ("inventory", json.dumps({"inventory": {"list": [{"id": i % 300,
                                                      "n": 3} for i in range(2500)]}},
                             separators=(",", ":")).encode()),
]

HOOKS = {
    "profile_save.encode": {
        "cases": CASES,
        "native": _native,
        "expected": _expected,
        "compare": ["json", "page_shape"],
    },
}
