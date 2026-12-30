# Mods

Everything here runs on **our** side of the wire. None of it modifies a server
we do not own.

| folder | what it is | runs where |
|---|---|---|
| [`clientside`](clientside/) | built-in Python patches applied to the suspended client's memory by default; optional `.pbmod` export and optional `--copy` exe patching | your machine, on the game process |
| [`mitm`](mitm/commands/) | opt-in behaviour in `_re/proxy.py`, the TLS proxy on `127.0.0.1:28443` | your machine, between client and server |
| [`private_server`](private_server/commands/) | policies inside our emulator `_re/server.py` | the emulator you host |

## Launch with mods

From the repository root, targeting the installed **Pebble 2026121602** (the
launcher checks `%APPDATA%\Pebble\updates\2026121602\Pebble` first, then
`%LOCALAPPDATA%\Programs\Pebble`, and only accepts a directory with both
`Pebble.exe` and `assets`):

```powershell
mods\launch.cmd                    # list the 15 built-in mods and their 93 patches
mods\launch.cmd --dry-run           # verify the patches against the installed build
mods\launch.cmd --launch --local    # local emulator + mods (memory patched)
mods\launch.cmd --launch --proxy    # local proxy + mods
mods\launch.cmd --launch           # official server + mods
```

`--dry-run` is expected to print:

```text
Verified 93 patches from 15 mod(s) against D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe
Nothing written; no game process started.
```

The path is the launcher's resolved install; on another machine it will be that
machine's `Pebble.exe`.

`mods\launch.cmd` uses the built-in Python mods directly in memory; no `.pbmod`
files are required and the installed executable is not modified. `--copy` is
the optional on-disk patched-exe mode. `mods\pbmod.cmd` remains a compatibility
alias, and the root `launch.cmd` forwards to `mods\launch.cmd`.

## Built-in mods (13 mods, 75 patches)

| mod | patches | what it adds |
|---|---:|---|
| `creative-unlocker` | 24 | local command gates and the creative-inventory 14-gate cluster plus 2 hard-denied ids |
| `test-realm` | 1 | `/test` owner-gate bypass (unverified) |
| `v-trigger` | 2 | `/v` vanish-trigger bridge |
| `tp-command` | 2 | `.tp` / `/tp` coordinate teleport |
| `god-mode` | 3 | `.godmode` damage immunity and `.heal` |
| `slash-prefix` | 16 | single `/` custom-command prefix and routing (incl. `//replace` -> `.replace`) |
| `pose-motion` | 1 | always send packed `pose_motion` |
| `tpa-unlocker` | 6 | Magic Mirror gates for `/tpa`, `/visit`, `/home`, friends panel |
| `chat-channels` | 1 | channel-aware chat send |
| `styled-chat-format` | 9 | colored `Name >> Text` styled chat with portraits and four native gradient palettes; marks `.rdata` executable |
| `summon-1602` | 3 | client-side `/summon <mob>` / `.s <mob>` for the 27 known 1602 mob kinds `0..26` |
| `no-splash` | 1 | hides the native `Loading Pebble…` startup window (keeps its thread and teardown) |

`full-illumination` (fullbright) is archived in `clientside/archive/` and is not
in the default roster; opt in with `--archived` or `build_pbmod --archived`.

   The server-owned mods (chat_notice, hub_snowman, hub_speed, hub_night_vision,
   hub_online_list_style, entry_landing, hub_backdrop) live in `znw_pb-server/mods`
   and are loaded from the `mods/znw` submodule (or a sibling checkout /
   `PEBBLE_EXTRA_MODS`); see [`../docs/mods/MOD_COMMANDS.md`](../docs/mods/MOD_COMMANDS.md),
   "Extra mods". `hub_backdrop` (2301) makes the title screen's backdrop OUR Hub
   instead of the stock Hall: it writes the Hub's cells into the menu's world,
   puts the menu camera on the Hub spawn and keeps Night Vision on the menu
   (znw `mods/hub_backdrop/README.md`).

The 1207 `summon-unlocker` is obsolete for 2026121602 and is not in the default
set; `summon-1602` replaces it. `/summon <mob>` is rewritten to `.s <mob>` by
`slash-prefix` and handled locally for known 1602 mob names/kinds, while
`.s item ...` reaches the proxy's summon-item mirror.

## Tests

```powershell
mods\launch.cmd --dry-run
python -m unittest _re.test_harvest_offsets _re.test_pbmod _re.test_extra_mods _re.test_clientside_unlock_1207 _re.test_god_mode_1207 _re.test_slash_prefix_1207 _re.test_tp_bridge_1207 _re.test_v_bridge_1207 _re.test_test_realm _re.test_server_protocol
```

`_re/test_harvest_offsets.py` verifies the offset harvester against the
installed 2026121602 build and skips its binary tests when that exact build is
absent.

## Docs

See [`clientside/README.md`](clientside/README.md) for the docs hub,
[`clientside/LAUNCHING.md`](clientside/LAUNCHING.md) for manual recipes,
[`clientside/LLM.md`](clientside/LLM.md) for agent instructions,
[`clientside/PATCHES.md`](clientside/PATCHES.md) for per-mod details,
[`clientside/REHARVEST.md`](clientside/REHARVEST.md) after a client update,
[`MOD_COMMANDS.md`](../docs/mods/MOD_COMMANDS.md) for the command reference, and
[`docs/server/PROXY.md`](../docs/server/PROXY.md) / [`docs/server/LOCAL_SERVER.md`](../docs/server/LOCAL_SERVER.md)
for proxy and emulator behavior.

## Scope

- Client-side gates and local commands: possible, documented per address.
- Our own emulator's rules: possible, and the only place server-side behaviour
  can actually change.
- The official server's decisions: **not** moddable. Its permissions, item
  authorisation and game mode stay authoritative; we can only change what our
  own client sends and displays, and must not pretend otherwise.

Do not test against valuable accounts, worlds or inventories.
