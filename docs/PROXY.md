# Pebble Proxy — experimental features

**Pebble Proxy** (`_re/proxy.py`) is our local official-server proxy. The
independent-server experiment and the official-server proxy are separate.
The proxy offers local-only commands such as the `/give` item command
(`/g` alias) and the split `/v` toggle below. The complete clientside, proxy
and private-server command reference is [`MOD_COMMANDS.md`](../MOD_COMMANDS.md).
Use only with a disposable profile; a copied local profile does not isolate an
official online account or world.

## Cheat commands: `.give`, `.d`, `.s`, `.dupe`

All are proxy-local chat commands: the frame is consumed at the proxy and
never forwarded. They are plain text on purpose - the stock client eats every
unknown `/` token before it reaches the proxy, so the dot forms are the only ones
that arrive. `/give`, `/g`, `/d`, `/drop` and `/s` still work for clients that
forward them; with `slash-prefix`, `/give` (the main form) and `/g` (its
alias) reach the proxy as `.give` / `.g`.

`<item>` accepts `<id>`, `<id>:<data>`, a known item name from
`_re/item_names.py`, or a namespaced shop grant such as `cape:snowfall`,
`cosmetic:elf_boots`, or `item:christmas_tree` (case-insensitive; mapped like
the client's own grant parser, with `cape:snowfall` producing item 297 with
`mat: 3`). The data suffix selects a block/item variant, for example `.give 212:34`
(or `.g 212:34`) for Mintfrost (block 212, data 34; data 50 selects the same variant).

