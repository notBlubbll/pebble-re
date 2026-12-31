# Sparring dummy: health, knockback, death and respawn

Committed on `main` as `b8ae8ad` ("Sparring dummy: health, knockback, death and respawn"), parent `dae1c9e`. Not pushed.
Repo: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`.

## Files changed

- `src/ZnwPbServer.Core/Features/SparringDummyMotion.cs` (new): the pure body - health, knockback integrator, wall/floor clamp, rest + return timer, glide back, `Alive`/`Dying`/`Waiting` phases.
- `src/ZnwPbServer.Core/Features/HubSparringDummy.cs`: owns the body, adds `Hit`, `ResetBody`, `Health`, `NextFrame()`, `DiedFrame()`, `RespawnedFrame()`; keeps `PoseMotionFrame()`/`ResetMotion()` for the existing tests and the increasing `motion` counter.
- `src/ZnwPbServer.Core/Server/GameServer.Features.cs`: `RelayPlayerHit` feeds the hit to the dummy after the unchanged `player_hurt` relay.
- `src/ZnwPbServer.Core/Server/GameServer.SparringDummy.cs`: passes `hub.pvpArena` to the dummy, exposes `SparringDummyHealth`, the loop now sends `dummy.NextFrame()` instead of `dummy.PoseMotionFrame()`, logs the death and the respawn, resets the body on sign-in.
- `src/ZnwPbServer.Core/Config.cs`: six new keys on `HubSparringDummyProfile` plus validation.
- `profiles/dev.json`: the six keys with explicit values (profiles/prod.json untouched, still disabled).
- `tests/ZnwPbServer.Tests/SparringDummyMotionPureTests.cs` (new): pure tests, called at `tests/ZnwPbServer.Tests/Program.cs:1933`.
- `tests/ZnwPbServer.Tests/Program.cs`: `RunHubSparringDummyChecksAsync` extended for death/respawn/kill credit/announcement.
- `README.md`: sparring dummy section updated.

## Design

### Pure class (`SparringDummyMotion`, `src/ZnwPbServer.Core/Features/SparringDummyMotion.cs`)

- State: `Position` (feet, double[3]), `Velocity` (blocks/s), `Health`, `MaxHealth`, `Phase` (`Alive`, `Dying`, `Waiting`), `Returning`, `_restSeconds`, `_waitSeconds`.
- `Hit(double damage, double[]? from)` (`SparringDummyMotion.cs:102`): while `Alive`, `Health = max(0, Health - damage)`; if 0 -> `Phase = Dying`, velocity zeroed. Otherwise velocity is set to the impulse:
  `direction = normalize(position.xz - from.xz)` (0 if degenerate), `vx = direction.x * knockbackHorizontal`, `vy = knockbackUp`, `vz = direction.z * knockbackHorizontal`. A hit from the dummy's own spot uses `(0, 0, -1)` (north, z-). A new hit restarts the knockback.
- `Step(double dt)` (`SparringDummyMotion.cs:155`): while `Waiting`, `_waitSeconds += dt` and `Reset()` once `>= respawnSeconds`; while `Alive`, `StepBody(dt)`:
  - while `Returning`: move straight toward the post by `returnSpeed * dt`, snap to the post and stop when within one step; stays clamped to `hub.pvpArena`.
  - else: if airborne (`y > floor` or `vy > 0`) `vy -= knockbackGravity * dt`; integrate `position += velocity * dt`; clamp to `hub.pvpArena` (floor = box min y = 65, walls = box min .. box max - 0.01, ceiling = box max y - 0.01; the moving component into a wall is zeroed); on the floor bleed horizontal speed by `GroundFriction = 10 blocks/s^2` (`SparringDummyMotion.cs:37`).
  - when on the floor, `vy == 0` and horizontal speed `<= RestSpeed = 0.05`, it is at rest: `_restSeconds += dt`; after `returnSeconds` and if not at the post, `Returning = true`.
  - Floor/walls come from `_profile.Hub.PvpArena` (`BoxProfile`, min inclusive / max exclusive); without one the dev box `{1,65,98}..{31,69,127}` is used. `BoxMargin = 0.01` keeps the feet strictly `< max` so `Pvp.HitAllowed` / `BoxProfile.Contains` stay true and later hits are not dropped.
- Chosen return: **glide** (not snap): `returnSpeed` blocks/s from where it landed straight to `feet` (`double[]` post), snapping exactly to the post when within one step.

### Config (`src/ZnwPbServer.Core/Config.cs`)

New keys on `HubSparringDummyProfile` (defaults in code, all explicit in `profiles/dev.json`):

| key | default |
| --- | --- |
| `health` | `20.0` |
| `knockbackHorizontal` | `6.0` |
| `knockbackUp` | `4.5` |
| `knockbackGravity` | `20.0` |
| `returnSeconds` | `4.0` |
| `returnSpeed` | `3.0` |

Validation in `ServerProfile.Validate` (`Config.cs:444-455`): health `> 0`, knockback horizontal/up `0..1000`, gravity `> 0`, returnSeconds `0..3600`, returnSpeed `> 0`.

### Hit hook (one place)

`src/ZnwPbServer.Core/Server/GameServer.Features.cs:862-864`, right after the existing `player_hurt` `Send` and `target.LastAttacker = state.Id`:

```csharp
if (target.IsSparringDummy && _sparringDummy is { } dummy && ReferenceEquals(_sparringDummySession, target))
    dummy.Hit(damage.Value, origin);
