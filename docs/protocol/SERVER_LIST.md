# Server list, ping/pong and the real-server handshake

What the 2103 client (`3781888a...`, image base `0x140000000`) actually has for
"servers", what it sends, what the real Pebble server answers, and how to
emulate it. Derived from the exe with Binary Ninja, from the decrypted wire
logs of real sessions against the official server (`_re/captures/session-*.log`,
`_re/captures/handshake.log`) and from the 2103 client driven against our own
stacks (`_re/captures/server-*.log`). Wider telemetry evidence is in
`.opencode-findings/2103/telemetry-live.md`; the full evidence trail for this
document is in `.opencode-findings/2103/real-server-emulation.md`.

## 1. `shared-server.json` holds ONE server, not a list

`shared-server.json` (read next to the exe, `assets/shared-server.json`) is
parsed by `0x1407a9150` (`sub_14117e0c0` reads the file, `sub_1417b8d00`
deserialises it into a fixed struct). The struct is three (pointer, length)
pairs - `name`, `address`, `website` - and the shipped file also carries
`build`:

```json
{"name": "Pebble Official", "address": "tls://pebbleworlds.com:28443",
 "website": "https://pebbleworlds.com", "build": 2026122103}
```

There is no array form: a JSON array would not deserialise into the named-field
struct, so the parser falls back to its built-in defaults (`Pebble Official`,
`127.0.0.1:28080`, `http://127.0.0.1:4173`). To point the client at another
server, replace the object (or set the env overrides read right after it,
in this order: `PEBBLE_SERVER_NAME`, `PEBBLE_SERVER`, `PEBBLE_WEB_URL`).
There is no "multiple servers" file in 2103.

The struct has no other field: the HLIL of `0x1407a9150` writes exactly nine
slots (`name.ptr/len`, `address.ptr/len`, `website.ptr/len`, `build`) and the
defaults above. There is no status, MOTD, icon or player-count slot.

## 2. The `Servers` screen (pre-login listing)

The multiplayer screen has the strings `Servers`, `Signing in as {name}`,
`Play as {arg1}`, `Switch account`, `Forget login` (packed block at
`0x142715a7c`, drawn at `0x1400ba225`), plus `Online ({arg1})`
(`0x142715c00`) and the ping labels. It is fed by the one configured server
above; no second source (recent-servers file, directory endpoint) was found:
`get_servers`, `servers.json`, `last_server` and `server_list` do not occur in
the image.

What the entry shows and where each element comes from:

| element | source in 2103 | evidence |
|---|---|---|
| server name / address / website | `shared-server.json` or the three env overrides | section 1 |
| picture | local asset `assets/textures/ui/server_pebble.png` (shipped; `package-manifest.json` lists it with SHA-256 `d2019442b66e9bd113bcb97928a025240d807b3bfe985bbf5cbfb7403a9f3bb0`); the client's string pool holds `ui/server_pebble` right before ` ms` and `-- ms` | manifest entry; string pool at `0x142deaf4b` |
| ping | `N ms`, placeholder `-- ms`, measured client-side on the probe connection (section 3) | string pool ` ms` / `-- ms`; probe captures |
| players | `Online ({arg1})` (`0x142715c00`) formatted at `0x1400b94fc` from a dword at `[client+0xb678]`; in the image that dword is the length of a 0x50-byte-entry name registry (ptr `+0xb670`) whose only writes are constants (0 at `0x1401a3f87`, `0x1401a5a62`; 4 at `0x140403dab`) | `field_xrefs.py 0xb678`; HLIL of `0x1404036e0` (world.rs) |

The picture is never downloaded: the client's nine web routes are JSON API
calls only (section 9), so an operator changes the listing picture by
replacing `assets/textures/ui/server_pebble.png` in the install. There is no
MOTD text on this screen and no icon field in the protocol: `motd` and
`favicon` do not occur in the image, and `Pong` has no field for them.

## 3. Ping and pong: versioned record requests

`Ping` and `Pong` are the only pre-login traffic. `Pong` has exactly one
element, `nonce` (`Pong with 1 element`, `0x142ef09b3`), and the captures show
it always carries the same or the next nonce:

```
C>S 43: {"type":"ping","nonce":5783276493070139395}
S>C 43: {"type":"pong","nonce":5783276493070139396}
```

The nonce is not random. Decoded as an 8-byte big-endian word it is an ASCII
record name followed by a version:

