# Creative Home worlds

A Creative Home is a private, always-available realm per player: a flat creative
world with its own block store, its own inventory/gear save slot and a `/flat`
command. This document records the design, the alternatives considered, what is
verified, and what still needs a live client check.

## Recommendation: same server, private realm per player

The user asked whether a proxy should redirect players to different "profiles".
It should not. A proxy sits in front of a connection; a Pebble realm switch is a
`join`/`joined` exchange **inside one connection**, so a proxy cannot move a live
session between backends without dropping it anyway. The server already hosts
many realm kinds per player (Hall, Home, dimensions), each with its own edit
store, so a Creative Home is just one more dimension-shaped realm owned by the
player.

| option | pros | cons / what it needs |
|---|---|---|
| (a) same-server private realm (chosen) | no second process, no launcher change; own block store and progress slot; `/flat <player>` visits work; identity/friends stay | the flat terrain still has to be generated (see below); inventory swap needs a reconnect |
| (b) second server instance with its own profile/database and a launcher preset (`--server 127.0.0.1:<port>`) | fully separate state, rules and inventory without any swap code | a second account/profile means a different player id, Home, friends and worlds; needs a launcher preset and a second server process; visiting another player's creative world does not work across instances |
| (c) routing proxy in front of several instances | could host unrelated rule sets behind one address | cannot move an established connection between backends; realm switches happen mid-connection; would need a client relaunch, i.e. it degenerates into (b) |

## Command and wire shape

- `/flat` (wire `.flat`, also accepted through the chat path) with no argument
  enters **your** Creative Home.
- `/flat <player>` visits an online player's Creative Home using the same
  exact-name / unique-prefix lookup as `.visit`.
- The realm is a normal dimension reference:
  `{"kind":"dimension","key":"flat-<player-id>"}`. The key prefix is the owner
  id, so the owner can be recovered from the key.
- The directory entry (`realms` + `dimension_directory`, or `dimension_added`
  on an explicit visit) carries `key`, `title` (`Your Creative Home` for the
  owner, `<name>'s Creative Home` otherwise), a per-player seed derived from
  `sha256("pebble-creative-home:" + id)` and `terrain: 8`.
- `custom` is a known pack shape:
  `{"kind":"void","id":"creative-flat","weight":0,"sky":"#9fc4ff",
  "fog":"#dfe8ff","time":"noon","day_speed":0,"haze":0,"structures":false,
  "trees":{"leaves":false}}`. `kind: void` is the closest native generator (no
  base terrain); `id` selects the flat generator for the clientside mod.
- The entry is listed only to its owner (`SendRealmList` appends it for the
  owner) and to a visitor that explicitly joins it (`dimension_added`).
  `lookup_dimensions`/`about_dimension` expose a Creative Home only to its owner
  or to a session currently inside it.
- Edits live under the realm key `dimension:flat-<id>`, i.e.
  `STATE/realm_flat-<id>/edits.json` in the Python server and the matching
  `dbo.worlds`/`dbo.world_edits` rows in C#. They never touch the normal Home.
- `.realm` reports `Realm: Your Creative Home (flat)` (or
  `<name>'s Creative Home (flat)` when visiting).

## Game mode

Joining a Creative Home forces `creative` through the existing
`set_player_mode` / `SetPlayerMode` path (`game_mode` frame). The previous mode
is remembered (`mode_before_creative` in the player record) and restored on the
first join outside the Creative Home, so leaving by any route returns to the
player's earlier survival/creative/spectator mode. The mode frame is
independent of the inventory swap.

## Inventory and gear: two progress slots + reconnect

There is **no verified server-to-client message that replaces the whole
inventory and worn gear mid-session** (`inventory_corrected` exists in the
binary but was never observed and its payload/effect are unverified; do not use
it). The client requests `get_progress` only at login and ignores mid-session
`progress` frames, so the proven mechanism is a reconnect.

Both servers keep two progress slots per player:

- normal: the existing store (`STATE/progress-<id>.json`; `dbo.player_progress`)
- creative: `STATE/progress-<id>-creative.json`; in C# `dbo.kv_store` key
  `progress:creative:<id>` (the `player_progress.player_id` column is a 32-char
  primary key with an FK to `dbo.players`, so a second row would need a schema
  migration).

The active slot is persisted in the player record (`inventory_slot`), together
with `pending_realm` and `mode_before_creative`. On `hello` the session picks:

- `inventory_slot` -> which slot `get_progress` serves and which slot its
  `save_progress` uploads write to. The session's slot never changes, so an
  in-flight save can never cross slots.
- `pending_realm` -> the destination the reconnect was for. The client's own
  `join` after login (from the saved `location`) is redirected to it once.

Entering or leaving the Creative Home with the wrong slot active:

1. store the new slot + requested realm (and the mode to restore) in the player
   record,
2. print a `command_notice` line (`Joining your Creative Home - reconnecting to
   swap inventory.` / `Leaving your Creative Home - reconnecting to restore
   inventory.`),
3. if a `save_progress` batch is in flight, set `swap_after_save` and close the
   socket only after the batch is acknowledged; otherwise close it immediately.

The socket close is the proven reconnect path: Python sets
`SO_LINGER(1,0)` and closes (`reconnect_client`, next to
`refresh_hub_portal_clients`); C# calls `ClientConnection.AbortWithReset()`
(`LingerOption(true, 0)`), the same reset used by the proxy's `.clone`/`.setslot`.
The client reconnects itself with its cached token (no autologin needed), then
`get_progress` loads the other save. Measured reconnect cost is about 4 s for a
100-page save; the player sees a loading/reconnect pause, and if the reconnect
fails they land on the title screen and must press Play.

First use: the creative slot is empty, so `get_progress` sends the empty
sentinel and the client generates a fresh inventory. The pending join then moves
the player into the Creative Home after the reconnect.

Remaining risks (documented, not solved): changes made since the last periodic
upload are lost when the old socket closes; two clients on one account would
fight over `inventory_slot`; a failed reconnect needs a manual Play click. A
visitor uses **their own** creative slot when visiting another player's world
(recommended: the visitor's gear is theirs, not the owner's).

## The flat generator

Native client facts (2026121602 build, SHA-256 `ddda72d4...`):

- The built-in dimension pack has only `overworld`, `void` and `sky` kinds;
  `sky` forms are `replica`, `grid`, `empty void`, `curved void`.
- No `flat`/`superflat` custom kind or JSON name exists in the binary. The
  `pattern` enum is `Natural`, `Backrooms`, `Arcade`, `Atrium`, `Replica`,
  `Grid`; the terrain record is `pattern solids block_grid biome_cells biomes
  relief noise_cells octaves persistence ridge mountains cave
  cave_roof_patches cave_scale trees structures`.
- A separate internal enum does contain a `FlatTerrain` variant next to
  `Normal Small Online Wide Streamed Village Dungeon Mine` (debug-name run at
  VA `0x142684e18`; its naming match code is around `0x1416323bd`), but nothing
  shows how that variant is selected from the wire, and no lowercase serde name
  for it exists in the binary. It is not reachable through `custom` as far as
  this analysis proves.
- The client's generator dispatch is serde-driven. Binary Ninja defines no
  functions at the relevant match-code addresses and has no xrefs to the string
  data in this stripped build, so a safe hook could not be identified in one
  pass. Hooking the chunk generator without that evidence would be a blind
  patch.

Consequence: the server side ships with `kind: void` (the closest native
generator) and `custom.id: creative-flat`. A clientside flat mod is not included
yet; `mods/clientside/src/flat_world_1207.py` is the intended place for it once
a chunk-generation hook is proven. The intended layers are bedrock at 58,
stone 59-61, dirt 62-63, grass at 64 (block ids 9, 1, 3, 4; everything else
air), matching the Hall's y=64 ground level.

## Verified vs assumed

Verified in this branch:

- Wire tests: directory/privacy, `/flat` and `/flat <player>`, `.realm` text,
  mode switch and restore, separate edit stores, slot routing for
  `save_progress`/`get_progress`, reconnect on enter/leave, pending destination
  wins over the old save location, and deferred reconnect while a save batch is
  in flight (Python `_re/test_creative_home.py`; C# `RunCreativeSlotChecks`).
- The reconnect mechanism itself is the one already used for Hall portal
  rotation and by the proxy for `.clone`/`.setslot`.

Assumed / needs a live check:

- The real client accepts `custom.kind: void` with `id: creative-flat` and
  stays in the realm; the flat terrain will only appear once a clientside
  generator exists.
- The client applies the redirected `join` after the reconnect exactly as in
  the wire test; the `location` inside a real save may also drive it.
- The ~4 s reconnect timing and the title-screen fallback are from captures of
  the proxy path, not measured against this server.
