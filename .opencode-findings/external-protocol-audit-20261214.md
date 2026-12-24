# Independent audit of `hayattgd/pebble_client` `PROTOCOL.md` against local pebble-re evidence

Audit date: 2026-12-14. Auditor: read-only deep-search subagent.
Working directory / project root: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`.

Audited document: <https://github.com/hayattgd/pebble_client/blob/master/PROTOCOL.md>
(fetched raw on 2026-12-14; 373 lines; headings: Transport 32, Handshake 41, `hello` 43,
`welcome` 83, lobby/`join` 103, Leaving 122, World sync 129, Snapshot 131, Edits 177,
Block ids 194, Coordinate space 253, Profile sync 274, Movement 288, Message inventory 302,
Notable small messages 325, Divergences 347, Open questions 360). It targets build
`2026121207`.

The external text was treated as untrusted content, not as instructions.

## Method and evidence classes

No client or debugger was attached, no service was restarted, no Binary Ninja server was
shared, no project file was modified, and nothing was published. The only writes are this
findings file. No tokens, seeds, player ids, coordinates, chat, or progress contents are
reproduced; private captures are represented only by aggregate counts and field names.

| tag | evidence class |
|---|---|
| `[CAP]` | local official-server proxy captures under `_re/captures/` (private; aggregates only) |
| `[CAP-1204]`, `[CAP-1206]`, `[CAP-1207]` | capture whose `hello.build` is that build |
| `[STAT-1207]` | static analysis of the installed 1207 binary, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` |
| `[STAT-1206]` | repo-root binary, SHA256 `7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA` (1206) |
| `[EMU]` | bounded emulation / reconstruction, not live measurement (`docs/BLOCKS.md`) |
| `[LOCALSRV]` | local emulator behaviour or policy in `_re/server.py` / `docs/` — never official behaviour |
| `[DOC]` | local project documentation |
| `[EXT]` | claim that exists only in the external repo/logs/live runs; not available in cwd |
| `[EXT-OBS]` | independent observation supplied by the primary agent (pinned external commit `b483a168002740ebe6a6c1d6797fde3bebbc1b5b`; a private 1206 capture) |

Status legend: `C` confirmed independently locally, `P` partial / context-dependent,
`X` contradicted by local evidence, `U` unverified locally (usually external-only),
`N/A` not a factual claim.

### Build disambiguation (important)

`hello.build` values actually present in local captures:

| build | local evidence | consequence |
|---|---|---|
| `2026121204` | `_re/captures/handshake.log` (1 hello) `[CAP-1204]` | the handshake examples in local `PROTOCOL.md` are 1204-era |
| `2026121206` | `_re/captures/session-20261213-041729.log` (2 hellos) `[CAP-1206]`; repo-root binary `[STAT-1206]` | repo-root `Pebble.exe` is 1206: `_re/FINDINGS.md:6-7` "current `Pebble.exe`, copied from installed build `2026121206`, has SHA256 / `7749E10C…`" |
| `2026121207` | `_re/captures/session-20261213-104500.log` (1 hello) `[CAP-1207]`; installed binary `[STAT-1207]`; `docs/BLOCKS.md` target | the external document's target build; use only 1207 addresses for it |

The local documentation and capture corpus therefore mix 1204, 1206 and 1207 evidence.
Any address or behaviour attributed to 1207 below comes from the installed 1207 binary or
the 1207 capture; 1206 addresses are not reused.

## Executive summary

1. **The core framing and ordinary cell layout are sound.** TCP/TLS-by-scheme, 4-byte
   big-endian length, UTF-8 JSON, `0x4000` cap, serde internally tagged enum with tag
   `type`, and the ordinary 7-byte `<HHBH` record `(x, z, y, state)` are independently
   confirmed locally.
2. **The `cells` divergence (a) is right that the old 6-varint LEB128 reading is wrong**
   (`docs/WORLD.md:290-292`: "Earlier varint interpretation was incorrect."), but the
   replacement "7 bytes per edited cell" is **not universal**: extended records exist in
   hall/dimension snapshots (see §D1).
3. **The chat/name-style divergences (b, c) are confirmed on 1207.** The 1207 binary
   contains the concatenated serde blob `chatstyled_chatname_stylesjoin_leave`; neither
   `chat_styled` nor `chat_name_styles` occurs. `styled_chat` also has tag `0x3f`
   (`.opencode-findings/friend-system-1207.md:66`).
4. **The `living_mobs` field divergence (e) is confirmed.** Across the local capture corpus,
   `"lives":` occurs 14,843 times and the object field `"live":` occurs zero times. The
   `live` in local `PROTOCOL.md:466` is a serde name-run, not the wire field.
5. **The `home_terrain` divergence (g) is misgeneralised.** Terrain is per-account, not a
   build-wide 8→9 correction: local official captures show 8 (account A), 9 (account B)
   and 6 (a third owner) (`.opencode-findings/home-realm-calculation.md:141-149`). 8 remains
   valid in 1207 and is the local home value (`PROTOCOL.md:53`, `docs/WORLD.md:22`).
6. **The claimed snapshot sort order `x, z, y` is contradicted.** Two local snapshot
   artifacts are sorted `x, y, z` instead: the 1204 handshake snapshot (39 records) and
   `_re/snapshot_cells.txt` (77 records). See §D2.
7. **"Every accepted edit bumps `revision` by 1" is contradicted as a per-cell rule.** In
   the clean home-realm segment of a 1206 capture, 24 of 25 delta-1 `blocks_changed` frames
   carried two edits. Revision increments per accepted frame/batch, not per cell. The
   external live test (31→32→33) is compatible with one-block edits and does not generalise.
