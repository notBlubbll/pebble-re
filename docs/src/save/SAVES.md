# Local files and save formats

Everything Pebble keeps on disk under `%APPDATA%\Pebble`, plus the formats an agent
is likely to parse: the settings file, the plain-text notes, the update tree and the
offline world save. Wire-level data (what a server owns) is in `docs/protocol/PROTOCOL.md`; deep
detail on the updater is in `docs/src/game/DISTRIBUTION.md`, on the account files in
`docs/server/LOGIN.md`, and on world generation/save-layer blocks in `docs/src/world/WORLD.md`.

- **Current target (build `2026121602`)**: `Pebble.exe` at
  `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`, PE32+ x86_64,
  45,645,824 bytes (`0x2B88000`), image base `0x140000000`, SHA256
  `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`
  (verified; `README.md:7-9`). Installed assets are
  `D:\Users\Administrator\AppData\Local\Programs\Pebble\assets`.
- **Historical baseline (build `2026121203`)**: `Pebble.exe`, SHA256
  `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`
  (`README.md:11-14`). The 2026121207 addresses and the live values below are kept as
  historical notes: the README states that docs still citing 2026121207 addresses are
  the historical baseline, not the current map.
- Live files were captured on this machine on 2026-12-13 from installed build
  `2026121204`; the `startup.txt`/`gpu.txt`/`settings.json` contents below are that
  snapshot (historical). Binary literals are cited as file offsets, with the 1602 VA
  added where it was re-verified in the 1602 image; function evidence is cited as
  Ghidra entry points (`FUN_@0x…`, VA with image base `0x140000000`) and is 1207-era
unless stated otherwise.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Local save layout is **unchanged** in build `2026122001` (`PEBBLE_SAVES`,
`settings.json`, `player.json`, `world.bin.gz`, `dims.json` all still
literals). `settings.json` gains four keys: `connected_textures`,
`texture_overlays`, `pixel_actors`, `controller`. The offline `PlayerSave`
record grew 39 -> 43 elements (`balloon_posts`, `carvings`, `fence_lines`,
`leads`). A 2001 save was not available, so this is static evidence only.
Details: [`docs/builds/2001/protocol-formats-saves.md`](../../builds/2001/protocol-formats-saves.md).

## 1. `%APPDATA%\Pebble` layout

Historical live snapshot (2026-12-13, installed build `2026121204`; files only, plus
directories):

```
%APPDATA%\Pebble\
  settings.json            1036 B   JSON
  gpu.txt                    26 B   text
  startup.txt               632 B   text log
  music-history.txt         751 B   text
  crash-sent.txt             17 B   text
  multiplayer\
    account-65c25646cc2aa53bca16e2a3d7e22f29f73f4cc23fa599476262f1a7dfa1be96.json   93 B
    account-e85b92f54a2a44165f89390310a98dc747045130fd62906c0b00458838a15265.json   93 B
    install-id               32 B   text
  updates\
    update.lock               0 B
    2026121204\
      .ready                 text ("2026121204")
      Pebble\
        Pebble.exe  assets\  README.txt
```

`crash.txt` is not present here because nothing has crashed; it is written only on a
crash (`README.txt:19-21`). There is no separate `saves` subdirectory on this machine
(`Test-Path %APPDATA%\Pebble\saves` → `False`); the saves root is the Pebble folder
itself (section 2).

## 2. Where the saves live

`startup.txt` is authoritative for the running build: it prints the saves root. The
line below is from the historical 2026121204 snapshot:

```
[  0.01s] saves: C:\Users\User\AppData\Roaming\Pebble
```

The path is overridable with the environment variable `PEBBLE_SAVES`. In the 1602 image
`PEBBLE_SAVES` occurs at VA `0x14251218B` (file offset `0x251098B`), in a cluster with
`PEBBLE_PACK_DIR`, `PEBBLE_CEM_DIR`, `packs`, `local`, `APPDATA`, `.saves` and
`src/worldgen.rs`, and again at VA `0x1425ECDB8` (file offset `0x25EB5B8`) next to
`--resume` and `src/main.rs`. The exact join is still **unverified**. The historical 1207
string run at file offset `0x215c710` is exactly (hex-dumped):

```
PEBBLE_SAVES APPDATA Pebble .saves
50 45 42 42 4c 45 5f 53 41 56 45 53 41 50 50 44 41 54 41 50 65 62 62 6c 65 2e 73 61 76 65 73 00
```

