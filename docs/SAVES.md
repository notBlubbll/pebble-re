# Local files and save formats

Everything Pebble keeps on disk under `%APPDATA%\Pebble`, plus the formats an agent
is likely to parse: the settings file, the plain-text notes, the update tree and the
offline world save. Wire-level data (what a server owns) is in `PROTOCOL.md`; deep
detail on the updater is in `docs/DISTRIBUTION.md`, on the account files in
`docs/LOGIN.md`, and on world generation/save-layer blocks in `docs/WORLD.md`.

- Target: `Pebble.exe`, SHA256 `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`,
  build stamp `2026121203` (`README.md:9-10`).
- The copy actually installed on this machine is `%APPDATA%\Pebble\updates\2026121204\Pebble\Pebble.exe`,
  SHA256 `D00A80DBEBBCAC2FDEF7DCA080B426098FD55B0B4DC7D61834D6EE71F60AE4D2`, build `2026121204`
  (`startup.txt` below). The two binaries are **not identical**; facts below are taken from
  the target unless they come from a live file.
- Live files were captured on this machine on 2026-12-13. Binary literals are cited as
  file offsets into the target; function evidence is cited as Ghidra entry points
  (`FUN_@0x…`, VA with image base `0x140000000`).

## 1. `%APPDATA%\Pebble` layout

Live snapshot (files only, plus directories):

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

`startup.txt` is authoritative for the running build: it prints the saves root.

```
[  0.01s] saves: C:\Users\User\AppData\Roaming\Pebble
```

The path is overridable with the environment variable `PEBBLE_SAVES`. The string run at
file offset `0x215c710` is exactly (hex-dumped):

```
PEBBLE_SAVES APPDATA Pebble .saves
50 45 42 42 4c 45 5f 53 41 56 45 53 41 50 50 44 41 54 41 50 65 62 62 6c 65 2e 73 61 76 65 73 00
```

i.e. `PEBBLE_SAVES` + `APPDATA` + `Pebble` + `.saves` concatenated, and `0x2e` is a
literal dot. The same block also appears at `0x212f4e0` next to the world-code alphabet
`ABCDEFGHJKLMNPQRSTUVWXYZ23456789` and `src/main.rs`. `docs/DISTRIBUTION.md:36-38`
describes the `.saves` component as an "extension"; the exact join it performs is
**unverified**. What is verified: the running game uses `%APPDATA%\Pebble` as its saves
root (startup.txt), and `PEBBLE_SAVES` overrides it (`FUN_140aacb60`, `FUN_140ab1430`
reference the literal).

## 3. `settings.json`

Plain JSON, pretty-printed with two-space indent and CRLF line endings, written whole
(every field is present, including `null`). Loader evidence: `FUN_140d1b280
@0x140d1b280` (2,686 bytes) formats a 13-byte literal at VA `0x142156fa0`
(`settings.json`, file offset `0x21555a0`) onto the config dir; a second function
`FUN_140d1bd80` references the same literal.

Field list and order come from the serde field-name run in the binary
(`graphicschunksfov…` at file offset `0x1f37315`; a second run at `0x21534eb`).
Types and values below are from the live file; `default` is **not recovered** from the
binary - the live file is a user profile, not a defaults dump.

| key | JSON type | live value (2026-12-13) | notes |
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

The variant lists are contiguous literals around `0x1f26a00` and `0x1f267e0`; index
→ label mapping is the list order (interpretation). `FUN_140d1b280` clamps two byte
enum fields after deserialising (`if (2 < b) b = 0;` and `if (6 < b) b = 0;`), which is
consistent with a 3-variant and a 7-variant enum above.

### 3.2 The two field-name runs

There are two serde field-name runs in the target that both start
`graphicschunksfov…`:

- `0x1f37315` - **no** `clouds` field.
- `0x21534eb` - includes `clouds` (between `bobbing` and `tree_sway`), directly after
  the literal `Settings` and the enum words `Off PushToTalk OpenMic Low Medium High`.

Direct code references to the run starts were not resolved (no instruction operand
points at them), so which struct owns which run is **unverified**. The live
`settings.json`, written by build `2026121204`, contains `"clouds": false`, so the
persisted schema of the running build has it.

## 4. Plain-text and JSON files

### 4.1 `gpu.txt`

