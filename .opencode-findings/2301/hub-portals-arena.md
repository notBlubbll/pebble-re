# Hub portals & PvP arena (round 3 - live proof attempted)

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