i.e. `PEBBLE_SAVES` + `APPDATA` + `Pebble` + `.saves` concatenated, and `0x2e` is a
literal dot. In the 1207 baseline the same block also appears at `0x212f4e0` next to the
world-code alphabet `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` and `src/main.rs` (in 1602 the
alphabet is still present next to `gz.tmp`). `docs/src/game/DISTRIBUTION.md:36-38`
describes the `.saves` component as an "extension"; the exact join it performs is
**unverified**. What the historical snapshot shows: the running 2026121204 build used
`%APPDATA%\Pebble` as its saves root (startup.txt), and `PEBBLE_SAVES` overrides it
(1207 functions `FUN_140aacb60`, `FUN_140ab1430` reference the literal). The 1602
overrides were not re-verified.

## 3. `settings.json`

Plain JSON, pretty-printed with two-space indent and CRLF line endings, written whole
(every field is present, including `null`). Loader evidence (1207 baseline): `FUN_140d1b280
@0x140d1b280` (2,686 bytes) formats a 13-byte literal at VA `0x142156fa0`
(`settings.json`, file offset `0x21555a0`) onto the config dir; a second function
`FUN_140d1bd80` references the same literal. In 1602 the `settings.json` literal is at
VA `0x142511D28` (file offset `0x2510528`); the loader functions were not re-verified.

Field list and order come from the serde field-name runs in the binary. In 1602 both
runs start `graphicschunksfov…` at VA `0x14237D1D0` (file offset `0x237B9D0`) and
`0x142657C78` (file offset `0x2656478`); the first contains `clouds` and also
`keybinds`, `hide_chat`, `hide_paintings`, `hide_signs` and
`skip_multiplayer_notice`, while the second has no `clouds` but continues into
the `character` sub-fields. A live 1602 `settings.json` was captured in the
local test profile: `skip_multiplayer_notice` is a JSON boolean; setting it to
`true` makes the client skip the multiplayer notice, and the live file was
written with the same field layout and CRLF formatting as earlier builds. The
historical 1207 runs were at file offsets `0x1f37315` and `0x21534eb`.
Types and values below are from the live 2026-12-13 file; `default` is **not recovered**
from the binary - the live file is a user profile, not a defaults dump.

| key | JSON type | live value (2026-12-13, build `2026121204`, historical) | notes |
|---|---|---|---|
| `graphics` | string enum | `"Low"` | variants `Low`/`Medium`/`High` (`0x1f1903a`, `0x21534eb`) |
| `chunks` | int | `5` | UI label "Render Distance" |
| `fov` | float | `70.0` | |
| `lighting` | int | `3` | UI "Lighting Size" |
| `ao` | float | `1.0` | UI "Corner Shading" |
| `brightness` | float | `1.4000001` | |
| `gui_scale` | int | `0` | |
| `sensitivity` | float | `2.0882716` | |
| `volume` | float | `0.8` | |
| `music` | float | `0.92` | |
| `bobbing` | bool | `true` | UI "View Bobbing" |
| `clouds` | bool | `false` | UI "Painted Clouds"; in the `0x21534eb` run only |
| `tree_sway` | bool | `true` | |
| `ambient_life` | bool | `true` | |
| `font` | string enum | `"Crisp"` | variants `Pixel`/`Crisp` (`0x1f190ff`) |
| `vsync` | bool | `true` | |
| `fullscreen` | bool | `false` | |
| `invert_y` | bool | `false` | UI "Invert Mouse" |
| `smooth_look` | float | `0.05` | UI "Camera Smoothing" |
| `motion_blur` | float | `0.0` | |
| `player_name` | string | `"Player"` | |
| `character` | object | see below | 13 fields |
| `character_customized` | bool | `true` | |
| `chat_filters` | int | `0` | filter flags; bit meanings unverified |
| `voice_mode` | string enum | `"Off"` | variants `Off`/`PushToTalk`/`OpenMic` (`0x21534eb`) |
| `microphone_volume` | float | `1.0` | |
| `other_voices_volume` | float | `1.0` | |
| `microphone_device` | string? | `null` | optional device name |
| `chat_everyone` | bool | `true` | |
| `chat_friends` | bool | `false` | |
| `voice_muted` | bool | `false` | |
| `muted` | array of strings | `[]` | muted player list |
| `chest_sizes` | array of strings | `["3x2","2x2","2x1"]` | which chest shapes join; values are the `/chests` shapes `2x1|3x1|2x2|3x2` |
| `control_tips` | bool | `true` | |

