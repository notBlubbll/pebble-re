"""Enable channel-aware chat sending on the 2026121207 client.

The client checks a per-process latch at `app+0x6215` before choosing between
untagged `chat` and channel-aware `channel_chat`. The latch is normally set by
the internal `PBCHST` v4 record, whose wire producer is not known, so local
server sessions send untagged `chat` and lose the Global/World/Friends
selection.

This patch NOPs the branch at `0x14003fd76` (`je 0x140041902`) so the client
always takes the `channel_chat` path. It then sends `channel_chat` with the
selected `global` / `friends` flags, which the local server and proxy already
route. Exact 2026121207 build only (SHA-256 8ade...).
"""
import hashlib

SOURCE_SHA256 = "8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610"
CHAT_BRANCH_VA = 0x14003FD76
CHAT_BRANCH_ORIGINAL = bytes.fromhex("0f84861b0000")  # je 0x140041902
CHAT_BRANCH_PATCH = b"\x90" * len(CHAT_BRANCH_ORIGINAL)


def make_patch():
    return CHAT_BRANCH_PATCH


def patch_image(source):
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121207 build")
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
