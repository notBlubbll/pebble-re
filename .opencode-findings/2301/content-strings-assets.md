# 2301 content / UI strings / assets - evidence

Builds: 2103 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`
(54,910,976 B) vs 2301 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`
(54,808,064 B). Static only, no game launched. `.rdata` maps `VA = file + 0x140001800`
in both (2103 `0x2E3B04E -> 0x142E3C84E`, 2301 `0x2E6382E -> 0x142E6502E`).

## What the stack must care about

- No item, block, mob-kind or terrain id changed; no file has to be edited.
- Only asset change: `shared-server.json` and `package-manifest.json` build
  number `2026122103 -> 2026122301`.
- Only new English strings: `Some loot could not reach the server. Your
  inventory was not charged.` and `ambiguous item ID in shop totals`.
- One startup literal re-layout: `Pebble/Pebble.exe.ready` no longer contiguous.

## Item registry (`0x60` stride, `+0x48` low16 = 0x100 + index)

- 2103 `0x142EB7E38`, 500 records -> 2301 `0x142E2D228`, 500 records.
- ids 256-755 both; field diff (token/slot/kind/source/packed): 0 changed.
- 321 `book` packed `0x101000000100141`, 322 `written_book`
  `0x101000000010142`, 569 `magical_pencil` `0x101000000010239`, 310 `wand`
  `0x101000000010136` kind `Spell` - all identical in both builds.

## Creative catalogue (`0x60` stride, `+0x50` id word = index + 1)

- 2103 `0x142EB1E90`, 755 entries -> 2301 `0x142E27280`, 755 entries.
- 0 added / removed / changed across token, name, kind, source, id word.
- e.g. 2301: index 310 `item.WAND`/`wand`, 321 `item.BOOK`/`book`,
  322 `item.WRITTEN_BOOK`/`written_book`, 569 `item.PORTAL_WAND`/`magical_pencil`.

## English localization pack (`"k": "v",` lines)

- 2103 `0x142787FD5`, 7,406 pairs (7,404 key == value) -> 2301 `0x142768E7E`,
  7,406 pairs (7,404 key == value).
- 0 keys added, 0 removed, 0 values changed. Non-identity entries in both:
  `Block (player) -> Block`, `Fill (order) -> Fill`.

## Named strings (exact bytes, count 2103/2301)

`Server version or realm unavailable.` 1/1 (`0x142715693` / `0x1426F6BAB`);
`Sign book` 7/7; `Signing locks this book.` 7/7; `Draw Portal` 7/7;
`Throw a signed book into a portal` 7/7; `Use / Place` 8/8; `Attack / Mine` 8/8;
`Drop Item` 8/8; `Screenshot` 15/15; `Game mode set to {arg1}.` 7/7;
`The others can't see you.` 7/7; `Save and Quit to Title` 7/7;
`Keybinds & Controller Settings` 1/1; `Respawn` 13/13; `Leave to Title Screen`
7/7; `Back to Game` 7/7; `Game Menu` 7/7; `Audio & Graphics` 8/8.

## Whole-image run diff (printable runs >= 8, path-normalized)

2103: 98,036 unique runs; 2301: 98,008; common 96,592; only-2103 2,107;
only-2301 2,175. After a 5-word-window diff and exact re-check, the only real
English changes:

- added 2301: `Some loot could not reach the server. Your inventory was not charged.`
  (1), `ambiguous item ID in shop totals` (1).
- removed 2301 (dependency panic text only): `negative exponentiation is not
  supported!`, `attempt to calculate with zero modulus!`, `Cannot subtract b from
  a because b is larger than a.`, `to write the buffered data?`.
- spot-checked present in both: `An ambush!`, `The way out is barred`,
  `Propping up the great pillars...`, `Bounces and cushions landings`,
  `I'm waiting for my human. You smell different.`, `What are you buying?`.

## Blocks

