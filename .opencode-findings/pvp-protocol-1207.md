# PvP protocol of installed build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(the repo's `Pebble.exe` is the older 2026121206 build, `7749E10C...`).
Method: Binary Ninja 5.3 headless (bn plugin), plus sanitized shape scans over the
private captures (key names and value types only - no values, ids or names are
reproduced here).

## Executive summary

- The receiver packets are **`player_hurt`** (`ServerMessage::PlayerHurt`, server
  variant index **100**) and **`player_slain`** (`ServerMessage::PlayerSlain`,
  index **101**).
- `player_hurt` is a 3-field message: `realm`, `by`, `hit`.
- `player_slain` is a 2-field message: `victim`, `by`.
- `hit` is the 4-field `Hit` struct: `damage` and `from` are **required**;
  `ranged` and `effect` are **optional** (serde default).
- `by`/`target`/`victim` are 32-hex player ids; `from` is a 3-float position.
  In every captured `player_hurt`, `realm` equalled the client's current realm,
  and the `hit` did not match the client's own last outgoing hit - consistent
  with `player_hurt` being the victim-side notification (`by` = attacker).
- No client-side game-mode/PvP permission check was found in the health-damage
  application code; the client appears to apply received damage itself. The
  official server therefore owns PvP eligibility. Exact official rules are
  **not** established from this binary.

## Wire shapes

Shapes below are structural only (captured keys and value types).

Client -> server, `player_hit` (captures `_re/captures/session-20261213-104500.log:7451,7460,7480,11365`;
`session-20261213-102929.log:23140`; `session-20261213-025903.log:25459`):

```json
{"type":"player_hit","target":"<player-id>","hit":{"damage":<int>,"from":[<float>,<float>,<float>],"ranged":<bool optional>}}
```

Server -> client, `player_hurt` (captures `session-20261213-104500.log:10850`;
`session-20261213-102929.log:19325,19334,19351,23728`;
`session-20261213-025903.log:60718`):

```json
{"type":"player_hurt","realm":{"kind":"<realm-kind>","owner"|"key":"<id>"},"by":"<player-id>","hit":{"damage":<int>,"from":[<float>,<float>,<float>],"ranged":<bool optional>}}
```

Server -> client, `player_slain` (no capture observed; recovered from the binary):

```json
{"type":"player_slain","victim":"<player-id>","by":"<player-id>"}
```

Field order in JSON is not significant: the client is serde-based and matches
map keys by name; the tag is the `type` field (internally tagged enum). Emit
`type` first to match the official server.

## Binary evidence (build 2026121207)

Message catalog:

- Server tag-name blob at `0x142210e70` (`welcomejoined...`); the parallel
  `{ptr,len}` entry array is at `0x142211400` (132 entries, `mov r9d, 0x84` in
  the tag resolver call at `0x14113096f`).
- `player_hurt` entry index 100: name `0x1422112b4` len 11.
- `player_slain` entry index 101: name `0x1422112bf` len 12.
- Tag string -> enum discriminant resolver: `sub_14112f6e0`
  (server tag table passed at `0x141130968`).

`player_hurt` (`ServerMessage::PlayerHurt`, 3 fields):

- serde expecting string `"struct variant ServerMessage::PlayerHurt with 3 elements"`
  at `0x141f65b50` (entry `0x141f65b88`).
- Field-name comparisons in the variant deserializer (`sub_140677100`):
  `realm` (len 5) `0x1406774ef`, `by` (len 2) `0x1406774e5`, `hit` (len 3)
  `0x140677655`.
- Field indices in the field visitor: `realm`=0, `by`=1, `hit`=2
  (`by` compare at `0x1406778d8`, `hit` at `0x1406779xx`, `realm` at
  `0x140677a..`; the `hit` value is decoded by `sub_140619150`, the `Hit`
  deserializer).
- `hit` is the same `Hit` type as in `player_hit`.

`player_slain` (`ServerMessage::PlayerSlain`, 2 fields):

- serde expecting string `"struct variant ServerMessage::PlayerSlain with 2 elements"`
  at `0x141f65b98` (entry `0x141f65bd8`).
- Deserializer `sub_14067846c`; field-name compare for `victim`
  (`cmp r8, 0x6`; `xor eax, dword [0x142212888]` = "vict", `xor cx, word
  [0x14221288c]` = "im") at `0x1406788ce`; compare for `by`
  (`cmp ax, word [0x142212028]` = "by") at `0x140678a0d`.
- Both fields are consumed as required map fields; a third field is rejected
  (`if (r14 != 2)`).

`Hit` (4 fields, shared by `player_hit` and `player_hurt`):

- serde expecting string `"struct Hit with 4 elements"` at `0x141f63938`
  (entry `0x141f63958`, referenced at `0x14061984a`).
- Deserializer `sub_140619150`. Field names: `damage`, `from`, `ranged`,
  `effect` (comparisons in the string-content case, `0x1406198xx`:
  `damage`=index 0, `from`=index 1, `ranged`=index 2, `effect`=index 3).
- Requiredness is explicit in the HLIL: after the map loop, a missing
  `damage` errors (`if ((var_12c_1.b & 1) == 0) break`), then a missing `from`
  errors (`if ((var_c0_1.b & 1) == 0)` -> error with `"from"`); `ranged` and
  `effect` are defaulted when absent (`if (var_110_1 == 2) rax_39 = 0;
  if (var_18c_1 == 2) rcx_29 = 0`) and stored in the output struct.
