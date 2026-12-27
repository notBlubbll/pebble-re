"""Read the sprint mod's live state from a running game (read-only by default).

The DLL exports counters and switches (``PEBBLE_SPRINT_DBG_*``,
``PEBBLE_SPRINT_*``); this reads them from the game process with
``ReadProcessMemory``, so "double-tap works" is measured rather than asked:

    python -m _re.sprint_live                  # one snapshot
    python -m _re.sprint_live --watch 30       # a line whenever something changes
    python -m _re.sprint_live --mode 1         # +50 % of the stored speed (writes)
    python -m _re.sprint_live --mode 0         # back to "100 = 150, 200 = 250"
    python -m _re.sprint_live --enabled 0      # sprint off, same session (writes)
    python -m _re.sprint_live --move-factor 2  # movement x 2 (writes)
    python -m _re.sprint_live --fly 0          # no fly scaling (writes)

The hook sites are read too: the five bytes at ``0x140342808`` are the
launcher's ``call`` into the thunk when the hook is installed, and the game's
own ``e8 b3 98 fd ff`` when it is not; the eight bytes at ``0x140078301``
(walk) and ``0x1403489CC`` (fly) are the launcher's ``call`` plus three
``nop`` padding bytes, or the game's own ``movss`` loads.

``--dll`` names the DLL whose export table is used; it must be the build the
game has loaded (the default is the launcher's, the one a launch builds).
"""
import argparse
import ctypes
import ctypes.wintypes as wintypes
import struct
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from mods.clientside.src import native_mods  # noqa: E402
from _re import cave_audit  # noqa: E402

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
TH32CS_SNAPPROCESS = 0x00000002
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_WRITE = 0x0020
HOOK_VA = 0x140342808
GAME_ORIGINAL = bytes.fromhex("e8b398fdff")
WALK_HOOK_VA = 0x140078301
WALK_ORIGINAL = bytes.fromhex("f30f10059fa66402")
FLY_HOOK_VA = 0x1403489CC
FLY_ORIGINAL = bytes.fromhex("f30f100dfccb3802")
SPEED_STAT_OFFSET = 0x19F90
REALM_OFFSET = 0xB510
FORWARD_OFFSET = 0x3370

k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
k32.OpenProcess.restype = wintypes.HANDLE
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.WriteProcessMemory.restype = wintypes.BOOL
k32.WriteProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                   ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]

COUNTERS = (("ticks", "PEBBLE_SPRINT_DBG_CALLS"), ("presses", "PEBBLE_SPRINT_DBG_PRESSES"),
            ("starts", "PEBBLE_SPRINT_DBG_STARTS"),
            ("sprint_ticks", "PEBBLE_SPRINT_DBG_SPRINT_TICKS"),
            ("active_ticks", "PEBBLE_SPRINT_DBG_ACTIVE_TICKS"),
            ("forward", "PEBBLE_SPRINT_DBG_FORWARD"),
            ("walk_calls", "PEBBLE_SPRINT_DBG_WALK_CALLS"),
            ("walk_taken", "PEBBLE_SPRINT_DBG_WALK_TAKEN"),
            ("walk_passed", "PEBBLE_SPRINT_DBG_WALK_PASSED"),
            ("fly_calls", "PEBBLE_SPRINT_DBG_FLY_CALLS"),
            ("fly_taken", "PEBBLE_SPRINT_DBG_FLY_TAKEN"),
            ("fly_passed", "PEBBLE_SPRINT_DBG_FLY_PASSED"))
FLOATS = (("speed", "PEBBLE_SPRINT_DBG_BASE_SPEED"), ("answered", "PEBBLE_SPRINT_DBG_LAST_SPEED"),
          ("second", "PEBBLE_SPRINT_DBG_SECOND"), ("factor", "PEBBLE_SPRINT_DBG_FACTOR"),
          ("walk_last", "PEBBLE_SPRINT_DBG_WALK_LAST"),
          ("fly_last", "PEBBLE_SPRINT_DBG_FLY_LAST"))
FLOAT_SWITCHES = (("move_factor", "PEBBLE_SPRINT_MOVE_FACTOR"),)
SWITCHES = (("mode", "PEBBLE_SPRINT_MODE"), ("enabled", "PEBBLE_SPRINT_ENABLED"),
            ("fly", "PEBBLE_SPRINT_FLY"),
            ("forward_offset", "PEBBLE_SPRINT_FORWARD_OFFSET"),
            ("realm_offset", "PEBBLE_SPRINT_REALM_OFFSET"))


