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

    For ``jmp`` and ``function`` entries the displaced bytes are checked for
    position independence when the hook is selected (:func:`select`): they are
    replayed from the continuation sled, which lives at a different address
    than the hook site.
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
    if (kind in ("jmp", "function") and hook.get("hook_va")
            and hook.get("resume_va") and hook.get("original")):
        # The hook site is overwritten with a 5-byte `jmp rel32`, so the
        # displaced stream must cover at least those 5 bytes (the 2801
        # `profile_save.probe.guard` displaced a 4-byte `cmp rdi,-1` and only
        # the launch-time `make_continuation` noticed).  Whole instructions
        # that are not needed may follow the displaced ones; only their
        # length matters here.
        length = len(bytes.fromhex(hook["original"]))
        if length < 5:
            raise NativeModError(
                f"{hook.get('id', '?')}: entry {kind!r} displaces only {length} "
                f"byte(s); a native hook needs at least 5 original bytes")
        # The continuation must resume exactly after the displaced bytes: a
        # longer resume skips instructions the function's epilogue still
        # undoes (round 4: a 10-byte probe prefix resumed at +12, skipping
        # push rbp/push rbx, and the worker's epilogue popped them anyway).
        expected = int(hook["hook_va"], 16) + length
        if int(hook["resume_va"], 16) != expected:
            raise NativeModError(
                f"{hook.get('id', '?')}: resume_va {hook['resume_va']} is not "
                f"hook_va + {length} ({expected:#x}); the continuation must "
                f"resume exactly after the displaced bytes")
    return kind


# ---------------------------------------------------------------------------
# Position independence of the displaced instruction stream
# ---------------------------------------------------------------------------
#
# A `jmp` or `function` hook's displaced instructions are replayed by the
# continuation sled, which the launcher builds at a *different* address.  A
# rip-relative operand copied verbatim would therefore refer to the wrong place
# (the 2103 `profile_save.send` startup crash hooked the `jmp qword [rip+...]`
# send thunk this way).  Direct branches are re-encoded by `make_continuation`
# for the sled address - rel32 in place, a short `jcc`/`jmp` widened to rel32 -
# so they are allowed; everything else is rejected here, before a game starts.


def _widenable(opcode):
    """Whether a rel8 branch opcode can be replayed as its rel32 form.

    A short ``jcc`` (``70..7F``) can: it becomes ``0F 8x rel32``.  A short ``jmp``
    (``EB``) and the loop branches (``E0..E3``) stay refused.
    """
    return 0x70 <= opcode <= 0x7F


def _branch_kind(data, offset, size, has_immediate):
    """``"rel8"``, ``"rel32"``, ``"other"`` or ``None`` for one instruction."""
    if not has_immediate:
        return None  # indirect branch: no address baked into the bytes
    opcode = data[offset]
    if opcode in (0xEB, 0xE0, 0xE1, 0xE2, 0xE3) or 0x70 <= opcode <= 0x7F:
        return "rel8"
    if opcode in (0xE8, 0xE9):
        return "rel32"
    if opcode == 0x0F and offset + 1 < len(data) and 0x80 <= data[offset + 1] <= 0x8F:
        return "rel32"
    return "other"


def decode_stream(data):
    """Decode ``data`` into ``[(offset, size, rip_relative, branch)]``.

    ``branch`` is ``None`` for non-branch instructions, ``"rel8"``/``"rel32"``
    for a direct branch/call and ``"other"`` for a direct branch form this
    check does not know.  Raises :class:`NativeModError` when the bytes do not
    decode to whole instructions covering exactly ``len(data)``.
    """
    data = bytes(data)
    if not data:
        raise NativeModError("empty instruction stream")
    try:
        import capstone
    except ImportError:
        capstone = None
    if capstone is not None:
        return _decode_capstone(data, capstone)
    return _decode_minimal(data)


def _decode_capstone(data, capstone):
    x86 = capstone.x86
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    out = []
    for ins in md.disasm(data, 0):
        rip = any(op.type == x86.X86_OP_MEM and op.mem.base == x86.X86_REG_RIP
                  for op in ins.operands)
        is_branch = ins.group(capstone.CS_GRP_JUMP) or ins.group(capstone.CS_GRP_CALL)
        has_immediate = any(op.type == x86.X86_OP_IMM for op in ins.operands)
        branch = _branch_kind(data, ins.address, ins.size, is_branch and has_immediate)
        out.append((ins.address, ins.size, rip, branch))
    if not out or sum(size for _, size, _, _ in out) != len(data):
        raise NativeModError(
            f"does not decode to whole instructions ({len(data)} bytes)")
    return out


