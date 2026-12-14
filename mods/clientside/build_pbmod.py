"""Package the working clientside patches as `.pbmod` files.

    python -m mods.clientside.build_pbmod --out mods/clientside/packages
"""
import argparse
from pathlib import Path

from . import pbmod, unlock_1207


def creative_unlocker():
    return {
        "name": "creative-unlocker",
        "version": "1.2.0",
        "target_build": 2026121207,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Removes local command gates: operator block, /day /night /time "
                        "/weather, /visit mirror, and the creative-inventory state gate "
                        "plus item lookup. Local effects only; server permissions "
                        "are unchanged."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in unlock_1207.SCALAR_PATCHES],
    }


def test_realm():
    return {
        "name": "test-realm",
        "version": "0.1.0",
        "target_build": 2026121207,
        "target_sha256": unlock_1207.SOURCE_SHA256,
        "description": ("Skips the /test owner gate so the client runs its local test "
                        "scenario. Unverified: the realm switch and its return path have "
                        "not been exercised in a real client."),
        "patches": [{"name": name, "va": va, "original": original, "patch": replacement}
                    for name, va, original, replacement in unlock_1207.TEST_REALM_PATCHES],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("packages"))
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    for mod in (creative_unlocker(), test_realm()):
        target = args.out / f"{mod['name']}.pbmod"
        if target.exists():
            raise SystemExit(f"{target} already exists; move it aside first")
        pbmod.write(target, mod)
        print(f"Wrote {target} ({len(mod['patches'])} patches)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
