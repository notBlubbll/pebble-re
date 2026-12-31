# 2301 native hooks: `profile_save` (11 hooks)

Ported 2026-12-31 from the 2103 base manifest
(`mods/native/pebble_native/manifest/profile_save.json`) to build 2301
(`2026122301`) and build 2801 (`2026122801`).  This note is the 2301 side; the
2801 side is
[`../2801/native-hooks-profile-save.md`](../2801/native-hooks-profile-save.md).

- 2301 exe: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`,
  SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  54,808,064 bytes, ImageBase `0x140000000`.
- 2801 exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
  SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`.
- Manifest: `mods/native/pebble_native/manifest/profile_save-2301.json` (replaces
  the base manifest for 2301; all 11 hook ids kept, `"builds": ["2301"]`).
- Rust: `mods/native/pebble_native/src/mods/profile_save.rs` (`_2301` constants,
  `*_2301` handlers/trampolines/exports for the three build-specific hooks).
- Decompiled evidence (Zword, store
  `C:\Users\User\AppData\Local\Temp\opencode\zword\2301-profile`):
  `_re/decompiled/zword/2301/profile_save_*.c`.
- Every `original` below was read from the 2301 exe at the 2301 VA with pefile
  (`pe.get_data(va - 0x140000000, len)`).

## Hook table

| hook | 2103 VA | 2301 VA | 2801 VA | entry | 2301 original | resume | skip |
|---|---:|---:|---:|---|---|---|---|
| `profile_save.capture` | 0x14024D8D9 | **0x14024C297** | 0x140327C84 | jmp | `488b9c24200a0000` | 0x14024C29F | 0x14024C29F |
| `profile_save.send` | 0x141211DD0 | **0x14152AD30** | 0x141ED9980 | jmp | `415741564154` | 0x14152AD36 | 0x14152FC75 |
| `profile_save.probe.checkpoint_worker` | 0x14024B360 | **0x140249AF0** | 0x1403256E0 | function | `415741564155415456575553` | 0x140249AFC | - |
| `profile_save.probe.connection_worker` | 0x1411EFB10 | **0x14150AB60** | 0x141EB1610 | function | `415741564155415456575553` | 0x14150AB6C | - |
| `profile_save.probe.checkpoint` | 0x1402499A0 | **0x140248130** | 0x1403228C0 | function | `415741564155415456575553` | 0x14024813C | - |
| `profile_save.probe.journal` | 0x141341780 | **0x141643010** | 0x1420107C0 | function | `415741564155415456575553` | 0x14164301C | - |
| `profile_save.probe.save_worker` | 0x140255360 | **0x140253E20** | 0x140330AF0 | function | `415741564155415456575553` | 0x140253E2C | - |
| `profile_save.probe.journal_live` | 0x141343B70 | **0x1416453F0** | 0x142012EC0 | function | `5657534881ec80000000` | 0x1416453FA | - |
| `profile_save.probe.guard` | 0x14024D5A2 | **0x14024BF64** | 0x140327BBD | jmp | `4883bc2490080000ff` | 0x14024BF6D | 0x14024BF6D |
| `profile_save.probe.journal_file_a` | 0x141346A80 | **0x14164A030** | 0x142015B70 | function | `415741564155415456575553` | 0x14164A03C | - |
| `profile_save.probe.journal_file_b` | 0x141344880 | **0x141646180** | 0x142013BB0 | function | `415741564155415456575553` | 0x14164618C | - |

## How each 2301 site was found

The 2103 exe is not on this machine, so the 2301 sites were identified from the
2103 notes' call graph (`.opencode-findings/2103/profile-save.md` section 15 and
`profile-save-round8.md`) using the 2301 image's calls, strings and Zword
pseudocode.

- **`profile_save.capture`** - the 2301 progress JSON serializer is
  `0x14163A090..0x14163C830` (Zword
  `profile_save_progress_serializer__14163a090.c` references
  `"personal_revision"` at `0x14163B621`).  Its only two callers are the save
  worker `0x140249AF0..0x14024DD86` (`call 0x14163a090` at `0x14024C292`) and
  the connection worker `0x14150AB60..0x14150D67A` (`call` at `0x14150B636`).
  The instruction after the save-worker call is at `0x14024C297`:
  `mov rbx, qword ptr [rsp + 0xa20]` (`48 8b 9c 24 20 0a 00 00`, 8 bytes,
  stack-relative only).  The progress `String` is at `rsp+0xa20` (cap),
  `+0xa28` (ptr), `+0xa30` (len) (2103: `+0xbe0/+0xbe8/+0xbf0`).