### 3.1 Character block

`character` is a nested object with 13 fields in this order:

| key | type | live value | variant labels found in the binary |
|---|---|---|---|
| `eye_shape` | int | `1` | "Eye shape" |
| `ear_size` | int | `2` | "Ear size" |
| `nose_size` | int | `2` | "Nose size" |
| `eye_color` | int | `3` | Dark brown, Hazel, Amber, Green, Blue, Gray, Violet |
| `hair_color` | int | `4` | Black, Chestnut, Blond, Rose, Teal, Plum |
| `skin_color` | int | `3` | Peach, Sand, Olive, Golden, Umber, Deep brown, Deep umber |
| `hair_type` | int | `4` | Cropped, Side sweep, Curls, Long, Shaved, Spikes, Mohawk (7) |
| `shirt_color` | int | `2` | Fern, Burgundy, Indigo, Ochre, Charcoal, Linen |
| `boot_color` | int | `4` | six entries in the same list family |
| `brows` | int | `0` | None, Thin, Bushy, Unibrow |
| `mouth` | int | `4` | Smile, Frown, Smirk, Open (`Flat` also appears) |
| `left_handed` | bool | `false` | |
| `beard` | int | `0` | Short, Stubbly, Mutton chops, Goatee |

The variant lists are contiguous literals around `0x1f26a00` and `0x1f267e0` (1207;
not re-located in 1602); index → label mapping is the list order (interpretation).
`FUN_140d1b280` clamps two byte
enum fields after deserialising (`if (2 < b) b = 0;` and `if (6 < b) b = 0;`), which is
consistent with a 3-variant and a 7-variant enum above.

### 3.2 The two field-name runs

There are two serde field-name runs in the target that both start
`graphicschunksfov…`:

- `0x1f37315` - **no** `clouds` field.
- `0x21534eb` - includes `clouds` (between `bobbing` and `tree_sway`), directly after
  the literal `Settings` and the enum words `Off PushToTalk OpenMic Low Medium High`.

In 1602 the equivalent pair is `0x14237D1D0` (contains `clouds`, after `Settings` and
`keybinds`) and `0x142657C78` (no `clouds`). The enum words were not re-located in 1602.

Direct code references to the run starts were not resolved (no instruction operand
points at them), so which struct owns which run is **unverified**. The live
`settings.json`, written by build `2026121204`, contains `"clouds": false`, so the
persisted schema of the running build has it.

Build 2001 adds four settings fields: `connected_textures`, `texture_overlays`,
`pixel_actors`, `controller`. They appear in the 2001 settings serde run
(`keybinds graphics connected_textures texture_overlays ... pixel_actors ... controller`),
which sits right before `struct Inventory with 22 elements` in the metadata pool.
Types are not re-derived; a reader that ignores unknown keys is unaffected, and
older clients ignore the extra keys the same way.

## 4. Plain-text and JSON files

### 4.1 `gpu.txt`

Backend pinning and build gate, parsed by `gpu_txt_parse_directives` (`0x140b0e270`,
1207). Directives (`_re/FINDINGS.md:67-70`, `docs/src/game/DISTRIBUTION.md:71-87`): `use <backend>`,
`trying <backend>`, `bad <backend>`, `build <int>`; backends are
`dx12|vulkan|metal|gl|software` (`0x140ab7de0`, 1207). In 1602 `gpu.txt` is at VA
`0x14256C910` (file `0x256B110`) next to `HOME`, `USER` and `startup.txt`; `PEBBLE_GPU` is
at `0x14256C581` and `WGPU_BACKEND` at `0x14256C58B`/`0x14279CD58`. Historical live
content (26 B, build `2026121204`):

```
build 2026121204
bad dx12
```

The `build` line matches the running build and `bad dx12` records a failed backend, so
the file is at least partly written by the game itself; `docs/src/game/DISTRIBUTION.md:59-65`
documents the build gate ("waiting for a newer one"). `PEBBLE_GPU` / `WGPU_BACKEND`
override it (`_re/FINDINGS.md:63-65`).

### 4.2 `startup.txt`

