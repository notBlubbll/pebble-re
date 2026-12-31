# 2801 native hook table - god-mode (chat + damage)

Port of the two native hooks of `god-mode` (`god_mode.damage` and
`god_mode.chat`) from build 2301 (`2026122301`) to build 2801 (`2026122801`).
Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. Every `original` below was read from
the 2801 exe with pefile and is byte-identical there.

Both hooks keep their 2301 hook ids and are selected for 2801 through the
per-build override manifests `manifest/god_mode-2801.json` and
`manifest/god_mode_chat-2801.json` (`"builds": ["2801"]`), which replace the
2301 manifests for that build. The base manifests and the 2301/2103 tables are
untouched.

## Hook table

`2301 VA` is the 2301 pin; `drift` is `docs/builds/2801/drift.md` (with the
correction where the candidate was not the instruction); `2801 bytes` is the
displaced stream at the 2801 VA.

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| god-mode | `god_mode.damage` | 0x140306950 | `moved` -> 0x1403AA320 (8 normalized matches; candidate is WRONG: 0x1403AA320 is a 2-byte `ud2` function `0f 0b` in front of the real entry) | **0x1403AA330** | `415741564155` (`push r15; push r14; push r13`) | 0x1403AA330..0x1403ACB86 (0x2856) `sub_1403aa330` | 2801 prologue `0x1403aa330 push r15; push r14; push r13; push r12; push rsi; push rdi; push rbp; push rbx; sub rsp,0x2d8` (2301 frame `0x3E8`), resume `0x1403AA336`. Early guard matches 2301: `0x1403aa39b test edx,edx; jle 0x1403aa3d1`, `0x1403aa3a2 cmp byte [rcx+0x1bd14],0; jne`, `0x1403aa3ab movss xmm0,[rsi+0x1bcb4]; xorps xmm1,xmm1; ucomiss xmm0,xmm1; ja 0x1403aa3d1`. Decompile `_re/decompiled/zword/2801/damage_death_2801_real.c:17`. Realm offset 0x40D0 (offsets.md row 46, 74 supports) |
| god-mode | `god_mode.chat` | 0x140078FC6 | `moved` -> 0x140072536 (generic match, NOT the instruction) | **0x14008A466** | `488d8424a0010000` (`lea rax,[rsp+0x1a0]`, NOT the 2301 `lea rax,[rsp+0x190]`) | 0x14008A310..0x14008CA0D `sub_14008a310` | Whole 2301 chat chain moved by delta `+0x114A0`; 2801 chat-submit `0x14008a310` (2301 `0x140078e70`), frame `sub rsp,0x698` (2301 `0x5e8`). `0x14008a3ab mov rsi,rax; mov rdi,rdx`, `0x14008a3bf test al,al; jne 0x14008a808`, `0x14008a3c7 cmp byte [rsi],'/'; jne 0x14008a466`, `0x14008a466 lea rax,[rsp+0x1a0]`, `0x14008a46e mov [rsp+0x420],rax` (resume), `0x14008a808 movaps xmm6,[rsp+0x5f0]` (epilogue). Decompiles `_re/decompiled/zword/2801/chat_chain_2801.c`, `chat_submit_2801.c`. Client in `rbx` (`mov rbx,rcx` at 0x14008A384), no `[rsp+0x70]` write |

## Hook metadata written in the 2801 manifests

| field | `god_mode.damage` | `god_mode.chat` |
|---|---|---|
| mod | `god-mode` | `god-mode` |
| default | true | true |
| hook_va | `0x1403AA330` | `0x14008A466` |
| original | `415741564155` | `488d8424a0010000` |
| entry | `function` | `jmp` |
| resume_va | `0x1403AA336` | `0x14008A46E` |
| skip_va | - | `0x14008A808` |
| original_export | `PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801` | `PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801` |
| skip_export | - | `PEBBLE_SKIP_GOD_MODE_CHAT_2801` |
| trampoline_export | `PEBBLE_TRAMP_GOD_MODE_DAMAGE_2801` | `PEBBLE_TRAMP_GOD_MODE_CHAT_2801` |
| slots | - | `{"PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT": "0x28"}` |
| exclude_patches | `[["god-mode", "damage-hook"]]` | `[["god-mode", "chat-hook"]]` |
| builds | `["2801"]` | `["2801"]` |

## Register difference: the 2801 chat client slot