| command | what goes upstream | reply |
|---|---|---|
| `.give <item> [count]` / `.g <item> [count]` | `creative_stack {item, count}` - into your inventory; `/give` is the main form and `/g` is its alias. Falls back to a drop at your feet when the server would refuse the id or a nonzero data suffix is given (creative_stack has no data field) | `Gave 1 Stone` / `Dropped 1 item 212:34 at your feet (give refused)` |
| `.d <item> [count]` / `.drop <item> [count]` | `throw_ground_item` three blocks in front of you; count is clamped to the item's max stack (64/16/99/1), `data` is kept and `max` is sent like the client's `/summon item`. With `slash-prefix`, `/d` and `/drop` reach these aliases; `.drop` is accepted too. | `Dropped 1 Stone` |
| `.s [item] <item> [count] [x y z]` | proxy fallback for item entities only (use `.give`/`.g`/`.d` for ordinary items): server-visible mirror of the client's `/summon item`: `throw_ground_item` with `max`/`data`; a count larger than one stack is split into multiple stack-sized ground entities (for example `.s minecart 3` sends three `n=1` Minecarts); optional coordinates are block coordinates centered at `x+0.5, y+0.1, z+0.5` (`~` is relative to the last pose); without coordinates it drops three blocks ahead. Mob names and numeric mob ids are handled client-side (see the `.s <mob|id>` note below). | `Dropped 3 x Minecart` |
| `.ct [item[:data] [count] [interval] [x y z]]` | toggles a repeating burst of `throw_ground_item` frames: default 1 item every 100 ms (or `count` / `interval`), each stack `n=1`; item defaults to the held item (fallback `1` Stone). Optional block coordinates `x y z` (centered at `x+0.5, y+0.1, z+0.5`; `~` is relative to the last pose) spawn there instead of at the player; `.ct <item> x y z` and `.ct <item> <count> <interval> x y z` also work. The proxy adds every generated ground id to `CT_IDS` and filters those ids out of `ground_dropped`, `ground_news` and `ground_items` for this client, so they exist server-side but stay invisible client-side. `.ct stop` / `.ct off` stops the loop and joins its worker (existing items remain hidden). | `.ct: 1 x Stone every 0.1s at (10.5, 20.1, 30.5) (client-side hidden)` |
| `.dupe [count]` | `throw_ground_item` copies of the held stack, `count` times, at your feet | `Duped 1 Stone` |
| `.id` | reports the currently held hotbar item: uses the live `outfit` frame's `held` id (sent on every slot change) to pick the matching stack from the latest complete `save_progress` batch, so a stale saved `sel` cannot report the slot to the left; falls back to `sel` before an outfit frame is seen. Both `.id` and `/id` are accepted. | `Held: Bells (id 209, meta 1, count 3)` / `Held: empty` |
| `.go <realm name>` | `join` a realm by name: `hall`/`home`, a cached dimension title or `book-…` key (from `dimension_directory`/`dimension_entries`/`realms`), or a known player's realm; sends a normal `join` upstream, so the server still decides. If the target is not cached, it first sends `lookup_dimensions {request, names:[<target>]}` and joins the dimension returned in `dimension_entries` (like the stock client's `/realm`). `.goto` and `/goto` are aliases for `.go`/`/go`; `.join` and `/join` are also aliases for `.go`/`/go`; `.hub` (and `/hub`) is an alias for `.go hall`; `.home` (and `/home`) is an alias for `.go home`. | `Joining <title>` / `Unknown realm: <name>` |
| `.realm [target]` | without an argument: report the current realm/world name (Hall, your home, another player's home, or dimension title + key from the cached dimension directory). With a target: joins it using the same resolver as `.go`/`.goto` (hall, home, cached dimension title/key, or a known player's current realm), falling back to an on-demand `lookup_dimensions` request for uncached dimension titles. `.dimension [target]` and `/dimension [target]` are aliases for `.realm`/`/realm`. | `Realm: Song For Deep Time (book-...)` / `Joining Notch` / `Joining X's realm` |
| `.random` / `/random` | picks a random dimension from the cached `realms` / `dimension_directory` list (the `list_realms` list from `//realms`) and joins it like `.realm <title>`. Excludes the current dimension when another one is available. With `slash-prefix`, `/random` reaches the proxy as `.random`. | `Joining <title>` / `No realms in the realm list yet.` |
| `.hub-template [status\|on\|off\|new [name]\|snapshot [name]\|load <file>\|reload\|save\|clear\|path]` | local editable Hall override template (also `/hub-template` with `slash-prefix`). `on`/`off` enable/disable; `new` creates an empty template; `snapshot` copies the latest official Hall snapshot; `load <file>` loads an imported Minecraft map template; `clear` empties cells; `path` shows the file (`PEBBLE_PROXY_HUB_TEMPLATE`, default `_re/hub_template.json`). While on, Hall snapshots use the template, Hall edits are saved locally and acked with local `blocks_changed`, and upstream Hall edits are ignored. | `Hub template: hub [on], 42 cells, bounds ...` / `Hub template off.` / `Loaded hub template ...` |
| `.seed` / `/seed` | report the current realm's world seed in chat from the last `joined` frame (with `welcome.home_seed` for home and cached `dimension_directory`/`dimension_entries`/`dimension_added` seed metadata as fallbacks). The Hall has no seed and reports that. With `slash-prefix`, `/seed` reaches the proxy as `.seed`. | `Seed: 42` / `Seed: none (the Hall has no seed).` / `Seed: unknown (no seed received yet).` |
| `.time set <day\|noon\|night\|midnight\|number>` / `.time add <n>` / `.day` / `.night` / `.day-on` / `.day-off` | local client clock control: computes the same 24000-tick day/time values as the stock `/time` command (day = 1000, noon = 6000, sunset = 12000, night = 13000, midnight = 18000, dawn = 23000), derives the matching realm `ticks` from the observed time/ticks slope (dimension realms derive rendered time from `ticks`, not the `time` field), sends a `clock` frame to the client and, in follower realms, keeps time/tick offsets over later server clock frames. Day lock (permanent day, resynced every ~0.5 s) is **on by default**; `/day` and `/day-on` set day and enable it, `/day-off` disables it, `/night` sets night and disables it, and `/time set` / `/time add` disable it. `.time` / `/time` alone reports `Day <n>, time <t>.`. With `slash-prefix`, `/time`, `/day`, `/night`, `/day-on`, `/day-off` reach these as dot commands. | `Time set to 49000.` / `Added 500 to the time.` / `Day 2, time 6500.` / `Day lock on.` / `Day lock off.` |
| `.tpa <player>` | resolves the target from the cached roster/friends player list (name, id, or unique prefix) and sends the stock client's `teleport_request {player: <target id>}` upstream. With `slash-prefix`, `/tpa <player>` reaches this alias as `.tpa`. | `Teleport request sent to <name>.` / `Unknown player: <name>` |
| `.tpaccept [player]` / `.tpdeny [player]` | accepts (or locally denies) the most recent incoming `teleport_request`, or a named/id pending requester. Accept sends the stock client's `teleport_accept {player: <requester id>}` upstream; the official protocol has no deny message, so `/tpdeny` clears the pending request locally. With `slash-prefix`, `/tpaccept` and `/tpdeny` reach these aliases as `.tpaccept` / `.tpdeny`. | `Accepted teleport request from <name>.` / `Denied teleport request from <name>.` |
| `.ignore <user>` / `.unignore <user>` | add/remove a username (case-insensitive, also matching sender id when present) in `mods/ignored-users.json` (override with `PEBBLE_PROXY_IGNORED`). Incoming `styled_chat` / `supporter_chat` frames from an ignored user keep their sender line but their text is replaced with `<blocked>`. `.ignore` or `.ignore list` lists the stored names; `.ignore remove <user>` and `.ignore off <user>` are aliases for `.unignore <user>`. | `Ignoring Mememaid (chat text will show as <blocked>)` / `Ignored users: mememaid` |
| `.clone <player>` | copies the target player's last seen `outfits` armor (all four slots, including `mat`/`trim`/`data` and empty slots) into your `inventory.armor` in your latest complete `save_progress` save, queues that save, and briefly reconnects the local client so its next login `progress` batch carries the cloned armor. Requires an `outfits` entry for the target (stand near/in front of them so the server has sent their outfit). | `Cloning Mememaid's armor (reconnecting...)` |
| `.setslot <slot> <item\|clear>` | sets one equipment slot in your latest complete `save_progress` save to a single item stack, queues that save, and reconnects the local client so the next login `progress` batch carries it (the same mechanism as `.clone`). Slots: `1`/`head`/`helmet`, `2`/`chest`/`body`/`chestplate`, `3`/`legs`/`leggings`, `4`/`feet`/`boots` (`inventory.armor[0..3]`), `5`/`hand`/`held` (selected `inventory.main` slot), and `6`/`ring`, `7`/`shield`, `8`/`cape`, `9`/`lantern`, `10`/`backpack`, `11`/`quiver`, `12`/`cart`, `13`/`pouch`. `<item>` accepts an id, `id:data`, or known item/block name; `clear` empties the slot. Both `.setslot` and `/setslot` are accepted. | `Set head slot to Cobblestone (2) (reconnecting...)` / `Cleared head slot (reconnecting...)` |

`.s <mob|id> ...` is **client-side**, not a proxy command: `summon-unlocker`
(>= 0.2.2) hooks the connected plain-chat path at `0x140038e32` and, when the
first argument matches the client's own 35-name summon table or is a numeric
mob id, calls the local `/summon` handler `0x1400651d0` directly with the
remaining argument slices. Numeric ids are 0-25 = the client mob-kind values
(`0 sneak_bomb`, `1 sneak_stone`, `2 sneak_redshell`, `3 sneak_greenshell`,
`4 jelly`, `5 fire_jelly`, `6 water_jelly`, `7 gold_jelly`, `8 sneak`,
`9 ghost`, `10 lava_monster`, `11 skull`, `12 fire_bat`, `13 pot_snapper`,
`14 snapper`, `15 potling`, `16 angler`, `17 angler_pup`, `18 flying_fish`,
`19 peeper`, `20 bounder`, `21 thornback`, `22 lurker`, `23 spiderling`,
`24 gazer`, `25 bat`), then `26 pig`, `27 skeleton`, `28 red_skeleton`,
`29 goblin`, `30 mage`, `31 trader`, `32 frog`, `33 snowman`,
`34 sneak_chest`; out-of-range numeric tokens print the `/summon` usage.
The command is consumed locally and never reaches the proxy as chat (in
home/dimensions the client's `living_mobs` report still carries the spawned
mob upstream; the Hall has no mob simulation). The local summon stub also
sends a `ping` nonce `0x53594e43` to the server so a non-authority client can
take over mob-simulation authority for its newly spawned mob. It accepts the same options as
`/summon` (`[x y z]`, sizes, `facing`, `sword`, `shield`, `bow`, etc.).
`.s item <item> ...`, specs such as `.s 212:34 3`, and unknown/other names fall
through to the proxy's item-entity fallback above; because the item catalogue
also has `jelly`, `fire_jelly` and `water_jelly`, those three names are treated
as mobs locally - use `.s item jelly` for the item. `.give`/`.g`/`.d` remain
the item commands.

`.clone` and `.setslot` use the latest complete `save_progress` batch from your
client. `.clone` takes the target armor from the `outfits` cache populated from
server frames, preserves the entries' fields exactly (empty outfit slots clear
the matching armor slot) and leaves the rest of the save JSON unchanged.
`.setslot` replaces one slot with `{id, n: 1, data}` (or the empty stack
`{id: 0, n: 0, data: 0}` for `clear`) and leaves the rest of the save JSON
unchanged. Because the 1207 client ignores mid-session `progress` frames, the
proxy closes the local client connection after the reply; the client
auto-reconnects, and the proxy replaces the next login `progress` batch from
the official server with the queued modified save. The official server is not
asked to change your armor/inventory.

`.ignore` is persisted as `{"ignored": ["name", ...]}` in the repository's
`mods/ignored-users.json` (the personal file is gitignored). Ignored chat is
filtered on the server-to-client path only: the message still reaches the
proxy, and this client receives it with `<blocked>` as the text while retaining
the sender/avatar line. Join/leave notices are not filtered.

`.d` and `.s` use the measured yaw convention `forward = (-sin yaw, -cos yaw)`
and the player's last `pose`/`pose_motion`, at the same height.

`.ct` is a toggle: bare `.ct` starts with the held item (or item `1` if no
save has arrived yet), 1 ground item every 100 ms; `.ct <item>[:data]
[count] [interval] [x y z]` starts/restarts with explicit settings, and `.ct
stop` (or `.ct off`) stops it. Without coordinates each burst uses the player's
last pose and current realm; with coordinates it uses the given block position
(`x+0.5, y+0.1, z+0.5`; `~` is relative to the last pose).
The official server accepts the synthetic `throw_ground_item` frames and keeps
them, but the proxy hides every matching ground id from this client's
`ground_dropped` / `ground_news` / `ground_items` frames, so the items remain
server-side without appearing or accumulating client-side. Hidden ids are
persisted to `_re/captures/ct_ids.txt` and reloaded on proxy restart, so old
items stay filtered after a reconnect; delete that file to forget them.

`.dupe` reads the held item from the client's own `save_progress` stream: the
save is gzipped JSON containing `inventory.main` (36 slots of `{id, n, data,
mat, trim, ...}`) and `inventory.sel`, the selected slot; it prefers the live
`outfit` frame's `held` id when one has been seen so it does not use a stale
selected slot. The batch is decoded only when `.dupe` runs, so normal traffic
stays cheap. It never requests a
`creative_stack` grant (the live creative table only accepts 26 ids and rejects
everything else with "That stack is unavailable in live creative mode.");
instead it sends `count` synthetic `throw_ground_item` frames at your feet, each
carrying an exact copy of the held stack: the same `n`, `data`, `mat`, `trim`,
`surface_style`, `origin`, `cosmetic` and any other saved fields. If no complete
save has been seen yet it falls back to replaying the last real
`drop_ground_item`/`throw_ground_item`, including its `carried` record, because that opaque record
can only come from the client.

Replies default to a **senderless system chat line**: `styled_chat` with the
system id and an empty name, so it appears in chat with no player name and no
head. `PEBBLE_PROXY_DROP_REPLY` selects the shape: `styled` (default),
`cheats` (pebble-styled CHEATS line), `notice` (`death_notice` line), `self`
(your own player), `error` (fatal to the client - avoid).

Item names come from the reverse-engineered catalogue in
[`docs/ITEMS.md`](../docs/ITEMS.md) (`_re/item_names.py`, ids >= 256) plus the
modeled block lookup in [`docs/BLOCKS.md`](../docs/BLOCKS.md)
(`_re/block_names.py`, ids < 256 and `id:data` variants such as `212:34` ->
Mintfrost, `200` -> White Stone Bricks). Ids neither table covers print
`item <id>`. The `1 -> Stone` material id is the operator mapping and is marked
as such in `item_names.py`.

`.give` (and its alias `.g`) tries `creative_stack` only for ids in the 1207
client's 26-id live creative whitelist (`1-8, 10, 35, 36, 41, 42, 45, 50,
55-57, 89, 91, 96, 105-108, 206`) with no data suffix. The official server has
its own availability check and can still refuse one of those ids with "That
stack is unavailable in live creative mode." (for example item `3`). When that
error answers a synthetic `.give`/`.g` request, the proxy suppresses the error,
sends a `throw_ground_item` at the player's feet, replies `Dropped N <item> at
your feet (give refused)`, and remembers the refused id for the rest of the
connection so later `.give`/`.g` calls for it drop directly. Ids outside the
client whitelist and data-bearing stacks drop at the feet without asking the
server. `.d` uses the same drop path directly, three blocks ahead.

Anything starting with `.` is **fail-closed**: even a line that does not parse
(`.d dirt 10`, `.nope`) is swallowed at the proxy and answered with
"Unknown cheat command" instead of being forwarded to chat. Only the dot forms
are guaranteed; the bare `g`/`d`/`drop` words need `PEBBLE_PROXY_DROP_PLAIN=1`.

Honest limits: all three are requests, not grants. The server decides whether a
`creative_stack` or `throw_ground_item` is accepted, and the reply means "sent",
not "accepted". `.dupe` duplicates whatever the save reports in the selected
slot; it cannot invent the item's serialized record.

Run the synthetic tests with:

```powershell
python -m unittest _re.test_proxy _re.test_spectator_toggle
```

## `.tp` coordinate teleport

The stock client ignores its own id in server `poses`/`poses_moving` frames and
`teleported` carries no coordinates, so the proxy cannot move a stock client
with a server message. The proxy still parses `.tp x y z` (and `~` relative
tokens), consumes the chat line, logs the target and answers with the local
reply, but that alone does not move the player.

Use the `tp-command` client mod (see
[`mods/clientside/README.md`](../mods/clientside/README.md)): it hooks the chat
submit path at `0x140038e17` and routes `.tp x y z` / `/tp x y z` directly into
the client's local coordinate-teleport routine `0x140077e20` with no
operator/state gate. The proxy never sees those lines, and the client streams
its new `pose_motion` upstream like normal movement.

## `.speed 1-5` speed stat

Use the `speed-command` client mod (see
[`mods/clientside/README.md`](../mods/clientside/README.md)): `.speed <1-5>`
(or `/speed <1-5>`) scales the local speed stat (`client+0xe6c4`, the same stat
Boots of Swiftness raises to 125%) by 1x-5x and prints `Speed set.`. The
Equipment screen percentage and walking speed scale together. It is consumed
client-side and never reaches the proxy or server; the multiplier resets to 1x
when the client restarts. Invalid values fall back to the proxy, which replies
`Use /speed <1-5>.`.

## `.godmode` (alias `.god`) damage immunity and `.heal`

Use the `god-mode` client mod (see
[`mods/clientside/README.md`](../mods/clientside/README.md)): `.godmode` (or
`/godmode`, with `.god`/`/god` as aliases) toggles local damage immunity
on/off and prints `God mode enabled.` / `God mode disabled.`. `.heal` (or
`/heal`) sets local health to the computed maximum and prints `Healed.`,
matching `/heal` but bypassing the dispatcher's session gates. While god mode
is enabled, the client's local damage function `0x1401fe480` returns before
applying health loss, knockback or death. Both commands are consumed
client-side and never reach the proxy or server. The toggle resets when the
client restarts.

## `.realm [target]` / `.dimension [target]`

Without arguments, `.realm` (or its alias `.dimension`, also accepted as
`/realm` and `/dimension`) tells you where you currently are: `Realm: the
Hall`, `Realm: your home`, `Realm: <name>'s home`, or `Realm: <dimension title>
(<key>)` using the cached `dimension_directory` / `dimension_entries` /
`dimension_added` metadata (falling back to `Realm: dimension <key>`).

With a target, it behaves like `.go`/`.goto`: `hall`/`home`, an exact or unique
prefix match on a cached dimension key/title, or a player name/unique prefix/id
from the cached `roster` and `friends` lists, and sends a normal
`{"type":"join","realm":<realm>}` upstream. When the target is not in the
cached dimension directory, the proxy sends `lookup_dimensions` (with a
synthetic request id) and, when `dimension_entries` returns the dimension,
caches it and sends the same `join`; this is the same server lookup the stock
client's `/realm <name>` uses, so uncached dimensions work for `/realm`,
`/goto`, `/go` and `/join` alike. A player target replies
`Joining <name>'s realm`; a dimension/hall/home target replies
`Joining <label>`. Unknown targets reply `Unknown player: <name>` for
`.realm` or `Unknown realm: <name>` for `.go`/`.goto` after the lookup returns
no match. This bypasses the client's local `/visit` mirror/friend checks; the
server still decides whether the join is accepted.

