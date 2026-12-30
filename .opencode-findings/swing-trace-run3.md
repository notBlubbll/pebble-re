# swing_trace2.py run 3 (znwtestZ, build 2301)

## Executive summary
Pre-flight: Pebble process count = `0`; free C: space = `11421843456` bytes (> 300 MB). Script exited with code `0`. Afterwards Pebble process count = `0` — no game process remained, so no `Stop-Process` was needed. Dummy pid was 28788, client pid 13160.

## Script output (verbatim, 23 lines, saved to `C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing-trace-run3.log`)
```
swing: account znwtestZ  saves C:\Users\User\AppData\Local\Temp\pebble-swing-of2lzxgx
swing: dummy pid 28788
swing: client hwnd 0x38007a4 pid 13160
swing: first control          21:38:29.865 C>S 42: {"type":"milestone","stage":"got_control"}
swing: the client's own outfit frames: 2
   {"look":270950950}
   {"held":{"id":258},"look":3847090,"sil":0}
swing: .hub arrived           21:38:34.534 C>S 66: {"type":"channel_chat","text":".hub","global":true,"look":3847090}
swing: hall join              TIMEOUT      
swing: hall loaded            TIMEOUT      
swing: .arena arrived         21:40:11.709 C>S 68: {"type":"channel_chat","text":".arena","global":true,"look":3847090}
swing: arena arrival          21:40:47.862 arena snap: znwtestZ is in the arena at [15.5, 65, 112.5]
swing: in the arena: {"gate": {"pvp": 1, "kind": 1, "sessionKind": 1, "editable": 0, "entities": 1, "roster": 2, "players": 0, "pos": [15.5, 65, 112.5], "look": [1.57, 0], "health": 19, "dead": 0}, "counts": {"gate": 2452, "afterHook": 2446, "reach0": 2446, "scanKept": 4892, "scanFound": 2446, "hitLoop": 24, "secondBranch": 2446, "secondNoPick": 2446, "actionUpdate": 495, "resolveA": 495, "actorsArrayEmpty": 2422}}
swing: phase click: {"gate": 138, "afterHook": 138, "reach0": 138, "scanKept": 276, "scanFound": 138, "actorsArrayEmpty": 138, "secondBranch": 138, "secondNoPick": 138, "actionUpdate": 23, "resolveA": 23}
swing: phase hold: {"gate": 614, "afterHook": 614, "reach0": 614, "scanKept": 1228, "scanFound": 614, "actorsArrayEmpty": 614, "secondBranch": 614, "secondNoPick": 614, "actionUpdate": 118, "resolveA": 118}
swing: phase move+click: {"gate": 451, "afterHook": 451, "reach0": 451, "scanKept": 902, "scanFound": 451, "actorsArrayEmpty": 451, "secondBranch": 451, "secondNoPick": 451, "actionUpdate": 86, "resolveA": 86}
swing: phase rapid: {"gate": 518, "afterHook": 518, "reach0": 518, "scanKept": 1036, "scanFound": 518, "actorsArrayEmpty": 518, "secondBranch": 518, "secondNoPick": 518, "actionUpdate": 100, "resolveA": 100}
swing: after the clicks: {"gate": {"pvp": 1, "kind": 1, "sessionKind": 1, "editable": 0, "entities": 1, "roster": 2, "players": 0, "pos": [15.5, 65, 112.5], "look": [1.57, 0], "health": 19, "dead": 0}, "counts": {"mark:phase click": 1, "gate": 1725, "afterHook": 1725, "reach0": 1725, "scanKept": 3450, "scanFound": 1725, "actorsArrayEmpty": 1725, "secondBranch": 1725, "secondNoPick": 1725, "actionUpdate": 328, "resolveA": 328, "mark:phase hold": 1, "mark:phase move+click": 1, "mark:phase rapid": 1}, "hookErrors": ["PeekMessageW: TypeError: not a function", "PeekMessageA: TypeError: not a function", "GetMessageW: TypeError: not a function", "GetMessageA: TypeError: not a function"]}
   first scanKept: {"t": 206794, "detail": {"len": 1}}
   first reach0: {"t": 206794, "detail": 0}
swing: player_hit frames from this client: 0
swing: player_hit frames relayed back to this client: 0
swing: client closed
```

## Exit code
```
exit 0
```

## Saved-result listing (step 4)
`C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing-trace2.json`:

```
actionUpdate             328
actorsArrayEmpty         1725
afterHook                1725
gate                     1725
mark:phase click         1
mark:phase hold          1
mark:phase move+click    1
mark:phase rapid         1
reach0                   1725
resolveA                 328
scanFound                1725
scanKept                 3450
secondBranch             1725
secondNoPick             1725
reach0           t=206794 0
scanKept         t=206794 {"len":1}
pickerNone       (never)
pickerTarget     (never)
rayNone          (never)
rayHit           (never)
sender           (never)
msgLDown         (never)
msgLUp           (never)
msgFocus6        (never)
msgFocus7        (never)
msgFocus8        (never)
actionUpdate     t=206796 
resolveA         t=206796 
resolveB         (never)
arrowSend        (never)
hook errors: PeekMessageW: TypeError: not a function | PeekMessageA: TypeError: not a function | GetMessageW: TypeError: not a function | GetMessageA: TypeError: not a function
```

## Processes afterwards
`(Get-Process -Name Pebble -ErrorAction SilentlyContinue).Count` = `0`. No game process remained; no `Stop-Process` was run. Save left as-is.

## Notes
- No `swing: phase` line is missing; all four phases (click, hold, move+click, rapid) reported.
- `hall join` and `hall loaded` lines ended in TIMEOUT before `.arena` succeeded.
- Four hook errors were recorded (PeekMessageW/A, GetMessageW/A: `TypeError: not a function`).
- Unverified: none.