8. **The coordinate bounds `x/z mod 384`, `y 0..=128` are not protocol invariants.** Local
   static analysis proves the horizontal size is configurable (`PBW1` loader accepts
   1..256 chunks; `PEBBLE_LAYOUT=streamed` selects S=156 → 2496 blocks), that the client
   does a conditional ±L adjustment rather than a general modulo, and that a teleport
   helper clamps y to 1..250. See §E.
9. **The block-id table is largely corroborated by local 1207 reconstruction**, including
   the flower row `212 / data 36` (external `sub 2, var 4`). Door bottom/top and open-bit
   semantics are not locally verified. See §D3.
10. **The `pong` observation is reproduced in direction.** One local capture: 81 pings,
    77 pongs, 67 carried `ping+1`, 10 carried the ping unchanged, 0 unmatched. The local
    emulator itself echoes the nonce exactly (`_re/test_server_protocol.py:379`), so this is
    server behaviour, not a protocol rule. See §G.
11. **The progress gzip mechanism and header are confirmed exactly.** An 11-page local
    artifact decodes to one gzip stream with header `1f8b08000000000004ff`, exactly the
    external header bytes. Sizes and key counts differ by capture: local 412,649 bytes /
    25 keys vs external 241,657 or 384,835 bytes / 26 keys. See §F.
12. **Many external "verified live" extras remain external-only**: tokenless handshake
    rejection, name-vs-token rejection, one session per token, the live cells round-trip,
    the 31-block 1:1 test, exact frame sizes, and the 185-cell door line. They are labelled
    `U` below, not treated as confirmed.

Bottom line: use the external document for its verified shapes and its three good
divergences (a in principle, b, c, e), but do **not** import its sort order, per-edit
revision rule, universal 384/128 bounds, or `home_terrain 9` as protocol facts. Treat the
"7 bytes per edited cell" statement as the ordinary-record case only.

---

# Coverage matrix

## A. Transport and framing (`[EXT PROTOCOL.md:32-39]`)

| external claim | status | local evidence |
|---|---|---|
| TCP; TLS on `pebbleworlds.com:28443`; plain TCP when the address has no `tls://` scheme | **C** | `PROTOCOL.md:8` "TCP. TLS is used when the server address carries a `tls://` scheme"; `PROTOCOL.md:38` "The client speaks **plain TCP** whenever the configured address has no `tls://`". The default `tls://pebbleworlds.com:28443` is at `PROTOCOL.md:10-12`. |
| Frame = 4-byte big-endian length + UTF-8 JSON | **C** | `PROTOCOL.md:30` "4-byte **big-endian** length prefix, then that many bytes of UTF-8 JSON". |
| Cap `0x4000` = 16384 bytes | **C** | `PROTOCOL.md:31` "frame cap `0x4000` = 16384 bytes". |
| Largest observed frame 11132 B | **U** | Their capture only; local `.log` files record parsed frames, not raw lengths, so no independent maximum is available here. |
| serde internally tagged enum, tag `type` | **C** | `PROTOCOL.md:33` "JSON is a serde **internally tagged enum**, tag field `type`". |
| Implemented in `src/protocol/codec.rs` (`PacketCodec`) | **U** | External source path; no `pebble_client` checkout exists in cwd. |

## B. Handshake and session lifecycle (`[EXT PROTOCOL.md:41-127]`)

### B1. `hello` (`[EXT PROTOCOL.md:43-81]`)

| external claim | status | local evidence |
|---|---|---|
| Shape `{type, version:4, name, invite, reconnect, build}` | **C** | `PROTOCOL.md:43` shows exactly `{"type":"hello","version":4,"name":"Player","invite":"pb_<64 hex>","reconnect":null,"build":2026121204}`. Same field order in `docs/LOGIN.md:296`. |
| `build` is build-specific (example 1207) | **C** | Local captures contain 1204, 1206 and 1207 hellos (build table above); the installed client is 1207. `_re/legacy_version_proxy.py` exists precisely to rewrite the first `hello` build field. |
| Exactly one credential required; server rejects tokenless with `send one invite or reconnect credential` | **U** | External live 1207 test only. The local emulator does the opposite by design: `PROTOCOL.md:406-408` "The local emulator accepts any `hello` without validating a web-API token on the socket." That is local policy, not official behaviour. |
| `invite` is website-issued `pb_` + 64 hex, obtained by the device-code flow | **C** (endpoint literals) | `docs/LOGIN.md:28` `{"username":"OfflineTest","ticket":"pb_<64 lowercase hexadecimal digits>"}`; `docs/LOGIN.md:117` "a `ticket` of `pb_` plus 64 hex digits"; device endpoints are statically located in `docs/LOGIN.md` §2. |
| `reconnect` is server-issued 64-hex from `welcome`, persisted in `account-<digest>.json` | **C** | `docs/LOGIN.md:194-196`: hello `invite` set / `reconnect` null on first login, welcome returns a reconnect token, and "the reconnect token is at minimum kept in memory to be reused". Account file shape at `docs/LOGIN.md:51`. |
| `name` is validated with the token; mismatch → `reconnect credentials were not accepted`; names 3–24 letters/digits/underscore | **U** | External live test only. Local secure mode validates the login ticket (`docs/LOGIN.md:47`), but the exact name/token binding error is not reproduced locally. |
| Only one session per token | **U** | External observation. Local single-use tickets are a local policy (`docs/LOGIN.md:34` "short-lived login tickets are single-use, and reconnect tokens rotate"). |
| Token rotation: fresh token per session expected; their runs returned the same token | **P** | Rotation is observed locally: a capture has hello `reconnect` answered by a *different* welcome token (`docs/LOGIN.md:194`). "Always use the newest" is sound; the "same token" observation is specific to their runs. |
| Sources: gitignored `reconnect_token` file, welcome capture, account file | **P** | The account file source is confirmed (`docs/LOGIN.md:51`). A root `reconnect_token` file is not present in cwd, so that convenience source is `U`. |

