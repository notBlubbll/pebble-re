# Command dispatch manifest - Pebble 2026121207

Dispatcher: this session (sub-orchestrator). Source inventory:
`.opencode-findings/command-inventory-1207.md` sections 1-3 = **93 distinct top-level
command spellings** (78 help-table entries collapsed to top-level commands, plus the
multiplayer arrays, plus the proven-outside-table commands; `/friend` and `/friends`
counted separately, `/newworld` and `/regen` counted separately from `/new`).

Target for every agent (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Repo cwd for all agents: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`.
Agent type: `research-worker`, model `opencode/subq-savant-1.4-free`, one agent per command
family, each writing one report `command-1207-<command>.md` under this directory.

## Status

- **Launched: 50 agents covering 52 command spellings.** All are RUNNING in the
  background; **none has reported results back to this dispatcher yet**, so no command
  report is claimed complete here.
- **Not yet launched: 41 command spellings** (listed at the end).
- Section 4 dispatcher-only candidates were **not** dispatched (unproven names; excluded
  on purpose, see below).

## Launched (command -> subagent sessionID -> expected report)

| # | command | session | expected report |
|---|---|---|---|
| 1 | /help | ses_d8c05258dffetbEZgivh7m26BG | command-1207-help.md |
| 2 | /new (world, dimension, dimension pack, dungeon, village, boss, loot) | ses_d8c0524f5ffel0qm6LroLPuzLI | command-1207-new.md |
| 3 | /dim (random, seed, home, hall) | ses_d8c0524f0ffeP2ZgKLaAWH8pV9 | command-1207-dim.md |
| 4 | /loot | ses_d8c0524eeffeHQTPoGUkaU1pHb | command-1207-loot.md |
| 5 | /give | ses_d8c0523b7ffeHoxGdZl5aHyObC | command-1207-give.md |
| 6 | /create | ses_d8c05235affe2aQ2tbzBWe5dGr | command-1207-create.md |
| 7 | /wear + /trim | ses_d8c052354ffe1rNdOltBPFnRw6 | command-1207-wear-trim.md |
| 8 | /gamemode | ses_d8c052311ffevg8xchb7DKLVmT | command-1207-gamemode.md |
| 9 | /tp | ses_d8c05230cffekvMY3TrnNKS2Cv | command-1207-tp.md |
| 10 | /time | ses_d8c052306ffe3wg4QzCUAx2QXY | command-1207-time.md |
| 11 | /weather | ses_d8c035a61ffeeG1CzV4Trlqq6j | command-1207-weather.md |
| 12 | /home | ses_d8c035a4effeBWMYz1zZMl6Vhs | command-1207-home.md |
| 13 | /friend (singular) | ses_d8c035a35ffeXXDRtJlpC7E37S | command-1207-friend.md |
| 14 | /friends (plural) | ses_d8c0359e1ffeQGZxFz4LVMwvrn | command-1207-friends.md |
| 15 | /tpa | ses_d8c0359bbffeucUsptbBle2Q1P | command-1207-tpa.md |
| 16 | /tpaccept | ses_d8c03562dffef2cuF4w2RQhqEE | command-1207-tpaccept.md |
| 17 | /visit | ses_d8c035626ffe90vzzbWsMcR351 | command-1207-visit.md |
| 18 | /msg | ses_d8c035621ffex3fK2YhYKyRstk | command-1207-msg.md |
| 19 | /r | ses_d8c03561bffe7kSmXOn5IVDPTQ | command-1207-r.md |
| 20 | /test | ses_d8c034eb8ffe4nGIl2cSgw7ccG | command-1207-test.md |
| 21 | /testsave | ses_d8c00e041ffeGCCAWONckXCX1G | command-1207-testsave.md |
| 22 | /mirror | ses_d8c00e002ffevMUEoUtsP83mG9 | command-1207-mirror.md |
| 23 | /say | ses_d8c00dff2ffeFDhjq1aBr32xiJ | command-1207-say.md |
| 24 | /clearchat | ses_d8c00df83ffeVjQiwQqB1OqzfA | command-1207-clearchat.md |
| 25 | /leaderboard | ses_d8c00deffffeDYL2BtVgDNXkvy | command-1207-leaderboard.md |
| 26 | /auction | ses_d8c00ded2ffepX8hLvu5ol16tC | command-1207-auction.md |
| 27 | /shop | ses_d8c00de91ffeXIK9xUzQPevMEe | command-1207-shop.md |
| 28 | /op | ses_d8c00de7cffeIU6II0Ame0tXxy | command-1207-op.md |
| 29 | /deop | ses_d8c00dcfdffeem5cWl8yaiF2jM | command-1207-deop.md |
| 30 | /kick | ses_d8c00dceeffe6YhgSAlaLN0Oyc | command-1207-kick.md |
| 31 | /ban | ses_d8bfebcedffeRTlyYYMPwevOtv | command-1207-ban.md |
| 32 | /unban | ses_d8bfebb17ffe4fcN8GLXkxAIOv | command-1207-unban.md |
| 33 | /mute | ses_d8bfebb10ffeTEi71Z7z08KpKo | command-1207-mute.md |
| 34 | /unmute | ses_d8bfebabfffeL5UaT92VSrUgDR | command-1207-unmute.md |
| 35 | /list | ses_d8bfeb7acffevNdUmecPNsF1Vu | command-1207-list.md |
| 36 | /realm | ses_d8bfeb7a6ffe1tiiys8UwXmEun | command-1207-realm.md |
| 37 | /commands | ses_d8bfeb4adffeDXP2UQv6NFf3Zg | command-1207-commands.md |
| 38 | /painting | ses_d8bfeb4a6ffeMb45pqFNlHJU9W | command-1207-painting.md |
| 39 | /fire + /waterfx | ses_d8bfeb2f8ffe3O6MguWC6zuW02 | command-1207-fire-waterfx.md |
| 40 | /props | ses_d8bfeb2f1ffeMFXLGvyjQHc289 | command-1207-props.md |
| 41 | /rareloot | ses_d8bfca615ffeIkPCppr6FL4wNF | command-1207-rareloot.md |
| 42 | /skel | ses_d8bfc9cdbffeRsQ11Wfl42FBbB | command-1207-skel.md |
| 43 | /sneak | ses_d8bfc9cd6ffeuiYfVek53Mw2LX | command-1207-sneak.md |
| 44 | /worldkind | ses_d8bfc9c38ffeiI7mLWp2Sen2Nj | command-1207-worldkind.md |
| 45 | /summon (mob, item, frog) | ses_d8bfc984affelnoInh2nXNnjl3 | command-1207-summon.md |
| 46 | /pig | ses_d8bfc9845fferlq5Qd3HW4Wakk | command-1207-pig.md |
| 47 | /goto | ses_d8bfc95f7ffeTPf1P1VHWe5SMn | command-1207-goto.md |
| 48 | /heal | ses_d8bfc945bffeOWV3rMAQu2uHDX | command-1207-heal.md |
| 49 | /crystal | ses_d8bfc88b9ffegY78hxNLF79BjJ | command-1207-crystal.md |
| 50 | /bonus | ses_d8bfc88b1ffeYWKp8GzludiU5n | command-1207-bonus.md |

Two agents carry a pair of sibling commands (`/wear`+`/trim`, `/fire`+`/waterfx`), hence
50 agents -> 52 command spellings covered.

## Not yet launched (41) - dispatcher capacity, not a judgement on the command

`/worldrules`, `/mats`, `/seed`, `/reload`, `/kill`, `/back`, `/clear`, `/mana`,
`/pickup`, `/damage`, `/effect`, `/particle`, `/anims`, `/setblock`, `/fill`,
`/structure`, `/newdungeon`, `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`,
`/snowman`, `/trader`, `/fireflies`, `/bugs`, `/glassfx`, `/chime`, `/music`, `/birds`,
`/spawnpoint`, `/newworld`, `/regen`, `/fly`, `/book`, `/tossbook`, `/portals`,
`/lostbooks`, `/locate`, `/findblock`.

Each needs the same brief (read-only, installed 1207 image, one `command-1207-<cmd>.md`
report). A follow-up dispatcher can spawn them with the same prompt template.

## Deliberately not dispatched

- **Section 4 dispatcher-only candidates** (`/ctab`, `/boat`, `/echo`, `/hurt`, `/bomb`,
  `/burn`, `/look`, `/tree`, `/ride`, `/lock`, `/gm`, `/fx`, `/lb`, `/ah`, `/day`,
  `/night`, `/message`, `/reply`, `/top`, `/teleport`, `/jellycam`, `/hangdoor`,
  `/dungeons`, `/auctions`, `/setspawn`, `/keepbricks`, `/smite`, `/light`, `/throw`,
  `/shape`, `/stuff`, `/equip`, `/spawn`, `/skull`, `/shops`): **unconfirmed names, not
  proven included commands.** No claim is made that they exist. Some were touched
  incidentally inside a launched agent's scope (`/message` in /msg, `/reply` in /r,
  `/auctions` in /auction, `/teleport` in /tp, `/day`+`/night` in /time, `/echo` in
  /say, `/shops` in /shop, `/dungeons` in /dungeon scope) but each is only recorded if
  that agent can prove it.
- **Section 6 false positives** (`/global`, `/world`, `/hub`, `/spawn`,
  `/achievements`): not client commands.

## Rules given to every launched agent

Read-only static analysis of the installed 1207 image only; reuse existing HLIL/dumps/docs
and read-only disassembly; no fresh full Binary Ninja analysis per command; never attach to
or restart the client/services; no player data, credentials or private captures; no
modification of tracked files, the binary, saves or assets; no push; no long-running
background shell commands; unknown facts must be marked UNKNOWN, never invented.
