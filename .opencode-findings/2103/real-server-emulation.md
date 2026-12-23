# Real-server emulation: ping/pong, handshake, status/MOTD/online, server list

> **Correction, 2026-12-23 22:53.** The pre-login probe was captured against the real
> server: `ping PBSTATS\x01` is answered with
> `{"players_7d":160,"dimensions":5513,"blocks_mined":2565111}` and a close - the
> `ServerStatus` record. Sections 1 and 4 below ("-> pong", "not a wire message",
> "nothing to emulate") are wrong; `docs/protocol/SERVER_LIST.md` sections 3 and 6 are
> the current text.

Build 2103 (`3781888a...`, base `0x140000000`). Sources: the 2103 exe (Binary
Ninja), decrypted official-server captures `_re/captures/session-*.log` and
`handshake.log`, our stacks' logs `_re/captures/server-*.log`, and the existing
docs (`SERVER_LIST.md`, `PROXY.md`, `API.md`, `WEB_API.md`). Nothing contacted
the official server.

## 1. Pre-login handshake with the real server

- TCP, TLS 1.3 when the address is `tls://` (`session-20261212-224756.log:1`
  `listening 127.0.0.1:28443 -> pebbleworlds.com:28443`, `:4`
  `upstream TLSv1.3 TLS_AES_256_GCM_SHA384`).
- First frame in both directions is `hello`: `handshake.log:6`
  `C>S json frame 160: {"type":"hello","version":4,"name":"Blubbll","invite":"pb_87a4...e9ba","reconnect":null,"build":2026121204}`.
- `welcome` (`handshake.log:7`):
  `{"type":"welcome","version":4,"player":{"id":"b1fa4218b9051db29b355a396563d9bd","name":"Blubbll","realm":{"kind":"hall"}},"reconnect":"b3c1e677...633a","home_seed":10090746429497901987,"home_terrain":8,"mirror":false}`
  - seven fields, nothing else (no MOTD, no player count, no status).
- No server frame precedes `hello` in any capture.
- The 2103 client's pre-login probe (against our C# stack, `server-20261222-115103-115940.log`):
  repeated every ~5 s on a fresh connection:
  `C>S 46: {"type":"ping","nonce":5783276492835541761}` ->
  `S>C 43: {"type":"pong","nonce":5783276492835541762}` -> `close`.
  `5783276492835541761 = 0x5042535441545301 = PBSTATS\x01`.

## 2. Login sequence up to the first `joined` (official, handshake.log)

hello(6) -> welcome(7) -> friends(8) -> roster(9) -> poses(10); client
list_realms(11), get_progress(12), get_paintings(13); server realms(18),
dimension_directory(19), progress pages(20-28), friends_page(29),
name_styles(30), wearing(31), operator(32), outfits(33), painting_shared(34-45),
recent_paintings(46); client lookup_dimensions(49), shop_ask(50),
client_info(51), get_player_head_look(52), join(53), get_auction(54),
wearing cape none(55); server dimension_entries(58), joined(60)
`{"type":"joined","realm":{"kind":"home","owner":"b1fa4218..."},"seed":10090746429497901987,"terrain":8,"revision":57,"editable":true}`,
roster(61), shop_state(62), auction_board(63), mob_roles(64), dungeon(65),
clock(66), outfits(67-71), block_snapshot_cells(78). The PB ping burst
interleaves throughout (88 pings in this session).

## 3. Ping/pong record protocol

Nonce = ASCII record name + version bytes, 8 bytes big-endian:
`PBSTATS\x01`, `PBSTOP\x00\x03`, `PBWHOM\x00\x03`, `PBCHES\x00\x03`,
`PBHEAR\x00\x03`, ... ~100 names across captures. Rule: odd -> `nonce+1`,
even -> echo, keepalive set echoed. `Pong` schema: one element `nonce`
(`Pong with 1 element`, `0x142ef09b3`). Example pair
`session-20261212-224756.log:12` ping `PBSTOP\x00\x03` -> `:89` pong
`PBSTOP\x00\x04`.

## 4. Status / MOTD / players online

Does NOT exist in 2103:
- `ServerMessage` tag table `0x142e2da98`, all 190 entries dumped: no
  `server_status`, `status`, `motd`, `info`, `players` variant.
- Strings `server_status`, `motd`, `max_players`, `favicon`, `player_count`:
  absent from the image (BN string search).
- `ServerStatus { players_7d, dimensions, blocks_mined }` exists as a struct
  only: names `0x142e2c1c0`, pairs `0x142e2c1f0`, serializer `0x141218300`,
  field-id deserializer `0x141221b70`, error text `0x142efea65`. Its serializer
  has no code/data reference except `.pdata` (`xrefs_rip`), and
  `players_7d`/`blocks_mined` occur zero times in all captures. Not a wire
  message; nothing to emulate.
