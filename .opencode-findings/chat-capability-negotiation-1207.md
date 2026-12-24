# Chat-capability latch (`app+0x6215` / PBCHST v4): version negotiation and non-JSON state (build 2026121207)

Target: unmodified installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(PE image base `0x140000000`). Static only: read-only PE/capstone scans of that exe, plus
sanitized metadata (type names, booleans, version/build numbers only) parsed from private
capture logs. Nothing was patched, no client/server/proxy capture was modified, no Pebble
process was started. No names, ids, tokens, message text or appearance values are reproduced.

This file adds to `chat-channel-selection.md`, `chat-channels-deep-dive.md`,
`chat-capability-producer-1207.md` and `chat-channels-ui-wire-1207-followup.md`; prior facts are
only restated where the new evidence touches them.

## Executive summary

1. **The latch chain is fully proven and single-path:** send branch reads
   `[app+0x6215]` (`0x14003fd6f`); the only writer is the PBCHST-v4 dispatch arm
   (`0x1402acb6c`/`0x1402acb71`); the only branch to that arm is `je` after
   `cmp rax, 0x5042434853540004` (`0x1402a8cfa`/`0x1402a8ced`). No other branch/call in
   `.text` targets the arm.
2. **`welcome.version` is NOT the discriminator.** Every recorded connection, official and
   local, has `hello.version = 4`, `build = 2026121207` (for 1207 clients) and
   `welcome.version = 4`; the official and local `welcome` objects have the identical key set
   `{type, version, player, reconnect, home_seed, home_terrain, mirror}`. A version-negotiation
   difference at the welcome level is ruled out by the captures.
3. **`hello.reconnect` / `invite` do not determine the chat variant either.** Per-connection
   metadata: resumed (reconnect token) and fresh (invite ticket) 1207 connections both sent
   plain `chat` in local sessions, and a fresh-invite connection sent the only local
   `channel_chat`; official transparent 1207 sessions that sent `channel_chat` include both
   resumed and (in one no-chat session) fresh connections.
4. **`welcome.mirror` is ruled out as a gate.** Official server always sends `mirror:false`;
   the local server default is `mirror:true`. But the only local `channel_chat` happened in a
   `mirror:true` session, and plain-`chat` sessions also had `mirror:true`. Not a
   discriminator (it remains a fidelity difference worth aligning).
5. **The official/local chat-message sets differ in exactly the chat-relevant way already
   suspected:** official `styled_chat` always carries `look`; local `styled_chat` never did
   (because the local client never reported a look), and official sessions additionally
   contain `player_head_look` and `join_leave`, which local sessions do not. These are
   correlations, not proof.
6. **Static search for the PBCHST-v4 producer is exhausted:** exact-immediate, split-store,
   PB-base arithmetic/OR, index-register combination, and all 200+ enqueue call sites were
   scanned. No code path constructs the id. The producer is therefore data-driven or
   dynamic (runtime-computed), and only a runtime breakpoint can identify it.
7. **The latch is per client process and monotonic**, so any server-side test must start a
   fresh client process; a resumed connection inherits the latch from earlier connections
   (`chat-channels-ui-wire-1207-followup.md:34-38`).

## 1. Latch chain (re-verified, new branch scan)

Consumer compare in the tag-`0x48` chain:

```
0x1402a8ced  movabs rcx, 0x5042434853540004
0x1402a8cf7  cmp rax, rcx
0x1402a8cfa  je 0x1402acb6c
0x1402acb6c  mov rax, qword ptr [rsp + 0x70]
0x1402acb71  mov byte ptr [rax + 0x6215], 1
```

Tag dispatch is `movzx eax, byte ptr [rsp+0x230]` / `cmp rax, 0x81` / jump table
(`0x1402a6fbe-0x1402a6fe4`); table 1 entry for tag `0x48` is `0x1402a8fc0`, i.e. the PBCHST-v4
compare is reached from tag-`0x48` records (consistent with the baseline batch, which enqueues
tag `0x48`). New scan of all `E8`/`E9`/`0F8x` rel32 in `.text` targeting `0x1402acb6c` finds
exactly one reference: `jcc84` at `0x1402a8cfa`. Targeting the compare itself: none.

## 2. PB id encoding observations

