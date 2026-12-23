# 2301 cave map

Static derivation of `mods/clientside/src/caves.py` for build 2301
(`ec7ed143…`, 54,808,064 bytes, image base `0x140000000`).  Every family below is
**proposed**: none is runtime-verified until the live audit (`_re/cave_audit.py`)
has read it zero from a running client at several moments.  The launcher
`--dry-run` prints `caves 2301: 0 runtime-verified, 23 proposed`.

## Method

The same rules the 1602/2001/2103 maps satisfy:

* the whole range is mapped and reads zero in the pristine exe (file-backed
  padding, a mapped zero page tail, or `.bss`);
* no base relocation targets it, and no pointer-sized value in the image points
  into it (`_re/cave_audit.py` checks the first at runtime, the static check is
  below);
* it is not covered by `.pdata`;
* two caves of one build never overlap.

Section spares of the 2301 image (VA + VirtualSize .. raw end / page end):

| Section | VA | VirtualSize | RawSize | spare | notes |
|---|---:|---:|---:|---:|---|
| .headers | - | - | - | 0xE8 | `0x140000318..0x140000400` |
| .text | 0x140001000 | 0x2625950 | 0x2625A00 | 0x6B0 | file-backed to the page-aligned raw end |
| .data | 0x142627000 | 0x98940 | 0x98A00 | 0xC0 + 0x600 tail | |
| .rdata | 0x1426C0000 | 0xACC810 | 0xACCA00 | 0x1F0 + 0x600 tail | many zero runs (below) |
| .pdata | 0x14318D000 | 0x9F390 | 0x9F400 | 0x70 + 0xC00 tail | zero run starts at `0x14322C390`, not at VirtualSize end |
| .xdata | 0x14322D000 | 0x1ECEB8 | 0x1ED000 | **0x148** | 2103 had 0x4AC (0x198 file-backed + tail) |
| .bss | 0x14341A000 | 0x5E0 | 0 | page 0x1000 | |
| .idata | 0x14341B000 | 0x52FC | 0x5400 | 0x104 + 0xC00 tail | |
| .tls | 0x143421000 | 0x10 | 0x200 | 0x1F0 | |
| .rsrc | 0x143422000 | 0xE580 | 0xE600 | 0x80 | |
| .reloc | 0x143431000 | 0x19AF0 | 0x19C00 | **0x112 + 0x400 tail** | 2103 tail was 0x600 |

## Families

`relocs` = base relocations inside the range (must be 0), `ptr` = pointer-sized
values pointing into the range (must be 0).  All were checked against the 2301
exe.

| family | 2301 VA | size | section | zero run | relocs | hosts |
|---|---:|---:|---|---:|---:|---|
| `header_slack` | 0x140000318 | 0xE8 | .headers | 0xE8 | 0 | v-trigger |
| `text_padding` | 0x142626950 | 0x6B0 | .text | 0xB0 + tail | 0 | hub-online wrapper +0, hub-snowman steer-handler +0xB0, slash helper +0x360, god-mode stub +0x380 |
| `data_padding` | 0x1426BF940 | 0xC0 | .data | 0xC0 | 0 | online colour globals, night-vision stub, gradient selector |
| `rdata_block` | 0x142ED5319 | 0x787 | .rdata | 0x7B7 | 0 | styled-chat, summon, chat-notice helper, hub-snowman |
| `rdata_markers` | 0x142718818 | 0x140 | .rdata | 0x140 | 0 | chat-notice table, hub-potlings/snowman markers |
| `rdata_gradient` | 0x14300743F | 0x2B9 | .rdata | 0x501 | 0 | styled-chat gradient code (+ tp-player stub, back data) |
| `rdata_tp_player_stub` | 0x1430077C0 | 0x180 | .rdata | (same 0x501) | 0 | tp-command player stub |
| `rdata_potlings` | 0x143127A08 | 0x3CC | .rdata | 0x3CC | 0 | hub-potlings |
| `rdata_back_stub` | 0x143127703 | 0x303 | .rdata | 0x303 | 0 | back-command |
| `rdata_back_data` | 0x143007700 | 0xC0 | .rdata | (same 0x501) | 0 | back-command data |
| `rdata_tp_player_data` | 0x14318C810 | 0x130 | .rdata | 0x20B | 0 | tp-command player data |
| `rdata_summon_table` | 0x142E39690 | 0x1F4 | .rdata | 0x212 | 0 | summon name table |
| `pdata_padding` | 0x14322C390 | 0xC70 | .pdata | 0x70 + tail | 0 | slash local scan/router |
| `rdata_padding` | 0x142E392B4 | 0x130 | .rdata | 0x187 | 0 | slash local table, helper data |
| `xdata_padding` | 0x143419EB8 | 0x148 | .xdata | 0x148 | 0 | slash main stub/router/chat-route |
| `bss_head` | 0x14341AA40 | 0x5C0 | .bss | mapped | - | - |
| `bss_nv_state` | 0x14341AA00 | 0x40 | .bss | mapped | - | hub-night-vision state at +0x20 |
| `idata_padding` | 0x1434202FC | 0xCE8 | .idata | 0x104 + tail | 0 | slash spawn/gold, hub-potlings spawn |
| `tls_padding` | 0x143421010 | 0x1F0 | .tls | 0x1F0 | 0 | hub-speed, styled selector, slash slots |
| `rsrc_padding` | 0x143430580 | 0x80 | .rsrc | 0x80 | 0 | slash worldedit |
| `reloc_padding` | 0x14344AAEE | 0x112 | .reloc | 0x112 | 0 | slash decline stubs |
| `reloc_tail` | 0x14344AC00 | 0x400 | .reloc | 0x400 | 0 | tp, god, slash clear/replace/trampoline |
| `rdata_chat_notice` | 0x142ED5E78 | 0x140 | .rdata | 0x140 | 0 | chat-notice stub +0x90, styled printer trampoline +0x6A |

