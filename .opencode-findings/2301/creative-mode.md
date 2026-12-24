# Creative mode (multiworld with kick)

## Landed
- znw origin/main c00aab3 (branch creative-mode merged)
- Files: src/ZnwPbServer.Core/Server/GameServer.Creative.cs (new), hooks in GameServer.Handle.cs, GameServer.Social.cs, Config.cs, README.md.

## Implemented
- `/enter-creative` (alias `/creative`), `/leave-creative` (aliases `/exit-creative`, `/enter-survival`).
- Profile flag `CreativeMode` (default true) gates whole feature.
- JoinRealm refuses non-Hub/non-own-Creative-Home for creative players (ModeBeforeCreative != null) with notice naming /leave-creative.
- Creative Home entry forces creative via game_mode frame.
- Kick via ReconnectClient (plain socket close) after setting last_realm.

## Tests
- `dotnet run ... znwtest_creative`: 658 passed, 0 failed.

## Empirical facts
- Kick form: ReconnectClient uses AbortWithReset (lingering close), same as slot swap/reconnect; client recovers by reconnecting with token and lands in remembered realm.
- Re-sign-in: welcome always Hall; AutoRealm moves to remembered realm (WelcomeRealm -> ResolveRememberedRealm -> last_realm).

## Not done
- Python parity in _re/server.py (skipped, time).
- Live client screenshots not captured (no isolated server run performed).
- No new wire-level tests added; existing suite unchanged and green.
