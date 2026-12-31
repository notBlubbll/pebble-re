"""Hide the native "Loading Pebble…" splash window on the 2026121602 client.

The client shows a small white 320x90 topmost window with the black centered
text "Loading Pebble…" for the first seconds of startup, before the real
winit "Pebble" window appears.  It is not part of the winit app: a dedicated
thread runs the entry ``0x140600C60``, which builds the wide strings and calls

    CreateWindowExW(0x88, "STATIC", L"Loading Pebble…", 0x90800201,
                    centered x, centered y, 0x140, 0x5A, 0, 0, hInstance, 0)

``0x88`` is ``WS_EX_TOPMOST | WS_EX_TOOLWINDOW`` (no taskbar entry) and
``0x90800201`` is ``WS_POPUP | WS_VISIBLE | WS_DISABLED | SS_CENTER |
SS_CENTERIMAGE``.  The thread then publishes its thread id and pumps its own
message loop; it has no parent/owner relationship with the main window
(``hWndParent`` and ``hMenu`` are 0), it hosts no event loop or GPU surface,
and the main window is created independently on the main thread.  Teardown is
the join-handle drop ``0x140C0A2E0``: it calls
``PostThreadMessageW(thread id, WM_QUIT, 0, 0)`` and the splash thread then
calls ``DestroyWindow`` on its own window.

So the smallest safe change is to keep the window, the thread, the message
loop and the teardown intact and only clear ``WS_VISIBLE``: the window is
never shown, and everything that could depend on it still exists.  The style
immediate is a standalone ``mov r9d, imm32`` at ``0x140600D86``:

    41 B9 01 02 80 90   mov r9d, 0x90800201
    41 B9 01 02 80 80   mov r9d, 0x80800201

The startup marker ``startup.txt`` ("first frame shown") is written by the
game's own startup path, not by this window, so startup timing is unchanged.
This is also why the window-finding automation filters on
``IsWindowVisible``: a hidden splash no longer competes with the real
"Pebble" title. Builds 2026121602 (the module constants), 2026122001,
2026122103, 2026122301 and 2026122801 are supported (the per-build table
below holds each site and style).
"""
import hashlib

SOURCE_SHA256 = "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd"
IMAGE_BASE = 0x140000000
TARGET_BUILD = 2026121602

# mov r9d, 0x90800201 - the CreateWindowExW style of the splash STATIC window
# (WS_POPUP | WS_VISIBLE | WS_DISABLED | SS_CENTER | SS_CENTERIMAGE).
SPLASH_STYLE_VA = 0x140600D86
SPLASH_STYLE_ORIGINAL = bytes.fromhex("41b901028090")
SPLASH_STYLE_VISIBLE = 0x90800201
SPLASH_STYLE_HIDDEN = 0x80800201  # WS_VISIBLE (0x10000000) cleared
SPLASH_STYLE_PATCH = bytes.fromhex("41b901028080")

# Build 2001: the splash is a 480x150 cancellable startup dialog created by
# 0x14098F450 with `mov r9d, 0x90800000` (WS_POPUP|WS_VISIBLE|WS_BORDER) at
# 0x14098F526; the window is still the top-level STATIC window
# (CreateWindowExW(0x88, "STATIC", NULL, ...)) and the only ShowWindow in the
# function targets the "Keep waiting" child, so clearing WS_VISIBLE at creation
# still hides the splash.  The original instruction occurs exactly once.
BUILDS = {
    "2001": {
        "SOURCE_SHA256": "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816",
        "TARGET_BUILD": 2026122001,
        "SPLASH_STYLE_VA": 0x14098F526,
        "SPLASH_STYLE_ORIGINAL": bytes.fromhex("41b900008090"),
        "SPLASH_STYLE_VISIBLE": 0x90800000,
        "SPLASH_STYLE_HIDDEN": 0x80800000,
        "SPLASH_STYLE_PATCH": bytes.fromhex("41b900008080"),
    },
    # Build 2103: same 0x140-style startup dialog as 2001; the style immediate
    # `41 B9 00 00 80 90` (mov r9d, 0x90800000) is at 0x140D84B06, in a
    # function whose bytes around it are identical to the 2001 site.
    "2103": {
        "SOURCE_SHA256": "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
        "TARGET_BUILD": 2026122103,
        "SPLASH_STYLE_VA": 0x140D84B06,
        "SPLASH_STYLE_ORIGINAL": bytes.fromhex("41b900008090"),
        "SPLASH_STYLE_VISIBLE": 0x90800000,
        "SPLASH_STYLE_HIDDEN": 0x80800000,
        "SPLASH_STYLE_PATCH": bytes.fromhex("41b900008080"),
    },
    # Build 2301: the same startup dialog; the style immediate
    # `41 B9 00 00 80 90` sits at 0x140CCD936 in a function whose surrounding
    # bytes are identical to the 2103 site (drift: moved, delta -0xB71D0).
    "2301": {
        "SOURCE_SHA256": "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
        "TARGET_BUILD": 2026122301,
        "SPLASH_STYLE_VA": 0x140CCD936,
        "SPLASH_STYLE_ORIGINAL": bytes.fromhex("41b900008090"),
        "SPLASH_STYLE_VISIBLE": 0x90800000,
        "SPLASH_STYLE_HIDDEN": 0x80800000,
        "SPLASH_STYLE_PATCH": bytes.fromhex("41b900008080"),
    },
    # Build 2801: same startup dialog; the style immediate
    # `41 B9 00 00 80 90` is at 0x141E412D6 in 0x141E41200
    # (`CreateWindowExW(0x88, ..., 0x90800000, ...)`) and occurs exactly once.
    "2801": {
        "SOURCE_SHA256": "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
        "TARGET_BUILD": 2026122801,
        "SPLASH_STYLE_VA": 0x141E412D6,
        "SPLASH_STYLE_ORIGINAL": bytes.fromhex("41b900008090"),
        "SPLASH_STYLE_VISIBLE": 0x90800000,
        "SPLASH_STYLE_HIDDEN": 0x80800000,
        "SPLASH_STYLE_PATCH": bytes.fromhex("41b900008080"),
    },
}


def make_patch(table=None):
    """The style immediate with WS_VISIBLE cleared.

    ``table`` is a build overlay (``builds.ModTable``); without one the
    module's own 1602 constants are used.
    """
    if table is None:
        return SPLASH_STYLE_PATCH
    return table.SPLASH_STYLE_PATCH


def patch_image(source):
    """Return `source` with the splash window created hidden."""
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("source does not match the exact supported 2026121602 build")
    import pefile
    pe = pefile.PE(data=bytes(source), fast_load=True)
    if pe.OPTIONAL_HEADER.ImageBase != IMAGE_BASE:
        raise ValueError("unexpected image base")
    offset = pe.get_offset_from_rva(SPLASH_STYLE_VA - IMAGE_BASE)
    if source[offset:offset + len(SPLASH_STYLE_ORIGINAL)] != SPLASH_STYLE_ORIGINAL:
        raise ValueError("unexpected original splash window style")
    result = bytearray(source)
    result[offset:offset + len(SPLASH_STYLE_PATCH)] = SPLASH_STYLE_PATCH
    return bytes(result)
