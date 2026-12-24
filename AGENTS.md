# AGENTS.md — pebble-re

Working notes for agents in this repo. Project overview is in `README.md`, wire format in
`docs/protocol/PROTOCOL.md`, decompilation assessment in `_re/FINDINGS.md`.

## Current build

**2301 is THE build** (`2026122301`): the launcher, `verify_ingame` and every port
target it by default - since 2026-12-23, when its verification ladder passed
(`docs/builds/2301/verification.md`). Its exe is
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`, 54,808,064
bytes, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`.
2103 (`2026122103`, SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
`%TEMP%\opencode\Pebble-2103\Pebble\Pebble.exe`) is the previous build, 2001
(`2026122001`, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) the one before it, and 1602 (`2026121602`,
SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`) is the one whose tables every mod module still carries as
its own constants: `--build 2103` / `--build 2001` / `--build 1602` still run the old
sets for tests (a non-default build with `--local` needs an explicit `--saves`).

## Mod ownership

Mods that exist because of our server or Hub (markers, Hub rules, our feature set) live in
`znw_pb-server/mods/<name>/`, never in pebble-re, even though they are clientside mods.
pebble-re pins znw via the `mods/znw` git submodule; bump the gitlink when znw's mods change.

## Per-build mod tables

Every clientside mod is pinned to one exact build, and its pins are per-build
tables: the registry is `mods/clientside/src/builds.py` (SHA-256 -> build id,
the only identity), the cave map is `mods/clientside/src/caves.py`, and a mod
module's own constants are its 1602 table with other builds added as a
`BUILDS` dict of overrides. `DEFAULT_ID` is `2301` (`BASE_ID` stays `1602`). A
mod with no table for the target build is skipped
(`skipped <mod>: no table for build 2301`), never built from another build's
constants; a declared table with wrong original bytes still hard-fails. See
`docs/tooling/UPDATING.md#porting-a-mod-to-a-new-build`.

## Live proofs on this machine (2026-12-24)

- One game at a time, under `%TEMP%\opencode\game-launch.lock`; use the isolated
  lab via `cc-verify\live_lab.ps1`. Evidence is the lab frame log.
- Never launch a test client from the main checkout while the user's game runs
  from it (its native DLL is locked). Use a separate worktree with the DLL built.
- In a disconnected/locked Windows session a test client runs about one tick per
  second (~92 s to first pose), window captures are black and typed input drops
  keystrokes. The driver must detect and say so; judge by frames and use long
  durations (`verify_ingame.py` prints the slow-mode line and scales timeouts).
- Never treat "two frames followed a server frame" as the client accepting it.

## Binary Ninja (primary RE tool)

Binary Ninja Personal 5.3.9757 is installed locally and cracked. It is the primary RE
tool for all x86-64 work on `Pebble.exe`; the shared 2001 database lives under
`C:\Users\User\AppData\Local\Temp\opencode\bn-2001\` (`Pebble-2001.bndb` - copy it
before use, never commit it). A Ghidra database for build 2001 also exists at
`_re/ghidra_proj` (gitignored, program `Pebble-2001.exe`) as the independent second
decompiler - query it headlessly with `_re/ghidra.py` (see
`docs/tooling/RETOOLS.md`). angr/Oxidizer is the third option (below).

- Install: `C:\Users\User\AppData\Local\Programs\Vector35\BinaryNinja`
- License: `%APPDATA%\Binary Ninja\license.dat` (self-signed, product `Binary Ninja Personal`)
- Crack state: `binaryninjacore.dll` has the license pubkey replaced; original is
  `binaryninjacore.dll.bak`; `version.dll` proxy forces `BNIsLicenseValidated`. Keys:
  `C:\BinaryNinja\keys\rsa_private.pem` / `rsa_public.pem` — **do not delete**.
- After a BN update: re-run
  `BinaryNinjaCrack\keygen\keygen.py <install>\binaryninjacore.dll --work-dir C:\BinaryNinja\keys`
  and re-copy `BinaryNinjaCrack\version-dll-hijack\version.dll` into the install dir.
  `license.dat` stays valid. `BinaryNinjaCrack/` itself is gitignored.

### Headless only — never drive the GUI by mouse

Use the bundled interpreter (`plugins\python\python.exe`), not system Python. The
bindings refuse to work until the license is initialized in-process; `_re/bnlib.py`
does that (calls `BNInitUI` with the version-specific magic) — always import it instead
of re-implementing the bootstrap.

### Use the bn plugin tools (preferred)

The global OpenCode plugin `~/.config/opencode/plugins/binaryninja` (loaded via `plugins` in
`~/.config/opencode/opencode.json`) exposes a `bn` namespace: `bn_open`, `bn_status`,
`bn_funcs`, `bn_hlil`, `bn_disasm`, `bn_xrefs`, `bn_strings`, `bn_dump`, `bn_stop`.
In Code Mode they are `tools.bn.*`. `bn_open` takes the binary path explicitly - there
is no repo-root `Pebble.exe` any more, so pass the 2001 exe (or a working copy) and
analysis takes ~40 s - open once, query many, `bn_stop` when done.

Raw fallbacks outside OpenCode (same HTTP server the plugin spawns):

```powershell
& "$env:LOCALAPPDATA\Programs\Vector35\BinaryNinja\plugins\python\python.exe" .\_re\bn_server.py .\Pebble.exe --port 8099
curl "http://127.0.0.1:8099/funcs?q=gpu"
curl "http://127.0.0.1:8099/hlil?addr=0x140ab7de0"
curl "http://127.0.0.1:8099/xrefs?addr=0x140b0e270"
curl "http://127.0.0.1:8099/strings?q=PEBBLE_GPU"
curl "http://127.0.0.1:8099/dump?out=_re/decompiled&addr=0x140ab7de0"
```

One-shot CLI for a single query (pays full analysis each run):

```powershell
... _re\bn.py hlil .\Pebble.exe 0x140001020
... _re\bn.py dump .\Pebble.exe _re\decompiled 0x140ab7de0
```

Rules:

- Decompiled output goes to `_re/decompiled/<name>__<addr>.c` (the historical
  Ghidra dump naming), one function per file. The tree is derived data and is
  not checked in: it is regenerated for each client build (see
  `docs/tooling/UPDATING.md`).
- Per-module Rust pseudocode under `_re/decompiled/rust/` mirrors the real
  source tree (`src/dims/cache.rs.c`, third-party under `vendor/`);
  `module_filename` in `_re/rust_decompile_modules.py` owns the mapping and its
  `plan` / `check` subcommands verify it without Binary Ninja.
- Addresses in notes/findings use `module!RVA` or the image-base VA already used by
  `_re/FINDINGS.md` — keep that convention.
- Never commit `Pebble.exe`, `.bndb` files, or anything under `BinaryNinjaCrack/`.
- A new client build invalidates every clientside pin. Follow
  `docs/tooling/UPDATING.md` (drift tool, cave rules, source map, protocol diff,
  verification ladder) instead of editing addresses ad hoc.
- Cross references and static callers: `python -m _re.xrefs_rip <exe> <va> [...]`
  (`call`/`jmp` sites with their `.pdata` function, `rip` operands, `ptr64`/`rva32` data
  references; about 3 s and 600 MB for the client). Never disassemble a whole section
  with a capstone `disasm` generator: with `detail = True` it retains every instruction
  (18.9 GB private per scan on 2026-12-21, twice) and starves every other process on the
  machine. Indirect calls still need Binary Ninja or Ghidra `xrefs`.
- If the server reports `License is not valid`, run `_re\bn.py status`; a `BNInitUI -> 0`
  means the DLL was replaced by an update - re-apply the crack (see above).

### Ghidra (second decompiler, build 2001)

`_re/ghidra_proj` (gitignored) holds the headless Ghidra 12.2 database for build 2001:
project `Pebble-2001`, program `Pebble-2001.exe`, imported from the 2001 `Pebble.exe`
(SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) with full
auto-analysis. Use it when Binary Ninja has no database for the build, or as an
independent cross-check (Binary Ninja stays primary when its database is warm). Query it
without the GUI (one analyzeHeadless run per query, `-noanalysis`, project reused):

```powershell
python _re\ghidra.py decompile 0x140462620   # -> _re/decompiled/2001/<name>__<addr>.c
python _re\ghidra.py xrefs 0x1400793BA
python _re\ghidra.py xrefs-str "text"
python _re\ghidra.py funcs-like "command"
```

Concurrent calls serialise on a lock file inside the project; never run two Ghidra
analyses at once. Details, rebuild command and the helper scripts
(`_re/scripts/*.java`) are in `docs/tooling/RETOOLS.md`.

**2301 has no Binary Ninja or Ghidra database yet** (2026-12-23): `bn_open` the 2301 exe
(analysis takes about a minute), use the `_re\bn.py` one-shots, or answer a
struct-offset question between two builds with `python -m _re.offset_drift OLD.exe
NEW.exe` (24,370 aligned function pairs, `docs/builds/2301/offsets.md`). The 2301
Rust source maps are `_re/rust_source_map_2301.json` / `_re/rust_module_map_2301.json`.

### Tarnish (third decompiler, Rust-aware)

Installed outside the repo under `tools\tarnish\`; `python _re\tarnish.py
info|funcs|decompile|traits --build 2103|2001` wraps it (`PEBBLE_TARNISH` overrides the
path, decompiles land in `_re/decompiled/<build>/tarnish/`). Every call reloads the
whole exe (~4-14 s), so batch with `funcs -f`. It has no library signatures for our
rustc commit and `traits` needs PDB type info, so use it for a third decompilation of
one function, not for sweeps. Details: `docs/tooling/RETOOLS.md` section 13.

### Native Rust mods (compiled stubs)

New stub logic is written in Rust, not hand-assembled, once a mod's port lands:
`mods/native/pebble_native` (cdylib, `--native-mods`) replaces an assembly hook
with reviewed Rust, keeps the assembly mod as the oracle, and is differentially
checked (`_re/native_check.py`). Every native mod owns its files - one Rust
module, one `manifest/<mod>.json` (or `native/manifest.json`), one
`native_check` file - so parallel port agents never share a file; `build.rs`
discovers extra native mods through the same roots as the Python-mod loader.
Server-owned native mods (Hub hooks, anything owned by a znw_pb-server mod)
live in znw_pb-server under `mods/<name>/native/`; pebble-re's crate keeps only
the infrastructure and generic mods. See `docs/tooling/NATIVE_MODS.md`.
- Before decompiling unknown code, label functions from `_re/rust_source_map.json`
  (`_re/bn_name_from_map.py`, see `docs/tooling/RUST_SOURCE_MAP.md`): panic `Location`
  statics give exact `src/<module>.rs:line` names, e.g. `src_loadbar_rs_246`.

### angr / Oxidizer (secondary tool, not a debugger)

angr (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv`, Python 3.14, angr
10.0.9 incl. the Oxidizer Rust decompiler) is for static/symbolic questions BN answers
slowly: reachability, input constraints, and a second decompiler to cross-check HLIL.
Use `_re/angr_tool.py` (`decompile`/`rust-decompile`/`cfg`/`xrefs-to`/`symexec`;
region-limited, timeout + peak-RSS reporting). Prefer angr/Oxidizer for Rust
decompilation where practical; BN for interactive navigation, jump tables and speed on
warm databases. On this PE Oxidizer cannot identify the rustc version (real 1.100.1;
its DB stops at 1.93.0), so treat Rust types as hints. For live state keep
x64dbg/WinDbg, Frida or Cheat Engine. Details: `docs/tooling/RETOOLS.md`. Never run a
whole-program CFGFast.
