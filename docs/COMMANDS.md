# Pebble slash commands - working draft (build 2026121207)

**Draft, not publication-ready.** The reports have not all been independently
reviewed. In particular, a handler with no observed gate does not establish that
its dispatcher or surrounding session has no gate; see each report's UNKNOWNs.

Consolidated summary of a per-command, read-only static investigation of the installed
client:

- Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
  (40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
  The `Pebble.exe` in the repo root is the older 2026121206 build - every address here is 1207.
- Addresses are file offsets or image-base VAs. Conversion is section-dependent:
  for file-backed bytes in this build, `.text` uses `VA = file offset +
  0x140000c00`, while `.rdata` uses `VA = file offset + 0x140002400`.
- Method: one research agent per command, each working only from the installed image with
  read-only disassembly, existing dumps and docs. No client was attached or restarted, no
  save, asset or tracked file was touched.
- Details are in `.opencode-findings/command-1207-<command>.md`; some earlier
  reports were also copied to `_re/commands-1207/`. The command inventory is
  `.opencode-findings/command-inventory-1207.md`; launch status per command is
  `.opencode-findings/command-dispatch-1207.md`.
- Depth and confidence vary per report. Some claims below are awaiting verification;
  conflicting reports and any untraced outer gates must be resolved independently.

## Corrections this investigation made to the inventory

- `/testsave` is **not** a client command: the `0x1f37a70` byte run decomposes into
  `"/test"` + `"save the private test realm and return to your previous realm"`, shown only
  as a `/help` entry gated by the `.creative-test:` realm predicate and `client+0x3790`.
- `/dim home` is implemented as `@back`, not a separate home lookup.
- `/home` gates on realm key `== 1` (Hall) or inventory item `0x1f4` (magic mirror);
  the mirror capability byte `0x3bc0` is **not** consulted there.
- The message at `0x1f3a002` belongs to `/tpa`, not `/visit`.
- The `seed` immediate chain at `0x10b947a` is an item-name matcher (`0x127`
  wheat_seeds), not the `/seed` command.
- `/seed` reads `[client+0x8100]` (or `[client+0xE948]` when `[client+0x7FE0] == -1`).
- The `/lostbooks` worker report's alleged `lossbooks` typo is **incorrect**:
  `tossbook + 0x00fffff8` produces `lostbook` (the carry changes `s` to `t`).
  Length-specific branches compare `lostbook` and `lostbooks`; see
  `_re/test_command_literals.py`. The report's other claims remain unreviewed.
- The `/setblock` report's generalization that coordinates are truncated omits
  the three `floorf` calls at `0x140074fc8`–`0x140074fdf` in the normal
  block-setting path. Its `break` path is separate and was not rechecked here.
- The `/painting` reconstruction applied the `.rdata` file/VA delta to a
  `.text` address. Its actual literal begins at VA `0x14006a955`, with the
  comparison at `0x14006a95f` and branch to `0x14006c1a7` at `0x14006a962`.
- The `/reload` report incorrectly says the common command matcher only runs
  behind a connected test-realm gate. At `0x14006880a`–`0x140068811`, the
  `client+0x39c8 == -1` side goes to the same matcher via `0x140069e7e`.
  It also incorrectly denies that predicate `0x1411b0390` reads `client+0x3790`:
  it takes `client+0x680` and checks byte `[arg+0x3110] == 1`. These checks do
  not prove in-game `/reload` availability or cargo behavior.

## 1. Local command reports (outer gates may be unverified)

| command | dispatch evidence | notes |
|---|---|---|
| `/help` | help table entry 0; shared handler `0x14007D9C0` | paging `ceil(n/10)`; only a `.creative-test:` extra-entries gate; purely local. Per-page print bound and markup placeholders UNKNOWN |
| `/commands` | bare `commands` @`0x14006A92F` -> `0x14007D9C0`; `/commands` @`0x14006980D` -> MP list `0x140069870` | exact alias of `/help` in both arms; connection-state gates documented; which arm a session takes UNKNOWN |
| `/say` | `0x14006a5be-0x14006a68f`, len-3 table `0x141f1ba3c` | joins args, calls local chat printer `0x14021c670`; no chat packet. `/echo` is a separate 4-char arm requiring the literal `slain` |
| `/clearchat` | help 73 + array A[12]; branch `0x140068671` | exact 10-byte case-insensitive match after trim; clears the `0xb8`-byte chat Vec at `app+0xddd8/0xdde0`, zeroes scroll float `app+0x7a68`; purely local |
| `/mats` | compare VA `0x14006a6da` -> handler `0x14006b688` | aliases `/materials`, hidden `/mats find`; scans held chunks' 4096 block states, prints `materials of <realm>:` + per-material lines; no MP routing. Formatting details UNKNOWN |
| `/worldrules` | `0x14006a309` -> `0x14006b7b1` | argument-less; Home rules in the Home realm, else terrain-finish/burns/rock/world-trim lines + dimension modifier list (legacy-rules line when empty) |
| `/mana` | arm `0x14006a77b` -> `0x1400700c8` | sets `client+0xe680`, clamped to max = `stat+0xede8+10`, 2 units/star; routed via table2 `0x141F1BA3C`, not the realm table `0x141F1BA10` |
| `/heal` | len-4 table `0x141f1ba3c` -> chain `0x14006a694`, match `0x14006a76e`, arm `0x14006fe97` | health `client+0xe67c` = `max(2, 20+bonus_health+min(equipment,16))`, prints `§aHealed.`; outer session gates `0x140068f34/0x140068f41`, deny-list `0x1411e3780` (allowed by default) |
| `/pickup` | arm `0x14006CA2A` (name `0x14006AB61`) | heart/hearts/star/stars/mana, n clamped 1..16, argc-only gate; spawns pickup entities via `0x140F82C70`. Collection effect and outer gates UNKNOWN |
| `/crystal` | match `0x14006ae0f` -> `0x14006c5ed` | heart\|hearts\|mana\|star + optional x y z; places block `0x1300|variant<<2|random bit` at the first valid air cell scanning down |
| `/kill` | `0x14006A72D` -> `0x14006EAEB` | no-ops when dead (`client+0xE6E2`), clears hurt cooldown (`client+0xE684`), applies 1000 damage cause `0x29` source `fall_hurt` (cause `0x19` for hidden `/kill lurker`); runs the normal death path (dead flag, first_death, death site read by `/back`). Respawn teleport UNKNOWN |
| `/back` | `0x14006a720` -> arm `0x14006e7ba` | purely local; requires joined session, recorded death origin `client+0xe388..0xe3a8`, matching recorded/current realm `client+0x7fe0`; writes position-related fields `+0xe628..+0xe63c`, prints `Back to where you died: x y z`, does not consume the record |
| `/clear` | `0x14006a138` -> `0x14006c169` | zeroes Inventory (`client+0x6d50`) stack/slot regions and a purse dword (sound `purse_out`, folded into `+0x358`), prints `§7Inventory cleared.`. Server reconciliation UNKNOWN |
| `/damage` | `0x14006AB46` -> `0x14006C4BD` | amount clamps 1..40 (default 2); hit origin 2 units ahead from pos/view angles; `sub_1401FE480(client, amount, &hit, "hurt", 4, 0x29)` subtracts health at `0x140200588` + 0.5 s cooldown. The help text's "raised sword blocks half" is **UNCONFIRMED** (only `(damage>>1)+1` on the shield_block path) |
| `/fly` | match `0x14006a5b8` -> arm `0x14006e3b0` | the handler requires `client+0xee11 != 0` and toggles `client+0xe6e1`; the inspected mode-application path sets that flag for mode bytes 1 and 2. Whether an outer session gate allows this arm is unverified |

## 2. Local commands behind a realm / owner / test gate

| command | gate | notes |
|---|---|---|
| `/home` | realm key `== 1` (Hall) or item `0x1f4` magic mirror | parser `0x1400694d3-0x1400694e3`, arm `0x140069d61`; item record `0x1410b474a`; `0x3bc0` not consulted; message VA `0x141f43877`, Magic Mirror help VA `0x141f4397a` |
| `/test` | owner byte `0x3790` (sole writer `0x1402acc49`, PBTEST.4) | exact 5-byte dispatch to `sub_14014c860`; leave/enter branches via `0x3788`/`0x3794`; 12 enter preconditions; local test-scenario realm switch |
| `/painting` | `sub_1411b0390` (owner `0x3790==1`, realm `0x3bc8==2`, realm name `.creative-test:`+suffix) | 8-byte `painting` compare at `0x14006a955`–`0x14006a962`, then gate at `0x14006c1a7`–`0x14006c1b4` and handler call at `0x14006c1c0`; reported painting-grant details remain under review |
| `/bonus` | reachable only on the `[client+0x39c8] == -1` (no joined realm) side of the realm branch at `0x14006880a` | arm at VA `0x14006a180` -> `0x14006cdf4`; parses 2 optional i32s, doubles+clamps (hearts 0..20 HP, stars 0..10 mana), writes `client+0xede4/+0xede8`, caps current health/mana down; purely local |
| `/new dungeon`, `/new village` | `0xee10==1`, `0xe6e2==0`, `0x3768==-1`, `0x2780==2`, `0x1411b0390` twice | `/new` handler `0x140078a80`; dungeon/village -> `0x140076700`; test-realm rejection message at `0x140069478` |
| `/rareloot` | test-realm predicate `0x1411E3780` (which allows it) | local-only dispatch, `rare`/`rareloot` compares `0x14006A81C`/`0x14006AA24` -> call `0x1400D07B0`; subcommands sword/gold/chest/shop/goldchest |
| `/worldkind` | local dispatcher chain follows `client+0x39c8 == -1`; other outer routing unverified | alias `/worldtype`; stores a pending kind byte at `0x141E834D8`; next world layout maps it to mode 4/5 (or 3 with `PEBBLE_LAYOUT=streamed`) then clears it; MP routing unproven |
| `/props` | outer UI-state routing gate `0x14003b6f9-0x14003b713` (`client+0xee16`, semantics unproven) | top-level token VA `0x14006a1da` -> `sub_1402e2b60`; usage `§cUsage: /props furnace|fuel|cook|flint|take|oldfurnace x y z ...`; effects staged via `client+0x88a0/+0x88f0` protocol entries |

## 3. Multiplayer / operator commands

Server-side authority is the server; the client only intercepts and sends.

| command | gate / wire | notes |
|---|---|---|
| `/op`, `/deop` | `client+0x5ec8` (matches `0x140068c2b` / `0x140068cb4`) | queued as a tag-`0x49` record via `0x1411a1a70`; server `operator`/`operator_changed` feedback; `.creative-test:` refusal; `/deop <player>` is exactly one arg. Wire carrier, arg syntax and official authorization UNKNOWN |
| `/kick` | `client+0x5ec8==1 && client+0x5eca!=0` | `<player> [seconds:u32]`; tag-`0x4d` Moderate, action kick=0; failure prints `That command is unavailable in this session.` |
| `/ban` | same gate pair (`0x140068b9a-0x140068bad`) | `moderate` message, action 1 ban / 0 kick / 2 unban, seconds u32; usage toast `Use /ban <player>.`; no local handler on gate failure |
| `/unban` | same gate pair; match `0x140068d6a` | one arg; tag-`0x4d` with `Moderation::Unban=2` via `0x1411a1a70`, no local effect; test-realm refusal `0x140069d42` |
| `/gamemode` | help 18 + array B; operator path gated on `[+0x5ec8]` | operator path sends tag-`0x4b` mode byte; otherwise forwarded; `.creative-test:` bypass; `[+0x3788]` chat gate; spectator notice `You are spectating, unseen: /gamemode 0 to chat.` |
| `/tp` | `0x5ec8` for the `<player|home>` form | local form `/tp x y z` is an alias of `/teleport` (`~`/`^` parsing, direct position write); MP form sends tag-`0x4a`; `/tp home` skips the `/home` mirror check |
| `/time` | local: none; realm form via `0x5ec8`/`0x3878`/realm checks | local `0x14007eca0` writes `client+0xe950` (day/morning 1000, noon 6000, sunset/evening 12000, night 13000, midnight 18000, dawn/sunrise 23000); hidden `/day`, `/night`; realm handler `0x1400ddfb0` sends tag-`0x5c`; operator help `0x141f45005` |
| `/weather` | local vs realm routing | local `0x140181f20`, realm `0x1400de740`; parser vocabulary and gate fields in the report |
| `/realm` | `client+0x577c` for the lookup form | `/realm [name]` -> `0x14006b530`; joins a kind-2 dimension realm by name or sends a tag-`0x77` lookup; no operator/gamemode/mirror gate in the arm itself |

## 4. Chat / social

| command | gate | notes |
|---|---|---|
| `/msg` (+`/message`) | `[client+0x6211]` (PBDMSG v4 latch, written `0x1402acbd2`) | `0x14006951b`/`0x140069618` -> `0x14006962b`; sends tag-`0x2f` `direct_chat {player,text}` via `0x1411a1a70`; no privilege/gamemode/realm/mirror gate |
| `/r` (+`/reply`) | same `client+0x6211` | array A entry 7, `0x140069468` -> `0x14006b370`, shared with `/reply` via the 6-byte compare `0x14006a05a`; error `Private messages are unavailable on this server.` |
| `/tpa` | `client+0x3bc0` OR item `0x1f4` | client-side only (`0x140069527` -> `sub_1400df810`); the only `0x3bc0` writer is the PBFRTV arm at `0x1402acc66`; mirror message VA `0x141f3c3a2`; array A lists `/tpa` unconditionally |
| `/tpaccept` | pending-request field `client+0x3b38` | exact match `0x140069845` -> local `sub_1402c96b0`; sends internal message `0x3f`, emits an "accepted" notice; no mirror/privilege/gamemode/realm gate |
| `/visit` | mirror byte `0x3bc0` (else `That command is unavailable in this session.`) | match `0x14006a073`; friends-list gate `sub_1400dfc80`; join `sub_1400e00b0` (requires `0x3bc0==1`) -> `sub_14029be80`; messages VA `0x141f3c4a6`/`0x141f3c460`/`0x141f3c47c` |
| `/friend`, `/friends` | realm/session gate when the UI opens | `/friend` is dispatched via a 7-byte split compare VA `0x140069553`; `/friends` at `0x140069605`; both converge on `0x140069a99`, which parses no subcommands and opens friends UI kind `0x16` (`app+0xea90` -> panel `0x1402c2f00`); mirror/chat gates live inside the panel |
| `/mute` | `[app+0x39c8] != -1` for the self check only | array A entry 10, arm `0x1400694ff`, shared handler `0x1402cbfb0` with `/unmute`; `/mute <player>` or bare `/mute` to list; `You can't mute yourself.` at `0x1402cc2f0`; mute Vec `app+0xd768` in settings (key `muted`), consumed at `0x1402a034c/0x1402a03d0/0x1402a0450` |
| `/unmute` | none found | array A entry 11, `0x14006956a` -> `sub_1402cbfb0`; removes the name from the in-memory mute list; future-chat suppression unproven |
| `/list` | none | `0x1400694e9-0x1400694f9` -> `0x14006bdf2`; prints `Online (N): names` from roster `client+0x55a8/+0x55b0` (`0x50`-byte records, name at `+0x40`) |
| `/leaderboard` | none at dispatch | help 74 + table A; opens menu id 20; menu tabs/columns and wire schema verified. Client request serialization and the `lb` alias UNKNOWN |

## 5. UI / economy

| command | notes |
|---|---|
| `/shop` | help 76; dispatcher prefix arm; full usage grammar, local world-shop vs server-shop routing, availability/time gates with branch addresses, embedded catalogue, protocol cross-check |
| `/auction` | help 75; `/auction` and `/auctions` -> Auction House menu `0x11`; `/auctions` is a real token-chain alias of `/ah`; no dispatch gate, UI connection/realm/account gates at `0x14033953C` and `0x140340C32` (semantics UNKNOWN) |
| `/create` | `0x14006aaf0` -> `0x14010fce0`; wand/ring/trim/cape parsers; local give path wand=310, cape=297, trim=598; ring generator unresolved |
| `/give` | `0x14006a6c0` -> `0x14006bdb4` -> `sub_14007b240`; no gate; the `live world` messages belong to the creative-stack path `sub_1402f3010` |
| `/wear`, `/trim` | local handlers `sub_140080220` / `sub_14007f590`; argument, slot and item-eligibility checks apply; outer dispatcher/session gates and inventory synchronisation need verification. Trim sources include none/world/mystical/bound + gear-effect ids; slots default `all`, plus hand/armor/shield/ring/cape/back/accessory |

## 6. World generation / editing

| command | notes |
|---|---|
| `/new` | all 7 help forms exist; `new` match `0x14006a58e` -> `0x140078a80` (dim/dimension `0x140076fe0`, dungeon/village `0x140076700`, boss arena inline, loot `0x1411cf6a0`, world `0x140213d20`); routing predicate `0x1411e3780` classifies only dungeon/village/loot as local; no `0x3790`/`0x3bc0` access in the handler region |
| `/dim` | `0x14006a51c` -> `0x1400781f0`; random/seed -> `0x140076fe0`; `home` = `@back`; `hall`/`hub` -> `0x140273130`; only realm-directory presence (else `That world is not written anywhere.`) and seed parsing |
| `/loot` | families overworld/dungeon/village/hell/sky (+aliases), tiers bad\|mid\|good\|better\|best\|rare or numbered (village mid/good/rare), modes normal/stacks/single; handler `0x1411cf6a0` shared with `/new loot`; places a tier-styled chest 2-5 blocks ahead |
| `/seed` | arm `0x14006A86A`; prints `§7Seed: §f<decimal>` |

## 7. Entity / animation / dev commands

| command | notes |
|---|---|
| `/summon` | 3 help entries; local handler `0x1400651d0` at `0x14006ab0b`; the 36-entry completion table at `0x141f366b0` includes `item`, not 36 proven mob types; forms mob/item/frog/snowman/trader. Outer gates and numeric entity IDs remain unverified |
| `/pig` | help 31; `0x14006a4ee` -> `0x140079280`; 13 action spellings; 32-block radius; sniff/play/ride need a second pig. Struct semantics and pose replication UNKNOWN |
| `/goto` | help 32; `0x14006a747` -> `0x14007d500`; coordinate parser `0x140077a40`; nearest pig/skeleton within 48 blocks; no gates; entity writes `+0x28`, `+0x2c..0x34`, `+0x220` |
| `/skel` | hidden; cmp `0x14006a7a7` -> `0x14006ee27`; animates the nearest qualifying entity within 32 blocks; no gates, no network send; `left` selected by any second arg starting with `l` |
| `/sneak` | hidden; match `0x14006a23f` -> `0x140f76e40`; startle/hurt/die/fuse/windup/fidget + hidden aliases; no gates, no network send |
| `/mirror` | hidden; match `0x14006ab7c` -> `0x1402dfa60`; no capability gate; `hold` writes item `0x1f4` into the hotbar slot and arms mirror-view; `bed [x y z]` writes block states `0x1d80/0x1d84` (id `0x76`) + `0x180` (id 6), then `0x14025a410` removes `0x1d80`-family blocks and spawns effect `0x26` (net result unverified) |

## 8. Reports needing further review

- `/reload` - the realm-absent alternate route and owner-byte corrections above supersede
  contrary claims in the report; actual runtime reachability, cargo linkage and a register
  encoding remain UNKNOWN. Its other claims are not independently reviewed.
- `/painting` - the compare/gate call were checked above; the report was reconstructed from the worker's returned
  observations after it hit its step limit; its dispatch address was corrected by the
  dispatcher, other control-flow claims are not independently re-verified.
- Individual `/wear`, `/trim`, `/fire` and `/waterfx` reports exist but need independent review. Paired reports
  (`command-1207-wear-trim.md`, `command-1207-fire-waterfx.md`) also exist.

## 9. Reports awaiting review (snapshot)

`/effect`, `/particle`, `/anims`, `/setblock`, `/fill`, `/structure`, `/newdungeon`,
`/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`, `/snowman`, `/trader`,
`/fireflies`, `/bugs`, `/glassfx`, `/chime`, `/music`, `/birds`, `/spawnpoint`,
`/newworld`, `/regen`, `/fly`, `/book`, `/tossbook`, `/portals`, `/lostbooks`, `/locate`,
`/findblock`.

## 10. Dispatcher-only candidates - NOT commands

These names appear as string immediates in the dispatcher but are **not proven commands**
and are not claimed as such: `ctab`, `boat`, `echo`, `hurt`, `bomb`, `burn`, `look`,
`tree`, `ride`, `lock`, `gm`, `tp`, `fx`, `lb`, `ah`, `day`, `night`, `message`, `top`,
`reply`, `teleport`, `jellycam`, `hangdoor`, `trophies`, `dungeons`, `auctions`,
`setspawn`, `keepbricks`, `smite`, `light`, `throw`, `shape`, `stuff`, `equip`, `spawn`,
`skull`, `shops`. Some were incidentally proven as aliases inside a command's scope
(`/message`, `/reply`, `/auctions` = `/ah`, `/day`, `/night`, `/teleport`); the rest still
need name confirmation.

## 11. False positives - not commands

`/global`, `/world` (server-side chat words / prose), `/hub` (path `src/dims/hub.rs`),
`/spawn` (only inside `/spawnpoint` and prose), `/achievements` (`src/achievements.rs`),
and asset-path runs such as `/assets/...`, `/ui/...`, `/textures/...`.
