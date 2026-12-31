# AGENTS.md — pebble-re

Working notes for agents in this repo. Project overview is in `README.md`, wire format in
`docs/protocol/PROTOCOL.md`, decompilation assessment in `_re/FINDINGS.md`.

## Current build

**2801 is THE build** (`2026122801`) since 2026-12-31, when its verification ladder
passed (`docs/builds/2801/verification.md`): SHA-256
`bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`, 64,183,808 bytes. A plain
launch takes the updater copy `%APPDATA%\Pebble\updates\2026122801\Pebble\Pebble.exe` (or the
working copy `%TEMP%\opencode\Pebble-2801\Pebble\Pebble.exe`); the launcher, `verify_ingame` and
every port target it by default (`DEFAULT_ID = "2801"`). **2301** (`2026122301`, SHA-256
`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`, 54,808,064 bytes, the installed
launcher copy `%LOCALAPPDATA%\Programs\Pebble\Pebble.exe`) is the previous build and stays fully
ported (`--build 2301`). 2103 (`2026122103`, SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`)
is the one before it, 2001 (`2026122001`, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`)
the one before that, and 1602 (`2026121602`,
SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`) is the one whose tables every mod module still carries as
its own constants: `--build 2301` / `--build 2103` / `--build 2001` / `--build 1602` still run the old
sets for tests (a non-default build with `--local` needs an explicit `--saves`). The 2001, 2103 and
2301 working copies under `%TEMP%\opencode\` are gone from this machine; identify those builds by
`--build` and pass the installed 2301 exe for 2301.

## Mod ownership

Mods that exist because of our server or Hub (markers, Hub rules, our feature set) live in
`znw_pb-server/mods/<name>/`, never in pebble-re, even though they are clientside mods.
pebble-re pins znw via the `mods/znw` git submodule; bump the gitlink when znw's mods change.

## Per-build mod tables

Every clientside mod is pinned to one exact build, and its pins are per-build
tables: the registry is `mods/clientside/src/builds.py` (SHA-256 -> build id,
the only identity), the cave map is `mods/clientside/src/caves.py`, and a mod
module's own constants are its 1602 table with other builds added as a
`BUILDS` dict of overrides. `DEFAULT_ID` is `2801` (`BASE_ID` stays `1602`). A
mod with no table for the target build is skipped
(`skipped <mod>: no table for build 2801`), never built from another build's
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
before use, never commit it). The independent second decompiler is **Zword** (section
below; it replaced Ghidra on 2026-12-26 at the user's request - do not start Ghidra for new
work). The old Ghidra database for build 2001 is still at `_re/ghidra_proj` (gitignored,
program `Pebble-2001.exe`) and is queried with `_re/ghidra.py` only when Zword cannot
answer (see `docs/tooling/RETOOLS.md`). angr/Oxidizer is the third option (below).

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
  machine. Indirect calls still need Binary Ninja, or Zword `callers` (below).
- Which functions touch a client-struct field: `python -m _re.field_funcs <exe>
  <hex-displacement> [...]` (every `[base+disp32]` use of that displacement, grouped by
  its `.pdata` function; `--uses N` lines per function). It needs no database and is
  how the 2301 test-realm state machine (`0xaf38..0xaf46`, `0x92d8`) and the death
  path (`0x19fb0`) were mapped on 2026-12-26.
- If the server reports `License is not valid`, run `_re\bn.py status`; a `BNInitUI -> 0`
  means the DLL was replaced by an update - re-apply the crack (see above).

### Zword (second decompiler; replaces Ghidra)

Zword (https://zword.to, official repo github.com/sai2fast/zword, Apache-2.0) decompiles a
function in seconds with no project or database and cites the instruction and bytes behind
every pseudocode line. It is the second decompiler for every build and the first tool for
the 2301 exe, which has no Binary Ninja database. The user asked on 2026-12-26 that it
replace Ghidra - do not run Ghidra for new work.

- Install: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe`
  (release v0.2.5; the zip's SHA-256 was verified against the release's `SHA256SUMS`).
  Not on PATH: call it by full path. Its docs are beside it (`docs\cli-reference.md`,
  `docs\agent-workflow.md`, `skills\zword\SKILL.md`). `zword-mcp.exe` sits next to it;
  its `setup` is not registered with OpenCode (the user has not been asked).
- Store: pass `--store "%TEMP%\opencode\zword\<build>"`. The first call imports and indexes
  the 2301 exe in about 5 s (52 MB). It needs free disk space: on a full disk it fails with
  "There is not enough space on the disk" (os error 112) - check that before blaming it.
- One function, with the instruction and bytes behind each line:
  `zword.exe decompile <exe> 0x1417aa3a0 --store <dir> --evidence` (JSON: `lines[].text`
  is the pseudocode, `lines[].source` the address and bytes, `partial_reasons` what is
  missing). `--text` prints pseudocode only (`--text` and `--evidence` cannot be combined);
  `--emit-c` prints C. Save what you cite under `_re/decompiled/zword/<build>/`.
- `--text` and `lines` stop at 966 lines; a longer function continues through its
  artifact: `decompile --evidence` gives `decompilation.artifact_id` and
  `line_count`, then `read-decompilation <id> <addr> <artifact> --store <dir> --offset N
  --limit 128` pages through the rest (`complete_text` is only a flag). `_re\zd.ps1 -Addr
  0x1401a2af0 -Name <file name>` does this in one go.
- A `status: partial` decompile can simply end mid-function: the death function
  0x140306950 lost the branch behind an obfuscated jump table (`jmp rax` through
  `0x1426d4770`). When that matters, disassemble the window instead:
  `python _re\disx_window.py <exe> <va> <byte-count>` (capstone, `detail` off).
- Callers of a function: `zword.exe callers <exe> 0x1407fbeb0 --store <dir>` (about 3 s).
  Which function an address is in: `zword.exe function-at <exe> 0x1417aa3ba --store <dir>`.
- Read `status` / `analysis_status` and `decompilation.confidence` before trusting a
  function: `partial` names what is unknown, the confidence counts inferred calls and alias
  assumptions. A stderr note that `C:\Users\User` can be changed by another account is only
  the store's location warning.
- Checked against known code on 2026-12-26: `0x1417aa3a0` came out with
  `sub_1407fbeb0(v1 + 0x20, 0xc, r8)` and the header constant `0xc00000007`, both correct.

Legacy: the Ghidra databases `_re/ghidra_proj` (build 2001) and
`_re/ghidra_proj_2103` were removed on 2026-12-31 to make room for the 2801
port (Zword is the primary decompiler since 2026-12-26). If Zword ever cannot
answer a question about an old build, regenerate one with
`analyzeHeadless` (`_re\ghidra.py` still has the `decompile` / `xrefs` /
`xrefs-str` / `funcs-like` queries); the recipe is `docs/tooling/RETOOLS.md`
section 11.

**2301 has no Binary Ninja database** (2026-12-23): use Zword (above; it needs no
database), `bn_open` the 2301 exe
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
