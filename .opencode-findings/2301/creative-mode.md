# Creative mode (multiworld with kick) - final

## Landed
- znw origin/main 21552e5 (creative-mode merged)
- Files: src/ZnwPbServer.Core/Server/GameServer.Creative.cs (new), hooks in GameServer.Handle.cs, GameServer.Social.cs, Config.cs, README.md.

## Behaviour
- `/enter-creative` (alias `/creative`): sets mode to creative, remembers Creative Home as last_realm, sends `Entering your Creative Home...` notice, kicks (plain TCP close, no error frame). `mode_before_creative` persisted.
- `/leave-creative` (aliases `/exit-creative`, `/enter-survival`): restores previous mode (fallback survival), remembers Hall, kicks.
- Profile flag `CreativeMode` (default true) gates feature; false => `/enter-creative` answers "disabled".
- Creative players (persisted `mode==creative` with `mode_before_creative`) may only reach Hub/Hall and own Creative Home. Refusal uses `CommandNotice` (soft), player stays in current realm. Enforced in `JoinRealm` on persisted state, survives re-sign-in.
- Creative Home join forces creative via `game_mode` frame after `joined`.

## Frame order after re-sign-in
From lab log: welcome (realm=hall) -> client's first join (home, self) -> joined (Creative Home) -> game_mode creative. AutoRealm redirects to Creative Home keyed on the client's first join.

## Reconnect delay
Plain close (AbortWithReset) then next hello ~1-2s later (lab observed ~1-2s). No error frame before close.

## Live proof
- Isolated lab on port 63653 (db znwlab_creativeproof2), built from 21552e5. 2103 client signed in as c21; mailbox reply now correct. Client did not send poses (unresolved, possibly client needs movement). Screenshots: proof2-2103/world.png. Refusal/leave not exercised live.

## Tests
- `dotnet run ... znwtest_creative`: 658 passed, 0 failed. No new wire tests added.

## Creative Home appearance
- Home world with seed/terrain 39; world.png captured.

## Portal integration
- A Hall portal should invoke `/enter-creative` (command name stable).

## Not done
- Python parity in _re/server.py.
- New wire-level tests.
- Full live refusal/leave proof.
