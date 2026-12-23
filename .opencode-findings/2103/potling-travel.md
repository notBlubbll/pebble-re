# Hub potling travel into worlds

> Build 2103 (`Pebble.exe` SHA-256 `3781888a...fadada`), 2026-12-23.
> Worktrees `pebble-re-potling` / `znw-potling` off origin/main.
> RE detail: `.opencode-findings/2103/potling-travel-client.md`,
> `.opencode-findings/2103/potling-travel-captures.md`.

## 1. Why the Hub potlings do not run into worlds today

**They cannot: no mob enters a portal on its own in the 2103 client.**

- The mob AI chain never reads portal state. The per-mob update
  `0x140B91810` (potling arm `0x140B95308`), the shared dimmob AI
  `0x140AD1C10` and the mob update driver `0x140B732D0` contain no read of the
  portal vector (`client+0xD8C0`), the portal lead (`open_both`) or the transit
  state, and call no portal-use function. The potling arm is only a one-shot
  effect emitter (`docs/builds/2103/mob-ai-potling.md`).
- The player portal-use path `0x1404825E0` never touches the mob vector:
  8,600 instructions with zero matches for the mob container
  (`+0x4C0/+0x4D8/+0x4E0`), the mob state `+0x355` or the `0x360` record stride.
- The only mob/realm transfer is the **player's** transit, in the shared-mobs
  tick `FUN_14022FE60`: when the player is inside a portal it sets the transit
  state (`+0x165E = 2`), drains the mobs flagged `+0x352` out of the mob vector
  into a pending vector (`client+0x12A8`, `sub_1406022F0`) and after arrival
  re-inserts them and re-registers them in the destination realm's track map
  (`client+0x1528`, `sub_140AB36A0`). The gate is bit 0 of `client+0x1658`
  (lead/authority is inferred, not proven). Mob records are thus carried with a
  transiting player, never by their own AI.
- Official captures agree: streaming all 106 session captures (~11.5 GB),
  107 distinct potling ids and 116,180 records were seen, and **no potling id
  ever appeared in a second realm** (69 Home / 38 dimension / 0 Hall).
- The clientside `hub_potlings` stub has no crossing detection either: its
  cycle only removes off-floor potlings and tops the banks up, so there is
  nothing for it to report.  (The "removed from the Hub vector" in
  `HUB_POTLINGS.md` describes the game's own transfer, which does not happen
  for a potling on its own.)
- Our Hub is worse for travel: it has no client mob authority at all
  (`mob_roles` authority is the empty string, `HubNoAuthority`) and the server
  drops every Hub `mob_frame` (`GameServer.Features.cs` `RelaySim`:
  `if (state.Realm.IsHub) return;`). Our potlings are local marker spawns on
  each client, so a crossing witnessed by one client could not reach the
  destination even if it happened.

## 2. Design

Server-owned carry, consistent with the no-client-authority Hub:

1. A player leaving OUR Hub for a dimension or Home carries one potling. The
   server removes that potling from the Hub copies (`0x01 0x12`) and grants it
   to one account of the destination realm.
2. At most one potling per account per window (`potlingWindowHours`, default
   24 h), persisted per account and cached in process. A blocked account gets
   only `A potling peeked through your portal but hopped back - you already
   had one today.`
3. The arrival is the new marker
   `0x16 S <8 hex id><8 hex x><8 hex y><8 hex z>` (1/64 block), broadcast to
   every client of the destination realm - each spawns it locally through the
   game's own mob spawner, so the arrival never depends on the realm's
   simulation authority.
4. The world keeps one portal-born potling: older ones are killed before the
   arrival and the new id is registered as portal-born.
5. A Hub client can report an explicit crossing with
   `.potling <8 hex id> <portal 0..7>` (resolved against the current Hub
   rotation); `.potling list` and `.potling reset <player>` are admin commands.

## 3. Implementation

- znw `mods/hub_potlings`: `0x16` spawn handler (2103) in the mapped zero tail
  of `.idata` (`0x143439400`, the runtime-verified `idata_padding` cave right
  after slash-prefix's last file-backed byte), parsing the id and three
  fixed-point coordinates, spawning kind 15 and writing the id;
  `spawn_message()`; slot claim `0x16`; tests.
- znw `src/ZnwPbServer.Core/Features/HubPotlings.cs`: `SpawnMessage`,
  `PotlingGrants` (window, cache, loader/saver), receiver choice.
- znw `src/ZnwPbServer.Core/Server/GameServer.Potlings.cs`: carry queue on
  Hub -> world joins, delivery, one-per-world kill, explicit report and admin.
- znw `sql/schema.sql`: `dbo.players.potling_granted_at` /
  `potling_granted_id` (`IF COL_LENGTH ... ALTER TABLE`, migration 4) and
  `SqlStateStore` load/save/list.
- znw `Config.cs`: `potlingWindowHours` (env `PEBBLE_POTLING_WINDOW_HOURS`).
- Pebble `_re/server.py`: the parity implementation (player JSON persistence,
  the same window, notice, reset and `0x16` marker).

## 4. Proof

- Clientside stub, unicorn (`mods/hub_potlings/tests`): 26 tests OK, including
  the `0x16` handler appending one kind-15 record with the marker id and the
  exact position (61.5, 65.0, 38.25), rejecting the Hub realm, a short payload
  and a foreign marker.
- C# suite (`dotnet run tests\ZnwPbServer.Tests`): 601 passed, 0 failed - the
  pure checks (marker, 24 h window, reset, receiver choice), a Hub ->
  dimension join delivering `0x16`, a second transit only leaving the notice
  with no second spawn, the explicit report granting after the admin reset,
  and the one-per-world rule.
- Python parity
  (`_re.test_server_protocol.ServerProtocol.test_potling_travel_window_notice_and_reset`):
  OK - a Hub -> dimension join delivers `0x16`, a second transit only leaves
  the notice, an admin reset grants again.

**Unproven:** the in-game visual and the real-client run (the desktop was
locked and the shared launch lock was held by another agent during this run);
the client has no potling-portal crossing to observe, because no mob enters a
portal on its own.
