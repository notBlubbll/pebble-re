# 2801 native hooks: `profile_save` (11 hooks)

Ported 2026-12-31 from the 2103 base manifest
(`mods/native/pebble_native/manifest/profile_save.json`) to build 2801
(`2026122801`) and build 2301 (`2026122301`).  This note is the 2801 side; the
2301 side is [`../2301/native-hooks-profile-save.md`](../2301/native-hooks-profile-save.md).

- 2801 exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
  (same bytes as the updater copy), SHA-256
  `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
  64,183,808 bytes, ImageBase `0x140000000`.
- 2301 exe: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`,
  SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  54,808,064 bytes.
- Manifest: `mods/native/pebble_native/manifest/profile_save-2801.json` (replaces
  the base manifest for 2801; all 11 hook ids kept, `"builds": ["2801"]`).
- Rust: `mods/native/pebble_native/src/mods/profile_save.rs` (`_2801` constants,
  `*_2801` handlers/trampolines/exports for the three build-specific hooks).
- Decompiled evidence (Zword, store
  `C:\Users\User\AppData\Local\Temp\opencode\zword\2801-profile`):
  `_re/decompiled/zword/2801/profile_save_*.c`.
- Every `original` below was read from the 2801 exe at the 2801 VA with pefile
  (`pe.get_data(va - 0x140000000, len)`).

## Hook table

Columns: hook id, 2103 VA, 2301 VA, **2801 VA**, entry, 2801 original bytes,
resume, skip.

| hook | 2103 VA | 2301 VA | 2801 VA | entry | 2801 original | resume | skip |
|---|---:|---:|---:|---|---|---|---|
| `profile_save.capture` | 0x14024D8D9 | 0x14024C297 | **0x140327C84** | jmp | `4c8bb424e0080000` | 0x140327C8C | 0x140327C8C |
| `profile_save.send` | 0x141211DD0 | 0x14152AD30 | **0x141ED9980** | jmp | `4157415656575553` | 0x141ED9988 | 0x141EE2AA6 |
| `profile_save.probe.checkpoint_worker` | 0x14024B360 | 0x140249AF0 | **0x1403256E0** | function | `415741564155415456575553` | 0x1403256EC | - |
| `profile_save.probe.connection_worker` | 0x1411EFB10 | 0x14150AB60 | **0x141EB1610** | function | `415741564155415456575553` | 0x141EB161C | - |
| `profile_save.probe.checkpoint` | 0x1402499A0 | 0x140248130 | **0x1403228C0** | function | `415741564155415456575553` | 0x1403228CC | - |
| `profile_save.probe.journal` | 0x141341780 | 0x141643010 | **0x1420107C0** | function | `415741564155415456575553` | 0x1420107CC | - |
| `profile_save.probe.save_worker` | 0x140255360 | 0x140253E20 | **0x140330AF0** | function | `415741564155415456575553` | 0x140330AFC | - |
| `profile_save.probe.journal_live` | 0x141343B70 | 0x1416453F0 | **0x142012EC0** | function | `5657534881ec80000000` | 0x142012ECA | - |
| `profile_save.probe.guard` | 0x14024D5A2 | 0x14024BF64 | **0x140327BBD** | jmp | `4883ffff7452` | 0x140327BC3 | 0x140327BC3 |
| `profile_save.probe.journal_file_a` | 0x141346A80 | 0x14164A030 | **0x142015B70** | function | `415741564155415456575553` | 0x142015B7C | - |
| `profile_save.probe.journal_file_b` | 0x141344880 | 0x141646180 | **0x142013BB0** | function | `415741564155415456575553` | 0x142013BBC | - |

## How each 2801 site was found

The 2801 build has no 2103 exe on this machine, so the 2301 twins were first
identified from 2103's documented call graph and then paired with 2801 (the
2801 source map has the same `+0x1000` VA offset relative to `.pdata` in this
region, so `.pdata` and the exe bytes were used for every address).

- **`profile_save.capture`** - in the save worker `0x1403256E0..0x140329975`
  the call at `0x140327C7F` targets the progress JSON serializer
  `0x141FEB990..0x141FEDA39` (the function that references
  `"personal_revision"` at `0x1437451F0` through `0x141FED05D`; Zword pseudocode in
  `_re/decompiled/zword/2801/profile_save_progress_serializer__141feb990.c`).
  The next instruction at `0x140327C84` is
  `mov r14, qword ptr [rsp + 0x8e0]` (`4c 8b b4 24 e0 08 00 00`); the 8-byte
  instruction is stack-relative only.  The progress `String` is the three
  qwords at `rsp+0x8e0` (cap), `+0x8e8` (ptr), `+0x8f0` (len) - the 2301
  site had cap/ptr/len at `rsp+0xa20/+0xa28/+0xa30` (2103: `+0xbe0/+0xbe8/+0xbf0`).
