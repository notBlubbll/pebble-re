# 2801 pin table - god-mode (chat + damage)

Port of the `god-mode` mod (`mods/clientside/src/god_mode_1207.py`,
`.godmode` / `.god` damage immunity and `.heal`) from build 2301
(`2026122301`) to build 2801 (`2026122801`).

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, PE timestamp 1798602158, ImageBase `0x140000000`.
Every `original` below was read from that exe with pefile and compared byte for
byte. Zword evidence is in `_re/decompiled/zword/2801/`
(`chat_chain_2801.c`, `chat_submit_2801.c`, `damage_death_2801_real.c`,
`chat_printer_2801.c`).

## Changed files

- `mods/clientside/src/god_mode_1207.py` - added `_2801_SHA256`, `_H2801`,
  `_STUB_2801`, `make_stub_2801`, `make_chat_jump_2801`,
  `make_damage_jump_2801`, `BUILDS["2801"]`; `_build_stub` now emits the
  active table's `CHAT_ORIGINAL` instead of a hard-coded `lea rax,[rsp+0x190]`.
- `mods/native/pebble_native/manifest/god_mode-2801.json` - new per-build
  override for `god_mode.damage` (builds `["2801"]`, `_2801` exports).
- `mods/native/pebble_native/manifest/god_mode_chat-2801.json` - new
  per-build override for `god_mode.chat` (builds `["2801"]`, `_2801` exports,
  `slots`).
- `mods/native/pebble_native/src/mods/god_mode.rs` - `_2801` constants,
  `PEBBLE_GOD_MODE_FLAG_VA_2801`, 2801 handler/trampoline/slot/seam and tests.
- `mods/native/pebble_native/src/mods/god_mode_chat.rs` - `_2801` constants,
  `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT`, `register_at`, 2801 handler/trampoline
  slots/seam and tests.
- `_re/native_checks/god_mode.py` - `god_mode.damage@2801`,
  `god_mode.flag-address` 2801 case.
- `_re/native_checks/god_mode_chat.py` - `god_mode.chat@2801`.
- `_re/test_god_mode_1207.py` - `GodMode2801CodeTests`,
  `GodMode2801ExeTests`; moved the `unittest.main()` guard to the end of the
  file so the 2103/2301/2801 classes below it also run under
  `python -m _re.test_god_mode_1207`.
- `docs/builds/2801/pins-chat-b.md` - this report.
- `docs/builds/2801/native-hooks-chat-b.md` - the native hook report.

## Pin table

