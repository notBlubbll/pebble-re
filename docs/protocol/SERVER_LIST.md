# Server list, ping/pong and the real-server handshake

What the 2103 client (`3781888a...`, image base `0x140000000`) actually has for
"servers", what it sends, what the real Pebble server answers, and how to
emulate it. Derived from the exe with Binary Ninja, from the decrypted wire
logs of real sessions against the official server (`_re/captures/session-*.log`,
`_re/captures/handshake.log`) and from the 2103 client driven against our own
stacks (`_re/captures/server-*.log`). Wider telemetry evidence is in
`.opencode-findings/2103/telemetry-live.md`; the full evidence trail for this
document is in `.opencode-findings/2103/real-server-emulation.md`.
> **Corrected on 2026-12-23.** That evening the pre-login probe itself was captured
against the real server (section 3): it is answered with a `ServerStatus` record, not a
pong, and that record is what makes the `Servers` screen show `N ms` and three columns.
Sections 3, 6, 7, 8 and 10 were rewritten. Earlier notes that call `ServerStatus` "not a
wire message" and a pong the probe's answer are superseded. The relay excerpt, the
listener experiments and the decompile evidence are in
`.opencode-findings/2103/server-list-probe-capture.md`.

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
| ping | `N ms`, placeholder `-- ms`, measured client-side on the probe connection (section 3) | string pool ` ms` / `-- ms`; probe captures (drawn by the entry function `0x140e67e20`; details in the two rows below) |
| ping text | the literal `-- ms` in colour `0xff6070e8` while the probe state at `entry+0x10` is odd; `N ms` once the probe succeeded, formatted from the value at `entry+0x14` | `0x140e67e20`; the `<n> ms` template at `0x142deaf58` is loaded at `0x140e68454`, next to the literal `-- ms` |
| latency bars | 5 bars under 150 ms, 4 under 300, 3 under 600, 2 under 1000, 1 above - from the same round trip | `0x140e67e20`: four compares on the value at `entry+0x14` (150, 300, 600, 1000) |
| Active players / Dimensions / Blocks mined | the three integers of the `ServerStatus` record the server answers to the probe (section 3), rendered with `K`/`M` suffixes (screenshots show `5.5K`, `2.6M`; the image's suffix table `KMBTQQi` sits at `0x142deaf63`) | capture of 2026-12-23; the three labels are drawn by `0x140e67e20` from the string pool |
| players | `Online ({arg1})` (`0x142715c00`) formatted at `0x1400b94fc` from a dword at `[client+0xb678]`; in the image that dword is the length of a 0x50-byte-entry name registry (ptr `+0xb670`) whose only writes are constants (0 at `0x1401a3f87`, `0x1401a5a62`; 4 at `0x140403dab`) | `field_xrefs.py 0xb678`; HLIL of `0x1404036e0` (world.rs) (that label belongs to the account panel; the server entry's count is the record's `players_7d` - row above) |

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
that leave selected record requests unanswered on purpose. With the TestRealm
profile flag on, `PBTEST\x00\x03` (the sign-in Test-world probe) is instead
answered nonce+1 (`PBTEST\x00\x04`), the client's `/test` owner signal
(unproven live).

There is no other pre-login server message, and the pong carries no data
beyond the nonce: no player count, no MOTD, no icon, no version text.

### Pre-login probe

**Corrected on 2026-12-23 with a capture against the real server.** A 2103 client
on its `Servers` screen, pointed at the real server through a recording relay
(plain TCP in, TLS out, anonymous probe only, no sign-in), does this every ~5 s:

```
C>S 43: {"type":"ping","nonce":5783276492835541761}            # PBSTATS\x01
S>C 59: {"players_7d":160,"dimensions":5513,"blocks_mined":2565111}
close (the server closes; one such connection every ~5 s while the screen is shown)
```

The reply is a `ServerStatus` record: a JSON object with no `type` field and
exactly three integers, `players_7d` (players active in the last seven days),
`dimensions`, `blocks_mined` (the latter two increased live between probes).
The server closes right after it; the client closes its side on receipt.

What the client does with it (decompile of the probe `0x1414a6420`, its wrapper
`0x140e6a3a0` and the entry draw `0x140e67e20`, build 2103):

1. Trim the address (`0x1414dc850`) and parse it (`0x1414cd660`: tag 0 plain,
   1 `tls://`, 2 unusable). A plain address is resolved (`0x1413ba740`) and
   connected as TCP; a `tls://` address goes through `0x1414a5c00`. Both paths
   set a 3 s read and write timeout (`0x1425bd530`, `0x1425bd610`) and take a
   timestamp (`0x1425bccc0`).
2. Write the constant ping: the static at `0x142e5f000` holds the qword `0x69`
   followed by the eight nonce bytes `PBSTATS\x01` (at `+8`); the probe loads
   it at `0x1414a65e6` and `0x1414a6752`. On the wire it is the 43-byte body of
   the frame above.
3. Read one frame (`0x14120a560`; `0x14120a2c0` on the TLS path) and
   deserialize its body **as the `ServerStatus` struct itself**: the reader
   calls `0x1417bc710`, which calls the visitor `0x1418cb880`; that function
   compares each key with `players_7d` (length 10), `dimensions` (10) and
   `blocks_mined` (12), hands an unknown key and the `FIELDS` array at
   `0x142e2c1f0` to serde's unknown-field error, and names
   `struct ServerStatus with 3 elements` as what it expected. **That is why a
   pong fails:** `{"type":"pong",...}` has none of the three fields, so the
   parse errors. The reader returns tag 1 (parsed), tag 2 (I/O, framing or
   parse error) or tag 0 (end of stream); the probe accepts only tag 1 with
   fewer than 3 s elapsed (`0x1414a6420`: `r14_2 == 2` fails, then
   `(r14_2 & (elapsed < 3)) == 0` fails).
4. `0x140e6a3a0` (list tick) and `0x1411ec2e0` (thread body) turn the elapsed
   time into whole milliseconds, `secs * 1000 + nanos / 1,000,000`, at least 1,
   and mark the result failed when the probe returned `0xffffffff`.
5. The entry draw `0x140e67e20` reads the probe state at `entry+0x10`: an odd
   tag draws the literal `-- ms` in colour `0xff6070e8` with no bars; the other
   branch formats the value at `entry+0x14` with the template at `0x142deaf58`
   (loaded at `0x140e68454`; it renders `<n> ms`) in colour `0xff88a1b4`, and
   gives the bar count: 5 below 150 ms, 4 below 300, 3 below 600, 2 below
   1000, else 1. The labels come from the string pool as `Active players`,
   `Dimensions`, `Blocks mined`.

**A pong is the wrong answer.** With `{"type":"pong","nonce":5783276492835541762}`
- what both our servers used to send to every pre-login `ping` - the entry stays
`-- ms` in orange with grey bars and no columns. Eight server behaviours were
tried against a parked 2103 client (pong, pong then close, silent close, reset,
no answer, close on accept, garbage, pong plus a second frame): only the record
produces the full entry, identically on 2301. Until 2026-12-23 our dev server
therefore showed every player `-- ms` on this screen.

The older official-session captures (build 2026121207 clients) go straight from
TLS to `hello`; their first ping comes after login (section 5), which is why the
probe was missing from them.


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

**Corrected on 2026-12-23:** there *is* a status message - the `ServerStatus`
record of the pre-login probe (section 3). The struct `ServerStatus
{ players_7d, dimensions, blocks_mined }` (field-name block `0x142e2c1c0`,
error text `ServerStatus with 3 elements` at `0x142efea65`) is sent as the bare
body of the probe reply: no `type` tag, because it is not one of the 190
`ServerMessage` variants addressed by name; the probe reads it on a connection
of its own. It never appears in the older captures because they hold no
pre-login probe.

There is still **no** MOTD, player-count, server-icon or server-*type* frame:

- The `ServerMessage` tag table (`0x142e2da98`, 190 entries, dumped in full) has
  no `server_status`, `status`, `motd`, `info` or `players` variant.
- The strings `server_status`, `motd`, `max_players`, `favicon`,
  `player_count` and any server-type label do not occur in the 2103 image.
- `Pong` has one element, `nonce` (`0x142ef09b3`), so a ping can carry none of
  them.
- `shared-server.json` has no slot for them (section 1).

What exists instead:

| need | real mechanism | evidence |
|---|---|---|
| players / worlds / blocks on the server list | `ServerStatus` reply to the pre-login probe | capture of 2026-12-23 (section 3) |
| who is online | `roster` (all players with a realm), `join_leave {name,joined,realm?,first?}` notices, `leaderboard` rows with an `online` flag | handshake.log:9; `session-20261212-224756.log`: `{"type":"join_leave","name":"poo","joined":true,"realm":{"kind":"hall"}}`; `session-20261215-124628.log:945` `leaderboard` rows `{"id":...,"name":...,"online":false,"standing":{...},"look":243967645}` |
| online count for the website | `GET /api/online` (website only, not the client) | `docs/server/API.md` section "Online list" |
| per-world MOTD | `dimension_about {"key","about","by"}` pushed on entering a dimension, answered to `about_dimension` | `session-20261213-032639.log:569` |
| chat / announcements | `styled_chat`, `channel_chat`, `supporter_chat`, `error` | `session-20261212-224756.log` styled_chat entries are player chat |

The UI string `Online: {arg1} · Guests: {arg2} · Bots: {arg3}` exists in the
localisation table (`0x1427c6a7b`) but the client has no `/api/online` route
(section 9), so where the three counts come from is **unverified**.


## 7. Server list entries: what a server can set

| thing the UI shows | where it comes from in 2103 | can a server set it? |
|---|---|---|
| server name / address / website | `shared-server.json` or `PEBBLE_SERVER_NAME` / `PEBBLE_SERVER` / `PEBBLE_WEB_URL` | yes (these three fields) |
| Active players | `players_7d` of the `ServerStatus` probe reply | **yes** (integer in the record) |
| Dimensions | `dimensions` of the record | **yes** |
| Blocks mined | `blocks_mined` of the record (formatted `K`/`M`/`B`/...) | **yes** |
| latency (`N ms`) and the bars | client-side round trip of the probe; needs the record as the reply | indirectly: answer the probe with the record (section 3) |
| MOTD | - | **no**: `motd` does not occur in the image |
| server icon / favicon | - | **no**: `favicon` does not occur; the picture is the local `ui/server_pebble` asset |
| server type | - | **no such field**: the entry has name, the three numbers and the latency only |
| max players | - | **no** |


## 8. How to emulate

1. Point the client at the server: edit `assets/shared-server.json`
   (`name`, `address`, `website`, `build`) or set `PEBBLE_SERVER` +
   `PEBBLE_SERVER_NAME` + `PEBBLE_WEB_URL`.
2. Answer the pre-login **stats probe** with the `ServerStatus` record and close
   (section 3): a `ping` whose nonce is `PBSTATS\x01` and that is the first frame
   of its connection gets `{"players_7d":N,"dimensions":N,"blocks_mined":N}`
   - both our servers do (znw `GameServer.Handle.cs`, pre-login `ping` branch:
   `ServerStatusProbeNonce` -> `ServerStatusFrame()`; Python `_re/server.py`:
   `SERVER_STATUS_PROBE_NONCE` -> `server_status_record()`). With a pong the
   entry stays `-- ms`.
3. Answer every other ping with a pong: echo even nonces, `nonce + 1` for odd
   `PB`-tagged nonces except the keepalive set (both our servers do this).
4. Send `welcome` with the seven documented fields, then `friends`, `roster`
   and `poses`; answer `list_realms`, `get_progress` and `get_paintings` as in
   section 5.
5. There is nothing else to emulate for a MOTD, an icon or an online count:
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
- Resolved on 2026-12-23: the `Servers` screen does show latency, and it needs
  the `ServerStatus` record as the probe's answer (section 3). A screenshot of
  the entry against the real server: `620 ms`, four bars, `Active players 160`,
  `Dimensions 5.5K`, `Blocks mined 2.6M`.
- Not looked for: whether the 2001 and 1602 clients probe the same way (they
  send a pre-login `ping`; both our servers answer `PBSTATS\x01` with the
  record whatever the build).
