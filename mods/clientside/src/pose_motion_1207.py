"""Always send `pose_motion` (with head pitch) on the 2026121602 client.

The stock client builds its periodic pose message in function `0x1403B7830`.
It reads position and yaw from the client, defaults the variant to `pose`
(0x4C), and only switches to `pose_motion` (0x4D) with the packed `motion` u64
when `client+0xB94A == 1`. That latch is normally set by the internal PBMOTN
v4 record; the local server's +1 pong reply sets it, so this NOP is redundant
with a compliant server but harmless.

NOPing the branch at `0x1403B786D` makes the builder always call the motion
packer `0x1403B74D0` and emit `pose_motion`, whose `motion` bits 16..23 carry
the signed head pitch in degrees. Exact 2026121602 build only
(SHA-256 ddda...23bd).
"""
import hashlib

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
POSE_MOTION_BRANCH_VA = 0x1403B786D
POSE_MOTION_BRANCH_ORIGINAL = bytes.fromhex("750e")  # jne 0x1403b787d (skip motion)
POSE_MOTION_BRANCH_PATCH = b"\x90" * len(POSE_MOTION_BRANCH_ORIGINAL)


_2001_SHA256 = "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816"

#: Build 2001: the pose/motion branch in the 2001 pose builder 0x1403F60xx.
#: The latch is client+0xC68A (written by the PBMOTN v4 handler at
#: 0x1403DF737); the branch at 0x1403F6144 selects the bare `pose` variant
#: 0x5F when clear and the motion path (packer call 0x140226340, variant
#: 0x60) when set.  NOPing it always takes the motion path, as in 1602.
BUILDS = {
    "2001": {
        "SOURCE_SHA256": _2001_SHA256,
        "POSE_MOTION_BRANCH_VA": 0x1403F6144,
        "POSE_MOTION_BRANCH_ORIGINAL": bytes.fromhex("742a"),   # je 0x1403F6170
    },
    # Build 2103: pose builder 0x1403FFC50; the latch is client+0xC69A and the
    # branch at 0x1403FFEA4 selects bare `pose` (0x60 path skipped) when clear,
    # the motion packer 0x14022C260 (variant 0x60) when set.  Still redundant
    # with a server that answers the PBMOTN record, so the same status holds.
    "2103": {
        "SOURCE_SHA256": "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
        "POSE_MOTION_BRANCH_VA": 0x1403FFEA4,
        "POSE_MOTION_BRANCH_ORIGINAL": bytes.fromhex("742a"),   # je 0x1403FFED0
    },
    # Build 2301: pose builder at 0x1403FF0B0; the latch is client+0x10FD2 and
    # the branch at 0x1403FF174 reads `je 0x1403FF1A0`, the same `74 2a` shape
    # with the surrounding instructions identical to the 2103 site.
    "2301": {
        "SOURCE_SHA256": "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
        "POSE_MOTION_BRANCH_VA": 0x1403FF174,
        "POSE_MOTION_BRANCH_ORIGINAL": bytes.fromhex("742a"),   # je 0x1403FF1A0
    },
    # Build 2801: pose builder at 0x1404AFBC0 (2301: 0x1403FEF20) - the latch is
    # client+0xE1C2 (2301: client+0x10FD2) and the branch at 0x1404AFE14 reads
    # `je 0x1404AFE40`, the same `74 2a` shape with the surrounding
    # instructions identical to the 2301 site (position 0x1BC50, yaw 0x1BC74
    # right before it; the motion packer is 0x140299EA0, variant 0x7A).
    "2801": {
        "SOURCE_SHA256": "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
        "POSE_MOTION_BRANCH_VA": 0x1404AFE14,
        "POSE_MOTION_BRANCH_ORIGINAL": bytes.fromhex("742a"),   # je 0x1404AFE40
    },
}


def make_patch():
    return POSE_MOTION_BRANCH_PATCH


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != 0x140000000:
        raise ValueError("unexpected image base")
    offset = pe.get_offset_from_rva(POSE_MOTION_BRANCH_VA - pe.OPTIONAL_HEADER.ImageBase)
    if source[offset:offset + len(POSE_MOTION_BRANCH_ORIGINAL)] != POSE_MOTION_BRANCH_ORIGINAL:
        raise ValueError("unexpected original pose-motion branch")
    result = bytearray(source)
    result[offset:offset + len(POSE_MOTION_BRANCH_PATCH)] = POSE_MOTION_BRANCH_PATCH
    return bytes(result)