`2301 VA` is the pin in the 2301 table; `drift` is the status/candidate from
`docs/builds/2801/drift.md` (with the correction where the candidate was not
the actual instruction); `2801 VA` and `2801 bytes` are the ported row.

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| god-mode | stub | 0x142626CD0 | `cave` -> 0x142626CD0 (2301 cave no longer free; zero-fill cave has no identity) | **0x142DCD850** | `00` (0x130 zero file-backed head at 0x142DCD4D0, then mapped zero tail) | no .pdata function; `text_padding` = 0x142DCD4D0 + 0x380 | 2801 `text_padding` cave 0x142DCD4D0..0x142DCE000 (0xB30, 0x130 file-backed + 0xA00 mapped tail); slash-prefix 2801 helper ends at 0x142DCD843 (`0x142DCD830 + 0x13`), so the 0x1A1-byte god-mode stub fits at +0x380 and the flag at +0x19B (0x142DCD9EB) stays inside it. `docs/builds/2801/caves.md`; `build_pbmod.god_mode` marks the stub patch `mapped: true`; `GodMode2801ExeTests.test_2801_caves_are_zero_in_the_file` |
| god-mode | chat-hook | 0x140078FC6 | `moved` -> 0x140072536 (generic match, NOT the instruction) | **0x14008A466** | `488d8424a0010000` (`lea rax,[rsp+0x1a0]`) | 0x14008A310..0x14008CA0D (`sub_14008a310`, chat-submit) | The whole 2301 chat chain moved as one block with delta `+0x114A0`; 2801 chat-submit is `0x14008A310` (2301 `0x140078E70`), frame `sub rsp,0x698` (2301 `0x5E8`). 2801 disassembly: `0x14008a3ab mov rsi,rax; mov rdi,rdx`, `0x14008a3bf test al,al; jne 0x14008a808` (dispatcher hit), `0x14008a3c7 cmp byte [rsi],'/'; jne 0x14008a466` (plain-chat path), `0x14008a466 lea rax,[rsp+0x1a0]` (`48 8d 84 24 a0 01 00 00`), `0x14008a46e mov [rsp+0x420],rax`, `0x14008a808 movaps xmm6,[rsp+0x5f0]` (epilogue). Decompile `_re/decompiled/zword/2801/chat_chain_2801.c` and `chat_submit_2801.c` (`uint64_t sub_14008a310(uint8_t *rcx, uint8_t *rdx, uint64_t r8)` calling `sub_1403c5f60`). The client is in `rbx` (`mov rbx,rcx` at 0x14008A384); the function never writes `[rsp+0x70]` before the hook |
| god-mode | damage-hook | 0x140306950 | `moved` -> 0x1403AA320 (8 normalized matches; candidate is WRONG - 0x1403AA320 is a 2-byte `ud2` function `0f 0b` in front of the real entry) | **0x1403AA330** | `415741564155` (`push r15; push r14; push r13`) | 0x1403AA330..0x1403ACB86 (0x2856) `sub_1403aa330` | 2801 `0x1403aa330 push r15; push r14; push r13; ... sub rsp,0x2d8` (2301 `0x140306950`, frame `0x3E8`), resume `0x1403AA336` = `push r12; push rsi; push rdi; push rbp; push rbx; sub rsp,...`. Same early guard as 2301: `0x1403aa39b test edx,edx; jle 0x1403aa3d1`, `0x1403aa3a2 cmp byte [rcx+0x1bd14],0; jne`, `0x1403aa3ab movss xmm0,[rsi+0x1bcb4]; xorps xmm1,xmm1; ucomiss xmm0,xmm1; ja`. Decompile `_re/decompiled/zword/2801/damage_death_2801_real.c:17` |
| god-mode | local-row-godmode | 0x142E392B4 | `cave` (unchanged test was the 2301 address) | **0x14372DE5C** | `00000000000000000000000000000000` (row 0) | `rdata_padding` 0x14372DE5C + 0x00 | `docs/builds/2801/caves.md`: 2801 `rdata_padding` 0x14372DE5C (0x130; 0x187 zero run); god-mode rows at +0/+0x10/+0x20 (slash-prefix table rows), handler 0x142DCD850. Generated row patch `0700676f646d6f6465000000f4f969ff` |
| god-mode | local-row-god | 0x142E392C4 | `cave` | **0x14372DE6C** | `00000000000000000000000000000000` (row 1) | `rdata_padding` + 0x10 | same table, row 1; generated patch `0300676f6400000000000000e4f969ff` |
| god-mode | local-row-heal | 0x142E392D4 | `cave` | **0x14372DE7C** | `00000000000000000000000000000000` (row 2) | `rdata_padding` + 0x20 | same table, row 2; generated patch `04006865616c000000000000d4f969ff` |

The stub's command path jumps to slash-prefix's shared handler-return router,
which also moved: 2301 `SHARED_ROUTER` `0x143419F38` -> 2801 `0x143D05E64`
(`slash_prefix_1207._H2801["SHARED_ROUTER_ADDRESS"]`, `xdata_padding`
0x143D05DE4 + 0x80). `_H2801["SHARED_ROUTER"]` takes it from slash-prefix's
2801 table so both modules agree.

## Python stub replay fix

`god_mode_1207._build_stub` used to emit the literal 8 bytes
`488d842490010000` (`lea rax,[rsp+0x190]`) on the replay path.  It now emits
`h["CHAT_ORIGINAL"].hex()` of the active table, so 2801 replays
`lea rax,[rsp+0x1a0]` (`488d8424a0010000`) before jumping to `CHAT_NEXT`
(0x14008A46E).

The 1602/2001/2103/2301 tables all still carry `488d842490010000`, and the
first three stubs are byte-identical before and after the change:

| table | stub length | SHA-256 (unchanged) |
|---|---:|---|
| `_STUB_2001` | 416 | `a66f703893189055194c5922b083cdb87731d7d438cf8bd41b6c572f4f24d96b` |
| `_STUB_2103` | 417 | `e072393ff317aede4856908eaab76ad06fe18eb3fe86a8d5ee7753c0e29167fe` |
| `_STUB_2301` | 417 | `96f36c4a190635c1d6374cacb8462ee8a61c58b86eeef218327c2c232c33065b` |
| `_STUB_2801` (new) | 417 | `cc0b45202ea507e17c86f85285321ee85a9f1690b62a25fee655393620f4b754` |