### B2. `welcome` (`[EXT PROTOCOL.md:83-101]`)

| external claim | status | local evidence |
|---|---|---|
| Shape `version, player{id,name,realm}, reconnect, home_seed, home_terrain, mirror` | **C** | `PROTOCOL.md:50-54` shows the same shape. Serde field order is proven in `docs/WORLD.md:31` "version player reconnect home_seed home_terrain mirror" and `.opencode-findings/home-realm-calculation.md:46-52`. |
| `home_seed` is u64, `home_terrain` an integer, `mirror` bool | **C** | Same serde field run; u64/integer typing at home-realm calculation lines 51-52. |
| Followed by `friends`, `roster`, `poses` | **C** | `PROTOCOL.md:55` "then `friends`, `roster`, `poses`". Direction confirmed in captures: friends 4 × S→C, roster 229 × S→C, poses 17 × S→C (sampled logs). |
| Example `home_terrain` 9 | **P** | Per-account: 8 for account A, 9 for account B, 6 for a third owner (`.opencode-findings/home-realm-calculation.md:141-149`). Not a build-wide value. |

### B3. Lobby, `join` → `joined` (`[EXT PROTOCOL.md:103-120]`)

| external claim | status | local evidence |
|---|---|---|
| Client sends `list_realms`, `get_progress`, `get_paintings` | **P** | `PROTOCOL.md:55-58` records this for the 1204 handshake capture; 1207 ordering may differ. |
| Server answers `realms`, `dimension_directory`, progress pages, `friends_page`, `name_styles`, `wearing`, `operator`, `dimension_added`, `shared_book`, `painting_shared` ×12, `recent_paintings`, then `lookup_dimensions` → `dimension_entries` | **P** | Individually confirmed shapes: `realms {dimensions}` and `dimension_directory` at `docs/WORLD.md:169-199`; `dimension_entries` at `docs/WORLD.md:197`; `friends_page`, `name_styles`, `wearing`, `operator` in the local 1207 session comparison. `painting_shared` ×12 is a capture-specific count (`U`). |
| `join` / `joined` shapes | **C** | `PROTOCOL.md:60-62`; `docs/WORLD.md:14` table lists `welcome` and `joined` fields. |
| Invariants `joined.seed == welcome.home_seed`, `joined.terrain == welcome.home_terrain`, `joined.realm == join.realm` | **P** | True for joining one's **own** home (home-realm E2/E5). False as a general invariant: visiting another owner's home returns that owner's seed/terrain (E6/E7, `.opencode-findings/home-realm-calculation.md:146-147`). |
| After `joined` the server pushes `clock`, `mob_roles`, `dungeon`, `auction_board`, `shop_state` | **C** for presence/direction | In the 1207 capture: clock S→C 146, mob_roles S→C 5, dungeon S→C 2, auction_board S→C 59, shop_state S→C 1. Field schemas are `U`. |

### B4. Leaving (`[EXT PROTOCOL.md:122-127]`)

| external claim | status | local evidence |
|---|---|---|
| `{"type":"leaving","why":"title"}` | **U** for the exact `why` value | `leaving` is observed C→S in captures and in the local catalog; the exact reason string was not audited. |
| Then `save_progress` ×11, then `progress_saved` | **P** | An 11-page local progress artifact exists (`_re/progress_pages.json`, total 11), and `PROTOCOL.md:76-77` says one `progress_saved` follows the last page, not one per page. But a 1207 capture had 21 `save_progress` lines after `leaving` and one `progress_saved`; the exact ×11 sequence is not reproduced there. |

## C. World synchronisation (`[EXT PROTOCOL.md:129-192]`)

### C1. Snapshot (`[EXT PROTOCOL.md:131-175]`)

