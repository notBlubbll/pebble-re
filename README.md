# pebble-re

Reverse engineering of **Pebble** (pebbleworlds.com), a closed-source Windows voxel
sandbox written in Rust. Research notes, extracted content, decompiled code and
protocol work. **No game assets and no game binary are committed here.**

- Target: `Pebble.exe`, PE32+ x86_64, 45,645,824 bytes, image base `0x140000000`
- SHA256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
- Build stamp `2026121602`; the client self-updates to
  `%APPDATA%\Pebble\updates\<build>\Pebble\Pebble.exe`
- Historical baseline (build `2026121203`): 40,777,216 bytes, SHA256
  `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`,
  unsigned, no manifest, version resource Pebble 0.1.0, Rust
  `x86_64-pc-windows-gnu` (rustc commit `20ddd017…`, 2026-11-25), cross-compiled
  from `/tmp/pebble-public-2026121203` on a `/Users/gam0295` host
- Stripped (2026121203 baseline): no `_ZN`/`_R` symbols, no `.debug_*`, no PDB, no DWARF

## What this repo is

Research notes and an experimental independent local server. Full source recovery
is not possible from a stripped release Rust binary; the useful result is a
structural decompile of the parts that matter, plus the game's embedded content,
which is plain text. The emulator is incomplete and not production-ready.

- `_re/FINDINGS.md` — main report: engine, build, what is recoverable, method
- `_re/decompiled/` (regenerated per build; not checked in) - Ghidra C for backend selection (env override, gpu.txt reader,
  directive parser, word→enum matcher, adapter init)
- `_re/extracted/` — 6 heuristic WGSL text windows, 4,500 JSON gameplay rows,
  source-module map, panic anchors
- `_re/scripts/` — Ghidra headless scripts used
- `docs/protocol/PROTOCOL.md` — wire format, message catalog, server overrides
- `client/` — minimal Tkinter GUI test client (console + in-game window; official,
  local emulator, proxy and custom server selection; playable actions and realms)
- `_re/server.py` and related modules — experimental local emulator and tests

## Build 2026122801 notes (current default)

**Build 2801 (`2026122801`) is the default build since 2026-12-31**
(`DEFAULT_ID = "2801"` in `mods/clientside/src/builds.py`). The target block at
the top of this file and the `2026121602` notes below are the earlier
historical baseline; `--build 2301` selects the previous build, which stays
registered and fully ported.

- **Identity**: `Pebble.exe` 64,183,808 bytes, image base `0x140000000`,
  SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
  PE timestamp 1798602158 (2026-12-30 03:42:38 UTC), `SizeOfImage = 0x3D3C000`.
- **Where a plain launch takes it**: the updater copy
  `%APPDATA%\Pebble\updates\2026122801\Pebble\Pebble.exe` (working copy
  `%TEMP%\opencode\Pebble-2801\Pebble\Pebble.exe`, release zip
  `%USERPROFILE%\Downloads\Pebble-Windows-x64_2026122801.zip`).
