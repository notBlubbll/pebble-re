# Experimental local server

`_re/server.py` and `_re/local_auth.py` implement a partial independent local
Pebble server and password-login endpoint. They are **not production services**:
bind them to loopback only, use synthetic local credentials, and back up any
existing profiles and worlds before testing. Never reuse an official password.
See [`LOGIN.md`](LOGIN.md) for the launcher and account flow, and
[`../PROTOCOL.md`](../protocol/PROTOCOL.md) for implemented and unverified protocol behavior.

Client and server state, captured packets, login tokens, webhook configuration,
and real player appearances must remain private. The client can make writes
outside its configured save root; complete isolation is not established.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

A 2001 client (`2026122001`) was tested live against this 1602-era dev server:
it starts, signs in, joins Home and the Hall and stays connected. What both
servers must change to serve it:

1. accept build `2026122001` in any build/version gate;
2. handle (or explicitly log and ignore) 40 new client messages - `get_homes`,
   `get_market`, `mailbox`, `put_work` and the rest of the work/traveler,
   `op_*`, fishing and dungeon set. `put_work` is handled: the chunked work
   upload is reassembled, validated and stored per account and work id, and
   every completed upload is answered with the official `work_ready` frame
   (`{"type":"work_ready","local":<id>,"work":[16 bytes],"hash":[32 bytes]}`,
   captured 2026-12-24: `hash` is the SHA-256 of the decompressed JSON and
   `work` is derived from account, local id and hash, so an identical resend
   gets the same id; rejected or over-limit uploads are not answered);
3. answer pre-login `ping` probes instead of `Log in first.` + close;
4. confirm the `request` echo shape with one live client;
5. keep the generic PB nonce+1 pong and add the new `PB*` record tags;
6. tolerate `Snapshot.home_seed` (24 fields) if parsing progress JSON.

Two of these are observed live (`get_homes`, `get_market`, `mailbox`,
`put_work` were `(unhandled ...)`; the pre-login ping got `Log in first.`).
Full list with evidence: [`docs/builds/2001/protocol-formats-saves.md`](../builds/2001/protocol-formats-saves.md)
§8 and [`docs/builds/2001/vanilla-vs-server.md`](../builds/2001/vanilla-vs-server.md).

Realm saves live in one folder per realm under `STATE`: `STATE/hall/edits.json`,
`STATE/home_<owner>/edits.json`, and `STATE/realm_<dimension-key>/edits.json`
(legacy flat `STATE/edits-*.json` files are migrated automatically on startup).
Progress saves have two slots per player: `STATE/progress-<id>.json` (normal) and
`STATE/progress-<id>-creative.json` (used inside the private Creative Home).
`/flat` swaps the slot and forces a client reconnect (the client only applies
progress at login), then a pending realm join puts the player in the Creative
Home; any realm switch leaves it, restores the previous mode and reconnects
again. See [`CREATIVE_HOME.md`](CREATIVE_HOME.md).
Realm spawn points saved with `/setspawn` (or `.setspawn` / `.spawnpoint`) use
the same folders, e.g. `STATE/hall/spawn.json` with `{"position": [x, y, z]}`.
The built-in clientside `/spawn` and `/hub` read the Hall spawn from
`_re/state/hall/spawn.json` at launch; `/setspawn` updates the client and server
live, and the server persists it to that file.

Published player paintings (`publish_painting`) are stored newest-first in
`STATE/paintings.json`, broadcast as `painting_shared` to joined clients, and
returned (all stored records plus the newest 9 ids in `recent_paintings`) when a
client sends `get_paintings`. Each record carries the publishing realm as
`realm` (for example `{"kind":"hall"}` or `{"kind":"dimension","key":"..."}`),
and palettes are written compactly as `"zlib:<base64>"` (decoded transparently
on load and by the PNG renderer). Render any painting draft to PNG for moderation
with `python -m _re.painting_png STATE/paintings.json OUTDIR` (all game sizes
`1x1` through `3x3` and any server-accepted `1..16` cell grid; 16x16 pixels per
cell; built-in 64-colour palette from `assets/textures/fx/palette.png`).

## Geometry and isolated tests

The experimental server defaults to reading `_re/snapshot_cells.txt` and
`_re/hall_cells.txt`. These are private captured geometry, intentionally not
distributed. `PEBBLE_HOME_CELLS` and `PEBBLE_HALL_CELLS` can point to other
base64-encoded cell snapshots. Do not substitute test fixtures for existing
world geometry: that would change what a client sees.

`joined.home_size` is sent on Home, Hall and dimension joins, defaulting to
`streamed` like the official server; `PEBBLE_HOME_SIZE` accepts `legacy`,
`wide`, `streamed`, or `none`/empty to omit the field. This is protocol parity
only - the client's HomeSize-to-layout mapping is unproven. See
[`WORLD_SIZE.md`](../src/world/WORLD_SIZE.md).

