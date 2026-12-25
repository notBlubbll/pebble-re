# Build 2301 - wire protocol diff (2103 -> 2301)

> Derived from the 2301 exe, 2026-12-23. Static re-derivation only: no 2301
> client was run. Runtime statements that are older are labelled with the
> build they were observed on.

- build: `2026122301`, `Pebble.exe` 54,808,064 bytes, SHA-256
  `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  image base `0x140000000`, PE timestamp 1798014926.
- baseline: build `2026122103` (`3781888a...`, 54,910,976 bytes).
- all addresses are preferred-base VAs (`0x140000000` + RVA).
- full evidence with snippets: `.opencode-findings/2301/protocol-diff.md`.

**Answer in one line:** 2301 is wire-compatible with 2103. `ServerMessage`
keeps its 190 tags in the same order, `ClientMessage` keeps its 164 serializer
arms and every field list except `get_market` (the named `gallery` field is
gone; the arm now writes two unnamed `u16`s), every serde variant arity and
save-struct count is identical, the `hello` build value is `2026122301`, and
the `/api/...` web routes are unchanged. A 2301 client therefore needs no new
frame shapes from our servers, and the two client-side acceptance rules we
already obey (`welcome.player.realm` = Hall, tagged book destinations) must
stay.

## 1. Message inventory

Method: the message pools are packed printable runs. Every 16-byte `(ptr,len)`
record pointing into a run was decoded; the `ServerMessage` tag table is the
ordered array whose entries start `protection_locks, protection_refused,
protection_corrections, welcome, joined, ...`; the `ClientMessage` serializer is
the dispatch `sub rax,3 ; mov ecx,0xa3 ; cmovae rcx,rax ; movsxd rcx,[rax+rcx*4]
; add rcx,rax ; jmp rcx` whose rel32 arm table is decoded and each arm walked
for its `lea rdx,[rip+ptr]` + `mov r8d,len` field writes.

| item | 2103 | 2301 | verdict |
|---|---|---|---|
| ServerMessage tag table | `0x142E2DA98`, 190 entries | `0x142E55248`, 190 entries | **identical names, identical order** |
| ServerMessage name pool | entries point `0x142E2AF8E..0x142E2DA92` | entries point `0x142E527E7..0x142E55247` | same 190 names by table |
| ClientMessage serializer dispatch | `0x141211DE4` (`@0x141211DD0`), default index `0xa3` | `0x14152AD44`, default index `0xa3` | same arm count (164), same default |
| ClientMessage arm table | `0x142E25030` | `0x142E4C6A8` | 164 unique arms each |
| ClientMessage name pool | `0x142E2B460`, 3065 B | `0x142E52520`, 3092 B | dedup-only layout change (findings §2) |
| serde variant metadata (`struct variant X with N elements`) | 193 entries | 193 entries | **identical set** (ServerMessage, ClientMessage, Book, Snapshot, PlayerSave, Inventory, Dim, Location, DimensionInfo, Listing, List) |
| save struct counts | Snapshot 24, PlayerSave 43, Inventory 22, Dim 27, Location 4, Book 21 | same | identical |
| `hello` build string | `2026122103` @ `0x142E3C84E` (live) and `0x142FA2FC9` (unreferenced) | `2026122301` @ `0x142E6502E` | one live copy, xref `0x141639E94` in `0x141639E90` |

Added / removed / renamed messages: **none** in either direction. Index map of
the 2301 `ServerMessage` table: `welcome` 3, `joined` 4, `realms` 5,
`dimension_directory` 9, `shared_book` 12, `market_board` 16, `realm_peek` 30,
`blocks_changed` 34, `progress` 65, `progress_saved` 67, `personal_saved` 75,
`roster` 83, `leaderboard` 86, `dimension_about` 87, `name_styles` 91,
`wearing` 103, `mailbox` 105, `poses` 114, `poses_moving` 115, `outfits` 116,
`error` 121, `update_required` 122, `operator` 123, `portal_opened` 140,
`portal_lead` 142, `mob_snapshot` 144, `clock` 159, `ground_items` 160,
`dimension_entries` 185, `dimension_added` 186, `sleepers` 189. The same
indices exist in 2103 because the order is identical.

## 2. Field-level changes

Every arm's field list was extracted for both builds and compared arm by arm:
**163 of 164 arms are identical** (e.g. `hello`: `version|name|invite|
reconnect|build`, `operator_realm`: `key`, `take_player_head`:
`request|position`, `put_work`: `local|index|total|data`, `save_progress`:
`index|total|data`, `ping`: `nonce`, `op_inv_set`: `player|slot|before|after`).

### `get_market` (ClientMessage discriminator 12) - CHANGED

- 2103 arm `0x141211F19`: writes `get_market` (10) then a named field
  `gallery` (7) through `call 0x141284720`.
- 2301 arm `0x14152AE84`: writes `get_market` (10) through `call 0x141569540`,
  then loads two `u16`s from the payload (`movzx edx,[rsi+8]`,
  `movzx r8d,[rsi+0xa]`) and calls `0x141565D80` - **no field name is written**.
- Impact: the 2301 `get_market` frame no longer carries a `"gallery"` key; it
  is a positional pair of `u16`s. Our servers do not answer `get_market`
  (`_re/server.py` maps it to `request`, no reply), so this is a
  compatibility note, not a required change - but a handler that parses
  `gallery` must not require it.

### `welcome`, `joined`, `hello` and the rest - unchanged

- `welcome` field table 2301 `0x142E58878`:
  `version(7) | player(6) | reconnect(9) | home_seed(9) | home_terrain(12) | mirror(6)`
  - exactly the shape `docs/protocol/PROTOCOL.md` documents
  (`{"type":"welcome","version":4,"player":{...},"reconnect":...,
  "home_seed":...,"home_terrain":...,"mirror":...}`). No field added, removed
  or reordered.
- `hello` arm 0 is `hello|version|name|invite|reconnect|build` in **both**
  builds.
- Every other family the servers handle - in whichever direction each exists
  (`joined`, `roster`, `progress`, `save_progress`, `get_progress`, `put_work`,
  the work family, `personal_saved`, `get_shared_books`/`shared_book`,
  `game_mode`/`set_game_mode`, `portal_opened`/`portal_lead`/`portal_stroke`/
  `portal_ground_item`, `dimension_directory`/`realms`/`dimension_added`/
  `lookup_dimensions`/`about_dimension`, `edit_blocks`/`blocks_changed`,
  ground items, `channel_chat`, `mailbox`, `shop_*`, `leaderboard`, `mob_*`,
  `poses_*`, `clock`, `operator`, `name_styles`, `wearing`, `outfits`,
  `client_info`, `vitals`, `milestone`) - keeps the same tag, the same index
  and the same field list; the variant-arity set confirms it for all 193
  metadata entries.

## 3. `welcome` acceptance rule

The client's realm type has exactly three kinds in both builds -
`home`, `hall`, `dimension` (2301 records at `0x142E55EA0`/`0x142E55EB0`/
`0x142E55EC0`, strings `0x142E5347D`/`0x142E53481`/`0x142E53485`; 2103
`0x142E2E6F0` region) - so a `welcome.player.realm` may *structurally* be any
of them, but:

- **Observed (2103, real client):** a `welcome` naming a Home makes the client
  show `Server version or realm unavailable.` and drop the connection
  0.6-0.9 s later without ever sending `join`
  (`.opencode-findings/2103/welcome-realm-token-signin.md`, wire log
  `server-20261223-134333-164.log`). The same account with `realm:
  {"kind":"hall"}` proceeds. The official server sends `hall` in 235 of 235
  captured `welcome` frames, reconnects included.
- **2301 static:** the message string (`0x1426F6BAB`, 36 bytes) has exactly
  one reference, the 36-byte copy at `0x1403EDC55` inside the connection UI
  function `0x1403CE880`, which stores it into the status text
  (`[rsi+0xFF40]` len `0x24`, `[rsi+0xFF48]` ptr, `[rsi+0xFF50]` len). Its
  shared error join `0x1403EDBDE` has 7 incoming branches
  (`0x1403D7E66`, `0x1403DB122`, `0x1403DB134`, `0x1403DB13E`,
  `0x1403DB158`, `0x1403DC020`, `0x1403DB18C`); those compare a stored
  `String` (`[rsi+0x10CB0]` cap / `+0x10CB8` ptr / `+0x10CC0` len) with a
  pending one, and a nearby branch compares the server address against
  `127.0.0.1:29080` and the web URL against `http://127.0.0.1:4273`
  (`0x1403DC0D5`, `0x1403DC106`). The welcome `version` field is not compared
  to a constant on this path, and no `update_required`-style gate was found.
