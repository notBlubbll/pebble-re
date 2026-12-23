"""Opt-in compiled Rust native mods for the 1602 client.

A native mod replaces one hand-assembled x86 stub of a Python memory mod with
compiled Rust from ``mods/native/pebble_native``.  The launcher injects
``pebble_native.dll`` into the suspended game process, writes a 5-byte
``call`` at the hook site that reaches a per-hook thunk (``jmp [trampoline]``),
and omits the assembly byte patches the native hook replaces.

Everything here is OFF by default unless a hook declares
``"default": true`` for the target build (``--no-native`` forces it all off), so
without a native request the byte-patch roster is exactly the historical one.

Manifests
---------
The launcher's source of truth is the merge of

* every ``mods/native/pebble_native/manifest/*.json`` (one JSON array of hook
  entries per pebble-re-owned native mod), and
* ``native/manifest.json`` of every extra native mod discovered in the
  extra-mod roots below.

``mods/native/pebble_native/build.rs`` performs the same merge at cargo build
time and writes the generated ``manifest.json`` the Rust drift test reads.
Each merged hook carries a ``source`` label so the launcher log can show where
a hook came from.  The DLL's Rust registry is the runtime source of truth.

Optional hook fields read here: ``builds`` (only registered for those build
ids), ``default`` (enabled without ``--native-mods``), ``entry`` (``call``,
``function`` or ``jmp``), ``resume_va``/``original_export`` (function-entry and
mid-function hooks), ``skip_va``/``skip_export`` (mid-function hooks: the
``ACTION_SKIP`` target) and ``slots`` (per-build constants written into
exported ``AtomicU64`` statics, see :func:`hook_slots`).  A per-build
``manifest-<build>.json`` replaces its
base manifest for that build.

Extra-mod roots
---------------
A native mod may live in a znw_pb-server mod folder: ``<root>/<mod>/native/``
with ``mod.rs`` and ``manifest.json``.  The roots are the same ones the Python
mod loader uses (precedence order):

1. ``PEBBLE_EXTRA_MODS`` (os.pathsep separated) when set - an explicitly
   empty value disables extra mods entirely;
2. otherwise the sibling ``../znw_pb-server/mods`` checkout;
3. always the ``mods/znw/mods`` submodule checkout.
"""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess

from . import builds

REPO_ROOT = Path(__file__).resolve().parents[3]
NATIVE_ROOT = REPO_ROOT / "mods" / "native" / "pebble_native"
MANIFEST = NATIVE_ROOT / "manifest.json"
MANIFEST_DIR = NATIVE_ROOT / "manifest"
DLL = NATIVE_ROOT / "target" / "release" / "pebble_native.dll"
ENV = "PEBBLE_NATIVE_MODS"

EXTRA_ENV = "PEBBLE_EXTRA_MODS"
ZNW_DIR = "znw_pb-server"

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


# Manifest fields each entry kind needs (see docs/tooling/NATIVE_MODS.md 3.8).
ENTRY_FIELDS = {
    # The hook site is a real call: nothing beyond hook_va/original.
    "call": (),
    # Function entry: the launcher builds a continuation sled and stores it in
    # the hook's exported slot.
    "function": ("resume_va", "original_export"),
    # Mid-function entry: the same sled plus the skip target slot.
    "jmp": ("resume_va", "skip_va", "original_export", "skip_export"),
}


def hook_entry(hook):
    """Validate ``hook``'s manifest fields for its entry kind and return it.

    Entry kinds: ``call`` (default), ``function`` (function entry) and ``jmp``
    (mid-function, dynamically aligned trampoline).  Raising here means the
    launcher fails before starting a game, not after.
    """
    kind = hook.get("entry", "call")
    if kind not in ENTRY_FIELDS:
        raise NativeModError(
            f"{hook.get('id', '?')}: unknown entry {kind!r}; "
            f"known: {', '.join(sorted(ENTRY_FIELDS))}")
    missing = [field for field in ENTRY_FIELDS[kind] if not hook.get(field)]
    if missing:
        raise NativeModError(
            f"{hook.get('id', '?')}: entry {kind!r} needs {', '.join(missing)}")
    return kind


