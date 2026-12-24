# Home realm calculation - client truth and a migration-safe server-only fix

Target: installed, unmodified client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).

Method: read-only static analysis of that binary with Binary Ninja HLIL/disassembly; read-only
analysis of the official-server captures in `_re/captures/` (`session-*.log`, `handshake.log`).
The local emulator logs (`server-*.log`) were deliberately **excluded** as evidence of official
behaviour. No binary, save, account, capture or server state was modified; no code was edited.

Anonymisation: account names, player ids, invite/reconnect tokens and world seeds are replaced by
labels - Account A / Account B, `P_A` / `P_B` / `P_X`, `S_A` / `S_B` / `S_C`. Terrain integers are
kept because they are small world parameters and are part of the point. No seed, id, token,
snapshot, progress payload or account file content is reproduced here.

## Executive summary

1. **`welcome.home_seed` / `home_terrain` describe the recipient's own Home**, not the realm the
   player is currently in. In every official capture `welcome.player.realm` is
   `{"kind":"hall"}`, while `home_seed` is present. Both values are supplied by the server.
2. **A Home is identified by `{"kind":"home","owner":"<player id>"}`.** The world key
   (`seed`, `terrain`) belongs to that owner - not to the player who joins, not to the session.
3. **Own Home vs visited Home is decided by the server, not the client.** Joining your own Home
   returns exactly the `home_seed`/`home_terrain` from your welcome; joining someone else's Home
   returns *their* seed and terrain. Verified in both directions between the two accounts.
4. **Startup:** after welcome (always Hall) and the progress download, the client joins the realm
   recorded in `progress.location`; when the progress payload is empty it joined its own Home.
   The initial join in the captures always follows the last saved location. User action cannot be
   fully excluded from a network capture, so this is high-confidence capture inference, not a
   formally traced code path.
5. **On the wire, per-owner keying is the RealmKey itself.** `join`, `joined`, `get_block_snapshot`,
   `block_snapshot_cells`, `blocks_changed`, `edit_blocks`, `mob_roles`, `dungeon`, `clock`,
   `peek_realm` all carry the full key, including the Home owner. The official server therefore
   keys home seeds and snapshots by owner.
6. **How the official server produces or stores those seeds is not observable from the client.**
   Two accounts are not enough to infer a formula. The safe design is a persisted per-owner Home
   record; do not derive a "clever" algorithm from these observations.

## 1. Binary structure: welcome, Home key, joined

### 1.1 Welcome schema (home_seed, home_terrain)

The Welcome field-name blob is at `0x141f64e5e`:

> `versionplayerreconnecthome_seedhome_terrainmirrorstruct variant ServerMessage::Welcome with 6 elements`

Code references it at `0x140633d78` inside the generated Welcome deserializer (Binary Ninja
HLIL of the surrounding function shows the serde visitor switch and the final
`ServerMessage::Welcome` construction). Field order is exactly
`version, player, reconnect, home_seed, home_terrain, mirror` - so `home_seed` is a u64 and
`home_terrain` an integer world parameter delivered per connection.

### 1.2 Realm enum

The Realm tag blob is at `0x14220ff91`:

> `homehalldimensioninternally tagged enum RealmHallPlayerHead`

Variant order is `home, hall, dimension` (serde declaration order), i.e. discriminants
0 = Home, 1 = Hall, 2 = Dimension. The join routine independently proves dimension = 2 (§1.3),
and the `/home` action builds discriminant 0 (§1.4).

### 1.3 Join/switch routine `sub_14029be80`

All realm switches funnel into `sub_14029be80` (function start `0x14029be80`, 9 unique call
sites). HLIL highlights:

> `int64_t rsi = *arg2`
> `if (*(arg1 + 0x3791) != 0 || *(arg1 + 0x3793) != 0)`

then, for dimension keys:

> `((0x3a747365742d6576 ^ *(rax_1 + 7)) | (0x766974616572632e ^ *rax_1)) == 0`

(`.creative` + `ve-test:` = the `.creative-test:` prefix; this branch is guarded by
`rsi.d == 2`, proving discriminant 2 = Dimension.)

The client's **current realm** is stored in the session object and compared before switching:

> `uint64_t result = *(arg1 + 0x3bc8)`
> `if (result != -1 && result.d == 2 && *(arg1 + 0x3be0) u> 0xe)`

and the same-key short-circuit:

> `if (*(arg1 + 0x3be0) == _Size && memcmp(*(arg1 + 0x3bd8), arg2[2], _Size).d == 0)`
> `goto label_14029bf42`

