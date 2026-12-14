# Pebble slash-command inventory - installed build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
hash re-checked in this session). The `Pebble.exe` in the repo root is the older
2026121206 build; every address below is for the installed 1207 image.

Method: read-only static inventory. Parsed the built-in help descriptor tables, the
two static multiplayer command-name arrays, command usage/feedback literals, and the
command-dispatch string immediates. No binary, save, account, server or tracked file
was modified; no client was attached or restarted. Color-code bytes are written as
`§x` below (the project convention); the binary stores a non-ASCII marker byte before
the letter. Addresses are `file offset / VA` for the 1207 image.

## Executive summary

- The built-in help UI is driven by a static table of **78 `(syntax, description)`
  pairs**: table at file `0x1f370b0` / VA `0x141f394b0`, strings at file `0x1f35cd3` /
  VA `0x141f380d3`. An identical copy of strings+table exists at file `0x2155203`
  and `0x21565f0` / VA `0x1421589f0` (likely the second client flavour; content is
  byte-identical for the first 200 bytes).
- The multiplayer/chat layer has **23 command names** in two static `&str` arrays at
  file `0x2215ef0` / VA `0x1422182f0` and `0x2216018` / VA `0x142218418`.
- Outside the help table there is a further set of real commands proven by usage
  strings: `/commands`, `/painting`, `/fire`, `/waterfx`, `/mirror`, `/props`,
  `/rareloot`, `/skel`, `/sneak`, `/worldkind`, `/test`, `/testsave`.
- The dispatcher's string immediates (file `0x69a94` onward) name many more
  **hidden/dev commands and short aliases** (`/ctab`, `/boat`, `/echo`, `/hurt`,
  `/bomb`, `/burn`, `/look`, `/tree`, `/ride`, `/lock`, `/gm`, `/tp`, `/fx`, `/lb`,
  `/ah`, `/day`, `/night`, `/message`, `/reply`, `/teleport`, `/trophies`,
  `/auctions`, `/setspawn`, `/jellycam`, `/hangdoor`, `/dungeons`, `/keepbricks`,
  ...). Their exact spelling and whether they are top-level or subcommands is
  **unverified** - these are the natural per-command split targets.
- False positives to exclude: `/global`, `/world`, `/hub`, `/spawn`,
  `/achievements` are not client commands in this build; they occur only inside
  paths (`src/world.rs`, `src/dims/hub.rs`, `src/achievements.rs`), asset paths or
  prose. `/global` and `/world` are server-side chat words mentioned in
  `docs/CHAT_RESEARCH.md:20`, not client commands.

## 1. Built-in help table (authoritative local command list)

Descriptor table file `0x1f370b0` / VA `0x141f394b0`, 156 rows of `(ptr,len)` =
78 entries. Rows alternate syntax, description. Entry index == row pair index.

