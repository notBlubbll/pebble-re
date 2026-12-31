# Build 2801 (`2026122801`) port - shared brief for every port agent

Recorded 2026-12-31 by the primary session. Read this fully before starting.

## Exes (read-only - never write, patch or launch them)

| build | path | identity |
|---|---|---|
| 2301 (the pins we port FROM; the launcher's installed copy) | `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` | SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`, 54,808,064 bytes |
| 2801 (the build we port TO; working copy) | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` | SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`, 64,183,808 bytes, PE timestamp 1798602158 |
| 2801 updater copy (same bytes) | `C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe` | |

The 2801 exe is 9.4 MB larger than 2301 (64.2 vs 54.8 MB) - expect many functions
to have moved and some to have changed shape.

## Repos

- pebble-re: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (git `main`, HEAD `fc3d41a`).
  Python mods: `mods/clientside/src/*.py`; native crate:
  `mods/native/pebble_native/` (`manifest/<mod>[-<build>].json`, `src/mods/<mod>.rs`).
- znw_pb-server: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server` (git `main`, HEAD `b8ae8ad`),
  its clientside mods: `mods/<name>/` (`<name>_1602.py` with the per-build `BUILDS` table,
  `native/manifest[-<build>].json`, `native/mod.rs`, `native/native_check.py`).
- A dev server runs from znw `build\dev` - do not publish, stop or restart it. No game is running.

## Rules

1. **File ownership**: edit only the files your task names. `mods/clientside/src/caves.py`
   belongs to the cave-map agent; `builds.py` to the primary.
2. **Never edit an `original` to make a patch apply.** The 2801 `original` bytes are
   recomputed from the 2801 exe at the 2801 VA; the 2301/2103/2001 tables stay untouched.
3. **Do not launch the game** and do not commit. The primary runs the dry-run, the test
   suite, the live ladder and the commits. Report every file you changed.
4. A table that exists but is wrong hard-fails the launcher, so every row needs evidence:
   the drift status, the function pairing, the decompile, or the string/xref anchor.
5. Decompiler: **Zword** (not Ghidra), full path
   `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe`.
   Use your OWN store directory (given in your task) - the first call imports and indexes
   the exe in ~10 s. `_re\zd.ps1 -Addr <va> -Name <file>` decompiles a 2301 function in one go;
   read its source for the zword invocation and copy the pattern for 2801.
   Save what you cite under `_re/decompiled/zword/2801/`.
6. Struct offsets: `_re/offset_drift.py` output for 2301 -> 2801 is
   `docs/builds/2801/offsets.md` + `_re/offset_drift_2801.json` (written by the primary's
   background job; if it is not there yet, come back to it later - it is the evidence for
   every client-struct displacement your stub or Rust handler reads).
7. Report format: a markdown table in the 2301 `docs/builds/2301/pins.md` style -
   `| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |` -
   written to the report path your task names, plus a list of changed files.

## The drift report (already computed): `docs/builds/2801/drift.md`

`unchanged=21 moved=63 ambiguous=43 not_found=20 cave=67`, native hooks 49.
Statuses mean: `moved` = exactly one normalized match with context evidence (verify it,
then take it); `ambiguous` = several normalized matches, none anchored (decide with the
decompile/pairing); `not_found` = the bytes changed (re-derive from the new function);
`cave` = a zero-fill cave that cannot be byte-matched (take the address from the 2801
cave column in `caves.py`, slot offset unchanged from 2301).

Warnings about the candidates the drift tool prints:

- Candidates in `0x1400010xx`-`0x1400017xx` or inside `.rdata` (`0x142...`) for a short
  generic pattern (`74 2d`, `48 89 c6 48 89 d7`, a 5-byte `e8`) are noise: the
  pattern occurs hundreds of times and the tool lists the first few. Resolve these with
  function pairing/decompilation, never by picking a candidate.
- The 2301 chat chain (all hooks in one function `0x140078F02..0x140078FCE`) moved as a
  block: 2301 `0x140078F02` (tp) -> `0x14008a3a2`, `0x140078F0B` (slash router) ->
  `0x14008a3ab`, `0x140078F1A` (hub-speed chat, znw) -> `0x14008a3ba`,
  `0x140078F1F` (back) -> `0x14008a3bf`, `0x140078FC6` (god chat) -> `0x14008a466`,
  `0x140078FCE` (decline mark) -> `0x14008a46e` - delta `+0x114A0`, identical
  internal spacing. Verify by decompiling the 2801 function once.

## Method for one patch

1. Take the 2301 row from `docs/builds/2301/pins.md` / `native-hooks.md` and the drift row.
2. `moved`: confirm the 2801 bytes match the 2301 instruction shape (decompile both
   functions if in doubt); for `jmp`/`function` hooks find the 2801 epilogue/skip
   target the same way the 2301 port did (it is documented in the 2301 row's "how found").
3. `ambiguous` / `not_found`: find the function. Order of tools: (a) the 2301 function
   address from `docs/builds/2301/pins.md` "function" column or the Rust source map
   (`_re/rust_source_map_2301.json`), then the 2801 twin through the panic-location
   statics of the 2801 source map (`python _re\rust_panic_map.py --build 2801` output
   `_re/rust_source_map_2801.json`); (b) `_re/xrefs_rip.py <exe> <va>` for a string or
   data anchor that both builds share; (c) Zword `callers`/`function-at`; (d) decompile
   both and match by pseudocode.
4. Recompute `original`, `resume`, `skip`, and every literal VA the mod encodes from 2801.
5. Write the `"2801"` entry in the module's `BUILDS` dict (or the per-mod override
   manifest), run the mod's tests, then
   `python -m mods.clientside.src.launcher --dry-run --game <2801 exe> --native-mods all`
   with `$env:PEBBLE_EXTRA_MODS = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'`
   - it fails on the first wrong site and names it, which is the fastest feedback.
   Other groups' rows may still fail; only your rows must pass.

## Rust native constants

Each native Rust module carries `_<build>` constants (`HOOK_VA_2301`, `RESUME_VA_2301`,
struct offsets like `POSITION_2301`). Add the `_2801` set the same way the file
selects between 2103 and 2301 today (find the selection with a grep for `2301` in the
file) and keep the `docs/builds/2301/native-constants.md` audit style for the new ones.
The per-build override manifest `manifest/<mod>-2801.json` REPLACES the base manifest
for build 2801: copy every hook id of the base file into it with 2801 values.