`0x3bc8` is the current RealmKey discriminant, `0x3bd8` its key bytes, `0x3be0` the key length.
For a Home, the key bytes are the owner id string, so "already in this realm" is a comparison of
owner ids - the client itself treats a Home as owner-scoped.

### 1.4 `/home` action `sub_1402c1c80`

> `if (*(arg1 + 0x39c8) == 0xffffffff)`
> `return`
> `sub_141e5de00(&var_20, arg1 + 0x39e8)`
> `sub_14029be80(arg1, &var_28)`

The call to the join routine is at `0x1402c1cb6`. `sub_141e5de00` is a byte-buffer clone
(len at +0x10, ptr at +8), i.e. the action clones a stored Home key string and requests a realm
with discriminant 0. A second Home join in the server-message dispatch does the same
(`0x1402a8f37`):

> `0x1402a8f00  cmp     dword [rax+0x39c8], 0xffffffff`
> `0x1402a8f1e  mov     qword [rsp+0x8e0], 0x0`
> `0x1402a8f37  call    0x14029be80`

`0x8e0` is the RealmKey discriminant slot that is set to 0 (Home) after cloning the owner string
from the message/state.

**Discriminant note (revises an earlier inference):** `.opencode-findings/home-command-1207.md`
read `client+0x3bc8 == 1` in the `/home` arm as "current realm is Home". The three facts above
(tag order, dimension = 2, `/home` joins 0) indicate 1 = Hall and 0 = Home; the `/home` arm then
means "already in the Hall, no mirror needed". Confidence: high, not a formal proof. The mirror
gate in that earlier report is independent of this numbering and is unaffected.

### 1.5 Joined and progress

The Joined serde metadata string is at `0x141f66312`:

> `editablestruct variant ServerMessage::Joined with 6 elements`

`joined` carries `realm`, `seed`, `terrain`, `revision`, `editable` (plus whatever the sixth
element is). The progress JSON field list starts at `0x141f94020`:

> `locationinventorybookartswandsbound_returnsgraveshealthmanabonus_healthbonus_manaportal_originsstand_portalsworld_objectsheadsauction...`

The progress serializer `sub_1409ff2c0` (code reference `0x1409ff376`) reads `location` from
`Progress + 0x1a0`; `location.realm` is therefore part of the client's own progress state and is
what the client saves in `save_progress` and receives back in `progress` pages.

## 2. Capture evidence (anonymised, official server only)

Two accounts are represented. Account A = the account used in the bulk of the captures;
Account B = the second account. Both have a stable player id across every session in which they
appear (checked over all `session-*.log` + `handshake.log`).

| # | observation | source |
|---|---|---|
| E1 | A's welcome: `player.realm` hall, `home_terrain` 8, home key `S_A` | `handshake.log:7` |
| E2 | A joins own Home: `joined` realm home owned by `P_A`, `seed` `S_A`, `terrain` 8 | `handshake.log:60` |
| E3 | A's welcome key/terrain identical in every A session scanned (~30 logs over two days) | e.g. `session-20261213-041729.log:13`, `session-20261213-110424.log:7` |
| E4 | B's welcome: hall realm, `home_terrain` 9, home key `S_B` | `session-20261213-104500.log:17` |
| E5 | B joins own Home: `seed` `S_B`, `terrain` 9 | `session-20261213-104500.log:226` |
| E6 | **A visits B's Home**: `joined` home owned by `P_B`, `seed` `S_B`, `terrain` 9 | `session-20261213-102929.log:14481` |
| E7 | **B visits A's Home**: `joined` home owned by `P_A`, `seed` `S_A`, `terrain` 8 | `session-20261213-104500.log:24439` |
| E8 | Hall: `joined` seed null, no terrain field | `session-20261213-033138.log:16266` |
| E9 | A third owner's Home: `terrain` 6 (not 8) | `session-20261213-004531.log:9846`, `session-20261213-032639.log:2431` |

Redacted shapes (values replaced by labels):

> `{"type":"welcome",...,"home_seed":<S_A>,"home_terrain":8,"mirror":false}` (`handshake.log:7`)

> `{"type":"joined","realm":{"kind":"home","owner":"<P_A>"},"seed":<S_A>,"terrain":8,"revision":57,"editable":true}` (`handshake.log:60`)

What E1-E9 establish:

- `home_seed`/`home_terrain` are **per-account**: A and B differ (8 vs 9), and a third owner has
  terrain 6. They are not a global server constant.
