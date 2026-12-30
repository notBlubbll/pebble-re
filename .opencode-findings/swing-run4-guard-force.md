# Swing run 4 — resolver A guard bytes and forced click (znwtestZ, build 2301)

## Executive summary
- Seed restored sword (id 553) into hotbar slot 0 and read back equal.
- Created `swing_probe3.js` (124 lines, from 101-line `swing_probe2.js`) and `swing_trace3.py` (159 lines, from 156-line `swing_trace2.py`).
- Run exit code: **0**. Game process remaining after run: **none** (`games now: 0`), so no `Stop-Process` was needed.
- Guard result: `n 1340, pass 545, fail [795, 0, 0, 0]`, values changed from `[0,0,255,2]` (unforced) to `[1,0,255,2]` (forced). Only byte `0x1a55b` ever failed the guard; after forcing it every sampled call passed. `0x1a542`, `0x35f0`, `0x3528` never failed (795 unforced samples + 545 forced samples all had `0,255,2`).
- `player_hit` frames from this client: **0**; relayed back: **0**. Note the client never reached the arena (`hall loaded` TIMEOUT, `.arena` retyped 3 times, `arena arrival` TIMEOUT; gate pos `[575.73, 85, 578.7]`), and `players` dropped from 6 to 3, `rect 0x10040` entities 0; the picker scan returned empty in every call (`scanEmpty`/`scanNone`, `rayNone`, `pickerNone` only, no `pickerTarget`).
- Outfit frames held id **553** (`{"held":{"id":553},"look":309357340,"sil":0}`).

## Files edited/created (verbatim facts)
- `C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing_probe3.js` — 124 lines (source `swing_probe2.js` 101 lines).
  - line 78: `try { p = Process.getModuleByName('user32.dll').getExportByName(name); } catch (e) { S.hookErrors.push(name + ': ' + e); return; }`
  - lines 97-118: GUARD block before `rpc.exports = {` (line 119)
  - line 123: `force(on) { S.force = !!on; return S.force; },`
- `C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing_trace3.py` — 159 lines (source `swing_trace2.py` 156 lines).
  - `swing_probe3.js` read at line 90; `swing-trace3.json` written at line 157
  - phase sequence at lines 136-142: `click` x3, `S.force(True)`, `force+click` x8, `force+hold` (drag steps=40 interval=0.02) x3, `S.force(False)`, `time.sleep(1.0)`
  - line 147: `print("swing: guard " + json.dumps(snap.get("guard"))[:2500], flush=True)`

## STEP 1 — Seed output (verbatim)
```
seeded from normal-backup-3dce77d19e5419a1bd08ab93d6ab191d-20261230-210926.json: main[0] = id 553 x1, sel 0
  main[0..5]: {"data":0,"id":553,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":258,"n":1} {"data":0,"id":256,"n":4}
  sel: "sel":0
  read back equal document: True
```

## STEP 4 — Run output (verbatim, full 28-line log)
Command: `python swing_trace3.py C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs znwtestZ`
Log saved to `C:\Users\User\AppData\Local\Temp\opencode\user-launch\swing-trace-run4.log`.