def hook_slots(hook):
    """``[(export, value)]`` per-build constants the launcher writes into the DLL.

    A hook entry may carry ``"slots": {"EXPORT_NAME": "0x..."}``: game
    addresses or struct offsets that the Rust handler reads from an exported
    ``AtomicU64`` static instead of hard-coding one build's values.  A
    ``manifest-<build>.json`` supplies that build's values for the same
    exports, so one compiled handler serves every build it is registered for.
    """
    slots = hook.get("slots")
    if slots is None:
        return []
    if not isinstance(slots, dict):
        raise NativeModError(f"{hook.get('id', '?')}: slots must be an object")
    result = []
    for name, raw in slots.items():
        if not isinstance(name, str) or not name.isidentifier():
            raise NativeModError(f"{hook.get('id', '?')}: bad slot export {name!r}")
        try:
            if isinstance(raw, bool) or not isinstance(raw, (int, str)):
                raise TypeError(raw)
            value = int(raw, 0) if isinstance(raw, str) else raw
        except (TypeError, ValueError):
            raise NativeModError(
                f"{hook.get('id', '?')}: slot {name} value {raw!r} is not an integer"
            ) from None
        if not 0 <= value <= 0xFFFFFFFFFFFFFFFF:
            raise NativeModError(
                f"{hook.get('id', '?')}: slot {name} value {raw!r} does not fit 64 bits")
        result.append((name, value))
    return result


def hook_applies(hook, build_id):
    """Whether ``hook`` is registered for ``build_id``.

    A hook may carry ``"builds": ["1602", ...]`` when its Rust constants only
    exist for those builds; without the field it applies to every build.  An
    unknown build (``None``) never hides a hook.
    """
    builds = hook.get("builds")
    return not builds or build_id is None or build_id in builds


def default_ids(build=None, manifest=None, mods=None):
    """Hook ids enabled by default (``"default": true``) for the build.

    This is the per-mod "my native port is ready" declaration: the hook's
    Python stubs are superseded without an explicit ``--native-mods``.
    ``mods`` (the loaded roster) restricts the defaults to hooks whose owning
    Python mod is actually in the plan - a native hook that depends on its
    mod's data patches must never run without them.  ``--no-native`` is handled
    by :func:`resolve_requested`.
    """
    hooks = (manifest if manifest is not None
             else load_manifest(build=build))["hooks"]
    build_id = None if build is None else builds.resolve_id(build)
    owners = None if mods is None else {mod["name"] for mod in mods}
    return [hook["id"] for hook in hooks
            if hook.get("default") is True and hook_applies(hook, build_id)
            and (owners is None or hook.get("mod") in owners)]


def resolve_requested(value=None, environ=None, no_native=False, build=None,
                      manifest=None, mods=None):
    """Ids to enable for a launch: ``--no-native`` wins, then the explicit
    list (``--native-mods``/``PEBBLE_NATIVE_MODS``), then the per-build
    defaults.  ``--native-mods a,b`` keeps working exactly as before.
    """
    if no_native:
        return []
    ids = requested(value, environ)
    return ids if ids else default_ids(build=build, manifest=manifest, mods=mods)


def extra_mod_roots(environ=None):
    """``[(root, origin)]`` extra-mod roots in precedence order.

    Delegates to the Python-mod loader's shared ``build_pbmod.extra_mod_sources``
    so the DLL build and the mod loader can never disagree about where mods
    live; the fallback keeps older checkouts working.
    """
    from . import build_pbmod

    sources = getattr(build_pbmod, "extra_mod_sources", None)
    if sources is not None:
        return [(Path(root), origin) for root, origin, _entries in sources(environ)]
    return _fallback_extra_mod_roots(environ)


def _fallback_extra_mod_roots(environ=None):
    """The three roots without build_pbmod (see the module docstring)."""
    env = os.environ if environ is None else environ
    roots = []
    if EXTRA_ENV in env:
        raw = env[EXTRA_ENV]
        if not raw.strip():
            return []  # explicitly empty: extra mods disabled, submodule too
        for part in raw.split(os.pathsep):
            if part.strip():
                roots.append((Path(part), EXTRA_ENV))
    else:
        roots.append((REPO_ROOT.parent / ZNW_DIR / "mods", f"{ZNW_DIR} (sibling)"))
    roots.append((REPO_ROOT / "mods" / "znw" / "mods", f"{ZNW_DIR} (submodule)"))
    return roots


def native_mod_dirs(environ=None):
    """``[(mod_dir, origin)]`` extra native mods (folders with ``native/mod.rs``).

    A folder name is claimed by the first (highest-priority) root, exactly like
    the DLL builder's discovery.
    """
    found = []
    seen = set()
    for root, origin in extra_mod_roots(environ):
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if not child.is_dir() or child.name in seen:
                continue
            if (child / "native" / "mod.rs").is_file():
                seen.add(child.name)
                found.append((child, origin))
    return found


