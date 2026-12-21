# Engine architecture

Pebble runs on a custom in-house Rust engine. It is not Bevy, Unity, Godot or
Unreal: there is no ECS framework, no editor and no asset pipeline crate — the
engine, the game and the content live in one `pebble` crate and one binary.

Target of the current revision: installed **build `2026121602`** (`Pebble.exe`,
PE32+ x86-64, 45,645,824 bytes, image base `0x140000000`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`). The
module map and stack notes below were first extracted from build `2026121207`
(40,893,440 bytes, SHA-256
`8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`);
findings specific to 1602 are marked as such.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (`Pebble.exe`, 54,460,928 bytes, image base
`0x140000000`) keeps the stack unchanged (wgpu/naga 30.0.2, winit 0.30.13,
image 0.25.10, rodio 0.23.0, base64 0.23.1, rustc `20ddd017`). New first-party
modules: `src/assets/pack.rs`, `src/render/tile_pages.rs`, `src/render/mist.rs`,
`src/startup/package.rs` (`src/startup.rs` still exists). Install layout gains
`installed.txt` / `portable.txt`, and runtime assets may be an `assets\`
directory or a `Pebble.pak` bundle. Details:
[`docs/builds/2001/render-engine-distribution.md`](../builds/2001/render-engine-distribution.md).

## Stack

| layer | choice |
|---|---|
| graphics | `wgpu` 30.0.2 (`wgpu-core`, `wgpu-hal`, `naga`) |
| windowing | `winit` 0.30.13, `raw-window-handle` |
| GL fallback | `glow`, `glutin_wgl_sys` |
| math | `glam` (`src/i32/ivec2.rs`, `src/i32/ivec3.rs`) |
| imaging | `image` 0.25.10, `fontdue` |
| audio | `rodio` 0.23.0, `cpal`/WASAPI, `symphonia` (AAC, ADTS, FLAC, Vorbis, MP3 layer III) |
| HTTP/TLS | `hyper`-style client (`src/client/*`, `src/header/map.rs`), `native-tls` → SChannel (`src/imp/schannel.rs`) |
| serialisation | `serde` (internally tagged enums, `docs/protocol/PROTOCOL.md:29-30`) |

Registry paths in the binary pin three versions exactly —
`image-0.25.10`, `rodio-0.23.0`, `base64-0.23.1`
(`/Users/gam0295/.cargo/registry/src/index.crates.io-*/…`) — and the toolchain is
`rustc` commit `20ddd017…` from 2026-11-25, `x86_64-pc-windows-gnu`, cross-built
on a macOS host (`README.md:11-13`).

## PE image (build 2026121602)

`SizeOfHeaders=0x400`, `FileAlignment=0x200`, `SectionAlignment=0x1000`,
`SizeOfImage=0x2b8f000`; the section table ends at file offset `0x318`.

| section | VA | VirtualSize | RawSize | RawPtr |
|---|---|---|---|---|
| .text | 0x140001000 | 0x22a2f70 | 0x22a3000 | 0x400 |
| .data | 0x1422a4000 | 0x973b0 | 0x97400 | 0x22a3400 |
| .rdata | 0x14233c000 | 0x5d45b0 | 0x5d4600 | 0x233a800 |
| .pdata | 0x142911000 | 0x915cc | 0x91600 | 0x290ee00 |
| .xdata | 0x1429a3000 | 0x1bb640 | 0x1bb800 | 0x29a0400 |
| .bss | 0x142b5f000 | 0x560 | 0 | 0 |
| .idata | 0x142b60000 | 0x525c | 0x5400 | 0x2b5bc00 |
| .tls | 0x142b66000 | 0x10 | 0x200 | 0x2b61000 |
| .rsrc | 0x142b67000 | 0xe580 | 0xe600 | 0x2b61200 |
| .reloc | 0x142b76000 | 0x18794 | 0x18800 | 0x2b6f800 |

The file ends at the `.reloc` raw end (`0x2b88000`, RVA `0x2b8e800`), so the last
`0x800` bytes of the mapped image are zero-filled memory, not file-backed. Every
section's spare tail (`SizeOfRawData - VirtualSize`) is zero, and the header slack
(`0xe8` bytes at VA `0x140000318`) is zero too. `DllCharacteristics=0x160` (no
NX-compat bit) and `CheckSum=0x2b8933f`. For this build `.rdata` maps as
`VA = file_offset + 0x140001800` and `.text` as `VA = file_offset + 0x140000c00`.

## Module map

`_re/extracted/source_modules.txt` holds 790 panic-site module paths with hit
counts. Grouped by area (count in parentheses, path line reference):

- **World and terrain** — `world` (13, `:784`), `world/streamed` (11, `:785`),
  `terrain` (6, `:691`), `terrain/{beach_spawn,spawn_camp,streaming}`, `blocks` (9,
  `:105`), `mesher` (5, `:489`), `mesher/leaf_canopy` (2, `:490`), `chunk`,
  `chunk_stream`, `worldgen`, `cavebiomes`, `relief`, `ocean`, `structures`,
  `mineshaft`, `outposts`, `isomask`
- **Dimensions** — `dims` (2, `:238`) with `cache`, `custom`, `deck`, `forms`,
  `hub`, `mats`, `recipe`, `rich`, `skylands`, `streaming`, `themes`,
  `world_rules`, `hell_crystals`, `discovered`, `dimension_pack`, `dim_particles`
- **Dungeons** — `dungeon/*` (`build` 6, `layout`, `knights`, `gates`, `mist`,
  `play`, `victory`, `mapview`, `view`, `arena`, `draw`)
- **Blocks, items, crafting** — `items`, `inventory` (6, `:425`), `material_tex`
  (6, `:477`), `material_catalog`, `trims`, `gear_effects`, `wear`, `dye`,
  `powder`, `cauldron`, `furnace`, `chests`, `shops`
- **Creatures** — `mobs` in `monsters`, `pigs`, `goblins` (5, `:358`), `birds`,
  `snowfolk`, `sealife`, `dimmobs/*`, `jellylife`, `snapper`, `mob_track`
- **Portals** — `portals`, `portalwand/*` (5, `:597`), `portalcombat`,
  `portalgame`, `portal_inspect`, `wandfx`, `wands`, `rings`
- **UI** — `ui`, `hud` (5, `:384`), `menus/*`, `invscreen` (5, `:426`),
  `infopanel` (5, `:417`), `shopview`, `title`, `loadbar`, `art`, `artscreen`
- **Multiplayer** — `multiplayer` (2, `:504`) and 40 submodules (`client`, `wire`,
  `resume`, `realms`, `telemetry`, `updater`, `voice`, `web_account`,
  `online_*`, `shared_*`, `player_heads`, `snapshots`, `pvp`, `health`)
- **Renderer** — `render` (4, `:635`), `render/{atlas,vis}`, `gamedraw` (4, `:341`),
  `camera` paths in `terrain`, `water_reflections`, `field_atlas` (3, `:312`)
- **Audio** — `audio` (9, `:54`), `music`, `chimes`, `sounddemo`, `hearing`,
  `microphone/config`, `spatial_player`
- **Persistence** — `save`, `saves`, `identity`, `version`, `checksum/md5`
- **Engine plumbing** — `app`, `event_loop`, `window`, `platform/windows`,
  `startup`, `boot`, `files`, `assets`, `font`, `color`, `math`, `util`,
  `arena/*`, `pool`, `command/*`, `pipeline`, `pipeline_cache`, `texture`,
  `binding_model`
- **Vendored third-party trees** — wgpu-hal (`dx12/*`, `vulkan/*`, `gles/*`,
  `auxil/dxgi/*`), naga (`front/wgsl/*`, `valid/*`, `proc/*`, `back/*`),
  winit (`platform_impl/windows/*`), image codecs (`codecs/*`, `imageops/*`),
  symphonia (`aac/*`, `layer3/*`, `atoms/*`), hyper (`client/*`, `header/*`,
  `uri/*`)

`src/lib.rs` alone accounts for 60 panic sites, `src/world.rs` 13 and
`src/header/map.rs` 13 — a rough proxy for where the code mass sits.

### 2026121602 module additions

A separate 1602 source-path-string check (not the 1207 `source_modules.txt`
scan above) confirms these modules in the current binary:

- **Creatures and models** — `src/horse.rs`, `src/deer.rs`, `src/mawkin.rs`,
  `src/snowfolk.rs`, `src/models/dwarf.rs`, `src/dimmobs/paintling.rs`,
  `src/dimmobs/kin.rs`
- **Blocks and items** — `src/assembly.rs` (assembly table, crusher and magnetic
  steel content) and `src/fishing.rs`

Matching content changes verified in 1602: the model-key table gained `horse`,
`deer`, `crusher`, `copper_pipe`, `stone_furnace`, `held_fishing_rod` and
`fishing_bobber`; the death-cause table gained `dwarf` at index 3 (later entries
shift by one); the item id space is now 256-749 with 100 new ids 650-749
(mostly fishing/bait/crate and magnetic-steel items); and new block tokens
include `conveyor`, `magnet`, `iron_block`, `assembly_table`, `steam_battery`,
`pressure_plate`, `magnetic_fuse`, `gold_block`, `copper_pipe`, `copper_operator`
and `crusher`, while `jelly_red`/`jelly_green` now display as Liquid Jelly /
Bouncy Jelly. The 1207 summon completion table is no longer present (no
`/summon` literal remains in the file); the 27 current mob kinds `0..26` are
still recoverable from the kind-name getter `0x140C79D10`, and `summon-1602`
implements `/summon <mob>` through `.s <mob>`.

## Client and server split

In the captured multiplayer session the server supplies realm metadata and
accepts or rejects edits, while the client also has world-generation and local
save code. The capture alone does not establish the full authority split:

- the server picks the world: `welcome` returns `home_seed`, `home_terrain` and a
  `reconnect` token, and `joined` returns `seed`, `terrain`, `revision` and
  `editable`
- the server sends an edit overlay via `get_block_snapshot` →
  `block_snapshot_cells`; captured `cells` payloads are base64-encoded binary,
  not gzip. Progress uses separate `index`/`total`/`data` pages whose decoded
  pieces form one gzip stream
- the client sends edits (`edit_blocks`, `edits`, `block_flush_page`,
  `complete`) and the server answers `blocks_changed` / `blocks_rejected` /
  `blocks_flushed`
- identity, friends, realms, auctions, chests, furnaces, signs, mobs, ground items
  and vehicles have multiplayer message families; their precise authority and
  persistence rules are not all established

The client can generate terrain locally from world parameters and keeps local
saves (`PEBBLE_SAVES`, `.saves`). The official server's internal worldgen and
persistence implementation is unknown. See [WORLD.md](world/WORLD.md) for the overlay
and snapshot limitations. Transport is TCP with a 4-byte big-endian length prefix,
TLS when the address carries `tls://`.

## What is still unknown

- **Handshake field layout beyond `hello`** — captured, but the `welcome`/`joined`
  structs are only known by their JSON keys, not their Rust types
  (`docs/protocol/PROTOCOL.md:3-4`).
- **`invite` issuance** — whether `pb_…` must come from `/api/game-login` or can be
  self-issued (`docs/protocol/PROTOCOL.md:145-146`).
- **Voice** — codec, framing and jitter handling for `voice` / `voice_listen`
  (`docs/protocol/PROTOCOL.md:147`).
- **TLS verification** — whether a user-installed root is accepted
  (`docs/protocol/PROTOCOL.md:148`).
- **`update_required` semantics** — the exact trigger and payload; only the build
  gate and the string set are known (`docs/src/game/DISTRIBUTION.md`).
- **Server-side worldgen** — no server binary is available, so `seed`/`terrain`
  semantics are inferred from the wire only.
- **Shader-to-draw mapping** — which pipeline state (blend, depth, culling) pairs
  with each `fs_*` entrypoint is not recoverable from the shader text; the
  pipelines are built in code and were not decompiled.
- **Decompiled bodies** — only backend selection has been lifted
  (`_re/decompiled/*.c`; the 1602 dump is removed, regenerate per
  `docs/tooling/UPDATING.md`); the renderer bring-up is readable, the game logic is not
  (`_re/FINDINGS.md:7-17`).
- **1602 spawn names** — the 1207 36-entry summon table is gone, but the 27
  monster mob kinds `0..26` are known from the kind-name getter
  `0x140C79D10` (see `docs/src/entities/ENTITIES.md`). `snowman`, `frog`, villagers and
  `goblin_trader` are not in that mob-kind enum; `snowman` is model key 11 and
  belongs to the separate snowfolk system (`snowmen`/`snowman_rooms` fields).
- **1602 mob models** — `dwarf` has no `dwarf.bbmodel` (`src/models/dwarf.rs`
  builds it from parts), and models for `mawkin`, `paintling` and `kin` were not
  found; `paintling` is mob kind 26. Whether `snowfolk` is new or the existing
  snowman/villager system is not proven.
- **1602 block removals versus renames** — several 1207 block tokens are absent
  from the 1602 name pool, but a rename and a removal look identical without a
  complete 1207 catalogue.