```
 0 /help [page|command]                                   - browse commands. /commands also opens this list
 1 /new [world]                                          - regenerate the current world from the same seed and start with a fresh inventory
 2 /new dimension [seed]                                 - enter a dimension, with an optional numeric seed
 3 /new dimension pack <id> [seed]                       - enter a dimension dealt that dimension-pack entry
 4 /new dungeon [seed]                                   - generate a dungeon test world at Home
 5 /new village [seed]                                   - generate a village test world at Home
 6 /new boss stone_knights [seed]                        - enter a fresh Stone Knights practice arena
 7 /new loot <table> <tier>                              - place a loot chest ahead of you
 8 /loot <family> [tier] [quantity]                      - place a stocked loot chest with an optional named or numbered tier
 9 /create <wand|ring|trim|cape> [options]               - create random or customized equipment
10 /dim random                                           - alias for /new dimension
11 /dim seed <number>                                    - open the dimension for this numeric seed
12 /dim home                                             - return Home
13 /dim hall                                             - visit the Hallway and its discovered worlds
14 /worldrules                                          - show the current dimension's modifiers and trim
15 /mats                                                - inspect the current world's materials
16 /seed                                                - show the current world's seed
17 /reload                                              - rebuild the game and reopen it in this world
18 /gamemode <0|1|2|survival|creative|spectator>         - switch game mode
19 /time set <day|noon|night|midnight|n>                 - set the time of day
20 /time add <n>                                        - move time forward
21 /give <item> [count]                                  - get items (e.g. /give torch 64)
22 /give @<material-id> [item] [count]                   - get a catalog material or item made of it
23 /wear <item>                                         - put on armor, a ring or a bag
24 /trim <effect-id|world|bound|none> [slot]             - set a trim on hand, armor, shield, ring, cape, or all
25 /tp <x> <y> <z>                                      - teleport (~ means here)
26 /kill                                                - start over at your spawn
27 /back                                                - go back to where you last died
28 /clear                                               - empty your inventory
29 /summon <mob> [x y z]                                 - spawn a mob: press Tab after it for the names (potling, angler, gazer, lurker...)
30 /summon item <item> [count] [x y z]                   - drop an item on the ground
31 /pig <sit|lie|sleep|sniff|play|ride|wiggle> [all]     - make the nearest pig (or all) do something
32 /goto <x> <y> <z>                                    - send the nearest pig or skeleton walking there (it finds its own way)
33 /heal                                                - full health
34 /crystal <heart|mana> [x y z]                         - grow a heart or mana crystal on the floor in front of you (or there)
35 /bonus [hearts] [stars]                              - set the extra hearts and mana stars crystals give (no numbers: show them)
36 /mana [n]                                            - set your mana (2 = one star); no number fills it
37 /pickup <heart|star> [n]                              - lay hearts or mana stars (what a kill leaves) in front of you
38 /damage <amount>                                     - take a blow from the front (a raised sword blocks half)
39 /effect <potion|clear> [seconds]                      - take a potion's effect (e.g. /effect night_vision)
40 /particle <poof|dust|hearts|stars|sparks|smoke>       - show a particle effect in front of you
41 /anims [reload|on|off]                                - player animations from a pack in assets/packs/local
42 /setblock <x> <y> <z> <block>                         - place one block
43 /fill <x1 y1 z1> <x2 y2 z2> <block>                   - fill a box (air clears)
44 /structure <dungeon|catacombs|campsite|hovel|ruin|wizard> - build one a few blocks ahead
45 /newdungeon                                          - replace Home with a fresh dungeon test world
46 /dungeon <build [floors] [seed]|list|tp <n> [floor]|map [all]|beat> - dungeons: make one here, go to one, its map
47 /fossil <spine|ribs|skull|bone> [big|tiny] [out|half|buried] - old bones a few blocks ahead
48 /sea <crab|jelly|school|fish>                         - put sea life in front of you (fish and jellyfish need water)
49 /grow [stages]                                       - crops nearby grow (ripe if no number)
50 /chests [2x1|3x1|2x2|3x2 on|off]                      - which shapes chests set together join into
51 /summon frog [x y z] [green|moss|pond]                - a frog villager (right-click to talk)
52 /frog [sit|stand|walk|croak|catch|clear]              - frogs near you do that
53 /snowman [wave|tip|shake|walk|stand|clear|row]        - snowmen near you do that
54 /trader [clear | visit | find]                        - goblin traders: how many, send them off, have a traveller come by, or go to the nearest
55 /fireflies [n|on|off|clear] [x y z]                   - fireflies about you; on: by day too
56 /bugs [n | dragon n | on | off | clear]               - butterflies (or dragonflies) about you; on: whatever the weather
57 /glassfx [rain|snow|off|auto|run secs|clear]          - weather on the windows near you, whatever the sky; run: it goes on that long at once
58 /chime [wind w]                                       - hang a wind chime in front of you; wind: hold the chimes' wind at w (0..2), none: the weather's
59 /music [play [where]|stop|rescan|zone z]              - music: what is on; play one now; stop; look for new files; zone boss|silence|dungeon|none
60 /birds [flock|blue|pecker|scare|calm|clear] [x y z]   - a flock (or a lone pecker) by you; scare them all off; calm: they let you close
61 /spawnpoint                                          - respawn where you stand
62 /newworld                                            - alias for /new world
63 /regen                                               - alias for /new world
64 /fly                                                 - toggle flying (creative)
65 /weather [clear|rain|storm|snow|poison|fire|auto] [now] - inspect or override local weather
66 /book [title | text]                                 - give yourself a signed book
67 /tossbook [title | text]                             - throw a signed book where you are facing
68 /portals                                             - inspect portals
69 /lostbooks                                           - inspect the lost-book pool
70 /locate [kind]                                       - find the nearest landmark of a given kind
71 /findblock <block>                                   - move to the nearest matching block
72 /say <message>                                       - show a message in chat
73 /clearchat                                          - clear your chat window
74 /leaderboard [worth|kills|bounty] [week|all]          - the richest, the most heads taken, the biggest bounties
75 /auction [browse|sell]                               - the auction house: buy what's listed, list your own things
76 /shop [sell]                                         - the server shop: buy by category, or sell it what you carry
77 /friend [add|remove|accept|list] [name]               - your friends list
```

