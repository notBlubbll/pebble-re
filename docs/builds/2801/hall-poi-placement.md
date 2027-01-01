# Hall POI placement on 2801: our own gzip JSON Plan

Date: 2027-01-01. Scope: placing the Hall's points of interest (signs,
trophies, pictures, walls, arts, portal stands) where WE want on build 2801 by
delivering our own generated `Plan` to the client's Plan loader.

## Current 2301 layout on 2801

The 2801 overlay keeps 1,242 template cells in the gallery, Richest display
and four support columns, plus 17 separately placed stands. Skipping the
old approach floors removes the brick ledges above the river. The overlay
only fills air with template blocks; the server supplies the gallery ceiling.

The current Plan omits four tutorial signs beside the Creative and PvP frames
at (65,66,59/61/67/69). Both portal labels come from the server.
The client also skips 34 wooden torch posts and four stone tutorial
supports (114 template cells including the torches). Server blocks at those
positions remain untouched. The Plan contains 7 signs, 3 trophies, 9 player painting anchors
and no fixed pictures or art. The separate table contains 17 portal stands.
Two live runs recorded 10 props, 9 walls and 17 placed stands. The
[Creative and PvP floors](hall/portal-floors.jpg) show the retained server
labels and no loose planks or template posts at either frame.
For exact input sizes and hashes see `mods/znw/mods/hub_backdrop/native/hall_plan_2801.meta`.
The original Plan experiment below is retained as historical evidence. Its
default contents, verification counts and open gaps describe that earlier
experiment.

| Object | 2301 placement restored by the client mods |
|---|---|
| Home | (64,65,64), axis 1; `hub_layout` patches construction and all three comparison callers |
| Wings | 16 destinations, y=65, same permutation and axes as `0x140DB1780` |
| Vendors | (40.5,65,61.5), (40.5,65,67.5), (25.5,65,64.5); 8, 2 and 6 item slots |
| Worth board | z=64,61,67 in rank order; signs x=86 y=65, trophies x=88 y=68,67,67, heads one higher |
| Museum | x=16 z=64,58,70; x=20,26,32 z=56,72; y=67 throughout |

`hub_layout` changes the runtime updater at `0x14041D2B5` and
`0x14041D7D0`, exits after the worth pass and includes players with zero
balances. `hub_signs` enables the session at client+0x7e98. The old 2801
patch targeted client+0x1720 and produced no `get_signs` request. The
corrected client sent `get_signs` for Hall at 13:51:24 on 2027-01-01.

Run `python mods/znw/mods/hub_layout/check_layout.py` for the offline
comparison. The client preserves the gallery terrain, including the cave
ceiling. The base files used offline exclude server edits to the gallery.

## 1. Original Plan experiment (superseded)

The 2801 client builds the joined Hall from an embedded gzip JSON `Plan`
(`0x1436DB3CC`, length `0xCDF4`). Its POIs (signs, trophies, pictures, walls,
arts, portal stands) are data in that Plan, so replacing the gzip slice handed
to the client's own flate2 decoder replaces every POI without touching a single
record layout:

- the stock leaderboard board (6 Sign + 6 Trophy props) stays at its stock
  coordinates so the client's runtime leaderboard updater keeps working;
- the old 2301 layout (Welcome / Lost / Museum / Richest signs, the 3 richest
  stands, the Museum gallery of 16 pictures) is put back;
- the vendor / market signs are placed on the Hub plaza.

The placement data lives in
`znw_pb-server/worlds/hub/hall_pois_2801.json`; a generator turns it into the
gzip Plan bytes embedded in `pebble_native.dll`.

## 2. Builds and paths

| build | exe | bytes | SHA-256 |
|---|---|---:|---|
| 2301 | `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` | 54,808,064 | `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9` |
| 2801 | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` | 64,183,808 | `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` |

All VAs are preferred-base VAs (image base `0x140000000`).

| repository | path | what |
|---|---|---|
| znw_pb-server | `worlds/hub/hall_pois_2801.json` | the placement file (format `pebble-hub-pois/1`) |
| znw_pb-server | `mods/hub_backdrop/tools/build_hall_plan_2801.py` | the generator (stock Plan + placement -> gzip Plan, meta, stands table) |
| znw_pb-server | `mods/hub_backdrop/tools/check_hall_poi_positions.py` | probe: every placed Sign at y 65/66 is air and supported (block below or a solid horizontal neighbour) in the effective world (Hub map + 2301 template + Portal Stand table) |
| znw_pb-server | `mods/hub_backdrop/native/hall_plan_2801.json.gz` | the delivered gzip Plan (`include_bytes!`) |
| znw_pb-server | `mods/hub_backdrop/native/hall_plan_2801.json` | the decompressed JSON bytes, for review |
| znw_pb-server | `mods/hub_backdrop/native/hall_plan_2801.meta` | `key=value` counts/sizes/sha256 (`include_str!`) |
| znw_pb-server | `mods/hub_backdrop/native/hall_poi_stands.bin` | the Portal Stand cells, HUBP v1, state `0xCC0` |
| znw_pb-server | `mods/hub_backdrop/native/mod.rs` | the `hub_backdrop.hall_plan_data` hook and the placement split |
| znw_pb-server | `mods/hub_backdrop/native/manifest-2801.json` | the 2801 hook entry (2301 manifests untouched) |
| znw_pb-server | `mods/hub_backdrop/native/native_check.py` | the differential checks for the new hook and the placement |
| pebble-re | `_re/hall_plan_2801.json` | stock Plan dump (gitignored, > 1 MB) |

## 3. The 2801 `Plan` schema

The client's serde metadata is `struct Plan with 10 elements` (2801 VA
`0x142EC09D8`). The 0xd8-byte decoded struct is the static `g_142dd3238`
(slot `PEBBLE_HUB_BACKDROP_PLAN_DATA = 0x142DD3238`), eight `Vec`s of
`(cap u64, ptr u64, len u64)` at `+0x00..+0xBF`, then `lo` at `+0xC0` and
`size` at `+0xCC`, then the init flag at `+0xD8`:

| offset | key | Rust type | stock value |
|---|---|---|---:|
| `+0x00` | `states` | `Vec<u16>` | 128 entries, palette (`id << 6 \| data`), index 0 = air |
| `+0x18` | `cells` | `Vec<u32>` | 126,614 entries = 63,307 RLE pairs |
| `+0x30` | `colours` | `Vec<u16>` | 21 entries |
| `+0x48` | `coloured` | `Vec<u32>` | 20,628 entries = 10,314 RLE pairs |
| `+0x60` | `props` | `Vec<[pos, Prop]>` | 116 entries |
| `+0x78` | `arts` | `Vec<Art>` | 10 entries |
| `+0x90` | `pictures` | `Vec<[[x,y,z], a, b]>` | 36 entries |
| `+0xA8` | `walls` | `Vec<[[x,y,z], side]>` | 58 entries |
| `+0xC0` | `lo` | `[i32; 3]` | `[1, 40, 0]` |
| `+0xCC` | `size` | `[i32; 3]` | `[126, 66, 127]` (volume 1,056,132) |

Top-level key order (and the order the generator emits): `lo, size, states,
cells, colours, coloured, props, arts, pictures, walls`.

### 3.1 `props`

`props` is a list of `[pos, propObj]`, `pos = [x, y, z]` (0..127). Prop object
keys in stock order (`struct Prop with 12 elements`):

| key | type | range / stock values | meaning |
|---|---|---|---|
| `kind` | string | one of the 20 `PropKind` names (3.4) | the prop kind |
| `y` | float | 0.0 or 0.5 | vertical offset |
| `yaw` | float | radians (15 distinct in stock) | rotation |
| `wall` | int | 0 in stock | wall prop flag |
| `var` | int | 0..3 | variant |
| `slots` | list | `[]` in stock | slots |
| `fuel` | float | 0.0 in stock | fuel |
| `t` | float | 0.0 in stock | timer |
| `extra` | `[int; 4]` | `[0, 0, 0, 0]` in stock | extra words |
| `bottled` | optional | absent in stock | option |
| `sign` | optional | `{"front": [4 strings]}` (+ optional `back`, `front_size`, `back_size`, `front_bold`, `back_bold`) | Sign props only (`struct Sign with 6 elements`) |
| `head` | optional | absent in stock | PlayerHead props only |

### 3.2 `pictures`, `walls`, `arts`, `colours`, `coloured`

- `pictures`: `[pos, a, b]`; `a` is the side/orientation (1..4), `b` is an
  index into `arts` (0..len(arts)-1).
- `walls`: `[pos, side]`, side 1..4 (stock: side 1 = 10, side 2 = 24,
  side 4 = 24). The walls consumer `0x141FFB810` reads them at
  `0x142DD32E8` (ptr) / `0x142DD32F0` (len) and `0x140869E50` turns each into a
  24-byte `[x,y,z,dx,dy,dz]` record, side 1 -> (+1,0,0), 2 -> (0,0,+1),
  3 -> (-1,0,0), 4 -> (0,0,-1).
- `arts`: `{"title": str, "px": hex str}`; `px` is 512 hex characters (256
  pixels, 16x16). Stock titles: `Reels` x6, `Frog` x3, `Eye` x1.
- `colours`: colour palette (`Vec<u16>`); `coloured`: `(colour index, run
  count)` RLE pairs over the same volume as `cells` (sum of runs 1,056,132).

### 3.3 `cells` format

`cells` is flat pairs `(palette index, run count)` covering the **whole**
volume, air runs (palette index 0) included: the sum of all run lengths equals
the volume (`126 * 66 * 127 = 1,056,132`). The volume is walked x fastest,
then z, then y (`index = (y - lo.y) * sx * sz + (z - lo.z) * sx + (x - lo.x)`);
a run is a maximal stretch of one palette index. Stock evidence: the first
pair is `(0, 9143)`, the last is `(0, 12200)`, there are 14,842 runs of palette
index 0 and 48,465 non-air runs; the Plan builder `0x141FFBD00` skips writing
cells with palette index 0 (`if (v28 <= 0x7f)` after the palette lookup). The
same holds for `coloured` (starts `(0, 385653)`, ends `(0, 76208)`).

The generator's encoder for an explicit `cells` list produces the same shape:

```
palette = [0] + sorted(unique nonzero states)
run_index = None; run_length = 0
for state in 0..volume:            # x fastest, then z, then y
    index = palette_index(state)   # 0 = air
    if index == run_index: run_length += 1
    else: flush (run_index, run_length); run_index = index; run_length = 1
