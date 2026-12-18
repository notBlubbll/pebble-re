"""Archived Hall-only full terrain illumination for the 2026121602 client.

Archived: disabled by default and not in `build_pbmod.default_mods`; opt in via
`--archived` (or package export with `build_pbmod --archived`).

The Hall dimension renders with a dark fixed void sky/lighting: its Globals
uniform has `g.extra.y = -1` (void sky) and `g.fog.z = 11` (sky light taken
away), while normal realms use their own sky/light values. The terrain WGSL
shader's `curve` function maps a 0..15 light level to a 0.05..1.0 brightness;
the replacement returns full brightness only when `g.extra.y < -0.5` and
`g.fog.z > 5.0` (the Hall), and keeps the original curve elsewhere (Home and
normal dimensions). Face shading and corner AO are unchanged.

The patch edits the embedded WGSL text in `.rdata` at `0x1425F6FAB` in place
with the same byte length (161 bytes), so no section headers or offsets move.
Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import hashlib

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
CURVE_VA = 0x1425F6FAB
CURVE_ORIGINAL = (
    b"fn curve(l: vec3<f32>) -> vec3<f32> {\n"
    b"    let x = 1.0 - clamp(l, vec3<f32>(0.0), vec3<f32>(15.0)) / 15.0;\n"
    b"    return (1.0 - x) / (x * 3.0 + 1.0) * 0.95 + 0.05;\n"
    b"}"
)
_CURVE_BODY = (
    b"fn curve(l:vec3<f32>)->vec3<f32>{\n"
    b"if(g.extra.y < -0.5 && g.fog.z > 5.0){return vec3<f32>(1.0);}\n"
    b"return l/(60.0-3.0*l)*0.95+0.05;\n"
)
CURVE_REPLACEMENT = (
    _CURVE_BODY
    + b" " * (len(CURVE_ORIGINAL) - len(_CURVE_BODY) - 1)
    + b"}"
)
assert len(CURVE_REPLACEMENT) == len(CURVE_ORIGINAL)


def make_patch():
    return CURVE_REPLACEMENT


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != 0x140000000:
        raise ValueError("unexpected image base")
    offset = pe.get_offset_from_rva(CURVE_VA - pe.OPTIONAL_HEADER.ImageBase)
    if source[offset:offset + len(CURVE_ORIGINAL)] != CURVE_ORIGINAL:
        raise ValueError("unexpected original shader curve function")
    result = bytearray(source)
    result[offset:offset + len(CURVE_REPLACEMENT)] = CURVE_REPLACEMENT
    return bytes(result)