Ids are `u48 ASCII << 16 | u16` (e.g. `PBCHST` v4 = `0x5042434853540004`). New evidence that
the low 16 bits behave like a **field/feature bitmask** rather than a plain incrementing
version (inference):

- The baseline batch enqueues `PBSTOP` v3, then `PBSTOP` v0x100 (`0x1402c2531 lea rax,[rdi+0xfd]`),
  and the consumer chain compares `PBSTOP` v0xff (`0x1402a616b`), v4 and v5. `0xff` is a
  natural all-bits value, and `0x100` is a single high bit.
- `PBOUTF` is consumed as v4, v5 and v6 (`0x1402a9918`, `0x1402a98f2`, `0x1402aa4e5`) and
  `PBOPER` as v5/v6 - combinations of bits fit these as well as sequential versions.

Under that reading `PBCHST` v3 = bits 0+1 (baseline) and v4 = bit 2 (the upgrade). This does
not change any conclusion below; it explains why the client can hold several "versions" of one
feature code at once.

The same single PBCHST-v4 compare exists in the older 2026121203 build in the repo root
(`0x1402a8045`, and `channel_chat` is present there too), so the mechanism predates 1207.

## 3. Baseline grants v3 only

`0x1402c24e0` (called on reset paths) enqueues the baseline capability set with tag `0x48`.
`PBCHST` v3 is built as `PBCHBA` v3 + `0x11130000` (`0x1402c267c`, `0x1402c28ba`) and enqueued
at `0x1402c28d7`; no v4 is built there. A 400-byte symbolic scan from every `movabs` PB base in
`.text` (115 sites), applying `mov/lea/add/sub/or/xor/and/shl/shr` and register propagation, reaches
`0x5042434853540004` only from the compare site itself. A raw 8-byte scan finds PBCHST v0/v1/v3
nowhere and v4 only at the compare immediate (`0x1402a8cef`).

## 4. Version-negotiation negatives (sanitized metadata)

Aggregated from all readable capture logs (`_re/captures/session-*.log`,
`_re/local-profile/**/*.log`), printing only direction/type/version/build/booleans:

| Signal | Official server | Local server |
|---|---|---|
| `hello.version` | 4 | 4 |
| `hello.build` | 2026121207 (1207 clients) | 2026121207 |
| `welcome.version` | 4 | 4 |
| `welcome` key set | `home_seed, home_terrain, mirror, player, reconnect, type, version` | identical |
| `welcome.mirror` | always `false` | `true` by default (`server.py:38`, `:849`) |
| chat variant sent | `channel_chat` for every captured 1207 send | plain `chat` in almost all sessions |

Also ruled out:

- **Login response:** `/api/game-login` returns exactly `{username, ticket}` and the ticket is
  only validated as `pb_`+64 hex - no feature/version field
  (`auth-login-current.md:95-108`).
- **Server advertisement build:** the installed `assets/shared-server.json` is
  `{"name": "Pebble Official", "address": "tls://pebbleworlds.com:28443", "website":
  "https://pebbleworlds.com", "build": 2026121207}` - it matches the client build, and both
  official and local runs use the same installed client tree.
- **Reconnect/invite state:** see executive summary item 3.

## 5. Official vs local message-set differences (type names only)

One transparent official 1207 session (`session-20261213-110424.log`) vs one local 1207
session (`server-20261213-224314-198036.log`), counts of `S>C` types:

- Official only (in this sample): `player_head_look` (55), `poses_moving` (2454),
  `join_leave` (14), `painting_shared`, `leaderboard`, `shop_state`, `preview_clock`,
  `realm_peek`, `realm_props`, `vehicles`, `dimension_entries`, `auction_board`, `chests`,
  `ground_*`, `grave_owned`, `progress`, `outfits` (528).
- Local only: `game_mode`, `blocks_changed`, `error`.
- Both: `styled_chat` (official 15 with `look` on every one; local 3, `look` on none),
  `welcome`, `friends`, `roster`, `poses`, `name_styles`, `wearing`, `joined`, `operator`,
  `shared_book`, `recent_paintings`, `realms`, `dimension_directory`, `progress_saved`, `pong`.

The `outfits` volume difference is notable: the official server broadcasts appearance
constantly; the local server sent 11. The client's own look is what `channel_chat.look`
carries, and in these local sessions the client never sent a look (`outfit`/`publish_head_look`
counts 0).

