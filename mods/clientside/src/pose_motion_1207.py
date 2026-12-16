"""Always send `pose_motion` (with head pitch) on the 2026121207 client.

The stock client builds its periodic pose message at `0x1402f3730`. It reads
position and yaw from the client, defaults the variant to `pose` (0x40), and
only switches to `pose_motion` (0x41) with the packed `motion` u64 when
`client+0x61ea == 1`. That latch is normally set by an internal v4 record the
local server does not send, so local clients only send bare `pose` packets
(no animation flags and no head pitch).

NOPing the branch at `0x1402f376d` makes the builder always call the motion
packer `0x1402f33f0` and emit `pose_motion`, whose `motion` bits 16..23 carry
the signed head pitch in degrees. Exact 2026121207 build only (SHA-256 8ade...).
"""
import hashlib

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
POSE_MOTION_BRANCH_VA = 0x1402F376D
POSE_MOTION_BRANCH_ORIGINAL = bytes.fromhex("750e")  # jne 0x1402f377d (skip motion)
POSE_MOTION_BRANCH_PATCH = b"\x90" * len(POSE_MOTION_BRANCH_ORIGINAL)


def make_patch():
    return POSE_MOTION_BRANCH_PATCH


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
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
