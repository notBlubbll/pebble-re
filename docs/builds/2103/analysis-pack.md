# 2103 analysis pack (shared)

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`
(SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
54,910,976 bytes, PE timestamp 2026-12-21 09:28:37 UTC, image base `0x140000000`,
`SizeOfImage = 0x3464000`, rustc 1.100.1).
Baseline: 2001 `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe`
(SHA-256 `25bc18548ba0c130...`). The Linux 2103 binary (stripped, `.eh_frame`
only) exists for cross-checks but was not needed here.

The pack itself (Binary Ninja database, Rust source map, module plan, name
pools, key functions) is a working set under `%TEMP%\opencode\bn-2103\` and is
**not checked in**; this file is its summary. The Ghidra project lives in the
repo root (`_re/ghidra_proj_2103`, gitignored).

> **Volatile:** `%TEMP%\opencode\bn-2103\` is a temp directory. It survives
> until a reboot or a cleanup deletes it; copy anything you need elsewhere. The
> `.bndb` is warm - opening it needs no analysis - but copy it before you modify
> it, because several agents share the working set.

## Contents

| file | contents |
|---|---|
| `Pebble-2103.bndb` | Binary Ninja database, full auto-analysis complete |
| `rust_source_map_2103.json` / `.md` | Rust source map from panic `Location` statics, same schema as `_re/rust_source_map.json` |
| `rust_module_map_2103.json` | panic-site module map extended to unlabelled functions by address runs |
| `modules_plan_2103.txt` | `rust_decompile_modules.py plan --all` output for the 2103 module map |
| `pe_sections_2103.md` | PE section table, spares, zero-padding families, 2001/1602 deltas |
| `name_pools_2103.md` | message/field name pools and server tag pool, relocated and diffed against 2001 |
| `key_functions_2103.md` | 2001 key functions relocated into 2103 (shape LCS + panic names), confidence |

## Rust source map: 2001 vs 2103

Same rustc (1.100.1, commit `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf`).

| metric | 2001 | 2103 |
|---|---:|---:|
| `Location` statics | 12,848 | **12,969** |
| unique panic sites | 11,204 | 11,313 |
| code references | 27,009 | 26,941 |
| `.pdata` functions | 53,718 | 54,170 |
| labelled functions | 7,218 | 7,351 |
| source files (all) | 1,083 | 1,100 |
| first-party files | 358 | 358 |
| third-party files | 600 | 617 |
| std files | 125 | 125 |
| third-party crates | 95 | 97 |

Module map: 7,351 labelled -> 8,498 of 54,170 functions (+1,147 inferred by
address); 2001 was 7,218 -> 8,408 of 53,718 (+1,190).

## Module plan

`929 module(s)` in the 2103 map, `304` of them first-party `src/**` paths
(2001: 913 / 299; 1602: 250 first-party modules).

## PE layout

Section spares and the largest zero families are in `pe_sections_2103.md`.
Highlights (2001 -> 2103):

- `.text` starts at the same VA (`0x140001000`) but is `0x63860` bytes longer;
  its file spare shrank `0xf0 -> 0x90` (zero run `0x1425E2110 -> 0x142645970`).
- `.data` `+0x63000` VA (VirtualSize unchanged, spare still `0xc0`).
- `.rdata` `+0x63000` VA, `+0x4fc0` VirtualSize, spare `0x130 -> 0x170`.
- `.pdata` `+0x68000` VA, spare `0xf0 -> 0x1c0` (zero run
  `0x1431DD710 -> 0x143246C40`).
- `.xdata` `+0x69000` VA, spare `0xac -> 0x198`.
- `.idata`/`.tls`/`.rsrc`/`.reloc` all `+0x6d000` VA; `.reloc` spare `0x20 -> 0x70`.
- `SizeOfImage` 0x33F7000 -> 0x3464000.

## Name pools (diff summary)

Full text in `name_pools_2103.md`.

- Client message/field pool: 2001 `0x142E56420..0x142E5701D` (3,069 chars) ->
  2103 `0x142E2B460..0x142E2C059` (3,065 chars); raw text diff removes `seal`,
  one `cell`, `world` and adds `site`, `seen`, `0`. Referenced `(ptr,len)`
  tokens 108 -> 102 (102 shared), no additions, six 2001 names no longer
  referenced (`cell filled p platform pose seal`).
- Server tag pool: 2001 `0x142E597A0..0x142E59FBA` -> 2103
  `0x142E2D278..0x142E2DA92`; the run text is byte-identical and all 157
  referenced tags are shared - no wire-tag change between 2001 and 2103.

## Key functions (2001 -> 2103)

Method: `.pdata` function bounds; capstone instruction *shapes* (mnemonic +
operand kinds, registers/immediates erased) per function; candidates from the
panic `Location` source map (same source file) and a size window; score = exact
LCS ratio of the shape sequences (bit-parallel). No row is `high`: every key
function lies in an unlabelled 2001 function, so a source-map name cannot
corroborate the match - confidence is shape + size only. All 26 rows and the
detail lines are in `key_functions_2103.md`.

| key | 2001 | 2103 | ratio | size x | confidence |
|---|---:|---:|---:|---:|---|
| chat-submit | 0x140079310 | 0x1400788F0 | 0.992 | 1.00 | medium |
| dispatcher / slash dispatch hook | 0x1403F6350 | 0x1404000B0 | 1.000 | 1.00 | medium |
| chat input function | 0x14004A320 | 0x140049810 | 0.985 | 1.00 | medium |
| chat printer | 0x1403243D0 | 0x14032BDB0 | 1.000 | 1.00 | medium |
| damage/death (= god-mode damage hook) | 0x140300760 | 0x1403079B0 | 0.997 | 1.00 | medium |
| spawner | 0x140ABBF00 | 0x140B8D950 | 0.853 | 0.92 | medium |
| sender | 0x140FC7220 | 0x1407A1AF0 | 1.000 | 1.00 | medium |
| pose-motion branch | 0x1403F6144 | 0x1403FFC50 | 1.000 | 1.00 | medium |
| styled-chat hook | 0x14038761B | 0x14038E8C0 | 1.000 | 1.00 | medium |
| no-splash style | 0x14098F526 | 0x140D84A30 | 1.000 | 1.00 | medium |
| test-realm owner gate | 0x14019FFB0 | 0x1401A3420 | 1.000 | 1.00 | medium |
| pose/motion handler (largest in `view_motion.rs`) | 0x1409D54C0 | 0x14157A930 | 1.000 | 1.00 | medium |
| realm/roster user (largest in `realms.rs`) | 0x1403A7E40 | 0x1403AF340 | 0.995 | 1.01 | medium |
| slash tick hook | 0x14033B87F | 0x140330A00 | 0.966 | 0.99 | medium |
| chat-channels branch | 0x14004FBBC | 0x140049810 | 0.985 | 1.00 | medium |

The matches agree with the drift report: the chat cluster moved by `-0xA20`
(hook `0x1400793A2 -> 0x140078982`, inside `0x1400788F0`), the dispatcher family
by `+0x9D60`, damage/death by `+0x7250`. Data pins (local-command table
`0x142E0AAB0`, scan `0x1431DD710`) are not functions and cannot be byte-matched
- the drift report marks them `cave`; the 2103 cave port owns them.

