# FORMATS.md - Pebble 1602/2001 data formats

Decoded on build **2026121602** (`Pebble.exe` SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`, image base
`0x140000000`) from real captured saves and from the static evidence named per
section, and re-derived against build **2026122001** (`Pebble.exe` SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`, 54,460,928
bytes) where a section says so. This document records **structure** - field
names, types and encodings. Real player save contents are not reproduced here.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (same SHA-256 prefix) changes these element counts:
**`Snapshot` 23 -> 24** (`home_seed` inserted before `chest_commit`),
**`PlayerSave` 39 -> 43** (`balloon_posts`, `carvings`, `fence_lines`, `leads`),
while `Inventory` (22), `Dim` (27) and `Location` (4) are unchanged. The
decoder is schema-agnostic and needs no code change. PBW1 is unchanged as far as
strings show (`Dim` still 27) but no 2001 world file was produced, so this is
**unverified at the sample level**. Details:
[`docs/builds/2001/protocol-formats-saves.md`](../builds/2001/protocol-formats-saves.md).

Tools added with this document:

```powershell
python _re\decode_progress.py <pages.json | blob.gz | blob.b64> [-o out.json] [--raw] [--summary]
python _re\decode_progress.py <save.json> --encode [--page-bytes 7500]
python _re\decode_pbw.py <world.bin.gz | raw.pbw> [--json] [--chunk X Y Z [--layer L]]
python -m _re.test_decode_formats
```

---

## 1. Player progress / save

### 1.1 Wire envelope

`get_progress` is answered by `progress` frames and `save_progress` is
acknowledged by `progress_saved`. Each page is one JSON frame (internally
tagged, tag `type`):

```json
{"type": "progress", "index": 0, "total": 5, "data": "H4sIAAAAAAAE..."}
```

- `index` is 0-based; pages of one save share the same `total`.
- `data` is base64 (standard alphabet) of a **slice of one gzip stream**.
- The client's save file is a .NET `GZipStream` member (`1f 8b 08 ...`), so
  `H4sI` is simply base64 of the gzip magic + a zero mtime header.
- Page sizes observed in the stored `test` save: four pages of exactly
  **7500 compressed bytes** (10000 base64 chars) and a final page of 7315
  bytes (9756 chars). A page is **not** an independent gzip member - only the
  concatenation in `index` order decompresses (checked in
  `_re/test_decode_formats.py`).
