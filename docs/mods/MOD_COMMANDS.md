# Pebble mod commands

Complete command reference for the clientside mods, the local proxy, and the
private-server mods in this repository.

> **Build reference.** This document describes Pebble build `2026121602`
> (`D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`,
> SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
> 45,645,824 bytes, image base `0x140000000`). Every mod in the default set
> targets that exact build and SHA. Source filenames still end in `*_1207.py`,
> but the default set's patchers and constants are for 2026121602. Build
> `2026121207` is mentioned only as the historical baseline.

## 1. Quick start

### Clientside mods (built-in Python memory patches)

```powershell
# List every built-in mod and patch (75 patches from 13 built-in mods)
mods\launch.cmd

# Verify against the installed 2026121602 Pebble.exe (writes nothing)
mods\launch.cmd --dry-run

# Launch the local emulator + mods (services must already be running)
mods\launch.cmd --launch --local

# Launch through the local proxy or against the official server
mods\launch.cmd --launch --proxy
mods\launch.cmd --launch

# Optional: on-disk patched copy instead of memory patching
mods\launch.cmd --launch --copy
```

- Default mod set: the 13 built-in Python mods in `mods/clientside/src/`
(including `test-realm`, `styled-chat-format`, `summon-1602` and `no-splash`); the server-owned mods
in `mods/znw/mods` load on top when the submodule (or a sibling/`PEBBLE_EXTRA_MODS`
root) is present. The 1207
  `summon-unlocker` is not enabled; `summon-1602` supplies 1602 `/summon <mob>`
  for the 27 known 1602 mob kinds. No `.pbmod` files are needed; `.pbmod` is
  an optional export format via `--mod FILE.pbmod` / `--mods-dir DIR` or
  `python -m mods.clientside.src.build_pbmod --out <dir>`.
- The installed game is not modified by default. Memory mode patches only the
  suspended child; `--copy` is the optional on-disk mode that writes a cached
  `<first-mod>-<hash>.exe`.
- `PEBBLE_HANDED_OFF=1` is set automatically so the updater does not silently
  hand off to an unpatched installed build.
- All built-in mods target build `2026121602` and its exact SHA-256; a
  different build is refused. See section 6 for verified anchors and
  [`docs/tooling/OFFSETS.md`](../tooling/OFFSETS.md) for re-harvesting after a client
  update, plus [`mods/clientside/LAUNCHING.md`](../../mods/clientside/LAUNCHING.md)
  for launch recipes and [`mods/clientside/LLM.md`](../../mods/clientside/LLM.md)
  for agent instructions.

### Slash prefix: `/` versus `//`

With the `slash-prefix` mod loaded:

- Single `/` is the **custom command prefix**. `/foo` is rewritten to `.foo`
  and runs through the dot-command hooks/client mods and then the proxy.
- Double `//` reaches the stock client's vanilla slash dispatcher. Use
  `//give`, `//tp`, `//realm`, etc. for the stock built-in handlers.
  In **local routing** (the `--local` preset, or
  `--worldedit-routing local`) `//pos1`, `//pos2`, `//set <block>`,
  `//replace <from> <to>`, `//copy` and `//paste [flags]` and `//undo [count]`
  are rewritten to the local server's `.pos1`, `.pos2`, `.set`, `.replace`,
  `.copy`, `.paste` and `.undo` WorldEdit commands.
  In **server routing** (`--proxy` or any non-emulator server) every `//...`
  line is left untouched so it reaches that server's own WorldEdit verbatim.
- On 2301 and 2801 `slash-prefix` forwards `/c` as `.c` for the server toggle.
  It handles `/s` (bare), `/fly`, `/gold`, `/spawn`,
  `/setspawn`, `/spawnpoint` and `/hub` directly; `/clearchat` stays with the
  stock client, `/cc` and `/cls` call the stock dispatcher, and
  `/summon ...` is rewritten to `.s ...`.
- Plain dot commands (`.godmode`, `.speed`, `.give`, ...) still work without
  `slash-prefix` for commands that the stock client forwards as plain chat.
  Unknown single-slash commands are normally eaten by the stock client.
- **Build 2001 chat box:** the 2001 client originally routed only lines
  starting with `/` into its command chain; a line starting with `.` typed in
  the same box was sent as ordinary chat (the server logged
  `unknown cheat command: .godmode`). `slash-prefix` widens that first-byte
  test, so `.foo` now enters the chain exactly like `/foo`, and `//foo` is
  unchanged.  The stock dispatcher claims dot lines without forwarding them,
  so `slash-prefix` also makes it decline them: a dot line that no local mod
  consumes is then sent to the server once through the stock chat send
  (`.home`, `.where`, `.test`, `.pos1`, `.tpa`, ... all work again).  `.hub` /
  `/hub` arm the Hall landing snap, join the Hub and snap on arrival; on 2103
  inside our Hub they are forwarded instead (no snap): the server reloads the
  read-only Hub when it was in `/edit` mode or answers `Already in the Hub.`
  when it is already read-only (1602/2001 still swallow the line locally).
  Local commands
  (`godmode`/`god`/`heal`, `back`/`kill`, `speed`, coordinate `tp`,
  `summon`/`s`, clear-chat) are consumed with no frame.  Plain chat (no
  `.`/`/` prefix) is unaffected.
  The 2001 chat entry style is now initialised before the printer copies it
  (the chat-entry trampoline), so a line renders with its intended style
  instead of the previous stale one; verified in game for server replies,
  local replies, the viewer's own echo and another player's line.

### Proxy and local server

```powershell
# Official-server proxy: listens on 127.0.0.1:28443 -> pebbleworlds.com:28443
python _re/proxy.py
mods\launch.cmd --launch --proxy

# Private local emulator (or: powershell -File _re\start_local.ps1 -NoGame)
python _re/server.py
mods\launch.cmd --launch --local
```

Proxy and emulator both default to port `28443`; do not run them on the same
port simultaneously. Proxy commands are local to your connection and never
grant server permissions. Use disposable profiles/saves when testing.

## 2. Clientside mod commands

These are implemented by the built-in mods in `mods/clientside/src/`. All are
local client-side changes; the server still owns permissions, inventory
validation, world state, and damage it chooses to send.

### `.godmode` damage immunity (`/god` alias) and `.heal`

**Mod:** `god-mode` (0.4.0, 3 patches)

| Command | Aliases | Effect |
|---|---|---|
| `/godmode` / `.godmode` | `/god` / `.god` | Toggle local damage immunity. Prints `God mode enabled.` / `God mode disabled.` While enabled, the local damage function returns immediately: no health loss, knockback, hurt cooldown or death. |
| `/heal` / `.heal` | none | Set local health to the client's computed max health and print `Healed.`. |

- `/godmode` is the main command; `/god` is an alias. Both accept trailing
  whitespace/arguments (for example `/godmode now` toggles).
- Both lines are consumed client-side and never reach the proxy or server.
- The god-mode flag resets to off when the client restarts.
- God mode does not make the server believe you are invulnerable; it only
  suppresses the client's local damage path.
- `god-mode` combines with all other shipped mods (it uses the mapped zero
  tail of `.reloc`).
- **Native (opt-in):** `god_mode.chat` (`Entry::Jmp` at `0x14003FB6D`) replaces
  the chat hook when requested - it supersedes only the `chat-hook` patch, the
  stub that owns the flag byte stays - and `god_mode.damage` replaces the damage
  hook. Enable them with `--native-mods god_mode.chat,god_mode.damage`;
  `--no-native` restores the assembly stubs.
- **1602 anchors:** chat hook `0x14003FB6D`; damage hook `0x1402A2BD0`
  (resume `0x1402A2BD6`); health field `0x145A4`; max-health routine
  `0x1400CF400`; realm discriminant `0x8570`. The damage hook also returns
  immediately in the Hall (`0x8570 == 1`). The 1207 max-health routine was
  `0x1400C61D0` and the damage hook `0x1401FE480`.
- **2001 anchors:** chat hook `0x140079466` (plain-chat path entry in the
  chat-submit function `0x140079310`, replayed continuation `0x14007946E`);
  damage hook `0x140300760` (resume `0x140300766`, the player damage/death
  function - the mob damage core is `0x140AC82F0`); health field `0x19DF0`;
  max-health routine `0x1400E96C0` (called with the client and compared
  against `[client+0x19DF0]`); realm discriminant `0x6DC0`; printer
  `0x1403243D0`; epilogue `0x140079808`; stub `0x1433F6910` (`.reloc` mapped
  tail `+0x110`).

### `.back` / `.kill`

**Mod:** `back-command` (0.1.0, 3 patches)

| Command | Aliases | Effect |
|---|---|---|
| `/back` / `.back` | none | Return to the position recorded at your last death. Works after respawn while you are still in the same realm. Replies `Back to where you died.`, `No death to go back to.` or `You died in another world. Go back there first, then /back.`. |
| `/kill` / `.kill` | none | Die through the client's normal damage/death path: death screen, `died` frame and grave, as if killed by the void. Works even with god mode on (the call enters the damage function past god mode's early-return hook). |

- Both lines are consumed client-side and never reach the proxy or server.
- **Native (1602):** `back_command.chat` (`Entry::Call` at the chat hook,
  `--native-mods back_command.chat`) replaces the stub, its data and the hook
  with compiled Rust (`src/mods/back_command.rs`); `--no-native` restores the
  Python patches unchanged. The 2001 table stays Python.
- The death point comes from the client's own DeathOrigin record
  (`client+0x13E40`: position, realm length `+0x10`, realm pointer `+0x18`),
  written by the normal death path, so god-mode-prevented damage never records
  one. `/back` does not consume the record and can be used repeatedly.
- `/back` restores position, previous position and velocity, but not the look
  direction: the DeathOrigin record does not store yaw/pitch.
- **1602 anchors:** chat hook `0x14003FB82` (formatter call, resume
  `0x14003FB87`); death record `0x13E40`; current realm `0x1CC0` /
  `0x1CD8` / `0x1CE0`; position / previous / velocity `0x14550` / `0x1455C` /
  `0x14568`; yaw / pitch `0x14574` / `0x14578`; health `0x145A4`; hurt
  cooldown `0x145AC`; dead flag `0x1460C`; fly guards `0x14DF5` / `0x14DF6`;
  damage/death function entry `0x1402A2BD0` (stub enters `0x1402A2BD6`).
- **2001 anchors:** hook `0x1400793BF` (`test al,al; jne 0x140079808`, after
  the dispatcher call; resume `0x1400793C7`), stub `0x1430DAE73`, data
  `0x142FBC740`; DeathOrigin record `client+0x19648` (realm tag/len `+0x10`,
  pointer `+0x18`), current realm `0xEB50` (tag) / `0xEB78` (key length) /
  `0xEB70` (key pointer); position / previous / velocity `0x19D9C` /
  `0x19DA8` / `0x19DB4`; health `0x19DF0`; hurt cooldown `0x19DF8`; dead
  flag `0x19E58`; fly guards `0x1A3E9` / `0x1A3EA`; damage/death entry
  `0x140300760` (stub enters `0x140300766`); `void` cause string
  `0x142702975`, kind `31`.

### `.supporter <player> [tier]` / `.supporter off <player>` / `.supporter list` (server command, admin only)

**Server:** `_re/server.py` and znw `GameServer.Supporter.cs` - no client patch.

```text
.supporter test              # grant the default tier ("supporter")
.supporter test all          # grant a named tier: supporter, early_days, pebble, all
.supporter off test          # revoke
.supporter list              # every stored supporter
```

