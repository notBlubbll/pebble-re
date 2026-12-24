# Creative mode (multiworld with kick) - final

## Verified state (2026-12-24)

- **The commands were unreachable for real clients**: real players' chat lines arrive at the
  server with a DOT, never a slash (the clientside mod rewrites a leading `/` to `.`), so the
  slash-only `/enter-creative` / `/leave-creative` branches never matched (memory
  `chat-commands-arrive-with-a-dot`). **Fixed in znw `55c5674`** (normalise `/` to `.` on the
  chat paths; mirrored in pebble-re `_re/server.py` per the memory).
- **The first-join redirect bug**: after enter-creative the client re-signed in within ~2 s and
  its first join named the realm IT remembered, so the server honoured it and swapped straight
  back to survival (memory `creative-redirect-first-join`). **Fixed in znw `526a569`**
  (`RequestSlotSwap` persists `pending_realm` next to the slot and the first join after the
  re-sign-in is redirected).
- **Live on a real 2301 client** (final1 log, client `f1a`, `hello ... "build":2026122301`):
  `.enter-creative` typed -> `09:18:55.541 S>C {"type":"game_mode","mode":"creative"}` ->
  `09:18:55.581 S>C error "Entering your Creative Home..."` -> kick; re-sign-in
  `09:18:57.391 C>S hello ... "build":2026122301`.
- **The redirect re-proven after the fix** by the other session (screenshots
  `%TEMP%\opencode\cc-verify\ui-shots\50-creative-home.png`, `51-after-leave.png`), u2103b log
  (real 2103 client `h103`, `hello ... "build":2026122103`), verbatim:
  `12:03:06.635 C>S {"type":"channel_chat","text":".enter-creative",...}` ->
  `12:03:06.818 S>C {"type":"game_mode","mode":"creative"}` ->
  `12:03:06.939 S>C error "Entering your Creative Home..."` ->
  `12:03:06.977 C>S hello` (re-sign-in) -> `12:03:07.211 S>C welcome (realm hall)` ->
  `12:03:08.201 S>C {"type":"joined","realm":{"kind":"dimension","key":"flat-cf6d0b0a25a6a0edea539cd4d00355b2"},...}`
  — the first join after the re-sign-in went to the Creative Home, and
  `12:03:08.340 S>C {"type":"game_mode","mode":"creative"}` followed. Leave:
  `12:05:53.951 C>S .leave-creative` -> `12:05:54.216 S>C error "Leaving your Creative Home..."`.

The "Live proof" section below (lab 63653, client did not send poses, "Refusal/leave not
exercised live") is **retracted as superseded** by the verified state above.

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
