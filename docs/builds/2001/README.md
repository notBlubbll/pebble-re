# Build 2001 - consolidated findings

Static re-derivation of build **2026122001** against the documented build
**2026121602** baseline. No 2001 client was launched for most of these passes;
where one was (the vanilla-vs-server test), that file says so. The 1602 content in
`docs/` remains the "current" description - 2001 is documented here as a
clearly labelled build section, not as a replacement.

## Build identity

| | value |
|---|---|
| build number | `2026122001` (docs call it "2001") |
| `Pebble.exe` size | 54,460,928 bytes (`0x33EE000`) |
| SHA-256 | `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |
| PE timestamp | 2026-12-20 21:16:46 UTC (`0x6b2845be`) |
| image base | `0x140000000` |
| zip | `Pebble-Windows-x64.zip` |
| baseline | build `2026121602`, 45,645,824 bytes, SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd` |

## Summary of what changed

- **Items**: the record array moved to `0x142DFEB00` and grew from 494 to 500
  records (ids 256-755). 6 added (750-755), 0 removed, 39 changed records. No id in
  256-749 was renumbered; `magic_dust` moved from id 557 to 625, and 656/657/659/670/676
  became `retired_*`.
- **Blocks**: exactly two block records added (`beanstalk`, `bean_leaf`); five display
  names changed (e.g. `magma_crystal` Magnetic Crystal -> Magic Crystal). The state
  decode and the 38-entry copy list are unchanged; the registry is expected to hold 333
  records (medium confidence). No sign block exists in either build.
- **Entities**: 27 mob kinds, 43 death causes and 9 mob rules unchanged; model keys stay
  159 but index 89 changed `golem_boss_awake` -> `stone_knight`; `/realm` was removed
  from the multiplayer command table (13 -> 12). The mob record grew `0x320` -> `0x360`
  with a reordered (not uniformly shifted) layout.
- **Dialogue / character**: five complete 7,406-key language packs were added (English,
  Español, Русский, 日本語, Português); all documented English lines still exist. The
  greeter cat's copper-hint pair was replaced, the wizard-cat guide line was reworded
  and one new cat line added. CHARACTER anchors moved; model keys are 159 with
  `stone_knight` added and `golem_boss_awake` removed.
- **World / dimensions / book generation**: the world/terrain version written for a new
  world is now `0x27` (39, was `0x21` = 33); the `World` struct grew by `0xF0`. The
  dimension pack, layout widths (78/24/156/156) and PBW1 size limit are unchanged.
  `Book` is 21 elements (20 in 1602), with `dungeon_maps` replacing `visited`.
- **Protocol / formats / saves**: ServerMessage tags 158 -> 190 and ClientMessage arms
  139 -> 179; `get_signs` 28 -> 30 and `edit_sign` 29 -> 31. `hello` sends
  `build:2026122001`. `Snapshot` 23 -> 24 (`home_seed`), `PlayerSave` 39 -> 43, PB
  record tags 119 -> 143.
- **Renderer / engine / distribution**: the 320x90 splash became a 480x150 cancellable
  startup dialog with GPU-retry/safe-graphics flow and startup diagnostics
  (`/api/startup/v1`, `PEBBLE_NO_DIAGNOSTICS`); runtime assets may be a `Pebble.pak`
  bundle; the updater gained `installed.txt`/`portable.txt`; new shaders
  `tile_pages.wgsl` and `room_globals.wgsl`. The engine stack (wgpu/naga 30.0.2,
  winit 0.30.13, rustc `20ddd017`) is unchanged.
- **Loot**: still rolled client-side. Every 1602 loot table is byte-identical except
  the main item table's `557 -> 625` (2 entries); `pantry_stock` is the only new chest
  message.
- **Offsets / patch anchors**: of 66 documented anchors, 0 are unchanged, 4 moved with
  the same bytes, 36 moved with changed bytes and 26 were not found. Client field
  shifts include `0xB553 -> 0xB358`, `0x8568 -> 0x6DB8`, `0x8570 -> 0x6DC0`.
