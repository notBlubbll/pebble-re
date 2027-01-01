# Pebble wire protocol — notes

Derived from `Pebble.exe` and private, transparent captures. Transport, framing,
and the handshake layout are confirmed; many gameplay semantics remain incomplete.

Current target: build **2026121602** (`Pebble.exe` SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`, 45,645,824 bytes,
image base `0x140000000`). Findings below are labelled with the build they came
from; addresses and tags were re-derived for 1602 where noted.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (`Pebble.exe`, 54,460,928 bytes) grows both message enums by
pure insertions: **ServerMessage 158 -> 190 tags** and **ClientMessage
139 -> 179 arms**. `get_signs` moved from discriminant **28 to 30** and
`edit_sign` from **29 to 31** (both +2). `hello` sends `build:2026122001`; the
`hello`/`welcome`/`joined` field shapes are unchanged. 40 new client variants
include `operator`, `get_market`, `pantry_stock`, the work/traveler set,
`get_homes`/`switch_home`/`make_home`, `mailbox`, the `op_*` set, `fish_cast`
and `dungeon_floor`. The `request` field is still serialized (arms 20, 22, 30,
34, 109 and 139 emit it; the pool scan missed it because the literal is
merged). Full tag/arm tables:
[`docs/builds/2001/protocol-formats-saves.md`](../builds/2001/protocol-formats-saves.md).
The server-side handling of this build is in "Build 2001 (2026122001)" below.

## Build 2103

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Build `2026122103` (`Pebble.exe`, 54,910,976 bytes) has the **same wire
vocabulary as 2001**: the ServerMessage name pool is byte-identical, the
190-entry tag table has the same names in the same order, every
`ServerMessage::X with N elements` serde metadata string is unchanged (184 of
them), and the ClientMessage pool differs only in dedup layout (3069 -> 3065
bytes: `seal`, `cell` and `world` moved out of the pool; `site` and `seen`
moved in). No message type was added or removed, and the save struct counts are
unchanged (`Snapshot` 24, `PlayerSave` 43, `Inventory` 22, `Dim` 27,
`Location` 4, `Book` 21). A 2103 client is therefore served exactly like a 2001
client. Full evidence: [`docs/builds/2103/protocol-formats-saves.md`](../builds/2103/protocol-formats-saves.md).

### Supporter accounts

Supporter ("premium" / Ko-fi) state is ordinary server state, not a hello flag:
the official server sends it as messages after the join. The 2103
`ServerMessage` table has `supporter_chat` (89), `supporter_direct_chat` (93),
`supporter_reward` (94), `shop_grants` (95), `player_card` (96), `shop_state`
(97), `gold_bag` (98) and `tier_cape` (102), plus the `name_styles`/`wearing`
presentation messages. Field evidence (2103, Binary Ninja):

| frame | fields | meaning |
|---|---|---|
| `tier_cape` | `cape` | the tier cape to wear; `TierCape` has exactly two variants, `early_days` and `pebble` (serde variant table `0x142e2c8d0`) - there is no gold tier cape |
| `supporter_reward` | none | switches the supporter presentation on: the handler `0x1403dae4a` sets `[client+0xc952] = 1`, which the kofi_reward tick (`0x140407110`) uses for the gold cape pigment and the reward items |
| `shop_grants` | `grants` | item grants, the shop's own `{item, n}` shape; **not sent by us** - a raw grant makes the client drop and reconnect |
| `supporter_chat` | `from`, `text` | the supporters chat line (a malformed one is fatal to the connection) |
| `supporter_direct_chat` | `from`, `to`, `text`, `to_supporter` | direct message to/from a supporter |
| `name_styles` | `players` (`[{id, style}]`) | name colour; `NameStyle` is `plain`/`gold`/`pebble` |
| `wearing` | `players` (`[{id, cape}]`) | worn cape; `Cape` is `none`/`plain`/`gold`/`pebble`/`early_days`/`snowfall`/`dungeon` (`0x1412249c0`), so `gold` is valid |

The client applies the reward in `src/kofi_reward.rs` and `src/tier_capes.rs`
and records the result in its progress Snapshot (`kofi_reward_received`,
`kofi_trophy_received` booleans; `shop_received`, `tier_capes_received`
arrays).

Our local server (both `_re/server.py` and the C# server) keeps a per-account
supporter record and sends `supporter_reward` (the gold presentation) plus a
valid `tier_cape` for the tier capes on every join, with the gold
`name_styles` style from the roster. Admin command: `.supporter <player>
[tier]`, `.supporter off <player>`, `.supporter list` (`That command is
admin-only.` for everyone else). Tiers are `supporter` (default),
`early_days`, `pebble` and `all`. See
[`docs/builds/2103/supporter-packets.md`](../builds/2103/supporter-packets.md).

## Transport

- TCP. TLS is used when the server address carries a `tls://` scheme; TLS stack is
  `native-tls` → Windows SChannel (`schannel` crate, `tls_stream.rs`).
- Built-in default: name `Pebble Official`, address `tls://pebbleworlds.com:28443`,
  website `https://pebbleworlds.com`.
- Built-in fallback when config is missing/unparsable: `127.0.0.1:28080`.
- `assets/shared-server.json` ships the same record:
  `{"name","address","website","build"}`.
- The earlier binary's resolver at `0x140ad9b70` reads `shared-server.json`, then
  applies `PEBBLE_SERVER` (game socket), `PEBBLE_SERVER_NAME`, and
  `PEBBLE_WEB_URL` (website). These settings are separate: pointing only the
  game socket locally leaves website sign-in pointed at the official website.
  A custom server needs a local website implementation as well as both overrides
  for independent sign-in; setting `PEBBLE_SERVER` alone is not sufficient.
  In 2103 the resolver is `FUN_1407a9150` (same file + env order).
- The website half is HTTP, not the wire protocol: sign-in/device flow,
  startup diagnostics, game-start/crash/report telemetry and the update check.
  The nine routes, their shapes and where our servers store the diagnostic
  records are in [`WEB_API.md`](WEB_API.md).

The client dials the configured server at startup. Pointed at a plain-TCP listener it
connected and closed without sending (TLS expected); pointed at a TLS listener with
the default scheme it should send its handshake first.

## Framing

`0x140618B50` (encode frame; function `0x140618B50..0x140618D6A`) / `0x14068E7E0` (decode error helper):

- 4-byte **big-endian** length prefix, then that many bytes of UTF-8 JSON
- frame cap `0x4000` = 16384 bytes → error `frame is too large`
- errors `invalid protocol message`, `cannot encode protocol message`
- JSON is a serde **internally tagged enum**, tag field `type`

## Handshake — confirmed by capture

Captured end-to-end through `_re/proxy.py` (see `_re/captures/handshake.log`).
The client speaks **plain TCP** whenever the configured address has no `tls://`
scheme — no certificate is needed to impersonate a server locally.

Client, first frame:
```json
{"type":"hello","version":4,"name":"Player","invite":"pb_<64 hex>","reconnect":null,"build":2026121204}
```
`invite` is the website-issued credential; `reconnect` is a 64-hex session token
returned by `welcome` and reused on resume. The example is a historical capture
(an earlier build); the current 1602 client keeps the same message shape and
sends its own `build` value.

Server, reply:
```json
{"type":"welcome","version":4,
 "player":{"id":"<32 hex>","name":"Player","realm":{"kind":"hall"}},
 "reconnect":"<64 hex>","home_seed":"<u64>",
 "home_terrain":8,"mirror":false}
```
`player.realm` is always the Hall: the official server welcomes every hello -
ticket, reconnect token or none - in the Hall (235 of 235 captured `welcome`
frames carry `{"kind":"hall"}`, reconnects included), and the client chooses
its realm itself in the `join` it sends (an in-world auto-reconnect joins the
realm it stands in, a fresh sign-in joins the menu's choice). The server
remembers the account's last realm (`last_realm`, written on every realm join
and on `leaving`/disconnect) and, after the first `join` of a fresh sign-in,
moves the player there unless that join already named it - that is how a menu
sign-in resumes where the player left. The Hub is never pushed as `/edit` (a
remembered Hub restores read-only as a Hall realm). A `/rejoin` command replies `Rejoining <realm>` and
then closes the connection without a kick frame; the client reconnects with its
token and follows this same welcome path, which is how a stuck death screen is
cleared (a fresh `joined` on the same connection does not clear it).

then `friends`, `roster`, `poses`; the client answers with `list_realms`,
`get_progress`, `get_paintings`, `client_info`, `join`:
```json
{"type":"join","realm":{"kind":"home","owner":"<player id>"}}
```
and the server sends `joined`:
```json
{"type":"joined","realm":{"kind":"home","owner":"<id>"},"seed":<u64>,"terrain":8,"revision":57,"editable":true}
```
after which the client requests `get_block_snapshot` → `block_snapshot_cells`.
`terrain` is a world version, not a per-world random pick: the Dec-18/Dec-20
captures carry `33` on every Home, dimension and peek, including dimensions
that had `8` in earlier captures, and the matching save records
`terrain_version:33`. The `8` above is the historical handshake value.
The `cells` field is base64-encoded packed binary, **not gzip**. `progress`
pages use the `index`/`total`/`data` shape described below.
`joined.home_size` (`legacy`, `wide` or `streamed`; official captures use
`streamed`) is appended on Home, Hall and dimension joins, and an absent value
parses as `legacy` in the 1602 client (see [docs/src/world/WORLD_SIZE.md](../src/world/WORLD_SIZE.md)).

### Join timing

A join is the client's loading screen: while it runs, the client stops sending
`pose_motion`. Keep every frame of it cheap.

- `joined` answers in well under a second. The official server took 0.23-0.31 s
  in the captures; the local servers aim lower.
- A `join` for the realm the session is **already in** is a no-op. The 1602
  client repeats its join right after entering through a portal; the official
  server does not answer the duplicate, and a second `joined` makes the client
  discard its loaded world and request a fresh `get_block_snapshot` (observed:
  a 4.6 s freeze instead of 0.5 s).
- A server-pushed `joined` (`.go`, `.visit`, `.home`, `.dim`) only makes the
  client rebuild its world when the realm **kind** changes (Hall -> Home). For
  a switch between two realms of the same kind (Home -> another player's Home)
  the client keeps its old generated terrain, still peeks and edits the world it
  already has, and applies the destination's snapshot on top of it (live: a
  visitor stood inside solid blocks at the owner's water and its client synced
  its own terrain into the owner's Home as `edit_blocks`). Both servers
  therefore route a same-kind pushed switch through a reconnect and redirect
  the client's next `join` to the destination (`pending_realm`) and, on the first pose in the new world, move the player next to the owner with a normal `teleported`.
- A realm the server pushed is not *confirmed* until the client asks for it
  with its own `join` (or the join is redirected from `pending_realm`);
  `.tp <player>` refuses to move a player whose client has not confirmed the
  realm yet, because the teleport would land inside the old world's blocks.
- `get_block_snapshot` → the first `block_snapshot_cells` page answers in the
  same ballpark as `joined`; the remaining pages stream in one burst.
- The dimension directory (`list_realms` → `realms` + `dimension_directory`,
  and `lookup_dimensions` → `dimension_entries`) must be served from the
  in-memory realm catalog. Reading each dimension's state per request made it
  the slowest frame in the session (5-7 s for 65 books on the live server).

### Ping and pong

`ping`/`pong` is the only pre-login traffic and also the record-version
exchange after login. The nonce is an 8-byte big-endian word: an ASCII record
name (e.g. `PBSTATS`, `PBCHES`, `PBMOBS`) followed by a version, e.g.
`0x5042535441545301` = `PBSTATS\x01`. The server answers an **odd** nonce with
`nonce + 1` (the next version) and echoes an **even** one; the keepalive set
(`PBHEAR\x00\x01`, `PBPCLK\x00\x01`, `PBTEST\x00\x03`, `PBMUSE\x00\x01`) is
echoed too. `PBTEST\x00\x03` is the client's sign-in question about its private
Test world: the official server echoes it for ordinary accounts (captured
2026-12-24: 8 pings, 8 identical pongs), while the local servers with their
TestRealm flag on answer `PBTEST\x00\x04` (nonce+1), the pong the client's
`/test` owner check reads (unproven live; see the `/test` note below). `Pong` has one element, `nonce` (`Pong with 1 element`,
`0x142ef09b3`), so it never carries data:

```
C>S: {"type":"ping","nonce":5783276493070139395}   # PBSTOP\x00\x03
S>C: {"type":"pong","nonce":5783276493070139396}   # PBSTOP\x00\x04
```

The 2103 client also opens a short-lived probe connection before `hello`
and sends only `PBSTATS\x01`. **The real server answers with a
`ServerStatus` record and closes** (captured 2026-12-23):

```
C>S: {"type":"ping","nonce":5783276492835541761}          # PBSTATS\x01
S>C: {"players_7d":160,"dimensions":5513,"blocks_mined":2565111}
```

The `Servers` screen shows that round trip as `N ms` with signal bars and
the record as `Active players` / `Dimensions` / `Blocks mined`. Answered
with a pong, the entry stays `-- ms` and shows no columns: the probe reader
parses the reply as the `ServerStatus` struct itself. Both servers answer
the pre-login `PBSTATS\x01` ping with the record; see
[`SERVER_LIST.md`](SERVER_LIST.md) section 3.

## Recorded progress and realm switching (build 2026121206)

The transparent capture `_re/captures/session-20261213-041729.jsonl` recorded
multiple hall/dimension/home switches, edits and complete progress saves. It may
contain account credentials and personal game data; do not publish it.

- Both `save_progress` and `progress` contain base64-encoded pieces of **one**
  gzip stream. Concatenate the decoded pages in index order, then decompress
  once. In the capture, full pages contain 7,500 compressed bytes. The server
  sent one `progress_saved` after the last page, not one per page.
- Progress JSON includes `location`, `inventory`, `book`, portal data and other
  player state. World blocks are persisted separately with `edit_blocks`.
- The local servers keep two progress slots per player: the normal save and a
  creative save used only inside the private Creative Home. `get_progress` is
  served from the slot the session logged in with, and `save_progress` writes to
  that same slot; changing slots therefore requires a reconnect, because the
  client applies `progress` only at login.
- `put_work {local, index, total, data}` (build 2026122103) uploads one
  library work, not the profile: it uses the same chunking as `save_progress`,
  but the decoded JSON is a work page (`what` in
  `Painting Photo Map Book Art`, plus `w h px pages signed player_signed title
  author region res`), keyed by the local work id `local`. `get_progress` only
  carries the work ids (`arts: {"list":[ids],"next":n}`); the content is
  fetched with the `fetch_work` family (`work_ready`, `work_content`,
  `work_unavailable`). The local servers store each reassembled, validated
  work per account and work id, idempotently, and acknowledge every completed
  upload with the official `work_ready` frame
  `{"type":"work_ready","local":<local>,"work":[16 bytes],"hash":[32 bytes]}`
  (captured 2026-12-24 through a logging proxy: 81 uploads, 81 replies, each
  carrying the SHA-256 of the decompressed JSON; nothing was ever resent).
  `local` echoes the client's id, `hash` is that SHA-256 and `work` is a
  16-byte public id derived from account, local id and hash
  (`SHA256("znw-work:<account>:<local>:<hash>")[:16]`), so an identical resend
  gets the same id and new content a new one. Every completed record, new or
  an identical resend, is answered; a rejected or over-limit upload is not.
  Without `work_ready` the client keeps works queued and resends them, and its
  pending upload queue is one of the gates it checks before building the
  private `/test` world. In observed 2103 sessions the client never sent
  `save_progress`; it polls
  `get_progress` every ten minutes, so a 2103 profile is not persisted through
  the progress path by the stock client. The `profile-save` native mod
  (`mods/native/pebble_native`, hooks `profile_save.capture` / `.send`) closes
  that gap: it captures the client's own serialized progress at the checkpoint
  (`0x14133A210`), gzips/base64s it into 7,500-character pages and writes the
  `save_progress` frames on the game socket, at most once per minute and
  immediately before `leaving`.
- Build 2801 has separate operations for saving, signing, hanging and
  publishing a painting. `draft_keep` saves a work. `draft_sign` returns
  `draft_signed` with the signed work and its contents. `edit_hung_picture`
  changes a wall in a realm. See [2801 painting frames](../builds/2801/protocol.md).
  On 2801 `publish_work {work}` submits a signed painting by its 16-byte
  work ID. The server validates 256 palette indices (0..63) per tile.
  Legacy `publish_painting` submits a gallery entry and can send a Discord notice.
  `get_paintings` returns `painting_shared` records followed by
  `recent_paintings` with up to nine IDs. A gallery record's author and
  title alone cannot establish the work's `signed` and `player_signed` flags.
- The client sent `join` when switching through its normal UI; the server
  replied with `joined`, and the client then requested a block snapshot. Hall
  has `seed:null`, `editable:false`, and no terrain field. Ordinary edits are
  acknowledged as `blocks_changed` with a realm revision.
- Captured ordinary snapshot cells match the seven-byte little-endian layout
  `<HHBH`: x, z, y, state. Extended cells use bit 7 (`0x80`) of the y byte as a
  flag: clear it to recover y, then read a two-byte little-endian extension
  after `state` (observed values `0xffde` and `0xffdf`). The captured 5389-byte
  Hall snapshot decodes as 755 cells with 52 extended cells (bounds x 16..93,
  y 64..77, z 39..90, sorted x/y/z). A live official 1207 Hall snapshot on
  2026-12-15 (revision 1351) instead returned 5410 bytes / 758 cells (52
  extended) for the same area, so both encodings must be accepted. The test client
  (`client/`) implements this decoder. The local C# and Python emulators both
  persist material-bearing edits as extended cells.
- `portal_lead` describes a portal destination; it is not itself evidence that
  a player entered the portal. Some server-to-client leads contain `exit`.
- In a transparent 1207 sample, `pose_motion` carried `position`, `yaw` and a
  nonnegative `motion` value fitting in 64 bits, and `poses_moving` carried parallel
  `players` and `motions` arrays. The official stream included the sender and
  normalized yaw modulo 2π. The local server relays that shape to the sender
  and peers in the same realm; older `pose` messages still use `poses`.
  The local server relays a batched `poses_moving` snapshot of all visible
  realm players with parallel `motions` and wraps yaw modulo 2π; bare `pose`
  frames use normalized yaw too. Verified between real clients.
  The batch is throttled: the server keeps only the latest pose of each
  player and flushes at `poseMovingHz` (default 5) while a player moves and
  `poseIdleHz` (default 1) otherwise (`PEBBLE_POSE_MOVING_HZ` /
  `PEBBLE_POSE_IDLE_HZ`; 0 disables the throttle, 20 restores the old
  cadence). Joins, realm changes, teleports/respawns and the final resting
  pose are relayed immediately, and the per-player order is never inverted.
  In 1602 the `PBMOTN` v4 latch is `client+0xb94a` and the pose builder branches
  on it at `0x1403b786d` (`75 0e`). With the server's `+1` pong the branch is not
  taken and `pose_motion` is emitted natively, so the packaged `pose-motion`
  mod (the same `0x1403b786d` NOP on latch `client+0xb94a`) is redundant but
  harmless. Both `pose` and `pose_motion` still exist in 1602; its `motion` is
  a u64 with head pitch in bits 16..23.

### v4 record ping/pong nonces

The client sends many internal "v4 record" requests as `ping` nonces: the
nonce is 8 big-endian bytes consisting of an ASCII `PB...` tag plus a version
byte. The official server answers those with a `pong` whose nonce is the
request nonce **+ 1** (next version), which makes the client apply the record.
Examples observed: `PBGRND\0\x03` → `PBGRND\0\x04` (ground ledger ready),
`PBGRWH\0\x03` → `PBGRWH\0\x04`, `PBGRRW\0\x01` → `PBGRRW\0\x02`,
`PBMOTN\0\x03` → `PBMOTN\0\x04` (enables `pose_motion`), `PBMOBS\0\x03` →
`PBMOBS\0\x04` (and the 05→06, 07→08, 09→0a, 0b→0c variants; enables shared
mob frames), `PBCHST\0\x03` → `PBCHST\0\x04` (channel-chat latch).
Echo-only records observed are `PBHEAR\0\x01`, `PBPCLK\0\x01`,
`PBTEST\0\x03`, and `PBMUSE\0\x01` (no pong); `PBTEST\0\x03` is the sign-in
Test-world probe and is echoed by the official server for ordinary accounts,
while the local servers with TestRealm on answer `PBTEST\0\x04` (nonce+1, the
client's `/test` owner signal; unproven live). Non-PB and even-version
nonces are echoed unchanged. Without the +1 replies the client never sends
`get_ground_items`, never runs ground pickup, and never sends `mob_frame`.

Build 2026121602 still contains the v3 request and v4 reply comparisons and the
latches they set, so the `+1` pong is still required. The 1602 tags are built as
64-bit immediates, so a plain string search for `PBGRND` fails. Verified 1602
examples: `PBMOTN\0\x03` compare at file offset `0x34915B` and
`PBMOTN\0\x04` at `0x34DAF6`; the v4 match at `0x14034f649` executes
`mov byte [rax+0xb94a],1` (enables `pose_motion`). `PBGRND\0\x04` at file
offset `0x174F68` sets `[rsi+0x4c9f]` to 1 (ground ledger ready);
`PBCHST\0\x04` at `0x340BEF` sets `[rax+0xb982]` to 1 (channel-chat latch).
The echo-only tags still exist in 1602 but have not been re-verified there.
A live 2026121602 client against the local server sent 89 distinct PB tags,
including `PBMOTN\0\x03`, `PBCHST\0\x03`, `PBGRND\0\x03`,
`PBMOBS\0\x03/05/07/09/0b`, `PBFRTV\0\x03`, and the echo-only
`PBHEAR\0\x01`, `PBPCLK\0\x01`, `PBTEST\0\x03`, `PBMUSE\0\x01`;
the server's +1 pong rule matched every non-echo tag and the client emitted
`pose_motion`. `PBFRTV\0\x04` writes `client+0x8568` (mirror capability)
at `0x14034C3F0`.

### Ground items: observed drop and pickup packets

The following shapes were observed in private official-server captures. Values
below are illustrative; realm and item IDs are not real player data. `p` and `v`
are position and velocity vectors. Item stacks can contain additional fields, and
some carried objects include opaque `carried` data; preserve those fields rather
than assuming every stack is only an ID and count.

```json
// Client requests a page; server replies, possibly with a continuation cursor.
{"type":"get_ground_items","realm":{"kind":"hall"},"after":null}
{"type":"ground_items","realm":{"kind":"hall"},"items":[],"next":null}

// Client reports throwing an item; server acknowledges and announces world state.
{"type":"throw_ground_item","realm":{"kind":"hall"},"item":{"id":123,"stack":{"id":3,"n":1},"p":[1,2,3],"v":[0,1,0],"delay":1.6,"held":true,"max":64}}
{"type":"ground_dropped","realm":{"kind":"hall"},"id":123,"seq":1}
{"type":"ground_news","realm":{"kind":"hall"},"items":[{"id":123,"stack":{"id":3,"n":1},"p":[1,2,3],"v":[0,1,0],"delay":1.6,"held":true,"max":64}],"gone":[]}

// Client requests a pickup; the response returns the awarded stack.
{"type":"take_ground_item","realm":{"kind":"hall"},"request":1,"id":123,"n":1,"lost":false}
{"type":"ground_taken","realm":{"kind":"hall"},"request":1,"id":123,"stack":{"id":3,"n":1},"seq":3}
```

Also observed: `drop_ground_item` carries `realm` and `item` (including an opaque
`carried` record in one example); `mine_ground_item` carries `realm`, `item`,
`cell`, and `state`; `settle_ground_item` carries `realm`, `id`, and `p`;
`release_ground_items` carries `realm` and `ids`. Exact authority, rejection,
ordering, sequence-number and partial-pickup rules remain unverified.

Build 2026121602 still carries the ground-item vocabulary (`ground_items`,
`get_ground_items`, `take_ground_item`, `release_ground_items`) and still gates
it on the `PBGRND` v4 latch. Its client message enum adds three variants:
`portal_ground_item` (fields `realm`, `id`, `maker`, `portal`, `reverse`),
`throw_ground_coins` (`realm`, `coins`) and `take_ground_items` (`realm`,
`claims`). The local server implements `take_ground_items` claim-by-claim
(`[request, id, n]`, same partial-take/retry/`ground_news`/`ground_taken`
semantics as `take_ground_item`). On 2801 `throw_ground_coins.coins` is a
list of ordinary gold-coin drops (stack ID 300). The znw server handles each
distinct ID, sends the pickup receipt before floor news and remembers the
last 512 collected IDs per realm across reloads. A repeated drop for such an
ID gets its original acknowledgement and a removal, without a new stack.
`portal_ground_item` remains unhandled. Ground drops are also pruned after 300 s (stale items
without a timestamp expire immediately). Do not assume the illustrative
examples above constitute a full working transaction.

### Placed portals: opened / lead / closed

Stand and drawn portals placed in a world are realm objects, separate from the
ground-item ledger. Captured official shapes (the scanner found no other key sets):

```json
// Client registers/updates a portal it owns; fresh is true for a new one.
{"type":"portal_opened","portal":{"id":9223372036854775808,"tint":[150,150,162],"shape":{"kind":"stand","stands":[[181,98,80]],"axis":0}},"fresh":false}
{"type":"portal_lead","id":9223372036854775808,"lead":{"realm":{"kind":"hall"},"open_both":true,"exit_open_both":false}}
// Server relays another player's portal (player = owner); never to the sender.
{"type":"portal_opened","player":"<owner id>","portal":{"...":"..."},"fresh":true}
{"type":"portal_lead","player":"<owner id>","id":9223372036854775808,"lead":{"...":"..."}}
{"type":"portal_closed","id":9223372036854775808}
{"type":"portal_closed","player":"<owner id>","id":9223372036854775808}
```

Observed official behavior (`_re/captures/session-20261218-101526.log`):
on a realm entry the server replays the stored portals of **other** players to
the joining client as `portal_opened` with `player` and `fresh:false`,
followed by `portal_lead` when a lead is stored (10:19:15.814-815 for one stand
portal; 10:21:13.824 onwards for a large dimension burst). It does not replay
the joining client's own portals: across the 91 single-account captures (563
`joined` frames) there are 293 replays of other players' portals within 5 s of
a join and 0 replays of the joining client's own. The client already has its
own portals in its save and re-announces them after the join (`portal_opened`
`fresh:false`); echoing them back makes it close some of them. A redundant
`join` for the realm the client is already in does not replay again either.

Live placements are relayed to the other players in the realm
(`session-20261215-041354.log` 04:23:09.118, `fresh:true`); the sender gets no
echo of its own frame (`session-20261218-101526.log` 10:16:33.434), because an
echo makes the client see a duplicate portal. The wire `id` is a per-client
local id: a receiver of a replayed portal assigns its own id and may open+close
that id (observed loop in `session-20261213-033138.log` 03:49:35, where the
client re-announces drawn portal 38 as its local `2^60+6` and closes it right
away). A server must therefore key portals by owner and never let such a close
delete the owner's entry.

The local servers keep this ledger per realm and replay other players'
portals on a realm entry: `STATE/<realm>/portals.json` in the Python parity
server and `dbo.world_portals` (`realm_key`, `state_json`) in the C# server.
Entries are keyed by `(owner, id)`, so a `portal_closed` from a visitor never
removes the owner's portal. A close for a portal the client has not
(re)claimed in this session is ignored: a client that does not have a replayed
portal in its save closes it before claiming it, and honoring that would undo
the persistence. `portal_stroke` (drawing in progress) remains unhandled.

### Local service limitations

Dimension `custom` objects are dimension-pack entries. `kind` values observed in
the built-in pack and official traffic are `overworld`, `void` and `sky` (sky
forms `replica`, `grid`, `empty void`, `curved void`); other fields include
`id`, `weight`, `sky`, `fog`, `fog_distance`, `haze`, `time`, `day_speed`,
`trees`, `structures` and `place`. The local Creative Home uses the known shape
`{"kind":"void","id":"creative-flat",...}`. How the client treats an unknown
`kind` is unverified, so do not invent one.

The local emulator can use selected dimension metadata, shared books, and shop
product descriptions from the private recording. Set `PEBBLE_REFERENCE_CAPTURE`
to a capture path (or an empty string to disable it); by default it looks for
`_re/captures/session-20261213-041729.jsonl`. It does not replay credentials,
player profiles, or purchases. World snapshots and edits are local, not replicas
of other players' worlds. Shop transactions and auction transactions are not yet
implemented; the local leaderboard stores each client's reported `worth` and
`worlds`, without inventing players or independently verifying their score. Rows
survive server restarts, but the client UI is not yet working in-game. The
reference data is optional and must not be committed. Hall snapshot payloads can
use an unknown structure: a Hall realm peek
returns an error instead of a partial preview, but does not disconnect the client.
The current emulator requires `_re/snapshot_cells.txt` and `_re/hall_cells.txt`
as captured geometry. These files can contain private player or capture data and
are intentionally not distributed. Never publish private geometry.

Guest identity is name-based, not authenticated: `OfflineTest` keeps the legacy
player ID and saved progress, and `OfflineTest2` uses
`00000000000000000000000000000001`. Other names get deterministic IDs. Each ID
has separate progress and mode files; duplicate concurrent names are rejected.
New accounts receive the official empty-progress sentinel (`index:0`, `total:0`,
`data:""`) rather than a captured player's inventory and location. Fresh home
seeds are generated and persisted per owner; visits use the owner's seed. Existing
profiles without an assigned seed keep the previous shared seed to avoid
regenerating their worlds when configured with their private legacy seed. If that
seed is unavailable, they are refused rather than silently regenerated. Existing
progress is not reset. See `docs/server/LOCAL_SERVER.md` for private legacy configuration.
Terrain remains 8 for
local homes. A fresh 2026121207 client received the empty sentinel, joined its
own home and saved progress. Further in-game checks and persistence after restart
remain outstanding. Inventory is persisted inside the client's progress uploads;
the server does not yet validate inventory changes or maintain a server-authoritative
item ledger.
Do not use this experimental server with untrusted clients. Roster and basic pose
forwarding are experimental; the user reports seeing both guests in `/list`.
The local `/tpa` wire flow now forwards requests and accepts, expires pending
requests after 60 seconds (a local policy, not a verified official timeout), and
sends a cross-realm join and target player on acceptance. In-game `/tpa` worked
when a Magic Mirror was available; denial behavior is not verified. The local
server also accepts `.tpahere`/`/tpahere <player>`: it sends the same
`teleport_request` shape, remembers the here direction server-side, and on
`teleport_accept` moves the accepter to the requester instead. The server
advertises `welcome.mirror:true` by default (`PEBBLE_SERVER_MIRROR=0` disables
it), but static analysis found no evidence that it bypasses the client's `/tpa`
item check. A separate internal event changes the checked client flag, but its
wire mapping and behavior remain unverified. There is currently no verified
server-side mirror bypass. `/home` also checks for the item in the client. The
local server represents supporter
appearance with gold name-style/cape metadata, not verified reward grants.

`.tp <player>` / `/tp <player>` is a server-side teleport whenever the line
reaches the server: the server resolves the name among online players (exact
id, exact name, unique prefix), refuses a player in another realm
(`<name> is not in this world.`), and answers the requester with the same
`teleported` frame shape as the coordinate form (`target` is a three-number
array) pointing at the target's last pose (the cell the target stands in, so
the arrival is never inside a wall or over a hole), then `Teleported to
<name>.`. It also refuses while the requester's client has not confirmed the
current realm (see Join timing): `Your client is still loading this world;
wait a moment and try again.` It never emits `teleport_request`, never moves the
target and never joins another realm. Unknown names answer `No player named
<name>.`, ambiguous prefixes `Several players match '<name>': ...` (every
match, sorted), and your own name `You cannot teleport to yourself.`. This has
no permission gate (private-server cheat command). On 1602 the `tp-command`
client mod still consumes the name form locally; on 2001 the client forwards
it because it has no stable remote-player pose store.

`channel_chat` sends `text`, a `global` boolean and a packed `look`; friends-only
also sets `friends:true` (verified with a 2026121207 official client). The local
server relays global messages to connected players and, experimentally, routes
non-global messages only to players in the sender's realm. Explicitly tagged
friends-only messages are delivered only to accepted online friends and the
sender; this routing has wire tests but no real-client rendering verification.
Untagged `chat` is rejected by default to prevent privacy leaks. In build 1207,
whether the client sends `chat` or `channel_chat` depends on a session flag;
an untagged packet never includes the selected channel. What sets that flag is
not yet established. In one modified proxy capture, a 1207 client sent
`channel_chat` before the first incoming `styled_chat` recorded in that proxy
session. This does not rule out an earlier trigger during the same client
process, and the capture does not establish the trigger. Explicit
`/global <message>`, `/world <message>`, and `/friends <message>` text commands
are routed to the respective channels if a client forwards them as `chat`;
these have wire tests. In a local 1207 test `/world` was intercepted by the
client as unavailable and did not reach the server, so this is not a verified
in-game workaround. Friends-only command messages follow the same accepted-friend
restrictions as tagged chat.

Untagged ordinary `chat` is accepted by the local server as **current-realm
World** chat by default. `PEBBLE_UNTAGGED_CHAT=global` opts into broadcasting
all untagged ordinary messages globally; `PEBBLE_UNTAGGED_CHAT=error` restores
the old fail-closed rejection. **The sender's selector is not on those
packets:** with the global fallback, messages intended for world or friends may
be broadcast to everyone. The clientside `chat-channels` mod forces the
client's channel-aware send branch so Global/World/Friends selections arrive as
`channel_chat` with their flags; in 1602 it NOPs the branch at `0x140047CFD`
(`je 0x140047FD5`, latch `client+0xB982`; the 1207 site was `0x14003FD76`).
`.global`, `.world`, `.friends` (and the slash forms) are also handled
explicitly by the local server. The 1602 chat-submit anchors (slash hook
`0x14003FB58`, connection state `client+0x8328`) are tabulated in
[CHAT_RESEARCH](../mods/CHAT_RESEARCH.md).

The optional one-way Discord webhook forwards server join/leave notices,
explicitly global chat, and newly published paintings (rendered to PNG
attachments); untagged fallback, world and friends-only messages are never
forwarded. Chat and paintings can use separate local webhook URLs. Private
configuration and operational details are documented in `docs/server/DISCORD.md`.

The local server maintains a private `friends.sqlite3` player directory,
invitations and accepted friendships. The recorded `friend_invite`,
`friend_accept`, and `friend_remove` requests and corresponding notifications
are implemented, with isolated wire tests for persistence, rejected accepts,
and friend-only chat after acceptance and removal. Pending invitations are
redelivered after login. Friend lists include offline players, but currently
use a hall realm placeholder for them and are capped at 64; paging and offline
realm/presence semantics are not verified. Friend requests, lists, and chat still
need testing with real clients on the local server. Direct messages and decline
behavior are not implemented from verified wire evidence. The local server does
implement `/msg <player> <message>` (aliases `.message`, `.tell`, `.whisper`,
`.w`, `.dm`) and `/r` as server-side chat commands, delivered as notice lines to
exactly the sender and the recipient; this is not the client's vanilla
direct-message path (that arm needs the direct-message capability latch, which
the server does not set).

The captured native `join_leave` notice was not visible in the local client.
Build 1207 analysis found a join/leave-style notice formatter that suppresses its
output when the local chat selector is Global; whether this explains the local
observation requires a real-client test. Instead, the server sends connected
in-world peers a global `styled_chat` notice with an empty synthetic sender name
in the plain style, e.g. `Alice has left the server`. A targeted test of an
empty-name `styled_chat` notice was reported visible in a real 1207 client;
join/leave delivery and exact presentation still need real-client verification.
Repeated hello packets do not repeat the join notice. Local-server chat lines
are sent as native `styled_chat` packets with the speaker's `look`, so the
client draws the real head portrait (or the global globe icon when no look is
known). The server uses `style: "gold"` for the viewer's own echo and
`style: "plain"` for other players as a self/other discriminator for the
clientside `styled-chat-format` mod, which rewrites the entry's from-name and
text to `§e<name> §8>> §e<text>` (yellow name/text, darkgray separator) for the
viewer's own line and `§7<name> §8>> §f<text>` (lightgray name, darkgray
separator, white text) for other players while preserving the portrait. This
no longer uses the client `pebble`/`gold` chat styles. The per-viewer
`name_styles` roster still marks the viewer `pebble` and others `gold`, and
`broadcast_roster` sends the complete per-viewer style and gold-cape lists in
one pass. Both clients were verified with the real head portrait and the custom
colors.
Server leave notices wait 5 seconds by default (`PEBBLE_NOTICE_GRACE_SECONDS`);
reconnecting during that window cancels the leave and suppresses a duplicate
server-join notice. Join/leave notices are colored `[+] Name joined the server`
/ `[-] Name left the server` lines (darkgray brackets, lime/red sign, white
name, lightgray action text). The first realm join sends the returning
`Enjoy your time here :)` line as native `styled_chat` with `style: "pebble"`
and empty text so the client draws its real gradient. The optional
`PEBBLE_GREETING_STYLE` / `greetingStyle` setting (default `pebble`) selects
another palette: `plain`, `gold`, `pebble`, `blue_cyan`, `sunset`, `emerald`
or `red_gold`. The extra palettes use the native gradient path rather than
`§` color approximations: the wire `style` stays `"pebble"` and `from.name`
gets a `"\ue000<id>"` sentinel prefix (palette IDs `2` pebble, `3` blue→cyan,
`4` sunset, `5` emerald, `6` red→gold). The `styled-chat-format` clientside mod
strips the sentinel and writes the palette ID into the entry style byte; a
native gradient hook and `.rdata` palette stub then lerp the matching RGB
ramp. Realm changes send no extra world-entry notice (the server-connect
`joined the server` line already covers joining).
Server notices are local-server policies, not verified official logic.

