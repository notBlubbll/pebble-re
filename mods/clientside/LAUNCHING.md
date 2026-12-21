# Launching Pebble with mods

All commands below run from the **repository root** on Windows, with Python 3
and `pefile` installed. The current target is **build 2026121602**, installed at
`%LOCALAPPDATA%\Programs\Pebble\Pebble.exe` on the target machine, with SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.

The per-mod sources are still named `*_1207.py`, but every patcher and constant
in the default set targets 2026121602; 2026121207 is only the historical
baseline their offsets were first derived from.

## Launcher defaults

Without overrides, `python -m mods.clientside.src.launcher` (or
`mods\launch.cmd`) resolves:

- **game** (`--game`): `%APPDATA%\Pebble\updates\2026121602\Pebble\Pebble.exe`
  if that directory has both `Pebble.exe` and `assets`; otherwise
  `%LOCALAPPDATA%\Programs\Pebble\Pebble.exe`. The target install has only the
  Programs path.
- **assets** (`--assets`): `<installed root>\assets`, exported to the game as
  `PEBBLE_ASSETS`. It is resolved independently of `--game`, so pass both when
  pointing at another install.
- **cache** (`--cache`): `%TEMP%\opencode\pbmod-cache`, used only by `--copy`.
- **saves** (`--saves`): unset by default; `--local` sets
  `<repo>\_re\local-profile` for the default build. With `--build 2001` (or any
  non-default build) `--local` refuses to guess: pass an explicit throwaway
  `--saves` root, because a 2001 client can sign in with its built-in default
  account (`test`, the user's account on our dev server).

## Build switch (`--build`)

`--build ID` targets a registered build (`mods/clientside/src/builds.py`:
`1602`, `2001`); without it the build is identified from `--game`'s SHA-256.
For `2001` the launcher

- resolves `--game`/`--assets` from the 2001 build when they are not given
  (`%TEMP%\opencode\Pebble-2001\Pebble` here),
- exports `PEBBLE_NO_DIAGNOSTICS=1` so the client's startup diagnostics
  (`/api/startup/v1`) never report a private-server launch to the vendor,
- passes `--reset-gpu` (`PEBBLE_RESET_GPU=1`) only when asked, to clear a stuck
  `gpu.lock` / `gpu-attempts.txt` retry state,
- skips the 1602 autologin (`--autologin`): 2001's sign-in form is driven by
  `bglogin join --build 2001` instead,
- loads only the mods that declare a 2001 table (`skipped <mod>: no table for
  build 2001` otherwise), so today it runs the client essentially vanilla.

```powershell
python -m mods.clientside.src.launcher --dry-run --build 2001 --game "$env:TEMP\opencode\Pebble-2001\Pebble\Pebble.exe"
python -m mods.clientside.src.launcher --launch --build 2001 --local --saves "$env:TEMP\throwaway-2001"
```

With no action flag, the launcher behaves as `--list`.

## 1. Verify first (always safe)

```powershell
mods\launch.cmd --dry-run
```

Expected:

```text
Verified 93 patches from 15 mod(s) against C:\Users\<you>\AppData\Local\Programs\Pebble\Pebble.exe
WorldEdit routing: local
Nothing written; no game process started.
```

The first line repeats the resolved `--game` path. `--dry-run` reads that exe,
checks each mod's target SHA-256 and every original byte, and writes nothing:
no cache, no exe, no game process.

## 2. Inspect the mods

```powershell
mods\launch.cmd --list
```

prints each mod's name, version and target build, its description, and every
patch as `name  VA-or-offset  original-hex -> patch-hex`:

```text
creative-unlocker 1.3.0  target build 2026121602
  ...
  creative-inventory-gate-1        0x1403b7135       0f85a1000000 -> 909090909090

pose-motion 0.1.0  target build 2026121602
  ...
  pose-motion-branch               0x1403b786d       750e -> 9090
```

The default set is 13 built-in mods with 75 patches. `--list` writes nothing.
`--archived` appends the archived `full-illumination` mod (14 mods / 76 patches).

### Extra mods (server-owned mods from znw_pb-server)

The launcher also loads the server-owned mods (chat notices, Hub snowman, Hub
speed, Hall Night Vision, ...) from znw_pb-server. Each mod is one folder with
one `*_1602.py` entry module under a mods root; roots are tried in this order
and de-duplicated by entry name (first wins):

1. `PEBBLE_EXTRA_MODS` - os.pathsep-separated directories (highest priority),
2. the sibling checkout `<pebble-re>\..\znw_pb-server\mods`,
3. the submodule `<pebble-re>\mods\znw\mods`.

An explicitly empty `PEBBLE_EXTRA_MODS` or `--no-extra-mods` disables all of
them. A missing root is ignored; an uninitialised submodule prints
`znw_pb-server submodule not initialised - run: git submodule update --init mods/znw`.

```powershell
mods\launch.cmd --dry-run                 # extras auto-loaded when present
mods\launch.cmd --dry-run --no-extra-mods # built-in generic roster only
$env:PEBBLE_EXTRA_MODS = 'C:\src\znw_pb-server\mods'; mods\launch.cmd --dry-run
```

The dry-run prints `extra mod <entry> <version> from <origin>` for every extra
mod. The contract is documented in `docs/mods/MOD_COMMANDS.md` ("Extra mods")
and in `znw_pb-server/mods/README.md`.

## 3. Memory mode vs `--copy`

`--launch` defaults to **memory mode** (Windows only; `--memory` is the
explicit form). The launcher starts the pristine installed exe suspended,
finds the child's ASLR image base in its PEB, verifies every original byte
against the live mapping, makes the touched pages executable+writable, writes
the patches with `WriteProcessMemory`, flushes the instruction cache, and
resumes it. No file on disk changes and no code is injected from another
process.

`--copy` is the optional on-disk mode:

```powershell
mods\launch.cmd --copy             # build only; print the cached path
mods\launch.cmd --launch --copy    # build (or reuse) and run the copy
```

It applies the same mod set to a byte copy of the installed exe, makes the
result loadable (see [`PACKAGES.md`](PACKAGES.md)), and caches it as
`%TEMP%\opencode\pbmod-cache\<first-mod>-<modset hash>.exe`. The hash covers
the target hash, mod names/versions, patch addresses and patch bytes, so an
edited mod rebuilds. An existing cache file with different contents is refused,
never overwritten. `--copy` is the only mode that writes an `.exe`.

Every launched client gets `PEBBLE_HANDED_OFF=1` (so the updater cannot hand off
to the installed build) and `PEBBLE_BROWSER_LOGIN=0`.

## 3b. Native Rust mods (experimental, opt-in)

`--native-mods <ids>` (or `PEBBLE_NATIVE_MODS`) replaces selected assembly
stubs with compiled Rust from `mods/native/pebble_native`. It is off by
default; without it nothing changes. The launcher injects
`pebble_native.dll` into the suspended client, writes a `call` to a thunk for
each selected hook, and omits the byte patches that hook replaces:

```powershell
python -m mods.clientside.src.launcher --dry-run --native-mods hub_snowman.immune
python -m mods.clientside.src.launcher --launch --local --native-mods hub_snowman.immune
```

The DLL is built on demand (`cargo build --release` in the crate; Rust
toolchain required) and is never committed. `--native-mods` requires memory
mode (not `--copy`). Hook ids come from the per-mod manifests under
`mods/native/pebble_native/manifest/` merged with the `native/manifest.json` of
every native mod found in the extra-mod roots (`PEBBLE_EXTRA_MODS`, the sibling
znw_pb-server checkout, the `mods/znw` submodule). Server-owned native mods
(e.g. `hub_preview`, `hub_snowman`) live in znw_pb-server. See
[`../../docs/tooling/NATIVE_MODS.md`](../../docs/tooling/NATIVE_MODS.md).

## 4. Local server + mods

`--local` is a preset that fills only values you did not pass explicitly:

- game server: `127.0.0.1:28444`
- local auth/website: `http://127.0.0.1:28081`
- title label: `Pebble custom`
- saves root: `_re\local-profile`

It also resolves `--worldedit-routing` to **local**: `//pos1`, `//pos2`,
`//set`, `//undo` and `//replace` are rewritten to the local server's dot
commands. Pass `--worldedit-routing server` to keep `//` lines untouched even
on the emulator.

One script starts services and the modded client. Pass `-GameExe` because the
script's own default searches `%APPDATA%\Pebble\updates`, where this install is
not present:

```powershell
powershell -ExecutionPolicy Bypass -File _re\start_local.ps1 -AllowSharedProfile -GameExe "$env:LOCALAPPDATA\Programs\Pebble\Pebble.exe"
```

Add `-GuestMode` for unauthenticated local testing, `-NoMods` for a raw
unmodded client, or `-NoGame` to start only the services.

Or run services and client separately:

```powershell
# terminal 1: local auth + game server only
powershell -ExecutionPolicy Bypass -File _re\start_local.ps1 -NoGame -GuestMode

# terminal 2: modded client against them
mods\launch.cmd --launch --local
```

Manual server-only form:

```powershell
$env:PEBBLE_PORT = '28444'
$env:PEBBLE_ACCOUNT_DB = ''          # guest mode; any name works
$env:PEBBLE_ADMIN_USERS = 'test'
python _re\server.py
```

In another terminal:

```powershell
python _re\local_auth.py --port 28081
mods\launch.cmd --launch --local
```

`PEBBLE_HALL_CELLS` loads the local Hall snapshot; `start_local.ps1` sets it
when `_re\state\hall_cells_hub_terraform_fit.txt` exists.

## 5. Local proxy + mods

```powershell
# terminal 1: proxy listens on 127.0.0.1:28443 -> pebbleworlds.com:28443
python _re\proxy.py

# terminal 2: modded client through the proxy
mods\launch.cmd --launch --proxy
```

`--proxy` sets server `127.0.0.1:28443`, title `Pebble proxy` and the official
website `https://pebbleworlds.com`, and resolves `--worldedit-routing` to
**server**: every `//...` line is left untouched for the official server's own
WorldEdit (`//pos1`, `//set`, ...). `_re\start_proxy_client.ps1` launches the
same thing; pass `-GameExe "$env:LOCALAPPDATA\Programs\Pebble\Pebble.exe"` if
its default `%APPDATA%\Pebble\updates` search finds nothing.

## 6. Official server, direct with mods

```powershell
mods\launch.cmd --launch
```

No preset is applied, so the client uses its normal official settings.
`--worldedit-routing auto` resolves to **server** here (no local emulator),
so `//pos1` is passed to the official server verbatim.

## 7. Autologin

```powershell
mods\launch.cmd --launch --local --autologin
```

With `--launch`, a background thread drives the title menu instead of patching
it: it finds a visible top-level window whose title contains
`--autologin-title` (default `Pebble`), narrows to the pid it just launched,
brings the window to the foreground and sends at most `--autologin-presses`
Enter presses (default 4), 2 seconds apart. With `psutil` installed it stops as
soon as the process has an established connection to the server port (from
`PEBBLE_SERVER`, else `28443`); without `psutil` it cannot confirm the join and
stops after the first press. It foregrounds the window before sending any keys.

## 8. In-game verification (agents, background)

`mods/clientside/src/verify_ingame.py` launches a throwaway client, signs in as a
throwaway account, joins the Hub and watches for survival. The Rust `bglogin`
tool (znw_pb-server `mods/bglogin/native/`, wrapped by
`mods/clientside/src/bglogin.py`) drives the client by posting
`WM_KEYDOWN`/`WM_CHAR`/`WM_KEYUP` to the game's HWND with `PostMessageW`, so
**no window is foregrounded** and the user's own game is never touched. The shim
builds the tool on first use (Rust toolchain required, `cargo` on PATH or in
`%USERPROFILE%\.cargo\bin`):

```powershell
python -m mods.clientside.src.verify_ingame --user znwtest1 --duration 90
python -m mods.clientside.src.verify_ingame --native-mods hub_preview.section_count,hub_preview.section_draw,hub_preview.section_block,hub_preview.section_fog_near,hub_preview.section_fog_far --duration 90
python -m mods.clientside.src.verify_ingame --visible --linger 20 --inject-marker --user znwtest1
python -m mods.clientside.src.bglogin --launch --saves "$env:TEMP\throwaway" --user znwtest1 --command .hub
```

Every run uses its own `--saves` root (default: a fresh temp directory) and only
closes processes it started. With `--visible` the window is placed in free
desktop space without being activated (resized to fit if needed; placement is
retried for `--visible-wait` seconds while another Pebble window blocks it),
otherwise it is moved off-screen (`--no-park` keeps it where it is). See
[`../../docs/tooling/INGAME_VERIFICATION.md`](../../docs/tooling/INGAME_VERIFICATION.md)
for the evidence it checks (server poses, crash dumps, `crash.txt`) and the
`--screenshot` capture.

## Useful flags

| flag | effect |
|---|---|
| `--local` | preset: local emulator `28444`, web `28081`, saves `_re\local-profile` |
| `--proxy` | preset: proxy `28443`, official website, title `Pebble proxy` |
| `--worldedit-routing auto/local/server` | how `//` lines are handled: `local` routes WorldEdit `//pos1`/`//set`/`//undo`/`//replace` to our emulator's dot commands; `server` leaves them untouched for the server's own WorldEdit; `auto` follows the preset (default: `auto`; alias `--worledit-routing`) |
| `--launch` | start the game (memory patched unless `--copy`) |
| `--memory` | explicit form of the default memory mode |
| `--copy` | optional on-disk patched copy; with `--launch` runs that copy |
| `--dry-run` | validate patches against the installed build; write nothing |
| `--list` | show every mod and patch address/bytes |
| `--game PATH` | use a specific `Pebble.exe` |
| `--assets PATH` | assets directory (`PEBBLE_ASSETS`) |
| `--cache DIR` | cache directory for `--copy` |
| `--saves PATH` | `PEBBLE_SAVES` save/account root |
| `--server HOST:PORT` | `PEBBLE_SERVER` |
| `--server-name NAME` | title-screen server label |
| `--web-url URL` | website login base URL |
| `--autologin` | press Play on the title menu after launch |
| `--autologin-presses N` | maximum Enter presses (default 4) |
| `--autologin-title TEXT` | window title substring (default `Pebble`) |
| `--mod FILE.pbmod` | optional custom package (repeatable); replaces the built-in set |
| `--mods-dir DIR` | directory of `*.pbmod` packages instead of the built-in set |
| `--layout streamed/normal/none` | `PEBBLE_LAYOUT` for the launched client (default `streamed`, 2496-block wrap; `normal` = 1248; `none` leaves it unset) |
| `--world-size BLOCKS` | experimental opt-in: patch the world chunk-grid width (112..4096, multiple of 16); see `../../docs/src/world/WORLD_SIZE.md` |
| `--native-mods IDS` | experimental opt-in: compiled Rust native mods (comma list or `all`, env `PEBBLE_NATIVE_MODS`); replaces selected assembly stubs; memory mode only |

`--local` and `--proxy` are mutually exclusive and only fill values you did not
pass explicitly.

## Troubleshooting

- **Wrong build / hash**: `--dry-run` refuses a `Pebble.exe` whose SHA-256 is
  not `ddda...23bd`; check that `--game` points at the 2026121602 install.
- **`pefile` missing**: `python -m pip install pefile`.
- **Game window hidden**: the launcher forces a normal show state; autologin
  also needs a visible, focusable window.
- **Port already in use**: stop the listener on `28444`/`28081` (local) or
  `28443` (proxy), or pass different ports to the server and launcher.
- **Title screen stays open**: press Play, or use `--autologin`.
- **No mods appear to work**: `mods\launch.cmd --dry-run` should print
`Verified 93 patches from 15 mod(s)`; a launch prints
`memory: 93 patches from 15 mod(s)`.