- **`profile_save.send`** - the 2801 `ClientMessage` JSON serializer is
  `0x141ED9980..0x141EE2AE0`: its Zword pseudocode
  (`profile_save_client_message_serializer__141ed9980.c`) is
  `__jump_indirect(((uint64_t)g_14372fc1c[*(uint64_t*)rcx >= 3 ? *(uint64_t*)rcx - 3 : 0xc4] ^ 0x80000000) + 0xc372fc1c)`,
  i.e. the same dispatch as 2103 (`mov rax,[rcx]; sub rax,3; ...; jmp`)
  with a 196-arm table at `0x14372FC1C`.  Direct callers found with
  `_re.xrefs_rip` form the allow-list:
  - `0x140039EEE` in `0x140039EA0` -> return `0x140039EF3` (the encode-to-Vec wrapper, 2103 `0x14002FC4E`)
  - `0x1400466FB` in `0x140046550` -> return `0x140046700` (2103 `0x14003B086`, `drop_ground_item` encoder)
  - `0x141ECF8B7` in `0x141ECF860` -> return `0x141ECF8BC` (2103 `0x1411E0F6E`)
  - `0x141ECFAD7` in `0x141ECFA80` -> return `0x141ECFADC` (2103 `0x14120B417`)
  - `0x141F9A383` in `0x141F9A270` -> return `0x141F9A388` (2103 `0x14120B7D7`)
  The displaced prologue is `41 57 41 56 56 57 55 53` (`push r15; push r14;
  push rsi; push rdi; push rbp; push rbx`, 8 bytes); resume `0x141ED9988` is
  `sub rsp, 0x48`.  The skip target `0x141EE2AA6` is the bare `ret` after
  `xor eax,eax; add rsp,0x48; pop rbx/rbp/rdi/rsi/r14/r15` at `0x141EE2A98`.
  **Not hooked:** the second `ClientMessage`-shaped serializer at
  `0x141EE2AE0..0x141EEA91B` has the same variant-name list but is only
  reached through `jmp 0x141ee2ae0` from `0x140B79ED0`, called solely by
  `0x141F04120..0x141F0478D` (a 4-arm enum serializer, `sub rax,0xd9`); it is
  not on the game's message encoder path.
- **`profile_save.probe.checkpoint_worker`** - the save worker
  `0x1403256E0..0x140329975` (the function containing the progress serializer
  call `0x140327C7F`); Zword `profile_save_checkpoint_worker__1403256e0.c`.
- **`profile_save.probe.connection_worker`** - the other caller of the
  progress serializer: `0x141EB1610..0x141EB41E0`, call at `0x141EB18B0`
  (Zword `profile_save_connection_worker__141eb1610.c`; 2301 twin
  `0x14150AB60`, 2103 `0x1411EFB10`).
- **`profile_save.probe.checkpoint`** - the event-queue dispatcher
  `0x1403228C0..0x14032391C` (Zword `profile_save_checkpoint__1403228c0.c`:
  pops one `0x150`-byte element and switches on its kind).  It calls the
  journal writer `0x1420107C0` at `0x140322F87` and the save worker
  `0x140330AF0` at `0x14032309E`, and is called five times by the save worker
  `0x1403256E0`.  (2103 `0x1402499A0`, 2301 `0x140248130`.)
- **`profile_save.probe.journal`** - the edit-journal writer
  `0x1420107C0..0x142010E64` (size `0x6a4`, same size as 2301 `0x141643010`).
  It logs `"edit journal"` (2301 `0x14024BD55`/2801 log string pool), calls the
  `Pending` record serializer `0x142012F70` at `0x142010AA6` (Zword
  `profile_save_journal__1420107c0.c`, identical body shape to 2301 except
  struct displacements).  Three callers: `0x1403228C0`, `0x140330AF0`,
  `0x140473BF0`.
- **`profile_save.probe.save_worker`** - the second journal-writer caller
  `0x140330AF0..0x140333EAD`, calls the journal writer at `0x14033118E`
  (Zword not needed to distinguish: caller/size relation to 2301
  `0x140253E20`); it is called by the checkpoint dispatcher at
  `0x14032309E`.  (2103 `0x140255360`.)
- **`profile_save.probe.journal_live`** - the function called once by the save
  worker in the journal step: `0x142012EC0..0x142012F67`, call at
  `0x140327899`.  Zword `profile_save_journal_live__142012ec0.c` matches 2301
  `0x1416453F0` exactly (manager poll `0x141FB3E30`, record builder
  `0x142012D20`, then the `Pending` writer `0x142012950`).  Its prologue is
  `56 57 53 48 81 ec 80 00 00 00` = `push rsi; push rdi; push rbx;
  sub rsp,0x80` (10 bytes, position independent).
