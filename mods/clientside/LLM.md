# LLM launch instructions (Pebble with mods)

Use this checklist when you are an LLM/agent asked to launch the game with
mods. Run commands from the repository root in PowerShell.

## Checklist

1. **Set cwd to the repo root** (the directory containing `mods\launch.cmd` and
   `_re\`). All paths below are relative to it.

2. **Verify the installed build and patches**:

   ```powershell
   python -m mods.clientside.src.launcher --dry-run
   ```

   Expected: `Verified 84 patches from 15 mod(s) against ...\Pebble.exe`.
   `full-illumination` is archived and off by default; pass `--archived` to
   include it (16 mods / 85 patches).
   If it fails, check the installed executable path/hash
   (`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).
   The launcher looks in `%APPDATA%\Pebble\updates\2026121602\Pebble` first,
   then `%LOCALAPPDATA%\Programs\Pebble`, and only accepts a directory with
   both `Pebble.exe` and `assets`. Do not patch a different `Pebble.exe`
   (for example an older build).

3. **Choose the target**:

   | goal | start services | launch client |
   |---|---|---|
   | local emulator + mods | `powershell -ExecutionPolicy Bypass -File _re\start_local.ps1 -NoGame -GuestMode` | `mods\launch.cmd --launch --local` |
   | proxy + mods | `python _re\proxy.py` (background) | `mods\launch.cmd --launch --proxy` |
   | official direct + mods | none | `mods\launch.cmd --launch` |
   | optional patched exe copy | none | `mods\launch.cmd --launch --copy` |

   `--local` = `127.0.0.1:28444`, web `http://127.0.0.1:28081`, saves
   `_re\local-profile`, title `Pebble custom`.
   `--proxy` = `127.0.0.1:28443`, web `https://pebbleworlds.com`, title `Pebble proxy`.

4. **Avoid blocking your turn**: `mods\launch.cmd --launch ...` waits for the
   game to exit. For background work use `Start-Process` and capture the
   launcher/game process, or run it in a background shell:

   ```powershell
   $launcher = Start-Process python -ArgumentList @(
       '-m','mods.clientside.src.launcher','--launch','--local'
   ) -WorkingDirectory (Get-Location) -PassThru
   Start-Sleep -Seconds 8
   Get-Process Pebble | Sort-Object StartTime -Descending | Select-Object -First 1 Id,MainWindowTitle,Responding
   ```

   For local services in the background, `_re\start_local.ps1 -NoGame -GuestMode`
   starts `local_auth.py` and `server.py` hidden and returns their PIDs. If the
   ports are already listening, reuse them instead of starting duplicates.

5. **Verify the client actually connected**:

   ```powershell
   Get-NetTCPConnection -RemotePort 28444 -State Established -ErrorAction SilentlyContinue |
       Select-Object LocalPort,RemotePort,OwningProcess
   $log = Get-ChildItem _re\captures\server-*.log | Sort-Object LastWriteTime -Descending | Select-Object -First 1
   Select-String -Path $log.FullName -Pattern '"type":"(hello|welcome|joined|block_snapshot_cells)"' |
       Select-Object -Last 5
   ```

   The modded launch line prints `memory: 84 patches from 15 mod(s)`. The game
   process is named `Pebble`; its window title may be `Loading Pebble.` briefly,
   then `Pebble`.

6. **Title screen / first join**:
   - If the game is on the title screen, press Play (or use `--autologin`).
   - On the local server, the client should auto-join using `_re\local-profile`;
     if it shows `Could not reach the server` / `Lost connection`, verify the
     server listener on `28444` and click Join.
   - The fitted Hall map (675,629 cells, 660 pages) takes ~30 seconds to finish
     applying after `joined`; wait before checking the scene.
   - To hide clientside ambient creatures set `"ambient_life": false` in
     `_re\local-profile\settings.json` (or toggle Ambient Life in Settings).

7. **Report** what you launched (target, PIDs, listener/connection, log line)
   and do not claim success if the process exited or the server log has no
   `joined`.

## Local-server environment notes

- Guest mode: `PEBBLE_ACCOUNT_DB=''` (any login name accepted). Admin names:
  `PEBBLE_ADMIN_USERS='test'` (admin/operator flag gates `/speed` and server WorldEdit).
- Fitted Hall snapshot: `PEBBLE_HALL_CELLS=<repo>\_re\state\hall_cells_hub_terraform_fit.txt`.
  `_re\start_local.ps1` selects it automatically when the file exists.
- Do not point a modded launch at the user's real account/saves unless asked;
  `--local` uses `_re\local-profile`.
- Day lock is on by default (`PEBBLE_DAY_LOCK=0` disables it); local `.time`,
  `.day`, `.night` commands are handled by `_re\server.py`.

## Rules and pitfalls

- **No `.pbmod` required**: built-in Python mods are loaded directly. Do not
  build/copy packages or pass `--mods-dir mods\clientside\packages` (that
  directory is optional/legacy). `--copy` is only needed when the user
  explicitly wants an on-disk patched executable.
- **Memory mode modifies nothing on disk**; it only patches the suspended
  child. The launcher sets `PEBBLE_HANDED_OFF=1` automatically.
- **No local mob summon in 1602**: `/summon ...` is rewritten to `.s ...` by
  `slash-prefix`, and `.s item ...` goes to the proxy's summon-item mirror.
  Do not expect `.s <mob>` to spawn anything client-side.
- **Don't kill unrelated processes**: identify the local server by port
  `28444` (`Get-NetTCPConnection -LocalPort 28444 -State Listen`), the proxy by
  `28443`, and the client by newest `Pebble` PID/start time.
- **Don't commit** `Pebble.exe`, `_re\state\`, `_re\captures\`,
  `_re\local-profile\`, or captures/saves.
- **Tests** (from repo root):

  ```powershell
  python -m unittest _re.test_harvest_offsets _re.test_pbmod _re.test_clientside_unlock_1207 _re.test_god_mode_1207 _re.test_speed_1207 _re.test_slash_prefix_1207 _re.test_tp_bridge_1207 _re.test_v_bridge_1207 _re.test_chat_notice_1207
  ```
- If you need a completely clean local restart, stop only the listeners on
  `28444`/`28081` and the newest `Pebble` process, then repeat steps 2-5.
