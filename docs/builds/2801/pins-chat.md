# 2801 pin table - tp-command, back-command, god-mode

Port of the `tp-command`, `back-command` and `god-mode` clientside mods from
build 2301 (`2026122301`) to build 2801 (`2026122801`).

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, PE timestamp 1798602158, ImageBase `0x140000000`.

Sources of evidence:

- 2301 pins: `docs/builds/2301/pins.md` (lines 37-46 and 107-111).
- 2801 drift: `docs/builds/2801/drift.md` (lines 44-53, 120-124).
- 2801 cave map: `docs/builds/2801/caves.md` and
  `mods/clientside/src/caves.py` (`"2801"`).
- 2801 decompiles: `_re/decompiled/zword/2801/` (`chat_chain_2801.c`,
  `chat_submit_2801.c`, `damage_death_2801_real.c`, `death_origin_2801.c`,
  `stock_back_2801.c`, `teleport_2801.c`, `max_health_candidate_2801.c`,
  `chat_printer_2801.c`).
- 2801 offset drift: `_re/offset_drift_2801.json` /
  `docs/builds/2801/offsets.md`.

Every `original` below was read from the 2801 exe with pefile and compared
byte for byte. The 2801 mod tables, manifests, Rust constants and native checks
were already in place; this task adds the missing 2801 Python test classes and
the two reports.

## Changed files (this task)

- `_re/test_tp_player_1207.py` - added `TpPlayer2801Tests`; moved the
  `unittest.main()` guard to the end of the file so the 2103/2801 classes run
  under `python -m _re.test_tp_player_1207`.
- `_re/test_tp_bridge_1207.py` - parameterised
  `TpBridge2001Tests.STUB_BYTES` (was hard-coded `bridge._TP2001_STUB`) and
  added `TpBridge2801Tests`.
- `_re/test_back_command_1207.py` - added `BackCommand2801Tests`.
- `docs/builds/2801/pins-chat.md` - this report.
- `docs/builds/2801/native-hooks-chat.md` - the native hook report.

## 2801 exe verification

Read with `pefile` from the 2801 exe:

```text
sha256 bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2 size 64183808
tp_command.chat 0x14008a3a2 4885d20f845d040000
back_command.chat 0x14008a3bf 84c00f8541040000
god_mode.chat 0x14008a466 488d8424a0010000
god_mode.damage 0x1403aa330 415741564155
ud2_before_damage 0x1403aa320 0f0b
```

The 2301 chat chain moved as one block by delta `+0x114A0` (2301 chat-submit
`0x140078E70` -> 2801 `0x14008A310`; 2801 frame `sub rsp,0x698`, 2301
`0x5E8`). On 2801 the chat function keeps the client in `rbx` (`mov rbx,rcx`
at `0x14008A384`) and never writes `[rsp+0x70]`, where the 2301 handlers read
it; the 2801 native manifests use `PEBBLE_*_CLIENT_SLOT = 0x28`
(`JmpContext::rbx`). The Python 2001+ stub template already reads `rbx`.

## Pin table

`2301 VA` is the 2301 pin; `drift` is the status/candidate from
`docs/builds/2801/drift.md`; `2801 VA` and `2801 bytes or size` are the ported
row. Cave slots are relative to the named 2801 cave family in
`docs/builds/2801/caves.md`.

