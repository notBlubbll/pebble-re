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
sender names. Exact 2026121602 build only (SHA-256 ddda...23bd).

Build 2001 (SHA-256 25bc...1816) is a re-link of the same stubs, hooks and
palette code: same instruction streams, 2001 addresses for the hook sites, the
chat Vec, the allocator and the `roundf` thunk (the per-build `_2001` table and
`BUILDS` entry at the end of the module carry every value with its evidence).

Build 2801 (SHA-256 bd18...d8d2) is the 2301 instruction streams re-linked
again (`_2801` / `BUILDS["2801"]`): the chat Vec moved to
client+0x1A970/0x1A978/0x1A980, the hook to 0x1404344CB, the allocator triple
to 0x14228F830/0x14228F840/0x14228F850 and the gradient hooks to
0x141A366BE / 0x14083B986.  The 2801 color-parse gate is no longer one `je`:
the UTF-8 length branches each carry their own flag test and the U+00A7
2-byte path at 0x14216BDA6 is `75 18` (`jne`), patched to `eb 18` (`jmp`) so
the color compare always runs (2301 NOPed a `74 16` `je`).  The four from-name
cap stores are at 0x140484BD3 / 0x140484983 / 0x14048501D (disp 0x940) and
0x140485D4A (disp 0x3D00).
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


# --------------------------------------------------------------------------- #
# build 2001 (2026122001, SHA-256 25bc...1816)
# --------------------------------------------------------------------------- #
# Evidence (pristine 2001 exe):
#   * styled_chat entry append: the 1602 code at 0x14031E490..0x14031E4D3 is
#     instruction-for-instruction identical at 0x140387605..0x140387648
#     (`add ecx,[rsi+0x19208]` / `mov r8d,0xb8` / call memcpy / `lea rdx,[r12+1]`
#     / `mov [r14+0x19210],rdx` / `imul rcx,r12,0xb8`), so HOOK=0x14038761B,
#     RESUME=0x140387620 and the entry is still 0xb8 bytes with text at
#     +0/+8/+0x10, from-name at +0x18/+0x20/+0x28, style at +0x38 (the entry
#     builder at 0x14038758F stores the from-name String to [rsp+0x58]=entry
#     +0x18 and the style byte to [rsp+0x78]=entry+0x38).
#     The chat Vec is client+0x19200 cap / +0x19208 ptr / +0x19210 len
#     (0x1602: 0x13848/0x13850/0x13858).
#   * ALLOC/DEALLOC: 0x141AA4420/0x141AA4430 is the same jmp-thunk block as the
#     1602 0x141777B10/0x141777B20 (`jmp 0x142558A50`, `jmp 0x142558AC0`, ...,
#     ret); 0x141AA4430 is called as the Rust deallocator right after the hook
#     at 0x14038768C with (rcx=ptr, rdx=len, r8d=1).
#   * color-parse gate: 1602 0x140B90570..0x140B90585 is identical at
#     0x140D8EF50..0x140D8EF61 (`cmp byte [rsp+0x210],0` / je / `cmp r9d,0xa7`
#     / jne); BN HLIL of the 2001 text-draw function 0x140D8EB80 (called by the
#     style hook at 0x140AE58F1; 1602: 0x140B900B0 called at 0x1407F28E1) reads
#     `label_140d8ef50: if (arg14 == 0 || r9_3 != 0xa7)`.  The NOP'd je is
#     0x140D8EF58 `0f8412000000`.
#   * gradient style hook: 1602 0x1407F28EB `c744247400000000 ... e955 3b06fe`
#     is identical at 0x140AE58FB (same 8-byte original, same resume 0x140AE5903).
#   * gradient color hook: 1602 0x1404C0C78 `0f57ff0f57c9f30f5fc8 ...` is
#     identical at 0x1406A9718, and the block after it 0x1406A97C5 is the same
#     epilogue as 1602 0x1404C0D25.
#   * roundf thunk: 1602 0x1422A2B28 is `jmp [rip+..]` to the roundf IAT slot
#     0x142B619E0; the 2001 roundf slot is 0x1433C8A18 and its only thunk is
#     0x1425E0CB0.
_2001 = {
    "SOURCE_SHA256": "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816",
    "HOOK": 0x14038761B,
    "RESUME": 0x140387620,
    "STUB_ADDRESS": 0x14270FD60,          # rdata_block + 0x37
    "STUB_EXTRA_ADDRESS": 0x142710150,    # rdata_block + 0x427
    "ALLOC": 0x141AA4420,
    "DEALLOC": 0x141AA4430,
    "CHAT_VEC_PTR": 0x19208,
    "COLOR_PARSE_VA": 0x140D8EF58,
    "COLOR_PARSE_ORIGINAL": bytes.fromhex("7416"),   # je short (2001 folded the two tests)
    "COLOR_PARSE_PATCH": b"\x90\x90",
    "GRADIENT_SELECTOR_ADDRESS": 0x1433CD1FF,   # last byte of tls_padding (writable .tls)
    "GRADIENT_STYLE_HOOK_VA": 0x140AE58FB,
    "GRADIENT_COLOR_HOOK_VA": 0x1406A9718,
    "GRADIENT_CAVE_ADDRESS": 0x142FBC47F,
    "ROUNDF": 0x1425E0CB0,
    "STYLE_RESUME": 0x140AE5903,
    "PALETTE_RESUME": 0x1406A97C5,
    # The local chat printer 0x1403243D0 copies its 0xb8-byte entry from
    # rsp+0x40 but never initialises the style block at entry+0x38..0x3f.  The
    # 1602 renderer ignores it; the 2001 renderer reads entry+0x39 as a style
    # and draws an uninitialised (often green) gradient for local notices.
    # The trampoline fills the block (prefix 0, plain style 0, no icon 0xff)
    # before the copy, then performs the original memcpy.
    "PRINTER_COPY_HOOK": 0x1403245DF,       # call memcpy for the chat entry
    "PRINTER_COPY_ORIGINAL": bytes.fromhex("e87cc52b02"),
    "PRINTER_TRAMPOLINE_ADDRESS": 0x14276C862,  # rdata_chat_notice + 0x6A, after chat-notice stub
    "MEMCPY": 0x1425E0B60,                  # the call's original target
}


def _relink(blob, old_base, new_base, fixups):
    """Rewrite rel32 fields; each fixup is (field_offset, old_target, new_target)."""
    out = bytearray(blob)
    for at, expected, target in fixups:
        rel = struct.unpack_from("<i", out, at)[0]
        got = old_base + at + 4 + rel
        if got != expected:
            raise ValueError(f"unexpected rel32 target at {old_base + at:#x}: {got:#x}")
        struct.pack_into("<i", out, at, target - (new_base + at + 4))
    return bytes(out)


def _make_stub_2001(address=_2001["STUB_ADDRESS"]):
    if address != _2001["STUB_ADDRESS"]:
        raise ValueError("styled-chat 2001 stub is assembled for the fixed .rdata cave")
    stub = bytearray(STUB)
    if struct.unpack_from("<I", stub, 3)[0] != 0x13850:
        raise ValueError("unexpected 1602 chat Vec displacement")
    struct.pack_into("<I", stub, 3, _2001["CHAT_VEC_PTR"])
    return _relink(stub, STUB_ADDRESS, address, (
        (0xAE, ALLOC, _2001["ALLOC"]),
        (0x119, ALLOC, _2001["ALLOC"]),
        (0x1B7, DEALLOC, _2001["DEALLOC"]),
        (0x1D3, DEALLOC, _2001["DEALLOC"]),
        (0x219, RESUME, _2001["RESUME"]),
    ))


