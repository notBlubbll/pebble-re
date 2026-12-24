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