# Chat channels (server-side, packet-driven)

## Summary
Implemented six chat channels (local, global, trade, help, friends, staff) purely server-side using existing packets. No client change.

## C# (znw)
- NEW file `src/ZnwPbServer.Core/Server/GameServer.Channels.cs` with `TryChannelCommand`, `SpeakChannel`, `ChannelChat` (legacy wrapper), channel validation/subscription state.
- Minimal hooks in `GameServer.Handle.cs` (slash intercept + plain chat routing) and `GameServer.Social.cs`/`GameServer.cs` (session defaults).
- Tests added to `tests/ZnwPbServer.Tests/Program.cs`: 681 passed, 0 failed (ZNW_TEST_DATABASE=znwtest_channels).

## Python parity (pebble-re)
- `_re/server.py`: state defaults, `try_channel_command`, `speak_channel`, slash/plain integration. Targeted test passes.

## Visual marker
Short tag prefix in text for channels without client-side distinction: `[Trade] `, `[Help] `, `[Staff] `. Global/local/friends keep existing `global`/`friends` flags. `look` always included.

## Commands
`/<channel> <text>`, `/join`, `/leave`, `/channel` (alias `/ch`), `/channels` (alias `/chlist`). `/world` maps to local.

## Landed hashes
- znw origin/main: 76504c6 (channels)
- pebble-re origin/main: 5b0e306 (parity) then later merges.

## Live proof
Not completed in this run due to client launch environment (native mod DLL lock from user game pid 1184 and mod overlap). Wire-level tests cover delivery.