def _make_stub_extra_2001(address=_2001["STUB_EXTRA_ADDRESS"]):
    if address != _2001["STUB_EXTRA_ADDRESS"]:
        raise ValueError("styled-chat 2001 extra stub is assembled for the fixed .rdata cave")
    return _relink(_STUB_EXTRA, STUB_EXTRA_ADDRESS, address, (
        (0x7E, ALLOC, _2001["ALLOC"]),
        (0xBE, ALLOC, _2001["ALLOC"]),
    ))


def _make_gradient_code_2001():
    """Re-link the gradient code to 2001 addresses (same instruction stream)."""
    base = _2001["GRADIENT_CAVE_ADDRESS"]
    style = _relink(_STYLE_HOOK, GRADIENT_CAVE_ADDRESS, base, (
        (0x12, GRADIENT_SELECTOR_ADDRESS, _2001["GRADIENT_SELECTOR_ADDRESS"]),
        (0x1B, 0x1407F28F3, _2001["STYLE_RESUME"]),
    ))
    palette = _relink(_PALETTE_STUB, GRADIENT_CAVE_ADDRESS + 0x41, base + 0x41, (
        (0x0B, 0x142372530, base + 0x1F),      # 1.0f, stored in the hook padding
        (0x16, GRADIENT_SELECTOR_ADDRESS, _2001["GRADIENT_SELECTOR_ADDRESS"]),
        (0x2A, 0x14278EFC0, base + 0x241),     # palette table
        (0x47, 0x1422A2B28, _2001["ROUNDF"]),
        (0x56, 0x14237253C, base + 0x23),      # 255.0f, stored in the hook padding
        (0x7F, 0x1422A2B28, _2001["ROUNDF"]),
        (0x8E, 0x14237253C, base + 0x23),
        (0xB8, 0x1422A2B28, _2001["ROUNDF"]),
        (0xC7, 0x14237253C, base + 0x23),
        (0xF6, 0x1404C0D25, _2001["PALETTE_RESUME"]),
    ))
    head = bytearray(style.ljust(0x41, b"\0"))
    head[0x1F:0x27] = struct.pack("<ff", 1.0, 255.0)
    return bytes(head) + palette.ljust(0x200, b"\0") + _GRADIENT_TABLE


def _make_gradient_style_patch_2001():
    return relative(b"\xe9", _2001["GRADIENT_STYLE_HOOK_VA"],
                    _2001["GRADIENT_CAVE_ADDRESS"]) + b"\x90" * 3


def _make_gradient_color_patch_2001():
    # The site is a 10-byte original (same instruction stream as 1602): the
    # 5-byte jmp plus FIVE nops. A shorter patch would shift every later byte.
    return relative(b"\xe9", _2001["GRADIENT_COLOR_HOOK_VA"],
                    _2001["GRADIENT_CAVE_ADDRESS"] + 0x41) + b"\x90" * 5


def _make_hook_jump_2001():
    return relative(b"\xe9", _2001["HOOK"], _2001["STUB_ADDRESS"])


def _make_printer_trampoline_2001():
    """Zero the printer entry's style block, then run the original memcpy."""
    base = _2001["PRINTER_TRAMPOLINE_ADDRESS"]
    code = bytearray(bytes.fromhex("c74424780000ff00"))   # [rsp+0x78] = 0x00ff0000
    code += bytes.fromhex("41b8b8000000")                 # mov r8d, 0xb8
    code += bytes.fromhex("488d542440")                   # lea rdx, [rsp+0x40]
    code += relative(b"\xe8", base + len(code), _2001["MEMCPY"])
    code += relative(b"\xe9", base + len(code), _2001["PRINTER_COPY_HOOK"] + 5)
    return bytes(code)


# --------------------------------------------------------------------------- #
# build 2103 (2026122103, SHA-256 3781...dada) - see the BUILDS entry comment
# for the evidence of every value.
# --------------------------------------------------------------------------- #
_2103 = {
    "SOURCE_SHA256": "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
    "HOOK": 0x14038EB0B,
    "RESUME": 0x14038EB10,
    "STUB_ADDRESS": 0x142EC3A48,          # rdata_block + 0x37
    "STUB_EXTRA_ADDRESS": 0x142EC3E38,    # rdata_block + 0x427
    "ALLOC": 0x141AE7E30,
    "DEALLOC": 0x141AE7E40,
    "CHAT_VEC_PTR": 0x19110,
    "COLOR_PARSE_VA": 0x140EE1618,
    "COLOR_PARSE_ORIGINAL": bytes.fromhex("7416"),
    "COLOR_PARSE_PATCH": b"\x90\x90",
    "GRADIENT_SELECTOR_ADDRESS": 0x14343A1FF,   # last byte of tls_padding
    "GRADIENT_STYLE_HOOK_VA": 0x140D504AE,
    "GRADIENT_STYLE_HOOK_ORIGINAL": bytes.fromhex("c744246800000000"),
    "GRADIENT_COLOR_HOOK_VA": 0x1406B2276,
    "GRADIENT_COLOR_HOOK_ORIGINAL": bytes.fromhex("c644242eff"),
    "GRADIENT_CAVE_ADDRESS": 0x1430213FF,
    "PRINTER_COPY_HOOK": 0x14032BFBF,
    "PRINTER_COPY_ORIGINAL": bytes.fromhex("e80c843102"),
    "PRINTER_TRAMPOLINE_ADDRESS": 0x142E5F07A,  # rdata_chat_notice + 0x6A
    "MEMCPY": 0x1426443D0,
    "ROUNDF": 0x142644528,
    "STYLE_RESUME": 0x140D504B6,
    "PALETTE_RESUME": 0x1406B22F4,
    "STYLE_SLOT": 0x1F0,
    "STYLE_WRITE_SLOT": 0x68,
}

