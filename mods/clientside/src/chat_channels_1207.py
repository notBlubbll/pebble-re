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


_2001_SHA256 = "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816"

#: Build 2001: the latch is client+0xC959 (written by the PBCHST v4 handler
#: at 0x1403E23C2).  At 0x14004FBB5 the client tests it; when clear it jumps
#: to 0x140051DF1 and sends chat tag 0x49, otherwise it sends tag 0x4C with the
#: channel flags built from client+0x18A93/0x18A94.  NOPing the `je` keeps the
#: channel-aware path, as in 1602.
BUILDS = {
    "2103": {
        "SOURCE_SHA256": "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
        # 0x14004F083 `cmp byte [rdi+0xc969],0` / 0x14004F08A `0f8451220000
        # je 0x1400512E1` - the same send-path branch as 2001 (latch
        # client+0xC969, 2001: client+0xC959 at 0x14004FBB5).
        "CHAT_BRANCH_VA": 0x14004F08A,
        "CHAT_BRANCH_ORIGINAL": bytes.fromhex("0f8451220000"),  # je 0x1400512E1
    },
    # Build 2301: the same send-path branch at 0x14004F42A
    # (`cmp byte [rdi+0x112a2],0` at 0x14004F423), `je 0x140051681`.
    "2301": {
        "SOURCE_SHA256": "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
        "CHAT_BRANCH_VA": 0x14004F42A,
        "CHAT_BRANCH_ORIGINAL": bytes.fromhex("0f8451220000"),  # je 0x140051681
    },
    # Build 2801: the same send-path branch in the chat-input function
    # 0x140056BE0 (2301: 0x140049BB0; the 2301 site `cmp byte [rdi+0x112a2],0`
    # at 0x14004F423 is `cmp byte [rdi+0xe398],0` at 0x14005F3C9), `je
    # 0x1400628C2`.  The latch moved 0x112a2 -> 0xe398 (checked at both
    # 0x14005824D and 0x14005F3C9, as on 2301 at 0x14004B2C0 / 0x14004F423).
    "2801": {
        "SOURCE_SHA256": "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
        "CHAT_BRANCH_VA": 0x14005F3D0,
        "CHAT_BRANCH_ORIGINAL": bytes.fromhex("0f84ec340000"),  # je 0x1400628C2
    },
    "2001": {
        "SOURCE_SHA256": _2001_SHA256,
        "CHAT_BRANCH_VA": 0x14004FBBC,
        "CHAT_BRANCH_ORIGINAL": bytes.fromhex("0f842f220000"),  # je 0x140051DF1
    },
}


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