## Join/leave notices

The official server announces presence with `join_leave {name, joined, realm?,
style?, first?}` and the proxy rewrites each one into the client's headless
notice line, mirroring the native 1207 wording (formatter at `0x140b73590`):

- `joined:true, first:true` -> `Name joined for the first time!`
- no `realm` -> `Name joined the server` / `Name left the server`
- `realm.kind == "hall"` -> `Name joined the Hall` / `Name left the Hall`
- `realm.kind == "home"` owned by the local player -> `your world`
- any other realm -> `this world`

The server frequently sends the same presence event twice (a realm-less frame
followed immediately by a realm-bearing frame). The proxy collapses identical
`(name, joined)` notices that arrive within one second, so the client prints
only `Name left the server`, not an extra `Name left the Hall` line.

```json
{"type": "error", "message": "Name joined the server"}
```

The client prints `error.message` as plain chat: no head, no sender name and no
`>>` prefix, which is the clean line we want. This is safe here because a join
notice is only ever sent to clients already in the world; the fatal `error` path
is an error that arrives during login/join, before the client is in-game. Keep
it that way: never answer the handshake with an `error`.

`PEBBLE_PROXY_JOIN_NOTICE` selects the shape: `error` (default), `styled` for the
senderless `>>` line, `supporter` for the unverified `supporter_chat` shape, and
`off` to forward the server's `join_leave` untouched. The emulator mirrors this
with `PEBBLE_JOIN_NOTICE` (`error` default, `styled` fallback).