The current startup log; rewritten on each launch. In 1602 the same format strings
(`Pebble 0.1.0 build {} on {} {}`, `program: {}`, `assets: {}`, `saves: {}`) occur next
to `gpu.txt`/`startup.txt` at VA `0x14256C4…`-`0x14256C9…` (file `0x256B1…`; the
`startup.txt` literal is at `0x14256C48A` and `0x14256C91F`). The historical 1207 format
literals are at `0x2135ca8`:

```
Pebble 0.1.0 build {build} on {os} {arch}
program: {path}
assets: {path}
saves: {path}
```

Historical live content (632 B, build `2026121204`), abbreviated after the first lines:

```
[  0.00s] Pebble 0.1.0 build 2026121204 on windows x86_64
[  0.01s] program: C:\Users\User\AppData\Roaming\Pebble\updates\2026121204\Pebble\Pebble.exe
[  0.01s] assets: C:\Users\User\AppData\Roaming\Pebble\updates\2026121204\Pebble\assets
[  0.01s] saves: C:\Users\User\AppData\Roaming\Pebble
[...]
[  2.71s] adapter: NVIDIA GeForce GTX 1080 (Vulkan, DiscreteGpu, driver NVIDIA 566.36)
[...]
[  4.63s] first frame shown
```

### 4.3 `music-history.txt`

One absolute path per line of every track played, e.g.:

```
C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\assets\music\title\Running Out Of Time - Friendly Primates.mp3
C:\Users\User\AppData\Roaming\Pebble\updates\2026121204\Pebble\assets\music\day\Glaive Wielder - Druidic Ascension.mp3
```

Six lines in the historical snapshot. In 1602 `music-history.txt` is at VA
`0x142661C68` (file `0x2660468`). The 1207 literal was at `0x21343ca` next to
`music: can't play {}: {}` (historical).

### 4.4 `crash-sent.txt` and `crash.txt`

`README.txt:19-21` says a crash leaves `crash.txt` and `startup.txt` to send with a
report. `crash-sent.txt` is the marker of a crash already reported; historical live
content is the 16-hex id `60519e8e46ba2de7` (17 B including newline). The crash banner is
written to a local note and marked with `crash-sent.txt` (`docs/src/game/DISTRIBUTION.md:127-132`).
In 1602 `crash-sent.txt` is at VA `0x14256C998` and `crash.txt` at `0x14256C5F0` (the
1207 `crash.txt` literal was at `0x2135978`). The exact contents of `crash.txt` were not
observed (no crash on this machine).

### 4.5 `multiplayer\account-*.json` and `install-id`

Plain JSON, one line, 93 B each:

```json
{"name":"Blubbll","token":"36a458d18abcf125178da0a2f4d497ef7b09884a1faee1622e96982968364a0d"}
```

`account-` + 64 hex + `.json`; the 64-hex part is a digest (input unresolved,
`docs/server/LOGIN.md:33,47,62`). `install-id` is 32 lowercase hex with no newline
(`cab5f478c4d9df3e51ac270faca124a0` here); it is persisted by the account
function `0x140b11460` (`docs/server/LOGIN.md:75-78`, 1207) and sent to the server as
`client_info.install` (`_re/captures/handshake.log:51`). In 1602 `account-` is at VA
`0x14251203B`, `install-id` at `0x14251241D`, `shared-server.json` at `0x14251204B`
and `PEBBLE_SERVER` at
`0x14251205D`/`0x14251206F`. Device sign-in uses
`/api/device/start`, `/api/device/poll` and `/api/game-login` (`0x2136230` region,
`docs/src/game/DISTRIBUTION.md:95-103`).

## 5. `updates\` and why the game runs from there