# --------------------------------------------------------------------------- #
# build 2301 (2026122301, SHA-256 ec7e...19d9) - see the BUILDS entry comment
# for the evidence of every value.
# --------------------------------------------------------------------------- #
_2301 = {
    "SOURCE_SHA256": "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
    "HOOK": 0x14038DD4B,
    "RESUME": 0x14038DD50,
    "STUB_ADDRESS": 0x142ED5350,          # rdata_block + 0x37
    "STUB_EXTRA_ADDRESS": 0x142ED5740,    # rdata_block + 0x427
    # The three allocator thunks (traced in the 2301 exe):
    #   0x141AE8C60 -> 0x14259D290: GetProcessHeap + HeapAlloc   (alloc)
    #   0x141AE8C70 -> 0x14259D300: GetProcessHeap + HeapFree    (dealloc)
    #   0x141AE8C80 -> 0x14259D330: GetProcessHeap + HeapReAlloc (realloc)
    # The 2103 triple is the same order (0x141AE7E30/E40/E50).  The stub calls
    # alloc where it grows a String and dealloc where it frees the old buffer,
    # so it must use C60 / C70 - never C80 (realloc takes a pointer and a new
    # size, not the stub's (size, align) / (ptr, size, align) arguments).
    "ALLOC": 0x141AE8C60,
    "DEALLOC": 0x141AE8C70,
    # chat Vec is client+0x192C0 cap / +0x192C8 ptr / +0x192D0 len:
    # 0x14038DD34 `add rcx,[r14+0x192C8]` (the entry-append pointer), also
    # 0x14038DD15/1C/50/66 and the printer 0x14032B27A/81/9D/B7.
    "CHAT_VEC_PTR": 0x192C8,
    "COLOR_PARSE_VA": 0x140D2C2E8,
    "COLOR_PARSE_ORIGINAL": bytes.fromhex("7416"),
    "COLOR_PARSE_PATCH": b"\x90\x90",
    "GRADIENT_SELECTOR_ADDRESS": 0x1434211FF,   # last byte of tls_padding
    "GRADIENT_STYLE_HOOK_VA": 0x140C8D2FE,
    "GRADIENT_STYLE_HOOK_ORIGINAL": bytes.fromhex("c744246800000000"),
    "GRADIENT_COLOR_HOOK_VA": 0x1406B7EE6,
    "GRADIENT_COLOR_HOOK_ORIGINAL": bytes.fromhex("c644242eff"),
    "GRADIENT_CAVE_ADDRESS": 0x14300743F,
    "PRINTER_COPY_HOOK": 0x14032B2AF,
    "PRINTER_COPY_ORIGINAL": bytes.fromhex("e8eca02f02"),
    "PRINTER_TRAMPOLINE_ADDRESS": 0x142ED5EE2,  # rdata_chat_notice + 0x6A
    "MEMCPY": 0x1426253A0,
    "ROUNDF": 0x1426254F0,
    "STYLE_RESUME": 0x140C8D306,
    "PALETTE_RESUME": 0x1406B7F64,
    "STYLE_SLOT": 0x1F0,
    "STYLE_WRITE_SLOT": 0x68,
    # The chat from-name cap (2026-12-29).  Every arm of the frame dispatcher
    # 0x1403CE880 that builds a styled_chat entry (0x14038DB00) first runs the
    # from-name through the limiter 0x14144D370 - it copies code points, skips
    # `§` codes and stops after the third slice field many - with that field
    # set to 0x18 (24 code points) by a 12-byte `mov qword ptr [rsp+..], 0x18`.
    # Our palette sentinel `\uE000<digit>` is two of those code points, so a
    # gradient from-name shows at most 22 characters and the 23-character
    # greeting `Enjoy your time here :)` lost its `)`.  64 leaves headroom.
        "NAME_CAP_SITES": (0x1403DCED9, 0x1403DD15B, 0x1403DD418, 0x1403DD9F9),
    "NAME_CAP_DISPS": (0x810, 0x810, 0x810, 0x420),
    "NAME_CAP_ORIGINAL": 0x18,
    "NAME_CAP_PATCH": 0x40,
}

# --------------------------------------------------------------------------- #
# build 2801 (2026122801, SHA-256 bd189af2...d8d2) - see the BUILDS entry
# comment for the evidence of every value.
# --------------------------------------------------------------------------- #
_2801 = {
    "SOURCE_SHA256": "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
    "HOOK": 0x1404344CB,                  # lea rdx,[r12+1] in 0x140434280..0x1404345F2
    "RESUME": 0x1404344D0,
    "STUB_ADDRESS": 0x1437453C8,          # rdata_block 0x143745391 + 0x37
    "STUB_EXTRA_ADDRESS": 0x1437457B8,    # rdata_block 0x143745391 + 0x427
    # The three allocator thunks (the 2801 twin of 2301's 0x141AE8C60/C70/C80):
    #   0x14228F830 -> 0x142D43E10 (alloc)
    #   0x14228F840 -> 0x142D43E80 (dealloc)
    #   0x14228F850 -> 0x142D43EB0 (realloc)
    # The stub allocates and frees, so it uses 0x14228F830 / 0x14228F840 - never
    # 0x14228F850 (realloc takes a pointer and a new size, not the stub's
    # (size, align) / (ptr, size, align) arguments).
    "ALLOC": 0x14228F830,
    "DEALLOC": 0x14228F840,
    # chat Vec is client+0x1A970 cap / +0x1A978 ptr / +0x1A980 len:
    # 0x1404344B5 `add ecx, [rsi+0x1A978]` (the entry-append pointer),
    # 0x1404344D0 `mov [r14+0x1A980], rdx`; the printer uses the same
    # 0x1A970/0x1A978/0x1A980 triple (`styled_printer_2801.c`, sub_1403c5f60).
    "CHAT_VEC_PTR": 0x1A978,
    # 2801 duplicated the color-parse flag test per UTF-8 length:
    #   0x14216BADB 74 0d  (1-byte path, je 0x14216baea)
    #   0x14216BDA6 75 18  (2-byte path, jne 0x14216bdc0)  <- U+00A7 reaches this one
    #   0x14216BD8E 75 30  (3-byte path, jne 0x14216bdc0)
    #   0x14216BDBE 74 10  (4-byte path, je 0x14216bdd0)
    # U+00A7 is UTF-8 C2 A7 (2 bytes), so patch the 2-byte path.  2301 had one
    # `74 16 je` and NOPed it; 2801's site is `75 18 jne`, so rewrite it to
    # `eb 18 jmp` (same length, always reaches the `cmp r9d,0xa7` at 0x14216bdc0).
    "COLOR_PARSE_VA": 0x14216BDA6,
    "COLOR_PARSE_ORIGINAL": bytes.fromhex("7518"),
    "COLOR_PARSE_PATCH": bytes.fromhex("eb18"),
    "GRADIENT_SELECTOR_ADDRESS": 0x142E687BF,   # data_padding 0x142E68770 + 0x4F
    "GRADIENT_STYLE_HOOK_VA": 0x141A366BE,
    "GRADIENT_STYLE_HOOK_ORIGINAL": bytes.fromhex("c744247000000000"),
    "GRADIENT_COLOR_HOOK_VA": 0x14083B986,
    "GRADIENT_COLOR_HOOK_ORIGINAL": bytes.fromhex("c644242eff"),
    "GRADIENT_CAVE_ADDRESS": 0x143895B3F,   # rdata_gradient + 0
    "PRINTER_COPY_HOOK": 0x1403C616F,       # call memcpy for the chat entry
    "PRINTER_COPY_ORIGINAL": bytes.fromhex("e8ac5da002"),
    "PRINTER_TRAMPOLINE_ADDRESS": 0x143748942,  # rdata_chat_notice 0x1437488D8 + 0x6A
    "MEMCPY": 0x142DCBF20,                  # the call's original target
    "ROUNDF": 0x142DCC070,
    "STYLE_RESUME": 0x141A366C6,
    "PALETTE_RESUME": 0x14083BA04,
    "STYLE_SLOT": 0x1F0,
    "STYLE_WRITE_SLOT": 0x70,
    # The four from-name cap stores of the frame dispatcher 0x140473bf0
    # (limiter 0x14169be60): the 2301 sites' twins, same 12-byte
    # `mov qword ptr [rsp+disp32], 0x18` shape.  The first three store to
    # [rsp+0x940], the fourth to [rsp+0x3D00] (2301: 0x810 / 0x420).
    "NAME_CAP_SITES": (0x140484BD3, 0x140484983, 0x14048501D, 0x140485D4A),
    "NAME_CAP_DISPS": (0x940, 0x940, 0x940, 0x3D00),
    "NAME_CAP_ORIGINAL": 0x18,
    "NAME_CAP_PATCH": 0x40,
}

