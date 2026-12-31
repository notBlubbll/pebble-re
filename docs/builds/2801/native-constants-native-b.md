# 2801 native constants audit - instant_pickup, intro_skip, v_trigger

Every 2801 constant and offset used by the 2801 ports of `instant_pickup`
and `intro_skip`, and the `v_trigger` status. Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`.
The 2301 manifests and the `_2301` constants are untouched.

## instant_pickup (`src/mods/instant_pickup.rs`)

| constant | 2301 | 2801 | 2801 manifest / slot | evidence |
|---|---:|---:|---|---|
| `HOOK_VA` / `HOOK_VA_2801` | 0x1401b0808 | **0x1402075d2** | `hook_va` (`instant_pickup-2801.json`) | 2801 exe bytes `488d8e10100000` |
| `ORIGINAL` / `ORIGINAL_2801` | `488d8ed0530000` (`lea rcx,[rsi+0x53d0]`) | **`488d8e10100000`** (`lea rcx,[rsi+0x1010]`) | `original` | 2801 exe at `0x1402075d2`; `GROUND_ITEMS` channel offset `0x1010` in `CLIENT_CHANNEL_OFFSET_2801` |
| `RESUME_VA` / `RESUME_VA_2801` | 0x1401b080f | **0x1402075d9** | `resume_va` | 2801 exe `4889fa` = `mov rdx,rdi` (2301 `4889da` = `mov rdx,rbx`) |
| `QUEUE_CALL_VA` / `QUEUE_CALL_VA_2801` | 0x1401b0812 -> 0x14079e380 | **0x1402075dc -> 0x141514a50** | - | 2801 exe `e86fd43001` at `0x1402075dc`; decompile `ground_items_2801.c:1076` |
| `SKIP_VA` / `SKIP_VA_2801` | 0x1401b0817 | **0x1402075e1** | `skip_va` | 2801 exe `84c0` (`test al,al`) + `0f8469030000` (`je 0x140207952`) |
| `PICKUP_FN_VA` / `PICKUP_FN_VA_2801` | 0x1402ee0f0 | **0x14037caf0** | - | 2801 exe at `0x14037caf0` is a function prologue `4157415641554154565755534881ec18010000`; same 0x8f1-byte function as 2301 `sub_1402ee0f0`; `"coin"` at `0x14370f760` (`coininv_craftsto...`) |
| `TAG_MINE_GROUND_ITEM` / `TAG_MINE_GROUND_ITEM_2801` | 0x94 | **0xb3** | - | 2801 ClientMessage serializers `0x141ed9980` / `0x141ee2ae0` map `0xb3` -> `"mine_ground_item"`; `ground_items_2801.c:1046` builds `0xb3` |
| `TAG_HARVEST_GROUND_ITEM_2801` | - | **0xb4** | - | new 2801 `"harvest_ground_item"`, passes through; harvest branch `0x1402072b4..0x1402073b2` |
| `TAG_THROW_GROUND_ITEM_2801` | 0x95 | **0xb5** | - | 2801 `"throw_ground_item"`, passes through |
| `TAG_DROP_GROUND_ITEM_2801` | 0x8d | **0xac** | - | 2801 `"drop_ground_item"`, passes through |
| `MESSAGE_REGISTER_RBX` / `MESSAGE_REGISTER_RDI` | rbx = 0 | **rdi = 1** | `slots.PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER = "0x1"` | 2801 `0x1402075d9 mov rdx,rdi`; `lea rdi,[rsp+0x180]` at `0x1402075ba`; 2301 default 0 = `rbx` |
| `GROUND_ITEMS_PTR` / `GROUND_ITEMS_PTR_2801` | 0x18930 | **0x19bd0** | - | 2801 ground-item vector read in `ground_items_2801.c` (`rcx[0x337a]` = `*0x8` = `0x19bd0`) |
| `GROUND_ITEMS_LEN` / `GROUND_ITEMS_LEN_2801` | 0x18938 | **0x19bd8** | - | same decompile (`rcx[0x337a]`/`rcx[0x337b]` = `*0x8` = `0x19bd0`/`0x19bd8`), stride use at lines 52/100/203/444/757 |
| `GROUND_ENTRY_STRIDE` / `GROUND_ENTRY_STRIDE_2801` | 0x408 | **0xb90** | - | `ground_items_2801.c:52,100,444,757` multiply index by `0xb90` |
| `GROUND_ENTRY_SKIP` / `GROUND_ENTRY_SKIP_2801` | 0x3fe | **0xb8a** | - | `ground_items_2801.c:592,731` test `v85[0xb8a]` |
| `GROUND_ENTRY_PENDING_2801` | (2301 0x3fd) | **0xb89** | - | `ground_items_2801.c:591` test `v85[0xb89]` |
| `GROUND_ENTRY_OLD_SEND_2801` | (2301 0x3f0) | **0xb7c** | - | `ground_items_2801.c:450` test `v85[0xb7c]` |
| `GROUND_ENTRY_ENTITY_ID` / `GROUND_ENTRY_ENTITY_ID_2801` | 0x168 | **0x750** | - | `ground_items_2801.c:450,1116` read/write `+0x750` |
| `CLIENT_CHANNEL_OFFSET` / `CLIENT_CHANNEL_OFFSET_2801` | 0x53d0 | **0x1010** | - | the displaced `lea rcx,[rsi+0x1010]` |
| `MSG_TAG_OFFSET` / `MSG_STACK_OFFSET` / `STACK_ITEM_ID_OFFSET` / `STACK_COUNT_OFFSET` | 0x00 / 0x60 / 0x14 / 0x16 | **same** | - | ClientMessage layout unchanged; 2801 `0xb3` serializer arm `0x141edc702` reads realm `+0x08`, item `+0x28`, cell `+0xa0`, state `+0xac`; tests `documented_2801_addresses` |
| `MSG_CELL_OFFSET` / `MSG_STATE_OFFSET` | 0xa0 / 0xac | **same** | - | same serializer arm |

## intro_skip (`src/mods/intro_skip.rs`)

| constant | 2301 | 2801 | 2801 manifest / slot | evidence |
|---|---:|---:|---|---|
| `HOOK_VA` / `HOOK_VA_2801` | 0x14037a7c4 | **0x14041ccd7** | `hook_va` (`intro_skip-2801.json`) | 2801 exe bytes `498b47104885c0` |
| `ORIGINAL` / `ORIGINAL_2801` | `488b842480000000` (`mov rax,[rsp+0x80]`) | **`498b47104885c0`** (`mov rax,[r15+0x10]; test rax,rax`) | `original` | 2801 exe at `0x14041ccd7`; position independent; decompile `newworld_intro_2801.c:3085-3087` |
| `RESUME_VA` / `RESUME_VA_2801` | 0x14037a7cc | **0x14041ccde** | `resume_va` | 2801 exe `0f8460160000` = `je 0x14041e344` |
| `SKIP_VA` / `SKIP_VA_2801` | 0x14037b29c | **0x14041e344** | `skip_va` | 2801 exe gate `488b8c24801f0000` (`mov rcx,[rsp+0x1f80]`), `4883f9ff`, `0f95c0`, `848424d23b0000`, `7441` (`je 0x14041e39d`) |
| `PAUSE_STORE_VA` / `PAUSE_STORE_VA_2801` | 0x14037b28f | **0x14041e33c** | - | 2801 exe `c68424d23b000001` = `mov byte [rsp+0x3bd2],1` |
| `PAUSE_KEY` / `PAUSE_KEY_2801` | 0x72 | **0x72** | - | 2801 exe `803c1172` at `0x14041ccea` |
| `SCENE_VA` / `SCENE_VA_2801` | 0x14037b2f5 | **0x14041e39d** | - | rel8 `74 41` at `0x14041e35a`: `0x14041e344+24+0x41` |
| `INTRO_STEP_VA_2801` | - | **0x1401bf0d0** | - | 2801 skipped path call with tag 2 (2301 `0x14016d910`) |
| `FRAME_GAME` / `FRAME_GAME_2801` | 0x40 | **0** (game pointer in `ctx.rsi`) | - | 2801 handler `apply_2801((*ctx).rsp, (*ctx).rsi)`; `mov rsi,rcx` at `0x14041a897` |
| `FRAME_INTRO` / `FRAME_INTRO_2801` | 0x1fc0 | **0x1f70** | - | 2801 exe `lea rdx,[rsp+0x1f70]` (`488d9424701f0000`) on the skipped path; `newworld_intro_2801.c:306` |
| `FRAME_STAND` / `FRAME_STAND_2801` | 0x1fd0 | **0x1f80** | - | 2801 exe gate `mov rcx,[rsp+0x1f80]` |
| `FRAME_SKIPPED` / `FRAME_SKIPPED_2801` | 0x3c92 | **0x3bd2** | - | 2801 exe Pause store/gate `[rsp+0x3bd2]`; `newworld_intro_2801.c:1109-1111` |
| `INTRO_SKIPPED` / `INTRO_SKIPPED_2801` | 0x1cd2 | **0x1c62** | - | `FRAME_SKIPPED_2801 - FRAME_INTRO_2801` = `0x3bd2 - 0x1f70` |
| `FRAME_ELAPSED` / `FRAME_ELAPSED_2801` | 0x3c70 | **0x78** | - | the gate's elapsed-seconds slot (`[rsp+0x78]` on 2801; `src/mods/intro_skip.rs` constant, written as 0.5 in the synthetic frame; the handler does not read it) |
| `INTRO_SIZE` / `INTRO_SIZE_2801` | 0x1cd8 | **0x1c68** | - | 2801 exe skipped path `41b8681c0000` = `mov r8d,0x1c68` |
| `GAME_STATE` / `GAME_STATE_2801` | 0x19fb8 | **0x1bd1c** | - | 2801 exe compare at `0x14041a8e0` reads `[rsi+0x1bd1c] == 0xe`; `newworld_intro_2801.c:114,121` |
| `GAME_INTRO` | 0x14628 | (2301 only; unused on 2801) | - | the 2801 handler reads the frame copy only |

## v_trigger (`src/mods/v_trigger.rs`)

No 2801 constants and no `manifest/v_trigger-2801.json`: the mod is pinned to
build 1602 (`manifest/v_trigger.json`, `"builds": ["1602"]`), hooking
`0x14006CF7C` with the 15-byte `cmp dword [r12+0x8328],-1; je 0x14006E238`
(`4183bc2428830000ff0f84ad120000`). `docs/builds/2801/drift.md` reports
`v-trigger | v_trigger.vanish | 0x14006cf7c | not_found`. The bytes at
`0x14006cf7c` in the 2801 exe are
`100506e0df02f30f118424dc00000048` (2301:
`000000488b4c2468e8e7bca7014889f1`), so there is no evidenced 2801 twin of
the site and no 2801 constant table. The Rust seam
(`pebble_test_v_trigger`) is build-agnostic and its check passes 60 cases.

## Verification / sweep totals (2026-12-31)

- `cargo build --release` (with `PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`):
  exit 0, `Finished \`release\` profile [optimized] target(s) in 5.25s`.
  `mods\native\pebble_native\target\release\pebble_native.dll`: 586,240 bytes,
  SHA-256 `7BFA314616C821A284D560A20E53FF1540EB3A26D66C3F6AFA3F7DDBEB92134E`.
  The DLL timestamp was 12/31/2026 6:23:53 AM right after that build and
  12/31/2026 6:24:36 AM after `native_mods.build_dll()` refreshed it during the
  native check (same bytes/hash).
