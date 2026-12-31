"""Declarative `.pbmod` packages: byte patches for one exact game build.

A `.pbmod` is a ZIP archive containing only `mod.json`. It carries no code, so
loading one cannot execute anything; the launcher applies the listed byte edits
to a copy of the game and refuses anything that does not match.

    {"format": "pbmod/1",
     "name": "creative-unlocker",
     "version": "1.0.0",
     "target_build": 2026121602,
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
import struct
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
        # A patch addresses the image either by VA (mapped through the PE
        # section table) or by raw file offset, which a live PE needs when it
        # changes a section header itself.
        va = offset = None
        if "va" in item:
            if not isinstance(item["va"], str):
                raise ModError(f"{label}: va must be a hex string")
            try:
                va = int(item["va"], 16)
            except ValueError:
                raise ModError(f"{label}: va is not hex") from None
            if va <= 0:
                raise ModError(f"{label}: va must be positive")
        elif "offset" in item:
            offset = item["offset"]
            if type(offset) is not int or offset < 0:
                raise ModError(f"{label}: offset must be a non-negative integer")
        else:
            raise ModError(f"{label}: needs va or offset")
        original = _hex(item.get("original"), "original", label)
        patch = _hex(item.get("patch"), "patch", label)
        if len(original) != len(patch):
            raise ModError(f"{label}: original and patch differ in length")
        if original == patch:
            raise ModError(f"{label}: patch changes nothing")
        key = va if va is not None else offset
        if (va is not None, key) in seen:
            raise ModError(f"{label}: duplicate address {key:#x}")
        seen.add((va is not None, key))
        entry = {"name": str(item.get("name") or index),
                 "original": original, "patch": patch}
        if item.get("mapped"):
            # A mapped zero tail has no file bytes: memory mode writes it.
            if va is None:
                raise ModError(f"{label}: mapped needs a va")
            entry["mapped"] = True
        if va is not None:
            entry["va"] = va
        else:
            entry["offset"] = offset
        parsed.append(entry)

    return {"path": path, "name": name, "version": str(manifest.get("version", "")),
            "target_build": build, "target_sha256": digest,
            "description": str(manifest.get("description", "")), "patches": parsed}


def write(path, mod):
    """Package a mod dict (same shape as load() except patches may be bytes)."""
    manifest = {"format": FORMAT, "name": mod["name"], "version": mod.get("version", ""),
                "target_build": mod["target_build"], "target_sha256": mod["target_sha256"],
                "description": mod.get("description", ""),
                "patches": [dict({"name": p["name"],
                                  "original": p["original"].hex(),
                                  "patch": p["patch"].hex()},
                                 **({"va": f"{p['va']:#x}"} if "va" in p else {"offset": p["offset"]}),
                                 **({"mapped": True} if p.get("mapped") else {}))
                            for p in mod["patches"]]}
    with Path(path).open("xb") as raw, zipfile.ZipFile(raw, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps(manifest, indent=1))


def _patch_offset(pe, base, rva, size=1):
    """Return (file_offset, virtual_tail) for an RVA.

    PE images map the final section to a page boundary even when its raw data
    stops earlier.  The bytes after SizeOfRawData up to that page boundary are
    zero-filled at runtime; a VA in that mapped zero tail is addressed by its
    would-be file offset so apply_mods can extend its result for --copy.
    A patch of ``size`` bytes that starts in the file-backed part of a section
    and reaches into that zero tail is reported as a virtual tail too: its last
    bytes have no file bytes of their own (the file offset would belong to
    another section's raw data).
    """
    for section in pe.sections:
        start = section.VirtualAddress
        raw_end = start + section.SizeOfRawData
        aligned_end = (raw_end + 0xFFF) & ~0xFFF
        if start <= rva < aligned_end and (rva >= raw_end or rva + size > raw_end):
            return section.PointerToRawData + (rva - start), True
    try:
        return pe.get_offset_from_rva(rva), False
    except pefile.PEFormatError:
        raise ModError(f"address RVA {rva:#x} is outside the file and mapped section tails") from None


def _absolute_image_pointer(data, image_base, image_size):
    """The first 8-byte little-endian value in `data` inside the image range.

    Patch data is written verbatim into the loaded image and is NOT relocated
    by the loader, so a preferred-base absolute address in it breaks under
    ASLR.  Returns ``(offset, value)`` or None.
    """
    for offset in range(0, max(0, len(data) - 7)):
        value = int.from_bytes(data[offset:offset + 8], "little")
        if image_base <= value < image_base + image_size:
            return offset, value
    return None


def apply_mods(source, mods, allow_mapped=False):
    """Return (patched_bytes, report). Never mutates `source`.

    ``allow_mapped`` accepts patches flagged ``mapped`` whose VA lies in a
    section's mapped zero tail (past its raw data).  Such a patch has no file
    bytes: memory mode writes it into the suspended process, where the tail is
    zero, and --copy mode refuses it (the file offset would belong to another
    section's raw data).  The caller is the one that knows the launch mode.
    """
    digest = hashlib.sha256(source).hexdigest()
    for mod in mods:
        if mod["target_sha256"] != digest:
            raise ModError(f"{mod['name']}: targets build {mod['target_build']}, "
                           f"which is not this file")
    pe = pefile.PE(data=bytes(source), fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    result = bytearray(source)
    used, used_virtual, report = [], [], []
    for mod in mods:
        for patch in mod["patches"]:
            virtual_tail = False
            if "offset" in patch:
                offset = patch["offset"]
            else:
                offset, virtual_tail = _patch_offset(pe, base, patch["va"] - base,
                                                      len(patch["original"]))
            if len(patch["patch"]) != len(patch["original"]):
                raise ModError(
                    f"{mod['name']}/{patch['name']}: patch length {len(patch['patch'])} "
                    f"differs from its original length {len(patch['original'])}; a patch "
                    f"must overwrite exactly its original bytes")
            if not patch.get("relocated"):
                hit = _absolute_image_pointer(patch["patch"], base,
                                              pe.OPTIONAL_HEADER.SizeOfImage)
                if hit is not None:
                    raise ModError(
                        f"{mod['name']}/{patch['name']}: patch data contains the "
                        f"absolute image pointer {hit[1]:#x} at +{hit[0]:#x}; the "
                        f"loader does not relocate patch data (declare the patch "
                        f"relocated only if a runtime rewrite handles it)")
            if patch.get("mapped"):
                if not allow_mapped:
                    raise ModError(
                        f"{mod['name']}/{patch['name']}: a mapped-tail patch needs "
                        f"memory mode (it has no file bytes at {patch['va']:#x})")
                if not virtual_tail:
                    raise ModError(
                        f"{mod['name']}/{patch['name']}: mapped is only valid in a "
                        f"section's mapped zero tail ({patch['va']:#x} has file bytes)")
                va_end = patch["va"] + len(patch["patch"])
                for start, stop, owner in used_virtual:
                    if patch["va"] < stop and start < va_end:
                        raise ModError(f"{mod['name']}/{patch['name']}: overlaps {owner} "
                                       f"at {patch['va']:#x}")
                used_virtual.append((patch["va"], va_end, f"{mod['name']}/{patch['name']}"))
                report.append((mod["name"], patch["name"], patch["va"]))
                continue
            end = offset + len(patch["original"])
            if end > len(result):
                if not virtual_tail:
                    raise ModError(f"{mod['name']}/{patch['name']}: "
                                   f"{patch.get('va', patch.get('offset')):#x} is outside the file")
                result.extend(bytes(end - len(result)))
            if offset < 0:
                raise ModError(f"{mod['name']}/{patch['name']}: "
                               f"{patch.get('va', patch.get('offset')):#x} is outside the file")
            for start, stop, owner in used:
                if offset < stop and start < end:
                    raise ModError(f"{mod['name']}/{patch['name']}: overlaps {owner} "
                                   f"at {patch.get('va', patch.get('offset')):#x}")
            if "va" in patch:
                for start, stop, owner in used_virtual:
                    if patch["va"] < stop and start < patch["va"] + len(patch["patch"]):
                        raise ModError(f"{mod['name']}/{patch['name']}: overlaps {owner} "
                                       f"at {patch['va']:#x}")
            current = bytes(result[offset:end])
            if current != patch["original"]:
                raise ModError(f"{mod['name']}/{patch['name']}: bytes at "
                               f"{patch.get('va', patch.get('offset')):#x} are "
                               f"{current.hex()}, expected {patch['original'].hex()}")
            result[offset:end] = patch["patch"]
            used.append((offset, end, f"{mod['name']}/{patch['name']}"))
            report.append((mod["name"], patch["name"], patch.get("va", patch.get("offset"))))
    return bytes(result), report


def make_copy_loadable(patched):
    """Extend the last section header when patches grew the mapped zero tail.

    Used only for on-disk --copy builds; memory mode writes the mapped tail
    directly in the suspended process.  The raw size is rounded to
    FileAlignment so Windows accepts the PE, and the section is marked both
    executable and writable (the slash-prefix helper keeps mutable Hall-spawn
    and pending-snap data in that tail).
    """
    data = bytes(patched)
    pe = pefile.PE(data=data, fast_load=True)
    last = max(pe.sections, key=lambda s: s.VirtualAddress)
    needed = len(data) - last.PointerToRawData
    if needed <= last.SizeOfRawData:
        return data
    if last.VirtualAddress + needed > pe.OPTIONAL_HEADER.SizeOfImage:
        raise ModError("patched image tail exceeds SizeOfImage")
    align = pe.OPTIONAL_HEADER.FileAlignment or 0x200
    raw_size = (needed + align - 1) // align * align
    if last.VirtualAddress + raw_size > pe.OPTIONAL_HEADER.SizeOfImage:
        raise ModError("patched image tail exceeds SizeOfImage")
    result = bytearray(data)
    target_len = last.PointerToRawData + raw_size
    if len(result) < target_len:
        result.extend(bytes(target_len - len(result)))
    header = last.get_file_offset()
    struct.pack_into("<I", result, header + 8, max(last.Misc_VirtualSize, needed))
    struct.pack_into("<I", result, header + 16, raw_size)
    chars = struct.unpack_from("<I", result, header + 0x24)[0]
    struct.pack_into("<I", result, header + 0x24, chars | 0x20000000 | 0x80000000)
    return bytes(result)
