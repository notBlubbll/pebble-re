"""Full terrain illumination for the 2026121207 client (shader text patch).

The Hall dimension renders with a dark fixed sky/lighting and ignores the
normal `/time` clock for its block light. The terrain WGSL shader's `curve`
function maps a 0..15 light level to a 0.05..1.0 brightness; replacing its
body with `return vec3<f32>(1.0);` makes every terrain/entity light level
contribute full brightness. Face shading and corner AO are unchanged, so the
world stays readable and fully illuminated in the Hall and every other realm.

The patch edits the embedded WGSL text in `.rdata` in place with the same
byte length (161 bytes), so no section headers or offsets move. Exact
2026121207 build only (SHA-256 8ade...).
"""
import hashlib

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
CURVE_VA = 0x1421D47A0
CURVE_ORIGINAL = (
    b"fn curve(l: vec3<f32>) -> vec3<f32> {\n"
    b"    let x = 1.0 - clamp(l, vec3<f32>(0.0), vec3<f32>(15.0)) / 15.0;\n"
    b"    return (1.0 - x) / (x * 3.0 + 1.0) * 0.95 + 0.05;\n"
    b"}"
)
CURVE_REPLACEMENT = (
    b"fn curve(l: vec3<f32>) -> vec3<f32> {\n"
    b"    return vec3<f32>(1.0);"
    + b" " * 96
    + b"}"
)
assert len(CURVE_REPLACEMENT) == len(CURVE_ORIGINAL)


def make_patch():
    return CURVE_REPLACEMENT


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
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