- The server keeps one page list per player (`dbo.player_progress.pages_json`
  in the C# server, `STATE/progress-<player id>.json` in the Python one) and a
  second `creative` slot in `kv_store` (`progress:creative:<id>`). Progress is
  applied by the client only at login.

Decode pipeline (implemented in `_re/decode_progress.py`):

```
pages (JSON array | frame | JSONL | base64 text | raw gzip)
  -> sort by index
  -> base64-decode each data
  -> concatenate
  -> gunzip (all members; trailing non-gzip bytes reported)
  -> UTF-8
  -> parse one or more concatenated JSON documents
```

Multi-member gzip and concatenated JSON documents are accepted defensively;
all real saves seen so far are a single member with a single JSON object.

### 1.2 Top-level schema

The payload is the client's save object. The .rdata pool adjacent to
`struct Snapshot with 23 elements` (VA `0x142656C40` region) contains the field
names `location wands graves portal_origins stand_portals world_objects heads
kofi_reward_received kofi_trophy_received shop_received grave_returned
tier_capes_received home_time chest_commit`, which identifies the type as
`Snapshot` (serde field pools concatenate neighbouring structs, so the exact
cardinality is not proven from strings alone). The authoritative field set is
what real saves contain:

| field | type | notes |
|---|---|---|
| `location` | object | see 1.3 |
| `inventory` | object | see 1.4 |
| `arrows_in_play` | int | |
| `book` | object | dimension book, see 1.5 |
| `arts` | object | `{list: {<id>: Art}, next}` - `list` is a JSON **map**, not an array |
| `wands` | object | `{list: [...], next_wand, serial}` |
| `bound_returns` | object | `{waiting, parked}` |
| `graves` | array | grave records (`realm`, `position`, `state`, `box`, ...) |
| `health`, `mana` | number | base 20 / 10 |
| `bonus_health`, `bonus_mana` | int | |
| `soul_crystals` | int | |
| `portal_origins` | array | `PortalOrigin` records (3 elements: `realm`, `door`, `dim`-key style pairs) |
| `stand_portals` | array | `[[realm, [{id, stands[[x,y,z]], axis, color, dest, hue, name, book, came, bare, closing, shut, Far, Link, stand}]]]` |
| `world_objects` | array | `[realm, WorldObjects]`; `WorldObjects` is a 5-element serde struct (`stores`, `locks`, `props`, ...) |
| `heads` | object | `{items, homes[, display_edit]}` - `DisplayEdit` has 5 elements |
| `auction` | object | `{pending, seen}` (`AuctionSave`, 5 elements) |
| `kofi_reward_received`, `kofi_trophy_received` | bool | |
| `shop_received`, `grave_returned`, `tier_capes_received` | array | |
| `home_time` | float | seconds spent in home |
| `ground_commit`, `chest_live` | int / object | newer saves only: `chest_live` is `{game, done}` |
| `chest_commit` | int | field name in the struct pool; older saves omit it |
| `home_seed` | int (u64) | **build 2001 only**: inserted before `chest_commit` (`struct Snapshot with 24 elements`, VA `0x142DEDE3C`); the Home seed is now also inside the client's progress |

Fields are optional across builds (serde defaults): older stored saves have 24
top-level keys and include `auction`; a newer dev-database save has 26 and adds
`ground_commit` and `chest_live`. A build-2001 save has 27: the same 26 plus
`home_seed` (see `docs/protocol/PROTOCOL.md` section "Build 2001").

### 1.3 `location`

| field | type | notes |
|---|---|---|
| `realm` | object | `{kind: "home"|"hall"|"dimension", owner?: <player id>, key?: <dim key>}` |
| `feet` | [float, float, float] | x, y, z |
| `yaw` | float | radians; the server wraps it modulo 2π on relay |
| `pitch` | float | radians |

### 1.4 `inventory`

The serde field pool at VA `0x142684218` reads
`Inventory gear_claims main backpack quiver armor ring shield cape lantern cart pouch coins production campfire_pork wallet sel checkpoint_overflow door_keys containers next_id chests bottles`
next to `struct Inventory with 22 elements` (VA `0x1426566E9` region).

| field | type | notes |
|---|---|---|
| `main` | array of stack | hotbar + main grid (36 slots in the observed save) |
| `backpack`, `quiver`, `ring`, `shield`, `cape`, `lantern`, `cart`, `pouch` | stack | single-slot equipment |
| `armor` | array(4) of stack | helmet, chest, legs, boots |
| `coins` | int | |
| `production` | `{crafts: {...}, purchases: {...}}` | maps |
| `campfire_pork` | int | |
| `wallet` | `{ground, stacks, spent, cursor}` | `Wallet` (4 elements) |
| `sel` | int | selected hotbar slot |
| `containers` | `{ "<slot>": [50 stacks] }` | chest/container contents keyed by numeric slot as a string |
| `next_id` | int | next unique stack instance id |
| `chests` | array | live chest records |
| `bottles` | map | |
| `door_keys`, `gear_claims`, `checkpoint_overflow` | optional | named in the field pool, absent from older saves |

**Item stack record** (`Stack`): `{"id": <item id>, "n": <count>, "data": <u16 metadata>}`.
Every stack found in five real saves (main, armor, containers, equipment) has
exactly these three keys. Ground-item stacks can add `carried`, `held`, `max`
etc., but those are protocol objects, not inventory records. There are no
cosmetic fields in the inventory stack; appearance lives in `look` (section 3.1)
and cosmetics in `tier_capes_received` / cape records.

### 1.5 `book` and dimension records

`book` fields seen: `list`, `came`, `return_doors`, `bed`, `lost`, `explored`,
`book_destinations`, `elapsed_ticks`, `visited`, `trim_rewards`, `pencil_quest`,
`greeter`, `achievements`, `primitive_surface`, `field_atlas`.

Build 2001 has `struct Book with 21 elements` (1602: 20, VA `0x142DEECF0`):
`dungeon_maps` is added and `visited` is gone. Anything that assumes the 1602
positional field order must be updated - keyed access by field name is
unaffected (`dungeon_maps` and `visited` are different keys, not a rename).

- `book.list` is an array of up to 64 dimension records (`Dim`).
- `book.came` and `book.return_doors` are maps; `book.bed` is `null` or a bed record.
- `book.lost` = `{list, copied, next, shelves}`.
- `book.book_destinations` = map `"<slot id>": "<destination key>"`.
- `pencil_quest` / `greeter` are enum names stored as strings (e.g. `Waiting`, `Unmet`).
- `book.achievements` = `{done: [names]}`.

**`Dim` record** (serde `struct Dim with 27 elements`, VA `0x142655BC0` region):

| field | type | notes |
|---|---|---|
| `key` | string | `book-<16 hex>` |
| `name` | string | display name |
| `seed` | int (u64) | terrain seed |
| `kind` | string | `overworld`, `void`, `sky`, ... (dimension pack `kind`) |
| `gravity`, `day`, `hour` | float | |
| `sky`, `fog` | [float, float, float] or color | |
| `poison`, `ocean`, `haunted` | bool | |
| `lands` | [int, int, int] | |
| `form`, `extras`, `ores`, `mix`, `mobs`, `beds`, `haze`, `weather`, `flavour`, `sets` | int | |
| `recipe` | object | `Recipe` (20 elements: liminal, palette, atmosphere, surface, ...) |
| `custom` | object or absent | dimension-pack entry (`id`, `kind`, `sky`, `fog`, `time`, `place`, ...) |
| `terrain_version` | int | **versioned**: 8 in Dec-13 saves, 33 in a newer save |
| `original_version` | int or absent | present in the 27-element schema |

`terrain_version` selects the block-state migration (`sub_1412c28c0` in the
PBW1 loader takes it as its second argument). The C# `dbo.worlds.terrain`
column stores the same number (observed 8 and 33).

### 1.6 `home_layout` - where it actually lives

`home_layout` is **not** part of the progress `Snapshot`. It is a field of the
offline **`PlayerSave`** record (`struct PlayerSave with 39 elements`):

- Field-name pool at VA `0x1426836E8`:
  `... PlayerSave store_upgraded labrev blocks_rev pos yaw pitch health mana flying creative time spawn seed terrain_version home_layout inventory bound_returns persistent_drops carts shell_boats mobs mob_kits frogs snowmen frog_rooms snowman_rooms traders last_played terrain looping lands spectator props arts bonus_health bonus_mana dim weather`
  (second pool at `0x142655E11`: `... home_layout inventory bound_returns ... struct PlayerSave with 39 elements`).
- `home_layout` literal VA `0x142684F9B`, referenced by `lea` at
  `0x141632F4E` and `0x14163AF7F`; the deserializer tags it field 15 at
  `0x14163778C`.
- Build 2001: `struct PlayerSave with 43 elements` (VA `0x142DECE5C`, also
  `0x142E1F2F0`). Four fields are new: `balloon_posts`, `carvings`,
  `fence_lines`, `leads` (found as referenced literals in the 2001 field pool
  `0x142720629`, 39 + 4 = 43). The other 39 fields keep their names; a reader
  keyed by field name is unaffected, a positional reader must handle 43.
- The adjacent variant-name pool at `0x142684E18` reads
  `NormalSmallOnlineWideStreamedVillageDungeonMineFlatTerrain`; the dispatcher
  at `0x1416323A0` (jump table `[rip+0x1046EB0]` = `0x142679260`) resolves its
  entries to `Normal` (len 6, `0x1416323BD`), `Small` (5), `OnlineWide` (10),
  `Streamed` (8), `Flat` (4, data variant), `Village` (7), `Dungeon` (7),
  `Mine` (4) and `Terrain` (7, data variant). That is a neighbouring enum's
  partition - the pool is shared, and the dispatcher is in the same generated
  code region as the `home_layout` visitor but is not proven to be its parser.
  So the representation of `HomeLayout` (enum vs string vs integer) and its
  exact variants are **not established** from strings alone; the serde-tag
  accessor at `0x14163778C` only proves the field index is 15.

**The stored value for `test` does not exist in any available data.** Checked
(read-only):

| source | `home_layout` present? |
|---|---|
| progress saves (`Snapshot`) - Python state and dev DB, `test` = `a4baae40d69a21f45fbd2ae9262bc2c9` | no |
| `dbo.players.player_json` for `test` | no - only `home_seed` (u64) and `mode` are stored |
| `dbo.worlds` columns | no layout column (`realm_key, kind, owner, dimension_key, seed, terrain, revision, chest_revision`) |
| Python `STATE/player-<id>.json` | no - `{"home_seed": ...}` only |
| all JSON under `_re/local-profile` | no occurrence of `home_layout` |
| offline world saves (`worlds/<name>/player.json`) | none exist on this machine |

So the only honest statement is: `home_layout` is a field (serde tag 15) of the
offline `PlayerSave`, most likely an enum; its runtime value for the `test`
account was never written to any data source available here. The network `joined.home_size` enum
(`legacy`, `wide`, `streamed`; variant table `0x14237EC70`) is a *different*
enum and must not be conflated with it (see `docs/src/world/WORLD_SIZE.md`).

### 1.7 Versioning summary

- No explicit top-level save version field. Compatibility comes from serde
  defaults/options.
- `Dim.terrain_version` (8 -> 33) is the main versioned value; the PBW1 loader
  migrates block states through it.
- `Dim.original_version` exists in the 27-element schema.
- `Inventory` gained fields over builds (`door_keys`, `gear_claims`,
  `checkpoint_overflow`).
- Field presence in the top-level save changed (`auction` -> `ground_commit`,
  `chest_live`).
- Build 2001 (2026122001): `Snapshot` 23 -> 24 (`home_seed`), `PlayerSave`
  39 -> 43 (`balloon_posts carvings fence_lines leads`), `Book` 20 -> 21
  (`dungeon_maps` in, `visited` out), `Dim`/`Inventory`/`Location` unchanged,
  `settings.json` gained `connected_textures texture_overlays pixel_actors
  controller`. `Dim.terrain_version` for NEW worlds defaults to 39 (`0x27`)
  instead of 33 (`0x21`). The wire envelope and every field name above are
  otherwise unchanged, and the servers store progress pages opaquely, so both
  builds' saves round-trip.

---

## 2. PBW1 world files

`world.bin.gz` in an offline world save directory is **gzip-compressed PBW1**
block data. The format below comes from the 1207 loader `sub_1412c15e0` and
writer `sub_1412c2ac0` (see `docs/src/world/WORLD.md` section 9); the 1602 runtime world
keeps its chunk-grid width at `World+0x1724` (constructor `0x1416FBB50`, see
`docs/src/world/WORLD_SIZE.md`). No PBW1 sample exists on this machine at the time of
writing, so the integration test is skip-if-missing and every field below is
code-derived, not sample-derived.

### 2.1 Header

| offset | size | field |
|---|---|---|
| 0 | 4 | magic `PBW1` (LE dword `0x31574250`) |
| 4 | 4 | `S` = horizontal world size in 16-block chunks, loader accepts 1..256 |

World is `S*16` blocks wide and deep, always **8 vertical chunks** (128 blocks).
No version, seed or terrain field is stored.

### 2.2 Chunk directory

Exactly `S*S*8` records follow, with

```
chunk_index = (z_chunk * S + x_chunk) * 8 + y_chunk
x_chunk = (chunk_index / 8) % S
z_chunk = (chunk_index / 8) / S
y_chunk = chunk_index % 8
```

Each record starts with one flag byte:

| flag | meaning | payload |
|---|---|---|
| `0x00` | uniform chunk | `u16 state` - the whole 16x16x16 chunk |
| nonzero | full chunk | 4096 x `u16` little-endian states (`0x2000` bytes) |

Cell order in a full chunk: `cell = x_local + 16*z_local + 256*y_local`.
State packing is the shared block encoding: `block_id = state >> 6`,
`data = state & 63` (section 3.3).

### 2.3 Established vs not established

Established by the loader/writer code:

- magic, `S` range 1..256, exact `S*S*8` records, index order above;
- two record kinds, the uniform-chunk compression and the surrounding gzip;
- 16-bit little-endian states, the cell order, and the block-state migration
  through `sub_1412c28c0(state, terrain_version)`;
- no per-chunk coordinates, palettes, light, or RLE.

Not established / unknown:

- any version or seed field (there is none in the file);
- whether the writer ever emits a flag other than 0/1 (the loader treats any
  nonzero flag as full);
- light data - the in-memory chunk slot has a second 16-byte layer that PBW1
  does not serialize (loader zeroes it);
- a real 1602 sample to confirm 1602 still writes the same format (no sample
  on disk; the 1207 code is the only direct evidence).

---

## 3. Packed wire values

Status labels: **confirmed** = checked against 1602 code, **documented** = only
docs/older-build code, no 1602 recheck, **corrected** = docs disagreed with code.

### 3.1 `look` / outfit (packed u32)

**confirmed** in 1602. 12 fields, LSB-first, exactly 32 bits; `left_handed` is
not in `look` (it is the separate `left` bool of the outfit).

| bits | mask | width | field |
|---|---|---|---|
| 0-1 | `& 3` | 2 | `eye_shape` |
| 2-3 | `>> 2 & 3` | 2 | `ear_size` |
| 4-5 | `>> 4 & 3` | 2 | `nose_size` |
| 6-8 | `>> 6 & 7` | 3 | `eye_color` |
| 9-11 | `>> 9 & 7` | 3 | `hair_color` |
| 12-14 | `>> 0xc & 7` | 3 | `skin_color` |
| 15-17 | `>> 0xf & 7` | 3 | `hair_type` |
| 18-20 | `>> 0x12 & 7` | 3 | `shirt_color` |
| 21-23 | `>> 0x15 & 7` | 3 | `boot_color` |
| 24-25 | `>> 0x18 & 3` | 2 | `brows` |
| 26-28 | `>> 0x1a & 7` | 3 | `mouth` |
| 29-31 | `>> 0x1d` | 3 | `beard` |

Evidence: decoder `0x14170E933` (loads `[rsi+0x38]`, masks exactly as above;
re-checked with capstone for this document), encoder `0x1405C20F0` (shift chain
`0x1405C216B`-`0x1405C21D5`). Full detail in `docs/src/models/CHARACTER.md` section 2.
`publish_head_look` carries the same u32 (`test`'s stored value is
`119755593` in the dev DB).

### 3.2 `pose_motion.motion` (packed u64)

**documented, partially confirmed.** The 1602 code path is real - branch
`0x1403B786D` (`75 0e`) skips the packer `0x1403B74D0`, the latch
`client+0xB94A` is read at `0x1403B7866` and set by the `PBMOTN\0\x04` handler
at `0x14034F649`, and the builder `0x1403B7830` emits pose variant `0x4C` or
`0x4D`. Re-checked with capstone for this document.

The bit layout is from the 1207 reverse (14-byte `Motion`; encoder
`0x1402F33F0`, serializer `0x141124500`, deserializer `0x141124620`) and has
**not** been re-verified for 1602:

| bits | meaning |
|---|---|
| 0-7 | action/swing counter |
| 8-15 | primary flags (sneak, sprint, moving, blocking, using, swinging, holding right, lantern/left) |
| 16-23 | signed head pitch in degrees, `round(clamp(pitch, -90..90))` |
| 24-35 | low nibbles of the held-item descriptor bytes |
| 36-39 | hurt/event counter low nibble |
| 40 | dead flag |
| 41 | activity flag |
| 42-47 | secondary flags (`!on_ground`, flying, swimming, item-use stage low 3 bits) |
| 48-63 | `(world_time_ms % 65535) + 1` |

Caveat found while re-reading the 1602 packer (`0x1403B74D0`): the first dword
of the 14-byte motion output is computed arithmetically (`mul` by
`0x8000800080008001`, `shr rdx, 0xf`, then `shl eax, 0x10` and recombination at
`0x1403B7760`-`0x1403B7775`), consistent with a division/fold by `0x10001`
rather than a plain bit field. Treat bits 0..15 of the 1207 table as
unverified for 1602 until the packer is analysed properly. Head pitch in bits
16..23 is reported in `docs/protocol/PROTOCOL.md:123-124` and `client/README.md:149`.

### 3.3 Block cell state `id*64 + sub`

**confirmed** in 1602. `data = state & 0x3f` and `block_id = state >> 6`:

- `0x1403EF0A4`-`0x1403EF0AF`: `movzx r10d, cx; and r9d, 0x3f; shr r10d, 6`
  (re-checked with capstone for this document).
- `0x1403471BB` / `0x1403471BF`: second decode site (`docs/src/blocks/BLOCKS.md:507-508`).
- Equivalent to `state = (block_id << 6) | data`; 10 bits of block id, 6 bits
  of data. `docs/src/blocks/BLOCKS.md:48` records the same at `0x1403EF0A4`-`0x1403EF0AF`.

### 3.4 Snapshot `cells` encoding

**documented** (capture-verified, client decoder implements it). `cells` is
base64 of packed binary, **not** gzip:

```
ordinary cell (7 bytes, little-endian <HHBH): x:u16, z:u16, y:u8, state:u16
extended cell: the y byte has bit 7 set; clear it for y, then after state
               read a 2-byte little-endian extension (material)
```

Captured Hall snapshots decode as 755 cells / 5389 bytes (52 extended) and a
live official 1207 snapshot as 758 cells / 5410 bytes. The 2-byte extension
observed values `0xffde` and `0xffdf` are material-bearing edits. The local
Python/C# servers persist material edits as extended cells. See
`docs/protocol/PROTOCOL.md:99-108`.

### 3.5 PB v4 records (`PBGRND`, `PBMOTN`, `PBMOBS`, `PBCHST`, `PBFRTV`)

**confirmed** for the mechanism. Records are `ping` nonces of 8 big-endian
bytes: ASCII `PB...` tag plus a version byte. The official server answers with
the nonce **+1** (next version); the client then applies the record. Examples
observed and checked in 1602:

| request | reply | effect |
|---|---|---|
| `PBGRND\0\x03` | `\0\x04` | ground ledger ready (`client+0x4C9F` = 1) |
| `PBMOTN\0\x03` | `\0\x04` | enables `pose_motion` (`client+0xB94A` = 1 at `0x14034F649`) |
| `PBMOBS\0\x03` | `\0\x04` (also 05->06, 07->08, 09->0a, 0b->0c) | shared mob frames |
| `PBCHST\0\x03` | `\0\x04` | channel-chat latch (`client+0xB982` = 1 at `0x1403417FD`) |
| `PBFRTV\0\x03` | `\0\x04` | mirror capability (`client+0x8568` at `0x14034C3F0`) |

Echo-only tags (no pong): `PBHEAR\0\x01`, `PBPCLK\0\x01`, `PBTEST\0\x03`,
`PBMUSE\0\x01`. `PBTEST\0\x03` is answered `PBTEST\0\x04` (nonce+1) when the
server's TestRealm flag is on (the client's `/test` owner signal; unproven
live). Even-version and non-PB nonces are echoed unchanged. The 1602
tags are 64-bit immediates, so a plain `PBGRND` string search fails. See
`docs/protocol/PROTOCOL.md:126-157`.

