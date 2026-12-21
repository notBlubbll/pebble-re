# AGENTS.md — pebble-re

Working notes for agents in this repo. Project overview is in `README.md`, wire format in
`docs/protocol/PROTOCOL.md`, decompilation assessment in `_re/FINDINGS.md`.

## Mod ownership

Mods that exist because of our server or Hub (markers, Hub rules, our feature set) live in
`znw_pb-server/mods/<name>/`, never in pebble-re, even though they are clientside mods.
pebble-re pins znw via the `mods/znw` git submodule; bump the gitlink when znw's mods change.

## Binary Ninja (primary RE tool)

Binary Ninja Personal 5.3.9757 is installed locally and cracked. Use it for all x86-64
work on `Pebble.exe`; keep Ghidra only for the existing `_re/ghidra_proj` database and
for architectures BN Personal cannot load.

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
In Code Mode they are `tools.bn.*`. `bn_open` defaults to `Pebble.exe` in the project root
and analysis takes ~40 s on it — open once, query many, `bn_stop` when done.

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

- Decompiled output goes to `_re/decompiled/<name>__<addr>.c` (same naming as the
  existing Ghidra dumps), one function per file. The tree is derived data and is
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
- If the server reports `License is not valid`, run `_re\bn.py status`; a `BNInitUI -> 0`
  means the DLL was replaced by an update - re-apply the crack (see above).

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