In a transparent 1207 capture, the client connected with `hello` and received
`welcome` (protocol version 4), then requested the Hall with `join` and received
`joined`; later it requested its home and received a separate `joined`. The
isolated local client also used version 4, but initially requested its home
directly. In the sampled responses, the official Hall was not editable and the
local Hall was; both home responses were editable, with different terrain
values. The sampled official `welcome` advertised `mirror:false` and the local
one `mirror:true`. These are observed differences, not established causes of
the chat-channel issue; terrain and realm changes can affect saved worlds and
must not be made solely to match this capture.

The official server also sent native `join_leave` packets with `name` and
`joined`, sometimes adding `realm`, `first`, or `style`. Their exact recipient
and presentation semantics have not been established from this single-client
capture. The local synthetic server-connect announcement is generated after a
successful first `hello` and reaches existing peers; it is not sent back to
the player causing it. No separate world-entry notice is sent on realm changes.
The local server holds presence notices until the recipient has sent its first
pose after `joined` and then a `PEBBLE_JOIN_NOTICE_DELAY` window (default 3 s)
has elapsed; notices arriving before the first pose or during that window are
queued and flushed together when the window opens. By default the notice is
sent as an `error` message whose text begins with control bytes `0x01 0x02`,
a one-byte color code (default `7`, lightgray; override with
`PEBBLE_JOIN_NOTICE_COLOR`), and the text. The server-owned `chat_notice` mod
in `znw_pb-server/mods/chat_notice` intercepts that marker in the client error
arm (`0x140341AA1`) and prints the line locally via the chat printer
`0x1402C37B0` instead of showing a red error.
The local policies are covered by wire tests but still need a multi-client
rendering test.