- The Home world key is **the owner's**: A's client received B's key when visiting B, and B's
  client received A's key when visiting A. Neither could have obtained the other's key from
  `welcome` (welcome only ever carries the recipient's own home), so the client renders the
  `joined.seed` it is given - it does not recompute or validate it against welcome.
- `welcome.player.realm` is always Hall, so home seed must not be keyed off the welcome realm.

## 3. Startup: how the client chooses the initial realm

The client does not stay in the Hall it is welcomed into. In every login captured, it joins a
realm shortly after the progress pages arrive, and that realm matches `progress.location.realm`:

| capture | progress location | next join |
|---|---|---|
| `session-20261212-224756.log` | home self (`:103`) | home self (`:222`) |
| `session-20261213-033138.log` | home **other** (`:170`) | home other (`:282`) |
| `session-20261213-033138.log` | home self (`:10691`) | home self (`:10803`) |
| `session-20261213-033138.log` | hall (`:31486`) | hall (`:31599`) |
| `session-20261213-033138.log` | dimension (`:40150`) | dimension (`:40265`) |

When the progress payload is empty (`{"type":"progress","index":0,"total":0,...}`,
`session-20261213-104500.log:107`), the client joined its own Home (`:166`, `:226`).

Interpretation: the client restores the last saved location from progress and falls back to its
own Home when there is none. This is exactly the behaviour a per-player world wants: the realm
key in progress points at `home:<owner>` and the server resolves that key's seed. Caveat: a
capture cannot distinguish automatic restore from a fast user click; the code path from
`Progress+0x1a0` to `sub_14029be80` was not traced instruction-by-instruction. Confidence: high
for "location decides the initial realm", lower for "no user action involved".

## 4. How per-owner realm seeds and snapshots are keyed

- The key on every realm-scoped frame is the RealmKey: `{"kind":"home","owner":"<id>"}`,
  `{"kind":"hall"}`, `{"kind":"dimension","key":"book-<hex>"}` (`PROTOCOL.md:41-66`,
  `docs/WORLD.md:169-188`).
- The client's own "already in this realm" test for a Home compares owner strings
  (`sub_14029be80`, §1.3).
- Snapshot traffic follows the same key. Scanning every official capture for
  `get_block_snapshot`/`block_snapshot_cells` gives owner=self for own Home and owner=other for
  visited Homes (`session-20261213-004531.log`, `session-20261213-032639.log`,
  `session-20261213-033138.log`, `session-20261213-102929.log`,
  `session-20261213-104500.log`).
- The official server returned distinct `(seed, terrain)` pairs for distinct home owners and
  the same pair to any visitor of that owner - so server-side Home state is keyed by owner id.

## 5. What cannot be concluded (guard against over-inference)

- **How the official server derives or stores a home seed.** It could be random at account
  creation, stored per account, or derived from an account id. Two accounts plus a few third
  parties cannot distinguish these. No formula should be inferred or copied.
- **What `terrain` 8/9/6 select.** The integer-to-preset mapping is already unverified
  (`docs/WORLD.md:158-161`). Treat terrain as an opaque per-owner value to persist.
- **Where the 1207 client stores/uses `welcome.home_seed` after deserialising it.** The Welcome
  deserializer is identified (§1.1), but its consumer was not located; the captures show the
  world actually rendered comes from `joined.seed`.
- **Whether the client ever compares welcome and joined keys.** The cross-visits (E6/E7) show it
  accepts a `joined.seed` different from welcome, so no hard validation is observed.
- **The exact progress-location -> join instruction path** (see §3 caveat).

## 6. Current emulator state and the recommended server-only fix

`_re/server.py` is being edited concurrently while this report was produced, so line numbers
below may drift; function names are authoritative. As observed during this analysis:

- `LEGACY_HOME_SEED` (`server.py:27`) is a real captured player's home seed, `FIXED`
  (`server.py:24`) is a real captured player id, and the home snapshot fixtures are captured
  private geometry. These are private data, not defaults.
- A helper `home_seed(ident)` (`server.py:117`) already persists a per-owner seed in the player
  file and deliberately keeps the legacy seed for existing profiles:
  `legacy = ident == FIXED or os.path.isfile(progress_path(ident))` then
  `seed = LEGACY_HOME_SEED if legacy else secrets.randbits(64)`.
- But the welcome handler still sends a module-level constant and `"home_terrain": 8`
  (`server.py` welcome send, around `:460`/`:496`), and `new_realm` (`server.py:753`) still seeds
  Home with the same constant and terrain 8, attaching captured cells only for `FIXED`.
- `realm_key` (`server.py:749`) is already owner-scoped (`home:<owner>`) and edits are stored per
  realm key (`edits_path`, `load_edits`), which is the right foundation.

### Recommended changes (server only; no client change needed)

1. **Wire `home_seed(owner)` into both sides of the session.**
   - `welcome`: `"home_seed": home_seed(state["id"])`, and a per-owner `home_terrain` from the
     same record.
   - `new_realm` for `{"kind":"home","owner":X}`: `seed = home_seed(X)`, `terrain = home_terrain(X)`.
   - Assert `welcome.home_seed == joined.seed` for `owner == self`, and
     `joined.seed == home_seed(visited_owner)` otherwise.
2. **Persist a Home record per owner**, keyed by exactly the id used in the RealmKey
   (e.g. `home-<owner>.json`: `{"version":1,"owner":...,"seed":u64,"terrain":int,"origin":...}`).
   Add `terrain` next to the existing `home_seed` field (currently only the seed is persisted).
3. **Generate new seeds safely:** CSPRNG (`secrets.randbits(64)`), reject 0 and collisions with
   other owners' records. Never reuse `LEGACY_HOME_SEED`, a capture seed, or another owner's
   value for a new owner. Do not key the record on the display name - use the same identity that
   goes into `RealmKey`.
4. **Migration policy:** existing owners keep their current seed (the `home_seed()` helper's
   legacy branch already does this), so no one's world changes on upgrade. New owners get unique
   seeds. If the user wants an existing player to get a fresh world, expose an explicit
   admin command that backs up `edits-home-<owner>.json` and the player record first, assigns a
   new seed, and warns that the base terrain changes while position-keyed edits remain.
5. **Stop serving captured fixtures by default.** Home base cells should come only from the
   owner's own data (the client regenerates terrain from the seed, so the server only needs the
   edit overlay). Keep `CELLS`/`HALL_CELLS` behind an explicit single-owner dev switch.
