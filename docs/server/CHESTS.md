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

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Loot is still rolled **client-side** in build `2026122001`: the `src/loot.rs`
roller still branches on `state & 0xffc0 == 0x1b80`, uses the same RNG
constants and reads the same tables. Every documented loot table is
byte-identical except the main item table at `0x1426E0780`, where entries 5
and 8 changed **`557` -> `625`** (the `magic_dust` id move). A new message
**`pantry_stock`** exists (client and server tag; new module
`src/multiplayer/pantry.rs`); neither server handles it yet. `seed_chest`
needs no data change, but its exact 2001 wire shape is **unverified**.
Details: [`docs/builds/2001/loot-tables.md`](../builds/2001/loot-tables.md).

## Loot seeding (`open_live_chest` / `seed_chest`)

The 1602 client owns the loot tables, so the server never rolls chest loot.
The official server's contract (capture
`_re/captures/session-20261220-105744.jsonl`):

| `chest_opened` answer | client action |
|---|---|
| `items: null` (no record) | rolls the loot and sends `seed_chest` with the stacks |
| `items: []` (known, empty) | nothing |
| `items: [...]` (stored) | nothing; the stacks are shown |

Both servers now match it: an unknown live chest answers `items: null`, a
`seed_chest` for the matching open request stores the stacks verbatim
(including gear extras like `trim`, `mat`, `origin`) and broadcasts
`chests_changed` with `filled:true, open:true` (no direct reply). Re-opening a
seeded chest returns the stored stacks and never re-rolls; the state survives
relog and restart, and other players in the realm see the contents. A
`seed_chest` whose request/position does not belong to the sender's open
session is ignored.

Before this fix the servers answered `items: []` for unknown live chests and
dropped `seed_chest`, so the client never uploaded the rolled loot and every
fresh chest looked empty.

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
- `seed_chest`: dropped, then the same notice (nothing is stored or
  broadcast).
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
  unlock, Home rule, explosion survival in a dimension, manual break, loot
  seeding across restart/relog/second client, locked seed refusal).
- C#: `ChestLockChecks` in `tests/ZnwPbServer.Tests/Program.cs` (needs
  `ZNW_SQL_PASSWORD`; includes the null → seed → reopen sequence and locked
  seed refusal).
- No new profile keys or settings were added.

## Verified vs assumed

Verified by wire tests: persistence across restart (Python), lock/unlock,
look-at and nearest targeting, refusals for open/edit/break, admin unlock,
Home-owner rule, explosion survival, manual break, unknown live chest →
`items:null`, `seed_chest` → stored (gear extras included), re-open →
stored, second client sees the contents, locked chest refuses another
player's open and seed.

Assumed: the exact client reaction to a refused open (the tested grave path
shows an empty read-only UI; the client also knows a `chest_refused` variant
whose shape is undocumented, so it is not sent), and the explosion heuristic -
the 3-cell threshold is derived from captured TNT/wand batches, not from a
wire marker.
