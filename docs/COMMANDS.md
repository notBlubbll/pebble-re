# Pebble commands — client build 2026121207

This is a **partial, static reference**, not a complete command or permissions
specification. The built-in help text and one multiplayer-name table below were
extracted from the installed 1207 client (SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repository-root executable is the older 1206 build. Addresses below are 1207
image-base virtual addresses.

**The help describes intended behavior; it does not prove availability, side
effects, server authorization, or safety in a particular session.** Some
commands can alter worlds, inventory, or player state. No command here was run
as part of this extraction. Server forwarding and additional session/realm gates
require separate investigation. This is not a list of all hidden commands.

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