On 2301 the chat handler reads the client from `[rsp+0x70]`
(`god_mode_chat::CLIENT_STACK_OFFSET_2301 = 0x70`).  On 2801 the chat-submit
function `0x14008A310` holds the client in **`rbx`** (`mov rbx, rcx` at
`0x14008A384`) and never writes `[rsp+0x70]` before the hook.

The 2801 handler therefore reads the client through a launcher-written slot:
`PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` (manifest `slots`, value `"0x28"` =
`JmpContext::rbx`). `JmpContext` field offsets (`context.rs`): `rsp` 0x00,
`flags` 0x08, `rax` 0x10, `rcx` 0x18, `rdx` 0x20, **`rbx` 0x28**, `rbp` 0x30,
`rsi` 0x38, `rdi` 0x40, `r8` 0x48, `r9` 0x50, `r10` 0x58, `r11` 0x60,
`r12` 0x68, `r13` 0x70, `r14` 0x78, `r15` 0x80. `register_at` accepts rcx,
rbx, rsi, rdi, r9, r15; an unwritten (0), unknown or null slot fails closed
with `ACTION_CONTINUE`. The 2301 handler is unchanged and keeps reading
`[rsp+0x70]`. The launcher writes slot values into the DLL's exported
`AtomicU64` (`mods/clientside/src/memory_patch.py:400-406`).

## Rust constants and exports

### `mods/native/pebble_native/src/mods/god_mode.rs`

| constant / export | value | evidence |
|---|---|---|
| `HOOK_VA_2801` | 0x1403AA330 | 2801 damage entry, `push r15; push r14; push r13` |
| `RESUME_VA_2801` | 0x1403AA336 | `hook + 6` = `push r12` |
| `REALM_OFFSET_2801` | 0x40D0 | offsets.md row 46 (0xB510 -> 0x40D0, 74 supports) |
| `STUB_VA_2801` | 0x142DCD850 | `caves.py` 2801 `text_padding` 0x142DCD4D0 + 0x380 |
| `FLAG_VA_2801` | 0x142DCD9EB | `STUB_VA_2801 + FLAG_OFFSET` (`0x19B`) |
| `PEBBLE_GOD_MODE_FLAG_VA_2801` | static = 0x142DCD9EB | read by `god_mode.flag-address` |
| `PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801` | AtomicU64 | manifest `original_export` |
| `pebble_handler_god_mode_damage_2801` | handler | calls `damage_handler(ctx, REALM_OFFSET_2801, FLAG_VA_2801, ...)` |
| `pebble_tramp_god_mode_damage_2801` / `PEBBLE_TRAMP_GOD_MODE_DAMAGE_2801` | trampoline | `crate::pebble_trampoline!` |
| `pebble_test_god_mode_damage_2801` | seam | `decide_with(client, flag, REALM_OFFSET_2801)` |

### `mods/native/pebble_native/src/mods/god_mode_chat.rs`

| constant / export | value | evidence |
|---|---|---|
| `HOOK_VA_2801` | 0x14008A466 | 2801 `lea rax,[rsp+0x1a0]` |
| `ORIGINAL_2801` | `488d8424a0010000` | 2801 bytes at the hook |
| `RESUME_VA_2801` | 0x14008A46E | `mov [rsp+0x420],rax` |
| `EPILOGUE_VA_2801` | 0x14008A808 | 2801 epilogue `movaps xmm6,[rsp+0x5f0]` |
| `MAX_HEALTH_VA_2801` | 0x1401084A0 | 2301 0x1400E93F0, same prologue shape and `sub rsp,0x128` frame |
| `PRINTER_VA_2801` | 0x1403C5F60 | 2301 0x14032B0A0, same `push r15..rbx` printer prologue |
| `HEALTH_OFFSET_2801` | 0x1BCAC | offsets.md row 728 (0x19F48 -> 0x1BCAC, 9 supports); `0x1403aa3c8`, `0x1403aabc6` |
| `FLAG_VA_2801` | 0x142DCD9EB | `crate::mods::god_mode::FLAG_VA_2801` |
| `CTX_RBX` / `CLIENT_SLOT_2801` | 0x28 | `JmpContext::rbx` in `context.rs`; `mov rbx,rcx` at 0x14008A384 |
| `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` | static (manifest slot `"0x28"`) | read by the 2801 handler |
| `PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801` | AtomicU64 | manifest `original_export` |
| `PEBBLE_SKIP_GOD_MODE_CHAT_2801` | AtomicU64 | manifest `skip_export` |
| `pebble_handler_god_mode_chat_2801` | handler | rsi/rdi line, rbx client via slot, epilogue skip on consumed command |
| `pebble_tramp_god_mode_chat_2801` / `PEBBLE_TRAMP_GOD_MODE_CHAT_2801` | trampoline | `crate::pebble_jmp_trampoline!` |
| `pebble_test_god_mode_chat_2801` | seam | `seam(..., HEALTH_OFFSET_2801)` |

