# Clientside mods

Built-in Python patches for **Pebble build 2026121207**. By default the launcher
starts a pristine `Pebble.exe` suspended, patches the child process's memory,
and resumes it. The installed executable is never modified.

- **No `.pbmod` files are needed** for normal use. `.pbmod` is an optional
  export/package format; see [`PACKAGES.md`](PACKAGES.md).
- **On-disk exe patching is optional**: `--copy` builds and runs a cached
  patched copy; `--launch` defaults to memory patching.
- Nothing is uploaded and no server permission is granted.

## Quick start

Run from the repository root in PowerShell or cmd:

```powershell
# list the 11 built-in mods and their 68 patches
mods\launch.cmd

# verify patches against the installed 2026121207 build (writes nothing)
mods\launch.cmd --dry-run

# launch the local emulator + mods (services must already be running)
mods\launch.cmd --launch --local

# launch through the local proxy on 127.0.0.1:28443
mods\launch.cmd --launch --proxy

# launch with mods against the official server
mods\launch.cmd --launch
```

`mods\launch.cmd` is the simple launcher wrapper; `mods\pbmod.cmd` remains as a
compatibility alias. The root `launch.cmd` forwards to `mods\launch.cmd`.

## Docs

| file | contents |
|---|---|
| [`LAUNCHING.md`](LAUNCHING.md) | Manual launch recipes: local server, proxy, official server, optional on-disk copy, flags, troubleshooting |
| [`LLM.md`](LLM.md) | Copy-paste instructions and checklist for LLM/agent sessions that need to launch the game with mods |
| [`PATCHES.md`](PATCHES.md) | Per-mod behavior, patch addresses and technical notes |
| [`PACKAGES.md`](PACKAGES.md) | Optional `.pbmod` export format, custom packages and on-disk `--copy` cache |
| [`REHARVEST.md`](REHARVEST.md) | Re-deriving offsets after a Pebble client update |
| [`../../MOD_COMMANDS.md`](../../MOD_COMMANDS.md) | Complete command reference for clientside, proxy and local-server commands |

## Built-in mods

The default launch loads all 11 mods from Python definitions in `src/`:

| mod | what it adds |
|---|---|
| `creative-unlocker` | local command gates + creative-inventory unlock |
| `tpa-unlocker` | Magic Mirror gates for `/tpa`, `/visit`, `/home`, friends panel |
| `test-realm` | optional `/test` owner-gate bypass (unverified) |
| `v-trigger` | experimental `/v` trigger |
| `tp-command` | `.tp` / `/tp` coordinate teleport |
| `summon-unlocker` | `/summon` in connected sessions + `.s <mob>` |
| `god-mode` | `.godmode` / `.god` damage immunity + `.heal` |
| `speed-command` | Admin-only `.speed <1-5>` speed multiplier; auto 2x in Hall / 1x outside |
| `slash-prefix` | single `/` custom-command prefix, `//` vanilla escape, `/c`, `/s`, `/fly`, `/gold`, `/spawn`, `/setspawn`/`/spawnpoint`, `/clearchat`, `/cc`, `/cls`, `/summon`, `/hub` routing (Hall spawn) |
| `chat-channels` | forces the channel-aware send branch so Global/World/Friends selections send `channel_chat` with flags instead of untagged `chat` |
| `full-illumination` | Hall-only full terrain illumination (fixes the Hall's dark dimension lighting; Home/normal dimensions keep their curve) |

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
    src/
      launcher.py            launch + --list/--dry-run + optional --copy
      build_pbmod.py         built-in Python mod definitions (default_mods)
      memory_patch.py        suspended-process memory patcher
      *_1207.py              per-mod patch definitions
```

Direct module form (equivalent to the `.cmd` wrapper):

```powershell
python -m mods.clientside.src.launcher --list
python -m mods.clientside.src.launcher --dry-run
python -m mods.clientside.src.launcher --launch --local
```