# The 2103 palette stub, assembled for GRADIENT_CAVE_ADDRESS + 0x41.  Same
# logic as the 2001 one, but it returns the renderer's packed colour itself:
# 2103 0x1406B2276 is followed by a colour-stop struct + call 0x140E95C90, and
# the function tail at 0x1406B22F4 is the epilogue, so the stub packs
# b<<24|g<<16|r<<8|1 and jumps to it.
#
# Everything the stub needs after a `call` is spilled ABOVE the 0x20-byte
# shadow space of its own calls ([rsp+0x20] and up): Win64 makes every register
# except rbx/rbp/rsi/rdi/r12-r15 volatile, and a callee owns [rsp..rsp+0x20) of
# its caller on entry - it may spill the four register arguments there.  The
# first version kept the table cursor in r8 and `t` in xmm2 across the three
# roundf calls; the real 2103 CRT roundf clobbered both, so only the r channel
# (computed before the first call) was exact and g/b read whatever the callee
# left behind - a flat dark red line whose colour changed between frames.  The
# stub now stores `t` at [rsp+0x28], the table cursor at [rsp+0x40] and the
# three rounded channels at [rsp+0x30/+0x34/+0x38], reloading each before use.
# 1.0f/255.0f are stored in the style hook padding at +0x1F/+0x23, the palette
# table at +0x241.
_PALETTE_STUB_2103 = bytes.fromhex(
    "0f57c9f30f5fc8f30f1015cffffffff30f5dd1f30f115424280fb6059f8d410083e80283f804760231c06bc0184c8d05"
    "cc0100004901c04c89442440f30f10542428f3410f1000f3410f10580cf30f5cd8f30f59daf30f58c3e88a3062ff0f57"
    "c9f30f5fc8f30f102575ffffff0f28c4f30f5dc1f30f2cc089442430f30f105424284c8b442440f3410f104004f3410f"
    "105810f30f5cd8f30f59daf30f58c3e8443062ff0f57c9f30f5fc8f30f10252fffffff0f28c4f30f5dc1f30f2cc08944"
    "2434f30f105424284c8b442440f3410f104008f3410f105814f30f5cd8f30f59daf30f58c3e8fe2f62ff0f57c9f30f5f"
    "c8f30f1025e9feffff0f28c4f30f5dc1f30f2cc0894424388b442438c1e0188b4c2434c1e11009c88b4c2430c1e10809"
    "c883c801e98b0d69fd"
)

# The 2301 palette stub is the 2103 instruction stream re-linked to the 2301
# cave.  The 2301 site is still the same shape: 0x1406B7EE6 builds a
# colour-stop struct ([rsp+0x2c]..[rsp+0x34]) and calls 0x140CDFBB0, then
# `shl eax,8; inc eax` and the epilogue `add rsp,0x68; ret` at 0x1406B7F64 -
# so the stub still packs b<<24|g<<16|r<<8|1 itself and jumps to the epilogue.
def _palette_fields(table):
    """(label, opcode, rip-relative target, occurrence count) of a palette stub."""
    cave = table["GRADIENT_CAVE_ADDRESS"]
    return [
        ("1.0f", bytes.fromhex("f30f1015"), cave + 0x1F, 1),
        ("255.0f", bytes.fromhex("f30f1025"), cave + 0x23, 3),
        ("selector", bytes.fromhex("0fb605"), table["GRADIENT_SELECTOR_ADDRESS"], 1),
        ("table", bytes.fromhex("4c8d05"), cave + 0x241, 1),
        ("roundf", bytes.fromhex("e8"), table["ROUNDF"], 3),
        ("resume", bytes.fromhex("e9"), table["PALETTE_RESUME"], 1),
    ]


def _relink_palette_stub(stub, old_table, new_table):
    """Re-point every rip-relative field of a palette stub to another build."""
    old_start = old_table["GRADIENT_CAVE_ADDRESS"] + 0x41
    new_start = new_table["GRADIENT_CAVE_ADDRESS"] + 0x41
    out = bytearray(stub)
    for (label, opcode, old_target, _), (_, _, new_target, _) in zip(
            _palette_fields(old_table), _palette_fields(new_table)):
        found, at = 0, out.find(opcode)
        while at != -1:
            field = at + len(opcode)
            if field + 4 <= len(out):
                disp = struct.unpack_from("<i", out, field)[0]
                if old_start + field + 4 + disp == old_target:
                    struct.pack_into("<i", out, field, new_target - (new_start + field + 4))
                    found += 1
            at = out.find(opcode, at + 1)
        if not found:
            raise ValueError(f"no {label} site in the source palette stub")
    return bytes(out)


_PALETTE_STUB_2301 = _relink_palette_stub(_PALETTE_STUB_2103, _2103, _2301)
_PALETTE_STUB_2801 = _relink_palette_stub(_PALETTE_STUB_2103, _2103, _2801)


def _verify_palette_stub(stub, table, build_id):
    """Check every rip-relative field of a palette stub against its table.

    The stub is a hand-assembled blob with fixed rel32 fields; a cave move or a
    careless edit would otherwise only show up as wrong colours in game.
    """
    start = table["GRADIENT_CAVE_ADDRESS"] + 0x41
    for label, opcode, target, count in _palette_fields(table):
        found, at = 0, stub.find(opcode)
        while at != -1:
            if at + len(opcode) + 4 <= len(stub):
                disp = struct.unpack_from("<i", stub, at + len(opcode))[0]
                if start + at + len(opcode) + 4 + disp == target:
                    found += 1
            at = stub.find(opcode, at + 1)
        if found != count:
            raise ValueError(f"{build_id} palette stub has {found} {label} site(s), "
                             f"expected {count}")
    for label, pattern, count in (
            ("t spill", bytes.fromhex("f30f11542428"), 1),
            ("t reload", bytes.fromhex("f30f10542428"), 3)):
        found, at = 0, stub.find(pattern)
        while at != -1:
            found += 1
            at = stub.find(pattern, at + 1)
        if found != count:
            raise ValueError(f"{build_id} palette stub has {found} {label} site(s), "
                             f"expected {count}")
    if len(stub) > 0x200:
        raise ValueError(f"{build_id} palette stub does not fit before the palette table")


def _verify_palette_stub_2103(stub):
    """The 2103 check, kept as the named entry point used by PATCHES.md."""
    _verify_palette_stub(stub, _2103, "2103")


def _make_stub_2103(address=_2103["STUB_ADDRESS"]):
    if address != _2103["STUB_ADDRESS"]:
        raise ValueError("styled-chat 2103 stub is assembled for the fixed .rdata cave")
    stub = bytearray(STUB)
    if struct.unpack_from("<I", stub, 3)[0] != 0x13850:
        raise ValueError("unexpected 1602 chat Vec displacement")
    struct.pack_into("<I", stub, 3, _2103["CHAT_VEC_PTR"])
    return _relink(stub, STUB_ADDRESS, address, (
        (0xAE, ALLOC, _2103["ALLOC"]),
        (0x119, ALLOC, _2103["ALLOC"]),
        (0x1B7, DEALLOC, _2103["DEALLOC"]),
        (0x1D3, DEALLOC, _2103["DEALLOC"]),
        (0x219, RESUME, _2103["RESUME"]),
    ))


def _make_stub_extra_2103(address=_2103["STUB_EXTRA_ADDRESS"]):
    if address != _2103["STUB_EXTRA_ADDRESS"]:
        raise ValueError("styled-chat 2103 extra stub is assembled for the fixed .rdata cave")
    return _relink(_STUB_EXTRA, STUB_EXTRA_ADDRESS, address, (
        (0x7E, ALLOC, _2103["ALLOC"]),
        (0xBE, ALLOC, _2103["ALLOC"]),
    ))