def pids_named(name):
    snapshot = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(entry)
    found = []
    ok = k32.Process32FirstW(snapshot, ctypes.byref(entry))
    while ok:
        if entry.szExeFile.lower() == name.lower():
            found.append(entry.th32ProcessID)
        ok = k32.Process32NextW(snapshot, ctypes.byref(entry))
    k32.CloseHandle(snapshot)
    return found


def read(process, address, size):
    data, read_size = cave_audit.read_memory(process, address, size)
    if data is None or read_size != size:
        raise OSError(f"cannot read {size} byte(s) at {address:#x}")
    return data


def write_u32(process, address, value):
    buffer = ctypes.c_uint32(value)
    written = ctypes.c_size_t()
    if not k32.WriteProcessMemory(process, ctypes.c_void_p(address), ctypes.byref(buffer),
                                  ctypes.sizeof(buffer), ctypes.byref(written)):
        raise OSError(ctypes.get_last_error(), f"WriteProcessMemory({address:#x}) failed")


def write_u64(process, address, value):
    buffer = ctypes.c_uint64(value)
    written = ctypes.c_size_t()
    if not k32.WriteProcessMemory(process, ctypes.c_void_p(address), ctypes.byref(buffer),
                                  ctypes.sizeof(buffer), ctypes.byref(written)):
        raise OSError(ctypes.get_last_error(), f"WriteProcessMemory({address:#x}) failed")


def site_state(process, game, va, original, length):
    if not game:
        return "unreadable"
    try:
        site = read(process, game + (va - 0x140000000), length)
    except OSError:
        return "unreadable"
    if site == original:
        return "ORIGINAL (hook not installed)"
    return "patched " + site.hex()


def snapshot(process, exports):
    dll_base = cave_audit.module_base(process, "pebble_native.dll")
    if dll_base is None:
        return {"dll": None}
    state = {"dll": dll_base}
    for label, name in COUNTERS + SWITCHES:
        state[label] = struct.unpack("<Q", read(process, dll_base + exports[name], 8))[0]
    for label, name in FLOATS + FLOAT_SWITCHES:
        state[label] = struct.unpack("<f", read(process, dll_base + exports[name], 4))[0]
    game = cave_audit.module_base(process, "Pebble.exe")
    state["site"] = site_state(process, game, HOOK_VA, GAME_ORIGINAL, len(GAME_ORIGINAL))
    state["site_walk"] = site_state(process, game, WALK_HOOK_VA, WALK_ORIGINAL,
                                     len(WALK_ORIGINAL))
    state["site_fly"] = site_state(process, game, FLY_HOOK_VA, FLY_ORIGINAL,
                                    len(FLY_ORIGINAL))
    client = struct.unpack("<Q", read(process, dll_base + exports["PEBBLE_SPRINT_DBG_CLIENT"], 8))[0]
    state["client"] = client
    state["stored"] = state["realm"] = state["forward_input"] = None
    if client:
        try:
            state["stored"] = struct.unpack("<f", read(process, client + SPEED_STAT_OFFSET, 4))[0]
            state["realm"] = struct.unpack("<I", read(process, client + REALM_OFFSET, 4))[0]
            state["forward_input"] = struct.unpack(
                "<f", read(process, client + FORWARD_OFFSET, 4))[0]
        except OSError:
            pass
    return state


