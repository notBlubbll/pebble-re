# Clientside mods

Built-in Python patches for **Pebble build 2026121602**
(SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
By default the launcher starts a pristine `Pebble.exe` suspended, patches the
child process's memory, and resumes it. The installed executable is never
modified.

- **No `.pbmod` files are needed** for normal use. `.pbmod` is an optional
  export/package format; see [`PACKAGES.md`](PACKAGES.md).
- **On-disk exe patching is optional**: `--copy` builds and runs a cached
  patched copy; `--launch` defaults to memory patching.
- Nothing is uploaded and no server permission is granted.

The `src/*_1207.py` module names are historical: the patchers used by the
default set target 2026121602, and 2026121207 is only the baseline their offsets
were originally derived from.

## Quick start

Run from the repository root in PowerShell or cmd:

```powershell
# list the 15 built-in mods and their 93 patches
mods\launch.cmd

# verify patches against the installed 2026121602 build (writes nothing)
mods\launch.cmd --dry-run

# launch the local emulator + mods (services must already be running)
mods\launch.cmd --launch --local

# launch through the local proxy on 127.0.0.1:28443
mods\launch.cmd --launch --proxy

# launch with mods against the official server
mods\launch.cmd --launch

# optional on-disk patched copy (cached, then launched)
mods\launch.cmd --launch --copy
```

`mods\launch.cmd` is the simple launcher wrapper; `mods\pbmod.cmd` remains as a
compatibility alias. The root `launch.cmd` forwards to `mods\launch.cmd`.

Direct module form (equivalent to the `.cmd` wrapper):

```powershell
python -m mods.clientside.src.launcher --list
python -m mods.clientside.src.launcher --dry-run
python -m mods.clientside.src.launcher --launch --local
python -m mods.clientside.src.launcher --launch --copy
```

The launcher resolves the game from
`%APPDATA%\Pebble\updates\2026121602\Pebble` first, then
`%LOCALAPPDATA%\Programs\Pebble` (a directory is used only when it contains
both `Pebble.exe` and `assets`). `--copy` caches under
`%TEMP%\opencode\pbmod-cache` by default. `--game`, `--assets`, `--cache`
and `--saves` override these paths.

## Docs

| file | contents |
|---|---|
| [`LAUNCHING.md`](LAUNCHING.md) | Manual launch recipes: local server, proxy, official server, optional on-disk copy, flags, troubleshooting |
| [`LLM.md`](LLM.md) | Copy-paste instructions and checklist for LLM/agent sessions that need to launch the game with mods |
| [`PATCHES.md`](PATCHES.md) | Per-mod behavior, patch addresses and technical notes |
| [`PACKAGES.md`](PACKAGES.md) | Optional `.pbmod` export format, custom packages and on-disk `--copy` cache |
| [`REHARVEST.md`](REHARVEST.md) | Re-deriving offsets after a Pebble client update |
| [`../../docs/mods/MOD_COMMANDS.md`](../../docs/mods/MOD_COMMANDS.md) | Complete command reference for clientside, proxy and local-server commands |

The opt-in `--world-size` experiment (moving the horizontal wrap; not part of
the roster) is documented in [`../../docs/src/world/WORLD_SIZE.md`](../../docs/src/world/WORLD_SIZE.md).

## Built-in mods

The default launch loads 13 built-in mods (75 patches) from Python definitions in
`src/`. Server-owned mods (chat notices, Hub snowman, Hub speed, Hall Night Vision,
Online-list style) are loaded from `znw_pb-server/mods` through the `mods/znw`
submodule - see "Extra mods" in
[`../../docs/mods/MOD_COMMANDS.md`](../../docs/mods/MOD_COMMANDS.md).
The `full-illumination` mod is archived in `archive/` and is not in the
default roster (opt in with `--archived`):

| mod | patches | what it adds |
|---|---|---|
| `creative-unlocker` | 24 | local command gates (`/day`, `/night`, `/time`, `/weather`, `/visit`, operator block) + creative-inventory unlock |
| `test-realm` | 1 | optional `/test` owner-gate bypass (unverified) |
| `v-trigger` | 2 | experimental `/v` trigger (reserved ping nonce read by the proxy/emulator as a vanish toggle) |
| `tp-command` | 4 | `.tp` / `/tp` coordinate teleport (including `~` relative coordinates) and the 1602 player-name form (2001 forwards `.tp <player>` to the server) |
| `god-mode` | 3 | `.godmode` / `.god` damage immunity + `.heal` |
| `slash-prefix` | 16 | single `/` custom-command prefix, `/c`, `/s`, `/fly`, `/gold`, `/spawn`, `/setspawn`/`/spawnpoint`, `/clearchat`/`/cc`/`/cls`, `/summon` -> `.s`, `/hub` routing; `//` WorldEdit routing (incl. `//replace`) only in local routing - server routing leaves `//` untouched |
| `pose-motion` | 1 | always sends `pose_motion` with the packed motion u64 (including head pitch) |
| `tpa-unlocker` | 6 | Magic Mirror gates for `/tpa`, the `/visit` helper, `/home` and the friends panel |
| `chat-channels` | 1 | forces the channel-aware send branch so Global/World/Friends selections send `channel_chat` with flags |
| `styled-chat-format` | 9 | rewrites native `styled_chat` entries to colored `Name >> Text` with portraits, adds four native gradient palettes; marks `.rdata` executable |
| `summon-1602` | 3 (1602) / 4 (2001) | client-side `/summon <mob>` / `.s <mob>` for the 27 known mob kinds `0..26` plus `SUMMON_SYNC` ping; the 2001 port claims slash-prefix's local-command rows |
| `no-splash` | 1 | hides the native `Loading Pebble…` startup window by clearing `WS_VISIBLE`; its thread, message loop and teardown stay intact |

### Archived mods

Archived mods are kept available but are not loaded by the default launch:

| mod | patches | what it adds |
|---|---|---|
| `full-illumination` | 1 | Hall-only full terrain illumination (fullbright); disabled by default; opt in with `--archived` |

With the **local 1602 server**, the +1 pong replies set the `PBMOTN` and
`PBCHST` latches and the `PBFRTV` mirror byte, so `pose-motion` and
`chat-channels` are redundant and `tpa-unlocker` is mostly redundant (the
`/home` gate still checks `client+0x8570`/item 500; the guest-mirror injection
covers saved profiles). The marker and Hub mods come from `znw_pb-server/mods`
(chat_notice, hub_snowman, hub_speed, hub_night_vision, hub_online_list_style),
and `slash-prefix`, `god-mode`, `tp-command`, `summon-1602` and
`creative-unlocker` stay here for functions/gates that 1602 does not provide
natively. `styled-chat-format` is cosmetic;
`full-illumination` is archived/off by default; `test-realm` and `v-trigger`
are opt-in.

## What changed in 2026121602

- **Retarget**: the shipped patchers, constants and section caves now target
  2026121602; the `*_1207.py` filenames were kept to avoid churn.
- **`summon-unlocker` replaced by `summon-1602`**: 1602 removed the native
  `/summon` command, its 36-name table and native spawn handler. `slash-prefix`
  still rewrites `/summon ...` to `.s ...`; `summon-1602` handles known 1602
  mob names and decimal kinds `0..26` locally, while `.s item ...` reaches the
  proxy's summon-item mirror.
- **New 1602 mods**: `styled-chat-format` (colored styled chat with portraits;
  marks `.rdata` executable) and `summon-1602`; the server-owned marker/Hub mods
  moved to `znw_pb-server/mods`. The server also ships default
  darkblue greeting notices (`Enjoy your time here :)` and first-time
  `Welcome to our server!`).
- **`creative-unlocker`**: the rewritten creative-inventory give path
  (`0x1403B70E0`) has the same 14-branch local-state gate cluster, all NOPed,
  plus the two hard-denied ids (MINECART 314, WIZARD_HAT 637). 1602 range-checks
  the full 749-entry catalogue natively, so the old 206-entry whitelist jump is
  gone and only the gates remain to patch.
- **Moved client fields**: 1602 uses mirror capability `client+0x8568`,
  realm discriminant `client+0x8570` (1 = Hall), creative/operator byte
  `client+0xB550` and speed stat `client+0x145EC`. `tpa-unlocker`,
  `god-mode` and `/home` read the new offsets. The `/visit`
  dispatcher gate is covered by `creative-unlocker` (`0x14006D8EF`), and the
  1207 offline-branch repeat check was merged into the single `/tpa` handler
  gate.
- **Launcher**: default game path checks
  `%APPDATA%\Pebble\updates\2026121602\Pebble` then
  `%LOCALAPPDATA%\Programs\Pebble`; default cache is
  `%TEMP%\opencode\pbmod-cache`.

## Layout

```text
mods/
  launch.cmd                 simple launcher wrapper (root launch.cmd forwards here)
  pbmod.cmd                  compatibility alias
  clientside/
    README.md                this hub
    LAUNCHING.md             manual launch instructions
    LLM.md                   instructions for LLM/agent sessions
    PATCHES.md               per-mod technical details
    PACKAGES.md              optional .pbmod format + optional --copy mode
    REHARVEST.md             offset re-harvesting after client updates
    archive/
      full_illumination_1207.py  archived fullbright mod (off by default)
    src/
      launcher.py            launch + --list/--dry-run + optional --copy
      build_pbmod.py         built-in Python mod definitions (default_mods, archived_mods)
      memory_patch.py        suspended-process memory patcher
      *_1207.py              per-mod patch definitions (target 2026121602;
                             suffix is historical)
  znw/                       git submodule: znw_pb-server (server-owned mods
                             under znw/mods/<name>/; gitlinked, not pebble-re content)
```

