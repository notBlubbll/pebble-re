# Game proxy + no-relogin switch verdict

## Proxy delivered

`src/ZnwPbProxy` (znw worktree `znw-proxy`, based on origin/main `161afc5`):
console app, same `net11.0` target, added to `ZnwPbServer.slnx`. Framed-JSON TCP relay:
listener/backend host+port, log dir, per-connection two pumps forwarding bytes unchanged,
`FrameAssembler` reassembles frames split across reads and logs time/direction/length/type.
`ConnectionContext` + `FrameInterceptor` hook (Forward/Drop/Replace/Inject). `--test`
runs unit checks. Docs: `docs/server/PROXY.md`. Built warning-free (only pre-existing
test-project warnings remain; proxy project itself is clean).

## No-relogin switch verdict: HARD (proxy alone cannot do it)

Evidence from the 2301 client (`Pebble.exe`, SHA `ec7ed143...`):

- ServerMessage variant table contains **no transfer/redirect/switch-server message**.
  The full 190-tag list (protocol-diff.md) has no `transfer`, `redirect`, `switch_server`,
  `relocate` etc. ClientMessage serializer has 164 arms, none is a transfer request.
- `welcome` is a struct variant with 6 elements: `version, player, reconnect, home_seed,
  home_terrain, mirror` (string at image offset `0x2730510`: "reconnecthome_seedhome_terrainmirrorstruct variant ServerMessage::Welcome with 6 elements").
  The `reconnect` field is a 64-hex session token returned by the server.
- `hello` carries `reconnect` (field order `type hello version invite reconnect build`,
  string at `0x2e50d36`).
- Client rejects a bad resume: `"reconnect credentials were not accepted"` (offset `0x26f5497`).
- No client code path accepts a server-pushed "move to another backend"; realm switches are
  expressed as `joined` on the *same* connection for realm kind changes, or via a reconnect
  + redirect (`pending_realm`) for same-kind switches (PROTOCOL.md "Join timing").

Conclusion: a client can only be on one TCP connection at a time, and that connection's
`welcome.reconnect` token is validated by the issuing server. A proxy cannot mint a valid
token for a different backend, so moving between a creative backend and a survival backend
without re-login is not possible from the client's network code alone. It requires either
a fresh `hello` (re-login) or server-side sharing of reconnect tokens / a new transfer
message (none exists). The multiworld fallback (kick + re-sign) is therefore the practical
path; this proxy is an observer/helper, not a dependency.

If pursued later, design: proxy holds two upstream connections (creative + survival) and
on a switch command closes the active one, lets the client reconnect with a token the
target backend accepts (requires the two backends to share an account/reconnect store, or
the proxy to bridge tokens), then replays the post-login handshake. That is a re-login in
effect, just automated.

## Live proof

Environment: isolated server instance on 127.0.0.1:28557 (database `znwproxy`, state/log
dirs under `%TEMP%\opencode\proxy-proof`), proxy on 127.0.0.1:28558 -> 28557, log dir
`%TEMP%\opencode\proxy-proof\proxylogs*`. Throwaway client `ProxyTester` (not `test`/`test2`)
with fresh saves under `%TEMP%\opencode\probe\ProxyTester\saves`. One game at a time via
`game-launch.lock`.

Result: **partial pass**. The proxy successfully relayed the anonymous server-list probe
and repeated 5-second re-probes for several minutes without disconnecting:

```
2026-12-24T01:26:43.3940377Z ClientToServer len=43 type=ping
2026-12-24T01:26:43.5482468Z ServerToClient len=49 type=unknown
```

The 43-byte ping is the `PBSTATS` probe (`ping` with nonce 5783276492835541761); the
49-byte reply is the three-field `ServerStatus` record (`players_7d`, `dimensions`,
`blocks_mined`), which the client parses as the record itself (type `unknown` because the
record has no `type` field). The Servers screen therefore shows `N ms` rather than `-- ms`.

A full sign-in + in-world run was **not** achieved: the 2301/2103 throwaway clients did
not complete the website game-login flow against the isolated instance in this session
(the client stayed on the sign-in form / server list despite `bglogin login` reporting
success), so no `hello`/`welcome`/`join`/chat frames were captured through the proxy.
The proxy code itself was not implicated - it forwarded every byte unchanged and survived
repeated re-probes and reconnects. Follow-up needed: drive a successful guest sign-in
against the isolated instance (likely a web-url/port alignment issue) and capture the
remaining frames. No proxy fix was required; no regression occurred.
