# Rust source map (1602 client)

What can be recovered of the Rust "source" from the stripped release binary - and
what cannot. Tooling: `_re/rust_panic_map.py`, tests `_re/test_rust_panic_map.py`,
BN helper `_re/bn_name_from_map.py`. Generated artifacts: `_re/rust_source_map.json`
(machine-readable) and `_re/rust_source_map.md` (tables).

## What "recovering Rust source" really means

No tool (angr, BN, Ghidra, IDA) reconstructs Rust **source code** from this binary:
it is a release build, fully stripped - no `_ZN`/`_R` symbols, no DWARF, no PDB
(`_re/FINDINGS.md`). What *is* embedded is the compiler's own metadata at every
panic site and for every source file used:

1. **`core::panic::Location` statics** - for each panic site rustc emits a 24-byte
   record `[file_ptr: u64][file_len: u64][line: u32][col: u32]` where `file_ptr`
   points at the source path in read-only data. That is an exact
   `file:line:col` label for the code that references it.
2. **Crate identity** - the same path strings carry `crate-version` directories
   (`.cargo/registry/src/index.crates.io-<hash>/serde-1.0.229/...`), so the
   third-party dependency set and versions are recoverable.
3. **Rust toolchain identity** - std paths are `/rustc/<commit>/library/...`,
   which pins the exact rustc commit.

This gives a **module map with function labels**, not source code: we know *which
function* belongs to *which source file/line*, not what it computes.

## Method

