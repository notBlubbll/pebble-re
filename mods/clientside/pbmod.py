"""Declarative `.pbmod` packages: byte patches for one exact game build.

A `.pbmod` is a ZIP archive containing only `mod.json`. It carries no code, so
loading one cannot execute anything; the launcher applies the listed byte edits
to a copy of the game and refuses anything that does not match.

    {"format": "pbmod/1",
     "name": "creative-unlocker",
     "version": "1.0.0",
     "target_build": 2026121207,
     "target_sha256": "<64 hex>",
     "description": "...",
     "patches": [{"name": "...", "va": "0x140068ba4",
                  "original": "7547", "patch": "9090"}]}

Every patch is same-length, must match `original` exactly before it is applied,
and may not overlap another patch from any loaded mod.
"""
import hashlib
import json
from pathlib import Path
import zipfile

import pefile

FORMAT = "pbmod/1"
MANIFEST = "mod.json"
MAX_MANIFEST = 1024 * 1024


class ModError(ValueError):
    pass


def _hex(value, field, name):
    if not isinstance(value, str) or not value:
        raise ModError(f"{name}: {field} must be a non-empty hex string")
    try:
        return bytes.fromhex(value)
    except ValueError:
        raise ModError(f"{name}: {field} is not valid hex") from None


def load(path):
    """Read one package and return a validated dict (patches as bytes)."""
    path = Path(path)
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if MANIFEST not in names:
                raise ModError(f"{path.name}: missing {MANIFEST}")
            if any(n != MANIFEST for n in names):
                raise ModError(f"{path.name}: a package may contain only {MANIFEST}")
            info = archive.getinfo(MANIFEST)
            if info.file_size > MAX_MANIFEST:
                raise ModError(f"{path.name}: manifest too large")
            manifest = json.loads(archive.read(MANIFEST))
    except zipfile.BadZipFile:
        raise ModError(f"{path.name}: not a zip archive") from None
    except json.JSONDecodeError:
        raise ModError(f"{path.name}: manifest is not valid JSON") from None

    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        raise ModError(f"{path.name}: unsupported format (want {FORMAT})")
    name = manifest.get("name")
    if not isinstance(name, str) or not name.replace("-", "").replace("_", "").isalnum():
        raise ModError(f"{path.name}: invalid name")
    digest = manifest.get("target_sha256")
    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise ModError(f"{path.name}: invalid target_sha256")
    build = manifest.get("target_build")
    if type(build) is not int:
        raise ModError(f"{path.name}: invalid target_build")

    patches = manifest.get("patches")
    if not isinstance(patches, list) or not patches:
        raise ModError(f"{path.name}: no patches")

    parsed, seen = [], set()
    for index, item in enumerate(patches):
        if not isinstance(item, dict):
            raise ModError(f"{path.name}: patch {index} is not an object")
        label = f"{path.name}: patch {item.get('name') or index}"
        va_text = item.get("va")
        if not isinstance(va_text, str):
            raise ModError(f"{label}: va must be a hex string")
        try:
            va = int(va_text, 16)
        except ValueError:
            raise ModError(f"{label}: va is not hex") from None
        if va <= 0:
            raise ModError(f"{label}: va must be positive")
        original = _hex(item.get("original"), "original", label)
        patch = _hex(item.get("patch"), "patch", label)
        if len(original) != len(patch):
            raise ModError(f"{label}: original and patch differ in length")
        if original == patch:
            raise ModError(f"{label}: patch changes nothing")
        if va in seen:
            raise ModError(f"{label}: duplicate va {va:#x}")
        seen.add(va)
        parsed.append({"name": str(item.get("name") or index), "va": va,
                       "original": original, "patch": patch})

    return {"path": path, "name": name, "version": str(manifest.get("version", "")),
            "target_build": build, "target_sha256": digest,
            "description": str(manifest.get("description", "")), "patches": parsed}


def write(path, mod):
    """Package a mod dict (same shape as load() except patches may be bytes)."""
    manifest = {"format": FORMAT, "name": mod["name"], "version": mod.get("version", ""),
                "target_build": mod["target_build"], "target_sha256": mod["target_sha256"],
                "description": mod.get("description", ""),
                "patches": [{"name": p["name"], "va": f"{p['va']:#x}",
                             "original": p["original"].hex(), "patch": p["patch"].hex()}
                            for p in mod["patches"]]}
    with Path(path).open("xb") as raw, zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(manifest, indent=1))


def apply_mods(source, mods):
    """Return (patched_bytes, report). Never mutates `source`."""
    digest = hashlib.sha256(source).hexdigest()
    for mod in mods:
        if mod["target_sha256"] != digest:
            raise ModError(f"{mod['name']}: targets build {mod['target_build']}, "
                           f"which is not this file")
    pe = pefile.PE(data=bytes(source), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    result = bytearray(source)
    used, report = [], []
    for mod in mods:
        for patch in mod["patches"]:
            offset = pe.get_offset_from_rva(patch["va"] - base)
            if offset < 0 or offset + len(patch["original"]) > len(result):
                raise ModError(f"{mod['name']}/{patch['name']}: {patch['va']:#x} is outside the file")
            end = offset + len(patch["original"])
            for start, stop, owner in used:
                if offset < stop and start < end:
                    raise ModError(f"{mod['name']}/{patch['name']}: overlaps {owner} "
                                   f"at {patch['va']:#x}")
            current = bytes(result[offset:end])
            if current != patch["original"]:
                raise ModError(f"{mod['name']}/{patch['name']}: bytes at {patch['va']:#x} "
                               f"are {current.hex()}, expected {patch['original'].hex()}")
            result[offset:end] = patch["patch"]
            used.append((offset, end, f"{mod['name']}/{patch['name']}"))
            report.append((mod["name"], patch["name"], patch["va"]))
    return bytes(result), report
