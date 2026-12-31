# 2801 native hook table - tp-command, back-command, god-mode

Port of the native hooks of `tp-command`, `back-command` and `god-mode` from
build 2301 (`2026122301`) to build 2801 (`2026122801`).

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, PE timestamp 1798602158, ImageBase `0x140000000`.
Every 2801 `original` below was read from that exe with pefile and is
byte-identical there. The 2801 mod code, manifests, Rust constants and native
checks were already in place; this task adds the missing 2801 Python test
classes and the two reports.

The four hooks keep their 2301 hook ids and are selected for 2801 through the
per-build override manifests:

- `mods/native/pebble_native/manifest/tp_command-2801.json`
- `mods/native/pebble_native/manifest/back_command-2801.json`
- `mods/native/pebble_native/manifest/god_mode-2801.json`
- `mods/native/pebble_native/manifest/god_mode_chat-2801.json`

Each override has `"builds": ["2801"]` and replaces the base manifest for that
build. The 2301 manifests and the 2301/2103 tables are untouched.

## Hook table

`2301 VA` is the 2301 pin; `2801 VA` is the ported hook; `2801 original` is the
displaced instruction stream at the 2801 VA; `resume`/`skip` are the exact
continuations the handler selects. All four are `ACTION_SKIP` hooks on 2801
except the early return of `god_mode.damage`.

