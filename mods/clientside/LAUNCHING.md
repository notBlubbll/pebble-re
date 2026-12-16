# Launching Pebble with mods

All commands below run from the **repository root** on Windows, with Python 3
and `pefile` installed. The target is the installed build
`%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe` (SHA-256
`8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`).

## 1. Verify first (always safe)

```powershell
mods\launch.cmd --dry-run
```

Expected:

```text
Verified 64 patches from 10 mod(s) against C:\Users\<you>\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe
Nothing written; no game process started.
```

No executable is modified and no `.pbmod` file is needed.

## 2. Local server + mods

`--local` is a preset for the local emulator:

- game server: `127.0.0.1:28444`
- local auth/website: `http://127.0.0.1:28081`
- title label: `Pebble custom`
- saves root: `_re\local-profile`

### Easiest: one script starts services and the modded client

```powershell
powershell -ExecutionPolicy Bypass -File _re\start_local.ps1 -AllowSharedProfile
```

Add `-GuestMode` for unauthenticated local testing. Add `-NoMods` to launch a
raw unmodded client instead. Use `-NoGame` to start only the services.

### Or start services and the client separately

```powershell
# terminal 1: start only the local auth + game server (uses _re\state and the fitted Hall map if present)
powershell -ExecutionPolicy Bypass -File _re\start_local.ps1 -NoGame -GuestMode

# terminal 2: launch the modded client against them
mods\launch.cmd --launch --local
```

Manual server-only form, if you prefer setting the environment yourself:

```powershell
$env:PEBBLE_PORT = '28444'
$env:PEBBLE_ACCOUNT_DB = ''          # guest mode; any name works
$env:PEBBLE_ADMIN_USERS = 'OfflineTest,OfflineTest2'
$env:PEBBLE_HALL_CELLS = (Join-Path (Get-Location) '_re\state\hall_cells_hub_terraform_fit.txt')
python _re\server.py
```

In another terminal:

```powershell
python _re\local_auth.py --port 28081
mods\launch.cmd --launch --local
```

The local Hall snapshot is loaded from `PEBBLE_HALL_CELLS`. The fitted Hub
Terraform snapshot lives at `_re\state\hall_cells_hub_terraform_fit.txt` and
takes about half a minute to apply on first join.

## 3. Local proxy + mods

```powershell
# terminal 1: proxy listens on 127.0.0.1:28443 -> pebbleworlds.com:28443
python _re\proxy.py

# terminal 2: modded client through the proxy
mods\launch.cmd --launch --proxy
```

`--proxy` sets server `127.0.0.1:28443`, title `Pebble proxy`, and the official
website `https://pebbleworlds.com`. You can also use
`powershell -ExecutionPolicy Bypass -File _re\start_proxy_client.ps1`.

## 4. Official server, direct with mods

```powershell
mods\launch.cmd --launch
```

No server override is passed, so the client uses its normal official settings.

## 5. Optional: patched exe on disk

Memory patching is the default and modifies nothing on disk. To build and run a
cached patched executable instead:

```powershell
mods\launch.cmd --launch --copy
```

To only build the copy and print its path:

```powershell
mods\launch.cmd --copy
```

The cache is `%TEMP%\opencode\pbmod-cache\<first-mod>-<hash>.exe`. Existing
cache files with different contents are never overwritten. The launcher sets
`PEBBLE_HANDED_OFF=1` so the updater cannot replace the patched copy.

## Useful flags

| flag | effect |
|---|---|
| `--local` | preset: local emulator `28444`, web `28081`, saves `_re\local-profile` |
| `--proxy` | preset: proxy `28443`, official website, title `Pebble proxy` |
| `--launch` | start the game (memory patched unless `--copy` is given) |
| `--copy` | optional on-disk patched copy; with `--launch` runs that copy |
| `--dry-run` | validate patches against the installed build; write nothing |
| `--list` | show every mod and patch address/bytes |
| `--saves PATH` | override `PEBBLE_SAVES` save/account root |
| `--server HOST:PORT` | override `PEBBLE_SERVER` |
| `--server-name NAME` | title-screen server label |
| `--web-url URL` | website login base URL |
| `--game PATH` | use a specific `Pebble.exe` |
| `--autologin` | try pressing Play on the title menu after launch |
| `--mod FILE.pbmod` | optional custom package instead of built-in Python mods |
| `--mods-dir DIR` | optional directory of `*.pbmod` packages |

`--local`/`--proxy` only fill in values you did not pass explicitly.

## Troubleshooting

- **Wrong build / hash**: verify the installed 1207 executable and its SHA-256;
  the repo-root `Pebble.exe` is the older 1206 build and is not the default.
- **`pefile` missing**: `python -m pip install pefile`.
- **Game window hidden**: run the launcher normally (it forces a normal show
  state); if launched through a hidden parent, restore the window before
  sending keys/clicks.
- **Port already in use**: stop the existing listener on `28444`/`28081` (local)
  or `28443` (proxy), or pass different ports to the server and launcher.
- **Title screen stays open**: press Play (or use `--autologin`); for local
  server use the local-profile login.
- **No mods appear to work**: run `mods\launch.cmd --dry-run` and check the
  launch line says `memory: 64 patches from 10 mod(s)`.