The proxy holds presence notices for 30 seconds after the local client joins
(`PEBBLE_PROXY_NOTICE_DELAY`); the emulator uses `PEBBLE_JOIN_NOTICE_DELAY`
(default 3 seconds, `0` disables). The emulator arms the window after the
client's first pose following `joined`, queues notices that arrive before that
pose or during the wait, and flushes them when the window opens. The emulator default notice shape is now
`lightgray` (an `error` carrier marked for the clientside `chat-notice` mod,
which injects it locally through the chat printer with color code `7`);
`PEBBLE_JOIN_NOTICE_COLOR` changes the color code, and `error`/`styled` remain
available as fallback shapes.

On the proxy a kick or leave (`leaving`/`moderated`, or the client sending
`leaving` to return to the title) stops the timer and clears the in-game flag,
so queued notices are kept and only flushed after the next `joined` plus a full
delay. A rejection `error` on the title screen can therefore never be sent
early.

Deaths use the same headless line. The upstream `death_notice` is rewritten to
`{"type": "error", "message": "Name was slain by cause"}` / `"Name died
(cause)"` for the other players, and dropped entirely for the victim: that
client already prints its own "slain by" line from the kill it simulated.

## Upstream auto-reconnect

When the upstream connection drops while the client is in-game, the proxy stays
in ghost keepalive mode and retries the upstream connection every
`PEBBLE_PROXY_RECONNECT` seconds (default `10`; `0` disables). The first retry
happens immediately, then once per interval. On a successful TCP/TLS connect it
sends `hello` using the client's stored hello fields and the latest welcome
`reconnect` token, waits for `welcome`, replays the last client `join`, and
swallows the handshake frames (`welcome` / `joined` and other frames received
before `joined`) so the local client stays in its loaded world. Once `joined`
arrives, ghost mode is cleared and both directions resume on the new
connection. Reconnect state is logged (`upstream reconnect: sent hello`,
`upstream reconnected; relay resumed`). If the server rejects the replayed join
(for example `Update Pebble to enter this dimension.` or missing access), the
proxy replies with a fallback `{"type":"join","realm":{"kind":"hall"}}` once
and updates the cached last join so later reconnects do not repeat the rejected
realm. On a successful reconnect (`joined` arrives) the proxy sends the local
reply `Reconnected!` to the client. `.reconnect` (alias `.rc`) in local chat
forces an immediate upstream reconnect from inside the proxy; it replies
`Reconnecting...` and leaves the client in ghost keepalive while reconnecting.
If a second `.reconnect` is sent while a reconnect handshake is in flight, the
proxy restarts the attempt immediately.

