# Launching Pebble with mods

All commands below run from the **repository root** on Windows, with Python 3
and `pefile` installed. The current target is **build 2026122301** (2301 is THE
build), normally the extracted copy at
`%TEMP%\opencode\Pebble-2301\Pebble\Pebble.exe`, SHA-256
`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`.
The previous builds, 2026122103 (`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
which needs an explicit `--saves` together with `--local`) and 2026122001
(`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) and
2026121602 (`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
installed at `%LOCALAPPDATA%\Programs\Pebble\Pebble.exe` on the target machine),
are still supported with `--build 2001` / `--build 1602` for tests.

The per-mod sources are still named `*_1207.py`, and their own constants are the
**1602** table: a mod declares its 2103 (and 2001) constants in a `BUILDS`
overlay. 2026121207 is only the historical baseline the first offsets were
derived from.

## Launcher defaults

Without overrides, `python -m mods.clientside.src.launcher` (or
`mods\launch.cmd`) resolves:

- **game** (`--game`): the first `Pebble.exe` of build 2103 found in
  `%APPDATA%\Pebble\updates\2026122103\Pebble`,
  `%LOCALAPPDATA%\Programs\Pebble`, then `%TEMP%\opencode\Pebble-2103\Pebble`
  (the extracted working copy used here). `--build 2001` / `--build 1602`
  resolve the same candidates for their build instead.
- **assets** (`--assets`): `<game folder>\assets`, exported to the game as
  `PEBBLE_ASSETS`.
- **cache** (`--cache`): `%TEMP%\opencode\pbmod-cache`, used only by `--copy`.
- **saves** (`--saves`): unset by default; `--local` sets
  `<repo>\_re\local-profile` for the default build (the user's own game).
  `--local` with any non-default build (`--build 1602`, or a 1602 exe
  identified by its hash) refuses to guess: pass an explicit throwaway
  `--saves` root, because such a client can sign in with its built-in default
  account (`test`, the user's account on our dev server).

## Build switch (`--build`)

`--build ID` targets a registered build (`mods/clientside/src/builds.py`:
`2103`, `2001`, `1602`); without it the build is identified from `--game`'s
SHA-256, and 2103 is the fallback default. **2103 is the build we ship
against**; 2001 is the previous build and 1602 the one before it - they stay
because the per-build tables use 1602's constants as their base (tests still
exercise them with `--build 2001` / `--build 1602`).
For `2103` (and `2001`) the launcher

- resolves `--game`/`--assets` from the default build when they are not given
  (`%TEMP%\opencode\Pebble-2103\Pebble` here),
- exports `PEBBLE_NO_DIAGNOSTICS=1` so the client's startup diagnostics
  (`/api/startup/v1`) never report a private-server launch to the vendor,
- passes `--reset-gpu` (`PEBBLE_RESET_GPU=1`) only when asked, to clear a stuck
  `gpu.lock` / `gpu-attempts.txt` retry state,
- on `2001` skips the 1602 autologin (`--autologin`): its sign-in form is driven
  by `bglogin join --build 2001` instead (2103 shares that form; use
  `bglogin join --build 2103` too),
- loads only the mods that declare a table for the target build (`skipped
  <mod>: no table for build 2103` otherwise): today `v-trigger` is the only
  skipped mod on 2103 and 2001.

```powershell
python -m mods.clientside.src.launcher --dry-run          # 2103, the default
python -m mods.clientside.src.launcher --launch --local   # the user's game
python -m mods.clientside.src.launcher --dry-run --build 2001 --game "$env:TEMP\opencode\Pebble-2001\Pebble\Pebble.exe"
python -m mods.clientside.src.launcher --dry-run --build 1602 --game "$env:LOCALAPPDATA\Programs\Pebble\Pebble.exe"
python -m mods.clientside.src.launcher --launch --local --build 1602 --saves "$env:TEMP\throwaway-1602"
```

With no action flag, the launcher behaves as `--list`.

## 1. Verify first (always safe)

```powershell
mods\launch.cmd --dry-run
```

Expected (the counts move as mods are ported; these are current):

```text
Build 2103 (2026122103) from C:\Users\<you>\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe
skipped v-trigger: no table for build 2103
Verified 148 patches from 19 mod(s), skipped 1
extra mod chat_notice_1602 0.3.0 from znw_pb-server (submodule)
...                                (one line per extra mod)
WorldEdit routing: server
caves 2103: 23 runtime-verified, 0 proposed
Nothing written; no game process started.
```

With `--no-extra-mods` the built-in roster alone gives `Verified 102 patches
from 12 mod(s), skipped 1` on 2103 (`94` on 2001).

The first line names the resolved build and the `--game` path. `--dry-run` reads
that exe, checks each mod's target SHA-256 and every original byte, and writes
nothing: no cache, no exe, no game process.

## 2. Inspect the mods

```powershell
mods\launch.cmd --list
```

prints each mod's name, version and target build, its description, and every
patch as `name  VA-or-offset  original-hex -> patch-hex`:

```text
creative-unlocker 1.3.0  target build 2026122001
  ...
  creative-inventory-gate-1        0x14046269e       0f85d1000000 -> 909090909090

pose-motion 0.1.0  target build 2026122001
  ...
  pose-motion-branch               0x1403f6144       742a -> 9090
```

For 2103 the built-in set is 12 mods with 102 patches (v-trigger has no 2103
table and is skipped); on 2001 it is 12 mods with 94 patches, and for the
oldest build, `--build 1602`, it is still 13 mods with 75 patches. `--list`
writes nothing.
`--archived` appends the archived `full-illumination` mod (1602 only).

### Extra mods (server-owned mods from znw_pb-server)

The launcher also loads the server-owned mods (chat notices, Hub snowman, Hub
speed, Hall Night Vision, ...) from znw_pb-server. Each mod is one folder with
one `*_1602.py` entry module under a mods root (the `_1602` name is historical:
the entry declares `BUILD_IDS = ("1602", "2001")` and its own `BUILDS` overlay);
roots are tried in this order and de-duplicated by entry name (first wins):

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
powershell -ExecutionPolicy Bypass -File _re\start_local.ps1 -AllowSharedProfile -GameExe "$env:TEMP\opencode\Pebble-2001\Pebble\Pebble.exe"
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
same thing; pass `-GameExe "$env:TEMP\opencode\Pebble-2001\Pebble\Pebble.exe"` if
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
mods\launch.cmd --launch --local --login-as test
```

On 2801 with the default local endpoints, both commands use native jumps.
`--autologin` resumes the profile's remembered account; `--login-as` also
requires an exact username match. Sign in once normally for a new profile.
Use `--saves` to choose another profile. The launcher leaves the saved
session in place. The client loads it, checks the name again and takes its
normal reconnect path once. No UI input is sent. Requires memory mode
and native mods. Missing or mismatched profiles stop before launch.

For legacy menu automation, a background thread drives the title menu instead of patching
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
| `--autologin` | resume the saved session on local 2801; legacy menu automation elsewhere |
| `--login-as NAME` | resume only the named saved session on local 2801 |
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
  not `25bc...1816` (2001) or `ddda...23bd` (1602); check that `--game` points at
  the 2026122001 install (or pass `--build 1602` for the old one).
- **`pefile` missing**: `python -m pip install pefile`.
- **Game window hidden**: the launcher forces a normal show state; autologin
  also needs a visible, focusable window.
- **Port already in use**: stop the listener on `28444`/`28081` (local) or
  `28443` (proxy), or pass different ports to the server and launcher.
- **Title screen stays open**: press Play, or use `--autologin` (local 2801 or 1602;
  2001 signs in through its form, see `bglogin`).
- **No mods appear to work**: `mods\launch.cmd --dry-run` should print
  `Verified 138 patches from 19 mod(s), skipped 1` (with the extra mods
  present); a launch prints `memory: 138 patches from 19 mod(s)`.