---

## 4. Evidence index

| item | evidence |
|---|---|
| progress pages = gzip slices | stored saves (`progress-a4baae40...json`: 7500/7500/7500/7500/7315 compressed bytes); `_re/test_decode_formats.py`; `docs/protocol/PROTOCOL.md:78-89` |
| `Snapshot` field pool | .rdata VA `0x142656C40`; `struct Snapshot with 23 elements` nearby |
| `Inventory` 22 fields | .rdata VA `0x142684218`; `struct Inventory with 22 elements` at `0x1426566E9` |
| stack record `{id,n,data}` | five real saves + one dev-DB save (every stack in main/armor/containers/equipment) |
| `location` fields | real saves; `struct Location with 4 elements` at VA `0x142656C10` |
| `Dim` 27 fields | .rdata VA `0x142655BC0`; real saves |
| `home_layout` in `PlayerSave` | literal `0x142684F9B`; xrefs `0x141632F4E`, `0x14163AF7F`; tag `0x14163778C`; field pools `0x1426836E8`, `0x142655E11` |
| `home_layout` enum variants | variant pool `0x142684E18`; dispatcher `0x1416323A0` |
| `home_layout` value for `test` | absent from dev DB `players`, `worlds`, `player_progress`, Python STATE, and all local JSON |
| PBW1 format | 1207 loader `sub_1412c15e0`, writer `sub_1412c2ac0`; `docs/src/world/WORLD.md:588-647` |
| PBW1 `S` runtime field | 1602 `World+0x1724`, constructor `0x1416FBB50`; `docs/src/world/WORLD_SIZE.md:8-11` |
| `look` packing | 1602 decoder `0x14170E933`, encoder `0x1405C20F0` (capstone recheck) |
| `motion` packing | builder `0x1403B7830`, packer `0x1403B74D0`, branch `0x1403B786D`, latch `0xB94A` (capstone recheck); bit table from 1207 |
| block state split | `0x1403EF0A4`-`0x1403EF0AF`, `0x1403471BB`-`0x1403471BF` (capstone recheck) |
| snapshot cells | `docs/protocol/PROTOCOL.md:99-108`; client `client/` decoder |
| PB v4 nonces | `docs/protocol/PROTOCOL.md:126-157`; `0x14034F649`, `0x1403417FD`, `0x14034C3F0` |

## 5. Open questions / next decode targets

1. **`home_layout` enum variants and the HomeSize -> `Client+0x14DF9` link** -
   decompile the `PlayerSave` deserializer around `0x14163778C` and the
   dispatcher `0x1416323A0`, then trace who writes `Client+0x14DF9`
   (`docs/src/world/WORLD_SIZE.md:98-108`; the static scan found reads only).
2. **`pose_motion` bit layout in 1602** - the packer's low dword fold at
   `0x1403B7760` needs a proper read (angr/Oxidizer or BN HLIL) before the 1207
   bit table can be quoted for 1602.
3. **`Snapshot` exact field list** - the serde pool is mixed with neighbours;
   the `struct Snapshot with 23 elements` string plus real saves disagree on
   count, so a deserializer dump is needed to settle it.
4. **PBW1 real sample** - no `world.bin.gz` exists on this machine; generating
   one with the writer (or a fresh offline world) would validate the parser
   end-to-end.
