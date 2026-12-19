"""Opt-in compiled Rust native mods for the 1602 client.

A native mod replaces one hand-assembled x86 stub of a Python memory mod with
compiled Rust from ``mods/native/pebble_native``.  The launcher injects
``pebble_native.dll`` into the suspended game process, writes a 5-byte
``call`` at the hook site that reaches a per-hook thunk (``jmp [trampoline]``),
and omits the assembly byte patches the native hook replaces.

Everything here is OFF by default: without ``--native-mods`` (or
``PEBBLE_NATIVE_MODS``) the byte-patch roster is exactly the historical one.

The manifest ``mods/native/pebble_native/manifest.json`` is the launcher's
source of truth (hook id, hook VA, original bytes, trampoline export and the
``(mod, patch)`` pairs to omit).  The DLL's Rust registry is the runtime source
of truth; a Rust test keeps the two in sync.
"""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

REPO_ROOT = Path(__file__).resolve().parents[3]
NATIVE_ROOT = REPO_ROOT / "mods" / "native" / "pebble_native"
MANIFEST = NATIVE_ROOT / "manifest.json"
DLL = NATIVE_ROOT / "target" / "release" / "pebble_native.dll"
ENV = "PEBBLE_NATIVE_MODS"

# `jmp qword ptr [rip+0]`: 6 opcode bytes followed by the target address.
THUNK_PREFIX = b"\xff\x25\x00\x00\x00\x00"


class NativeModError(RuntimeError):
    pass


def requested(value=None, environ=None):
    """Parse ``--native-mods``/``PEBBLE_NATIVE_MODS`` into hook ids.

    ``value`` (the CLI flag) wins over the environment.  Returns ``[]`` when
    native mods are off, so every caller can treat it as the opt-in gate.
    """
    raw = value if value is not None else (environ if environ is not None else os.environ).get(ENV, "")
    return [part.strip() for part in raw.split(",") if part.strip()]


def load_manifest(path=MANIFEST):
    try:
        manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise NativeModError(f"native mod manifest not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise NativeModError(f"native mod manifest is not valid JSON: {exc}") from None
    if not isinstance(manifest, dict) or not isinstance(manifest.get("hooks"), list):
        raise NativeModError(f"native mod manifest has no hooks list: {path}")
    return manifest


def select(ids, manifest=None):
    """Return the manifest hook entries for ``ids`` (``all`` = everything)."""
    hooks = (manifest if manifest is not None else load_manifest())["hooks"]
    if not ids:
        return []
    if "all" in ids:
        return list(hooks)
    known = {hook["id"]: hook for hook in hooks}
    missing = [hook_id for hook_id in ids if hook_id not in known]
    if missing:
        raise NativeModError(
            f"unknown native mod hook(s): {', '.join(missing)}; "
            f"known: {', '.join(sorted(known)) or 'none'}")
    return [known[hook_id] for hook_id in ids]


def excluded_patches(hooks):
    """``(mod, patch)`` byte patches to omit while these native hooks are on."""
    return {(mod, patch) for hook in hooks for mod, patch in hook.get("exclude_patches", [])}


def filter_mods(mods, excluded):
    """Drop only the replaced assembly patches; every other patch is kept."""
    if not excluded:
        return mods
    result = []
    for mod in mods:
        kept = [patch for patch in mod["patches"]
                if (mod["name"], patch["name"]) not in excluded]
        new = dict(mod)
        new["patches"] = kept
        result.append(new)
    return result


def make_thunk(handler_va):
    """Bytes of a register-preserving absolute jump to ``handler_va``."""
    if not isinstance(handler_va, int) or not 0 < handler_va <= 0xFFFFFFFFFFFFFFFF:
        raise NativeModError(f"invalid trampoline address: {handler_va!r}")
    return THUNK_PREFIX + struct.pack("<Q", handler_va)


def make_call(hook_va, thunk_va):
    """Bytes of ``call thunk_va`` to write at ``hook_va`` (rel32 range checked)."""
    if not 0 <= hook_va <= 0xFFFFFFFFFFFFFFFF or not 0 <= thunk_va <= 0xFFFFFFFFFFFFFFFF:
        raise NativeModError("hook and thunk must be 64-bit addresses")
    delta = thunk_va - (hook_va + 5)
    if not -2**31 <= delta < 2**31:
        raise NativeModError(
            f"thunk {thunk_va:#x} is out of rel32 range of hook {hook_va:#x}")
    return b"\xe8" + struct.pack("<i", delta)


def export_rvas(dll=DLL):
    """``{export name: RVA}`` for the built DLL."""
    import pefile

    path = Path(dll)
    if not path.is_file():
        raise NativeModError(f"native mod DLL not built: {path}")
    pe = pefile.PE(data=path.read_bytes())
    if not hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
        raise NativeModError(f"{path} has no export table")
    return {entry.name.decode(): entry.address
            for entry in pe.DIRECTORY_ENTRY_EXPORT.symbols if entry.name}


def build_dll(dll=DLL, root=NATIVE_ROOT, cargo=None):
    """Build the release DLL on first use and return its path."""
    dll = Path(dll)
    if dll.is_file():
        return dll
    cargo = cargo or shutil.which("cargo")
    if not cargo:
        raise NativeModError(
            "cargo not found: install rustup (https://rustup.rs) or build "
            f"{NATIVE_ROOT} manually with `cargo build --release`")
    root = Path(root)
    if not (root / "Cargo.toml").is_file():
        raise NativeModError(f"native mod crate not found: {root}")
    print(f"native: building {root.name} (cargo build --release)")
    proc = subprocess.run([cargo, "build", "--release"], cwd=str(root))
    if proc.returncode != 0 or not dll.is_file():
        raise NativeModError(f"cargo build --release failed in {root}")
    return dll


def prepare(hooks, dll=DLL):
    """Build/locate the DLL and resolve the exports for the selected hooks."""
    if not hooks:
        return None
    dll = build_dll(dll)
    exports = export_rvas(dll)
    missing = [hook["trampoline_export"] for hook in hooks
               if hook["trampoline_export"] not in exports]
    if missing:
        raise NativeModError(f"DLL is missing export(s): {', '.join(missing)}; rebuild it")
    return {"dll": dll, "hooks": hooks, "exports": exports}