The unzipped folder is disposable: the client copies/updates itself under
`%APPDATA%\Pebble\updates\<build>\Pebble\` and relaunches from there
(`docs/src/game/DISTRIBUTION.md:26-28`; path pieces `updates`, `..`, `Pebble/Pebble.exe`,
`Pebble/assets` at `0x2136489`). That is why `startup.txt`'s `program:` line points into
`updates\2026121204\Pebble\` (historical snapshot). The 1602 copy analysed here is
installed at `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe` with
`assets` alongside; the same path literals (`updates`, `..Pebble/Pebble.exe`,
`Pebble/assets`, `.ready`, `update.lock`) still occur in 1602 at VA
`0x1425127C6`-`0x1425127D3`.

- `<build>\.ready` - text file containing the build id (`2026121204` in the historical
  snapshot); its presence marks a completed install. In 1602 `.ready` occurs at VA
  `0x1425127C6`.
- `updates\update.lock` - 0-byte lock file. In 1602 the literal `update.lock` **does**
  occur, at VA `0x1425127D3` next to `pebble-shop-v1`, `.ready`, `updates`,
  `..Pebble/Pebble.exe` and `Pebble/assets`. (The historical note that it did not occur
  in the 1207 target and was built at runtime is superseded for 1602.)
- Update channel literals: `pebble-update` (`0x142511B80` in 1602) and `windows-x64`
  (`0x14236040B`/`0x14250BAD8`; 1207 `0x2133690`).
- UI/state literals (1207 offsets; not re-located in 1602): `Downloading {n}%`,
  `Update available`, `Restart to update` (`0x1f267e0`), `The update is ready.
  Restart to play.`, `The update didn't download. Try again` (`0x1f27ae0`),
  `update_downloaded`, `Pebble update: {}`, `update_failed` (`0x20fcf88` region).
- The archive is fetched from the operator's website, staged as `.zip.part`, verified,
  and unpacked with the system `tar.exe` (`docs/src/game/DISTRIBUTION.md:42-57`).

## 6. What persists vs what is regenerated

| entry | lifecycle |
|---|---|
| `settings.json` | persisted; loaded at start, written back by the settings code (`FUN_140d1b280`, `FUN_140d1bd80`) |
| `gpu.txt` | persisted; user directives + `build` line + `bad` backends |
| `startup.txt` | regenerated every launch (current run only) |
| `music-history.txt` | persisted, appended as tracks play |
| `crash-sent.txt` | persisted marker, updated when a crash is reported |
| `crash.txt` | generated on a crash only |
| `multiplayer\account-*.json`, `install-id` | persisted credentials/identity |
| `updates\<build>\` | downloaded and replaced on update; `.ready` marks completion |
| `updates\update.lock` | transient lock |
| world saves | persisted (see below) |

## 7. Offline world saves

### 7.1 File inventory

Per-world save files, recovered from the 1207 save-layer string run
(`src/save.rs` anchors, `_re/extracted/panic_anchors.txt:257-260,1682-1685`; see also
`docs/src/world/WORLD.md:87-105`). Every name below still occurs in the 1602 image: the save-name
cluster is at VA `0x142368166`-`0x142368370` (file `0x2366966`-`0x2366B70`), and
`worlds` at `0x142688C87` is adjacent to `player.json` at `0x142688C8D` and
`world.bin.gz` at `0x142688C98` (file `0x2687487`/`0x268748D`/`0x2687498`):

| file | format | role |
|---|---|---|
| `player.json` | JSON | player state; loaded together with blocks |
| `world.bin.gz` | **binary, gzip** | block data, written in the background |
| `dims.json` | JSON | dimension records; created when a world is made |
| `dungeons.json` | JSON | dungeon registry |
| `boxes.json` | JSON | boxes/containers; loaded with portals and tints |
| `portals.json` | JSON | portals |
| `bombs.json` | JSON | bombs |
| `shops.json` | JSON | shop state |
| `menus.json` | JSON | menu state |
| `edits.json` | JSON | block edit overlay |
| `props.json` | JSON | props |
| `carts.json` | JSON | minecarts |
| `boats.json` | JSON | boats |

Temporary siblings used for atomic writes: `player.json.tmp`, `dims.json.tmp`,
`json.tmp`, and `gz.tmp`.

### 7.2 Load and save pipeline

Load messages (1602: VA `0x142368166` region, file `0x2366966`; historical 1207 offsets `0x1f26578`, `0x1f26630`):

```
player.json  load: blocks dungeons.json boxes.json portals.json bombs.json  load: boxes, portals, tint
  load: player, mobs dims.json shops.json menus.json
