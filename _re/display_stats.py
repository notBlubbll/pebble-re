"""Read desktop_sync's exported counters from the local running game."""
import argparse
import ctypes as c
from pathlib import Path
import time

from mods.clientside.src.native_mods import export_rvas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pid", type=int)
    parser.add_argument("base", type=lambda n: int(n, 0))
    parser.add_argument("dll", type=Path)
    parser.add_argument("--seconds", type=float, default=5)
    args = parser.parse_args()
    exports = export_rvas(args.dll)
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = c.c_void_p
    process = c.c_void_p(kernel.OpenProcess(0x10, False, args.pid))
    if not process:
        raise c.WinError(c.get_last_error())

    def read(field):
        addr = args.base + exports["PEBBLE_DISPLAY_" + field]
        value = c.c_uint64()
        if not kernel.ReadProcessMemory(process, c.c_void_p(addr), c.byref(value), 8, None):
            raise c.WinError(c.get_last_error())
        return value.value

    try:
        def sample():
            return (time.perf_counter(), read("PRESENTS"), read("WAITS"), read("QUERIES"))
        start, frames, waits, queries = sample()
        time.sleep(args.seconds)
        end, frames2, waits2, queries2 = sample()
        period = read("PERIOD_NS")
        mode = read("MODE")
        if mode == 2**64 - 1:
            label = "Presentation pending"
        elif mode in (256, 257):
            label = f"DX12 interval {mode - 256}"
        else:
            label = f"Vulkan mode {mode}"
        print(f"{label}, period {period} ns, "
              f"{1e9/period if period else 0:.3f} Hz, "
              f"{(frames2-frames)/(end-start):.2f} presents/s, "
              f"{waits2-waits} waits, queries {queries} -> {queries2}")
    finally:
        kernel.CloseHandle(process)


if __name__ == "__main__":
    main()