`/hall` (wire `.hall`) joins the real official Hall read-only. It keeps the
Hall wire shape, so the client still renders its built-in Hall base, but the
session uses the separate storage key `hall:real-hall`: no edits, signs,
chests or hub portals are shared with our Hub. Its base snapshot is
only an overlay: `PEBBLE_REAL_HALL_CELLS` (default `_re/hall_cells.txt` when that
capture exists, otherwise empty, which leaves the client's baked-in Hall) -
never our Hub map. `joined` mirrors the official Hall (`editable:false`) and
the server sends NO `teleported`: a teleport into the real Hall makes the
client drop the connection, so spawn placement is client-side (the
`slash-prefix` `/hall` arm snaps to the Hall spawn). Block edits are
acknowledged and then reverted with `The real Hall is read-only.`. The Hub
portal previews OUR Hub (one bounded `realm_peek` page around the arrival
point) from any session and entering it joins OUR Hall exactly like `.hub`;
`/hub`, `.home` and `.go hall` keep their normal meaning.

The Hub is also served as a hidden dimension `{"kind":"dimension","key":"zhub"}`
(title `Hub`) sharing the SAME world record and storage key (`hall`) as the Hall
alias. The key is not `hub`: the 2103 client normalises a realm key of exactly
`hub` to `hall`. It is omitted from the realm directory and the
`.realm`/`.go`/`.random` resolvers but is joinable by name.
`/hub` (`.hub`) joins the Hub **Hall** read-only (`joined {"kind":"hall"}`,
`seed:null`, `editable:false`) with NO `teleported` after the join: the 2103
client closes the connection on an unsolicited bare-target teleport, so landing
is client-side (the `/hub` snap). The Hall type is deliberate - the client
renders its built-in Hall base under our overlay and never generates terrain
around the deck. `/edit` (`.edit`) is admin-only (`Hub editing is admin-only.`
otherwise) and joins the same Hall-kind realm with `editable:true`; block and
sign edits there are stored once and broadcast to every client in BOTH refs,
while a read-only Hub join acknowledges and reverts them with
`The Hub is read-only here; use /edit.`. The old `{"kind":"hall"}` alias is the
same read-only view. A portal join naming the dimension is read-only too; with
the experimental `PEBBLE_HUB_PORTAL_ENTRY_JOINS_HALL=1` it is answered with the
Hall-kind `joined` instead (unproven on a real client).
`/hubportal [x y z]` (`.hubportal`, admin debug) opens a stand portal in the
current realm whose lead is the `zhub` dimension with the Hall exit stand
(`{"exit":{"kind":"stand","stands":[[64,65,64]],"axis":1},"open_both":true,
"exit_open_both":false}`; default cell: 4 blocks ahead of the pose along its
yaw, snapped to the floor) and replies `Hub portal opened at x, y, z.`.
A `peek_realm` for `zhub` pages OUR merged map nearest-first with an opaque
`next` cursor; the page size is `PEBBLE_HUB_PEEK_PAGE` (default 64) and can be
changed at runtime through `GET`/`POST /v1/hub/peek_page` on the admin API.
`GET /v1/admin/list` and `POST /v1/admin/grant`/`revoke` manage in-memory
operator grants (lost on restart).

A server-pushed realm switch of the SAME realm kind (Home -> another player's
Home, e.g. `.go <player>`) does not make the 2103 client rebuild its world: it
keeps its generated terrain and applies the destination's snapshot on top
(live, 2026-12-22: a visitor stood inside solid blocks at the owner's water and
its client synced its own terrain into the owner's Home as `edit_blocks`). The
server therefore reconnects the client on such a switch - the same
`pending_realm` mechanism the Creative Home slot swap uses - so the client's
own `join` re-enters the world; the first pose in the visited Home is then moved next to the owner with a normal `teleported`. A pushed realm is not confirmed until the
client asks for it with a `join`; `.tp <player>` refuses while unconfirmed
(`Your client is still loading this world; ...`) and lands at the target's
pose, never beside it. `grave_owned` is sent once per change of the owned grave
set, not once per retried edit batch.

The client's Hall world is 128x128x127: Hall snapshot cells must stay within
x/z `0..127` and y `1..127`, sorted by x/y/z, and avoid block id 9 (bedrock)
and block ids >= 304, which reset the client connection. The server decodes
ordinary and extended snapshots, merges persisted edits, re-sorts them, and
pages at 1024 cells so each frame stays under the 16 KiB cap (larger pages
such as 1500/1700 cells make the client reset the connection). Prepared
snapshot pages are cached per realm revision, and the decoded Hall base is
cached once per server process, so only the first join after a restart/edit
pays snapshot build time. The realm entry (`REALMS[key]`) is likewise created
once per realm (`realm_entry`): it carries the revision read from
`edits.json`, so rebuilding it per access made every catalog walk re-read the
state files. A `join` for the realm the session is already in is a no-op (the
client repeats it after a transition; a second `joined` makes it reload the
world), and each real join logs `join <realm> for <name> in <ms> ms`.
The account's last realm is remembered in its player record (`last_realm`,
written on every realm join and on `leaving`/disconnect). `welcome.player.realm`
is always the Hall (the official server's 235/235 captured welcome frames,
reconnects included); the client picks its realm in its own `join`. After the
first join of a fresh sign-in the server pushes the player to the remembered
realm (the same push `/home` uses) unless that join already named it - an
in-world auto-reconnect joins the realm it stands in, so it is left there - and
that is how the next sign-in returns to where the player left. A realm that no
longer resolves (a dimension gone from the directory, a foreign Home without a
record) falls back to the Hub, and the Hub always restores read-only (never
`/edit`); the first login still starts in the Hub. `/rejoin` (`.rejoin`) replies `Rejoining <realm>`, clears the server-side
dead state and closes the connection (no kick frame) so the client reconnects
and re-joins its remembered realm - a fresh `joined` on the same connection did
not clear the 2103 death screen in game, and the death screen blocks chat;
`.msg <player> <text>` (aliases `.message`, `.tell`,
`.whisper`, `.w`, `.dm`) and `.r <text>` send private notice lines to exactly
the two involved sessions.
Day lock is on by default outside the Hall
(`PEBBLE_DAY_LOCK=0` disables it); the Hall has no automatic day-lock loop and
other realms only re-send the day clock every 120 s. `.time`/`.day`/`.night`
dot commands are available locally (explicit commands still work in the Hall). `PEBBLE_ADMIN_USERS` (default `test` in
`start_local.ps1`) controls the operator/admin flag; admin-only commands include
`/speed` and WorldEdit (`//pos1`, `//pos2`, `//set <block>`, `//replace <from> <to>`,
`//copy`, `//paste [-a] [-o]`, `//undo [count]`,
saved to the realm edits file and broadcast in batches; Hall selection is
clamped to x/z `0..127`, y `1..127`, rejects bedrock/ids >=304, and is capped
at 262144 blocks; numeric block arguments are block IDs, and each `//set`
records the previous state/material in memory for repeated undo). `//copy`
stores a per-player clipboard in `STATE/clipboard-<player id>.json`
(run-length encoded `(state, material)` runs anchored to the player's floored
feet position; the C# server keeps the same JSON in `dbo.kv_store` under
`worldedit:clipboard:<id>`). `//paste` is anchored to the current position
(`-o`: the original position), clips to the realm bounds, applies the Hall
block restrictions to every destination cell, skips air with `-a`, and pushes
the overwritten cells on the same undo stack. WorldEdit
`blocks_changed` frames use `by: ""` rather than the sender's id: the client
treats `by == own id` as an acknowledgement for a pending `edit_blocks` batch
and ignores it when the server initiated the edit.
Hall NPCs/items from the official server are
suppressed (`realm_props` entries are empty), but client-side `ambient_life`
critters and static Hall portals are controlled by the client (set
`ambient_life: false` in the save root's `settings.json` to hide critters).

## Teleport requests and the Magic Mirror

The stock 2026121602 client gates `/tpa` on an internal mirror-capability byte
(`client+0x8568` in 2026121602; it was `0x3bc0` in 2026121207) or inventory item 500
(Magic Mirror); `welcome.mirror` does not set that byte.
For existing saved progress, the server adds a Magic Mirror to an empty main
slot in the login progress pages by default (set `PEBBLE_GUEST_MIRROR=0` to
disable; first logins with empty progress are not injected). This lets a stock
client use `/tpa <online player>` against the emulator without the client-side
`tpa-unlocker` patch, at the cost of the mirror being visible in inventory and
possibly being written back by a later client save. `/tpaccept` has no mirror
gate.

The protocol, account and webhook tests generate small **synthetic** geometry
and use disposable directories and loopback ports; they do not require those
private geometry files. The optional real-capture test is skipped if its
private capture is absent.

```powershell
python -m unittest _re.test_server_protocol _re.test_accounts _re.test_friends _re.test_discord_webhook _re.test_local_auth
```

## Profile reset

The client's reset request is `{"type":"reset_profile","confirmation":"RESET"}`
(the whole message); the official server answers the bare
`{"type":"profile_reset"}` and then closes the connection. Our server does the
same: on a valid request it wipes that account's game profile - saved progress
(both the normal and Creative Home slots), player json (inventory slot, pending
realm, mode before creative), the Home seed, the Home realm's stored world
(edits, spawn, signs, chests, vehicles, ground items, graves/props/beds) and the
WorldEdit clipboard - and leaves the account itself (id, name, look, website
login), every dimension realm, the Creative Home realm definition and all other
players untouched. The `reconnect` token stays valid, so the client logs straight
back in.

The next login behaves like a brand-new account: `welcome` carries a freshly
generated Home seed, `get_progress` answers the empty sentinel
`{"type":"progress","index":0,"total":0,"data":""}`, and Home joins at revision 0.
The fresh Home uses the current default terrain (`33`) even when the old Home was
a legacy terrain-`8` world, because the reset creates it as a new world.

Anything other than the exact confirmation string `RESET` is logged and ignored:
the client enum has `profile_reset_rejected`, but its exact shape was never
captured, so the server never sends a guessed frame. The full flow with the
official capture reference is in `docs/protocol/PROTOCOL.md`.

Wire tests: `python -m unittest _re.test_reset_profile`.

## Book dimensions

A dimension opened from a signed book is named `book-` plus 16 hex digits,
and those digits ARE the u64 seed: every `DimensionInfo` for one carries the
same number in `key` and `seed`
(`{"key":"book-b3e62fe2ab994b32","title":"Mushroom kingdom","seed":12963101228020615986,"terrain":8}`).
The client save uses the same number with an `r-` prefix (`book.list[].key`,
`book.book_destinations`, `stand_portals[].book`), so `book-0123...` and
`r-0123...` are the same dimension.

The top 24 bits of a book seed are the constant tag `0xb3e62f`: the 2103
client only treats an id as a book dimension while `(id >> 40) == 0xb3e62f`
(four code checks: `0x14074e52b`, `0x14074fdeb`, `0x140f34f00`,
`0x141ac707c`, each `mov rax,[..+0x140]; shr rax,0x28; cmp eax,0xb3e62f`).
The client also MINTS seeds with that tag: `0x14116d7f0` is
`ProcessPrng(&r,8)` then `(r & 0xffffffffff) | 0xb3e62f0000000000` (the same
sequence inlined at `0x1402f6a4f` in the portal/dimension code, where a new
seed is retried until it is not already in the dimension registry). Only the
low 40 bits vary, so a seed is `0xb3e62f << 40 | low40` - the same shape the
Hub portal rotation already uses. Titles are not derived from the seed (one
title can appear under several keys), and the server is the only source of a
title.

A signed book is a `LostBook` record in the client save
(`book.lost.list[]`: `{id,title,author,pages,seal,dim,dim_name,ink,from,day,art,out}`)
and `book.book_destinations` maps the book's numeric `id` to the same `r-` key.
The `seal` is 16 bytes and the `dim` is always a dimension that is already in
`book.list` (checked on a real save: 535 dimensions, 246 books, every `dim`
present), so signing binds a book to an existing player dimension rather than
creating one; the `seal` does not hash the destination or the book text (no
md5/sha1/sha256/blake2 relation across 94 captured books).

The server owns the dimension directory: `dimension_directory`/`realms` list
every dimension, `lookup_dimensions {request,names}` is answered with
`dimension_entries {request,dimensions}`, a newly created dimension is
broadcast as `dimension_added {dimension}`, and
`about_dimension {key,traits}` is answered with
`dimension_about {key,about,by}` (`by` names the book's author). Entering one
is a plain `join {realm:{kind:dimension,key:...}}` answered by
`joined {realm,seed,terrain,revision,editable}`; previewing uses
`peek_realm`/`realm_peek` and `watch_realms`.

Books travel as `shared_book {book:{seal,destination,author,pages},reference}`
(`destination` is the dimension `DimensionInfo`; `reference` is a 16-byte
array the builds from 2001 require); the client pulls them with
`get_shared_books` and asks for a carried book by seed with
`tower_book {seed}`. In the official captures each `get_shared_books` is
answered with exactly ONE `shared_book` (a different book every 8 s, the
client's poll interval), so both servers answer the poll from the book
registry round-robin. **Shared books are off by default**: the C# profile
switch `sharedBooks` and the Python env `PEBBLE_SHARED_BOOKS=1` must enable
them. (They were turned off on 2026-12-23 because a `shared_book` dropped the
2103 client. The real cause, found 2026-12-25, was a missing field: from build
2001 the client's decoder requires `reference` next to `book` and closes the
connection otherwise. Both servers send it now; the poll stays off because
builds before 2001 were not checked. See `docs/protocol/PROTOCOL.md`.)
With it off, `get_shared_books` is not answered. With it on, an entry is served
only when its key is a tagged, seed-consistent book key with a known terrain
version, and its destination is announced with `dimension_added` before the
first `shared_book`. `Throw a signed book into a portal` is the Dimensions
tab's empty text: the signed book is the written book (item 322) that already
carries a destination, and a saved portal record has `book` and `dest` fields
for it. The throw itself is `portal_ground_item` (client message; fields
documented for 1602 as `realm,id,maker,portal,reverse`), which the servers
log and do not act on; the owner's client binds its portal locally and
re-announces it with `portal_lead`, which the server stores, relays to the
realm and now also registers as a book dimension.

The client's `book.list[]` dimensions carry the full generator recipe
(`kind`, `seed`, `recipe.terrain`, ...), so the dimension (and its seed) is
created client-side; the server learns it from the save and from portal leads.

## Existing legacy worlds

Older versions used a shared player ID and home seed. Those values are private
and no longer belong in the source. An existing installation can place them in
the gitignored `_re/private-legacy.json`, or point `PEBBLE_LEGACY_CONFIG` at a
private JSON file. Example values below are synthetic, **not** a replacement
for an existing installation's values:

```json
{"player_id":"00000000000000000000000000000002","home_seed":42}
```

The ID must be 32 lowercase hexadecimal characters and the seed an unsigned
64-bit integer. If an older profile has no saved home seed and no legacy seed
is configured, the server refuses that login instead of silently assigning a
different world. Fresh profiles get separate persisted seeds. Do not change an
existing world's ID or seed merely to match this example.

Each Home also records its terrain version next to the seed. Homes created
before that field existed keep terrain `8`; new Homes and new dimensions use
`33`, the version the official server sends for every world in the Dec-18/20
captures. A stored terrain is never rewritten just because the default moved
on, so a client never regenerates an existing world.

## Build 2026121602 review

Static review plus live local-server smoke tests of the installed 2026121602
client (`Pebble.exe`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`) keep the
following server-side mechanisms:

- **Custom server greeting:** enabled by default (`PEBBLE_SERVER_GREETING=0`
  disables). On a player's first realm join the server queues `Enjoy your time
  here :)` as a native `styled_chat` with `style: "pebble"`, empty `text` and
  the greeting as `from.name`, so the client draws its real per-character
  gradient across the whole line (the `styled-chat-format` mod renders an
  empty-text pebble entry as a clean gradient line without the channel icon or
  `>>`). `PEBBLE_GREETING_STYLE` / `greetingStyle` selects the palette:
  `plain`, `gold`, `pebble`, `blue_cyan`, `sunset`, `emerald` or `red_gold`.
  The default is `blue_cyan` (the blue→cyan ramp the user asked for) in both
  the C# profiles (`profiles/dev.json`, `profiles/prod.json`) and the Python
  parity server. The extra gradient palettes use the native `"pebble"` wire
  style with a `"\ue000<id>"` sentinel on `from.name`; the 0.3.0
  `styled-chat-format` mod selects palette 3 blue→cyan, 4 sunset, 5 emerald or
  6 red→gold and renders it through the client's real gradient path (no `§`
  approximation). The greeting is sent at most once per account per 30 minutes
  (`greetingRepeatSeconds` / `PEBBLE_GREETING_REPEAT_SECONDS`, default 1800):
  a reconnect inside that window gets none, an account offline for longer is
  greeted again. First-time players also receive `Welcome to our server!` through the
  znw `chat_notice` marker (`\x01\x02` + color code, default `1`
  darkblue; override with `PEBBLE_GREETING_COLOR`). New-player detection checks
  for existing player, progress or home-edit files before the welcome writes
  one. The notices wait in the per-client notice window until the first pose +
  `PEBBLE_JOIN_NOTICE_DELAY`.
- **Join/leave notices:** `[+] Name joined the server` / `[-] Name left the
  server` with darkgray brackets, a lime `+` or red `-`, a white name and
  lightgray action text (`§8[§a+§8] §fName §7joined the server`, etc.). The
  marker carrier still starts with `\x01\x02` + `PEBBLE_JOIN_NOTICE_COLOR` so
  the znw `chat_notice` mod prints it through the chat printer; the embedded color
    codes set the visible colors. `styled` and `error` carrier shapes carry the
  same colored text.
- **y=0 overlay cells are never applied or served:** the 1602 client drops the
  connection right after the first snapshot page when a non-Hall overlay
  contains a y=0 cell (live: a Home air edit at [243, 0, 160]). `edit_blocks`
  silently drops y=0 cells for every realm and logs
  `dropped N y=0 cell(s)`; Home/dimension snapshots skip stored y=0 rows, so old
  data is harmless without migrating it. Bedrock/ids >=304 restrictions remain
  Hall-only.

- **Command replies:** every private-server command reply (`.hub`, `.home`,
  `.go`, `.where`, `.realm`, `.seed`, `.pos`, `/tp`, `/up`, `/down`, `/time`, WorldEdit, `/killall`,
  `.tpa`, ...) is a head-less local command line: an `error` message carrying
  `\x01\x02` + a color code + the text, printed by the znw `chat_notice` mod
  through the chat printer exactly like native command output (native `/tp`,
  `/gamemode` and `/time` print light gray `§7`; usage errors are red `§c`).
  There is no `CHEATS` name and no head. `PEBBLE_COMMAND_NOTICE` selects
  `local` (default), `cheats` (legacy pebble `CHEATS` line), `styled`
  (senderless `styled_chat`) or `error` (plain error line);
  `PEBBLE_COMMAND_NOTICE_COLOR` sets the local color code (default `7`). The
  C# server mirrors this with the profile keys `commandNotice` /
  `commandNoticeColor`. `.hub` replies `Joining the Hub`. The `CHEATS` line
  remains only on the official-server proxy. Without the clientside mod the
  marker line shows as a red error line (same fallback as the join notices).

- `pong_nonce`: **keep**. A live 2026121602 client sent 89 distinct v3 `PB...`
  record requests; odd `PB...` ping nonces must still get `nonce + 1` so the
  client applies the v4 record. The four echo-only tags (`PBHEAR\0\x01`,
  `PBPCLK\0\x01`, `PBTEST\0\x03`, `PBMUSE\0\x01`) are echoed unchanged,
  except that with `PEBBLE_MOD_TEST_REALM=1` the sign-in probe `PBTEST\0\x03`
  is answered `nonce + 1` (`PBTEST\0\x04`, the client's `/test` owner signal;
  mirrors C# `PongNonce`, not yet proven live).
  Without the +1 replies the ground ledger (`PBGRND`), `pose_motion`
  (`PBMOTN`), mob frames (`PBMOBS`), channel chat (`PBCHST`) and mirror
  capability (`PBFRTV`, writes `client+0x8568`) stay disabled.
- **Pickup sync fixes: keep enabled by default.** The 1602 network sync code is
  still flaky, so retain our server-side pickup improvements: the +1 `PBGRND`
  reply that enables the v4 ground ledger, and `take_ground_item` partial-take,
  idempotent request-cache and `ground_news`/`ground_taken` handling. Keep
  `PEBBLE_SYNC_PICKUP=1` (the default); `=0` is only for isolation testing.
- `PEBBLE_SYNC_SIM`: **keep**. The 2026121602 client still speaks
  `mob_frame`, `mob_roles`, `living_mobs`, `clock` and `shots`; this is a
  multi-client emulation feature, not a client workaround. In the Hub there is
  no client mob authority any more: `mob_roles` names no player (empty
  `authority`, all peers listed), the server runs the Hub clock
  (`Features/HubClock.cs`; `lead:false` to every client, `snap:true` on join),
  a Hub client's `clock`/`mob_frame` is not relayed, and the `0x11` potling
  cycle is broadcast to every ready Hub client (idempotent cycle,
  deterministic ids). `mob_hit` still relays to the other Hub clients (except
  hits on invulnerable potling ids) and the `0x12` kill marker goes to all.
  Other realms keep the authority relay.
- `SUMMON_SYNC_NONCE`: **keep the server-side nonce**. The 1602
  `summon-1602` clientside mod handles `/summon <mob>` / `.s <mob>` for the
  27 known 1602 mob kinds `0..26`, spawns locally through `0x140CD6670` and
   sends this ping so the server promotes the sender to realm mob authority
   (OUR Hub keeps its current authority: Hub mobs are client-owned).
   `.s item ...` still reaches the proxy's summon-item mirror.
- **Hall snowman and other Hub markers:** server-owned clientside mods in
  `znw_pb-server/mods` (marker bytes `0x01 0x10..0x1F`). The snowman marker is
  the C# server's; the Python parity server broadcasts the `0x11` potling cycle
  to every ready Hub client when `PEBBLE_HUB_POTLINGS=1` (default off). See
  `znw_pb-server/mods/README.md`.
- Pose/`poses_moving` relay: **keep**. Both `pose` and `pose_motion` still
  exist in 1602 and head pitch travels in `motion`. With the server's +1
  `PBMOTN` reply the clientside `pose-motion` NOP mod is **redundant**.
  The relay is throttled (`PEBBLE_POSE_MOVING_HZ` default 5,
  `PEBBLE_POSE_IDLE_HZ` default 1; 0 = unthrottled, 20 = old cadence): the
  latest pose is batched, never reordered, and joins/teleports/rest poses go
  out immediately.
- Chat channels: **keep the server-side +1 `PBCHST` reply**. It sets the
  1602 channel-chat latch (`client+0xB982`), so the clientside `chat-channels`
  NOP mod is **redundant** with this server; the untagged `chat` fallback is
  still accepted as realm World chat by default (`PEBBLE_UNTAGGED_CHAT`).
- Magic Mirror capability: **keep the +1 `PBFRTV` reply**. It writes
  `client+0x8568`, so `/tpa`, `/visit` and the friends-panel mirror gates pass
  without `tpa-unlocker` on 1602; `/home` still checks the Hall/realm value
  `client+0x8570` or item 500, which the guest-mirror progress injection covers
  for saved profiles. The clientside `tpa-unlocker` mod is therefore mostly
  redundant for 1602 but remains a safe fallback.
- Ground-item ledger: **keep**. Of the 1602 ground variants, `take_ground_items`
  is implemented and `portal_ground_item`/`throw_ground_coins` are still logged
  and ignored pending their semantics (see Known limitations). Placed portals
  themselves are handled through `portal_opened`/`portal_lead`/`portal_closed`,
  not through `portal_ground_item`. The pickup sync fixes stay enabled by
  default as permanent improvements because the game's network sync is still
  flaky.
- **`/killall` / `.killall`**: kills all mobs in the current world. The server
  clears the realm's tracked living-mob state and broadcasts the
  `\x01\x04killall` error marker to every joined client in that realm; the
  `chat_notice` (znw extra mod) clears the client's local mob Vec length
  (`client+0x420`), and the authority's next `mob_frame` is empty, syncing the
  other clients. It prints `Killed all mobs.` to the requester.
- **Signs, chests and vehicles are persisted per realm.** The Python parity
  server stores signs in `STATE/<realm>/signs.json` and vehicles in
  `STATE/<realm>/vehicles.json` (alongside the existing `chests.json`), with
  `get_signs`/`edit_sign` supporting create/update/delete, `expected` revision
  checks, `sign_changed` broadcasts and `sign_rejected` replies. The C# server
  stores the same state in `dbo.world_signs`/`dbo.world_vehicles` and
  `dbo.world_chests`. Live 1602 verification in Home confirmed the client
  sends `edit_sign` on sign placement and Done and renders
  `signs`/`sign_changed` including `sign:null` deletion. Because the 1602
  client does not request `get_signs` in the Hall, both servers proactively
  push the current `signs` snapshot on Hall join and again after
  `get_chests`, so existing Hall signs populate. OUR Hub is a normal editable
  Hall: an `edit_sign` there is accepted, stored under the `hall` key,
  broadcast to Hub peers as `sign_changed` and replayed (with the stored
  revision) in the next join push, and it survives a server restart. The real
  Hall (`hall:real-hall`) stays read-only: `edit_sign` answers
  `The real Hall is read-only.` plus `sign_rejected` with `reason:"invalid"`
  and stores nothing. The 1602 client applies pushed Hall signs (a pushed
  entry's text was found in a joining client's heap); the client's sign
  editor has no realm-kind gate, so placing in OUR Hub is expected to work,
  but the actual in-game placing is still for the user to confirm. Chest
  request IDs are parsed as unsigned
  32-bit values (C# `ulong`) for `open_chest`, `chest_part`, `close_chest`,
  `open_live_chest` and ground-item claims, so IDs above `int.MaxValue` no
  longer lose their `chest_opened`/`ground_taken` replies. Live chest loot
  follows the official client-side flow: an unknown chest answers
  `items:null`, the client rolls the loot and uploads it with `seed_chest`,
  and the server stores it verbatim and broadcasts `chests_changed` (see
  [`CHESTS.md`](CHESTS.md)). The C# vehicle
  store saves on a background worker with latest-snapshot-wins (tests call
  `FlushVehicleSaves()` before reading SQL) so minecart move/break handling
  does not wait for a SQL round-trip.
- **Placed portals are persisted per realm.** `portal_opened`, `portal_lead`
  and `portal_closed` used to be logged only, so a placed portal survived only
  in the placing client's progress save; when the last upload predated the
  placement, a relog made it vanish. Both servers now keep the announced
  portals per realm (`STATE/<realm>/portals.json` in Python,
  `dbo.world_portals` in C#), relay opens/leads/closes to the other players in
  the realm (never to the sender) and, on a realm entry, replay **other
  players'** portals with the official shape: `portal_opened` with `player` and
  `fresh:false`, then `portal_lead`. The owner's own portals are not replayed
  (the official server does not either - the client has them in its save and
  re-announces them; echoing them made the client close some of them), and a
  redundant `join` for the realm the client is already in does not replay
  again. Entries are keyed by `(owner, id)`, so a visitor's `portal_closed`
  cannot remove the owner's portal, and a close for a portal the client has
  not claimed in this session is ignored. `portal_stroke` (drawing) is still
  only logged. See docs/protocol/PROTOCOL.md and docs/src/world/WORLD.md.
- **Chest locks and explosion protection:** `.lock` (the wire form of `/lock`)
  stores the locking player on the chest and refuses other players' open,
  edit and break requests; chests also survive explosion-style bulk edits.
  See [`CHESTS.md`](CHESTS.md) for the semantics, persistence and the
  TNT/dimension analysis.
- **Rails, minecarts and shell boats:** live 1602 testing confirmed rail
  placement uses `edit_blocks` (block id 45) and minecarts use `place_vehicle`
  with `state.kind:0`, `stack:{id:315}` and `cell`, followed by `ride_vehicle`
  and `move_vehicle` updates while riding. Shell Boats (items `558` Red Shell
  / `559` Green Shell, UI action `Launch Boat`) use the same flow with
  `state.kind:1`, `stack:{id:558}` and `p`/`yaw` (no `cell`), and also persist
  across rejoin/restart and sync to other clients. Both the C# and Python
  servers persist rails in the block edit overlay and vehicles in the
  per-realm vehicle table. Disconnecting or changing realms clears the
  player's `rider` field on any vehicle and broadcasts `vehicle_news`.
  Dismounting used to stop a moving cart dead: the private servers answered
  `ride_vehicle on:false` with a `vehicle_ride` reply and a bare
  `vehicle_news`, while the official server sends no reply on a successful
  dismount, marks the parked vehicle `held:true` in `vehicle_news`, and then
  sends `vehicle_moved` with `state:null` to release network authority. The
  client needs that handshake to keep simulating the riderless cart's
  momentum. Both servers now mirror the official sequence, and riderless
  carts keep relaying `move_vehicle` updates.

## Build 2026122001

The 2001 client (`Pebble.exe` 54,460,928 bytes, SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) is served by
both servers next to 1602; every 1602 message keeps its meaning. Wire details
are in [`docs/protocol/PROTOCOL.md`](../protocol/PROTOCOL.md) "Build 2001".

- **Pre-login `ping`:** 2001 pings before `hello`. Both servers answer `pong`
  and keep the connection open (no "Log in first."), so sign-in is not delayed
  by minutes of retries.
- **Build number:** `hello.build = 2026122001` is accepted and recorded per
  session; there is no build gate.
- **New client frames:** the full 2001 vocabulary is in `NEW_2001_MESSAGES`
  (`_re/server.py`) and the C# `GameServer.Handle.cs`. Each frame logs
  `2001 <notify|request|persisted>: <tag> <json>` - never `(unhandled ...)`.
  `get_homes` is answered with `{"type":"homes","list":[]}`; the other new
  tags are requests whose exact 2001 reply shape is not established yet, so
  they are not answered with a guessed frame (an unanswered request is
  retried; a malformed reply can be fatal).
- **World version:** 2001 is the current build, so a 2001 setup sets the new
  world version to 39: `PEBBLE_WORLD_VERSION=39` (Python) or
  `"worldVersion": 39` (C# profile - both `profiles/dev.json` and
  `profiles/prod.json` carry it). Without it new worlds default to 33; a known
  1602 session is always told at most 33. Existing worlds keep their stored
  version.
- **Login stub (`_re/local_auth.py`):** besides `/api/online` and
  `/api/game-login` it now absorbs `/api/device/start` (DeviceStart:
  `deviceCode userCode expiresIn interval`), `/api/device/poll`,
  `/api/device/download`, `/api/startup/v1`, `/api/game-start`,
  `/api/game-crash` and `/api/game-report` locally. Nothing is forwarded to
  the official website - a custom server has no upstream, and the official
  service must never be contacted by our tooling.
- **Caught telemetry:** the four telemetry routes (startup diagnostics,
  game-start, crash, report) are persisted in sqlite (`telemetry` table:
  route, account, install id, build, platform, payload, received UTC) in
  `$ZNW_TELEMETRY_DB`, else `$PEBBLE_ACCOUNT_DB`, else
  `<telemetry dir>/telemetry.sqlite3` (`--telemetry-dir` / `--telemetry-db`);
  a JSONL mirror is still written to `runtime/logs/telemetry-YYYYMMDD.log`.
  `GET /v1/telemetry?limit=N&since=<iso>&route=/api/...` returns the recent
  entries (newest first) with `count` and `total`. Credentials are masked
  (`<redacted>`: password, ticket, token, reconnect, deviceCode, userCode,
  authorization, cookie, session, secret) at any depth; sign-in bodies are
  never recorded. `/api/latest` answers `{"platforms": {}}` = nothing newer,
  so the client never tries to download.
- **Default account:** 2001 has no title/"Play as" flow. On a fresh saves root
  it silently signs in with its built-in default account name `test` and joins
  a realm; the sign-in form appears only when an invalid remembered account is
  seeded. Our test accounts therefore need the remembered-account seeding, and
  the client writes `multiplayer/account-<hash>.json {"name","token"}` itself.
- **Tooling notes:** 2001 opens chat with **T** (Enter opens the Game Menu),
  and `startup.txt` no longer ends with `first frame shown`, so tooling that
  waits for that line must use another signal.
- **Saves:** `Snapshot` 24 (`home_seed`), `PlayerSave` 43, `Book` 21
  (`dungeon_maps` in, `visited` out), settings +4 keys. Progress pages are
  stored opaquely, so both builds round-trip (`_re/test_build_2001.py`).

Still open (see Known limitations): the exact reply shapes of the new
requests, the `request` echo question, and the 2001 block-edit
acknowledgement/conflict behaviour.

## Server listing (pre-login)

The title-screen `Servers` entry is fed entirely by the client and its install,
not by this server:

- name, address and website come from `assets/shared-server.json` (or
  `PEBBLE_SERVER_NAME` / `PEBBLE_SERVER` / `PEBBLE_WEB_URL`);
- the picture is the shipped local texture `assets/textures/ui/server_pebble.png`
  - an operator rebrands the entry by replacing that file; it is never
  downloaded (the client has no HTTP route for images);
- the ping (`N ms`, `-- ms` before the first answer) is the client's own round
  trip over the pre-login probe. The server only has to answer it: a
  short-lived connection carrying `{"type":"ping","nonce":5783276492835541761}`
  (`PBSTATS\x01`) must get `{"type":"pong","nonce":5783276492835541762}` and
  must not be answered with `Log in first.` or closed;
- there is no server-supplied MOTD or player count before login: the only
  pre-login frame in either direction is `ping`/`pong`, and `Pong` has one
  field. The `Online ({arg1})` label is fed by client state.

## Known limitations

- Private `/test` realm switching is **not implemented**. The local server
  rejects `switch_test_realm` instead of acknowledging or saving its supplied
  snapshot, and it does not grant the client owner flag. It sends one rejection
  for a sequential page batch; malformed or reordered batches are not a supported
  transaction protocol. The rejection behavior has wire tests, but has not been
  verified with a real client.
- Untagged chat does not reveal the selected audience. The server accepts it as
  current-realm World chat by default; `PEBBLE_UNTAGGED_CHAT=global` is a test
  override that can expose private intent, and `=error` restores rejection.
  Friends and world chat need multi-client verification.
- Ground-item drop/pickup **is implemented**: the server keeps a per-realm
  `GROUND_ITEMS` ledger, persisted under `STATE`, for `get_ground_items`,
  `drop_ground_item`, `throw_ground_item`, `mine_ground_item`,
  `settle_ground_item`, `release_ground_items`, `take_ground_item` and the
  1602 `take_ground_items` claims list (`[[request, id, n], ...]`, processed
  claim-by-claim with partial takes, retry cache, `ground_news` and
  `ground_taken` replies). `portal_ground_item` and `throw_ground_coins` are
  still logged/ignored pending verified semantics. Ground drops expire after
  300 s (`PEBBLE_GROUND_TTL`); items loaded without an `at` timestamp are
  treated as stale and pruned on the next snapshot/pose.
- Current movement, teleports, notices, appearance and simulation behavior are
  partial; the real client may enforce its own checks. See the protocol notes.
- New 1602 client message variants are mostly unhandled: `magic_lock`,
  `couple_carts`, `teleport_arrived`, `friend_decline`, `realm_fire`,
  `teleport_ready`, `take_shelf_item`, `reclaim_gear`, `share_protection`,
  `lay_track`, `get_protection`, `view_player`, `recall_item`,
  `place_gold_bag`, `wearing_gear`, `drive_cart`, `cage_exit`, `lay_field`
  and `balloon_intent` have no handler yet; `creative_stack`,
  `portal_ground_item` and `throw_ground_coins` are logged and ignored,
  while `take_ground_items` implements the claim flow and `mirror_glow`
  (`charge:255`) joins the player's own Home. The Hall home portal is entered
  server-side only when the player's feet are inside the portal volume: the
  stand block at `(64,65,64)`, i.e. `x` 64..65, `y` 65..66 and `z` 64..65
    (min inclusive, max exclusive). Looking at the portal (the client peeks Home
  from anywhere it is visible) only returns the normal `realm_peek` preview and
  never sends `home_portal_opened` or joins Home; adjacent and diagonal blocks
  do not trigger either. A repeated peek that carries the client's
  `cached` `[seed, revision]` is answered with one terminal page
  (`unchanged:true`, no edits, `next:null`) instead of restarting the whole
  page sequence, so the preview settles instead of re-downloading every edit
  while the portal stays in view; an unservable peek answers `realm_peek`
  with `page:null`, never a plain `error` frame. On entry the server sends `home_portal_opened` and
  then joins Home (the same transition as `mirror_glow` 255 or `/home`). The
  volume is configurable with `PEBBLE_HOME_PORTAL_MIN`/`PEBBLE_HOME_PORTAL_MAX`
  as `x,y,z` (defaults `64,65,64`/`65,66,65`); the C# server exposes the same
  as `hub.homePortal.min/max` in the profile. Returning to the Hall through
  the portal exit does not bounce back into Home until the player leaves the
  volume once. See docs/protocol/PROTOCOL.md's 1602 enum rescan.
- `watch_realms` streams `watched_poses` for the watched realms until an empty
  list unsubscribes; `take_player_head` is answered with
  `player_head_edit_rejected` because no player heads are stored locally; and
  `mirror_glow` still triggers the Home teleport at charge 255 while now also
  relaying the charge to realm peers. See docs/protocol/PROTOCOL.md.
- Both local servers persist realm props and placed player heads per realm
  (`dbo.world_props` / `dbo.world_player_heads` in the C# server,
  `STATE/<realm>/props.json` / `heads.json` in the Python one):
  `edit_realm_prop` is stored and echoed/relayed as `realm_prop_changed`,
  `place_player_head` is answered (captured Hall/Home rejections, otherwise
  stored and relayed as `placed_player_head`), `take_player_head` removes a
  stored head, and `get_realm_props` / `get_player_heads` list them.
  `milestone`, `milestone_detail` and `vitals` are logged as ignored
  notifications because the official captures show no reply.
- The optional Discord bridge forwards only explicit global chat and is disabled
  without private configuration; see [`DISCORD.md`](DISCORD.md). The optional
  control API is described in [`LOCAL_API.md`](LOCAL_API.md).
