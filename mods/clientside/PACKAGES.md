# Optional `.pbmod` packages and on-disk patching

Normal launches do **not** use `.pbmod` files: `launcher.py` calls
`build_pbmod.default_mods(source)` and gets the same patch definitions from the
Python patchers in `src/`. This file documents the optional package format and
the optional `--copy` mode.

The format name is still **`pbmod/1`**. Current packages target build
**2026121602** with SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`; the
2026121207 baseline used `8ade0046...5610`.

## What a `.pbmod` is

A `.pbmod` is a ZIP containing only `mod.json` (at most 1 MB): a target build
hash and a list of same-length byte patches. It carries data, not code, so
loading one cannot execute anything.

Example using a real built-in patch (`pose-motion`):

```json
{"format": "pbmod/1", "name": "pose-motion", "version": "0.1.0",
 "target_build": 2026121602,
 "target_sha256": "ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd",
 "description": "Always emits pose_motion with the packed motion u64 (including head pitch) instead of bare pose packets.",
 "patches": [{"name": "pose-motion-branch", "va": "0x1403b786d",
              "original": "750e", "patch": "9090"}]}
```

A patch addresses the image either by `va` (a hex string, mapped through the PE
section table) or by `offset` (a non-negative integer raw file offset, which a
live PE needs when the patch changes a section header itself). For example,
`slash-prefix`'s `map-xdata-padding` is `{"name": "map-xdata-padding",
"offset": 560, "original": "40b61b00", "patch": "00b81b00"}` - offset `560`
(`0x230`) is the `.xdata` header's `Misc_VirtualSize` field (`0x1BB640` ->
`0x1BB800`).

Manifest rules:

- `format` must be `pbmod/1`;
- `name` may contain only letters, digits, `-` and `_`;
- `target_sha256` must be 64 lowercase hex characters;
- `target_build` must be an integer;
- `patches` must be a non-empty list;
- every patch needs non-empty hex `original` and `patch` strings of equal
  length that differ, and a unique `va` or `offset` within the package.

## Loading and applying

`pbmod.load` reads and validates the ZIP and manifest. `pbmod.apply_mods`
then refuses (before writing or launching anything) when:

- the whole-file SHA-256 does not equal the mod's `target_sha256` - the message
  reports the mod's `target_build`, but the hash is what is enforced
  (`targets build ..., which is not this file`);
- an `original` byte string does not match exactly at its site;
- two patches, from one or several mods, overlap;
- a patch is outside the file and outside a mapped section tail.

Custom packages are supplied with `--mod FILE.pbmod` (repeatable) or
`--mods-dir DIR`; they replace the built-in Python set for that run. Export the
current built-in set at any time:

```powershell
python -m mods.clientside.src.build_pbmod --out D:\tmp\pbmods
```

This writes one `.pbmod` per mod in the default built-in set (15 files) and
refuses to overwrite existing files. Add `--archived` to also export archived
mods (`full-illumination`, 1 extra file). The `packages/` directory is not
needed for normal use and is not shipped.

## Virtual-tail patches

The PE loader maps the final section to a page boundary even when its raw data
stops earlier; bytes between `SizeOfRawData` and that boundary are zero-filled
at runtime.

In 2026121602 the last section is `.reloc`: VA `0x2b76000`, VirtualSize
`0x18794`, raw pointer `0x2b6f800`, raw size `0x18800`. The mapped zero tail is
therefore RVA `0x2b8e800..0x2b8f000` (VA `0x142b8e800..0x142b8f000`, `0x800`
bytes, ending at `SizeOfImage` `0x2b8f000`).

A patch whose `va` falls in that range is addressed by its would-be file
offset: `pbmod._patch_offset` returns
`section.PointerToRawData + (rva - section.VirtualAddress)` and flags it as a
virtual tail, and `apply_mods` extends its output with zeros to cover the
patch. The `tp-command`, `god-mode` and `slash-prefix` stubs live there; the
whole built-in set grows the file by exactly `0x800` bytes.

- **Memory mode** needs no file growth: the process already has the zero-filled
  mapped tail, so the patch is written straight into the suspended child's
  memory.
- **`--copy`** runs `pbmod.make_copy_loadable`, which extends the file to
  `last.PointerToRawData + raw size` and updates the last section header:
  - `Misc_VirtualSize = max(old, needed)`;
  - `SizeOfRawData = ceil(needed / FileAlignment) * FileAlignment`
    (`FileAlignment` is `0x200` in this build);
  - `Characteristics |= 0x20000000` (execute) `| 0x80000000` (write);
  - it refuses if the tail would exceed `SizeOfImage`.

For 2026121602 this turns `.reloc` from VirtualSize `0x18794` / raw size
`0x18800` into `0x19000` / `0x19000`, executable and writable, so the copied exe
loads and the stubs (plus slash-prefix's mutable Hall-spawn and pending-snap
data) can run.

## On-disk patched copy (optional)

`--launch` defaults to **memory mode** (see [`LAUNCHING.md`](LAUNCHING.md)):
the installed exe is started suspended, its mapped image is patched, and it is
resumed. No file on disk changes.

To build/run a patched executable copy instead:

```powershell
mods\launch.cmd --copy                  # build only; print path
mods\launch.cmd --launch --copy         # build/run the cached copy
```

For the default set the build line is `Created|Reused <path> (84 patches,
5412 bytes changed)`. With `--archived` it is 85 patches / 5573 bytes changed
(the extra 161-byte `full-illumination` WGSL patch).

The copy is cached as
`%TEMP%\opencode\pbmod-cache\<first-mod>-<modset hash>.exe`. The hash covers the
target hash, mod names/versions, patch addresses and patch bytes, so editing a
mod without bumping its version still produces a different output file. An
existing file with different contents is never overwritten. Every launched
client gets `PEBBLE_HANDED_OFF=1` so the updater cannot hand off to the
installed build, and `--copy` is the only mode that writes an `.exe`.

## Guarantees (covered by `_re/test_pbmod.py`)

The offline suite never starts a game. It covers:

- manifest validation (minimal package accepted; extra files, bad format/name/
  hash/patch, non-ZIP and bad JSON rejected);
- every built-in package reproduces its Python patcher byte for byte;
- all 15 default built-in mods apply together: 84 patches, the file grows by `0x800`,
  and the `--copy` header ends at VirtualSize/raw size `0x19000`, marked
  executable and writable;
- tail mods combine without overlap;
- a package for another build, overlapping mods and a tampered source are
  refused;
- the launcher reuses a matching cache file and refuses to overwrite a
  different one;
- `--dry-run` and `--list` write nothing;
- the memory patch plan equals the file patcher for every built-in mod (and
  maps stub, padding and header-field patches to the expected RVAs);
- `--launch` defaults to memory mode and `--copy` is explicit;
- `--local`/`--proxy` fill the launch environment.

Run from the repository root:

```powershell
$env:PYTHONPATH = '.'
python _re\test_pbmod.py
```