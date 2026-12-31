"""The Pebble build registry: every client build we target, in one place.

A mod is pinned to one exact ``Pebble.exe``.  The identity of a build is its
SHA-256 (never a path, never a version string typed by hand), so this module is
the only place that maps a hash to a build id, a build number, a PE timestamp,
a size and the install paths to look in.

    >>> builds.identify(Path(exe).read_bytes()).id
    '2001'

The launcher, ``build_pbmod`` and ``_re/build_drift.py`` all go through it.
``PEBBLE_BUILD`` (or ``--build``) exists for tests only: it forces a build id
instead of identifying the exe by its hash.

Per-build mod tables
--------------------
A mod module's own constants are its table for the base build (1602; every mod
was written against it first).  To declare another build, the module adds a
module-level ``BUILDS`` dict::

    BUILDS = {
        "2001": {
            "SOURCE_SHA256": "<64 hex>",
            "STUB_ADDRESS": 0x...,
        },
    }

Only the names that differ need an entry; everything else falls back to the
module's own constant (``mod_table`` returns a read-only overlay).  When one
module backs several mods, nest the entries per mod name and pass ``mod=``::

    BUILDS = {"2001": {"creative-unlocker": {...}, "test-realm": {...}}}
"""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

ENV = "PEBBLE_BUILD"
#: The build the launcher, verify_ingame and the docs target.  2801 is THE build
#: since 2026-12-31, when its verification ladder passed
#: (docs/builds/2801/verification.md: dry run in three modes, six menu launches,
#: verify_ingame with the default flags and with --native-mods all).  Without
#: --game the launcher takes the first 2801 exe it finds: the updater copy
#: (%APPDATA%\Pebble\updates\2026122801\Pebble) or the working copy under TEMP.
#: 2301 stays registered and fully ported (pass --build 2301 to target it).
DEFAULT_ID = "2801"
#: The build a mod module's own constants were written for.  Per-build tables
#: are overrides on top of it, so it stays 1602 whatever the default is.
BASE_ID = "1602"


class UnknownBuild(ValueError):
    """An exe hash, build id or build number that is not in the registry."""


@dataclass(frozen=True)
class Build:
    """One exact Pebble.exe build."""

    id: str                 # short id used in tables and filenames: "2001"
    number: int             # the client's own build number: 2026121602
    sha256: str             # the only identity: SHA-256 of Pebble.exe
    pe_timestamp: int       # PE header TimeDateStamp
    size: int               # file size in bytes

    # -- install locations ------------------------------------------------- #
    def install_candidates(self, environ=None):
        """``(updater directory, fallback install directory)`` for this build."""
        env = os.environ if environ is None else environ
        return (
            Path(env.get("APPDATA", "")) / "Pebble" / "updates" / str(self.number) / "Pebble",
            Path(env.get("LOCALAPPDATA", "")) / "Programs" / "Pebble",
        )

    def installed_root(self, environ=None):
        """The first install directory that holds ``Pebble.exe`` and ``assets``."""
        candidates = self.install_candidates(environ)
        for root in candidates:
            if (root / "Pebble.exe").is_file() and (root / "assets").is_dir():
                return root
        return candidates[-1]

    def local_candidates(self, environ=None):
        """Install locations plus the extracted working copies under TEMP.

        Working copies are named either by short id (``Pebble-2001``) or by
        build number (``Pebble-2026121602``), so both are probed.
        """
        env = os.environ if environ is None else environ
        temp = Path(env.get("TEMP", "")) / "opencode"
        return self.install_candidates(environ) + (
            temp / f"Pebble-{self.id}" / "Pebble",
            temp / f"Pebble-{self.number}" / "Pebble",
        )

    def find_exe(self, environ=None):
        """The first ``Pebble.exe`` for this build on this machine, or None."""
        for root in self.local_candidates(environ):
            path = root / "Pebble.exe"
            if path.is_file():
                return path
        return None


REGISTRY = {
    "1602": Build("1602", 2026121602,
                  "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd",
                  1797489231, 45645824),
    "2001": Build("2001", 2026122001,
                  "25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816",
                  1797801406, 54460928),
    # 2103: whole roster ported and verified in-game (the default until 2301).
    "2103": Build("2103", 2026122103,
                  "3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada",
                  1797845317, 54910976),
    # 2301 (2026-12-23, from Pebble-Windows-x64_2026122301.zip) is the default
    # build: docs/builds/2301/verification.md. Mods without a 2301 table are
    # skipped, not built from another build's constants.
    "2301": Build("2301", 2026122301,
                  "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
                  1798014926, 54808064),
    # 2801 (2026-12-30, from Pebble-Windows-x64_2026122801.zip): registered,
    # drift report only - no mod has a 2801 table yet; 2301 stays the default.
    "2801": Build("2801", 2026122801,
                  "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
                  1798602158, 64183808),
}


