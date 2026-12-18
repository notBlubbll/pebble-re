"""Render the viewer's own Online list name in donator orange (2026121602).

The Online list overlay (Tab player list) draws each roster name by calling
the shared name-style routine 0x1407F2340 with the style byte from the
name_styles map: 0=plain, 1=gold (remote players, default yellow #FFBF26),
2=pebble (the viewer's own name, cyan/purple gradient).

This patch hooks the Online-list call site 0x1400AE255 with a 98-byte wrapper
in the unused .text padding at 0x1422A3F70.  Style 2 is drawn through the
plain path (style 0) with the plain-path colours redirected to two globals in
the .data padding at 0x14233B3B0/0x14233B3B4:

    main   #FF8C00  (donator orange)
    shadow #3F2300  (dark orange-brown)

The globals default to white #FFFFFF / shadow #3F3F3F and are restored after
the orange call, so other plain-style names are unchanged.  Styles 0 and 1
tail-jump to 0x1407F2340 unchanged, so remote players keep the default yellow
gold style and chat/overhead styles are untouched.  Exact 2026121602 build
only (SHA-256 ddda...23bd).
"""
import hashlib
import struct

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000

WRAPPER_VA = 0x1422A3F70        # unused .text padding (0x90 bytes)
WRAPPER_ORIGINAL = bytes(98)
WRAPPER = bytes.fromhex(
    "807c24380275564883ec488b442470894424208a442478884424288b84248800000089442438"
    "c644243000c7050b740900ff8c00ffc705057409003f2300ffe88ce354fec705f2730900ffffff"
    "ffc705ec7309003f3f3fff4883c448c3e96ee354fe"
)

CALL_VA = 0x1400AE255           # call 0x1407F2340 in the Online-list row loop
CALL_ORIGINAL = bytes.fromhex("e8e6407400")
NAME_STYLE_VA = 0x1407F2340

MAIN_COLOR_VA = 0x1407F27D4     # lea ebx, [r15 + 0xffffff] (plain main colour)
MAIN_COLOR_ORIGINAL = bytes.fromhex("418d9fffffff00")
MAIN_COLOR_PATCH = bytes.fromhex("8b1dd68bb40190")   # mov ebx, [rip+main global]

SHADOW_COLOR_VA = 0x1407F2849   # or r15d, 0x3f3f3f (plain shadow colour)
SHADOW_COLOR_ORIGINAL = bytes.fromhex("4181cf3f3f3f00")
SHADOW_COLOR_PATCH = bytes.fromhex("448b3d648bb401")  # mov r15d, [rip+shadow global]

GLOBALS_VA = 0x14233B3B0        # unused .data padding (0x50 bytes)
GLOBALS_ORIGINAL = bytes(8)
MAIN_GLOBAL_VA = GLOBALS_VA
SHADOW_GLOBAL_VA = GLOBALS_VA + 4
MAIN_DEFAULT = 0xFFFFFFFF       # opaque white
SHADOW_DEFAULT = 0xFF3F3F3F     # opaque dark gray
DONATOR_ORANGE = 0xFF008CFF     # 0xAABBGGRR = RGB #FF8C00
DONATOR_SHADOW = 0xFF00233F     # 0xAABBGGRR = RGB #3F2300


def make_call_patch(address=WRAPPER_VA):
    return b"\xe8" + struct.pack("<i", address - (CALL_VA + 5))


def make_globals_patch():
    return struct.pack("<II", MAIN_DEFAULT, SHADOW_DEFAULT)


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    wrapper_off = pe.get_offset_from_rva(WRAPPER_VA - IMAGE_BASE)
    if source[wrapper_off:wrapper_off + len(WRAPPER)] != bytes(len(WRAPPER)):
        raise ValueError("expected empty .text padding is unavailable")
    call_off = pe.get_offset_from_rva(CALL_VA - IMAGE_BASE)
    if source[call_off:call_off + len(CALL_ORIGINAL)] != CALL_ORIGINAL:
        raise ValueError("unexpected original Online-list call")
    main_off = pe.get_offset_from_rva(MAIN_COLOR_VA - IMAGE_BASE)
    if source[main_off:main_off + len(MAIN_COLOR_ORIGINAL)] != MAIN_COLOR_ORIGINAL:
        raise ValueError("unexpected original plain main colour instruction")
    shadow_off = pe.get_offset_from_rva(SHADOW_COLOR_VA - IMAGE_BASE)
    if source[shadow_off:shadow_off + len(SHADOW_COLOR_ORIGINAL)] != SHADOW_COLOR_ORIGINAL:
        raise ValueError("unexpected original plain shadow colour instruction")
    globals_off = pe.get_offset_from_rva(GLOBALS_VA - IMAGE_BASE)
    if source[globals_off:globals_off + len(GLOBALS_ORIGINAL)] != bytes(len(GLOBALS_ORIGINAL)):
        raise ValueError("expected empty .data padding is unavailable")
    result = bytearray(source)
    result[wrapper_off:wrapper_off + len(WRAPPER)] = WRAPPER
    result[call_off:call_off + len(CALL_ORIGINAL)] = make_call_patch()
    result[main_off:main_off + len(MAIN_COLOR_PATCH)] = MAIN_COLOR_PATCH
    result[shadow_off:shadow_off + len(SHADOW_COLOR_PATCH)] = SHADOW_COLOR_PATCH
    result[globals_off:globals_off + len(GLOBALS_ORIGINAL)] = make_globals_patch()
    return bytes(result)