Backend pinning and build gate, parsed by `gpu_txt_parse_directives` (`0x140b0e270`).
Directives (`_re/FINDINGS.md:67-70`, `docs/DISTRIBUTION.md:71-87`): `use <backend>`,
`trying <backend>`, `bad <backend>`, `build <int>`; backends are
`dx12|vulkan|metal|gl|software` (`0x140ab7de0`). Live content (26 B):

```
build 2026121204
bad dx12
```

The `build` line matches the running build and `bad dx12` records a failed backend, so
the file is at least partly written by the game itself; `docs/DISTRIBUTION.md:59-65`
documents the build gate ("waiting for a newer one"). `PEBBLE_GPU` / `WGPU_BACKEND`
override it (`_re/FINDINGS.md:63-65`).

### 4.2 `startup.txt`

The current startup log; rewritten on each launch. Format literals at `0x2135ca8`:

```
Pebble 0.1.0 build {build} on {os} {arch}
program: {path}
assets: {path}
saves: {path}
```

Live content (632 B), abbreviated after the first lines:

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

Six lines live. The adjacent literal `music-history.txt` sits at `0x21343ca` next to
`music: can't play {}: {}`.

### 4.4 `crash-sent.txt` and `crash.txt`

`README.txt:19-21` says a crash leaves `crash.txt` and `startup.txt` to send with a
report. `crash-sent.txt` is the marker of a crash already reported; live content is the
16-hex id `60519e8e46ba2de7` (17 B including newline). The crash banner is written to a
local note and marked with `crash-sent.txt` (`docs/DISTRIBUTION.md:127-132`); the
`crash.txt` literal is at `0x2135978`. The exact contents of `crash.txt` were not
observed (no crash on this machine).

### 4.5 `multiplayer\account-*.json` and `install-id`

Plain JSON, one line, 93 B each:

```json
{"name":"Blubbll","token":"36a458d18abcf125178da0a2f4d497ef7b09884a1faee1622e96982968364a0d"}
```

`account-` + 64 hex + `.json`; the 64-hex part is a digest (input unresolved,
`docs/LOGIN.md:33,47,62`). `install-id` is 32 lowercase hex with no newline
(`cab5f478c4d9df3e51ac270faca124a0` here); it is persisted by the account
function `0x140b11460` (`docs/LOGIN.md:75-78`) and sent to the server as
`client_info.install` (`_re/captures/handshake.log:51`). Device sign-in uses
`/api/device/start`, `/api/device/poll` and `/api/game-login` (`0x2136230` region,
`docs/DISTRIBUTION.md:95-103`).

## 5. `updates\` and why the game runs from there

The unzipped folder is disposable: the client copies/updates itself under
`%APPDATA%\Pebble\updates\<build>\Pebble\` and relaunches from there
(`docs/DISTRIBUTION.md:26-28`; path pieces `updates`, `..`, `Pebble/Pebble.exe`,
`Pebble/assets` at `0x2136489`). That is why `startup.txt`'s `program:` line points into
`updates\2026121204\Pebble\`.

- `<build>\.ready` - text file containing the build id (`2026121204`); its presence
  marks a completed install.
- `updates\update.lock` - 0-byte lock file. The literal `update.lock` does not occur in
  the target's strings, so it is built at runtime (unverified how).
- Update channel literals: `pebble-update` and `windows-x64` (`0x2133690`).
- UI/state literals: `Downloading {n}%`, `Update available`, `Restart to update`
  (`0x1f267e0`), `The update is ready. Restart to play.`, `The update didn't download.
  Try again` (`0x1f27ae0`), `update_downloaded`, `Pebble update: {}`, `update_failed`
  (`0x20fcf88` region).
- The archive is fetched from the operator's website, staged as `.zip.part`, verified,
  and unpacked with the system `tar.exe` (`docs/DISTRIBUTION.md:42-57`).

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

Per-world save files, recovered from the save-layer string run
(`src/save.rs` anchors, `_re/extracted/panic_anchors.txt:257-260,1682-1685`; see also
`docs/WORLD.md:87-105`):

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

Load messages (`0x1f26578`, `0x1f26630`):

```
player.json  load: blocks dungeons.json boxes.json portals.json bombs.json  load: boxes, portals, tint
  load: player, mobs dims.json shops.json menus.json