## Client fields the native handlers read (2801)

| role | 2301 | 2801 | evidence |
|---|---:|---:|---|
| damage realm kind | 0xB510 | 0x40D0 | offsets.md row 46, 74 supports |
| damage health | 0x19F48 | 0x1BCAC | offsets.md row 728, 9 supports; `0x1403aa3c8`, `0x1403aabc6` |
| damage dead | 0x19FB0 | 0x1BD14 | offsets.md row 232, 27 supports; `0x1403aa3a2` |
| damage position | 0x19EF4 | 0x1BC50 | offsets.md row 66, 55 supports; `0x1403aa4ab` |
| chat heal field | 0x19F48 | 0x1BCAC | offsets.md row 728 |
| god flag | 0x142626E6B | 0x142DCD9EB | stub address + `FLAG_OFFSET` 0x19B |

## Verification

- Rust unit tests: `cargo test --release god_mode` in
  `mods/native/pebble_native` with
  `PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`
  -> **34 passed; 0 failed** (exit 0). Includes
  `god_mode::tests::documented_2801_addresses`,
  `god_mode::tests::decide_with_uses_the_2801_realm_offset`,
  `god_mode_chat::tests::documented_2801_addresses`,
  `god_mode_chat::tests::seam_2801_toggles_the_flag_and_heals_at_the_2801_health_offset`,
  `god_mode_chat::tests::the_2801_client_register_slot_names_rbx`; all
  2301/2103/1602 tests still pass unchanged.
- Differential native checks (`python -m _re.native_check` with the built DLL,
  all god_mode checks): **result: PASS**, 1916 PASS lines, 0 FAIL.
  `god_mode.damage@2801` ran 12 cases (flag/realms at base and relocated image
  bases), `god_mode.chat@2801` ran 58 cases, and `god_mode.flag-address`
  checked 2801's flag VA (0x142DCD9EB) against the DLL export.
- 2801 site check: `native_mods.select(['god_mode.damage', 'god_mode.chat'],
  build='2801')` selects the two 2801 hooks; `verify_sites` returns 2 on the
  raw 2801 image; `check_displaced` accepts both originals; the slot export
  `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` exists in the DLL and
  `hook_slots` returns `[('PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT', 40)]`.
  All `_2801` exports present: `PEBBLE_GOD_MODE_FLAG_VA_2801`,
  `PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801`,
  `PEBBLE_TRAMP_GOD_MODE_DAMAGE_2801`,
  `PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801`,
  `PEBBLE_SKIP_GOD_MODE_CHAT_2801`,
  `PEBBLE_TRAMP_GOD_MODE_CHAT_2801`,
  `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT`.
- Launcher dry run (the brief's command with `PEBBLE_EXTRA_MODS` set and
  `--native-mods all`): `verify_sites` fails only on other groups' hooks -
  `chat_notice.dispatch` (0x140341aa1) and `hub_potlings.immune`
  (0x140ce211f) - and skips unrelated mods without 2801 tables
  (`v-trigger`, `chat_notice_1602`, `hub_potlings_1602`). No god_mode hook or
  patch is named.
- `python -m _re.test_god_mode_1207`: **Ran 36 tests ... OK** (exit 0),
  including the 2801 stub emulation and 2801 exe byte checks.

## Unverified / unresolved

- Not launched in game (per the brief); the 2801 hooks, stub and slot are not
  exercised live.
- Cave families `text_padding` (stub, flag) and `rdata_padding` (local rows)
  are `status="proposed"` in `caves.py`; `RUNTIME_VERIFIED["2801"]` is empty
  and the runtime cave audit on a live 2801 client has not run.
- The 2801 damage/death function `0x1403AA330` does not contain a direct
  `[reg+0x40D0]` realm read in its own body (the 2301 twin read `[rsi+0xB510]`
  at `0x140309675`); the handler still reads the realm kind at `+0x40D0`
  (offsets.md row 46, 74 supports; hub_portal/hub_arena_pvp/slash_prefix use
  the same field on 2801). This is not exercised live.
- The full launcher dry run still fails on other groups' 2801 hooks
  (`chat_notice.dispatch`, `hub_potlings.immune`), not on any file in this
  task.
