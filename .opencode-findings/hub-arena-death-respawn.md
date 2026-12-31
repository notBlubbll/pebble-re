# Hub arena: a death in the arena respawns in the arena

Repo: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`
Commit: `a32f8c4` — "Hub arena: a death in the arena respawns in the arena" (not pushed)

## What changed

- **`src/ZnwPbServer.Core/Server/GameServer.cs`**
  - `ClientSession.DiedInArena` (bool) and `ClientSession.DeathFeet` (the pose of that death).
  - `GameServer.RespawnedInArenaNotice = "Back in the PvP arena."` next to `ArenaLandingNotice`.
  - Pure decision functions:
    - `GameServer.DeathInArena(RealmRef? realm, double[]? feet, BoxProfile? arena)` — true only for OUR Hub (`realm is { IsHub: true }`) with a non-null arena box and a finite pose inside it, reusing `Pvp.Inside` (the same `hub.pvpArena` box the PvP relay enforces).
    - `GameServer.HubRespawnLanding(...)` — returns `ArenaLanding` for an arena death, else `DefaultHubSpawn`.
- **`src/ZnwPbServer.Core/Server/GameServer.Handle.cs`**
  - `died`: records `DiedInArena` / `DeathFeet` from `state.Realm` and `state.Pos`; for an arena death also prepares `state.Landing = HubArrival(ArenaLanding)` and `state.LandingNotice = RespawnedInArenaNotice` (like `.arena`). Logs `arena death: ... respawns in the PvP arena`. Non-arena deaths behave as before.
  - `respawned`: for an arena death in OUR Hub, consumes the flag, clears the prepared landing, arms `ArenaSnap` (`ArmArenaSnap(state, deliverNotice: false)`), delivers `RespawnedInArenaNotice`, and logs `arena respawn: ... is snapped back into the PvP arena`.
- **`src/ZnwPbServer.Core/Server/GameServer.Social.cs`**
  - `JoinRealm`: consumes `DiedInArena` for the next join. For a Hub join it treats it as the respawn (`state.Dead = false`, `state.Landing = HubArrival(ArenaLanding)`, `state.LandingNotice = RespawnedInArenaNotice`, `ArmArenaSnap`), and bypasses the duplicate-join early return so a re-join of the same Hub is processed. The landing is cleared once the notice is delivered. A join of any other realm clears the flag and landing.
  - `.arena`/`.pvp` and `.spawn` clear the pending arena-death respawn. `.spawn` clears the prepared arena landing so the way out cannot be hijacked back into the arena.
- **`src/ZnwPbServer.Core/Server/GameServer.Rejoin.cs`**
  - `HubLandingLocation` returns `HubArrival(ArenaLanding)` while `DiedInArena` is set (covers `get_progress` on the same session even though the last realm was the Hub).
  - `LoadLanding` resets `DiedInArena` / `DeathFeet` on sign-in.
- **`src/ZnwPbServer.Core/Server/GameServer.World.cs`**
  - `RequestHubLanding`: when `DiedInArena` and in OUR Hub, uses the arena landing/notice and arms `ArenaSnap` before persisting (so `pending_landing`/`pending_notice`/`pending_snap` carry it across a forced sign-in), and consumes the flag.
  - `ApplySlotFrames`: clears the arena-death respawn state with the other landing state.
- **`tests/ZnwPbServer.Tests/HubArenaPureTests.cs`**
  - New pure `ArenaRespawn()` group (called from `Run()`): notice constant; feet inside the box (Hall alias and `zhub`) -> `ArenaLanding`; plaza, wall tops, below the floor -> `DefaultHubSpawn`; real Hall / another realm -> spawn; null feet, null realm, non-finite pose, null box -> spawn.

## Build and tests

- `dotnet build ZnwPbServer.slnx -c Release`: `Build succeeded.` (`0 Warning(s)`, `0 Error(s)`).
- `dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release` (with `ZNW_SQL_PASSWORD` from the User environment):
  - exit code `0`
  - `1232 passed, 0 failed`

## Not verified without a live run

- The end-to-end client behaviour (actual client sending `died` in the arena and then pressing Respawn, and the client performing the `ArenaSnap` pose marker) was not exercised live; no client was launched and the running `build\dev\ZnwPbServer.exe` was not touched or republished.
- The server code paths (`JoinRealm` re-join, `respawned`, `RequestHubLanding`, `HubLandingLocation`) were verified by build + pure tests only; no integration test was added for the wire sequence.

## Deviations / notes

- The arena-death respawn is kept on the session only (as requested), not persisted in the player record; a reconnect that replaces the session without going through `JoinRealm`/`RequestHubLanding`/`respawned` on the same session would lose it. In the dev log the respawn happens on the existing connection (no new `hello` between `died` and the Hall re-join), which the implementation covers.
- `JoinRealm` now clears `state.Dead` for the arena-respawn join so the player is not left marked dead after the server-pushed re-join.
