# 2801 pin table - styled-chat-format and summon-1602

Port of `styled-chat-format` (`mods/clientside/src/styled_chat_1207.py`) and
`summon-1602` (`mods/clientside/src/summon_1602.py`) from build 2301
(`2026122301`) to build 2801 (`2026122801`). Written by the styled-chat port
agent on 2026-12-31.

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`, PE timestamp 1798602158. Every
`original` below was read from that exe at the 2801 VA. Existing Zword
decompilations cited are in `_re/decompiled/zword/2801/`.

## Changed files

- `mods/clientside/src/styled_chat_1207.py` - `_2801` table, `_PALETTE_STUB_2801`,
  2801 builders, `BUILDS["2801"]`; `_make_name_limit_patches` now reads a
  per-build `NAME_CAP_DISPS` (2301 unchanged).
- `mods/clientside/src/summon_1602.py` - `make_table(critter_shift=0)`, `_2801`
  constants, `_values_2801`, `_make_table_2801`, `_STUB_2801`, `BUILDS["2801"]`.
- `mods/native/pebble_native/manifest/styled_chat_format-2801.json`,
  `mods/native/pebble_native/src/mods/styled_chat.rs` - 2801 native hook.
- `mods/native/pebble_native/manifest/summon_1602-2801.json` - parked hook.
- `_re/test_styled_chat_1207.py`, `_re/test_summon_1602.py`,
  `_re/native_checks/styled_chat.py` - 2801 cases.

## styled-chat-format (2801)

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| styled-chat-format | rdata-executable | 0x1400001fc | unchanged | 0x1400001fc | `40000040` | - | unchanged PE header .rdata Characteristics (patch ORs 0x20000000) |
| styled-chat-format | stub | 0x142ed5350 | cave | 0x1437453c8 | `00` x 0x220 | no .pdata (zero run) | cave `rdata_block` 0x143745391 + 0x37; 544 zero bytes |
| styled-chat-format | stub-extra | 0x142ed5740 | cave | 0x1437457b8 | `00` x 0x102 | no .pdata (zero run) | cave `rdata_block` 0x143745391 + 0x427; 258 zero bytes |
| styled-chat-format | hook | 0x14038dd4b | moved | 0x1404344cb | `498d542401` | `0x140434280..0x1404345f2` | `lea rdx,[r12+1]` after `call 0x142dcbf20`; `styled_entry_2801.c:51-54`; chat Vec 0x1a970/0x1a978/0x1a980 |
| styled-chat-format | color-parse | 0x140d2c2e8 | ambiguous | 0x14216bda6 | `7518` (`jne`) | `0x14216b4a0..0x14216c50b` | `styled_color_parse.c:359`; 2801 duplicates the flag test per UTF-8 length (0x14216badb `740d`, 0x14216bda6 `7518`, 0x14216bd8e `7530`, 0x14216bdbe `7410`); U+00A7 is C2 A7 (2 bytes), patched to `eb18` (same length). **Differs from 2301**, which NOPed one `7416 je`. |
| styled-chat-format | gradient-style-hook | 0x140c8d2fe | moved | 0x141a366be | `c744247000000000` | `0x141a36160..0x141a36c5b` | `mov dword [rsp+0x70],0`; style byte `[rsp+0x1f0]`; resume 0x141a366c6 |
| styled-chat-format | gradient-color-hook | 0x1406b7ee6 | moved | 0x14083b986 | `c644242eff` | `0x14083b8b0..0x14083ba79` | `mov byte [rsp+0x2e],0xff`; epilogue/resume 0x14083ba04 (`add rsp,0x68; ret`) |
| styled-chat-format | gradient-selector | 0x1434211ff | cave | 0x142e687bf | `00` | no .pdata (zero run) | cave `data_padding` 0x142e68770 + 0x4f |
| styled-chat-format | gradient-code | 0x14300743f | cave | 0x143895b3f | `00` x 697 | no .pdata (zero run) | cave `rdata_gradient` 0x143895b3f + 0; 697 zero bytes |
| styled-chat-format | name-limit-1 | 0x1403dced9 | ambiguous | 0x140484bd3 | `48c784244009000018000000` | `0x140473bf0..0x1404afbb9` | `mov qword [rsp+0x940],0x18`; imm patched to 0x40; limiter 0x14169be60 |
| styled-chat-format | name-limit-2 | 0x1403dd15b | ambiguous | 0x140484983 | `48c784244009000018000000` | `0x140473bf0..0x1404afbb9` | same, disp 0x940 |
| styled-chat-format | name-limit-3 | 0x1403dd418 | ambiguous | 0x14048501d | `48c784244009000018000000` | `0x140473bf0..0x1404afbb9` | same, disp 0x940 |
| styled-chat-format | name-limit-4 | 0x1403dd9f9 | ambiguous | 0x140485d4a | `48c78424003d000018000000` | `0x140473bf0..0x1404afbb9` | disp 0x3d00 (2301: 0x420) |
| styled-chat-format | printer-plain-style | 0x14032b2af | moved | 0x1403c616f | `e8ac5da002` | `0x1403c5f60..0x1403c623c` | `call 0x142dcbf20` (memcpy) after `lea rdx,[rsp+0x40]; mov r8d,0xb8`; `styled_printer_2801.c:160` |
| styled-chat-format | printer-trampoline | 0x142ed5ee2 | cave | 0x143748942 | `00` x 24 | no .pdata (zero run) | cave `rdata_chat_notice` 0x1437488d8 + 0x6a |

Other 2801 styled values:

- allocator / deallocator / realloc `0x14228f830 -> 0x142d43e10` /
  `0x14228f840 -> 0x142d43e80` / `0x14228f850 -> 0x142d43eb0`
  (2301: `0x141ae8c60` / `c70` / `c80`).
- roundf thunk `0x142dcc070` (`jmp [0x143d08a18]`), memcpy thunk
  `0x142dcbf20` (`jmp [0x143d08a80]`).
- native entry-call hook `0x1404344c6`, original `e8557a9902`, resume
  `0x1404344cb` (call target `0x142dcbf20`).
- style write slot `0x70`, style slot `0x1f0` (2301: `0x68` / `0x1f0`).

## summon-1602 (2801)

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| summon-1602 | stub | 0x142ed5570 | cave | 0x1437455e8 | `00` x 0x1cd | no .pdata (zero run) | cave `rdata_block` 0x143745391 + 0x257; generated handler 460 bytes |
| summon-1602 | name-table | 0x142e3969b | unchanged (cave) | 0x14372e243 | `00` x 0x175 | no .pdata (zero run) | cave `rdata_summon_table` 0x14372e238 + 0xb; 373 bytes |
| summon-1602 | local-row-summon | 0x142e39304 | cave | 0x14372deac | `00` x 16 | no .pdata (zero run) | cave `rdata_padding` 0x14372de5c + 0x50 (slash-prefix row 5) |
| summon-1602 | local-row-s | 0x142e39314 | cave | 0x14372debc | `00` x 16 | no .pdata (zero run) | cave `rdata_padding` 0x14372de5c + 0x60 (slash-prefix row 6) |

Other 2801 summon values (read from the 2801 exe and
`_re/decompiled/zword/2801/`):

- mob spawner `0x1411bac70` (`summon_spawn_2801.c`; PRNG at `[rcx+0x380]`;
  switch cases 0x1a, 0, 8, 9, ... so mob kinds 0..26 are unchanged).
- send/queue `0x141514a50` (`summon_send_2801.c`; message 0x150 bytes;
  offsets 0x5f40 -> 0x2f80, 0xbed3 -> 0xd389).
- critter spawner `0x14213d410` (`summon_critter_2801_real.c`:
  `kind >= 0x3f ? kind - 0x3f : 0x11`; kinds shifted +0x3f: 3 -> 0x42 ... 8 -> 0x47).
- container `0x4c0`, registry `0x10af0` (2301 `0x3a80`), position `0x1bc50`
  (2301 `0x19ef4`), connection `0x3ec0` (2301 `0xb258`), critter manager
  `0x19b68` (2301 `0x18910`).
- ping discriminant **`0x85`**: ClientMessage dispatch at `0x141ed9992`
  (`sub rax,3; mov ecx,0xc4; cmovae rcx,rax; lea rax,[rip+0x1856273]` -> arm
  table `0x14372fc1c`, 197 unique arms); arm 130 at `0x141edb109` writes
  `"ping"` (`lea r9,[rip+0x185c97d]` = `0x143737abc` at `0x141edb138`,
  `r8d = 4`, call `0x140b6d790`) then field `"nonce"` (`r8d = 5`);
  discriminant = arm + 3 = 133 = 0x85 (2301: arm 102 -> 0x69).
  `summon_send_2801.c` confirms the `>= 3 ? tag - 3 : 0xc4` mapping.
- the 2801 name table encodes `0x80 | (kind + 0x3f)` for critters: pig 0xc2,
  skeleton / red_skeleton 0xc3, goblin 0xc4, mage / goblin_mage 0xc5,
  horse 0xc6, deer 0xc7 (`_make_table_2801()`), 373 bytes.
- rows and routers come from slash-prefix's 2801 table
  (`LOCAL_TABLE_ADDRESS 0x14372de5c`, `SHARED_ROUTER_ADDRESS 0x143d05e64`,
  `MISS_ROUTER_ADDRESS 0x143acda44`).

## Verification

- `python -m _re.test_styled_chat_1207`: 14 tests, OK.
- `python -m _re.test_summon_1602`: 23 tests, OK.
- `python -m _re.native_check --hook styled_chat_format.format@2801 --hook styled_chat_format.addresses@2801`: 36 cases + 1 address case, PASS.
- launcher dry run with only the pebble-re mods: `Verified 103 patches from 13 mod(s)`, `native: 12 hooks from 6 mods`, with `styled_chat_format.format at 0x1404344C6`.
