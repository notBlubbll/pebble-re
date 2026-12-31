# Hub sparring dummy (znw_pb-server)

Committed on `main` as `ae5ec2d` ("Hub sparring dummy: a virtual player the server parks in the arena"), parent `c0c2c8e`. Not pushed.

## Design chosen: virtual connection (not a nullable `Conn`)

`ClientConnection` stays the one connection type and gains a socket-less mode, because every place in the server already holds `ClientConnection`:

- `src/ZnwPbServer.Core/Server/GameServer.cs:12-22`: `_tcp`/`_stream` are now nullable (`TcpClient?`, `NetworkStream?`), `Tcp` is `TcpClient?`, and `IsVirtual => _tcp is null`.
- `GameServer.cs:49-59`: private `ClientConnection(string remote)` + `public static ClientConnection Virtual(string remote = "virtual") => new(remote);`.
- `GameServer.cs:61-75`: `SendRaw` on a virtual connection counts every frame (`_virtualFrames`), counts by type (`_virtualWritten`), keeps the last frame per type (`_virtualLast`) and returns without writing. Exposed as `FramesWritten`, `WrittenCount(type)`, `LastFrameWritten(type)`. Real sockets use the original write path unchanged.
- `GameServer.cs:89-115`: `ReadFrames` yields immediately (end of stream) for virtual connections; `ReadExactly` is null-safe.
- `GameServer.cs:125-148`: `AbortWithReset()` and `Dispose()` on a virtual connection only mark it `_virtualClosed = true`; `IsClosed` is what the dummy loop watches to re-sign-in. Nothing can throw on a missing socket.
- `GameServer.cs:1193-1196` (`CloseQuietly`): `try { conn.Tcp?.Close(); } catch { }` (the only direct `.Tcp` use in the codebase; checked by grep).
- `GameServer.cs:160-162`: `ClientSession.IsSparringDummy` marks the dummy's session.
- `src/ZnwPbServer.Core/Server/GameServer.SparringDummy.cs:43-52`: `FeedFrame(state, msg)` logs the frame and calls the same private `HandleMessage(state, msg)` as the TCP read loop, under the same `_gate` lock.

So no handler needed a null-`Conn` branch: `Send(state, packet)` -> `SendTo` -> `conn.SendRaw` counts and drops; `SendToId`/`BroadcastRealm`/`SendSnapshot`/`WithWriteLock` all work unchanged. Grep of the source found the only direct `ClientConnection` members used outside `GameServer.cs`: `AbortWithReset` (`GameServer.Social.cs:57`, `GameServer.World.cs:249,290,1344`), `WithWriteLock` (`GameServer.World.cs:1574`), and the dictionaries/`Config.AdminSendRawFrame` in `AdminApi.cs`; all are safe on a virtual connection.

## Frame sequence as implemented

`GameServer.SparringDummy.cs:129-188` (`SignInSparringDummy`) feeds, in order, through `FeedFrame` (same handler as a TCP client), checking the virtual connection's recorded writes after each step:

1. `{"type":"hello","version":4,"name":"znwdummy","invite":null,"reconnect":null,"build":2026122301}` -> verifies `welcome` was written, `state.Id == "73cf9b1e31de45200b853b5f90cbf900"`.
2. `{"type":"get_progress"}` -> verifies `progress` was written.
3. `{"type":"join","realm":{"kind":"hall"}}` -> verifies `joined` was written, `state.Joined`, `state.Realm.IsHub`.
4. `{"type":"outfit","outfit":{"look":270950950}}` -> verifies `state.Outfit` is set. The look is written as a `long` (`HubSparringDummy.cs:70-73`), because `ValidOutfit` reads it with `TryGetValue<long>`; a `uint` JsonValue was refused by the first pure-test/build pass and was fixed.