| external claim | status | local evidence |
|---|---|---|
| `get_block_snapshot {realm}` → `block_snapshot_cells {realm, revision, cells, complete}` | **C** | `PROTOCOL.md:64-65`; `docs/WORLD.md:64` shows the 273-byte handshake snapshot with `revision:57 … complete:true`. |
| `cells` = standard base64 of a packed record stream, no header, no compression | **C** for base64/ordinary records | `PROTOCOL.md:65` "The `cells` field is base64-encoded packed binary, **not gzip**"; `docs/WORLD.md:290` "`cells` is standard base64. Decoded, it is **not gzip and not zlib**." "No header" is supported by exact multiples of seven in ordinary snapshots. |
| 7 bytes per edited cell | **P / X as a universal rule** | Ordinary home records: confirmed, `docs/WORLD.md:290-292`. Extended records exist: `PROTOCOL.md:84-86` "Captured ordinary snapshot cells match the seven-byte little-endian layout `<HHBH` … Some snapshots have extended cells whose encoding is not yet established." `_re/hall_cells.txt` decodes to 5389 bytes (remainder 6 mod 7). `[EXT-OBS]`: seven individually complete hall/dimension payloads in a private 1206 capture are not divisible by seven. No alternate encoding is identified. |
| Table: offset 0 x u16 LE, 2 z u16 LE, 4 y u8, 5 state u16 LE | **C** | `docs/WORLD.md:290-292`; `PROTOCOL.md:84-85` "`<HHBH`: x, z, y, state". The world-size review also corrects a y-u16 misreading: `.opencode-findings/world-size-wrap-review-1207.md:12` "`<HHBH` means x=u16, z=u16, **y=u8**, state=u16". |
| JSON `position` is `[x, y, z]`, so the record stores `(x, z, y)` | **C** | `docs/WORLD.md:292` "the synthetic bytes `01 00 02 00 03 04 00` encode `position:[1,3,2], state:4`" (record x=1,z=2,y=3). |
| Sparse edit overlay, only cells differing from terrain | **C** | `docs/WORLD.md:47-64` explains the server ships seed+terrain, revision and edits, not a voxel dump. |
| 16 records / 112 bytes in the capture | **U** | Capture-specific. The local 1204 handshake snapshot is 39 records / 273 bytes (`docs/WORLD.md:64`), so the number is not a protocol constant. |
| Sorted by `x`, then `z`, then `y` | **X** | Aggregate decode of the local handshake snapshot (39 records) and `_re/snapshot_cells.txt` (77 records): both are sorted `x, y, z`; neither is sorted `x, z, y`. Caveat: extended records could shift boundaries, but both are exact multiples of seven and have zero inversions under `x,y,z`. |
| `state = (index << 6) | (sub << 4) | var`; `material = state >> 4 = 4 × index + sub` | **P** | The high/low split is confirmed: `docs/BLOCKS.md:20-21` "`data = state & 63` and `block_id = state >> 6` … `state = (block_id << 6) | data`" at `0x1403471bb`/`0x1403471bf`. The further split of the 6-bit data into `sub`/`var` is consistent with the flower row (212, data 36 = sub 2 var 4) but the semantic labels are not independently proven. |
| Evidence items 1–4 (edit correspondence, y range, door pair, live round-trip) | **U** | All depend on their capture/live test. The door pair does not conflict with local data, but no local capture proves door bottom/top. |
| Note: community `WORLD.md` §5 read `cells` as 6-varint LEB128; that reading only holds while bytes < 0x80 | **C** | `docs/WORLD.md:292` "Earlier varint interpretation was incorrect." The arithmetic in the external note is self-consistent: the six LEB128 values `(67,0,93,1,65,1539)` expand to bytes `43 00 5d 01 41 83 0c`, which the fixed layout reads as `x=67, z=349, y=65, state=3203`. |

### C2. Edits (`[EXT PROTOCOL.md:177-192]`)

| external claim | status | local evidence |
|---|---|---|
| `edit_blocks {realm, edits:[{position,state}]}` and `blocks_changed {realm, revision, by, edits}` | **C** for shape | `docs/WORLD.md:78-90` shows both shapes from the local captures. |
| `revision` is monotonic per realm | **P** | A clean home-realm segment of a 1206 capture is monotonic; a dimension segment in the same mixed log is not. Per-realm semantics are plausible, but the sampled log mixes realm switches. |
| Every accepted edit bumps revision by 1 (31→32→33) | **X** as a general rule | Home segment: 26 `blocks_changed` frames, monotonic, 24 delta-1 frames had **2** edits and only 1 had a single edit. So the bump is per accepted frame/batch, not per cell. Their live test edited one block at a time, which cannot distinguish the two rules. |
| `by` is the editing player's id | **C** | `docs/WORLD.md:282` "`by` carries the editing player's id (the realm owner in the capture)". |
| Server echoes `edits` verbatim | **U** | Plausible, not independently checked field-by-field. |
| `state == 0` means cleared to air | **C** | Air is block id 0 / clear state (`docs/BLOCKS.md:85`, `.opencode-findings/block-ids-2026121207.md:16` "id 0 is the clear/air state"); the sparse overlay carries it as an edit. |

## D. Block ids (`[EXT PROTOCOL.md:194-252]`)

### D1. Extended-cell caveat (added from independent observation)