Notes for splitting: entry 8 and 51 are `/summon` sub-forms; entries 2-7 are `/new`
sub-forms; entries 10-13 are `/dim` sub-forms; entries 19-20 are `/time` sub-forms.
The full syntax strings are the exact table strings, not normalised.

## 2. Multiplayer / chat command arrays

Two static `&str` arrays, names concatenated in `.rdata` and followed by
`(ptr,len)` descriptor tables:

- Array A, file `0x2215ef0` / VA `0x1422182f0`:
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
- Array B, file `0x2216018` / VA `0x142218418`:
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`

Union: `help, leaderboard, friends, home, list, realm, msg, r, tpa, tpaccept,
mute, unmute, clearchat, visit, tp, gamemode, op, deop, kick, ban, unban, time,
weather` (23).

The help table spells `/friend` (singular, entry 77) while the array spells
`/friends`; both forms should be treated as one command family until verified.
`/tp`, `/gamemode`, `/time`, `/weather`, `/clearchat` appear in both the local help
table and the multiplayer arrays.

## 3. Commands proven outside the main help table (usage/feedback strings)

| command | syntax / text | evidence (file offset / VA) |
|---|---|---|
| `/commands` | alias: "browse commands. /commands also opens this list" | `0x1f35cf8`; dispatcher `0x69d31` / VA `0x14006a931` |
| `/painting` | `§cUsage: /painting`; "get a random signed painting to hang" | `0x1f3529d` / VA `0x141f3769d`; `0x1f37ad0` / VA `0x141f39ed0` |
| `/fire` | `/fire <on|off|out>` | `0x1f3c164` / VA `0x141f3e564` |
| `/waterfx` | `/waterfx <jump|leaves [x y z]>` | `0x1f33b01` / VA `0x141f35f01` |
| `/mirror` | `§cUsage: /mirror hold | /mirror bed [x y z]` | `0x1f424da` / VA `0x141f448da` |
| `/props` | `§cUsage: /props furnace|fuel|cook|flint|take|oldfurnace x y z` | `0x1f464db` / VA `0x141f488db` |
| `/rareloot` | `§cUsage: /rareloot sword|gold|chest|shop|goldchest`; `/rareloot sword [ice|fire|magic] ...` | `0x1f38edf` / VA `0x141f3b2df` |
| `/skel` | `§cUsage: /skel <spin|fumble|shudder|sword|shield|bow|dissolve|hurt|die> [left|right]` | `0x1f34e4b` / VA `0x141f3724b` |
| `/sneak` | `§cUsage: /sneak <startle|hurt|die|fuse|windup|fidget>` | `0x1f34de9` / VA `0x141f371e9` |
| `/worldkind` | `Usage: /worldkind normal|villages|dungeons` | `0x1f34c02` / VA `0x141f37002` |
| `/test` | "Use /test to leave before entering a world portal"; "Owner: /test switches between your private creative test world..." | `0x1f40fe7`, `0x1f4158d` |
| `/testsave` | "the private test realm and return to your previous realm" | `0x1f37a70` / VA `0x141f39e70` |

Related sub-form help strings (not separate top-level commands):
`/new dungeon <type> [seed] keep|tower|hill|cave|small|catacombs` and
`/new village <type> [seed] plain|frog|snow|ruin` at `0x1f37ab9`-`0x1f37b8e`
/ VA region `0x141f39eb9`-`0x141f39f8e`.

## 4. Dispatcher-only candidates (hidden/dev commands and aliases) - UNVERIFIED

The command dispatcher compares string immediates in `.text`. Extracted names are
grouped below with the offset of the immediate. The final character of a name is
sometimes compared separately, so spellings are reconstructed; a per-command agent
must confirm the full name, whether it is a top-level command or a subcommand, and
its gate.

Main chain at file `0x69a94` / VA `0x14006a694`:
`help, ctab, time, give, loot, mats, wear, boat, trim, back, kill, echo, goto, hurt,
heal, mana, frog, bugs, skel, bomb, fire, burn, look, book, anim(s), fill, shop,
rare(loot), find(block), tree, grow, ride, lock, seed`

Corroborated by the help table or a usage string: `help, time, give, loot, mats,
wear, trim, back, kill, goto, heal, mana, frog, bugs, skel, fire, book, fill, shop,
grow, seed` (and `anim` -> `/anims`, `rare` -> `/rareloot`, `find` -> `/findblock`
are probable prefixes).

Dispatcher-only, no usage string found yet: `ctab` (`0x69aa1`), `boat`
(`0x69af9`), `echo` (`0x69b3a`), `hurt` (`0x69b61`), `bomb` (`0x69bb4`), `burn`
(`0x69bce`), `look` (`0x69bdb`), `tree` (`0x69c36`), `ride` (`0x69c50`), `lock`
(`0x69c5d`).

Short aliases at file `0x69ea6` / VA `0x14006aaa6`: `gm` (`0x69ea9`), `tp`
(`0x69eb2`), `fx` (`0x69ec1`), `lb` (`0x69ed2`), `ah` (`0x69ede`).

Other dispatch literals (top-level vs subcommand unverified):
`/day` (`0x68259` / VA `0x140068e59`), `/night` (`0x68266`), `/message`
(`0x68a1a` / VA `0x14006961a`), `/top` (`0x68911` / VA `0x140069511`),
`/realm` (`0x6923e`), `/reply` (`0x6945b`), `/visit` (`0x69474`),
`/teleport` (`0x69d6a`), `/jellycam` (`0x69da8`), `/hangdoor` (`0x69dbe`),
`/trophies` (`0x69e00`), `/dungeons` (`0x69e13`), `/auctions` (`0x69e39`),
`/setspawn` (`0x69e4c`), `/newworld` (`0x69e64`), plus fragments
`smite, light, throw, shape, stuff, equip, spawn, skull, shops, keepbricks`.

A separate immediate chain at file `0x10b947a` / VA `0x1410ba07a`
(`seed, pork, jump, coin, gold, book, mana, star, bomb, cart, sign`) is likely a
sub-command or item-name match, not top-level commands - unclassified.

## 5. Gate evidence (quotes are the ASCII text after the color byte)

Operator-gated help line, file `0x1f42b35`-`0x1f42c6d` / VA `0x141f44f35`-:

- `Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop`
- `Operator: /kick <player> [seconds] · /ban <player> · /unban <player>`
- `Operator: /time set <day|noon|night|number> · /weather <clear|rain|storm|snow|auto> (for everyone in your realm)`

Other gate/feedback evidence:

- `/home`: `§cYou can't use /home here unless you have a magic mirror.`
  (`0x1f41484` / VA `0x141f43884`) and `Magic Mirror: /home` (`0x1f4157a`).
  Existing research: `.opencode-findings/home-command-1207.md` (two checks:
  realm key is a Home, or inventory item id `0x1f4`) and
  `home-command-1207-addendum.md`.
