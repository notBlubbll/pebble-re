# Build 2103 - consolidated findings

Static re-derivation of build **2026122103** against the documented build
**2026122001** baseline (which itself is documented against 2026121602). No
2103 client was launched for the command-mod ports below; the cave map was
runtime-audited separately (see `caves.md`).

## Build identity

| | value |
|---|---|
| build number | `2026122103` (docs call it "2103") |
| `Pebble.exe` size | 54,910,976 bytes |
| SHA-256 | `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada` |
| PE timestamp | 2026-12-21 09:28:37 UTC (`1797845317`) |
| image base | `0x140000000` |
| `SizeOfImage` | `0x3464000` |
| baseline | build `2026122001`, 54,460,928 bytes, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |

The build registry entry is in `mods/clientside/src/builds.py`; the cave map is
`mods/clientside/src/caves.py` (`"2103"`, runtime-verified) and the per-cave
evidence is in `caves.md`.

## Summary of what changed

- **Code layout**: every function moved, but the chat-submit function and the
  player damage/death function kept their exact internal shape (same frame
  sizes, same prologue bytes, same call order). The chat-submit function is
  `0x1400788F0` (2001 `0x140079310`), the player damage/death function
  `0x1403079B0` (2001 `0x140300760`).
- **Client struct**: the 2001 layout with smaller per-group moves - the player
  block moved `-0x60`, the realm/world group `-0xC0` to `-0x3D0`, and the
  inventory group grew (`+0x10`). The full table of re-derived fields is in
  [`docs/tooling/OFFSETS.md`](../../tooling/OFFSETS.md#client-field-shifts-2103).
- **Caves**: the `.reloc` mapped tail shrank from `0x800` to `0x600`; every
  family kept its section and relative position. See `caves.md`.
- **Protocol**: build strings are `2026122103`; the message vocabulary is
  unchanged from 2001 (see the servers port notes).

## Ported mods

These are the command-family mods with a `BUILDS["2103"]` table (the launcher
dry-run reports `Verified 20 patches from 4 mod(s)` for them against the 2103
image, with every other roster mod reporting `skipped ... no table for build
2103`):

| mod | module | 2103 hook(s) | 2103 cave(s) |
|---|---|---|---|
| `tp-command` | `tp_bridge_1207.py`, `tp_player_1207.py` | `0x140078982` (`test rdx,rdx; je`) | `.reloc` tail `0x143463A00`; player stub `0x143021780`; player data `0x1431A7890` |
| `god-mode` | `god_mode_1207.py` | chat `0x140078A46`; damage `0x1403079B0` | `.reloc` tail `0x143463A00 + 0x110` |
| `back-command` | `back_command_1207.py` | `0x14007899F` (`test al,al; jne`) | `.rdata` `0x14313FD33`; data `0x1430216C0` |
| `hub-speed` (znw) | `mods/hub_speed/hub_speed_1602.py` | chat `0x14007899A`; stat `0x1403434DD` | `.tls` `0x14343A010` |

The local-command table rows for these mods are registered through the same
API as 2001 (indices 0-4 in `slash_prefix_1207.LOCAL_ROWS`) at the 2103 table
`0x142EC53AC`; the row handler is stored row-relative, so the table works under
ASLR.
