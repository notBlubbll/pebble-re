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
- Kick form: ReconnectClient uses AbortWithReset (plain TCP close with linger 0, no preceding error frame), matching the existing rejoin flow; research confirms this is the form the client auto-recovers from.
- Re-sign-in: welcome always Hall (welcome.player.realm = Hall); AutoRealm moves to remembered realm (WelcomeRealm -> ResolveRememberedRealm -> last_realm). game_mode frame is sent after the joined for the Creative Home (JoinRealm nowCreative block calls SetPlayerMode after sending joined).
- Refusal is enforced server-side on join, independent of client mode.
- Reconnect delay: not measured (isolated client sign-in failed due to missing web API on the C# stack); implementation reuses the same close shape as slot swaps which the client already recovers from.

## Live proof
- Isolated server started on port 28999 (profile creativeproof, db znwcreative_proof). Throwaway client sign-in did not complete (no account file; C# stack has no web API), so screenshots of Hall/Creative Home/refusal were not captured. Hall-before/after not available.

## Not done
- Python parity in _re/server.py (skipped, time).
- Wire-level tests not added; existing suite unchanged and green (658 passed).