## Owner online warning

While a non-transparent proxy connection is open, the proxy polls
`https://pebbleworlds.com/api/online` immediately and then every 5 minutes
(`PEBBLE_PROXY_OWNER_WARNING_INTERVAL=300`). When an `online[].name` matches the
watched account name case-insensitively (default `pebble`), it sends a
local-only `{"type":"error","message":"Owner warning: pebble is online!"}` frame
to the client. Nothing is sent upstream, and poll failures are logged and
ignored. Configure with `PEBBLE_PROXY_OWNER_WARNING=0` (disable),
`PEBBLE_PROXY_OWNER_WARNING_URL`, `PEBBLE_PROXY_OWNER_WARNING_INTERVAL`,
`PEBBLE_PROXY_OWNER_WARNING_TIMEOUT` (default `10` s) and
`PEBBLE_PROXY_OWNER_NAME`. The website endpoint is documented in
[`API.md`](../API.md).

## Painting recording

Every upstream `painting_shared` frame is persisted (deduplicated by its
16-byte painting id) to `_re/captures/paintings.jsonl` (override with
`PEBBLE_PROXY_PAINTINGS`). Each line is `{"recorded": "<local time>",
"painting": {id, author, draft}}`; the raw `painting` object is unchanged,
including the draft title, dimensions, palette and optional photo. The frame is
still forwarded to the client normally. On startup the proxy reloads known ids
from that file so repeated pushes do not duplicate records. The custom server
stores its own published paintings in `STATE/paintings.json` (with the
publishing `realm` and compact `zlib:` palettes) and serves them on
`get_paintings` / broadcasts `painting_shared` on `publish_painting`.

