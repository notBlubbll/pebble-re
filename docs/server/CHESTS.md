# Chests, `/lock` and explosion protection

Chests, gravestones and their contents are per-realm state shared by the
Python parity server (`_re/server.py`) and the C# server
(`src/ZnwPbServer.Core`).

## Persistence

| | Python parity server | C# server |
|---|---|---|
| Storage | `STATE/<realm>/chests.json` | `dbo.world_chests` (+ `chest_revision` in `dbo.worlds`) |
| Cell record | `items`, `owner`, `grave`, `box`, `open`, `lock` | same fields as columns; `lock_id`/`lock_name` for the lock |
| Multi-cell chests | cells share `box`; removing one removes the whole box | same |

`<realm>` is `hall`, `home_<owner>` or `realm_<dimension key>`. The `grave`
flag marks death chests: non-owners see them hidden (snapshot, `blocks_changed`,
`chests`) and get empty read-only stores. A chest opened through
`open_live_chest` gets `box = "chest:<x,y,z>"`; a grave created through
`open_chest`/`close_chest` gets a per-session box.

## `/lock`

Wire form: `.lock` (the clientside slash-prefix mod rewrites `/lock`).

| Form | Target |
|---|---|
| `.lock` | the chest cell under the view ray (eye at `pos.y + 1.62`, yaw + head pitch from `motion`, reach 6 blocks), else the nearest chest cell within 4 blocks |
| `.lock <x> <y> <z>` | that cell (must be a chest cell) |

The lock is stored on every cell of the chest's `box`, so it covers the whole
multi-cell chest. Toggling a locked chest unlocks it.

Permissions:

- Anyone may lock an unlocked chest, except in a Home realm where only the
  Home owner (or an admin) may lock.
- Only the locking player (by player id) or an admin may unlock.
- The locker and admins are not refused; every other player is refused when
  opening (`open_chest`, `open_live_chest`), editing/committing
  (`edit_chest`, `close_chest`) or breaking/replacing any cell of the chest
  (`edit_blocks`).
- Removing the chest removes its lock with it.

Refusals reuse the shapes already verified for gravestone protection:

- `open_chest`/`open_live_chest`: `chest_opened` with empty stores, then a
  head-less command notice.
- `edit_chest`: `chest_edited` with `kept: true`, then the notice.
- `edit_blocks`: the sender gets its exact batch acknowledged (so the client
  clears its pending batch) and then a `blocks_changed` with the current cell
  so the local view is restored; other players receive only the restored
  cell. The refused edit is not persisted or applied.

Replies: `Chest locked.`, `Chest unlocked.`, `This chest is locked by <name>.`,
`Only <name> or an admin can unlock this chest.`, `Only the Home owner can lock
chests here.`, `There is no chest at x, y, z.`, `Look at a chest (or stand
within 4 blocks of one) to lock it.`

Admins are the names in `PEBBLE_ADMIN_USERS` (Python) / `adminUsers` in the
profile (C#).

## TNT / explosions

TNT and wand blasts are client-simulated and arrive as an ordinary
`edit_blocks` batch of air cells - there is no explosion message. Without
protection the chest ledger cleanup deletes a chest box whenever an applied
edit changes the cell to a non-chest block
(`_re/server.py` `block_id not in CHEST_BLOCK_IDS`,
`GameServer.World.cs` `!ChestBlockIds.Contains(blockId)`).

Since the wire has no explosion marker, the servers treat a batch that only
clears blocks and touches at least three cells as an explosion. For such a
batch a chest cell is refused (restored, with the notice `Chests cannot be
destroyed by explosions.`) even when unlocked. Locked chests are refused for
non-owners in any batch, and explosions never remove them. A normal manual
break of an unlocked chest (one or two chest cells in a batch) still works.

What the "dimensional chest" report shows: the game's Dimensional Chest is
block id 37, and real server logs contain explosion batches removing block 37
while no ordinary chest (35/110/255) was removed by an explosion. Whether a
block survives an explosion is decided by the client from the registry's
`blast_resistance` (`docs/src/items/ITEMS.md`), not by the server; the server has no
blast resistance data. There is no dimension-specific edit path in either
server (the only realm-kind check is the Hall y bound), and no captured
dimension-realm edit traffic exists, so the fix protects chests in every realm
- Hall, Home and dimensions - uniformly.

## Settings / tests

- Python: `python -m _re.test_chest_lock` (locks, targeting, refusals, admin
  unlock, Home rule, explosion survival in a dimension, manual break).
- C#: `ChestLockChecks` in `tests/ZnwPbServer.Tests/Program.cs` (needs
  `ZNW_SQL_PASSWORD`).
- No new profile keys or settings were added.

## Verified vs assumed

Verified by wire tests: persistence across restart (Python), lock/unlock,
look-at and nearest targeting, refusals for open/edit/break, admin unlock,
Home-owner rule, explosion survival, manual break.

Assumed: the exact client reaction to a refused open (the tested grave path
shows an empty read-only UI; the client also knows a `chest_refused` variant
whose shape is undocumented, so it is not sent), and the explosion heuristic -
the 3-cell threshold is derived from captured TNT/wand batches, not from a
wire marker.
