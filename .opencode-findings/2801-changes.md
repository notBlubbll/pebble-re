The full record is written at `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\docs\builds\2801\changes.md` (the requested output path; `write_findings` refuses paths outside `.opencode-findings`, so that file was written with the repo write tool and this is the findings-mirror copy of the same content).

# What changed between build 2301 (`2026122301`) and build 2801 (`2026122801`)

Written 2026-12-31. Static evidence only: no game was launched, no code was edited by this analysis. All addresses are preferred-base VAs (`0x140000000` + RVA).

- 2301 exe: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`, 54,808,064 bytes, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`, PE timestamp 1798014926
- 2801 exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`, 64,183,808 bytes, SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`, PE timestamp 1798602158 (2026-12-30 03:42:38 UTC)

## 1. What really changed (plain language)

**Most of the delta is new content and new gameplay features, not a rework of the client behaviour our mods patch.**

1. **The client gained a lot of new gameplay.** The wire protocol gained 34 server frame types and 36 client frame types (the first build since 1602 that adds message variants): machines that turn and talk (`machine_news`, `machine_turned`, `tank_said`, `tank_clock`, `press_refused`), carts that carry a `yaw`, signs that can be replaced and drawn as multi-line boards, a server-side book draft flow (`draft_ready`, `draft_signed`), grave breaking, chest sorting/stowing, bags, emotes, achievements, visits/posts, armor preferences, a `false_moon`, golems, passengers, canvas changes, block art, and new operator messages. Details and evidence in section 4.
2. **The art and sound content grew by 1,646 asset files.** New models (126 `.bbmodel`, incl. 39 orchard files), 69 new fish sprites, 1,390 new sound files (581 new sound bases: bosses, mailman, printing press, stackable creatures such as the badger, boar, capybara, centipede, otter, penguin, red panda, seal, shark, stag beetle, teddy ...), plus new flame/pigment textures and a printing-press, mailbox and guestbook model. The 14 `knight_*` sound files were removed. Section 2.4.
3. **The shaders were extended substantially.** 48 new WGSL functions (pigment/ink system, leaf colouring, flames, bubbles, isometric cutaway, scene/sky ink), 3 removed (`stem_green`, `tool_wood`, `water_fx`), and two new sets of `Globals` uniform fields: the block-side `Globals` 24 -> 41 fields and the sky-side `Globals` 35 -> 41 fields (new `false_body`, `false_eye`, `false_gaze`, `iso_window`, `iso_look`, `iso_spot` plus the room/isometric uniforms the block shader did not have before). Section 4.7.
4. **The toolchain is the same Rust build**: same rustc commit `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` (490 occurrences in 2301, 493 in 2801) and the same 53 registry crate versions; 2301 additionally references `chacha20 0.10.2`, which 2801 no longer does. Section 2.6.
5. **What forced the port was code layout and struct growth, not a protocol break for our hooks.** 54,348 -> 61,640 `.pdata` functions (+7,292, +13.4%), `.text` +8,022,912 bytes, and many client structs shifted or grew (realm kind `0xB510 -> 0x40D0`, position `0x19EF4 -> 0x1BC50`, `Inventory` `0x400 -> 0x418` bytes). The chat submit chain moved as one block by `+0x114A0` with identical pseudocode. Sections 2.2-2.3 and 3.
6. **Our server's frames are still compatible**: `hello`, `join`, `get_progress`, `save_progress`, `chat`, `channel_chat`, `pose`, `mob_snapshot`, `welcome`, `joined`, `progress`, `styled_chat`, `homes`, `blocks*` and the save codec (`PWI2`/`PWD2`) are unchanged. The one frame our server sends whose 2801 shape differs is `leaderboard` (needs `places`); the 2801 client no longer sends `standing` in its `leaderboard` request. Section 5.

## 2. Measured facts

### 2.1 Executable identity and size

| fact | 2301 | 2801 | delta |
|---|---|---|---|
| file size | 54,808,064 B | 64,183,808 B | +9,375,744 B (+17.1%) |
| PE timestamp | 1798014926 | 1798602158 (2026-12-30 03:42:38 UTC) | value |
| build string (hello) | `2026122301` @ `0x142E6502E` (file offset `0x2e6382e`) | `2026122801` @ `0x143744A76` (file offset `0x3742c76`) | value; one occurrence each |
| image base | `0x140000000` | `0x140000000` | none |

Evidence: `docs/builds/2801/protocol.md:68` and `:246-247`. Re-checked here: byte string count 1 in each exe at file offsets `0x2e6382e` / `0x3742c76`; VAs = offset + `0x140001800`.

### 2.2 Functions and code size

| fact | 2301 | 2801 | delta |
|---|---:|---:|---:|
| `.pdata` functions | 54,348 | 61,640 | +7,292 (+13.4%) |
| unique-signature matched function pairs | - | 20,402 | - |
| instructions compared | - | 3,499,454 | - |

Evidence: `docs/builds/2801/offsets.md:12-15`:
> - functions: 54348 (2301) / 61640 (2801)
> - unique-signature matched pairs: **20402**
> - instructions compared: **3499454**

### 2.3 PE sections (VirtualSize)

From `docs/builds/2801/caves.md:45-57` and `docs/builds/2301/caves.md:25-35`:

| Section | 2301 VirtualSize | 2801 VirtualSize | delta (bytes) |
|---|---:|---:|---:|
| .text | `0x2625950` | `0x2DCC4D0` | +8,022,912 |
| .data | `0x98940` | `0x9A770` | +7,728 |
| .rdata | `0xACC810` | `0xBAFFD0` | +931,776 |
| .pdata | `0x9F390` | `0xB4960` | +87,504 |
| .xdata | `0x1ECEB8` | `0x237DE4` | +306,988 |
| .bss | `0x5E0` | `0x640` | +96 |
| .idata | `0x52FC` | `0x52FC` | 0 |
| .tls | `0x10` | `0x10` | 0 |
| .rsrc | `0xE580` | `0xE580` | 0 |
| .reloc | `0x19AF0` | `0x1E61C` | +19,244 |