Command replies from the local server use the same marker carrier: by default
an `error` message whose text is `0x01 0x02`, one color byte (default `7`),
then the reply text, so the znw `chat_notice` mod prints `.hub`, `.home`,
`.seed`, `/tp`, WorldEdit and similar replies as head-less local command lines. The
`CHEATS` sender line stays on the official-server proxy. `PEBBLE_COMMAND_NOTICE`
selects `local` (default), `cheats` (legacy pebble `styled_chat` with sender
`CHEATS`), `styled` (senderless plain `styled_chat`) or `error` (plain error);
`PEBBLE_COMMAND_NOTICE_COLOR` overrides the local color byte. Without the mod
the marker line renders as a red error line.

Extension markers `0x01 0x10..0x1F` are server-owned and dispatched by the
`chat_notice` marker table; the byte registry and handlers live in
`znw_pb-server/mods` (`0x10` Hub snowman, `0x11`/`0x12`/`0x16` Hub potlings,
`0x13`/`0x14`/`0x15` server-steered snowman).
pebble-re documents only `0x01 0x02` and `0x01 0x04` (`/killall`).

The server-steered snowman (the "mixed, server-steered" prototype) uses three
markers with an ASCII hex payload after the marker byte:

```text
0x13 S <8 hex id><8 hex x><8 hex y><8 hex z><4 hex yaw>   spawn
0x14 W <8 hex id><8 hex x><8 hex y><8 hex z>              waypoint
0x15 R <8 hex id>                                       remove
```

`id` is the server-chosen actor handle (`client actor +0x2D8`), `x/y/z` signed
i32 in 1/64 block units and the spawn `yaw` a u16 turn fraction
(`2*pi/65536`); a waypoint never carries a yaw. The server simulates ONE
snowman on OUR Hub deck (pause 2 s initially and 1.1 s after every arrival, a
random standable target 2.5..16 blocks away, BFS cell path, sent as straight
waypoint runs of at most 5 cells, the next only after the estimated arrival at
1.6 blocks/s; a nearby player holds the next waypoint for 2..5 s). It sends `S`
to a joining client (repeated every 2 s, idempotent by id) and `W` to every Hub
client when a waypoint is due; `R` frees the id. The client handler spawns the
actor on `S`, writes the walk target and state on `W` (the game's own snowfolk
AI turns, steps and animates the actor - the server never sends a position or a
yaw while walking) and marks it dead on `R`. The snowman's look-at is
client-local and unconditional for alive, non-speaking actors, so turning its
head toward nearby players needs no server field.
Only the 2103 client has the handler: older builds leave the marker slots at
the shared `ret` stub and keep the legacy `0x10` snowman when the server sends
it (`hubSnowmanSteer: false`). An old client ignores `W` (its handler needs the
longer S/M payload), so a new server never moves an old client's snowman by
teleport.

Hub creatures are server-owned and identical on every client: OUR Hub has NO
client mob authority any more. `mob_roles` for a Hub realm names no player
(`authority` is the empty string, `peers` is every joined peer id, sorted) and
every Hub client gets the server-authored `clock` with `lead:false`
(`snap:true` on join). The server runs the Hub clock itself: the Hall keeps its
fixed midnight `time` 18000, `sky` cycles 0/1/2 and `spell`/`spell_left` are
the weather spell counters (the C# `HubClock`; the exact client weather state
machine is not reverse-engineered, so the phase lengths are modelled). The
`0x11` potling cycle is sent to EVERY ready non-spectator Hub client; it
carries the full cycle number after `C<letter>#`, e.g. `0x01 0x11 CB#00000001`,
and every client runs the same idempotent cycle and spawns potlings with the
deterministic record id `0x70000000 | (cycle & 0x7ffff) << 9 | site << 8 | ring`.
The cycle number advances only on the 60 s boundary; joins resend the current
cycle. No `mob_frame` from a Hub client is relayed (the server owns the
creatures), so shopkeepers stay client-placed and no client can re-home them.
A `mob_hit` on a Hub potling id is dropped (potlings are invulnerable); any
other Hub `mob_hit` is relayed to the other clients. The `0x12` kill marker goes
to every Hub client. No authority hand-off logic runs for Hub realms.