- `/test`: `Owner: /test switches between your private creative test world and
  your current realm.` (`0x1f4158d`); `Leave the private test realm with /test
  first.` (`0x1f42d7c`). Existing research:
  `.opencode-findings/owner-identity-gates.md` (gate is byte `client+0x3790`,
  written by a `PBTEST` event consumer, not a username check).
- `/tpa` and `/visit`: `Teleport requests need a Magic Mirror on this server.`
  (`0x1f39fa2`), `That friend is offline. Use /visit <friend> to enter their
  Home.` (`0x1f3a002`), `Use /visit with a name from your friends list.`
  (`0x1f3a0a6`). Existing research:
  `.opencode-findings/mirror-bypass-1207.md` (`/tpa` queue helper requires
  `client+0x3bc0` or inventory `0x1f4`; `/visit` is enabled by the mirror
  capability byte).
- `/msg`, `/r`: `Private messages are unavailable on this server.`
  (`0x1f413d1`) and `That command is unavailable in this session.`
  (`0x1f41359` region).
- `/mute`, `/unmute`: `You can't mute yourself.` (`0x1f41b55`).
- `/tp` (player/home), `/gamemode`, `/kick`: `Use /tp <player> or /tp home.`
  (`0x1f42cfd`), `Use /gamemode <survival|creative|spectator> (or 0, 1, 2).`
  (`0x1f42d47`), `Use /kick <player> [seconds].` (`0x1f42d7c` region), plus the
  Operator lines above.
- `/gamemode` spectator notice: `You are spectating, unseen: /gamemode 0 to
  chat.` (`0x1f41128`).