- **`profile_save.send`** - the 2301 `ClientMessage` JSON serializer is
  `0x14152AD30..0x14152FD02` (Zword
  `profile_save_client_message_serializer__14152ad30.c`:
  `__jump_indirect(((uint64_t)g_142e4c6a8[*(uint64_t*)rcx >= 3 ? *(uint64_t*)rcx - 3 : 0xa3] ^ 0x80000000) + 0xc2e4c6a8)`),
  the same dispatch shape as 2103 (`mov rax,[rcx]; sub rax,3; ...; jmp`) with
  a 163-arm table at `0x142E4C6A8`.  Direct callers found with
  `_re.xrefs_rip` form the allow-list:
  - `0x14002FEBE` in `0x14002FE70` -> return `0x14002FEC3` (2103 `0x14002FC4E`)
  - `0x14003B126` in `0x14003AF80` -> return `0x14003B12B` (2103 `0x14003B086`)
  - `0x1414FEB6E` in `0x1414FEB20` -> return `0x1414FEB73` (2103 `0x1411E0F6E`)
  - `0x141524C87` in `0x141524C30` -> return `0x141524C8C` (2103 `0x14120B417`)
  - `0x141524E27` in `0x141524DD0` -> return `0x141524E2C` (2103 `0x14120B5B7`)
  - `0x141525047` in `0x141524FF0` -> return `0x14152504C` (2103 `0x14120B7D7`)
  The displaced prologue is `41 57 41 56 41 54` (`push r15; push r14;
  push r12`, 6 bytes); resume `0x14152AD36` is `push rsi`.  The skip target
  `0x14152FC75` is the bare `ret` after `xor eax,eax; add rsp,0x40; pop
  rbx/rbp/rdi/rsi/r12/r14/r15` at `0x14152FC65`.
- **`profile_save.probe.checkpoint_worker`** - the save worker
  `0x140249AF0..0x14024DD86` (contains the progress serializer call
  `0x14024C292`, the capture site and the guard; Zword
  `profile_save_checkpoint_worker__140249af0.c`; the 2301 twin of 2103
  `0x14024B360`).
- **`profile_save.probe.connection_worker`** - the other caller of the
  progress serializer, `0x14150AB60..0x14150D67A` (Zword
  `profile_save_connection_worker__14150ab60.c`, calls `sub_14163a090`;
  2301 twin of 2103 `0x1411EFB10`).
- **`profile_save.probe.checkpoint`** - the event-queue dispatcher
  `0x140248130..0x140248B76` (Zword `profile_save_checkpoint__140248130.c`:
  pops a `0x150`-byte element and switches on its kind).  It calls the journal
  writer `0x141643010` at `0x140248761` and the save worker `0x140253E20` at
  `0x14024888F`, and is called five times by the save worker `0x140249AF0`
  (2103 `0x1402499A0`).
- **`profile_save.probe.journal`** - the edit-journal writer
  `0x141643010..0x1416436B4` (size `0x6a4`, Zword
  `profile_save_journal__141643010.c`: writes the `"edit journal"` log and
  calls the `Pending` record serializer `0x1416454A0` at `0x1416432F6`).
  Three callers: `0x140248130`, `0x140253E20`, `0x1403CE880` (2103
  `0x141341780`).
- **`profile_save.probe.save_worker`** - the other journal-writer caller,
  `0x140253E20..0x140255D32`, calls the journal writer at `0x14025422C` and is
  called by the checkpoint dispatcher at `0x14024888F` (2103 `0x140255360`).
- **`profile_save.probe.journal_live`** - the live journal writer
  `0x1416453F0..0x141645497`, called once by the save worker at `0x14024BD41`
  (its only caller).  Zword `profile_save_journal_live__1416453f0.c`: manager
  poll `0x141619360`, record builder `0x141645250`, then the `Pending` writer
  `0x141644E80`; identical to 2801's `0x142012EC0` modulo addresses.  Prologue
  `56 57 53 48 81 ec 80 00 00 00` = `push rsi; push rdi; push rbx;
  sub rsp,0x80` (10 bytes, position independent).