def line(state):
    realm = {0: "home", 1: "hall", 2: "dimension"}.get(state["realm"], state["realm"])
    fields = dict(state)
    fields["realm"] = realm
    fields["stored"] = "?" if state["stored"] is None else f"{state['stored']:.4g}"
    fields["forward_input"] = ("?" if state["forward_input"] is None
                                 else f"{state['forward_input']:.3g}")
    return ("ticks {ticks}  presses {presses}  starts {starts}  sprint ticks {sprint_ticks}  "
            "active ticks {active_ticks}  forward {forward} (input {forward_input})  |  "
            "walk {walk_calls} taken {walk_taken} passed {walk_passed}  "
            "fly {fly_calls} taken {fly_taken} passed {fly_passed}  |  "
            "speed {speed:.4g} -> answered {answered:.4g} (x{factor:.4g})  "
            "stored {stored}  second {second:.4g}  walk last {walk_last:.4g}  "
            "fly last {fly_last:.4g}  |  realm {realm}  mode {mode}  enabled {enabled}  "
            "fly {fly}  move factor {move_factor:.4g}").format(**fields)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pid", type=int, default=None, help="the game process (default: the one Pebble.exe)")
    parser.add_argument("--dll", default=str(native_mods.DLL), help="the DLL build the game has loaded")
    parser.add_argument("--watch", type=float, nargs="?", const=60.0, default=None,
                        metavar="SECONDS", help="keep reading; a line whenever something changes")
    parser.add_argument("--mode", type=int, choices=[0, 1], default=None,
                        help="0: +50 on the 100 scale (100 = 150, 200 = 250); 1: +50 %% of the stored speed")
    parser.add_argument("--enabled", type=int, choices=[0, 1], default=None,
                        help="0 passes the stat and the movement through unchanged")
    parser.add_argument("--move-factor", type=float, default=None,
                        help="movement multiplier on a sprint tick (default 1.5)")
    parser.add_argument("--fly", type=int, choices=[0, 1], default=None,
                        help="0 leaves the fly dt stock while walking still sprints")
    args = parser.parse_args(argv)

    pids = [args.pid] if args.pid else pids_named("Pebble.exe")
    if len(pids) != 1:
        print(f"found {len(pids)} Pebble.exe process(es): {pids}; use --pid")
        return 2
    exports = native_mods.export_rvas(args.dll)
    missing = [name for _, name in COUNTERS + FLOATS + FLOAT_SWITCHES + SWITCHES
               if name not in exports]
    if missing or "PEBBLE_SPRINT_DBG_CLIENT" not in exports:
        raise SystemExit(f"{args.dll}: not a build with the sprint mod (missing {missing})")

    writes = (args.mode is not None or args.enabled is not None
              or args.move_factor is not None or args.fly is not None)
    rights = cave_audit.PROCESS_QUERY_INFORMATION | cave_audit.PROCESS_VM_READ
    if writes:
        rights |= PROCESS_VM_OPERATION | PROCESS_VM_WRITE
    process = k32.OpenProcess(rights, False, pids[0])
    if not process:
        raise OSError(ctypes.get_last_error(), f"OpenProcess({pids[0]}) failed")
    try:
        state = snapshot(process, exports)
        if state["dll"] is None:
            print("pebble_native.dll is not loaded in that process")
            return 1
        print(f"pid {pids[0]}  dll {state['dll']:#x}  "
              f"speed site {state['site']}  walk site {state['site_walk']}  "
              f"fly site {state['site_fly']}")
        if writes:
            for value, (label, name) in ((args.mode, SWITCHES[0]), (args.enabled, SWITCHES[1])):
                if value is not None:
                    write_u64(process, state["dll"] + exports[name], value)
                    print(f"{label} set to {value}")
            if args.fly is not None:
                write_u64(process, state["dll"] + exports["PEBBLE_SPRINT_FLY"], args.fly)
                print(f"fly set to {args.fly}")
            if args.move_factor is not None:
                move_bits = struct.unpack("<I", struct.pack("<f", args.move_factor))[0]
                write_u32(process, state["dll"] + exports["PEBBLE_SPRINT_MOVE_FACTOR"],
                           move_bits)
                print(f"move_factor set to {args.move_factor}")
            state = snapshot(process, exports)
        print(line(state))
        if args.watch is None:
            return 0
        deadline = time.monotonic() + args.watch
        last = None
        beat = time.monotonic()
        shown_fields = ("presses", "starts", "sprint_ticks", "active_ticks", "forward",
                         "walk_calls", "walk_taken", "walk_passed", "fly_calls",
                         "fly_taken", "fly_passed", "speed", "answered", "stored",
                         "factor", "walk_last", "fly_last", "forward_input", "realm",
                         "mode", "enabled", "fly", "move_factor")
        while time.monotonic() < deadline:
            time.sleep(0.25)
            state = snapshot(process, exports)
            shown = tuple(state[label] for label in shown_fields)
            now = time.monotonic()
            if shown != last or now - beat >= 10:
                print(time.strftime("%H:%M:%S "), line(state), sep="")
                last, beat = shown, now
        return 0
    finally:
        k32.CloseHandle(process)


if __name__ == "__main__":
    sys.exit(main())
