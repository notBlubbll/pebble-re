# 2801 pin table - slash-prefix, chat-channels, pose-motion

Port of `slash_prefix_1207.py`, `chat_channels_1207.py` and `pose_motion_1207.py`
from build 2301 (`2026122301`) to build 2801 (`2026122801`), 2026-12-31.

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. Every `original` was read from
the 2801 exe at the 2801 VA (or is the zero of the mapped tail) and is what
the launcher verified. `drift` is the row's status in [`drift.md`](drift.md).

## Byte patches

| mod | patch | 2301 VA | drift | 2801 VA | 2801 original bytes | function / cave |
|---|---|---:|---|---:|---|---|
| slash-prefix | map-xdata-padding | 0x140000230 | not_found | 0x140000230 | `e47d2300` (.xdata VirtualSize 0x237de4 -> 0x237e00) | PE header |
| slash-prefix | xdata-executable | 0x14000024c | unchanged | 0x14000024c | `40000040` | PE header |
| slash-prefix | stub | 0x143419eb8 | cave | 0x143d05de4 | 0x7e zero bytes (mapped tail from +0x1c) | `xdata_padding` +0 |
| slash-prefix | map-idata-padding | 0x140000280 | unchanged | 0x140000280 | `fc520000` (.idata VirtualSize 0x52fc -> 0x5400) | PE header |
| slash-prefix | idata-executable | 0x14000029c | unchanged | 0x14000029c | `40000040` | PE header |
| slash-prefix | spawn-stub | 0x1434202fc | cave | 0x143d0c2fc | 0x60 zero bytes | `idata_padding` +0 |
| slash-prefix | gold-stub | 0x14342035c | cave | 0x143d0c35c | 10 zero bytes | `idata_padding` +0x60 |
| slash-prefix | map-rsrc-padding | 0x1400002d0 | unchanged | 0x1400002d0 | `80e50000` (.rsrc VirtualSize 0xe580 -> 0xe600) | PE header |
| slash-prefix | rsrc-executable | 0x1400002ec | unchanged | 0x1400002ec | `40000040` | PE header |
| slash-prefix | pdata-executable | 0x140000224 | unchanged | 0x140000224 | `40000040` | PE header |
| slash-prefix | local-command-scan | 0x14322c400 | cave | 0x143acd9d0 | 0x74 zero bytes (0x30 file-backed + mapped tail) | `pdata_padding` +0x70 |
| slash-prefix | local-miss-router | 0x14322c474 | cave | 0x143acda44 | 6 zero bytes | `pdata_padding` +0xe4 |
| slash-prefix | local-command-router | 0x143419f38 | cave | 0x143d05e64 | 18 zero bytes | `xdata_padding` +0x80 |
| slash-prefix | chat-route-stub | 0x143419f52 | cave | 0x143d05e7e | 18 zero bytes | `xdata_padding` +0x9a |
| slash-prefix | chat-route-hook | 0x14004d230 | not_found | 0x14005a964 | `41803c242f0f8572020000` | routing function `0x140056be0..0x1400655c8` |
| slash-prefix | decline-mark-stub | 0x14344aaee | cave | 0x143d3b61c | 0x38 zero bytes | `reloc_padding` +0 |
| slash-prefix | decline-mark-hook | 0x140078fce | moved | 0x14008a46e | `4889842420040000` | chat-submit `0x14008a310..0x14008ca0d` |
| slash-prefix | decline-call-stub | 0x14344ab26 | cave | 0x143d3b654 | 0x38 zero bytes | `reloc_padding` +0x38 |
| slash-prefix | decline-call-hook | 0x14004d243 | ambiguous | 0x14005a978 | `e893f90200` | routing function |
| slash-prefix | dispatch-decline-stub | 0x1434211d0 | cave | 0x143d0d1d0 | 0x13 zero bytes | `tls_padding` +0x1c0 |
| slash-prefix | dispatch-decline-hook | 0x1403ff380 | moved | 0x1404b0020 | `415741564155` | `0x1404b0020..0x1404b35a9` |
| slash-prefix | worldedit-stub | 0x143430580 | cave | 0x143d1c580 | 0x5f zero bytes | `rsrc_padding` +0 |
| slash-prefix | slash-we-replace | 0x14344af38 | cave | 0x143d3bb38 | 0x71 zero bytes | `reloc_tail` +0x338 |
| slash-prefix | slash-we-replace-hook | 0x140078f0b | moved | 0x14008a3ab | `4889c64889d7` | chat-submit |
| slash-prefix | hub-trampoline | 0x14344afaa | cave | 0x143d3bbaa | 0x30 zero bytes | `reloc_tail` +0x3aa |
| slash-prefix | clear-stub | 0x14344aeb0 | cave | 0x143d3bab0 | 0x87 zero bytes | `reloc_tail` +0x2b0 |
| slash-prefix | spawn-helper-0 | 0x1434204fc | cave | 0x143d0c4fc | 0x10d zero bytes | `idata_padding` +0x200 |
| slash-prefix | spawn-helper-1 | 0x143419f64 | cave | 0x143d05e91 | 0x97 zero bytes | `xdata_padding` +0xad |
| slash-prefix | spawn-helper-2 | 0x14344ab76 | cave | 0x143d3b6a4 | 0x84 zero bytes | `reloc_padding` +0x88 |
| slash-prefix | spawn-helper-3 | 0x143420361 | cave | 0x143d0c361 | 0x82 zero bytes | `idata_padding` +0x65 |
| slash-prefix | spawn-helper-4 | 0x1426bf990 | cave | 0x142e687c0 | 0x6e zero bytes | `data_padding` +0x50 |
| slash-prefix | spawn-helper-5 | 0x142e39394 | unchanged | 0x14372df3c | 0x4c zero bytes | `rdata_padding` +0xe0 |
| slash-prefix | spawn-helper-6 | 0x14322c480 | cave | 0x143acda50 | 0x25 zero bytes | `pdata_padding` +0xf0 |
| slash-prefix | spawn-helper-7 | 0x1434305df | cave | 0x143d1c5df | 0x21 zero bytes | `rsrc_padding` +0x5f |
| slash-prefix | spawn-helper-8 | 0x142626cb0 | cave | 0x142dcd830 | 0x10 zero bytes | `text_padding` +0x360 |
| slash-prefix | spawn-helper-9 | 0x14344acec | cave | 0x143d3b8ec | 0x1e zero bytes | `reloc_tail` +0xec |
| slash-prefix | spawn-helper-10 | 0x142e39324 | unchanged | 0x14372decc | 0x70 zero bytes (helper data block) | `rdata_padding` +0x70 |
| slash-prefix | tick-hook | 0x14034281f | not_found | 0x1403e629d | `498b8f489b0100` | sim tick `0x1403d5970..0x140413049` |
| slash-prefix | hook | 0x140078eed | ambiguous | 0x14008a38d | `e80e1da801` (`call 0x141b0c0a0`) | chat-submit |
| chat-channels | channel-chat-send-branch | 0x14004f42a | ambiguous | 0x14005f3d0 | `0f84ec340000` | routing function |
| pose-motion | pose-motion-branch | 0x1403ff174 | moved | 0x1404afe14 | `742a` | `0x1404afbc0..0x1404aff60` |

