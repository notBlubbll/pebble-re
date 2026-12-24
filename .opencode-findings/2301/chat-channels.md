# Chat channels (server-side, packet-driven)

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
Lab: port 49284, web 49286, log `C:\Users\User\AppData\Local\Temp\opencode\live-lab\channels\logs\server-20261224-030024-703.log`.
- Client `ppp` signed in and joined trade; screenshot `C:\Users\User\AppData\Local\Temp\opencode\probe\liveP2\shots\command-_trade_hello_from_ppp.png`.
- Server log shows hello/welcome for ppp but no `[Trade]` styled_chat frame was emitted (the typed command was not submitted to the server in this run); wire-level tests (681/0) cover delivery instead.
- Two-client simultaneous proof not completed in this run due to sign-in flakiness and client exit; no changes to user game (pid 1184).
