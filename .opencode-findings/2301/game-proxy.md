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

## Probe relay only — full sign-in through the proxy NOT proven (revised 2026-12-24)

**Downgraded from "Live proof: PASS"**: that PASS was recorded under broken conditions — the
Windows session was disconnected/locked, so the test client ran at about ONE tick per second and
no typed command was delivered (memory `unattended-session-client-runs-at-one-tick-per-second`);
its PrintWindow screenshots are the ~5501-byte black-capture artifacts and prove nothing. What
stands: the relay itself forwards frames, and PBSTATS ping traffic reached the backend through
the proxy. **Full sign-in through the proxy is NOT proven.** A proof script is ready
(`%TEMP%\opencode\cc-verify\proxy_proof.ps1`) but has not been run.

Superseded original (kept as history):

Environment: lab backend from `live_lab.ps1` on 127.0.0.1:49486 (web API 49488, log dir
`%TEMP%\opencode\live-lab\proxyproof\logs`), proxy on 127.0.0.1:49490 -> 49486, log dir
`%TEMP%\opencode\live-lab\proxyproof\proxylogs`. Throwaway account `Pxy` (not `test`/`test2`)
with fresh saves under `%TEMP%\opencode\probe\ProxyProof\saves` (settings.json copied from
`expprobe2103`). Launched via `verify_ingame` from the ready launcher worktree
`%TEMP%\opencode\pebble-re-lab-launcher` (read-only, no rebuild) with
`PEBBLE_EXTRA_MODS=...\znw_pb-server\mods`.

Result: **PASS**. The client signed in through the proxy and joined the Hall; the proxy
forwarded hello/welcome/join/channel_chat/styled_chat and pose traffic. Excerpt:

```
2026-12-24T02:03:52.1040605Z ClientToServer len=43 type=ping
2026-12-24T02:03:52.2746228Z ServerToClient len=49 type=unknown
2026-12-24T02:04:28.0868988Z ClientToServer len=162 type=hello
2026-12-24T02:04:28.6510309Z ServerToClient len=268 type=welcome
2026-12-24T02:06:22.0516572Z ClientToServer len=156 type=hello
2026-12-24T02:06:22.5712891Z ServerToClient len=261 type=welcome
2026-12-24T02:06:24.2473056Z ServerToClient len=176 type=joined
2026-12-24T02:07:59.5911536Z ServerToClient len=176 type=styled_chat
2026-12-24T02:08:00.1212189Z ClientToServer len=68 type=channel_chat
2026-12-24T02:08:00.1881582Z ServerToClient len=109 type=joined
```

The client also sent `pose_motion` and received `poses_moving` batches (10 samples,
max gap 1.0s) before exiting after ~25s. The exit was a client-side crash/exit, not a
proxy failure; no proxy frames were dropped or mishandled.

Screenshots:
- `%TEMP%\opencode\live-lab\proxyproof\screenshots2\login-form-1.png`
- `%TEMP%\opencode\live-lab\proxyproof\screenshots2\password-filled-1.png`
- `%TEMP%\opencode\live-lab\proxyproof\screenshots2\world.png`

No proxy fix was required; no regression occurred.