def _is_per_build(path):
    """True for a per-build override manifest (`<mod>-<build>.json`).

    Same rule as `build.rs`: the last `-` segment is all digits.  Overrides are
    selected by the launcher for one build and must never be merged as a base
    manifest (that would duplicate every hook id they share with it).
    """
    tail = path.stem.rsplit("-", 1)[-1]
    return bool(tail) and tail.isdigit()


def manifest_sources(environ=None, build=None):
    """``[(path, source_label)]`` per-mod manifest files in merge order.

    ``build`` selects a per-build override: next to a manifest ``x.json`` an
    ``x-<build>.json`` fully replaces it (and the override file is not treated
    as a separate mod manifest).  Keep every hook id the new build still needs
    in the override.
    """
    build_id = None if build is None else builds.resolve_id(build)
    sources = []
    if MANIFEST_DIR.is_dir():
        for path in sorted(MANIFEST_DIR.glob("*.json")):
            if _is_per_build(path):
                continue
            override = (path.with_name(f"{path.stem}-{build_id}.json")
                        if build_id else None)
            chosen = override if override is not None and override.is_file() else path
            sources.append((chosen, f"pebble-re: manifest/{chosen.name}"))
    for mod_dir, origin in native_mod_dirs(environ):
        directory = mod_dir / "native"
        path = directory / "manifest.json"
        override = directory / f"manifest-{build_id}.json" if build_id else None
        if override is not None and override.is_file():
            path = override
        if path.is_file():
            sources.append((path, f"{origin}: mods/{mod_dir.name}/native"))
    return sources