- **`profile_save.probe.guard`** - **the 2801 difference:** the journal result
  `Option` is no longer a frame slot.  At `0x140327899` the save worker calls
  the live journal writer into `[rsp+0x8e0]`, loads it (`mov r13,[rsp+0x8e0]`),
  and sets `rdi = -1` at `0x1403278B0` when the result was `-2`, or
  `rdi = r13` at `0x1403279A7` otherwise.  The compare is
  `0x140327BBD: cmp rdi, -1` (`48 83 ff ff`, 4 bytes), followed by
  `0x140327BC1: je 0x140327C15`; the fall-through (`0x140327BC3`) copies the
  saved blocks, sets `al = 1`, and stores `al` at `[rsp+0x4bf]`, which gates the
  serializer call `0x140327C7F`.  The 2801 handler therefore reads
  `JmpContext::rdi` (`GUARD_OPTION_IN_RDI_2801 = true`,
  `GUARD_OPTION_OFFSET_2801 = 0`), whereas 2103/2301 read
  `[rsp+0x520]` / `[rsp+0x890]`.  Because a hook site is overwritten with a
  5-byte `jmp rel32`, the displaced stream is the compare plus that `je`
  (`4883ffff7452`, 6 bytes, resume `0x140327BC3`): the guard only counts and
  always continues, so the sled replays both instructions.  The `r12b == 0` gating condition is the same
  (`test r12b,r12b; je 0x140327BB8` at `0x140327ACE`).
- **`profile_save.probe.journal_file_a`** - the `Pending` serializer caller
  with four callers: `0x142015B70..0x14201706F`, calls `0x142012F70` at
  `0x142016A29` (Zword `profile_save_journal_file_a__142015b70.c`).  Callers:
  `0x14032E590`, `0x141EB0650`, `0x1420119A0`, `0x142012950`.
- **`profile_save.probe.journal_file_b`** - the function referencing
  `"edit journal conflict"` (`0x1437452E2`): `0x142013BB0..0x142015B6C`,
  `movdqu xmm0, [rip+0x17308a0]` at `0x142014A3A` loads the 16 bytes.
  Zword `profile_save_journal_file_b__142013bb0.c`.  (2301 `0x141646180`, 2103
  `0x141344880`.)

## Constants used by the 2801 handlers

| item | value | evidence |
|---|---|---|
| progress `String` cap/ptr/len | `[rsp+0x8E0]` / `+0x8E8` / `+0x8F0` | `mov r14,[rsp+0x8e0]` at `0x140327C84` |
| `POSE_MOTION_TAG_2801` | `122` | table `0x14372FC1C` index `122 - 3 = 119` -> arm `0x141EDED95`, literal `pose_motion` at `0x141EDEDC4` |
| `SAVE_PROGRESS_TAG_2801` | `84` | index `84 - 3 = 81` -> arm `0x141EDA446`, literal `save_progress` at `0x141EDA475`; matches `docs/builds/2801/protocol.md` "81 84 save_progress" and "119 122 pose_motion" |
| `ALLOWED_RETURNS_2801` | `0x140039EF3`, `0x140046700`, `0x141ECF8BC`, `0x141ECFADC`, `0x141F9A388` | all direct `call 0x141ED9980` sites (`_re.xrefs_rip`) |
| `SEND_SKIP_2801` | `0x141EE2AA6` | bare `ret` of the `0x141EE2A98` epilogue |
| `SEND_ORIGINAL_2801` | `4157415656575553` | 8-byte push save at `0x141ED9980`; position independent (launcher `native_mods.check_displaced` passes) |

Rust exports for the 2801 manifest:
`PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2801`,
`PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2801`,
`PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2801`,
`PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2801`,
`PEBBLE_SKIP_PROFILE_SAVE_SEND_2801`,
`PEBBLE_TRAMP_PROFILE_SAVE_SEND_2801`,
`PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2801`,
`PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2801`,
`PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2801`; the probe function-entry hooks reuse
the build-independent `PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_*` /
`PEBBLE_TRAMP_PROFILE_SAVE_PROBE_*` exports.

## Verification (2026-12-31)

- `cargo test --release profile_save` with
  `PEBBLE_EXTRA_MODS='C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'`:
  19 passed, 0 failed (contract: 0 tests).
- `python -m _re.native_check --hook profile_save.capture@2801 --hook
  profile_save.send@2801 --hook profile_save.probe.guard@2801`: PASS.
  `profile_save.encode@2801` and `profile_save.addresses@2801`: PASS.
- `python -m unittest _re.test_native_mods`: 77 tests OK (1 skipped:
  `v-trigger` has no 2103 table).
- `native_mods.verify_sites` on the raw 2801 image: 11 hooks checked, all
  bytes match.
- Launcher dry run `--dry-run --game <2801 exe> --native-mods profile_save`:
  `native: 11 hooks from 1 mods; byte patches: 162`, exit 0.
  `--native-mods all`: `native: 54 hooks from 23 mods; byte patches: 131`,
  exit 0 (the 11 `profile_save.*` hooks stay out because they are
  `explicit_only`).
- Nothing committed, no game launched.
