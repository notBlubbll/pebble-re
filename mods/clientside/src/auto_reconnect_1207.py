"""Never let a session expire: the 2301 client reconnects by itself at any age.

The client has an automatic reconnect: when its connection ends with a
"Disconnected" result, the per-frame dispatch (``0x1403ce880``) schedules a
new sign-in with the cached name and reconnect token, with the backoff table
at ``0x1426fac28`` = [0, 500, 1000, 2000, 3000, 5000] ms and an attempt
counter clamped at 5, so it keeps trying every 5 s.  That only works while
the session is young: both places that decide it compare the time since the
connection block was committed at the ``welcome`` (``client+0xb360``) with 59
seconds:

    1403d174d  call     0x14259dae0            ; duration since the welcome
    1403d1752  cmp      rax, 0x3b              ; 59
    1403d1756  jbe      0x1403d17c4            ; young enough: retry
    ...                                       ; else "Lost connection to the server."

    1403ed38f  call     0x14259dae0            ; the same, in the 0xff event handler
    1403ed394  cmp      rax, 0x3b
    1403ed398  jbe      0x1403ed3fe            ; young enough: keep the session
    ...                                       ; else 0x1401d1390: the lost screen

After 59 s a dropped connection therefore ends on "Lost connection to the
server." and waits for the player (``0x1401d1390`` frees the token and writes
-1 to ``client+0xb310``, so no later retry is possible either).  Seen live on
2026-12-27: our server asks a 2301 client to sign in again (a slot change
between the shared and the creative inventory) by sending it one frame it
cannot decode; four times that day the client was back within 2 s, and once
(15:46:37, 118 s after its welcome) it closed its connection and sat on the
lost screen for 7.7 minutes.  The same screen follows every server restart.

The two ``jbe`` are turned into ``jmp`` (``76`` -> ``eb``): the session is
never "expired", the lost screen is never reached from these two branches and
the token is kept, so the client keeps re-signing in by itself - for the
re-sign-in trigger within one backoff step, and after a server restart as
soon as the server accepts again.  Everything else is unchanged: the retry
check at ``0x1403d16fd`` still requires a connection block (``client+0xb310``
!= -1), a name and a cached address.  The attempt counter is clamped at 5
(``0x1403ed2fd``), i.e. every later attempt waits 5000 ms.  Not verified: that
a deliberate sign-out or return to the title clears the connection block; the
stock client faces the same question inside its own 59 s window.  Should a
signed-out client ever sign in again by itself, the escape hatch is the
attempt clamp (``0x1403ed306`` ``48 0f 42 c8`` -> ``90 90 90 90``).

Evidence and addresses: ``.opencode-findings/client-resignin-safety-net/``.
The module constants are build 2301; ``BUILDS`` adds 2801 with its own
addresses (the two context sequences are unique in both exes).
"""
import hashlib

IMAGE_BASE = 0x140000000
TARGET_BUILD = 2026122301
SOURCE_SHA256 = "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9"

# The retry check in the per-frame dispatch: `cmp rax,0x3b; jbe 0x1403d17c4`.
RETRY_CHECK_VA = 0x1403D1756
RETRY_CHECK_ORIGINAL = bytes.fromhex("766c")
RETRY_CHECK_PATCH = bytes.fromhex("eb6c")
# The 0xff "Disconnected" event handler: `cmp rax,0x3b; jbe 0x1403ed3fe`.
DISCONNECT_CHECK_VA = 0x1403ED398
DISCONNECT_CHECK_ORIGINAL = bytes.fromhex("7664")
DISCONNECT_CHECK_PATCH = bytes.fromhex("eb64")

SCALAR_PATCHES = (
    ("retry-never-expires", RETRY_CHECK_VA, RETRY_CHECK_ORIGINAL, RETRY_CHECK_PATCH),
    ("disconnect-never-expires", DISCONNECT_CHECK_VA,
     DISCONNECT_CHECK_ORIGINAL, DISCONNECT_CHECK_PATCH),
)

# The two patched bytes are far too short to be unique in the exe (``76 6c``
# and ``76 64`` occur thousands of times); these are the instructions they
# belong to, each unique in the 2301 exe.
UNIQUE_CONTEXTS = {
    "retry-never-expires": bytes.fromhex("4883f83b766c"),
    "disconnect-never-expires": bytes.fromhex("4883f83b7664"),
}

# The module constants are the 2301 table; the per-build dict exists so the
# loader sees a declared build (and skips every other one).
BUILDS = {
    "2301": {
        "SOURCE_SHA256": SOURCE_SHA256,
        "TARGET_BUILD": TARGET_BUILD,
        "SCALAR_PATCHES": SCALAR_PATCHES,
        "UNIQUE_CONTEXTS": UNIQUE_CONTEXTS,
    },
    # Build 2801: the same two checks keep their instruction shape and their
    # `cmp rax,0x3b` bounds; only the addresses moved.  Each context is still
    # unique in the 2801 exe.
    "2801": {
        "SOURCE_SHA256": ("bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab"
                           "9f0f7aa7d8d2"),
        "TARGET_BUILD": 2026122801,
        "SCALAR_PATCHES": (
            # per-frame dispatch: cmp rax,0x3b; jbe 0x140475385
            ("retry-never-expires", 0x140475317, b"\x76\x6c", b"\xeb\x6c"),
            # 0xff "Disconnected" handler: cmp rax,0x3b; jbe 0x14049726c
            ("disconnect-never-expires", 0x140497206, b"\x76\x64", b"\xeb\x64"),
        ),
        "UNIQUE_CONTEXTS": {
            "retry-never-expires": bytes.fromhex("4883f83b766c"),
            "disconnect-never-expires": bytes.fromhex("4883f83b7664"),
        },
    },
}


def patch_image(source):
    """Return `source` with both expiry branches made unconditional."""
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026122301 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    result = bytearray(source)
    for name, va, original, patch in SCALAR_PATCHES:
        offset = pe.get_offset_from_rva(va - IMAGE_BASE)
        if source[offset:offset + len(original)] != original:
            raise ValueError(f"unexpected original bytes at {name}")
        result[offset:offset + len(patch)] = patch
    return bytes(result)