## 2801 constants (in `_H2801`, `slash_prefix-2801.json`, `slash_prefix.rs`)

Chat-submit chain, 2301 `0x140078e70` -> 2801 `0x14008a310` (delta `+0x114a0`,
identical pseudocode line for line - `_re/decompiled/zword/2801/chat_chain_2801.c`):

| name | 2801 VA | bytes / value |
|---|---:|---|
| `HOOK` | 0x14008a38d | `e80e1da801` (`call 0x141b0c0a0` = TRIM) |
| `RESUME` | 0x14008a392 | |
| `REPLACE_HOOK` | 0x14008a3ab | `4889c64889d7` |
| `REPLACE_RESUME` | 0x14008a3b1 | |
| `DISPATCHER` | 0x1404b0020 | the call is at `0x14008a3ba` |
| `DISPATCH_REPLAY` | 0x1404b0026 | |
| `CHAT_PATH` | 0x14008a466 | `488d8424a0010000` (`lea rax,[rsp+0x1a0]`, 2301 `+0x190`) |
| `DECLINE_MARK_HOOK` | 0x14008a46e | `4889842420040000` |
| `DECLINE_MARK_RESUME` | 0x14008a476 | |
| `EPILOGUE` | 0x14008a808 | 2301 `0x140079368` |
| `PRINTER` | 0x1403c5f60 | 2301 `0x14032b0a0` |
| `MODE_APPLY` | 0x140434600 | |
| `CLEARCHAT_STR` | 0x142ea29d9 | |