## 2801 client-struct offsets used

From `docs/builds/2801/offsets.md` / `_re/offset_drift_2801.json` unless marked
"instruction", where the value comes from the 2801 instruction itself.

| role | 2301 | 2801 | evidence |
|---|---:|---:|---|
| realm kind (Hall = 1) | 0xB510 | 0x40D0 | offsets.md row 46: 0xB510 -> 0x40D0, 74 supports; hub_portal/hub_arena_pvp/slash_prefix also use 0x40D0 |
| health | 0x19F48 | 0x1BCAC | offsets.md row 728: 0x19F48 -> 0x1BCAC, 9 supports; instruction `0x1403aa3c8 cmp dword [rsi+0x1bcac],3` and `0x1403aabc6 mov eax,[rsi+0x1bcac]` |
| dead | 0x19FB0 | 0x1BD14 | offsets.md row 232: 0x19FB0 -> 0x1BD14, 27 supports; instruction `0x1403aa3a2 cmp byte [rcx+0x1bd14],0` |
| position (x,y,z f32) | 0x19EF4 | 0x1BC50 | offsets.md row 66: 0x19EF4 -> 0x1BC50, 55 supports; instruction `0x1403aa4ab movss xmm8,[rsi+0x1bc50]` (read only by a registered damage exemption such as hub_arena_pvp) |
| flag byte | 0x142626E6B | 0x142DCD9EB | stub 0x142DCD850 + `FLAG_OFFSET` 0x19B |
| damage frame | 0x3E8 | 0x2D8 | instruction `0x1403aa33c sub rsp,0x2d8` (2301 `0x14030695c sub rsp,0x3e8`) |
| chat frame | 0x5E8 | 0x698 | instruction `0x14008a31c sub rsp,0x698` (2301 `0x140078e7c sub rsp,0x5e8`) |

## Verification

- `python -m _re.test_god_mode_1207`: **Ran 36 tests ... OK** (exit 0).
  Includes `GodMode2801CodeTests.test_2801_layout`,
  `test_2801_manifests_match_the_table`,
  `test_2801_stub_replays_its_own_chat_original`, the 5 inherited
  GodMode2001CodeTests cases run against the 2801 table (chat toggle/heal/pass,
  damage early return/prologue replay, Hall immunity), and
  `GodMode2801ExeTests.test_2801_originals_match_the_exe` /
  `test_2801_caves_are_zero_in_the_file` (read the real 2801 exe).
- `python -m _re.test_native_mods`: Ran 71 tests, FAILED (failures=11); every
  failure is `ProfileSaveSitesTests` `profile_save.*` (known unrelated, the
  brief's pre-existing failures). No god_mode failure.
- `cargo test --release god_mode` in `mods/native/pebble_native` with
  `PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`:
  **34 passed; 0 failed** (exit 0). The same 34 tests also pass with
  `PEBBLE_EXTRA_MODS=''` in a separate `CARGO_TARGET_DIR`.
- `python -m _re.native_check` for the god_mode checks (1602/2103/2301/2801):
  **result: PASS**, 1916 PASS lines, 0 FAIL.
- `build_pbmod.god_mode(2801 exe, "2801")` builds 6 patches:
  `stub` 0x142DCD850 (mapped), `chat-hook` 0x14008A466 (`e9e533d402909090`),
  `damage-hook` 0x1403AA330 (`e95736a20290`), `local-row-godmode/god/heal`
  at 0x14372DE5C/6C/7C.
- Launcher dry run (the brief's command with `PEBBLE_EXTRA_MODS` set and
  `--native-mods all`): `native_mods.verify_sites` fails only on other groups'
  hooks - `chat_notice.dispatch` (0x140341aa1) and `hub_potlings.immune`
  (0x140ce211f); no god-mode hook or patch is named. `verify_sites` on
  `god_mode.damage` + `god_mode.chat` for build 2801 alone returns 2.

## Unverified / open

- Not launched in game (per the brief). Damage immunity, `.godmode`/`.god`
  and `.heal` on 2801 are not exercised live.
- The `text_padding` and `rdata_padding` cave families are `status="proposed"`
  in `caves.py` and `RUNTIME_VERIFIED["2801"]` is empty: the runtime cave
  audit on a live 2801 client is still pending.
- The full launcher dry run cannot finish until the other groups' 2801 hooks
  (`chat_notice.dispatch`, `hub_potlings.immune`) are fixed.