6. **Regression tests:** two simulated owners must receive different welcome/joined keys; a
   visitor must receive the owner's key; a restart must return the same key; a legacy owner must
   return the old key unchanged; snapshot realm keys must match the joined realm key.

Why this is migration-safe: the RealmKey format and the state file names do not change, so
`progress.location` and `edits-home-<owner>.json` stay valid; existing worlds are preserved by
default; only new owners (or an explicit reset) get new terrain, so no player silently loses
their world.

## 7. Confidence table

| Claim | Status |
|---|---|
| `welcome.home_seed/home_terrain` is per-recipient, not current realm | verified (schema + captures) |
| Home world key is bound to the owner id | verified (two-account cross-visits E6/E7) |
| Own-home `joined.seed` equals `welcome.home_seed` | verified (both accounts) |
| Hall has null seed and no terrain | verified (E8) |
| Realm discriminants 0=home, 1=hall, 2=dimension | high confidence (tag order, dimension prefix, `/home` join); not a formal proof |
| Initial realm follows `progress.location`, own Home as fallback | high confidence from captures; code path not fully traced |
| Official seed derivation/storage | unknown - do not infer |
| `welcome.home_seed` consumer inside the client | unverified |

## 8. Evidence index

- Client binary: `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`, SHA256
  `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (verified).
- Welcome field blob `0x141f64e5e`; code ref `0x140633d78`.
- Realm tag blob `0x14220ff91`; Joined metadata `0x141f66312`; progress fields `0x141f94020`.
- Join/switch `sub_14029be80` (`0x14029be80`); `/home` action `sub_1402c1c80`, join call
  `0x1402c1cb6`; dispatch Home join `0x1402a8f37` (key check `0x1402a8f00`, discriminant write
  `0x1402a8f1e`); string clone `sub_141e5de00`.
- Progress serializer `sub_1409ff2c0` (location at `Progress+0x1a0`, ref `0x1409ff376`).
- Captures: `handshake.log:7`, `:60`; `session-20261212-224756.log:103,222`;
  `session-20261213-033138.log:170,282,10691,10803,31486,31599,40150,40265,16266`;
  `session-20261213-102929.log:14481`; `session-20261213-104500.log:17,107,166,226,24439`;
  `session-20261213-004531.log:9846`; `session-20261213-032639.log:2431`.
- Docs: `PROTOCOL.md:41-66`, `docs/WORLD.md:8-33`, `docs/WORLD.md:169-188`,
  `docs/SAVES.md` (progress payload keys).
- Prior 1207 notes: `.opencode-findings/home-command-1207.md`,
  `.opencode-findings/owner-identity-gates.md` (mirror gate unaffected; discriminant reading
  revised here).
