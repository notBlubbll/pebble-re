# Auction & leaderboard protocol schemas

Target: `Pebble.exe` SHA256 `7749e10c25cd3f271e0388af6e32d9b91c95db97cbbcf4f077e4b72f370a7dca`
(verified with `Get-FileHash`, 40,798,208 bytes). Source of truth for this report:
serde metadata strings in `%TEMP%\pebble_strings.txt` resolved to VAs with a headless
Binary Ninja session (`_re/bnlib.py`), plus the recorded capture in
`_re/captures/handshake.log`.

> Partial result: the BN session that resolved the string addresses finished, but a
> follow-up decompilation was cancelled because the C: drive was full (0.4 GB free).
> Field-to-variant attribution that would require decompiling the serde visitors is
> therefore marked **unverified** below. Nothing here is guessed: every claim is either
> a captured frame, a serde metadata string, or explicitly labelled inference.

## Executive summary

- Auction client tags: `get_auction`, `auction_order`, `auction_claimed`
  (`%TEMP%\pebble_strings.txt:87129`; tag run at VA `0x141f88f48`).
- Auction server tags: `auction_board`, `auction_declined` (`:87168`; VA `0x141f8a99e`).
- `auction_board` was captured from the live server with a real lot
  (`_re/captures/handshake.log:63`) - fields `now`, `lots[]`, `receipts[]`;
  lot fields `id`, `seller`, `item`, `price`, `ends`, `mine`.
- `AuctionAction` is an internally tagged enum with variants `list` (3 fields),
  `buy` (2 fields), `cancel` (1 field) - this is the create/bid/cancel payload.
  Metadata: `%TEMP%\pebble_strings.txt:87140`, `:87686`, `:87753`, `:87774`;
  VAs `0x141f89a3e`, `0x141f6369c`, `0x141f64b32`, `0x141f65167`.
- Leaderboard server message carries exactly one field, `rows`
  (`%TEMP%\pebble_strings.txt:87679`). `LeaderboardRow` has 5 fields
  (`id`, `name`, `online`, `standing`, `look`), `Standing` has 2 (`worth`, `worlds`).

## Client -> server

| tag | metadata | fields |
|---|---|---|
| `get_auction` | tag only (`:87129`) | none - unit variant. Captured: `{"type":"get_auction"}` (`_re/captures/handshake.log:54`) |
| `auction_order` | tag adjacent to literal `order` at VA `0x141f88f48` | see below |
| `auction_claimed` | tag adjacent to literal `receipts` at VA `0x141f88f5a` | see below |

VA evidence (BN `strings` output, one merged .rdata blob):

```
0x141f88f48 'auction_orderorderauction_claimedreceiptsclaim_player_headuse_player_headpublish_head_lookget_playe'
0x141f88f5a 'auction_claimedreceiptsclaim_player_headuse_player_headpublish_head_lookget_player_head_lookownerge'
```

The `order` / `receipts` literals sit immediately after their tags, which is consistent
with struct-variant field names (`auction_order { order: ... }`,
`auction_claimed { receipts: ... }`), but no `struct variant ...::AuctionOrder` /
`::AuctionClaimed` metadata string exists in the dump, so the exact nesting is
**unverified** (a newtype variant whose inner struct is flattened would also produce
inline fields).

`AuctionOrder` itself is a 2-element struct with a field named `action`:

```
78602: actionstruct AuctionOrder with 2 elements      (VA 0x141f3f665 for the struct line)
```

`AuctionAction` (internally tagged enum) is the actual order payload:

```
87140: listpricehourslotcancelinternally tagged enum AuctionActionAuctionOrder   (VA 0x141f89a19)
87686: hoursstruct variant AuctionAction::List with 3 elements                  (VA 0x141f63688)
87753: lotstruct variant AuctionAction::Buy with 2 elements                     (VA 0x141f64b32)
87774: struct variant AuctionAction::Cancel with 1 element                      (VA 0x141f65167)
```

- `List` = 3 elements. Adjacent literals `price`, `hours` (`listpricehours...`);
  the third field name is merged with a string shared elsewhere - **unverified**
  (`slot` is a candidate: the run is `list`+`price`+`hours`+`lot`+`cancel`).
- `Buy` = 2 elements, one is `lot` (adjacent: `lotstruct variant AuctionAction::Buy`).
- `Cancel` = 1 element, likely `lot` (**unverified attribution** - `lot` is shared).

`AuctionOrder`'s second field (besides `action`) was not identified - **unverified**.

Related lead (not attributed): `78629: orderslotstruct Request with 2 elements` -
a `Request` struct with fields `order`, `slot`.

## Server -> client

### auction_board (captured, real server)

`_re/captures/handshake.log:63`:

