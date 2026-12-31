# 2801 pin table - unlock family, auto-reconnect, no-splash

Port of `creative-unlocker`, `test-realm`, `tpa-unlocker` (all from
`mods/clientside/src/unlock_1207.py`), `auto-reconnect`
(`mods/clientside/src/auto_reconnect_1207.py`) and `no-splash`
(`mods/clientside/src/no_splash_1602.py`) from build 2301 (`2026122301`) to
build 2801 (`2026122801`).

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, PE timestamp 1798602158. Every `original` below was read from
that exe with pefile and compared byte for byte. Zword store:
`%LOCALAPPDATA%\Temp\opencode\zword\2801-unlock`; cited decompilations are in
`_re/decompiled/zword/2801/`.

## Changed files

- `mods/clientside/src/unlock_1207.py` - added `_2801_SHA256` and
  `BUILDS["2801"]` with the three per-mod tables.
- `mods/clientside/src/auto_reconnect_1207.py` - added `BUILDS["2801"]`.
- `mods/clientside/src/no_splash_1602.py` - added `BUILDS["2801"]`.
- `_re/test_clientside_unlock_1207.py` - added 2801 to `OVERLAY_EXES`, added
  `Build2801Tables` (2301 key-set parity + 2801 creative-inventory constants).
- `_re/test_no_splash.py` - added `Build2801Tests`; made the pre-existing
  `Build2001Tests.test_2001_exe_patch_verifies` hash-check its exe like the
  2103 test already did (without it, `builds.by_id("2001").find_exe()`
  resolves to the installed 2301 exe and the test failed with
  `2026122301 != 2026122001` before this port).
- `_re/test_auto_reconnect.py` - new: 2301 table, 2801 table and 2801 exe
  verification (there was no auto-reconnect test to extend).
- `_re/decompiled/zword/2801/unlock_*.c` - Zword evidence cited below.
- `_re/test_test_realm.py` - unchanged: it tests
  `mods/private_server/commands/test_realm.py` (server paging) and has no
  build-specific cases. It passes unchanged.

## 2801 client-struct offsets used by these patches

From `_re/offset_drift_2801.json` unless marked "instruction", where the
value comes from the 2801 instruction itself (the map did not cover it).

| role | 2301 | 2801 |
|---|---:|---:|
| creative_mode | 0xFB9C | 0xD814 |
| creative latch | 0xFB9D | 0xD815 |
| operator_flag | 0xFB9F | 0xD817 |
| creative gate tail | 0xFBA0 | 0xD818 (instruction `0x140523E89 cmp [rdx+0xD818],0`) |
| time_permission | 0xB062 | 0x3DEA |
| test_owner | 0xAF40 | 0xB4D0 |
| mirror_capability | 0xB508 | 0x40C8 |
| home mirror state | 0xB510 | 0x40D0 |
| creative gate field | 0x1A541 | 0x1C299 |
| creative gate field | 0x1A542 | 0x1C29A |
| creative gate field | 0x108E0 | 0x77A8 |
| creative gate field | 0xB768 | 0xB758 |
| creative gate field | 0xB728 | 0x4300 |
| creative gate field | 0xB748 | 0x4320 |
| creative gate field | 0xAF41 | 0xB4D1 |
| creative gate field | 0xAF43 | 0xB4D3 |
| creative gate field | 0xB720 | 0x42F8 |
| creative gate field | 0x92D8 | 0x3C58 |

