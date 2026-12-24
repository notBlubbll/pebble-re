# Hub portals & PvP arena (round 2)

## Obsidian map (stored edits, not base map)
The Hall base map (hall_cells.txt) has no obsidian (206). The 63 obsidian cells live in dbo.world_edits (realm_key='hall', state>>6=206). SQL: SELECT x,y,z,state FROM world_edits WHERE realm_key='hall' AND (state/64)=206.

Structures:
- Door frame A: x 63-65, y 63-68, z 57-59 (hollow frame, both faces z=57/59, joined bottom y=63 and top y=68). Interior trigger box: x 63-65, y 64-67, z 57-59 (feet box min [63,64,57], max [66,68,60]).
- Door frame B: same at z 69-71 (interior box min [63,64,69], max [66,68,72]).
- Two plus-shaped floor pads at y=63: (63,63,64),(64,63,63),(64,63,65),(65,63,64) and around (72,63,64).
- Single obsidian posts at y=64 outlining x 53-75, z 37-91: (55..73,64,37),(55..73,64,91), corners z=41,46,82,87, plus (40,64,61),(40,64,67), and a 3-block piece (24,65-66,64),(25,64,64).
- Home portal stand at (64,65,64), between the two frames.

Decorative (left untouched): pads, single posts, 3-block piece.

## Virtual portals
Features/VirtualPortals.cs: generic trigger table, config-driven hub.virtualPortals, debounced per player. Wired into HandlePose after MaybeEnterHallHomePortal.

Config (profiles/dev.json and prod.json):
- Frame A (PvP): box min [63,64,57] max [66,68,60], action join_realm, realm dimension pvp-arena.
- Frame B (Creative): box min [63,64,69] max [66,68,72], action command, command .enter-creative.

Removed the arbitrary grass box at (50,65,50).

## PvP arena
- Template worlds/arena/arena_cells.txt from _re/generate_arena.py: 30x30 flat grass floor y=64, perimeter walls, six obstacles, obsidian return block at (15,65,2).
- Realm: dimension pvp-arena; .arena command joins it; .hub returns to Hall. PvP global flag; respawn in same realm.

## Tests
tests/ZnwPbServer.Tests/VirtualPortalPureTests.cs: VirtualPortals.Contains boundaries, cooldown, arena template bounds/floor/walls/return block. Full suite: 660 passed, 0 failed (ZNW_TEST_DATABASE=znwtest_portals).

## Live proof
Attempted via live lab (portals2). .hub command worked (Joining the Hub notice). .arena command did not appear in frame log (timing: client still loading Home when .arena sent). Virtual portal walk proof not completed in this pass.

## Landed
- znw origin/main: da331f9
- pebble-re: findings commit pending.