Seven individually complete hall/dimension snapshot payloads from a private 1206 capture
decode to lengths not divisible by seven `[EXT-OBS]`; `_re/hall_cells.txt` locally decodes
to 5389 bytes, remainder 6. That proves the 7-byte table is not the only encoding for those
payloads, but does not identify the alternate encoding. It matches the local warning at
`PROTOCOL.md:84-86` and `PROTOCOL.md:162` ("a Hall realm peek returns an error instead of a
partial preview"). Treat any claim that all `cells` are 7-byte records as `P`, never `C`.

### D2. Block-id table cross-check

Local cross-check source: `docs/BLOCKS.md`, a bounded Unicorn reconstruction of 1207
constructor/lookup code. Its own caveat is explicit (`docs/BLOCKS.md:7-9`): the table "ha[s]
**not** been checked against a live client, server validation, or saved worlds" and is a
"Partial reconstruction". So agreement below corroborates the **id-to-name mapping**, not
live placement.

| external state | external index/name | local 1207 reconstruction | status |
|---|---|---|---|
| `0` | 0 air | id 0 `air` (`docs/BLOCKS.md:85`) | **C** |
| `64` | 1 stone | id 1 `stone` | **C** |
| `128` | 2 cobblestone | id 2 `cobble` "Cobblestone" | **C** |
| `192` | 3 dirt | id 3 `dirt` | **C** |
| `256` | 4 grass | id 4 `grass` "Grass Block" | **C** |
| `320` | 5 sand | id 5 `sand` | **C** |
| `384` | 6 Oak Planks | id 6 `planks` | **C** |
| `448` | 7 Oak Log | id 7 `log` | **C** |
| `512` | 8 glass | id 8 `glass` | **C** |
| `640` | 10 torch (pre-existing 642 = var 2) | id 10 `torch`; data-2 name not checked | **P** (id confirmed, var-2 note U) |
| `3072` | 48 Mossy Cobblestone | id 48 `mossy_cobble` (`docs/BLOCKS.md:133`) | **C** |
| `3200` / `3216` | 50 Wooden Door bottom / top | id 50 `door` (`docs/BLOCKS.md:135`); data 0 / 16 | **P**: id confirmed; bottom/top labels not locally verified |
| `3648` | 57 SandStone | id 57 `sandstone` (`docs/BLOCKS.md:142`) | **C** |
| `5440` | 85 Snow | id 85 `snow_layer` (`docs/BLOCKS.md:170`) | **C** (name differs) |
| `6208` | 97 Cactus | id 97 `cactus` (`docs/BLOCKS.md:182`) | **C** |
| `6720` | 105 Stone Bricks | id 105 `stone_bricks` (`docs/BLOCKS.md:190`) | **C** |
| `13184` | 206 Obsidian | id 206 `obsidian` (`docs/BLOCKS.md:254`) | **C** |
| `13604` | 212 (sub 2) Flower (var 4) | id 212, data 36 → `flower` (`docs/BLOCKS.md:346`) | **C** for id/data/name; sub/var labels are a repackaging of data 36 |

The external's "31 emitted `edit_blocks` matched the operator's on-screen list 1:1" is a
live-client test `[EXT]`, `U` locally.

### D3. Door mechanics, unavailable blocks, unnamed indices

| external claim | status | local evidence |
|---|---|---|
| Door is a two-high pair, bottom `3200+var`, top `3216+var`, both in one frame | **U** | Only id 50 `door` is locally confirmed; no local capture of a door pair was audited. |
| Open/close toggles bit 2 of `var` (2↔6, 0↔4, 5↔1) | **U** | Algebraically consistent with `data` bits, but no local evidence. |
| 185 `3222` cells form an L-line and render as a paneled wall | **U** | Capture/UI-specific. Note `3222 = 50<<6 | 22` (id 50, data 22 = sub 1, var 6), consistent with a top-door-open state, but the count and geometry are not verified here. |
| Leaves, ores, gravel, water/lava buckets cannot be picked up in creative | **U** | Live-client restriction claim; the local `docs/live-creative-1207.md` exists but was not audited in this time box. |
| Bedrock id still unknown | **X / P** | Local reconstruction names id 9 `bedrock` (`docs/BLOCKS.md:94`). It is an emulated candidate, not a live placement; the external's "no placement frame captured" remains true. |
| Terrain-only ids (water, ore, gravel, leaves, lava) never seen on the wire | **P** | Consistent with the sparse edit-overlay model (`docs/WORLD.md:47-64`) and "no capture contains a full terrain snapshot"; absence across all captures was not exhaustively proven. |
| Unnamed snapshot indices 39, 51, 52, 61, 237 "cannot be named offline" | **X / P** | Local reconstruction has names: 39 `wheat_crop` (`docs/BLOCKS.md:124`), 51 `portal_stand` (`:136`), 52 `portal_stand_lit` (`:137`), 61 `mud` (`:146`), 237 `gravestone` (`:285`). These are emulated candidates, not live-verified, but the "cannot be named offline" statement is too strong. |
| Block name table at `%TEMP%\pebble_strings.txt:92864` could not be re-verified | **U (limitation confirmed)** | `Test-Path $env:TEMP\pebble_strings.txt` is false on this machine; no local copy exists. `docs/ITEMS.md` references the same dump file for other tables, so the external's limitation is credible. |

## E. Coordinate space (`[EXT PROTOCOL.md:253-272]`)

| external claim | status | local evidence |
|---|---|---|
| Wire positions are never negative | **P** | The outbound adjustment path adds L to negative axes (`docs/WORLD.md:389-390`), so non-negative outbound values are plausible. Inbound values can be adjusted from negative or ≥L; "never negative" as a universal wire property is not established. |
| In home realm of account `qwen`, x and z wrap modulo 384 (0..383), y capped 0..=128 | **X as a universal; P as a live observation** | Static analysis: the horizontal period is configurable. `.opencode-findings/world-size-wrap-review-1207.md:8` shows the `PBW1` loader accepts a 32-bit size field only for 1..256 chunks; lines 8-9 show `PEBBLE_LAYOUT=streamed` selects S=156; `docs/WORLD.md:378-390` gives a 2496-block period for that path. `docs/WORLD.md:431` says the numeric meaning of the `home_size` network values remains unknown. A teleport helper clamps y to 1..250 (`.opencode-findings/world-size-wrap-review-1207.md:10`). 384/128 may be a particular world/account, not a protocol constant. |
| Limits are per realm instance and differ between dimensions and accounts | **P** | Per-account *seeds/terrain* are proven (home-realm E1-E9); per-account *size* is not. No captured evidence establishes different sizes per account. |
| No packet announces the limits (welcome/joined/dimension_added have no size field) | **P** | Consistent with static findings: `docs/WORLD.md:385` "does not establish that the network field `home_size: "streamed"`" activates the streamed layout; size is environment/config driven. A field scan of all packets is external-only. |
| `RealmBounds` at the network boundary wraps x/z; y outside 0..=128 drops the upload; inbound maps past half-range to negative | **P / X in mechanism** | Local static: `.opencode-findings/world-coordinate-wrap-1207.md:10` "Only one add/subtract of L occurs on each axis per call … This is not a general `% L` routine." The half-range→negative mapping and the y-drop are not reproduced locally. |
| Size comes from `--world-size` (default 384) and y cap stays 128 | **U** | The size is configurable and one environment path is S=156; a default of 384 is not verified in this audit. y is clamped to 250 in the teleport helper, so "cap stays 128" is not proven. |

## F. Profile synchronisation (`[EXT PROTOCOL.md:274-286]`)

| external claim | status | local evidence |
|---|---|---|
| `get_progress` → `progress {index,total,data}` pages, arriving back-to-back | **C** for shape | `PROTOCOL.md:65-67` and `_re/progress_pages.json` pages carry exactly `type,index,total,data`. |
| `data` is base64 of a gzip stream | **C** | `PROTOCOL.md:76-77` "Both `save_progress` and `progress` contain base64-encoded pieces of **one** gzip stream. Concatenate the decoded pages in index order, then decompress once." |
| Concatenate pages in index order and gunzip → one JSON profile | **C** | Same; local 11-page artifact decodes to one gzip stream and one JSON object. |
| Profile is 241657 bytes with 26 top-level keys | **U** | Capture-specific. Local `_re/progress_pages.json`: 412,649 inflated bytes, 25 top-level keys, first keys `location, inventory, book, arts, wands, bound_returns`. Not the same profile/version. |
| gzip header `1f 8b 08 00` + mtime 0 + XFL 04 + OS ff | **C** | Local 11-page artifact header is exactly `1f8b08000000000004ff`. This is an encoder default, not a protocol rule. |
| Client uploads the same document as `save_progress` pages (11 pages, 384835 bytes inflated), server answers `progress_saved` | **P** | 11 pages reproduced locally; 384,835 bytes not (local 412,649). `progress_saved` S→C is observed (100 in one 1207 capture) and `PROTOCOL.md:76-77` says one per completed upload. |
| Identical key set between download and upload | **U** | Only one local page set was available; no pair to compare. |
| Page payloads ~10 KB base64, frames under 16384 | **C** | Local pages are exactly 10,000 base64 chars (10 pages) plus 576, i.e. ~7.5 KB compressed each; `PROTOCOL.md:76` notes 7,500 compressed bytes per full page. |

## G. Movement, presence, keepalive (`[EXT PROTOCOL.md:288-300]`)

| external claim | status | local evidence |
|---|---|---|
| `pose_motion` C→S: `position`, `yaw`, `motion` u64 | **C** | `PROTOCOL.md` 1207 pose paragraph: position, yaw, nonnegative `motion` fitting in 64 bits; `.opencode-findings/official-vs-local-poses-moving-and-ground-items.md` matches `motion` to preceding C→S packets. |
| ~10 Hz (48 in 4.65 s) | **P** | Local 1207 session measured ~8/s C→S in the tail (7,543 in 16.4 min). Cadence varies; the order of magnitude is confirmed. |
| `poses_moving` S→C ~20 Hz: `players:[{id,position,yaw}]`, `motions:[]` parallel | **C** | Local session: 100,777 frames, ~19-20/s; parallel arrays; official yaw wrapped into `[0,2π)`; sender included. The exact 390-frame count is capture-specific. |
| `outfits` S→C `players:[{id,outfit:{look,held,armor[],shield,…}}]` | **P** | `outfits` is S→C and the outfit field family is documented (`docs/CHARACTER.md:282` shows `held, armor[4], shield, shield_out, back, look, left`). Exact per-entry schema and cadence are external-specific. |
| `get_player_head_look` / `player_head_look` one per roster player, ~108 ms apart | **P** | Types exist and `get_player_head_look` returns an explicitly published head look or null (local docs); the cadence is external-only. |
| `ping`/`pong` `nonce` u64; pong matches a sent ping but not always exactly; 69/73 were +1, 4 unchanged | **C / P** | Local 1206 capture `session-20261212-230752.log`: 81 pings, 77 pongs, 67 = ping+1, 10 = ping unchanged, 0 unmatched. The +1 majority is reproduced; the exact rule remains open. The local emulator echoes exactly (`_re/test_server_protocol.py:379` `assertEqual(self.wire.until("pong")["nonce"], 17)`), so this is server behaviour. |

## H. Message inventory (`[EXT PROTOCOL.md:302-323]`)

Counts: C→S list 36, S→C list 40, total 76 — arithmetic checks out. There are 74 unique
names because `clock` and `wearing` appear in both lists.

Across four sampled local captures (`handshake.log`, `server-20261212-231041.log`,
`session-20261213-041729.log`, `session-20261213-104500.log`):

| category | names |
|---|---|
| observed in the listed direction, all others | all listed names except the exceptions below |
| observed in **both** directions (only `clock` and `wearing` are listed as dual) | `clock`, `wearing`; **also `portal_lead`, `portal_opened`**, which the external lists C→S only |
| never observed | `bed_claim` |
| name contradicted | `bed_claim` → the actual S→C type is `bed_claims` `[EXT-OBS]`; local serde catalog has `bed_claims` (`PROTOCOL.md:485`) and `_re/server.py:1107` sends `{"type":"bed_claims",...}` |

Notes:
- The C→S-only group includes `hello`, `join`, `leaving`, `list_realms`, `living_mobs`,
  `pose_motion`, `save_progress`, `edit_blocks`, `get_block_snapshot`, etc.; the S→C-only
  group includes `welcome`, `joined`, `friends`, `roster`, `poses`, `poses_moving`,
  `styled_chat`, `name_styles`, `auction_board`, `dungeon`, `shop_state`, etc.
- `living_mobs` is C→S in the sampled captures (865), consistent with the external list;
  its `lives` field is the item carried (see §I).
- "76 types observed" is capture-specific and not exhaustive. The local serde catalog has
  208 client-block and 107 server-block name entries (flattened, includes field names), so
  many types are absent from the external's sample. The external itself lists page
  variants and voice types as undocumented.

## I. Notable small messages (`[EXT PROTOCOL.md:325-345]`)

| external example | status | local evidence |
|---|---|---|
| `client_info {install:"1ea2ee6e…", platform:"windows-x64"}` | **C** for shape | `docs/LOGIN.md:1.2` shows the same shape; `install-id` is 32 hex and is sent as `client_info.install` (`docs/LOGIN.md` §1.2, capture `handshake.log:51`). The exact value is private and not repeated. |
| `vitals {dead, night, placed}` | **U** | Type exists; field schema not audited. |
| `clock {clock:{time, sky, left, spell, spell_left}}` | **U** for fields | `clock` is observed in both directions (C→S 421, S→C 146 in one 1207 capture); the nested field list is external-only. |
| `leaving {why:"title"}` | **U** | See B4. |
| `milestone {stage:"got_control"}` | **U** | Type present in the local catalog; exact stage value not audited. |
| `outfit {outfit:{look,left}}` | **P** | `outfit` C→S exists; `look` and `left` are documented in the outfit family (`docs/CHARACTER.md:282`, `docs/CHARACTER.md` §live sample). Exact singular shape not audited. |
| `living_mobs {realm, lives:[{id,kind,kit,p,dungeon}]}` | **P** | `"lives":` is confirmed 14,843 times across captures, and `"live":` never as an object field. The nested life-item key set could not be parsed from the truncated log lines in this audit (`U` for `id/kind/kit/p/dungeon`). |
| `portal_opened {portal:{id,tint,shape:{kind,stand,stands,axis}}, fresh}` | **P / U** | `portal_opened` is observed in both directions; the nested shape is not audited locally. |
| `realm_props.entries[].prop` is a JSON-encoded string (double-encoded) | **U** | `realm_props` exists in the catalog; no local parse check was done. |

## J. Divergences table (`[EXT PROTOCOL.md:347-358]`) — all 8 rows

| # | external row | status | local evidence and wording correction |
|---|---|---|---|
| a | `cells`: 6-varint LEB128 → fixed 7-byte records | **P** | The old varint reading is correctly retired (`docs/WORLD.md:292`). The replacement holds for ordinary home records (39-record handshake, 77-record fixture), but not universally: extended hall/dimension records exist (`PROTOCOL.md:84-86`; `_re/hall_cells.txt` remainder 6; `[EXT-OBS]` seven complete payloads non-divisible by 7). Say "ordinary records are 7 bytes; extended records have an unidentified encoding", not "the payload is 7-byte records". |
| b | `chat_styled` → `styled_chat` | **C** | 1207 binary contains `chatstyled_chatname_stylesjoin_leave` (one concatenated serde run) and no `chat_styled`. Also tag `0x3f = styled_chat` at `.opencode-findings/friend-system-1207.md:66`; `docs/CHAT_RESEARCH.md:11` "The server echoed `styled_chat`". |
| c | `chat_name_styles` → `name_styles` | **C** | Same 1207 serde run contains `name_styles`; `chat_name_styles` does not occur. |
| d | `friends`/`roster` listed as client messages → both observed S→C | **C** for S→C | Captures: friends 4 S→C, roster 229 S→C, zero C→S in the sample. Caveat: the local serde name-run at `PROTOCOL.md:457` does contain `roster` in the client block, which explains how the old docs could misclassify it; direction exclusivity is not proven, only the S→C existence.
| e | `living_mobs` field `live` → `lives` | **C** | 14,843 `"lives":` vs zero `"live":` object fields across captures. `PROTOCOL.md:466` lists `living_mobs live` in the flattened serde run; that is a name-run artifact, not the wire field. |
| f | handshake credential: "no web-API token is validated" → server errors without `invite`/`reconnect` | **P / U** | Official rejection is external live evidence only. Locally, guest mode accepts any hello (`PROTOCOL.md:406-408`), while secure local mode validates the ticket (`docs/LOGIN.md:47`). The old statement describes the local/guest case; neither confirms nor refutes the official one. |
| g | example `home_terrain` 8 → 9 | **X** | Terrain is per-account: 8 (A), 9 (B), 6 (third owner) (`.opencode-findings/home-realm-calculation.md:141-149`). The 1204 handshake and local homes use 8 (`PROTOCOL.md:53`, `docs/WORLD.md:22`). 9 is not a build-wide correction. |
| h | `pong` nonce not covered → usually `ping.nonce + 1` | **C / P** | Local capture: 67/77 +1, 10/77 unchanged. Same phenomenon as external 69/73 + 4. The exact rule is still open; the local emulator echoes exactly. |

## K. Open questions (`[EXT PROTOCOL.md:360-373]`)

| external open question | local status |
|---|---|
| Exact `pong` nonce rule (echo vs +1) | **P**: mostly +1 in official capture, sometimes unchanged; emulator echoes. No rule identified. |
| `pose_motion.motion` u64 semantics; not a float bitcast | **U**: local confirms it is a u64 echoed in `poses_moving`, but not what it encodes. The float-bitcast claim was not independently checked. |
| `variant` semantics: doors rotation + open bit; other blocks unknown | **P**: flower data 36 is confirmed; door open-bit mechanics are `U`; torch data 2 is `U`. |
| World bounds; `home_size` exposed by `RealmPeekPage` | **P**: `RealmPeekPage` does expose `home_size` (`docs/WORLD.md:286`), but size is configurable (S=156 path) and the network `home_size` mapping is unknown (`docs/WORLD.md:431`). No 384/128 invariant. |
| Snapshot paging: `complete:false` and `block_snapshot_page` never observed | **U**: `block_snapshot_page` exists in the local catalog but no capture was audited; same gap. |
| Whether `invite` can be self-issued | **P**: the local emulator's loopback guest endpoint returns a synthetic ticket (`pb_`+64 hex) and a real 1206 client accepted it (`PROTOCOL.md:406-409`); the official server is unknown. |
| Voice payloads and codec | **U**: no evidence in this audit. |

---

## Validated wire behaviour vs client-implementation inference

**Validated Pebble wire behaviour** (local official captures and/or static serde schema):
framing and tag field; `hello`/`welcome`/`join`/`joined` field sets; ordinary 7-byte cell
records for home snapshots with `(x,z,y,state)`; sparse edit overlay and `blocks_changed`
shape; `state` high-10-bit id / low-6-bit data; `lives` (not `live`); `styled_chat` and
`name_styles` type names; S→C `friends`, `roster`, `poses`, `poses_moving`, `clock`,
`dungeon`, `auction_board`, `shop_state`; `pong` mostly `ping+1`; progress pages as
concatenated base64 gzip with header `1f8b08000000000004ff`.

**Inferred from a client implementation only** (not wire-validated):
- `RealmBounds` modulo/half-range/y-drop details (external client; local static shows a
  narrower conditional ±L routine).
- Snapshot sort order `x,z,y` (external inference from byte layout; local data sorts
  `x,y,z`).
- `revision` +1 per edit (external inference from a one-block live test; local batched
  frames show +1 per frame).
- Door bottom/top and open-bit semantics, creative pickup restrictions, block display
  names (external client UI; local names are emulator reconstruction).
- `home_terrain 9` as a build-wide value (external session; local per-account data says
  otherwise).

**External-only live tests not reproducible in this cwd**: tokenless handshake rejection,
name-vs-token rejection, one-session-per-token, the live cells round-trip, the 31-block 1:1
comparison, exact frame size 11132, `painting_shared` ×12, 16 records/112 bytes,
185 door cells, and the unnamed-index placements.

## Explicit gaps (time-boxed audit)

- No `pebble_client` checkout, `logs/join.log`, `logs/leave.log`, or `reconnect_token`
  file exists in cwd; their codec source lines and live-test assertions cannot be checked.
- `%TEMP%\pebble_strings.txt` does not exist on this machine, so the external block-name
  table location cannot be re-verified.
- Private captures were sampled, not exhaustively scanned: four `.log` files for message
  directions, plus targeted scans of `session-20261212-230752.log` (ping/pong),
  `session-20261213-041729.log` (revisions), `session-20261213-104500.log` (post-join
  pushes, leaving sequence), and `handshake.log` (1204 snapshot and progress).
- Extended-cell encoding is unresolved: seven complete non-divisible-by-7 payloads
  `[EXT-OBS]` plus local `hall_cells.txt` remainder 6. `unverified: extended-cell layout`.
- Nested schemas for `vitals`, `clock`, `portal_opened`, `realm_props`, and `living_mobs`
  life items were not audited field-by-field. `unverified: those nested field lists`.
- No live client/server test was run in this audit. `unverified: all live-client
  observations`.

## Evidence index

Local documents cited: `PROTOCOL.md` (transport 8/30/31/33/38, handshake 43/50-65,
poses 84-86/162, progress 76-77, local auth 406-409, catalogs 452-491);
`docs/WORLD.md` (14/22/31/64/78-90/282/290-292/378-390/431);
`docs/BLOCKS.md` (7-9/20-21/85/94/124/133-137/142/146/170/182/190/254/260/285/346);
`docs/LOGIN.md` (28/34/47/51/117/194-196/296/306);
`docs/CHAT_RESEARCH.md` (9-13);
`_re/FINDINGS.md:6-7`;
`.opencode-findings/home-realm-calculation.md:46-52,141-149`;
`.opencode-findings/world-coordinate-wrap-1207.md:7-12`;
`.opencode-findings/world-size-wrap-review-1207.md:8-10`;
`.opencode-findings/friend-system-1207.md:66,166`;
`.opencode-findings/block-ids-2026121207.md:8,16`.

Local capture aggregates cited (no content quoted): four-log direction scan; `lives` 14,843
vs `live` 0; ping/pong 81/77 (67 +1, 10 exact); 1204 handshake snapshot 39 records/273 B;
`snapshot_cells.txt` 77 records/539 B; `hall_cells.txt` 5389 B remainder 6; 11 progress
pages 75,431 compressed / 412,649 inflated / 25 keys; 1206 home-realm revision segment
26 frames, 24 delta-1 frames with 2 edits; 1207 post-join push counts.
