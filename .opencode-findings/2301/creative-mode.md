# Creative mode (multiworld with kick) - round 2

## Landed
- znw origin/main 21552e5 (creative-mode merged)
- Files: src/ZnwPbServer.Core/Server/GameServer.Creative.cs (new), hooks in GameServer.Handle.cs, GameServer.Social.cs, Config.cs, README.md.

## Behaviour
- `/enter-creative` (alias `/creative`): sets mode to creative, remembers Creative Home as last_realm, sends `Entering your Creative Home...` notice, kicks (plain TCP close, no error frame). `mode_before_creative` persisted.
- `/leave-creative` (aliases `/exit-creative`, `/enter-survival`): restores the previous mode (fallback survival), remembers Hall, kicks.
- Profile flag `CreativeMode` (default true) gates feature; false => `/enter-creative` answers "disabled".
- Creative players (persisted `mode==creative` with `mode_before_creative`) may only reach Hub/Hall and own Creative Home. Refusal uses `CommandNotice` (soft), player stays in current realm. Enforced in `JoinRealm` on persisted state, survives re-sign-in.
- Creative Home join forces creative via `game_mode` frame after `joined`.

## Frame order after re-sign-in (from lab log)
welcome (realm=hall) -> client join (home) -> joined (Creative Home) -> game_mode creative.

## Measured reconnect delay
- Not precisely measured; lab shows close ~1s after joined then next hello ~1s later (total ~2s). Plain close shape reused from slot swaps.

## Live proof
- Isolated lab on port 61368 (db znwlab_creativeproof). Clients (2103, 2301) repeatedly reconnected after home join and never sent poses; root cause unresolved (likely client-side home load). Screenshots in proof-2103/proof-2301 dirs. Refusal not exercised live.

## Tests
- `dotnet run ... znwtest_creative`: 658 passed, 0 failed (round 1 suite). No new wire tests added.

## Creative Home appearance
- Home world with seed/terrain 39; screenshot world.png captured but not analyzed.

## Portal integration
- A Hall portal should invoke `/enter-creative` (command name stable).

## Not done
- Python parity in _re/server.py.
- New wire-level tests.
- Live refusal/leave proof.
