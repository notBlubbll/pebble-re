"""Reformat styled_chat lines with the custom colors and keep the look avatar (1207).

The client's styled_chat handler 0x1402689a0 formats each line as
`Name \u00bb Text` and appends a chat entry (0xb8 bytes) to client+0xddd0.
Its style byte (entry+0x39) is set by the server: gold=1 for the viewer's own
line and plain=0 for other players.  This hook runs right after the entry is
copied and rewrites the entry's text String (entry+0x00 cap, +0x08 ptr,
+0x10 len) in place/new allocation to:

    own:   \u00a7eName \u00a78>> \u00a7eText
    other: \u00a77Name \u00a78>> \u00a7fText

while leaving the entry's look/from fields intact so the client still draws the
actual head portrait in front.  The hook replaces the 5-byte `lea rdx,[r12+1]`
at 0x140268bb6 and lives in zero padding inside .rdata (made executable by the
summon-unlocker mod). Exact 2026121207 build only.
"""
import hashlib

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
IMAGE_BASE = 0x140000000
HOOK = 0x140268BB6
ORIGINAL = bytes.fromhex("498d542401")  # lea rdx, [r12+1]
RESUME = 0x140268BBB
STUB_ADDRESS = 0x14221B490  # zero padding inside .rdata (summon-unlocker marks it executable)
STUB = bytes.fromhex(
    "498b86d8dd00004969d4b80000004801d04881ec8000000048894424204c8b4008448b48104183f9040f82e001000041"
    "83e90431c94439c90f87d101000041803c0820751841807c0801c2751041807c0802bb750841807c0803207404ffc1eb"
    "d44489c829c84c8944242848894c2430498d540804488954243848894424404c8b542420b03741b36641807a39017505"
    "b06541b3658844245844885c2459488b4c24304883c10348894c2448ba01000000e85a8c13ff4885c00f845001000048"
    "894424604989c241c602c241c64201a78a442458418842024983c2034c8b442428488b4c24304885c97411418a004188"
    "0249ffc049ffc248ffc9ebea488b442440488b4c2448488d54010948895424504889d1ba01000000e8f38b13ff4885c0"
    "0f84e900000048894424684989c24c8b442460488b4c24484885c97411418a0041880249ffc049ffc248ffc9ebea41c6"
    "02c241c64201a741c642023841c642033e41c642043e41c642052041c64206c241c64207a78a442459418842084983c2"
    "094c8b442438488b4c24404885c97411418a0041880249ffc049ffc248ffc9ebea4c8b442420498b50184885d27e0f49"
    "8b482041b801000000e8628b13ff4c8b442420498b104885d27e0f498b480841b801000000e8468b13ff4c8b44242048"
    "8b442460488b4c2448498948184989402049894828488b442468488b4c2450498908498940084989481041c640380148"
    "81c480000000498d542401e90bd504fe"
)


COLOR_PARSE_VA = 0x14109BBF8
COLOR_PARSE_ORIGINAL = bytes.fromhex("0f84b2000000")
COLOR_PARSE_PATCH = b"\x90" * 6


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + __import__("struct").pack("<i", target - (at + size))


def make_stub():
    return STUB


def make_hook_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", HOOK, address)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    cave = pe.get_offset_from_rva(STUB_ADDRESS - IMAGE_BASE)
    if source[cave:cave + len(STUB)] != bytes(len(STUB)):
        raise ValueError("expected empty .rdata padding is unavailable")
    hook = pe.get_offset_from_rva(HOOK - IMAGE_BASE)
    if source[hook:hook + len(ORIGINAL)] != ORIGINAL:
        raise ValueError("unexpected original styled_chat instructions")
    color = pe.get_offset_from_rva(COLOR_PARSE_VA - IMAGE_BASE)
    if source[color:color + len(COLOR_PARSE_ORIGINAL)] != COLOR_PARSE_ORIGINAL:
        raise ValueError("unexpected original text color-parse instructions")
    result = bytearray(source)
    result[cave:cave + len(STUB)] = STUB
    result[hook:hook + len(ORIGINAL)] = make_hook_jump()
    result[color:color + len(COLOR_PARSE_PATCH)] = COLOR_PARSE_PATCH
    return bytes(result)