- **Mod drift**: `unchanged=39 moved=26 ambiguous=33 not_found=11 cave=21` over 130
  rows (120 patches + 7 native hooks + 3 data pins) in the original drift pass. The
  wave-1 ports have since landed: the launcher dry-run against 2001 now verifies
  `98 patches from 13 mod(s), skipped 7` (v-trigger, god-mode, pose-motion,
  chat-channels, styled-chat-format, summon-1602 and back-command are still
  1602-only by design). Against 1602 it still verifies `121 patches from 20 mod(s)`.
- **Live vanilla-vs-server test**: the 2001 client starts, signs in, joins Home and the
  Hall and stays connected against the 1602-era dev server. The protocol delta is four
  new client frame types (`get_homes`, `get_market`, `mailbox`, `put_work`) plus
  pre-login `ping` probes; no hello/welcome/joined field changed.
- **In-game integration (2026-12-21)**: the first launch of the full ported roster
  failed in the launcher's runtime memory check - `tp-command/player-data` sat five
  bytes inside a relocated pointer (zero in the file, `0x7f...` in memory). A vanilla
  2001 client was audited with `ReadProcessMemory` at four moments (first frame,
  after sign-in, Home, Hub): `rdata_back_stub`, `rdata_back_data`,
  `rdata_tp_player_data`, `rdata_summon_table` and `bss_head` were live and were
  relocated to runtime-verified zero runs; `caves.RUNTIME_VERIFIED` records the
  evidence and the launcher dry-run reports verified vs proposed caves.
  `homes`: after joining Home the 2001 client asks `get_homes`; the dev server's
  guessed `{"type":"homes","list":[]}` makes the client drop the connection and give
  up after four reconnects (the realm select then shows "Lost connection to the
  server"). With that frame suppressed by the test relay the client enters Home and
  plays normally. The `homes` element shape still needs re-deriving on the server
  (`znw_pb-server`).
- **In-game roster run (2026-12-21)**: `verify_ingame --build 2001` passed against
  the local Python parity server (`_re/server.py`, throwaway state, throwaway
  account): `115 patches from 18 mod(s)` applied in memory, 3812 `poses_moving`
  frames over the 90 s watch (max gap 0.3 s), no new crash dump, no `crash.txt`.
  A second run with the snowman marker injected by the relay also passed (1214
  poses, marker injected). `.hub`/`.home`/`.tp 100 65 100` were answered by the
  server; `/hub`, `//pos1` and `//set` are handled before the wire (no frame);
  `.godmode` and `.back` still reached the server as unknown cheat commands, so
  their 2001 client stubs did not consume them and need a re-check. The Hub
  screenshot shows the Night Vision effect icon.

## In-game status

Final acceptance run, 2026-12-21, against the DEV server (`127.0.0.1:28444`) with the
full roster (`PEBBLE_EXTRA_MODS` = znw main) and a visible, throwaway 2001 client.
Evidence lives in the main checkout under `.opencode-findings/final-2001/`:
`shots/` (driver screenshots), `verify-shots/` (`verify_ingame`),
`acceptance-trace.jsonl`, `driver-console.log` and `verify-console.log`.

| area | status | evidence / note |
|---|---|---|
| sign-in through the form, Home/Hall/Hub switching (`/hub`, `.home`, `.hub`) | verified on 2001 | signed in as a throwaway account; `/hub` lands at `(70.7, 65, 64.47)` with yaw `+1.5708` |
| server commands `.where`, `.test`, `.realm`, `.gamemode 1/0` | verified on 2001 | server log replies (`sending test1..test15`, mode change) |
| local commands `.godmode` (on/off), `.heal`, `.back`, `.speed 3`, `.tp 100 65 100` | verified on 2001 | `.back` replies `No death to go back to.`; coordinate `.tp` moves the pose with no server `teleported` frame |
| WorldEdit `//pos1`, `//pos2`, `//set stone` in Home | verified on 2001 | the lines reach the server as `.pos1`/`.pos2`/`.set stone` |
| summon `/summon`, `.summon`, `/s potling` (mob kind) | verified on 2001 | mob Vec len rises 0->1->2->3; `living_mobs` reaches the server |
| server-side `.tp <player>` | verified on 2001 | `teleported` frame plus `poses` at the peer's pose; `No player named NobodyHere.` |
| chat rendering (server/local reply, own echo, peer line, join/leave, greeting, welcome) | verified on 2001 | screenshots `70-76`; the greeting gradient stays the known flat-cyan gap |
| snowman marker + survival (`verify_ingame --visible --inject-marker`) | verified on 2001 | PASS: 1004 poses, max gap 0.2 s, no new crash dump, marker injected |
| summon SYNC ping (`nonce 0x53594E43`) | ported but unverified | the spawn works but the ping never appears in the server log; the server answers it correctly when a peer sends it |
| `.tp <player>` client pose continuity | ported but unverified | the server teleports the player, then the 2001 client reconnects (its local pose resets) |
| critter spawner | not ported | the 2001 summon stub rejects the critter names (no located 2001 spawner) |
| v-trigger | not ported | launcher reports `skipped v-trigger: no table for build 2001` |
| portal preview | not ported | `hub_preview` has no 2001 native entries and its hooks are disabled |

## Files

| File | Scope | Baseline doc it extends |
|---|---|---|
| [`items.md`](items.md) | item record array, id space, diff, full 2001 table | `docs/src/items/ITEMS.md` |
| [`blocks.md`](blocks.md) | block registry/constructor, +2 records, renames | `docs/src/blocks/BLOCKS.md` |
| [`entities.md`](entities.md) | mob kinds, death causes, model keys, mob rules, command table, record offsets | `docs/src/entities/ENTITIES.md`, `docs/mods/MOD_COMMANDS.md` |
| [`dialogue-character.md`](dialogue-character.md) | language packs, per-doc dialogue diff, full tables, CHARACTER | `docs/src/dialogue/*.md`, `docs/src/models/CHARACTER.md` |
| [`world-dimensions.md`](world-dimensions.md) | world version, World offsets, layouts, dimension pack, book records | `docs/src/world/WORLD.md`, `WORLD_SIZE.md`, `docs/src/dims/BOOK_GENERATION.md` |
| [`protocol-formats-saves.md`](protocol-formats-saves.md) | message tables, field changes, PB tags, formats/saves, server impact | `docs/protocol/PROTOCOL.md`, `FORMATS.md`, `docs/src/save/SAVES.md`, `docs/server/LOCAL_SERVER.md` |
| [`render-engine-distribution.md`](render-engine-distribution.md) | PE shape, env vars, backends, renderer, startup, update/distribution | `docs/src/render/*.md`, `docs/src/ENGINE.md`, `docs/src/game/DISTRIBUTION.md`, `UPDATE_ARCHIVE.md`, `docs/src/loadbar.md` |
| [`loot-tables.md`](loot-tables.md) | loot roller and tables, pantry message, server impact | `docs/server/CHESTS.md` |
| [`offsets.md`](offsets.md) | 66 patch/hook/function anchors, client fields, PE layout | `docs/tooling/OFFSETS.md` |
| [`commands-anchors.md`](commands-anchors.md) | chat-submit chain layout, command-family anchors, 2001 client fields, cave-map corrections | `docs/tooling/OFFSETS.md` |
| [`mob-spawn.md`](mob-spawn.md) | spawning a mob client-side: spawner, container/registry/position, SYNC ping, command registration | `docs/mods/MOD_COMMANDS.md` (summon section) |
| [`analysis-pack.md`](analysis-pack.md) | the shared Binary Ninja analysis pack: source map, module plan, PE layout, name pools, key functions, open address disagreements | - |
| [`vanilla-vs-server.md`](vanilla-vs-server.md) | live 2001 client against the 1602-era dev server | `docs/server/LOCAL_SERVER.md` |
| [`drift.md`](drift.md) | mod-port drift report (per-patch status) + no-splash addendum | `docs/tooling/UPDATING.md` |
| [`portal-preview-research.md`](portal-preview-research.md) | portal-preview / aperture address map and blocker (Hub preview) | `docs/src/world/WORLD.md` |
| [`remote-players.md`](remote-players.md) | online roster and dimension-directory records, Vec layout, missing remote-player pose list | `docs/tooling/OFFSETS.md`, `docs/mods/MOD_COMMANDS.md` |

## Confidence

Each file keeps its own confidence and gap notes verbatim. In short: exact table and
pointer reads are high confidence; display names, inferred registry counts, code
locations identified by alignment rather than decompilation, and the character-creator
option lists are medium or unverified. Addresses that two findings report differently
are listed with both sources in the affected doc (see `docs/tooling/OFFSETS.md` and
`docs/src/entities/ENTITIES.md`).
