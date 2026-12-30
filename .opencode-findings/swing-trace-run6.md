# Lab run 6: swing_trace5.py (Pebble 2301, account znwtestZ)

Date: 2026-12-30. Project root (cwd): `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`.
Lab dir: `C:\Users\User\AppData\Local\Temp\opencode\user-launch` (Windows PowerShell via `shell` tool).
Full run log: `C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing-trace-run6.log` (25 lines).
No project source files were changed.

## Executive summary

- Step 1 (Seed) passed: `main[0] = id 553 x1, sel 0` and `read back equal document: True`.
- Step 2 (generator) passed: `written swing_trace5.py 215 lines`.
- Step 3 ran to completion with exit code 0 and no traceback. `games before: 0`.
- The client entered the Hub and the arena, the real Ctrl was delivered with `foreground=True`,
  but the script reported `stance 1 not reached - no clicks sent`; both `player_hit frames` counts are 0.
- No game process remained at the end (the script printed `swing: client closed`; `Get-Process -Name Pebble` count is 0),
  so Step 4 (`Stop-Process`) was not needed.

## Step 1 - Seed output (verbatim)

```
seeded from normal-backup-3dce77d19e5419a1bd08ab93d6ab191d-20261230-210926.json: main[0] = id 553 x1, sel 0
  main[0..5]: {"data":0,"id":553,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":256,"n":4}
  sel: "sel":0
  read back equal document: True
```

Command run:
```
$u = Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $u 'seed_normal.ps1') -Mode Seed -ItemId 553 -Count 1 -SlotIndex 0 2>&1 | ForEach-Object { [string]$_ }
```

## Step 2 - Generator output (verbatim)

```
written swing_trace5.py 215 lines
```

Command run:
```
$u = Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch'
$py = 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $py (Join-Path $u 'make_swing5.py') 2>&1 | ForEach-Object { [string]$_ }
```

## Step 3 - Experiment run

Command run (workdir `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`):
```
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$u = Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch'
$py = 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
'games before: ' + @(Get-Process -Name Pebble -ErrorAction SilentlyContinue).Count
$out = & $py (Join-Path $u 'swing_trace5.py') 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble' 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs' znwtestZ 2>&1 | ForEach-Object { [string]$_ }
$out | Set-Content (Join-Path $u 'swing-trace-run6.log')
'exit ' + $LASTEXITCODE
$out | Select-Object -First 100 | ForEach-Object { '   ' + $_.Substring(0, [Math]::Min(2600, $_.Length)) }
```

Pre-run line:
```
games before: 0
```

Exit code line:
```
exit 0
```

`swing:` output lines (all 25 log lines, in order, verbatim from `swing-trace-run6.log`):

```
swing: account znwtestZ  saves C:\Users\User\AppData\Local\Temp\pebble-swing-u04vo2dc
swing: dummy pid 20372
swing: client hwnd 0x101122c pid 8384
swing: first control          22:18:07.039 C>S 42: {"type":"milestone","stage":"got_control"}
swing: the client's own outfit frames: 2
   {"look":270950950}
   {"held":{"id":553},"look":51711034,"sil":0}
swing: .hub #1 arrived        22:18:15.654 C>S 67: {"type":"channel_chat","text":".hub","global":true,"look":51711034}
swing: in the Hub                          
swing: in the arena                        
swing: in the arena: {"gate": {"pvp": 1, "kind": 1, "sessionKind": 1, "editable": 0, "entities": 1, "roster": 2, "players": 0, "pos": [15.5, 65, 112.5], "look": [1.57, 0], "health": 20, "dead": 0}, "counts": {"gate": 1027, "actionUpdate": 342, "resolveA": 342, "afterHook": 308, "reach0": 308, "scanKept": 616, "scanFound": 308, "actorsArrayEmpty": 308, "secondBranch": 308, "secondNoPick": 308}}
swing: guard on entering the arena: 0,0,255,2
swing: phase posted-ctrl: {"gate": 137, "afterHook": 137, "reach0": 137, "scanKept": 274, "scanFound": 137, "actorsArrayEmpty": 137, "secondBranch": 137, "secondNoPick": 137, "actionUpdate": 34, "resolveA": 34}
swing: guard after the posted Ctrl: 0,0,255,2
swing: real ctrl #1: foreground=True action=ctrl cursor=762,419
swing: phase real-ctrl: {"gate": 295, "afterHook": 295, "reach0": 295, "scanKept": 590, "scanFound": 295, "actorsArrayEmpty": 295, "secondBranch": 295, "secondNoPick": 295, "actionUpdate": 21, "resolveA": 21}
swing: guard real-ctrl: 0,0,255,2
swing: stance 1 not reached - no clicks sent
swing: after the clicks: {"gate": {"pvp": 1, "kind": 1, "sessionKind": 1, "editable": 0, "entities": 1, "roster": 2, "players": 0, "pos": [15.5, 65, 112.5], "look": [1.57, 0], "health": 20, "dead": 0}, "counts": {"gate": 434, "afterHook": 434, "reach0": 434, "scanKept": 868, "scanFound": 434, "actorsArrayEmpty": 434, "secondBranch": 434, "secondNoPick": 434, "actionUpdate": 56, "resolveA": 56, "mark:phase posted-ctrl": 1, "mark:phase real-ctrl": 1}, "hookErrors": []}
   first scanKept: {"t": 21615, "detail": {"len": 1}}
   first reach0: {"t": 21615, "detail": 0}
swing: guard {"n": 398, "pass": 0, "fail": [398, 0, 0, 0], "last": "0,0,255,2", "changed": 1, "samples": [{"t": 4499, "v": [0, 0, 255, 2], "forced": false}]}
swing: player_hit frames from this client: 0
swing: player_hit frames relayed back to this client: 0
swing: client closed
```

No traceback was printed. `swing-trace-run6.log` contains exactly these 25 lines (`lines in log: 25`).

Notes on preferred elements:
- `.hub` / `in the Hub` / `in the arena`: lines 8, 9, 10 above.
- `in the arena: {...}`: line 11 above.
- `guard ...` lines: lines 12 (`guard on entering the arena`), 14 (`guard after the posted Ctrl`), 17 (`guard real-ctrl`), 22 (`guard {...}`).
- `real ...` lines: line 15 (`real ctrl #1: foreground=True action=ctrl cursor=762,419`); line 18 is `stance 1 not reached - no clicks sent`, so no real click lines were produced.
- `phase ...` lines: lines 13 (`phase posted-ctrl`) and 16 (`phase real-ctrl`).
- `first ...` lines: lines 20, 21.
- `player_hit frames` lines: lines 23, 24.

## Step 4 - Game process cleanup

After the run, in a separate shell call:
```
'Pebble processes now: ' + @(Get-Process -Name Pebble -ErrorAction SilentlyContinue).Count
```
Output:
```
Pebble processes now: 0
```
The script's own client (`client hwnd 0x101122c pid 8384`) printed `swing: client closed`; no Pebble process remained, so `Stop-Process` was not needed.

## Interpretation (at most two sentences)

The lab client reached the Hub and arena and received the real Ctrl keystroke in the foreground, but the stance-1 state (guard `0,0,255,2`) never changed, so the script sent no mouse clicks and recorded 0 player_hit frames both locally and relayed back. The run completed cleanly with exit code 0 and left no game process running.