- Grants are stored per account (`supporters.json` in the local server state,
  the account's player JSON in the C# server) and survive restarts.
- On grant (and on every later join) the server sends only the frames the 2103
  client is proven to accept: `supporter_reward` (no payload - it sets the
  client's supporter state, which drives the gold name pigment, the gold cape
  and the reward items) and, for the tier-cap tiers, `tier_cape` with a valid
  `TierCape` value (`early_days` or `pebble`; there is no gold tier cape). The
  gold chat name comes from the `name_styles` roster style `gold`.
- `shop_grants` is deliberately not sent: a raw `{"item":..,"n":..}` grant
  makes the client drop the connection and reconnect ("Reconnecting to check
  the fitted tool."), which is the path that crashed it.
- Non-admins get `That command is admin-only.`; unknown tiers list the valid
  ones; an offline or unknown player is refused.
- What is proven and what is not: see
  [`docs/builds/2103/supporter-packets.md`](../builds/2103/supporter-packets.md).

### `.potling` (server command + Hub potlings mod)

**Server:** `_re/server.py` `potling_command` and znw `GameServer.Potlings.cs`;
**Mod:** `hub_potlings` (the `0x16` spawn marker).

```text
.potling <8 hex id> <portal 0..7>   # a Hub client reports a potling crossing
.potling list                      # admin: accounts with a potling window
.potling reset <player>            # admin: clear one account's window
```

- A player leaving OUR Hub through a door carries one potling into the
  destination world (the 2103 client only moves mobs between realms on the
  player's portal transit). Each account receives at most one potling per
  window - profile `potlingWindowHours`, default 24 h, persisted per account -
  and a blocked account gets only `A potling peeked through your portal but
  hopped back - you already had one today`.
- The arrival is the `0x01 0x16 S<id><x><y><z>` marker (1/64-block position),
  applied by the `hub_potlings` mod on the 2103 client: it appends one kind-15
  record through the game's own mob spawner and names it with `id`. It goes to
  every client of the destination realm, so it does not depend on the realm's
  simulation authority; older portal-born potlings of the world are killed
  first (the one-per-world rule).
- The explicit report resolves the portal's current rotation destination; a
  client outside OUR Hub or an id outside the Hub potling id space is ignored.

### `.speed <1-5>` (server-owned mod)

**Mod:** `hub_speed` in [`znw_pb-server/mods/hub_speed`](https://github.com/notBlubbll/znw_pb-server/tree/main/mods/hub_speed) - loaded as an extra mod (see "Extra mods").

- Sets a local 1x-5x multiplier on the per-tick speed stat (`client+0x145EC`)
  and doubles it automatically inside the Hall. Valid values are admin-only
  (`client+0xB550`); non-admins fall through and the server replies
  `Speed is admin-only.`, invalid values get `Use /speed <1-5>.`.
- The mod's README documents the hooks (`0x14003FB72`, `0x1402D92A9`) and the
  `.tls` cave.



### `.tp <x> <y> <z>` coordinate teleport and `.tp <player>`

**Mod:** `tp-command` (0.3.0, 4 patches)

```text
/tp 100 70 -40
/tp ~ ~1 ~
.tp 100 70 -40
.tp znwtestB
/tp znwtestB
```

- Intercepts `.tp <x> <y> <z>` and `/tp <x> <y> <z>` on the chat-submit path
  and calls the client's local coordinate-teleport routine directly, with no
  operator/session gate.
- Accepts relative coordinates (`~` and `^` as supported by the client's
  routine); the client then streams its new pose upstream like normal
  movement.
- Requires exactly three coordinate tokens. Malformed forms are left to the
  normal chat path; the proxy replies `Use .tp <x> <y> <z> (~ for here)`.
- The one-token form `.tp <player>` / `/tp <player>`: on **1602** the client
  mod teleports instantly to that player's pose with no `teleport_request` /
  `teleport_accept`: the name is resolved in the client's online roster (exact
  name or unique prefix, case-insensitive, the same rule `.tpa` uses) and the
  pose is taken from the client's remote-player entry. Replies on 1602:
  `Teleported to <name>.`, `<name> is not in this world.` (target not among the
  remote players), or `No player named <name>.` (no unique roster match). On
  **2001** the client does not consume the name form: the server owns it (see
  the 2001 bullet below), so the line reaches the emulator as a dot command
  and is answered there. There is no permission gate: this is a private-server
  cheat command.

- Without `tp-command`, the proxy can parse `.tp` and reply, but the stock
  client ignores its own id in pose frames, so the proxy alone does not
  reliably move the player.
- **Native (1602):** `tp_command.chat` (`Entry::Jmp` at the chat hook,
  `--native-mods tp_command.chat`) replaces the whole 1602 chain (hook,
  coordinate stub, player stub and data) with compiled Rust
  (`src/mods/tp_command.rs`); `--no-native` restores the Python patches
  unchanged. The 2001 tables stay Python.
- **Build 2001:** `.tp x y z` is ported (hook `0x1400793A2`, teleport routine
  `0x14007C050`, stub in the `.reloc` mapped tail at `0x1433F6800`). The
  one-token `.tp <player>` form is **server-side**: the 2001 client has no
  evidenced remote-player pose store (the roster is `client+0xB728`, but no
  stable pose container is reachable from it - see
  [`docs/builds/2001/remote-players.md`](../builds/2001/remote-players.md)),
  so the 2001 player stub only classifies the line: one non-coordinate token
  is handed back to the dispatcher (no local reply, no local snap) and the
  server resolves it. The server keeps every player's pose and realm, so it
  answers same-realm only: `Teleported to <name>.` after a `teleported` frame
  to the target's pose plus one block to the side, `No player named <name>.`,
    `Several players match '<name>': <matches>.`, `<name> is not in this world.`,
  `You cannot teleport to yourself.`, or
  `Their position is not available yet.`. It never sends a `teleport_request`,

  never moves the target and never joins another realm. Its 2001 stub/data are
  at `0x142FBC800` / `0x14313F8D0` (the earlier `.data`/`.rdata` proposals were
  not free at runtime). The 2001 online roster is `client+0xB728` (0x50-byte
  records: id `+0x28`/`+0x30`, name `+0x40`/`+0x48`), and `client+0xD9B0` is the
  dimension directory (0x180-byte records), not a player list.

- **1602 anchors:** hook `0x14003FB60` (offline arm `0x140041696`);
  `tp.teleport_routine = 0x14006F1C0` (was `0x140077E20`). Position /
  previous / velocity are `0x14550` / `0x1455C` / `0x14568` (was
  `0xE628` / `0xE634` / `0xE640`); the cleared state block is still `+0x80`
  for length `0x348`. Player form: roster `client+0xAC00` (0x50-byte records,
  name `+0x40`/`+0x48`, id `+0x20`/`+0x28`), remote render entry
  `client+0x1180` (count `+0x1188`).

### `.look <yaw> [pitch]` / `.look at <x> <y> <z>` (`look` native mod, 2103)

**Mod:** `look` (native hook `look.command`, opt-in with `--native-mods look.command`)

A debug aim command: writes the local player's camera angles directly instead of
turning with the mouse (a background-driven client cannot turn the camera).
Angles are degrees on the command line and radians in the client fields: yaw
`client+0x19D60`, pitch `client+0x19D64`. The client convention (measured:
`docs/server/PROXY.md`, and the local server's view ray) is
`forward = (-sin yaw, sin pitch, -cos yaw)` scaled by `cos pitch`, so positive
pitch looks up and yaw +90 faces -X. `.look at` aims from the player position
`client+0x19D3C` (eye height +1.6) at the target's centre. Both reply
`Looking <yaw>, <pitch>.` in radians; invalid arguments print a usage line.

The hook is the local-command scan's miss exit (`0x143246C9B`, the 5-byte `jmp`
to the miss router) rather than a table row: all seven rows are taken and the
0x130-byte `.rdata` cave that holds them is full (7 rows + the helper data block
+ a helper code piece), so extending the table would mean moving another mod's
data. A line no row claimed arrives at the miss exit with the row handler's
contract (text in rsi/rdi, client in the scan's client slot); `.look` is claimed
there and every other line replays the displaced `jmp`.

Proven in game on 2103: `.look 90` turned the view, `.look 0 -90` looked down and
`.look 0 90` up (pitch sign confirmed), `.look at` reported the computed angles.

### `/summon` and `.s` (1602 mobs + proxy item mirror)

**Default 1602 behaviour:** `slash-prefix` rewrites `/summon <...>` to
`.s <...>`. The `summon-1602` mod handles `.s <mob>` for the 27 known 1602
mob names/kinds `0..26` and the critter/pig names `pig`, `skeleton`,
`red_skeleton`, `goblin`, `mage`, `goblin_mage`, `horse`, `deer` (spawned
through the separate 0x3b8-byte critter collection) and spawns locally;
`.s item <item> ...` (and any other non-mob token) falls through to the
proxy's item-entity mirror.

```text
/summon potling          # summon-1602 spawns mob kind 15
/summon 16               # decimal kind 16 = angler
.s jelly                 # mob name match: summons kind 4 jelly
.s pig                   # critter collection: spawns a local pig
.s item jelly 3          # proxy item mirror: drops 3 jelly items
/summon item jelly 3
.s 212:34 3 10 70 20
```

- 1602 has **no built-in** `/summon` command, no 36-entry completion table and
  no native local spawn handler; the literal `/summon` does not occur in the
  image (only a gear-effect description mentions "summon"). The 1602
  `summon-1602` mod hooks the connected chat path at `0x14003FB7C` and calls
  the 1602 mob spawn routine `0x140CD6670` for the 27 known kinds (list in
  [`docs/src/entities/ENTITIES.md`](../src/entities/ENTITIES.md)). It sends the `SUMMON_SYNC` ping so
  the server promotes this client to mob authority. The 1207
  `summon-unlocker` is obsolete and not loaded.
- **Native (opt-in):** `summon_1602.dot_s` (`Entry::Jmp` at `0x14003FB7C`)
  replaces the stub, the name table and the hook patch; enable it with
  `--native-mods summon_1602.dot_s` (the Python stub is the oracle and comes
  back with `--no-native`).
- `.s item <item> [count] [x y z]` (also `/s item ...`, `.summon item ...`,
  `/summon item ...` after rewriting) is the proxy's item-entity mirror. It
  sends a server-visible `throw_ground_item`; coordinates are block-centered
  (`x+0.5, y+0.1, z+0.5`; `~` relative). Reply: `Dropped 3 x Minecart`.
- Because mob names are matched first, `.s jelly` summons a jelly mob; use
  `.s item jelly` to drop the jelly item. Decimal kinds `0..26` also match
  mobs; use `.s item <id>` for numeric item specs.
- **Historical 1207 baseline:** `summon-unlocker` 0.2.2 hooked the
  connected-session `/summon` path and the dot-chat path, matched the
  36-entry table at `0x141F366B0` and could spawn mobs client-side. That
  implementation is 1207-pinned and not part of the 1602 default set; the
  1207 mob name/id lists do not apply to 1602.
- **Build 2001:** `summon-1602` 0.3.0 ports the mob path: the spawner is
  `0x140ABBF00` (`client+0x4C0` container, `client+0xFBF0` registry,
  `client+0x19D9C` position) and the `SUMMON_SYNC` ping uses discriminant
  `0x69` through `0x140FC7220` (`client+0x6B08`). There is no dedicated chat
  hook: the command claims rows 5 (`summon`) and 6 (`s`) in slash-prefix's
  2001 local-command table, so `.s`, `.summon`, `/s` and `/summon` all reach
  the same handler. The critter collection has no located 2001 spawner yet,
  so critter names fall through. Recipe:
  [`docs/builds/2001/mob-spawn.md`](../builds/2001/mob-spawn.md).

### Slash-prefix direct commands

**Mod:** `slash-prefix` (0.6.7, 17 patches)

Two of its hooks have opt-in native ports: `slash_prefix.router` (the
`//replace`/`//copy`/`//paste` router) and `slash_prefix.tick` (the `/hub` snap).
They behave exactly like the Python stubs; the main `/` rewrite stays Python.

| Command | Behavior |
|---|---|
| `/c` | On 1602/2001/2103: force local creative mode via the client mode-apply routine `0x14031E5D0` (clears the spectator byte `0xB551` on 1602). On 2301 and 2801: rewritten to the server's `.c` toggle. A fresh session starts in survival (the client's default), so the first `/c` enters creative and the next toggles back. |
| `/s` | Force local survival mode via `0x14031E5D0` (also clears the spectator byte `0xB551`). |
| `/s <mob ...>` | Falls through to `.s <mob ...>`; in 1602 `summon-1602` summons known mob names/kinds `0..26` locally (see the summon section). |
| `/fly` | Toggle local flying when the fly capability `client+0x14DF5` is set. Toggles `client+0x1460B` and prints `Flying.` / `Landed.`; prints `You can't fly here.` when the capability is clear. Stock `/fly` is gone in 1602. |
| `/gold <n>` | Parse a non-negative decimal amount, write the client coins field `client+0x12F68`, and print `Gold set.`. Local only. |
| `/spawn` | In the Hall (`client+0x8570 == 1`) copy the Hall spawn into the canonical spawn `client+0x1474C`/`0x14754` and the respawn copy `0x14404`/`0x1440C`; otherwise use the canonical spawn. Reset position/previous/velocity state and print `Respawned.`. |
| `/setspawn`, `/spawnpoint` | Copy the current position to the canonical spawn `0x1474C`/`0x14754`, the respawn copy `0x14404`/`0x1440C` and the Hall spawn data, then forward `.setspawn`/`.spawnpoint` so the local server persists it and confirms in chat. |
| `/hub` | Arm a bounded Hall-spawn snap (2-byte counter, 600 ticks) and rewrite to `.hub`; the proxy or local server joins OUR Hub, and the per-tick helper drains the counter and snaps position to the Hall spawn once. On the snap tick it also restores the `/hub` facing once (yaw `+pi/2`, i.e. 180 degrees around from the client's native Hall spawn yaw `-pi/2`, pitch 0); later ticks never touch the look direction. `/hall` marks the real Hall, arms the same snap and becomes `.hall` (the real official Hall, read-only); `/hub` there joins OUR Hub. On 2103 the Hub is also a DIMENSION (key `zhub`): the native tick recognises it (realm kind 2 + key `zhub`), sets the same Hub flag and, when a snap is armed, snaps once and drains it - the server also places the player on a `/hub` join, so the snap is idempotent. Inside OUR Hub (flag 1, realm 1 or 2) the 2103 guard arms NOTHING and forwards the line: the server reloads the read-only view when the Hub was editable (`/hub` from `/edit`, a fresh `joined` with `editable:false`) or replies `Already in the Hub.` when it is already read-only (no second `joined`, no reload) - so `/hub` from `/edit` keeps the player where they stand. `/hall` + `/hub` back still snaps. On 1602/2001 the line is still swallowed locally with `Already in the Hub.`. A `.edit`/`/edit` entry uses the same arm rule (see the `/edit` row). (`zhub`, not `hub`: the client folds a realm key of exactly `hub` into `hall`.) |
| `/edit` | Join the EDITABLE view of the Hub (server command, admin only; `Hub editing is admin-only.` otherwise): the same Hub world record as `/hub` but with `editable:true`, so `/hub` (joined `editable:false`) shows what `/edit` changes. No client patch is involved - the client renders whatever the `joined` frame declares; a block edited in `/edit` appears in a second account's `/hub` after the revision bump re-pages its preview. On 2103 the client also arms the bounded arrival snap for `.edit` and `/edit` outside OUR Hub (the line is still handled by the server - only the arm is client-side), so an edit join from another world lands at the Hub spawn instead of standing at the old coordinates; typed inside the Hub no snap is armed. |
| `/clearchat` | Left as stock `/clearchat`; the stock client clears the chat window. |
| `/cc`, `/cls` | Exact aliases (no arguments) that call the stock slash dispatcher with `/clearchat` directly. |

- **1602 anchors:** fly capability `0x14DF5`, fly toggle `0x1460B`, Hall
  discriminant `0x8570`, coins `0x12F68`, spectator `0xB551`, mode apply
  `0x14031E5D0`, clearchat literal `0x1425119E8`, `/hub` tick hook
  `0x1402D92B9` (resume `0x1402D92C1`). The Hall spawn default is
  `70.7053, 65.0, 64.4698`, overridden by `_re/state/hall/spawn.json` when
  present.
- All other single-slash input is rewritten to the dot path: `/give` ->
  `.give`, `/godmode` -> `.godmode`, `/speed 2` -> `.speed 2`, `/heal` ->
  `.heal`, `/go` -> `.go`, etc. `//<command>` strips one leading slash and
  reaches the stock vanilla dispatcher.
- **Build 2001 anchors:** chat-submit `0x140079310` (main hook
  `0x14007938D`, WorldEdit router `0x1400793AB`), Hall discriminant `0x6DC0`,
  fly capability `0x1A3E9`, fly toggle `0x19E57`, coins `0xD6E8`, mode apply
  `0x140387750`, clearchat literal `0x1426ADE31`, `/hub` tick hook
  `0x14033B87F` (resume `0x14033B886`), player position `0x19D9C`, yaw
  `0x19DC0`, pitch `0x19DC4`. The spectator byte (`0xB551` in 1602) has no
  evidenced 2001 location, so `/c` and `/s` do not clear it on that build.
- **Build 2103 anchors:** chat-submit `0x1400788F0` (slash-prefix main hook
  `0x14007896D`, native router `0x14007898B`, stock dispatcher call
  `0x14007899A`), T-chat route `0x14004CE90`, plain send entry `0x14004D371`,
  channel-chat send `0x14004F0EE` (tag `0x4C`) / untagged `0x14005130E` (tag
  `0x49`), channel latch branch `0x14004F08A` (`client+0xC969`), outgoing
  dispatcher `0x1407A1AF0`, mode apply `0x14038EC40`, fly capability
  `0x1A389`, fly toggle `0x1A38A`, spectator latch `0xB295`, `0xB296`,
  camera `0x19D90`. `/c` and `/s` clear `0x1A38A` but not `0xB295`/`0xB296`.
  Spectator alone does not block chat (a 2103 client sent `channel_chat` while
  the server had it in spectator); the block follows a death in spectator and
  survives respawn - the known 2103 death-screen behaviour that `.rejoin`
  exists for. See `docs/builds/2103/gamemode-spectator-chat.md` and
  `.opencode-findings/2103/spectator-chat-gate.md`.

### Creative / gate unlock mods

**Mod:** `creative-unlocker` (1.3.0, 24 patches)

Removes specific client-side gates; it does **not** grant server permissions:

- operator command block: `/tp`, `/op`, `/deop`, `/kick`, `/ban`, `/unban` are
  parsed locally instead of skipped (`0x14006D25D`/`0x14006D266`);
- `/day` and `/night` no longer require the creative byte (`0x14006D532`);
- `/time` and `/weather` no longer require the mode/permission checks
  (`0x14006D562`/`0x14006D56D`);
- `/visit` no longer requires the mirror capability byte (`0x14006D8EF`);
- the local command chain runs inside a test realm too (`0x14006D58F`);
- `/time set` no longer requires its permission byte (`0x1400E4984`);
- the creative-inventory function `0x1403B70E0` has its 14 local-state gate
  branches NOPed and its two hard-denied catalogue ids (314 `MINECART`,
  637 `WIZARD_HAT`) allowed. The 749-entry catalogue at `0x142576F98`
  (ids 1..749) is range-checked natively, so there is no 206-entry whitelist
  or item-arm patch in 1602.

Fields: creative `0xB550`, operator `0xB552`, time permission `0x8130`,
mirror capability `0x8568`. The old `That command is unavailable in this
session.` string is gone; the generic 1602 fallback at `0x14006EC8A` prints
`Unknown command: /<cmd>.`.

Build 2001 (`2026122001`): the same gates in the relocated dispatcher -
operator block `0x1403F690F`/`0x1403F6918`, `/day` `/night` `0x1403F6ECB`,
`/time` `/weather` `0x1403F6EF9`/`0x1403F6F02`, `/visit` `0x1403F710D`, local
test-realm chain `0x1403F6F22` - and the creative inventory at `0x140462620`
(deny block `0x140462775`, 16 gate branches NOPed, hard denies `0x1404627CC`
for 314 `MINECART` and bit 0 of the `0x8201580001` bitmap for 637
`WIZARD_HAT`, catalogue `0x142DF8B58` with 755 entries). 2001 fields:
creative `0xB354`, operator `0xB357`, creative latch `0xB358`, time
permission `0x6912`, mirror capability `0x6DB8`, home discriminant `0x6DC0`,
fly capability `0x1A3E9`. `/time set` has no 2001 entry: the 2001 handler
(`0x140102B30`) runs the block the 1602 patch forced, with no `test dil,dil`
gate left to patch.

**Mod:** `tpa-unlocker` (1.2.0, 6 patches)

Bypasses the Magic Mirror capability gates for `/tpa`, the `/tpa` send helper,
the `/visit` helper, `/home`, and the friends panel. The requests still go to
the server and still require acceptance (`/tpaccept`). The local emulator can
also inject Magic Mirror item 500 for stock clients (`PEBBLE_GUEST_MIRROR=0`
disables it).

- **1602 sites:** `/tpa` handler `0x1400E655E`, send helper `0x1400E6A72`,
  visit helper `0x1400E6C1D`, home gate `0x14006E1F7`, friends panel
  `0x14036DDAE`/`0x1403717CB`.
- **1602 fields:** mirror capability `0x8568`, home mirror state `0x8570`
  (was `0x3BC0`/`0x3BC8`).
- **2001 sites:** `/tpa` handler `0x14010447E`, send helper `0x140104992`,
  visit helper `0x140104B3D`, home gate `0x1403F7FEB`, friends panel
  `0x140405C9A`/`0x1404090EB`; fields mirror capability `0x6DB8`, home
  mirror state `0x6DC0`.
- The `/visit` dispatcher mirror gate is patched by `creative-unlocker`
  (`0x14006D8EF`, 2001: `0x1403F710D`), so it is not repeated here.

**Mod:** `test-realm` (0.2.0, 1 patch on 1602/2001/2103, 2 on 2301, unverified)

Skips the `/test` owner gate (`0x14016B790`, owner byte `client+0x8030`) so
the client runs its local test-realm scenario instead of printing `The
private test realm is only available to the server owner.`. The realm switch
saves/swaps/restores realm state locally; its return path has not been
exercised in a real client. Use only with a throwaway profile. In 2001 the
handler is `0x14019FFA0` and the gate is `0x14019FFB0` (owner byte
`client+0x67F0`); in 2103 the gate is `0x1401A3430` (owner byte
`client+0x6730`).

On 2301 the mod also adds `test-realm-owner-pong` (`0x1403E645C`): the
server-message dispatch sets the Test-world owner byte (`client+0xAF40 = 1`)
when a pong carries the PBTEST tag. The sign-in ping uses `PBTEST\x00\x03`,
and the server answers either the same nonce (echo) or nonce+1
(`PBTEST\x00\x04`); the patch masks the version byte of the compare so both
set the owner byte, while leaving the `PBTIER` compare intact.

### Experimental `/v`

**Mod:** `v-trigger` (0.3.0, 2 patches) + opt-in proxy/emulator support.

- `/v` asks for server spectator mode while the proxy keeps the local client
  in creative; a second `/v` asks to return to a chosen mode. This is an
  **unverified experiment**, not guaranteed invisibility, and only works with
  the opt-in proxy (`PEBBLE_PROXY_SPLIT_SPECTATOR=1`,
  `PEBBLE_PROXY_VANISH_RETURN_MODE=survival|creative`) or emulator
  (`PEBBLE_MOD_PRIVATE_VANISH=1`).
- With `slash-prefix` installed, `/v` is rewritten to `.v`; use `//v` to
  reach the stock dispatcher/v-trigger hook, or use `/gamemode 2`, which also
  toggles the opt-in proxy experiment.
- **1602 anchors:** hook `0x14006CF7C` (15-byte original), connected
  `0x14006CF8B`, offline `0x14006E238`, send `0x1406BF720`, done
  `0x14006ECD5`; the stub lives in PE header slack at `0x318`. In 1207 the
  hook was `0x14006880A` and send `0x1411A1A70`.
- **Native (opt-in):** `v_trigger.vanish` (`Entry::Jmp` at `0x14006CF7C`)
  replaces the stub and hook patches; enable it with
  `--native-mods v_trigger.vanish`.

### Chat channels

**Mod:** `chat-channels` (0.1.0, 1 patch) - no user command.

- NOPs the branch at `0x140047CFD` so Global/World/Friends selections are sent
  as `channel_chat` with their `global`/`friends` flags instead of untagged
  `chat`. The per-process latch is `client+0xB982`.
- The server's chat-channel commands (`/<channel> <text>`, `/join`, `/leave`,
  `/channel`/`/ch`, `/channels`/`/chlist`) accept `/` or `.` as the prefix:
  `slash-prefix` rewrites a typed `/x` to `.x` before the line leaves the
  client, so the dot form is what real clients send. `.join <name>` subscribes
  to a known channel only when no realm of that name resolves; otherwise it
  keeps its long-standing meaning as the realm join (see section 4).
- Build 2001: branch `0x14004FBBC` (`je 0x140051DF1`), latch `client+0xC959`
  (set by the `PBCHST` v4 handler at `0x1403E23C2`), channel flags
  `client+0x18A93`/`0x18A94`; tag `0x4C` is the channel-aware frame and `0x49`
  the untagged one.

The server notice / marker handling (`0x01 0x02` chat lines, killall and the
extension marker table) is the server-owned `chat_notice` mod in
[`znw_pb-server/mods/chat_notice`](https://github.com/notBlubbll/znw_pb-server/tree/main/mods/chat_notice);
see "Extra mods".

### Pose motion and illumination

**Mod:** `pose-motion` (0.1.0, 1 patch) - no user command.

- NOPs the branch at `0x1403B786D` so the pose builder always sends
  `pose_motion` (variant `0x4D`) with the packed motion u64, including head
  pitch. The local server's +1 pong reply already enables this, so the mod is
  redundant but harmless.
- Build 2001: branch `0x1403F6144` (`je 0x1403F6170`), latch `client+0xC68A`
  (set by the `PBMOTN` v4 handler at `0x1403DF737`), motion variant `0x60`,
  bare pose `0x5F`.

**Mod:** `full-illumination` (0.1.0, 1 patch) - no user command.

- Rewrites the embedded terrain WGSL light curve at `0x1425F6FAB` so blocks in
  the Hall (void sky + sky-light subtraction) receive full illumination; Home
  and normal dimensions keep the original curve. Face shading and corner AO
  stay intact.

### Extra mods (server-owned mods from `znw_pb-server`)

Mods that exist because of our server or Hub live in
[`znw_pb-server`](https://github.com/notBlubbll/znw_pb-server) under `mods/`, one
folder per mod, and are loaded by pebble-re's launcher as **extra mods**. pebble-re
pins them with the `mods/znw` git submodule.

Roots, in priority order (de-duplicated by entry-module name, first wins):

1. `PEBBLE_EXTRA_MODS` - os.pathsep-separated directories,
2. `<pebble-re>\..\znw_pb-server\mods` (sibling checkout),
3. `<pebble-re>\mods\znw\mods` (submodule).

A root is one directory of mod folders; a folder with exactly one
`*_1602.py`/`*_1207.py` entry module is one mod (loose entry files in the root also
`--no-extra-mods`, or an explicitly empty `PEBBLE_EXTRA_MODS`, disables all
roots. An uninitialised submodule prints
`znw_pb-server submodule not initialised - run: git submodule update --init mods/znw`.

**The extra-mod contract** (see `znw_pb-server/mods/README.md` for the reference):

- File naming: `<mod>/<mod>_1602.py` (or `_1207.py` for the old build).
- Module interface: `mods(source) -> list[dict]`. Each dict has the same shape as
  a built-in roster entry: `name`, `version`, `target_build`, `target_sha256`,
  `description`, `patches`. Patches are `{"name", "va"|"offset", "original",
  "patch"}` and are verified and checked for overlaps exactly like built-ins.
- Every mod folder of a root is on `sys.path` while it loads, so an entry module
  can `import chat_notice_1602` and use its constants.
- Two mods may claim the same address with the same `original` bytes. A patch
  marked `"claim": True` wins over unmarked ones whatever the load order;
  otherwise the later patch wins. Two claims for one address are refused
  (a marker-table slot has exactly one owner).

**Marker extension table.** `chat_notice` handles `0x01 0x02` (chat line) and
`0x01 0x04` (killall) itself. For an error message `0x01 <byte>` with `<byte>`
in `0x10..0x1F` it calls `EXT_MARKER_TABLE[byte - 0x10]` (`0x14262E818` on 1602, `0x1426CF2A8` on 2001;
16 qwords, every slot initialised to a shared `ret`). A mod claims a slot with
`chat_notice_1602.extra_marker_patch(byte, handler_va)`; the stored value is the
signed 32-bit offset from the table to the handler (the client is
ASLR-relocated). Handler ABI: `rcx` = client, `r10` = message pointer, `r9` =
message length, normal Win64 stack with the return address; preserve
nonvolatile registers and `ret`. Handlers must be idempotent: the server
repeats the marker (per session) until the client has finished loading the
Hall, so a handler can run many times and must not spawn twice. Any other
`0x01 <byte>` falls through to the client's original red error path.

| byte | owner |
|------|-------|
| `0x10` | Hub snowman (`hub_snowman`) |
| `0x11`, `0x12` | Hub potlings (`hub_potlings`: cycle, dimension rule) |
| `0x13..0x1F` | free |

**Native dispatcher.** `chat_notice.dispatch` (Rust, `mods/chat_notice/native/` in
znw_pb-server) replaces the assembly stub, helper and hook with one mid-function
`Entry::Jmp` handler at the same error-arm instruction (`0x140341AA1` on 1602,
`0x1403CC65B` on 2001). It keeps the table-relative design and the marker
table/ret/claim patches stay Python data patches; per-build stack slots and
addresses come from the manifest `slots`. Enable with
`--native-mods chat_notice.dispatch`; `--no-native` restores the Python stubs.

Testing: each mod ships its tests in its folder and they run against the pebble-re
checkout on `PYTHONPATH` with a fake `LOCALAPPDATA` (see the mod README), e.g.
`python mods\hub_snowman\tests\test_hub_snowman.py`.

### Build 2001 acceptance rows

From the 2026-12-21 final acceptance run (visible throwaway client, DEV server,
full roster). Evidence in the main checkout under
`.opencode-findings/final-2001/`.

| item | 2001 status | note |
|---|---|---|
| chat style fix | verified | the chat entry style is set before the printer copies it; replies, own echo and peer lines render in their own styles |
| `/summon`, `.summon`, `/s` | mob kinds only | they reach the local handler and spawn; critter names fall through (no 2001 critter spawner). The `SUMMON_SYNC` ping was not observed in the server log during the run |
| `.tp <player>` | server-side | the 2001 client forwards the name form; the server resolves it same-realm and sends `teleported` (no `teleport_request`). The client then reconnects, so the local pose continuity is unverified |
| v-trigger | known gap | no 2001 table: `skipped v-trigger: no table for build 2001` |
| critter spawner | known gap | no located 2001 critter collection |
| portal preview | known gap | `hub_preview` has no 2001 native entries and its hooks are disabled |
| greeting gradient | known gap | the greeting renders flat cyan |

## 3. Proxy commands (`_re/proxy.py`)

The proxy consumes these locally and never forwards the chat line upstream.
With `slash-prefix`, the `/...` forms shown below reach the proxy as the
corresponding `.` form. Plain `.` forms are always accepted when the line
reaches the proxy.

### Item and inventory commands

| Command | Syntax / aliases | Notes |
|---|---|---|
| Give item | `.give <item> [count]`, `/give`, `.g`, `/g` | `/give` is the main form; `/g` is its alias. Sends `creative_stack` for the 26 live-creative ids; otherwise (or if the server refuses) drops the item at your feet. `<item>` accepts id, `id:data`, known item/block names, or namespaced grants such as `cape:snowfall`, `cosmetic:elf_boots`, `item:christmas_tree`. Reply: `Gave 1 Stone` / `Dropped ... (give refused)`. |
| Drop item | `.d <item> [count]`, `/d`, `.drop`, `/drop` | Sends `throw_ground_item` three blocks ahead; count clamped to max stack. Reply: `Dropped 1 Stone`. |
| Summon item entity | `.s [item] <item> [count] [x y z]`, `/s`, `/summon`, `.summon` | Proxy item-entity mirror (accepted when the line reaches the proxy). Sends server-visible `throw_ground_item`; coordinates are block-centered (`x+0.5, y+0.1, z+0.5`; `~` relative). Reply: `Dropped 3 x Minecart`. Mob names/ids `0..26` are handled locally by `summon-1602`; use `item` for item specs. |
| Ground-item loop | `.ct [item[:data] [count] [interval] [x y z]]`, `.ct on`, `.ct off`, `.ct stop` | Toggles/restarts a repeating burst of `throw_ground_item` frames (default 1 item every 100 ms). Hidden from this client's ground-item frames; hidden ids persist in `_re/captures/ct_ids.txt`. Reply: `.ct: ... (client-side hidden)` / `.ct: stopped`. |
| Duplicate held item | `.dupe [count]`, `/dupe [count]` | Sends `throw_ground_item` copies of the selected saved stack at your feet. Reply: `Duped 1 Stone`. |
| Held item info | `.id`, `/id` | Reports the live selected held item using the latest outfit/held id and save data. Reply: `Held: ...` / `Held: empty`. |
| Set slot | `.setslot <slot> <item\|clear>`, `/setslot ...` | Slots `1`/head/helmet, `2`/chest/body/chestplate, `3`/legs/leggings, `4`/feet/boots, `5`/hand/held, `6`/ring, `7`/shield, `8`/cape, `9`/lantern, `10`/backpack, `11`/quiver, `12`/cart, `13`/pouch. Queues a modified save and reconnects the local client to apply it. |
| Clone armor | `.clone <player>`, `/clone <player>` | Copies the target's last seen outfit armor into your save and reconnects to apply it. Requires an outfit seen for that player. |

### Realm, player and world commands

| Command | Syntax / aliases | Notes |
|---|---|---|
| Go / join realm | `.go <realm\|player>`, `/go`, `.goto`, `/goto`, `.join`, `/join` | Joins `hall`/`home`, a cached dimension title/key, or a known player's realm. Uncached dimension titles trigger an on-demand `lookup_dimensions` lookup and then join when the server returns `dimension_entries`. |
| Hall / home shortcuts | `.hub`, `/hub`, `.home`, `/home` | `.hub`/`/hub` join OUR Hub Hall (`.go hall`) and `.home`/`/home` your home. With `slash-prefix`, `/hub` and `/hall` first arm the Hall-spawn snap and arrive here as `.hub`/`.hall`. `/hall` joins the real official Hall read-only (see the `.hall` row below). |
| Realm info / join | `.realm [target]`, `/realm`, `.dimension [target]`, `/dimension` | Without a target reports the current realm/world name. With a target joins it using the same resolver as `.go`/`.goto` (including on-demand lookup). |
| Random realm | `.random`, `/random` | Picks a random dimension from the cached `realms`/`dimension_directory` list and joins it; excludes the current dimension when another is available. Reply: `Joining <title>` / `No realms in the realm list yet.`. |
| World seed | `.seed`, `/seed` | Reports the current realm seed from the last `joined` frame (fallbacks: `welcome.home_seed` for home, cached dimension seed metadata). Hall reports no seed. |
| Hall template | `.hub-template [status\|on\|off\|new [name]\|snapshot [name]\|load <file>\|reload\|save\|clear\|path]`, `/hub-template ...` | Local editable Hall override template (`_re/hub_template.json` by default; `PEBBLE_PROXY_HUB_TEMPLATE` override). `new` creates empty, `snapshot` copies the official Hall snapshot, `load <file>` loads an imported Minecraft template, `clear` empties cells, `path` shows the file. While on, Hall snapshots come from the template and Hall edits save locally. |

### Teleport, time and player commands

| Command | Syntax / aliases | Notes |
|---|---|---|
| Teleport request | `.tpa <player>`, `/tpa <player>` | Resolves name/id/unique prefix from cached roster/friends and sends `teleport_request`; accepting moves the requester to the target. Reply: `Teleport request sent to <name>.`. |
| Teleport-here request | `.tpahere <player>`, `/tpahere <player>` | Local server: sends the same `teleport_request` but marks it as here; accepting moves the target (accepter) to the requester. Reply: `Teleport request sent to <name>.`. |
| Accept / deny TPA | `.tpaccept [player]`, `/tpaccept`, `.tpdeny [player]`, `/tpdeny` | Accepts (sends `teleport_accept`) or locally clears the latest/named pending incoming request; honors whether the request was `/tpa` or `/tpahere`. |
| Local clock | `.time [query]`, `/time`, `.time set <day\|morning\|noon\|sunset\|evening\|night\|midnight\|dawn\|sunrise\|number>`, `.time add <number>` | Sets/queries the client clock; day lock is on by default. `.time` alone reports `Day <n>, time <t>.`. |
| Day/night helpers | `.day`, `/day`, `.day-on`, `/day-on`, `.day-off`, `/day-off`, `.night`, `/night` | `.day`/`.day-on` set day (1000) and enable the 0.5 s day lock; `.day-off` disables it; `.night` sets night (13000) and disables the lock. |
| Local game mode | `.c` | Plain dot toggle between local creative and survival (`Game mode set to Creative.` / `... Survival.`). The proxy starts in survival (the stock client's default) so the first `.c` enters creative and the second returns to survival. On 2301/2801 `/c` is rewritten to `.c` and reaches this handler. |
| Set local mode | `/creative`, `/survival`, `/spectator`, `.creative`, `.survival`, `.spectator`, `/gamemode <0\|1\|2\|name>`, `/gm ...`, `.gamemode ...`, `.gm ...` | Injects a local `game_mode` frame for the client view. Only on 1602/2001/2103 are `/c` and `/s` (bare) handled client-side by `slash-prefix`; on 2301/2801 `/c` becomes `.c` and is handled by the server/proxy. |
| Reconnect | `.reconnect`, `/reconnect`, `.rc` | Forces an immediate upstream proxy reconnect; replies `Reconnecting...`. |
| Ignore chat | `.ignore [list\|remove <user>\|<user>]`, `/ignore ...`, `.unignore <user>`, `/unignore <user>` | Persists ignored usernames in `mods/ignored-users.json`; incoming chat text from them is shown as `<blocked>`. |
| Help | `.help`, `/help` | Prints the proxy's custom command list. |

### Proxy behavior notes

- Anything starting with `.` is fail-closed: unknown dot commands are swallowed
  and answered with `Unknown cheat command: ...`, never forwarded to chat.
- **1602 ground variants:** the 1602 client message enum adds
  `portal_ground_item`, `throw_ground_coins` and `take_ground_items`; the local
  server does not handle them yet, so a 1602 `take_ground_items` pickup would be
  silently ignored. The existing ground-item ledger/pickup messages are still
  present.
- `.tp <x> <y> <z>` is parsed by the proxy as a fallback, but actual local
  teleport movement comes from `tp-command`; see the client-side section.
- `.speed` is handled by the server-owned znw `hub_speed` mod when it is loaded,
  the value is 1-5 and the admin gate passes; otherwise the proxy replies
  `Use /speed <1-5>.` (the local server can reply `Speed is admin-only.`).
- `/gold`, `/spawn`, `/setspawn`, `/spawnpoint`, `/fly` and `/hub` are handled
  by `slash-prefix` (or the local server) before the proxy; `/clearchat` is
  stock and `/cc`/`/cls` call the stock dispatcher. Use the `/` forms shown in
  the clientside section.
- `/godmode` / `/god` and `/heal` are handled by `god-mode` before the
  proxy sees them.
- **1602 chat-path anchors:** submit hooks `0x14003FB58` (slash),
  `0x14003FB60` (tp), `0x14003FB6D` (god), `0x14003FB72` (speed),
  `0x14003FB7C` (summon dot, resume `0x14003FB87`); formatter `0x14071B1A0`;
  epilogue `0x140046DB7`; slash target `0x1400416A9`; dispatcher
  `0x14006CF30`.
- The proxy also has opt-in background behavior with no command: owner online
  warning polling `/api/online` every 5 minutes (see
  [`docs/server/PROXY.md`](../server/PROXY.md)).
- `PEBBLE_PROXY_DROP_REPLY` selects the local reply shape (`cheats` default,
  `styled`, `notice`, `self`, `error`); the `CHEATS` line is official-server
  only. `PEBBLE_PROXY_DROP_PLAIN=1` enables
  bare `g`/`d`/`drop` forms for unpatched clients.

## 4. Private-server / emulator commands

These are implemented by `_re/server.py` with optional policies in
`mods/private_server/commands/` and `mods/mitm/commands/`.

All emulator command replies are head-less marker lines by default (printed
by the server-owned `chat_notice` mod when it is loaded): an `error` message with `\x01\x02` + color `7` + text, printed
locally like native command output. `PEBBLE_COMMAND_NOTICE` (`local` default,
`cheats`, `styled`, `error`) and `PEBBLE_COMMAND_NOTICE_COLOR` (default `7`)
select the shape; see [`docs/server/LOCAL_SERVER.md`](../server/LOCAL_SERVER.md).

| Command / trigger | Enablement | Behavior |
|---|---|---|
| `/v` or reserved ping nonce | `PEBBLE_MOD_PRIVATE_VANISH=1` | Toggles private vanish/spectator mode: the server keeps the player in spectator and hides them from roster/pose/outfit broadcasts while telling their client to render creative. Not guaranteed complete invisibility. Can be sent as chat `/v` by a custom client or as the ping nonce from `v_bridge_1207.py`/`v-trigger`. |
| `/test` / `switch_test_realm` | `PEBBLE_MOD_TEST_REALM=1` | Accepts test-realm snapshot page batches and sends `test_realm_changing` after the last page so the client runs its local `/test` scenario; also answers the sign-in `PBTEST\0\x03` ping with nonce+1 (`PBTEST\0\x04`, the client's `/test` owner signal; not yet proven live). Default is fail-closed and rejects with `test_realm_rejected` and echoes the probe. This is not a hosted test world; the client owns/restores the realm state. |
| `.c` | emulator dot command | Toggle local player mode between creative and survival on the emulator. A fresh session starts in survival (the client default), so the first `.c` enters creative and the next toggles back. On 2301/2801 `/c` reaches it after slash-prefix rewrites it to `.c`. |
| `.gamemode <0\|1\|2\|survival\|creative\|spectator>`, `.gm ...`, `.creative`, `.survival`, `.spectator` | emulator dot command | Set local player mode after slash-prefix rewriting (for example `/gamemode 2` becomes `.gamemode 2`). |
| `.time [query]`, `.time set <day\|morning\|noon\|sunset\|evening\|night\|midnight\|dawn\|sunrise\|number>`, `.time add <number>`, `.time <day\|noon\|night\|...>` | emulator dot command | Set/query the local clock and send a matching `clock` frame. Day lock (`time=1000`, resynced every 0.5 s) is on by default; set `PEBBLE_DAY_LOCK=0` to disable. |
| `.day`, `.day-on`, `.day-off`, `.night` | emulator dot command | Day/night helpers mirroring the proxy: `.day`/`.day-on` enable day lock at 1000, `.night` sets 13000 and disables it, `.day-off` disables it. |
| `.hub` | emulator dot command | Join OUR Hub Hall and reply `Joining Hall`. With `slash-prefix`, `/hub` arms the Hall-spawn snap first and reaches this as `.hub`. |
| `.rejoin` | emulator dot command | Reply `Rejoining <realm>` (`Hub`, `Home`, `dimension <key>`, ...), clear the server-side dead state and close the connection without a kick frame. The client reconnects with its token and re-joins the realm it was in (the remembered realm is reported in `welcome`). This is the recovery from a stuck/dead client: in game a fresh `joined` on the same connection did not clear the 2103 death screen, and the death screen blocks chat. Repeatable after the reconnect; `/rejoin` reaches it after slash-prefix rewriting. |
| `.hall`, `/hall` | emulator dot command | Join the real (official) Hall read-only, replying `Joining the real Hall`. Same Hall wire shape as `.hub` (the client renders its built-in Hall base) but a separate `hall:real-hall` storage key, so it shows only the official overlay (`PEBBLE_REAL_HALL_CELLS`; default `_re/hall_cells.txt` when captured, otherwise empty = the client's baked-in Hall) and none of our edits, signs, chests or portals. `joined` mirrors the official Hall (`editable:false`) and the server sends NO `teleported` (any teleport into the real Hall makes the client drop the connection); with `slash-prefix`, `/hall` arms the same client-side Hall-spawn snap as `/hub` before becoming `.hall`. Block and sign edits are rejected with `The real Hall is read-only.` and the client's change is reverted. The Hub portal inside the real Hall previews OUR Hub (one bounded `realm_peek` page) and entering it joins OUR Hall like `.hub`; `/hub`, `.home` and `.go` keep their normal meaning. |
| `.killall`, `/killall` | emulator dot command | Kill all mobs in the current world: broadcasts the `\x01\x04killall` marker to every joined client in the realm; `chat_notice` (znw extra mod) clears the local mob Vec length (`client+0x420` on 1602, `client+0x4E0` on 2001 - the mob container moved to `client+0x4C0`), the authority's next `mob_frame` syncs followers, and the command prints `Killed all mobs.`. |
| `.pos`, `.coords` | emulator dot command | Report the player's current coordinates (`Position: x, y, z`) in chat; `/pos` and `/coords` reach it after slash-prefix rewriting. |
| `.tp <x> <y> <z>`, `.tp <player>` | emulator dot command | Coordinates: teleport with absolute or `~` relative coordinates and print `Teleported to x, y, z.`; `/tp` reaches it after slash-prefix rewriting (the `tp-command` client mod also teleports coordinates locally). Player: resolve an online player (exact id, exact name, unique prefix; ambiguous prefixes list every match) and, only in the same realm, send `teleported` to their pose plus one block to the side and print `Teleported to <name>.`. Other replies: `No player named <name>.`, `Several players match '<name>': ...`, `<name> is not in this world.`, `You cannot teleport to yourself.`, `Their position is not available yet.`. Never sends `teleport_request` and never moves the target. No permission gate (private-server cheat command). On 2001 this is the only player form: the client forwards it. |
| `.up <n>`, `.down <n>` | emulator dot command | Move `n` blocks straight up/down (1-1024) from the latest position through the `.tp` path: same `teleported` frame and `Teleported to x, y, z.` reply. `/up <n>` and `/down <n>` reach it after slash-prefix rewriting. |
| `.setspawn`, `.spawnpoint` | emulator dot command | Save the current position as the current realm's spawn (`STATE/<realm>/spawn.json`, e.g. `STATE/hall/spawn.json`) and print `Hall spawn set to x, y, z.` (or `Spawn point set to ...`). With `slash-prefix`, the client first updates its canonical spawn `0x1474C`/`0x14754`, respawn copy `0x14404`/`0x1440C` and Hall spawn data, then forwards the dot command. |
| `//pos1`, `//pos2` | emulator dot command (admin-only) | Set WorldEdit corner 1/2 to the block under your current pose (`floor(x/y/z)`). In local routing the client slash-prefix mod rewrites these to `.pos1`/`.pos2`; the server also accepts raw `//` chat. In server routing the raw `//` line is left to the server's WorldEdit. Both corners must be set in the current realm. |
| `//set <block>` | emulator dot command (admin-only) | Fill the inclusive cuboid between `//pos1` and `//pos2` with a block. `<block>` accepts names (`stone`, `oak_planks`, `crystal_block`, `poppy`, `minecraft:glass`), numeric block IDs (`1` = Stone, `220` = Lollipop Swirl), `id:data` (`1:0`), packed hex states (`0x40` = Stone), or `state:<n>` / `packed:<n>`. Hall bounds are x/z `0..127`, y `1..127`; Hall rejects bedrock (id 9) and ids >=304. Max volume 262144 blocks. Edits are saved and broadcast in `blocks_changed` batches; the previous cells (state + material metadata) are kept in memory per player for `//undo`. |
| `//undo [count]` | emulator dot command (admin-only) | Roll back the most recent `//set` edit for your session, or the last `count` edits (default 1). Restores the previous state and full material metadata in memory, removes edits that only existed because of `//set`, saves the realm, and broadcasts the restored cells in `blocks_changed` batches. Can be used repeatedly to walk back through earlier `//set` operations. |
| `//replace <from> <to>` | emulator dot command (admin-only) | Replace every block in the selection that matches a source with the destination block. Every argument but the last is a source; commas split one argument into several sources, so `//replace stone,dirt oak_planks` and `//replace stone dirt oak_planks` both replace stone and dirt. Sources use the `//set` parser: a spec with a sub-value (`1:1`, `state:<n>`, `packed:<n>`, hex) matches that exact state, while a name or bare id (`stone`, `1`) matches every sub-value of that block id; material metadata is ignored. The destination is parsed the same way, stores no material metadata, and is subject to the same Hall restrictions. Matching cells are saved and broadcast like `//set` and pushed on the same per-player undo stack (state + material), so `//undo` restores exactly the replaced cells. No matches replies `No matching blocks in the selection.` and changes nothing. |
| `//copy` | emulator dot command (admin-only) | Copy the selection into your clipboard: the same corners/realm-bounds/262144-volume checks as `//set`, but no world writes. The clipboard stores every cell's state + material metadata (run-length encoded) and is anchored to your floored feet position at copy time, so a later `//paste` lands relative to where you copied. It is per player, persists across restarts, and works across realms (copy in Home, paste in a dimension). Reply: `Copied <N> block(s) (<W>x<H>x<D>) to the clipboard.` (N is the total cell count). |
| `//paste [flags]` | emulator dot command (admin-only) | Paste your clipboard. Default anchor is your current floored feet position; each clipboard cell goes to anchor + (cell - copy origin). `-o` pastes at the original position instead, `-a` skips air cells (`-ao` combines both). Destination cells use the `//set` gates: realm bounds (cells outside are clipped) and the Hall block restrictions (a paste containing bedrock or ids >=304 into the Hall is rejected whole). Previous cells (state + material) are pushed on the same per-player undo stack, so `//undo` restores a paste exactly. Reply: `Pasted <N> block(s).` (with `(skipped <M> air)` when `-a` skipped cells); no clipboard replies `Nothing to paste. Use //copy first.` Rotation/flip and `//cut` are not implemented. |
| `.speed` | emulator fallback | Replies `Speed is admin-only.` for non-admins, `Use /speed <1-5>.` for invalid values, or `Speed is handled by the clientside mod.` for a valid admin value. |
| `.realm`, `.dimension` | emulator dot command | Report the current realm (Hall, the real Hall, your home, or dimension title + key). In the real Hall it prints `Realm: the real Hall (official snapshot, read-only)`. |
| `.seed`, `/seed` | emulator dot command | Report the current realm seed: `Seed: <n>` for home/dimension realms, `Seed: none (the Hall has no seed).` for Hall. `/seed` reaches this after slash-prefix rewriting or via the local `/seed` chat path. |
| `.realm <name\|key>`, `.dimension <name\|key>` | emulator dot command | Join the Hall/home, a dimension by title/key/unique prefix, or an online player's realm. `.realm list` also lists realms; `.realm random` joins a random dimension. |
| `.go <realm>`, `.goto <realm>`, `.join <realm>` | emulator dot command | Same resolver/join path as `.realm <name\|key>`; `/go`, `/goto`, `/join` reach these after slash-prefix rewriting. A `.join <name>` where `<name>` is a known chat channel (`local`, `global`, `world`, `trade`, `help`, `friends`, `staff`) subscribes to that channel instead, but only when no realm resolves for `<name>`; if a realm matches, `.join` stays the realm join. |
| `.where [player]` | emulator dot command | Report the world a player is in, resolved like `.go`/`.tpa` (exact id, exact name, unique prefix; ambiguous prefixes list every match). No argument reports your own world. Replies: `You are in ...` / `<name> is in the Hub.` / `<name> is in the Hall.` / `<name> is in the public world <title>.` / `<name> is in a private world.` (a Home - never its owner, seed or coordinates) / `<name> is not online.`. `/where` reaches it after slash-prefix rewriting. |
| `.home` | emulator dot command | Join your own Home realm and reply `Joining Home`. |
| `.visit <player>` | emulator dot command | Join an online player's Home realm by exact name or unique prefix; `/visit` reaches this after slash-prefix rewriting. |
| `.flat [player]` | emulator dot command | Join your private flat Creative Home (or an online player's Creative Home when a name is given). Forces creative mode, swaps to the creative inventory/gear save slot and reconnects the client to load it; leaving by any realm switch swaps back, restores the previous mode and reconnects again. `/flat` reaches this after slash-prefix rewriting. See [`docs/server/CREATIVE_HOME.md`](../server/CREATIVE_HOME.md). |
| `.random` | emulator dot command | Join a random generated dimension (excluding the current one when possible). |
| `.realms [filter]` | emulator dot command | Refresh the client realm list (`realms` + `dimension_directory`) and print one `- ` bullet per realm in chat: Hall, your home, then every generated dimension (title, or title + key when duplicate titles exist). Optional filter shows only matching lines. `/realms` reaches this after slash-prefix rewriting. |
| `.global <message>`, `.world <message>`, `.friends <message>` | emulator dot command | Send chat explicitly on Global, current-realm World, or Friends-only channel via `channel_chat`; `/global`, `/world`, `/friends` reach these after slash-prefix rewriting. Untagged `chat` defaults to current-realm World (`PEBBLE_UNTAGGED_CHAT=global` broadcasts globally; `error` restores the old rejection). |
| `.trade <text>`, `.help <text>`, `.staff <text>`, `.local <text>` | emulator dot command | Speak on a chat channel; the `/` forms behave identically (the clientside `slash-prefix` mod rewrites `/x` to `.x` on submit, so `.x` is what real clients send). `[Trade] `, `[Help] ` and `[Staff] ` prefix the line; `.staff` is admin-only (`That channel is admin-only.`). `.global`/`.world`/`.friends` keep their own handling above. |
| `.channel [<channel>]`, `/channel`, `.ch [<channel>]`, `/ch` | emulator dot command | Set the speaking channel and subscribe to it (`Speaking channel set to <ch>.`); with no argument report the speaking channel and subscriptions. `world` maps to `local`. |
| `.channels`, `.chlist`, `/channels`, `/chlist` | emulator dot command | List the channels and subscriber counts (`Channels: local N, ...`); `staff` is listed only for admins. |
| `.join <channel>`, `/join <channel>` | emulator dot command | Subscribe to a known channel (`Joined <ch>.`; `Already in <ch>.` when already subscribed). `.join <name>` subscribes only when `resolve_local_realm` finds no realm for `<name>`; if a realm matches, `.join` stays the realm join above. `/join` always subscribes to a known channel. |
| `.leave <channel>`, `/leave <channel>` | emulator dot command | Unsubscribe from a known channel (`Left <ch>.`, `Not in <ch>.`). `.leave` with a missing or unknown channel is left to the dot dispatcher (`unknown cheat command: .leave`). |
| `.msg <player> <message>`, `.message`, `.tell`, `.whisper`, `.w`, `.dm` | emulator dot command | Private message: the recipient is an exact name or unique prefix; the sender sees `you -> <name>: <message>` and the recipient `<sender> -> you: <message>`, and nobody else gets a line. Replies: `<name> is not online`, `Several players match '<x>': a, b.`, `You cannot message yourself.`, `Use /msg <player> <message>`. `/msg ...` reaches it after slash-prefix rewriting (the client's vanilla `/msg` arm needs the direct-message capability latch, so our server gets the text as a chat command). There is no server-side mute list yet. |
| `.r <message>`, `.reply <message>` | emulator dot command | Reply to the last player who messaged you (per session). `No one to reply to.` when there is none, `Use /r <message>` without text. `/r` reaches it after slash-prefix rewriting. |
| `.d <item> [count]`, `.drop ...` | emulator dot command | Spawn a ground item (id/count form; emulator item support is limited). |
| `.g`, `.dupe` | emulator dot command | Print a notice that inventory grants need the proxy; the local server can only drop items. |
| `.heads` / `.head` | emulator dot command | Send the head-test notice battery. |
| `.tests` / `.test` | emulator dot command | Send the notice-test battery. |
| `.lock`, `.lock <x> <y> <z>` | emulator dot command | Toggle a lock on one whole chest: the chest cell you are looking at (reach 6 blocks) or the nearest one within 4 blocks, or the explicit cell. The locking player (or an admin) can unlock it; other players are refused when opening, editing or breaking a locked chest, and locked chests survive explosions. In a Home realm only the Home owner (or an admin) may lock. `/lock` reaches this after slash-prefix rewriting. |

**1602 server verdicts (static):** keep `pong_nonce`/`PB_ECHO_NONCES` (the v4
reply +1 still latches ground ledger, pose motion, mob frames and channel chat),
`PEBBLE_SYNC_SIM`, the `SUMMON_SYNC_NONCE` helper (multi-client only), and the
pose/`poses_moving` relay. The clientside `pose-motion` mod is now redundant
(the server +1 reply is enough) and can be dropped; it is harmless to keep.
Extend ground-item handling for the new 1602 variants (see section 3).

The emulator also handles server-side `/gamemode`, `/gm`, `/creative`,
`/survival`, `/spectator`, `/seed`, `/pos`, `/coords`, `/tp <x> <y> <z>`, `/up <n>`,
`/down <n>`, `/setspawn`,
`/spawnpoint`, `/op`, `/home`, `/visit <player>` and `/go <player>` on its chat
path; these are local-emulator conveniences, not official-server mods.

## 5. Mod index

| Mod | Version | Patches | Main purpose / commands |
|---|---|---:|---|
| `creative-unlocker` | 1.3.0 | 24 | Removes local command/creative-inventory gates: operator block, `/day`, `/night`, `/time`, `/weather`, `/visit`, test-realm dispatch, `/time set`, 14 creative-inventory gates and 2 hard-denied ids. |
| `test-realm` | 0.2.0 | 1 (1602/2001/2103) / 2 (2301) | `/test` owner-gate bypass; 2301 also masks the PBTEST pong version byte so `client+0xAF40` is set for both echo and nonce+1 (unverified). |
| `v-trigger` | 0.3.0 | 2 | Experimental `/v` proxy/emulator spectator trigger. |
| `tp-command` | 0.3.0 | 4 | `.tp` / `/tp` coordinate teleport and player-name teleport. |
| `god-mode` | 0.4.0 | 3 | `.godmode` (alias `.god`) damage immunity and `.heal`. |
| `slash-prefix` | 0.6.7 | 17 | Single-`/` custom prefix, `/c`, `/s`, `/fly`, `/gold`, `/spawn`, `/setspawn`/`/spawnpoint`, `/hub`, `/clearchat`, `/cc`, `/cls`, `/summon` routing, WorldEdit `//` routing in local routing (incl. `//replace`, `//copy`, `//paste`; server routing leaves `//` untouched). |
| `pose-motion` | 0.1.0 | 1 | Always sends `pose_motion` with the packed motion u64 (head pitch). |
| `tpa-unlocker` | 1.2.0 | 6 | Bypasses Magic Mirror gates for `/tpa`, `/visit`, `/home` and the friends panel. |
| `chat-channels` | 0.1.0 | 1 | Forces channel-aware chat sending (`channel_chat` with Global/World/Friends flags) instead of untagged `chat`. |
| `styled-chat-format` | 0.3.0 | 9 | Rewrites native `styled_chat` entries to colored `Name >> Text` with portraits; adds four native gradient palettes; marks `.rdata` executable and enables section-sign colors. The entry formatter is ported to Rust (`styled_chat_format.format`, opt-in via `--native-mods`); the gradient hooks stay Python. |
| `summon-1602` | 0.3.0 | 3 (1602) / 4 (2001) | Client-side `/summon <mob>` / `.s <mob>` for the 27 known mob kinds `0..26`, plus `SUMMON_SYNC` ping; 2001 mob path through slash-prefix's local-command rows. |
| `back-command` | 0.1.0 | 3 | `.back`/`/back` returns to the last death point when still in the same realm; `.kill`/`/kill` dies through the client's own damage/death path. |
| `no-splash` | 0.1.0 | 1 | Hides the native `Loading Pebble…` startup window by clearing `WS_VISIBLE` on its `CreateWindowExW` style; window, thread, message loop and teardown stay intact. |
| `native-rust` (experimental) | 0.1.0 | 11 hooks | Opt-in compiled Rust native mods from `mods/native/pebble_native` (`--native-mods`): `hub_snowman.immune` (Hub snowman hit immunity), `hub_snowman.rightclick` (right-click speech nop, native hook on 1602), five `hub_preview.*` hooks (Hall portal preview shows OUR Hub), `hub_online_list_style.self_name` (online-list self name in donator orange; on by default on 1602, `--no-native` restores the Python wrapper), `hub_night_vision.hall_effect` (Hall Night Vision refresh, 1602), `god_mode.damage` and the retired `hub_potlings.immune`. Server-owned Rust sources live in znw_pb-server `mods/<name>/native/`. Off by default except hooks that declare themselves ready; `--copy` unsupported. |

Default total: **75 patches from 13 built-in mods**. The server-owned mods from `znw_pb-server/mods` (chat_notice, hub_snowman, hub_speed, hub_night_vision, hub_online_list_style, hub_signs) add 45 patches when the extra-mods roots are present. The obsolete 1207 `summon-unlocker`
(6 patches if exported) is not in the default set and is replaced by
`summon-1602`. `full-illumination` is archived (off by default; opt in with
`--archived`).

See [`mods/clientside/README.md`](../../mods/clientside/README.md) for the docs hub,
[`mods/clientside/PATCHES.md`](../../mods/clientside/PATCHES.md) for patch details,
[`docs/server/PROXY.md`](../server/PROXY.md) for proxy behavior, and
[`docs/server/LOCAL_SERVER.md`](../server/LOCAL_SERVER.md) for the emulator.

## 6. Build `2026121602` anchor reference

Target: `D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`,
build `2026121602`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes, image base `0x140000000`. Values are static (PE parsing,
`.pdata`, Capstone, byte/string scans), with live local-server verification of
the 1602 client for login/join, marker greetings and server sync; the
official server was not contacted. The 1207 values are the documented
historical baseline.

### Dispatcher and chat path

| Anchor | 1207 | 1602 | 2001 |
|---|---:|---:|---:|
| dispatcher.entry | 0x1400685E0 | **0x14006CF30** | 0x1403F6350 |
| dispatcher.v_hook | 0x14006880A | **0x14006CF7C** | UNKNOWN |
| dispatcher.v_connected | 0x140068817 | **0x14006CF8B** | UNKNOWN |
| dispatcher.v_offline | 0x140069E7E | **0x14006E238** | UNKNOWN |
| dispatcher.v_done | 0x1400704D7 | **0x14006ECD5** | UNKNOWN |
| dispatcher.epilogue | 0x14006C761 | **0x14006E870** (medium confidence) | UNKNOWN |
| summon.hook | 0x14006957B | **0x14006D98F** | 0x1403F71B6 |
| chat.slash_hook | 0x140038E0F | **0x14003FB58** | UNKNOWN |
| chat.tp_hook | 0x140038E17 | **0x14003FB60** | UNKNOWN |
| chat.tp_offline | 0x14003B791 | **0x140041696** | UNKNOWN |
| chat.god_hook | 0x140038E24 | **0x14003FB6D** | UNKNOWN |
| chat.speed_hook | 0x140038E29 | **0x14003FB72** | UNKNOWN |
| chat.summon_dot_hook | 0x140038E32 | **0x14003FB7C** (summon-1602, 6 bytes) | UNKNOWN |
| chat.summon_dot_resume | 0x140038E3D | **0x14003FB82** (no-match resume) | UNKNOWN |
| chat.slash_target | 0x14003B7A3 | **0x1400416A9** | UNKNOWN |
| chat.formatter | 0x140DEEFD0 | **0x14071B1A0** | 0x1417E3320 |
| chat.epilogue | 0x14003E75F | **0x140046DB7** | UNKNOWN |
| v.send | 0x1411A1A70 | **0x1406BF720** | 0x140FC7220 (rcx = `client+0x6B08`, the connection object) |
| tp.teleport_routine | 0x140077E20 | **0x14006F1C0** | 0x14007C050 |
| slash.mode_apply | 0x140268CE0 | **0x14031E5D0** | 0x140387750 |
| slash.clearchat_string | 0x142218338 | **0x1425119E8** | ambiguous: 0x1426ADE31 / 0x14276E3E2 |
| god.damage_hook / resume | 0x1401FE480 / 0x1401FE486 | **0x1402A2BD0 / 0x1402A2BD6** (role inferred) | 0x140300760 / 0x140300766 |

The 1207 `That command is unavailable in this session.` string is gone; the
generic fallback at `0x14006EC8A` prints `Unknown command: /<cmd>.` through
the printer at `0x1402C37B0`. 1602 chat hook original bytes:
`48 8B BC 24 80 06 00 00` (slash), `83 B8 28 83 00 00 FF 0F 84 29 1B 00 00`
(tp), `48 85 FF 74 0A` (god), `41 80 3F 2F 0F 84 2D 1B 00 00` (speed),
`4C 89 F9 48 89 FA` (summon dot hook, 6 bytes; the following call is the
formatter).

### Mod feature anchors

| Feature | 1207 | 1602 | 2001 |
|---|---:|---:|---:|
| speed.stat_hook / resume | 0x14022C999 / 0x14022C9A1 | **0x1402D92A9 / 0x1402D92B1** | 0x14033B86D / 0x14033B876 |
| hub.tick_hook / resume | - | **0x1402D92B9 / 0x1402D92C1** | UNKNOWN / UNKNOWN |
| heal.max_health | 0x1400C61D0 | **0x1400CF400** | UNKNOWN |
| chat_notice.hook / resume | 0x1402A56C9 / 0x1402A56D1 | **0x140341AA1 / 0x140341AA9** | 0x1403E7870 / 0x1403E7878 |
| chat_notice.continuation | 0x14029F640 | **0x14033E290** (not 0x14033E27D) | 0x1403CABC5 |
| styled_chat.hook / resume | 0x140268BB6 / 0x140268BBB | **0x14031E4A6 / 0x14031E4AB** | 0x14038761B / 0x140387620 |
| styled_chat.entry_copy (native hook) | - | **0x14031E4A1** (`call 0x1422A29E0`, resume 0x14031E4A6) | UNKNOWN |
| styled_chat.color_gate | 0x14109BBF8 | **0x140B90578** | UNKNOWN |
| chat_channels.branch | 0x14003FD76 | **0x140047CFD** | UNKNOWN |
| pose_motion.branch | 0x1402F376D | **0x1403B786D** | UNKNOWN |
| full_illumination.curve | 0x1421D47A0 | **0x1425F6FAB** | 0x142E8B186 |

### Client fields

| Field | 1207 | 1602 | 2001 |
|---|---:|---:|---:|
| connection_state | 0x39C8 | **0x8328** | UNKNOWN |
| creative_mode | 0x5EC8 | **0xB550** | 0xB354 |
| operator_flag | 0x5ECA | **0xB552** | 0xB357 |
| spectator | 0x5EC9 | **0xB551** | UNKNOWN |
| time_permission | 0x3878 | **0x8130** | 0x6912 |
| mirror_capability | 0x3BC0 | **0x8568** | 0x6DB8 |
| home_mirror_state | 0x3BC8 | **0x8570** | 0x6DC0 |
| test_owner | 0x3790 | **0x8030** | 0x67F0 |
| coins | 0x70C0 | **0x12F68** | 0xD6E8 |
| health | 0xE67C | **0x145A4** | 0x19DF0 |
| position / prev / velocity | 0xE628 / 0xE634 / 0xE640 | **0x14550 / 0x1455C / 0x14568** | - |
| cleared_state offset/length | 0x80 / 0x348 | **0x80 / 0x348** | - |
| speed_stat (+ companion) | 0xE6C4 | **0x145EC** (+0x145F0) | 0x19E38 |
| fly_capability | 0xEE11 | **0x14DF5** | 0x1A3E9 |
| fly_toggle | 0xE6E1 | **0x1460B** | - |
| spawn_point (canonical) | 0xEADC | **0x1474C / 0x14754** | 0x19EA4 / 0x19EAC |
| spawn_point (respawn copy) | - | **0x14404 / 0x1440C** | 0x19CAC / 0x19CB4 |

### Tables

| Table | 1207 | 1602 | 2001 |
|---|---|---|---|
| multiplayer | 0x142218348, 13 | **0x1425119F8, 13** (unchanged) | UNKNOWN (OFFSETS) / 0x14276E3F0, 12 (entities) |
| death_cause | 0x141FB3F10, 42 | **0x14255FCD0, 43** (`dwarf` inserted at index 3) | UNKNOWN (OFFSETS) / 0x1427029C8, 43 (entities) |
| model_keys | 0x1421BDC78, 161 | **0x1425A6F58, 159** | UNKNOWN (OFFSETS) / 0x14273AD60, 159 (entities) |
| mob_rules | 0x141FA4C60, 9 | **0x142532C70, 9** (unchanged) | UNKNOWN (OFFSETS) / 0x142E59468, 9 (entities) |
| help | 0x141F394B0, 78 | **UNKNOWN / gone** (now inline literals in the dispatcher) | - |
| summon completion | 0x141F366B0, 36 | **gone** (1602 mob-kind names recovered from getter 0x140C79D10; 27 kinds 0..26) | - |

The 2001 column is the 2001 pass, not a port. `UNKNOWN` means the anchor was not
placed automatically; `-` means it is not in the 2001 offsets report. Where the
table-based `entities.md` decode and the pointer-voting `OFFSETS.md` pass disagree
on a table base, both values are kept above (`entities.md` decoded the exact
`(ptr,len)` run; `OFFSETS.md` could not find a consistent base). The full 2001
anchor and drift tables are in [`docs/builds/2001/offsets.md`](../builds/2001/offsets.md),
[`drift.md`](../builds/2001/drift.md) and [`docs/tooling/OFFSETS.md`](../tooling/OFFSETS.md#build-2001-offsets).

`/help` is now implemented with inline literals in the dispatcher
(`0x14006CF30`, compare `0x14006D821`, print `0x14006DFD8`, printer
`0x1402C37B0`, operator lines from `0x1403B6FD0`). The literal `/summon` does
not occur in the 1602 image; `summon` appears only in a gear-effect
description. The 1602 mob-kind names are recovered from the getter at
`0x140C79D10` (27 kinds `0..26`, listed in `docs/src/entities/ENTITIES.md`); the 1207
completion names are not a 1602 table.

### Build 2001 anchors (marker block: `chat_notice`, `hub_snowman`)

| Anchor | 1602 | 2001 | evidence |
|---|---:|---:|---|
| `chat_notice.hook` / resume | 0x140341AA1 / 0x140341AA9 | **0x1403CC65B / 0x1403CC663** | error arm of the message loop: hook = `mov rax,[rsp+0x108]`, then `cmp dword [rax],-1`, three loads of the message `String` (cap `[rsp+0x268]`, ptr `[rsp+0x270]`, len `[rsp+0x278]`) and `jne` to the format+print+dealloc path - the 1602 shape with new stack slots |
| `chat_notice.continuation` | 0x14033E290 | **0x1403CABC5** | message-loop head, element stride 0x150 |
| `chat_notice.printer` | 0x1402C37B0 | **0x1403243D0** | same prologue and `§`-prefix check, signature `(client, text, len)` |
| `chat_notice.dealloc` | 0x141777B20 | **0x141AA4430** | thunk pair shape; called `(ptr, cap, 1)` from the arm's error path |
| `EXT_MARKER_TABLE` / `EXT_MARKER_RET` | 0x14262E818 / 0x14262E898 | **0x1426CF2A8 / 0x1426CF328** | 2001 cave map `rdata_markers` (zero run, 0 relocs, 0 qword refs) |
| chat stub (page) | `.reloc` padding 0x142B8E794 | **0x14276C7F8** (`.rdata`) | `.reloc` padding is only 0x20 in 2001; 0x140-byte zero run, 0 relocs, 0 qword refs |
| `hub_snowman.gate` | 0x14262E8A0 | **0x1426CF330** | `rdata_markers +0x88` |
| `hub_snowman.handler` | 0x14262E500 | **0x142710360** | `rdata_block +0x637` |
| `hub_snowman.immune-stub` | 0x14262E5D0 | **0x142710430** | `rdata_block +0x707` |
| `hub_snowman.rightclick-stub` | 0x14262E4A6 | **0x142710306** | `rdata_block +0x5DD` |
| `hub_snowman.rightclick` hook | 0x14031C544 (`call 0x140B83E80`) | **0x140385652** (`call 0x140A51E50`) | same guard chain (`mov rcx,[rsp+0x50]; mov rdx,<actor>; call; test al,al; jne` x3, empty event Vec) then `rcx = client+0x18C38` (`rdi`, set at 0x140385506), `rdx` = actor index (`r12`, bounded by `[client+0x18C48]`), `r8` = out Vec; the callee panics at `snowfolk.rs:778` on index >= len, exactly like 1602 |
| `hub_snowman.immune` hook | 0x14031B44E | **0x140384E62** | `call 0x140A48730`; neighbouring instructions byte-identical to 1602 |
| realm discriminant | 0x8570 | **0x6DC0** | `/home` mirror gate aligns: `cmp dword [rbx+0x6dc0],1` at 0x1403F7FE4 with the same following code (`lea rcx,..`, `mov dx,0x1f4`) |
| mob container | client+0x400 | **client+0x4C0** (len +0x4E0) | damage-core caller `lea rcx,[rsi+0x4c0]` mirrors the 1602 `lea rcx,[rsi+0x400]` |
| NPC actor vector | 0x130F8 | **0x18C38** (ptr 0x18C40, len 0x18C48) | 0x1400F7B74: `imul rdx,rdx,0x2f0`, vector loads, live `+0x190`, pos `+0x194` |
| player position | 0x14550 | **0x19D9C** (y 0x19DA0, z 0x19DA4) | 0x1400F7EBB reads x and z of the same Vec3 |
| actor constructor | 0x140B85350 | **0x140A52350** | same bytes; reads kind `+0x2E2` / walk `+0x2DC` (actor record layout unchanged) |

### Stock commands absent in 1602, and their mod replacements

`/heal`, `/fly`, `/spawnpoint`, `/speed` and `/summon` are not full command
literals in the 1602 dispatcher (`/tp` is matched as `/t` + `p`). Their 1207
handlers may exist in another form, but the mods provide the local behaviour:

| Command | 1602 stock | Local replacement |
|---|---|---|
| `/heal` | absent | `god-mode`: max health `0x1400CF400`, health `0x145A4` |
| `/fly` | absent | `slash-prefix`: capability `0x14DF5`, toggle `0x1460B` |
| `/spawnpoint` | absent | `slash-prefix`: spawn `0x1474C`/`0x14754`, respawn copy `0x14404`/`0x1440C` |
| `/speed` | absent | `hub_speed` (znw): admin gate `0xB550`, stat `0x145EC` |
| `/summon` | absent | `slash-prefix` rewrites to `.s`; `summon-1602` spawns known mobs, `.s item` uses proxy mirror |

### Caveats

- `dispatcher.epilogue = 0x14006E870` is medium confidence;
  `dispatcher.v_done = 0x14006ECD5` is certain.
- `fly_capability = 0x14DF5` is a semantic match by the mode-apply routine and
  physics skip, not a byte-identical stock `/fly` handler (none remains).
- The creative-inventory callers are inventory-insertion sites, but the exact
  UI gesture for each is not proven.
- The server-owned `chat_notice` mod only catches the Error arm on the
  `[client+0x8028] == 0` dispatcher path; the other path drops Error strings.
- Static analysis only: no command or patch was run against a live server.


### Build 2001 port anchors - znw Hub mods

The server-owned Hub mods (`hub_signs`, `hub_speed`, `hub_night_vision`,
`hub_online_list_style`) now declare a 2001 table in their entry modules
(`BUILD_IDS`/`BUILDS`) and verify against build 2001
(`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
54,460,928 bytes, image base `0x140000000`). Every row below was re-derived from
the 2001 image (Capstone/`pefile`), not copied from 1602.

| Anchor | 1602 | 2001 | Evidence |
|---|---:|---:|---|
| realm discriminant (`client+`) | `0x8570` | **`0x6DC0`** | `83 bb c0 6d 00 00 01` = `cmp dword [rbx+0x6DC0], 1` at `0x1403F7FE4`, immediately before the relocated `/home` branch; the 2001 offsets pass also lists it |
| creative/operator mode | `0xB550` | **`0xB354`** | `cmp byte [rbx+0xB354], 0` in the relocated creative gate; 2001 offsets pass |
| primary speed stat | `0x145EC` | **`0x19E38`** | `f34 0f 11 87 38 9e 01 00` = `movss [r15+0x19E38], xmm0` at `0x14033B86D` |
| companion speed stat | `0x145F0` | **`0x19E3C`** | next store `f34 0f 11 8f 3c 9e 01 00` at `0x14033B876` |
| speed helper | `0x1402B7310` | **`0x140315870`** | the effect-scan loop `cmp byte [rax+r8], 2` is unique in both images; 2001 call sites `0x14026F373`, `0x14033B868` |
| hub_signs session stores | `0x1415B0866`, `0x1415B086E` | **`0x140926376`, `0x14092637E`** | the 2001 initializer is instruction-for-instruction identical around both stores (`[rsi+0x10]` realm, `[rsi+0x30]` state, later `cmp realm, -1` / `cmp realm, 1` Hall special case) |
| night-vision hook | `0x1402D92B1` | **`0x14033B876`** | the companion stat store above |
| effect apply routine | `0x1401AB430` | **`0x1401FD5C0`** | same jump-table/append shape with the effect vector `+0x19550/+0x19558/+0x19560` (1602 `+0x13D70/+0x13D78/+0x13D80`); `.pdata` start |
| effect refresh ceiling (8.0f) | `0x1423470E0` | **`0x142688EE8`** | `maxss xmm0, [rip+...]` at `0x1401FD999` resolves to this dword (`00000041`) |
| hub_online_list_style name-style routine | `0x1407F2340` | **`0x140AE5350`** | identical prologue; the plain-path colour sites inside it match instruction-for-instruction |
| hub_online_list_style call site | `0x1400AE255` | **`0x1400B9C59`** | `e8 f2 b6 a2 00` = `call 0x140AE5350`, followed by the same deallocation block as 1602 |
| hub_online_list_style main/shadow colour | `0x1407F27D4`, `0x1407F2849` | **`0x140AE57E4`, `0x140AE5859`** | identical `lea ebx,[r15+0xffffff]` / `or r15d,0x3f3f3f` |
| hub_online_list_style globals / wrapper | `0x14233B3B0` / `0x1422A3F70` | **`0x14267B940`** / **`0x1425E2110`** | 2001 `.data` / `.text` zero-run slots (see `caves.py`) |

`hub_preview` stays 1602-only: `native/manifest-2001.json` is empty because
four of its five hooks call the streamed section accessor, which has no verified
2001 address, and the feature is parked on 1602 anyway.

### Build 2801 command-family anchors

Build 2801 (`2026122801`, SHA-256
`bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, image base `0x140000000`, PE timestamp 1798602158) is the
default build since 2026-12-31 (`DEFAULT_ID = "2801"`; `--build 2301` selects
the previous build). The whole 2301 chat chain moved as one block by
`+0x114A0` (`docs/builds/2801/verification.md:54`: "chat-submit function
`0x140078E70 -> 0x14008A310` (+0x114A0 as a block)"). Full pin tables:
`docs/builds/2801/pins-slash.md`, `pins-chat.md`, `pins-chat-b.md`,
`pins-styled.md`, `pins-unlock.md`, `pins-znw-markers-a.md`,
`pins-znw-style.md`; native hook tables: `docs/builds/2801/native-hooks-*.md`.

| Anchor | 2301 | 2801 | Evidence |
|---|---:|---:|---|
| chat-submit chain | `0x140078E70` | **`0x14008A310`** (function `0x14008A310..0x14008CA0D`) | `docs/builds/2801/verification.md:54` "chat-submit function `0x140078E70 -> 0x14008A310` (+0x114A0 as a block)"; `docs/builds/2801/pins-chat-b.md:50` "0x14008A310..0x14008CA0D (`sub_14008a310`, chat-submit)" |
| chat.epilogue | `0x140079368` | **`0x14008A808`** | `docs/builds/2801/pins-slash.md:74` "`EPILOGUE` \| 0x14008a808 \| 2301 `0x140079368`"; `docs/builds/2801/native-hooks-chat.md:44` "`0x14008a808 movaps xmm6,[rsp+0x5f0]`; `+0x114A0` from 2301" |
| dispatcher.entry / dispatch-decline-hook | `0x1403FF380` | **`0x1404B0020`** (`0x1404B0020..0x1404B35A9`) | `docs/builds/2801/pins-slash.md:36` "`415741564155` \| `0x1404b0020..0x1404b35a9`"; `docs/builds/2801/pins-slash.md:69` "`DISPATCHER` \| 0x1404b0020" |
| routing function | `0x140049BB0..0x1400540D4` | **`0x140056BE0..0x1400655C8`** | `docs/builds/2801/pins-slash.md:79` "Routing function, 2301 `0x140049bb0..0x1400540d4` -> 2801 `0x140056be0..0x1400655c8`:" |
| `ROUTE_HOOK` / chat-route-hook | `0x14004D230` | **`0x14005A964`** | `docs/builds/2801/pins-slash.md:83` "`ROUTE_HOOK` \| 0x14005a964 \| `41803c242f0f8572020000`; the text pointer is in `r12` (2301 `r14`)" |
| `ROUTE_COMMAND` | - | **`0x14005A96F`** | `docs/builds/2801/pins-slash.md:84` "`ROUTE_COMMAND` \| 0x14005a96f \| `hook + 0xB` (the `cmp` is one byte longer than on 2301)" |
| `ROUTE_CHAT` | - | **`0x14005ABE1`** | `docs/builds/2801/pins-slash.md:85` "`ROUTE_CHAT` \| 0x14005abe1" |
| `DECLINE_CALL_HOOK` / decline-call-hook | `0x14004D243` | **`0x14005A978`** | `docs/builds/2801/pins-slash.md:86` "`DECLINE_CALL_HOOK` \| 0x14005a978 \| `e893f90200` (`call 0x14008a310`)" |
| `SEND_HOOK` / `SEND_RESUME` | - | **`0x14005F3C9` / `0x14005F3D0`** | `docs/builds/2801/pins-slash.md:87-88` "`80bf98e3000000` (`cmp byte [rdi+0xe398],0`)" / "`SEND_RESUME` \| 0x14005f3d0" |
| printer | `0x14032B0A0` | **`0x1403C5F60`** | `docs/builds/2801/pins-slash.md:75` "`PRINTER` \| 0x1403c5f60 \| 2301 `0x14032b0a0`"; `docs/builds/2801/native-hooks-chat.md:43` "2301/2801 chat-submit both call it; `chat_printer_2801.c`" |
| local-command scan | `0x14322C400` | **`0x143ACD9D0`** (`pdata_padding` `0x143ACD960` + `0x70`) | `docs/builds/2801/pins-slash.md:26` "`pdata_padding` +0x70"; `docs/builds/2801/native-hooks-slash.md:29` "local scan (`_LOCAL_SCAN_2801`) \| 0x143ACD9D0" |
| local table | `0x142E392B4` | **`0x14372DE5C`** (`rdata_padding`) | `docs/builds/2801/pins-styled.md:90` "`LOCAL_TABLE_ADDRESS 0x14372de5c`"; `docs/builds/2801/native-hooks-slash.md:32` "local table \| 0x14372DE5C \| `rdata_padding`, 7 rows of 16 bytes" |
| local miss router | `0x14322C474` | **`0x143ACDA44`** | `docs/builds/2801/pins-slash.md:27` "`pdata_padding` +0xe4" |
| local-command/shared router | `0x143419F38` | **`0x143D05E64`** | `docs/builds/2801/pins-chat.md:86-88` "`_SHARED_ROUTER_2801 = 0x143D05E64` (`xdata_padding` 0x143D05DE4 + 0x80)" |
| slash main stub | `0x143419EB8` | **`0x143D05DE4`** | `docs/builds/2801/pins-slash.md:18` "`xdata_padding` +0" |
| slash `HOOK` / `REPLACE_HOOK` | `0x140078EED` / `0x140078F0B` | **`0x14008A38D` / `0x14008A3AB`** | `docs/builds/2801/pins-slash.md:54,65,67`; `docs/builds/2801/native-hooks-slash.md:14` |
| look.command hook | `0x14322C45B` | **`0x143ACDA2B`** | `docs/builds/2801/native-hooks-slash.md:59` "`look.command` \| 0x14322C45B \| **0x143ACDA2B** \| `e914000000` \| 0x143ACDA30" |
| slash_prefix.tick hook | `0x14034281F` | **`0x1403E629D`** (sim tick `0x1403D5970..0x140413049`) | `docs/builds/2801/pins-slash.md:53` "`498b8f489b0100` \| sim tick `0x1403d5970..0x140413049`" |
| tp.teleport_routine | `0x14007BBC0` | **`0x14008D080`** | `docs/builds/2801/native-hooks-chat.md:45` "`tp_command.rs` `TELEPORT_VA_2801`; `teleport_2801.c`" |
| heal.max_health getter | `0x1400E93F0` | **`0x1401084A0`** | `docs/builds/2801/native-hooks-chat.md:46` "`MAX_HEALTH_VA_2801`; `max_health_candidate_2801.c`" |
| damage / death function | `0x140306950` | **`0x1403AA330`** (resume `0x1403AA336`) | `docs/builds/2801/pins-chat-b.md:51` "0x1403AA330..0x1403ACB86 (0x2856) `sub_1403aa330`" |
| allocator thunks (alloc / dealloc / realloc) | `0x141AE8C60` / `0x141AE8C70` / `0x141AE8C80` | **`0x14228F830` / `0x14228F840` / `0x14228F850`** | `docs/builds/2801/verification.md:66-67` "allocator thunks `0x141AE8C60/C70/C80 -> 0x14228F830/840/850`, printer `0x14032B0A0 -> 0x1403C5F60`, dealloc `0x141AE8C70 -> 0x14228F840`" |
| slash.mode_apply | `0x14038DE80` | **`0x140434600`** | `docs/builds/2801/pins-slash.md:76` "`MODE_APPLY` \| 0x140434600" |
| slash.clearchat_string | `0x1426F2339` | **`0x142EA29D9`** | `docs/builds/2801/pins-slash.md:77` "`CLEARCHAT_STR` \| 0x142ea29d9" |

2801 client fields for the command family (full table with support counts in
`docs/tooling/OFFSETS.md` section "Build 2801 offsets"): position `0x1BC50`,
previous `0x1BC5C`, velocity `0x1BC68`, yaw `0x1BC74`, pitch `0x1BC78`, spawn
`0x1BD6C`/`0x1BD74`, respawn `0x1BB1C`/`0x1BB24`, realm discriminant `0x40D0`,
realm key ptr/len `0x40E0`/`0x40E8`, current realm tag `0xFD00` (key
`0xFD20`/`0xFD28`), coins `0x19B50`, fly capability/toggle
`0x1C299`/`0x1C29A`, health `0x1BCAC`, hurt cooldown `0x1BCB4`, dead `0x1BD14`,
creative mode `0xD814`, creative latch `0xD815`, operator flag `0xD817`,
creative gate tail `0xD818`, time permission `0x3DEA`, mirror capability
`0x40C8`, test owner `0xB4D0`, inventory `0x19750` (size `0x418`), mob registry
`0x10AF0`, mob record stride `0x390`, actor record stride `0x2C8`, mob Vec
container/ptr/len `0x4C0`/`0x4D8`/`0x4E0` (unchanged), chat Vec
`0x1A970`/`0x1A978`/`0x1A980`, DeathOrigin position `0x100B8` (realm len/ptr
`0x10090`/`0x10098`). Evidence: `docs/builds/2801/offsets.md` (the
`_re/offset_drift.py` displacement audit, 20,402 aligned function pairs) and
the per-group `pins-*.md` tables. The 2801 chat-submit frame is `sub rsp,0x698`
(2301 `0x5E8`), its text String slot `[rsp+0x1a0]` (2301 `[rsp+0x190]`) and
its argument store `[rsp+0x420]` (2301 `[rsp+0x3c0]`). Not yet ported: `v-trigger`
has no 2801 table; `summon_1602.dot_s` is parked on 2801; `hub_preview`'s five
section hooks are ported (`docs/builds/2801/native-hooks-znw-preview.md`;
`docs/builds/2801/verification.md`).