## First-join welcome

When the server announces a player's first join (`join_leave` with `joined: true`
and `first: true`), the proxy automatically sends a global `channel_chat` from
the local player: `Welcome, <playername>!`. Each player name is welcomed once
per proxy session, and duplicate `join_leave` frames do not double-send.

## Save rejections

A profile whose checkpoint the upstream refuses (`progress_rejected`, reason
`invalid account checkpoint`) makes the client re-upload the whole
multi-megabyte save in a loop. The proxy answers the rejection with the
`progress_saved` ack the client waits for, and prints a plain chat line
`Save rejected by the server; progress is local only.` so nothing was
persisted is visible. The client stops retrying and the upstream never sees the
retry loop; the save itself stays local for that session.

## Hall test area

Whenever the hall is entered (`joined` with realm kind `hall`), the proxy waits
for the first pose (the spawn point) and then sends four synthetic
`blocks_changed` frames to the client: one block for every id 1..328, laid 32
wide and 11 deep, 20 units behind the spawn on the floor below it. Revisions
continue from the `joined` revision, so the client applies them like a normal
server edit batch.

If the upstream also sends a `block_snapshot_cells` snapshot for the hall, the
proxy prepends a matching extra page (7-byte `<HHBH` cells, `state = id << 6`)
with `complete: false`, leaving the upstream's final `complete: true` page to
follow.

Both are client-side only: the upstream never receives those cells, so breaking
or replacing one sends an edit the official server rejects.

## Custom Hall template and Minecraft map import

The proxy can replace the official Hall snapshot with a persistent, locally
editable template. The template is a JSON file (`pebble-hub-template/1`,
default `_re/hub_template.json`; override with `PEBBLE_PROXY_HUB_TEMPLATE`).
It stores explicit cells, including state `0` (air), so cells inside the
template volume override the client's hardcoded Hall floor/architecture as well
as the official Hall edit overlay.

```powershell
python _re/minecraft_import.py "C:\path\to\MinecraftWorld" `
    --area -64 -64 64 64 --translate 0 0 0 `
    --out _re/hub_template.json
```

The importer reads Java Edition Anvil `.mca` region files directly (1.18+
`sections`/`block_states`, 1.13–1.17 `Level.Sections`, and legacy 1.7–1.12
`Blocks`/`Data`/`AddBlocks`), maps common
Minecraft block names to the 1207 Pebble block catalogue, and writes a template
with `hide_props: true` by default. Important options:

