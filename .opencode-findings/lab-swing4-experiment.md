# Lab experiment: swing_trace4.py (swing-trace-run5.log)

## Executive summary

All three steps ran successfully: the hotbar seed matched the expected read-back, the patcher produced `swing_trace4.py` (177 lines), and the experiment exited with code 0 after reaching the Hub and the arena. No Pebble process remained afterwards, so no `Stop-Process` was needed.

## STEP 1 - seed_normal.ps1 output (verbatim)

Command:
```
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $u 'seed_normal.ps1') -Mode Seed -ItemId 553 -Count 1 -SlotIndex 0 2>&1 | ForEach-Object { [string]$_ }
```

Output:
```
seeded from normal-backup-3dce77d19e5419a1bd08ab93d6ab191d-20261230-210926.json: main[0] = id 553 x1, sel 0
  main[0..5]: {"data":0,"id":553,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":256,"n":4}
  sel: "sel":0
  read back equal document: True
```

Expected line (`main[0] = id 553 x1, sel 0`) and `read back equal document: True` both present.

## STEP 2 - make_swing4.py output (verbatim)

Output:
```
written swing_trace4.py 177 lines
exit 0
```

`make_swing4.py` was written to `C:\Users\User\AppData\Local\Temp\opencode\user-launch\make_swing4.py` with the exact content given, and `swing_trace4.py` (7,366 bytes) was created next to it.

## STEP 3 - experiment run (verbatim)

Command:
```
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$u = Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch'
$py = 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
'games before: ' + @(Get-Process -Name Pebble -ErrorAction SilentlyContinue).Count
$out = & $py (Join-Path $u 'swing_trace4.py') 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble' 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs' znwtestZ 2>&1 | ForEach-Object { [string]$_ }
$out | Set-Content (Join-Path $u 'swing-trace-run5.log')
'exit ' + $LASTEXITCODE
```

Output (from the log `C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing-trace-run5.log`):

```
games before: 0
exit 0
   swing: account znwtestZ  saves C:\Users\User\AppData\Local\Temp\pebble-swing-j7d7rvfb
   swing: dummy pid 9816
   swing: client hwnd 0x920792 pid 1592
   swing: first control          22:01:27.835 C>S 42: {"type":"milestone","stage":"got_control"}
   swing: the client's own outfit frames: 2
      {"look":270950950}
      {"held":{"id":553},"look":119490681,"sil":0}
   swing: .hub #1 arrived        22:01:46.349 C>S 68: {"type":"channel_chat","text":".hub","global":true,"look":119490681}
   swing: in the Hub                          
   swing: in the arena                        
   swing: in the arena: {"gate": {"pvp": 1, "kind": 1, "sessionKind": 1, "editable": 0, "entities": 1, "roster": 2, "players": 0, "pos": [15.5, 65, 112.5], "look": [1.57, -0.37], "health": 20, "dead": 0}, "counts": {"gate": 530, "actionUpdate": 189, "resolveA": 189, "afterHook": 307, "reach0": 307, "scanKept": 614, "scanFound": 307, "actorsArrayEmpty": 307, "secondBranch": 307, "secondNoPick": 307}}
   swing: phase click: {"gate": 477, "afterHook": 477, "reach0": 477, "scanKept": 954, "scanFound": 477, "actorsArrayEmpty": 477, "secondBranch": 477, "secondNoPick": 477, "actionUpdate": 252, "resolveA": 252}
   swing: phase force+click: {"gate": 1011, "afterHook": 1012, "reach0": 1012, "scanKept": 2780, "scanFound": 1012, "actorsArrayEmpty": 1012, "secondBranch": 1012, "secondNoPick": 1012, "actionUpdate": 756, "resolveA": 756, "rayNone": 113, "pickerNone": 113, "rayHit": 643, "pickerTarget": 643}
   swing: phase force+hold: {"gate": 567, "afterHook": 567, "reach0": 567, "scanKept": 1611, "scanFound": 567, "actorsArrayEmpty": 567, "secondBranch": 567, "secondNoPick": 567, "actionUpdate": 477, "resolveA": 477, "rayNone": 94, "pickerNone": 94, "rayHit": 383, "pickerTarget": 383}
   swing: after the clicks: {"gate": {"pvp": 1, "kind": 1, "sessionKind": 1, "editable": 0, "entities": 1, "roster": 2, "players": 0, "pos": [14.45, 65, 109.95], "look": [2.17, -0.82], "health": 20, "dead": 0}, "counts": {"mark:phase click": 1, "gate": 2118, "afterHook": 2118, "reach0": 2118, "scanKept": 5519, "scanFound": 2118, "actorsArrayEmpty": 2118, "secondBranch": 2118, "secondNoPick": 2118, "actionUpdate": 1535, "resolveA": 1535, "mark:phase force+click": 1, "rayNone": 242, "pickerNone": 242, "rayHit": 1041, "pickerTarget": 1041, "mark:phase force+hold": 1}, "hookErrors": []}
      first pickerNone: {"t": 83620, "detail": {"item": {"id": 4794418469739236000, "param": 1122268046}, "caller": "0x1403132ef", "out": "-1", "flag52e0": 0, "f52c4": 8, "session": 1, "candidates": 2812706456896}}
      first pickerTarget: {"t": 87670, "detail": {"item": {"id": 4795682951062480000, "param": 1121549783}, "caller": "0x1403132ef", "out": "32", "flag52e0": 0, "f52c4": 8, "session": 1, "candidates": 2812706456896}}
      first scanKept: {"t": 75355, "detail": {"len": 1}}
      first rayHit: {"t": 87670, "detail": {"out": "32"}}
      first rayNone: {"t": 83620, "detail": {"out": "-1"}}
      first reach0: {"t": 75355, "detail": 0}
   swing: guard {"n": 1724, "pass": 1283, "fail": [441, 0, 0, 0], "last": "1,0,255,2", "changed": 2, "samples": [{"t": 66469, "v": [0, 0, 255, 2], "forced": false}, {"t": 83620, "v": [1, 0, 255, 2], "forced": true}]}
   swing: player_hit frames from this client: 0
   swing: player_hit frames relayed back to this client: 0
   swing: client closed
```

(Note: the two lines `swing: in the Hub` and `swing: in the arena` are 43 characters long each and carry trailing spaces after the label — the script's `say(label, value)` prints `f"swing: {label:<22} {stamp(line) if line else 'TIMEOUT':<12} {line[13:150] if line else ''}"` (`swing_trace4.py:55`), so the short value "yes"/"NO" is consumed by the `stamp(...)` and `line[13:150]` formatting and the printed line ends after the padding. The arena arrival is confirmed by the following line's gate `"pos": [15.5, 65, 112.5]`.)

Exit code: 0. No traceback was printed.

## STEP 4 - remaining game process

Check after the run:
```
games after: 0
```
The script's client (`client hwnd 0x920792 pid 1592`) printed `swing: client closed` and no Pebble process was alive afterwards, so no `Stop-Process` was run.
