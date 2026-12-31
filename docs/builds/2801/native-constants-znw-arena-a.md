# 2801 native constants audit - znw arena-a (`hub_arena_pvp`, `entry_landing`)

Every 2801 constant/offset introduced for the 7 hooks of `hub_arena_pvp` and
`entry_landing`, with its evidence. Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. The 2301 tables/constants are
untouched (the base `registry()` in both `mod.rs` files is still 2301; the
2301 manifests keep the old values). The hook table with the evidence for each
site is [`native-hooks-znw-arena-a.md`](native-hooks-znw-arena-a.md).

## hub_arena_pvp (`mods/hub_arena_pvp/native/mod.rs`, `manifest-2801.json`)

| constant | value | evidence |
|---|---:|---|
| `SENDER_VA_2801` / `SENDER_ORIGINAL_2801` | `0x14039DCED` / `0f 85 00 16 00 00` | the `jne` in the 2801 sender function `0x140390E30..0x1403A018E`; reads realm kind `client+0x40D0` |
| `SENDER_RESUME_2801` / `SENDER_SKIP_2801` | `0x14039DCF3` | right after the `jne` |
| `SENDER_TAKEN_2801` | `0x14039F2F3` | the `jne` target |
| `SENDER_CLIENT_SLOT_2801` | `CTX_RDI` | on 2801 the client is in `rdi` at the sender site (2301 `rsi`); carried as a manifest slot so the 2301 manifest is unchanged |
| `RECEIVER_VA_2801` / `RECEIVER_ORIGINAL_2801` | `0x14013C040` / `41 83 fb 01 75 2a` | `cmp r11d,1; jne 0x14013C070` in the 2801 player-hurt helper `0x14013BF60` (called from case 0x1c of the dispatcher `0x14013CD40`; 2301 case 0x1b inline) |
| `RECEIVER_RESUME_2801` / `RECEIVER_DROP_2801` | `0x14013C046` | the `jne` |
| `RECEIVER_SKIP_2801` / `RECEIVER_TAKEN_2801` | `0x14013C070` | the Hall drop exit |
| `RECEIVER_CLIENT_SLOT_2801` | `CTX_RCX` | the client is in `rcx` on 2801 (2301 `r9`) |
| `TARGET_VA_2801` / `TARGET_ORIGINAL_2801` | `0x14013AE29` / `83 3e 01 74 0d` | the 2801 target picker (`cmp dword [rsi],1; je`) |
| `TARGET_RESUME_2801` / `TARGET_SKIP_2801` | `0x14013AE2E` | right after the `je` |
| `TARGET_TAKEN_2801` | `0x14013AE3B` | the `je` target |
| `TARGET_CLIENT_SLOT_2801` | `CTX_R15` | client register |
| `SCAN_VA_2801` / `SCAN_ORIGINAL_2801` | `0x140426657` / `0f 84 fb fe ff ff` | the editable gate (`cmp byte [rdx+0x42f8],0; je`) in the 2801 shot update `0x140421C00..0x140434975` |
| `SCAN_RESUME_2801` / `SCAN_SKIP_2801` | `0x14042665D` | right after the `je` |
| `SCAN_TAKEN_2801` | `0x140426558` | the `je` target |
| `SCAN_CLIENT_SLOT_2801` | `CTX_RDX` | client register |
| `NO_MINE_VA_2801` / `NO_MINE_ORIGINAL_2801` | `0x14043143E` / `0f 84 7f 07 00 00` | the "target taken" branch in the same shot update |
| `NO_MINE_RESUME_2801` | `0x140431444` | right after the `je` |
| `NO_MINE_SKIP_2801` / `NO_MINE_TAKEN_2801` | `0x140431BC3` | the taken branch (the mining motion) |
| `NO_MINE_CLIENT_SLOT_2801` | `CTX_RCX` | client register |
| `REALM_OFFSET_2801` | `0x40D0` | `_re/offset_drift_2801.json`: `0xb510 -> 0x40d0` (74 sites) |
| `POS_OFFSET_2801` | `0x1BC50` | drift: `0x19ef4 -> 0x1bc50` (55 sites), three f32 |

Other 2801 fields the handlers read (from the drift map, support in sites):
editable `0xB720 -> 0x42F8` (8), health `0x19F48 -> 0x1BCAC` (9), dead
`0x19FB0 -> 0x1BD14` (27), hurt timer `0x19F50 -> 0x1BCB4`, stance/camera byte
`0x1A55B -> 0x1C2B4` (4), realm key ptr/len `0xB520/0xB528 -> 0x40E0/0x40E8`
(31 each). The arena box is server-side (`hub.pvpArena`) and unchanged.

## entry_landing (`mods/entry_landing/native/mod.rs`, `manifest-2801.json`)

| constant | value | evidence |
|---|---:|---|
| `PLACE_VA_2801` / `PLACE_ORIGINAL_2801` | `0x1403B94E6` / `8b 84 24 d8 31 00 00` | the 2801 realm-entry block `0x1403B94CA..0x1403B9603` (the twin of the 2301 function holding `0x1403150F3`) |
| `PLACE_RESUME_2801` | `0x1403B94ED` | right after the load |
| `FACING_VA_2801` / `FACING_ORIGINAL_2801` | `0x1403B95F9` / `c7 87 74 bc 01 00 db 0f 49 40` | `mov dword [rdi+0x1bc74],0x40490fdb` - the spawn yaw store |
| `FACING_RESUME_2801` | `0x1403B9603` | right after the store |
| `SLOT_X_2801` / `SLOT_Z_2801` | `0x31D0` / `0x31D8` | the landing slots (2301 `0x3350` / `0x3358`) |
| `REALM_KIND_OFFSET_2801` | `0x40D0` | as above |
| `YAW_OFFSET_2801` | `0x1BC74` | drift: `0x19f18 -> 0x1bc74` (13 sites) |

## Verification

- `cargo test --release hub_arena_pvp`: 18 passed (3 new 2801 tests);
  `entry_landing`: 15 passed (2 new 2801 tests).
- `_re.native_check` over all 46 entries of the two mods: 236 cases, 340 field
  comparisons, 0 FAIL (2301 and `@2801` ids).
- `native_mods.verify_sites` on the raw 2801 image: 7 hooks checked, every
  `hook_va` matches its `original`.
- Live on 2801: the arena hooks are active in the verified launches
  (`verify_ingame` with `--native-mods all`), but a fight has not been observed
  in game on 2801 yet.