`_re/rust_panic_map.py` (pinned to SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`):

1. **Source strings** (task 1a): scan `.rdata`/`.data` for `.rs` path strings.
   Paths are stored packed back-to-back without NUL terminators, so a raw left
   expansion is only heuristic - the authoritative strings come from step 2.
2. **Location statics** (1b): scan every 8-byte slot of `.rdata`/`.data` for
   `[ptr][len]` where `ptr` points into `.rdata` and `rdata[ptr:ptr+len]` is a
   plausible Rust source path; then require `1 <= line < 100000`,
   `1 <= col < 1000`. Both pointer forms are accepted (image-base VA, the form
   this build uses, and image-base-relative RVA as a defensive fallback -
   the latter matched 0 records).
3. **Code references** (1c): capstone decode of each `.text` function body
   (bounds from `.pdata`, exact on x64 Windows), collecting `lea reg,[rip+disp]`
   (and any other rip-relative operand) whose target is a Location static. Also
   a raw 8-byte scan for absolute immediates. Function membership is a bisect
   over the `.pdata` entries.
4. **Emit** (1d): per-function `{va, end, name, locations}`, per-source-file
   counts, crate list, rustc commit.

A full run takes ~3.5 minutes (the capstone pass dominates); `--no-refs` takes
a few seconds.

## Stats (1602 build)

| metric | value |
|---|---:|
| `Location` statics | **12 246** |
| unique `file:line:col` panic sites | 10 626 |
| code references to Location statics | 25 026 |
| labelled functions | **6 665** of 49 595 `.pdata` functions |
| source files (all) | 1 029 |
| first-party source files | **314** |
| third-party crate source files | 592 |
| std source files | 123 |
| third-party crates with versions | **94** |
| rustc commit | `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` = **Rust 1.100.1** |

## Module map - top first-party files

Functions that reference at least one panic site in the file (a function can
count in several files through inlining); "sites" = distinct Location statics.

| source file | functions | sites |
|---|---:|---:|
| `src/world.rs` | 478 | 85 |
| `src/inventory.rs` | 78 | 22 |
| `src/blocks.rs` | 65 | 19 |
| `src/assets.rs` | 54 | 44 |
| `src/terrain.rs` | 48 | 75 |
| `src/mesher.rs` | 46 | 61 |
| `src/dungeon/layout.rs` | 44 | 235 |
| `src/world/streamed.rs` | 44 | 61 |
| `src/dungeon/mod.rs` | 40 | 73 |
| `src/models.rs` | 38 | 92 |
| `src/dungeon/build.rs` | 37 | 168 |
| `src/dims.rs` | 29 | 44 |
| `src/dims/streaming.rs` | 29 | 31 |
| `src/material_catalog.rs` | 29 | 26 |
| `src/game.rs` | 28 | 84 |

Full tables: `_re/rust_source_map.md` (regenerated) and `_re/rust_source_map.json`.

## Third-party crates (94, from panic paths only)

Crates with at least one embedded panic `Location`; the real dependency set can
be larger (a crate with no panic sites leaves no path behind).

```
addr2line=0.27.1 arboard=3.7.0 arrayvec=0.7.9 ash=0.38.0+1.3.281 base64=0.23.1
base64ct=1.8.3 bit-set=0.10.0 bit-vec=0.9.1 block-buffer=0.10.4 bytemuck=1.25.2
bytes=1.12.2 clipboard-win=5.5.0 codespan-reporting=0.13.1 cpal=0.18.2 der=0.8.3
dpi=0.1.2 encoding_rs=0.8.44 fastrand=2.5.0 fdeflate=0.3.7 flate2=1.1.11
foldhash=0.1.5 fontdue=0.9.5 generic-array=0.14.7 gimli=0.34.0 glam=0.34.3
glow=0.17.0 gpu-allocator=0.28.0 half=2.7.1 hashbrown=0.15.5 hashbrown=0.16.1
hashbrown=0.17.1 hashbrown=0.17.2 http=1.6.0 httparse=1.10.1 image=0.25.10
indexmap=2.14.2 lazy_static=1.5.1 libloading=0.8.9 libm=0.2.16 log=0.4.35
memchr=2.8.3 miniz_oxide=0.9.1 moxcms=0.8.1 naga=30.0.2 naga-types=30.0.2
native-tls=0.2.18 num-rational=0.4.2 once_cell=1.21.4 parking_lot=0.12.5
parking_lot_core=0.9.12 pem-rfc7468=1.0.0 percent-encoding=2.3.2 png=0.18.1
pxfm=0.1.30 rand=0.10.4 range-alloc=0.1.5 rodio=0.23.0 rustc-demangle=0.1.28
rustls-pki-types=1.16.0 schannel=0.1.30 serde=1.0.229 serde_core=1.0.229
serde_json=1.0.154 sha2=0.10.9 simdutf8=0.1.5 smallvec=1.16.6 smol_str=0.2.2
symphonia-bundle-flac=0.5.5 symphonia-bundle-mp3=0.5.5 symphonia-codec-aac=0.5.5
symphonia-codec-pcm=0.5.5 symphonia-codec-vorbis=0.5.5 symphonia-core=0.5.5
symphonia-format-isomp4=0.5.5 symphonia-format-ogg=0.5.5
symphonia-format-riff=0.5.5 symphonia-metadata=0.5.5
symphonia-utils-xiph=0.5.5 tracing-core=0.1.36 ttf-parser=0.25.1
unicode-segmentation=1.13.3 unicode-width=0.2.3 ureq=3.6.0 ureq-proto=0.7.2
utf8-zero=0.8.1 wgpu=30.0.2 wgpu-core=30.0.2 wgpu-hal=30.0.2 wgpu-types=30.0.2
windows=0.62.2 windows-core=0.62.2 windows-result=0.4.1
windows-strings=0.5.1 winit=0.30.13
```

Two cargo homes appear in the paths: `/deps/registry/src/index.crates.io-1949cf8c6b5b557f/`
(the main build, a remap of the cargo home to `/deps`) and
`/cargo/registry/25cdd57fae9f0462/` (a few crates: addr2line, gimli, hashbrown
0.17.1, memchr, rustc-demangle). The registry hash differs per machine, so it is
not meaningful beyond "same crates.io index".

## Rust toolchain

Every std path is of the form
`/rustc/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/library/core\src\...`
(note the mixed separators - the `src` suffix came from a Windows build). The
commit is the **Rust 1.100.1** release commit (2026-11-27). Matching public std
source against these paths works with `rustup toolchain install 1.100.1` +
`rust-src`.

## Regenerate

```powershell
# from the repo root (fast: Location statics only)
python _re\rust_panic_map.py --no-refs
# full map incl. function labels (~3.5 min)
python _re\rust_panic_map.py
# tests (last one runs only when the pinned 1602 exe is present)
python _re\test_rust_panic_map.py
```

The target defaults to the 1602 build and is hash-pinned; `--exe` and
`--allow-mismatch` handle other builds. Output is deterministic (sorted keys, no
timestamps). For the installed 2103 build:

```powershell
python _re\rust_panic_map.py --exe "$env:TEMP\opencode\Pebble-2103\Pebble\Pebble.exe" `
    --allow-mismatch --out <map.json> --md-out <map.md>
# 12969 Location statics, 54170 .pdata functions, 10811 statics with code refs
```

## Apply names in Binary Ninja

`_re/bn_name_from_map.py` loads the JSON and renames each function to
`src_<module>_rs_<line>` (first-party site preferred), with a comment listing all
`file:line:col` and reference addresses:

```powershell
$BN = "$env:LOCALAPPDATA\Programs\Vector35\BinaryNinja\plugins\python\python.exe"
& $BN _re\bn_name_from_map.py --exe Pebble.exe --limit 20 --dry-run
& $BN _re\bn_name_from_map.py --exe Pebble.exe --save _re\pebble-rustmap.bndb
# reuse the saved db (no re-analysis):
& $BN _re\bn_name_from_map.py --exe _re\pebble-rustmap.bndb --limit 0
```

A cold BN open of the 45 MB binary takes ~15 minutes; prefer the `.pdata` map for
targeting and use BN only on the few functions you actually read.

## Spot checks

- The `src/loadbar.rs:246:33` Location is static `0x142507e80`, referenced by
  10 functions. Its reference at `0x1416f3936` (in function `0x1416f24a0`) is
  exactly the known loading-bar address from earlier analysis.
- `0x1416fbb50` is **not** loadbar code: it lies in `0x1416fb7a0`, labelled from
  `src/world.rs:339/390/399/409`.
- BN HLIL of five labelled functions (queried from an already-warm `bn_server`
  started by another session - no cold open, nothing started or stopped here):
  `0x1416f24a0` and `0x1416fb7a0` both walk the same game-state struct
  (`arg1+0x1724`, `+0x173e`, `+0x1218`), `0x140e826f0` (loadbar label) calls
  `sub_1416fbb50` (inside the world function above), `0x140977630` shows inlined
  std TLS/once machinery next to `src/assets.rs:100`, and the loadbar-labelled
  functions are large draw/tick bodies with heavy vector code. All consistent
  with their labels; none of this proves the exact source text.
- The bulk mapping uses `.pdata` bounds plus capstone only because a cold BN open
  is ~15 minutes; BN was used for these five HLIL reads only.
- angr (`_re/angr_tool.py xrefs-to --addr 0x142507e80`) independently scans
  `.text` for rip-relative references to the same static; it agrees with the
  map's reference set (see `docs/tooling/RETOOLS.md`). angr is the right tool for that
  cross-check, but it cannot recover source either - it has no Rust type or
  debug metadata.

## Limitations

- Only functions that reference a Location are labelled: 6 665 / 49 595. A
  function without a panic site stays `sub_...`.
- One Location can be referenced by many functions (inlining, `#[track_caller]`,
  generic monomorphisation): the label is a hint about the code's origin, not a
  proof of which function is "the" source function.
- `at` is the first reference instruction, not the panic call - the `lea` can sit
  anywhere in the function (often a cold block).
- Line numbers are exact only for the panic expression; they do not delimit the
  function or reconstruct control flow.
- Identical-code folding can merge unrelated functions, and paths are only as
  good as what rustc kept (some first-party paths are bare module names).
- No types, no struct layouts, no variable names, no source text: serde field
  names and embedded data tables remain separate recovery tracks
  (`_re/extracted/`).

## Extended module map

The map is extended to unlabelled functions by address runs (_re/rust_module_map.py, 6 665 -> 7 709 of 49 595) and the first-party modules are decompiled to per-file pseudocode under `_re/decompiled/rust/` (mirroring the source tree; regenerated per build and not checked in - see `docs/tooling/UPDATING.md`) - see `docs/tooling/RUST_MODULES.md`.
