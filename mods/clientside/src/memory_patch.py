"""Apply clientside mod patches to a suspended Windows process's memory.

The patch definitions (built-in Python mods or optional `.pbmod` manifests) are
applied to the already-mapped image of a freshly created, suspended process:
the image base is read from the child's PEB (ASLR-safe), every patch's original
bytes are asserted against the live mapping, the affected pages are made
writable/executable, the bytes are written with WriteProcessMemory and the
instruction cache is flushed before the main thread is resumed.

No file on disk is modified and no code is injected from another process; the
patches only change the mapped image of that one child.
"""
from __future__ import annotations

import ctypes
import os
import struct
import subprocess
import time
from ctypes import wintypes
from pathlib import Path

import pefile

from . import pbmod

CREATE_SUSPENDED = 0x00000004
PAGE_EXECUTE_READWRITE = 0x40
PAGE_READWRITE = 0x04
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_SUSPEND_RESUME = 0x0800
PROCESS_CREATE_THREAD = 0x0002
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000

if os.name == "nt":
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.ReadProcessMemory.argtypes = [
        wintypes.HANDLE, wintypes.LPCVOID, wintypes.LPVOID,
        ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel32.ReadProcessMemory.restype = wintypes.BOOL
    kernel32.WriteProcessMemory.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, wintypes.LPCVOID,
        ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel32.WriteProcessMemory.restype = wintypes.BOOL
    kernel32.VirtualProtectEx.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t,
        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    kernel32.VirtualProtectEx.restype = wintypes.BOOL
    kernel32.VirtualAllocEx.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t,
        wintypes.DWORD, wintypes.DWORD]
    kernel32.VirtualAllocEx.restype = wintypes.LPVOID
    kernel32.VirtualFreeEx.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD]
    kernel32.VirtualFreeEx.restype = wintypes.BOOL
    kernel32.CreateRemoteThread.argtypes = [
        wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t,
        wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
    kernel32.CreateRemoteThread.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.FlushInstructionCache.argtypes = [
        wintypes.HANDLE, wintypes.LPCVOID, ctypes.c_size_t]
    kernel32.FlushInstructionCache.restype = wintypes.BOOL
    ntdll.NtQueryInformationProcess.argtypes = [
        wintypes.HANDLE, ctypes.c_uint, wintypes.LPVOID,
        ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
    ntdll.NtQueryInformationProcess.restype = ctypes.c_long
    ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    ntdll.NtResumeProcess.restype = ctypes.c_long
else:  # keep the module importable for --copy / --dry-run on other systems
    kernel32 = ntdll = None


class MemoryPatchError(RuntimeError):
    pass


def _last_error(prefix):
    err = ctypes.get_last_error()
    return f"{prefix}: WinError {err}"


def _open_process(pid: int, access: int):
    handle = kernel32.OpenProcess(access, False, pid)
    if not handle:
        raise MemoryPatchError(_last_error(f"OpenProcess({pid})"))
    return handle


def _read_memory(handle, address: int, size: int) -> bytes:
    buf = ctypes.create_string_buffer(size)
    done = ctypes.c_size_t(0)
    if not kernel32.ReadProcessMemory(handle, ctypes.c_void_p(address), buf,
                                      size, ctypes.byref(done)) or done.value != size:
        raise MemoryPatchError(_last_error(f"ReadProcessMemory({address:#x})"))
    return buf.raw


def _write_memory(handle, address: int, data: bytes):
    done = ctypes.c_size_t(0)
    if not kernel32.WriteProcessMemory(handle, ctypes.c_void_p(address), data,
                                       len(data), ctypes.byref(done)) or done.value != len(data):
        raise MemoryPatchError(_last_error(f"WriteProcessMemory({address:#x})"))


def _peb(handle) -> int:
    """PEB address of an open process handle."""
    # PROCESS_BASIC_INFORMATION on x64: PebBaseAddress is the second
    # pointer-sized field.
    pbi = (ctypes.c_void_p * 6)()
    returned = ctypes.c_ulong(0)
    status = ntdll.NtQueryInformationProcess(
        handle, 0, ctypes.byref(pbi), ctypes.sizeof(pbi),
        ctypes.byref(returned))
    if status != 0:
        raise MemoryPatchError(f"NtQueryInformationProcess failed: {status:#x}")
    peb = pbi[1]
    if not peb:
        raise MemoryPatchError("NtQueryInformationProcess returned no PEB")
    return peb


def module_base(pid: int) -> int:
    """Return the main image base of a suspended child process (ASLR-safe)."""
    handle = _open_process(
        pid, PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)
    try:
        raw = _read_memory(handle, _peb(handle) + 0x10, 8)
        base = struct.unpack("<Q", raw)[0]
        if not base:
            raise MemoryPatchError("PEB ImageBaseAddress is zero")
        return base
    finally:
        kernel32.CloseHandle(handle)


def _file_offset_to_rva(pe, offset: int) -> int:
    if offset < pe.OPTIONAL_HEADER.SizeOfHeaders:
        return offset
    for section in pe.sections:
        start = section.PointerToRawData
        end = start + section.SizeOfRawData
        if start <= offset < end:
            return section.VirtualAddress + (offset - start)
    raise MemoryPatchError(f"file offset {offset:#x} is outside every section")


def memory_patch_plan(game_bytes: bytes, mods):
    """Validate mods and return `(rva, original, patch, label)` entries."""
    # Reuse the file patcher's target-hash, length, overlap and original-byte
    # checks as the single source of truth.
    pbmod.apply_mods(game_bytes, mods, allow_mapped=True)
    pe = pefile.PE(data=bytes(game_bytes), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    plan = []
    for mod in mods:
        for patch in mod["patches"]:
            if "va" in patch:
                rva = patch["va"] - base
            else:
                rva = _file_offset_to_rva(pe, patch["offset"])
            plan.append((rva, patch["original"], patch["patch"],
                         f"{mod['name']}/{patch['name']}"))
    return plan


def apply_memory_patches(pid: int, game_bytes: bytes, mods) -> int:
    """Patch the suspended process `pid`; return its image base."""
    plan = memory_patch_plan(game_bytes, mods)
    base = module_base(pid)
    handle = _open_process(
        pid, PROCESS_VM_OPERATION | PROCESS_VM_READ | PROCESS_VM_WRITE |
        PROCESS_QUERY_INFORMATION)
    try:
        for rva, original, _patch, label in plan:
            current = _read_memory(handle, base + rva, len(original))
            if current != original:
                raise MemoryPatchError(
                    f"{label}: memory at {base + rva:#x} is {current.hex()}, "
                    f"expected {original.hex()}")
        # Protect every touched page once, leaving it executable+writable so
        # stubs written into .rdata/.data/.tls/.pdata padding can run.
        pages = set()
        page_size = 0x1000
        for rva, original, _patch, _label in plan:
            start = (base + rva) & ~(page_size - 1)
            end = (base + rva + len(original) + page_size - 1) & ~(page_size - 1)
            for page in range(start, end, page_size):
                pages.add(page)
        old_protect = wintypes.DWORD(0)
        for page in sorted(pages):
            if not kernel32.VirtualProtectEx(
                    handle, ctypes.c_void_p(page), page_size,
                    PAGE_EXECUTE_READWRITE, ctypes.byref(old_protect)):
                raise MemoryPatchError(_last_error(f"VirtualProtectEx({page:#x})"))
        for rva, _original, patch, _label in plan:
            _write_memory(handle, base + rva, patch)
        # Flush instruction cache over the image (WriteProcessMemory updates
        # data, but a freshly resumed CPU must see the new code bytes).
        if plan:
            image_size = max(rva + len(p) for rva, _o, p, _l in plan)
            kernel32.FlushInstructionCache(handle, ctypes.c_void_p(base),
                                           max(image_size, 0x1000))
        return base
    finally:
        kernel32.CloseHandle(handle)


def _remote_load_library(handle, dll_path, timeout_ms: int = 60000) -> int:
    """Load `dll_path` in the suspended child and return its module base.

    A remote stub calls `LoadLibraryW` and stores the returned HMODULE in a
    remote output slot: `GetExitCodeThread` would truncate the pointer to 32
    bits, and the child's PEB loader list is not initialized yet (its first
    thread has never run), so the module cannot be found by name before the
    process is resumed.

    kernel32 is a KnownDLL: Windows maps it at one address shared by every
    process of the boot session, so our local ``LoadLibraryW`` address is
    valid in the child.
    """
    path = str(Path(dll_path).resolve())
    payload = (path + "\0").encode("utf-16-le")
    remote_path = kernel32.VirtualAllocEx(
        handle, None, len(payload), MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
    remote_out = kernel32.VirtualAllocEx(
        handle, None, 8, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
    # mov rax, LoadLibraryW; mov rcx, path; sub rsp, 0x28; call rax;
    # add rsp, 0x28; mov rcx, out; mov [rcx], rax; ret
    code = (b"\x48\xb8" + struct.pack("<Q", int(ctypes.cast(
                kernel32.LoadLibraryW, ctypes.c_void_p).value))
            + b"\x48\xb9" + struct.pack("<Q", remote_path or 0)
            + b"\x48\x83\xec\x28\xff\xd0\x48\x83\xc4\x28"
            + b"\x48\xb9" + struct.pack("<Q", remote_out or 0)
            + b"\x48\x89\x01\xc3")
    remote_code = kernel32.VirtualAllocEx(
        handle, None, len(code), MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE)
    if not remote_path or not remote_out or not remote_code:
        raise MemoryPatchError(_last_error("VirtualAllocEx(remote loader)"))
    try:
        _write_memory(handle, remote_path, payload)
        _write_memory(handle, remote_out, bytes(8))
        _write_memory(handle, remote_code, code)
        thread = kernel32.CreateRemoteThread(
            handle, None, 0, ctypes.c_void_p(remote_code), None, 0, None)
        if not thread:
            raise MemoryPatchError(_last_error("CreateRemoteThread(LoadLibraryW)"))
        try:
            if kernel32.WaitForSingleObject(thread, timeout_ms) != 0:
                raise MemoryPatchError("LoadLibraryW thread did not finish")
        finally:
            kernel32.CloseHandle(thread)
        base = struct.unpack("<Q", _read_memory(handle, remote_out, 8))[0]
        if not base:
            raise MemoryPatchError("LoadLibraryW returned a null module handle")
        return base
    finally:
        for address in (remote_path, remote_out, remote_code):
            if address:
                kernel32.VirtualFreeEx(handle, address, 0, MEM_RELEASE)


def _allocate_thunks(handle, hook_vas, image_base: int, count: int) -> int:
    """Allocate one RWX page within rel32 range of every hook site."""
    size = 0x1000
    stride = 16
    candidates = [image_base + 0x02000000, image_base + 0x08000000,
                  image_base + 0x10000000, image_base + 0x20000000,
                  image_base - 0x08000000, image_base + 0x40000000]
    for hint in candidates:
        address = kernel32.VirtualAllocEx(
            handle, ctypes.c_void_p(hint & ~0xFFFF), size,
            MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE)
        if not address:
            continue
        if all(-2**31 <= (address + index * stride) - (va + 5) < 2**31
               for index, va in enumerate(hook_vas)):
            return address
        kernel32.VirtualFreeEx(handle, address, 0, MEM_RELEASE)
    raise MemoryPatchError(
        f"could not allocate a thunk page within rel32 range of {len(hook_vas)} hook(s)")


def install_native(pid: int, plan: dict, image_base: int) -> dict:
    """Inject ``plan['dll']`` and write its hooks into the suspended process.

    ``plan`` is ``native_mods.prepare(...)``: ``{dll, hooks, exports}``.
    Returns a report used by the launcher log.
    """
    from . import native_mods

    handle = _open_process(
        pid, PROCESS_CREATE_THREAD | PROCESS_VM_OPERATION | PROCESS_VM_READ
        | PROCESS_VM_WRITE | PROCESS_QUERY_INFORMATION)
    try:
        dll_base = _remote_load_library(handle, plan["dll"])
        hooks = plan["hooks"]
        exports = plan["exports"]
        trampolines = []
        for hook in hooks:
            raw = _read_memory(handle, dll_base + exports[hook["trampoline_export"]], 8)
            trampoline = struct.unpack("<Q", raw)[0]
            if not trampoline:
                raise MemoryPatchError(
                    f"{hook['id']}: trampoline pointer is null in the injected DLL")
            trampolines.append(trampoline)
        hook_vas = [image_base + (int(hook["hook_va"], 16) - 0x140000000)
                    for hook in hooks]
        thunk_base = _allocate_thunks(handle, hook_vas, image_base, len(hooks))
        page_end = thunk_base + 0x1000
        # Continuation sleds for function-entry and mid-function hooks share
        # the RWX thunk page, after the 16-byte-strided thunks.
        sled_cursor = thunk_base + ((len(hooks) * 16 + 15) & ~15)
        writes = []
        installed = []
        for index, (hook, trampoline) in enumerate(zip(hooks, trampolines)):
            hook_va = hook_vas[index]
            thunk_va = thunk_base + index * 16
            _write_memory(handle, thunk_va, native_mods.make_thunk(trampoline))
            original = bytes.fromhex(hook["original"])
            current = _read_memory(handle, hook_va, len(original))
            if current != original:
                raise MemoryPatchError(
                    f"{hook['id']}: bytes at {hook_va:#x} are {current.hex()}, "
                    f"expected {hook['original']}")
            kind = native_mods.hook_entry(hook)
            sled_va = None
            if kind == "call":
                patch = native_mods.make_call(hook_va, thunk_va)
            elif kind == "function":
                # jmp entry at a function entry: the game's return address is
                # already on the stack (rsp % 16 == 8), so the trampoline frame
                # is aligned and ACTION_RETURN rets to the real caller.  The
                # continue path jumps to a sled that replays the displaced
                # prologue and resumes.
                resume_va = image_base + (int(hook["resume_va"], 16) - 0x140000000)
                sled = native_mods.make_continuation(original, resume_va, sled_cursor,
                                                      source_va=hook_va)
                if sled_cursor + len(sled) > page_end:
                    raise MemoryPatchError(
                        f"{hook['id']}: continuation sled does not fit the thunk page")
                _write_memory(handle, sled_cursor, sled)
                export = hook.get("original_export")
                if not export or export not in exports:
                    raise MemoryPatchError(
                        f"{hook['id']}: native DLL has no original_export {export!r}")
                _write_memory(handle, dll_base + exports[export],
                              struct.pack("<Q", sled_cursor))
                sled_va = sled_cursor
                sled_cursor += (len(sled) + 15) & ~15
                patch = native_mods.make_jump(hook_va, thunk_va)
            elif kind == "jmp":
                # Mid-function entry: the trampoline aligns its own frame, so
                # the site's rsp parity does not matter.  It needs the same
                # continuation sled as a function entry (replay the displaced
                # instructions, then resume) plus a skip target: a live VA the
                # ACTION_SKIP path jumps to (normally the function's epilogue).
                resume_va = image_base + (int(hook["resume_va"], 16) - 0x140000000)
                sled = native_mods.make_continuation(original, resume_va, sled_cursor,
                                                      source_va=hook_va)
                if sled_cursor + len(sled) > page_end:
                    raise MemoryPatchError(
                        f"{hook['id']}: continuation sled does not fit the thunk page")
                _write_memory(handle, sled_cursor, sled)
                for slot, value in (
                        (hook.get("original_export"), sled_cursor),
                        (hook.get("skip_export"),
                         image_base + (int(hook["skip_va"], 16) - 0x140000000))):
                    if not slot or slot not in exports:
                        raise MemoryPatchError(
                            f"{hook['id']}: native DLL has no slot {slot!r}")
                    _write_memory(handle, dll_base + exports[slot],
                                  struct.pack("<Q", value))
                sled_va = sled_cursor
                sled_cursor += (len(sled) + 15) & ~15
                patch = native_mods.make_jump(hook_va, thunk_va)
            else:
                raise MemoryPatchError(f"{hook['id']}: unknown entry {kind!r}")
            writes.append((hook_va, patch + b"\x90" * (len(original) - len(patch))))
            installed.append({"id": hook["id"], "hook_va": hook_va,
                              "thunk_va": thunk_va,
                              "trampoline_va": trampolines[index],
                              "sled_va": sled_va})
        # Per-build constants: each hook's `slots` go into the injected DLL's
        # exported AtomicU64 statics, which the Rust handler reads at runtime.
        # A manifest-<build>.json can therefore supply another build's
        # addresses without recompiling the handler.
        for hook in hooks:
            for name, value in native_mods.hook_slots(hook):
                if name not in exports:
                    raise MemoryPatchError(
                        f"{hook['id']}: native DLL has no slot export {name!r}")
                _write_memory(handle, dll_base + exports[name],
                              struct.pack("<Q", value))
        old_protect = wintypes.DWORD(0)
        for hook_va, _patch in writes:
            page = hook_va & ~0xFFF
            if not kernel32.VirtualProtectEx(
                    handle, ctypes.c_void_p(page), 0x1000,
                    PAGE_EXECUTE_READWRITE, ctypes.byref(old_protect)):
                raise MemoryPatchError(_last_error(f"VirtualProtectEx({page:#x})"))
        for hook_va, patch in writes:
            _write_memory(handle, hook_va, patch)
        kernel32.FlushInstructionCache(
            handle, ctypes.c_void_p(image_base), 0x1000)
        return {
            "dll_base": dll_base,
            "thunk_base": thunk_base,
            "hooks": installed,
        }
    finally:
        kernel32.CloseHandle(handle)


def resume_process(pid: int):
    """Resume a process created with CREATE_SUSPENDED (no thread handle)."""
    handle = kernel32.OpenProcess(PROCESS_SUSPEND_RESUME, False, pid)
    if not handle:
        raise MemoryPatchError(_last_error(f"OpenProcess resume({pid})"))
    try:
        status = ntdll.NtResumeProcess(handle)
        if status != 0:
            raise MemoryPatchError(f"NtResumeProcess failed: {status:#x}")
    finally:
        kernel32.CloseHandle(handle)


def launch_patched(game: Path, mods, env: dict, cwd: Path, startupinfo=None,
                   native=None):
    """Start `game` suspended, patch its mapped image, then resume it.

    `native` (optional) is a ``native_mods.prepare`` plan: its DLL is injected
    and its hooks are written after the byte patches, still suspended.
    """
    game_bytes = Path(game).read_bytes()
    # Validate before creating a process so a bad mod never leaves a zombie.
    memory_patch_plan(game_bytes, mods)
    proc = subprocess.Popen(
        [str(game)], cwd=str(cwd), env=env, startupinfo=startupinfo,
        creationflags=CREATE_SUSPENDED)
    try:
        # The loader may not have exposed the final PEB fields for a few
        # milliseconds on a freshly created suspended process.
        last = None
        image_base = 0
        for _ in range(100):
            try:
                image_base = apply_memory_patches(proc.pid, game_bytes, mods)
                break
            except MemoryPatchError as exc:
                last = exc
                time.sleep(0.01)
        else:
            raise last or MemoryPatchError("could not patch suspended process")
        report = None
        if native:
            report = install_native(proc.pid, native, image_base)
        resume_process(proc.pid)
        proc.native_report = report
        return proc
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass
        raise