def _modrm(data, offset):
    """Advance past a ModRM (and SIB/disp); return ``(offset, rip_relative)``."""
    if offset >= len(data):
        raise NativeModError("truncated ModRM")
    modrm = data[offset]
    offset += 1
    mod, rm = modrm >> 6, modrm & 7
    rip = False
    if mod == 3:
        return offset, False
    if rm == 4:  # SIB
        if offset >= len(data):
            raise NativeModError("truncated SIB")
        base = data[offset] & 7
        offset += 1
        if mod == 0 and base == 5:
            offset += 4
        elif mod == 1:
            offset += 1
        elif mod == 2:
            offset += 4
    elif mod == 0 and rm == 5:
        rip = True
        offset += 4
    elif mod == 1:
        offset += 1
    elif mod == 2:
        offset += 4
    if offset > len(data):
        raise NativeModError("truncated displacement")
    return offset, rip


# One-byte opcodes with a ModRM and no immediate.
_MODRM_ONLY = frozenset((
    # add / or / adc / sbb / and / sub / xor / cmp r/m, r, both operand sizes
    # (the byte-size forms are what a code cave's `00` filler decodes to)
    0x00, 0x01, 0x02, 0x03, 0x08, 0x09, 0x0A, 0x0B, 0x10, 0x11, 0x12, 0x13,
    0x18, 0x19, 0x1A, 0x1B, 0x20, 0x21, 0x22, 0x23, 0x28, 0x29, 0x2A, 0x2B,
    0x30, 0x31, 0x32, 0x33, 0x38, 0x39, 0x3A, 0x3B,
    0x63, 0x84, 0x85, 0x87, 0x88, 0x89, 0x8A, 0x8B,
    0x8D, 0xD1, 0xD3, 0xFE, 0xFF,
))
# One-byte opcodes with a ModRM and a 4-byte immediate.
_MODRM_IMM32 = frozenset((0x69, 0x81, 0xC7))
# One-byte opcodes with a ModRM and a 1-byte immediate (0x80: the byte-size group).
_MODRM_IMM8 = frozenset((0x80, 0x83, 0xC1, 0xC6))


def _decode_minimal(data):
    """Conservative length/ModRM decoder used when capstone is unavailable.

    It understands the instruction forms a displaced hook stream uses
    (pushes/pops, plain ``mov``/``lea``/arithmetic with ModRM, immediates and
    direct branches).  Anything else raises, i.e. it fails closed.
    """
    out = []
    offset = 0
    n = len(data)
    while offset < n:
        start = offset
        rex = 0
        while offset < n:
            byte = data[offset]
            if byte in (0x66, 0x67, 0xF0, 0xF2, 0xF3, 0x2E, 0x36, 0x3E, 0x26, 0x64, 0x65):
                offset += 1
            elif 0x40 <= byte <= 0x4F:
                rex = byte
                offset += 1
            else:
                break
        if offset >= n:
            raise NativeModError("truncated instruction")
        opcode = data[offset]
        offset += 1
        rip = False
        branch = None
        if opcode == 0x0F:
            if offset >= n:
                raise NativeModError("truncated two-byte opcode")
            second = data[offset]
            offset += 1
            if 0x80 <= second <= 0x8F:
                branch = "rel32"
                offset += 4
            elif second in (0x1F, 0x10, 0x11, 0x28, 0x29, 0x54, 0x57, 0x6F,
                            0x7F, 0xB6, 0xB7, 0xBE, 0xBF, 0xC2, 0xC6, 0xEF):
                offset, rip = _modrm(data, offset)
            else:
                raise NativeModError(f"unsupported opcode 0f {second:02x}")
        elif opcode in (0x50, 0x51, 0x52, 0x53, 0x54, 0x55, 0x56, 0x57,
                        0x58, 0x59, 0x5A, 0x5B, 0x5C, 0x5D, 0x5E, 0x5F,
                        0x90, 0xC3, 0xCC, 0x98, 0x99, 0xF8, 0xFC, 0xFD):
            pass
        elif opcode in (0xE8, 0xE9):
            branch = "rel32"
            offset += 4
        elif opcode == 0xEB or 0x70 <= opcode <= 0x7F or 0xE0 <= opcode <= 0xE3:
            branch = "rel8"
            offset += 1
        elif opcode == 0x68:
            offset += 4
        elif opcode == 0x6A or opcode == 0xA8:
            offset += 1
        elif opcode == 0xA9:
            offset += 4
        elif 0xB0 <= opcode <= 0xB7:
            offset += 1
        elif 0xB8 <= opcode <= 0xBF:
            offset += 8 if rex & 0x08 else 4
        elif opcode in _MODRM_ONLY:
            offset, rip = _modrm(data, offset)
        elif opcode in _MODRM_IMM32:
            offset, rip = _modrm(data, offset)
            offset += 4
        elif opcode in _MODRM_IMM8:
            offset, rip = _modrm(data, offset)
            offset += 1
        else:
            raise NativeModError(f"unsupported opcode {opcode:02x}")
        if offset > n:
            raise NativeModError("truncated instruction")
        out.append((start, offset - start, rip, branch))
    return out