Replies are produced synchronously inside `HandleMessage`, so the sequence is synchronous; no await is needed between frames (the server's `_gate` is taken inside `FeedFrame`).

Then the loop (`SparringDummyLoopAsync`, `GameServer.SparringDummy.cs:54-127`):

- every `poseSeconds` (0.2 s): `{"type":"pose_motion","position":[13.5,65,112.5],"yaw":0,"motion":<u64>}` with motion starting at `1 << 63` and increasing by `1 << 8` (the lab dummy's values; `HubSparringDummy.PoseMotionFrame`, `HubSparringDummy.cs:76-82`);
- every `pingSeconds` (5 s, and on the first pass): `{"type":"ping","nonce":<unix ms>}`;
- never sends `died`, so it never dies; `player_hit` on it goes through `RelayPlayerHit` and is written to its virtual connection as `player_hurt` and dropped;
- if the virtual connection is closed/dropped or its entries are gone from `_sessions`/`_clients`, it logs `sparring dummy znwdummy: session dropped; signing in again in 5 s` (value from `respawnSeconds`), waits, and signs in again with a fresh virtual connection; sign-in failures are logged once per failure streak and retried every `respawnSeconds`.

Startup: `GameServer.cs:1075` calls `StartSparringDummy()` right after `_acceptTask = Task.Run(() => AcceptLoopAsync(_cts.Token));`, i.e. after the Hub map is loaded, the listener has `Start()`ed and `listening on ...` has been logged, and the admin/web APIs are up. The background loop logs the required line once per sign-in (`GameServer.SparringDummy.cs:91-93`):

`sparring dummy znwdummy (73cf9b1e31de45200b853b5f90cbf900) standing at [13.5, 65, 112.5] in the Hub arena`

`DisposeAsync` awaits `_sparringDummyTask` (`GameServer.cs:1344`).

## Name and id

The lab dummy's id `73cf9b1e31de45200b853b5f90cbf900` is exactly `sha256("pebble-local-guest:znwdummy")[..32]`, the server's guest id formula (`GameServer.PlayerId`). The default profile name is therefore `znwdummy` (not `SparringDummy`), because the name determines the id and this keeps the old dummy's id (`HubSparringDummy.DefaultName` / `DefaultId`, `HubSparringDummy.cs:27-29`; `IdFor` at line 50). Verified by the pure test and the integration test.

## Profile keys (all under `hub.sparringDummy`)

Code defaults in `HubSparringDummyProfile` (`src/ZnwPbServer.Core/Config.cs:88-101`), field on `HubProfile` at `Config.cs:157`, validation in `Config.cs:416-429`:

| key | default | dev.json |
| --- | --- | --- |
| `enabled` | `false` | `true` |
| `name` | `"znwdummy"` | `"znwdummy"` |
| `feet` | `[13.5, 65, 112.5]` | `[13.5, 65, 112.5]` |
| `yaw` | `0.0` | `0` |
| `look` | `270950950` | `270950950` |
| `poseSeconds` | `0.2` | `0.2` |
| `pingSeconds` | `5.0` | `5` |
| `respawnSeconds` | `5.0` | `5` |

`profiles/dev.json:39-52` sets the section (enabled). `profiles/prod.json` was not changed and therefore defaults to disabled.

Disable: `"enabled": false` in the profile, or the new CLI flag `--no-dummy` (`src/ZnwPbServer/Program.cs:17,39-40,60`, help at `Program.cs:116,120`), which overrides the profile.

## Every place that iterates sessions / treats sessions as real players

No new exclusions were added: the dummy is intentionally an ordinary joined session so clients discover, roster, pose and draw it. Categories, with the representative sites:

- **Roster / outfit / pose (must include it, and does):**
  - `GameServer.Social.cs:734-771` `BroadcastRoster`: `foreach (var s in _sessions.Values)` adds `("id", s.Id), ("name", s.Name)`; dummy appears in the roster.
  - `GameServer.Social.cs:773-799` `SendOutfitSnapshot` and `801-813` `RelayOutfit`: dummy's outfit (look 270950950) is relayed/announced; required so other clients draw it (the lab dummy note: without an outfit frame no other client draws the player).
  - `GameServer.Social.cs:865-889` `SendPoseBatch` and `900-960` `BroadcastPose`: dummy's pose and motion are relayed to other Hub clients, and pose batches are written to dummy's virtual connection and dropped.
- **PvP hits:** `GameServer.Features.cs:820-860` `RelayPlayerHit` finds the target with `_sessions.TryGetValue(targetId, out var target)` and sends `player_hurt` through `Send(target, ...)`; on the dummy that lands in the virtual connection's counters/last-frame. `CreditKill` (`GameServer.Features.cs:879-890`) and `AnnounceDeath` (`892-907`) are never reached for it because the dummy never sends `died`. `Pvp.HitAllowed` (`Features/Pvp.cs:27-43`) uses the dummy's `Pos` = `[13.5, 65, 112.5]`, inside the dev `hub.pvpArena` box `[1,65,98]..[31,69,127]`.
- **Admin/online lists and counts (includes dummy):**
  - `AdminApi.cs:17-31` `AdminStatus`: `_sessions.Values.Where(s => s.Joined && s.Id is not null)` -> `players` and `online`.
  - `AdminApi.cs:84-108` `AdminOnline`: `_sessions.Values.Where(s => s.Joined && s.Id is not null)` -> `online` entries and `counts.online`; `users`/`active`/`latest` are database-based (`SqlStateStore.PlayerStats`).
  - `AdminApi.cs:110-131` `AdminSendRawFrame` can address the dummy (writes dropped).
  - `AdminApi.cs:176` `/_clients` iteration for admin presence.
  - `GameServer.Channels.cs:133-145` `/channels` counts `_sessions.Values.Count(p => p.Joined && p.SubscribedChannels.Contains(ch))`; dummy is subscribed to `local`, `global`, `friends` by `HandleHello` (`GameServer.Social.cs:76`), so it adds 1 to those counts.
  - `GameServer.Messages.cs:14-22` `OnlinePlayers()` returns all sessions for `/msg` target lookup (dummy can be addressed; notices are dropped).
- **Server-list player count (database-based, so dummy counts as a guest account):** `GameServer.Features.cs:1634-1644` `ServerStatusFrame` -> `LiveServerStatus` -> `SqlStateStore.cs:1826-1850` `ServerStatus()` counts `dbo.players WHERE last_seen >= DATEADD(day, -7, sysutcdatetime())`. The dummy's `hero`/`hello` calls `_store.RegisterPlayer`/`LoadPlayer`, which updates `last_seen` (`SqlStateStore.cs:902`). It is one guest account, the same as the lab dummy's python account was; not excluded.
- **Leaderboards:** `GameServer.Features.cs:1383-1395` builds rows from `dbo.leaderboard` only; the dummy never sends a `leaderboard` frame, so it has no row. The `online` flag on an existing row (`_clients.ContainsKey(e.Id)`) would be true only if a row existed for the dummy's id; none is created.
- **Potlings:** `GameServer.Potlings.cs:182-186` `DeliverPotling` picks receivers from `_sessions.Values.Where(p => p.Joined && ... && SameRealm(p.Realm, destination) && PlayerMode(p) != "spectator")`. The dummy is in the Hub (`hall`), and potlings travel to dimensions, so it is normally not a receiver; if a potling were ever delivered to a Hub realm, the dummy would be an eligible receiver like any Hub session. Not excluded.
- **Chat / notices / broadcasts:** `GameServer.Channels.cs:211-239` `SpeakChannel`, `GameServer.Social.cs:1129-1155` `AnnounceConnection`, `GameServer.Features.cs:892-907` `AnnounceDeath`, `GameServer.cs:1558-1576` `BroadcastRealm`, `GameServer.World.cs` broadcast helpers, `GameServer.Supporter.cs:179`: frames to the dummy are written to its virtual connection and dropped. `AnnounceConnection` also runs for the dummy's own hello (`GameServer.Social.cs:156`), so other joined players get the normal "znwdummy joined the server" notice on server start; its payload is dropped at the dummy.
- **Friend / mailbox / commands / name lookup:** `GameServer.Social.cs:1182` `PlayerInfoForFriend`, `1195-1215` `SendFriendLists`, `Mailbox.cs:196,233,253,266` (mailbox lookups), `GameServer.Handle.cs:548` (`get_player_head_look`), `935` and `963` (command player lookup / name completion), `GameServer.Social.cs:2313,2364,2467,2489,2635` (player-name suggestions). The dummy appears as an online guest account; nothing breaks because its sends are dropped.
- **Hub rotation refresh:** `GameServer.World.cs:1318-1330` includes the dummy (`inHub`, `posed`); since build 2026122301 >= `ProgressCodec.TaggedBuild` and `hubRefreshInProcess` is true, it gets an in-process `JoinRealm(peer, again, serverPush: true, force: true)` (`GameServer.World.cs:1334-1345`), which resets `Pos` null and is restored by the dummy's next pose 0.2 s later; its virtual connection is not reset. If it ever were closed, `AbortWithReset` marks the virtual connection closed and the dummy loop re-signs in after `respawnSeconds`.
- **Creative-home / home-switch paths:** `GameServer.Social.cs:338` (redirected home arrival neighbor lookup), `GameServer.World.cs:210,1208,4249` (home owner / session lookups), `GameServer.Arrivals.cs:349` (current session check): the dummy only joins the Hall/Hub and never owns/visits a Home, so these do not select it in normal operation; if they did, the virtual connection accepts frames without a socket.

## Tests added

Pure tests (`tests/ZnwPbServer.Tests/HubSparringDummyPureTests.cs`, called from `Program.cs:1932`): code defaults, disabled -> no sign-in frames, sign-in frame order/content, look as a wire-shaped long, increasing `motion`, `ResetMotion`, ping nonce, name->id (`znwdummy` -> `73cf9b1e31de45200b853b5f90cbf900`), `profiles/dev.json` enabled with feet inside `hub.pvpArena`, `profiles/prod.json` off.

Integration test (`RunHubSparringDummyChecksAsync`, `tests/ZnwPbServer.Tests/Program.cs:5879-6045`, called at `Program.cs:4102-4103`): starts its own in-process server with `hub.sparringDummy.enabled = true` (the main suite server has it disabled so other groups see no extra session; also disabled on the restart/profile2 secondary servers at `Program.cs:2004`, `6556`, `8607`). It verifies:
- the server signs in `znwdummy` with id `73cf9b1e31de45200b853b5f90cbf900`, joined in the Hub with outfit and feet `[13.5, 65, 112.5]`;
- the virtual connection got `welcome`, `progress`, `joined`;
- live `poses_moving` motion ids increase;
- a real WireClient attacker's roster includes the dummy and its pose is broadcast;
- a `player_hit` on the dummy from inside the arena produces exactly one `player_hurt` on the dummy's virtual connection with the attacker's id and damage 5, and no `player_hurt` on the attacker or an observer client;
- the dummy stays alive (`Dead == false`, same session) after the hit;
- after `AbortWithReset()` the session re-signs in after `respawnSeconds` on a new virtual connection with `welcome`.

## Verification results

- Build: `dotnet build ZnwPbServer.slnx -c Release` -> `Build succeeded.` `9 Warning(s)`, `0 Error(s)` (the 9 warnings are the pre-existing nullable/unused-local warnings in `tests/ZnwPbServer.Tests/Program.cs`; no new warnings).
- Pure tests: `ZNW_TEST_PURE_ONLY=1 dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release` -> `pure tests only: all passed`.
- Full suite: `dotnet run --project tests\ZnwPbServer.Tests\ZnwPbServer.Tests.csproj -c Release` (with `ZNW_SQL_PASSWORD` from the User environment) -> verbatim final totals: `1246 passed, 0 failed`. All 14 dummy checks passed; see the run log for the exact lines, e.g. `ok   sparring dummy: a player_hit on it is relayed to its virtual connection as player_hurt`.

## Unverified / for the caller

- No live run against the running dev server was done (the running `build\dev\ZnwPbServer.exe` was not stopped or rebuilt). Publishing to `build\dev` and restarting the server to see it with real 2301 clients is still to be done by the caller.
- The real-client visual behaviour (drawing the dummy from its `outfits`/`poses_moving` frames and right-click/hit) is inherited from the lab dummy's proven wire behaviour; the new C# test proves the frames are generated and relayed, not that a real client renders them.
- The exact `last_seen` / `players_7d` increment from the dummy being a real guest account in `dbo.players` was not separately tested end-to-end; the DB query and the `RegisterPlayer` path were inspected.