```json
{"type":"auction_board","now":1797111620,"lots":[{"id":[109,204,126,44,249,78,114,21,25,9,249,37,60,61,114,29],"seller":"META_Tommy","item":{"id":597,"n":1,"data":3036686887,"trim":0,"mat":12164,"armor_style":null,"surface_style":0},"price":200,"ends":1797111636,"mine":false}],"receipts":[]}
```

Metadata confirms 3 fields `now`, `lots`, `receipts`
(`%TEMP%\pebble_strings.txt:87783`; `receiptsstruct variant ServerMessage::AuctionBoard
with 3 elements`, VA `0x141f65467`).

### auction_declined

`struct variant ServerMessage::AuctionDeclined with 2 elements`
(`%TEMP%\pebble_strings.txt:87785`). Field names **unverified** - `request` and
`reason` literals exist nearby (`:87651` is `PlayerHeadEditRejected`'s metadata, so
they are not attributable to AuctionDeclined without decompilation). Tag VA
`0x141f8a99e`.

## Auction data structs

- `AuctionLot` - 6 elements (`:87598`; VA `0x141f61ce6`). Field literal run
  `AuctionLotsellerendsmine` (`:87141`, VA `0x141f89a78`) plus the captured lot gives
  the full set: `id`, `seller`, `item` (AuctionItem), `price`, `ends`, `mine`.
- `AuctionItem` - 8 elements (`:87597`); recovered names `trim`, `mat`, `armor_style`,
  `surface_style`, `cosmetic` (`:87139`); capture shows `id`, `n`, `data` as well.
- `AuctionReceipt` - 3 elements (`:87599`; VA `0x141f61d1c`), includes field `coins`
  (`AuctionReceiptcoins`, `:87142`, VA `0x141f89af0`). The other two field names are
  **unverified**; the captured board had `receipts:[]`.
- `AuctionSave` (client save state, not wire): 5 elements
  `request collect deferred pending seen` (`:88509`). A real progress save serializes it
  as `"auction":{"pending":null,"seen":[]}` (`_re/state/progress_pages.txt:1`), so empty
  fields are skipped by serde.

UI strings corroborate the four operations (`_re/extracted/panic_anchors.txt:172-176`,
`:209`): list/sell a stack, buy a listing, take your listing down, collect receipts.

## Leaderboard

| item | evidence | shape |
|---|---|---|
| `ClientMessage::leaderboard` | tag at `%TEMP%\pebble_strings.txt:87129` (VA `0x141f891c4`, data ref `0x141f8b238`) | payload **unverified** - no struct-variant metadata for it; could be unit/newtype |
| `ServerMessage::leaderboard` | `rowsstruct variant ServerMessage::Leaderboard with 1 element` (`:87679`) | `{rows: [LeaderboardRow]}` |
| `LeaderboardRow` | `nameonlinestandingstruct LeaderboardRow with 5 elements` (`:87584`), `LeaderboardRowidonlinestandinglook` (`:87126`, VA `0x141f88d3c`) | `id`, `name`, `online`, `standing`, `look` |
| `Standing` | `worthworldsstruct Standing with 2 elements` (`:87601`, VA `0x141f61d92`; run `:87144`, VA `0x141f89b70`) | `worth`, `worlds` |

No leaderboard frame exists in `_re/captures/` (grep for `leaderboard` across all
captures: 0 matches). The only `standing -> rows` behaviour in the repo is the local
emulator, `_re/server.py:294-300` (reads an optional `standing` object and echoes it
into a row) exercised by `_re/test_server_protocol.py:235`. That is local emulation,
not binary evidence for the client request shape.

## Verified vs unverified

Verified:
- binary SHA256 matches the requested build;
- client/server auction tags and leaderboard tags exist as serde constants;
- `auction_board` full frame captured from the live server;
- struct arities and the field names quoted above with line/VA evidence;
- `AuctionAction` variant names and arities (list 3 / buy 2 / cancel 1).

Unverified (needs a resumed BN decompile when disk space allows):
- exact JSON nesting of `auction_order` / `auction_claimed`;
- which field names belong to `List` vs `Buy` vs `Cancel` beyond `hours`/`lot`;
- `AuctionDeclined` field names and `AuctionReceipt`'s other two fields;
- client `leaderboard` request payload.

## Reproduction

```
<BN>\plugins\python\python.exe _re\bn.py strings Pebble.exe "auction_order"
<BN>\plugins\python\python.exe _re\bn.py xrefs   Pebble.exe 0x141f88f48
<BN>\plugins\python\python.exe _re\bn.py hlil    Pebble.exe <serde fn at 0x14044a293 region>
```
(`0x14044a293` is a code xref to the `cancel` literal - the `AuctionAction` tag matcher.)