- **Rule for our server:** `welcome.player.realm` is ALWAYS
  `{"kind":"hall"}` for every hello (token, ticket or token-less). Never send
  `home` or `dimension` there; the realm choice belongs in the client's `join`.
  This is already implemented in both servers and must not regress.
- Unverified: whether 2301 reacts to a `home` welcome exactly as 2103 did
  (no 2301 runtime), and whether a `dimension` kind is treated differently.

## 4. `shared_book` acceptance rule

> **Corrected 2026-12-25.** The drops this section was written from were not
> about the destination: from 2001 on the client's `ServerMessage::SharedBook`
> has two required fields, `book` and `reference` (a 16-byte array), and a
> frame without `reference` is a decode error that closes the connection.
> See the decode rule below.

- **Observed (2103, real client + test client):** a `shared_book` whose
  `destination.key` was `book-00000000000000aa` (seed 170, no `0xb3e62f` tag)
  closed the connection within 100 ms
  (`.opencode-findings/2103/shared-book-incident.md`). A correctly tagged
  entry (`book-b3e62f00000000ff`) did not. Terrain 39 was not the trigger.
- **Static rule (both builds):** the client only treats an id as a book
  dimension while `(seed >> 40) == 0xb3e62f`. In 2301 the same 16 comparison
  sites exist as in 2103, e.g. `0x14074D75B` (`shr rax,0x28 ; cmp eax,
  0xb3e62f ; jne`), `0x14074F0CB`, `0x140D7A9E0` (`shr rcx,0x28 ; cmp ecx,
  0xb3e62f`), `0x141208DAC`; 2103 equivalents `0x14074E52B`, `0x14074FDEB`,
  `0x140F34F00`, `0x141AC707C`.