flush
```

It asserts that the run lengths sum to the volume. When `cells` is `"empty"`
(default) the list is `[]` (no cell writes); when `cells` is `"stock"` the
stock pairs are copied verbatim.

### 3.4 `PropKind` enum and stock counts

2801 exe name run at `0x1430436B0` (`Propkindyyawwallvarslotsfueltextrabottledsignhead`);
`"PlayerHead" -> 0xf` proven by the enum deserializer `sub_141958b60`:

```
Rack=0, Items=1, Stand=2, Statue=3, Cushion=4, Planter=5, Furnace=6,
Cooking=7, Easel=8, Hung=9, Crystal=10, WindChime=11, Trophy=12, Sign=13,
Brewing=14, PlayerHead=15, ChristmasTree=16, Mailbox=17, Guestbook=18,
PrintingPress=19
```

Stock 2801 Plan prop counts (116 total): `Cushion` 46, `Sign` 42, `Crystal`
19, `Trophy` 7, `ChristmasTree` 2. There is no NPC / mob / creature kind or
field in the Plan.

## 4. Stock POIs and where they live

### 4.1 Stock 2801 Plan POIs

| POI | count | stock array | exact coordinates |
|---|---:|---|---|
| Leaderboard board signs | 6 | `props` Sign 0..5 | `(56,67,58)` `(50,67,61)` `(46,67,67)` `(72,67,58)` `(78,67,61)` `(82,67,67)`, yaw pi, text `Top guild`/`This week`, `1st`/`2nd`/`3rd`, `Name`, `0` |
| Leaderboard trophies | 6 | `props` Trophy 0..5 | `(56,69,57)` var 0, `(50,69,60)` var 1, `(46,69,66)` var 2, `(72,69,57)` var 0, `(78,69,60)` var 1, `(82,69,66)` var 2 |
| Jump-yard trophy | 1 | `props` Trophy 6 | `(95,81,107)` var 0 |
| Vendor signs | 10 | `props` Sign | Smith `(99,65,54)`, Baker `(86,65,54)`, Garden `(45,65,54)`, Fish `(98,65,45)`, Supplies `(85,65,45)`, Juice `(91,65,82)`, Pots `(37,65,82)`, Lamps `(95,65,70)`, Hats `(112,65,52)`, Art `(16,65,52)`; Market `(69,66,67)` |
| Other signs | 25 | `props` Sign | Guild hall / Games hall / Jump yard / Museum / Pebble shop / frog signs at `(54,66,71)`, `(74,66,71)`, `(59,66,67)`, `(27,66,70)`, `(17,66,82)`, `(101,66,70)`, `(111,66,82)`, `(112,65,92)`, `(103,65,101)`, `(100,65,92)`, `(35,65,67)`, `(9,65,94)`, `(31,65,94)`, `(25,65,35)`, `(18,65,95)`, `(67,68,42)`, `(109,65,38)`, `(93,80,112)`, `(44,87,115)`, `(118,65,50)`, `(23,65,111)`, `(26,90,25)`, `(65,68,10)`, `(102,65,9)`, `(8,65,56)` |
| Museum pictures | 28 of 36 | `pictures` | `x 96/100/112/116`, `y 66`, `z 16..28` step 2 (west inner x=100 a=4, east inner x=112 a=2; x=96/116 outer a=2/4) |
| Other pictures | 8 | `pictures` | `(31,70,63)`, `(35,70,63)`, `(43,90,113)`, `(45,90,113)`, `(119,65,48)`, `(121,65,48)`, `(120,65,47)`, `(66,68,10)` |
| Gallery wall anchors | 58 | `walls` | north gallery `x 47..81`, `y 71` and `y 79`, `z 3..35`, side 1/2/4 |
| Pixel arts | 10 | `arts` | `Reels` x6, `Frog` x3, `Eye` x1 |
| Portal stands | 17 | `cells` state `0xD00` | `x 45..83`, `y 65..67`, `z 82..97`: `(45,67,86) (48,67,90) (51,65,82) (52,67,94) (54,65,86) (56,67,96) (58,65,89) (61,67,97) (64,66,89) (67,67,97) (70,65,89) (72,67,96) (74,65,86) (76,67,94) (77,65,82) (80,67,90) (83,67,86)` |
| Museum walls | 130 cells | `cells` state `0xBD00` (id 756) | x 97..99 and 113..115, y 65..67, z 15..29 |
| Cushions | 46 | `props` Cushion | seats at x 96/100/112/116 y 65 z 16..28, `(102..110, 65, 19..26)`, `(25,75,26/27)`, `(20,75,26/27)`, `(25,65,28)`, `(19,65,28)`, `(95,80,110)`, `(26,91,24)` |
| Crystals | 19 | `props` Crystal | x 16..28, y 66..69, z 99..107 (the frog jump yard) |
| Christmas trees | 2 | `props` ChristmasTree | `(12,66,97)`, `(10,66,97)` |
| Player heads | 0 | - | inserted at runtime by `0x14041A820` at Trophy + `(0,1,0)` |

### 4.2 Stock 2301 built-in POIs (the layout we restore)

2301 has no Plan blob: `0x140DB1780..0x140DB3EEF` (kind 3 of the dims builder
`0x140D79EA0`, `src/dims/hub.rs`) builds 4,545 cell writes -> 4,519 unique
positions (x 15..93, y 63..69, z 35..93, 11 states) and its POIs in code:

| POI | count | coordinates | builder |
|---|---:|---|---|
| Welcome signs | 4 | `(65,66,61)`, `(65,66,67)`, `(65,66,59)`, `(65,66,69)` | `0x140DB1780` -> `0x140DB1410` |
| Lost signs | 2 | `(69,66,58)`, `(69,66,70)` | `0x140DB1780` -> `0x140DB1410` |
| Museum signs | 2 | `(34,65,61)`, `(34,65,67)` | `0x140DB1780` -> `0x140DB1410` |
| Museum room | - | west wall `x=15` (`z 55..73`), north/south walls `z=55` and `z=73` (`x 15..35`), `y 65..69`, Stone Bricks `0x1A40`; floor `y=64` (`x 16..92`, `z 36..92`, `0x1AC0`); the east side (`x=35..40`, `z 59..69`) is open except the pillars at `x=36`, `z=58`/`z=70` | `0x140DB1780` |
| Richest stands (Trophy, kind `0xC`) | 3 | `(88,68,64)` var 0, `(88,67,61)` var 1, `(88,67,67)` var 2 (on the wool platforms `x 87..89`, `y 65`, `z 60..62/63..65/66..68`) | `0x140DB1780` |
| Richest signs | 3 | `(86,65,64)`, `(86,65,61)`, `(86,65,67)`, text built by `0x140DB0E90` (`Richest players`, `1st`/`2nd`/`3rd`, N coins) | `0x140DB0E90` |
| Portal stands | 17 | `(55,65,37) (61,65,37) (67,65,37) (73,65,37) (53,65,46) (75,65,46) (53,65,41) (75,65,41) (55,65,91) (61,65,91) (67,65,91) (73,65,91) (53,65,82) (75,65,82) (53,65,87) (75,65,87) (64,65,64)`, state `0xCC0` (live `0xD00`) | `0x140DB1780` lines 896-946 + realm-enter `0x14030F390` |
| Home record | 1 | `(64,65,64)` | `0x140DB1780` lines 944-956 |
| Pictures / walls / arts | 0 | none baked; paintings come from the server (`get_paintings`, `hung_pictures`) | - |

## 5. How the client places each POI kind

### 5.1 Build 2301 (code-built, no data)

| function | size | role |
|---|---:|---|
| `0x140DB1780..0x140DB3EEF` | 0x276F | joined-Hall builder (kind 3 of `0x140D79EA0`): writes all cells (11 states, 4,545 writes / 4,519 unique) and pushes sign and stand props |
| `0x140DB1410..0x140DB1772` | 0x362 | sign record builder: builds a 0xC8-byte sign record (`field_c4 = 0x40D`, `field_30 = -1`) and a 0xF8-byte sign payload |
| `0x140DB0E90..0x140DB1410` | 0x580 | builds the 4 "Richest players" text strings (`rdx` rank 0..2, `r8` 24-byte record `{ptr, len, worth}`); also called by the 2301 per-frame updater `0x140377330` |
| `0x14030F390` (line 824) | - | realm-enter loop: `sub_1419256B0(world+0x3A80, &cell, 0xCC0, 1)` for the 0x28-stride portal list (writes `0xCC0` Portal Stand cells) |
| `0x141923C50` | - | 2301 cell writer `(world, &{x,y,z}, state)` |
| `0x141912E10` | - | 2301 world finish |

2301 has no baked pictures, walls or arts. Its 17 Portal Stand cells end up
`0xD00` live (the `0xCC0` template stands are converted).

### 5.2 Build 2801 (data-driven Plan)

| function / data | size | role |
|---|---:|---|
| blob `0x1436DB3CC` | `0xCDF4` (52,724) | stock gzip JSON Plan (SHA-256 `196d69a1e62bdb72c0069bae1b2e190483966e6dee86c3ddcc3cf2f84ecb9c78`; decompressed 346,225 bytes, SHA-256 `9642f48add2bcc303cedb825387b349b7bfd92633fce75bfc1e29080ef8e132b`) |
| `0x141C15680..0x141C158D6` | 0x256 | Once closure (`src/dims/hub.rs:183/184`): gzip decode + JSON parse + store the `Plan` into `g_142dd3238` |
| `0x140A8F3D0..0x140A8F930` | 0x560 | flate2 gzip decoder construction `(out: *mut Decoder, input: *mut {ptr, len, buf, cap})` - **our hook site's callee** |
| `0x1408B2D90..0x1408B2EDB` | 0x14B | JSON parse wrapper `(out: *mut Result<Plan, Error>, read: *mut {ptr, len, index})` |
| `0x141FFBD00..0x141FFE679` | 0x2979 | joined-Hall Plan builder (kind 3 of `0x140C37F80`): builds world, cells, props, arts, pictures |
| `0x141FFBE63`, `0x141FFC618` | - | the Plan builder's two `call 0x141003150` cell-writer sites (main cells; Portal Stand / light cells) |
| `0x14041A820` | - | per-frame update (hooked by `hub_backdrop.frame`): leaderboard updater at fixed stock coordinates; also calls the walls consumer at `0x14041CE51` |
| `0x141FFB810` | 0x46 | walls consumer: reads Plan walls `0x142DD32E8` / `0x142DD32F0 << 4` -> `0x140869E50` (24-byte `[x,y,z,dx,dy,dz]` records -> `Kind::Hung` props inserted into the world prop hash at `client+0x1B350`) |
| `0x141FFB9A0` | 0x35D | leaderboard sign text builder: `[Richest\|Worlds found, 1st\|2nd\|3rd, name, N coin(s)\|world(s)]` |
| `0x141003150` | - | 2801 cell writer `(world, &{x,y,z}, state)` |
| `0x141007860` | - | 2801 builder finish |

Hardcoded 2801 POI logic in the Plan builder `0x141FFBD00`:

- **Leaderboard sign text**: the builder scans the world prop records for Sign
  props at the six fixed stock coordinates and rewrites their text:
  line 930 `if (*v176 == ((uint32_t)v169 << 4) + 0x38 && v176[1] == 0x43 &&
  v176[2] == 0x3a)` -> `(56/72, 67, 58)`; line 1015
  `if (*v184 == (uint32_t)(v170 ? 0x4e : 0x32) && v184[1] == 0x43 &&
  v184[2] == 0x3d)` -> `(50/78, 67, 61)`; line 1093
  `if (*v192 == (uint32_t)(v170 ? 0x52 : 0x2e) && v192[1] == 0x43 &&
  v192[2] == 0x43)` -> `(46/82, 67, 67)`; text comes from `sub_141ffb9a0`.
- **Hardcoded 16 + 1 Portal Stand table**: the builder writes the 17 stand
  positions of the 2801 Plan's new ring (`0x143734AF0`, stride 12, plus the
  inline 17th `(64,66,89)` at builder lines 456-461) as `0xCC0` through the
  second cell-writer call `0x141FFC618`; the realm-enter loop `0x1403B24C0`
  writes the same 17 positions as `0xCC0` through `set_block_with_light
  0x141004BB0` at `0x1403B434F`, and `0x140BC7420` upgrades them to `0xD00`.
- **Runtime updater `0x14041A820`**: when the realm is Hall and the leaderboard
  state is set, it rewrites the six trophy positions `((board<<4)+0x38,69,57)`,
  `(0x4e/0x32,69,60)`, `(0x52/0x2e,69,66)`, inserts the `PlayerHead` prop at
  Trophy + `(0,1,0)` and rewrites the Sign text at Trophy + `(0,-2,+1)` - all
  at the fixed stock coordinates. If no prop exists at those positions it
  silently skips.

## 6. Our placement: `worlds/hub/hall_pois_2801.json`

Format `pebble-hub-pois/1`: a top-level JSON object. JSON has no comments, so
the rules are documented in the `"comment"` string as well as here.

### 6.1 Entry rules

- **`props`**: key = `PropKind` name. Each entry:
  - `{"stock": N}` = the N-th stock 2801 Plan prop of that kind (0-based, in
    stock Plan order) copied verbatim; without `"pos"`/`"yaw"` it keeps the
    stock POI at its stock place. Optional overrides on a stock entry: `"pos":
    [x, y, z]`, `"yaw"` (radians), `"var"`, `"y"`, `"wall"`, `"slots"`,
    `"fuel"`, `"t"`, `"extra"`, and for Sign `"front": [4 strings]`, `"back":
    [4 strings]`, `"front_size"`, `"back_size"`, `"front_bold"`,
    `"back_bold"`.
  - New entry (no `"stock"`): requires `"pos": [x, y, z]`; defaults `kind` =
    group key, `y = 0.0`, `yaw = 0.0`, `wall = 0`, `var = 0`, `slots = []`,
    `fuel = 0.0`, `t = 0.0`, `extra = [0, 0, 0, 0]`; a Sign requires `"front":
    [4 strings]` (optional `"back"`).
  - Any `"note"`/`"comment"` field is ignored and never written to the Plan.
- **`pictures`**: `{"stock": N}` or `{"pos": [x, y, z], "side": 1..4, "art":
  0..len(arts)-1}`; stock record is `[pos, a, b]`, `side` -> a, `art` -> b.
  Optional `pos`/`side`/`art` overrides on stock entries.
- **`walls`**: `{"stock": N}` or `{"pos": [x, y, z], "side": 1..4}`; stock is
  `[pos, side]`.
- **`arts`**: `{"stock": N}` or `{"title": str, "px": hex str}`; stock is
  `{"title", "px"}`.
- **`cells`**: `"empty"` (default) -> Plan `cells` `[]` and stock `states`;
  `"stock"` -> stock cells/states/colours/coloured; or an explicit flat list of
  `[x, y, z, state]` -> RLE-encoded over `lo`/`size` (x fastest, then z, then
  y) with `states = [0] + sorted(unique nonzero states)`.
- **`portal_stands`**: `"stock"` (default) = the 17 state-`0xCC0` cells of
  `mods/hub_backdrop/tools/hall_2301_template_cells.json` (last write wins);
  or an explicit list of `[x, y, z]`; or `[]` = none. Written to
  `hall_poi_stands.bin`.
- **`colours` / `coloured`**: optional top-level overrides, `"stock"` or
  explicit lists; default `[]` (empty) unless `cells` is `"stock"`.
- Every position coordinate must be 0..127.

### 6.2 Default content and final verified positions

Default `hall_pois_2801.json`: `cells: "empty"`, `portal_stands: "stock"`,
`walls: []`, `arts: stock 0..9` (10), `pictures`: 16 new, `props`:
`Sign` 6 stock + 21 new = 27, `Trophy` 6 stock + 3 new = 9. Total 36 props,
16 pictures, 0 walls, 10 arts, 0 cells, 17 portal stands.

- **Sign stock 0..5**: the 6 stock leaderboard board signs, kept at stock (the
  only dynamic leaderboard signs; each has a `"note"` saying so).
- **Trophy stock 0..5**: the 6 stock leaderboard trophies, kept at stock; new
  richest stands `(88,68,64)` var 0, `(88,67,61)` var 1, `(88,67,67)` var 2
  (yaw 0.0).
- **Pictures**: 16 in the 2301 Museum room (`x 15..35`, `z 55..73`), `y 66`:
  8 on the west wall inner face `x = 16`, `side 4`, `z = 57, 59, 61, 63, 65,
  67, 69, 71`, `art 0..7`; 8 on the east side inner face `x = 34`, `side 2`,
  same z, `art 8, 9, 0, 1, 2, 3, 4, 5` (`art = index % 10`, `index` 0..15).
  (The 2301 template's west wall is Stone Bricks at `x = 15`; the east side is
  open above the floor except the corner pillars at `z = 55`/`z = 73`, so the
  east inner face is the interior cell `x = 34` adjacent to the `x = 35` room
  boundary.)
- **New 2301 signs (yaw 0.0)** - final positions after the effective-world probe
  (6.3). The six 2301-layout signs (Lost 2, Museum 1/2, Richest 1/2/3) are at
  their true 2301 positions: the 2301 template the mod places provides their
  floor and mounting blocks:

| sign | 2301 / asked position | final position | probe / note |
|---|---|---|---|
| Welcome 1 | (65,66,61) | (65,66,61) | kept; cell air, ground (65,65,61) air, mounted on the template's x=64 plinth (64,66,61) = 0x1A40 (6720) |
| Welcome 2 | (65,66,67) | (65,66,67) | kept; cell air, ground air, mounted on (64,66,67) = 0x1A40 |
| Welcome 3 | (65,66,59) | (65,66,59) | kept; cell air, ground air, mounted on (64,66,59) = 0x1A40 |
| Welcome 4 | (65,66,69) | (65,66,69) | kept; cell air, ground air, mounted on (64,66,69) = 0x1A40 |
| Lost 1 | (69,66,58) | (69,66,58) | kept; cell air, ground air, mounted on (70,66,58) = 0x1A40 |
| Lost 2 | (69,66,70) | **(69,66,70)** | restored; cell air, ground (69,65,70) air, mounted on the template's (70,66,70) = 0x1A40 (x=68 and z=69/71 are air at y=66); floor (69,64,70) = 0x1AC0 |
| Museum 1 | (34,65,61) | **(34,65,61)** | restored; cell air, supported below by the template floor (34,64,61) = 0x1AC0 (6848); no horizontal neighbour at y=65 |
| Museum 2 | (34,65,67) | **(34,65,67)** | restored; cell air, supported below by the template floor (34,64,67) = 0x1AC0; no horizontal neighbour at y=65 |
| Richest 1 | (86,65,64) | **(86,65,64)** | restored; cell air, supported below by the template floor (86,64,64) = 0x1AC0; template block beside it (87,65,64) = 0x1C40 (7232) |
| Richest 2 | (86,65,61) | **(86,65,61)** | restored; cell air, supported below by the template floor (86,64,61) = 0x1AC0; template block beside it (87,65,61) = 0x1800 (6144) |
| Richest 3 | (86,65,67) | **(86,65,67)** | restored; cell air, supported below by the template floor (86,64,67) = 0x1AC0; template block beside it (87,65,67) = 0x1D40 (7488) |
| Smith | (43,65,56) | **(45,65,56)** | Hub top there is y=63; supported below by Hub 0x100 |
| Baker | (43,65,58) | **(45,65,58)** | Hub top there is y=63; supported below by Hub 0x100 |
| Garden | (43,65,60) | **(45,65,60)** | Hub top there is y=63; supported below by Hub 0x100 |
| Fish | (43,65,62) | (43,65,62) | kept; supported below by Hub 0x100 |
| Supplies | (43,65,64) | **(45,65,64)** | Hub top there is y=63; supported below by Hub 0x100 |
| Juice | (79,65,56) | (79,65,56) | kept; supported below by Hub 0x100 |
| Pots | (79,65,58) | (79,65,58) | kept; supported below by Hub 0x100 |
| Lamps | (79,65,60) | **(77,65,59)** | Hub top there is y=63; supported below by Hub 0x100 |
| Hats | (79,65,62) | **(76,65,60)** | Hub top there is y=62; supported below by Hub 0x100 |
| Market | (69,65,67) | (69,65,67) | kept; supported below by Hub 0x100 |

Sign texts: Welcome 1 `Welcome to the / Portal Hub! / It is a work / in
progress.`; Welcome 2 `Write a book called / Home and throw it in / a portal:
that way / leads home.`; Welcome 3 `The wings to the / left and right show /
the 16 newest / worlds.`; Welcome 4 `Be careful: anyone / who finds your Home /
portal can walk / into your home!`; Lost 1/2 `Lost? / Type /help / in chat for
/ the commands.`; Museum 1/2 `The Museum / The newest / paintings signed / by
players.`; Richest 1/2/3 `Richest players / 1st|2nd|3rd / / coins`; Smith,
Baker, Garden, Fish, Juice, Pots, Lamps, Hats `Name / / / `; Supplies
`Supplies / / Potions, books / and arrows`; Market `Market / straight on, /
then right / ^`.

### 6.3 The position probe

`mods/hub_backdrop/tools/check_hall_poi_positions.py` checks every Sign prop at
y 65/66 of the generated Plan against the **effective** joined-Hall world - the
world the client ends up with after `hub_backdrop.frame` places the 2301
template (`place_hall_layout_with`, 8.2):

1. the merged Hub map: `worlds/hub/hall_cells.txt` + `worlds/hub/hub_arena_cells.txt`
   (the server's `block_snapshot_cells`; 675,629 positions, 359,905 of them
   state 0);
2. the 2301 code template `mods/hub_backdrop/tools/hall_2301_template_cells.json`
   (4,519 unique positions from 4,545 writes, last write wins): its cells are
   written only where the world is air (state 0 or absent), so an existing Hub
   cell wins; the template's own 17 `0xCC0` Portal Stand cells are skipped.
   2,374 template cells are written over air;
3. the Portal Stand table `mods/hub_backdrop/native/hall_poi_stands.bin` (HUBP
   v1, 17 cells): written last as live `0xD00` over anything (15 of the 17
   cells are air in the Hub map, 2 overwrite existing Hub cells: `0x40` at
   (75,65,87) and `0x3520` at (73,65,91)).

The Hub cells file already lists every template / stand position as a key (with
state 0 for air), so the effective world has the same 675,629 positions as the
Hub map.

A Sign may stand on the block below it OR be mounted on an adjacent horizontal
block (`x+-1` or `z+-1` at the same y): the 2301 Welcome signs at (65,66,\*)
hang on the template's x=64 plinth (`0x1A40`, 6720) with air below, Lost 2 at
(69,66,70) hangs on the template's block at (70,66,70) (`0x1A40`), and the
Richest signs at (86,65,\*) stand on the template floor with the richest
platform at x=87 beside them. For every Sign prop at y in (65, 66) the probe
checks:

- the sign cell itself is air (state 0) in the effective world;
- support exists: solid at (x, y-1, z) (below) OR a solid horizontal neighbour
  at (x+-1, y, z) / (x, y, z+-1);
- the position is not shared by another Sign prop.

Each line prints the effective state of the sign cell and of the cell below
(`ground`) and the support source (`below@(x,y,z)=state` or
`neighbour@(x,y,z)=state`). Measured facts: the raw Hub plateau whose top is
y=64 is the rounded region x 44..80, z 41..69 (x 41..43 step down to y=63..61,
z=70 is y=62); the first version of the probe checked only that raw Hub map, so
12 of the 21 new signs were moved onto the plaza (x 45..78, z 56..66, 336 free
cells). The effective-world probe puts the six 2301-layout signs (Lost 2,
Museum 1/2, Richest 1/2/3) back at their true 2301 positions, where the placed
2301 template provides the floor / plinth / mounting block. All 21 signs pass:
`checked 21 Sign props at y in (65, 66): 21 OK, 0 FAIL`.

## 7. The generator: `mods/hub_backdrop/tools/build_hall_plan_2801.py`

Stdlib + `pefile` only. Importable without side effects; `main` runs under
`if __name__ == "__main__": sys.exit(main())`.

- **`build(pois_path=DEFAULT_POIS, exe_path=DEFAULT_EXE)`** returns a dict
  with `plan`, `json_bytes`, `gzip_bytes`, `stands_bytes`, `stands`,
  `meta_text`, `counts`.
- **Stock Plan**: `pefile.PE(exe_path, fast_load=True)`, read VA `0x1436DB3CC`
  length `0xCDF4`; assert gzip magic `1f 8b 08` and SHA-256
  `196d69a1e62bdb72c0069bae1b2e190483966e6dee86c3ddcc3cf2f84ecb9c78`;
  `gzip.decompress`; assert 346,225 bytes and SHA-256
  `9642f48add2bcc303cedb825387b349b7bfd92633fce75bfc1e29080ef8e132b`;
  `json.loads`.
- **Validation**: picture `art` index in `0..len(arts)-1`; `side` 1..4; every
  prop/picture/wall position coordinate 0..127; Sign `front` exactly 4 strings;
  prop object key order `kind, y, yaw, wall, var, slots, fuel, t, extra,
  (bottled), (sign), (head)`; stock record key order preserved (deep copy);
  unknown keys rejected; an explicit `cells` list must lie inside `lo`/`size`
  and its RLE must sum to the full volume (air runs included, as in the stock
  Plan).
- **Serialisation**: compact JSON
  `json.dumps(plan, separators=(",", ":"), ensure_ascii=False).encode("utf-8")`
  (no trailing newline); `gzip.compress(json_bytes, compresslevel=9, mtime=0)`;
  `gzip.decompress(gz) == json_bytes` and `json.loads(...) == plan` verified.
- **Portal stands**: `import export_hub_backdrop_cells as hub_cells` (same
  directory) and `hub_cells.encode_table({pos: 0xCC0})`; decoded back with
  `hub_cells.decode_table` and compared with the input set; written to
  `hall_poi_stands.bin`.
- **Outputs and defaults** (all under `mods/hub_backdrop/native/`):
  - `hall_plan_2801.json.gz` - the delivered Plan (1,656 bytes, SHA-256
    `dd725ae7a04085b03f58477a045ec494fd97c68d70a8b5300ef45839c115640d`)
  - `hall_plan_2801.json` - the decompressed JSON bytes (12,025 bytes, SHA-256
    `45f0a4083f08ca41817e28a372a2a8ee97a2d5088bd1df0c616e1cb967f6af9b`)
  - `hall_plan_2801.meta` - one `key=value` per line, ASCII (274 bytes):
    ```
    format=pebble-hub-pois/1
    cells=0
    props=36
    pictures=16
    walls=0
    arts=10
    portal_stands=17
    gzip_bytes=1656
    json_bytes=12025
    gzip_sha256=dd725ae7a04085b03f58477a045ec494fd97c68d70a8b5300ef45839c115640d
    json_sha256=45f0a4083f08ca41817e28a372a2a8ee97a2d5088bd1df0c616e1cb967f6af9b
    ```
    (`cells` = number of non-air cells in the Plan.)
  - `hall_poi_stands.bin` - HUBP v1, 17 cells, 17 runs, 96 bytes, state
    `0xCC0` (SHA-256 `4dc3c279a5d324ef13fb321b892a016b3297cf3a470977114094a3c7eb43b054`).
- **CLI**: `--pois`, `--exe`, `--output`, `--json`, `--stands`, `--meta`,
  `--check`, `--print`. Without `--check`/`--print` it writes the four files and
  verifies each by re-reading it. `--check` rebuilds in memory and compares
  bytes with the files on disk: exit 0 when they match, exit 1 when
  stale/missing.

### Regenerating after editing the placement file

```
python C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\hub_backdrop\tools\build_hall_plan_2801.py
python C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\hub_backdrop\tools\build_hall_plan_2801.py --check
$env:PEBBLE_EXTRA_MODS = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'
cargo build --release --manifest-path mods\native\pebble_native\Cargo.toml
python -m _re.native_check --hook hub_backdrop.hall_plan_data@2801 --hook hub_backdrop.hall_layout@2801
```

The launcher's `native_mods.build_dll()` also re-runs the cargo build
(`include_bytes!` tracks the embedded files).

## 8. The hook: `hub_backdrop.hall_plan_data`

2801 only, in `manifest-2801.json` (the 2301 base manifests carry no entry; all
existing hook ids stay stable).

| field | value |
|---|---|
| id | `hub_backdrop.hall_plan_data` |
| entry | `call` |
| site | `0x141C1570F` (inside the loader closure `0x141C15680..0x141C158D6`) |
| original bytes | `e8bc9ce7fe` (`call 0x140A8F3D0`, the flate2 gzip decoder construction) |
| resume | `0x141C15714` |
| trampoline export | `PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN_DATA` |
| continuation slot | `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN_DATA` (the handler stores the live `0x140A8F3D0`) |
| slot | `PEBBLE_HUB_BACKDROP_PLAN_DECODE = 0x140A8F3D0` (0 = `HALL_PLAN_DECODE_VA_2801`) |
| handler | `pebble_handler_hub_backdrop_hall_plan_data(ctx, client)` |
| counters | `PEBBLE_HUB_BACKDROP_PLAN_DELIVERIES`, `_PLAN_CELLS`, `_PLAN_PROPS`, `_PLAN_PICTURES`, `_PLAN_WALLS`, `_PLAN_ARTS`, `_PLAN_STANDS` |

Handler behaviour:

- `ctx` is null or `(*ctx).rdx` is null -> return `ACTION_RETURN` (`0`), no
  writes, no counters.
- otherwise, with `input = (*ctx).rdx as *mut u64` (the 48-byte descriptor
  `{ptr, len, buf, cap, 0, 0}` at `rsp+0x48`):
  - `input[0] = HALL_PLAN_GZIP.as_ptr()`, `input[1] = HALL_PLAN_GZIP.len()`;
  - `input[2]` and `input[3]` (the client's 0x8000-byte decode buffer pointer
    and capacity, set at `0x141C156EC` / `0x141C156F1`) are left untouched;
  - sets `HALL_PLAN_ACTIVE = true`, `PLAN_DELIVERED = true`, `PLAN_CELLS =
    plan_meta("cells")`, increments `PEBBLE_HUB_BACKDROP_PLAN_DELIVERIES` and
    stores the `_PLAN_CELLS/_PROPS/_PICTURES/_WALLS/_ARTS/_STANDS` counters
    from `HALL_PLAN_META`;
  - resolves the live decoder VA from `PEBBLE_HUB_BACKDROP_PLAN_DECODE`
    (0 -> `0x140A8F3D0`) through `game::va`, returns `ACTION_RETURN` when
    `game::module_base() == 0` or the live address is 0, otherwise stores it in
    `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN_DATA` and returns
    `ACTION_CALL_ORIGINAL`, so the client's trampoline jumps to the real gzip
    decoder with our slice.

`plan_meta(key)` parses `key=<digits>` lines of `HALL_PLAN_META` (0 when absent
or not all digits).

### 8.1 Interaction with the other `hub_backdrop` hooks

- **`hub_backdrop.hall_plan`** (`0x141FFBE63`, `call 0x141003150`): always sets
  `HALL_PLAN_ACTIVE` and increments `PEBBLE_HUB_BACKDROP_PLAN_SKIPS`. It zeroes
  the Plan's six extra Vec lengths (`+0x40` colours, `+0x58` coloured, `+0x70`
  props, `+0x88` arts, `+0xA0` pictures, `+0xB8` walls at `0x142DD3238`) only
  when our Plan was NOT delivered (`plan_extras_should_clear(delivered,
  cleared) == !delivered && !cleared`) - the stock fallback. If our Plan was
  delivered and carries cells (`PLAN_CELLS != 0`), it resolves the live cell
  writer (`PEBBLE_HUB_BACKDROP_WRITE`, 0 -> `0x141003150`) into
  `PEBBLE_ORIGINAL_HUB_BACKDROP_HALL_PLAN` and returns
  `ACTION_CALL_ORIGINAL`; otherwise `ACTION_RETURN`.
- **`hub_backdrop.hall_plan_lights`** (`0x141FFC618`, `call 0x141003150`):
  unchanged - always `ACTION_RETURN`, increments
  `PEBBLE_HUB_BACKDROP_PLAN_LIGHT_SKIPS`.
- **`hub_backdrop.hall_portal_stands`** (`0x1403B434F`, `call 0x141004BB0`):
  unchanged - always `ACTION_RETURN`, increments
  `PEBBLE_HUB_BACKDROP_STAND_SKIPS`.
- **`hub_backdrop.frame`** (`0x14041A820`): unchanged spawn/camera/Night Vision;
  once the client is in the Hall (`client+0x40D0 == 1`) for 10 frames and the
  Plan hooks ran, `place_hall_template` calls `place_hall_layout_with`.

### 8.2 Placement split, stands table and cell precedence

`place_hall_layout_with(template, stands: Option<&[u8]>, current, write) ->
(usize, usize)`:

1. invalid template -> `(0, 0)`; `stands` is `Some` and an invalid HUBP v1 table
   -> `(0, 0)`;
2. template cells with state != `PORTAL_STAND_TEMPLATE_STATE` (`0xCC0`) are
   written in template order only where `current(cell)` is `Some(0)` (air) -
   non-air server snapshot cells win;
3. when `stands` is `Some(table)`: the template's own `0xCC0` cells are skipped
   and every cell of `table` is written last as `PORTAL_STAND_LIVE_STATE`
   (`0xD00`) regardless of `current` (portal stands always exist, even over an
   existing server cell);
4. when `stands` is `None`: the template's own `0xCC0` cells are written as
   `0xD00` and the result equals `place_hall_2301_with` (returns `(cells, 0)`).

`place_hall_template(world)` uses `HALL_2301_TABLE` and
`Some(HALL_POI_STANDS)`, calls the finish `0x141007860`, increments
`PEBBLE_HUB_BACKDROP_HALL_PLACES`, stores `PEBBLE_HUB_BACKDROP_HALL_CELLS =
template cells written` and `PEBBLE_HUB_BACKDROP_HALL_STANDS = stands written`,
and returns `Some(total)`. With the default Hub snapshot and our default table:
4,502 template cells + 17 stands = 4,519 writes on an all-air world (the live
snapshot skips server-owned cells, the stands always go in).

The embedded stands table `HALL_POI_STANDS` is the 17-cell 2301 ring
(`PEBBLE_HUB_BACKDROP_HALL_STANDS` = 17, state stored `0xCC0`, written live
`0xD00`). The stock 2801 Plan's own ring (x 45..83, y 65..67, z 82..97) is
never delivered by default (`cells: "empty"`), and the realm-enter loop that
would write it is still skipped by `hub_backdrop.hall_portal_stands`.

Test seams in `mod.rs`: `pebble_test_hub_backdrop_place(write: u64) -> u64`
(runs `place_hall_layout_with(HALL_2301_TABLE, Some(HALL_POI_STANDS), |_|
Some(0), ...)` with a caller-given writer or the recording writer, returns the
total writes) and `pebble_test_hub_backdrop_reset_plan()` (resets
`PLAN_DELIVERED`, `PLAN_CELLS`, `PLAN_EXTRAS_CLEARED`).

## 9. Verification results

All commands were run from
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` with
`$env:PEBBLE_EXTRA_MODS = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'`.