## Where the 2103 map had to change

* **`.xdata` shrank to 0x148** (2103 0x4AC): there is no mapped page tail in
  2301 because `.bss` starts on the next page after `.xdata` raw data.  The
  hub-snowman `steer-handler` (0x2A5) no longer fits and moves to
  `text_padding + 0xB0`.
* **`.reloc` tail shrank to 0x400** (2103 0x600, 2001 0x800): the slash
  decline stubs move to `reloc_padding` (0x112 spare) and the spawn helper is
  split across `text_padding`/`data_padding`/`idata_padding`.
* **`.pdata`**: 2301 VirtualSize ends 0x10 into non-zero bytes; the zero run
  starts at `0x14322C390` (0x70 file-backed + mapped tail to 0x14322D000).  The
  slash local-command scan and miss router live in the mapped tail
  (`0x14322C400` / `0x14322C474`, patches flagged `mapped`: memory mode only).
* **`.reloc` tail is too small for god-mode's 0x1A1 stub next to slash's clear
  stub** (`0x14344AEB0`): god-mode's stub first moved to a `.rdata` zero run,
  which the runtime audit proved occupied (a DIR64 relocation at
  `0x142E68750` covers its first bytes), so it now lives in
  `text_padding + 0x380` (`0x142626CD0`, mapped zero tail of the audited
  `text_padding` family) as a memory-mode patch.
* **`rdata_chat_notice` moved** from 0x142E86FD0 to 0x142ED5E78: the 2103 run
  carries a base relocation in 2301 (`0x142E87000`), so it is not cave-safe.
* **`rdata_markers` moved far** (2103 0x142E3C5D8 -> 0x142718818): the run is
  bracketed by the same neighbours (`TSEUGBP` at -7, `test-guest.json` at
  +0x140), so it is the same slack, not a new one.
* **`bss_head` / `bss_nv_state`** keep the 2103 relative scheme
  (page end - 0x5C0 / - 0x600).  `.bss` VirtualSize is still 0x5E0 and the
  client used `.bss + 0x5C0` on 2103 and 2001, so `bss_nv_state` stays at
  +0xA00 until the 2301 audit proves it.

## Runtime audit

Run 2026-12-23 (report: [`cave-audit.md`](cave-audit.md)): one vanilla 2301
client, zero patches, throwaway account `audit2301a` and a fresh saves root,
ASLR-relocated image (ranges read as PEB base + RVA), sampled every 0.5 s from
the first frame through password-form sign-in, the first realm (Home) and
`.hub`.

| result | count | families |
|---|---:|---|
| `zero` at every sample | **23** | header_slack, text_padding, data_padding, rdata_block, rdata_markers, rdata_gradient, rdata_tp_player_stub, rdata_potlings, rdata_back_stub, rdata_back_data, rdata_tp_player_data, rdata_summon_table, pdata_padding, rdata_padding, xdata_padding, bss_head, bss_nv_state, idata_padding, tls_padding, rsrc_padding, reloc_padding, reloc_tail, rdata_chat_notice |
| occupied | **1** | `rdata_god_stub` (0x142E68755) - first non-zero `7f 00 ...` from the first sample |

`rdata_god_stub` was not free: the pristine file is zero there, but a DIR64 base
relocation at `0x142E68750` covers its first bytes, so the loaded image holds a
relocated pointer.  god-mode's stub moved into `text_padding + 0x380`, whose
whole range was covered by the audit, so no new family needs auditing.

The 23 verified families are in `caves.RUNTIME_VERIFIED["2301"]`; the launcher
prints `caves 2301: 23 runtime-verified, 0 proposed`.

### Observation (not a cave issue)

Two audit attempts that ran `bglogin find --pid <pid> --title Pebble --wait 120/300`
immediately after the vanilla launch stalled at startup.txt `[0.01s] saves:` for
the whole wait (no window, no "assets loaded"), while attempts without the early
`find` reached "window presentation submitted" at 4.1 s.  `bglogin join` waits
for the first frame before its `wait_window`, which is why normal drives never
saw it.  Whether `find_windows`/`proc::descendants` can actually block a
starting client is not established - recorded here as an observation for the
runbook.  The cave audit runs did not use an early `find`, so their samples are
unaffected.
