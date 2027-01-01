"""Vulkan/DXGI presentation and event-driven display tracking on a hidden HWND."""
import ctypes as c


def _native(dll, dx12=False):
    lib = c.WinDLL(str(dll))
    user = c.WinDLL("user32")
    user.CreateWindowExW.restype = c.c_void_p
    user.CreateWindowExW.argtypes = [c.c_uint, c.c_wchar_p, c.c_wchar_p, c.c_uint,
                                     *([c.c_int] * 4), *([c.c_void_p] * 4)]
    user.SendMessageW.argtypes = [c.c_void_p, c.c_uint, c.c_size_t, c.c_ssize_t]
    user.DestroyWindow.argtypes = [c.c_void_p]
    queries = c.c_uint64.in_dll(lib, "PEBBLE_DISPLAY_QUERIES")
    period = c.c_uint64.in_dll(lib, "PEBBLE_DISPLAY_PERIOD_NS")

    def run():
        hwnd = user.CreateWindowExW(0, "STATIC", "display check", 0, 0, 0, 80, 80,
                                    None, None, None, None)
        assert hwnd
        # JmpContext.rbx = 0x28, r10 = 0x58. Supply an aligned frame.
        storage = c.create_string_buffer(0x1A0)
        ctx = (c.c_uint64 * 50).from_address((c.addressof(storage) + 15) & ~15)
        ctx[8 if dx12 else 5] = hwnd  # rdi on DX12, rbx on Vulkan
        start = queries.value
        modes = []
        try:
            if dx12:
                assert lib.pebble_dx12_window(ctx, None) == 2
                for interval, flags in ((0, 512), (0, 0), (1, 0), (2, 520)):
                    ctx[4], ctx[9] = interval, flags  # rdx, r8
                    assert lib.pebble_dx12_present(ctx, None) == 2
                    modes.append((ctx[4], ctx[9]))
            else:
                assert lib.pebble_display_window(ctx, None) == 2
                for mode in (0, 1, 2, 3):
                    ctx[11] = mode
                    assert lib.pebble_display_configure(ctx, None) == 2
                    modes.append(ctx[11])
                for _ in range(3):
                    assert lib.pebble_display_present(ctx, None) == 2
            measured = period.value
            print(f"desktop_sync: period {measured} ns, "
                  f"{1e9/measured if measured else 0:.3f} Hz")
            before = queries.value - start
            user.SendMessageW(hwnd, 0x7E, 32, 0)  # WM_DISPLAYCHANGE
            after = queries.value - start
        finally:
            user.DestroyWindow(hwnd)
        return dict(modes=modes, startup=before, changed=after, cleared=period.value)

    return run


HOOKS = {
    "desktop_sync.window@2801": {
        "cases": [("Win32 monitor cache and Vulkan modes",)],
        "expected": lambda: dict(modes=[0, 1, 2, 2], startup=1, changed=2, cleared=0),
        "native": _native,
        "compare": ("modes", "startup", "changed", "cleared"),
    },
    "desktop_sync.dx12.window@2801": {
        "cases": [("Win32 monitor cache and DXGI presentation",)],
        "expected": lambda: dict(modes=[(0, 512), (0, 0), (1, 0), (1, 8)],
                                 startup=1, changed=2, cleared=0),
        "native": lambda dll: _native(dll, dx12=True),
        "compare": ("modes", "startup", "changed", "cleared"),
    },
}
