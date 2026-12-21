# Build 2103 - cave map

Static re-derivation of the 2103 cave map from the 2001 map, then the runtime
audit of every family. `mods/clientside/src/caves.py` holds the map
(`CAVES["2103"]`, all `proposed` in the file) and `RUNTIME_VERIFIED["2103"]`
(the families the live audit confirmed).

## Build identity

| | value |
|---|---|
| build number | `2026122103` (docs call it "2103") |
| `Pebble.exe` size | 54,910,976 bytes |
| SHA-256 | `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada` |
| PE timestamp | 2026-12-21 09:28:37 UTC (`0x6b28f145`) |
| image base (preferred) | `0x140000000` |
| `SizeOfImage` | `0x3464000` (2001: `0x33F7000`) |
| baseline | build `2026122001` |

The exe has `DYNAMICBASE` and was **ASLR-relocated** in every audited run
(image base `0x7ff6a9270000`, read from the child's PEB): cave VAs below are
preferred-base VAs, and everything at runtime is `base + (VA - 0x140000000)` -
the launcher already patches that way (`memory_patch.module_base`).

## Section table

| section | 2001 VA / vSize / raw | 2103 VA / vSize / raw |
|---|---|---|
| `.text` | `0x140001000` / `0x25E1110` / `0x25E1200` | `0x140001000` / `0x2644970` / `0x2644A00` |
| `.data` | `0x1425E3000` / `0x98940` / `0x98A00` | `0x142646000` / `0x98940` / `0x98A00` |
| `.rdata` | `0x14267C000` / `0xAC38D0` / `0xAC3A00` | `0x1426DF000` / `0xAC8890` / `0xAC8A00` |
| `.pdata` | `0x143140000` / `0x9D710` / `0x9D800` | `0x1431A8000` / `0x9EC40` / `0x9EE00` |
| `.xdata` | `0x1431DE000` / `0x1E7B54` / `0x1E7C00` | `0x143247000` / `0x1EB868` / `0x1EBA00` |
| `.bss` | `0x1433C6000` / `0x5C0` / 0 | `0x143433000` / `0x5E0` / 0 |
| `.idata` | `0x1433C7000` / `0x52FC` / `0x5400` | `0x143434000` / `0x5318` / `0x5400` |
| `.tls` | `0x1433CD000` / `0x10` / `0x200` | `0x14343A000` / `0x10` / `0x200` |
| `.rsrc` | `0x1433CE000` / `0xE580` / `0xE600` | `0x14343B000` / `0xE580` / `0xE600` |
| `.reloc` | `0x1433DD000` / `0x197E0` / `0x19800` | `0x14344A000` / `0x19990` / `0x19A00` |

## How each family was placed

- **Section-end families** (`text_padding`, `data_padding`, `pdata_padding`,
  `xdata_padding`, `idata_padding`, `rsrc_padding`, `reloc_padding`) sit at
  `section VA + VirtualSize`, exactly as in 2001. The formula reproduces every
  2001 entry byte for byte, which is the validation that it is the right rule.
  `bss_head` is the last `0x5C0` of the `.bss` page, `bss_nv_state` used to be
  `.bss + 0x5C0`, `tls_padding` is `.tls + 0x10`, `reloc_tail` is `.reloc` raw
  end to page end and `header_slack` is `0x318..SizeOfHeaders`.
- **`.rdata` families** were matched by the ordered list of `.rdata` zero runs
  `>= 0x100`: 2001 and 2103 have the same 21-run sequence with the same sizes
  (one run `0x1F4` -> `0x1F3`, one `0x14B` -> `0x18B`), so family N of 2001 maps
  to run N of 2103, keeping each family's offset inside its run
  (`rdata_gradient` +0, `rdata_tp_player_stub` +0x381, `rdata_back_data` +0x2C1,
  `rdata_tp_player_data` +0x1B, ...). This is much stronger than a nearest
  delta guess: the 2001->2103 deltas are not constant (`+0x76D330` for the
  markers run, `+0x65F80` for the 0x501 run), because `.rdata` content was
  inserted between the runs.
- **Rules checked statically on every 2103 candidate**: whole range zero in the
  pristine exe (file-backed or mapped tail), no base relocation targeting it
  (width-aware: a DIR64 entry covers 8 bytes), no aligned or unaligned
  pointer-sized value anywhere in the image pointing into it, no `.pdata`
  coverage. All 23 candidates pass all four.

Two families are smaller than in 2001 because the 2103 padding shrank:
`idata_padding` `0xD04` -> `0xCE8` and `reloc_tail` `0x800` -> `0x600`. The
`reloc_tail` helper slot (2001 ends at +0x7F0) must shrink for 2103.

## Runtime audit

Method: one vanilla 2103 client (the launcher applied **0 patches** - no mod has
a 2103 table yet), throwaway saves root and account `znwtest2103a`, on
`127.0.0.1:28444` (dev server) / `127.0.0.1:28081` (sign-in). The machine-wide
game-launch lock was held for the whole run. A sampler thread read every cave
range with `ReadProcessMemory` and recorded `VirtualQueryEx` state/protection
every ~0.7 s (99 samples) from process creation through:

1. first frame (before sign-in),
2. after sign-in / first realm,
3. `.hub`,
4. `.home`.

A region is free only if it read zero at **every** sample. `bss_nv_state` did
not: the client stores `d0 07 00 02` at `.bss + 0x5C0` (the 2103 `.bss`
VirtualSize grew `0x5C0` -> `0x5E0`), so it was relocated to `.bss + 0xA00`
(state word still at +0x20) and re-audited free.

| region | VA | size | free | protection | first bytes |
|---|---|---:|---|---|---|
| `header_slack` | `0x140000318` | 0xE8 | yes | `PAGE_READONLY` | zero |
| `text_padding` | `0x142645970` | 0xF0 | yes | `PAGE_EXECUTE_READ` | zero |
| `data_padding` | `0x1426DE940` | 0xC0 | yes | `PAGE_READWRITE` / `PAGE_WRITECOPY` | zero |
| `rdata_block` | `0x142EC3A11` | 0x787 | yes | `PAGE_READONLY` | zero |
| `rdata_markers` | `0x142E3C5D8` | 0x140 | yes | `PAGE_READONLY` | zero |
| `rdata_gradient` | `0x1430213FF` | 0x2B9 | yes | `PAGE_READONLY` | zero |
| `rdata_tp_player_stub` | `0x143021780` | 0x180 | yes | `PAGE_READONLY` | zero |
| `rdata_potlings` | `0x143140038` | 0x3CC | yes | `PAGE_READONLY` | zero |
| `rdata_back_stub` | `0x14313FD33` | 0x303 | yes | `PAGE_READONLY` | zero |
| `rdata_back_data` | `0x1430216C0` | 0xC0 | yes | `PAGE_READONLY` | zero |
| `rdata_tp_player_data` | `0x1431A7890` | 0x130 | yes | `PAGE_READONLY` | zero |
| `rdata_summon_table` | `0x142EC5788` | 0x1F4 | yes | `PAGE_READONLY` | zero |
| `pdata_padding` | `0x143246C40` | 0xF0 | yes | `PAGE_READONLY` | zero |
| `rdata_padding` | `0x142EC53AC` | 0x130 | yes | `PAGE_READONLY` | zero |
| `xdata_padding` | `0x143432868` | 0x4AC | yes | `PAGE_READONLY` | zero |
| `bss_head` | `0x143433A40` | 0x5C0 | yes | `PAGE_READWRITE` | zero |
| `bss_nv_state` (new) | `0x143433A00` | 0x40 | yes | `PAGE_READWRITE` | zero |
| `bss_nv_state` (old) | `0x1434335C0` | 0x40 | **no** | `PAGE_READWRITE` | `d0 07 00 02` at +0 |
| `idata_padding` | `0x143439318` | 0xCE8 | yes | `PAGE_READONLY` | zero |
| `tls_padding` | `0x14343A010` | 0x1F0 | yes | `PAGE_WRITECOPY` | zero |
| `rsrc_padding` | `0x143449580` | 0x80 | yes | `PAGE_READONLY` | zero |
| `reloc_padding` | `0x143463990` | 0x20 | yes | `PAGE_READONLY` | zero |
| `reloc_tail` | `0x143463A00` | 0x600 | yes | `PAGE_READONLY` | zero |
| `rdata_chat_notice` | `0x142E5F010` | 0x140 | yes | `PAGE_READONLY` | zero |

Whole-page sweeps from the same samples (union of non-zero bytes over every
sample):

| page | used | free runs >= 0x40 |
|---|---:|---|
| `.bss` `0x143433000` | 254 / 4096 | `0x143433081` (0x7F), `+0x192` (0x6E), `+0x204` (0x4C), `+0x300` (0x48), `+0x349` (0x47), `+0x5C4` (0xA3C) |
| `.reloc` tail page `0x143463000` | 2312 / 4096 | `0x14346398E` (0x672) |
| `.text` last page `0x142645000` | 2039 / 4096 | `0x142645970` (0x690) |

The `.bss` free tail `+0x5C4..+0x1000` hosts `bss_nv_state` at `+0xA00` and
`bss_head` at `+0xA40`.