```

Save messages (`0x1f266b0` region):

```
player.json in {} is unreadable
could not save player: {}
could not save {}: {}
dims.json.tmp  save: copy the blocks out
```

Block writes are asynchronous and compressed:

```
gz.tmp  (in the background) gzip + write the blocks
```

(`0x20fcf88`, `_re/extracted/panic_anchors.txt:557`). Timing logs:
`saved world: read in {t}s, meshed round you by {t}s`, `new world: made in {t}s,
meshed round its spawn by {t}s` (`0x20fd0f0` region).

So the save is a directory of JSON sidecars plus one gzip binary, written through
temp files and renamed (atomic-replace pattern), with the block blob compressed on a
background thread. `world.bin.gz` is built by the small helper `FUN_14002b170
@0x14002b170` (194 bytes) from a 12-byte literal (VA `0x141f197d0`) and handed to
`FUN_140790d40`.

### 7.3 World identity and regeneration

Terrain is procedural and need not be stored: the client regenerates it from
`(seed, terrain)` and persists only the edit overlay plus `revision`
(`docs/WORLD.md:40-105`). `dims.json` is the per-world dimension record; the binary
carries dimension display names (Golden Meadow, The Quiet Deep, Ember Hollow, Mosslight,
Rosewater, Glass Tundra, Violet Hour, Saltwind, Old Orchard, Lantern Marsh, Starfall,
Coral Shelf, Thistledown, Copper Dunes, Frogsong, Pale Harbour) next to
`New World {n} ({code})` and `dims.json` (`0x20fe0e0`). The world list strings
`No worlds yet` / `New world` are at `0x1f267a0`.

The largest function referencing both `player.json` and `dims.json` is
`FUN_140273170 @0x140273170` (21,453 bytes); `FUN_14027abc0` and `FUN_14027cb80` also
reference those literals.

### 7.4 Unverified

- Exact directory names/joins (a `worlds` token appears adjacent to
  `player.jsonworld.bin.gz` in the save string run at `0x2212d0a`; the join is
  unverified).
- JSON schemas inside `player.json`, `dims.json`, `edits.json`, etc. (field names
  visible in the binary include `seed`, `terrain`, `revision`, `height`, `store`,
  `locks`, `props`, `boats`, `cauldron_drops`, `state`, `box_id` at `0x1f360f6`;
  attribution to specific files is unverified).
- Whether signs/chests have separate files: no `signs.json`/`chests.json` literals
  exist in the target; online they are protocol messages (`get_signs`, `get_chests`),
  offline they are presumably inside `edits.json`/`boxes.json` (unverified).

## 8. Custom server vs local

With a custom/private server (`PEBBLE_SERVER` or `assets/shared-server.json`,
`PROTOCOL.md:8-17`) the realm's world and profile are owned by the server:

- **Server owns**: block data and edits (`get_block_snapshot` → `block_snapshot_cells`,
  `blocks_changed`, `edit_blocks`; `PROTOCOL.md:58-63`, `docs/WORLD.md:55-105`),
  `revision`, the player profile/progress (`get_progress` / `save_progress` →
  `progress_saved`, `PROTOCOL.md:52-63`), and the realm-scoped objects (signs, chests,
  furnaces, bed claims, vehicles, portraits, pets…, `PROTOCOL.md:83-141`).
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

## 9. Evidence index

| item | evidence |
|---|---|
| saves path / `PEBBLE_SAVES` | offset `0x215c710`, `0x212f4e0`; `startup.txt`; `FUN_140aacb60`, `FUN_140ab1430` |
| settings path | `FUN_140d1b280` @`0x140d1b280`, literal VA `0x142156fa0` (offset `0x21555a0`); `FUN_140d1bd80` |
| settings fields | offsets `0x1f37315`, `0x21534eb` |
| save files | offsets `0x1f26578`, `0x1f26630`, `0x1f266b0`; `FUN_140273170`, `FUN_14027abc0`, `FUN_14027cb80` |
| `world.bin.gz` | offset `0x1f17dd0`; `FUN_14002b170` |
| gzip-in-background | offset `0x20fcf88` |
| startup/crash/music notes | offsets `0x2135ca8`, `0x2135978`, `0x21343ca` |
| updates tree | offsets `0x2136489`, `0x2133690`; `docs/DISTRIBUTION.md:24-57` |
| accounts / install-id | `docs/LOGIN.md`; `_re/captures/handshake.log:51` |
| server-owned data | `PROTOCOL.md`; `_re/captures/session-*.log` |
