# `profile_save` native mod port to 2801 and 2301 (2026-12-31)

All 11 hooks of `profile_save` are now ported to build **2801** (`2026122801`)
and build **2301** (`2026122301`). The 2103 base manifest, every 2103 constant
and every 2103 handler are unchanged in value/behaviour. Nothing was committed
and no game was launched.

## Exe identities (read-only)

- 2801: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
  SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
  64,183,808 bytes, ImageBase `0x140000000`.
- 2301: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`
  SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  54,808,064 bytes, ImageBase `0x140000000`.

## Hook table

| hook | 2103 VA | 2301 VA | 2801 VA | entry | 2301 original / resume / skip | 2801 original / resume / skip |
|---|---:|---:|---:|---|---|---|
| `profile_save.capture` | 0x14024D8D9 | 0x14024C297 | 0x140327C84 | jmp | `488b9c24200a0000` / 0x14024C29F / 0x14024C29F | `4c8bb424e0080000` / 0x140327C8C / 0x140327C8C |
| `profile_save.send` | 0x141211DD0 | 0x14152AD30 | 0x141ED9980 | jmp | `415741564154` / 0x14152AD36 / 0x14152FC75 | `4157415656575553` / 0x141ED9988 / 0x141EE2AA6 |
| `profile_save.probe.checkpoint_worker` | 0x14024B360 | 0x140249AF0 | 0x1403256E0 | function | `415741564155415456575553` / 0x140249AFC / - | `415741564155415456575553` / 0x1403256EC / - |
| `profile_save.probe.connection_worker` | 0x1411EFB10 | 0x14150AB60 | 0x141EB1610 | function | `415741564155415456575553` / 0x14150AB6C / - | `415741564155415456575553` / 0x141EB161C / - |
| `profile_save.probe.checkpoint` | 0x1402499A0 | 0x140248130 | 0x1403228C0 | function | `415741564155415456575553` / 0x14024813C / - | `415741564155415456575553` / 0x1403228CC / - |
| `profile_save.probe.journal` | 0x141341780 | 0x141643010 | 0x1420107C0 | function | `415741564155415456575553` / 0x14164301C / - | `415741564155415456575553` / 0x1420107CC / - |
| `profile_save.probe.save_worker` | 0x140255360 | 0x140253E20 | 0x140330AF0 | function | `415741564155415456575553` / 0x140253E2C / - | `415741564155415456575553` / 0x140330AFC / - |
| `profile_save.probe.journal_live` | 0x141343B70 | 0x1416453F0 | 0x142012EC0 | function | `5657534881ec80000000` / 0x1416453FA / - | `5657534881ec80000000` / 0x142012ECA / - |
| `profile_save.probe.guard` | 0x14024D5A2 | 0x14024BF64 | 0x140327BBD | jmp | `4883bc2490080000ff` / 0x14024BF6D / 0x14024BF6D | `4883ffff` / 0x140327BC1 / 0x140327BC1 |
| `profile_save.probe.journal_file_a` | 0x141346A80 | 0x14164A030 | 0x142015B70 | function | `415741564155415456575553` / 0x14164A03C / - | `415741564155415456575553` / 0x142015B7C / - |
| `profile_save.probe.journal_file_b` | 0x141344880 | 0x141646180 | 0x142013BB0 | function | `415741564155415456575553` / 0x14164618C / - | `415741564155415456575553` / 0x142013BBC / - |

Every `original` was re-read from the target exe with pefile
(`pe.get_data(va - 0x140000000, len)`) and matches the manifest.

## How each site was identified

No 2103 exe and no 2103 source map exist on this machine, so the 2301 twins were
found from 2103's documented call graph (`.opencode-findings/2103/profile-save.md`
section 15, `profile-save-round8.md`) and then paired with 2801.

- **Progress JSON serializer**: 2301 `0x14163A090..0x14163C830` (Zword
  `_re/decompiled/zword/2301/profile_save_progress_serializer__14163a090.c`,
  references `"personal_revision"` at `0x14163B621`); 2801
  `0x141FEB990..0x141FEDA39` (Zword
  `.../2801/profile_save_progress_serializer__141feb990.c`, references
  `0x1437451F0` at `0x141FED05D`). Both have only two callers: the save worker
  and the connection worker.
- **capture**: 2301 `0x14024C297` = `mov rbx,[rsp+0xa20]` right after
  `call 0x14163a090` at `0x14024C292` in the save worker
  `0x140249AF0..0x14024DD86`; 2801 `0x140327C84` = `mov r14,[rsp+0x8e0]`
  right after `call 0x141feb990` at `0x140327C7F` in the save worker
  `0x1403256E0..0x140329975`. Both are rsp-relative only.
- **send**: 2301 serializer `0x14152AD30..0x14152FD02` (Zword
  `profile_save_client_message_serializer__14152ad30.c`: jump table
  `g_142e4c6a8`, fallback `0xa3`); 2801 serializer
  `0x141ED9980..0x141EE2AE0` (Zword
  `profile_save_client_message_serializer__141ed9980.c`: jump table
  `g_14372fc1c`, fallback `0xc4`). Allow-lists are every direct `call` to the
  serializer (`_re.xrefs_rip`):
  - 2301 callers `0x14002FE70`, `0x14003AF80`, `0x1414FEB20`, `0x141524C30`,
    `0x141524DD0`, `0x141524FF0` -> returns `0x14002FEC3`, `0x14003B12B`,
    `0x1414FEB73`, `0x141524C8C`, `0x141524E2C`, `0x14152504C`.
  - 2801 callers `0x140039EA0`, `0x140046550`, `0x141ECF860`, `0x141ECFA80`,
    `0x141F9A270` -> returns `0x140039EF3`, `0x140046700`, `0x141ECF8BC`,
    `0x141ECFADC`, `0x141F9A388`.
  - Skip targets are the epilogue bare `ret` instructions: 2301 `0x14152FC75`
    (epilogue `0x14152FC65`), 2801 `0x141EE2AA6` (epilogue `0x141EE2A98`).
  - Tags from the jump table: 2301 table `0x142E4C6A8`, index 63 (tag 66)
    -> arm `0x14152E504` (`save_progress` literal `0x14152E523`), index 93
    (tag 96) -> arm `0x14152E37F` (`pose_motion` literal `0x14152E3A2`);
    2801 table `0x14372FC1C`, index 81 (tag 84) -> arm `0x141EDA446`
    (`save_progress` literal `0x141EDA475`), index 119 (tag 122) -> arm
    `0x141EDED95` (`pose_motion` literal `0x141EDEDC4`), matching
    `docs/builds/2801/protocol.md`.
  - **Not hooked:** a second 2801 `ClientMessage`-shaped serializer at
    `0x141EE2AE0..0x141EEA91B` (same variant-name pool, 196-arm table) is only
    reached via `jmp 0x141ee2ae0` from `0x140B79ED0`, whose only caller is
    `0x141F04120..0x141F0478D` (4-arm enum serializer, `sub rax,0xd9`). It is
    not on the game's message-encoder path.
- **guard**: 2301 `0x14024BF64` = `cmp qword [rsp+0x890],-1`
  (`4883bc2490080000ff`, 9 bytes), `je 0x14024C220` at `0x14024BF6D`. 2801 is
  **different**: `0x140327BBD` = `cmp rdi,-1` (`4883ffff`, 4 bytes),
  `je 0x140327C15` at `0x140327BC1`; the Option is in `rdi` (set to `-1` at
  `0x1403278B0` or to `r13` at `0x1403279A7` after the journal writer call at
  `0x140327899`), not in a frame slot. `GUARD_OPTION_IN_RDI_2801 = true`,
  `GUARD_OPTION_OFFSET_2801 = 0`; the 2801 handler reads `JmpContext::rdi`.
  `r12b == 0` is the gating condition in both builds (`test r12b,r12b; je` at
  2301 `0x14024BF3A`, 2801 `0x140327ACE`).
- **checkpoint_worker / connection_worker**: the progress serializer's two
  callers (save worker / connection worker), confirmed by Zword pseudocode:
  2301 `0x14150AB60..0x14150D67A` calls `sub_14163a090`; 2801
  `0x141EB1610..0x141EB41E0` calls `sub_141feb990`.
- **checkpoint**: the `0x150`-byte event-queue dispatcher; 2301
  `0x140248130..0x140248B76` calls journal `0x141643010` at `0x140248761` and
  save worker `0x140253E20` at `0x14024888F`, called 5x by save worker; 2801
  `0x1403228C0..0x14032391C` calls journal `0x1420107C0` at `0x140322F87` and
  save worker `0x140330AF0` at `0x14032309E`, called 5x by save worker.
- **journal**: the edit-journal writer (logs `"edit journal"` and calls the
  `Pending` serializer): 2301 `0x141643010..0x1416436B4` (calls `0x1416454A0`
  at `0x1416432F6`; callers `0x140248130`, `0x140253E20`, `0x1403CE880`);
  2801 `0x1420107C0..0x142010E64` (same `0x6a4` size; calls `0x142012F70` at
  `0x142010AA6`; callers `0x1403228C0`, `0x140330AF0`, `0x140473BF0`).
- **save_worker**: the other journal caller: 2301 `0x140253E20..0x140255D32`
  (call at `0x14025422C`), 2801 `0x140330AF0..0x140333EAD` (call at
  `0x14033118E`).
- **journal_live**: the live journal writer: 2301 `0x1416453F0..0x141645497`
  (only caller `0x140249AF0` at `0x14024BD41`), 2801
  `0x142012EC0..0x142012F67` (only caller `0x1403256E0` at `0x140327899`).
  Prologues `5657534881ec80000000` (10 bytes) on both; Zword pseudocode
  identical in shape (manager poll, record builder, `Pending` writer).
- **journal_file_a**: the `Pending` serializer caller with four callers: 2301
  `0x14164A030..0x14164B515` (calls `0x1416454A0` at `0x14164AF03`), 2801
  `0x142015B70..0x14201706F` (calls `0x142012F70` at `0x142016A29`).
- **journal_file_b**: the function referencing `"edit journal conflict"`
  (`0x142E6554A` in 2301 via `movdqu` at `0x14164891E`; `0x1437452E2` in 2801
  via `movdqu` at `0x142014A3A`): 2301 `0x141646180..0x14164A027`, 2801
  `0x142013BB0..0x142015B6C`.

Zword decompiles were run with the two task stores
(`C:\Users\User\AppData\Local\Temp\opencode\zword\2301-profile`,
`...\2801-profile`) and saved under `_re/decompiled/zword/2301/` and
`_re/decompiled/zword/2801/` (gitignored). Note: both `rust_source_map_2301.json`
and `rust_source_map_2801.json` carry a `+0x1000` VA offset relative to
`.pdata` in this region, so all addresses were taken from `.pdata` and exe bytes.

## Per-build constants and Rust wiring

- Pattern chosen: **`*_2301` / `*_2801` export names with new handlers and
  trampolines for the three build-specific hooks (`capture`, `send`,
  `probe.guard`), mirroring `hub_portal.rs` / `sprint.rs`**. The nine probe
  function-entry hooks reuse the build-independent
  `PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_*` / `PEBBLE_TRAMP_PROFILE_SAVE_PROBE_*`
  exports (only the VA and prologue differ, and the handler only counts).
- New Rust constants: `CAPTURE_HOOK/ORIGINAL/RESUME_{2301,2801}`,
  `PROGRESS_{STRING,PTR,LEN}_OFFSET_{2301,2801}`,
  `SEND_HOOK/ORIGINAL/RESUME/SKIP_{2301,2801}`, `ALLOWED_RETURNS_{2301,2801}`,
  `POSE_MOTION_TAG_{2301,2801}`, `SAVE_PROGRESS_TAG_{2301,2801}`,
  `GUARD_HOOK/ORIGINAL/RESUME/OPTION_OFFSET/OPTION_IN_RDI_{2301,2801}`, and the
  eight `PROBE_*_{2301,2801}` sites. `PROBE_PUSHES_{2301,2801}` and
  `JOURNAL_LIVE_PUSHES_{2301,2801}` equal the 2103 prologues.
- `CaptureConfig` / `SendConfig` / `GuardConfig` hold the per-build values;
  the 2103 public handlers call the same shared bodies with `*_2103` configs
  (behaviour unchanged). Exported constants (`PEBBLE_PROFILE_SAVE_*_{2301,2801}`,
  including the allow-return arrays) are read by the Python check.
- `registry()` stays the 2103 set (base manifest); the override manifests name
  the `_2301` / `_2801` exports.

## Manifest group change (needed for the requested dry run)

`--native-mods profile_save` previously failed with `unknown native mod hook(s):
profile_save` because only the probes carried a group (`profile_save.probe`).
Added `"group": "profile_save"` to `profile_save.capture` and
`profile_save.send` in `manifest/profile_save.json`, `profile_save-2301.json`
and `profile_save-2801.json`, and made `native_mods.select` match dotted
subgroups (a requested group `x` also selects groups `x.*`). Now
`--native-mods profile_save` selects all 11 hooks and
`--native-mods profile_save.probe` still selects the 9 probes.
`--native-mods all` is unchanged (all 11 are `explicit_only`).

## Changed files

- `mods/native/pebble_native/manifest/profile_save-2801.json` (new, 11 hooks,
  `"builds": ["2801"]`)
- `mods/native/pebble_native/manifest/profile_save-2301.json` (new, 11 hooks,
  `"builds": ["2301"]`)
- `mods/native/pebble_native/manifest/profile_save.json` (added `"group":
  "profile_save"` to capture and send; all 2103 values untouched)
- `mods/native/pebble_native/src/mods/profile_save.rs` (2301/2801 constants,
  configs, handlers, trampolines, exports, manifest/constant unit tests)
- `_re/native_checks/profile_save.py` (added `profile_save.encode@2301/@2801`,
  `profile_save.capture@2301/@2801`, `profile_save.send@2301/@2801`,
  `profile_save.probe.guard@2301/@2801`, `profile_save.addresses@2301/@2801`)
- `_re/test_native_mods.py` (`ProfileSaveSitesTests` now checks each installed
  build's manifest by SHA-256 identity, including 2801's override; added the
  `profile_save` group selection test)
- `mods/clientside/src/native_mods.py` (`select` group resolution matches dotted
  subgroups; docstring updated)
- `docs/builds/2801/native-hooks-profile-save.md` (new)
- `docs/builds/2301/native-hooks-profile-save.md` (new)
- `docs/tooling/NATIVE_MODS.md` (updated `profile_save` group text, 2301/2801
  port paragraph, 2801 guard Option-in-rdi and unhooked duplicate serializer)
- `_re/decompiled/zword/2301/profile_save_*.c` and
  `_re/decompiled/zword/2801/profile_save_*.c` (Zword evidence, gitignored)

## Verification totals

- `cargo test --release profile_save` (with `PEBBLE_EXTRA_MODS`): **19 passed,
  0 failed**, 458 filtered out, exit 0; contract 0 tests.
- `cargo test --release` (full crate, with `PEBBLE_EXTRA_MODS`): **477 passed,
  0 failed** + contract 2 passed, 1 doc test ignored, exit 0.
- `cargo build --release`: exit 0; `target/release/pebble_native.dll` carries the
  new exports.
- `python -m _re.native_check` for all 11 discovered `profile_save.*` entries
  (including the 6 requested `capture@2801`, `send@2801`, `probe.guard@2801`,
  `capture@2301`, `send@2301`, `probe.guard@2301`): **result: PASS**, exit 0.
- `python -m unittest _re.test_native_mods`: **77 tests OK (skipped=1:
  `v-trigger` has no 2103 table)**, exit 0.
- `native_mods.verify_sites` on the raw images: **11/11 hooks match on 2801**
  and **11/11 on 2301**.
- Launcher dry run 2801 `--native-mods profile_save`: `native: 11 hooks from 1
  mods; byte patches: 162`, exit 0.
- Launcher dry run 2801 `--native-mods all`: `native: 54 hooks from 23 mods;
  byte patches: 131`, exit 0 (profile_save stays out of `all`).
- Launcher dry run 2301 `--build 2301 --native-mods profile_save`: `native: 11
  hooks from 1 mods; byte patches: 162`, exit 0.

## Unresolved / notes

- 2103 could not be re-verified here (no 2103 exe or source map on the machine);
  the 2103 base manifest values and 2103 Rust constants/handlers are unchanged.
- `profile_save.probe.guard` on 2801 reads `JmpContext::rdi` instead of a stack
  slot (documented in the Rust constants and both build docs); it is covered by
  a Rust unit test for `read_guard_option` and the Python address check, but not
  exercised by a live game run.
- The newly discovered second 2801 `ClientMessage`-shaped serializer at
  `0x141EE2AE0` is deliberately not hooked; only static call-graph evidence
  shows it is off the game's message-encoder path.
- No live in-game verification was run (per instructions).
