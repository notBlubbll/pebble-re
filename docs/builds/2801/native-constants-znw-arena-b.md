# 2801 native constants audit - arena_keep_inventory, creative_keep_inventory

Every 2801 constant and offset introduced for the four hooks of
`arena_keep_inventory` and `creative_keep_inventory`, with its evidence.
Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`.
The 2301 manifests and the `_2301` constants are untouched.

## Slot rule

Every per-build value is a manifest `slots` key and the Rust handler reads the
exported `AtomicU64`. **A slot value of 0 means the 2301 behaviour**: the 2301
manifests have none of the new keys, so they write nothing and every slot stays
0. `native/manifest-2801.json` sets the 2801 values. Unknown values fail closed
(continue, or no client).

## arena_keep_inventory

| constant | value | 2801 slot | 2301 behaviour | evidence |
|---|---:|---|---|---|
| `NO_GRAVE_VA_2301` | 0x14030a124 | - | 2301 hook site | `manifest-2301.json` `hook_va` |
| `NO_GRAVE_ORIGINAL_2301` | `4c89fa4d89f0` | - | 2301 bytes | `manifest-2301.json` |
| `NO_GRAVE_RESUME_2301` / `SKIP_2301` | 0x14030a12a / 0x14030a12f | - | 2301 | `manifest-2301.json` |
| `GRAVE_ANSWER_AT_2301` | 0x190 | - | mode 0 writes here | 2301 `lea rcx,[rsp+0x190]` at `0x14030a114` |
| `NO_GRAVE_VA_2801` | 0x1403ac1d8 | `hook_va` | - | 2801 exe bytes `e8a3edccff` |
| `NO_GRAVE_ORIGINAL_2801` | `e8a3edccff` | - | - | `call 0x14007af80` |
| `NO_GRAVE_CALL_TARGET_2801` | 0x14007af80 | - | - | `call_target(0x1403ac1d8, e8a3edccff)` (const-asserted and tested) |
| `NO_GRAVE_RESUME_2801` / `SKIP_2801` | 0x1403ac1dd | `resume_va` / `skip_va` | - | `test al,al` at `0x1403ac1dd`; 2801 has no stack answer slot, so skipping the call lands there |
| `NO_GRAVE_MODE_2301` | 0 | - | write dword 0 at `[rsp+0x190]` | 2301 handler |
| `NO_GRAVE_MODE_2801` | 1 | `PEBBLE_ARENA_KEEP_INVENTORY_NO_GRAVE_MODE` = `0x1` | - | the 2801 handler clears `al` (`ctx.rax &= !0xff`) |
| `NO_DRAIN_VA_2301` | 0x14030a192 | - | 2301 hook site | `manifest-2301.json` |
| `NO_DRAIN_ORIGINAL_2301` | `488d8c2400010000` | - | 2301 bytes | `manifest-2301.json` |
| `NO_DRAIN_RESUME_2301` / `SKIP_2301` | 0x14030a19a / 0x14030a1a2 | - | 2301 | `manifest-2301.json` |
| `DRAINED_AT_2301` | 0x100 | - | slot 0 offset | 2301 `lea rcx,[rsp+0x100]` |
| `DRAINED_SIZE` | 24 | - | 24 bytes | three qwords |
| `NO_DRAIN_VA_2801` | 0x1403ac1e5 | `hook_va` | - | 2801 exe bytes `488d8c24a0000000` |
| `NO_DRAIN_ORIGINAL_2801` | `488d8c24a0000000` | - | - | `lea rcx,[rsp+0xa0]` |
| `NO_DRAIN_RESUME_2801` | 0x1403ac1ed | `resume_va` | - | `mov rdx,rdi` |
| `NO_DRAIN_SKIP_2801` | 0x1403ac1f5 | `skip_va` | - | `mov rax,[rsp+0xa0]`; resume + 8 |
| `DRAINED_AT_2801` | 0xa0 | `PEBBLE_ARENA_KEEP_INVENTORY_DRAINED_AT` = `0xa0` | - | the Vec is at `rsp+0xa0..0xb8` |
| `DRAIN_CALL_TARGET_2801` | 0x141c538e0 | - | - | `call 0x141c538e0` at `0x1403ac1f0` |
| `KEY_PTR_OFFSET` | 0xb538 -> 0x4110 | `PEBBLE_ARENA_KEEP_INVENTORY_KEY_PTR` = `0x4110` | read slot | 2801 realm-key setter `0x140456080` (twin of 2301 `0x1403b27e0`) writes cap/ptr/len at `+0x4108/+0x4110/+0x4118` |
| `KEY_LEN_OFFSET` | 0xb540 -> 0x4118 | `PEBBLE_ARENA_KEEP_INVENTORY_KEY_LEN` = `0x4118` | read slot | same |
| `HEAD_PTR_OFFSET` | 0xb520 -> 0x40e0 | `PEBBLE_ARENA_KEEP_INVENTORY_HEAD_PTR` = `0x40e0` | read slot | `_re/offset_drift_2801.json`: 0xb520 -> 0x40e0 (31 sites) |
| `HEAD_LEN_OFFSET` | 0xb528 -> 0x40e8 | `PEBBLE_ARENA_KEEP_INVENTORY_HEAD_LEN` = `0x40e8` | read slot | drift: 0xb528 -> 0x40e8 (31 sites) |
| `REALM_KIND_OFFSET` | 0xb510 -> 0x40d0 | `PEBBLE_ARENA_KEEP_INVENTORY_REALM_KIND` = `0x40d0` | read slot | drift: 0xb510 -> 0x40d0 (74 sites) |
| `POS_OFFSET` | 0x19ef4 -> 0x1bc50 | `PEBBLE_ARENA_KEEP_INVENTORY_POS` = `0x1bc50` | read slot | drift: 0x19ef4 -> 0x1bc50 (55 sites); x/y/z at +0/+4/+8 unchanged (three f32) |
| `ARENA_MIN` / `ARENA_MAX` | `[1,65,98]` / `[31,69,127]` | same | same | `worlds/hub/hub_arena.json`; the same box as `hub_arena_pvp` |
| `HALL_KIND` / `GRAVE_NONE` / `ARENA_KEY` | 1 / 0 / `pvp-arena` | same | same | server-side constants |

## creative_keep_inventory

| constant | value | 2801 slot | 2301 behaviour | evidence |
|---|---:|---|---|---|
| `ENTER_VA_2301` | 0x1403bd96e | - | 2301 site | `manifest-2301.json` |
| `ENTER_ORIGINAL_2301` | `e88d69f5ff` | - | 2301 bytes | `manifest-2301.json` |
| `ENTER_TARGET_VA_2301` | 0x140314300 | - | slot 0 fallback | `call_target(0x1403bd96e, e88d69f5ff)` |
| `ENTER_RESUME_VA_2301` | 0x1403bd973 | - | 2301 resume | `manifest-2301.json` |
| `ENTER_VA_2801` | 0x14046237a | `hook_va` | - | 2801 exe bytes `e8a162f5ff` |
| `ENTER_ORIGINAL_2801` | `e8a162f5ff` | - | - | `call 0x1403b8620` |
| `ENTER_TARGET_VA_2801` | 0x1403b8620 | `PEBBLE_CREATIVE_KEEP_INVENTORY_ENTER_TARGET` = `0x1403b8620` | 0 -> the 2301 target | `call_target(0x14046237a, e8a162f5ff)` |
| `ENTER_RESUME_VA_2801` | 0x14046237f | `resume_va` | - | `movd xmm0,[r13+0x1bc74]` |
| `RESTORE_VA_2301` | 0x1403bedb9 | - | 2301 site | `manifest-2301.json` |
| `RESTORE_ORIGINAL_2301` | `418bac2490a10100` | - | 2301 bytes | `manifest-2301.json` |
| `RESTORE_RESUME_VA_2301` | 0x1403bedc1 | - | 2301 resume / skip | `manifest-2301.json` |
| `RESTORE_VA_2801` | 0x1404633ef | `hook_va` | - | 2801 exe bytes `418bb5e8be0100` (`mov esi,[r13+0x1bee8]`) |
| `RESTORE_ORIGINAL_2801` | `418bb5e8be0100` | - | - | 7 bytes |
| `RESTORE_RESUME_VA_2801` | 0x1404633f6 | `resume_va` / `skip_va` | - | `lea rdi,[r13+0x198a8]` |
| `CLIENT_INVENTORY` | 0x1570 -> 0x19750 | `PEBBLE_CREATIVE_KEEP_INVENTORY_CLIENT_INVENTORY` = `0x19750` | 0 -> 0x1570 | drift: 0x1570 -> 0x19750 (31 sites) |
| `INVENTORY_SIZE` | 0x400 -> 0x418 | - (constant) | - | 2801 `mov r8d,0x418` at `0x1404633e1` |
| `MAIN_CAP` / `MAIN_PTR` / `MAIN_LEN` | 0x00 / 0x08 / 0x10 | - | unchanged | the hotbar Vec header at the start of Inventory |
| `STACK_BYTES` | 0x20 | - | unchanged | 2801 drain `0x141c538e0` iterates in `(v << 5)` steps |
| `STACK_N` | 0x16 | - | unchanged (const-asserted) | id at `+0x14`, count at `+0x16` of a stack (`_re/decompiled/zword/2801/unlock_creative_inventory.c`) |
| `GAME_DEALLOC_VA` | 0x141ae8c70 -> 0x14228f840 | `PEBBLE_CREATIVE_KEEP_INVENTORY_DEALLOC` = `0x14228f840` | 0 -> the 2301 thunk | 2801 exe at `0x14228f840`: `e9 3b 46 ab 00` = `jmp 0x142d43e80` |
| `CTX_R12` / `CTX_R13` | 0x68 / 0x70 | `PEBBLE_CREATIVE_KEEP_INVENTORY_RESTORE_CLIENT_SLOT` = `0x70` | 0 -> `r12`; 0x70 -> `r13`; anything else -> no client (fail closed) | 2801 restore site reads `[r13+0x1bee8]`; 2301 read `[r12+0x1a190]` |

## Size note: Inventory on 2801

The `Inventory` struct is `0x418` bytes on 2801 (`0x400` on 2301), but the hotbar
`Vec<Stack>` header at its start and the 0x20-byte `Stack` layout (id `+0x14`,
count `+0x16`) are unchanged; the new fields sit at `+0x400` and `+0x40e`.

## Verification

- `cargo test --release arena_keep_inventory`: 22 passed, 0 failed.
- `cargo test --release creative_keep_inventory`: 16 passed, 0 failed.
- `_re.native_check` (2301 and 2801 ids of both mods): PASS.
- `native_mods.verify_sites`: 4 hooks checked on 2801.
