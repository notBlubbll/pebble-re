"""Apply the tracked Pebble-to-MC asset pack to installed Pebble assets.

The pack is a Pebble asset tree (top-level `assets/...`). Applying merges its
files over the installed asset root, leaving unmatched files untouched. Before
changing anything, the original contents of every replaced file are saved in a
zip backup with a manifest listing newly added files, so --restore can undo the
last application.

Usage:
  python _re/apply_texturepack.py
  python _re/apply_texturepack.py --restore
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACK = ROOT / "texturepacks" / "PebbletoMCTexturePack.zip"
DEFAULT_BACKUP = ROOT / "_re" / "minecraft-source" / "pebble-assets-before-texturepack.zip"


def default_assets():
    updates = Path(os.environ.get("APPDATA", "")) / "Pebble" / "updates"
    if updates.is_dir():
        builds = [p for p in updates.iterdir()
                  if p.is_dir() and p.name.isdigit()]
        for build in sorted(builds, key=lambda p: int(p.name), reverse=True):
            assets = build / "Pebble" / "assets"
            if assets.is_dir():
                return assets
    return updates / "2026121207" / "Pebble" / "assets"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_pack(pack):
    files = {}
    with zipfile.ZipFile(pack) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename
            if not name.startswith("assets/"):
                continue
            rel = name[len("assets/"):]
            parts = PurePosixPath(rel).parts
            if (not rel or rel.startswith("/") or ".." in parts
                    or not parts or "\\" in rel or ":" in parts[0]):
                raise ValueError(f"unsafe pack path: {name!r}")
            files[rel] = archive.read(info)
    if not files:
        raise ValueError(f"pack has no assets/: {pack}")
    return files


def apply_pack(pack, assets, backup):
    files = read_pack(pack)
    if not assets.is_dir():
        raise FileNotFoundError(f"assets directory not found: {assets}")
    backup.parent.mkdir(parents=True, exist_ok=True)
    replaced, added, unchanged = [], [], []
    with zipfile.ZipFile(backup, "w", zipfile.ZIP_DEFLATED) as archive:
        for rel in sorted(files):
            dest = assets.joinpath(*PurePosixPath(rel).parts)
            data = files[rel]
            if dest.exists():
                old = dest.read_bytes()
                if old == data:
                    unchanged.append(rel)
                    continue
                archive.writestr(rel, old)
                replaced.append(rel)
            else:
                added.append(rel)
        manifest = {
            "pack": Path(pack).name,
            "pack_sha256": sha256_file(pack),
            "assets": str(assets),
            "added": added,
            "replaced": replaced,
            "unchanged": unchanged,
        }
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        for rel in sorted(replaced + added):
            dest = assets.joinpath(*PurePosixPath(rel).parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(files[rel])
    print(f"Applied {len(replaced)} replaced, {len(added)} added, "
          f"{len(unchanged)} unchanged file(s) from {Path(pack).name}")
    print(f"Backup: {backup}")
    return manifest


def restore_pack(backup, assets):
    if not backup.is_file():
        raise FileNotFoundError(f"backup not found: {backup}")
    with zipfile.ZipFile(backup) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        removed = 0
        for rel in manifest.get("added", []):
            dest = assets.joinpath(*PurePosixPath(rel).parts)
            if dest.exists():
                dest.unlink()
                removed += 1
        restored = 0
        for rel in manifest.get("replaced", []):
            dest = assets.joinpath(*PurePosixPath(rel).parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(archive.read(rel))
            restored += 1
    print(f"Restored {restored} file(s), removed {removed} added file(s) from {backup}")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", type=Path, default=DEFAULT_PACK)
    parser.add_argument("--assets", type=Path, default=default_assets())
    parser.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    parser.add_argument("--restore", action="store_true",
                        help="undo the last application from the backup zip")
    args = parser.parse_args(argv)
    if args.restore:
        restore_pack(args.backup, args.assets)
    else:
        apply_pack(args.pack, args.assets, args.backup)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