- **Decode rule (2301, proven on a real client 2026-12-25):** the variant
  decoder `0x140928100` reads exactly `book` and `reference` and fails on a
  missing or unknown field; `reference` goes through the same 16-element
  array decoder as `seal` (`0x1409768a0`), `book` through `0x14098df60`
  (`seal`, `destination`, `author`, `pages` and no other key). The handle
  switch table `0x1426d9140` sends index 12 to `0x1403d8120`, which calls
  `0x1400ffbc0(client, &book, &reference)`. With `book` alone the frame never
  reaches that arm and the connection closes 42-65 ms later; with the
  reference a real 2301 client dispatched five answers in a row on one
  connection. 2001 and 2103 carry the same two-field variant.
- The registry rule (tagged key, key seed == stored seed == destination
  seed, known terrain `1..39`, `_re/book_dimensions.py` `entry_defect`) stays
  as registry hygiene, not as the thing that keeps a connection open.
- `seal` and `reference` are both 16-byte arrays. The server sends
  `reference` = the seed as 8 big-endian bytes, then the first 8 bytes of the
  seal digest; the handler looks a book up by it and tests it against zero,
  so it must be stable and non-zero.
- A `DimensionInfo` with a Hub `custom` object decodes: the same lab run
  carried 21 `dimension_added` frames, seven with `custom`, and the client's
  built-in dimension definitions are the same JSON shape.
- `seal` is a 16-byte array on the wire (`"seal":[192,28,...]` in the
  incident capture); no seal-length check was located statically.
- Unverified: builds before 2001 (no 1602 client on disk), and what the
  player sees on opening a tower book (the lab cannot click).

## 5. Web / HTTP

The `/api/...` route literals are **identical** between the builds:
`/api/latest`, `/api/startup/v1`, `/api/device/start`, `/api/device/poll`,
`/api/device/download`, `/api/game-login`, `/api/game-start`,
`/api/game-crash`, `/api/game-report`, host `https://pebbleworlds.com`.
The only nearby string changes are `PEBBLE_SAVE` (new env var) and the
`pebble-gear-recall-v1` / `pebble-test-id-v1` feature tokens.

=> Nothing to add or change in `znw_pb-server\src\ZnwPbServer.Core\Server\
WebApi.cs` (it already serves exactly those routes) or `docs\protocol\
WEB_API.md` / `_re/local_auth.py`.

## 6. Server impact list (research only - nothing changed here)

| # | repo / file | change needed for 2301 | evidence |
|---|---|---|---|
| 1 | znw `ServerMessage` enum + `ClientMessage` enum | none | 190 tags identical; 164 arms identical but `get_market` |
| 2 | znw `HandleGetMarket` (if any) | drop any required `gallery` field; parse the two positional `u16`s | §2 |
| 3 | znw `HandleHello` / `WelcomeRealm` | keep `welcome.player.realm = hall` for every hello | §3 |
| 4 | znw book registry (`BookDimensions`, `HandleGetSharedBooks`, `SendSharedBook`) | send the 16-byte `reference` from build 2001 (znw `4eb1963`, deployed 2026-12-25); keep the tag rule and the `entry_defect` filter | §4 |
| 5 | znw `WebApi.cs` | none | §5 |
| 6 | `_re/server.py` `BUILD_2103` | add `BUILD_2301 = 2026122301` next to `BUILD_2001`/`BUILD_2103` for per-build logging; `wire_terrain`'s `build < 2026122001` clamp is unaffected | §1, build string |
| 7 | `_re/server.py` `NEW_2001_MESSAGES` (`get_market: "request"`) | unchanged decision; note the frame lost `gallery` | §2 |
| 8 | `_re/server.py` `welcome_realm` | unchanged (always Hall) | §3 |
| 9 | `_re/server.py` book helpers (`book_record`, `book_entry_defect`, `servable_book_keys`) | unchanged | §4 |
| 10 | `_re/local_auth.py` `STUB_ROUTES`/`TELEMETRY_ROUTES` | none | §5 |
| 11 | `_re/proxy.py` synthetic hello `"build": 2026121207` | cosmetic only - a captured real hello is used when present; update if a 2301 default is wanted | `proxy.py:1485` |
| 12 | `docs/protocol/PROTOCOL.md` / `FORMATS.md` | add a 2301 line: no wire change; build `2026122301` | this report |

## 7. Confidence and gaps

High confidence: the 190-name `ServerMessage` order, the 164-arm
`ClientMessage` set and field lists, the 193-entry variant-arity set, the save
struct counts, the `welcome` field table, the three realm kinds, the build
string, the web routes.

Open: arm field lists are LEA-derived (a field serialized by a shared helper
that is only reached through a `call` could be missed - it missed
`shared_book`'s `reference`, see section 4); the `welcome` drop behaviour has
no 2301 runtime confirmation; the `get_market`
positional pair is unnamed.