Potling travel into worlds: the 2103 client never makes a mob enter a portal
on its own.  The only mob/realm transfer is the player's transit: mobs flagged
`+0x352` are drained out of the mob vector, re-inserted after arrival and
re-registered in the destination realm's track map
(`docs/builds/2103/mob-frame-schemas.md`,
`.opencode-findings/2103/potling-travel-client.md`).  The server therefore
models the carry: on a Hub -> dimension/Home join it removes one Hub potling
(`0x01 0x12 k...`) and grants it to one account of the destination realm,
at most once per account per window (profile `potlingWindowHours`, default
24 h, persisted per account; a blocked account gets only the notice `A potling
peeked through your portal but hopped back - you already had one today`).  The
arrival is the marker

```text
0x16 S <8 hex id><8 hex x><8 hex y><8 hex z>   spawn one potling
```

with the snowman steer marker's 1/64-block position.  The client handler
appends one kind-15 record through the game's own mob spawner and names it
`id`; the marker goes to every client of the destination realm, so the arrival
never depends on the realm's simulation authority.  Older portal-born potlings
of the world are killed before it (the one-per-world rule).  A Hub client may
also report a crossing explicitly with `.potling <8 hex id> <portal 0..7>`
(the server resolves the portal's rotation destination); `.potling list` and
`.potling reset <player>` are admin commands. Builds 2103, 2301 and 2801
carry the `0x16` handler. A Hub carry waits for a position reported by the
client at least 1.5 seconds after joining. Leaving cancels the carry.
The spawn is 1.5 blocks along +x from the receiver's current position.

The Hub server drops `mob_hit` frames whose id is a Hub potling id instead of
relaying them (`0x70000000` tag, ring 0..9), so a potling cannot be hurt
through the relay; every other Hub hit is still relayed to the other clients.
The `0x12` kill list still removes them because it uses the record
destructor, not the damage path.  A client-side immunity hook
(`hub_potlings.immune`) was tried and is retired: it crashed the client with
an unaligned trampoline stack because it hooked a function entry.

The official recording's `styled_chat` messages include a packed `look` for the
speaker. The local server saves a player's own reported `look` from
`channel_chat`, `outfit` or `publish_head_look` in its private state directory,
then includes it in their chat, including after reconnects and restarts. It also
relays valid live `outfit` updates and sends known outfits to newly connected
players. `get_player_head_look` returns a separately persisted explicitly
published head look, or `null` when none is known; the `look` field on
`styled_chat` was verified to render the real head portrait in the chat line
(the global globe icon is used when it is absent). It never copies an appearance from the official capture
or another account. If the client has never sent a look, the server cannot determine the
correct portrait: the local client has sometimes sent only untagged `chat` and
no appearance update. Client analysis found an internal capability latch that
selects `channel_chat` rather than untagged `chat`, but what sets the latch in a
live session is unverified. Static analysis traced the relevant record to a
codec/dispatch pipeline but has not identified a wire message or field that
sets the latch; the appearance and notice differences are hypotheses only.
Real-client rendering and what triggers the client
to send its appearance remain unverified. The control API and its explicitly
unverified senderless-chat experiment are described in `docs/server/LOCAL_API.md`.

Build 1207 client analysis identified head, channel-icon and cached/badge render
paths, but did not establish which provides a normal chat portrait. In one
transparent session, 22,805 outfit entries were received after the self ID was
known; none referred to that self ID, including 22,229 entries after the client
had sent its own outfit. This does not prove behavior for other sessions, and
does not establish that including a self outfit would repair portraits. No
appearance values were invented to test this hypothesis.

`PEBBLE_ADMIN_USERS` is a comma-separated local username allowlist. The launcher
defaults it to the two test users; change it for a different installation. Their
operator flag and `pebble` name style are independent of the gold supporter cape.
`PEBBLE_PEBBLE_STYLE_USERS` optionally gives other comma-separated local usernames
the `pebble` overhead style without granting operator permissions.
Every player can change their own game mode through `set_game_mode` or the
forwarded `/gamemode` aliases; this does not grant operator status or let them
change another player's mode. The server does not send `game_mode` on realm
join, so joining never enforces a mode on the client. A fresh session starts in
`survival` (the stock client's own default), and a player's persisted `mode` is
kept for Creative Home bookkeeping but is not applied on join. Client-side restrictions
and in-game behavior still need verification. Other admin permissions have not been comprehensively
implemented. Guest mode has no identity proof, so
do not treat its allowlist as secure. Password-protected local account mode is
documented in `docs/server/LOGIN.md`; fresh sign-in succeeded in a 2026121207 client.

Spectator (`.gamemode 2`, `/gamemode 2`, `set_game_mode 2`) is for operators
unless `privateVanish` is on; other players get `Spectator mode is not
available on this server.` (the 2026122301 client may stop sending chat in
spectator). An operator's spectator runs on a lease (`spectatorLeaseSeconds`,
300 by default, 0 for none): a notice one minute before the end, then the
mode from before the spectator; a spectator's death ends it the same way, and
a sign-in never restores spectator (znw `981afad`). On the 2026122301 client
the mode a server `game_mode` frame sets is kept only inside the Creative
Home unless the player is an operator the server has in creative or
spectator - the clientside `superflat_plain` tick grounds everyone else
(znw `c8c443b`, `2d5dbdc`).

`PEBBLE_SYNC_SIM=1` (enabled by default; `=0` disables) enables experimental,
in-memory, per-realm clock and mob frame relaying. The first joined client is
the authority; while it remains an active (non-spectator) peer it keeps
authority, and when it leaves the realm, disconnects, or becomes a spectator
the server picks a random remaining active peer as the new authority. Peer id
lists are sorted like the official server. Every authority change sends a
`clock` snapshot with the new `lead` flag to all peers, and new followers
receive one as well, so clients switch simulation and frame ingestion cleanly.
In OUR Hub there is no authority at all: `mob_roles` never names a player, a
Hub client's `clock`/`mob_frame` is ignored (the server authors the Hub clock
and owns the creatures), and a join or summon-sync ping never changes
anything. The Hub's Hall alias and its hidden `zhub` dimension share one
realm record (the realm key is the same), so they also share the one server
clock. The `0x11` potling cycle is broadcast to every ready Hub client (see
the marker section). Other realms keep the authority model: the server relays
captured clock and mob-frame shapes to peers and sends peer mob hits to the
authority, and relays the frame unchanged (notes are still omitted). A client that runs a local `/summon`/`.s` handler
sends a `ping` with nonce `0x53594e43`; the server treats it as a request to
make that sender the realm's mob authority so its newly spawned mob is included
in the next `mob_frame`.