- `--area X0 Z0 X1 Z1` (Minecraft block rectangle, max exclusive) or
  `--center X Z --radius R` selects the source area.
- `--translate DX DY DZ` shifts Minecraft coordinates into Pebble template
  coordinates; `--center-at X Z` centers the source area on a Pebble x/z
  instead. Pebble template Y must be `0..127`; use `DY` for modern negative
  Minecraft Y.
- `--y-min` / `--y-max` restrict the Minecraft Y range.
- By default every position in the selected area × Y range is emitted,
  including air, which clears the base Hall inside that box. `--solid-only`
  emits only non-air cells (an overlay on top of the base Hall).
- `--show-props` keeps the upstream Hall `realm_props` (statues, trees, stands);
  by default they are suppressed while the template is enabled.
- `--spawn X Y Z` stores optional spawn metadata; `--name` names the template.
- `--fit-hall` resamples the imported map to fit the client's 128x128 Hall
  bounds (`--hall-size W H`, default `128 128`): cells are limited to
  x/z `0..127` and y `1..127`, sorted by x/y/z, the map center surface is
  mapped to `--hall-surface-y` (default 64), the tallest column reaches y=127,
  a `--hall-clear-y` box (default `60 90`) clears the hardcoded Hall base,
  and client-rejected states (block id 9 and ids >= 304) are remapped.
- `--cells-out PATH` also writes the sorted base64 ordinary-cell snapshot
  expected by the local server (`PEBBLE_HALL_CELLS`).
- Unmapped block names use a conservative name heuristic (for example stairs
  and slabs fall back to their base block, unknown blocks to stone) and are
  listed in the import summary and `source.unmapped` metadata.

In the game, use the local command `/hub-template` (or `.hub-template`; with
`slash-prefix` the single-slash form reaches the proxy):

| command | effect |
|---|---|
| `/hub-template` / `/hub-template status` | report template name, enabled state, cell count, bounds and file path |
| `/hub-template on` / `off` | enable/disable the override; toggling while in the Hall immediately pushes the template or restores the cached official snapshot |
| `/hub-template new [name]` | create an empty template and enable it (edit it by breaking/placing blocks in the Hall) |
| `/hub-template snapshot [name]` | copy the latest captured official Hall snapshot into the template |
| `/hub-template load <file>` | load an imported template file and make it the active `_re/hub_template.json` |
| `/hub-template reload` / `save` / `clear` / `path` | reload from disk, rewrite the file, empty all cells, or print the path |

When the template is enabled:

- A client `get_block_snapshot`/`get_blocks` for the Hall is answered with
  `block_snapshot_cells` pages from the template (1024 cells per page,
  `complete:false` until the last page). The request is still forwarded
  upstream so the official snapshot is cached; the upstream snapshot pages are
  suppressed and not shown.
- Client `edit_blocks` for the Hall are applied to the template file, bump its
  revision, and acknowledged to the client as a local `blocks_changed`; they
  are not forwarded upstream. Breaking a base-Hall block writes state `0` at
  that coordinate, so the template can carve the hardcoded Hall away over
  time.
- Upstream Hall `blocks_changed` / `blocks_rejected` are suppressed while the
  template is authoritative; upstream Hall `realm_props` are suppressed when
  `hide_props` is true.
- `off` restores the cached official Hall snapshot if one was captured, or
  sends a `get_block_snapshot` request upstream to fetch it.

The client's hardcoded Hall template still exists outside any cells in the
template file: a small `--area` only replaces that part of the Hall, and
static Hall portals/architecture outside the cleared box remain unless their
cells are included as air. The server still owns the real Hall state; this is a
client-view-only override.

## `.c` - local creative toggle

The proxy no longer injects an automatic `game_mode` frame on `welcome` /
`joined`, so entering a realm no longer prints a spurious
`Game mode set to Creative.` line. `.c` still toggles the local view.

Plain chat `.c` flips the proxy's local view between `creative` and `survival`
and answers with a local `game_mode` frame, so the client prints
"Game mode set to Creative." / "... Survival." The frame is consumed at the
proxy; the server keeps whatever mode it already had. Note the direction: the
proxy starts in `creative`, so the first `.c` switches to `survival` and the
second switches back.

A slash command cannot do this from a stock client: every unknown `/` token is
eaten by the dispatcher before the proxy sees it, which is why this is plain
text. With the `slash-prefix` clientside mod, single-slash input is
rewritten to the dot path (`/give`, `/g`, `/go`, `/goto`, `/ct`, `/realm`, `/dimension`,
`/hub`, ... reach the proxy; `/c` and `/s` force local creative/survival client-side, `/s <mob>`
still summons, `/fly` runs the stock creative fly toggle, `/gold <n>` sets the
client coins field, `/hub` moves to the Hall spawn point and enters the Hall,
`/home` joins your own Home via `.home`, `/spawn` teleports to the Hall spawn
point in the Hall, and `/setspawn` / `/spawnpoint` update that Hall spawn). Use
`//` for real vanilla slash commands. `/help` (or `.help`) prints the custom
command list with `/` prefixes; the proxy also accepts `.creative`,
`.survival`, `.spectator`, `.gamemode`/`.gm`, and `.speed` fallback forms.