- `shared-server.json` struct (HLIL `0x1407a9150`): name/address/website
  (3 ptr+len) + build. No status slot.

Exists instead:
- players online: `roster`, `join_leave {name,joined,realm?,first?}`
  (`session-20261212-224756.log`: `{"type":"join_leave","name":"poo","joined":true,"realm":{"kind":"hall"}}`),
  `leaderboard` rows with `online` and `look`
  (`session-20261215-124628.log:945`
  `{"type":"leaderboard","rows":[{"id":"dbe7c2c7...","name":"pebblegod2","online":false,"standing":{"worth":2144566302,"worlds":13},"look":243967645},...]}`).
- per-world MOTD: `dimension_about {"key","about","by"}`
  (`session-20261213-032639.log:569`
  `{"type":"dimension_about","key":"book-b3e62ffaedc7b04a","about":"Everything is heavy, it is always night and it is made of floating islands!","by":"echoes"}`),
  requested with `about_dimension`.
- chat/MOTD-like lines: `styled_chat`, `channel_chat`, `error`.
- website online count: `GET /api/online` (website only; real shape in
  `docs/server/API.md`: `{"online":[{name,style}],"counts":{online,guests,bots},"users":N,"active":N,"latest":{name,style}}`).

The UI string `Online: {arg1} · Guests: {arg2} · Bots: {arg3}`
(`0x1427c6a7b`) exists but the client has no `/api/online` route in 2103
(string scan), so the counts' source is unverified.

## 5. Server list

`shared-server.json` = ONE server (name, address, website, build); env
overrides `PEBBLE_SERVER_NAME`, `PEBBLE_SERVER`, `PEBBLE_WEB_URL`. Servers
screen strings (`0x142715a7c`): `Servers`, `Signing in as {name}`,
`Play as {arg1}`, `Switch account`, `Forget login`. No latency label, no
players, no MOTD, no icon.

Web routes in 2103: `/api/latest`, `/api/device/start|poll|download`,
`/api/game-login`, `/api/startup/v1`, `/api/game-start|crash|report`
(`0x142e34ad1`..`0x142e3c97b`). `/api/online` and `/api/session` are absent
from the client. `/api/game-login` -> `{"username","ticket":"pb_<64 hex>"}`;
the ticket becomes `hello.invite`.

## 6. Diff against our servers

Compared with `docs/protocol/PROTOCOL.md` "Handshake" and the hello code
(C# `GameServer.Social.cs` `HandleHello`, Python `_re/server.py` hello branch):

- Same `hello`/`welcome` fields (7 in welcome), same follow-up pushes
  (friends, roster, poses) and the same ping rule (`PongNonce` /
  `pong_nonce`).
- Ordering only: ours also pushes `friends_page`, `name_styles` and `wearing`
  immediately after `welcome`; the official sends them slightly later in
  response to client activity. No missing frame.
- `welcome.mirror` is our profile setting (dev: true) vs the official false;
  deliberate (documented in PROTOCOL.md).
- `join_leave` is implemented but our default notice is an `error` carrier
  (lightgray) rather than the raw `join_leave` (PROXY.md, deliberately
  configurable).
- Hall edits: official `blocks_rejected {"realm":{"kind":"hall"},"reason":"the Hall cannot be edited"}`
  (`session-20261213-102929.log:6682`); our Hub is editable by design.
- S>C frames the official sent that neither of our servers implements:
  `preview_clock` (`session-20261213-032639.log:956`
  `{"type":"preview_clock","realm":{...},"clock":{"time":11835.33,"sky":0,"left":5195.586,"spell":true,"spell_left":96.879},"running":false}`),
  `progress_rejected` (`{"type":"progress_rejected","reason":"invalid account checkpoint"}`),
  `hung_picture_changed`, `blocks_rejected`, `pebble_showered`, plus
  `update_required` (tag only, never captured). Their triggers/semantics are
  not established from the captures, so they are documented, not guessed.

## 7. Implemented

Leaderboard rows now carry the player's published head look instead of a
hardcoded `0`, matching the official row shape (`look` in the capture above):
- C#: `SqlStateStore.LoadLeaderboard` LEFT JOINs `dbo.players` for
  `published_head_look`, `LeaderboardEntry.Look`, used in
  `GameServer.Features.cs` `HandleLeaderboard`.
- Python: `_re/server.py` `leaderboard_rows` uses the session's
  `published_head_look`, else `load_published_head_look(ident)`.
- Tests: C# suite (587 passed, includes `leaderboard row carries the
  published head look`); `_re.test_server_protocol` leaderboard test extended
  and passing.

## 8. Open

- Client's `Online · Guests · Bots` data source.
- Whether the Servers screen shows latency (no label string; screen not
  capturable on a locked desktop).
- Owner of `ServerStatus` (save record vs web payload).
