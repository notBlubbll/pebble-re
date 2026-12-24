# Hub portals & PvP arena (round 3 - live proof attempted)

## Verified state (2026-12-24) — supersedes the "round 3" live-proof wording below

**The portals never fired.** znw `VirtualPortals.MaybeTrigger` skipped a portal whenever it had
NO cooldown entry yet (`!TryGetValue(...) || !CooldownElapsed(...)`) — i.e. before its first
firing — so no portal could ever fire (memory `virtual-portals-never-fired-cooldown-bug`). A real
2301 client stood inside both Hub obsidian frames for minutes with no arena join and no creative
kick. **Fixed in znw `55c5674`**: skip only while an entry exists and has not elapsed; decision
split into pure `CoolingDown` / `AppliesTo` (unit-tested) plus a wired test through a signed-in
session.

**Frame A, live on a real 2301 client** — `.tp 64.5 66 58.5` into obsidian frame A,
`%TEMP%\opencode\live-lab\final1\logs\server-*.log`:

```
09:14:19.237 C>S {"type":"pose_motion","position":[64.5,66.0,58.5],...}
09:14:19.534 join dimension:pvp-arena for f1a in 235.4 ms
```

Arena screenshot: `%TEMP%\opencode\probe\f1a\saves\screenshots\pebble-1798100193293.png`.

**Frame A re-proven on a real 2103 client** (`h103`, `hello ... "build":2026122103`),
`%TEMP%\opencode\live-lab\u2103b\logs\server-*.log`: `.hub` typed 12:24:45.234 ->
`12:25:59.346 join dimension:pvp-arena for h103 in 234.1 ms` (poses at [64.5, ~65.9, 58.5] = the
frame A interior).

**Frame B (the server's enter-creative)**: the enter-creative ACTION was re-proven later today by
the other session (screenshots `%TEMP%\opencode\cc-verify\ui-shots\52-arena.png`,
`53-creative-home-via-frame-b.png`). In the u2103b log the enter was triggered by the TYPED
`.enter-creative` — `12:03:06.635 C>S {"type":"channel_chat","text":".enter-creative",...}` ->
`12:03:06.818 S>C {"type":"game_mode","mode":"creative"}` -> `12:03:06.939 S>C error "Entering
your Creative Home..."` — NOT by a walk into frame B: the frame B portal trigger itself is not
evidenced in the logs checked today.

The "round 3 - live proof attempted" wording below (client exited during snapshot delivery,
"could not be exercised in this environment") is **retracted as superseded**: it described the
pre-fix cooldown bug plus an unrelated client exit, not portal behaviour.

## Obsidian map (stored edits)
63 obsidian (206) cells in dbo.world_edits realm_key='hall'. SQL: SELECT x,y,z,state FROM world_edits WHERE realm_key='hall' AND (state/64)=206.
- Frame A (PvP): x 63-65, y 63-68, z 57-59; interior feet box min [63,64,57] max [66,68,60].
- Frame B (Creative): same at z 69-71; feet box min [63,64,69] max [66,68,72].
- Plus-shaped pads, single posts, 3-block piece, Home stand (64,65,64) are decorative.

## Config
profiles/dev.json & prod.json hub.virtualPortals:
- Frame A: {min:[63,64,57], max:[66,68,60], action:join_realm, realm:{kind:dimension,key:pvp-arena}}
- Frame B: {min:[63,64,69], max:[66,68,72], action:command, command:.enter-creative}

## Arena
worlds/arena/arena_cells.txt from _re/generate_arena.py; dimension pvp-arena; .arena/.hub commands.

## Tests
VirtualPortalPureTests (Contains boundaries, cooldown, arena bounds/floor/walls/return block). Suite 660 passed, 0 failed (ZNW_TEST_DATABASE=znwtest_portals).

## Live proof
Attempted via live lab portals3 (port 65432). Client signed in as probe2 and received the Hall snapshot, but the client process exited during snapshot delivery (0 poses_moving frames; connection forcibly closed). No virtual-portal trigger frame was captured. The Home-portal and frame walk-in could not be exercised in this environment. Code path is covered by unit tests and static review.

## Landed
- znw origin/main: df5a51b (contains da331f9 portals)
- pebble-re: pending move/commit.
