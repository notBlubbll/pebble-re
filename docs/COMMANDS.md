# Pebble commands — client build 2026121207

This is a **partial, static reference**, not a complete command or permissions
specification. The built-in help text and one multiplayer-name table below were
extracted from the installed 1207 client (SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repository-root executable is the older 1206 build. Addresses below are 1207
image-base virtual addresses.

With the clientside `slash-prefix.pbmod` package, single `/` is the custom
command prefix (`//` reaches the built-in vanilla commands below): `/c` and
`/s` force local creative/survival, `/s <mob>` still summons, `/fly` runs the
stock creative fly toggle, `/gold <n>` sets the client coins field, `/spawn`
goes to the client's spawn point, `/hub` enters the Hall through `.hub`,
`/home` joins your Home through `.home`, `/goto <name>` is an alias for `/go`,
`/realm <name>`/`/dimension <name>` resolve realms like `/go`, `/random` joins
a random dimension from the cached realm list, `/godmode` (alias `/god`) and
`/heal` are local clientside commands, and `/help` lists the custom commands
with `/` prefixes. The complete mod command reference is
[`../MOD_COMMANDS.md`](../MOD_COMMANDS.md). `/creative` (and
`/survival`/`/spectator`) are handled by the proxy's local game-mode injection.

**The help describes intended behavior; it does not prove availability, side
effects, server authorization, or safety in a particular session.** Some
commands can alter worlds, inventory, or player state. No command here was run
as part of this extraction. Server forwarding and additional session/realm gates
require separate investigation. This is not a list of all hidden commands.

A separate later test used a modified **1205** executable through the proxy:
`/test` passed its patched client gate and emitted `switch_test_realm`, but the
official server returned `test_realm_rejected` with the owner-only reason.
This is evidence of an independent server restriction in that session, not a
universal mapping of permissions or proof of successful test-realm entry.

## Built-in help table

The table at `0x141f394b0` has 78 pairs of pointer/length records. The
following lines reproduce each syntax and description in table order, with a
zero-based **help-entry index**, not a command ID. Multiple lines may describe
one command and the same command can have additional forms not listed here.
The help handler loads its address at `0x14007da00` and stores it at
`0x14007da07`.

<!-- COMMAND-TABLE:help -->
```text
00  /help [page|command] - browse commands. /commands also opens this list
01  /new [world] - regenerate the current world from the same seed and start with a fresh inventory
02  /new dimension [seed] - enter a dimension, with an optional numeric seed
03  /new dimension pack <id> [seed] - enter a dimension dealt that dimension-pack entry
04  /new dungeon [seed] - generate a dungeon test world at Home
05  /new village [seed] - generate a village test world at Home
06  /new boss stone_knights [seed] - enter a fresh Stone Knights practice arena
07  /new loot <table> <tier> - place a loot chest ahead of you
08  /loot <family> [tier] [quantity] - place a stocked loot chest with an optional named or numbered tier
09  /create <wand|ring|trim|cape> [options] - create random or customized equipment
10  /dim random - alias for /new dimension
11  /dim seed <number> - open the dimension for this numeric seed
12  /dim home - return Home
13  /dim hall - visit the Hallway and its discovered worlds
14  /worldrules - show the current dimension's modifiers and trim
15  /mats - inspect the current world's materials
16  /seed - show the current world's seed
17  /reload - rebuild the game and reopen it in this world
18  /gamemode <0|1|2|survival|creative|spectator> - switch game mode
19  /time set <day|noon|night|midnight|n> - set the time of day
20  /time add <n> - move time forward
21  /give <item> [count] - get items (e.g. /give torch 64)
22  /give @<material-id> [item] [count] - get a catalog material or item made of it
23  /wear <item> - put on armor, a ring or a bag
24  /trim <effect-id|world|bound|none> [slot] - set a trim on hand, armor, shield, ring, cape, or all
25  /tp <x> <y> <z> - teleport (~ means here)
26  /kill - start over at your spawn
27  /back - go back to where you last died
28  /clear - empty your inventory
29  /summon <mob> [x y z] - spawn a mob: press Tab after it for the names (potling, angler, gazer, lurker...)
30  /summon item <item> [count] [x y z] - drop an item on the ground
31  /pig <sit|lie|sleep|sniff|play|ride|wiggle> [all] - make the nearest pig (or all) do something
32  /goto <x> <y> <z> - send the nearest pig or skeleton walking there (it finds its own way)
33  /heal - full health
34  /crystal <heart|mana> [x y z] - grow a heart or mana crystal on the floor in front of you (or there)
35  /bonus [hearts] [stars] - set the extra hearts and mana stars crystals give (no numbers: show them)
36  /mana [n] - set your mana (2 = one star); no number fills it
37  /pickup <heart|star> [n] - lay hearts or mana stars (what a kill leaves) in front of you
38  /damage <amount> - take a blow from the front (a raised sword blocks half)
39  /effect <potion|clear> [seconds] - take a potion's effect (e.g. /effect night_vision)
40  /particle <poof|dust|hearts|stars|sparks|smoke> - show a particle effect in front of you
41  /anims [reload|on|off] - player animations from a pack in assets/packs/local
42  /setblock <x> <y> <z> <block> - place one block
43  /fill <x1 y1 z1> <x2 y2 z2> <block> - fill a box (air clears)
44  /structure <dungeon|catacombs|campsite|hovel|ruin|wizard> - build one a few blocks ahead
45  /newdungeon - replace Home with a fresh dungeon test world
46  /dungeon <build [floors] [seed]|list|tp <n> [floor]|map [all]|beat> - dungeons: make one here, go to one, its map
47  /fossil <spine|ribs|skull|bone> [big|tiny] [out|half|buried] - old bones a few blocks ahead
48  /sea <crab|jelly|school|fish> - put sea life in front of you (fish and jellyfish need water)
49  /grow [stages] - crops nearby grow (ripe if no number)
50  /chests [2x1|3x1|2x2|3x2 on|off] - which shapes chests set together join into
51  /summon frog [x y z] [green|moss|pond] - a frog villager (right-click to talk)
52  /frog [sit|stand|walk|croak|catch|clear] - frogs near you do that
53  /snowman [wave|tip|shake|walk|stand|clear|row] - snowmen near you do that
54  /trader [clear | visit | find] - goblin traders: how many, send them off, have a traveller come by, or go to the nearest
55  /fireflies [n|on|off|clear] [x y z] - fireflies about you; on: by day too
56  /bugs [n | dragon n | on | off | clear] - butterflies (or dragonflies) about you; on: whatever the weather
57  /glassfx [rain|snow|off|auto|run secs|clear] - weather on the windows near you, whatever the sky; run: it goes on that long at once
58  /chime [wind w] - hang a wind chime in front of you; wind: hold the chimes' wind at w (0..2), none: the weather's
59  /music [play [where]|stop|rescan|zone z] - music: what is on; play one now; stop; look for new files; zone boss|silence|dungeon|none
60  /birds [flock|blue|pecker|scare|calm|clear] [x y z] - a flock (or a lone pecker) by you; scare them all off; calm: they let you close
61  /spawnpoint - respawn where you stand
62  /newworld - alias for /new world
63  /regen - alias for /new world
64  /fly - toggle flying (creative)
65  /weather [clear|rain|storm|snow|poison|fire|auto] [now] - inspect or override local weather
66  /book [title | text] - give yourself a signed book
67  /tossbook [title | text] - throw a signed book where you are facing
68  /portals - inspect portals
69  /lostbooks - inspect the lost-book pool
70  /locate [kind] - find the nearest landmark of a given kind
71  /findblock <block> - move to the nearest matching block
72  /say <message> - show a message in chat
73  /clearchat - clear your chat window
74  /leaderboard [worth|kills|bounty] [week|all] - the richest, the most heads taken, the biggest bounties
75  /auction [browse|sell] - the auction house: buy what's listed, list your own things
76  /shop [sell] - the server shop: buy by category, or sell it what you carry
77  /friend [add|remove|accept|list] [name] - your friends list
```

## Multiplayer name table

Thirteen pointer/length records at `0x142218348` refer to the following
names. Their presence in this table does not by itself establish forwarding,
permissions, aliases, or availability. The table is **not** a list of all
multiplayer commands.

<!-- COMMAND-TABLE:multiplayer -->
```text
/help
/leaderboard
/friends
/home
/list
/realm
/msg
/r
/tpa
/tpaccept
/mute
/unmute
/clearchat
```

## Known command restrictions

This is a **static, partial audit of build 2026121207**, not an in-game test.
The column names checks found on particular client paths; it is **not** a list
of everything that can block a command. “Not established” means unknown, not
unrestricted. A handler without an identified check may still be unreachable
through the dispatcher, or a server may reject its effects. Syntax, arguments,
targets, world state and ordinary session/send conditions may also matter.
Server-side authorization is not determined by inspecting the client.

Help indices refer to the verbatim table above. Checks described as a field or
predicate retain their raw offset/address when its meaning is uncertain. In
particular, `client+0x39c8 == -1` selects an alternate parser route; it should
not be assumed to mean “offline” without further evidence.

<!-- BEGIN COMMAND-RESTRICTIONS -->
| Command (help indices) | Restricted by |
|---|---|
| `/help` (00) | Some extra help entries depend on the test-realm predicate; full routing not established. |
| `/new world`, `/new dimension`, `/new boss` (01–03, 06) | The test-realm deny-list rejects `/new` on the examined route; applicability of that route is not fully established. |
| `/new dungeon`, `/new village` (04–05) | The inspected handler checks session/test-realm and action-state fields and whether the player is dead; complete routing unknown. |
| `/new loot`, `/loot` (07–08) | Argument and placement checks; no privilege check identified in the inspected handler. Other routing unknown. |
| `/create` (09) | No specific privilege gate identified in the inspected call tree; outer routing and real-session behavior unknown. |
| `/dim random`, `/dim seed` (10–11) | Dimension arguments and routing; the test-realm deny-list rejects `/dim` on the examined route. |
| `/dim home`, `/dim hall` (12–13) | Realm-directory/join state and the same examined `/dim` deny-list route. `/dim home` resolves an internal `@back` realm name; this is not evidence that it calls the `/back` death command. |
| `/worldrules` (14) | No specific privilege check identified in the inspected arm; other routing unknown. |
| `/mats` (15) | No specific privilege check identified in the inspected handler; other routing unknown. |
| `/seed` (16) | Realm state selects the displayed seed; other routing unknown. |
| `/reload` (17) | Already-running rebuild state blocks the handler. The examined connected route has session/test-realm checks; an alternate route exists, so overall reachability is unknown. |
| `/gamemode` (18) | The operator-intercept route checks `client+0x5ec8 != 0`; another route can forward text. Private-test routing and server authorization are separate; whether a mode change succeeds is unknown. |
| `/time` (19–20) | Realm-wide route checks `client+0x5ec8 != 0`, `client+0x3878 == 1` and realm/state conditions; the local form has a different path. Server authorization and connected reachability of the local form are unknown. |
| `/give` (21–22) | No specific gate identified in the inspected handler; helpers, dispatcher and server effects are not fully established. |
| `/wear` (23) | Argument checks; outer routing unknown. |
| `/trim` (24) | Argument/equipment checks; outer routing unknown. |
| `/tp` (25) | The player/home operator route checks `client+0x5ec8 != 0`; teleport handler also checks realm, action and player state. Coordinate/local forms and server authorization may differ. |
| `/kill` (26) | Dead/player-damage state; other routing unknown. |
| `/back` (27) | The inspected route requires a recorded death location in the current realm and checks `client+0x39c8 != -1`. |
| `/clear` (28) | No specific privilege check identified in the inspected arm/callee; other routing unknown. |
| `/summon` (29–30, 51) | Argument and entity/item checks; the inspected `swallow` option has an additional `client+0xee11` check. Outer routing unknown. |
| `/pig` (31) | Target/proximity checks; other routing unknown. |
| `/goto` (32) | Coordinate and nearby-entity checks; other routing unknown. |
| `/heal` (33) | Session routing applies; callee and complete availability not established. |
| `/crystal` (34) | Argument and placement checks; other routing unknown. |
| `/bonus` (35) | The inspected route branches on `client+0x39c8 == -1`; other reachability unknown. |
| `/mana` (36) | No specific privilege check identified in the inspected handler; other routing unknown. |
| `/pickup` (37) | Argument count and kind; other routing unknown. |
| `/damage` (38) | Argument, dead-state and damage-cooldown checks; other routing unknown. |
| `/effect` (39) | General input/session routing; command-specific restrictions not established. |
| `/particle` (40) | Particle-enable state and general routing; spectator behavior unknown. |
| `/anims` (41) | General routing; command-specific restrictions not established. |
| `/setblock` (42) | Coordinate bounds in the inspected handler; callee, routing and server acceptance unknown. |
| `/fill` (43) | General routing and arguments; further restrictions and server acceptance unknown. |
| `/structure` (44) | General routing and arguments; server acceptance unknown. |
| `/newdungeon` (45) | Shares the inspected `/new dungeon` handler and its state checks; full routing unknown. |
| `/dungeon` (46) | Realm/state and test-realm routing; complete conditions unknown. |
| `/fossil` (47) | General routing; command-specific restrictions not established. |
| `/sea` (48) | Arguments and applicable world/entity state; outer routing unknown. |
| `/grow` (49) | General session routing; further restrictions unknown. |
| `/chests` (50) | Shape and argument checks; other routing unknown. |
| `/frog` (52) | No specific privilege check identified in inspected handler; other routing unknown. |
| `/snowman` (53) | Entity-state checks; other routing unknown. |
| `/trader` (54) | No specific privilege check identified in inspected handlers; other routing unknown. |
| `/fireflies` (55) | The inspected route branches on `client+0x39c8 == -1`; other reachability unknown. |
| `/bugs` (56) | Arguments and weather/daylight update state; other routing unknown. |
| `/glassfx` (57) | The inspected route branches on `client+0x39c8 == -1`; other reachability unknown. |
| `/chime` (58) | The inspected route branches on `client+0x39c8 == -1`; arguments and other routing also apply. |
| `/music` (59) | Playing requires an available track; other routing unknown. |
| `/birds` (60) | No specific privilege check identified in inspected handler; other routing unknown. |
| `/spawnpoint` (61) | The inspected route branches on `client+0x39c8 == -1`; other reachability unknown. |
| `/newworld`, `/regen` (62–63) | Argument/routing checks; the test-realm deny-list rejects both on the examined route. |
| `/fly` (64) | Handler requires `client+0xee11 != 0`. The inspected mode-apply path sets this flag for mode values 1 and 2 and clears it for 0; outer routing and actual flight remain unverified. |
| `/weather` (65) | Realm-wide route has checks similar to `/time`; local handler has a different path. Full routing and server authorization unknown. |
| `/book`, `/tossbook` (66–67) | Book/argument state and partially audited helpers; other routing unknown. |
| `/portals` (68) | General input/session routing; further restrictions unknown. |
| `/lostbooks` (69) | No specific privilege check identified in inspected prologue; dispatcher and complete handler unknown. |
| `/locate` (70) | Landmark kind and arguments; multiplayer/outer routing unknown. |
| `/findblock` (71) | Arguments and world state; callees and outer routing unknown. |
| `/say` (72) | No specific privilege check identified in inspected arm; other routing unknown. |
| `/clearchat` (73) | No privilege check identified in the inspected arm; other input routing unknown. |
| `/leaderboard` (74) | The menu has additional server-state conditions; complete gate unknown. |
| `/auction` (75) | Connection/realm/account state in the UI; exact conditions and server authorization unknown. |
| `/shop` (76) | Server-shop availability and pending state; world-shop hours on another path. Exact conditions and server authorization unknown. |
| `/friend`, `/friends` (77) | The panel checks session/dev state; some teleport and message buttons have separate mirror/item and DM-capability checks. Server authorization unknown. |

Additional multiplayer names from the table above and selected admin commands:

| Command | Restricted by |
|---|---|
| `/home` | The inspected arm allows realm discriminant `1` (likely Hall) **or** inventory item `0x1f4` (Magic Mirror). The realm interpretation is inferred, and join/server checks may still apply. |
| `/list` | No privilege check identified in the inspected roster arm; other routing unknown. |
| `/realm` | Realm lookup/join state and argument length; outer routing and server authorization unknown. |
| `/msg` / `/message` | The inspected client arm requires the direct-message capability latch `client+0x6211`. Server authorization unknown. |
| `/r` / `/reply` | The same DM latch, a remembered peer and nonempty message; server authorization unknown. |
| `/tpa` | The inspected handler requires mirror capability `client+0x3bc0` **or** inventory item `0x1f4`, plus target checks. A test-realm deny-list may apply; server authorization unknown. |
| `/tpaccept` | A pending request and send/session state in the examined handler; server authorization unknown. |
| `/mute`, `/unmute` | The inspected connected path prevents muting oneself; other routing unknown. |
| `/visit` | The inspected arm requires capability `client+0x3bc0` and a friend-list target; action/join state also applies. Server authorization unknown. |
| `/op`, `/deop` | The inspected operator route checks `client+0x5ec8 != 0`; session and server authorization are separate. |
| `/kick`, `/ban`, `/unban` | The inspected route checks `client+0x5ec8 == 1` and `client+0x5eca != 0`. Test-realm routing differs by command; server authorization unknown. |
| `/test` | The inspected handler requires `client+0x3790 != 0`; its error text calls this a server-owner restriction. Other enter/leave state checks apply; wire grant and server authorization are unverified. |
| `/painting` | The inspected branch calls test-realm predicate `0x1411b0390` before the handler. Full reachability/effects unknown. |
<!-- END COMMAND-RESTRICTIONS -->

Key 1207 evidence: the alternate parser route is at `0x14006880a`–
`0x140068811`; the operator-route checks begin at `0x140068b9a`; the
test-realm deny-list is at `0x1411e3780`; `/home`'s realm/item check is at
`0x140069d61`–`0x140069d81`; the `/tpa` capability/item checks are at
`0x1400df829`–`0x1400df844`; the `/fly` handler check is at
`0x14006e3b3`. The UI's spectator warning applies to ordinary non-slash
chat; it does not establish a blanket restriction on slash commands.

## Selected instruction-level observations

These are narrow static observations, not an audit of all command routing:

- The dispatcher matches `wear`, `trim`, and `fire` at
  `0x14006a6ec`, `0x14006a713`, and `0x14006a7c1` respectively. The
  corresponding equality branches target `0x14006bfe2`, `0x14006e3f4`,
  and `0x14007111a`. This does not establish their outer gates or effects.
- The `painting` compare at `0x14006a955`–`0x14006a962` branches to
  `0x14006c1a7`, which calls predicate `0x1411b0390` before the handler
  call at `0x14006c1c0`. The handler's behavior and full reachability are
  not established by these instructions alone.
- The `lostbook` and `lostbooks` comparisons at `0x14006a9d4`–
  `0x14006a9f8` and `0x14006b1ab`–`0x14006b1ca` branch to the same
  target, `0x14006dbae`. The arithmetic immediate `0x00fffff8` has a
  carry, producing `lostbook`, not `lossbook`. This proves neither
  availability in every session nor the handler's full effects.
- In the inspected `/fly` handler, `client+0xee11` is tested for zero;
  the other path toggles `client+0xe6e1` (`0x14006e3b3`–`0x14006e3cf`).
  Other routing conditions and actual flight behavior remain unverified.
- The branch at `0x14006880a`–`0x140068811` sends the
  `client+0x39c8 == -1` case to `0x140069e7e`, an alternate route into the
  command parser. Therefore, examining a connected-session gate alone does not
  establish that the parser is unreachable via other routes. In the inspected
  call context the predicate at `0x1411b0390` receives `client+0x680` and
  tests byte `[arg+0x3110] == 1`, i.e. `client+0x3790`. Complete
  `/reload` reachability and its rebuild mechanism remain unverified.

For world-coordinate bounds, see [WORLD.md](WORLD.md). For server/client
protocol notes, including the project's local-server mode behavior, see
[PROTOCOL.md](../PROTOCOL.md). Neither the extracted help table nor this
reference grants authority to the client or changes server permissions.

## Reproduce

`python _re/command_catalog.py --check` checks both documented tables against
the hash-pinned installed executable, or accepts `--exe PATH` and `--doc PATH`.
`python -m unittest _re.test_command_catalog _re.test_command_literals -v`
checks table extraction, selected instruction bytes, and branch targets. Binary
tests skip if the installed 1207 executable is absent. These are read-only,
static checks, not in-game tests.
