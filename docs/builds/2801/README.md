# Build 2801 (`2026122801`) - registered, drift report only

Recorded on 2026-12-30.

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

Status: **registered, drift report only - no mod has a 2801 table yet; 2301 stays the default.**
The registry entry is in `mods/clientside/src/builds.py`; the drift report against the 2301 plan is
`docs/builds/2801/drift.md` (`unchanged=21`, `moved=63`, `ambiguous=43`, `not_found=20`, `cave=67`).
The launcher dry-run identifies 2801 by SHA-256 and skips all 22 mods without a 2801 table.