- **Verification**: `--native-mods all` gives 131 patches from 21 mods and 54
  native hooks from 23 mods (49 from 22 until the hub_preview port on 2026-12-31); a default launch gives 138 patches and 15 hooks
  from 10 mods; `--no-native` gives 162 patches; only `v-trigger` is skipped;
  `caves 2801: 23 runtime-verified, 0 proposed`; six menu launches (default
  flags and `--native-mods all`) reached the title screen alive with no dump;
  `verify_ingame --build 2801` passed twice (default flags and
  `--native-mods all`); the last rung, the user in game, is open. Full record:
  [`docs/builds/2801/verification.md`](docs/builds/2801/verification.md); 2801
  addresses: [`docs/tooling/OFFSETS.md`](docs/tooling/OFFSETS.md#build-2801-offsets).

## Build 2026121602 notes

The current installed build is `2026121602` (target block above). These are the
verified static deltas from the 2026121602 offset reports; docs that still cite
2026121207 addresses are the historical baseline, not the current map.

- **Items**: the item id space is now 256-749, i.e. **100 new ids (650-749)**
  since the documented 1207 bound of 256-649. The new range is mostly magnetic
  steel machinery, wiring, conveyor and fishing gear, bait, crates and fish.
  Id 625 `magma_dust` now displays as **Magnetic Dust**. Id 679
  `eyeball_arrow` has no adjacent display name (UNKNOWN; `_re/item_names.py`
  uses `Eyeball Arrow` as a proxy fallback). `_re/item_names.py` now carries
  all 1602 names 650-749 so proxy `.give`/`.d`/`.s item` resolve them.
- **Blocks**: the 1602 registry has **331 records**; `_re/block_names.py` now
  carries the complete 1602 lookup (`state = id << 6 | data`). New IDs include
  `conveyor` 217, `magnet` 218, **`iron_block` 221** (state 14144),
  `assembly_table` 233, `steam_battery` 239, `pressure_plate` 240,
  `magnetic_switch` 241, `magnetic_fuse` 242, `gold_block` 243,
  `copper_pipe` 244, `copper_operator` 245, `copper_block` 247 and `crusher`
  253. **ID 220 is an empty placeholder** (not iron_block; 221 is).
  `grey_oak_planks`/Ash Planks is record 320 (ID 6 data 4) and
  `grey_oak_sapling`/Ash Sapling is record 324 (ID 80 data 8); records
  325–330 shifted accordingly. `magma_crystal`/`magma_crystal_block` display
  as Magnetic Crystal/Block, `genie_chest` as Dimensional Chest, and
  `jelly_red` as Liquid Jelly. See `docs/src/blocks/BLOCKS.md` for the full table.
- **Mobs/entities**: death causes grew 42 -> 43 (`dwarf` inserted at index 3);
  model keys went 161 -> 159: 7 were added (`horse`, `deer`, `crusher`,
  `copper_pipe`, `stone_furnace`, `held_fishing_rod`, `fishing_bobber`) and 9
  dropped (`firefly`, `candle`, `genie_bottle`, `genie_bottle_glass`,
  `boss_door`, `keg`, `bumper`, `burr`, `wreath`). `horse` and
  `deer` have models and sounds; the `dwarf` model is UNKNOWN (assembled from
  parts, no `dwarf.bbmodel`).
- **Commands**: the 1207 `/help` and `/summon` string tables are **gone** in
  1602. `/help` is now ten inline fragments in the dispatcher
  (`docs/mods/COMMANDS.md` has the exact text). The stock dispatcher has only
  `/help` (`/?`, `/command`), `/home`, `/list`, `/mute`, `/unmute`,
  `/leaderboard` (`/top`, `/lb`), `/realm`, `/reply` (`/rep`, `/r`),
  `/visit`, `/msg` (`/message`), `/tpa`, `/tpaccept`, `/friend`
  (`/friends`), `/auction` (`/a`), `/clearchat`, `/gamemode` (`/gm`),
  `/teleport` (`/tp`), `/day`, `/night`, `/time`, `/weather`, `/test`,
  `/op`, `/deop`, `/kick`, `/ban` and `/unban`; the other 1207 help-table
  commands (including `/give`, `/new`, `/heal`, `/fly`, `/spawnpoint`,
  `/speed` and `/summon`) have no stock 1602 arm. The clientside
  `summon-1602` mod supplies `/summon` through `.s <mob>` for the 27 known
  1602 mob kinds `0..26` (see [`docs/src/entities/ENTITIES.md`](docs/src/entities/ENTITIES.md)); there
  is no snowman mob kind in 1602 (snowmen are separate 0x90-byte snowfolk
  records). The 13-entry multiplayer command table is unchanged.
- **Protocol / network**: a full 1602 enum rescan found **139 client message
  variants** (serializer `0x140622440..0x140627D89`) and **158 ServerMessage
  tags** (table `0x14237F8B8`). 24 client variants and 26 server tags are new
  relative to the 1207 catalog, covering fishing, magnetic machinery, carts
  (`couple_carts`, `drive_cart`, `carts_coupled`), cages/balloons/carry
  actors, protection locks, gear recall/effects, player cards/gold bags/shelf
  items, the `teleport_ready`/`teleport_arrived` handshake, PvP
  `combatants`/`hit_refused`, `ground_preview` and the new ground variants
  `portal_ground_item` (maker, portal, reverse), `throw_ground_coins`
  (coins) and `take_ground_items` (claims). Most new client variants are not
  handled by the local server yet; see [`PROTOCOL.md`](docs/protocol/PROTOCOL.md#build-2026121602-enum-rescan).
  The official website `/api/` endpoint set is unchanged (same seven client
  endpoints; `/api/online` is website/proxy-only, not called by the client).
  Our local servers now expose online counts through the admin API
  (`/v1/online`, `/api/online`) and `_re/local_auth.py` can serve `/api/online`;
  see [`API.md`](docs/server/API.md).
- **Sync / patch status**: the 1602 client sends its own `PB...` v3 pings
  (89 distinct tags live). The local server's +1 pongs set `PBMOTN` (pose
  motion), `PBCHST` (channel chat), `PBGRND` (ground ledger), `PBMOBS`
  (mob frames) and `PBFRTV` (mirror capability `client+0x8568`), so the
  `pose-motion` and `chat-channels` mods are redundant for our custom
  server/client pair and `tpa-unlocker` is mostly redundant.  The marker and
  Hub mods (`chat-notice`, the Hub snowman, speed and Night Vision) are
  server-owned and live in `znw_pb-server/mods` (loaded through the `mods/znw`
  submodule); the command mods (`slash-prefix`, `god-mode`, `tp-command`,
  `summon-1602`, `creative-unlocker`) are still needed; see
  [`docs/src/game/UPDATE_ARCHIVE.md`](docs/src/game/UPDATE_ARCHIVE.md#2026121602-sync-fix-status-researched).
- **Offsets**: re-derived 1602 anchors include item registry init
  `0x140BDE4A0`, block constructor `0x140814980`, dispatcher `0x14006CF30`,
  item-name pool `0x1425689C8`, death-cause table `0x14255FCD0` and model-key
  table `0x1425A6F58`. See [`docs/tooling/OFFSETS.md`](docs/tooling/OFFSETS.md) for the
  re-harvest procedure and 1602 anchor reference (the older address map is kept
  as the 1207 historical baseline); `_re/harvest_offsets.py` carries the 1602
  reference values.

## Server-owned mods (znw submodule)

Mods that exist because of our server or Hub live in the
[`znw_pb-server`](https://github.com/notBlubbll/znw_pb-server) repository and are checked
out here as the `mods/znw` git submodule:

```powershell
git clone --recurse-submodules <pebble-re url>
# or in an existing clone:
git submodule update --init mods/znw
# update to the newest znw mods and record it:
git submodule update --remote mods/znw
git add mods/znw
git commit -m "Bump znw mods"
```

The launcher loads them automatically: `PEBBLE_EXTRA_MODS` roots first, then a sibling
`../znw_pb-server/mods` checkout, then `mods/znw/mods`. `--no-extra-mods` disables all of
them. Without an initialised submodule pebble-re still runs with its built-in generic
roster.

## Docs

Docs below are updated for `2026121602` where the facts are verified; the 1602
deltas are summarised above, and `docs/tooling/OFFSETS.md` includes the 1602 anchor
reference plus the 1207 historical baseline.

- [`mods/clientside/README.md`](mods/clientside/README.md) - clientside mods overview, built-in Python patches and docs index
- [`mods/clientside/LAUNCHING.md`](mods/clientside/LAUNCHING.md) - simple manual launch recipes (local server, proxy, official, optional `--copy`)
- [`mods/clientside/LLM.md`](mods/clientside/LLM.md) - copy-paste instructions/checklist for LLM agents launching the game with mods
- [`mods/clientside/PATCHES.md`](mods/clientside/PATCHES.md) - per-mod patch addresses and technical details
- [`mods/clientside/PACKAGES.md`](mods/clientside/PACKAGES.md) - optional `.pbmod` export format and optional on-disk exe patching
- [`client/README.md`](client/README.md) — minimal GUI test client: controls, console
  commands, server modes, protocol coverage, Hall geometry and official test results
- [`API.md`](docs/server/API.md) - Pebble website `/api/` endpoints used by the client and proxy
- [`MOD_COMMANDS.md`](docs/mods/MOD_COMMANDS.md) - complete reference for clientside, proxy and private-server mod commands
- [`docs/tooling/OFFSETS.md`](docs/tooling/OFFSETS.md) - client offset derivation and re-harvesting after updates
- [`docs/src/blocks/BLOCKS.md`](docs/src/blocks/BLOCKS.md) - exploratory, bounded block-state reconstruction
- [`docs/src/items/ITEMS.md`](docs/src/items/ITEMS.md) — statically decoded item records and limits
- [`docs/src/entities/ENTITIES.md`](docs/src/entities/ENTITIES.md) — distinct creature-name, death-cause and
  model-key tables, with evidence limits
- [`docs/src/dims/BOOK_GENERATION.md`](docs/src/dims/BOOK_GENERATION.md) — book titles, dimension
  names and the observed title-only inventory
- [`docs/server/LOCAL_SERVER.md`](docs/server/LOCAL_SERVER.md) — experimental emulator, private
  state, limitations and isolated tests
- [`docs/server/PROXY.md`](docs/server/PROXY.md) - local official-server proxy, cheat commands, Hub template and time control
- [`docs/mods/MINECRAFT_LOOK.md`](docs/mods/MINECRAFT_LOOK.md) — generate a private,
  reversible Minecraft-style Pebble asset override (assets are not included)
- [`docs/mods/CHAT_RESEARCH.md`](docs/mods/CHAT_RESEARCH.md) — channel, capability and
  portrait observations, updated with 1602 addresses and historical 1207 notes
- [`docs/src/game/DISTRIBUTION.md`](docs/src/game/DISTRIBUTION.md) — packaging, self-updater, `gpu.txt`
  build gate, website/Ko-fi funnel, telemetry and the server advertisement file
- [`docs/src/render/NO_GPU.md`](docs/src/render/NO_GPU.md) — run Pebble on a Windows VM with no GPU using
  Mesa lavapipe (software Vulkan), including the tested `gpu.txt` and registry setup
- [`docs/src/render/RENDERER.md`](docs/src/render/RENDERER.md) — WGSL text windows, terrain
  vertex/fragment variants, bind groups, texture-array conventions, naga and backend split
- [`docs/src/ENGINE.md`](docs/src/ENGINE.md) — engine stack, crate and module map,
  client/server responsibility split, open questions

## Engine summary

Not Bevy/Unity/Godot/Unreal. A custom in-house Rust engine over **wgpu 30.0.2**
(`wgpu-core`, `wgpu-hal`, `naga`) with **winit 0.30.13**, `glow`/`glutin_wgl_sys` for
GL, `glam`, `image`, `fontdue`, `rodio`/`cpal`/`symphonia`, `ureq`/`native-tls`
(SChannel). Backends `dx12|vulkan|metal|gl|software` are selected from
`PEBBLE_GPU`, `WGPU_BACKEND` or `%APPDATA%\Pebble\gpu.txt`
(`use`/`trying`/`bad`/`build`), resolved by the matcher at `0x140b69f50` to the enum
table at `0x142589840` in 2026121602 (1207: `0x140ab7de0` / `0x213b2d0`; see
`docs/src/render/BACKENDS.md`). On a no-GPU Windows VM, `use dx12` selects WARP and can
hang/crash; `use vulkan` with Mesa lavapipe works (`docs/src/render/NO_GPU.md`).

## Launch with mods (quick)

```powershell
mods\launch.cmd                   # list the 14 built-in mods and their 79 patches
mods\launch.cmd --dry-run          # verify every patch against the installed 2026121602 build
mods\launch.cmd --launch --local   # local emulator + mods (memory patched)
mods\launch.cmd --launch --proxy   # local proxy + mods
```

The built-in Python mods now target `2026121602` (14 mods, 79 patches) and
`--dry-run` verifies every patch against the installed executable. The launcher
defaults to `%APPDATA%\Pebble\updates\2026121602\Pebble\Pebble.exe` when that
self-updated copy exists, otherwise
`%LOCALAPPDATA%\Programs\Pebble\Pebble.exe` (`--game PATH` overrides it). The
obsolete 1207 `summon-unlocker` is replaced by `summon-1602`, which handles
`/summon <mob>` (through `slash-prefix`'s `.s <mob>` rewrite) for the 27 known
1602 mob kinds; `.s item ...` still falls through to the proxy's summon-item
mirror. The 1602 set also includes `styled-chat-format` and the fixed
`chat-notice` mod used by the custom server's colored greetings/notices. See
[`mods/clientside/LAUNCHING.md`](mods/clientside/LAUNCHING.md) for manual
recipes and [`mods/clientside/LLM.md`](mods/clientside/LLM.md) for LLM agents.

## Reproduce

```
git clone <this repo>
# obtain Pebble.exe (pebbleworlds.com), verify the SHA256 above
ghidraRun                       # or headless:
$env:MAXMEM="8G"
& "$GHIDRA\support\analyzeHeadless.bat" proj Pebble -import Pebble.exe `
  -processor "x86:LE:64:default" -scriptPath _re/scripts -postScript DumpRefs.java `
  -analysisTimeoutPerFile 1200
```

`_re/extract.py`, `_re/anchors.py`, `_re/json_fix.py` re-derive the extracted content
from the binary. `_re/harvest_offsets.py` re-derives the clientside patch sites,
client-field offsets and documented string tables for a new build; it now
carries the `2026121602` reference map (`--verify-1602`, with `--verify-1207`
kept as an alias) and resolves every anchor against the installed build.
[`docs/tooling/OFFSETS.md`](docs/tooling/OFFSETS.md) documents the 1602 anchor reference and the
historical 1207 address map. `_re/entity_catalog.py --check` and
`_re/entity_kinds.py --check` verify the 1602 entity string tables and
mob-kind getter against the installed build.
`_re/minecraft_import.py` imports Minecraft
Java Anvil map areas into a local editable Hall template for the proxy; see
[`docs/server/PROXY.md`](docs/server/PROXY.md).

## Legal

Game code and content are the Pebble author's. This repo holds only derived research
artifacts (notes, extracted strings, decompiled C). Keep the game's assets and
executable out of it.