- `cargo test --release`: first parallel run crashed mid-suite
  (`exit code: 0xc0000005, STATUS_ACCESS_VIOLATION`); not reproducible - the
  single-threaded run and three consecutive default runs all gave
  `test result: ok. 468 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.14s`,
  contract `test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s`,
  doc-tests `test result: ok. 0 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.00s`.
- `cargo test --release --test contract`: `test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s`.
- `python -m _re.native_check` (184 hook entries; 20,997 field comparisons
  PASS): `result: FAIL (6 field mismatch(es))`, all 6 in
  `flat_world.superflat_centre@2801`, `flat_world.superflat_header@2801`,
  `flat_world.superflat_size@2801` (`size_others`, `header_others`).
  Our entries all PASS: `instant_pickup.mine_ground_item@2301` (16 cases),
  `instant_pickup.addresses@2301` (1),
  `instant_pickup.mine_ground_item@2801` (18),
  `instant_pickup.addresses@2801` (1), `intro_skip.escape` (69),
  `intro_skip.addresses` (1), `intro_skip.escape@2801` (69),
  `intro_skip.addresses@2801` (1), `v_trigger.vanish` (60).
  Focused run of those 9 entries: `result: PASS` (1,439 field comparisons).
- `python -m unittest _re.test_native_mods.Build2801OverrideTests`:
  `Ran 5 tests in 0.208s` - `OK`.
- `python -m unittest _re.test_native_mods`: `Ran 76 tests in 2.055s` -
  `FAILED (failures=11, skipped=1)`; all 11 failures are
  `ProfileSaveSitesTests.test_every_profile_save_hook_matches_the_executable`
  on `profile_save.*` hooks; the skip is
  `skipped v-trigger: no table for build 2103`.
- Launcher dry run against 2801 with `--native-mods all`: exit 0,
  `native: 49 hooks from 22 mods; byte patches: 131`, listing
  `instant_pickup.mine_ground_item at 0x1402075D2 -> PEBBLE_TRAMP_INSTANT_PICKUP_2801`
  and
  `intro_skip.escape at 0x14041CCD7 -> PEBBLE_TRAMP_INTRO_SKIP_2801`.

## Changed files (this sweep)

- `_re/native_checks/instant_pickup.py`
- `_re/native_checks/intro_skip.py`
- `docs/builds/2801/native-hooks-native-b.md` (new)
- `docs/builds/2801/native-constants-native-b.md` (new, this file)
- Build artifact (not committed): `mods/native/pebble_native/target/release/pebble_native.dll`.
  No Rust source or manifest was changed.
