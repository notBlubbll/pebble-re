# angr as a secondary RE tool (1602 Pebble client)

angr is a **static/symbolic** binary analysis framework, not a live debugger. In this
project it complements Binary Ninja (see `AGENTS.md`): BN stays the primary tool for
reading/decompiling Rust; angr is for *questions about reachability and input
constraints* and as a second, independent decompiler to cross-check BN's HLIL.

Helper: `_re/angr_tool.py` (targeted, region-limited analyses only).

## 1. Setup (installed 2026-12-19)

Dedicated venv **outside both repos**:

```
C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv
python 3.14.2   angr 10.0.9   installed venv size 435 MB
```

Facts checked on 2026-12-19: latest angr is **10.0.9** (2026-12-16), `requires_python
>=3.12`, classifiers 3.12/3.13/3.14, Windows wheel
`angr-10.0.9-cp312-abi3-win_amd64.whl`; deps include z3-solver 5.5.0.0, pyvex 10.0.9,
pypcode 4.1.0, cle 10.0.9. (`docs.angr.io` still says "Python 3.10+"; the PyPI
metadata and wheels are authoritative.) Sources: <https://pypi.org/project/angr/>,
<https://docs.angr.io/en/latest/getting-started/installing.html>,
<https://github.com/angr/angr>.

Exact creation commands:

```powershell
New-Item -ItemType Directory -Force C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools | Out-Null
py -3.14 -m venv C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv
& C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv\Scripts\python.exe -m pip install --upgrade pip
& C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv\Scripts\python.exe -m pip install angr
# check:
& C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\angr-venv\Scripts\python.exe -c "import angr,sys; print(sys.version, angr.__version__)"
```

The venv is not in either repo and must never be committed.

## 2. What angr is good for here

- **Reachability / input constraints**: "which input reaches this panic?",
  "does X depend on Y?", "what is the minimum Z that keeps this range non-empty?" -
  the `symexec` subcommand.
- **A second decompiler**: `decompile` gives an independent rendering to compare
  with BN HLIL (agreement raises confidence, disagreement flags a spot to re-read).
- **Concolic/emulation of one small routine** with concrete bytes plus a few
  symbolic registers.
- **Fast static xref discovery** without a CFG (`xrefs-to`), e.g. memory operands
  with displacement `0x14df9`.

## 2b. Oxidizer (Rust decompiler) - shipped in angr 10.0.9

