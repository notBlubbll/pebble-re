# Facing proof run 1 (Pebble 2301, account znwtestY)

## Executive summary

- Patcher `make_facing_proof.py` (written to `C:\Users\User\AppData\Local\Temp\opencode\user-launch\make_facing_proof.py`) ran clean and printed:
  ```
  written facing_probe.js and facing_proof.py 167 lines
  exit 0
  ```
- Proof ran with `games before: 0`, finished with `exit 0`, no traceback, and both `look after ...` lines read `[1.5707963705062866, 0]` (+pi/2, pitch 0).
- Home verdict was `NOT the remembered place` (`arrived from the portal at None`); Creative verdict was `LANDED ON THE CENTRE`.
- No game process remained afterwards (0 Pebble processes), so no `Stop-Process` was needed; the script printed `proof: client closed`.

## Step 1 — patcher

File: `C:\Users\User\AppData\Local\Temp\opencode\user-launch\make_facing_proof.py`
Command: `& 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe' 'C:\Users\User\AppData\Local\Temp\opencode\user-launch\make_facing_proof.py'`

Verbatim output:
```
written facing_probe.js and facing_proof.py 167 lines
exit 0
```

Produced files: `C:\Users\User\AppData\Local\Temp\opencode\user-launch\facing_probe.js` and `C:\Users\User\AppData\Local\Temp\opencode\user-launch\facing_proof.py`.

## Step 2 — proof run

Command (PowerShell):
```powershell
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$u = Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch'
$py = 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
'games before: ' + @(Get-Process -Name Pebble -ErrorAction SilentlyContinue).Count
$out = & $py (Join-Path $u 'facing_proof.py') 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble' 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs' znwtestY 2>&1 | ForEach-Object { [string]$_ }
$out | Set-Content (Join-Path $u 'facing-proof-run1.log')
'exit ' + $LASTEXITCODE
$out | Select-Object -First 90 | ForEach-Object { '   ' + $_.Substring(0, [Math]::Min(400, $_.Length)) }
```

Full log saved at `C:\Users\User\AppData\Local\Temp\opencode\user-launch\facing-proof-run1.log` (19,628 lines).

Verbatim `games before` / exit code:
```
games before: 0
exit 0
```

Every `proof:` line, verbatim:
```
proof: client pid 21696
proof: counters at sign-in: {"entry_landing_requests": "0", "entry_landing_done": "0", "entry_landing_kept": "0", "entry_landing_expired": "0", "chat_notice_snap_entries": "0", "chat_notice_snap_requests": "0", "position_snap_done": "0"}
proof: watchpoint: armed
proof: placed  (spawn was [70.705, 65, 64.47])
proof: the client settled at [73.705, 65, 64.47]; counters {"entry_landing_requests": "0", "entry_landing_done": "0", "entry_landing_kept": "0", "entry_landing_expired": "0", "chat_notice_snap_entries": "0", "chat_notice_snap_requests": "0", "position_snap_done": "0"}
proof: in the Hub at [73.705, 65, 64.47]
proof: state 0 peek 5; placed
proof: portal frame: yes
proof: the first Home positions after the portal (0.4 s apart):
proof: arrived from the portal at None   (remembered [73.705, 65, 64.47], spawn [70.705, 65, 64.47])
proof: look after the Home landing: [1.5707963705062866, 0]   (+pi/2 = 1.5708; the game's own entry facing = pi = 3.1416)
proof: verdict Home: NOT the remembered place
proof: counters after the portal: {"entry_landing_requests": "1", "entry_landing_done": "1", "entry_landing_kept": "0", "entry_landing_expired": "0", "chat_notice_snap_entries": "1", "chat_notice_snap_requests": "0", "position_snap_done": "0"}
proof: creative joined: yes
proof: in the Creative Home at [512.5, 64, 512.5]  (the centre is [512.5, 64.01, 512.5])
proof: look after the Creative Home landing: [1.5707963705062866, 0]   (+pi/2 = 1.5708)
proof: verdict Creative: LANDED ON THE CENTRE
proof: counters at the end: {"entry_landing_requests": "2", "entry_landing_done": "2", "entry_landing_kept": "0", "entry_landing_expired": "0", "chat_notice_snap_entries": "2", "chat_notice_snap_requests": "0", "position_snap_done": "0"}
proof: position writes after 'to the place' (watchpoint; PC = instruction after the writer):
proof: client closed
```

Verbatim server section printed at the end of the log:
```
--- server: entry landing lines and the client's first poses after each
   22:08:29.919 S>C 138: {"type":"home_portal_opened","request":5,"owner":"124ee63261df44b5533134c89dad4d00","name":"znwtestY","seed":119343040105467,"terrain":39}
   22:08:30.097 entry landing: znwtestY is told to land at [1273.5, 66, 1192.5] on entering realm kind 0
   22:10:08.394 entry landing: znwtestY is told to land at [512.5, 64.01, 512.5] on entering realm kind 2
   22:10:09.694 creative centre: znwtestY is at the centre of the Creative Home at [512.5, 64, 512.5]
```

Search of the log for `Traceback|Error:` returned no matches.

## Step 3 — process cleanup

After the run, `Get-Process -Name Pebble` returned 0 processes; the script closed its own client (`proof: client closed`), so no `Stop-Process` was issued.