- **`profile_save.probe.guard`** - `0x14024BF64: cmp qword ptr [rsp + 0x890],
  -1` (`48 83 bc 24 90 08 00 00 ff`, 9 bytes), followed by
  `0x14024BF6D: je 0x14024C220`; the fall-through copies the saved block and
  sets `al = 1` at `0x14024BF97` (the 2103 `[rsp+0x520]` slot moved to
  `[rsp+0x890]`).  On 2801 the compiler keeps the same `Option` in `rdi`
  instead (the 2801 compare is `cmp rdi,-1` at `0x140327BBD`), so the 2301
  handler reads the stack slot while the 2801 handler reads `JmpContext::rdi`.
  The `r12b == 0` gating condition is the same (`test r12b,r12b; je` at
  `0x14024BF3A`).
- **`profile_save.probe.journal_file_a`** - the `Pending` serializer caller
  with four callers: `0x14164A030..0x14164B515`, calls `0x1416454A0` at
  `0x14164AF03` (Zword `profile_save_journal_file_a__14164a030.c`).  Callers:
  `0x140251E40`, `0x14150A510`, `0x141643FD0`, `0x141644E80` (2103
  `0x141346A80`).
- **`profile_save.probe.journal_file_b`** - the function referencing
  `"edit journal conflict"` (`0x142E6554A`): `0x141646180..0x14164A027`,
  `movdqu xmm0, [rip+0x181cc24]` at `0x14164891E` loads the 16 bytes.  Zword
  `profile_save_journal_file_b__141646180.c` (2103 `0x141344880`).

## Constants used by the 2301 handlers

| item | value | evidence |
|---|---|---|
| progress `String` cap/ptr/len | `[rsp+0xA20]` / `+0xA28` / `+0xA30` | `mov rbx,[rsp+0xa20]` at `0x14024C297` |
| `POSE_MOTION_TAG_2301` | `96` | table `0x142E4C6A8` index `96 - 3 = 93` -> arm `0x14152E37F`, literal `pose_motion` at `0x14152E3A2` |
| `SAVE_PROGRESS_TAG_2301` | `66` | index `66 - 3 = 63` -> arm `0x14152E504`, literal `save_progress` at `0x14152E523` |
| `ALLOWED_RETURNS_2301` | `0x14002FEC3`, `0x14003B12B`, `0x1414FEB73`, `0x141524C8C`, `0x141524E2C`, `0x14152504C` | all direct `call 0x14152AD30` sites (`_re.xrefs_rip`) |
| `SEND_SKIP_2301` | `0x14152FC75` | bare `ret` of the `0x14152FC65` epilogue |
| `SEND_ORIGINAL_2301` | `415741564154` | 6-byte push save at `0x14152AD30`; position independent |

Rust exports for the 2301 manifest:
`PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2301`,
`PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2301`,
`PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2301`,
`PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2301`,
`PEBBLE_SKIP_PROFILE_SAVE_SEND_2301`,
`PEBBLE_TRAMP_PROFILE_SAVE_SEND_2301`,
`PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2301`,
`PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2301`,
`PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2301`; the probe function-entry hooks reuse
the build-independent `PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_*` /
`PEBBLE_TRAMP_PROFILE_SAVE_PROBE_*` exports.

## Verification (2026-12-31)

- `cargo test --release profile_save` with
  `PEBBLE_EXTRA_MODS='C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'`:
  19 passed, 0 failed (contract: 0 tests).
- `python -m _re.native_check --hook profile_save.capture@2301 --hook
  profile_save.send@2301 --hook profile_save.probe.guard@2301`: PASS.
  `profile_save.addresses@2301`: PASS.
- `python -m unittest _re.test_native_mods`: 77 tests OK (1 skipped:
  `v-trigger` has no 2103 table).
- `native_mods.verify_sites` on the raw 2301 image: 11 hooks checked, all
  bytes match.
- Launcher dry run `--dry-run --build 2301 --game <2301 exe> --native-mods
  profile_save`: 11 hooks selected from `manifest/profile_save-2301.json`.
- Nothing committed, no game launched.