def _make_gradient_code_2103():
    """Re-link the style hook and append the 2103 palette stub and table."""
    base = _2103["GRADIENT_CAVE_ADDRESS"]
    _verify_palette_stub_2103(_PALETTE_STUB_2103)
    style = bytearray(_relink(_STYLE_HOOK, GRADIENT_CAVE_ADDRESS, base, (
        (0x12, GRADIENT_SELECTOR_ADDRESS, _2103["GRADIENT_SELECTOR_ADDRESS"]),
        (0x1B, 0x1407F28F3, _2103["STYLE_RESUME"]),
    )))
    if style[0:3] != bytes.fromhex("c74424"):
        raise ValueError("unexpected style hook original")
    style[3] = _2103["STYLE_WRITE_SLOT"] & 0xFF
    if style[8:12] != bytes.fromhex("0fb68424"):
        raise ValueError("unexpected style-byte read in the style hook")
    struct.pack_into("<I", style, 12, _2103["STYLE_SLOT"])
    head = bytes(style).ljust(0x41, b"\0")
    head = head[:0x1F] + struct.pack("<ff", 1.0, 255.0) + head[0x27:]
    return head + _PALETTE_STUB_2103.ljust(0x200, b"\0") + _GRADIENT_TABLE


def _make_gradient_style_patch_2103():
    return relative(b"\xe9", _2103["GRADIENT_STYLE_HOOK_VA"],
                    _2103["GRADIENT_CAVE_ADDRESS"]) + b"\x90" * 3


def _make_gradient_color_patch_2103():
    return relative(b"\xe9", _2103["GRADIENT_COLOR_HOOK_VA"],
                    _2103["GRADIENT_CAVE_ADDRESS"] + 0x41)


def _make_hook_jump_2103():
    return relative(b"\xe9", _2103["HOOK"], _2103["STUB_ADDRESS"])


def _make_printer_trampoline_2103():
    base = _2103["PRINTER_TRAMPOLINE_ADDRESS"]
    code = bytearray(bytes.fromhex("c74424780000ff00"))   # [rsp+0x78] = 0x00ff0000
    code += bytes.fromhex("41b8b8000000")                 # mov r8d, 0xb8
    code += bytes.fromhex("488d542440")                   # lea rdx, [rsp+0x40]
    code += relative(b"\xe8", base + len(code), _2103["MEMCPY"])
    code += relative(b"\xe9", base + len(code), _2103["PRINTER_COPY_HOOK"] + 5)
    return bytes(code)


def _make_name_limit_patches(table):
    """The four from-name cap stores of the frame dispatcher as byte patches.

    Each site is `mov qword ptr [rsp+disp32], 0x18` (12 bytes: `48 c7 84 24`,
    the displacement, the imm32); only the imm32 changes.  The displacements
    are per build in ``NAME_CAP_DISPS`` (2301: 0x810, 0x810, 0x810, 0x420;
    2801: 0x940, 0x940, 0x940, 0x3D00).
    """
    sites = table["NAME_CAP_SITES"]
    disps = table.get("NAME_CAP_DISPS", (0x810, 0x810, 0x810, 0x420))
    if len(disps) != len(sites):
        raise ValueError("NAME_CAP_DISPS does not match NAME_CAP_SITES")
    patches = []
    for va, disp in zip(sites, disps):
        original = (bytes.fromhex("48c78424")
                    + struct.pack("<I", disp)
                    + struct.pack("<I", table["NAME_CAP_ORIGINAL"]))
        patch = original[:8] + struct.pack("<I", table["NAME_CAP_PATCH"])
        patches.append((va, original, patch))
    return patches


def _make_stub_2301(address=_2301["STUB_ADDRESS"]):
    if address != _2301["STUB_ADDRESS"]:
        raise ValueError("styled-chat 2301 stub is assembled for the fixed .rdata cave")
    stub = bytearray(STUB)
    if struct.unpack_from("<I", stub, 3)[0] != 0x13850:
        raise ValueError("unexpected 1602 chat Vec displacement")
    struct.pack_into("<I", stub, 3, _2301["CHAT_VEC_PTR"])
    return _relink(stub, STUB_ADDRESS, address, (
        (0xAE, ALLOC, _2301["ALLOC"]),
        (0x119, ALLOC, _2301["ALLOC"]),
        (0x1B7, DEALLOC, _2301["DEALLOC"]),
        (0x1D3, DEALLOC, _2301["DEALLOC"]),
        (0x219, RESUME, _2301["RESUME"]),
    ))


def _make_stub_extra_2301(address=_2301["STUB_EXTRA_ADDRESS"]):
    if address != _2301["STUB_EXTRA_ADDRESS"]:
        raise ValueError("styled-chat 2301 extra stub is assembled for the fixed .rdata cave")
    return _relink(_STUB_EXTRA, STUB_EXTRA_ADDRESS, address, (
        (0x7E, ALLOC, _2301["ALLOC"]),
        (0xBE, ALLOC, _2301["ALLOC"]),
    ))


def _make_gradient_code_2301():
    """Re-link the style hook and append the 2301 palette stub and table."""
    base = _2301["GRADIENT_CAVE_ADDRESS"]
    _verify_palette_stub(_PALETTE_STUB_2301, _2301, "2301")
    style = bytearray(_relink(_STYLE_HOOK, GRADIENT_CAVE_ADDRESS, base, (
        (0x12, GRADIENT_SELECTOR_ADDRESS, _2301["GRADIENT_SELECTOR_ADDRESS"]),
        (0x1B, 0x1407F28F3, _2301["STYLE_RESUME"]),
    )))
    if style[0:3] != bytes.fromhex("c74424"):
        raise ValueError("unexpected style hook original")
    style[3] = _2301["STYLE_WRITE_SLOT"] & 0xFF
    if style[8:12] != bytes.fromhex("0fb68424"):
        raise ValueError("unexpected style-byte read in the style hook")
    struct.pack_into("<I", style, 12, _2301["STYLE_SLOT"])
    head = bytes(style).ljust(0x41, b"\0")
    head = head[:0x1F] + struct.pack("<ff", 1.0, 255.0) + head[0x27:]
    return head + _PALETTE_STUB_2301.ljust(0x200, b"\0") + _GRADIENT_TABLE


def _make_gradient_style_patch_2301():
    return relative(b"\xe9", _2301["GRADIENT_STYLE_HOOK_VA"],
                    _2301["GRADIENT_CAVE_ADDRESS"]) + b"\x90" * 3


def _make_gradient_color_patch_2301():
    return relative(b"\xe9", _2301["GRADIENT_COLOR_HOOK_VA"],
                    _2301["GRADIENT_CAVE_ADDRESS"] + 0x41)


def _make_hook_jump_2301():
    return relative(b"\xe9", _2301["HOOK"], _2301["STUB_ADDRESS"])


def _make_printer_trampoline_2301():
    base = _2301["PRINTER_TRAMPOLINE_ADDRESS"]
    code = bytearray(bytes.fromhex("c74424780000ff00"))   # [rsp+0x78] = 0x00ff0000
    code += bytes.fromhex("41b8b8000000")                 # mov r8d, 0xb8
    code += bytes.fromhex("488d542440")                   # lea rdx, [rsp+0x40]
    code += relative(b"\xe8", base + len(code), _2301["MEMCPY"])
    code += relative(b"\xe9", base + len(code), _2301["PRINTER_COPY_HOOK"] + 5)
    return bytes(code)