| mod | patch | 2301 VA | drift status | 2801 VA | cave slot | 2801 bytes or size | evidence |
|---|---|---:|---|---:|---|---|---|
| tp-command | stub | 0x14344AC00 | `cave` -> 0x14345C0A0 (zero-fill cave no longer free; cannot be byte-matched) | **0x143D3B800** | `reloc_tail` 0x143D3B800 + 0x0 | 0xEC bytes generated (236); cave 0x800 | 2801 `reloc_tail` = `.reloc` raw end 0x143D3B800 .. page end 0x143D3C000 (mapped zero tail, 2301 had 0x400); `build_pbmod.tp_command` generates the 236-byte stub starting at the tail. The 0xEC-byte stub ends at +0xEC (slash-prefix's 2801 helper region follows). `caves.md` line 90; `caves.py` `reloc_tail` 2801 |
| tp-command | player-stub | 0x1430077C0 | `cave` -> 0x143018C60 (zero-fill cave no longer free) | **0x143895EC0** | `rdata_tp_player_stub` 0x143895EC0 + 0x0 | 0xAE bytes generated (174); cave 0x180 | 2801 `rdata_tp_player_stub`: 0x143895EC0..0x143896040 (0x180, 0x501 run +0x381); exe bytes at 0x143895EC0 are zero. `caves.md` line 75; `TpPlayer2801Tests.test_2001_table_and_budgets` |
| tp-command | player-data | 0x14318C810 | `cave` -> 0x14319DCB0 (zero-fill cave no longer free) | **0x143A18FD0** | `rdata_tp_player_data` 0x143A18FD0 + 0x0 | 0x29 bytes generated (41); cave 0x30 | 2801 `.rdata` VA + VirtualSize = 0x143A18FD0; 2801 run is only 0x30 bytes (2301 0x130), the 0x29-byte MSG fits at +0. Exe bytes at 0x143A18FD0 are zero. `caves.md` lines 79, 117-132; `TpPlayer2801Tests.test_2801_layout` |
| tp-command | hook | 0x140078F02 | `moved` -> 0x14008A3A2 (8 normalized matches, k-mer 2/10; chat chain delta +0x114A0) | **0x14008A3A2** | function code (no cave) | original `4885d20f845d040000`; patch `e919bb800390909090` (9 bytes) | 2801 `0x14008A3A2 test rdx,rdx; je 0x14008A808` (epilogue); resume `0x14008A3AB` (`mov rsi,rax; mov rdi,rdx`); 2801 chat-submit `0x14008A310`; 2301 `0x140078E70 + 0x114A0`. `drift.md` line 47; `chat_chain_2801.c`, `chat_submit_2801.c`; `_TP2801` in `tp_bridge_1207.py` |
| god-mode | stub | 0x142626CD0 | `cave` -> 0x142626CD0 (zero-fill cave no longer free) | **0x142DCD850** | `text_padding` 0x142DCD4D0 + 0x380 | 0x1A1 bytes generated (417); cave 0xB30 | 2801 `text_padding` = 0x142DCD4D0..0x142DCE000 (0x130 file-backed zero + 0xA00 mapped tail; `.text` raw end 0x142DCD600). Stub at +0x380, flag at +0x19B = 0x142DCD9EB. `caves.md` line 70; `god_mode_1207._H2801`; `build_pbmod.god_mode` marks the stub `mapped: True` |
| god-mode | chat-hook | 0x140078FC6 | `moved` -> 0x140072536 (generic match, **not** the instruction) | **0x14008A466** | function code (no cave) | original `488d8424a0010000`; patch `e9e533d402909090` (8 bytes) | 2801 `0x14008A466 lea rax,[rsp+0x1a0]` (2301 was `lea rax,[rsp+0x190]`); resume `0x14008A46E` (`mov [rsp+0x420],rax`); epilogue `0x14008A808`. The whole chat chain shifted +0x114A0. `drift.md` line 49; `chat_chain_2801.c`; `GodMode2801CodeTests.test_2801_layout` |
| god-mode | damage-hook | 0x140306950 | `moved` -> 0x1403AA320 (8 normalized matches; candidate is **wrong**: 0x1403AA320 is a 2-byte `ud2` function `0f 0b` in front of the real entry) | **0x1403AA330** | function code (no cave) | original `415741564155`; patch `e95736a20290` (6 bytes) | 2801 `0x1403AA330 push r15; push r14; push r13`, frame `sub rsp,0x2d8` (2301 `0x3E8`); resume `0x1403AA336` (`push r12; push rsi; push rdi; push rbp; push rbx`). `drift.md` line 50; `damage_death_2801_real.c:17`; `GodMode2801ExeTests.test_2801_originals_match_the_exe` |
| god-mode | local-row-godmode | 0x142E392B4 | `unchanged` (weak: 2301 cave still mapped/zero; family moved) | **0x14372DE5C** | `rdata_padding` 0x14372DE5C + 0x00 | 16 zero bytes; patch `0700676f646d6f6465000000f4f969ff` | 2801 `rdata_padding` = 0x14372DE5C, 0x130 (0x187 run); god rows at +0/+0x10/+0x20; exe bytes at 0x14372DE5C are zero. `caves.md` line 82; `build_pbmod.god_mode` local rows |
| god-mode | local-row-god | 0x142E392C4 | `unchanged` (weak; family moved) | **0x14372DE6C** | `rdata_padding` + 0x10 | 16 zero bytes; patch `0300676f6400000000000000e4f969ff` | same table, row 1; handler 0x142DCD850 |
| god-mode | local-row-heal | 0x142E392D4 | `unchanged` (weak; family moved) | **0x14372DE7C** | `rdata_padding` + 0x20 | 16 zero bytes; patch `04006865616c000000000000d4f969ff` | same table, row 2; handler 0x142DCD850 |
| back-command | stub | 0x143127703 | `cave` -> 0x143127703 (zero-fill cave no longer free) | **0x1439B4573** | `rdata_back_stub` 0x1439B4573 + 0x0 | 0x2C3 bytes generated (707); cave 0x303 | 2801: the 0x303 run ends 2 bytes before `rdata_potlings` (0x1439B4878); left 64-byte context unique at 0x1439B4533. `caves.md` line 77 and line 105; `caves.py` `rdata_back_stub` 2801 |
| back-command | data | 0x143007700 | `cave` -> 0x143007700 (zero-fill cave no longer free) | **0x143895E00** | `rdata_back_data` 0x143895E00 + 0x0 | 0xB6 bytes generated (182); cave 0xC0 | 2801 `rdata_back_data` = the 0x501 run +0x2C1, right before `rdata_tp_player_stub`; exe bytes zero. `caves.md` line 78; `_DATA2801` = `_DATA2001` (base 16-aligned) |
| back-command | chat-hook | 0x140078F1F | `moved` -> 0x14008A3BF (unique normalized match with +-16-byte context) | **0x14008A3BF** | function code (no cave) | original `84c00f8541040000`; patch `e9afa19203909090` (8 bytes) | 2801 `0x14008A3BF test al,al; jne 0x14008A808`; resume `0x14008A3C7` (`cmp byte [rsi],0x2f`); epilogue `0x14008A808`; chat-submit `0x14008A310`. `drift.md` line 122; `_B2801` in `back_command_1207.py` |
| back-command | local-row-back | 0x142E392E4 | `unchanged` (weak; family moved) | **0x14372DE8C** | `rdata_padding` + 0x30 | 16 zero bytes; patch `04006261636b000000000000ef662800` | same 2801 table at 0x14372DE5C; row 0x14372DE5C + 0x30, handler `_B2801["TABLE_ENTRY"]`; `BackCommand2801Tests.test_2001_layout_and_hook` |
| back-command | local-row-kill | 0x142E392F4 | `unchanged` (weak; family moved) | **0x14372DE9C** | `rdata_padding` + 0x40 | 16 zero bytes; patch `04006b696c6c000000000000df662800` | same 2801 table at 0x14372DE5C; row + 0x40; `BackCommand2801Tests.test_2001_layout_and_hook` asserts rows at 0x14372DE8C/0x14372DE9C |

The shared handler-return router used by the `back-command` and `god-mode` stubs
moved too: 2301 `SHARED_ROUTER` `0x143419F38` -> 2801
`_SHARED_ROUTER_2801 = 0x143D05E64` (`slash_prefix_1207._H2801["SHARED_ROUTER_ADDRESS"]`,
`xdata_padding` 0x143D05DE4 + 0x80). It is owned by slash-prefix, not by these
three mods.

## Generated patch table (`build_pbmod` on the 2801 exe)

```text
tp-command 0.3.0  (target 2026122801)
  stub        0x143D3B800  len 236 (0xEC)  mapped=False
  player-stub 0x143895EC0  len 174 (0xAE)  mapped=False
  player-data 0x143A18FD0  len 41  (0x29)  mapped=False
  hook        0x14008A3A2  original 4885d20f845d040000  patch e919bb800390909090
god-mode 0.4.0
  stub        0x142DCD850  len 417 (0x1A1) mapped=True
  chat-hook   0x14008A466  original 488d8424a0010000  patch e9e533d402909090
  damage-hook 0x1403AA330  original 415741564155      patch e95736a20290
  local-row-godmode 0x14372DE5C  patch 0700676f646d6f6465000000f4f969ff
  local-row-god     0x14372DE6C  patch 0300676f6400000000000000e4f969ff
  local-row-heal    0x14372DE7C  patch 04006865616c000000000000d4f969ff
back-command 0.1.0
  stub        0x1439B4573  len 707 (0x2C3) mapped=False
  data        0x143895E00  len 182 (0xB6)  mapped=False
  chat-hook   0x14008A3BF  original 84c00f8541040000  patch e9afa19203909090
  local-row-back 0x14372DE8C  patch 04006261636b000000000000ef662800
  local-row-kill 0x14372DE9C  patch 04006b696c6c000000000000df662800
```

## Client-field table (2301 -> 2801)

All 2801 offsets are the `_B2801` values in `back_command_1207.py` and
`_H2801` in `god_mode_1207.py`. Evidence is `_re/offset_drift_2801.json`
(support counts) unless marked "decompile/instruction".

| role | 2301 | 2801 | evidence |
|---|---:|---:|---|
| DeathOrigin position (x,y,z f32) | 0x197A0 | 0x100B8 | 2801 DeathOrigin writer 0x1400520E0, `death_origin_2801.c:31`; stock `/back` reader `stock_back_2801.c:264-271` |
| DeathOrigin realm len (word the stub reads) | 0x197B0 | 0x10090 | `death_origin_2801.c:28`; `stock_back_2801.c:264-270` |
| DeathOrigin realm ptr | 0x197B8 | 0x10098 | `death_origin_2801.c:29`; `stock_back_2801.c:270` memcmp |
| DeathOrigin realm third word | - (not in `_B2301`) | 0x100A0 | `stock_back_2801.c:269` compares `[rdx+0x100A0]` with current realm length `[rdx+0xFD28]` |
| DeathOrigin float / byte fields | - (not in `_B2301`) | 0x100C4 / 0x100C8 / 0x100CC | `death_origin_2801.c:32-35` (not read by the stub) |
| current realm Option tag | 0x29E0 | 0xFD00 | `moves` 0x29e0 -> 0xfd00, support 36; `stock_back_2801.c:265-269` |
| current realm key ptr | 0x2A00 | 0xFD20 | `moves` 0x2a00 -> 0xfd20, support 24; `stock_back_2801.c:270` |
| current realm key len | 0x2A08 | 0xFD28 | `moves` 0x2a08 -> 0xfd28, support 24; `stock_back_2801.c:269-270` |
| position (player block) | 0x19EF4 | 0x1BC50 | `moves` support 55; `0x1403aa4ab movss xmm8,[rsi+0x1bc50]` |
| previous position | 0x19F00 | 0x1BC5C | `moves` support 8 |
| velocity | 0x19F0C | 0x1BC68 | `moves` support 8 |
| health | 0x19F48 | 0x1BCAC | `moves` support 9; `0x1403aa3c8`, `0x1403aabc6` |
| hurt cooldown | 0x19F50 | 0x1BCB4 | `moves` support 3; `0x1403aa3ab movss xmm0,[rsi+0x1bcb4]` |
| dead | 0x19FB0 | 0x1BD14 | `moves` support 27; `0x1403aa3a2 cmp byte [rcx+0x1bd14],0` |
| fly capability | 0x1A541 | 0x1C299 | `moves` support 29 |
| fly toggle | 0x1A542 | 0x1C29A | `moves` support 20 |
| realm kind (Hall = 1) | 0xB510 | 0x40D0 | `moves` support 74; `docs/builds/2801/pins-chat-b.md` |
| god flag byte | 0x142626E6B | 0x142DCD9EB | stub 0x142DCD850 + `FLAG_OFFSET` 0x19B |
| damage function frame | 0x3E8 | 0x2D8 | `0x1403aa33c sub rsp,0x2d8` |
| chat-submit frame | 0x5E8 | 0x698 | `0x14008a31c sub rsp,0x698` |

## Test totals

Command run (Python only, no cargo, no game launch):

```text
python -m unittest _re.test_tp_player_1207 _re.test_tp_bridge_1207 _re.test_back_command_1207 _re.test_god_mode_1207
Ran 120 tests in 2.802s
OK
EXIT=0
```

Per module:

- `_re.test_tp_player_1207 _re.test_tp_bridge_1207 _re.test_back_command_1207`:
  **Ran 84 tests ... OK** (baseline before the change: 63 tests OK; +21 new:
  `TpPlayer2801Tests` 6, `TpBridge2801Tests` 4, `BackCommand2801Tests` 11).
- `_re.test_god_mode_1207`: **Ran 36 tests ... OK** (already had
  `GodMode2801CodeTests` / `GodMode2801ExeTests`).

The 2801 classes emulate the generated 2801 stubs in the existing unicorn
harnesses, including the relocated-base cases, and the back-command class maps
the 2801 printer page with a 0x2000 window (0x1403C5F60 is 0xA0 bytes before
the page end), matching the successor-page workaround in
`_re/test_slash_prefix_1207.py:1723-1732`.

## Unresolved / not verified

- Not launched in game (per the brief); no live verification of the 2801
  commands.
- The 2801 cave families used here are `status="proposed"` in `caves.py`; the
  runtime cave audit (`RUNTIME_VERIFIED["2801"]`) is empty.
- No cargo build/test was run in this task (another agent owns the native DLL
  build).
- The brief's cause page `0x142EBDE000` has one extra hex digit:
  `0x142EBDE7D & ~0xFFF = 0x142EBD000` and `0x142EBD000 + 0xE7D = 0x142EBDE7D`
  (the 2801 exe at 0x142EBDE7D reads `void`). `BackCommand2801Tests` derives
  `CAUSE`/`CAUSE_OFFSET` from `_B2801["CAUSE"]`, so the page is 0x142EBD000
  and the offset is 0xE7D.
