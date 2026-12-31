# 2301 Home teleport / Creative Home leave fix

Commit: `dae1c9ecce4ef9c823339bb6411fb6933c864516`
Message: `2301 clients: no coordinate teleported on a Home entry; .hub from the creative world is a pushed join`

Staged and committed only `src/`, `tests/` and `README.md` (the pre-existing untracked `.opencode-findings/hub-sparring-dummy.md` was left alone). Not pushed. The dev server under `build\dev` was not touched.

## Verification

- Build: `dotnet build ZnwPbServer.slnx -c Release` -> `0 Error(s)` (9 warning(s), pre-existing nullable warnings).
- Full suite: `dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release --no-build`
  - Before: `1228 passed, 17 failed` (log `%LOCALAPPDATA%\Temp\opencode\user-launch\server-tests-realmfix.log`)
  - After: `1251 passed, 0 failed` (log `%LOCALAPPDATA%\Temp\opencode\user-launch\server-tests-realmfix-1.log`)
  - Verbatim final line: `1251 passed, 0 failed`

## Why the 17 failures happened

Two independent causes:

1. **Real test expectations still describing the old reconnect protocol for 2301**
   - The block inside `RunCreativeHomeSuperflatChecks` that entered the Creative Home through
     `switch_test_realm` then sent `join` for a book dimension. Before this change that join
     hit the creative-slot slot switch (`RequestSlotSwap`), so no `joined` came back and the
     old test called that "refused". With the in-process normal-slot switch the join is
     completed on the same connection, which left the test outside the Creative Home for its
     following `/gamemode`, `/survival`, handshake-out, and `.enter-creative` checks. That
     cascade produced 8 of the failures.
   - **Choice on the "refused" guarantee:** I did **not** re-add a refusal in `JoinRealm`.
     The refusal is already intentionally gone in this repository: commit
     `266d0ee` ("sign-in resumes the last world; creative mode no longer refuses worlds
     (2026-12-27)") removed it, and `RunCreativeModeChecks` still asserts
     `creative mode: an ordinary dimension join from the Creative Home is not refused`.
     The README bullet saying a creative player is "refused with a notice naming
     `/leave-creative`" was stale (blamed to `1a963ea`, 2026-12-24, never updated by
     `266d0ee`). The new in-process leave is exactly the requested behavior ("switches the slot
     in process and continues with the pushed join on the same connection"), so the correct
     fix is to test the in-process leave and correct the stale README bullet.
2. **Test-client stream desynchronisation**
   - `WireClient.ReceiveUntilAsync(m => false, 400 ms)` drains with a per-frame cancellable
     read. When the timeout fired after reading part of a frame, `ReadFrameAsync` discarded the
     partial header/body bytes, so every later read on that connection was misaligned (the
     `inventory:` `.home`/`.hub`, `.arena`, and connection checks then failed randomly, and
     differed between runs).
   - Fixed in the test client by keeping partial header/body state between calls
     (`tests\ZnwPbServer.Tests\Program.cs`, `WireClient.ReadFrameAsync`). No server code was
     changed for this.

## Code changes beyond tests

- No new server behavior was added beyond the already-present working-tree change in:
  - `src/ZnwPbServer.Core/Features/VirtualPortals.cs` (portal `teleport` uses `SendTeleportFor`)
  - `src/ZnwPbServer.Core/Server/GameServer.Arrivals.cs` (`TakesCoordinateTeleport`,
    `CoordinateTeleportFrame`, `SendTeleportFor`)
  - `src/ZnwPbServer.Core/Server/GameServer.Handle.cs` (pending arrival uses `SendTeleportFor`)
  - `src/ZnwPbServer.Core/Server/GameServer.Social.cs` (`SendTeleportFor` in teleport commands;
    `JoinRealm`/`SwitchSlotForJoin` use `JoinSlotSwitch`/`SlotSwitchInProcess`)
  - `src/ZnwPbServer.Core/Server/GameServer.Creative.cs` (`SlotSwitchInProcess`,
    `JoinSlotSwitch`, `JoinReconnectsForSlot`)
- `README.md`: added the two requested "Since 2026-12-31" notes' behavior (already in the working
  tree) and corrected the stale creative-mode bullet to state that joins are not refused since
  2026-12-27.
- No refusal branch was added to `JoinRealm`; `JoinSlotSwitch`'s `"normal"` branch intentionally
  applies to any world the player leaves the Creative Home for.

## Tests changed (one line each)

- `RunCreativeHomeSuperflatChecks` (`tests\ZnwPbServer.Tests\Program.cs`, around line 8228):
  replaced `portal: a join of another world is refused inside the Creative Home` with
  `portal: a join of another world inside the Creative Home leaves it in process`, plus checks
  that no re-sign-in trigger is sent, survival progress is served in process, and the record ends in the normal slot in survival with no mode to restore; then `.home` returns to the Home and the handshake re-enters the Creative Home before the existing `/gamemode`, `/survival` and handshake-out checks.
- `WireClient.ReadFrameAsync` (`tests\ZnwPbServer.Tests\Program.cs`, around line 9038): keeps a
  partially read frame between calls so a timed-out drain does not desync the test connection.
- No other test expectations were changed; the remaining 2301 `.leave-creative` / `.enter-creative` /
  handshake-out checks still assert the reconnect path (profile `CreativeInProcess` is false),
  and the older-build tests (`RunCreativeModeChecks` signs in without a 2301 build) keep the
  reconnect behavior.
