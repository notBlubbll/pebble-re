# Build 2801 (`2026122801`) - ported and verified, the default build

Recorded 2026-12-30 (registration and drift report), ported 2026-12-31.

| field | value |
|---|---|
| id | `2801` |
| number | `2026122801` |
| SHA-256 | `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` |
| size | 64,183,808 bytes |
| PE timestamp | 1798602158 (2026-12-30 03:42:38 UTC) |
| image base | `0x140000000` |
| extracted working copy | `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe` |
| updater copy | `C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe` |
| release zip | `C:\Users\User\Downloads\Pebble-Windows-x64_2026122801.zip` |

Status: **ported and verified on 2026-12-31; `DEFAULT_ID` is `2801`** (see
[`verification.md`](verification.md)). Every mod that has a 2301 table has a
2801 table; only `v-trigger` is skipped on both builds. The launcher dry run verifies `131 patches from 21 mod(s)` and `59 native hooks from 24 mods` with `--native-mods all` (49 when the ladder ran, 54 after the `hub_preview` port, 56 with the two `hub_backdrop.hall_plan` hooks, 57 with `hub_backdrop.hall_portal_stands`, 58 with `lookup_guard.null_identity`, 59 with `hub_backdrop.hall_plan_data`; without the five `hub_preview.*` hooks the same roster is `54 hooks from 23 mods`, the 53-hook list the `test` sign-ins used - see [`native-hooks-lookup-guard.md`](native-hooks-lookup-guard.md) and [`hall-poi-placement.md`](hall-poi-placement.md))
23 cave families were read zero on a
live client, six patched clients reached the title screen with no dump and
`verify_ingame --build 2801` passed with the default flags and with every
native mod. The last rung, the user in game, is open.

The registry entry is in `mods/clientside/src/builds.py`. Per-build material
in this directory:

| file | content |
|---|---|
| [`verification.md`](verification.md) | the ladder record, the defects found, the register and frame changes |
| [`changes.md`](changes.md) | what really changed between 2301 and 2801 (plain language, measured facts, what did not change) |
| [`registry-ids.md`](registry-ids.md) | block and item ids of 2301 and 2801 side by side |
| [`hall-template.md`](hall-template.md), [`hall-pois.md`](hall-pois.md) | the built-in Hall of 2301 against 2801, and its points of interest |
| [`hub-layout-2801.md`](hub-layout-2801.md) | keeping our Hub layout in the joined Hall on 2801 (the embedded 2301 template) |
| [`hall-poi-placement.md`](hall-poi-placement.md) | the 2801 Hall POI placement: our generated gzip JSON `Plan` delivered by `hub_backdrop.hall_plan_data`, the placement file `worlds/hub/hall_pois_2801.json`, the generator, schema, stock coordinates and verification |
| [`chat-commands-2801.md`](chat-commands-2801.md) | `/c`, `.c`, the dot-command echo and the item pickup on 2801 |
| [`native-hooks-lookup-guard.md`](native-hooks-lookup-guard.md) | the 2801-only `lookup_guard.null_identity` hook: the Hall-entry crash at `0x1407FEAFF`, the table-lookup routine, the guard and its counters |
| [`drift.md`](drift.md) | drift report against the 2301 plan (`unchanged=21 moved=63 ambiguous=43 not_found=20 cave=67`) |
| [`offsets.md`](offsets.md) | the 2301 -> 2801 client-struct displacement audit (`_re/offset_drift.py`, 20,402 aligned function pairs) |
| [`caves.md`](caves.md), [`cave-audit.md`](cave-audit.md), [`cave-audit-pass1.md`](cave-audit-pass1.md) | the 2801 cave map and its runtime audit |
| [`menu-launches.md`](menu-launches.md) | the six menu launches |
| [`protocol.md`](protocol.md), [`protocol-deserializer.md`](protocol-deserializer.md) | the wire-protocol diff 2301 -> 2801 and the deserializer facts for the new fields |
| `pins-*.md`, `native-hooks-*.md`, `native-constants-*.md` | per-group pin, hook and constant tables with the evidence for every 2801 address |

Rust source maps: `_re/rust_source_map_2801.json` and `_re/rust_module_map_2801.json`.
The launcher's acceptance test is `_re/test_build_2801.py`.