def _make_stub_2801(address=_2801["STUB_ADDRESS"]):
    if address != _2801["STUB_ADDRESS"]:
        raise ValueError("styled-chat 2801 stub is assembled for the fixed .rdata cave")
    stub = bytearray(STUB)
    if struct.unpack_from("<I", stub, 3)[0] != 0x13850:
        raise ValueError("unexpected 1602 chat Vec displacement")
    struct.pack_into("<I", stub, 3, _2801["CHAT_VEC_PTR"])
    return _relink(stub, STUB_ADDRESS, address, (
        (0xAE, ALLOC, _2801["ALLOC"]),
        (0x119, ALLOC, _2801["ALLOC"]),
        (0x1B7, DEALLOC, _2801["DEALLOC"]),
        (0x1D3, DEALLOC, _2801["DEALLOC"]),
        (0x219, RESUME, _2801["RESUME"]),
    ))


def _make_stub_extra_2801(address=_2801["STUB_EXTRA_ADDRESS"]):
    if address != _2801["STUB_EXTRA_ADDRESS"]:
        raise ValueError("styled-chat 2801 extra stub is assembled for the fixed .rdata cave")
    return _relink(_STUB_EXTRA, STUB_EXTRA_ADDRESS, address, (
        (0x7E, ALLOC, _2801["ALLOC"]),
        (0xBE, ALLOC, _2801["ALLOC"]),
    ))


def _make_gradient_code_2801():
    """Re-link the style hook and append the 2801 palette stub and table."""
    base = _2801["GRADIENT_CAVE_ADDRESS"]
    _verify_palette_stub(_PALETTE_STUB_2801, _2801, "2801")
    style = bytearray(_relink(_STYLE_HOOK, GRADIENT_CAVE_ADDRESS, base, (
        (0x12, GRADIENT_SELECTOR_ADDRESS, _2801["GRADIENT_SELECTOR_ADDRESS"]),
        (0x1B, 0x1407F28F3, _2801["STYLE_RESUME"]),
    )))
    if style[0:3] != bytes.fromhex("c74424"):
        raise ValueError("unexpected style hook original")
    style[3] = _2801["STYLE_WRITE_SLOT"] & 0xFF
    if style[8:12] != bytes.fromhex("0fb68424"):
        raise ValueError("unexpected style-byte read in the style hook")
    struct.pack_into("<I", style, 12, _2801["STYLE_SLOT"])
    head = bytes(style).ljust(0x41, b"\0")
    head = head[:0x1F] + struct.pack("<ff", 1.0, 255.0) + head[0x27:]
    return head + _PALETTE_STUB_2801.ljust(0x200, b"\0") + _GRADIENT_TABLE


def _make_gradient_style_patch_2801():
    return relative(b"\xe9", _2801["GRADIENT_STYLE_HOOK_VA"],
                    _2801["GRADIENT_CAVE_ADDRESS"]) + b"\x90" * 3


def _make_gradient_color_patch_2801():
    return relative(b"\xe9", _2801["GRADIENT_COLOR_HOOK_VA"],
                    _2801["GRADIENT_CAVE_ADDRESS"] + 0x41)


def _make_hook_jump_2801():
    return relative(b"\xe9", _2801["HOOK"], _2801["STUB_ADDRESS"])


def _make_printer_trampoline_2801():
    base = _2801["PRINTER_TRAMPOLINE_ADDRESS"]
    code = bytearray(bytes.fromhex("c74424780000ff00"))   # [rsp+0x78] = 0x00ff0000
    code += bytes.fromhex("41b8b8000000")                 # mov r8d, 0xb8
    code += bytes.fromhex("488d542440")                   # lea rdx, [rsp+0x40]
    code += relative(b"\xe8", base + len(code), _2801["MEMCPY"])
    code += relative(b"\xe9", base + len(code), _2801["PRINTER_COPY_HOOK"] + 5)
    return bytes(code)