| nonce | bytes | record |
|---|---|---|
| 5783276492835541761 | `PBSTATS\x01` | stats record, version 1 |
| 5783276493070139395 | `PBSTOP\x00\x03` | stop record, version 3 |
| 5783280839576846339 | `PBWHOM\x00\x03` | whom record, version 3 |
| 5783258849176911875 | `PBCHES\x00\x03` | chests record, version 3 |

About a hundred distinct record names occur across the captures (`PBHEAR`,
`PBMOBS`, `PBLSIGN`, `PBMUSE`, `PBDUNG`, `PBCHLV`, `PBHUBP`, `PBGRAV`,
`PBJNLV`, `PBOUTF`, `PBSTOP`, `PBHDIS`, `PBOPER`, `PBCLOK`, `PBCHES`,
`PBAUCT`, `PBSHOP`, `PBLBRD`, `PBSTATS`, ...). The client sends the version it
holds; the server answers the version it has.

The rule, observed on every official capture: an **odd** nonce is a request
and is answered `nonce + 1`; an **even** nonce is echoed unchanged. A few
records are plain echoes (keepalive `PBHEAR\x00\x01`, `PBPCLK\x00\x01`,
`PBTEST\x00\x03`, `PBMUSE\x00\x01`). Our servers implement exactly this
convention in `pong_nonce` / `PongNonce` (C#: `GameServer.Features.cs`
`PongNonce`, Python: `_re/server.py` `pong_nonce`), with per-profile switches
that leave selected record requests unanswered on purpose.

There is no other pre-login server message, and the pong carries no data
beyond the nonce: no player count, no MOTD, no icon, no version text.

### Pre-login probe

The 2103 client probes before it logs in. Against our C# stack it opens a
short-lived connection, sends the fixed stats probe, reads the pong and
closes, once every ~5 s while the server is selected
(`server-20261222-115103-115940.log`, one line per event):

```
11:52:38.634 accept
11:52:38.635 C>S 46: {"type":"ping","nonce":5783276492835541761}
11:52:38.635 S>C 43: {"type":"pong","nonce":5783276492835541762}
11:52:38.636 close
11:52:43.663 accept
11:52:43.664 C>S 46: {"type":"ping","nonce":5783276492835541761}
11:52:43.664 S>C 43: {"type":"pong","nonce":5783276492835541762}
11:52:43.665 close
```

The probe is always `PBSTATS\x01`, and the answer is always `PBSTATS\x02`.
The listing shows this round trip as `N ms` (the ` ms` / `-- ms` labels that
sit next to `ui/server_pebble` in the string pool) and `-- ms` until the first
answer: the number is the client's own timer over the probe, never a value
from the server. The older official-session captures (build 2026121207
clients) go straight from TLS to `hello`; their first ping comes after login
(section 5).

## 4. Before login: hello and welcome

The first frame of a real session, both directions, is `hello`:

```
C>S: {"type":"hello","version":4,"name":"Blubbll","invite":"pb_87a4...e9ba","reconnect":null,"build":2026121204}
S>C: {"type":"welcome","version":4,"player":{"id":"b1fa4218b9051db29b355a396563d9bd","name":"Blubbll","realm":{"kind":"hall"}},"reconnect":"b3c1e677...633a","home_seed":10090746429497901987,"home_terrain":8,"mirror":false}
```

(`handshake.log:6-7`; `invite`/`reconnect` redacted.)

- `hello` fields: `version` (4), `name`, `invite` (the `pb_` ticket from
  `/api/game-login`, or null), `reconnect` (null on a fresh login, a 64-hex
  token on a reconnect), `build` (e.g. `2026122103`).
- `welcome` fields: `version` (4), `player` (`id`, `name`, `realm`),
  `reconnect` (64-hex token), `home_seed` (u64), `home_terrain` (int),
  `mirror` (bool). Nothing else is sent.

The server sends no frame before `hello` (no banner, no version check, no
status). A client that is too old simply gets no special frame in our
captures; the `update_required` variant exists in the enum (`0x142e2da98`
entry 122) but was never observed.

## 5. The login sequence, frame by frame

Official server, one real session, from `handshake.log` (client
2026121204); line numbers are that file:

| # | dir | frame |
|---|---|---|
| 6 | C>S | `hello` (section 4) |
| 7 | S>C | `welcome` (section 4) |
| 8 | S>C | `friends {"players":[]}` |
| 9 | S>C | `roster` - every player ever seen, `{id,name,realm}` per entry |
| 10 | S>C | `poses` - one entry per player with a live position |
| 11 | C>S | `list_realms` |
| 12 | C>S | `get_progress` |
| 13 | C>S | `get_paintings` |
| 18 | S>C | `realms {"dimensions":[book-...]}` |
| 19 | S>C | `dimension_directory {"dimensions":[{key,title,seed,terrain,custom?}]}` |
| 20-28 | S>C | `progress` pages `{"index","total","data"}` (gzip save, base64, paginated) |
| 29 | S>C | `friends_page {"players":[],"first":true}` |
| 30 | S>C | `name_styles` |
| 31 | S>C | `wearing` |
| 32 | S>C | `operator {"op":false}` |
| 33 | S>C | `outfits` |
| 34-45 | S>C | `painting_shared` (one per painting) |
| 46 | S>C | `recent_paintings {"ids":[...]}` |
| 49 | C>S | `lookup_dimensions {"request":1,"names":[...]}` |
| 50 | C>S | `shop_ask {"act":"Look"}` |
| 51 | C>S | `client_info {"install","platform":"windows-x64"}` |
| 52 | C>S | `get_player_head_look {"owner":...}` |
| 53 | C>S | `join {"realm":{"kind":"home","owner":"<own id>"}}` |
| 54 | C>S | `get_auction` |
| 55 | C>S | `wearing {"cape":"none"}` |
| 58 | S>C | `dimension_entries {"request":1,...}` |
| 60 | S>C | `joined {"realm":...,"seed":...,"terrain":8,"revision":57,"editable":true}` |
| 61 | S>C | `roster` (again, after the join) |
| 62 | S>C | `shop_state {"view":{...}}` |
| 63 | S>C | `auction_board {"now","lots","receipts"}` |
| 64 | S>C | `mob_roles {"realm","authority","peers"}` |
| 65 | S>C | `dungeon {"realm","by","msg"}` |
| 66 | S>C | `clock {"realm","lead","clock","snap"}` |
| 67-71 | S>C | `outfits` updates |
| 78 | S>C | `block_snapshot_cells {"realm","revision","cells","complete":true}` |

Between and after these, the client streams the PB record pings of section 3
(88 pings in this session) and the server answers each with one pong:

```
22:48:30.367 C>S 43: {"type":"ping","nonce":5783276493070139395}
22:48:30.573 S>C 43: {"type":"pong","nonce":5783276493070139396}
```

(`session-20261212-224756.log:12` and `:89` - the pongs trail the whole burst.)

Notes for emulation:

- `welcome` is followed immediately by `friends`, `roster` and `poses`
  before the client asks for anything.
- The save (`progress`) is a multi-page gzip stream: pages are chunks of one
  gzip member, not separate members; concatenate `data` of all pages in
  index order before inflating.
- `painting_shared` and `outfits` arrive in batches, thousands of bytes each.
- `joined` is the answer to the client's `join`, and the realm payload is
  followed by the realm's `clock`, `mob_roles`, `dungeon`, `shop_state` and
  `auction_board` in the same burst.

## 6. Status, MOTD and players online: what exists

There is **no** status frame, MOTD frame, player-count frame or server-icon
frame in the 2103 protocol.

- The ServerMessage tag table (`0x142e2da98`, 190 entries, dumped in full) has
  no `server_status`, `status`, `motd`, `info` or `players` variant.
- The strings `server_status`, `motd`, `max_players`, `favicon` and
  `player_count` do not occur in the 2103 image (Binary Ninja string search).
- `Pong` has one element, `nonce` (`0x142ef09b3`), so the ping cannot carry
  them either.
- `shared-server.json` has no slot for them (section 1).

What exists instead:

| need | real mechanism | evidence |
|---|---|---|
| who is online | `roster` (all players with a realm), `join_leave {name,joined,realm?,first?}` notices, `leaderboard` rows with an `online` flag | handshake.log:9; `session-20261212-224756.log`: `{"type":"join_leave","name":"poo","joined":true,"realm":{"kind":"hall"}}`; `session-20261215-124628.log:945` `leaderboard` rows `{"id":...,"name":...,"online":false,"standing":{...},"look":243967645}` |
| online count for the website | `GET /api/online` (website only, not the client) | `docs/server/API.md` section "Online list" |
| per-world MOTD | `dimension_about {"key","about","by"}` pushed on entering a dimension, answered to `about_dimension` | `session-20261213-032639.log:569` `{"type":"dimension_about","key":"book-b3e62ffaedc7b04a","about":"Everything is heavy, it is always night and it is made of floating islands!","by":"echoes"}` |
| chat / announcements | `styled_chat`, `channel_chat`, `supporter_chat`, `error` | `session-20261212-224756.log` styled_chat entries are player chat |

