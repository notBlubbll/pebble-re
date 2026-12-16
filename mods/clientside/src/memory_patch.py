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
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_READ = 0x0010
PROCESS_VM_WRITE = 0x0020
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_SUSPEND_RESUME = 0x0800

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


def module_base(pid: int) -> int:
    """Return the main image base of a suspended child process (ASLR-safe)."""
    handle = _open_process(
        pid, PROCESS_QUERY_INFORMATION | PROCESS_VM_READ)
    try:
        # PROCESS_BASIC_INFORMATION on x64: PebBaseAddress is the second
        # pointer-sized field.  PEB.ImageBaseAddress is at PEB+0x10.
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
        raw = _read_memory(handle, peb + 0x10, 8)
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
    pbmod.apply_mods(game_bytes, mods)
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
        image_size = max(rva + len(p) for rva, _o, p, _l in plan)
        kernel32.FlushInstructionCache(handle, ctypes.c_void_p(base),
                                       max(image_size, 0x1000))
        return base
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


def launch_patched(game: Path, mods, env: dict, cwd: Path, startupinfo=None):
    """Start `game` suspended, patch its mapped image, then resume it."""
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
        for _ in range(100):
            try:
                apply_memory_patches(proc.pid, game_bytes, mods)
                break
            except MemoryPatchError as exc:
                last = exc
                time.sleep(0.01)
        else:
            raise last or MemoryPatchError("could not patch suspended process")
        resume_process(proc.pid)
        return proc
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass
        raise