### 9.1 Generator and probe

```
cd C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server
python mods\hub_backdrop\tools\build_hall_plan_2801.py --check
```

```
build_hall_plan_2801: all 4 generated files match the build
props: Sign=27 Trophy=9 (total 36)
pictures=16 walls=0 arts=10 cells=0 portal_stands=17 (runs 17)
gzip: 1656 bytes sha256 dd725ae7a04085b03f58477a045ec494fd97c68d70a8b5300ef45839c115640d
json: 12025 bytes sha256 45f0a4083f08ca41817e28a372a2a8ee97a2d5088bd1df0c616e1cb967f6af9b
```

Exit code 0.

```
python mods\hub_backdrop\tools\check_hall_poi_positions.py
```

```
plan: C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\hub_backdrop\native\hall_plan_2801.json
hub: C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\worlds\hub (675629 positions merged from hall_cells.txt + hub_arena_cells.txt)
template: C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\hub_backdrop\tools\hall_2301_template_cells.json (4519 positions, 17 0xCC0 skipped, 2374 written over air)
stands: C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\hub_backdrop\native\hall_poi_stands.bin (17 cells written as 0xd00)
effective world: 675629 positions (Hub + template + stands)
prop[ 6] Sign 'Welcome to the'       at (65,66,61) cell=0x0 ground=0x0 support=neighbour@(64,66,61)=0x1a40 OK
prop[ 7] Sign 'Write a book called'  at (65,66,67) cell=0x0 ground=0x0 support=neighbour@(64,66,67)=0x1a40 OK
prop[ 8] Sign 'The wings to the'     at (65,66,59) cell=0x0 ground=0x0 support=neighbour@(64,66,59)=0x1a40 OK
prop[ 9] Sign 'Be careful: anyone'   at (65,66,69) cell=0x0 ground=0x0 support=neighbour@(64,66,69)=0x1a40 OK
prop[10] Sign 'Lost?'                at (69,66,58) cell=0x0 ground=0x0 support=neighbour@(70,66,58)=0x1a40 OK
prop[11] Sign 'Lost?'                at (69,66,70) cell=0x0 ground=0x0 support=neighbour@(70,66,70)=0x1a40 OK
prop[12] Sign 'The Museum'           at (34,65,61) cell=0x0 ground=0x1ac0 support=below@(34,64,61)=0x1ac0 OK
prop[13] Sign 'The Museum'           at (34,65,67) cell=0x0 ground=0x1ac0 support=below@(34,64,67)=0x1ac0 OK
prop[14] Sign 'Richest players'      at (86,65,64) cell=0x0 ground=0x1ac0 support=below@(86,64,64)=0x1ac0 OK
prop[15] Sign 'Richest players'      at (86,65,61) cell=0x0 ground=0x1ac0 support=below@(86,64,61)=0x1ac0 OK
prop[16] Sign 'Richest players'      at (86,65,67) cell=0x0 ground=0x1ac0 support=below@(86,64,67)=0x1ac0 OK
prop[17] Sign 'Smith'                at (45,65,56) cell=0x0 ground=0x100 support=below@(45,64,56)=0x100 OK
prop[18] Sign 'Baker'                at (45,65,58) cell=0x0 ground=0x100 support=below@(45,64,58)=0x100 OK
prop[19] Sign 'Garden'               at (45,65,60) cell=0x0 ground=0x100 support=below@(45,64,60)=0x100 OK
prop[20] Sign 'Fish'                 at (43,65,62) cell=0x0 ground=0x100 support=below@(43,64,62)=0x100 OK
prop[21] Sign 'Supplies'             at (45,65,64) cell=0x0 ground=0x100 support=below@(45,64,64)=0x100 OK
prop[22] Sign 'Juice'                at (79,65,56) cell=0x0 ground=0x100 support=below@(79,64,56)=0x100 OK
prop[23] Sign 'Pots'                 at (79,65,58) cell=0x0 ground=0x100 support=below@(79,64,58)=0x100 OK
prop[24] Sign 'Lamps'                at (77,65,59) cell=0x0 ground=0x100 support=below@(77,64,59)=0x100 OK
prop[25] Sign 'Hats'                 at (76,65,60) cell=0x0 ground=0x100 support=below@(76,64,60)=0x100 OK
prop[26] Sign 'Market'               at (69,65,67) cell=0x0 ground=0x100 support=below@(69,64,67)=0x100 OK
checked 21 Sign props at y in (65, 66): 21 OK, 0 FAIL
```

