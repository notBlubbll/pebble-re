# Server list and the `PBSTATS` ping

What the 2103 client (`3781888a...`, image base `0x140000000`) actually has for
"servers", what it sends, and what a server can answer. Derived from the exe
with Binary Ninja, plus real client captures against our own servers on
2026-12-22. Evidence for the wider telemetry picture is in
`.opencode-findings/2103/telemetry-live.md`.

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
in this order: `PEBBLE_SERVER_NAME`, `PEBBLE_SERVER`, `PEBBLE_WEB_URL`). There
is no "multiple servers" file in 2103.

## 2. The `Servers` screen

The multiplayer screen has the strings `Servers`, `Signing in as {name}`,
`Play as {arg1}`, `Switch account`, `Forget login` (packed block at
`0x142715a7c`, drawn at `0x1400ba225`). It is fed by the one configured server
above; no second source (recent-servers file, directory endpoint) was found:
`get_servers`, `servers.json`, `last_server` and `server_list` do not occur in
the image.

## 3. The ping: `PBSTATS`

Before login the client opens the game socket and sends a fixed ping:

```
C>S 43: {"type":"ping","nonce":5783276492835541761}
S>C 43: {"type":"pong","nonce":5783276492835541762}
```

(captured three times, `runtime/diag/logs/server-*.log` on the C# instance;
`5783276492835541761 = 0x5042535441545301 = "PBSTATS\x01"`). The nonce is a
`PB`-tagged record request, not a random number: the client asks for the
`PBSTATS` record and the answer is the next version, `"PBSTATS\x02"`.

`Pong` is the only pre-login server message and has exactly one element,
`nonce` (serde name `struct variant ServerMessage::Pong with 1 element`,
`0x142ef0990`). Our servers implement the convention in `pong_nonce` /
`PongNonce`: echo the nonce, except an odd `PB...` nonce (other than the
keepalive echo set) gets `nonce + 1`. That is the "proper ping schema" for the
stats probe.

## 4. What a server list entry can contain

| thing the UI might show | where it comes from in 2103 | can a server set it? |
|---|---|---|
| server name / address / website | `shared-server.json` or `PEBBLE_SERVER_NAME` / `PEBBLE_SERVER` / `PEBBLE_WEB_URL` | yes (these three fields) |
| MOTD | - | **no**: `motd` does not occur in the image |
| server icon / favicon | - | **no**: `favicon` does not occur; `Pong` has no field for it |
| online / max players | - | **no**: no `players`/`max_players` field in `Pong`; the only "online" UI is the chat/social list ("Online: {arg1} · Guests: {arg2} · Bots: {arg3}") fed by the web admin `/api/online` |
| latency (ms) | client-side round trip of the ping above | **no** server field: the client can only time its own request |
| `players_7d`, `dimensions`, `blocks_mined` | `ServerStatus` struct (`0x142e2c1c0`, `0x142efea65` "ServerStatus with 3 elements") | unknown: the fields exist, but no code path in either of our servers sends `ServerStatus`, and its frame tag was not recovered |

`ServerStatus` is the only server-statistics payload in the image. Its three
fields are `players_7d`, `dimensions`, `blocks_mined` (field-name block
`0x142e2c1c0`, type-name block `0x142efea48`). Whether it is a reply to
`PBSTATS` or a separate message is not established; it is marked **unverified**
rather than guessed.

## 5. How to emulate

1. Point the client at the server: edit `assets/shared-server.json`
   (`name`, `address`, `website`, `build`) or set `PEBBLE_SERVER` +
   `PEBBLE_SERVER_NAME` + `PEBBLE_WEB_URL`.
2. Answer the pre-login ping: `{"type":"pong","nonce":<same>}`,
   `+1` for an odd `PB`-tagged nonce (both our servers already do this).
3. There is nothing else to emulate for a MOTD, an icon or an online count:
   the protocol carries none. If `ServerStatus` is wanted, send
   `players_7d`/`dimensions`/`blocks_mined`, but confirm the tag against a
   capture first.

## 6. Open

- The `ServerStatus` frame tag and direction (client to server or server to
  client).
- Whether the `Servers` screen displays latency at all; the client area cannot
  be captured on a locked desktop (PrintWindow returns a black client area).
