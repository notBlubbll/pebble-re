# Optional `.pbmod` packages and on-disk patching

Normal launches do **not** use `.pbmod` files: `launcher.py` calls
`build_pbmod.default_mods(source)` and gets the same patch definitions from the
Python patchers in `src/`. This file documents the optional package format and
the optional `--copy` mode.

## What a `.pbmod` is

A `.pbmod` is a ZIP containing only `mod.json`: a target build hash and a list
of same-length byte patches. It carries data, not code, so loading one cannot
execute anything.

```json
{"format": "pbmod/1", "name": "creative-unlocker", "version": "1.3.0",
 "target_build": 2026121207, "target_sha256": "8ade...5610",
 "patches": [{"name": "creative-inventory-item-arm", "va": "0x1402f312b",
              "original": "0fb7c5ff...", "patch": "e91b00000090..."}]}
```

- The launcher validates the target SHA-256, exact original bytes, same-length
  patches and non-overlap before writing or launching.
- Custom packages can be supplied with `--mod FILE.pbmod` (repeatable) or
  `--mods-dir DIR`. These replace the built-in Python mod set for that run.
- Export the current built-in set at any time:

  ```powershell
  python -m mods.clientside.src.build_pbmod --out D:\tmp\pbmods
  ```

  The exporter refuses to overwrite existing files. The `packages/` directory
  is not needed for normal use and is not shipped.

## On-disk patched copy (optional)

`--launch` defaults to **memory mode**: the launcher starts the installed exe
suspended, patches its mapped image, and resumes it. No file on disk changes.

To build/run a patched executable copy instead:

```powershell
mods\launch.cmd --copy                  # build only, print path
mods\launch.cmd --launch --copy         # build/run the cached copy
```

The copy is cached as
`%TEMP%\opencode\pbmod-cache\<first-mod>-<modset hash>.exe`; an existing file
with different contents is never overwritten. The launcher sets
`PEBBLE_HANDED_OFF=1` so the updater cannot hand off to the installed build and
discard the patch. `--copy` is the only mode that writes an `.exe`.

## Guarantees (covered by `_re/test_pbmod.py`)

- a package targeting another build is refused before anything is written or
  launched;
- every patch must match its `original` bytes exactly;
- two mods may not patch overlapping bytes;
- memory mode maps VAs/file offsets to the suspended child's ASLR-safe RVAs and
  verifies original bytes against the live image before writing;
- the memory patch plan reproduces the on-disk patch result byte for byte;
- `PEBBLE_HANDED_OFF=1` is set for the launched client;
- built-in Python mods apply together (68 patches from 11 mods).
