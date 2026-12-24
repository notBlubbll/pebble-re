# Chat channels (server-side, packet-driven)

## Verified state (2026-12-24)

Two different things have been called "channels"; they are separate features.

### (a) The client's built-in chat modes — what the user actually meant (znw `836593d`)

Per the user (2026-12-24), "channels" = the chat modes behind the client's chat button at the
bottom left: Global chat ("everyone online reads it"), Friends chat ("only your friends read
it"), and "this world only", cycled by clicking. The mode travels in the packet: the
`channel_chat` frame carries `global` / `friends` booleans. The server maps them (`friends` ->
friends, `global` -> everyone online, neither -> same realm), and a fix landed so a friends
message is delivered with `global=false` (znw `836593d`, "channels: a friends message is
delivered with global=false", 11:28).

The proof with the real button on real clients was driven today by the other session
(screenshots `%TEMP%\opencode\cc-verify\ui-shots\30-chat-before-click.png`, `32-mode-1.png`,
`32-mode-2.png`, `32-mode-3.png`, `33-both-in-hub.png`, `34-c2-in-hub.png`, `35-c1-state.png`,
`36-c2-state.png`, `37-c1-after-local.png`). From the lab log
`%TEMP%\opencode\live-lab\ui4\logs\server-20261224-105952-320.log` — two real clients, `uif`
(home 11:00:44.669 / hall 11:10:07.904) and `uifb` (home 11:01:53.942 / hall 11:12:42.369) —
verbatim:

- Mode Global: `11:05:35.885 C>S {"type":"channel_chat","text":"mode test 0","global":true,...}`
  -> `11:05:35.891/.894 S>C styled_chat "mode test 0" "global":true` (gold + plain = both
  clients) while the two clients were in different homes.
- Mode "this world only": `11:08:44.548 C>S {"type":"channel_chat","text":"mode test 1","global":false,...}`
  -> `11:08:44.551 S>C styled_chat "global":false` (one copy) while the clients were in different
  homes; after both were in the hall, `11:13:07.320 C>S {"type":"channel_chat","text":"local line with both inn the hubb","global":false,...}`
  -> `11:13:07.325/.328 S>C styled_chat "global":false` (two copies).
- Mode Friends: `11:08:58.323 C>S {"type":"channel_chat","text":"mode test 2","global":false,"friends":true,...}`
  -> `11:08:58.364 S>C styled_chat "global":true ..."friends":true` (one copy).
- Back to Global: `11:09:12.233 C>S {"type":"channel_chat","text":"mode test 3","global":true,...}`
  -> `11:09:12.236/.239 S>C styled_chat "global":true` (gold + plain).

**Not fully evidenced**: the ui4 lab started 10:59:52 and the friends fix `836593d` landed 11:28,
so this log predates the fix — a post-fix friends delivery carrying `global=false` appears in no
log checked today. The recipient set per mode is also not evidenced (the log shows delivery
counts, not which player received which copy); the single-copy friends delivery at 11:08:58 is
consistent with friends-only delivery, but the two clients' friend relation is unknown.

### (b) The text-command channels — an agent's invention, NOT requested (znw `55c5674`, pebble-re `4d6d6c8`)

`/join trade`, `/trade <text>` (dot forms `.join` / `.trade` work the same), the `[Trade] ` /
`[Help] ` / `[Staff] ` prefixes and the staff/help channels were built by an agent; the user did
not ask for them. **Keep or remove is the user's decision.** They work in both command forms
(znw `55c5674`; Python parity pebble-re `4d6d6c8` / `aa31133`) and were proven live with two real
clients (`cha`, `chb`), log `%TEMP%\opencode\live-lab\chproof\logs\server-20261224-093948-305.log`,
verbatim:

- `09:42:58.463 C>S {"type":"channel_chat","text":".join trade",...}`; then
  `09:43:35.400 C>S {"type":"channel_chat","text":".trade hello from A",...}` ->
  `09:43:35.405 S>C styled_chat "text":"[Trade] hello from A"` delivered ONCE (before B subscribed).
- `09:44:44.933 C>S .trade second from A` -> `09:44:44.935/.937 S>C styled_chat "[Trade] second from A"`
  twice (both clients after B subscribed).
- `09:45:28.319 C>S (chb) .trade hi A from B` -> `09:45:28.321/.324 S>C styled_chat "[Trade] hi A from B"` twice.
- Staff refusal: `09:45:55.456 C>S {"type":"channel_chat","text":".staff secret",...}` and ZERO
  `[Staff]` frames anywhere in that log.

`.help` and `.leave` were NOT confirmed in that run (the typed lines did not reach the server
while the user was interacting with the test window).

## Summary
Implemented six chat channels (local, global, trade, help, friends, staff) purely server-side using existing packets. No client change.

## C# (znw)
- NEW file `src/ZnwPbServer.Core/Server/GameServer.Channels.cs` with `TryChannelCommand`, `SpeakChannel`, `ChannelChat` (legacy wrapper), channel validation/subscription state.
- Minimal hooks in `GameServer.Handle.cs` (slash intercept + plain chat routing) and `GameServer.Social.cs`/`GameServer.cs` (session defaults).
- Tests added to `tests/ZnwPbServer.Tests/Program.cs`: 681 passed, 0 failed (ZNW_TEST_DATABASE=znwtest_channels).

## Python parity (pebble-re)
- `_re/server.py`: state defaults, `try_channel_command`, `try_feature_command`, `speak_channel`, slash/plain integration. Targeted test passes.

## Visual marker
Short tag prefix in text for channels without client-side distinction: `[Trade] `, `[Help] `, `[Staff] `. Global/local/friends keep existing `global`/`friends` flags. `look` always included.

## Commands
`/<channel> <text>`, `/join`, `/leave`, `/channel` (alias `/ch`), `/channels` (alias `/chlist`). Both `/` and `.` prefixes work (the clientside slash-prefix mod sends `.x` for a typed `/x`; `try_feature_command` mirrors C# `TryFeatureCommand`). `.join <name>` subscribes to a known channel only when `resolve_local_realm` finds no realm of that name; otherwise `.join` stays the realm join. `/world` maps to local.

## Landed hashes
- znw origin/main: 76504c6 (channels)
- pebble-re origin/main: dd6fd98 (parity) then later merges.

## Live proof

**Superseded (2026-12-24)**: this early run had no delivery because the typed command never
reached the server; the two-client join/speak/staff-refusal proof above (chproof lab, 09:39)
replaces it.

Lab: port 49284, web 49286, log `C:\Users\User\AppData\Local\Temp\opencode\live-lab\channels\logs\server-20261224-030024-703.log`.
- Client `ppp` signed in and joined trade; screenshot `C:\Users\User\AppData\Local\Temp\opencode\probe\liveP2\shots\command-_trade_hello_from_ppp.png`.
- Server log shows hello/welcome for ppp but no `[Trade]` styled_chat frame was emitted (the typed command was not submitted to the server in this run); wire-level tests (681/0) cover delivery instead.
- Two-client simultaneous proof not completed in this run due to sign-in flakiness and client exit; no changes to user game (pid 1184).