Oxidizer (SEFCOM, IEEE S&P 2026) is merged into angr master (PR #6283) and is
present in our 10.0.9 wheel: `angr/rust/` (analyses: `RustcVersionIdentification`,
`RustSymbolRecovery`, `TypeDBLoader`, `RustTypeHintsAnalysis`, `StructBuilder`,
`FlirtSigPropagation`, `CleanupFunctionIdentification`), `angr/analyses/
decompiler/structured_codegen/rust.py` (`RustStructuredCodeGenerator`), and the
native `angr/rustylib.pyd`. It is selected with `Decompiler(..., flavor=
Flavors.RUST_FLAVOR)` (`angr.enums`); angr's CLI exposes the whole pipeline as
`python -m angr --rust`. The pipeline is exactly `demo.py`: CFG ->
CompleteCallingConventions -> RustSymbolRecovery -> TypeDBLoader -> Decompiler.

`_re/angr_tool.py rust-decompile` runs it on a region:
`... rust-decompile --addr 0x14171f4e0 --region 0x2000 [--rustc-version 1.93.0]`.
Options `--no-symbol-recovery` / `--no-type-db` skip stages for triage.

### Windows PE (MSVC) support verdict

It runs on our PE and produces Rust pseudocode, but the *Rust metadata* pipeline is
effectively Linux-only:

- FLIRT signature cache: only `x86_64/linux/rust` exists (angr's
  `get_default_sig_dir()` defaults to platform `linux`); `RustSymbolRecovery`
  matched **0 std functions** on our binary.
- Rustc version detection therefore has no signal: it reported **1.93.0**, the
  newest version it has signatures for. The binary's real toolchain is
  **Rust 1.100.1 (2026-11-25)**, read from the sole `/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/`
  path hash (corroborated by web sources quoting that commit; 482 path strings,
  1 unique hash).
- The type DB (`angr_data/rust/type_db`) covers 1.39.0-1.93.0 only, so TypeDBLoader
  loads 1.93.0 types for a 1.100.1 binary: treat recovered std types as approximate.
- Calling conventions: the Rust ABI analyses ran, but MSVC x64 differs from the
  Linux evidence they were built on; prototypes are hints, not truth.

Verdict: usable as a Rust-flavoured *view*, not as a trustworthy Rust decompiler
for this build. Do not quote its `rustc_version`; verify with the `/rustc/` hash.

### Cost (function-scoped, measured under load)

Region CFG 0x2000 bytes: 17-25 s; RustSymbolRecovery 7.1 s; TypeDBLoader 9.2-10.3 s;
Rust codegen 2.7 s (selector) / 8.4 s (47-block parser). Total **48-58 s per
function, ~400-450 MB peak RSS**. A whole-program CFGFast was not attempted (30 min
box): the regions already cost tens of seconds for 8 KB, BN's own full analysis took
910.9 s, and angr's CFG cost grows with function count - it is hours, not minutes.
Function-scoped runs are the only practical mode.

### Quality vs BN HLIL

| function | Oxidizer | BN HLIL | verdict |
|---|---|---|---|
| selector `0x14171f4e0` | 67 lines; `sub_14224a2a0(&v2, "PEBBLE_LAYOUT")`, `a2` as arg3, `a0[1486].field_5944 = 33` (recovered offset 0x1738), but magic constants (7234308641521824883 instead of `"streamed"`), `_INSERT` noise | 36 lines; compact, shows arg3 and the `"normal"`/`"streamed"` decision | BN more readable; Oxidizer better types |
| parser `0x140a48014` | 158 lines; shows `if v21 == 0xff { v21 = 0; }` (matches absent -> 0), huge arg list | no function at that address | Oxidizer wins by default |
| builder `0x14171bf00` | 32 lines; ends `goto (g_142680d6c[v14] + ...) as i64;` - jump table unresolved | reconstructs `switch (jump_table_142680d6c[...])` with cases | BN decisively better |

### Decision rule

Prefer angr/Oxidizer for Rust decompilation when it is practical: a one-off
function-level dump, a cold machine (no BN database), or when you want type/field
and prototype hints on a function BN calls "no function". Prefer BN for interactive
navigation, jump tables and indirect dispatch, and any work on a warm database.
Never trust Oxidizer's version/type recovery on this binary - pass
`--rustc-version` only as a hint and cross-check with BN.

## 3. What it is not

- **Not a live debugger.** Use x64dbg/WinDbg, Frida or Cheat Engine MCP for runtime
  state, breakpoints, memory dumps. angr has no real process.
- **Not a whole-program decompiler for a 45 MB Rust binary.** Full CFGFast is hours
  of CPU/RAM; the helper always works on a region.
- **Rust awareness is partial.** Oxidizer (section 2b) adds Rust types/macros on top
  of angr, but on this Windows PE it cannot identify the rustc version and its type
  DB stops at 1.93.0 (we are on 1.100.1). Plain C codegen has no Rust typeinfo at
  all. Panic paths and `Result`/`Option` chains still explode the state space unless
  pruned (`--avoid`, bounded `--max-steps`).
- Not a PE silver bullet: imports are not loaded (`auto_load_libs=False`), WinAPI
  calls return unconstrained values.

## 4. Recipes

Run from the repo root with the target PE (default: the 1602 build at
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe`,
SHA-256 pinned in the tool; `--allow-mismatch` for another build).

```
# decompile one function (region CFG around it, then angr's Decompiler)
angr-venv\Scripts\python.exe _re\angr_tool.py decompile --addr 0x14171f4e0 --region 0x2000

# region CFG only
... cfg --start 0x140643960 --size 0x800

# xrefs to a VA, or memory operands with a given displacement
... xrefs-to --addr 0x14171f4e0
... xrefs-to --disp 0x14df9

# symbolic execution skeleton: symbolic register(s)/memory, find address, dump model
... symexec --start 0x140a48014 --target 0x140a4844a --symbolic-reg rcx --max-steps 2000 --timeout 600
```

Every run prints wall time and peak RSS, runs in a child process with a hard
`--timeout` (default 180 s), and exits 2 with a clear message on a hash mismatch or
unsupported image base (documented VAs assume `0x140000000`).

## 5. Measured on Pebble.exe (1602 build, this machine, under heavy parallel load)

| tool | function | time | result |
|---|---|---|---|
| angr `decompile` | `0x14171f4e0` selector | 21.1 s total (load 1.8, CFG 10.9, decompile 0.8) | 81 lines; env lookup inlined and hard to read, but the `"streamed"` compare is recovered |
| angr `decompile` | `0x140a48014` parser | 27.5 s (load 2.0, CFG 14.4, decompile 1.3) | 183 lines; decompiled, but a 39-argument signature and "unknown calling convention" warnings |
| angr `decompile` | `0x14171bf00` builder | 22.6 s (load 2.8, CFG 13.8, decompile 0.2) | only 2 blocks found - the jump table is not followed; 38 lines of uninitialised-variable noise, **unusable** |
| BN HLIL | `0x14171f4e0` selector | 3.13 s after analysis | 36 lines / 814 chars; compact and readable, `arg3`, `"streamed"`, `"normal"` all visible |
| BN HLIL | `0x140a48014` parser | - | **no function at that address** - BN cannot decompile it |
| BN HLIL | `0x14171bf00` builder | (committed dump, not re-timed) | reconstructs `switch (jump_table_142680d6c[...])` with cases - far better than angr |
| BN cold open | whole binary | **910.9 s** (analysis) | vs ~20 s per angr function: angr is cheaper for one-off targeted questions, BN wins once warm |
| angr `xrefs-to --disp 0x14df9` | full .text scan | **timed out at 240 s**, peak RSS **10.5 GB** | raw disp32 scan found 12 occurrences; full detailed decode is too slow - the tool now has a fast raw-scan + window-decode path |

Honest Rust comparison: BN HLIL is clearly better for reading Rust control flow
(jump tables, inlined `std`), which is what matters for most work here. angr's
decompiler is usable on straight-line code and can succeed where BN has no function
boundary, but it mishandles jump-table dispatch and Rust calling conventions. Use
angr as a cross-check and for symbolic questions, not as the primary reader.

## 6. Validation of documented functions

Targets and documented semantics (`docs/src/world/WORLD_SIZE.md`; `.opencode-findings/world-size.md`
in the main tree):

1. `0x14171f4e0` layout selector - reads `PEBBLE_LAYOUT`, third argument `arg3`:
   `arg3=0` -> mode 3 (S=156) unless `PEBBLE_LAYOUT=normal` -> mode 0 (S=78);
   `arg3!=0` -> mode 1 (S=24) unless `PEBBLE_LAYOUT=streamed` -> mode 3.
   *Result*: BN HLIL shows exactly `arg3 == 0` + `"normal"`/`"streamed"` compares
   (`0x14171f4e0` dump). angr shows the same string compares but a much less
   readable inlined env path. Agreement on the decision structure, BN far more legible.
2. `0x140a48014` `home_size` parser - slot initialised to `0xff`; absent becomes 0
   (`0x140a4841a`..`0x140a4844a`).    *Result*: angr decompiles it (47 blocks) and
   shows the `0xff` handling and the Joined struct writes; Oxidizer additionally
   renders `if v21 == 0xff { v21 = 0; }`, matching the documented absent -> 0 rule.
   BN has no function there. Still "consistent, not independently proven" (the exact
   `cmove` is not shown).
3. `0x14171bf00` layout builder - jump-table dispatch to S immediates 78/24/156/156.
   *Result*: BN reconstructs the switch (committed dump); angr does not follow the
   jump table at all (2 blocks). BN wins decisively.

## 7. Open symbolic question: HomeSize -> `Client+0x14df9`

Does the `joined` handler chain ever store a `home_size`-dependent value into
`Client+0x14df9` (the unproven link to the layout selector's `arg3`)?

Anchors: `joined` field-5 tagger `0x140643960` (`0x1406439f6`), parser
`0x140a48014`, reads of `Client+0x14df9` at `0x1402afb51`/`0x1402afbf9`, and
`[rsi+0x1c]` at `0x1405fc43e`.

**Status: not resolved.** Method attempted: a static disp32 scan of `.text` for
`0x14df9` (12 occurrences) plus a planned bounded `symexec` from the handler with a
symbolic `home_size` and a write watch. The detailed xref scan did not finish in the
time box (240 s, 10.5 GB peak RSS), and the handler chain cannot be symbolically
executed without a valid client state/environment (angr would need concrete serde
inputs and a `Client` object; a symbolic setup explodes on Rust's indirect calls and
panic paths). What remains proven is only the negative static evidence: no direct
`.text` store to disp `0x14df9` has been found, so a write could only be a bulk copy
or a neighbouring field - unresolved. Re-run `xrefs-to --disp 0x14df9` (fast path)
when more evidence is needed.

## 8. Pitfalls

- **PE loading**: `auto_load_libs=False`; the 45 MB image loads in ~2 s but every
  VEX lift is on demand. Never call `CFGFast()` without `regions`/`function_starts`.
- **ASLR base**: cle maps the PE at its preferred base `0x140000000`; the helper
  checks this and translates by the delta if mapped elsewhere. Never paste a runtime
  module base from a debugger into these commands.
- **Exceptions/unwinding**: Rust `panic!` goes through `std` unwinding, which angr
  does not model. Prune with `--avoid` or accept deadended paths.
- **Panic paths** create many deadends; bound `--max-steps` and use `--target`.
- **Missing Rust typeinfo**: no struct layouts; symbolic reads of `Client` fields
  need the offset, not a type name.
- **Symbolic memory** is expensive: prefer symbolic registers or a small concrete
  buffer over storing at a symbolic address.
- **z3 timeouts** are not enforced by angr itself; the helper's process watchdog is
  the only hard limit.
- Output is only as good as the region: on "no output", widen `--region` or start at
  the function entry. Region CFG still discovers ~70-90 neighbouring functions in
  0x2000 bytes, so keep regions small.

## 9. Rust source map (`_re/rust_panic_map.py`)

Companion to angr for Rust: the binary embeds a `core::panic::Location` static per
panic site, so source file/line/col and crate versions can be recovered exactly
without any decompiler. `docs/tooling/RUST_SOURCE_MAP.md` documents the method and stats;
the short version:

```powershell
python _re\rust_panic_map.py            # -> _re/rust_source_map.json + .md (~3.5 min)
python _re\rust_panic_map.py --no-refs   # Location statics only (seconds)
```

`angr_tool.py xrefs-to --addr <Location static>` is the independent cross-check of
the reference pass (angr is good at that scan; it is not a Rust source recovery
tool). For Binary Ninja, `_re/bn_name_from_map.py` applies the JSON names and
per-function comments to an open database (see `AGENTS.md`).

The map is extended to unlabelled functions by address runs and dumped to
per-module HLIL under `_re/decompiled/rust/` (mirroring the source tree;
regenerated per build, not checked in - see
[`UPDATING.md`](UPDATING.md)) - see
[`RUST_MODULES.md`](RUST_MODULES.md) for the tooling and output index.

## 10. Native Rust mods (compiled stubs)

The logic-bearing clientside stubs can be re-implemented as compiled Rust and
injected as a DLL instead of hand-assembled into PE caves: see
[`NATIVE_MODS.md`](NATIVE_MODS.md). This does not replace Binary Ninja/angr for
understanding the client - it is where a finished RE result goes once the
behaviour is known. Each native mod now owns its manifest (`manifest/<mod>.json`
in pebble-re, `native/manifest.json` in znw_pb-server), its check file
(`_re/native_checks/<mod>.py` or `<mod>/native/native_check.py`) and, for
server-owned mods, its whole Rust source in znw_pb-server; `build.rs` discovers
extra native mods through the same roots as the Python-mod loader
(`PEBBLE_EXTRA_MODS` > sibling checkout > submodule). The native mod contract
(the frozen public API) is exercised by `mods/native/pebble_native/tests/
contract.rs`. Prefer a native Rust port for new stub logic instead of a new
hand-assembled stub.

## 11. Ghidra headless databases (builds 2001 and 2103)

**Superseded for new work on 2026-12-26**: the user asked that Zword
(https://zword.to) replace Ghidra as the second decompiler; see the "Zword" section of
`AGENTS.md`. This section stays for the two databases that already exist.

Ghidra 12.2 was the independent second decompiler when Binary Ninja has no database
for a build. The BN pack never produced a savable database for build 2001, so
`_re/ghidra_proj` (gitignored) holds a full headless Ghidra database instead; a
second project, `_re/ghidra_proj_2103`, holds build 2103 (see below). One
project per build, one `analyzeHeadless` process at a time.

### 2001

- project `Pebble-2001`, program `Pebble-2001.exe`
- imported from `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe`
  (SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`; a
  byte-identical copy named `Pebble-2001.exe` was imported so the program carries
  the build name)
- PE x86-64 (`x86:LE:64:default`), full auto-analysis, 6 GB heap
  (`GHIDRA_HEADLESS_MAXMEM=6G`), `-max-cpu 4`
- analysis took **3842 s (~64 min)** on this machine; the project is ~542 MB.
  Dominated by `Decompiler Switch Analysis - One Time` (1105 s), `Stack` (652 s),
  `x86 Constant Reference Analyzer` (535 s), `Function ID` (282 s) and
  `Scalar Operand References` (268 s). `Decompiler Parameter ID` did not run (not a
  default analyzer; `SetAnalysisOptions.java` also forces it off).
- gitignored: `_re/ghidra_proj/`, dumps under `_re/decompiled/2001/`

Rebuild (delete the old project first; run exactly one analysis at a time):

```powershell
$env:GHIDRA_HEADLESS_MAXMEM = '6G'
& "$env:USERPROFILE\scoop\apps\ghidra\current\support\analyzeHeadless.bat" `
    _re\ghidra_proj Pebble-2001 `
    -import C:\Users\User\AppData\Local\Temp\opencode\ghidra-2001\Pebble-2001.exe `
    -scriptPath _re\scripts -preScript SetAnalysisOptions.java `
    -analysisTimeoutPerFile 7200 -max-cpu 4
```

`SetAnalysisOptions.java` is optional: it prints every analysis option and sets
`Decompiler Parameter ID = false` / `Aggressive Instruction Finder = true`.

### 2103

- project `Pebble-2103`, program `Pebble-2103.exe`, in `_re/ghidra_proj_2103`
  (gitignored)
- imported from `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`
  (SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`; a
  byte-identical copy named `Pebble-2103.exe` was imported)
- x86:LE:64:default:windows, full auto-analysis, 6 GB heap. A first run with the
  default heap (2 GB) died with `OutOfMemoryError` in `X86Analyzer` after ~90
  minutes and saved nothing - always set `GHIDRA_HEADLESS_MAXMEM=6G`.
- import + analysis took **7,334 s (~2h02m)**; the analysis phase (7,199 s) hit
  the 7,200 s per-file timeout, so the tail of the analyzer list was skipped.
  The database still answers `decompile`/`xrefs` queries (`entry` at
  `0x140001420`, dispatcher `0x1404000B0`); rerun with `-process Pebble-2103.exe`
  if a specific late analyzer is needed. Dominated by `WindowsResourceReference`
  (3,827 s) and `Decompiler Switch Analysis` (1,005 s).
- gitignored: `_re/ghidra_proj_2103/`, dumps under `_re/decompiled/2103/`

Rebuild:

```powershell
$env:GHIDRA_HEADLESS_MAXMEM = '6G'
& "$env:USERPROFILE\scoop\apps\ghidra\current\support\analyzeHeadless.bat" `
    _re\ghidra_proj_2103 Pebble-2103 `
    -import C:\Users\User\AppData\Local\Temp\opencode\ghidra-2103\Pebble-2103.exe `
    -scriptPath _re\scripts -preScript SetAnalysisOptions.java `
    -analysisTimeoutPerFile 7200 -max-cpu 4
```

### Query tool: `_re/ghidra.py`

One `analyzeHeadless` invocation per query against the existing project
(`-process <program> -noanalysis -readOnly`), so a query costs a JVM start
(~24 s measured) and never re-analyzes. Calls serialise on a lock file inside the
project (a local Ghidra project can only be opened by one process).

```powershell
python _re\ghidra.py decompile 0x140462620      # -> _re/decompiled/2001/<name>__<addr>.c
python _re\ghidra.py decompile 0x1403F6350 --out _re\decompiled\2001\dispatcher.c
python _re\ghidra.py xrefs 0x1403F6350
python _re\ghidra.py xrefs-str "Test inventory cleared."
python _re\ghidra.py funcs-like "FUN_1403F"
python _re\ghidra.py --build 2103 decompile 0x140079310   # -> _re/decompiled/2103/
python _re\ghidra.py --build 2103 xrefs 0x1404000B0
```

- `decompile <addr>` resolves the function CONTAINING the address, so an address
  inside a function works (`0x1400793BA` -> `FUN_140079310`). Output defaults to
  `<project dir>/../decompiled/2001/<sanitized name>__<entry hex>.c`.
- `--build {2001,2103}` selects the project, program and default decompile
  directory (`decompile` defaults to `<project dir>/../decompiled/<build>`).
- `--project-dir` (or `PEBBLE_GHIDRA_PROJECT`) overrides the project location when
  running from a worktree; `PEBBLE_GHIDRA_TIMEOUT` (900 s) and
  `PEBBLE_GHIDRA_LOCK_TIMEOUT` (1800 s) tune the timeouts.
- The Ghidra-side helper scripts live in `_re/scripts/`: `ExportDecomp.java`,
  `Xrefs.java`, `XrefsStr.java`, `FuncsLike.java` (plus `SetAnalysisOptions.java`).
  Ghidra caches the compiled classes, so only the first run pays compilation.
- One program per build: `--build 2001` (default) or `--build 2103` selects the
  client. Binary Ninja stays primary for 1602 (and for interactive navigation
  generally). Rust functions have no symbols, so they are `FUN_<addr>` in Ghidra
  - identify them by callers (`xrefs`) or by cross-checking a BN/module-map dump.

## 12. Bounded cross references: `_re/xrefs_rip.py`

```powershell
python -m _re.xrefs_rip C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe 0x140079310 0x142E56623
python -m _re.xrefs_rip <exe> 0x1403F6350 --json
```

Per target it prints `call`/`jmp` (direct branches to it, each with the `.pdata`
function containing the site), `rip` (RIP-relative operands resolving to it) and
`ptr64`/`rva32` (pointers to it in data sections). Only the 4-byte displacement fields
are scanned and every candidate is decoded from its function start and kept only when
the instruction really refers to the target, so a run takes about 3 s and 600 MB of
peak commit for the 52 MB client.

Use it instead of hand-written capstone sweeps. `Cs.disasm` with `detail = True` over a
whole `.text` in one generator keeps every instruction object alive: two such scans
reached 18.9 GB private on 2026-12-21 and nearly exhausted the pagefile under the other
agents and the running game clients. Indirect calls (vtables, runtime function pointers)
are not visible to it - Binary Ninja or Ghidra `xrefs` remain the richer source.
Tests: `python -m _re.test_xrefs_rip`.

Crash triage without symbols: `python -m _re.dump_peek <crash-dump> [image]` prints the
exception code and address, the registers as `module+0xrva` (with RVAs inside the client
image) and the stack values that point into the client (candidate return addresses, newest
first). Crash dumps land in `%LOCALAPPDATA%\CrashDumps\Pebble.exe.<pid>.dmp`. A DEP execute
violation at a `0x14...` address in a process loaded elsewhere is a preferred-base absolute
pointer in a patch: the launcher writes such values as plain data and the loader never
relocates them.

## 13. Tarnish (Rust-aware decompiler)

[Tarnish](https://github.com/RMS-Studios/Tarnish) is a Rust/Go-aware decompiler built on
Ghidra's decompiler engine (`engine/` and `specs/` in the distribution are Ghidra
decompiler specs). It is the third opinion next to Binary Ninja (primary) and Ghidra:
it rewrites Rust idioms (panic sites with `loc!`/`panic!`, Option returns from call-site
pair returns, `alloc`/`dealloc`, trait-object calls) and annotates every function with the
`src/<module>.rs:line` of its panic `Location` statics.

Installed outside the repo at
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\tarnish\Tarnish-98d14a9-windows-x64`
(release `build-98d14a9`, commit `98d14a9`, 2026-12-01). The zip contains only
`tarnish.exe` (CLI), `tarnish-gui.exe` (desktop app), `Tarnish.cmd`, Ghidra decompiler
specs under `engine/` and `specs/`, `build.json`, `README.md`, `LICENSE`, `NOTICE`.
Override the location with `PEBBLE_TARNISH` (exe or directory).

### Wrapper: `_re/tarnish.py`

```powershell
python _re\tarnish.py info --build 2103
python _re\tarnish.py funcs --build 2103 --all -f "src/commands.rs"
python _re\tarnish.py decompile --build 2103 0x1400788f0
python _re\tarnish.py decompile --build 2001 0x140079310 --out _re\decompiled\2001\tarnish\chat_submit.c
python _re\tarnish.py traits --build 2001 -f Iterator
```

- `--build` defaults to 2103 (the current port target); exe paths are
  `PEBBLE_2001_EXE` / `PEBBLE_2103_EXE`, defaulting to the extracted builds under
  `%TEMP%\opencode\Pebble-<build>\Pebble\Pebble.exe`.
- `decompile` writes `_re/decompiled/<build>/tarnish/<name>__<addr>.c` (same
  `name__addr` convention as the Ghidra dumps; `--out`/`--out-dir` override) and
  prints the path; `info`/`funcs`/`traits` print to stdout.
- Every call sets `TARNISH_NO_UPDATE_CHECK=1` (this machine's hosts file redirects
  github.com, and Tarnish would otherwise check for updates every 5 s).
- Tests: `python _re\test_tarnish.py` (integration tests skip without the exe/install;
  the decompile one needs `PEBBLE_TARNISH_INTEGRATION=1`).

### Cost

Every subcommand is a fresh `tarnish.exe` process that reloads and analyses the whole
~55 MB binary; there is no project file or server to reuse. Measured on this machine
(8 GB free RAM): ~3.3-3.6 s `info`, ~4.1 s `funcs`, ~6.5 s `funcs --all`, 4.5-13.6 s for
one `decompile` (function size dependent), ~4 s `traits` before it errors. Batch with
`funcs -f` to locate candidates instead of decompiling in a loop.

### Measured on our builds

- build 2001: 55,606 functions, 8,263 with a name/source annotation, 12,853 panic
  locations (11,649 in program source), no PDB.
- build 2103: 56,073 functions, 12,974 panic locations.
- rustc commit detected: `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` (rustc 1.100.1,
  the same commit `_re/rust_panic_map.py` fixtures use) - the shipped library
  signature set has **no signatures for it**, so std functions stay unnamed
  (`tarnish: no signatures for rustc 20ddd01716`). `sigs add` can only learn from a
  binary with a PDB built by the same rustc, which we do not have.
- `traits` needs PDB type info and fails on our stripped exe (`error: no PDB type
  info for this file`).
- Function naming is `sub_<addr>` plus `[src/<module>.rs:line, ...]` from panic
  `Location` statics - the same underlying data as `_re/rust_source_map.json`, but
  per-function and aggregated by Tarnish itself.
- `info` prints the whole embedded source-file list (~11 KB); redirect it.

Known build-2103 addresses: chat-submit `0x1400788f0` (2001: `0x140079310`),
command dispatcher `0x1404000b0` (2001: `0x1403F6350`).

### Side by side (2001, same functions)

For the local chat printer `0x1403243D0`: Tarnish 130 lines / 4.5 s, Ghidra 139 lines /
23 s, Binary Ninja HLIL 112 lines but ~15 min for the cold analysis (`905 s` before the
first query; warm queries are instant), angr/Oxidizer 170 lines / 49 s / 459 MB. On the
chat-submit `0x140079310` and dispatcher `0x1403F6350` Tarnish is 1376/1925 lines vs
Ghidra 1485/2173 and BN HLIL 1074/1059. Tarnish is the fastest to a structured result
and the only one that annotates panic sites inline (`loc!("src/commands.rs:90:139")`,
matching the columns in `_re/rust_source_map.json`); Ghidra still reconstructs string
data symbols better, BN HLIL is flatter/register-named, and Oxidizer emits real Rust
syntax with mostly unknown types (it assumes rustc 1.93.0, matching 0 std functions).