BUILDS = {
    "2001": {
        "SOURCE_SHA256": _2001["SOURCE_SHA256"],
        "HOOK": _2001["HOOK"],
        "RESUME": _2001["RESUME"],
        "STUB_ADDRESS": _2001["STUB_ADDRESS"],
        "STUB_EXTRA_ADDRESS": _2001["STUB_EXTRA_ADDRESS"],
        "ALLOC": _2001["ALLOC"],
        "DEALLOC": _2001["DEALLOC"],
        "COLOR_PARSE_VA": _2001["COLOR_PARSE_VA"],
        "COLOR_PARSE_ORIGINAL": _2001["COLOR_PARSE_ORIGINAL"],
        "COLOR_PARSE_PATCH": _2001["COLOR_PARSE_PATCH"],
        "GRADIENT_SELECTOR_ADDRESS": _2001["GRADIENT_SELECTOR_ADDRESS"],
        "GRADIENT_STYLE_HOOK_VA": _2001["GRADIENT_STYLE_HOOK_VA"],
        "GRADIENT_STYLE_HOOK_PATCH": _make_gradient_style_patch_2001(),
        "GRADIENT_COLOR_HOOK_VA": _2001["GRADIENT_COLOR_HOOK_VA"],
        "GRADIENT_COLOR_HOOK_PATCH": _make_gradient_color_patch_2001(),
        "GRADIENT_CAVE_ADDRESS": _2001["GRADIENT_CAVE_ADDRESS"],
        "STUB": _make_stub_2001(),
        "_STUB_EXTRA": _make_stub_extra_2001(),
        "GRADIENT_CODE": _make_gradient_code_2001(),
        "PRINTER_COPY_HOOK": _2001["PRINTER_COPY_HOOK"],
        "PRINTER_COPY_ORIGINAL": _2001["PRINTER_COPY_ORIGINAL"],
        "PRINTER_TRAMPOLINE_ADDRESS": _2001["PRINTER_TRAMPOLINE_ADDRESS"],
        "PRINTER_COPY_PATCH": relative(b"\xe9", _2001["PRINTER_COPY_HOOK"],
                                       _2001["PRINTER_TRAMPOLINE_ADDRESS"]),
        "PRINTER_TRAMPOLINE": _make_printer_trampoline_2001(),
        "MEMCPY": _2001["MEMCPY"],
        "make_stub": _make_stub_2001,
        "make_hook_jump": _make_hook_jump_2001,
    },
    # --------------------------------------------------------------------- #
    # 2103 (2026122103, SHA-256 3781888a...dada)
    #
    # Evidence (pristine 2103 exe):
    #   * the entry append function 0x14038E8C0 is the 2001 0x1403873D0
    #     re-linked: `imul rcx,r12,0xb8; add rcx,[r14+0x19110]; lea
    #     rdx,[rsp+0x40]; mov r8d,0xb8; call 0x1426443D0; lea rdx,[r12+1];
    #     mov [r14+0x19118],rdx`, so HOOK=0x14038EB0B, RESUME=0x14038EB10 and
    #     the chat Vec is client+0x19108/0x19110/0x19118 (entry still 0xB8).
    #   * ALLOC/DEALLOC: 0x141AE7E30 `jmp 0x1425BC2C0` / 0x141AE7E40
    #     `jmp 0x1425BC330` is the same adjacent thunk pair (the function
    #     calls the deallocator after the hook with rcx=ptr, rdx=len, r8d=1);
    #     10115 direct call xrefs to the allocator.
    #   * color-parse gate: 0x140EE1618 `74 16 je` after `cmp byte
    #     [rsp+0x210],0`, then `cmp r9d,0xa7 / jne` - the same two-test gate.
    #   * gradient style hook: 0x140D504AE `c7 44 24 68 00..` followed by the
    #     unique `lea r15,[rdi+r14]; xor eax,eax; test r14,r14` of the 2103
    #     name-style function 0x140D4FF50 (2001 0x140AE5350).
    #   * gradient color hook: 0x1406B2276, the 2103 gradient interpolator
    #     0x1406B21A0 (the 2001 0x1406A9630 function: same decompiled
    #     structure).  The 2103 renderer replaced the inlined per-channel
    #     roundf interpolation with a colour-stop struct + call
    #     0x140E95C90, so a 2103 palette stub is assembled separately (below).
    #   * roundf thunk 0x142644528: `jmp [rip+..]` to the roundf IAT slot
    #     0x143435A28 (import api-ms-win-crt-math).
    #   * printer copy: 0x14032BFBF `call 0x1426443D0` after `lea
    #     rdx,[rsp+0x40]; mov r8d,0xb8` (the printer is 0x14032BDB0, 2001
    #     0x1403243D0); the trampoline's original memcpy target is the same
    #     0x1426443D0.
    # --------------------------------------------------------------------- #
    "2103": {
        "SOURCE_SHA256": _2103["SOURCE_SHA256"],
        "HOOK": _2103["HOOK"],
        "RESUME": _2103["RESUME"],
        "STUB_ADDRESS": _2103["STUB_ADDRESS"],
        "STUB_EXTRA_ADDRESS": _2103["STUB_EXTRA_ADDRESS"],
        "ALLOC": _2103["ALLOC"],
        "DEALLOC": _2103["DEALLOC"],
        "COLOR_PARSE_VA": _2103["COLOR_PARSE_VA"],
        "COLOR_PARSE_ORIGINAL": _2103["COLOR_PARSE_ORIGINAL"],
        "COLOR_PARSE_PATCH": _2103["COLOR_PARSE_PATCH"],
        "GRADIENT_SELECTOR_ADDRESS": _2103["GRADIENT_SELECTOR_ADDRESS"],
        "GRADIENT_STYLE_HOOK_VA": _2103["GRADIENT_STYLE_HOOK_VA"],
        "GRADIENT_STYLE_HOOK_ORIGINAL": _2103["GRADIENT_STYLE_HOOK_ORIGINAL"],
        "GRADIENT_STYLE_HOOK_PATCH": _make_gradient_style_patch_2103(),
        "GRADIENT_COLOR_HOOK_VA": _2103["GRADIENT_COLOR_HOOK_VA"],
        "GRADIENT_COLOR_HOOK_ORIGINAL": _2103["GRADIENT_COLOR_HOOK_ORIGINAL"],
        "GRADIENT_COLOR_HOOK_PATCH": _make_gradient_color_patch_2103(),
        "GRADIENT_CAVE_ADDRESS": _2103["GRADIENT_CAVE_ADDRESS"],
        "STUB": _make_stub_2103(),
        "_STUB_EXTRA": _make_stub_extra_2103(),
        "GRADIENT_CODE": _make_gradient_code_2103(),
        "PRINTER_COPY_HOOK": _2103["PRINTER_COPY_HOOK"],
        "PRINTER_COPY_ORIGINAL": _2103["PRINTER_COPY_ORIGINAL"],
        "PRINTER_TRAMPOLINE_ADDRESS": _2103["PRINTER_TRAMPOLINE_ADDRESS"],
        "PRINTER_COPY_PATCH": relative(b"\xe9", _2103["PRINTER_COPY_HOOK"],
                                       _2103["PRINTER_TRAMPOLINE_ADDRESS"]),
        "PRINTER_TRAMPOLINE": _make_printer_trampoline_2103(),
        "MEMCPY": _2103["MEMCPY"],
        "make_stub": _make_stub_2103,
        "make_hook_jump": _make_hook_jump_2103,
    },
    # --------------------------------------------------------------------- #
    # 2301 (2026122301, SHA-256 ec7ed143...19d9)
    #
    # Evidence (pristine 2301 exe):
    #   * entry append function (inside the 2301 game.rs function
    #     0x14037E1A0): `imul rcx,r12,0xb8; add rcx,[r14+0x192C8]; lea
    #     rdx,[rsp+0x40]; mov r8d,0xb8; call 0x1426253A0; lea rdx,[r12+1];
    #     mov [r14+0x192D0],rdx` - HOOK=0x14038DD4B (original 49 8d 54 24 01),
    #     RESUME=0x14038DD50, chat Vec client+0x192C0/0x192C8/0x192D0 (entry
    #     still 0xB8 bytes; the Vec moved +0x1B8 from 2103's 0x19108/10/18).
    #   * ALLOC/DEALLOC: the three thunks are 0x141AE8C60 -> 0x14259D290
    #     (GetProcessHeap + HeapAlloc), 0x141AE8C70 -> 0x14259D300
    #     (GetProcessHeap + HeapFree) and 0x141AE8C80 -> 0x14259D330
    #     (GetProcessHeap + HeapReAlloc) - the same alloc/dealloc/realloc order
    #     as 2103's 0x141AE7E30/E40/E50.  The stub therefore takes
    #     ALLOC=0x141AE8C60 and DEALLOC=0x141AE8C70.
    #   * color-parse gate: 0x140D2C2E8 `74 16 je` after `cmp byte
    #     [rsp+0x210],0`, then `cmp r9d,0xa7 / jne` - the same two-test gate.
    #   * gradient style hook: 0x140C8D2FE `c7 44 24 68 00..` in the
    #     chat_style.rs function 0x140C8CCB0; the style byte is
    #     [rsp+0x1F0] (read at 0x140C8CE29, and 0x140C8CE3C jumps to the hook
    #     when style != 1), the same slots as 2103.  STYLE_RESUME=0x140C8D306.
    #   * gradient color hook: 0x1406B7EE6 `c6 44 24 2e ff` in the 2301
    #     gradient interpolator 0x1406B78C0; it builds the colour-stop struct
    #     at [rsp+0x2c..0x34] and calls 0x140CDFBB0, then the epilogue at
    #     PALETTE_RESUME=0x1406B7F64 (`add rsp,0x68; ret`).
    #   * roundf thunk 0x1426254F0: `jmp [0x14341CA18]` (import roundf).
    #   * printer copy: 0x14032B2AF `call 0x1426253A0` after `lea
    #     rdx,[rsp+0x40]; mov r8d,0xb8` (the printer is 0x14032B0A0); the
    #     trampoline's original memcpy target is the same 0x1426253A0.
    #   * stub / stub-extra / gradient code / selector / trampoline caves:
    #     zero runs at rdata_block+0x37, rdata_block+0x427,
    #     rdata_gradient+0, tls_padding+0x1EF and rdata_chat_notice+0x6A.
    # --------------------------------------------------------------------- #
    "2301": {
        "SOURCE_SHA256": _2301["SOURCE_SHA256"],
        "HOOK": _2301["HOOK"],
        "RESUME": _2301["RESUME"],
        "STUB_ADDRESS": _2301["STUB_ADDRESS"],
        "STUB_EXTRA_ADDRESS": _2301["STUB_EXTRA_ADDRESS"],
        "ALLOC": _2301["ALLOC"],
        "DEALLOC": _2301["DEALLOC"],
        "COLOR_PARSE_VA": _2301["COLOR_PARSE_VA"],
        "COLOR_PARSE_ORIGINAL": _2301["COLOR_PARSE_ORIGINAL"],
        "COLOR_PARSE_PATCH": _2301["COLOR_PARSE_PATCH"],
        "GRADIENT_SELECTOR_ADDRESS": _2301["GRADIENT_SELECTOR_ADDRESS"],
        "GRADIENT_STYLE_HOOK_VA": _2301["GRADIENT_STYLE_HOOK_VA"],
        "GRADIENT_STYLE_HOOK_ORIGINAL": _2301["GRADIENT_STYLE_HOOK_ORIGINAL"],
        "GRADIENT_STYLE_HOOK_PATCH": _make_gradient_style_patch_2301(),
        "GRADIENT_COLOR_HOOK_VA": _2301["GRADIENT_COLOR_HOOK_VA"],
        "GRADIENT_COLOR_HOOK_ORIGINAL": _2301["GRADIENT_COLOR_HOOK_ORIGINAL"],
        "GRADIENT_COLOR_HOOK_PATCH": _make_gradient_color_patch_2301(),
        "GRADIENT_CAVE_ADDRESS": _2301["GRADIENT_CAVE_ADDRESS"],
        "STUB": _make_stub_2301(),
        "_STUB_EXTRA": _make_stub_extra_2301(),
        "GRADIENT_CODE": _make_gradient_code_2301(),
        "PRINTER_COPY_HOOK": _2301["PRINTER_COPY_HOOK"],
        "PRINTER_COPY_ORIGINAL": _2301["PRINTER_COPY_ORIGINAL"],
        "PRINTER_TRAMPOLINE_ADDRESS": _2301["PRINTER_TRAMPOLINE_ADDRESS"],
        "PRINTER_COPY_PATCH": relative(b"\xe9", _2301["PRINTER_COPY_HOOK"],
                                       _2301["PRINTER_TRAMPOLINE_ADDRESS"]),
        "PRINTER_TRAMPOLINE": _make_printer_trampoline_2301(),
        "MEMCPY": _2301["MEMCPY"],
        "NAME_LIMIT_PATCHES": _make_name_limit_patches(_2301),
        "make_stub": _make_stub_2301,
        "make_hook_jump": _make_hook_jump_2301,
    },
    # --------------------------------------------------------------------- #
    # 2801 (2026122801, SHA-256 bd189af2...d8d2)
    #
    # Evidence (pristine 2801 exe):
    #   * entry append function 0x140434280..0x1404345F2 (the 2301
    #     0x14038DD34 twin): `add ecx,[rsi+0x1A978]; lea rdx,[rsp+0x40];
    #     mov r8d,0xB8; call 0x142DCBF20; lea rdx,[r12+1]; mov
    #     [r14+0x1A980],rdx` - HOOK=0x1404344CB (original 49 8d 54 24 01),
    #     RESUME=0x1404344D0; the native hook is the call at 0x1404344C6
    #     (`call 0x142DCBF20`, original e8557a9902).  Chat Vec is
    #     client+0x1A970 cap / +0x1A978 ptr / +0x1A980 len, entry still 0xB8
    #     bytes (`styled_entry_2801.c`).
    #   * ALLOC/DEALLOC: the three thunks are 0x14228F830 -> 0x142D43E10,
    #     0x14228F840 -> 0x142D43E80 and 0x14228F850 -> 0x142D43EB0 (the same
    #     alloc/dealloc/realloc order and bodies as 2301's 0x141AE8C60/C70/C80).
    #   * color-parse gate: 2801 duplicates the flag test per UTF-8 length;
    #     U+00A7 (UTF-8 C2 A7, 2 bytes) reaches the `75 18 jne` at
    #     0x14216BDA6 in 0x14216B4A0; patched to `eb 18 jmp` (2301 had one
    #     `74 16 je` and NOPed it).  `styled_color_parse.c` line 359.
    #   * gradient style hook: 0x141A366BE `c7 44 24 70 00..` in
    #     0x141A36160; style byte [rsp+0x1F0], STYLE_RESUME=0x141A366C6.
    #   * gradient color hook: 0x14083B986 `c6 44 24 2e ff` in 0x14083B8B0;
    #     the epilogue is PALETTE_RESUME=0x14083BA04 (`add rsp,0x68; ret`).
    #   * roundf thunk 0x142DCC070: `jmp [0x143D08A18]`.
    #   * printer copy: 0x1403C616F `call 0x142DCBF20` after `lea
    #     rdx,[rsp+0x40]; mov r8d,0xb8` (the printer is 0x1403C5F60); the
    #     trampoline's original memcpy target is the same 0x142DCBF20.
    #   * stub / stub-extra / gradient code / selector / trampoline caves:
    #     zero runs at rdata_block 0x143745391+0x37 / +0x427,
    #     rdata_gradient 0x143895B3F+0, data_padding 0x142E68770+0x4F and
    #     rdata_chat_notice 0x1437488D8+0x6A.
    # --------------------------------------------------------------------- #
    "2801": {
        "SOURCE_SHA256": _2801["SOURCE_SHA256"],
        "HOOK": _2801["HOOK"],
        "RESUME": _2801["RESUME"],
        "STUB_ADDRESS": _2801["STUB_ADDRESS"],
        "STUB_EXTRA_ADDRESS": _2801["STUB_EXTRA_ADDRESS"],
        "ALLOC": _2801["ALLOC"],
        "DEALLOC": _2801["DEALLOC"],
        "COLOR_PARSE_VA": _2801["COLOR_PARSE_VA"],
        "COLOR_PARSE_ORIGINAL": _2801["COLOR_PARSE_ORIGINAL"],
        "COLOR_PARSE_PATCH": _2801["COLOR_PARSE_PATCH"],
        "GRADIENT_SELECTOR_ADDRESS": _2801["GRADIENT_SELECTOR_ADDRESS"],
        "GRADIENT_STYLE_HOOK_VA": _2801["GRADIENT_STYLE_HOOK_VA"],
        "GRADIENT_STYLE_HOOK_ORIGINAL": _2801["GRADIENT_STYLE_HOOK_ORIGINAL"],
        "GRADIENT_STYLE_HOOK_PATCH": _make_gradient_style_patch_2801(),
        "GRADIENT_COLOR_HOOK_VA": _2801["GRADIENT_COLOR_HOOK_VA"],
        "GRADIENT_COLOR_HOOK_ORIGINAL": _2801["GRADIENT_COLOR_HOOK_ORIGINAL"],
        "GRADIENT_COLOR_HOOK_PATCH": _make_gradient_color_patch_2801(),
        "GRADIENT_CAVE_ADDRESS": _2801["GRADIENT_CAVE_ADDRESS"],
        "STUB": _make_stub_2801(),
        "_STUB_EXTRA": _make_stub_extra_2801(),
        "GRADIENT_CODE": _make_gradient_code_2801(),
        "PRINTER_COPY_HOOK": _2801["PRINTER_COPY_HOOK"],
        "PRINTER_COPY_ORIGINAL": _2801["PRINTER_COPY_ORIGINAL"],
        "PRINTER_TRAMPOLINE_ADDRESS": _2801["PRINTER_TRAMPOLINE_ADDRESS"],
        "PRINTER_COPY_PATCH": relative(b"\xe9", _2801["PRINTER_COPY_HOOK"],
                                       _2801["PRINTER_TRAMPOLINE_ADDRESS"]),
        "PRINTER_TRAMPOLINE": _make_printer_trampoline_2801(),
        "MEMCPY": _2801["MEMCPY"],
        "NAME_LIMIT_PATCHES": _make_name_limit_patches(_2801),
        "make_stub": _make_stub_2801,
        "make_hook_jump": _make_hook_jump_2801,
    },
}