The UI string `Online: {arg1} · Guests: {arg2} · Bots: {arg3}` exists in the
localisation table (`0x1427c6a7b`) but the client has no `/api/online` route
(section 9), so where the three counts come from is **unverified**.

### `ServerStatus` is not a wire message

The struct `ServerStatus { players_7d, dimensions, blocks_mined }` exists in
the image (field-name block `0x142e2c1c0`, serializer `0x141218300`, field
identifier deserializer `0x141221b70`, error text `ServerStatus with 3
elements` `0x142efea65`), but:

- no tag string for it exists (`server_status` is absent from the image), and
  it is not one of the 190 ServerMessage variants;
- its serializer `0x141218300` has no code or data reference in the image
  except its own `.pdata` entry (`xrefs_rip`);
- `players_7d`, `blocks_mined` and `server_status` occur **zero** times in
  every capture under `_re/captures` (all `session-*.log` and `server-*.log`).

It is therefore not something the real server ever sends to the client in our
captures, and there is nothing to emulate. Its exact owner (a save record or a
web payload) is not established.

## 7. Server list entries: what a server can set

| thing the UI might show | where it comes from in 2103 | can a server set it? |
|---|---|---|
| server name / address / website | `shared-server.json` or `PEBBLE_SERVER_NAME` / `PEBBLE_SERVER` / `PEBBLE_WEB_URL` | yes (these three fields) |
| MOTD | - | **no**: `motd` does not occur in the image |
| server icon / favicon | - | **no**: `favicon` does not occur; `Pong` has no field for it |
| online / max players | - | **no**: no `players`/`max_players` field in `Pong`; the only online UI is the social list and the leaderboard `online` flag |
| latency (ms) | client-side round trip of the ping above | **no** server field, and no UI string for it |
| `players_7d`, `dimensions`, `blocks_mined` | `ServerStatus` struct | **no**: not a wire message (section 6) |

## 8. How to emulate

1. Point the client at the server: edit `assets/shared-server.json`
   (`name`, `address`, `website`, `build`) or set `PEBBLE_SERVER` +
   `PEBBLE_SERVER_NAME` + `PEBBLE_WEB_URL`.
2. Answer every ping with a pong: echo even nonces, `nonce + 1` for odd
   `PB`-tagged nonces except the keepalive set (both our servers do this).
3. Send `welcome` with the seven documented fields, then `friends`, `roster`
   and `poses`; answer `list_realms`, `get_progress` and `get_paintings` as in
   section 5.
4. There is nothing else to emulate for a MOTD, an icon or an online count:
   the protocol carries none. Use `dimension_about` for a per-world blurb.

## 9. Web API (server list side)

The client's HTTP surface in 2103 is exactly
`/api/latest`, `/api/device/start`, `/api/device/poll`,
`/api/device/download`, `/api/game-login`, `/api/startup/v1`,
`/api/game-start`, `/api/game-crash`, `/api/game-report` (string scan at
`0x142e34ad1`..`0x142e3c97b`; see `WEB_API.md`). There is **no** `/api/online`
and no `/api/session` in the client.

`/api/game-login` answers `{"username":..., "ticket":"pb_<64 hex>"}`; the
ticket becomes `hello.invite`. Both our stacks mint `pb_` + 64 lowercase hex
(`WebApi.cs` `NewTicket`, `_re/local_auth.py`).

`/api/online` is a website route (polled by our proxy for the owner warning,
`PROXY.md` section "Owner online warning"). The real document, observed on
2026-12-18, is:

```json
{"online":[{"name":"88Fruits","style":"plain"},{"name":"pebble","style":"pebble"}],
 "counts":{"online":14,"guests":8,"bots":4},
 "users":3583,"active":3583,
 "latest":{"name":"roadkillr","style":"plain"}}
```

Both of our stacks already answer that shape: the C# admin API
(`GET /v1/online`, alias `/api/online`) and `_re/local_auth.py`
(`GET /api/online`, empty by default unless bridged with `PEBBLE_ONLINE_URL`).
`/api/session` (website config `serverName`/`serverAddress`) and `/api/status`
or `/api/stats` (404 on the real site) are not served by us.

## 10. Open

- Where the client's `Online · Guests · Bots` counts come from (the string
  exists, the `/api/online` route does not).
- Whether the `Servers` screen shows ping latency; the client area cannot be
  captured on a locked desktop (PrintWindow returns a black client area), and
  there is no latency label in the string block.