- A second `Hit` serializer at `0x140613d50` compares the same four field names
  (`0x140613d6e` damage, `0x140613d91` from, `0x140613db6` ranged,
  `0x140613dda` effect) and skips the optional ones when unset.

Related client code:

- Source-module panic paths present in this build: `src/multiplayer/pvp.rs`
  (`0x141f31b48`), `src/multiplayer/health.rs` (`0x141f94d2c`,
  `0x141fc826e`), `src/multiplayer/remote_gear.rs` (`0x141f45265`).
- Death message template `"<color> was slain by <color>"` at `0x141f3c770`.
- Local damage application function `sub_1401fe480` (0x1401fe480):
  - damage argument is `arg2`, subtracted from health at `[this+0xe67c]`
    unconditionally (HLIL line `*(r15_1 + 0xe67c) -= rbp_1`).
  - early-out only on death flag `[this+0xe6e2] != 0` or hurt cooldown
    `[this+0xe684] > 0`; the cooldown is set to 0.5 after a hit
    (`*(r15_1 + 0xe684) = 0x3f000000`).
  - game-mode values are `u16` in the range `0x281..0x283` at several slots
    (`[this+0x6e3e]`, `+0x6e5e`, `+0x6e7e`, `+0x6e9e + 0x20*idx`); those checks
    select the hurt-sound path / pitch, they do **not** gate the health
    subtraction above.
  - on health <= 0 it clamps health to 0, sets `[this+0xe6e2] = 1` (dead) and
    builds the death screen data.
- `_re/server.py` currently has no `player_hit`, `player_hurt` or `player_slain`
  branch (grep: no matches). It only handles the client's `died`/`respawned`
  (`_re/server.py:749-754`) and announces a death through `styled_chat`
  (`_re/server.py:369`).

## Semantics verified from captures (aggregate only)

Across the three capture files containing PvP frames:

- `target` and `by` are 32-hex player ids from the session roster (not names).
- `hit.from` is always a 3-element numeric array; `hit.damage` is an integer.
- `ranged` appears on some hits (both directions) and is absent on others;
  `effect` never appeared.
- Every captured `player_hurt` carried a realm whose kind matched the client's
  current realm (observed `home` and `dimension`), and its realm/owner/key
  components equalled the current realm's.
- For every captured `player_hurt`, `hit.from` and `hit.damage` differed from
  the client's most recent outgoing `player_hit`, i.e. it is not an echo of the
  client's own hit. The client acts as victim in those frames; in others it is
  the sender of `player_hit`, so one client both deals and receives PvP.

## Eligibility / gating

Verified:

- The client does not validate PvP permission when applying local damage in
  `sub_1401fe480`: there is no creative/spectator early-out there; the only
  guards are death state and the 0.5 s hurt cooldown.
- `player_hurt` carries the realm, so a receiving client can associate the
  damage with a realm, but whether it discards hurts from another realm is
  **unverified**.
- The client can send `player_hit` while the official server accepts it; the
  official server is the authority that decides whether damage is applied
  (no PvP permission state is visible in the client message itself).

Unverified / not established:

- Whether the official server rejects `player_hit` in creative/spectator, or
  between different realms, or applies distance/line-of-sight checks. No
  server binary exists and no capture shows a rejection.
- Whether a creative-mode client ignores `player_hurt`. The mode slots are
  checked only around sound selection in `sub_1401fe480`.
- Whether `player_hurt` is also sent to the attacker, or to other nearby
  players. The captures are single-connection; only the victim-side receipt is
  proven.
- Exact Rust types of `victim`/`by` in `player_slain` (id-string domain; the
  concrete type was not recovered).

## Protocol evidence needed for a safe server implementation

Minimum safe contract for `_re/server.py` (server-authoritative):

1. On `player_hit` from a joined client:
   - require `target` to be a currently connected, joined player id, not the
     sender;
   - require sender and target to be in the same realm (compare the realm the
     server tracks, not a client-supplied one);
   - reject when sender or target is dead, when the sender is in
     creative/spectator (policy), or when the target is in creative/spectator
     (policy) - these are server policies, not client-verified rules;
   - clamp `hit.damage` to a sane positive range and enforce a per-player
     cooldown; do not trust `hit.from` - recompute the attacker position
     server-side (it is only a vector for knockback/effect direction).
2. Maintain server-side health per player (the client does not send its
   health; it sends `died`/`respawned` only after the client-side death).
3. Send to the victim:
   `{"type":"player_hurt","realm":<victim realm>,"by":<attacker id>,
   "hit":{"damage":<validated int>,"from":[x,y,z]}}` and include `ranged`
   only when the server has validated the attack kind. Never echo the
   attacker's raw `hit` object (the optional `effect` field is opaque and
   unvalidated).
4. If health reaches 0, send `player_slain` with `victim` and `by` (both ids),
   then rely on the victim client's `died`/`respawned` flow (already handled
   locally) and reset server health on `respawned`.
5. Rate-limit and log rejections; a malicious client can otherwise claim
   arbitrary damage ids/values.

## Gaps

- No official-server captures of `player_slain` and no capture of a rejected
  `player_hit`, so the server's acceptance rules and `player_slain` trigger
  conditions remain inferred.
- The `effect` field of `Hit` is optional and opaque; its type was not
  recovered.
- Client-side realm/creative filtering of `player_hurt` could not be proven
  statically in this pass.
