# Shared-book incidents, 2026-12-23: a served book the client did not expect dropped it

> **Corrected after the second incident (see the end of this file).** The
> `0xb3e62f` tag is necessary but NOT sufficient: a tagged, seed-consistent
> destination the client was never told about dropped the real client again.
> `get_shared_books` is now off by default (`sharedBooks` / `PEBBLE_SHARED_BOOKS`).

The dev server answered `get_shared_books` with a `shared_book` whose destination was
`book-00000000000000aa` (seed 170, terrain 39, no `0xb3e62f` tag). Both the user's real
2103 client and a test client closed the connection within 100 ms, and the game sat on
"Server version or realm unavailable." for 67 minutes.

## Timeline (local time, dev server build `554d509`)

Wire log `znw_pb-server/runtime/logs/server-20261223-123617-856.log`:

| line | time | frame |
|---|---|---|
| 1804 | 12:38:02.749 | `C>S 27: {"type":"get_shared_books"}` |
| 1805 | 12:38:02.751 | `S>C 252: {"type":"shared_book","book":{"seal":[192,28,17,239,137,114,253,224,247,54,5,46,103,116,230,116],"destination":{"key":"book-00000000000000aa","title":"book-00000000000000aa","seed":170,"terrain":39},"author":"Pebble","pages":["book-00000000000000aa"]}}` |
| - | 12:38:02.849 | `close` (98 ms after the frame) |
| 2138 | 13:38:03.729 | `C>S 27: {"type":"get_shared_books"}` (after a reconnect) |
| 2139 | 13:38:03.732 | the same `shared_book` frame |
| - | 13:38:03.777 | `close` (45 ms after the frame) |

The same frame was served earlier in that log at 12:36:40.433 (line 1164) too.

## Root cause

1. **Junk was accepted into the registry.** `RegisterBookDimension` only required
   `BookDimensions.SeedOf(key)` to be non-null (`GameServer.World.cs:337-339` on
   `554d509`), so any `book-<16 hex>` key was stored with its key hex as seed.
   `book-00000000000000aa` parses as seed 170, whose top 24 bits are 0, not `0xb3e62f`.
2. **Junk was served.** `HandleGetSharedBooks` (`GameServer.World.cs:420-429`)
   round-robined over *every* registry key with no validation, and
   `AnnounceBookDimension` / `DimensionInfo` / `HandleTowerBook` did the same.
3. **The client requires the tag.** The 2103 client only treats a dimension as a book
   dimension while `(id >> 40) == 0xb3e62f` (checks at `0x14074e52b`, `0x14074fdeb`,
   `0x140f34f00`, `0x141ac707c`; it mints new seeds with the tag at `0x14116d7f0`).
   An untagged destination is not a book dimension to it, and it drops the connection.
4. **Where the junk came from.** Test runs against the shared dev T-SQL database joined
   `book-00000000000000aa`, `book-0123456789abcdef` and random `book-` keys; the suite
   never deleted the registry entries or their `dbo.worlds` rows, and the dev server
   re-harvested them from the user's save. Concurrent suite runs on the same database
   keep re-adding them (observed again at 14:10 during this work: another worktree's
   suite running against dev).

Terrain 39 was **not** the trigger: it is the current 2001+ default and a known version,
and a correctly tagged entry (`book-b3e62f00000000ff`) did not drop the client on an
isolated copy. The untagged key/seed is the poison.

## The rule

**Never serve an untagged book destination.** An entry is eligible only when all hold:

- the key is `book-<16 hex>` and `(seed >> 40) == 0xb3e62f`;
- the registry record's `seed` equals the key's seed;
- the destination's `seed` equals the key's seed;
- the destination `terrain` is a version a client knows (`1..39`);
- any stored `dbo.worlds` row for the dimension agrees on seed and terrain.

Registration paths apply the tag check and store nothing otherwise.

## What was guarded

C# (znw, `harden-book-registry`):

| file:line | what |
|---|---|
| `Features/BookDimensions.cs:47` | `IsValidKey` (tagged book key) |
| `Features/BookDimensions.cs:58` | `IsKnownTerrain` (`MaxKnownTerrain` = 39) |
| `Features/BookDimensions.cs:66` | `EntryDefect` - the one wire rule |
| `Server/GameServer.World.cs:326` | `LoadBookDimensions` logs and skips invalid stored entries |
| `Server/GameServer.World.cs:351` | `BookEntryDefect` adds the stored world seed/terrain check |
| `Server/GameServer.World.cs:365` | `BookDimension` hands out only tagged, self-consistent records (feeds `dimension_directory` title, `dimension_about` author, `tower_book`, `shared_book`) |
| `Server/GameServer.World.cs:382` | `RegisterBookDimension` refuses untagged keys - the single writer guard |
| `Server/GameServer.World.cs:412` | `AnnounceBookDimension` (`dimension_added`) |
| `Server/GameServer.World.cs:457` | `SendSharedBook` validates before sending |
| `Server/GameServer.World.cs:478` | `HandleGetSharedBooks` cycles only eligible entries |
| `Server/GameServer.World.cs:2399` | portal lead naming an invalid `book-` key is logged and ignored |
| `Server/GameServer.Social.cs:265` | join into a dimension (writer, guarded by `RegisterBookDimension`) |
| `Server/GameServer.World.cs:439` | uploaded-save harvest (writer, same guard) |