def merge_manifests(sources):
    """Merge per-mod manifest arrays into one manifest dict (hook ids unique)."""
    hooks = []
    seen = {}
    for path, source in sources:
        try:
            entries = json.loads(Path(path).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise NativeModError(f"native mod manifest not found: {path}") from None
        except json.JSONDecodeError as exc:
            raise NativeModError(f"native mod manifest is not valid JSON: {path}: {exc}") from None
        if not isinstance(entries, list):
            raise NativeModError(
                f"native mod manifest must be a JSON array of hook entries: {path}")
        for entry in entries:
            hook_id = entry.get("id") if isinstance(entry, dict) else None
            if not hook_id:
                raise NativeModError(f"native mod manifest entry without id: {path}")
            if hook_id in seen:
                raise NativeModError(
                    f"duplicate native hook id {hook_id}: {seen[hook_id]} and {source}")
            seen[hook_id] = source
            hook = dict(entry)
            hook["source"] = source
            hooks.append(hook)
    return {"name": "pebble_native", "version": "0.1.0", "hooks": hooks}


def load_manifest(path=MANIFEST, environ=None, build=None):
    """The merged native mod manifest (``{"hooks": [...]}``).

    With the default path the per-mod sources are merged on the fly so the
    launcher always sees the current files (and never a stale generated
    ``manifest.json``); an explicit ``path`` reads that file (tests, or a
    prebuilt manifest).  ``build`` selects per-build override files
    (``manifest-<build>.json`` next to each manifest).
    """
    if Path(path) == MANIFEST:
        return merge_manifests(manifest_sources(environ, build))
    try:
        manifest = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise NativeModError(f"native mod manifest not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise NativeModError(f"native mod manifest is not valid JSON: {exc}") from None
    if not isinstance(manifest, dict) or not isinstance(manifest.get("hooks"), list):
        raise NativeModError(f"native mod manifest has no hooks list: {path}")
    return manifest


def select(ids, manifest=None, build=None):
    """Return the manifest hook entries for ``ids`` (``all`` = everything).

    Hooks restricted with ``"builds"`` are only available for those builds;
    asking for one on another build is an error naming the build, not a
    silently missing hook. A hook marked ``"explicit_only": true`` is never
    selected by ``all``: it must be named (``--native-mods a,b``), which is
    where unproven or position-dependent hooks stay until they are proven
    in game.
    """
    hooks = (manifest if manifest is not None
             else load_manifest(build=build))["hooks"]
    if not ids:
        return []
    build_id = None if build is None else builds.resolve_id(build)
    available = [hook for hook in hooks if hook_applies(hook, build_id)]
    if "all" in ids:
        chosen = [hook for hook in available if hook.get("explicit_only") is not True]
    else:
        known = {hook["id"]: hook for hook in available}
        missing = [hook_id for hook_id in ids if hook_id not in known]
        if missing:
            elsewhere = [hook_id for hook_id in missing
                         if any(hook["id"] == hook_id for hook in hooks)]
            if elsewhere:
                raise NativeModError(
                    f"native mod hook(s) not available for build {build_id}: "
                    f"{', '.join(elsewhere)}")
            raise NativeModError(
                f"unknown native mod hook(s): {', '.join(missing)}; "
                f"known: {', '.join(sorted(known)) or 'none'}")
        chosen = [known[hook_id] for hook_id in ids]
    for hook in chosen:
        hook_entry(hook)
    return chosen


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
    return _relative_patch(b"\xe8", hook_va, thunk_va)


def make_jump(hook_va, thunk_va):
    """Bytes of ``jmp thunk_va`` for a function-entry or mid-function hook.

    A function entry is reached by the game's ``call`` (``rsp % 16 == 8``); a
    mid-function site can have either parity, which the mid-function
    trampoline aligns for dynamically.
    """
    return _relative_patch(b"\xe9", hook_va, thunk_va)


def _relative_patch(opcode, hook_va, thunk_va):
    if not 0 <= hook_va <= 0xFFFFFFFFFFFFFFFF or not 0 <= thunk_va <= 0xFFFFFFFFFFFFFFFF:
        raise NativeModError("hook and thunk must be 64-bit addresses")
    delta = thunk_va - (hook_va + 5)
    if not -2**31 <= delta < 2**31:
        raise NativeModError(
            f"thunk {thunk_va:#x} is out of rel32 range of hook {hook_va:#x}")
    return opcode + struct.pack("<i", delta)


def make_continuation(original, resume_va, sled_va, source_va=None):
    """Continuation sled: ``original`` + ``jmp resume``.

    Used by function-entry hooks (``Entry::Function``) and mid-function hooks
    (``Entry::Jmp``).  The launcher writes it into its RWX thunk page and
    stores ``sled_va`` in the hook's exported ``original_export`` slot, so the
    continue action replays the displaced instructions and resumes exactly
    like the assembly stub.  ``original`` must be position-independent
    (pushes, register moves, ``sub rsp, imm``, plain arithmetic); a
    rip-relative instruction cannot be copied verbatim - move the hook after
    it.

    One relative form is relocated instead of refused: when the displaced
    stream starts with a ``call rel32`` (``E8``) or ``jmp rel32`` (``E9``), the
    instruction is re-encoded for its new address from ``source_va`` (the hook
    site) so it still reaches the same target.  Without ``source_va`` such a
    stream is an error, because the copied bytes would silently branch into
    whatever lies ``target - hook + sled`` away from the sled.
    """
    original = bytes(original)
    if len(original) < 5:
        raise NativeModError("a native hook needs at least 5 original bytes")
    if original[0] in (0xE8, 0xE9):
        if source_va is None:
            raise NativeModError(
                "a displaced rel32 branch needs source_va to be relocated")
        target = source_va + 5 + struct.unpack_from("<i", original, 1)[0]
        delta = target - (sled_va + 5)
        if not -2**31 <= delta < 2**31:
            raise NativeModError(
                f"relocated branch target {target:#x} is out of rel32 range "
                f"of the sled {sled_va:#x}")
        original = original[:1] + struct.pack("<i", delta) + original[5:]
    return original + make_jump(sled_va + len(original), resume_va)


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
    """Build the release DLL (incrementally) and return its path.

    ``cargo build`` inherits this process's environment, so
    ``PEBBLE_EXTRA_MODS`` reaches ``build.rs`` (which discovers the extra native
    mods) unchanged.  Cargo is a fast no-op when nothing changed, so the build
    is always refreshed: a DLL built before a mod or hook was added can never
    be used silently.  When cargo is absent an existing DLL is still accepted.
    """
    dll = Path(dll)
    cargo = cargo or shutil.which("cargo")
    if not cargo:
        if dll.is_file():
            return dll
        raise NativeModError(
            "cargo not found: install rustup (https://rustup.rs) or build "
            f"{NATIVE_ROOT} manually with `cargo build --release`")
    root = Path(root)
    if not (root / "Cargo.toml").is_file():
        raise NativeModError(f"native mod crate not found: {root}")
    if not dll.is_file():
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