```
games before: 0
exit 0
   swing: account znwtestZ  saves C:\Users\User\AppData\Local\Temp\pebble-swing-attmtgnp
   swing: dummy pid 28264
   swing: client hwnd 0x821170 pid 13208
   swing: first control          21:53:19.020 C>S 42: {"type":"milestone","stage":"got_control"}
   swing: the client's own outfit frames: 2
      {"look":270950950}
      {"held":{"id":553},"look":309357340,"sil":0}
   swing: .hub arrived           21:53:31.234 C>S 68: {"type":"channel_chat","text":".hub","global":true,"look":309357340}
   swing: hall join              21:53:43.388 join hall for znwtestZ in 125.5 ms
   swing: hall loaded            TIMEOUT      
   swing:   retyping .arena
   swing:   retyping .arena
   swing:   retyping .arena
   swing: .arena arrived         TIMEOUT      
   swing: arena arrival          TIMEOUT      
   swing: in the arena: {"gate": {"pvp": 1, "kind": 2, "sessionKind": 2, "editable": 0, "entities": 0, "roster": 2, "players": 6, "pos": [575.73, 85, 578.7], "look": [5.68, -0.28], "health": 20, "dead": 0}, "counts": {"gate": 1526, "actionUpdate": 795, "resolveA": 795, "afterHook": 954, "reach1": 954, "scanEmpty": 1908, "scanNone": 954, "secondBranch": 954, "secondListEmpty": 954}}
   swing: phase click: {}
   swing: phase force+click: {"gate": 254, "afterHook": 254, "reach1": 254, "scanEmpty": 606, "scanNone": 254, "secondBranch": 254, "secondListEmpty": 254, "actionUpdate": 49, "resolveA": 49, "rayNone": 98, "pickerNone": 98}
   swing: phase force+hold: {"gate": 637, "afterHook": 637, "reach1": 637, "scanEmpty": 2150, "scanNone": 637, "secondBranch": 637, "secondListEmpty": 637, "actionUpdate": 438, "resolveA": 438, "rayNone": 876, "pickerNone": 876}
   swing: after the clicks: {"gate": {"pvp": 1, "kind": 0, "sessionKind": 0, "editable": 1, "entities": 0, "roster": 2, "players": 3, "pos": [571.3, 87, 576.55], "look": [1.49, -0.51], "health": 20, "dead": 0}, "counts": {"mark:phase click": 1, "mark:phase force+click": 1, "gate": 952, "afterHook": 952, "reach1": 952, "scanEmpty": 2994, "scanNone": 952, "secondBranch": 952, "secondListEmpty": 952, "actionUpdate": 545, "resolveA": 545, "rayNone": 1090, "pickerNone": 1090, "mark:phase force+hold": 1}, "hookErrors": []}
      first pickerNone: {"t": 242677, "detail": {"item": {"id": 4806600629123252000, "param": 1141837786}, "caller": "0x1403132ef", "out": "-1", "flag52e0": 1, "f52c4": 156, "session": 0, "candidates": 16}}
      first scanEmpty: {"t": 242670, "detail": {"len": 0}}
      first rayNone: {"t": 242677, "detail": {"out": "-1"}}
      first reach1: {"t": 242670, "detail": 1}
   swing: guard {"n": 1340, "pass": 545, "fail": [795, 0, 0, 0], "last": "1,0,255,2", "changed": 2, "samples": [{"t": 30656, "v": [0, 0, 255, 2], "forced": false}, {"t": 242677, "v": [1, 0, 255, 2], "forced": true}]}
   swing: player_hit frames from this client: 0
   swing: player_hit frames relayed back to this client: 0
   swing: client closed
```

Note: the first 80 lines printed by the STEP 4 command were the `games before: 0` line, then `exit 0` (printed after the run), then the script's 28 output lines; full log lines above are verbatim from `swing-trace-run4.log`.

## Guard detail (from swing-trace3.json)
```
{"n":1340,"pass":545,"fail":[795,0,0,0],"last":"1,0,255,2","changed":2,"samples":[{"t":30656,"v":[0,0,255,2],"forced":false},{"t":242677,"v":[1,0,255,2],"forced":true}]}
```
- GUARD offsets/wants: `[[0x1a55b, 1], [0x1a542, 0], [0x35f0, 0xff], [0x3528, 2]]`
- Unforced calls (795): value `[0, 0, 255, 2]` (first sample at t=30656 ms) → fails index 0 only (`0x1a55b` was 0, want 1).
- Forced calls (545, starting at t=242677 ms): forced value `[1, 0, 255, 2]` → all pass; fail index 0 equals exactly the unforced count 795, indices 1-3 failed 0 times.
- `hookErrors`: `[]` (the `Process.getModuleByName('user32.dll').getExportByName(name)` resolver worked).

## STEP 5 — Game process
- `games now: 0` after the run; the script printed `swing: client closed` (pid 13208 closed by the script). No `Stop-Process` run.

## Interpretation (at most two sentences)
Only byte `0x1a55b` of the four guard bytes ever differed from the demanded value (`0` instead of `1`), and forcing it makes every sampled look-ray call pass the guard. Forcing did not yield a `player_hit`, but the run's click phases happened with the client still in the hub (`hall loaded`/`.arena`/`arena arrival` TIMEOUT, scan empty, no `pickerTarget`), so the arena path itself was not exercised.
