# 2801 native hook table - arena_keep_inventory, creative_keep_inventory

The four hooks of the two server-owned native-only mods in the znw_pb-server
checkout (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`),
ported from build 2301 (`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`)
to build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`.

Every `original` was read from the 2801 exe at the 2801 VA;
`native_mods.check_displaced` accepts every displaced stream and
`native_mods.verify_sites` checks all four sites against the raw 2801 image.
The hooks keep their 2301 ids and are selected for 2801 through
`native/manifest-2801.json` (`"builds": ["2801"]`), which replaces the 2301
manifest for that build. The 2301 manifests stay untouched: one compiled DLL
serves both builds, and every per-build value is a manifest `slots` key with
the rule "slot 0 = the 2301 behaviour" (see
[`native-constants-znw-arena-b.md`](native-constants-znw-arena-b.md)).

| mod | hook | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| arena_keep_inventory | `arena_keep_inventory.no_grave` | 0x14030a124 | ambiguous | **0x1403ac1d8** | `e8a3edccff` (`call 0x14007af80`) | `0x1403aa330..0x1403acb86` (2301 `0x140306950`) | the 2801 grave call in the death function: `0x1403ac1d5 mov rcx,rsi`, `0x1403ac1d8 call 0x14007af80`, `0x1403ac1dd test al,al`, `0x1403ac1df jne 0x1403ac332`. The call returns the grave tag in `al`; 2801 has no 2301 `[rsp+0x190]` answer slot, so mode 1 clears `al` in the context `rax` (`PEBBLE_ARENA_KEEP_INVENTORY_NO_GRAVE_MODE = 0x1`) and the skip lands on `resume = skip = 0x1403ac1dd`. Mode 0 is the 2301 write to `[rsp+0x190]`. |
| arena_keep_inventory | `arena_keep_inventory.no_drain` | 0x14030a192 | ambiguous | **0x1403ac1e5** | `488d8c24a0000000` (`lea rcx,[rsp+0xa0]`) | `0x1403aa330..0x1403acb86` | start of the graveless path: `0x1403ac1e5 lea rcx,[rsp+0xa0]`, `0x1403ac1ed mov rdx,rdi`, `0x1403ac1f0 call 0x141c538e0` (drain), `0x1403ac1f5 mov rax,[rsp+0xa0]`. The drained-list Vec is 24 bytes at `rsp+0xa0..0xb8`; `PEBBLE_ARENA_KEEP_INVENTORY_DRAINED_AT = 0xa0` (slot 0 = the 2301 `0x100`). Resume `0x1403ac1ed`, skip `0x1403ac1f5`. |
| creative_keep_inventory | `creative_keep_inventory.test_entry` | 0x1403bd96e | ambiguous | **0x14046237a** | `e8a162f5ff` (`call 0x1403b8620`) | `0x140460070..0x14046e0f7` (2301 `0x1403bb850..0x1403c97e5`) | the 2801 Test-realm arm call: `0x14046236e mov r8d,4`, `0x140462374 mov rcx,r13` (client), `0x140462377 xor r9d,r9d`, `0x14046237a call 0x1403b8620`, `0x14046237f movd xmm0,[r13+0x1bc74]`. `Entry::Call`, resume `0x14046237f`; `PEBBLE_CREATIVE_KEEP_INVENTORY_ENTER_TARGET = 0x1403b8620` (slot 0 = the 2301 `0x140314300`). |
| creative_keep_inventory | `creative_keep_inventory.restore` | 0x1403bedb9 | not_found | **0x1404633ef** | `418bb5e8be0100` (`mov esi,[r13+0x1bee8]`) | `0x140460070..0x14046e0f7` | right after the 2801 inventory commit (`0x1404633d1 mov rcx,r14`, `0x1404633d4 call 0x1400242f0` = Inventory::reset, `0x1404633ea call 0x142dcbf20` = memcpy with `r8d=0x418`); resume = skip `0x1404633f6` (`lea rdi,[r13+0x198a8]`). Entry `jmp`, 7 bytes. The client is in `r13` on 2801 (2301 `r12`): `PEBBLE_CREATIVE_KEEP_INVENTORY_RESTORE_CLIENT_SLOT = 0x70` (slot 0 = `r12`). |

## Verification (2026-12-31)

- `cargo test --release arena_keep_inventory`: 22 passed, 0 failed.
- `cargo test --release creative_keep_inventory`: 16 passed, 0 failed.
- `_re.native_check`: all 15 arena/creative entries PASS (2801: `no_grave` 10 cases,
  `no_drain` 9, `test_entry` 17, `restore` 21).
- `native_mods.verify_sites`: 4 hooks checked on 2801, all matched.
- Launcher dry run with these four hooks: 2801 `native: 4 hooks from 2 mods; byte patches: 141`;
  2301 `native: 4 hooks from 2 mods; byte patches: 162`.

## Changed files (znw_pb-server)

- `mods/arena_keep_inventory/native/manifest-2801.json` (new), `mod.rs`, `native_check.py`
- `mods/creative_keep_inventory/native/manifest-2801.json` (new), `mod.rs`, `native_check.py`