Exit code 0.

Negative check of the probe (a copy of the Plan with Lost 2 moved back to the
unsupported (69,66,66) and Museum 2 duplicated onto Museum 1's position): exit
code 1, `prop[11] Sign 'Lost?' at (69,66,66) cell=0x0 ground=0x0 support=none
FAIL - no support: air below and no solid horizontal neighbour (x+-1, z / x,
z+-1 at the same y)`, `prop[13] Sign 'The Museum' at (34,65,61) ...
FAIL - duplicate position with Sign prop #12`, final line
`checked 21 Sign props at y in (65, 66): 19 OK, 2 FAIL`.

### 9.2 Rust unit tests and build

```
cargo test --release hub_backdrop --manifest-path mods\native\pebble_native\Cargo.toml
```

```
    Finished `release` profile [optimized] target(s) in 26.09s
     Running unittests src\lib.rs (mods\native\pebble_native\target\release\deps\pebble_native-9045d08d0570e2c2.exe)
running 24 tests
test result: ok. 24 passed; 0 failed; 0 ignored; 0 measured; 483 filtered out; finished in 0.02s
     Running tests\contract.rs (mods\native\pebble_native\target\release\deps\contract-4eb1c566113d1443.exe)
running 0 tests
test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 2 filtered out; finished in 0.00s
```

Exit code 0 (24 passed; 8 more than the previous 16: the 7 new Plan/stand/
placement tests and the new custom-stands test). Note
`cargo test --release hub_backdrop` runs from the repo root, where no
`rust-toolchain.toml` exists, so it uses the default rustc (1.99.1); the
generator/launcher build inside the crate directory (9.3) uses the pinned 1.100.1
from `mods/native/pebble_native/rust-toolchain.toml`.

```
cargo build --release --manifest-path mods\native\pebble_native\Cargo.toml
```

```
    Finished `release` profile [optimized] target(s) in 6.62s
```

Exit code 0.

### 9.3 Native differential check

```
python -m _re.native_check --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801 --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.hall_portal_stands@2801 --hook hub_backdrop.hall_plan_data@2801 --hook hub_backdrop.hall_layout@2801
```

(The launcher's `native_mods.build_dll()` first runs `cargo build --release` in
the crate directory and prints warnings; then the harness prints:)

```
hub_backdrop.cells@2801: 2 case(s), compare ['hash', 'writes', 'cells'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  the server's Hub, through the recorder hash       150213162316 150213162316 PASS
  the server's Hub, through the recorder writes     350302       350302       PASS
  the server's Hub, through the recorder cells      315724       315724       PASS
  the embedded table, through a writer hash       150213162316 150213162316 PASS
  the embedded table, through a writer writes     350302       350302       PASS
  the embedded table, through a writer cells      315724       315724       PASS
hub_backdrop.frame@2801: 6 case(s), compare ['flags', 'spawn', 'camera'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  stock menu spawn, one frame  flags      (3,)         (3,)         PASS
  stock menu spawn, one frame  spawn      (70.70529937 (70.70529937 PASS
  stock menu spawn, one frame  camera     (67.70529937 (67.70529937 PASS
  stock menu spawn, 450 frames flags      (3, 0, 0, 0, (3, 0, 0, 0, PASS
  stock menu spawn, 450 frames spawn      (70.70529937 (70.70529937 PASS
  stock menu spawn, 450 frames camera     (67.70529937 (67.70529937 PASS
  already the Hub spawn, 450 frames flags      (2, 0, 0, 0, (2, 0, 0, 0, PASS
  already the Hub spawn, 450 frames spawn      (70.70529937 (70.70529937 PASS
  already the Hub spawn, 450 frames camera     (0.0, 0.0, 0 (0.0, 0.0, 0 PASS
  a realm's own spawn, 450 frames flags      (0, 0, 0, 0, (0, 0, 0, 0, PASS
  a realm's own spawn, 450 frames spawn      (4.5, 65.0,  (4.5, 65.0,  PASS
  a realm's own spawn, 450 frames camera     (0.0, 0.0, 0 (0.0, 0.0, 0 PASS
  null client                  flags      (0,)         (0,)         PASS
  null client                  spawn      (0.0, 0.0, 0 (0.0, 0.0, 0 PASS
  null client                  camera     (0.0, 0.0, 0 (0.0, 0.0, 0 PASS
  Hub spawn x, another z       flags      (0, 0, 0)    (0, 0, 0)    PASS
  Hub spawn x, another z       spawn      (70.70529937 (70.70529937 PASS
  Hub spawn x, another z       camera     (0.0, 0.0, 0 (0.0, 0.0, 0 PASS
hub_backdrop.hall_plan@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  stock Plan cell write        action     0            0            PASS
  stock Plan cell write        hook_va    5402246755   5402246755   PASS
  stock Plan cell write        manifest_original e8e87200ff   e8e87200ff   PASS
  stock Plan cell write        exe_original e8e87200ff   e8e87200ff   PASS
  stock Plan cell write        counter_delta 1            1            PASS
  null context                 action     0            0            PASS
  null context                 hook_va    5402246755   5402246755   PASS
  null context                 manifest_original e8e87200ff   e8e87200ff   PASS
  null context                 exe_original e8e87200ff   e8e87200ff   PASS
  null context                 counter_delta 1            1            PASS
hub_backdrop.hall_plan_lights@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  stock Plan cell write        action     0            0            PASS
  stock Plan cell write        hook_va    5402248728   5402248728   PASS
  stock Plan cell write        manifest_original e8336b00ff   e8336b00ff   PASS
  stock Plan cell write        exe_original e8336b00ff   e8336b00ff   PASS
  stock Plan cell write        counter_delta 1            1            PASS
  null context                 action     0            0            PASS
  null context                 hook_va    5402248728   5402248728   PASS
  null context                 manifest_original e8336b00ff   e8336b00ff   PASS
  null context                 exe_original e8336b00ff   e8336b00ff   PASS
  null context                 counter_delta 1            1            PASS
hub_backdrop.hall_portal_stands@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  stock Plan cell write        action     0            0            PASS
  stock Plan cell write        hook_va    5372592975   5372592975   PASS
  stock Plan cell write        manifest_original e85c08c500   e85c08c500   PASS
  stock Plan cell write        exe_original e85c08c500   e85c08c500   PASS
  stock Plan cell write        counter_delta 1            1            PASS
  null context                 action     0            0            PASS
  null context                 hook_va    5372592975   5372592975   PASS
  null context                 manifest_original e85c08c500   e85c08c500   PASS
  null context                 exe_original e85c08c500   e85c08c500   PASS
  null context                 counter_delta 1            1            PASS
hub_backdrop.hall_plan_data@2801: 2 case(s), compare ['action', 'hook_va', 'manifest_original', 'exe_original', 'counter_delta', 'delivered_sha256', 'delivered_len', 'buffer_untouched'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  stock Plan decoder input     action     1            1            PASS
  stock Plan decoder input     hook_va    5398157071   5398157071   PASS
  stock Plan decoder input     manifest_original e8bc9ce7fe   e8bc9ce7fe   PASS
  stock Plan decoder input     exe_original e8bc9ce7fe   e8bc9ce7fe   PASS
  stock Plan decoder input     counter_delta 1            1            PASS
  stock Plan decoder input     delivered_sha256 dd725ae7a040 dd725ae7a040 PASS
  stock Plan decoder input     delivered_len 1656         1656         PASS
  stock Plan decoder input     buffer_untouched True         True         PASS
  null context                 action     0            0            PASS
  null context                 hook_va    5398157071   5398157071   PASS
  null context                 manifest_original e8bc9ce7fe   e8bc9ce7fe   PASS
  null context                 exe_original e8bc9ce7fe   e8bc9ce7fe   PASS
  null context                 counter_delta 0            0            PASS
  null context                 delivered_sha256                           PASS
  null context                 delivered_len 0            0            PASS
  null context                 buffer_untouched True         True         PASS
hub_backdrop.hall_layout@2801: 1 case(s), compare ['hash', 'cells', 'stands', 'total'] [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native/native_check.py]
  case                         field      expected     native       result
  the embedded 2301 template plus our Portal Stand table hash       149035237830 149035237830 PASS
  the embedded 2301 template plus our Portal Stand table cells      4502         4502         PASS
  the embedded 2301 template plus our Portal Stand table stands     17           17           PASS
  the embedded 2301 template plus our Portal Stand table total      4519         4519         PASS
result: PASS
```

Exit code 0. The harness truncates displayed values to 12 characters; the
compared full values are equal: the FNV-1a hash of `hall_layout@2801` is
`14903523783023172009` (`0xced3f3eb1cae99a9`), and the delivered gzip SHA-256
(`delivered_sha256` of `hub_backdrop.hall_plan_data@2801`) is
`dd725ae7a04085b03f58477a045ec494fd97c68d70a8b5300ef45839c115640d`.

The 2301 path is unchanged:

```
python -m _re.native_check --hook hub_backdrop.cells --hook hub_backdrop.frame
```

```
result: PASS
```

Exit code 0 (cells 2 cases, frame 6 cases, all PASS).

### 9.4 Launcher dry run (2801, `--native-mods all`)

```
python -m mods.clientside.src.launcher --dry-run --build 2801 --game "C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe" --native-mods all
```

```
Verified 131 patches from 21 mod(s), skipped 1
caves 2801: 23 runtime-verified, 0 proposed
native: 59 hooks from 24 mods; byte patches: 131
```

Exit code 0; the `hub_backdrop` hook lines are:

```
native hook hub_backdrop.cells at 0x140C4B04F -> PEBBLE_TRAMP_HUB_BACKDROP_CELLS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.frame at 0x14041A820 -> PEBBLE_TRAMP_HUB_BACKDROP_FRAME (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan at 0x141FFBE63 -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan_lights at 0x141FFC618 -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN_LIGHTS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_portal_stands at 0x1403B434F -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PORTAL_STANDS (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
native hook hub_backdrop.hall_plan_data at 0x141C1570F -> PEBBLE_TRAMP_HUB_BACKDROP_HALL_PLAN_DATA (omits: none) [PEBBLE_EXTRA_MODS: mods/hub_backdrop/native]
```

### 9.5 `_re.test_build_2801`

```
python -m unittest _re.test_build_2801
```

```
Ran 10 tests in 9.988s

OK
```

Exit code 0 (expected native hook count updated 58 -> 59).

## 10. Open gaps and limitations

- **The leaderboard runtime updater `0x14041A820` is still pinned to the stock
  2801 coordinates** (trophies at (56/72,69,57), (50/78,69,60), (46/82,69,66);
  PlayerHead at Trophy + (0,1,0); sign text at Trophy + (0,-2,+1)). Moving the
  six stock leaderboard trophies/signs in `hall_pois_2801.json` builds them at
  the new place but the runtime updater will still look at the stock
  coordinates and silently skip if nothing is there. This is why the default
  keeps stock 0..5 of Sign and Trophy at their stock positions.
- **Picture `a` semantics are unverified**: we use `side 4` on the west inner
  face and `side 2` on the east inner face because that is the stock 2801
  pattern (stock picture at x=100 inside the west wall has a=4, at x=112 inside
  the east wall has a=2). Whether `a` is an orientation or a wall side has not
  been proven live.
- **The 2301 museum room has no east wall above the floor** (only the corner
  pillars at z=55/73 and the open entrance between x=36 pillars at z=58/70), so
  the east group of pictures is on the interior cell x=34 next to the x=35 room
  boundary. Whether the pictures render against a wall there is unverified.
- **Not implemented on 2301**: the 2301 client has no Plan blob (its Hall is
  code-built by `0x140DB1780`); this delivery hook is 2801 only and the 2301
  manifests and code path are untouched.
- **Live run: unverified.** Attempted 2027-01-01 07:14; the game slot was busy
  (`Pebble.exe` pid 30980, the user's own game, and
  `C:\Users\User\AppData\Local\Temp\opencode\game-launch.lock` containing
  `launcher pid 15528 started 2027-01-01T05:11:19`), so no game was launched.
  The prepared live script (slot check, hooks-54 list = native-mods-53.txt +
  `hub_backdrop.hall_plan_data`, bglogin.join_world, Frida counter/Plan reads,
  bglogin.screenshot every ~5 s) is at
  `C:\Users\User\AppData\Local\Temp\opencode\poi-live\live_poi.py`. Expected
  live counters when it runs: `PEBBLE_HUB_BACKDROP_PLAN_DELIVERIES = 1`,
  `_PLAN_PROPS = 36`, `_PLAN_PICTURES = 16`, `_PLAN_WALLS = 0`, `_PLAN_ARTS =
  10`, `_PLAN_CELLS = 0`, `_PLAN_STANDS = 17`, `_HALL_PLACES = 1`,
  `_HALL_STANDS = 17`.
- **Toolchain note**: `cargo build --release --manifest-path
  mods\native\pebble_native\Cargo.toml` from the repo root uses the default
  rustc (1.99.1) because `rust-toolchain.toml` lives inside the crate
  directory; building/generating from inside `mods\native\pebble_native`
  (which `native_mods.build_dll()` does) uses the pinned 1.100.1. Both produce a
  working DLL; the last build wins on disk.
- **A running Pebble client holds the previously loaded `pebble_native.dll`**:
  if a game is running while you rebuild, the linker can fail with `permission
  denied` on the old output file. The old loaded image was renamed aside
  (`pebble_native.dll.locked-by-running-game`) so the build could proceed; no
  game was launched or stopped by this pass.

### 2301 port notes (not implemented)

The 2301 Hall is code-built by `0x140DB1780..0x140DB3EEF` (`0x276F` bytes, kind
3 of `0x140D79EA0`) and every POI position is an immediate in it:

- Welcome signs x4 at (65,66,61) / (65,66,67) / (65,66,59) / (65,66,69),
  built by `0x140DB1410` (`hub_0x140db1780.c:362-461`);
- Lost signs x2 at (69,66,58) / (69,66,70) (`:609-642`);
- Museum signs x2 at (34,65,61) / (34,65,67) (`:643-733`);
- Richest loop `v105=0..2` (`:498-608`) calls `0x140DB0E90` (text; rank strings
  `0x142DD6944` / `0x142DD6947` / `0x142DD694A`, "Richest players"
  `0x142DD694D`, `"\xc0\x06 coins"` `0x142DD695C`; also called by the 2301
  per-frame updater `0x140377330` at `0x140378560`) and `0x140DB1410` (sign),
  pushes Trophy stands at (88,68,64) / (88,67,61) / (88,67,67) and signs at
  (86,65,64) / (86,65,61) / (86,65,67);
- 17 `0xCC0` portal stands at `:896-946` (y 65, x 53..75, z 37..91, including
  Home at (64,65,64)); the realm-enter loop `0x14030F390` calls
  `sub_1419256B0(world+0x3A80, &cell, 0xCC0, 1)` at
  `realm_enter_14030f390.c:824`;
- arrival pose `(67.5, 65.0, 64.5, -pi/2)` at `0x142DC6AC0` (`:964`).

What a port would need: hook `0x140DB1780` (or the kind-3 call `0x140D7AEBD`)
and rebuild the world with our own cells via `0x141923C50`, plus push our own
`0xD8` prop records into the world result's prop Vec (layout `{pos 12 bytes,
pad 4, 0xC8 sign}` as at line 572), or patch the ~40 immediate coordinate
constants in the 10 KB function and the runtime updater; `0x140DB1410` can be
hooked to rewrite text, but positions are written by the caller after it
returns.

Conclusion: not a one-line table, so not implemented.

## Live verification (2027-01-01, after the offline checks above)

Two 2801 runs with the 54-hook list (`user-launch\native-mods-54.txt`: the
launcher's 53 hooks plus `hub_backdrop.hall_plan_data`; the five
`hub_preview.*` hooks stay out), read from the DLL's exported counters:

| run | account | PLAN_DELIVERIES | PLAN_PROPS | PLAN_PICTURES | PLAN_ARTS | PLAN_STANDS | PLAN_SKIPS | PLAN_LIGHT_SKIPS | STAND_SKIPS | HALL_PLACES | HALL_CELLS | HALL_STANDS | alive |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 07:29 | `poihub1` (fresh profile, `.hub` from the Home) | 1 | 36 | 16 | 10 | 17 | 0 | 17 | 17 | 1 | 1134 | 17 | yes, 25 s in the Hall, screenshot `Temp\opencode\live-poihub1\shots\hall.png` (a sign post and a portal frame stand where the player lands) |
| 07:33 | the launcher's account `test` (Hall at sign-in) | 1 | 36 | 16 | - | - | - | - | - | 1 | - | 17 | yes, 2 min after the join; the lookup guard fired 188 times (`PEBBLE_LOOKUP_GUARD_DBG_NULL`), no fault record |

The Plan counters equal the generator's meta (27 Sign + 9 Trophy props, 16
pictures, 10 arts, 17 stands); the stock Portal Stand ring and the stock Plan's
cell and light writes were skipped as before (`STAND_SKIPS 17`,
`PLAN_LIGHT_SKIPS 17`), and the 2301 template was placed (`HALL_PLACES 1`,
`HALL_CELLS 1134`). `PLAN_SKIPS` is 0 because our Plan carries no cells, so
the client's own cell writer runs over an empty list. The look of the placed
signs and pictures (text, facing, whether every sign stands on solid ground)
has not been compared picture by picture with the 2301 Hall yet.