## Experimental `/v`: split local creative and server spectator

This is an **unverified experiment, not a guarantee of invisibility**. With the
opt-in proxy and the version-specific client bridge below, `/v` asks the server
to set the player's mode to `spectator`, while the proxy keeps the client in
`creative`. A second `/v` asks the server to switch to an explicitly chosen
return mode, while leaving the client in creative. The request is not a
broadcast to peers: only the server decides whether to accept the request and
whether or how other players see you. The official server may reject it. A
client-side operator flag is not server authorization. The proxy does **not**
send false coordinates or suppress position updates.

The normal 1207 client consumes unknown `/v` locally before any proxy can see
it. `_re/v_bridge_1207.py` creates a **separate** patched executable from the
exact 2026121207 build (SHA-256 `8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`).
It refuses other builds or an existing output file and never edits the original.
It uses executable section padding and sends the existing mode-2 client event;
it does not create a new protocol type. The bridge requires Python `pefile`.
It has instruction-emulator tests, but has **not** been run in a real client.
The executable's normal runtime assets may also need to be present in a
disposable isolated runtime directory. Do not replace an installed executable.

```powershell
# Choose a non-existing output path in a disposable runtime, not your install.
python _re/v_bridge_1207.py $source1207 $newDisposableExe

# For a separate future proxy launch; select the server-side return mode YOU
# want. This is not automatically the previous server-side mode.
$env:PEBBLE_PROXY_SPLIT_SPECTATOR = '1'
$env:PEBBLE_PROXY_VANISH_RETURN_MODE = 'survival' # or 'creative'
python _re/proxy.py
```

Do not use this patched client without that non-transparent, opted-in proxy:
otherwise `/v` becomes an ordinary spectator request and will **not** toggle.
In transparent mode the trigger goes straight upstream unchanged. In the
opted-in proxy, `/gamemode 2` produces the same indistinguishable client message,
so it **also toggles** this experiment. A manually sent chat `/v` is supported
for custom clients, but is not reachable through the normal 1207 client. Other
local gamemode commands retain their local-only behavior and can change the
local mode after a toggle.

Each toggle displays a senderless error-style notice that a request was made,
not that it succeeded. Server errors are passed through; a `game_mode` response,
if any, is logged in the private capture before being rewritten locally, but is
not proof of invisibility. Original `C>S` captures contain the client's trigger;
separate `P>S` entries record the actual requests generated by this feature.
The requested toggle state is per connection and does not prove server state.
If disconnected before switching back, no return request is automatically
sent and the server may retain spectator mode. Reconnect state is unknown.
Only test with disposable accounts/profiles/worlds and an independent observer;
a copied local profile alone does **not** isolate the official account or
world. Do not use valuable inventory or builds during testing.

The active client and proxy are not reloaded or restarted by these changes.
Offline validation (the bridge emulation tests require `unicorn`):

```powershell
python -m unittest _re.test_spectator_toggle _re.test_v_bridge_1207 _re.test_proxy
```

## Client-side command unlocks (mods/clientside)

The built-in `mods/clientside` mods patch the exact 2026121207 executable in
memory by default (see [`mods/clientside/LAUNCHING.md`](../mods/clientside/LAUNCHING.md)).
In particular `unlock_1207.py` / the `creative-unlocker` mod removes specific
**client-side** gates:

- the operator command block entry (`/tp`, `/op`, `/deop`, `/kick`, `/ban`, `/unban`)
- the `/day`, `/night` creative check and the `/time`, `/weather` mode and
  permission checks
- the `/visit` mirror requirement
- the 14-condition creative-inventory gate and the item lookup in
  `sub_1402f3010` (replaced with a jump straight to the give arm)

It does **not** grant server permissions: `/tp`, `/op` and the rest still send
the same request and the server still decides. It leaves the
`That command is unavailable in this session.` emitter (`0x140069a01`)
untouched, because that message is the unknown-local-command fallback and
redirecting it would run the wrong command. `/give` needs no patch in 1207; its
handler is ungated. `/test` also stays gated: its owner byte `client+0x3790` is
only written by the internal `PBTEST.4` event, and forcing it would enter an
unverified local realm switch.

Honest limits: the patched gates can run without the state they normally
expect, so an inventory or save inconsistency, or a crash, is possible.
Launch with an isolated `PEBBLE_SAVES` root (the launcher sets
`PEBBLE_HANDED_OFF=1` automatically; `--copy` also needs it so the updater
cannot hand off to the installed build). See
[`mods/clientside/PATCHES.md`](../mods/clientside/PATCHES.md) for the per-site
address evidence and the tests.
