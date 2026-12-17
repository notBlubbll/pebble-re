"""Enable channel-aware chat sending on the 2026121602 client.

The client checks a per-process latch at `client+0xB982` before choosing
between untagged `chat` and channel-aware `channel_chat`. The 1602 client
sends its own `PBCHST\0\x03` ping; a server that answers with the v4 pong
(`PBCHST\0\x04`) sets the latch, so the local server already gets
channel-aware chat without this patch. Keep it as a fallback for servers that
do not reply +1.

This patch NOPs the branch at `0x140047CFD` (`je 0x140047FD5`) so the client
always takes the `channel_chat` path. It then sends `channel_chat` with the
selected `global` / `friends` flags, which the local server and proxy already
route. Exact 2026121602 build only (SHA-256 ddda...23bd).
"""
import hashlib

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
CHAT_BRANCH_VA = 0x140047CFD
CHAT_BRANCH_ORIGINAL = bytes.fromhex("0f84d2020000")  # je 0x140047FD5
CHAT_BRANCH_PATCH = b"\x90" * len(CHAT_BRANCH_ORIGINAL)


def make_patch():
    return CHAT_BRANCH_PATCH


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != 0x140000000:
        raise ValueError("unexpected image base")
    offset = pe.get_offset_from_rva(CHAT_BRANCH_VA - pe.OPTIONAL_HEADER.ImageBase)
    if source[offset:offset + len(CHAT_BRANCH_ORIGINAL)] != CHAT_BRANCH_ORIGINAL:
        raise ValueError("unexpected original chat send branch")
    result = bytearray(source)
    result[offset:offset + len(CHAT_BRANCH_PATCH)] = CHAT_BRANCH_PATCH
    return bytes(result)
