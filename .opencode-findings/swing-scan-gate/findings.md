# The swing's fourth gate: the editable check in the shot update (2026-12-30, build 2301)

## What the user saw

With the three arena hooks installed (sender `0x14036B088`, receiver `0x14010C087`, target picker
`0x14010AB29`) a real client holding the **Copper Sword** (item 607) stood in the arena next to the
sparring dummy and left-clicked it: nothing was sent. The dev server log of 2026-12-30:

```
23:19:30.934 C>S 46: {"type":"creative_stack","item":607,"count":1}
23:19:34.021 C>S 71: {"type":"outfit","outfit":{"held":{"id":607},"look":119755593,"sil":0}}
23:19:37.888 C>S 102: {"type":"pose_motion","position":[15.499995,65.0,112.5],...}   <- .arena landing
23:19:40.261 C>S 103: {"type":"pose_motion","position":[13.954821,65.0,112.503],...} <- next to the dummy (13.5, 112.5)
23:19:51.011 C>S 66: {"type":"view_player","target":"73cf9b1e31de45200b853b5f90cbf900"} <- the right-click
```

No `player_hit` until 23:20:09, when the client was back at the Hub spawn.

## Where the search stops: a live differential (Frida, `user-launch\attach_probe*.py`)

Counters of function entries in the user's own game (pid 30160, the launcher's DLL with 47 hooks):

| realm | `actionUpdate` (`0x14037d1a0`) | `faed650` (block ray, the shot update) | `f257790` (the scan setup) | picker `0x14010aab0` |
|---|---|---|---|---|
| Home, Copper Sword, 23:22-23:38 | 60/s | 60/s | 60/s | 60/s, caller `0x140382cce`, answer -1 (nobody there) |
| Hub (Hall kind, `editable` 0), 23:41 | 60/s | 0 | 0 | 0 |

So in the Hall the shot update never reaches the block that calls the scan and the picker - one
step before the site our `target` hook lifts.

## The gate (Zword decompile `_re/decompiled/zword/2301/caller_14037d1a0.c`, `_re/disx_window.py`)

```
14038266c  mov      rdx, qword ptr [rsp + 0x50]          ; rdx = client
140382671  cmp      qword ptr [rdx + 0xb510], -1          ; a realm
14038267c  test     al, cl
14038267e  jne      0x14038268b                          ; not a ".creative-test:" realm -> on
140382682  cmp      dword ptr [rdx + 0xb510], -1
140382689  je       0x140382698
14038268b  cmp      byte ptr [rdx + 0xb720], 0            ; client+0xb720 = editable
140382692  jne      0x14038252e                          ; editable -> 0x14038252e -> 0x1403826a1
140382698  test     sil, sil                             ; v457: looking at one special Hall block
14038269b  je       0x14038259c                          ; <- the scan gate
1403826a1  mov      rax, qword ptr [rsp + 0x350]         ; the target path
...
14038252e  cmp      qword ptr [rdx + 0x29e0], -1          ; the editable path
140382536  je       0x1403826a1
14038253c  mov      rax, qword ptr [rsp + 0x50]
140382541  cmp      byte ptr [rax + 0x2b55], 3
140382548  jne      0x1403826a1
```

Decompiled (`caller_14037d1a0.c:3623-3627`):

```c
L_14038268b:
    if (v461[0xb720] != 0) goto L_14038252e;       // editable -> the editable path
}
L_140382698:
    if ((uint8_t)v457 != 0) goto L_1403826a1;      // only the special Hall block goes on
L_14038259c:                                      // otherwise: the realm-name check ("hall", 0x6c6c6168)
    ... client[0x355c] = 0xff; client[0xbc0] = 0; return;   // "no target"
```

`0x1403826a1` is the target path: the look ray (`L_1403826bf`), the objects in reach
(`client+0x3a80`, stride 0x360), `L_140382bb6`: `sub_140257790` (the scan setup) and
`sub_14010aab0` - the picker - at `0x140382cc9`. In an editable realm the branch at `0x140382692`
reaches it; in ours (the Hub is sent with `editable` 0) the branch at `0x14038269b` ends the tick
with "no target" unless the player looks at the one special Hall block (the Hall's own
interaction, `0x1403824a4`: kind 1 and block `0x3b40`).

Earlier notes said `editable` was not on the hit path (`arena-weapons/findings.md` section 1:
"45 reads in 41 functions, none leads straight to a ret"); this read is on the path to the
picker: it decides whether the per-tick search runs at all.

## The fix: `hub_arena_pvp.scan`

`Entry::Jmp` at `0x14038269B` (`je 0x14038259c`, `0f 84 fb fe ff ff`), resume = skip
`0x1403826A1` (the fall-through = the target path), taken `0x14038259C`; the client is `rdx`.
Hall kind and feet inside the arena box -> `ACTION_SKIP` (the search runs); otherwise
`ACTION_CONTINUE` (the game's own `je`). With the search running, the `target` hook lets the
picker go on inside the arena and the sender's hook lets the hit out. The edit lives in znw
`mods/hub_arena_pvp/native/` (mod.rs, both manifests, native_check.py, README).

## Status at 00:30 (2026-12-31): proven live

- Hook `hub_arena_pvp.scan` added (znw `7cba3cd`), pebble-re `5ebc5e2`; 14 unit tests and
  `native_check` 73 PASS / 0 FAIL for the four hooks.
- The user's game restarted with the new DLL (48 hooks; `hub-arena-pvp-scan.md` has the build
  notes). The user: "well i can click it now".
- The dev log, 00:09:06 - 00:11:11: 70 `C>S {"type":"player_hit","target":"73cf9b1e...","hit":{"damage":5,...}}`
  from the user's client, each relayed `S>C {"type":"player_hurt",...}`; the sparring dummy's
  log shows HURT #1.. #73. A sword's swing in OUR Hub's arena works end to end.
- Side effect seen at 00:09:09: the client also targets blocks in the arena now (27
  `block_motion`/`Mine` frames); the server rejects the edits (Hub read-only). Research on
  stopping block breaking/placing in the arena: `.opencode-findings/block-protection/`.
- Also found from a death in the arena at 00:19:38 (feet 17, 65, 108): `arena_keep_inventory`
  still read the position with the old f64 layout, so a gravestone was built; and the respawn
  lands at the Hub spawn. Both fixes are in progress (server rule, mod layout).
- The lab's earlier "with a held weapon the picker is the first thing a click reaches" was an
  inference: a parked client never receives clicks, and the search above runs every tick by
  itself - a click needs a target to act on.
