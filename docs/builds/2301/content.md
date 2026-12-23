# Content, UI-string and asset diff: 2103 -> 2301

Target: build **2301** `Pebble.exe` (54,808,064 bytes, SHA-256
`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`, PE timestamp
1798014926 = 2026-12-23 08:35:26 UTC, image base `0x140000000`), against **2103**
(54,910,976 bytes, SHA-256
`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`).
Both hashes were re-measured before analysis. No game was launched.

**Bottom line: the content did not move.** Every item id, item token, item record
field, creative-catalogue entry, English UI string, block-id decode constant, mob
kind name, loot table and asset file is identical between 2103 and 2301. The only
asset bytes that differ are the embedded build number. Two new non-localized
English strings exist (section 4.3) and one build-number literal disappeared
(section 5). Details, VAs and the exact method per claim are below; the full
evidence log is `.opencode-findings/2301/content-strings-assets.md`.

All VAs are preferred-base (`0x140000000`) VAs. 2301 `.rdata` maps
`VA = file_offset + 0x140001800`, same as 2103 (verified against the build-number
literal the drift report lists: file `0x2E6382E` -> `0x142E6502E`).

## 0. Method

Static, read-only: `pefile` maps each section into a VA-indexed image, then every
table is located by its own invariant (never by a hard-coded address) and parsed
identically in both builds. Scripts used are one-off and live outside the repo
(under `%TEMP%\opencode\2301work\`): `scan_tables.py` (item registry, creative
catalogue), `scan_loc.py` (localization blob), `scan_more.py` (block pool, mob
arrays), `check_named.py` (exact string presence), `loot_check*.py`,
`blockconsts.py`, `dialogue_check.py`, `worddiff.py`.

## 1. Item tables

### 1.1 Registry record array

Invariant: `0x60`-byte records whose `+0x48` qword has `low16 == 0x100 + index`
for a long consecutive run (the 2103 method of `docs/builds/2103/items.md`).

| | 2103 | 2301 |
|---|---|---|
| table VA | `0x142EB7E38` | **`0x142E2D228`** |
| records | 500 | 500 |
| id range | 256-755 | 256-755 |
| fields per record (`+0x08/+0x10` token, `+0x18/+0x20` slot, `+0x28/+0x30` kind, `+0x38/+0x40` source, `+0x48` packed word) | | |

Full field-level diff of every record: **added 0, removed 0, changed 0**. Every
id keeps its token, slot, kind, source and packed word.

### 1.2 Creative catalogue

Invariant: `0x60`-stride entries whose `+0x50` id word is `index+1` and whose
`+0x00` token pointer resolves to a printable string in `.rdata`.

| | 2103 | 2301 |
|---|---|---|
| table VA | `0x142EB1E90` | **`0x142E27280`** |
| entries | 755 | 755 |

Diff over token / name / kind / source / id word: **0 differences**. (The 2103
doc quotes `0x142EB1E80`; entry 0 with id word 1 starts at `0x142EB1E90`, `E80`
is the preceding field. The same 16-byte relation holds in 2301, so the two
measurements agree about the table.)

### 1.3 The ids the brief names

All from the registry table (token) and the catalogue (display name); all
identical in both builds:

| id | token | catalogue token | display name | kind | source |
|---:|---|---|---|---|---|
| 310 | `wand` | `item.WAND` | `wand` | Spell | world |
| 321 | `book` | `item.BOOK` | `book` | None | craft,purchase |
| 322 | `written_book` | `item.WRITTEN_BOOK` | `written_book` | None | world |
| 569 | `magical_pencil` | `item.PORTAL_WAND` | `magical_pencil` | None | purchase,quest |

No id moved, none was renamed, none was added or removed. `magic_dust` stays 625
and the `retired_*` tokens are unchanged because the whole table is unchanged.

## 2. Block tables

The per-id block registry is built at runtime (vector at a global, length in a
`.data` slot that is zero in the file), so the complete id -> name table cannot
be read statically; `docs/builds/2103/blocks.md` says the same and documents the
1602 table as the standing one.

What *is* static was re-checked in 2301:

- **Block-id decode constants unchanged.** The lookup function prologue
  `44 0f b7 d1 45 89 d1 41 83 e1 3f 41 c1 ea 06` occurs **9 times** in both
  builds, and all five id-space immediates are present in every copy, in both:
  `cmp r10w,0x46` (`66 41 83 fa 46`), `cmp r10d,0x55`, `cmp r11d,0xa80`
  (`41 81 fb 80 0a 00 00`), `cmp dl,0x30`, `cmp r9b,0x2f`.
- **Block string pool** (`airAir`): `0x142F178D0` -> **`0x142EE9188`**.
- **38-entry u16 copy-index list** (`11,12,13,14,19..33,145..163`): identical
  bytes found in 2301 at `0x14271461C`, `0x142EEA900`, `0x142EFED84`
  (2103: `0x142732A72`, `0x142F19058`).

Block ids 51/52 (`portal_stand`) are a runtime registry fact, so "still 51/52"
is **not re-measured here**; since the id decode is byte-identical and no block
name string changed, there is no static evidence of any id change. Treat the
2103 statement ("no block record added or removed") as carrying forward.

## 3. Mob kinds

- The generic-kind arrays (kinds 15-24, 26) are unchanged:
  length array `[7,6,10,11,6,7,9,6,10,5,6,9]` at `0x14277D8A0` ->
  **`0x142760C50`**, pointer array at +16, names by length
  `potling angler angler_pup flying_fish peeper bounder thornback lurker
  spiderling gazer lurker paintling` - identical in both builds (kind 15 =
  `potling` is entry 0).
- All 27 kind names plus the three special names (`cloud_jelly`, `mawkin`,
  `sneak_chest`) are present in both builds.
- The 27-arm jump table and the `dimmob` arm of the name getter were **not**
  re-decoded for 2301 (that needs disassembly of the relocated getter). The
  enum ordering is therefore unverified for 2301, though nothing in the static
  name data changed.

## 4. UI strings

### 4.1 Localization blob - identical

The English localization pack is a run of 4-space-indented `"key": "value",`
lines. Parsed in both builds (region start located by line-wise expansion from
`"Save and Quit to Title"`, English identified as the run where keys equal
values):

| | 2103 | 2301 |
|---|---|---|
| blob VA | `0x142787FD5` | **`0x142768E7E`** |
| pairs | 7,406 | 7,406 |
| key == value | 7,404 | 7,404 |

Set diff: **0 keys added, 0 removed, 0 values changed.** The two non-identity
entries are `Block (player) -> Block` and `Fill (order) -> Fill` in both.
Every UI label the brief lists - keybinds, book editor, portal/pencil,
dimensions tab, settings, errors - lives in this pack, so no localized UI text
changed.

### 4.2 Named strings, exact bytes (count 2103 / count 2301)

| string | 2103 | 2301 | 2103 VA(s) | 2301 VA(s) |
|---|---:|---:|---|---|
| `Server version or realm unavailable.` | 1 | 1 | `0x142715693` | `0x1426F6BAB` |
| `Sign book` | 7 | 7 | `0x14270E9D5` … | `0x1426EFE7D` … |
| `Signing locks this book.` | 7 | 7 | `0x14270EA10` … | `0x1426EFEB8` … |
| `Draw Portal` | 7 | 7 | `0x1427A6FA3` … | `0x142787E4C` … |
| `Throw a signed book into a portal` | 7 | 7 | `0x14270FBF1` … | `0x1426F10F1` … |
| `Use / Place` | 8 | 8 | `0x14270DB0C` … | `0x1426EEFB4` … |
| `Attack / Mine` | 8 | 8 | `0x14270DAFF` … | `0x1426EEFA7` … |
| `Drop Item` | 8 | 8 | `0x14270DB2E` … | `0x1426EEFD6` … |
| `Screenshot` | 15 | 15 | `0x142708986` … | `0x1426E9FF6` … |
| `Game mode set to {arg1}.` | 7 | 7 | `0x14271902E` … | `0x1426FA546` … |
| `The others can't see you.` | 7 | 7 | `0x14271900F` … | `0x1426FA527` … |
| `Save and Quit to Title` | 7 | 7 | `0x142707624` … | `0x1426E8C8C` … |

Also identical: `Back to Game`, `Game Menu`, `Leave to Title Screen`,
`Respawn`, `Audio & Graphics`, `Voice Chat & Multiplayer Settings`,
`Keybinds & Controller Settings`, `Graphics`, `Render Distance`,
`Lighting Size`, `Corner Shading`, `Brightness`, `Clouds`, `Tree Sway`,
`Connected Textures`.

### 4.3 Genuinely new / removed English literals

A whole-image printable-run diff is dominated by string-pool re-layout (the
same text split or merged differently), so every candidate was re-checked by
exact byte search in the other build. After that filter:

**New in 2301** (absent from 2103):
- `Some loot could not reach the server. Your inventory was not charged.`
  (1 occurrence) - appended after the existing `Local test scenario. /test
  returns to your previous server realm.`
- `ambiguous item ID in shop totals` (1 occurrence).

**Removed in 2301** (present in 2103, absent in 2301): only dependency panic
text, no UI:
- `negative exponentiation is not supported!` (num-bigint style)
- `attempt to calculate with zero modulus!` (3 -> 0)
- `Cannot subtract b from a because b is larger than a.`
- `to write the buffered data?`

Nothing the brief asked about was removed: every candidate from the window diff
(`Propping up the great pillars...`, `The way out is barred`, `An ambush!`,
`Bounces and cushions landings`, the cat lines, `What are you buying?`) is
present the same number of times in both builds.

## 5. Assets

Both trees have **3,261 files** (341.2 MB) and identical relative paths: **0
added, 0 removed**. Comparing every file by length, then SHA-256 where lengths
agree, exactly **2 files differ**:

| file | 2103 | 2301 | why |
|---|---|---|---|
| `assets/shared-server.json` | 132 B, `"build": 2026122103` | 131 B, `"build": 2026122301` | build number |
| `assets/package-manifest.json` | 334,516 B, `"build": 2026122103` | 334,516 B, `"build": 2026122301` | build number only; every per-file SHA-256 in the manifest is identical |

So all textures, models, sounds, fonts and the `package-manifest.json` hash map
are unchanged. In particular `assets/textures/ui/server_pebble.png` (the
pre-login server picture) is
`D2019442B66E9BD113BCB97928A025240D807B3BFE985BBF5CBFB7403A9F3BB0` in both,
`assets/fonts/font.png` is `EC5BDF34…185A3` and `assets/fonts/dogicapixel.ttf`
is `C9CAB789…60F2E` in both. Nothing to re-derive for the hub/portal textures or
fonts.

## 6. README and startup behaviour

- `README.txt`: **byte-identical** (1,185 B) - `git diff --no-index` is empty.
- `portable.txt` present in both (3 B).
- Environment variables: the `PEBBLE_*` name set is the same; apparent
  differences (`PEBBLE_QAPEBBLE_WEB_URL…`) are only adjacent literals
  concatenated differently in the pool. `PEBBLE_NO_DIAGNOSTICS`,
  `PEBBLE_OLD_TERRAIN`, `PEBBLE_LAYOUT`, `PEBBLE_RESET_GPU`, `PEBBLE_SAVES`,
  `PEBBLE_ASSETS` are all present in both.
- Diagnostics fields: the `diag_*` set is identical (20 common names plus the
  `diag_frame_effects_ms…` run that is merely split differently).
  `gpu.txt`, `startup.txt`, `crash.txt`, `gpu.lock`, `gpu-attempts.txt`,
  `update.lock`, `pebble-reports`, `Pebble/Pebble.pak` and
  `this build stopped while starting` are all present in both.
- No new command-line switch was found (the launcher's vocabulary is unchanged);
  save location stays `%APPDATA%\Pebble` (`APPDATA` literal present once in
  both).

One literal-level change worth knowing: in 2103 the pool contains the
contiguous path `Pebble/Pebble.exe.ready` (`0x142E3B148`); in 2301 the same
words are split (`Pebble/Pebble.exe` at `0x1427172E3`, `.ready` only inside
`.ready.failed` and `Reloaded.ready`). The `.ready` install marker and its
`this build stopped while starting` note still exist, so this is a literal
re-layout, not a removed marker - but it is the one startup string whose
byte layout changed, and the launcher/verify tooling should not match on the
exact concatenation.

## 7. Dialogue / Hub content

Every quoted dialogue line in `docs/src/dialogue/{wizard,villager,other-mobs}.md`
was checked verbatim: villager 58/58, other-mobs 30/30, wizard 36/40 identical
and present in both builds (the 4 misses are doc lines containing escaped
`\xC0` / quote artefacts, not real strings). The wizard's Magical Pencil quest
lines, cat guide lines and Hub greeter lines are unchanged, consistent with the
identical localization pack. No changed dialogue string to list.

## 8. Terrain / world presets

- The 300-row terrain-preset JSON documented for 2001 (`docs/src/world/WORLD.md`
  §3) is **not embedded as text in either 2103 or 2301**: the markers
  `"category":"terrain"`, `"group":"`, `"parameters":"` and
  `world-pillar-forest` occur in neither exe. Preset names exist only as
  localization keys (identical pack).
- The wire `terrain` value is an opaque version integer. Our server sends `33`
  by default and keeps stored versions (`_re/server.py:512` `DEFAULT_TERRAIN`,
  `LEGACY_TERRAIN = 8`, `wire_terrain()` clamping only builds below
  `BUILD_2001`), so 2301 is treated as "understands 33" exactly like 2103. The
  version a 2301 client writes for a *new* world was **not** measured; nothing
  in the static data shows a new terrain id.

## 9. Loot tables

The 2103 tables (themselves byte-identical to 2001) were searched as exact
bytes in 2301:

| table | 2103 VA | result in 2301 |
|---|---|---|
| main item table (56 u16) | `0x142731028` | identical bytes, 1 site |
| second item table (12 u16) | `0x1427310E0` | identical bytes, 1 site |
| weighted item table (ids 500 800 950 995 + weights 0 4 8 14 21) | `0x142E01CC0` | same ids and weights at VA `0x142E16148` |
| weight block (rows 0-14) | `0x142727DB0` | first 256 bytes identical, 1 site |
| chest-loot filter (8 u16 `339 340 341 342 344 343 615 616`) | `0x142703E68` | identical bytes, 5 copies |
| tier table (18 bytes) | `0x142DE0730` | identical bytes, 2 copies |

## 10. What the stack must care about

- **Nothing id-wise changed.** No file has to be updated for a moved item,
  block, mob or terrain id.
- The only hard-coded-id consumers that would have needed attention are:
  `_re/server.py` (terrain: `DEFAULT_TERRAIN`, `LEGACY_TERRAIN`, `BUILD_2001`,
  `BUILD_2103`, `wire_terrain`, `home_terrain`), `znw_pb-server` realm records
  (`terrain_version` in `HubPortals.cs` seed JSON, `SqlStateStore` terrain
  column), and item display names generated from `docs/src/items/ITEMS.md`
  into `_re/item_names.py`. None of them sees a changed value.
- Two new client strings (`Some loot could not reach the server…`,
  `ambiguous item ID in shop totals`) are client-side notices; no protocol
  field is implied by the string alone (protocol is another agent's scope).
- The asset/manifest build number is the only asset change; anything that
  checks `package-manifest.json`'s `build` or per-file hashes will see 2301.

## 11. Confidence and unverified

High confidence (direct measurement, both builds): item registry, creative
catalogue, localization pack, named strings, block decode constants, generic mob
arrays, loot tables, assets, README, env/diag literals, dialogue.
Unverified in 2301: the block registry record count / per-id table (runtime
data), the 27-arm mob-kind jump table ordering, the terrain version a 2301 client
writes for a new world.
