# Build 2103 - index

Build **2103** is the next Pebble client build after 2001. It is *in porting*:
it is registered in `mods/clientside/src/builds.py` and the tooling can target
it, but no mod has a 2103 table yet, so the launcher still defaults to 2001 and
`--build 2103` builds an empty plan (every mod is skipped).

| | value |
|---|---|
| build id | `2103` |
| build number | `2026122103` |
| `Pebble.exe` | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe` |
| SHA-256 | `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada` |
| size | 54,910,976 bytes |
| PE timestamp | 1797845317 (2026-12-21 09:28:37 UTC) |
| image base | `0x140000000` |
| rustc | 1.100.1 |
| archive | `Pebble-Windows-x64_2026122103.zip` (kept untouched) |
| baseline | 2001 (`25bc18548ba0c130...`, 54,460,928 bytes) |

## Contents of this folder

| file | contents |
|---|---|
| `drift.md` | generated 2001 -> 2103 drift report (moved/ambiguous/not-found/cave rows per mod pin) |
| `analysis-pack.md` | summary of the shared analysis working set (Ghidra project, Binary Ninja database, Rust source map, key functions, name pools, PE layout, module plan) |

Cross-check notes live in `docs/tooling/UPDATING.md` (the "2103 in porting"
paragraph) and `docs/tooling/RETOOLS.md` (Ghidra/Binary Ninja setup).

## Working set (volatile, not checked in)

The analysis artifacts are too large to commit and live outside the repo:

- Ghidra: `_re/ghidra_proj_2103` (gitignored), program `Pebble-2103.exe`,
  queried with `python _re\ghidra.py --build 2103 <subcommand>`.
- Binary Ninja: `%TEMP%\opencode\bn-2103\` - `Pebble-2103.bndb` plus the
  generated maps and notes. It is a temp directory: copy the `.bndb` before
  modifying it, and expect it to disappear with a reboot or cleanup.
- Rust source map and module map are regenerated from the exe with
  `_re/rust_panic_map.py` and `_re/rust_module_map.py` (see the analysis pack).

Nothing in this folder launches the game; the verification ladder in
`docs/tooling/UPDATING.md` is what gates the switch.