def check_displaced(hook_id, original):
    """Reject a displaced stream that cannot be replayed from the sled.

    ``original`` is the manifest hex string.  Rejected: a rip-relative operand,
    a loop branch or an unknown direct branch form, and a stream that does not
    decode to whole instructions covering exactly its length.  A rel32
    branch/call is allowed because :func:`make_continuation` re-encodes it for
    the sled address; so is a short ``jcc`` (``70..7F``), which it widens to
    the rel32 form.  A short ``jmp`` and the loop branches stay refused.
    """
    if not isinstance(original, str) or not original:
        raise NativeModError(f"{hook_id}: missing original bytes")
    try:
        data = bytes.fromhex(original)
    except ValueError:
        raise NativeModError(f"{hook_id}: original bytes are not hex") from None
    try:
        instructions = decode_stream(data)
    except NativeModError as exc:
        raise NativeModError(f"{hook_id}: displaced stream {exc}") from None
    for offset, size, rip, branch in instructions:
        if rip:
            raise NativeModError(
                f"{hook_id}: displaced instruction at +{offset:#x} "
                f"({data[offset:offset + size].hex()}) is rip-relative; it cannot "
                f"be replayed from the continuation sled - move the hook after it")
        if branch == "rel8" and not _widenable(data[offset]):
            what = "loop branch" if 0xE0 <= data[offset] <= 0xE3 else "short branch"
            raise NativeModError(
                f"{hook_id}: displaced instruction at +{offset:#x} "
                f"({data[offset:offset + size].hex()}) is a {what}; it cannot "
                f"be replayed from the continuation sled - move the hook after it")
        if branch == "other":
            raise NativeModError(
                f"{hook_id}: displaced instruction at +{offset:#x} "
                f"({data[offset:offset + size].hex()}) is an unsupported branch")
    return instructions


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
    in game. ``all,a,b`` is the default roster *plus* the named hooks - the
    way an explicit-only hook rides along with everything else (2026-12-29:
    ``all`` used to swallow the names next to it). An id that is not a hook
    id but a hook ``group`` selects every hook of that group (the
    ``profile_save.probe`` counters).  A group name also matches its dotted
    subgroups: ``profile_save`` selects the ``profile_save`` hooks and the
    ``profile_save.probe`` hooks.
    """
    hooks = (manifest if manifest is not None
             else load_manifest(build=build))["hooks"]
    if isinstance(ids, str):
        ids = [ids]
    if not ids:
        return []
    build_id = None if build is None else builds.resolve_id(build)
    available = [hook for hook in hooks if hook_applies(hook, build_id)]
    known = {hook["id"]: hook for hook in available}
    groups = {}
    for hook in available:
        group = hook.get("group")
        if group:
            groups.setdefault(group, []).append(hook)

    def group_members(name):
        """Hooks of group ``name`` or of any dotted subgroup ``name.*``.

        So ``profile_save`` selects the capture/send/guard hooks (group
        ``profile_save``) plus every probe (group ``profile_save.probe``),
        while the subgroup name keeps working.
        """
        members = list(groups.get(name, []))
        for group, hooks_in_group in groups.items():
            if group.startswith(name + "."):
                members.extend(hooks_in_group)
        return members

    named = [hook_id for hook_id in ids if hook_id != "all"]
    missing = [hook_id for hook_id in named
               if hook_id not in known and not group_members(hook_id)]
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

    def resolve(hook_id):
        if hook_id in known:
            return [known[hook_id]]
        return group_members(hook_id)

    if "all" in ids:
        chosen = [hook for hook in available if hook.get("explicit_only") is not True]
        chosen_ids = {hook["id"] for hook in chosen}
        for hook_id in named:
            for hook in resolve(hook_id):
                if hook["id"] not in chosen_ids:
                    chosen.append(hook)
                    chosen_ids.add(hook["id"])
    else:
        chosen = [hook for hook_id in named for hook in resolve(hook_id)]
    for hook in chosen:
        if hook_entry(hook) in ("jmp", "function"):
            check_displaced(hook["id"], hook.get("original"))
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


def verify_sites(patched, mods, hooks):
    """Every hook's ``original`` must be the bytes at its site once the byte
    patches are applied; returns the number of hooks checked.

    ``patched`` is the image :func:`pbmod.apply_mods` returned (file-backed
    patches applied); patches flagged ``mapped`` live in a section's mapped zero
    tail and are overlaid here. A mismatch means the manifest describes another
    build or a moved function. The launcher runs this on the executable *before*
    it starts a game: on 2026-12-23 a probe declared ``83 ec`` (``sub rsp, imm8``)
    where the function begins with ``81 ec`` (``imm32``), and only the comparison
    inside the suspended process caught it - after the client had been created.
    """
    import pefile

    from . import pbmod

    pe = pefile.PE(data=bytes(patched), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    overlays = [(patch["va"], patch["patch"])
                for mod in mods for patch in mod["patches"]
                if patch.get("mapped") and "va" in patch]

    def site(va, length):
        try:
            offset, _ = pbmod._patch_offset(pe, base, va - base)
        except pbmod.ModError:
            return b""
        data = bytearray(patched[offset:offset + length].ljust(length, b"\0"))
        for start, replacement in overlays:
            lo, hi = max(start, va), min(start + len(replacement), va + length)
            if lo < hi:
                data[lo - va:hi - va] = replacement[lo - start:hi - start]
        return bytes(data)

    problems = []
    for hook in hooks:
        va = int(hook["hook_va"], 16) if isinstance(hook["hook_va"], str) else hook["hook_va"]
        want = (bytes.fromhex(hook["original"]) if isinstance(hook["original"], str)
                else bytes(hook["original"]))
        have = site(va, len(want))
        if have != want:
            problems.append(f"{hook['id']}: bytes at {va:#x} are {have.hex()}, "
                            f"expected {want.hex()}")
    if problems:
        raise NativeModError("native hook site(s) do not match this build: "
                             + "; ".join(problems))
    return len(hooks)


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
    rip-relative instruction cannot be copied verbatim - ``check_displaced``
    (run by ``hook_entry``) rejects it at plan time.

    Every direct branch is re-encoded for the sled address from ``source_va``
    (the hook site) so it still reaches the same target; without ``source_va``
    a stream with a branch is an error.  A rel32 branch/call is patched in
    place; a short ``jcc``/``jmp`` is widened to its rel32 form (``74 0d`` ->
    ``0F 84 rel32``), which shifts what follows it.  A branch into the displaced
    stream itself is refused: the sled holds a copy at a different address, so
    the original target no longer means the same instruction.
    """
    original = bytes(original)
    if len(original) < 5:
        raise NativeModError("a native hook needs at least 5 original bytes")
    out = bytearray()
    for offset, size, _rip, branch in decode_stream(original):
        ins = original[offset:offset + size]
        if branch is None:
            out += ins
            continue
        if source_va is None:
            raise NativeModError(
                f"a displaced {branch} branch needs source_va to be relocated")
        if branch == "rel8":
            if not _widenable(ins[0]):
                raise NativeModError("a displaced short jump or loop branch cannot be widened")
            target = source_va + offset + size + struct.unpack_from("<b", ins, size - 1)[0]
            # `7x rel8` -> `0F 8x rel32`.
            ins = bytearray((0x0F, 0x80 | (ins[0] & 0x0F), 0, 0, 0, 0))
            size = len(ins)
        else:
            target = source_va + offset + size + struct.unpack_from("<i", ins, size - 4)[0]
            ins = bytearray(ins)
        if source_va <= target < source_va + len(original):
            raise NativeModError(
                f"displaced branch at +{offset:#x} targets the displaced stream "
                f"itself ({target:#x}); move the hook")
        delta = target - (sled_va + len(out) + size)
        if not -2**31 <= delta < 2**31:
            raise NativeModError(
                f"relocated branch target {target:#x} is out of rel32 range "
                f"of the sled {sled_va:#x}")
        struct.pack_into("<i", ins, size - 4, delta)
        out += ins
    return bytes(out) + make_jump(sled_va + len(out), resume_va)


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
