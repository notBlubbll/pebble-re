# Engine architecture

Pebble runs on a custom in-house Rust engine. It is not Bevy, Unity, Godot or
Unreal: there is no ECS framework, no editor and no asset pipeline crate — the
engine, the game and the content live in one `pebble` crate and one binary.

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
| serialisation | `serde` (internally tagged enums, `PROTOCOL.md:29-30`) |

Registry paths in the binary pin three versions exactly —
`image-0.25.10`, `rodio-0.23.0`, `base64-0.23.1`
(`/Users/gam0295/.cargo/registry/src/index.crates.io-*/…`) — and the toolchain is
`rustc` commit `20ddd017…` from 2026-11-25, `x86_64-pc-windows-gnu`, cross-built
on a macOS host (`README.md:11-13`).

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
persistence implementation is unknown. See [WORLD.md](WORLD.md) for the overlay
and snapshot limitations. Transport is TCP with a 4-byte big-endian length prefix,
TLS when the address carries `tls://`.

## What is still unknown

- **Handshake field layout beyond `hello`** — captured, but the `welcome`/`joined`
  structs are only known by their JSON keys, not their Rust types
  (`PROTOCOL.md:3-4`).
- **`invite` issuance** — whether `pb_…` must come from `/api/game-login` or can be
  self-issued (`PROTOCOL.md:145-146`).
- **Voice** — codec, framing and jitter handling for `voice` / `voice_listen`
  (`PROTOCOL.md:147`).
- **TLS verification** — whether a user-installed root is accepted
  (`PROTOCOL.md:148`).
- **`update_required` semantics** — the exact trigger and payload; only the build
  gate and the string set are known (`docs/DISTRIBUTION.md`).
- **Server-side worldgen** — no server binary is available, so `seed`/`terrain`
  semantics are inferred from the wire only.
- **Shader-to-draw mapping** — which pipeline state (blend, depth, culling) pairs
  with each `fs_*` entrypoint is not recoverable from the shader text; the
  pipelines are built in code and were not decompiled.
- **Decompiled bodies** — only backend selection (`_re/decompiled/*.c`) has been
  lifted; the renderer bring-up is readable, the game logic is not
  (`_re/FINDINGS.md:7-17`).
