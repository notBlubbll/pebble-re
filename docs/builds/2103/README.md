# Build 2103 (`2026122103`)

Target executable: `Pebble.exe`, 54,910,976 bytes, SHA-256
`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
image base `0x140000000`, `SizeOfImage` `0x3464000`. The build id is `2103`
in the registry (`mods/clientside/src/builds.py`); the launcher still defaults
to 2001.

- Cave map: [`caves.md`](caves.md) (`CAVES["2103"]`, every family
  runtime-verified).
- Drift report from 2001:
  `.opencode-findings/2103/drift.md` (working tree, not checked in).

## Ported mods

Ported and verified with `launcher --dry-run --build 2103` against this exe
(`PEBBLE_EXTRA_MODS` = the znw worktree mods):

| mod | owner | patches | notes |
|---|---|---:|---|
| `chat-channels` | pebble-re | 1 | branch `0x14004F08A`, latch `client+0xC969` |
| `styled-chat-format` | pebble-re | 11 | full re-link incl. the 2103 palette stub |
| `chat-notice` | znw | 20 | Python stub/helper/hook + native `manifest-2103.json` |
| `hub-night-vision` | znw | 5 | hook `0x1403434E6`, realm byte `client+0x6D00` |
| `hub-online-list-style` | znw | 5 | wrapper `0x142645970`, call `0x1400B9B29` |

Not yet ported:

| mod | why |
|---|---|
| `summon-1602` | its 2103 handler rows/routers belong to `slash-prefix`'s 2103 port (chain agent); all constants are derived in `.opencode-findings/2103/port-chat.md` |
| `hub_night_vision.hall_effect` (native) | the native hook is registered for 1602 only; the Python mod is ported |
| `hub_online_list_style.self_name` (native) | same - native hook is 1602 only |

Keep `docs/builds/2001/` as the baseline for the field-shift method; the
2001 -> 2103 chat-family shifts are in
[`docs/tooling/OFFSETS.md`](../../tooling/OFFSETS.md).
