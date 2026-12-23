#!/usr/bin/env python3
"""Sample every cave of a build from a live Pebble client (Windows).

A zero run in the pristine exe is only half the evidence: the loader applies
base relocations and fills the IAT before the first thread runs, and the client
writes its own ``.data``/``.bss`` afterwards.  This tool attaches (read-only) to
one running client, finds the Pebble.exe image base, and reads EVERY cave range
of the build's cave map with ``ReadProcessMemory`` while recording the
``VirtualQueryEx`` state/protection, once every ``--interval`` seconds.

Run it right after launching a vanilla client and keep it running through
sign-in, Home and the Hub, then stop it (Ctrl-C) and read the table:

    python _re/cave_audit.py --build 2301 --pid 12345 --saves D:\\saves --out cave-audit-2301.md

The verdict per cave is ``zero`` (zero at every sample), ``non-zero`` (first
non-zero bytes and the moment they appeared), ``unmapped`` or
``bad-protection``.  Only caves that read zero at every moment may be added to
``caves.RUNTIME_VERIFIED``.

The game-launch lock, the saves root and the account are the operator's
concern; this tool never writes to the process and never launches anything.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wintypes
import datetime
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
psapi = ctypes.WinDLL("psapi", use_last_error=True)

# 64-bit handles do not fit ctypes' default C int: without these signatures the
# first call raises "OverflowError: int too long to convert".
k32.OpenProcess.restype = wintypes.HANDLE
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.ReadProcessMemory.restype = wintypes.BOOL
k32.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.VirtualQueryEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
psapi.EnumProcessModules.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
psapi.GetModuleBaseNameW.argtypes = [wintypes.HANDLE, wintypes.HMODULE,
                                     wintypes.LPWSTR, wintypes.DWORD]


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wintypes.DWORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wintypes.DWORD),
        ("Protect", wintypes.DWORD),
        ("Type", wintypes.DWORD),
    ]


def open_process(pid):
    process = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not process:
        raise OSError(ctypes.get_last_error(), f"OpenProcess({pid}) failed")
    return process


def module_base(process, name="Pebble.exe"):
    """Image base of ``name`` in the process (None while it is not loaded)."""
    modules = (wintypes.HMODULE * 4096)()
    needed = wintypes.DWORD()
    if not psapi.EnumProcessModules(process, modules, ctypes.sizeof(modules),
                                     ctypes.byref(needed)):
        return None
    count = needed.value // ctypes.sizeof(wintypes.HMODULE)
    for handle in modules[:count]:
        buf = ctypes.create_unicode_buffer(1024)
        if psapi.GetModuleBaseNameW(process, handle, buf, 1024) and buf.value == name:
            return handle
    return None


def read_memory(process, address, size):
    """``(data, read)``; data is None when ReadProcessMemory failed."""
    buffer = ctypes.create_string_buffer(size)
    read = ctypes.c_size_t()
    ok = k32.ReadProcessMemory(process, ctypes.c_void_p(address), buffer, size,
                               ctypes.byref(read))
    return (buffer.raw[:read.value], read.value) if ok else (None, read.value)


def query(process, address):
    info = MEMORY_BASIC_INFORMATION()
    written = k32.VirtualQueryEx(process, ctypes.c_void_p(address), ctypes.byref(info),
                                ctypes.sizeof(info))
    return info if written else None


def verdict(entry):
    if entry.get("state") != MEM_COMMIT:
        return "unmapped"
    protect = entry.get("protect") or 0
    if protect & PAGE_NOACCESS or protect & PAGE_GUARD:
        return "bad-protection"
    if entry.get("first_nonzero") is not None:
        return "non-zero"
    if entry.get("read"):
        return "zero"
    return "short-read"


def _now():
    return datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]


def sample(process, base, families, samples):
    """Read every family once and fold the result into ``samples``."""
    for name, rva, size in families:
        address = base + rva
        info = query(process, address)
        data, read = read_memory(process, address, size)
        entry = samples.setdefault(name, {"first_nonzero": None, "state": None,
                                          "protect": None, "read": 0})
        entry["state"] = None if info is None else info.State
        entry["protect"] = None if info is None else info.Protect
        entry["read"] = read
        if data is not None and entry["first_nonzero"] is None and any(data):
            index = next(i for i, byte in enumerate(data) if byte)
            entry["first_nonzero"] = (index, data[index:index + 12].hex(), _now())


def render(build, args, families, samples):
    lines = ["# Cave audit", "",
             f"- build: `{build.id}` ({build.number})",
             f"- pid: {args.pid}",
             f"- saves: `{args.saves}`" if args.saves else "- saves: (not recorded)",
             f"- started: {datetime.datetime.now().isoformat(timespec='seconds')}",
             f"- samples: every {args.interval}s",
             "",
             "| family | RVA | size | verdict | state | protect | first non-zero |",
             "|---|---:|---:|---|---:|---:|---|"]
    for name, rva, size in families:
        entry = samples.get(name)
        if entry is None:
            lines.append(f"| `{name}` | {rva:#x} | {size:#x} | not sampled | | | |")
            continue
        nonzero = entry["first_nonzero"]
        detail = "-" if nonzero is None else f"+{nonzero[0]:#x} `{nonzero[1]}` at {nonzero[2]}"
        lines.append(f"| `{name}` | {rva:#x} | {size:#x} | {verdict(entry)} | "
                     f"{entry['state']} | {entry['protect']} | {detail} |")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--build", default=None,
                        help="build id (default: the registry default)")
    parser.add_argument("--pid", type=int, required=True, help="Pebble.exe process id")
    parser.add_argument("--saves", default=None,
                        help="saves root of that client (recorded in the report only)")
    parser.add_argument("--interval", type=float, default=0.5,
                        help="seconds between samples")
    parser.add_argument("--seconds", type=float, default=0,
                        help="stop after N seconds (0 = until Ctrl-C)")
    parser.add_argument("--out", default=None, help="write the table here (Markdown)")
    parser.add_argument("--family", action="append", default=None,
                        help="only audit this cave family (repeatable)")
    args = parser.parse_args(argv)

    from mods.clientside.src import builds, caves

    build = builds.resolve(args.build)
    entries = caves.for_build(build.id)
    if not entries:
        parser.error(f"build {build.id} has no cave map")
    families = [(name, entry.va - 0x140000000, entry.size)
                for name, entry in entries.items()]
    if args.family:
        wanted = set(args.family)
        families = [family for family in families if family[0] in wanted]
        if not families:
            parser.error("no matching cave family")

    try:
        process = open_process(args.pid)
    except OSError as exc:
        parser.error(str(exc))

    print(f"build {build.id} ({build.number}) pid {args.pid}"
          + (f" saves {args.saves}" if args.saves else ""))
    print(f"{len(families)} cave families, sampling every {args.interval}s")
    samples = {}
    seen_base = None
    started = time.time()
    try:
        while True:
            base = module_base(process)
            if base is not None:
                if base != seen_base:
                    print(f"[{_now()}] Pebble.exe base {base:#x}")
                    seen_base = base
                sample(process, base, families, samples)
            if args.seconds and time.time() - started >= args.seconds:
                break
            time.sleep(args.interval)
    except KeyboardInterrupt:
        pass
    finally:
        k32.CloseHandle(process)

    table = render(build, args, families, samples)
    if args.out:
        Path(args.out).write_text(table, encoding="utf-8")
        print(f"wrote {args.out}")
    print(table)
    zero = sorted(name for name in samples if verdict(samples[name]) == "zero")
    print(f"{len(zero)}/{len(families)} families zero at every sample")
    print("add to caves.RUNTIME_VERIFIED only the families that stayed zero:")
    print("  " + ", ".join(zero))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