Python parity (`_re/server.py`, `harden-book-registry`): the rule lives in
`_re/book_dimensions.py` (`is_valid_key`, `is_known_terrain`, `entry_defect`);
`server.py:3884` load, `:3911` register (writer guard used by `:3462` portal lead,
`:4020` harvest and `:9170` join), `:3937` `book_record`, `:3963` `book_entry_defect`,
`:3969` `servable_book_keys`, `:3983` announce, `:7724` `get_shared_books`, `:7733`
`about_dimension`, `:7744` `tower_book`, `:8505` `dimension_info`.

## Test isolation from the dev database

The suite loads `profiles/dev.json` (T-SQL `dev` on `tcp:dev,1433`, password from
`ZNW_SQL_PASSWORD`) but starts its **own** server on loopback free ports with a temp
`StateDir`; it never touches the dev server process or its ports.

- Every book key the suite uses now goes through `TestBookKey()`; `CleanupTestBooks`
  (in the `finally` of `Main`) deletes exactly those keys from `kv_store.book_dimensions`
  (read-modify-write, other entries preserved, row deleted when empty) and their
  `dbo.worlds` rows.
- Before the server starts, the registry is seeded with one valid and three invalid
  entries (untagged `book-00000000000000aa`, registry seed = key seed ^ 1, world row
  terrain 999). The polls assert only the valid entry is served, and that an untagged
  `book-` portal lead produces no `dimension_added` and no registry write.
- Concurrency caveat: the dev database is shared with other sessions. Cleanup is
  best-effort against a concurrent run of old code; the server-side filter is what
  makes a repeat harmless even when the registry is dirty.

## Tests

- C#: `dotnet run --project tests/ZnwPbServer.Tests -c Release` - **640 passed, 0 failed**
  (includes the seeded-registry poll test and the untagged portal-lead test).
- Python: `_re.test_server_protocol` - **132 passed, 2 skipped** (the skips are private
  captures); `_re.test_book_dimensions` - **4 passed** (valid + untagged + seed
  mismatch + unknown terrain).

## Cleanup script

`scripts/clean-book-registry.ps1` (copied from the incident session):

```powershell
.\scripts\clean-book-registry.ps1              # dry run: lists kept/dropped
.\scripts\clean-book-registry.ps1 -Apply       # rewrite the registry, keep valid entries
.\scripts\clean-book-registry.ps1 -All -Apply  # empty the registry
```

It hardcodes the dev connection string (`tcp:dev,1433`, database `dev`, password from
`ZNW_SQL_PASSWORD`); edit `$cs` for another database. The server also skips invalid
entries at serve time, so the script only tidies stored data.

## Second incident, 14:20-14:27: a VALID book dropped the client too

The tag filter from `1ffbafb` was deployed to dev at 14:19:45 and the real client
dropped again. Wire log `runtime/logs/server-20261223-141959-219.log`:

| time | frame |
|---|---|
| 14:20:16.443 | `C>S get_shared_books` |
| 14:20:16.450-459 | `book book-00000000000000aa not served: seed ... is not tagged b3e62f` (also `book-0123456789abcdef`, `book-072dd4ae57f7b2b2`, `book-096b0bc395be96c2`, `book-4f515af9da5360f0`, `book-556068309554ac72`) |
| 14:20:16.499 | `S>C 269: {"type":"shared_book","book":{"seal":[80,152,...],"destination":{"key":"book-b3e62f00000000aa","title":"book-b3e62f00000000aa","seed":12963100254479057066,"terrain":39},"author":"Pebble","pages":["book-b3e62f00000000aa"]}}` |
| 14:20:16.540 | `close` (41 ms after the frame) |
| 14:20:42.135 | `C>S get_shared_books` (after reconnect + Hall join) |
| 14:20:42.186 | the same `shared_book` |
| 14:20:42.234 | `close` |

Contrast (given): an isolated copy at 12:22:30 delivered the same frame shape for
`book-b3e62f00000000ff` to a real 2103 client standing in its Home, with a
`dimension_added` for that key at 12:22:06 first, and the client stayed connected.

### What the client code establishes (Binary Ninja, Pebble-2103)

- `SharedBook` is `{seal, destination, author, pages}` - serde field table at
  `0x142e2c4f8` (`seal,destination,author,pages`); `DimensionInfo` is
  `{key,title,seed,terrain,custom,shown}` (field table `0x142e2c480`).
- The `ServerMessage` tag table is 190 `(ptr,len)` entries at `0x142e2da98`
  (`shared_book` = entry 12 at `0x142e2db58`); the tag resolver is `0x14121f550`
  (`sub_14192ea90(..., &data_142e2da98, 0xbe)` fallback).
- The online-books module function `0x140102960` (`src/multiplayer/online_books.rs:391`)
  swaps the received book list into the client state (elements of 120 bytes) and
  updates the book display; it does not look up the destination dimension.
- **Not established**: the exact condition that closes the socket. The two drops
  differ from the known-good delivery in two variables at once - the destination
  was never announced, and the client was in the Hall - and no code path was
  proven to require either. The handler is deeply inlined; no `?`/`unwrap` on a
  dimension lookup could be attributed with confidence.

### Mitigation

- `get_shared_books` is now opt-in and OFF by default: C# profile `sharedBooks`,
  Python `PEBBLE_SHARED_BOOKS=1`. With it off the poll is not answered.
- When ON, the server announces the destination with `dimension_added` before its
  first `shared_book` (the only sequence ever observed to be accepted) and keeps
  the tag/seed/terrain filter.
- Dev runs with it off until a client-side capture proves a shared book is safe.

Note: `book-b3e62f00000000aa` was a leftover from an earlier test run (the suite's
fixed key); the shared dev registry was re-polluted by concurrent runs of the old
suite, which is why the entry survived the first cleanup.

