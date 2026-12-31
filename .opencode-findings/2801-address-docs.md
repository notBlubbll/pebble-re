# Build 2801 address documentation update

Task: bring pebble-re's address documentation up to build 2801 (`2026122801`, default build since 2026-12-31) from the evidence already on disk. No commit made.

## Files changed

| file | change |
|---|---|
| `docs/tooling/OFFSETS.md` | top "Current build" note + build-identity current statement; new `## Build 2801 offsets` (lines 502-924) with `### PE layout (2801)`, `### Relocated anchors (2801)` (132 anchors), `### Client field shifts (2301 -> 2801)` (74 field rows + 14 unchanged rows), `### Hub-mod fields (2301 -> 2801)` (arena/keep-inventory, snowman actor record, potlings mob record, entry landing), `### Not yet harvested / open on 2801`; Quick start now names the 2801 updater copy. 2001/2103/2301 sections untouched. |
| `mods/clientside/PATCHES.md` | new top 2801 bullet; a "Build 2801" note for every built-in mod (creative-unlocker, test-realm, v-trigger, tp-command, god-mode, back-command, no-splash, slash-prefix, tpa-unlocker, pose-motion, chat-channels, styled-chat-format, summon-1602, summon-unlocker, full-illumination); new `## Build 2801 (port status of the command family)` summary at the end (line 1211). Existing 2001/2103 text only received two appended sentences (summon-unlocker, full-illumination). |
| `docs/mods/MOD_COMMANDS.md` | new `### Build 2801 command-family anchors` at the end (line 1048) with the chat-submit chain `0x14008A310..`, epilogue `0x14008A808`, dispatcher `0x1404B0020`, routing function `0x140056BE0..0x1400655C8`, printer `0x1403C5F60`, local scan `0x143ACD9D0`, local table `0x14372DE5C`, related anchors, client fields and evidence. |
| `docs/tooling/NATIVE_MODS.md` | new `### 3.7.2 Build 2801` (line 443) before `### 3.8`: override manifest list (pebble-re + znw), counts (`--native-mods all` 131 patches / 49 hooks from 22 mods; default 138 patches / 15 hooks from 10 mods; `--no-native` 162), `slots` rule (0 = 2301 constant, one compiled DLL), memory-mode (`mapped`) sites, native sweep totals and the recorded 6 flat_world failures. |
| `README.md` | new `## Build 2026122801 notes (current default)` before the 1602 notes (line 36): default-build status, exe identity, updater copy path, verification summary, `--build 2301`. |

## Counts

- 2801 anchors listed in `docs/tooling/OFFSETS.md` `### Relocated anchors (2801)`: **132 rows**, every row carries at least one `docs/builds/2801/...` evidence reference (checked programmatically).
- Client field table: 74 moved-field rows + 14 unchanged-field rows.
- Required anchor names all present: chat-submit, routing function, dispatcher, printer, allocator thunks, death function, shot update, sim tick, player update, mob spawner, terrain generators, portal-block function, sign initializer, world generators, teleport function, max-health getter.
- `docs/tooling/OFFSETS.md` `## Build 2801 offsets` spans lines 502-924.

## Verification run

```powershell
python _re\check_doc_links.py
# check_doc_links: OK (184 files)

python -m _re.test_doc_links
# Ran 1 test in 0.600s
# OK
```

Both pass after all edits. No links introduced are broken; README's `docs/tooling/OFFSETS.md#build-2801-offsets` anchor resolves.

## Corrections / deviations worth noting

- The task's hint "realm key length" among fields that did NOT move is not true on 2801: client realm key len `0xB528 -> 0x40E8` (31 sites), current realm Option key len `0x2A08 -> 0xFD28` (24 sites), DeathOrigin realm len `0x197B0 -> 0x10090`, keep-inventory `HEAD_LEN_OFFSET 0xB528 -> 0x40E8` and `KEY_LEN_OFFSET 0xB540 -> 0x4118`. The OFFSETS section states this explicitly. The mob Vec length `0x4E0` is unchanged (and the mob Vec header `0x4C0/0x4D8/0x4E0` did not move; the drift rows `0x4D8 -> 0x590` and `0x4E0 -> 0x598` are float fields, not the Vec, per `docs/builds/2801/pins-znw-markers-a.md:46-47`).
- `SizeOfImage = 0x3D3C000` is derived from the section table in `caves.md` (`.reloc` `0x143D1D000` + VirtualSize `0x1E61C`, page aligned to `0x143D3C000`) and confirmed against the 2801 exe header with pefile (SizeOfImage `0x3d3c000`, CheckSum `0x3d3cd4f`, timestamp 1798602158).
- `python -m _re.test_doc_links` delegates to `_re/check_doc_links.py`, so both requested commands are the same checker.
- During editing one large `edit` payload was mis-parsed by the harness and injected stray draft text into `OFFSETS.md`; it was repaired in place, checked for artifacts (`SQML` absent), and the final file passes the link checker.
- Pre-existing working-tree edits (`docs/builds/2301/pins.md`, `.mind-automation-state.json`) were not touched by this task.

## Unverified / open (from the sources, reported not invented)

- Ladder rung 4 (the user in game) is open: live arena fight/keep-inventory, styled chat display, online list, night vision, speed, signs, potlings, backdrop are not verified in game (`docs/builds/2801/verification.md:28`, `:69-77`).
- `hub_preview`'s five section hooks are parked on 2801 (`manifest-2801.json` = `[]`); `summon_1602.dot_s` is parked (drift candidate `0x14004B6DC` is mid-instruction); `v_trigger.vanish` has no 2801 table; `profile_save.*` is not ported.
- Item/block/loot catalogue anchors and entity tables for 2801 are not in the source set: listed in the OFFSETS section as "not yet harvested".
- Full `_re.native_check` sweep was recorded as 184 hook entries / 20,997 field comparisons PASS / 6 FAIL, the 6 in `flat_world.superflat_centre@2801`, `flat_world.superflat_header@2801`, `flat_world.superflat_size@2801` (`size_others`, `header_others`); their resolution is not recorded in the 2801 docs. The Rust crate ran 468 tests + 2 contract tests; launcher 2801 acceptance suite `_re/test_build_2801.py` (10 tests).
- 2301 function ranges for the sim tick and the portal-block function are not recorded in the sources (only their 2301 hook VAs and the 2801 ranges).