def ids():
    return tuple(REGISTRY)


def all():
    return tuple(REGISTRY.values())


def by_id(build_id):
    try:
        return REGISTRY[str(build_id)]
    except KeyError:
        raise UnknownBuild(f"unknown Pebble build id {build_id!r}; known: "
                           + ", ".join(REGISTRY)) from None


def by_number(number):
    for build in REGISTRY.values():
        if build.number == number:
            return build
    raise UnknownBuild(f"unknown Pebble build number {number!r}; known: "
                       + ", ".join(str(build.number) for build in REGISTRY.values()))


def by_sha256(digest):
    digest = str(digest).lower()
    for build in REGISTRY.values():
        if build.sha256 == digest:
            return build
    raise UnknownBuild(f"unknown Pebble build: SHA-256 {digest}; known: "
                       + ", ".join(f"{b.id} ({b.sha256[:8]}...)" for b in REGISTRY.values()))


def identify(source):
    """The registry entry for these exe bytes, or ``UnknownBuild`` naming the SHA."""
    return by_sha256(hashlib.sha256(source).hexdigest())


def resolve(value=None, source=None, environ=None, strict=True):
    """The build to target: an explicit id/number wins, else the exe hash, else 2001.

    ``value`` may be a build id, a build number, a :class:`Build`, or None.
    The ``PEBBLE_BUILD`` environment variable is read when ``value`` is None;
    it is a testing override, not a normal launch setting.  With ``strict``
    (the default) an unrecognized source raises :class:`UnknownBuild` naming
    its SHA-256; a loader that may be handed synthetic bytes passes
    ``strict=False`` and falls back to the default build.
    """
    env = os.environ if environ is None else environ
    if value is None:
        value = env.get(ENV) or None
    if value is not None:
        if isinstance(value, Build):
            return value
        if isinstance(value, int) or (isinstance(value, str) and value.isdigit()
                                      and len(value) > 4):
            return by_number(int(value))
        return by_id(value)
    if source is not None:
        try:
            return identify(source)
        except UnknownBuild:
            if strict:
                raise
    return by_id(DEFAULT_ID)


def resolve_id(value=None, source=None, environ=None):
    """Like :func:`resolve`, but returns just the build id."""
    return resolve(value, source, environ).id


# --------------------------------------------------------------------------- #
# per-build mod tables
# --------------------------------------------------------------------------- #
class ModTable:
    """A read-only overlay: a mod module's constants for one non-default build."""

    def __init__(self, module, overrides):
        object.__setattr__(self, "_module", module)
        object.__setattr__(self, "_overrides", dict(overrides))

    def __getattr__(self, name):
        try:
            return self._overrides[name]
        except KeyError:
            return getattr(self._module, name)

    def __dir__(self):
        return sorted(set(dir(self._module)) | set(self._overrides))

    def overrides(self):
        """The names this build actually changes (a copy)."""
        return dict(self._overrides)

    def __repr__(self):
        return (f"ModTable({self._module.__name__}, "
                f"{len(self._overrides)} override(s))")


def mod_table(module, build_id, mod=None):
    """The constant table ``module`` declares for ``build_id``, or None.

    The module itself is the base build's (1602) table.  A ``BUILDS`` dict
    declares other builds (see the module docstring); ``mod`` selects a nested
    per-mod entry when one module backs several mods.  ``None`` means the mod has
    no table for that build and the loader must skip it.
    """
    build = by_id(build_id)
    tables = getattr(module, "BUILDS", None) or {}
    entry = tables.get(build.id)
    if mod is not None and isinstance(entry, dict):
        entry = entry.get(mod)
    if entry is None:
        return module if build.id == BASE_ID else None
    return ModTable(module, entry)


#: Entry-filename suffixes of extra mods, per build (``_1207`` is the legacy
#: name of the 1602 mod family, kept in the filenames).
ENTRY_SUFFIXES = {"1602": ("_1602", "_1207"), "2001": ("_2001",), "2103": ("_2103",)}


def entry_builds(module, path=None):
    """The build ids an extra-mod entry module declares.

    ``BUILD`` (one id) or ``BUILD_IDS`` (several) win; otherwise the entry
    filename suffix decides (``ENTRY_SUFFIXES``), and an unknown suffix means
    the base build (1602) only.
    """
    declared = getattr(module, "BUILD_IDS", None)
    if declared is None:
        declared = getattr(module, "BUILD", None)
    if declared is not None:
        if isinstance(declared, (str, int)):
            declared = (declared,)
        return tuple(by_id(resolve_id(value)).id for value in declared)
    if path is not None:
        stem = Path(path).stem
        for build_id, suffixes in ENTRY_SUFFIXES.items():
            if any(stem.endswith(suffix) for suffix in suffixes):
                return (build_id,)
    return (BASE_ID,)
