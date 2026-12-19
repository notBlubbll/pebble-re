"""Reformat styled_chat lines with custom colors and keep the look avatar (2026121602).

The client's styled_chat handler 0x14031e290 formats each line as
`Name \u00bb Text` and appends a chat entry (0xb8 bytes) to the chat Vec at
client+0x13848 (cap) / +0x13850 (ptr) / +0x13858 (len).  Its style byte
(entry+0x39) is set by the server: gold=1 for the viewer's own line,
plain=0 for other players and pebble=2 for the gradient-name cheat notice
lines.  This hook runs right after the entry is copied and rewrites the
entry's text String (entry+0x00 cap, +0x08 ptr, +0x10 len) and from-name
String (entry+0x18 cap, +0x20 ptr, +0x28 len) to:

    own/other (gold/plain): \u00a7eName\u00a78>> \u00a7fText
    pebble (2):             Name\u00a78>> \u00a7fText

The pebble style draws the from-name with a per-character gradient that does
not parse section-sign codes, so its from-name stays plain `Name` (no `\u00a7e`
prefix; otherwise the literal colour code letter would render in the
gradient).  A `\ue000<id>` sentinel on the from-name selects extra gradient
palettes (blue->cyan, sunset, emerald, red->gold) by rewriting entry+0x39 to
the palette id; the native gradient path then stores that id and a palette
stub at 0x14278ed7f draws the matching RGB ramp.  U+E000 (3 UTF-8 bytes) is
used instead of a control byte because the client's styled_chat formatter
strips control characters from the line.  An empty-text gradient line
(the server's `Enjoy your time here :)` greeting) keeps the gradient
from-name only: the stub copies the name into the text String so the layout
prefix-strip leaves no `>>`, and sets entry+0x3a to 0xff so the renderer skips
the channel icon and reserves no icon width.  The
hook leaves the entry's look/from fields intact so the client still draws the
actual head portrait in front.  The hook replaces the 5-byte
`lea rdx,[r12+1]` at 0x14031e4a6 and lives in zero padding inside .rdata at
0x14262df00, with the style dispatch and empty-text path in the free gap at
0x14262e2f0 after the summon-1602 stub (the .rdata section is marked
executable).  A second patch NOPs
the six-byte color-parse gate at 0x140b90578 in the text draw routine
0x140b900b0, forcing section-sign color parsing for styled chat text and
sender names.  Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import hashlib
import struct

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
HOOK = 0x14031E4A6
ORIGINAL = bytes.fromhex("498d542401")  # lea rdx, [r12+1]
RESUME = 0x14031E4AB
STUB_ADDRESS = 0x14262DF00  # zero padding inside .rdata
STUB_EXTRA_ADDRESS = 0x14262E2F0  # gap between summon-1602 and chat-notice
ALLOC = 0x141777B10         # Rust allocator alloc
DEALLOC = 0x141777B20       # Rust allocator dealloc
_STUB_BASE = bytes.fromhex(
    "498b86503801004969d4b80000004801d04881ec8000000048894424204c8b4008448b48104183f9040f82dd0100004183e9"
    "0431c94439c90f87ce01000041803c0820751841807c0801c2751041807c0802bb750841807c0803207404ffc1ebd44489c8"
    "29c84c8944242848894c2430498d540804488954243848894424404c8b54242031c941807a39027405b903000000884c245a"
    "488b4c24300fb654245a4801d148894c2448ba01000000e85e9b14ff4885c00f845101000048894424604989c2807c245a00"
    "741241c602c241c64201a741c64202654983c2034c8b442428488b4c24304885c97411418a0041880249ffc049ffc248ffc9"
    "ebea488b442440488b4c2448488d54010948895424504889d1ba01000000e8f39a14ff4885c00f84e6000000488944246849"
    "89c24c8b442460488b4c24484885c97411418a0041880249ffc049ffc248ffc9ebea41c602c241c64201a741c642023841c6"
    "42033e41c642043e41c642052041c64206c241c64207a741c64208664983c2094c8b442438488b4c24404885c97411418a00"
    "41880249ffc049ffc248ffc9ebea4c8b442420498b50184885d27e0f498b482041b801000000e8659a14ff4c8b442420498b"
    "104885d27e0f498b480841b801000000e8499a14ff4c8b442420488b442460488b4c2448498948184989402049894828488b"
    "442468488b4c2450498908498940084989481041c64038014881c480000000498d542401e98e03cffd909090"
)
_STUB_DISPATCH_OFFSET = 0x84
_STUB_DISPATCH = bytes.fromhex("e96703000090909090")  # jmp 0x14262e2f0 + nops
_STUB_EXTRA = bytes.fromhex(
    "48837c24300472394c8b442428418038ee752e4180780180752741807802807520410fb64003"
    "3c3272173c36771348834424280448836c24300483e8304188423941807a3902721348837c24"
    "4000741931c9884c245ae947fcffffb903000000884c245ae939fcffff488b4c243048894c24"
    "4848894c2450ba01000000e89e9714ff4885c00f8491fdffff48894424604989c24c8b442428"
    "488b4c24304885c97411418a0041880249ffc049ffc248ffc9ebea488b4c2430ba01000000"
    "e85e9714ff4885c00f8451fdffff48894424684989c24c8b442460488b4c24304885c97411"
    "418a0041880249ffc049ffc248ffc9ebea4c8b54242041c6423affe9acfcffff"
)
STUB = (_STUB_BASE[:_STUB_DISPATCH_OFFSET] + _STUB_DISPATCH
        + _STUB_BASE[_STUB_DISPATCH_OFFSET + len(_STUB_DISPATCH):])

# Additional gradient palettes: the server sends style "pebble" with a
# "\ue000<id>" sentinel prefix on from.name; the styled_chat stub strips it and
# writes the style id into entry+0x39.  The native gradient path stores the
# style byte in GRADIENT_SELECTOR_ADDRESS and the palette stub below draws
# linear RGB gradients from GRADIENT_PALETTES.
GRADIENT_SELECTOR_ADDRESS = 0x14233B3FF  # last spare .data byte after night-vision
GRADIENT_STYLE_HOOK_VA = 0x1407F28EB
GRADIENT_STYLE_HOOK_ORIGINAL = bytes.fromhex("c744247400000000")
GRADIENT_STYLE_HOOK_PATCH = bytes.fromhex("e98fc4f901909090")
GRADIENT_COLOR_HOOK_VA = 0x1404C0C78
GRADIENT_COLOR_HOOK_ORIGINAL = bytes.fromhex("0f57ff0f57c9f30f5fc8")
GRADIENT_COLOR_HOOK_PATCH = bytes.fromhex("e943e12c029090909090")
GRADIENT_CAVE_ADDRESS = 0x14278ED7F
GRADIENT_PALETTES = {
    2: ((92, 232, 255), (196, 132, 255)),    # pebble cyan -> violet
    3: ((48, 104, 255), (0, 240, 255)),      # blue -> cyan
    4: ((255, 140, 0), (255, 61, 127)),      # sunset orange -> pink
    5: ((92, 255, 122), (0, 207, 255)),      # emerald green -> cyan
    6: ((255, 77, 77), (255, 210, 74)),      # red -> gold
}
# `mov [rip-0x453996], al` (88 05 ...) is used instead of `movabs [0x14233b3ff], al`
# (a2 ...) because the image is ASLR-relocated at runtime; an absolute address
# would fault on every launch whose base is not 0x140000000.
_STYLE_HOOK = bytes.fromhex(
    "c7442474000000000fb684241002000088056ac6baff90909090e9553b06fe"
)
_PALETTE_STUB = bytes.fromhex(
    "0f57c9f30f5fc8f30f10156137befff30f5dd10fb60525c6baff83e80283f804760231c06bc018"
    "488d35d20100004801c6f30f1006f30f105e0cf30f5cd8f30f59daf30f58c3e81d3db1ff0f57c9"
    "f30f5fc8f30f10252237beff0f28c4f30f5dc1f30f2cc0890424f30f104604f30f105e10f30f5c"
    "d8f30f59daf30f58c3e8e53cb1ff0f57c9f30f5fc8f30f1025ea36beff0f28c4f30f5dc1f30f2c"
    "c089442404f30f104608f30f105e14f30f5cd8f30f59daf30f58c3e8ac3cb1ff0f57c9f30f5fc8"
    "f30f1025b136beff0f28c4f30f5dc1f30f2cc0894424088b442408c1e0188b4c2404c1e11009c8"
    "8b0c24c1e10809c883c801e96b1ed3fd"
)
_GRADIENT_TABLE = b"".join(
    struct.pack("<6f", *start, *end)
    for _style, (start, end) in sorted(GRADIENT_PALETTES.items())
)
GRADIENT_CODE = (
    _STYLE_HOOK.ljust(0x41, b"\0")
    + _PALETTE_STUB.ljust(0x200, b"\0")
    + _GRADIENT_TABLE
)

COLOR_PARSE_VA = 0x140B90578
COLOR_PARSE_ORIGINAL = bytes.fromhex("0f84b2000000")
COLOR_PARSE_PATCH = b"\x90" * 6


def relative(opcode, at, target):
    size = len(opcode) + 4
    return opcode + struct.pack("<i", target - (at + size))


def make_stub(address=STUB_ADDRESS):
    if address != STUB_ADDRESS:
        raise ValueError("styled-chat stub is assembled for the fixed .rdata cave")
    return STUB


def make_hook_jump(address=STUB_ADDRESS):
    return relative(b"\xe9", HOOK, address)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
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
    rdata = next(s for s in pe.sections if s.Name.rstrip(b"\0") == b".rdata")
    header = rdata.get_file_offset()
    result = bytearray(source)
    result[cave:cave + len(STUB)] = STUB
    struct.pack_into("<I", result, header + 0x24,
                     rdata.Characteristics | 0x20000000)
    result[hook:hook + len(ORIGINAL)] = make_hook_jump()
    result[color:color + len(COLOR_PARSE_PATCH)] = COLOR_PARSE_PATCH
    return bytes(result)
