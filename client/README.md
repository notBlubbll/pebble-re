# Pebble minimal GUI test client (`client/`)

A small, dependency-free test client for the **Pebble** wire protocol. Protocol
work was verified against build `2026121207`; the installed game build is now
`2026121602`, while the client still pins `BUILD = 2026121207` (protocol
version 4) in `client/protocol.py`. It is inspired by [`hayattgd/pebble_client`](https://github.com/hayattgd/pebble_client):
the same capture-verified wire protocol, edit-overlay model, approximate terrain
generator and local block palette bridge, reimplemented in Python with Tkinter so
it launches with nothing but the standard library.

The window is split like an in-game debug client:

- **Left** — a console panel: connection fields, server mode selector, status bar,
  action toggles and a scrollable command log with command input/history.
- **Right** — the in-game window: a real-time software-projected voxel view with
  editable terrain, server edits, other players, chat/HUD, held item and a
  crosshair. Drag in the window to look around; WASD moves.

Field offsets used by the clientside mods moved in 1602 (for example fly
toggle `client+0x1460B`, fly capability `client+0x14DF5`, connection state
`client+0x8328`, pose latch `client+0xB94A`), and the 1602 pose-motion packer is
`0x1403B74D0`. The `motion` bit layout and `MOTION2_*` flags below were
reversed on 1207 and have not been re-verified against 1602.

Everything under `client/` is the client itself. Tests live in
[`_re/test_gui_client.py`](../_re/test_gui_client.py).

---

## Running

From the repository root:

```powershell
# offline window (Connect is offline until you click Connect)
python -m client

# Official server (TLS) with username/password fresh login.  The password is
# exchanged at https://pebbleworlds.com/api/game-login for a pb_ invite ticket;
# `name:password` in the name field works too (`--name 'YOUR_NAME:YOUR_PASSWORD'`).
python -m client --server tls://pebbleworlds.com:28443 --name YOUR_NAME \
  --password 'YOUR_PASSWORD' --connect

# Official server resume with a reconnect token (PEBBLE_RECONNECT /
# ./reconnect_token or the masked reconnect field).
python -m client --server tls://pebbleworlds.com:28443 --name YOUR_NAME --token <64hex> --connect

# Pebble Custom (local emulator: start _re/server.py on its port first; default
# PEBBLE_PORT=28444 when launched through _re/start_local.ps1 or set PEBBLE_PORT).
python -m client --server 127.0.0.1:28444 --name OfflineTest --token 000... --connect

# Local TLS-proxy path (pebble-re/_re/proxy.py in front of the official server).
python -m client --server 127.0.0.1:28443 --name YOUR_NAME --token <64-hex> --connect
```

Options:

| option | meaning |
|---|---|
| `--server ADDR` | `host:port`, `tls://host:port` (TLS), `tcp://host:port`, or a bare host (plain TCP, default port 28443). Default `tls://pebbleworlds.com:28443`; can also come from `PEBBLE_GUI_SERVER`. |
| `--name NAME` | account/guest name used in `hello` and default world chat; also accepts `name:password` (default `qwen`; `PEBBLE_GUI_NAME`). |
| `--password PW` | website password for a fresh `/api/game-login` ticket (also `PEBBLE_GUI_PASSWORD` / GUI password field). A fresh password or invite login always sends `reconnect: null`, clearing any stale reconnect token. |
| `--token HEX64` | reconnect token (masked in the GUI). If omitted, reads `PEBBLE_RECONNECT` / `PEBBLE_GUI_TOKEN`, then `./reconnect_token` or `../reconnect_token`. A non-64-hex value in this field (for example a password) is treated as a fresh-login password when no password/invite is set. |
| `--invite TICKET` | optional website invite (`pb_` + 64 hex) for a fresh login instead of a reconnect token. |
| `--web-url URL` | website login base URL (default `PEBBLE_WEB_URL` or `https://pebbleworlds.com`). |
| `--world-size N` | horizontal wire wrap size used for poses/edits (default 384; `PEBBLE_GUI_WORLD_SIZE`). |
| `--connect` | connect immediately instead of waiting for the **Connect** button. |

Inside the window the **mode** dropdown selects where to connect:

1. **Pebble Official Profile** — the real official server,
   `tls://pebbleworlds.com:28443` (default).
2. **Pebble Proxy** — plain TCP to our proxy `_re/proxy.py` at
   `127.0.0.1:28443` (which forwards to the official TLS server and adds its
   client-side commands).
3. **Pebble Custom** — the custom server preset: plain TCP to the experimental
   `_re/server.py` custom server at `127.0.0.1:28444` (set `PEBBLE_PORT` on the
   server side; edit the server field to use another custom address/port).
4. **Custom Address** — keep the editable server field and type any
   `host:port` / scheme.

Choosing a preset fills the server field; editing the field away from a preset
switches the dropdown to Custom Address automatically. The name / world /
reconnect / invite fields are all editable before pressing **Connect**.

> The reconnect token is never printed to the console or written to logs. Some
> official sessions rotate the token in `welcome.reconnect`; when that happens the
> masked reconnect field is updated in memory and the console logs a one-line
> notice. Copy the new token if you need to persist it across restarts.

---

## What the client implements

### Transport and handshake (`client/net.py`)

- TCP + optional TLS (`ssl.create_default_context()` + hostname verification for
  `tls://` addresses); plain TCP for local emulator/proxy/custom addresses.
- 4-byte big-endian length-prefixed UTF-8 JSON frames, `0x4000` frame cap and
  standard JSON framing errors (`client/protocol.py`).
- `hello` (`version: 4`, `build: 2026121207` - the pinned constant, see above -
  name, `invite` or `reconnect`) ->
  `welcome`; lobby requests `list_realms`, `get_progress`, `get_paintings`,
  `client_info`; default `join` of the player's home realm; `ping`/`pong` keepalive
  every 5 s; graceful `leaving` on disconnect.
- Background reader thread pushes events through a thread-safe queue; socket
  timeouts (including Windows SSL `WSAEWOULDBLOCK` 10035) are retried instead of
  disconnecting. A second `join` switches realms (`home`, `hall`, `dimension`,
  another owner's home, or a cached dimension) and requests a fresh snapshot.
- Packets may arrive interleaved or before/after the snapshot; all handlers are
  order-independent (a progress sentinel can arrive before `block_snapshot_cells`,
  for example).

### Protocol coverage (`client/protocol.py`)

- **Realm/bounds**: `RealmBounds` wraps x/z horizontally, clamps pose y to
  `0..=max_y` (default 128) and unwraps inbound edit positions around the origin.
- **Snapshots (`cells`)**:
  - ordinary 7-byte little-endian records `<HHBH>`: `x`, `z`, `y`, `state`;
  - **extended Hall cells**: when bit 7 (`0x80`) of the `y` byte is set, clear it
    to get the real `y`, read `state`, then read a 2-byte little-endian extension
    after `state` (observed `0xffde` / `0xffdf`). Both forms are decoded and
    re-encoded; truncated payloads raise a clear `CellsError` instead of silently
    misaligning records.
- **Edits**: `edit_blocks` upload, `blocks_changed` apply, `blocks_rejected`
  logged.
- **Progress**: `get_progress` pages, concatenated base64 gzip chunks in index
  order, decoded as JSON; `save_progress` re-encodes the loaded profile into
  page-sized gzip chunks (~7.5 KB raw per page) and reports `progress_saved` /
  rejected frames.
- **Appearance**: packed `look` u32 (12 fields, LSB-first per `docs/src/models/CHARACTER.md`),
  `outfit`/`outfits`, `wearing`/capes, `name_styles`, local arm/held display.
- **Social/presence**: `roster`, `friends`/`friends_page`, `poses`,
  `poses_moving` (parallel `motions`), `join_leave`, `death_notice`,
  `styled_chat` / `supporter_chat` (world/global/friends channel labels),
  `channel_chat` send.
- **Realms**: `realms`, `dimension_directory`, `dimension_entries`, `joined`,
  `operator`, `game_mode`, `clock`, `vitals`, `progress_saved`,
  `progress_rejected`, `error`, `update_required`, `pong`.
- **Pose motion**: `pose_motion` carries the u64 `motion` as reversed from
  build `2026121207` (14-byte Motion layout; historical 1207 addresses:
  encoder `0x1402f33f0`, serializer `0x141124500`, deserializer `0x141124620`).
  On `2026121602` the pose builder is `0x1403B7830` and the motion packer
  `0x1403B74D0` (latch `client+0xB94A`), but the bit layout below has not been
  re-verified for 1602:
  - bits 0-7: action/swing counter (`world+0x61e8`, increments on swing/edit);
  - bits 8-15: primary flags (sneaking, sprinting, moving, blocking, using
    item, swinging, holding item right, lantern/left);
  - bits 16-23: signed head pitch in degrees (`round(clamp(pitch, -90..90))`);
  - bits 24-35: low nibbles of the held-item descriptor bytes;
  - bits 36-39: hurt/event counter low nibble;
  - bit 40: dead flag; bit 41: activity flag;
  - bits 42-47: secondary flags (`!on_ground`, `pebble_flying`, swimming,
    low 3 bits of the item-use stage);
  - bits 48-63: `(world_time_ms % 65535) + 1`.
  There is no dedicated ride/sit/crawl bit in this u64: like the real client,
  minecart riding sends the cart's position/yaw with an ordinary motion while
  `ride_vehicle`/`vehicle_moved` carry the vehicle relation. `.motion <u64>`
  overrides the packed value for experiments; the official server relays it
  verbatim. Remote motion is decoded back into action state for rendering.

### Terrain, palette and rendering (`client/terrain.py`, `client/app.py`)

- Deterministic approximate terrain from `(seed, terrain)` — the server only sends
  the sparse edit overlay, so the base world is regenerated locally. It includes
  the reference client's noise hills/ridges, sea level, caves, ores, sand, snow,
  surface plants and block palette/state bridge (`from_pebble_state` maps captured
  wire states, unknown ids stay visible as stone).
- **Hall geometry compatibility**: `joined` for the Hall has `seed: null` and no
  terrain field. The client switches to Hall mode, loads the Hall snapshot
  (including extended cells), and places a flat local base floor slab at `y = 64`
  with the official Hall spawn at `(50.5, 65.0, 64.5)` (`hall_column` in
  `client/terrain.py`). The decoded Hall cells (observed official bounds
  `x 16..93`, `y 64..77`, `z 39..90`) are layered on top and are walkable; air
  cells cut openings in the floor/structure. This is a neutral local fallback
  for the game's unextracted Hall template, not a copy of official assets.
- Software 3D projection on a Tk canvas: sky gradient/underwater tint, depth-sorted
  top and side terrain faces, block shading, remote player avatars and name tags,
  held item / block pose / swing animation, crosshair, HUD status, health/mana
  from progress, coordinates/yaw/pitch, active flags and recent chat overlay.
- Movement: WASD relative to yaw, drag mouse look, gravity + jump, sprint, fly,
  swim (water columns or toggled), sneak, crawl, climb, glide, ride, sit (stops
  horizontal movement), wave/swing timer, block/use flags, mode collision against
  the column heightfield/edits, respawn.

---

## Controls

| input | action |
|---|---|
| `W A S D` | move (walk; Shift sprints) |
| mouse drag in the in-game window | look (yaw/pitch) |
| `Space` | jump on ground / fly or swim up |
| `Ctrl` | fly or swim down |
| `Shift` | sprint |
| `F` | toggle fly |
| `Z` | toggle sit (also **stand** when on) |
| `X` | toggle swim |
| `C` | toggle sneak |
| `G` | toggle crawl |
| `H` | toggle climb |
| `J` | toggle glide |
| `K` | toggle ride |
| `V` | wave / swing |
| `Q` | toggle block |
| `E` | toggle use |
| `R` | respawn at current realm spawn |
| `Esc` | focus the console command entry |
| `Up` / `Down` in entry | command history |

The toggle buttons in the console mirror the action flags (`Sit`, `Swim`, `Sneak`,
`Fly`, `Sprint`, `Crawl`, `Climb`, `Glide`, `Ride`, `Block`, `Use`, `Wave`) and
show active state with a blue highlight. While an entry box has focus, key presses
do not trigger movement/action bindings.

---

## Console commands

Plain text in the command box is sent as **world** `channel_chat`. Console dot
commands are local-only (never forwarded to the server) and support `.help`.

| command | effect |
|---|---|
| `.help` | list all console commands |
| `.connect [addr]` / `.disconnect` | connect / close session |
| `.join home` / `.join hall` | join your home or the Hall (requests a snapshot) |
| `.join player <name>` / `.join <name>` | join a roster/friend player's home by name |
| `.join owner <id>` / `.join dimension <key>` / `.join book-<...>` | join by owner id or dimension key |
| `.realms`, `.dims` | cached `realms` / dimension directory entries |
| `.roster`, `.where` | roster list / current realm, position, yaw, action flags |
| `.chat <text>`, `.gchat <text>`, `.fchat <text>` | world / global / friends chat |
| `.say <text>` | local echo only (no packet) |
| `.pose <x> <y> <z> [yaw]` / `.tp ...` | set local pose and send `pose_motion` |
| `.spawn` | respawn at realm spawn |
| `.yaw <radians>` or `.yaw <degrees>d` | set/query yaw |
| `.speed <0.1-20>` | local movement speed multiplier |
| `.motion <u64>` / `.motion auto` | override or clear the opaque `pose_motion.motion` value |
| `.actions`, `.action <name> [on|off]` | inspect / set action flags |
| `.sit [on|off]`, `.stand`, `.swim`, `.sneak`, `.fly`, `.sprint`, `.crawl`, `.climb`, `.glide`, `.ride` | toggle action state and send a pose |
| `.block` / `.block <name|state>` | query/select the block state for local edits |
| `.palette` | list named block states |
| `.place <x> <y> <z> [state]` | send `edit_blocks` at a position (default selected state) |
| `.break <x> <y> <z>` | send an air edit (`state: 0`) |
| `.set <x> <y> <z> <state>` | send an arbitrary state edit |
| `.look [u32]` | query/set packed appearance `look` and republish `outfit` |
| `.outfit` | republish the current `outfit` |
| `.held <item-id>` | set the outfit held item |
| `.armor <0-3> <item-id|clear>` | set/clear one armor slot |
| `.cape <none|plain|gold|pebble>` | send `wearing` cape choice |
| `.left [on|off]` | toggle left-handed outfit flag |
| `.progress` / `.inv` / `.save` | request/decode progress; list inventory; upload `save_progress` pages |
| `.vitals` | send a `vitals` packet (`dead:false, night:false, placed:0`) |
| `.raw <json>` | send a raw JSON object (must include `type`) |
| `.ping` | send a ping with a random nonce |
| `.packets on|off|last [n]` | packet trace toggles / recent frame summary |
| `.state` | JSON summary of connection, realm, pose, flags, overlay and caches |
| `.token <token>`, `.name <name[:password]>`, `.password <pw\|clear>` | set the reconnect/name/password fields; changing the account name clears a token owned by the previous account |
| `.clear` | clear the console log |

Outgoing text beginning with `/` is also sent as global `channel_chat` text (the
client does not implement the official slash-command parser).

---

## Official server test results

These read-only/live checks were run on **2026-12-15** against
`tls://pebbleworlds.com:28443` (build `2026121207`, the historical baseline;
the installed build is now `2026121602`) using this client's
`NetClient` and `protocol` code. No account credentials, tokens, profile blobs
or private world geometry are reproduced here.

- **TLS handshake + lobby**: connected with `hello` -> `welcome`; the server
  pushed `friends`, `roster`, `poses` and answered `list_realms` with a `realms`
  dimension list and `dimension_directory`.
- **Home join**: `join {kind:"home",owner:<id>}` -> `joined` with a real seed,
  `terrain: 9`, `revision: 765`, `editable: true`; `block_snapshot_cells`
  returned 3038 bytes / 434 ordinary cells (0 extended), bounds
  `x 19..349`, `y 18..95`, `z 0..383`, decoded by `decode_cells_base64`.
- **Progress**: `get_progress` returned 173 pages; concatenating/decoding the
  gzip pages produced a 26-key profile JSON (`health: 20`, `mana: 10`,
  `inventory` present), parsed by `decode_progress_pages`.
- **Hall join**: `join {kind:"hall"}` -> `joined` with `seed: null`,
  `revision: 1351`, `editable: false`; `block_snapshot_cells` returned 5410 bytes
  / 758 cells (52 extended), bounds `x 16..93`, `y 64..77`, `z 39..90`, decoded
  without error. An older private capture in the repo has the same area as
  5389 bytes / 755 cells including 52 extended cells (y flag `0x80` + 2-byte
  extension); both forms are supported and covered by tests. The snapshot is an
  edit overlay over a client-hardcoded Hall base template (floor/architecture/
  static portals); see `docs/src/world/WORLD.md`.
- **Pose**: `pose_motion` with a u64 `motion` was echoed by the official server
  in `poses` frames containing the sender's player id, position and yaw.
- **Outfit / realms**: `outfit` and `list_realms` sends were accepted without a
  disconnect/error.
- **Rendering**: a local emulator run joined Hall with the captured 5389-byte
  extended-cell snapshot and rendered 755 decoded cells on the Hall base slab
  (`x 50.5, y 65.0, z 64.5` spawn).

The local integration tests in `_re/test_gui_client.py` use a disposable
loopback `_re/server.py` instance (no internet) and cover two clients chatting,
realm switching, snapshots, edits, progress, poses, the extended Hall cell
codec and the Hall flat-base/overlay column logic.

```powershell
python -m unittest _re.test_gui_client -v
```

---

## File map

| file | role |
|---|---|
| `client/__main__.py` | `python -m client` launcher and CLI arguments |
| `client/app.py` | Tkinter UI, console commands, action/movement state, software voxel renderer |
| `client/net.py` | TCP/TLS connection, handshake, keepalive, background packet pump |
| `client/protocol.py` | framing/codec, `cells` (ordinary + extended), progress gzip pages, looks, `motion` u64 (1207-reversed layout), realm bounds |
| `client/terrain.py` | deterministic terrain approximation, block palette/state bridge, Hall base slab/overlay helper |
| `client/README.md` | this document |
| `_re/test_gui_client.py` | offline protocol/terrain tests plus loopback integration tests |

---

## Known limitations and open questions

- **Terrain is an approximation.** The base world uses the reference client's
  deterministic noise generator, not the official server's exact generator; only
  the sparse edit overlay can be captured from the wire.
- **Hall template fallback.** The exact official Hall base generation is not
  extracted; the client uses a flat floor slab at `y = 64` plus the decoded
  official Hall overlay so the supplied geometry is walkable and correctly placed.
- **`motion` semantics** follow the reversed 1207 encoder/deserializer layout;
  the bit layout has not been re-verified on 2026121602.
  Some rare flags (the activity bit and the two secondary flags derived from
  the local simulation's portal/special state) are exposed as raw fields and
  default to zero; held-item descriptors are exact for the captured Wand/
  Magical Pencil cases and zero (the common case) otherwise. The server treats
  the u64 as opaque and relays it verbatim.
- **Rendering is minimal** (software canvas projection): no textures, mobs,
  particles, portals, inventories UI, voice, books, auctions, shops, etc. Remote
  players and block edits are shown; remote positions are pruned on
  roster/join-leave/realm changes and filtered by current realm so stale ghosts
  are not drawn. World actions that depend on server-side simulation follow the
  server's responses. Join/leave notices use the official client's `§a` chat
  color sampled from its screenshot (`#96dc78` foreground, `#25371e` drop
  shadow).
- **No automatic credential file management.** Reconnect tokens come from CLI,
  environment, `./reconnect_token`, or the masked field. Fresh logins exchange
  the username/password at the website `/api/game-login` endpoint for a `pb_`
  invite ticket; stale reconnect tokens are ignored/cleared for invite and
  password logins, and changing the account name clears a token owned by the
  previous account. The client never logs or commits tokens or passwords.
- **Official server limits** still apply: edits/saves may be rejected, some
  realms are not editable, and only one active session per token is normally
  allowed by the official service.
