# Hall POIs on 2801: painting gallery, market stands, money list (leaderboard podium with heads)

Scope: static analysis only (no game launched, no code edited). Project root
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (pebble-re) and the sibling
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`.

## Executive summary (most important finding)

**None of the painted/merchant/podium structures exist in any captured Hall cell set.**
The Hall is a client-hardcoded base template; the official server only sends a small
edit overlay (755 cells on 2026-12-15, all Christmas decorations) plus realm objects
(`signs`, `hung_pictures`, `realm_props`, `player_heads`). There is no block id for a
painting display, market stand or leaderboard podium in `_re/hall_cells.txt`, in
`znw_pb-server/worlds/hub/hall_cells.txt`, or in `hub_template_full.json.gz`. The
`leaderboard` reply feeds a menu (`src/menus/leaderboard.rs`), not a placed-head renderer
we could find; the physical "podium with heads" would have to be built from
`realm_props` / `hung_pictures` / `player_heads` (server data) or from the client's baked
Hall template. Exact baked-template coordinates and the head-renderer were **not**
extracted in this pass (see "Unverified / gaps").

## 1. Captured data and POIs

### 1.1 Deliverable files and what each really is (measured)

| File | Cells | Bounds (x, y, z) | Block ids | What it is |
|---|---:|---|---|---|
| `_re/hall_cells.txt` | 755 (5,389 bytes, 52 extended `0xffde`/`0xffdf`) | x 16..93, y 64..77, z 39..90 | 0,6,10,36,42,76,78,85,87,96,100,102,105,107,119,215,229,237,246,249 | Official Hall **edit overlay** snapshot (2026-12-15, revision 1351 has 758 cells / 5,410 bytes) |
| `znw_pb-server/worlds/hub/hall_cells.txt` | 675,629 | x 0..127, y 48..127, z 0..127 | 0,1,3,4,5,7,53,79,81,102,212 | OUR Hub base (fit "Hub Terraform" Minecraft import, not the official Hall) |
| `znw_pb-server/worlds/hub/hub_template_full.json.gz` | 4,125,193 | x 0..302, y 0..127, z 0..387 | 0,1,3,4,5,7,9,53,79,81,96,102,107,304,316 | Same Hub Terraform import, full extent (`source.kind = minecraft-anvil`, input `Click Again\Hub Terraform`) |
| `_re/state/hall_cells_hub_terraform.txt` | 4,125,193 | x 0..302, y 0..127, z 0..387 | same as above | Base64 form of the full Hub Terraform import |

Encodings: `hall_cells.txt` / server snapshots are base64 of 7-byte little-endian records
`<HHBH` = `x u16, z u16, y u8, state u16`; an extended cell sets bit `0x80` of the y byte
and appends a 2-byte little-endian extra after `state`
(`_re/hub_template.py:33-37`, `docs/protocol/WORLD.md:365-375`). The JSON template uses
`[x, y, z, state]` (verified: first cells `[[0,0,0,576], ...]`; 576 = `9<<6` = Bedrock).

### 1.2 Official Hall overlay, decoded (all 755 cells, complete)

Decoded with a throwaway read-only Python parse of `_re/hall_cells.txt`; names from
`_re/block_names.py` (build 1602 table, ids <= 301 are identical on 2301/2801, see
`docs/src/blocks/BLOCKS.md:74-82`).

| Block id | Name | Count | Bounds (x, y, z) | Data values | Extended |
|---:|---|---:|---|---|---|
| 0 | Air | 157 | 16..92, 64..72, 54..87 | 0 | - |
| 246 | Yellow Neon Light | 128 | 16..90, 64..71, 42..86 | 16 | - |
| 87 | Pine Needles | 112 | 40..50, 67..77, 70..74 | 1 | - |
| 102 | Snow Block | 101 | 41..86, 64..64, 57..74 | 0 | - |
| 96 | Wool | 77 | 86..89, 64..72, 60..68 | 0, 16 | `0xffde`/`0xffdf` |
| 85 | Snow | 66 | 42..86, 65..65, 57..74 | 0, 4, 8, 12 | - |
| 78 | Log | 20 | 42..48, 65..75, 72..72 | 0 | - |
| 100 | Ice | 20 | 50..54, 64..64, 68..72 | 0 | - |
| 119 | Chalkstone | 15 | 89..89, 66..70, 61..67 | 0 | - |
| 215 | Candy Cane Block | 13 | 40..54, 65..65, 58..70 | 0, 12, 14, 15, 32 | - |
| 10 | Torch | 10 | 41..54, 66..66, 58..70 | 0 | - |
| 229 | Present | 9 | 47..84, 65..65, 57..70 | 0, 9, 16, 18, 21, 25, 26, 31, 56 | - |
| 249 | Bouncy Jelly | 9 | 90..92, 65..65, 63..65 | 0 | - |
| 107 | Polished Stone | 5 | 63..74, 64..64, 63..90 | 0 | - |
| 105 | Stone Bricks | 3 | 16..45, 64..67, 55..73 | 0 | - |
| 6 | Oak Planks | 3 | 41..41, 65..65, 60..62 | 12, 14, 15 | - |
| 237 | Gravestone | 3 | 55..93, 65..72, 39..65 | 9, 13, 16 | - |
| 76 | Magnetic Crystal | 2 | 44..45, 65..65, 58..58 | 24, 28 | - |
| 36 | Campfire | 1 | 54, 65, 72 | 0 | - |
| 42 | Anvil | 1 | 58, 65, 59 | 33 | - |

**Painting display blocks / walls, market/merchant stands, leaderboard podium/head
stands: 0 cells** in this overlay (no id matches any such block; `_re/block_names.py`
has no "painting", "stand", "podium" or "leaderboard" block). The overlay is a Christmas
decoration pass: a snow floor (y=64/65) with snow/pine-needle tree, neon lights, presents,
candy canes, jelly, a campfire, an anvil and gravestones, with 157 air cells cutting holes.

### 1.3 Hall POIs known from the client's hardcoded base (measured from docs/constants)

| POI | Coordinates | Evidence |
|---|---|---|
| Hall spawn (server default) | `(70.7053, 65, 64.4698)`, facing `HubFacingYaw` = `+pi/2` | `znw_pb-server/worlds/hub/README.md:214-218` |
| Hall fallback spawn used by the Python client | `(50.5, 65.0, 64.5)` | `client/terrain.py:23`, `client/README.md` |
| Home portal stand | block `(64,65,64)`, feet volume x 64..65, y 65..66, z 64..65 | `docs/protocol/PROTOCOL.md:1277-1283` |
| PvP/arena arch | pillars `(64,65..67,57)` and `(64,65..67,59)`, beam `y=68`, 3-block stripe west face `x=63` (states 520-522) | `znw_pb-server/worlds/hub/README.md:199-212` |
| Creative arch | pillars `(64,65..67,69)` and `(64,65..67,71)`, same beam/stripe/emblem | same |
| Prior PvP arch trigger box | x 64..64, y 65..67, z 57..59 | same, `:203-207` |
| Hall base floor | y = 64 (player stands at y = 65) | `client/terrain.py:17-23`, `client/README.md` |
| Hall base builder in 2001 | `0x140DDD020-0x140DDD9FB` (`0x9DB`, parent `0x140DD6900`) | `docs/builds/2001/world-dimensions.md:186-187` |

The 2301 builder address is not mapped here (the 2001->2301 drift table in
`docs/builds/2301/offsets.md` does not list it). `docs/src/world/WORLD.md:296-301`:
"the Hall is not a `DimensionInfo`/`Dim` entry ... Its floor, arches, podium and static
portals are hardcoded in the client (see section 5), and the server only supplies an edit
overlay plus `realm_props` and `clock`/`blocks_changed` frames."

### 1.4 Signs, hung pictures, realm props, heads (server-owned objects)

The only Hall objects the official server can vary (besides the edit overlay) are realm
objects. Captured shapes (`docs/protocol/PROTOCOL.md:1682-1718`, `:890-927`):

- `signs` S>C `{realm, revision, entries:[{position, revision, sign:{facing, mount,
  elevation, front, back, front_size, front_bold}}], next}`. Our server pushes signs in
  Hall on join; e.g. `znw_pb-server/runtime/logs/server-20261223-234243-231.log`:
  `23:42:49.605 S>C 300: {"type":"signs","realm":{"kind":"hall"},"revision":603,"entries":[{"position":[64,65,52],"revision":3,"sign":{"facing":8,"mount":0,"elevation":0,"front":["Random"," ","Worlds",""],"back":["","","",""],"front_size":"huge","front_bold":true}}, ...]`
  (this is OUR Hall's sign, not official data).
- `hung_pictures` S>C `{realm, revision, entries, next}` (painting gallery frames; client
  request `get_hung_pictures {realm, after}`).
- `realm_props` S>C `{realm, entries:[{position, prop}], next}` (item stands, bags,
  furnaces, ...; `docs/protocol/PROTOCOL.md:1693-1695`). The proxy docs mention upstream
  Hall `realm_props` "(statues, trees, stands)" (`docs/server/PROXY.md:446-447`).
- `player_heads` S>C `{realm, heads, next}`; a head is `{position, owner, yaw, height, seal}`
  (placed, not leaderboard rows).

Our server has never captured non-empty official `realm_props`/`hung_pictures`/`player_heads`:
every logged reply is `entries:[]` / `heads:[]` (scanned all `znw_pb-server/runtime/logs/server-*.log`).
The one non-empty Hall object store we have is our own `signs` above.

## 2. Client trigger and rendering logic (2300/2301 and 2801)

### 2.1 Where the four requests live in 2301 (measured)

`python -m _re.xrefs_rip <2301 exe> 0x142e52665 0x142e525a8 0x142e52780 0x142e52a8a`
finds each literal used by one function, `0x14152AD30` (the `ClientMessage` serializer):

| Literal | VA | Used at |
|---|---:|---|
| `get_market` | `0x142e52665` | `0x14152ae84` arm 12 -> helper `0x141565d80` (`lea rdx,[rip+0x19277bb]`) |
| `get_paintings` | `0x142e525a8` | `0x14152a...` arm 5 (2487?) - serializer arm, same function (`lea rdx,[rip+0x1923880]`) |
| `get_signs` | `0x142e52780` | same function (`lea rdx,[rip+0x19269f2]`) |
| `leaderboard` | `0x142e52a8a` | same function, arm 77 at `0x14152F41E` (`lea rdx,[rip+0x1923646]`), also referenced by an `.rdata` ptr64 |

Cross-check from the 2801 protocol doc (identical 2301 facts):
`docs/builds/2801/protocol.md:338-339`:
- `leaderboard` 2301 arm 77 `0x14152F41E`: writes tag `0x142E52A8A 'leaderboard'` then
  `call 0x141567F40` at `0x14152F461`; `0x141567F40` writes literal `'standing'`
  (`0x142E522B4`, len 8, `mov r9d,8` at `0x141567F84`) and an object of two u32
  (`mov edx,[rsi+8]`, `mov r8d,[rsi+0xc]` at `0x14152F457-0x14152F45E`).
  2801 arm 97 `0x141EE0608` writes only `"type":"leaderboard"` (`lea r9` `0x141EE0637 ->
  0x1437378DA`) and returns - no `standing`.
- `get_market` 2301 arm 12 calls `0x141565D80`; the helper writes literal `gallery`
  (`0x142E5266F`, len 7: `lea r8,[rip+0x18ec8ac]` at `0x141565DBC`, `mov r9d,7` at
  `0x141565DC3`) before the value. 2801 arm 12 (`0x141EE177D`) writes `gallery` directly
  (`0x141EE17D0`). So `get_market` is unchanged 2301 -> 2801.

### 2.2 Trigger conditions observed on the wire (measured from logs)

The 2301 client serializes JSON like the 1207/2801 ones, so the captured triggers transfer:

- **`leaderboard`**: sent periodically while in the Hall, about every **10 s**.
  Official-server capture `_re/captures/server-20261217-011530-172033.log`
  (`01:25:11.199 C>S 62: {"type":"leaderboard","standing":{"worth":0,"worlds":3}}`,
  then `01:25:23.015`, `01:25:33.534`, `01:25:43.809`), and our server's 2301 log
  `znw_pb-server/runtime/logs/server-20261226-212113-966.log`: requests at
  `00:24:23.910`, `00:24:33.996`, `00:24:43.974`, `00:24:54.164`, `00:25:04.179`,
  `00:25:14.233`, ... (~10.0 s). In the official capture the first request came when the
  Hall lobby was entered; the 2301 request carries `standing` (its own worth/worlds).
  No distance-to-point condition was observed: it is a realm-wide periodic poll in
  `{"kind":"hall"}`.
- **`get_paintings`**: sent in any realm on a timer, about every **25 s**, and at
  session start. Official capture `_re/captures/server-20261217-011530-172033.log`:
  `01:15:31.242 C>S 25: {"type":"get_paintings"}` and `01:15:56.873`,
  `01:16:22.331`, `01:16:47.879`, `01:17:13.344`, `01:17:38.507` ... (two clients
  interleaved, per client ~25.6 s). Our 2301 server log has the same frame at
  `21:30:57.630`, `21:35:08.570` in a Home, so it is not Hall-gated.
- **`get_market`**: sent when the market/gallery UI is opened, and re-sent while it is
  open; payload `{"type":"get_market","gallery":null}` (no gallery selected) or a gallery
  id. Our 2301 server log `server-20261226-212113-966.log` shows
  `21:30:58.758 C>S 36: {"type":"get_market","gallery":null}` right after a `join home`,
  then repeated (1,556 occurrences in the session). It is a UI request, not proximity
  triggered.
- **`get_signs` / `get_realm_props` / `get_ground_items` / `get_hung_pictures`**: sent on
  realm join. Our server log `server-20261223-234243-231.log`:
  `23:42:49.597 C>S 57: {"type":"get_signs","realm":{"kind":"hall"},"after":null}` then
  `23:42:50.203 get_ground_items`, `23:42:50.209 get_realm_props`. `get_hung_pictures`
  appears for the first time in the 2026-12-31 (2801) logs, e.g.
  `server-20261231-062822-683.log`: `08:13:28.969 C>S 65: {"type":"get_hung_pictures","realm":{"kind":"hall"},"after":null}`;
  earlier builds got the server push `hung_pictures` instead. (The 1602 client's
  Hall sign gate is documented at `docs/protocol/PROTOCOL.md:910-927`; on 2301 the
  client does send `get_signs` in the Hall, per our server logs.)

### 2.3 The `leaderboard` reply shape and what renders it (measured)

- 2301 request: `{"type":"leaderboard","standing":{"worth":<u32>,"worlds":<u32>}}`.
- 2301 reply: `{"type":"leaderboard","rows":[{"id":"<32-hex>","name":"...","online":true|false,"standing":{"worth":<u32>,"worlds":<u32>},"look":<u32>}]}`
  (example: `_re/captures/server-20261217-011530-172033.log`, `01:25:11.205 S>C 259:
  {"type":"leaderboard","rows":[{"id":"a4baae40d69a21f45fbd2ae9262bc2c9","name":"test","online":true,"standing":{"worth":0,"worlds":3},"look":0},{"id":"d493bb4d02501f2e9a3a21108e6cc971","name":"test2","online":false,"standing":{"worth":0,"worlds":1},"look":0}]}`).
- 2301 serde metadata (`_re/rust_source_map_2301.json` + binary strings): `LeaderboardRow`
  has 5 elements `id,name,online,standing,look`; `Standing` has 2 elements `worth,worlds`
  (`0x14272c730 "worthworldsstruct Standing with 2 elements"`,
  `0x14272c770 "onlinestandingstruct LeaderboardRow with 5 elements"`). The 2301 reply
  has 1 element (`0x14272f420 "struct variant ServerMessage::Leaderboard with 1 element"`).
- The UI consumer is the menu function `src_menus_leaderboard_rs_312` at `0x140175d80`
  (`0x140175d80..0x14017a729`, the only source-mapped function from
  `src/menus/leaderboard.rs`). UI strings in the binary: `"Leaderboard"` (`0x14279afe7`),
  `"No scores yet"` (`0x1426f74e8`), `"Coins  {money}     Worlds  {worlds}"`
  (`0x1426f74e8`), `"This server keeps no leaderboard yet"` (`0x14276a719`),
  `"/leaderboard  · /list"` (`0x14276de51`).
- **No evidence was found that `leaderboard` rows are rendered as physical heads on
  stands.** The binary contains a separate player-head feature
  (`src/multiplayer/player_heads.rs`, function `0x140475690`) and the protocol's
  `player_heads` frame (`{realm, heads:[{position, owner, yaw, height, seal}], next}`),
  which is the mechanism for physical heads. The `look` field is an appearance/hash of a
  player's head, also used by chat portraits (`docs/protocol/PROTOCOL.md:744-752`).
  The exact head placement/rotation/top-N limit for any leaderboard podium is
  **unverified** (see gaps).

### 2.4 Market and gallery frames (measured)

- `get_market` C>S `{realm?, gallery}`; `market_board` S>C (tag 16, 32-bit field count
  16 in 2801 per `docs/builds/2801/protocol.md:275`). Serde metadata in 2301:
  `Board with 9 elements` (`gallery, sales, now, lots, orders, offers, receipts, history, shop`,
  `0x14272cfc0`) and `Gallery with 3 elements` (`page, more, rows`, `0x14272d020`).
- The market UI is `src_menus_market_rs_405` at `0x1404a28c0` (`0x1404a28c0..0x1404a7de7`);
  the player market is `src/multiplayer/player_market.rs` (`0x1416167b0`, `0x141642820`).
- Painting sharing: `get_paintings` C>S `{}`; answers are one `painting_shared` per
  painting plus `recent_paintings {"ids":[...]}` (last 9 ids), e.g. our server
  `21:30:57.678 S>C ... {"type":"painting_shared","painting":{"id":[...],"author":"Zt878510","draft":{"dimensions":[1,1],"palette":[1,2,3],"title":"test painting"}}}`.
  The vendor gallery frames displayed in a world are `hung_pictures` entries, not
  `painting_shared` rows.

## 3. What a server must answer to drive each feature

| Feature | Client request | Server reply (minimal) | 2301 | 2801 |
|---|---|---|---|---|
| Money list / ladder | `{"type":"leaderboard","standing":{"worth":N,"worlds":N}}` (2301) / `{"type":"leaderboard"}` (2801) | `{"type":"leaderboard","rows":[{"id":"<32hex>","name":"...","online":true,"standing":{"worth":N,"worlds":N},"look":N}]}` + `"places":[a,b]` on 2801 | rows only | rows + `places` (two u32) |
| Market / gallery UI | `{"type":"get_market","gallery":null}` (or gallery id) | `market_board` frame (Board: gallery, sales, now, lots, orders, offers, receipts, history, shop; Gallery: page, more, rows) | yes | yes (same) |
| Painting gallery content | `get_paintings` (timer) | N x `painting_shared {painting:{id,author,draft}}` + `recent_paintings {ids:[...]}` (server sends top 9 ids) | yes | yes |
| Hung paintings in the world | `get_hung_pictures {realm, after}` | `hung_pictures {realm, revision, entries, next}` | server push / request | request seen in Hall on join |
| Signs | `get_signs {realm, after}` | `signs {realm, revision, entries:[{position, revision, sign:{facing, mount, elevation, front, back, front_size, front_bold}}], next}` | yes | yes |
| Realm props (stands) | `get_realm_props {realm, after}` | `realm_props {realm, entries:[{position, prop}], next}` | yes | yes |
| Placed heads | `get_player_heads {realm, after}` | `player_heads {realm, heads:[{position, owner, yaw, height, seal}], next}` | yes | yes |

Server implementation to extend: `znw_pb-server/src/ZnwPbServer.Core/Server/GameServer.Features.cs`
- `HandleLeaderboard` (`:1385-1426`): reads `standing` (`:1389-1397`), loads rows
  ordered by worth, and builds the frame at `:1416-1418`:
  `var frame = Json.Obj(("type", "leaderboard"), ("rows", new JsonArray(rows)));`
  `if (LeaderboardHasPlaces(state)) frame["places"] = new JsonArray { JsonValue.Create(0u), JsonValue.Create(0u) };`
  with `LeaderboardHasPlaces(state) => state.Build >= Build2801` (`:1383`).
  Comments there confirm the 2801 deserializer is `0x140d9e650..0x140d9f5c8`, FIELDS
  `0x14373d270` (`rows`, `places`), "a JSON sequence of exactly two u32 values" (`:1409-1411`).
- `get_hung_pictures` currently answers empty (`GameServer.Handle.cs:290-291`):
  `Send(state, Json.Obj(("type", "hung_pictures"), ("realm", realm.ToJson()), ("revision", 0), ("entries", new JsonArray()), ("next", null)));`
- `HandleGetPaintings` (`GameServer.Features.cs:1324-1334`) sends every stored painting as
  `painting_shared` and the first 9 ids as `recent_paintings`.

## 4. 2801 differences (statically visible)

- `ServerMessage::Leaderboard` gains a second field `places`: 2301 metadata
  `0x14272F420` / 1 element, FIELDS `0x142E577C0` = `'rows'`; 2801 metadata `0x142F0481E` /
  2 elements, FIELDS `0x14373D270` -> ptr `0x14373D260` len 4 `'rows'`, ptr `0x14373D264`
  len 6 `'places'` (`docs/builds/2801/protocol.md:265`, `:565-573`). `places` type is
  two u32 per the server's 2801 comment and test
  (`znw_pb-server/tests/ZnwPbServer.Tests/Program.cs:2229-2231`,
  `"2801 leaderboard carries places as two zero numbers"`); what the two numbers mean
  is unverified.
- 2801 `ClientMessage::leaderboard` no longer sends `standing`: 2301 arm 77 at
  `0x14152F41E` wrote `standing` via `0x141567F40`; 2801 arm 97 at `0x141EE0608` writes
  only `"type":"leaderboard"` (`docs/builds/2801/protocol.md:338-339`). So a 2801
  server cannot rely on the client-reported `standing` for leaderboard rows; it must
  derive worth/worlds from saved progress.
- 2801 client sends `get_hung_pictures` for the Hall on join (2026-12-31 logs) where
  2301 did not; `get_market` (`gallery`), `get_paintings`, `get_signs`,
  `get_realm_props` are unchanged (`docs/builds/2801/protocol.md:357-365`).
- Block registry: 333 records in both 2301 and 2801, identical order/tokens; only
  display rename `steam_battery` "Steam Tank" -> "Tank"; new lookup id 756
  (`docs/src/blocks/BLOCKS.md:58-73`, `:153-159`). No block used by the Hall or Hub
  changed.
- No moved constants for the Hall POIs could be checked, because the baked-template
  builder has not been located in 2301/2801 (see gaps).

## 5. Recommended build plan for OUR Hub

Separating **measured facts** (F) from **inference** (I):

1. (F) Hall geometry is client-baked; the base Hall elements (floor y=64, arches at
   x=64 z=57..59 / z=69..71, Home portal stand at (64,65,64), spawn around
   (70.7053,65,64.4698) per `znw_pb-server` README) appear in every Hall regardless of
   server cells. Our Hub overlay `znw_pb-server/worlds/hub/hall_cells.txt` replaces the
   0..127 x 48..127 z range with our imported map, and the PvP arena occupies
   x 0..30, z 97..127 (floor y 64).
2. (F) No captured cell set contains a gallery, market or podium block. So rebuilding them
   inside OUR Hub means either:
   - **Blocks** (recommended for exactness): build them in the our Hub base map
     (edit `worlds/hub/hall_cells.txt` via the existing pipeline / template), using
     ordinary states the 2301 client accepts (avoid ids 9, 44, 103, 164, 230, 237, 250,
     254 and >=256; `worlds/hub/README.md:124-135`); or add air cells to carve and then
     place blocks. Then serve the map as the Hall base snapshot.
   - **Server objects** for dynamic content: `hung_pictures` for the painting gallery
     frames (position + painting reference), `realm_props` for item-stand props (for
     heads/merchandise), `signs` for labels, and `player_heads` for static heads. Our
     server currently sends empty hung_pictures/player_heads and has no Hall realm_props.
3. (I) For the **money list podium**, do not rely on the client drawing `leaderboard` rows
   as physical heads: the static evidence points to `leaderboard` being a menu feed only
   (`src/menus/leaderboard.rs`, `0x140175d80`). A reliable rebuild is a server-side
   podium: on each `leaderboard` request (every 10 s in Hall), compute the top N rows
   (N to be chosen; the client's own UI is capped by the screen, not by a known physical
   limit) and update `realm_props`/`player_heads`/`hung_pictures` at fixed podium
   coordinates, then send `realm_prop_changed` / `player_head_placed` (or let the client
   re-fetch on join). This needs the prop payload shape for a head stand (not yet
   captured; see gaps).
4. (F) Minimal frames the server must handle for the official features:
   - `leaderboard`: reply with `rows` (and `places:[0,0]` for 2801), no extra fields for
     2301 (2301 rejects unknown fields, see tests/Program.cs:2196 comment).
   - `get_market`: reply `market_board` (Board 9 fields, Gallery 3 fields) or at least
     an empty board; otherwise the market UI has no data
     (`docs/builds/2801/protocol.md`; `.opencode-findings/2001/vanilla-vs-server.md:56`).
   - `get_paintings`: reply with `painting_shared` frames and `recent_paintings` (top 9).
   - `get_hung_pictures` / `get_signs` / `get_realm_props` / `get_player_heads` on join:
     send the realm's entries (empty is accepted).
5. (F) Keep the existing `steps` proven by tests: `znw_pb-server` already gates `places`
   to build >= 2801 (`GameServer.Features.cs:1383`, test
   `2301 leaderboard frame has no places key`). Run the server tests after adding any
   Hall object store.

## Unverified / gaps (next steps)

- The 2301/2801 baked Hall template builder VA and its block/coordinate constants (the
  2001 builder is `0x140DDD020-0x140DDD9FB`): not located in this pass, so the vendor's
  physical gallery / market stand / podium block layout is not extracted. Next: run
  `_re/offset_drift.py` or pattern-match the 2001 builder into 2301, decompile it with
  Zword (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe`
  with `--store C:\Users\User\AppData\Local\Temp\opencode\zword\2301-pois`), and read the
  hardcoded cell writes.
- Whether the client renders `leaderboard` rows as physical heads, and the stand
  positions / rotation / top-N limit: **not found** in static evidence. The reply is
  consumed by `src/menus/leaderboard.rs` (`0x140175d80`); physical heads use the separate
  `player_heads` protocol (`src/multiplayer/player_heads.rs`, `0x140475690`). A runtime
  check (or decompiling the leaderboard reply consumer in the message dispatcher) is
  needed to close this question.
- Official Hall `realm_props` / `hung_pictures` / `player_heads` contents were never
  captured (all our logs show empty lists); the vendor's actual market stands and gallery
  entries on the live official server are therefore unknown.
- `places` semantics: server sends `[0,0]` for 2801; the meaning of the two u32 is not
  documented.