- `/give` in live worlds: `This item can't be created in a live world.`
  (`0x1f42cb0`) and `Live creative inventory is unavailable right now.`
  (`0x1f42cc8`) - the exact gate behind these messages is not established here.
- `/fly`: help description is `toggle flying (creative)` (entry 64), i.e. the
  text ties it to creative mode; the code check is unverified.

## 6. False positives (do not dispatch these as commands)

- `/global`, `/world` - only inside wgpu crate paths and prose; the server-side
  chat words mentioned in `docs/CHAT_RESEARCH.md:20` are not client commands.
- `/hub` - `src/dims/hub.rs` path only.
- `/spawn` - no standalone `/spawn` literal; appears only inside `/spawnpoint`
  and messages like "start over at your spawn".
- `/achievements` - only `src/achievements.rs` (`0x1f694bb`).
- Asset-path runs such as `/assets/shop/...`, `/ui/...`, `/textures/...`,
  `/wgpu-...`, `/src/...` are paths, not commands.

## 7. Existing research to reuse

- `.opencode-findings/home-command-1207.md` - `/home`, `/test`, `/tpa`, `/hall`.
- `.opencode-findings/home-command-1207-addendum.md` - mirror/item `0x1f4`.
- `.opencode-findings/mirror-bypass-1207.md` - `welcome.mirror`,
  `client+0x3bc0`, `/visit`.
- `.opencode-findings/owner-identity-gates.md` - `/test`, `client+0x3790`.
- `.opencode-findings/friend-system-1207.md`, `chat-*` findings,
  `shop-protocol-static.md`, `auction-leaderboard-schema.md`.
- `docs/WORLD.md:203-240` - `/new` and `/dim` families.
- `docs/CHAT_RESEARCH.md:16-21` - slash commands intercepted client-side.
- `docs/ITEMS.md:411` - `/home` inventory count note.

## 8. Suggested split for per-command agents

1. `/new` family (world, dimension, dimension pack, dungeon, village, boss, loot) + `/newworld`, `/regen`, `/newdungeon`.
2. `/dim` family (random, seed, home, hall) + dimension feedback.
3. Item/equipment: `/give` (incl. `@material`, wand form), `/create`, `/wear`, `/trim`, `/loot`, `/rareloot`, `/shop`, `/auction`, `/painting`.
4. World editing/generation: `/setblock`, `/fill`, `/structure`, `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/worldkind`, `/seed`, `/mats`, `/worldrules`, `/locate`, `/findblock`.
5. Creatures: `/summon` (mobs, item, frog), `/pig`, `/goto`, `/frog`, `/snowman`, `/trader`, `/fireflies`, `/bugs`, `/birds`, `/skel`, `/sneak`.
6. Player stats: `/heal`, `/crystal`, `/bonus`, `/mana`, `/pickup`, `/damage`, `/effect`, `/kill`, `/back`, `/clear`, `/gamemode`, `/fly`, `/spawnpoint`.
7. FX/audio: `/particle`, `/anims`, `/glassfx`, `/chime`, `/music`, `/waterfx`, `/fire`.
8. Books/portals/chat: `/book`, `/tossbook`, `/portals`, `/lostbooks`, `/say`, `/clearchat`, `/help`, `/commands`, `/mirror`, `/props`.
9. Multiplayer social: `/msg`, `/r`, `/tpa`, `/tpaccept`, `/visit`, `/friends`+`/friend`, `/mute`, `/unmute`, `/list`, `/realm`, `/leaderboard`, `/clearchat`, `/top` (unverified).
10. Operator/admin: `/tp <player|home>`, `/gamemode`, `/op`, `/deop`, `/kick`, `/ban`, `/unban`, `/time set`, `/weather` (realm-wide), `/setspawn`, `/trophies` (unverified).
11. Gated commands already researched: `/home`, `/test`, `/testsave`, `/tpa`, `/visit` - start from the findings in section 7, verify against 1207 addresses.
12. Hidden dispatcher candidates: `/ctab`, `/boat`, `/echo`, `/hurt`, `/bomb`, `/burn`, `/look`, `/tree`, `/ride`, `/lock`, `/gm`, `/fx`, `/lb`, `/ah`, `/day`, `/night`, `/message`, `/reply`, `/teleport`, `/jellycam`, `/hangdoor`, `/dungeons`, `/auctions`, `/keepbricks`, `/smite`, `/light`, `/throw`, `/shape`, `/stuff`, `/equip`, `/spawn`, `/skull`, `/shops` - each needs name confirmation first.