```

Save messages (1602: same VA region; historical 1207 `0x1f266b0`):

```
player.json in {} is unreadable
could not save player: {}
could not save {}: {}
dims.json.tmp  save: copy the blocks out
```

1602 also contains `could not create {}: {}` and `player.json.tmp` in the same cluster.

Block writes are asynchronous and compressed:

```
gz.tmp  (in the background) gzip + write the blocks
```

(1602: VA `0x1423836C0`, file `0x2381EC0`, where the world-code alphabet is also adjacent;
historical 1207 `0x20fcf88`, `_re/extracted/panic_anchors.txt:557`). Timing logs (1207):
`saved world: read in {t}s, meshed round you by {t}s`, `new world: made in {t}s,
meshed round its spawn by {t}s` (`0x20fd0f0` region).

So the save is a directory of JSON sidecars plus one gzip binary, written through
temp files and renamed (atomic-replace pattern), with the block blob compressed on a
background thread. In 1602 `world.bin.gz` occurs at VA `0x142358DA8` (file `0x23575A8`)
and `0x142688C98` (file `0x2687498`). In the 1207 baseline it is built by the small
helper `FUN_14002b170 @0x14002b170` (194 bytes) from a 12-byte literal (VA
`0x141f197d0`) and handed to `FUN_140790d40`.

### 7.3 World identity and regeneration

Terrain is procedural and need not be stored: the client regenerates it from
`(seed, terrain)` and persists only the edit overlay plus `revision`
(`docs/src/world/WORLD.md:40-105`). `dims.json` is the per-world dimension record; the binary
carries dimension display names (Golden Meadow, The Quiet Deep, Ember Hollow, Mosslight,
Rosewater, Glass Tundra, Violet Hour, Saltwind, Old Orchard, Lantern Marsh, Starfall,
Coral Shelf, Thistledown, Copper Dunes, Frogsong, Pale Harbour) next to
`New World {n} ({code})` and `dims.json` (`0x20fe0e0`, 1207). In 1602 `dims.json` also
occurs at VA `0x14262D4B9` (file `0x262BCB9`); the dimension-name list and
`New World {n} ({code})` were not re-verified. The world list strings
`No worlds yet` / `New world` were at `0x1f267a0` in 1207 (not re-verified in 1602).

In the 1207 baseline, the largest function referencing both `player.json` and
`dims.json` is `FUN_140273170 @0x140273170` (21,453 bytes); `FUN_14027abc0` and
`FUN_14027cb80` also reference those literals (not re-verified in 1602).

### 7.4 Unverified

- Exact directory names/joins (a `worlds` token appears adjacent to
  `player.jsonworld.bin.gz` in the save string run - at VA `0x142688C8D` in 1602,
  historical 1207 `0x2212d0a`; the join is unverified).
- JSON schemas inside `player.json`, `dims.json`, `edits.json`, etc. (field names
  visible in the binary include `seed`, `terrain`, `revision`, `height`, `store`,
  `locks`, `props`, `boats`, `cauldron_drops`, `state`, `box_id` at `0x1f360f6` (1207;
  not re-located in 1602); attribution to specific files is unverified).
- Whether signs/chests have separate files: no `signs.json`/`chests.json` literals
  exist in the target; online they are protocol messages (`get_signs`, `get_chests`),
  offline they are presumably inside `edits.json`/`boxes.json` (unverified).
  Live 1602 verification showed signs are **not** block edits or progress/save
  entries: placing a sign in Home sends `edit_sign` with `expected:0` and empty
  `front`/`back` lines, editing sends a second `edit_sign` with the next
  `expected`, and breaking sends `sign:null`; the client renders them from
  `signs`/`sign_changed`. In the Hall the same client placed a purely local sign
  that vanished on reconnect without sending `edit_sign`.

## 8. Custom server vs local

With a custom/private server (`PEBBLE_SERVER` or `assets/shared-server.json`,
`docs/protocol/PROTOCOL.md:8-17`) the realm's world and profile are owned by the server:

- **Server owns**: block data and edits (`get_block_snapshot` → `block_snapshot_cells`,
  `blocks_changed`, `edit_blocks`; `docs/protocol/PROTOCOL.md:58-63`, `docs/src/world/WORLD.md:55-105`),
  `revision`, the player profile/progress (`get_progress` / `save_progress` →
  `progress_saved`, `docs/protocol/PROTOCOL.md:52-63`), and the realm-scoped objects (signs, chests,
  furnaces, bed claims, vehicles, portraits, pets…, `docs/protocol/PROTOCOL.md:83-141`).
- **Signs/vehicles/chests** are server-owned protocol objects, not save-chunk
  entries. The local servers persist signs in `STATE/<realm>/signs.json` (Python)
  or `dbo.world_signs` (C#), and persist vehicles and chest contents per realm
  (`vehicles.json`/`dbo.world_vehicles` and `chests.json`/`dbo.world_chests`).
- **Progress payload**: paginated gzip JSON, base64 per page. Concatenating the 11
  pages stored by the local test server (`_re/state/progress-…json`) decompresses to
  421,297 bytes of JSON with top-level keys `location`, `inventory`, `book`, `arts`,
  `wands`, `bound_returns`, `graves`, `health`, `mana`, `bonus_health`, `bonus_mana`,
  `soul_crystals`, `portal_origins`, `stand_portals`, `world_objects`, `heads`,
  `auction`, `kofi_reward_received`, `kofi_trophy_received`, `shop_received`,
  `grave_returned`, `tier_capes_received`, `home_time`. `location` holds
  `realm`, `feet`, `yaw`, `pitch`; `inventory` holds `main` (array of
  `{id,n,data}`), `backpack`, `quiver`, `armor`, `ring`, `shield`, `cape`, `lantern`,
  `cart`, `pouch`, `coins`, `production`, `wallet`, `sel`, `containers`, `next_id`,
  `chests`, `bottles`.
- **Stays local**: `settings.json`, `gpu.txt`, the text notes (`startup.txt`,
  `music-history.txt`, `crash-sent.txt`), `multiplayer\account-*.json`, `install-id`,
  the `updates` tree, and the offline world saves (the client-side save layer is the
  same module used for local worlds).

Client memory state that gates these server features is not part of any save file.
From the 1602 offset reports: `connection_state` (parser/connection state) `0x8328`,
`mirror_capability` `0x8568`, `home_mirror_state` `0x8570`, `test_owner` `0x8030`,
`creative_mode` `0xB550`, `operator_flag` `0xB552`, `time_permission` `0x8130`
(1207 values: `0x39C8`, `0x3BC0`, `0x3BC8`, `0x3790`, `0x5EC8`, `0x5ECA`, `0x3878`).
The field deltas are not uniform, so each was derived independently rather than by
one struct delta.

## 9. Evidence index

| item | evidence |
|---|---|
| 1602 build identity | `README.md:7-9`; `%TEMP%\opencode\offset_reports\` (`tables_anchors.md`, `caves_server.md`) |
| saves path / `PEBBLE_SAVES` | 1602 VA `0x14251218B`, `0x1425ECDB8`; historical 1207 offsets `0x215c710`, `0x212f4e0`; `startup.txt`; `FUN_140aacb60`, `FUN_140ab1430` (1207) |
| settings path | 1602 literal VA `0x142511D28`; 1207 `FUN_140d1b280` @`0x140d1b280`, literal VA `0x142156fa0` (offset `0x21555a0`); `FUN_140d1bd80` |
| settings fields | 1602 VA `0x14237D1D0`, `0x142657C78`; 1207 offsets `0x1f37315`, `0x21534eb` |
| save files | 1602 VA `0x142368166`-`0x142368370`, `0x142688C8D`; 1207 offsets `0x1f26578`, `0x1f26630`, `0x1f266b0`; `FUN_140273170`, `FUN_14027abc0`, `FUN_14027cb80` (1207) |
| `world.bin.gz` | 1602 VA `0x142358DA8`, `0x142688C98`; 1207 offset `0x1f17dd0`; `FUN_14002b170` |
| gzip-in-background | 1602 VA `0x1423836C0`; 1207 offset `0x20fcf88` |
| startup/crash/music notes | 1602 VA `0x14256C48A`/`0x14256C91F` (startup), `0x14256C5F0` (crash), `0x14256C998` (crash-sent), `0x142661C68` (music); 1207 offsets `0x2135ca8`, `0x2135978`, `0x21343ca` |
| updates tree | 1602 VA `0x1425127C6`-`0x1425127D3`, `0x142511B80`; 1207 offsets `0x2136489`, `0x2133690`; `docs/src/game/DISTRIBUTION.md:24-57` |
| accounts / install-id | 1602 VA `0x14251203B`, `0x14251241D`; `docs/server/LOGIN.md`; `_re/captures/handshake.log:51` |
| server-owned data | `docs/protocol/PROTOCOL.md`; `_re/captures/session-*.log`; 1602 client fields in the offset reports (`dispatcher_gates.md`, `mirror_gates.md`, `local_handlers.md`) |