- lookup prologue `44 0f b7 d1 45 89 d1 41 83 e1 3f 41 c1 ea 06`: 9 copies in
  both; `cmp r10w,0x46`, `cmp r10d,0x55`, `cmp r11d,0xa80`, `cmp dl,0x30`,
  `cmp r9b,0x2f` all present in all 9 copies in both (2301 first copies at
  file `0x4D22C3`, `0x4D22CA`, `0x4D2310`, `0x4D2325`, `0x4D232A`).
- pool `airAir`: 2103 `0x142F178D0` -> 2301 `0x142EE9188`.
- 38-u16 copy list: 2301 `0x14271461C`, `0x142EEA900`, `0x142EFED84`.

## Mob kinds

- generic length array `[7,6,10,11,6,7,9,6,10,5,6,9]`: 2103 `0x14277D8A0` ->
  2301 `0x142760C50`; pointer array at +16; names at each pointer truncated to
  the length: `potling angler angler_pup flying_fish peeper bounder thornback
  lurker spiderling gazer lurker paintling` in both.
- all 27 kind names and `cloud_jelly` / `mawkin` / `sneak_chest` occur in both.
- not decoded for 2301: the 27-arm jump table and the `dimmob` branch of the
  getter (needs the relocated getter disassembled).

## Loot tables (2103 bytes searched in 2301)

- main item table 112 B `0x142731028`: 1 identical site.
- second item table 24 B `0x1427310E0`: 1 identical site.
- weighted ids `500 800 950 995` + weights `0 4 8 14 21`: present at 2301
  `0x142E16148` (2103 `0x142E01CC0`).
- weight block head `0x142727DB0` first 256 B: 1 identical site.
- chest filter `339 340 341 342 344 343 615 616`: 5 identical copies.
- tier table 18 B `0x142DE0730`: 2 identical copies.

## Assets (3,261 files, 341.2 MB each)

- 0 added, 0 removed. Exactly 2 changed:
  `assets/shared-server.json` 132 -> 131 B (`"build": 2026122103` ->
  `2026122301`), `assets/package-manifest.json` 334,516 B (build field only;
  all per-file SHA-256 entries identical).
- `textures/ui/server_pebble.png` `D2019442B66E9BD113BCB97928A025240D807B3BFE985BBF5CBFB7403A9F3BB0`,
  `fonts/font.png` `EC5BDF342D4E1F1809999687AF1B9A7DECF7D92DFAA2A3F9002A6162984185A3`,
  `fonts/dogicapixel.ttf` `C9CAB7896E04A37DE6B64D4224E52CB10D762A697DD656165830DE8F71360F2E`
  - identical in both.

## README / startup

- `README.txt` byte-identical (1,185 B); `portable.txt` in both.
- `PEBBLE_*` names, `diag_*` fields, `gpu.txt`, `startup.txt`, `crash.txt`,
  `gpu.lock`, `gpu-attempts.txt`, `update.lock`, `Pebble/Pebble.pak`,
  `this build stopped while starting`: present in both.
- build-number literal: 2103 twice (`0x142E3C84E`, `0x142FA2FC9`), 2301 once
  (`0x142E6502E`).
- `Pebble/Pebble.exe.ready` contiguous in 2103 (`0x142E3B148`) but split in
  2301 (`Pebble/Pebble.exe` `0x1427172E3`; `.ready` only in `.ready.failed`,
  `Reloaded.ready`).

## Dialogue

Every quoted line of `docs/src/dialogue/wizard.md` (36/40 exact; 4 are doc
escape artefacts), `villager.md` (58/58) and `other-mobs.md` (30/30) is present
the same number of times in both builds. No changed dialogue string.

## Terrain

- the 300-row preset JSON of 2001 is not embedded as text in 2103 or 2301
  (`"category":"terrain"`, `"group":"`, `world-pillar-forest` absent in both).
- wire `terrain` stays an opaque version; `_re/server.py` `DEFAULT_TERRAIN = 33`
  and `wire_terrain()` are unaffected by 2301.