Note: `docs/builds/2801/offsets.md` still carries a stale heading ("2301
displacement migration map ... from the 2103 and 2301 exes"); its data and
`_re/offset_drift_2801.json` (`old` = installed 2301 exe, `new` = 2801 exe)
are the 2301 -> 2801 mapping and match the 2801 instructions.

## Pin table

`2301 VA` is the pin in the 2301 table; `drift` is the status/candidate from
`docs/builds/2801/drift.md` (with the correction where the candidate was not
the actual instruction); `2801 VA` and `2801 bytes` are the ported row.

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| creative-unlocker | operator-block-creative | 0x1403ff93f | moved -> 0x1404b05df (wrong: that is the preceding `movzx`) | 0x1404b05e8 | `7548` | 0x1404b0020..0x1404b35a9 | 2801 `movzx eax,byte [rbx+0xd814]; cmp al,1; jne 0x1404b0632`; 2301 `movzx eax,byte [rbx+0xfb9c]; cmp al,1; jne 0x1403ff989`; `unlock_dispatcher.c:203-204` |
| creative-unlocker | operator-block-flag | 0x1403ff948 | moved -> 0x1404b05e8 (wrong: that is the previous `jne`) | 0x1404b05f1 | `743f` | 0x1404b0020..0x1404b35a9 | 2801 `cmp byte [rbx+0xd817],0; je 0x1404b0632`; 2301 `[rbx+0xfb9f]`; `unlock_dispatcher.c:227` |
| creative-unlocker | day-night-creative | 0x1403ffefb | moved -> 0x1404b14a8 (wrong: unrelated code) | 0x1404b0baa | `742e` | 0x1404b0020..0x1404b35a9 | 2801 `/night` compare at 0x1404b0b8e, then `cmp byte [rbx+0xd814],1; je 0x1404b0bda` at 0x1404b0ba3/0x1404b0baa; 2301 `[rbx+0xfb9c]`; `unlock_dispatcher.c:1957-1958` |
| creative-unlocker | time-weather-mode | 0x1403fff29 | ambiguous -> 0x1400016e6, 0x140001601, 0x1400015fc (noise) | 0x1404b0bd8 | `742d` | 0x1404b0020..0x1404b35a9 | 2801 `/time` + `/weather` compares at 0x1404b0bae..0x1404b0bcf, then `cmp byte [rbx+0xd814],0; je 0x1404b0c07` at 0x1404b0bd1/0x1404b0bd8; 2301 `[rbx+0xfb9c]`; `unlock_dispatcher.c:1954-1955` |
| creative-unlocker | time-weather-permission | 0x1403fff32 | moved -> 0x1404b14df (wrong) | 0x1404b0be1 | `7524` | 0x1404b0020..0x1404b35a9 | 2801 `cmp byte [rbx+0x3dea],1; jne 0x1404b0c07` at 0x1404b0bda/0x1404b0be1; 2301 `[rbx+0xb062]`; 0xb062->0x3dea; `unlock_dispatcher.c:1961` |
| creative-unlocker | visit-mirror | 0x14040013d | moved -> 0x1404b0e02 | 0x1404b0e02 | `0f84cb210000` | 0x1404b0020..0x1404b35a9 | VA correct, branch displacement changed from 2301 `0f842c1f0000`; 2801 `/visit` compare at 0x1404b0de2..0x1404b0df5, then `cmp byte [rbx+0x40c8],0; je 0x1404b2fd3` at 0x1404b0dfb/0x1404b0e02; `unlock_dispatcher.c:2096` |
| creative-unlocker | local-dispatch-in-test-realm | 0x1403fff52 | moved -> 0x1404b14ff (wrong) | 0x1404b0c01 | `0f84d8000000` | 0x1404b0020..0x1404b35a9 | 2801 `test al,al; je 0x1404b0cdf` after `call 0x141fd2d70` at 0x1404b0bff/0x1404b0c01 (2301 `je 0x140400030` after the same `test al,al`); patch `e9d900000090` == jmp 0x1404b0cdf (same replacement bytes as 2301) |
| creative-unlocker | creative-inventory-gate-1 | 0x14046c76e | moved -> 0x140523dce | 0x140523dce | `0f85d1000000` | 0x140523d50..0x1405241bb | chain spacing identical to 2301; 2801 tests `[rdx+0xd814]!=1`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-2 | 0x14046c77b | moved -> 0x140523ddb | 0x140523ddb | `0f84c4000000` | 0x140523d50..0x1405241bb | 2801 `[rdx+0x1c299]==0`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-3 | 0x14046c788 | moved -> 0x140523de8 | 0x140523de8 | `0f85b7000000` | 0x140523d50..0x1405241bb | 2801 `[rdx+0x1c29a]!=0`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-4 | 0x14046c795 | moved -> 0x140523df5 | 0x140523df5 | `0f85aa000000` | 0x140523d50..0x1405241bb | 2801 `[rdx+0x77a8]!=0`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-5 | 0x14046c7a5 | moved -> 0x140523e05 | 0x140523e05 | `0f859a000000` | 0x140523d50..0x1405241bb | 2801 `[rdx+0xb758]!=-1`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-6 | 0x14046c7b5 | moved -> 0x140523e15 | 0x140523e15 | `0f858a000000` | 0x140523d50..0x1405241bb | 2801 `[rdx+0x4300]!=-1`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-7 | 0x14046c7c5 | moved -> 0x140523e25 | 0x140523e25 | `757e` | 0x140523d50..0x1405241bb | 2801 `[rdx+0x4320]!=-1`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-8 | 0x14046c7ce | moved -> 0x140523e2e | 0x140523e2e | `7575` | 0x140523d50..0x1405241bb | 2801 `[rdx+0xb4d1]!=0`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-9 | 0x14046c7d7 | moved -> 0x140523e37 | 0x140523e37 | `756c` | 0x140523d50..0x1405241bb | 2801 `[rdx+0xb4d3]!=0`; `unlock_creative_inventory.c:33` |
| creative-unlocker | creative-inventory-gate-10 | 0x14046c7ec | moved -> 0x140523e4c | 0x140523e4c | `7457` | 0x140523d50..0x1405241bb | 2801 `[rdx+0xd815]==1`, helper `sub_141fd2d70(rdx+0x3ec0)`; `unlock_creative_inventory.c:37-51` |
| creative-unlocker | creative-inventory-gate-11 | 0x14046c7fb | moved -> 0x140523e5b | 0x140523e5b | `7448` | 0x140523d50..0x1405241bb | 2801 `test al,al; je deny` after `sub_141fd2d70`; `unlock_creative_inventory.c:47` |
| creative-unlocker | creative-inventory-gate-12 | 0x14046c80a | moved -> 0x140523e6a | 0x140523e6a | `750b` | 0x140523d50..0x1405241bb | 2801 `cmp eax,-1; jne` path A of the home/realm discriminant; `unlock_creative_inventory.c:47` |
| creative-unlocker | creative-inventory-gate-13 | 0x14046c815 | moved -> 0x140523e75 | 0x140523e75 | `742e` | 0x140523d50..0x1405241bb | 2801 `cmp dword [rdx+0x40d0],-1; je deny` path B; `unlock_creative_inventory.c:38-41` |
| creative-unlocker | creative-inventory-gate-14 | 0x14046c81e | moved -> 0x140523e7e | 0x140523e7e | `7525` | 0x140523d50..0x1405241bb | 2801 `cmp byte [rdx+0x42f8],1; jne deny`; `unlock_creative_inventory.c:52` |
| creative-unlocker | creative-inventory-gate-15 | 0x14046c827 | moved -> 0x140523e87 | 0x140523e87 | `741c` | 0x140523d50..0x1405241bb | between gate-14 and gate-16 in the same 9/9-byte chain; 2801 `cmp byte [rdx+0x3c58],0; je deny`; `unlock_creative_inventory.c:52` |
| creative-unlocker | creative-inventory-gate-16 | 0x14046c830 | moved -> 0x140523e90 | 0x140523e90 | `7413` | 0x140523d50..0x1405241bb | 2801 `cmp byte [rdx+0xd818],0; je deny`; `unlock_creative_inventory.c:52` |
| creative-unlocker | creative-inventory-hard-deny-1 | 0x14046c89c | moved -> 0x140523efc | 0x140523efc | `74a7` | 0x140523d50..0x1405241bb | 2801 `cmp r15d,0x13a; je 0x140523ea5` (MINECART); `unlock_creative_inventory.c:72` |
| creative-unlocker | creative-inventory-hard-deny-2 | 0x14046c885 | moved -> 0x140523ee5 | 0x140523ee5 | `48ba0100580182000000` | 0x140523d50..0x1405241bb | 2801 `movabs rdx,0x8201580001; bt rdx,rax` (WIZARD_HAT bitmap); patch clears bit 0, same as 2301; `unlock_creative_inventory.c:68` |
| test-realm | test-realm-owner-gate | 0x1401a2970 | moved -> 0x1401f0f50 (wrong function) | 0x1401f13b0 | `7514` | 0x1401f13a0..0x1401f1528 | 2801 /test handler `cmp byte [rcx+0xb4d0],1; jne` at 0x1401f13a9/0x1401f13b0 (2301 `[rcx+0xaf40]`); called from dispatcher 0x1404b0cd5; `unlock_test_handler.c:3` |
| test-realm | test-realm-owner-pong | 0x1403e645c | ambiguous -> 0x140491554, 0x140491567, 0x14049158b (noise) | 0x14048f6cc | `48b904005453455442504839c8` | 0x140473bf0..0x1404afbb9 | 2801 server-message dispatch: identical `movabs rcx,0x5042544553540004; cmp rax,rcx; je 0x140492f48`, target 0x140492f4d `mov byte [rax+0xb4d0],1`; next compare is PBTIER\x04 at 0x14048f6df; echo constant PBTEST\x03 at 0x14048cd6b; replacement unchanged (`48 89 c1 48 c1 e9 08 81 f9 00 54 53 45`) |
| tpa-unlocker | tpa-mirror-gate | 0x1401053ce | ambiguous -> 0x1400016e6, 0x140001601, 0x1400015fc (noise) | 0x140133efe | `740a` | 0x140133ee0..0x14013421c | 2801 /tpa handler `cmp byte [rcx+0x40c8],0; je 0x140133f0a` at 0x140133ef7/0x140133efe (2301 `[rcx+0xb508]`); `unlock_tpa_handler.c:4` |
| tpa-unlocker | tpa-send-helper-mirror-gate | 0x1401058e2 | moved -> 0x140134412 | 0x140134412 | `7518` | 0x1401343e0..0x1401345ae | 2801 `cmp byte [rcx+0x40c8],0; jne 0x14013442c` at 0x14013440b/0x140134412; `unlock_tpa_send_helper.c:19` |
| tpa-unlocker | visit-helper-mirror-gate | 0x140105a8d | not_found | 0x1401345bd | `80b9c8400000017522` | 0x1401345b0..0x14013472c | 2801 `cmp byte [rcx+0x40c8],1; jne 0x1401345e8` at 0x1401345bd/0x1401345c4, 9-byte masked hit (`80 B9 C8 40 00 00 01 75 22`), patch 9 NOPs; `unlock_visit_helper.c:11` |
| tpa-unlocker | home-mirror-gate | 0x14040101b | ambiguous -> 0x1400016e6, 0x140001601, 0x1400015fc (noise) | 0x1404b1fa5 | `7418` | 0x1404b0020..0x1404b35a9 | 2801 `/home` handler `cmp dword [rbx+0x40d0],1; je 0x1404b1fbf` at 0x1404b1f9e/0x1404b1fa5 (2301 `[rbx+0xb510]`); patch `74 18` -> `eb 18`; `unlock_dispatcher.c:2121` |
| tpa-unlocker | friends-panel-mirror-flag | 0x14040ec9c | not_found | 0x1404c0f19 | `0fb6b8c8400000` | 0x1404b9f40..0x1404c5302 | 2801 `movzx edi,byte [rax+0x40c8]` (7 bytes; 2301 had 8-byte `movzx r15d`) followed by `mov byte [rsp+0x20],dil`; unique occurrence of `0fb6b8c8400000`; patch `bf010000009090` = `mov edi,1; nop; nop` (same effect as 2301's `mov r15d,1`) |
| tpa-unlocker | friends-panel-mirror-gate | 0x14041223b | not_found | 0x1404c385b | `80b8c840000000` | 0x1404b9f40..0x1404c5302 | same 2801 function as the flag; `cmp byte [rax+0x40c8],0; jne 0x1404c3880`; unique occurrence of `80b8c840000000`; patch last byte `00` -> `ff` (same as 2301) |
| auto-reconnect | retry-never-expires | 0x1403d1756 | moved -> 0x140475317 | 0x140475317 | `766c` | 0x140473bf0..0x1404afbb9 | 2801 `cmp rax,0x3b; jbe 0x140475385` at 0x140475313/0x140475317; context `4883f83b766c` occurs once in 2801; patch `766c` -> `eb6c` |
| auto-reconnect | disconnect-never-expires | 0x1403ed398 | moved -> 0x140497206 | 0x140497206 | `7664` | 0x140473bf0..0x1404afbb9 | 2801 `cmp rax,0x3b; jbe 0x14049726c` at 0x140497202/0x140497206; context `4883f83b7664` occurs once in 2801; patch `7664` -> `eb64` |
| no-splash | hide-splash-window | 0x140ccd936 | moved -> 0x141e412d6 | 0x141e412d6 | `41b900008090` | 0x141e41200..0x141e419c3 | 2801 `CreateWindowExW(0x88, ..., 0x90800000, ...)`; `mov r9d,0x90800000` at 0x141e412d6, pattern occurs once in 2801; patch `41b900008080` clears WS_VISIBLE; `unlock_splash.c:50` |

## Creative-inventory catalogue

The 2801 function at 0x140523d50 has the same shape as 2301's 0x14046c6f0
(deny block 0x140523ea5). Its catalogue base is loaded by `lea
r8,[rip+0x31f5af0]` at 0x140523eb9 -> 0x1437199b0 (`unlock_creative_inventory.c:76`
uses `g_1437199b0`), and the entry id at +0x50 runs 1..815
(`CREATIVE_INVENTORY_ITEM_COUNT = 815`; 2301 was 755). The 16 gate branch
deltas are identical to 2301 (+0x0D, +0x0D, +0x0D, +0x10, +0x10, +0x10, +0x09,
+0x09, +0x15, +0x0F, +0x0F, +0x0B, +0x09, +0x09, +0x09).

## Verification

- Byte-level: every `original` was read from the 2801 exe with pefile; the
  `Build2801Tables`, `Build2801Tests` (no-splash) and `Build2801Tests`
  (auto-reconnect) tests verify all 36 rows against the 2801 exe.
- `python -m unittest _re.test_clientside_unlock_1207 _re.test_test_realm
  _re.test_no_splash _re.test_auto_reconnect` -> `Ran 46 tests ... OK
  (skipped=17)` (the skips are the 1602/2001/2103 exes that are absent or
  shadowed by the installed 2301 exe).
- `build_pbmod.default_mods(source, extra_mods=False, build='2801')` +
  `pbmod.apply_mods` -> 5 built mods, 36 applied patches:
  creative-unlocker 25, test-realm 2, tpa-unlocker 6, no-splash 1,
  auto-reconnect 2. `builds.by_id("2801").find_exe()` resolved to
  `C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe`
  (same SHA-256 as the TEMP copy).
- Launcher dry run with the brief's command and `--native-mods all`:
  `pbmod.apply_mods` accepted all 36 patches, then the run failed later in
  `native_mods.verify_sites` on other groups' native hook rows only
  (`chat_notice.dispatch`, `hub_potlings.immune`, `hub_preview.section_count`,
  `hub_preview.section_draw`, `hub_preview.section_block`,
  `hub_preview.section_fog_near`, `hub_preview.section_fog_far`,
  `hub_snowman.hall_gate`). None of those are in this task's files.
- Launcher dry run with `--no-native` (same env/exe):
  `Verified 36 patches from 5 mod(s), skipped 17`; the skipped list is
  v-trigger, tp-command, god-mode, slash-prefix, pose-motion, chat-channels,
  styled-chat-format, summon-1602, back-command and the 8 znw extra mods -
  none of our 5 mods.

## Unverified / open

- No live client was launched (per brief); compatibility of the patched
  branches with the 2801 runtime behavior (creative ui, /test owner switch,
  PBTEST pong, mirror gates, reconnect, splash) is not exercised in-game.
- `test-realm-owner-pong` and the two auto-reconnect sites live inside the
  245 KB function 0x140473bf0..0x1404afbb9; they were verified by exact
  instruction disassembly and unique byte contexts rather than by decompiling
  the whole function.
- The friends-panel function 0x1404b9f40..0x1404c5302 has
  `zword function-at` unresolved ("instruction sequence not reached" in
  Zword's function index); its ownership comes from `.pdata` and its two
  sites from capstone disassembly, byte uniqueness, and the matching 2301
  function 0x1404089c0 (which held both the 2301 flag and gate sites).
- `docs/builds/2801/offsets.md` has a stale 2301/2103 heading, and some
  values (e.g. 0xFBA0 -> 0xD818) are absent from
  `_re/offset_drift_2801.json`; those were read directly from the 2801
  instruction.