```

The relay itself (`player_hurt` to the target only, same validation, same `Pvp.HitAllowed`) is unchanged.

### `motion` field: kept as the increasing counter

Examined `runtime\logs\server-20261230-160313-138.log` (the lab run with a real victim hit at `00:09:06.761` and knocked back from `00:09:07.687` to `00:09:08.4`). The victim's `motion` values are not a velocity: they are `(milliseconds << 48) + flags` and grow with elapsed time whether the client is standing or sliding:

- `15639875605965111296` = `55564 << 48 + 0xD90000`, next `15658734429404725248` = `55631 << 48 + 0xD90000`: delta `18858823439613952 = 67 << 48` over 67 ms, standing at `[14.016905,65.0,112.45819]`.
- Before the hit: deltas `18577348462903296 = 66 << 48` and `18858823439613952 = 67 << 48`.
- During the knockback slide (`[15.08116,65.0,112.234474]` etc., ~7 blocks/s) the deltas are the same time-proportional sizes (`14636698788954112 = 52 << 48`, `18577348462903296 = 66 << 48`), and the value keeps increasing monotonically through standing, knockback and rest.
- Low 48 bits are small flags (`0xD90000`, `0xEE0000`, `0x41000EE0000`), constant while standing.

So there is no velocity encoding to derive; the dummy keeps its documented counter: `motion = 1 << 63 + n * (1 << 8)` (`HubSparringDummy.FirstMotion` / `MotionStep`, `NextFrame()` in `HubSparringDummy.cs:107` advances it). `pose_motion` frames carry the simulated `position` each tick; `HubSparringDummy.PoseMotionFrame(double[] feet, double yaw, ulong motion)` builds them.

### Loop and death/respawn (`GameServer.SparringDummy.cs`)

`SparringDummyLoopAsync` calls `var frame = dummy.NextFrame();` once per `poseSeconds` tick:

- `Alive`: steps the body by `poseSeconds`, returns `pose_motion` at the simulated position.
- `Dying`: `BeginWaiting()` and returns `{"type":"died","cause":"unknown"}` once.
- `Waiting`: steps the respawn timer; returns null (no `pose_motion`, ping continues) until `respawnSeconds` have passed, then `Reset()` and returns `{"type":"respawned"}`; the next tick poses at the post again.
- The frames go through `FeedFrame` -> `HandleMessage`, the normal handler.
- The loop logs `sparring dummy znwdummy: died; respawning in 5 s` and `sparring dummy znwdummy: respawned at its post`.
- On sign-in: `dummy.ResetMotion(); dummy.ResetBody();` (full health, at the post, alive).

The death path needs nothing extra from the virtual session: `case "died"` at `GameServer.Handle.cs:391-417` only needs `state.Joined`, `state.Realm`, `state.Pos` (set by the last pose); it sets `state.Dead`, `DiedInArena` (true - the death spot is inside the box), `CreditKill` (`player_slain` to `LastAttacker`, which `RelayPlayerHit` set), and `AnnounceDeath` (`error` `"znwdummy died (unknown)"` to the other sessions in the Hub). `respawned` (lines 418-442) clears `Dead`, consumes `DiedInArena`, arms the arena snap (`ArmArenaSnap`) and delivers the arena notice; the dummy's next pose at the post is inside the arena, so `ArenaSnapOnPose` clears the snap and logs `arena snap: znwdummy is in the arena at [...]` - no position is forced on the dummy.

## Frame sequence on a lethal hit

1. Attacker sends `player_hit {target: dummyId, hit:{damage, from}}` -> server sends `player_hurt {realm, by, hit}` to the dummy's virtual connection (unchanged) and calls `dummy.Hit(damage, from)`.
2. On the next pose tick (<= `poseSeconds`), the dummy feeds `{"type":"died","cause":"unknown"}` (C>S).
3. Server handling (`HandleMessage` `case "died"`): `state.Dead = true`; `DiedInArena = true`; `CreditKill` -> `player_slain {victim: znwdummy, by: attacker}` to the attacker; `AnnounceDeath` -> `error {"message":"znwdummy died (unknown)"}` to every other session in the Hub; server log `death znwdummy (73cf9b1e31de45200b853b5f90cbf900) cause=unknown realm=hall` and `arena death: znwdummy at [...] respawns in the PvP arena`.
4. For `respawnSeconds` (5): no `pose_motion` frames from the dummy; `ping` continues.
5. Then the dummy feeds `{"type":"respawned"}` (C>S): `state.Dead = false`, the arena snap is armed by the normal handler, the post pose is inside the arena so the snap clears.
6. Next pose tick: `{"type":"pose_motion","position":[13.5,65,112.5],"yaw":0,"motion":...}` and normal posing resumes; health is back at `health` (20).

## Tests

### Pure tests (`tests/ZnwPbServer.Tests/SparringDummyMotionPureTests.cs`, called at `Program.cs:1933`)

- Profile defaults: health 20, knockbackHorizontal 6, knockbackUp 4.5, knockbackGravity 20, returnSeconds 4, returnSpeed 3.
- Start state: at the post, alive, full health, floor y 65.
- A hit subtracts its damage (`20 -> 15`) and sets the velocity away from the attacker (west when hit from the east, up 4.5).
- Per-tick knockback: stays inside `hub.pvpArena`, rises above y 65, stays below the arena top, pushes away (x < post x), lands on the floor at y 65, comes to rest (velocity zero).
- Stays where it landed for `returnSeconds`, then `Returning` starts, glide stays inside the box, returns exactly to the post and stops.
- Degenerate direction: a hit from the dummy's own spot pushes north (z-).
- East wall (`x` max) and north wall (`z` min) with a 50 blocks/s impulse: never leaves the box, stops at `max - BoxMargin` / `min`.
- Health per hit: 20 -> 15 -> 10 -> 5 -> 0 (`Dying`), extra hit while dying ignored, health stays 0; overkill 999 clamps at 0.
- Frame state machine through `HubSparringDummy.NextFrame()`: alive -> `pose_motion`; non-lethal hit -> `pose_motion` with health 15; lethal hit -> `Dying` -> one `{"type":"died","cause":"unknown"}` -> `Waiting` with 24 null ticks (5 s at 0.2 s) -> one `{"type":"respawned"}` -> pose at the post; full sequence test checks exactly one `died`, 24 nulls, one `respawned`, then `pose_motion`.
- `profiles/dev.json` has health 20, knockbackHorizontal 6, knockbackUp 4.5, knockbackGravity 20, returnSeconds 4, returnSpeed 3.

### Integration tests (`RunHubSparringDummyChecksAsync` in `tests/ZnwPbServer.Tests/Program.cs`)

The existing in-process dummy server test (own server, `hub.sparringDummy.enabled = true`, `respawnSeconds = 0.5`) now also checks:
- after the first hit of 5: still alive at health 15 (previous check adapted from "never dies");
- 3 more hits of 5 (total 20 >= health): the session reports `Dead == true` with `SparringDummyHealth == 0` and 3 more `player_hurt` on the virtual connection;
- the attacker receives `player_slain` naming the dummy as victim;
- the attacker receives the `error` announcement containing `znwdummy died`;
- after `respawnSeconds`: `Dead == false`, full health, position back at `[13.5, 65, 112.5]`, same session;
- then the existing dropped-session re-sign-in check still passes.

### Commands and totals

- `dotnet build ZnwPbServer.slnx -c Release` -> `Build succeeded.`, `9 Warning(s)`, `0 Error(s)` (the 9 warnings are pre-existing in `tests/ZnwPbServer.Tests/Program.cs`).
- `ZNW_TEST_PURE_ONLY=1 dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release --no-build` -> `pure tests only: all passed`.
- `dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release --no-build` (with `ZNW_SQL_PASSWORD` from the User environment, baseline 1251 passed) -> verbatim final line: `1256 passed, 0 failed` (exit 0). Output saved at `C:\Users\User\AppData\Local\Temp\opencode\user-launch\server-tests-dummyreaction.log`.
- All 19 `sparring dummy:` lines in the run are `ok`, including:
  - `ok   sparring dummy: one hit of 5 leaves it alive at health 15`
  - `ok   sparring dummy: total damage >= health makes its session report died (Dead, health 0)`
  - `ok   sparring dummy: the death credits the kill to the attacker (player_slain)`
  - `ok   sparring dummy: the death is announced to the Hub as an error notice`
  - `ok   sparring dummy: after respawnSeconds it is alive again, at full health, at its post`
  - `ok   sparring dummy: a dropped session signs in again after respawnSeconds`

## Needs a live check (after publishing to build\dev and restarting)

- The running `build\dev` server was not touched or stopped; none of this has been seen with a real 2301 client yet.
- In a live run with a real client hitting the dummy: that the dummy visibly slides/knocks back and glides back on the client (other clients receive `poses_moving` with the simulated positions), that the hurt effect is only on real clients and the dummy's poses are smooth enough at 0.2 s per tick, and that after 4 hits of 5 the client shows the kill credit (`player_slain`), the `znwdummy died (unknown)` notice and the dummy back at its post after 5 s.
- The server logs to look for after a live lethal hit: `sparring dummy znwdummy: died; respawning in 5 s`, `death znwdummy (...) cause=unknown realm=hall`, `arena death: znwdummy at [...] respawns in the PvP arena`, `arena snap: znwdummy is in the arena at [...]`, `sparring dummy znwdummy: respawned at its post`.