| hook | 2301 VA | 2801 VA | entry | 2801 original | resume | skip | how found |
|---|---:|---:|---|---|---|---|---|
| `back_command.chat` | 0x140078F1F | **0x14008A3BF** | jmp | `84c00f8541040000` | 0x14008A3C7 | 0x14008A808 | Drift `moved` (unique normalized match with +-16-byte context -> 0x14008a3bf). 2301 chat chain moved as one block by delta `+0x114A0`: 2801 chat-submit 0x14008A310 (2301 0x140078E70). 2801 disassembly: `0x14008a3ab mov rsi,rax; mov rdi,rdx`, `0x14008a3bf test al,al; jne 0x14008a808` (dispatcher hit), `0x14008a3c7 cmp byte [rsi],0x2f; jne 0x14008a466` (plain chat). Decompiles `_re/decompiled/zword/2801/chat_chain_2801.c`, `chat_submit_2801.c`; `docs/builds/2801/drift.md:122` |
| `god_mode.damage` | 0x140306950 | **0x1403AA330** | function | `415741564155` (`push r15; push r14; push r13`) | 0x1403AA336 | - | Drift `moved` -> 0x1403aa320 (8 normalized matches, k-mer 4/10) but that candidate is **wrong**: 0x1403AA320 is a 2-byte `ud2` function (`0f 0b`) in front of the real entry. 2801 `0x1403aa330 push r15; push r14; push r13; ... sub rsp,0x2d8` (2301 `0x140306950`, frame 0x3E8), resume 0x1403AA336 (`push r12; push rsi; push rdi; push rbp; push rbx`). Early guard matches 2301 (`test edx,edx; jle`, `cmp byte [rcx+0x1bd14],0; jne`, `movss xmm0,[rsi+0x1bcb4]`). Decompile `_re/decompiled/zword/2801/damage_death_2801_real.c:17`; `docs/builds/2801/pins-chat-b.md` |
| `god_mode.chat` | 0x140078FC6 | **0x14008A466** | jmp | `488d8424a0010000` (`lea rax,[rsp+0x1a0]`, **not** 2301's `lea rax,[rsp+0x190]`) | 0x14008A46E | 0x14008A808 | Drift `moved` -> 0x140072536 is a generic match, **not** the instruction (it does not sit at the +0x114A0 chat-chain offset). 2801 disassembly: `0x14008a466 lea rax,[rsp+0x1a0]`, `0x14008a46e mov [rsp+0x420],rax`, `0x14008a808 movaps xmm6,[rsp+0x5f0]` (epilogue). Decompiles `chat_chain_2801.c`, `chat_submit_2801.c`; `docs/builds/2801/pins-chat-b.md` |
| `tp_command.chat` | 0x140078F02 | **0x14008A3A2** | jmp | `4885d20f845d040000` (`test rdx,rdx; je 0x14008A808`) | 0x14008A3AB | 0x14008A808 | Drift `moved` -> 0x14008a3a2 (8 normalized matches, k-mer 2/10); chain delta `+0x114A0` confirms: 2301 0x140078F02 + 0x114A0 = 0x14008A3A2, same internal spacing, je target = 2801 epilogue 0x14008A808. 2801 `0x14008a3ab mov rsi,rax; mov rdi,rdx`. `docs/builds/2801/drift.md:47`; `chat_chain_2801.c`; teleport routine `0x14008D080` (`teleport_2801.c`, 2301 0x14007BBC0) |

Additional 2801 targets used by these hooks:

| target | 2301 | 2801 | evidence |
|---|---:|---:|---|
| chat printer | 0x14032B0A0 | **0x1403C5F60** | 2301/2801 chat-submit both call it; `chat_printer_2801.c`; same `push r15..rbx` prologue per `pins-chat-b.md` |
| chat epilogue | 0x140079368 | **0x14008A808** | `0x14008a808 movaps xmm6,[rsp+0x5f0]`; `+0x114A0` from 2301 |
| tp coordinate-teleport routine | 0x14007BBC0 | **0x14008D080** | `tp_command.rs` `TELEPORT_VA_2801`; `teleport_2801.c`; tested by `TpBridge2801Tests` at the stub call site |
| max-health routine (`.heal`) | 0x1400E93F0 | **0x1401084A0** | `god_mode_chat.rs` `MAX_HEALTH_VA_2801`; `max_health_candidate_2801.c`; same prologue shape and `sub rsp,0x128` frame |
| back-command damage entry | 0x140306950 | **0x1403AA330** | same function as `god_mode.damage`; stub enters at resume 0x1403AA336 past the prologue |
| shared handler router | 0x143419F38 | **0x143D05E64** | `slash_prefix_1207._H2801["SHARED_ROUTER_ADDRESS"]`, `xdata_padding` 0x143D05DE4 + 0x80; used by the back-command and god-mode stubs |

## Hook metadata in the 2801 manifests

| field | `tp_command.chat` | `back_command.chat` | `god_mode.damage` | `god_mode.chat` |
|---|---|---|---|---|
| mod | `tp-command` | `back-command` | `god-mode` | `god-mode` |
| default | true | true | true | true |
| hook_va | 0x14008A3A2 | 0x14008A3BF | 0x1403AA330 | 0x14008A466 |
| original | `4885d20f845d040000` | `84c00f8541040000` | `415741564155` | `488d8424a0010000` |
| entry | `jmp` | `jmp` | `function` | `jmp` |
| resume_va | 0x14008A3AB | 0x14008A3C7 | 0x1403AA336 | 0x14008A46E |
| skip_va | 0x14008A808 | 0x14008A808 | - | 0x14008A808 |
| original_export | `PEBBLE_ORIGINAL_TP_COMMAND_2801` | `PEBBLE_ORIGINAL_BACK_COMMAND_2801` | `PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801` | `PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801` |
| skip_export | `PEBBLE_SKIP_TP_COMMAND_2801` | `PEBBLE_SKIP_BACK_COMMAND_2801` | - | `PEBBLE_SKIP_GOD_MODE_CHAT_2801` |
| trampoline_export | `PEBBLE_TRAMP_TP_COMMAND_2801` | `PEBBLE_TRAMP_BACK_COMMAND_2801` | `PEBBLE_TRAMP_GOD_MODE_DAMAGE_2801` | `PEBBLE_TRAMP_GOD_MODE_CHAT_2801` |
| slots | `{"PEBBLE_TP_COMMAND_CLIENT_SLOT": "0x28"}` | `{"PEBBLE_BACK_COMMAND_CLIENT_SLOT": "0x28"}` | - | `{"PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT": "0x28"}` |
| exclude_patches | `hook`, `stub`, `player-stub`, `player-data` | `chat-hook` | `damage-hook` | `chat-hook` |
| builds | `["2801"]` | `["2801"]` | `["2801"]` | `["2801"]` |

`tp_command.chat` supersedes the whole tp chain (hook, coordinate stub, player
stub and player data) because the native handler parses and executes it itself.
`back_command.chat` supersedes only `back-command/chat-hook`; its stub, data
block and local back/kill rows stay Python. `god_mode.chat` supersedes only
`god-mode/chat-hook`; the stub that owns the flag byte and the local-command
rows stays Python. `god_mode.damage` supersedes only `god-mode/damage-hook`.

## Register difference: the 2801 chat client slot

On 2301 the `tp_command.chat` and `back_command.chat` handlers read the client
from `[rsp+0x70]` (`CLIENT_SLOT`/`CLIENT_STACK_OFFSET` = 0x70). On 2801 the
chat-submit function `0x14008A310` stores the client in **`rbx`** (`mov rbx,rcx`
at `0x14008A384`) and never writes `[rsp+0x70]` before the hooks. The 2801
handlers therefore read the client through launcher-written slots:

- `PEBBLE_TP_COMMAND_CLIENT_SLOT` = `0x28`
- `PEBBLE_BACK_COMMAND_CLIENT_SLOT` = `0x28`
- `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` = `0x28`

`0x28` is `JmpContext::rbx`: `JmpContext` offsets are `rsp` 0x00, `flags` 0x08,
`rax` 0x10, `rcx` 0x18, `rdx` 0x20, **`rbx` 0x28**, `rbp` 0x30, `rsi` 0x38,
`rdi` 0x40, `r8` 0x48, `r9` 0x50, `r10` 0x58, `r11` 0x60, `r12` 0x68,
`r13` 0x70, `r14` 0x78, `r15` 0x80. An unwritten (0), unknown or null slot
fails closed: `tp_command.rs` and `back_command.rs` leave the client null
(`ACTION_SKIP` with the stock continuation selected), `god_mode_chat.rs` returns
`ACTION_CONTINUE`. `god_mode.damage` takes the client in `rcx`, so it has no
slot. The launcher writes slot values into the DLL's exported `AtomicU64`
(`mods/clientside/src/memory_patch.py:400-406`).

## Rust constants and exports

### `mods/native/pebble_native/src/mods/tp_command.rs`

| constant / export | value | evidence |
|---|---|---|
| `HOOK_VA_2801` | 0x14008A3A2 | 2801 `test rdx,rdx; je 0x14008A808` |
| `ORIGINAL_2801` | `48 85 D2 0F 84 5D 04 00 00` | 2801 bytes at the hook |
| `RESUME_VA_2801` | 0x14008A3AB | `mov rsi,rax` continuation |
| `EPILOGUE_VA_2801` | 0x14008A808 | 2801 chat epilogue |
| `TELEPORT_VA_2801` | 0x14008D080 | 2801 coordinate-teleport routine |
| `PRINTER_VA_2801` | 0x1403C5F60 | 2801 local chat printer |
| `CLIENT_SLOT_2801` | 0x28 | `JmpContext::rbx`; manifest slot `PEBBLE_TP_COMMAND_CLIENT_SLOT` |
| `PEBBLE_TP_COMMAND_CLIENT_SLOT` | `AtomicU64` | manifest slot `"0x28"`; handler reads it with `register_at` |
| `PEBBLE_ORIGINAL_TP_COMMAND_2801` | `AtomicU64` | `original_export` |
| `PEBBLE_SKIP_TP_COMMAND_2801` | `AtomicU64` | `skip_export`; `select_2801` stores RESUME or EPILOGUE |
| `pebble_handler_tp_command_2801` | handler | `apply_2103` with `GameEffects2801`; `Pass -> RESUME_VA_2801`, `Empty/Consumed -> EPILOGUE_VA_2801`, returns `ACTION_SKIP` |
| `pebble_tramp_tp_command_2801` / `PEBBLE_TRAMP_TP_COMMAND_2801` | trampoline | `crate::pebble_jmp_trampoline!` |

### `mods/native/pebble_native/src/mods/back_command.rs`

| constant / export | value | evidence |
|---|---|---|
| `HOOK_VA_2801` | 0x14008A3BF | 2801 `test al,al; jne 0x14008A808` |
| `ORIGINAL_2801` | `84 C0 0F 85 41 04 00 00` | 2801 bytes at the hook |
| `RESUME_VA_2801` | 0x14008A3C7 | `cmp byte [rsi],0x2f` continuation |
| `EPILOGUE_VA_2801` | 0x14008A808 | 2801 chat epilogue |
| `PRINTER_VA_2801` | 0x1403C5F60 | 2801 local chat printer |
| `DAMAGE_RESUME_VA_2801` | 0x1403AA336 | 2801 damage function past its three entry pushes |
| `CLIENT_SLOT_2801` | 0x28 | `JmpContext::rbx`; manifest slot `PEBBLE_BACK_COMMAND_CLIENT_SLOT` |
| `CTX_RBX` / `CTX_RSI` / `CTX_RDI` / `CTX_R9` / `CTX_R15` | 0x28 / 0x38 / 0x40 / 0x50 / 0x80 | `JmpContext` offsets |
| `DEATH_POS_2801` | 0x100B8 | 2801 DeathOrigin position |
| `DEATH_REALM_LEN_2801` / `DEATH_REALM_PTR_2801` | 0x10090 / 0x10098 | 2801 recorded realm String |
| `REALM_TAG_2801` / `REALM_PTR_2801` / `REALM_LEN_2801` | 0xFD00 / 0xFD20 / 0xFD28 | 2801 current realm Option |
| `POSITION_2801` / `PREVIOUS_2801` / `VELOCITY_2801` | 0x1BC50 / 0x1BC5C / 0x1BC68 | 2801 player block |
| `HEALTH_2801` / `HURT_COOLDOWN_2801` / `DEAD_2801` | 0x1BCAC / 0x1BCB4 / 0x1BD14 | 2801 player block |
| `FLY_CAPABILITY_2801` / `FLY_TOGGLE_2801` | 0x1C299 / 0x1C29A | 2801 fly flags |
| `BACK_LAYOUT_2801` | `BackLayout` | selected by the 2801 handler |
| `PEBBLE_BACK_COMMAND_CLIENT_SLOT` | `AtomicU64` | manifest slot `"0x28"` |
| `PEBBLE_ORIGINAL_BACK_COMMAND_2801` | `AtomicU64` | `original_export` |
| `PEBBLE_SKIP_BACK_COMMAND_2801` | `AtomicU64` | `skip_export` |
| `pebble_handler_back_command_2801` | handler | `select_target_2801(al, apply_with(...))`: `Consumed -> EPILOGUE_VA_2801`; `Formatter -> EPILOGUE_VA_2801 if al != 0 else RESUME_VA_2801`; returns `ACTION_SKIP` |
| `pebble_tramp_back_command_2801` / `PEBBLE_TRAMP_BACK_COMMAND_2801` | trampoline | `crate::pebble_jmp_trampoline!` |

### `mods/native/pebble_native/src/mods/god_mode.rs`

| constant / export | value | evidence |
|---|---|---|
| `HOOK_VA_2801` | 0x1403AA330 | 2801 damage entry, `push r15; push r14; push r13` |
| `RESUME_VA_2801` | 0x1403AA336 | `hook + 6` = `push r12` |
| `REALM_OFFSET_2801` | 0x40D0 | offsets.md row 46 (0xB510 -> 0x40D0, 74 supports) |
| `STUB_VA_2801` | 0x142DCD850 | `text_padding` 0x142DCD4D0 + 0x380 |
| `FLAG_VA_2801` | 0x142DCD9EB | `STUB_VA_2801 + FLAG_OFFSET` (0x19B) |
| `PEBBLE_GOD_MODE_FLAG_VA_2801` | static = 0x142DCD9EB | read by `god_mode.flag-address` |
| `PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801` | `AtomicU64` | `original_export` |
| `PEBBLE_TRAMP_GOD_MODE_DAMAGE_2801` | trampoline | `crate::pebble_trampoline!` |
| `pebble_handler_god_mode_damage_2801` | handler | `damage_handler(ctx, REALM_OFFSET_2801, FLAG_VA_2801, ...)` |
| `pebble_test_god_mode_damage_2801` | seam | `decide_with(client, flag, REALM_OFFSET_2801)` |

### `mods/native/pebble_native/src/mods/god_mode_chat.rs`

| constant / export | value | evidence |
|---|---|---|
| `HOOK_VA_2801` | 0x14008A466 | 2801 `lea rax,[rsp+0x1a0]` |
| `ORIGINAL_2801` | `488d8424a0010000` | 2801 bytes at the hook |
| `RESUME_VA_2801` | 0x14008A46E | `mov [rsp+0x420],rax` |
| `EPILOGUE_VA_2801` | 0x14008A808 | 2801 chat epilogue |
| `MAX_HEALTH_VA_2801` | 0x1401084A0 | 2801 max-health routine |
| `PRINTER_VA_2801` | 0x1403C5F60 | 2801 local chat printer |
| `HEALTH_OFFSET_2801` | 0x1BCAC | offsets.md row 728 (0x19F48 -> 0x1BCAC, 9 supports) |
| `FLAG_VA_2801` | 0x142DCD9EB | `god_mode::FLAG_VA_2801` |
| `CTX_RBX` / `CLIENT_SLOT_2801` | 0x28 | `JmpContext::rbx`; manifest slot `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` |
| `PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801` | `AtomicU64` | `original_export` |
| `PEBBLE_SKIP_GOD_MODE_CHAT_2801` | `AtomicU64` | `skip_export` |
| `PEBBLE_TRAMP_GOD_MODE_CHAT_2801` | trampoline | `crate::pebble_jmp_trampoline!` |
| `pebble_handler_god_mode_chat_2801` | handler | `rsi`/`rdi` line, client via slot, `apply_at(...)`; ordinary/empty chat replays the displaced `lea` and resumes at `RESUME_VA_2801`; a consumed command skips to `EPILOGUE_VA_2801` |
| `pebble_test_god_mode_chat_2801` | seam | `seam(..., HEALTH_OFFSET_2801)` |

## Client-field table (2301 -> 2801)

| role | 2301 | 2801 | evidence |
|---|---:|---:|---|
| DeathOrigin position (x,y,z f32) | 0x197A0 | 0x100B8 | `death_origin_2801.c:31`; `stock_back_2801.c:264-271` |
| DeathOrigin realm len (stub word) | 0x197B0 | 0x10090 | `death_origin_2801.c:28`; `stock_back_2801.c:264-270` |
| DeathOrigin realm ptr | 0x197B8 | 0x10098 | `death_origin_2801.c:29`; `stock_back_2801.c:270` |
| DeathOrigin realm third word | - | 0x100A0 | `stock_back_2801.c:269` compares `[rdx+0x100A0]` with current realm length |
| DeathOrigin float / byte fields | - | 0x100C4 / 0x100C8 / 0x100CC | `death_origin_2801.c:32-35` |
| current realm Option tag | 0x29E0 | 0xFD00 | offsets.md `moves` support 36; `stock_back_2801.c:265-269` |
| current realm key ptr | 0x2A00 | 0xFD20 | offsets.md `moves` support 24 |
| current realm key len | 0x2A08 | 0xFD28 | offsets.md `moves` support 24 |
| position | 0x19EF4 | 0x1BC50 | offsets.md `moves` support 55; `0x1403aa4ab` |
| previous | 0x19F00 | 0x1BC5C | offsets.md `moves` support 8 |
| velocity | 0x19F0C | 0x1BC68 | offsets.md `moves` support 8 |
| health | 0x19F48 | 0x1BCAC | offsets.md `moves` support 9; `0x1403aa3c8`, `0x1403aabc6` |
| hurt cooldown | 0x19F50 | 0x1BCB4 | offsets.md `moves` support 3; `0x1403aa3ab` |
| dead | 0x19FB0 | 0x1BD14 | offsets.md `moves` support 27; `0x1403aa3a2` |
| fly capability | 0x1A541 | 0x1C299 | offsets.md `moves` support 29 |
| fly toggle | 0x1A542 | 0x1C29A | offsets.md `moves` support 20 |
| realm kind (Hall = 1) | 0xB510 | 0x40D0 | offsets.md `moves` support 74 |
| god flag byte | 0x142626E6B | 0x142DCD9EB | stub 0x142DCD850 + `FLAG_OFFSET` 0x19B |
| damage frame | 0x3E8 | 0x2D8 | `0x1403aa33c sub rsp,0x2d8` |
| chat-submit frame | 0x5E8 | 0x698 | `0x14008a31c sub rsp,0x698` |

## Test totals

Python only (no cargo, no game launch):

```text
python -m unittest _re.test_tp_player_1207 _re.test_tp_bridge_1207 _re.test_back_command_1207 _re.test_god_mode_1207
Ran 120 tests in 2.802s
OK
EXIT=0
```

- `_re.test_tp_player_1207 _re.test_tp_bridge_1207 _re.test_back_command_1207`:
  **Ran 84 tests ... OK** (baseline 63 tests OK; +21 new 2801 tests).
- `_re.test_god_mode_1207`: **Ran 36 tests ... OK** (includes
  `GodMode2801CodeTests` and `GodMode2801ExeTests`).

The 2801 classes go through the existing unicorn harnesses for the generated
2801 stubs, including relocated-base runs, and the back-command harness maps the
0x1403C5000 printer window 0x2000 bytes (0x1403C5F60 is 0xA0 bytes before a
page end), matching the successor-page workaround in
`_re/test_slash_prefix_1207.py:1723-1732`.

## Unresolved / not verified

- Not launched in game (per the brief); none of the four 2801 hooks is
  exercised live.
- `cargo` was not run in this task (another agent owns the DLL build); the
  existing god-mode report `docs/builds/2801/native-hooks-chat-b.md` records
  its earlier `cargo test --release god_mode` result (34 passed), but no
  rebuild was done here.
- The `text_padding`, `rdata_padding`, `rdata_tp_player_stub`,
  `rdata_tp_player_data`, `rdata_back_stub`, `rdata_back_data` and `reloc_tail`
  families are `status="proposed"` in `caves.py`; `RUNTIME_VERIFIED["2801"]` is
  empty and the live cave audit is still pending.