## 6. Why a static answer is exhausted

Negative results now cover: exact 64-bit immediates; 32-bit split stores; every `movabs` PB
base with straight-line arithmetic including `or`; combination with unknown index registers;
and per-call-site id-store analysis for the enqueue function. The id is never materialized
statically. Consistent with the arm consuming no payload and with `0x6215` being monotonic,
the most likely shape is a runtime lookup/negotiation whose input comes from server-driven
state - but no JSON field in `welcome`, `hello`, login or the shared-server file carries it,
so the input is either a message shape/sequence the local server does not reproduce, or
internal state that persists across connections.

## 7. Actionable server-side experiments (no code changed here)

Each experiment must start with a **fresh client process** (the latch survives reconnects).
The observable is the `type` of the first ordinary chat the client sends (`channel_chat` vs
`chat`), plus whether the client sends `outfit`/`publish_head_look`.

1. **Make the client's look known, then echo it.** The local server already stores a look from
   `channel_chat`, `outfit` or `publish_head_look` and includes it in `styled_chat`
   (`_re/server.py:634-651`, `:1128-1147`). In local sessions the client never reported one,
   so no echo ever had `look`. Test: have the client publish a head look / send an outfit
   first, then verify the server's `styled_chat` echoes carry `look`, and observe the next
   chat type.
2. **Implement the head-look exchange as the official server does.** Answer
   `get_player_head_look` with `player_head_look {owner, look}` and support
   `publish_head_look`; the official client performs this exchange dozens of times per
   session and the local client did not once.
3. **Send `join_leave` for join/leave notices instead of styled_chat text notices**, matching
   the official message family. The client has a dedicated notice formatter for it
   (`chat-channels-ui-wire-1207-followup.md:138-155`).
4. **Align `welcome.mirror` to `false`** for fidelity (not shown to gate chat, but it is the
   one welcome-value difference; the `mirror:true` channel_chat observation argues against it
   being the gate).
5. **Broadcast `outfits` like the official server** so appearance state converges.

Recommended test record per run: client build, fresh/resumed, welcome key set, first S>C
`styled_chat` whether `look` present, whether `player_head_look`/`join_leave` arrived, first
C>S chat variant. Treat `chat` vs `channel_chat` as the only binary outcome.

## 8. Decisive dynamic verification (shortest remaining path)

Attach a debugger to the running 1207 client (no patching): write breakpoint on
`0x1402acb71` and read breakpoint on `0x14003fd6f`. At the write, `rax` at `0x1402a8cf7`
holds the matching id and the record under dispatch is at `[rsp+0x70]`-relative state; the
call stack identifies the producer that enqueued it through `0x1411a1a70`. This directly
answers the question the static scans cannot.

## 9. Uncertainty

- `unverified`: the producer of PBCHST v4 and the server behaviour that triggers it. The
  look-echo hypothesis is a correlation, not proof; the one local `channel_chat` happened with
  no `look` ever sent by that server.
- `unverified`: whether the low 16 bits are a bitmask or a version; both fit the data.
- Connection attribution in merged local logs is by `accept` ordering and may misassign
  interleaved frames; the single local `channel_chat` could belong to either connection.
- One 1207 official connection (`session-20261213-104500.log`, fresh invite) sent no chat at
  all, so "official always channel_chat" is a statement about chat sends, not connections.
- TLS vs plain TCP is a remaining non-JSON difference (official is `tls://`, local tests were
  plain), but the observed local `channel_chat` argues it is not a hard requirement; not
  proven either way.

## 10. Reproducibility

- Latch: `0x1402a8ced`, `0x1402a8cfa`, `0x1402acb6c`, `0x1402acb71`, `0x14003fd6f`;
  dispatch `0x1402a6fbe`, table `0x141f2d018` (tag `0x48` -> `0x1402a8fc0`).
- Baseline: `0x1402c24e0`-`0x1402c2ef2`, PBCHST v3 at `0x1402c28ba`/`0x1402c28d7`.
- PB id scan: raw `movabs` (`48 B8+r` with imm high bytes `0x5042`) plus symbolic forward
  simulation over 400-byte windows; exact/split immediate searches over `.text`.
- Capture metadata: only `type`, `version`, `build`, `mirror`, key names and boolean presence
  were parsed; text/name/id/token/appearance values were never printed.