Verbatim 2801 rows (`docs/builds/2801/caves.md:48,50,51`):
> | .text | 0x140001000 | 0x2DCC4D0 | 0x2DCC600 | 0x130 + 0xA00 tail | zero run `0x142DCD4D0..0x142DCE000` (0xB30) |
> | .rdata | 0x142E69000 | 0xBAFFD0 | 0xBB0000 | 0x30 | raw end = mapped end `0x143A19000`; many zero runs (below) |
> | .pdata | 0x143A19000 | 0xB4960 | 0xB4A00 | 0xA0 + 0x600 tail | zero run starts exactly at VirtualSize end `0x143ACD960` |

### 2.4 Assets trees

2301: `C:\Users\User\AppData\Local\Programs\Pebble\assets`; 2801: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\assets` (walked with Python `os.walk`, every file hashed with SHA-256).

| top-level item | 2301 files / bytes | 2801 files / bytes | delta |
|---|---:|---:|---:|
| total | 3,261 / 357,728,356 | 4,907 / 428,544,888 | +1,646 / +70,816,532 |
| root files (7 names) | 7 / 439,690 | 7 / 598,137 | 0 / +158,447 |
| `fishing/` | 5 / 1,898 | 74 / 30,028 | +69 / +28,130 |
| `fonts/` | 11 / 4,758,947 | 12 / 4,789,886 | +1 / +30,939 |
| `lab_audio/` | 1 / 6,602,913 | 1 / 6,602,913 | 0 / 0 |
| `models/` | 300 / 3,889,867 | 436 / 5,022,781 | +136 / +1,132,914 |
| `music/` | 51 / 255,332,093 | 51 / 255,332,093 | 0 / 0 |
| `packs/` | 5 / 393,726 | 5 / 393,726 | 0 / 0 |
| `paintings/` | 199 / 735,577 | 199 / 735,577 | 0 / 0 |
| `sounds/` | 972 / 84,900,712 | 2,348 / 154,160,112 | +1,376 / +69,259,400 |
| `textures/` | 1,710 / 672,933 | 1,774 / 879,635 | +64 / +206,702 |

File-level diff (content SHA-256):

| change | files | bytes (2801 side) | breakdown |
|---|---:|---:|---|
| added | 1,691 | 73,271,526 | `.wav` 1,390 (71,932,476 B), `.png` 174 (90,957 B), `.bbmodel` 126 (1,217,154 B), `.txt` 1 (`fonts/pebble_small.txt`, 30,939 B) |
| removed | 45 | 2,681,258 | `.wav` 14 (`knight_*`), `.png` 31 |
| changed content | 413 | - | 409 `.png` (textures/icons 294, textures/blocks 73, textures/gear 20, textures/items 16, textures/fx 5, fishing/cooked_fish.png 1), 2 `.json` (`package-manifest.json`, `shared-server.json`), 2 `.bbmodel` |

Top-level added/removed files by folder:
- added: `fishing/` 69, `fonts/` 1, `models/` 136 (126 `.bbmodel` + 10 `.png`; 39 under `models/orchard/`), `sounds/` 1,390, `textures/` 95 (`fx` 42, `blocks` 19, `items` 19, `icons` 10, `ui` 5)
- removed: `sounds/` 14 (all `knight_*`), `textures/` 31 (`fx` 20: `pflame_*`/`pfire_lick_*`; `icons` 8 incl. `conveyor_belt.png`, `engine.png`, `gold_plate.png`, `magnetic_generator.png`; `blocks` 2: `fire_bat*.png`; `ui` 1)

Notable additions (names measured; feature reading is inference): guestbook/mailbox/mailman/printing_press models and item textures; bone/copper/crude tools, `tool_handle.png`, `supporter_pouch.png`; 39 orchard files; 126 new creature models; 69 fish sprites; 581 new sound bases (`boss_*`, `wand_*`, `mailman_*`, `monkey_*`, `seal_*`, `shark_*`, `penguin_*`, `rpanda_*`, `otter_*`, `badger_*`, `boar_*`, `capy_*`, `centi_*`, `dbear_*`, `flesh_*`, `ogre_*`, `golem_*`, `hedge_*`, `king_*`, `painter_*`, `party_*`, `passenger_*`, `ram_*`, `sheep_*`, `teddy_*`, `thimble_*`, `tick_*`, `two_*`, `unfinished_*`, `yak_*`, `falsemoon_*`, `funeral_*`, `grave_*`).

Root files:
- 2301 `shared-server.json`: `{"name": "Pebble Official", "address": "tls://pebbleworlds.com:28443", "website": "https://pebbleworlds.com", "build": 2026122301}`
- 2801 `shared-server.json`: `{"name": "Pebble Official", "address": "tls://pebbleworlds.com:28443", "website": "https://pebbleworlds.com", "build": 2026122801}`
- 2301 `package-manifest.json`: `{"build": 2026122301, "files": {` (334,516 B); 2801: `{"build": 2026122801, "files": {` (492,963 B)
- changed models: `models\stone_knight.bbmodel` 962,093 -> 906,792 B; `models\thornback.bbmodel` 79,094 -> 25,547 B; `fishing\cooked_fish.png` 398 -> 391 B

### 2.5 Graphics code

| fact | 2301 | 2801 |
|---|---:|---:|
| WGSL `fn` names | 225 | 270 |
| only in 2301 | `stem_green`, `tool_wood`, `water_fx` | - |
| only in 2801 | - | 48 names (section 4.7) |
| `struct` names | 22 | 22 (same set) |
| WGSL `const` names only in this build | `BLOCKY_DITHER` | 35 names (section 4.7) |

Verified byte counts: `stem_green` 2/0, `water_fx` 3/0, `tool_wood` 2/0, `water_sway` 0/3, `block_pigment` 0/4, `flame_sheet` 0/4, `iso_open` 0/3 (2301/2801).

### 2.6 Toolchain and crates

| fact | 2301 | 2801 | changed? |
|---|---|---|---|
| rustc commit path `/rustc/<40-hex>/` | `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` | `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` | **no** |
| occurrences of the commit hash | 490 | 493 | same compiler, more std sites |
| `rustc 1.xx.y (hash date)` version string | not present in the exe | not present in the exe | not measurable from the exe |
| registry crates | 54 crate/version pairs | 53 crate/version pairs | only `chacha20 0.10.2` in 2301 |
| build/backtrace crates (`25cdd57fae9f0462`) | addr2line 0.27.1, gimli 0.34.0, hashbrown 0.17.1, memchr 2.8.3, rustc-demangle 0.1.28 | same | no |
| registry root in path strings | `/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f` (1,067 occurrences) | `/deps/registry/src/index.crates.io-1949cf8c6b5b557f` (1,065 occurrences) | **path changed** (CI build layout), crate versions same |

Evidence, verbatim from `docs/builds/2801/drift.md:254-255`:
> `/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/smol_str-0.2.2/src/lib.rs`
> `/deps/registry/src/index.crates.io-1949cf8c6b5b557f/smol_str-0.2.2/src/lib.rs`

and `docs/builds/2801/drift.md:251-255`:
> - common: 102914
> - only in 1602: 6653
> - only in the new build: 14763

Direct counts: `cargo-target` 1,068 in 2301 vs 1 in 2801 (`0x143815af4`, `/cargo-target/windows-cargo/x86_64-pc-windows-gnu/release/build/glutin_wgl_sys/...`); `/deps/registry` 0 vs 1,065.

2801 registry crates (all 53, identical to 2301 except `chacha20`): `arboard 3.7.0, arrayvec 0.7.9, ash 0.38.0+1.3.281, base64 0.23.1, base64ct 1.8.3, bytemuck 1.25.2, bytes 1.12.2, cpal 0.18.2, der 0.8.3, dpi 0.1.2, encoding_rs 0.8.44, fastrand 2.5.0, fdeflate 0.3.7, flate2 1.1.11, foldhash 0.1.5, fontdue 0.9.5, glam 0.34.3, glow 0.17.0, half 2.7.1, hashbrown 0.15.5, hashbrown 0.16.1, hashbrown 0.17.2, http 1.6.0, httparse 1.10.1, image 0.25.10, indexmap 2.14.2, lazy_static 1.5.1, libloading 0.8.9, libm 0.2.16, log 0.4.35, miniz_oxide 0.9.1, moxcms 0.8.1, naga 30.0.2, once_cell 1.21.4, parking_lot 0.12.5, parking_lot_core 0.9.12, png 0.18.1, pxfm 0.1.30, rand 0.10.4, rodio 0.23.0, schannel 0.1.30, serde 1.0.229, serde_core 1.0.229, serde_json 1.0.154, sha2 0.10.9, simdutf8 0.1.5, smallvec 1.16.6, smol_str 0.2.2, tracing 0.1.44, ureq 3.6.0, wgpu 30.0.2, windows 0.62.2, winit 0.30.13`.

## 3. Client-struct changes that forced the port

`docs/builds/2801/offsets.md` (54,348 -> 61,640 functions, 20,402 uniquely matched pairs, 3,499,454 instructions compared); `docs/builds/2801/drift.md` (`unchanged=21 moved=63 ambiguous=43 not_found=20 cave=67`, 21 mods / 49 native hooks).

Verbatim key changes (`docs/builds/2801/verification.md:52-67`):
> ## Register and frame changes the port had to absorb (2301 -> 2801)
> - chat-submit function `0x140078E70 -> 0x14008A310` (+0x114A0 as a block):
>   the text String slot `[rsp+0x190] -> [rsp+0x1a0]`, the argument store
>   `[rsp+0x3c0] -> [rsp+0x420]`, the `lea` at the chat path
>   `[rsp+0x190] -> [rsp+0x1a0]`;
> - routing function `0x140049BB0 -> 0x140056BE0`: the text pointer travels in
>   `r12` (2301 `r14`) and its length in `rbx` (2301 `r15`); the `cmp` is one
>   byte longer, so `ROUTE_COMMAND = hook + 0xB`;
> - client fields (full table in [`offsets.md`](offsets.md)): realm kind
>   `0xB510 -> 0x40D0`, position `0x19EF4 -> 0x1BC50`, health `0x19F48 -> 0x1BCAC`,
>   dead `0x19FB0 -> 0x1BD14`, mob registry `0x3A80 -> 0x10AF0`, mob record
>   stride `0x360 -> 0x390`, actor record stride `0x2F0 -> 0x2C8` (shifted
>   `-0x28` as a whole), inventory `0x1570 -> 0x19750` (size `0x400 -> 0x418`);
> - allocator thunks `0x141AE8C60/C70/C80 -> 0x14228F830/840/850`, printer
>   `0x14032B0A0 -> 0x1403C5F60`, dealloc `0x141AE8C70 -> 0x14228F840`.

Additional details:
- Inventory (`docs/builds/2801/native-constants-znw-arena-b.md:78-82`):
  > The `Inventory` struct is `0x418` bytes on 2801 (`0x400` on 2301), but the hotbar
  > `Vec<Stack>` header at its start and the 0x20-byte `Stack` layout (id `+0x14`,
  > count `+0x16`) are unchanged; the new fields sit at `+0x400` and `+0x40e`.
- Chat-submit frame `sub rsp,0x698` (`0x14008a31c`) vs `0x5e8` in 2301 (`docs/builds/2801/pins-chat.md:141`).
- Mob record stride `0x360 -> 0x390`, kind `0x356 -> 0x37F`, id `0x338 -> 0x360`, y `0x1D4 -> 0x1F8`, z `0x1D8 -> 0x1FC` (`docs/builds/2801/pins-znw-markers-a.md:37-38`).
- Mob Vec header unchanged (`docs/builds/2801/pins-znw-markers-a.md:36,46-47`):
  > | mob container / ptr / len | 0x4c0 / 0x4d8 / 0x4e0 | **unchanged** (`0x4c0` / `0x4d8` / `0x4e0`) |
  > The mob Vec header did not move on 2801. The drift report's `0x4d8 -> 0x590`
  > and `0x4e0 -> 0x598` rows are float fields, not the Vec.
- Big displacements (`docs/builds/2801/offsets.md:25-46`, 2301 -> 2801, sites): `0x1844 -> 0x1784` (353), `0x4d8 -> 0x590` (316), `0x1860 -> 0x17a5` (299), `0x3a80 -> 0x10af0` (98), `0xb258 -> 0x3ec0` (90), `0x52c4 -> 0x12274` (78), `0xb510 -> 0x40d0` (74), `0x52e0 -> 0x12295` (76), `0xaf38 -> 0xb4c8` (35), `0x19ef4 -> 0x1bc50` (55).
- Caves: 23 families, all mapped zero (`docs/builds/2801/caves.md:67-91`); every 2301 slot offset still fits (`caves.md:113-114`: "Every 2301 family name is kept and every 2301 slot offset still fits its 2801 family, so **no mod's pieces had to be re-split** between families."). Sizes changed: `rdata_tp_player_data` `0x130 -> 0x30`, `pdata_padding` `0xC70 -> 0x6A0`, `xdata_padding` `0x148 -> 0x21C`, `text_padding` `0x6B0 -> 0xB30`, `data_padding` `0xC0 -> 0x890`, `idata_padding` `0xCE8 -> 0xD04`, `reloc_padding` `0x112 -> 0x1E4`, `reloc_tail` `0x400 -> 0x800`.
- Port defects found/fixed (`docs/builds/2801/verification.md:35-50`): decline-mark stub used 2301 frame slots `[rsp+0x190]`/`[rsp+0x198]`/`[rsp+0x3c0]`; 2801 frame is `+0x1a0`/`+0x1a8`/`+0x420` and the length is read from `rbx` (2301 `r15`).

## 4. Protocol and feature changes (with evidence)

Source: `docs/builds/2801/protocol.md`, `docs/builds/2801/protocol-deserializer.md` (static analysis; no 2801 client was run in that analysis).

Verbatim `docs/builds/2801/protocol.md:20-30`:
> **Answer in one line:** 2801 is **not** wire-compatible with 2301. It is the first
> build since 1602 that adds message variants: `ServerMessage` 190 -> 223 tags
> (34 added, `check_cage` removed; `cage_release` 3 -> 6, `leaderboard` 1 -> 2,
> `op_given` 2 -> 3), `ClientMessage` 164 -> 197 serializer-table entries
> (36 frames added, `cage_exit`/`lay_track`/`lay_field` removed, three existing
> frames changed fields: `drive_cart` +`yaw`, `op_give` +`data`, `leaderboard`
> -`standing`), and the save structs keep `Snapshot`/`PlayerSave`/`Book` but grow
> `Location` +`hub`, `Dim` +`card` +`parts`, `Inventory` +`campfire_fish`.
> `hello` is unchanged and sends `build: 2026122801`. For our server the one frame
> we send whose shape changed is `leaderboard`: it now needs a `places` field next
> to `rows`, and the 2801 client no longer sends `standing` in its request.

### 4.1 Vocabulary / table locations (`protocol.md:58-68`)

| item | 2301 | 2801 | delta |
|---|---|---|---|
| ClientMessage name/field pool | `0x142E52520`, 3,092 B | `0x143737250`, 3,598 B | +506 B |
| ServerMessage name pool | `0x142E54A28`, 2,079 B | `0x14373A810`, 2,366 B | +287 B |
| ServerMessage tag table (16-byte `(ptr,len)`) | `0x142E55248`, 190 entries | `0x14373B150`, 223 entries | +34 inserted, 1 removed |
| ClientMessage serializer dispatch | `0x14152AD44` in `0x14152AD30..0x14152FD02`, default `0xa3` (163) | `0x141ED9992` in `0x141ED9980..0x141EE2AE0`, default `0xc4` (196) | +33 |
| ClientMessage arm table (rel32) | `0x142E4C6A8`, 164 entries | `0x14372FC1C`, 197 entries | +33 frames |
| serde metadata entries | 473 | 576 | +103 |
| `ServerMessage::` metadata variants | 184 (6 unit variants have none) | 217 (same 6 unit variants) | +33 |
| build string (hello) | `0x142E6502E` `2026122301` | `0x143744A76` `2026122801` | value |

### 4.2 New ClientMessage frames (36 added, 3 removed, 3 changed)

Removed (`protocol.md:115-119`): `cage_exit` (2301 arm 42: realm, cell, offer, side), `lay_track` (44: realm, at, state), `lay_field` (45: realm, at, state, run).

Added (`protocol.md:124-143`, Appendix B `:862-1058`): `set_look` [look, number] (18); `build_request` [realm, request] (26); `orchard_floor` [realm, at, samples] (27); `replace_sign` [realm, request, commit] (32); `edit_sign_board` [realm, position, expected, back, lines, size, bold] (33); `break_grave` [realm, request, position, rest] (39); `seed_loot_chest` [realm, request, store] (42); `spill_player_head` [realm, position] (43); `stow_chests` [realm, game, edit, groups, from, matching] (44); `sort_chest` [realm, game, edit, cells] (45); `cage_seen` [realm, cages] (52); `cage_born` [realm, birth, ok] (53); `call_lift` [realm, at, gallery] (55); `turn_machine` [realm, request, cell, seen] (57); `tank` [realm, game, edit, cell, ask] (58); `press_copy` [realm, position, work, item, slot] (66); `draft_open` [draft, work, book] (67); `draft_paint` [draft, runs] (68); `draft_write` [draft, pages, page, at, cut, text] (69); `draft_keep` [draft, hash] (70); `draft_sign` [draft, title, hash] (71); `visit` [ask] (88); `post` [ask] (89); `greeted` [] (100); `get_worlds_been` [from] (101); `body` [report] (105); `bag_open` [digest] (106); `bag_change` [seq, rev, owes, index, total, data] (107); `bag_save` [seq] (108); `emote` [seq, emote] (120); `armor_preference` [hidden] (122); `op_wand` [words] (136); `mobs_seen` [] (163); `odd_deal` [realm, actor, deal] (164); `harvest_ground_item` [realm, item, cell, state, hand] (177); `break_canvas` [realm, position, expected, tile] (188).

Changed common frames (`protocol.md:329-340`):
- `drive_cart`: 2301 arm 41 [realm, cart, push] -> 2801 arm 51 [realm, cart, push, **yaw**]; 2801 arm `0x141EE1EDE`, `0x141EE1F9D lea rdx -> 0x14373704C 'yaw'` len 3 (`mov r8d,3` at `0x141EE1FA9`).
- `leaderboard`: 2301 arm 77 [standing] -> 2801 arm 97 [] (no `standing`).
- `op_give`: 2301 arm 107 [player, item, count] -> 2801 arm 135 [player, item, count, **data**]; `0x141EE14F0 lea rdx -> 0x1437371B0 'data'` len 4, written only when `[rsi+0x20] != 0`.

Two new field tokens: `cages` (`cage_seen`, `0x141EDC11D`), `digest` (`bag_open`, `0x141EDC8D3`) (`protocol.md:209-216`).

### 4.3 New ServerMessage variants (34 new tags, 1 removed, 3 arity changes)

`protocol.md:76-110`, `:250-266`:
- Removed: `check_cage` (2301 index 39, entry `0x142E554B8`, string `0x142E54C3F` len 10, `CheckCage` metadata arity 3 at `0x14272DF25`).
- Arity changes: `CageRelease` 3 -> 6 `[realm, cage, at, mob, birth, make]` (metadata `0x14272DF73 -> 0x142F02FD4`, FIELDS `0x142E56368..0x142E56388 -> 0x14373C928..0x14373C978`); `Leaderboard` 1 -> 2 `[rows, places]` (FIELDS `0x142E577C0 -> 0x14373D270`, `rows` `0x14373D260`, `places` `0x14373D264`); `OpGiven` 2 -> 3 (inline `count`, new field name unverified, likely `data`).
- New struct variants (arity): `BuildChoice 5`, `MachineNews 2`, `MachineTurned 2`, `SignReplacement 3`, `SignBoardChanged 3`, `SignBoardRejected 3`, `Stowed 5`, `TankSaid 4`, `TankClock 1`, `Arms 1`, `DraftReady 2`, `DraftSigned 3`, `Visit 1`, `Post 1`, `AccountLook 3`, `Achievements 1`, `WorldsBeen 5`, `PressRefused 2`, `Emote 5`, `ArmorPreference 2`, `ArmorCombat 2`, `OpWandGiven 1`, `Struck 5`, `Body 1`, `BagKept 4`, `BagLater 2`, `BagWhole 5`, `OddTold 2`, `Passenger 2`, `FalseMoon 2`, `CanvasChanged 6`, `GraveBroken 4`, `Golem 2`, `BlockArt 1`.
- Unchanged unit variants: `progress_saved`, `test_realm_changing`, `profile_reset`, `supporter_reward`, `op_healed`, `op_cleared`.

### 4.4 Save structs

`Snapshot` (24), `PlayerSave` (43), `Book` (21) identical; `PWI2`/`PWD2` unchanged (`protocol.md:462-476`). Changed:
- `Location`: +`hub` (`bool`, absent -> `false`, not required) - `0x142E53D18` 4 -> `0x143738D38` 5.
- `Dim`: +`card`, `parts` (`Option<..>`, not required) - `0x142DCAF50` 27 -> `0x142EDE438` 29.
- `Inventory`: +`campfire_fish` (map-like, 24 B at `Inventory+0x3c0..0x3d8`, values `u16`, not required) - `0x142EE62D0` 22 -> `0x14305C390` 23.
- `ServerMessage::Leaderboard.places` is the only new **required** field ("a sequence of exactly 2 `u32` values ... **required** (fails with ``missing field `places` ``)", `protocol-deserializer.md:11`). Server sends `places: [0, 0]` when hello build `>= 2026122801` (`protocol-deserializer.md:18-25`).

### 4.5 Feature groups implied by the new frames (all inferences from field names)

- **Cages**: `cage_seen [realm, cages]`, `cage_born [realm, birth, ok]`; removed `cage_exit` and `check_cage`; `cage_release` 3 -> 6 `[realm, cage, at, mob, birth, make]` (`protocol.md:117,136-137,259,264`).
- **Machines / carts**: `turn_machine`, `tank`, `press_copy`, `call_lift`, `drive_cart` +`yaw`; server `machine_news 2`, `machine_turned 2`, `tank_said 4`, `tank_clock 1`, `press_refused 2` (`protocol.md:83-99,126,134-135,138,250-258,338`); assets `printing_press*.bbmodel`, `textures/items/printing_press.png`, `press_*`/`parcel_*` sounds.
- **Signs**: `replace_sign`, `edit_sign_board`; server `sign_replacement 3`, `sign_board_changed 3`, `sign_board_rejected 3` (`protocol.md:82-87,129-130`).
- **Drafts**: `draft_open`, `draft_paint`, `draft_write`, `draft_keep`, `draft_sign`; server `draft_ready 2`, `draft_signed 3` (`protocol.md:126-130`).
- **Graves**: `break_grave`; server `grave_broken 4` (`protocol.md:131,136,258`); assets `grave_pop.wav`, `grave_rumble.wav`, `funeral_*`, `coffin.bbmodel`, `mourner.bbmodel`.
- **Chests**: `seed_loot_chest`, `stow_chests`, `sort_chest`; server `stowed 5` (`protocol.md:132-135`).
- **Bags**: `bag_open [digest]`, `bag_change [seq, rev, owes, index, total, data]`, `bag_save [seq]`; server `bag_kept 4`, `bag_later 2`, `bag_whole 5` (`protocol.md:215,136-138`).
- **Social**: `visit`, `post`, `greeted`, `get_worlds_been`, `emote`, `armor_preference`, `body`; server `visit 1`, `post 1`, `account_look 3`, `achievements 1`, `worlds_been 5`, `emote 5`, `armor_preference 2`, `armor_combat 2` (`protocol.md:139-142`).
- **Looks/armor**: `set_look [look, number]`, `armor_preference [hidden]`; server `account_look 3`, `armor_preference 2`, `armor_combat 2`.
- **World/orchard**: `build_request`, `orchard_floor`, `spill_player_head`, `harvest_ground_item`, `break_canvas`; server `build_choice 5`, `canvas_changed 6`, `block_art 1`; assets 39 orchard files, fruit item textures.
- **Fishing** (existing frames arms 170-172 kept: `fish_cast`, `fish_hook`, `fish_reel`, `protocol.md:1032-1034`); assets 69 new fish sprites, `fishing_rod_cast.png`.
- **Creatures / bosses / false moon / golems**: `mobs_seen []`, `odd_deal [realm, actor, deal]`; server `struck 5`, `body 1`, `odd_told 2`, `passenger 2`, `false_moon 2`, `golem 2`; assets 126 new models, boss/golem/falsemoon sounds; shader `false_moon.rs` comment in 2801 Globals `0x142f85152`.
- **Operator**: `op_wand [words]`, `op_give` +`data`; server `op_wand_given 1`, `op_given` 2 -> 3; assets `wand_*.wav`.
- **Mail/press**: no new mail frame names; existing `mailbox [view]`/`mailbox 1`; assets `mailbox*.bbmodel`, `mailman.bbmodel`, `mail_letter.bbmodel`, `mail_parcel.bbmodel`, `mailman_*` sounds.
- There is no new message literally named `mob`; the new mob-adjacent ones are `mobs_seen`, `struck`, `body`, `arms`, `golem`, `passenger`.

### 4.6 Existing frames unchanged (the ones our server uses)

`protocol.md:367-437`:
- ClientMessage identical: `hello`, `join`, `operator_realm`, `get_progress`, `save_progress`, `pose`, `pose_motion`, `player_hit`, `died`, `respawned`, `get_blocks`, `get_block_snapshot`, `edit_blocks`, `block_flush_page`, `chat`, `channel_chat`, `direct_chat`, `get_homes`, `switch_home`, `mailbox`, `set_game_mode`, `wearing`, `wearing_gear`, `client_info`, `vitals`, `milestone`, `ping`, `leaving`, `outfit`, `watch_realms`, `take_player_head`, `place_player_head`, `use_player_head`, `claim_player_head`, `get_ground_items`, `take_ground_item`, `edit_realm_prop`, `break_realm_prop`, `get_realm_props`, `get_signs`, `edit_sign`.
- ServerMessage identical: `welcome` (6), `joined` (6), `progress` (3), `progress_saved` (unit), `player_hurt` (3), `styled_chat` (6), `chat` (2), `mob_roles` (3), `mob_snapshot` (4), `outfits` (1), `poses_moving` (2), `game_mode` (1), `ground_taken` (6), `mailbox` (1), `homes` (1), `error` (1), `blocks*` family (4/4/2/3/3/3/4/5/5; key field tables identical at 2301 `0x142e564d0` and 2801 `0x14373cab8`).
- `hello` fields: `version, name, invite, reconnect, build`; build from `[rsi+0x50]`, written only if non-zero (`protocol.md:446-453`).
- Realm-kind set identical (`protocol.md:512-518`):
  > - `welcome` FIELDS are identical in both builds (section 3.4). The realm-kind
  >   set is identical: the `(ptr,len)` records at `0x142E55E90` (2301) and
  >   `0x14373BFD0` (2801) both read `home, hall, dimension`.
- Web/HTTP literals identical (`protocol.md:524-531`): `/api/latest`, `/api/startup/v1`, `/api/device/start`, `/api/device/poll`, `/api/device/download`, `/api/game-login`, `/api/game-start`, `/api/game-crash`, `/api/game-report`, `https://pebbleworlds.com` (6 each), `PEBBLE_SERVER` (3), `PEBBLE_WEB_URL` (2), `PEBBLE_SERVER_NAME` (1), `127.0.0.1:28080` (1).

### 4.7 Graphics: shader functions added/removed, new uniforms and constants

Extracted from the 2801 exe (preferred-base VAs; each line is the printable literal starting at that address).

**48 added WGSL functions**: `block_pigment`, `block_sharp`, `block_tap`, `block_texel`, `bubble_clock`, `bubble_film`, `bubble_shift`, `coat_colour`, `eye_ink`, `faded`, `false_one`, `film_bayer`, `film_ink`, `fine_noise`, `flame_dice`, `flame_noise`, `flame_paint`, `flame_sheet`, `flame_tone`, `flame_wander`, `hung`, `ink_of`, `is_flame`, `iso_grain`, `iso_off`, `iso_open`, `lean_code_ink`, `lean_fog`, `lean_haze`, `lean_heat`, `lean_hidden`, `lid_rows`, `moon_ink`, `on_surf`, `scene_bodies`, `scene_clouds`, `scene_code`, `scene_stars`, `sky_up`, `spark_ink`, `sparks`, `sun_ink`, `takes_ink`, `tool_grip`, `view_flames`, `water_sway`, `wind_gust`, `world_pixel`.

Representative verbatim strings (2801):
- `0x142f9f13d` `fn pigment_ink(rgb: vec3<f32>, i: u32) -> vec3<f32> { return ink_of(rgb, pigment(i)); }`
- `0x142f9f028` `fn ink_of(rgb: vec3<f32>, p: vec3<f32>) -> vec3<f32> {`
- `0x142f9fa66` `fn block_pigment(c: vec4<f32>, p: u32, layer: u32) -> vec4<f32> {`
- `0x142f819ac` `fn block_sharp(uv: vec2<f32>, duv: vec2<f32>, tile: u32, part: u32, ink: vec3<f32>, p: u32) -> vec4<f32> {`
- `0x142f818a9` `fn block_tap(c: vec2<i32>, tile: u32, part: u32, ink: vec3<f32>, p: u32) -> vec4<f32> {`
- `0x142f81713` `fn block_texel(t: vec4<f32>, part: u32, ink: vec3<f32>, p: u32, tile: u32) -> vec4<f32> {`
- `0x142f975a6` `                    if (leaf != 0u) { ink = leaf_pigment(leaf); much = PIGMENT_K; }`
- `0x142f97552` `                    let leaf = leaf_of(((code >> 2u) & 3u) | ((code >> 3u) & 28u));`
- `0x142f81860` `    return vec4<f32>(mix(t.rgb, ink_of(t.rgb, ink), PIGMENT_K), t.a);`
- `0x142f6b08a` `fn tile_load(pixel: vec2<i32>, id: i32) -> vec4<f32> {`
- `0x142fae30f` `fn flame_noise(p: vec2<f32>) -> f32 {`
- `0x142f9505e` `fn flame_sheet(px: vec2<i32>, wide: i32, tall: f32, cone: bool, seed: u32, time: f32) -> u32 {`
- `0x142fae792` `fn flame_dice(a: u32, b: u32, c: u32) -> f32 {`
- `0x142f75163` `fn scene_code() -> u32 { return u32(g.void_ink.w) >> 8u; }`
- `0x142f751de` `fn scene_clouds() -> u32 { return (scene_code() >> 5u) & 7u; }`
- `0x142f7521d` `fn scene_stars() -> u32 { return (scene_code() >> 8u) & 7u; }`
- `0x142f76317` `fn sun_ink(o: vec2<f32>, r: f32, tw: f32) -> vec4<f32> {`
- `0x142f76108` `fn moon_ink(o: vec2<f32>, r: f32) -> vec4<f32> {`
- `0x142f80f14` `fn tool_grip(rgb: vec3<f32>) -> f32 {`
- `0x142f89283` `fn water_sway(uv: vec2<f32>, t: f32) -> vec2<f32> {`
- `0x142fa5cf8` `fn wind_gust(p: vec2<f32>, t: f32) -> f32 {`
- `0x142fb9145` `fn world_pixel(wpos: vec3<f32>, side: u32) -> vec2<i32> {`

**Removed (3)**: `stem_green` (2301 `fn stem_green(c: vec4<f32>, code: u32) -> vec4<f32> {` at `0x142eb56c2`; call `col = stem_green(col, code);` at `0x142eaffaa`), `tool_wood` (2301 `0x142e98ff7`), `water_fx` (2301 `0x142ed2ecd`). Counts: `in_pigment` 14 -> 8, `PIGMENT_K` 2 -> 27, `dyed` 13 -> 17, `tinted` 13 -> 14, `tile_load` 31 -> 30.

**New uniforms (`struct Globals`)**:
- Block-side `Globals`: 24 fields in 2301 (`0x142e8ab70`) -> 41 in 2801 (`0x142f6f9a6`); adds `room_min`, `room_max`, `dungeon_haze`, `iso_feet`, `iso_toward`, `iso_stone_bridge`, `iso_moat`, `portal_fade`, `leaf_fade`, `iso_mask_at`, `motion`, `false_body`, `false_eye`, `false_gaze`, `iso_window`, `iso_look`, `iso_spot`.
- Sky-side `Globals`: 35 in 2301 (`0x142e9c530`, `0x142ea2e34`) -> 41 in 2801 (`0x142f85152`, `0x142fa126c`); adds `false_body`, `false_eye`, `false_gaze`, `iso_window`, `iso_look`, `iso_spot`.
- Verbatim comments (`0x142f85152`):
  > `false_body: vec4<f32>, // a false moon or sun (false_moon.rs): xyz towards it, w its angular radius, 0 there is none`
  > `false_eye: vec4<f32>,  // x = 1 a sun, y = how many speckles are where its lids meet, z = how far those are up, w = how much of it shows`
  > `iso_spot: vec4<f32>,   // the isometric cutaway's round window on the screen: xy its middle, z how wide (px), w = how dark it is behind it`

**Constants**: 35 new WGSL constants only in 2801 (`BUBBLE_CALM`, `BUBBLE_STEPS`, `EYE_LOW`, `EYE_SHUT`, `EYE_TOP`, `EYE_W`, `FILM_CLEAR`, `FILM_PX`, `FILM_TONE`, `FILM_TONES`, `FLAME_MARK`, `FLAME_ROWS`, `FLOWER_FLUTTER`, `FLOWER_GUST`, `FLOWER_LEAN`, `FLUTTER_PACE`, `GUST_APART`, `GUST_DEEP`, `GUST_SPEED`, `INK_SHADE_UNDER`, `IRIS`, `LAND_COLOUR`, `LEAF_FLUTTER`, `LEAF_LEAN`, `PART_CAP`, `PART_CROWN`, `PART_GREEN`, `PART_GROWTH`, `PART_NOT_GREEN`, `PUPIL`, `SOIL_COLOUR`, `SURF_GATHERS`, `SURF_LINE`, `SURF_SOLID`, `SURF_WHITE`, `TANK_CLEAR`, `WIND`); removed `BLOCKY_DITHER` (2301 `0x142eb7ca0`).

String inventory (`docs/builds/2801/drift.md:251-255`): common 102,914; only in 2301 6,653; only in 2801 14,763. Sample added: `if (leaf != 0u) { ink = leaf_pigment(leaf); much = PIGMENT_K; }`, `col = vec4<f32>(select(dyed, mix(col.rgb, cloth * (luma * 1.4), 0.86), mc == 0xC2u), col.a);`.

## 5. What did NOT change

| thing | evidence |
|---|---|
| client frames `hello`, `join`, `get_progress`, `save_progress`, `chat`, `channel_chat`, `pose`, `pose_motion`, `player_hit`, `died`, `respawned`, `get_blocks`, `edit_blocks`, `block_flush_page`, `get_homes`, `switch_home`, `mailbox`, `set_game_mode`, `wearing`, `wearing_gear`, `client_info`, `vitals`, `ping`, `leaving`, `outfit`, `watch_realms`, `get_signs`, `edit_sign`, `get_ground_items`, `take_ground_item`, `edit_realm_prop`, `break_realm_prop`, `get_realm_props`, head frames | `docs/builds/2801/protocol.md:371-413` |
| server frames `welcome`, `joined`, `progress`, `progress_saved`, `player_hurt`, `styled_chat`, `chat`, `mob_roles`, `mob_snapshot`, `outfits`, `poses_moving`, `game_mode`, `ground_taken`, `mailbox`, `homes`, `error`, `blocks*` | `docs/builds/2801/protocol.md:419-437` |
| `hello` field list and build guard | `docs/builds/2801/protocol.md:446-453` |
| `PWI2`/`PWD2` codec, `Snapshot`/`PlayerSave`/`Book` | `docs/builds/2801/protocol.md:464-483` |
| realm-kind set `home, hall, dimension` | `docs/builds/2801/protocol.md:512-518` |
| Web/HTTP literals and hosts | `docs/builds/2801/protocol.md:524-531` |
| `get_market` (`gallery`) | `docs/builds/2801/protocol.md:357-365` |
| chat-submit **code shape** | `docs/builds/2801/native-hooks-slash.md:14`: "chat-submit function moved as a block, 2301 `0x140078E70` -> 2801 `0x14008A310` (delta `+0x114A0`, identical pseudocode)". The frame did change: `sub rsp,0x698` vs `0x5E8`, slots `[rsp+0x1a0]`/`[rsp+0x1a8]`/`[rsp+0x420]` vs `[rsp+0x190]`/`[rsp+0x198]`/`[rsp+0x3c0]` (`verification.md:39,54-56`); routing `0x140049BB0 -> 0x140056BE0` uses `r12`/`rbx` instead of `r14`/`r15` (`verification.md:58-60`) |
| mob Vec header `0x4c0` / `0x4d8` / `0x4e0` | `docs/builds/2801/pins-znw-markers-a.md:36,46-47` |
| arena box / Hall logic | `docs/builds/2801/native-constants-znw-arena-a.md:43`: "The arena box is server-side (`hub.pvpArena`) and unchanged."; realm-kind set identical (`protocol.md:514`); hooks re-based only because registers changed (sender client `rdi` vs `rsi`, receiver `rcx` vs `r9`, `native-constants-znw-arena-a.md:19-27`; 2301 inline case `0x1b` -> 2801 case `0x1c` helper `0x14013BF60`, `:20`) |
| cave families and 2301 slot offsets | `docs/builds/2801/caves.md:113-114`, runtime audit `caves.md:174-189` (23 of 23 zero) |
| rustc compiler | same commit hash `20ddd01716a87c0fcf06ae4752d85a4abc15bcdf` in both exes |
| registry crate versions | 53 of 53 common versions identical; only `chacha20 0.10.2` removed |
| `music/`, `paintings/`, `packs/`, `lab_audio/` assets | identical file counts and bytes |

## 6. What could not be determined statically

- **rustc version number**: neither exe has a `rustc 1.xx.y (hash date)` string (searched `1.100.*`, `rustc <digit>...`, `rustc version...`, `LLVM ...`: no matches); only the commit hash path `/rustc/20ddd017.../` exists. The repo note (`AGENTS.md`: "real 1.100.1") was not re-measured from the exe.
- **Which code used `chacha20 0.10.2` in 2301** (the one 2301-only registry crate). Not traced.
- **What changed inside the 413 modified asset files**: counts and sizes measured; pixel-level diffs of the 409 PNGs not made. Two models changed (`stone_knight.bbmodel`, `thornback.bbmodel`).
- **Feature semantics of the new protocol frames**: every feature label in section 4.5 is an inference from frame/field names; the 2801 handlers were not decompiled per feature and no 2801 client was driven against a server in this pass (protocol analysis was static only, `protocol.md:3-4`).
- **`ServerMessage::OpGiven`'s new field name** (arity 2 -> 3): not isolated; `data` is an inference from `op_give` (`protocol.md:266`).
- **Whether a stored 2301 save round-trips byte-identically after a 2801 client saves it** (the four new fields are not required on deserialization per `protocol-deserializer.md:9-16`, but no live save round trip was done in this pass).
- **Runtime behaviour of the 2801 client**: no game launched for this record; existing runtime evidence is the ladder in `docs/builds/2801/verification.md` (default and `--native-mods all` passed; user-in-game rung open, `verification.md:28`).

## 7. How the new measurements in this file were made

- Python 3.14.2 read-only scans of the two files: `re.findall` over raw exe bytes for build strings, rustc commit hash, registry crate paths and WGSL `fn`/`struct`/`const` definitions; printable-run expansion around each hit for the quoted literal and its VA; `struct.unpack_from('<I', d, pe + 8)` at `e_lfanew` for the PE timestamp; `os.walk` + `os.path.getsize` + `hashlib.sha256` over both asset trees.
- Helper scripts live outside the repo under `C:\Users\User\AppData\Local\Temp\opencode\changes_scan\`.
- Existing records in `docs/builds/2801/` were used for the protocol tables, function counts, section sizes and struct offsets, cited with file:line above.