On the 2026121602 client, the new `summon-1602` mod implements `/summon <mob>`
(through `slash-prefix`'s `.s <mob>` rewrite) and `.s <mob>` for the 27
known 1602 mob kinds (0..26), spawning the mob through `0x140cd6670` and
sending the `SUMMON_SYNC` ping. `.s item ...` still falls through to the
proxy's summon-item mirror, and the obsolete 1207 `summon-unlocker` is not
loaded.

Mob frame notes are not decoded and are
omitted. This does not sync independent server processes, persist clocks/mobs
across restarts, or implement all mob events. Death reports produce a server
chat notice; exact official death-notice semantics remain unverified. These
mechanisms have wire tests but require real-client verification and are not
authoritative against untrusted clients.

Same-realm PvP hit relay is enabled by default (`PEBBLE_PVP=0` disables it).
`player_hit` is relayed immediately as `player_hurt` to the target with
`realm`, `by`, and the validated `hit` payload (`damage`, `from`, optional
`ranged` and `effect`), with no fixed per-attacker cooldown. The last attacker
is credited with `player_slain` when the target reports `died` (both
`victim` and `by` are player-info objects `{id,name,realm}`, not raw ids),
and hits on a dead or cross-realm target are ignored until `respawned`.

**The arena rule (2026-12-28, znw_pb-server):** with `hub.pvpArena` set in the
profile (dev has it) the server relays a `player_hit` only while the
attacker and the target are both in OUR Hub with their feet inside that box -
the PvP arena the server built into its Hub (`worlds/hub/hub_arena.json`,
merged over the base map through `hub.overlayCellsFile`: a closed 31x31 box
floating over the south-west corner, x 0..30, z 97..127, floor y 64; the box
is the interior, feet y 65 to below the wall tops, `min [1,65,98]`,
`max [31,69,127]`). Everywhere else, in
every realm, the hit is dropped without an answer (`player_hit dropped (PvP
is off outside hub.pvpArena)` in the server log, once per 5 s per attacker).
Without the box the relay is the same-realm one above. The 2301 client has
no such rule: it goes by the realm KIND (Hall = `client+0xb510 == 1`) and
neither sends nor applies a hit in a Hall, so the clientside native mod
`hub_arena_pvp` (znw `mods/hub_arena_pvp`) replaces the two kind checks -
sender `0x14036b088 jne`, receiver `0x14010c087 je` - with "inside the same
box"; `arena_keep_inventory` keeps the inventory of a death inside it by the
same rule.

On 2801 a player can place a block locally in the arena without sending
`edit_blocks`. To check placement restrictions, select a building block,
right-click a reachable floor tile and check both the tile and the stack
count. An empty edit log alone cannot establish that placement was blocked.

Vehicle/boat messages use the client's exact `Vehicle`/`VehicleState` payloads
and official server shapes: `place_vehicle` (`realm`, `vehicle`) broadcasts
`vehicle_placed` (`realm`, `id`, `seq`) plus `vehicle_news`
(`realm`, `vehicles`, `gone`); `move_vehicle` (`realm`, `id`, `state`)
broadcasts `vehicle_moved` (`realm`, `id`, `by`, `state`); `ride_vehicle`
(`realm`, `id`, `on`, `state`) answers the requester with `vehicle_ride`
(`realm`, `id`, `ok`) and broadcasts updated rider state in `vehicle_news`;
and `take_vehicle` (`realm`, `request`, `id`) removes the vehicle and returns
`vehicle_taken` (`realm`, `request`, `id`, `stack`, `seq`) plus a
`vehicle_news` gone update. The local servers persist the per-realm vehicle
table (`STATE/<realm>/vehicles.json` in Python, `dbo.world_vehicles` in C#),
including cart/boat `state` payloads such as stack items and positions.
Live 1602 placement of a Minecart sends `place_vehicle` with
`vehicle.state.kind:0`, `stack:{id:315,n:1}`, `p`, `yaw` and `cell`;
`ride_vehicle` uses `on:true,state:null`; riding then emits `move_vehicle`
updates with `along`, `off_rail`, `tilt` and `v`. Rails are ordinary block
edits: placing a Rail sends `edit_blocks` with block id 45 states such as
`2896` (`data 16`) or `2881` (`data 1`). Shell Boats (items `558` Red Shell
and `559` Green Shell; the action label is `Launch Boat`) use the same
vehicle flow with `state.kind:1`, `stack:{id:558,n:1}`, `p` and `yaw` (no
`cell`); riding/moving emits `move_vehicle` with `kind:1` and `v`. The local
servers clear a vehicle's `rider` field when that player leaves the realm or
disconnects, broadcasting an updated `vehicle_news` to the remaining peers.
World vehicle entries in `vehicle_news` (and `vehicles` snapshots) carry
`held:true`. A successful dismount (`ride_vehicle` with `on:false`) gets no
`vehicle_ride` reply from the official server: it broadcasts `vehicle_news`
for the parked vehicle (rider cleared, state from the request) and then a
final `vehicle_moved` with `state:null` that releases network authority, so
the client keeps simulating the cart's momentum instead of stopping it dead.
The local servers mirror that handshake.

### Signs (build 2026121602 live verification)

Signs are realm-scoped protocol objects, not block edits or save-chunk
entries. The client requests them with `get_signs` (`realm`, `after`) and
the server answers `signs` (`realm`, `revision`, `entries`, `next`), where
each `RealmSignEntry` is `{"position":[x,y,z],"revision":r,"sign":RealmSign}`.
The live client sends `RealmSign` fields `facing`, `mount` and `elevation`
(numbers), `front` and `back` (arrays of four strings), and optionally
`front_size`/`back_size` (`small|regular|large|huge|giant`),
`front_bold`/`back_bold` (booleans) and `writers`.

A new sign is placed with `edit_sign` (`realm`, `position`, `expected`:0,
`sign` with empty lines); the server creates the entry at revision 1 and
broadcasts `sign_changed` (`realm`, `by`, `entry`). The editor's Done action
sends a second `edit_sign` with `expected` equal to the current entry
revision and the edited lines; the server bumps the entry and realm
revisions and broadcasts `sign_changed`. Breaking a sign sends `edit_sign`
with `sign:null` and the expected revision; the server removes the entry and
broadcasts `sign_changed` with `entry.sign:null` and the next revision.
A mismatched `expected` receives `sign_rejected` (`realm`, `entry`,
`reason`), e.g. `reason:"stale"` with the current entry. The client renders
signs from `signs` and applies `sign_changed` live (verified with two
clients). In the Hall the 1602 client does not send `get_signs`, so the local
servers proactively push the current `signs` snapshot on Hall join and again
after `get_chests` (after the Hall snapshot load) so existing signs populate.
The pushed entries are applied by the client (verified by finding a pushed
entry's text in a joining client's heap and text layout), but a live 1602
session in OUR Hub placed a sign locally without sending any `edit_sign`
(block edits from the same session are networked), so the client gates sign
networking for Hall-kind realms. The gate is the signs-session initializer at
`0x1415B0700` (build 2026121602): for `Realm::Hall` it leaves the realm unset
(`mov qword ptr [rsi+0x10], -1` at `0x1415B0866`) and the request state idle
(`mov dword ptr [rsi+0x30], 2` at `0x1415B086E`), so the per-tick sync
`0x1403BC120` returns immediately - no `get_signs` on join, no pending-edit
flush - and the local edit hook `0x1403BBF20` drops the edit. The `hub_signs`
clientside mod (znw_pb-server `mods/hub_signs`) patches both stores to
`realm = 1` (Hall) and state `0`, which restores the request/flush cycle in
Hall-kind realms; Home and Dimension overwrite the realm value later in the
same initializer and are unchanged. OUR Hub is a normal editable Hall: its
`edit_sign` is accepted, persisted under the `hall` key, broadcast as
`sign_changed` and replayed on the next join, while the real Hall
(`hall:real-hall`) rejects it (`sign_rejected`, `reason:"invalid"`, plus
`The real Hall is read-only.`) and persists nothing. Home/Dimension realms use
the request/sync flow.

OUR Hub also accepts `expected: 0` for an existing entry as "the client does not
track per-sign revisions": the 1602 client sends the revision it holds in its
per-realm revision map, which stays 0 for entries it has never seen a revision
for, so without this an edit or delete of a stored Hub sign is rejected as
`stale`. A non-zero `expected` is still checked against the stored revision in
the Hub, the Hub already grants sign permission to every player (this only
relaxes the lost-update guard), and Home/Dimension and the real Hall keep the
strict check.

Per-realm chest and gravestone state is persisted in
`STATE/<realm>/chests.json` (cells with slot-indexed item stacks, owner, grave
flag and box id). Chest request IDs are unsigned 32-bit values on the wire
(the 1602 client sends values above `int.MaxValue`); the local servers parse
`request` as unsigned (`ulong` in C#) for `open_chest`, `chest_part`,
`close_chest`, `open_live_chest` and `take_ground_item`/`take_ground_items`,
and echo the exact value in `chest_opened`/`ground_taken`. The server answers
`get_chests` with `grave_owned` followed by `chests`, handles `open_chest` /
`chest_part` / `close_chest` for grave creation (`chest_opened` →
`chest_prepared` → `chests_changed` → `chest_committed`), and supports
`open_live_chest`, `seed_chest`, `edit_chest`,
`shut_live_chest` and `chests_changed` for ordinary chests. Live chest
contents follow the official 1602 flow (capture
`_re/captures/session-20261220-105744.jsonl`): `open_live_chest` answers
`chest_opened` with `items: null` for a cell the server has no record of, and
the client then rolls the loot locally (the tables are client-side) and
uploads it with `seed_chest` (`:86686` null → `:86689` seed; `:89689` null →
`:89690` seed). A known cell answers its stored stacks, or `items: []` when it
is empty (a re-opened emptied chest at `:87635` gets `[]` and no seed). The
server stores `seed_chest` items verbatim (including gear fields such as
`trim`, `mat` and `origin`), marks the cell filled/open and broadcasts
`chests_changed` (`filled:true, open:true`, `:86702`); it sends no direct
reply - the official server does neither. A chest with stored contents is
never re-rolled. `chests` entries carry `filled`/`open` per cell; the official
server also lists every untouched chest block as `filled:false`, while the
local servers list only cells they have a record for. Gravestone block
edits broadcast `blocks_changed` to both players, notify the owner with
`grave_owned`, and breaking a gravestone removes its whole box and broadcasts
`chests_changed`. Gravestones are hidden from non-owners in snapshots,
`blocks_changed` and `chests`/`chests_changed` entries. Only the grave owner can
break/replace the gravestone or change its contents: a non-owner's gravestone
edit is echoed back with the base/air state, and opening another player's grave
shows empty read-only stores. On startup the server backfills missing gravestone edits
and chest cells from saved progress `graves` and `inventory.containers`. The
halfblock placement correction only applies when placing a non-zero block onto
a non-gravestone shape cell, so breaking gravestones and other shaped blocks
removes them instead of moving the break one cell up.

Chest locks (`/lock`, wire form `.lock`) are stored in the same per-cell chest
record as `lock: {"id": <player id>, "name": <name at lock time>}` and apply to
the whole multi-cell box; they are not exposed in `chests`/`chests_changed`
entries. A locked chest refuses every other player (the locker and admins are
exempt): `open_chest`/`open_live_chest` answer `chest_opened` with empty stores
plus a head-less command notice, a `seed_chest` upload is dropped with the same
notice, `edit_chest` answers `chest_edited` with
`kept:true`, and `edit_blocks` is acknowledged with the sender's exact batch
and then followed by a `blocks_changed` carrying the current cell so the
client restores it (the same ack-then-correct flow used for denied gravestone
breaks). A refusal never persists or broadcasts the refused edit. Bulk air
batches (explosions/TNT) cannot remove chest cells either.

The client keeps an edit batch pending and retries the whole batch every ~3.2 s
until a `blocks_changed` with `by` equal to its own player id echoes the exact
batch it sent (same edit count, positions and states). When the server corrects
or hides edits (halfblock placement, denied grave break, hidden gravestone), it
first sends the sender that exact echo with `by` = sender id and then, if the
viewer's final edits differ, a follow-up `blocks_changed` with the corrected
edits and a non-matching `by` (empty string). Other clients receive only the
corrected world state. Without the separate echo a corrected batch would never
confirm, and its periodic retry would overwrite later edits (broken blocks
returning).

Hallway block editing is enabled in the server code. On reload, the original
unparsed snapshot is followed by additional pages containing saved ordinary
edits. Wire tests cover persistence, but real-client replay and duplicate-cell
precedence are not yet verified. Material-bearing edits are unsupported.
A y=0 cell in a snapshot overlay resets the 1602 client (live: a Home air edit
at [243, 0, 160] dropped the connection right after the first
`block_snapshot_cells` page), so `edit_blocks` silently drops y=0 cells and logs
`dropped N y=0 cell(s)`, and non-Hall snapshots never serve stored y=0 rows.
For a sorted all-ordinary Hall snapshot (the fitted Hub Terraform map), the
server validates the raw 7-byte cells once, overlays saved edits onto the raw
bytes with binary search, and slices 1024-cell pages directly instead of
decoding, sorting and re-encoding 675k cells on every revision change; this
removes the multi-second delay when entering the Hall through a portal or
`/hub`.

### Realm peek pages (`peek_realm` / `realm_peek`)

The client previews a portal destination with `peek_realm` and pages the
reply with `after`:

```text
C>S {"type":"peek_realm","request":9,"realm":{"kind":"home","owner":"..."},"after":null,"cached":null}
S>C {"type":"realm_peek","request":9,"realm":{"kind":"home","owner":"..."},"page":{"seed":9463094174888386366,"terrain":8,"revision":1086,"unchanged":false,"edits":[{"position":[7,61,94],"state":15173},{"position":[112,55,308],"state":15179}],"next":[112,55,308]}}
C>S {"type":"peek_realm","request":9,"realm":{"kind":"home","owner":"..."},"after":[112,55,308],"cached":null}
```

- `page.seed` and `page.terrain` describe the destination world (the client
  generates Home from them); `page.revision` is the realm's edit revision.
- `edits` are the merged base+edit cells sorted by `position` (x, then y,
  then z), at most 64 per page. An entry is
  `{"position":[x,y,z],"state":n}` plus optional `material` and `w`.
- `next` is the LAST position of the page when more edits follow, otherwise
  null; the client re-sends `peek_realm` with `after` set to it (same
  `request` id). The sequence is complete when `next` is null.
- `cached` is `[seed, revision]` from the last completed sequence. When it
  matches the server's current values (and `after` is null) the official
  server answers ONE terminal page with `unchanged:true`, `edits:[]` and
  `next:null`; otherwise `unchanged:false`. Captured unchanged frame:
  `{"type":"realm_peek","request":2,"realm":{"kind":"home","owner":"..."},"page":{"seed":10090746429497901987,"terrain":8,"revision":145,"unchanged":true,"edits":[],"next":null}}`.
- A peek that cannot be served answers `realm_peek` with `page:null`
  (captured), never a plain `error` frame.
- Page key order in captures is `seed`, `terrain`, `revision`, `unchanged`,
  `edits`, `next`; JSON object order carries no meaning for the client.

### Hub dimension peek (`zhub`)

`peek_realm` for `{"kind":"dimension","key":"zhub"}` pages OUR merged Hub map
(base cells + stored edits) instead of a generated world:

- The order is nearest-first around the arrival point - the lead's `exit`
  stand when the peek request carries one, else `STATE/hall/spawn.json`
  (default the Hub spawn `(70.7053, 65.0, 64.4698)`) - ties by x/y/z. The 2103
  client does not send the exit in `peek_realm` today, so the spawn is used.
- `page.seed` is `0` (the Hub has no terrain seed) and `page.terrain` is the
  configured terrain; `page.revision` is the shared Hub edit revision.
- `edits` is a page of the ordered cells; `next` is an OPAQUE cursor
  `[offset, -1, -1]` (a real position from an older cursor is still accepted as
  "resume after this cell"). The client only echoes it.
- `cached:[0, revision]` short-circuits to one terminal `unchanged:true` page,
  exactly like a dimension.
- The page size is `hub.peekPageSize` (profile) / `PEBBLE_HUB_PEEK_PAGE`
  (environment, Python parity), default 64 - the official page size. It can be
  changed at runtime through the admin API (`GET`/`POST /v1/hub/peek_page`).
- A `peek_realm` for the Hall alias (`{"kind":"hall"}`) keeps the older bounded
  single-page preview around the arrival point.

### Hub dimension, `/edit` and `/hubportal`

The Hub map is one world record addressed by two realm references: the Hall
alias `{"kind":"hall"}` and the hidden dimension
`{"kind":"dimension","key":"zhub"}` (title `Hub`). The dimension key is NOT
`hub`: the 2103 client's realm-key normaliser folds a key of exactly `hub`
into `hall`. Both refs share the `hall` storage key (edits, signs, chests,
props, portals, ground, vehicles), one simulation authority and one revision.
The dimension is omitted from `realms` / `dimension_directory` and from the
`.realm` / `.go` / `.random` resolvers, but is joinable by name.

- `/hub` (`.hub`) joins the Hub **Hall** (`joined {"kind":"hall"}`,
  `seed:null`, `editable:false`), the same type as the official Hall, so the
  client renders its built-in Hall base under our overlay instead of generated
  terrain. No `teleported` is sent: an unsolicited bare-target teleport makes
  the 2103 client close the connection (the real Hall documented the same).
  Landing is client-side (the native `/hub` snap). Reply: `Joining the Hub`.
- `/edit` (`.edit`) is admin-only (`Hub editing is admin-only.` otherwise) and
  joins the SAME Hall-kind realm with `editable:true`; reply `Joining the Hub in
  edit mode`. A block or sign edit made there is stored once and broadcast to
  every client in BOTH refs, with each packet's `realm` field rewritten to the
  receiver's own joined shape. In a read-only Hub join edits are acknowledged
  and reverted with `by:""` plus `The Hub is read-only here; use /edit.` (the
  real Hall answers `The real Hall is read-only.`).
- `join {"kind":"hall"}` is an alias and behaves exactly like `/hub`
  (read-only): the same record, the same Hall `joined` shape. Existing portals
  keep working and show `/edit` changes.
- `join {"kind":"dimension","key":"zhub"}` (a portal that names the dimension)
  is the read-only dimension join (`seed:0`, `terrain`, `editable:false`). With
  the experimental `hub.portalEntryJoinsHall` / `PEBBLE_HUB_PORTAL_ENTRY_JOINS_HALL`
  flag (default false) the server answers it with the Hall-kind `joined`
  instead, so portal arrivals get the Hall look too; this stays unproven until
  a real client accepts a Hall `joined` in reply to a dimension join.
- `/hubportal [x y z]` (`.hubportal`, admin debug) opens a stand portal in the
  current realm whose `lead` is `{"realm":{"kind":"dimension","key":"zhub"},
  "exit":{"kind":"stand","stands":[[64,65,64]],"axis":1},"open_both":true,
  "exit_open_both":false}` - the exit stand is the Hall's Home portal stand
  (official capture `session-20261213-004531.log:9854` carries the same exit for
  a Hall portal, and line 9852 shows a dimension lead with an exit too), so the
  exit-side preview peeks OUR cells around it. Without coordinates it uses the
  cell 4 blocks ahead of the pose along its yaw, snapped to the floor
  (`forward = (-sin yaw, -cos yaw)`). The caller receives its own
  `portal_opened` + `portal_lead` and the lead is relayed to the other clients
  in the realm; the reply is `Hub portal opened at x, y, z.` (non-admins:
  `That command is admin-only.`). Arriving through a portal needs no
  `teleported`: the captures show no teleport frame after a portal `join`, the
  client places the player at the exit stand itself.



### Real Hall peek (`/hall`)

`/hall` (server dot command `.hall`) visits the real official Hall read-only.
On the wire it is deliberately indistinguishable from our Hub: `joined` carries
`realm: {"kind":"hall"}`, `seed: null`, `editable: false` (the official Hall
shape) and no `terrain` field, so the client renders its hardcoded Hall base
template. Internally the session is keyed `hall:real-hall`, separate from our
Hub's `hall`: snapshots are OVERLAY-ONLY - the configured official capture
(`PEBBLE_REAL_HALL_CELLS`, default `_re/hall_cells.txt` when present; C#
`hub.realHallCellsFile`) or an empty overlay, which is one completing page and
leaves the client's baked-in Hall - with none of our saved edits, and an empty
`signs` snapshot is pushed on join. `block_snapshot_cells` frames also carry
`realm: {"kind":"hall"}`. No `teleported` is sent for the real Hall: both an
immediate one and one after the snapshot made the 1602 client close the
connection, so spawn placement is client-side (the `slash-prefix` `/hall` arm
snaps to the Hall spawn). `edit_blocks` is acknowledged to the sender with
the exact batch and then reverted with a corrected `blocks_changed` (`by: ""`);
nothing is persisted. Replies: `Joining the real Hall` on join and
`The real Hall is read-only.` for rejected edits.

The Hub portal names `{"kind":"hall"}`. A `peek_realm` for that destination is
answered with a bounded `realm_peek` of OUR Hub (one page around the arrival
point, `next:null`, so the preview always terminates) from EVERY session,
including one inside the real Hall, and the following `join` enters OUR Hub
(the normal Hall join with our `hall` storage key, signs
included). The real Hall itself is only reachable through the explicit `.hall`
command; explicit commands (`/hub`, `.home`, `.go ...`) are not redirected, and
every peek/join still gets a terminating reply. New portals created after the
client patch name the hidden Hub dimension `zhub` instead, whose peek is the
paged nearest-first sequence described above; `/hub` joins the Hub Hall
(read-only, without a teleport).

### Hall portal rotation

The 1207 client keeps the Hall's realm portals in saved progress:
`portal_origins` binds the eight Hall door frames to dimension keys,
`book.return_doors`/`book.came` hold the matching return doors, and
`book.list` holds the destination `Dim` records (seed, recipe, title).
On 2801, `bag_open` also needs a `bag_kept` reply with `seq:0`, `rev:1`
on a fresh session, `edits:""` and `changes:[]`. The client checks the
sequence and both lengths at `0x1402481f0` before setting its ready flag
at `0x14024820e`. The field table starts at `0x14373dd20`. The server
keeps the login inventory, saves complete `bag_change` payloads separately
per player and slot, then acknowledges the sequence with the next revision.
`bag_save` for the last accepted sequence repeats the receipt. The regular
progress save remains the inventory source for the next login.

The client requests `get_progress` only during login and ignores mid-session
`progress` frames (also noted in `_re/proxy.py`). The Creative Home inventory
swap relies on that: the server stores the next session's slot plus a pending
destination. On znw build 2801, leaving Creative for the Hub requires a
fresh connection. The server requests a sign-in, with a socket reset as
fallback. The old connection keeps its Creative save slot; the new one
loads normal progress and redirects the first `join` to the pending realm.
The 2301 Hub exit retains its same-connection handover. See
[`docs/server/CREATIVE_HOME.md`](../server/CREATIVE_HOME.md). Official captures contain no
server message that rotates Hall portals; `portal_opened`/`portal_lead` are
used for player portals and new dimensions arrive through `dimension_added`.

The local server adds a time-based rotation: every
`PEBBLE_HUB_PORTAL_INTERVAL` seconds (default 600; set 0 to disable) it
generates eight fresh random dimensions (new seed/key/title and varied recipe)
stored in `STATE/hub_portals.json`, registers their seed/terrain for
`joined`/`dimension_info`, and overlays them onto every saved progress in
`get_progress` (all eight Hall doors bound, old generated records cleaned up).
On a rotation tick, clients currently in the Hall are reconnected so they
reload progress and see the new portals; clients in Home/dimensions are not
interrupted and receive the current rotation on their next login/reconnect.

### Book dimensions

A dimension opened from a signed book is `book-<16 hex>`, and the hex digits
are the u64 seed (`DimensionInfo.seed` == key suffix; the client save writes
the same number as `r-<16 hex>`). The top 24 bits are the tag `0xb3e62f`
(client checks `(id >> 40) == 0xb3e62f` at `0x14074e52b`, `0x14074fdeb`,
`0x140f34f00`, `0x141ac707c`; the client also mints seeds with the tag at
`0x14116d7f0`, `ProcessPrng` then `(r & 0xffffffffff) | 0xb3e62f0000000000`);
the low 40 bits vary. The directory
(`dimension_directory`, `realms`, `dimension_entries`, `dimension_added`) is
server-owned and is where a book dimension's title comes from;
`dimension_about` answers with the title and the book's author in `by`.
Entering is `join {realm:{kind:dimension,key:book-...}}` -> `joined` with
`seed`, `terrain`, `revision`, `editable`; a book is delivered as
`shared_book {book:{seal,destination,author,pages},reference}` (the 16-byte
`reference` next to `book` from build 2001 on) and requested by seed as
`tower_book {seed}`. `get_shared_books` is polled every few seconds and the
official server answers each poll with one `shared_book` (captured 2026-12-13,
a different book every 8 s); both servers answer from the registry
round-robin. The local server registers book dimensions it sees in uploaded
progress saves (`STATE/book_dimensions.json`), announces each new one with
`dimension_added`, titles the directory from them, answers `about_dimension`
with the author, answers `tower_book` for a known seed with a `shared_book`,
and registers a book dimension named by a `portal_lead` (the throw's binding).
A signed book's save record (`book.lost.list[]`) points at an existing
`book.list[]` dimension, and `book_destinations[book.id]` repeats that key.

**Validity rule - a shared book must be a destination the client can expect.**
A registry entry is eligible only when all of these hold; anything else is
logged and skipped, never turned into a frame:

- the key is `book-<16 hex>` and `(seed >> 40) == 0xb3e62f` (the tag above);
- the stored seed equals the key's seed (and the destination's `seed` too);
- `terrain` is a version the client knows: `1..39` (39 is the 2001+ default,
  33 the 1602 default, 8/9 and the older 2/4/5/6 are migrated through).

Registration paths (uploaded progress, portal leads naming a `book-…` realm, a
join into a book realm) apply the same tag check and drop the key otherwise.
The C# `BookDimensions.EntryDefect` and the Python
`_re/book_dimensions.py:entry_defect` implement this one rule for both servers.

**Decode rule (corrects the drop attribution, 2026-12-25) - a `shared_book`
carries its `reference`.** From build 2001 (also 2103, 2301) the client's
`ServerMessage::SharedBook` is a struct variant with two required fields,
`book` and `reference` (a 16-byte array), and its decoder fails on a missing
or unknown field; the client's connection task answers by closing the
connection within 100 ms. A frame with `book` alone therefore drops every
one of these clients, whatever the book contains - which is what the
2026-12-23 incidents were (2301: variant decoder `0x140928100`, the
16-element array decoder `0x1409768a0`, the book decoder `0x14098df60`; a lab
trace on 2026-12-25 showed the frame never reaching the message dispatch).
Both servers send `reference` = the seed as 8 big-endian bytes, then the
first 8 bytes of the seal digest (`BookDimensions.ReferenceBuild` in znw,
`with_book_reference` in `_re/server.py`); with it a real 2301 client took
five tower_book answers on one connection. Builds before 2001 were not
checked (no 1602 client on disk) and still get the book alone. The tag, seed
and terrain rules above stay as registry hygiene; they are not what keeps a
connection open.

**The tag is necessary but not sufficient - sharing is off by default.**
`get_shared_books` is answered only when the server enables it (C# profile
`sharedBooks: true`, Python `PEBBLE_SHARED_BOOKS=1`); otherwise the poll is
silently ignored. When enabled, the destination is announced with
`dimension_added` before its first `shared_book`.

Evidence: on 2026-12-23 the dev server first served `book-00000000000000aa`
(seed 170, no tag) and dropped both the real 2103 client and a test client
within 100 ms; after the tag fix it served the tagged
`book-b3e62f00000000aa` (seed = key, terrain 39) and dropped the real client
again (14:20:16 and 14:20:42). The one known-good delivery of a never-seen
destination (`book-b3e62f00000000ff`, isolated copy, 12:22) had been preceded
by `dimension_added` for it, and the client was standing in its Home, so the
client code proves neither the tag nor the announcement alone; the remaining
difference (unknown destination and/or Hall context) is not established.
Binary Ninja on the 2103 client locates the `SharedBook` model
(`{seal,destination,author,pages}`) and `DimensionInfo`
(`{key,title,seed,terrain,custom,shown}`) but not the exact drop condition.
**Resolved 2026-12-25:** the drop was the missing `reference` (Decode rule
above); sharing stays off by default because builds before 2001 were not
checked.

Guest-mirror injection (`PEBBLE_GUEST_MIRROR`, enabled by default; disable with
`PEBBLE_GUEST_MIRROR=0`) adds a Magic Mirror (item ID 500) to an empty
main-inventory slot in existing progress sent at login. This is the custom
server's stock-client `/tpa` workaround: the 1207 client accepts either the
internal `PBFRTV` capability flag or a Magic Mirror item in inventory, and
`welcome.mirror` does not set that flag. The item path still lets a stock
client run `/tpa <online player>`; it does not enable the friends-list search
branch. Injection does not apply to a first login with empty progress, skips
players who already have a mirror or have no empty slot, and does not edit the
stored file directly, though the client can later save the changed inventory.
If a client forwards `/home` as a chat command,
the server sends a join to that player's own home; that fallback has wire tests
but has not been verified in-game. The client can instead intercept `/home`
itself before sending anything, including when its mirror check fails. The
Hall's built-in home portal is handled server-side by the player's feet
position, never by a peek alone: the client peeks Home whenever it merely looks
at the portal, and that peek is answered with the ordinary `realm_peek`
preview (no `home_portal_opened`, no join). The Home portal is the stand block
at `(64,65,64)` (the `portal_lead` exit shape is `{"kind":"stand",
"stands":[[64,65,64]],"axis":1}`; the separate stand at `(67,64,64)` is not
Home). When the feet enter that block volume (`x` 64..65, `y` 65..66, `z`
64..65; observed client entry joins at about `(64.5,65.5,64.5)`) the server
sends `home_portal_opened` and joins Home. Adjacent and diagonal blocks, and
the portal exit you arrive on when returning to the Hall, do not trigger; the
trigger re-arms after leaving the volume. A `mirror_glow` with `charge:255`
while not already in the player's own Home also joins Home. The volume is
   configurable (`PEBBLE_HOME_PORTAL_MIN`/`PEBBLE_HOME_PORTAL_MAX`, C#
   `hub.homePortal`).

   For Home previews, send the same `home_size` in `realm_peek.page` as in
   `joined`, including on cached pages. Build 2801 can enter the preview
   world. With the size missing, a streamed Home landing at x/z
   `(1249.5,1186.5)` wrapped to `(97.5,34.5)` after entry (both coordinates
   modulo 384). Sending `streamed` on the preview prevented the wrap.

   Build 2801 can keep sending departure positions after `joined` in
   both directions. During the first 1.5 seconds the server ignores
   positions within four blocks per axis of departure until a destination
   pose arrives. A known landing takes precedence. A retry of the Hall's
   own Home preview request after crossing still receives `realm_peek`
   without a second `home_portal_opened`. The next Hall visit clears the
   request ID. Five live server round trips with simulated 2801 messages
   on 2027-01-01 each produced one open and one join per destination,
   including a two-second preview retry and a return onto the exit block.

   Where the player lands on that join (2026-12-30, a 2301 client): the client
   decides. `home_portal_opened` is only a trigger (its dispatcher arm drops the
   frame when the portal state is already 2 or the request is not the client's
   peek id), `joined` makes the in-game controller switch the realm, and the
   realm-entry placement (`0x1403150c7..0x14031516c` of `0x140314300`) copies
   the realm's default spawn into the client. A `teleported` frame with a
   coordinate array is never applied, and `teleport_landing` lands at a bed
   claim, the remembered slot or the default - never at a place of the
   server's choosing. The server therefore names the place before the
   `joined`: the pose-snap marker (an `error` message, `\u0001\u001f` and five
   hex `f32` words) with a sixth flag word whose bit 1 is set and whose bits
   8..15 are the client realm kind (`GameServer.EntryLandingMarker`), performed
   by the znw native mod `entry_landing` through the client's own placement:
   the own Home's remembered place, an owned dimension's, the Creative Home's
   centre - nothing for any other realm. pebble-re
    `.opencode-findings/home-portal-arrival-client/findings.md`.

    Such a landing also faces the way `/hub` and `/spawn` do: the client's own
    entry facing is pi (stored right after the placement, `0x1403151FC`), and the
    mod's second hook `entry_landing.facing` replaces it with +pi/2 for a latched
    landing only (2026-12-30; pebble-re
    `.opencode-findings/entry-landing-facing.md`).

A `mirror_glow` charge is also relayed to the other players in the same realm as
`{"type":"mirror_glow","realm":…,"feet":…,"charge":…}` (the captured official
S>C shape adds the sender's realm and feet position), and the latest charge is
kept on the session. Charges outside `0..255` are ignored.

Build 2026121207 limits which items can be requested from live creative inventory
inside the client, before it sends a packet; this is separate from the `/test`
owner check. Requests that do reach the server use `creative_stack` with numeric
`item` and `count` fields. The local server explicitly rejects them until a
verified item-grant mechanism is implemented; it does not claim to grant items.
The `/test` owner flag is a separate client state: no username- or GUID-based
check has been verified. In the 2301 client the owner byte has one writer, the
dispatch for a pong tagged `PBTEST\0\x04` (`0x5042544553540004`), i.e. nonce+1
of the sign-in `PBTEST\0\x03` ping; the official server echoes `PBTEST\0\x03`
for ordinary accounts. With their TestRealm flag on (`PEBBLE_MOD_TEST_REALM=1`
in Python) the local servers answer that ping with nonce+1 (unproven live).
Other features may have their own independent permissions.

By default the independent local server does not implement private test realms.
It responds to a `switch_test_realm` page batch with `test_realm_rejected` and
does not interpret or persist the supplied snapshot. With
`PEBBLE_MOD_TEST_REALM=1` it accepts a well-formed batch and answers
`test_realm_changing` after the last page, leaving the scenario to the client.
It redacts these page payloads from its log. This rejection has only been tested
with synthetic wire clients, not in-game. In static analysis of build 1207, the
`test_realm_changing` message dispatch enters a separate pending-transition
handler; it is not a directly identified grant of the owner flag. Its complete
wire shape and successful transition/return behavior remain unverified.

### Real-server proxy

Run `python _re/proxy.py`, then launch the game with
`PEBBLE_SERVER=127.0.0.1:28443`. By default the proxy injects operator and game
mode messages, intercepts `/creative` and other game-mode commands, and rewrites
`joined.editable` to true. The forced mode is shared by all connections using
that proxy process.
This changes client-side behavior; it does not grant upstream write permission.
Set `PEBBLE_PROXY_TRANSPARENT=1` to disable all rewriting for faithful recording.
Set `PEBBLE_PROXY_OPERATOR=0` to disable only operator injection while retaining
the creative-mode and editable-realm rewrites. Proxy flags require a restart.
`PEBBLE_PROXY_SUPPORTER=1` injects gold name/cape presentation for the current
client only; it does not grant supporter entitlements. `PEBBLE_PROXY_PORT` selects
the listener port, allowing a separate transparent recorder. Client-side creative
and operator injection can conflict with official progress validation; server
acknowledgments should be checked and private progress backed up when rejected.
In one separate build-1205 experiment, a copied executable with its client-side
`/test` owner gate bypassed sent chunked `switch_test_realm` requests through
the version shim and this proxy. The official server returned
`test_realm_rejected` with its owner-only reason. Injecting `operator` therefore
did not confer server ownership in that test. Both accepted and rejected
progress saves, and rejected block edits, were observed in that same session;
a separate local profile does **not** isolate an upstream account or world.
Do not use valuable inventory or builds to test these rewrites.
The proxy and local emulator both use port 28443 by default and cannot run on
that port simultaneously. Proxy capture logs can contain credentials and must
remain private.

`_re/start_proxy_client.ps1` launches the newest installed build with the proxy
address, official website, and `PEBBLE_GPU=dx12`. If an update replaces the game
process, check its socket: the new process may bypass the proxy.

For an isolated legacy-client experiment, `_re/legacy_web_bridge.py` listens on
loopback port 28087. It blocks `/api/latest` instead of fabricating an update
manifest, and forwards selected account and telemetry API requests to the official
website over HTTPS without recording their contents. Set `PEBBLE_WEB_URL` to
`http://127.0.0.1:28087`, point `PEBBLE_SERVER` at the game proxy, and use a
separate `PEBBLE_SAVES` directory. Full client isolation, official login through
the bridge, and old-build server compatibility remain unverified. Passwords
entered in that client pass through the loopback bridge; do not expose it to a
network or use it as a general-purpose website proxy.

An optional `_re/legacy_version_proxy.py` loopback shim can sit in front of the
existing game proxy. For example:

```powershell
python _re/legacy_version_proxy.py --port 28447 --upstream-port 28443 --from-build 2026121205 --to-build 2026121207
```

It rewrites only the matching first `hello` build field; all later bytes pass
through unchanged. The downstream proxy's private capture therefore records the
rewritten hello. In one test the official server returned `welcome` and exchanged
gameplay traffic with build 1205 through this shim. This is not protocol
translation: full gameplay and persistent progress remain unverified, and playing
an older build may risk progress or encounter incompatible data. The existing
proxy's creative and editable rewrites still apply unless separately disabled.

The local emulator accepts any `hello` without validating a web-API token on the
socket. `_re/local_auth.py` is an experimental loopback-only guest endpoint;
it accepts any valid username and does not verify passwords. Static analysis of
the current client identifies the login response as `username` and `ticket`
(`pb_` plus 64 hex digits). A real build-2026121206 client signed in with a
synthetic account and joined the local server using this response. The endpoint
does not authenticate users; never use an official password for guest login.

`_re/start_local.ps1 -NoGame` starts the emulator on port 28444 and guest endpoint
on 28081 without disturbing the real proxy. The launcher sets both `PEBBLE_SERVER`
and `PEBBLE_WEB_URL` when starting the client. It also sets `PEBBLE_SAVES` to a
separate directory: current-binary static analysis identifies this as the override
for the account/save root. A build-2026121206 client wrote its settings, install ID,
and account file under that test directory. Other possible writes and newer builds
remain unverified; starting the client still requires `-AllowSharedProfile` as a
precaution. The launcher backs up real account files first. Separate server
instances use the same default state directory unless `PEBBLE_STATE_DIR` is set;
within an instance, guest names have separate progress files.
The local server redacts login and reconnect tokens in new logs; logs may still
contain private game data and older logs may contain credentials.

## Profile reset (`reset_profile` / `profile_reset`)

Captured from the official server in `_re/captures/session-20261220-105744.log`
(reset triggered 2026-12-20 11:37:11, recorded in
`.opencode-findings/official-reset-capture.md`).

Client request - the whole message, with the literal confirmation string:
```json
{"type":"reset_profile","confirmation":"RESET"}
```
Server answer, then the server closes the TCP connection (no kick/error frame):
```json
{"type":"profile_reset"}
```
The `reconnect` token stays valid: the client reconnects on its own with the
same token and the account is unchanged (id, name, website login, admin flag).
What the reset wipes is the GAME profile (the client text is "Inventory and
progress will be erased. Your website login stays."): saved progress pages,
player json, the Home seed, and the Home realm's world data (edits, spawn,
signs, chests, vehicles, graves/props/beds, WorldEdit clipboard and any other
per-realm store keyed by the Home realm). Dimension realms were not deleted in
the capture (`realms` still listed all 64 dimensions right after the reset).

After the reconnect the official server behaved like a brand-new account:
- `welcome` carried a fresh `home_seed` (`1325228720081846084` ->
  `13527733193422425847`) and `home_terrain: 33`;
- `get_progress` was answered with `{"type":"progress","index":0,"total":0,"data":""}`;
- `join home` -> `{"type":"joined", ..., "seed":<new home seed>,
  "terrain":33, "revision":0, "editable":true}` and an empty
  `block_snapshot_cells` at revision 0;
- the next `save_progress` was a 5-page fresh profile instead of the old 31.

`profile_reset_rejected` exists in the client's server-message enum (a
one-element struct variant), but its exact shape was never captured, so the
local servers only log and ignore a `reset_profile` whose confirmation is not
exactly `RESET`; they never send a guessed rejection frame and never close the
connection on an invalid request.

Local implementations: `_re/server.py` (`reset_profile`) and
`znw_pb-server` (`GameServer.HandleResetProfile` / `SqlStateStore.ResetProfile`).
A valid reset wipes the listed stores, generates a fresh Home seed with the
first-login generator and lets the next login create the Home world with the
current default terrain (`33`), while keeping the account, its look, dimension
realms and every other player's data.

## MITM proxy

`_re/proxy.py` listens on `127.0.0.1:28443`, opens TLS to
`pebbleworlds.com:28443`, and logs every length-prefixed JSON frame both ways.

```
python _re/proxy.py
$env:PEBBLE_SERVER = "127.0.0.1:28443"
Pebble.exe
```

`_re/fake.py` is the same framing without an upstream, for replaying canned
replies. `_re/plain.py` just dumps the first bytes of a connection.


## Message catalog

Recovered verbatim from the serde tag table at `0x14212c098` (client) and the
following block (server). These are **flattened name runs**, not lists of message
types or proof of direction: fields and variants are mixed together. In captured
traffic, for example, `friends` and `roster` occur server → client, and
`living_mobs` uses the field `lives`, not `live`. See the
[external protocol audit](EXTERNAL_PROTOCOL_AUDIT.md) for evidence and limits.
`type` + first variants:

The 1602 `.rdata` still contains this protocol vocabulary (around file offset
`0x237c400`), including `pose`, `pose_motion`, `motion`, `poses`,
`poses_moving`, `ground_items`, `get_ground_items`, `take_ground_item`,
`release_ground_items`, `mob_frame`, `living_mobs`, `mob_roles`, `clock`
and `shots`. The 1602 enums were re-enumerated: the client message serializer
at `0x140622440..0x140627D89` has 139 variants and the `ServerMessage`
variant tag table at `0x14237F8B8` (file offset `0x237E0B8`) has 158 entries.
The 1207 flattened runs below are kept as the historical decode; the 1602
rescan is in "Build 2026121602 enum rescan" below.

Client:
```
hello version invite reconnect build join list_realms publish_painting painting
get_paintings open_book book title pages get_shared_books send_bottle letter
find_bottle receive_bottle seal get_auction auction_order order auction_claimed
receipts claim_player_head use_player_head publish_head_look get_player_head_look
owner get_player_heads after place_player_head take_player_head peek_realm cached
get_blocks get_block_snapshot edit_blocks edits block_flush_page complete get_signs
edit_sign expected sign get_chests open_chest cells chest_part store close_chest
changed open_live_chest seed_chest edit_chest game edit slot item shut_live_chest
get_furnaces edit_furnace record gave got finish get_bed_claims set_bed_claim site
get_progress save_progress index total data switch_test_realm reset_profile
confirmation chat text direct_chat player channel_chat global friends died cause
respawned roster leaderboard about_dimension key traits milestone stage
milestone_detail detail client_info install platform vitals dead night placed
leaving why friend_invite friend_accept friend_remove teleport_request
teleport_accept pose pose_motion motion outfit watch_realms realms voice_listen
enabled voice environment packet blast radius wearing cape ping nonce set_operator
op op_teleport set_game_mode mode moderate action seconds spy portal_stroke stroke
portal_opened portal fresh portal_closed portal_lead lead mob_snapshot full mobs
gone mob_hit hit mob_notes notes player_hit target shots mob_frame frame folk_buy
buy mob_bottle bottle clock set_clock get_ground_items drop_ground_item break_loot
cell state living_mobs live mob_fell mob pburnt killer mine_ground_item
throw_ground_item settle_ground_item take_ground_item lost release_ground_items ids
get_hung_pictures edit_hung_picture hung get_realm_props edit_realm_prop prop clear
get_vehicles place_vehicle vehicle ride_vehicle on move_vehicle take_vehicle dungeon
msg shop_ask act bound_return block_damage at amount block_motion pebble_shower
lookup_dimensions names
```

Server:
```
welcome joined painting_shared painting_rejected recent_paintings
dimension_directory book_opened book_rejected shared_book bottle_sent
bottle_returned shore_bottle auction_board auction_declined player_head_loot
player_head_look player_heads player_head_placed player_head_taken
placed_player_head player_head_edit_rejected home_portal_opened
home_portal_rejected preview_clock realm_peek blocks block_snapshot_page
block_snapshot_cells blocks_changed block_flush_update_page blocks_rejected
blocks_flushed block_flush_rejected signs sign_changed sign_rejected chests
chests_changed chest_opened chest_refused chest_prepared chest_committed
chest_slots furnaces furnace_changed furnace_edited chest_edited bed_claims
progress progress_saved progress_rejected test_realm_changing
test_realm_rejected profile_reset profile_reset_rejected friends_page
dimension_about supporter_chat styled_chat name_styles join_leave
supporter_direct_chat supporter_reward shop_grants shop_state tier_cape
death_notice friend_added friend_removed teleported poses poses_moving outfits
watched_poses blast_wave pong error update_required operator operator_changed
moderated game_mode mob_roles player_hurt player_slain dungeon_prize ground_items
ground_news ground_dropped ground_taken hung_pictures hung_picture_changed
hung_picture_rejected realm_props realm_prop_changed vehicles vehicle_news
vehicle_placed vehicle_ride vehicle_moved vehicle_taken bound_returned
pebble_showered dimension_entries dimension_added grave_owned grave_returns
```

### Build 2026121602 enum rescan

Client variants (139, serializer order):
```
hello send_bottle publish_head_look get_shared_books open_chest get_player_head_look
channel_chat chest_part join died set_bed_claim seed_chest about_dimension
place_player_head edit_furnace edit_chest friend_remove milestone_detail magic_lock
moderate switch_test_realm mob_hit couple_carts block_flush_page close_chest
get_signs teleport_arrived leaderboard friend_decline mob_bottle op_teleport
open_live_chest portal_opened wearing vitals realm_fire clock teleport_ready
throw_ground_item set_clock publish_painting find_bottle take_shelf_item
teleport_accept mob_snapshot place_vehicle get_ground_items portal_stroke get_blocks
blast receive_bottle respawned take_vehicle get_player_heads roster spy bound_return
shots auction_order voice_listen pose_motion move_vehicle shop_ask portal_ground_item
throw_ground_coins block_motion get_vehicles claim_player_head outfit block_damage
reclaim_gear pebble_shower lookup_dimensions share_protection lay_track break_loot
edit_realm_prop get_protection player_hit client_info get_hung_pictures watch_realms
mirror_glow pose view_player release_ground_items ride_vehicle recall_item
get_realm_props dungeon place_gold_bag living_mobs drop_ground_item portal_lead
auction_claimed get_auction direct_chat take_ground_item chat edit_blocks
take_player_head edit_sign peek_realm mob_frame edit_hung_picture wearing_gear
mob_notes voice take_ground_items mine_ground_item mob_fell get_block_snapshot
folk_buy settle_ground_item set_operator get_chests list_realms friend_accept ping
use_player_head set_game_mode portal_closed friend_invite reset_profile leaving
shut_live_chest creative_stack get_furnaces milestone drive_cart teleport_request
get_bed_claims cage_exit get_paintings get_progress save_progress lay_field open_book
balloon_intent
```

New client variants not present in the 1207 flattened client or server catalog
(24), with fields from the 1602 serializer:

| variant | fields |
|---|---|
| `magic_lock` | realm, target, kind, house |
| `couple_carts` | realm, request, ends, rope, release |
| `teleport_arrived` | ticket |
| `friend_decline` | player |
| `realm_fire` | realm, cell, effect |
| `teleport_ready` | player |
| `take_shelf_item` | realm, take |
| `portal_ground_item` | realm, id, maker, portal, reverse |
| `throw_ground_coins` | realm, coins |
| `reclaim_gear` | receipt, unit, expected |
| `share_protection` | realm, target, kind, change |
| `lay_track` | realm, at, state, clear |
| `get_protection` | (no fields) |
| `mirror_glow` | charge |
| `view_player` | target |
| `recall_item` | receipt, unit |
| `place_gold_bag` | realm, position, token, filled |
| `wearing_gear` | cape, token |
| `take_ground_items` | realm, claims |
| `creative_stack` | item, count |
| `drive_cart` | realm, cart, push |
| `cage_exit` | realm, cell, offer, side |
| `lay_field` | realm, at, state, run, shaft |
| `balloon_intent` | realm, status |

Server variants (158, tag-table order):
```
protection_locks protection_refused protection_corrections welcome joined realms
painting_shared painting_rejected recent_paintings dimension_directory book_opened
book_rejected shared_book bottle_sent bottle_returned shore_bottle auction_board
auction_declined player_head_loot player_head_look player_heads player_head_placed
player_head_taken placed_player_head player_head_edit_rejected home_portal_opened
home_portal_rejected realm_fire preview_clock realm_peek blocks block_snapshot_page
block_snapshot_cells blocks_changed build_carry lab_carry check_cage cage_release
balloon_flight carry_actor machine_power block_flush_update_page blocks_rejected
blocks_flushed block_flush_rejected signs sign_changed sign_rejected chests
chests_changed chest_opened chest_refused chest_prepared chest_committed chest_slots
furnaces furnace_changed furnace_edited chest_edited bed_claims progress
inventory_corrected progress_saved progress_rejected test_realm_changing
test_realm_rejected profile_reset profile_reset_rejected roster friends friends_page
leaderboard dimension_about chat supporter_chat styled_chat name_styles join_leave
supporter_direct_chat supporter_reward shop_grants player_card shop_state gold_bag
gear_versions gear_claim recalled_item tier_cape wearing direct_chat death_notice
friend_invite friend_added friend_removed prepare_teleport teleport_request
teleported teleport_landing poses poses_moving outfits watched_poses voice
blast_wave pong error update_required operator operator_changed moderated game_mode
dimension_outline portal_stroke portal_opened portal_closed portal_lead mob_roles
mob_snapshot mob_hit mob_notes player_hurt combatants hit_refused player_slain shots
mob_frame folk_buy mob_bottle dungeon dungeon_prize clock ground_items
ground_preview ground_news ground_dropped ground_taken hung_pictures
hung_picture_changed hung_picture_rejected realm_props realm_prop_changed vehicles
vehicle_news carts_coupled vehicle_placed vehicle_ride vehicle_moved vehicle_taken
mirror_glow bound_returned block_damage block_motion block_motions_in_flight
pebble_showered dimension_entries dimension_added grave_owned grave_returns
```

New server tags not present in the 1207 flattened client or server catalog (26):
`protection_locks`, `protection_refused`, `protection_corrections`,
`realm_fire`, `build_carry`, `lab_carry`, `check_cage`, `cage_release`,
`balloon_flight`, `carry_actor`, `machine_power`, `inventory_corrected`,
`player_card`, `gold_bag`, `gear_versions`, `gear_claim`, `recalled_item`,
`prepare_teleport`, `teleport_landing`, `dimension_outline`, `combatants`,
`hit_refused`, `ground_preview`, `carts_coupled`, `mirror_glow`,
`block_motions_in_flight`. 27 server tags reuse strings that also occur in
the client pool (including the new names `realm_fire`/`mirror_glow`;
`realms`, `chat`, `roster`, `friends`, `leaderboard`,
`wearing`, `direct_chat`, `friend_invite`, `teleport_request`, `voice`,
`portal_stroke`, `portal_opened`, `portal_closed`, `portal_lead`,
`mob_snapshot`, `mob_hit`, `mob_notes`, `shots`, `mob_frame`, `folk_buy`,
`mob_bottle`, `dungeon`, `clock`, `block_damage`, `block_motion`,
`realm_fire`, `mirror_glow`); the remaining 131 tags are in the server string
run at `0x14237F1E0..0x14237F8B3`.

Local-server handling: of the 24 new client variants, `mirror_glow` is
handled as the Home teleport described above, while `creative_stack`,
`portal_ground_item`, `throw_ground_coins` and `take_ground_items` are
explicitly recognized (logged and ignored, except the implemented
`take_ground_items` claim flow). The other 19
(`magic_lock`, `couple_carts`, `teleport_arrived`, `friend_decline`,
`realm_fire`, `teleport_ready`, `take_shelf_item`, `reclaim_gear`,
`share_protection`, `lay_track`, `get_protection`, `view_player`,
`recall_item`, `place_gold_bag`, `wearing_gear`, `drive_cart`, `cage_exit`,
`lay_field`, `balloon_intent`) have no handler yet; their semantics are not
established.

`watch_realms` replaces the session's watched-realm list (up to 64 realm refs)
and streams `watched_poses` snapshots (`realm`, `players`, `motions`) for those
realms, refreshed on every pose update; an empty list unsubscribes. This matches
the captured official reaction. `take_player_head` validates
`realm`/`request`/`position` and answers `player_head_edit_rejected` with the
same realm and request: the Hall rejection uses the captured official reason,
while other realms report that no head is placed there because the local server
stores no player heads.

### Realm props and placed player heads

Realm props (furnaces, item stands, bags, ...) and player heads are stored per
realm by both local servers (one row per cell in the C# server's SQL tables,
`STATE/<realm>/props.json` and `STATE/<realm>/heads.json` in the Python server).
Captured official shapes:

- `edit_realm_prop` C>S `{realm, position, expected, prop, clear}`. The server
  answers the editor and relays to the other players in the realm with
  `realm_prop_changed` S>C `{realm, by, position, prop, clear}`; the editor
  receives its own change (`session-20261220-105744.log:10:59:29`, `by` = the
  editor's id). `get_realm_props` C>S `{realm, after}` answers
  `realm_props` S>C `{realm, entries: [{position, prop}], next}` (entries were
  only ever captured empty or as `{position, prop}`).
- `get_player_heads` C>S `{realm, after}` answers `player_heads` S>C
  `{realm, heads, next}`. `place_player_head` C>S
  `{realm, request, position, yaw, height, seal}` is answered with
  `player_head_edit_rejected` S>C `{realm, request, reason}` when it is
  refused: the captured Hall reason is "Join an editable world before placing
  or taking a player head." and an invalid Home placement gets "Invalid player
  head placement." (`session-20261213-161341.log:17:37`).

The client retries a request-id frame until a reply arrives: the same
`place_player_head` request id was re-sent every ~2 s for minutes against a
server that stayed silent (`znw_pb-server` dev log, request 2286527319).
Multiple request ids can be in flight at once (`peek_realm` paging reuses one
id per logical operation while other ids are still active), so this is a
pending map, not a single request slot; but a placement that never completes
keeps its interaction pending, so answering it matters for later interactions
such as portal use.

The success frames (`player_head_placed`, `placed_player_head`,
`player_head_taken`) and a non-empty `heads` entry were never captured. The
shapes used by both local servers are inferred from the placement fields and the
binary's serde struct names (`PlayerHead` = 4 fields, `RealmHead` = 5):
a `heads` entry is `{position, owner, yaw, height, seal}` and the
acknowledgement echoes `{realm, request, position, owner, yaw, height, seal,
head}`. Treat them as unverified until a real client confirms.

`milestone`, `milestone_detail` and `vitals` are one-way notifications: all
captured examples are C>S only (`{"type":"milestone","stage":"got_control"}`,
`{"type":"vitals","dead":false,"night":false,"placed":0}`,
`{"type":"milestone_detail","stage":"first_death","detail":"void"}`) with no
server reply of those names anywhere in the 105 official session captures.

## Build 2001 (2026122001)

Re-derived against `Pebble.exe` build 2026122001 (54,460,928 bytes, SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`). 1602 keeps
working exactly as before; the differences are additive.

### Build number

`hello` is unchanged: `{"type":"hello","version":4,"name":...,"invite":...,
"reconnect":...,"build":2026122001}`. Both servers accept it like any other
build (there is no build gate: neither server sends `update_required`), record
the build per session, and never echo it back - `welcome` carries no build
field. A server may use the recorded build to decide what a client can
generate (see "World version").

### Pre-login `ping`

2001 opens the connection and sends `ping` **before** `hello` (live-observed
against the dev server). A server that answers `{"type":"error","message":
"Log in first."}` and closes makes the client retry every ~5 s for minutes
before it finally signs in. The ~5 s retry is the server-list probe: the
client repeats it while the `Servers` screen is shown and expects the
`ServerStatus` record as the answer (`SERVER_LIST.md` section 3). Both
servers answer a pre-login `ping` with nonce `PBSTATS\x01` - the stats
probe - with `{"players_7d":N,"dimensions":N,"blocks_mined":N}` and close,
as the real server does, and any other pre-login `ping` with the normal
`pong` (`nonce + 1` only for odd `PB`-prefixed record nonces, else the nonce
echoed), keeping the connection open. Any other frame before `hello` still
gets "Log in first.".

### New client tags

179 serialized `ClientMessage` arms in 2001 (1602: 139); 40 are new. The full
arm list and discriminants are in the build-2001 analysis pack
(`.opencode-findings/2001/protocol-formats-saves.md`). Exact serialized field
lists (re-derived from each arm's serializer calls: field literal + length):

| tag | fields |
|---|---|
| `operator` | `key` |
| `get_market` | `gallery` |
| `pantry_stock` | `realm, request, cells` |
| `fair_clay` | `realm, at, item, revision` |
| `put_work` | `local, index, total, data` |
| `fetch_work`, `open_work`, `send_work`, `publish_work`, `fetch_painting`, `fetch_book`, `fetch_letter` | `work` |
| `create_traveler`, `get_homes`, `make_home` | (none) |
| `tower_book` | `seed` |
| `reset_profile_scoped` | `confirmation, checkpoint` |
| `switch_home` | `world` |
| `mailbox` | `view` |
| `op_teleport_player` | `player, to` |
| `op_give` | `player, item, count` |
| `op_new_dimension` | `set` |
| `op_samples` | `request, stacks` |
| `op_heal`, `op_clear`, `op_where`, `op_inv` | `player` |
| `op_summon` | `kind, count, at` |
| `op_inv_set` | `player, slot, before, after` |
| `op_inv_show` | `operator, slots` |
| `player_lead` | `target, following` |
| `portal_shot` | `realm, maker, portal, reverse, entity, hostile, shot` |
| `fish_cast` | `realm, at, habitat, bait, request` |
| `fish_hook` | `ticket` |
| `fish_reel` | `ticket, trace` |
| `take_built_picture` | `realm, position, item, projectile` |
| `edit_built_prop` | `realm, position, built, prop` |
| `break_realm_prop` | `realm, broken` |
| `hitch_creature` | `realm, id, post` |
| `dungeon_floor` | `realm, id, token, fan` |

Our handling:

| tag | decision | reply |
|---|---|---|
| `get_homes` | implemented | `homes` `{list: <List>}` (see below) |
| `put_work` | implemented | `work_ready` `{local, work, hash}` (see above) |
| `switch_home`, `make_home` | logged, no reply yet | none |

`block_motion` and `leaving` are also sent by the live 2001 client although
they are not in the 40-type static list; they are logged the same way. The
server log now prints `2001 <decision>: <tag> <json>` for each of these frames
(`notify` = pure notification, `request` = a request whose exact 2001 reply
shape is not established yet, `persisted` = a notification that changes world
state we already store) instead of the generic `(unhandled ...)` line. A
request is never answered with a guessed frame: a malformed reply can be fatal
to the client, while an unanswered one is merely retried. The full list lives
in `NEW_2001_MESSAGES` (`_re/server.py`, `GameServer.Handle.cs`).

#### `homes`

`list` is **not an array**. The 2001 client deserializes it as a serde struct
named `List` with five required fields; an empty array is rejected with
`invalid length 0, expected struct List with 5 elements` and the client drops
the connection (it then reconnects a few times and shows "Lost connection to
the server"). The shapes, from the 2001 binary (image base `0x140000000`):

```
ServerMessage::Homes { list: List }
List  { active: u32, worlds: [Entry], slots: u32, used: u32, test: bool }
Entry { world: u32, kind: Kind, locked: bool }
Kind  = "first" | "old" | "extra"        (externally tagged unit enum)
```

Evidence: the serde metadata `liststruct variant ServerMessage::Homes with 1
element` (`0x142782988`) is the only field of `Homes`; its `List`
deserializer is `sub_141045FB0` (its only caller is the Homes arm
`sub_141084260`), which matches the field names `active`/`worlds`/`slots`/
`used`/`test` (`0x14277F7B8`-`0x14277F7D8`) and reports `struct List with 5
elements`; `worlds` deserializes a `Vec` of `Entry` (`sub_1407A5750`), whose
field matcher (`sub_1411B9BF0`) compares `world` (a u32 via
`sub_141041F10`), `kind` (`sub_141045760`, variants `first`/`old`/`extra` at
`0x14277F828`) and `locked` (a bool); the homes menu
(`src_multiplayer_homes_menu_rs_389`, `0x14045B440`) compares `active` with an
entry's `world` to label a row "Active", offers "Create" while
`used < slots`, and shows "No free slots" otherwise.

Both servers answer one Home per player:

```json
{"type":"homes","list":{"active":1,"worlds":[{"world":1,"kind":"first","locked":false}],"slots":1,"used":1,"test":false}}
```

`world` is the opaque u32 token the client echoes back in
`switch_home {world}`; `active` is the token of the active Home. `switch_home`
and `make_home` are still only logged: the `home_rejected` field shape is not
re-derived, so no reply is sent rather than a guessed one.

### New server tags

The 2001 `ServerMessage` enum has 190 variants (1602: 158), a pure insertion -
no tag was removed, renamed or reordered. 32 are new: `market_board`,
`fair_workers`, `deck_impact`, `blocks_refused`, `pantry_stock`,
`painting_available`, `book_available`, `letter_available`, `traveler_created`,
`work_ready`, `work_content`, `work_unavailable`, `personal_saved`, `homes`,
`home_rejected`, `mailbox`, `op_given`, `op_dimension_ready`,
`op_samples_ready`, `op_healed`, `op_cleared`, `op_done`, `op_summoned`,
`op_where`, `op_inv_ask`, `op_inv_view`, `op_inv_slot`, `player_lead`,
`dungeon_volley`, `fishing_line`, `fishing_bite`, `sleepers`. A tag's 2001
index is its 1602 index plus the insertions before it; servers that key on tag
names (both of ours) are unaffected.

### `request` echo

The first arm scan suggested `request` left the 2001 client name pool, but a
re-derivation of the serializer calls shows it is still serialized: arms 20
(`place_player_head`), 22 (`peek_realm`), 30 (`open_chest`), 34
(`pantry_stock`), 109 (`op_samples`) and 139 (`fish_cast`) all emit a
`request` field (the literal is merged with a shared record, which is why the
pool scan missed it). The servers keep echoing `request` exactly as before.

### Block edits carry `o`

2001 `edit_blocks` entries add `"o"`: `{"position":[...],"state":<u16>,
"o":<u16>}` - the client's previous state for that cell (optimistic
concurrency token). 1602 entries have no `o`, so it is optional; malformed
values are ignored. Both servers accept it and log how many edits carried a
stale `o` (the stored state differed); they do not refuse on a mismatch yet,
because the exact `blocks_refused` shape and the client's reaction to it are
not re-derived.

What the 2001 codecs say about the block-edit family (serde metadata,
element counts; 1602 in brackets):

| server variant | 2001 | 1602 | note |
|---|---|---|---|
| `blocks_changed` | 4 | 4 | unchanged - our ack has the same fields |
| `blocks_rejected` | 2 | 2 | unchanged |
| `blocks_flushed` | 3 | 3 | unchanged |
| `block_flush_rejected` | 3 | 3 | unchanged |
| `blocks_refused` | 3 | - | new |
| `block_snapshot_cells` | 5 | 4 | new field next to `cells`, `pairs` in the pool |

Live observation and evidence: after the client left Home for the Hall, it
kept sending Home `edit_blocks` for a few frames and the dev server answered
"Could not save block edits" (`realm not editable`); and a two-cell edit
([1200,89,1167] state 3207, [1200,90,1167] state 3223) was re-sent nine times
even though the server acknowledged each one with `blocks_changed` and stored
it (`dbo.world_edits` holds exactly those states). So the retry is an
acknowledgement-semantics issue, not lost storage; it is still open.

### Saves

`Snapshot` 23 -> 24 (`home_seed`), `PlayerSave` 39 -> 43 (`balloon_posts`,
`carvings`, `fence_lines`, `leads`), `Book` 20 -> 21 (`dungeon_maps` added,
`visited` removed), `Dim`/`Inventory`/`Location` unchanged, `settings.json`
+`connected_textures texture_overlays pixel_actors controller`. Details and
evidence: `docs/protocol/FORMATS.md` and `docs/src/save/SAVES.md`. Both
servers store progress pages opaquely, so a 2001 save round-trips unchanged
and a 1602 save still does (`_re/test_build_2001.py` covers both).

### World version

New worlds are written with terrain version 39 (`0x27`) by the 2001 client;
1602 writes 33 (`0x21`). The default stays 33 until the fleet runs 2001
clients: `PEBBLE_WORLD_VERSION` (Python) / `worldVersion` (C# profile) sets it
to 39. When a session's build is known and older than 2001, the server clamps
any announced terrain to 33, so a 1602 client is never told about a version it
cannot generate. Existing worlds keep their stored version.

### Evidence

- `hello` build: ASCII `2026122001` at file `0x2EB13F6` next to
  `pebble-shop-v1`; build path `/build/pebble-stability/build/release-2026122001/...`.
- Tag tables: `ServerMessage` name pool `0x142E597A0`, tag table `0x142E59FC0`
  (190 entries); `ClientMessage` pool `0x142E56420`, serializer dispatch
  `0x1419328C2` (table `0x142E4C664`).
- Serde metadata pool (`struct variant ServerMessage::X with N elements`) is
  ordered like the enum; `Homes` is `with 1 element` right after the `list`
  literal.
- Save struct counts: `struct Snapshot with 24 elements` at `0x142DEDE3C`,
  `struct PlayerSave with 43 elements` at `0x142DECE5C`, `struct Book with 21
  elements` at `0x142DEECF0`.
- Live behaviour: `.opencode-findings/2001/vanilla-vs-server.md` (unmodified
  2001 client against the dev server, account `test`).

## Open questions

- whether the official server accepts self-issued `invite` values (the local
  emulator does; its loopback guest endpoint returns a synthetic ticket)
- `update_required` handling and the build gate
- voice payloads (`voice`, `voice_listen`) and their codec
- whether 1602 pickup uses `take_ground_items` (`claim`) rather than
  `take_ground_item`, and how `portal_ground_item` / `throw_ground_coins` are
  authorized
- TLS hostname verification behaviour against a user-installed root