Routing function, 2301 `0x140049bb0..0x1400540d4` -> 2801 `0x140056be0..0x1400655c8`:

| name | 2801 VA | note |
|---|---:|---|
| `ROUTE_HOOK` | 0x14005a964 | `41803c242f0f8572020000`; the text pointer is in `r12` (2301 `r14`) |
| `ROUTE_COMMAND` | 0x14005a96f | `hook + 0xB` (the `cmp` is one byte longer than on 2301) |
| `ROUTE_CHAT` | 0x14005abe1 | |
| `DECLINE_CALL_HOOK` | 0x14005a978 | `e893f90200` (`call 0x14008a310`) |
| `SEND_HOOK` | 0x14005f3c9 | `80bf98e3000000` (`cmp byte [rdi+0xe398],0`) |
| `SEND_RESUME` | 0x14005f3d0 | |
| `DECLINE_CLEANUP` / `SEND_CLEANUP` | 0x14005f673 | |

Tick: `TICK_HOOK 0x1403e629d` (`mov rcx,[r15+0x19b48]`), `TICK_RESUME 0x1403e62a4`,
after the stat store `movss [r15+0x1bcf4],xmm0; movss [r15+0x1bcf8],xmm1`.

Client fields, 2301 -> 2801: `POSITION 0x19ef4 -> 0x1bc50`, `PREVIOUS 0x19f00 -> 0x1bc5c`,
`VELOCITY 0x19f0c -> 0x1bc68`, `YAW 0x19f18 -> 0x1bc74`, `PITCH 0x19f1c -> 0x1bc78`,
`SPAWN 0x19ffc -> 0x1bd6c`, `SPAWN_Z 0x1a004 -> 0x1bd74`, `RESPAWN 0x19e04 -> 0x1bb1c`,
`RESPAWN_Z 0x19e0c -> 0x1bb24`, `REALM 0xb510 -> 0x40d0`, `REALM_KEY_PTR 0xb520 -> 0x40e0`,
`REALM_KEY_LEN 0xb528 -> 0x40e8`, `COINS -> 0x19b50`, `FLY_CAP 0x1a541 -> 0x1c299`,
`FLY_TOGGLE 0x19faf -> 0x1bd13`. chat-channels latch `0x112a2 -> 0xe398`;
pose-motion latch `0x10fd2 -> 0xe1c2`, packer `0x140299ea0`, variant `0x7a`.

## Deliberate differences from the 2301 stub

- The routing stub is `0x13` bytes (`mov al,[r12]`, `41 8a 04 24`) instead of `0x12`, so
  helper piece 1 starts at `xdata_padding + 0xAD` (`0x143d05e91`), and
  `ROUTE_COMMAND = hook + 0xB`.
- The main stub (0x7E bytes at `0x143d05de4`) reaches past the 0x1C file-backed
  bytes of `.xdata` into the mapped page tail, so `build_pbmod` writes it by VA
  in memory mode (`mapped`); the same holds for the local-command scan in
  `.pdata` (0x30 file-backed) and `spawn-helper-4` in `.data`.
  `pbmod._patch_offset` reports `virtual_tail` for a patch that straddles the
  raw end of its section.

## Verification (2026-12-31)

- `python -m _re.test_slash_prefix_1207`: 94 tests, OK (17 in `SlashPrefix2801Tests`).
- `cargo test --release slash_prefix` (pebble-re native crate): 21 passed.
- `python -m _re.native_check --hook slash_prefix.router@2801 --hook slash_prefix.tick@2801`: PASS.
- Launcher dry run, pebble-re mods only: `Verified 99 patches from 11 mod(s)`,
  both routing modes; no slash-prefix / chat-channels / pose-motion row is named.
- 2301 regression: `Verified 108 patches from 13 mod(s)` without the extra mods, unchanged.
- Live behaviour in a 2801 client is not verified yet (the primary runs the ladder).
