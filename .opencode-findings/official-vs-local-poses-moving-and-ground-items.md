# Official-vs-local differences: `poses_moving` self entries and ground-item transactions

Scope: current transparent official gameplay traffic vs the local emulator, excluding the
chat-capability latch and chat portrait renderer (other agents own those). Research only; no
source edits, no restarts, no Binary Ninja use.

Evidence base (all private capture data is only summarised, never reproduced):

- `_re/captures/session-20261213-221215.jsonl` (private, 565 MB and growing): one fixed 128 MiB
  tail snapshot, one full-file pass over the size read at open, plus text scans of the paired
  `.log`. Two `welcome` frames exist in the session (same account reconnecting at 23:08), so all
  "own id" comparisons are hashed and attributed per connection epoch.
- `_re/server.py`, `PROTOCOL.md`, `_re/FINDINGS.md`, `_re/test_server_protocol.py`.
- Identities are hashed (`<own>`, `<peer-A>`), positions/yaw are quoted only as aggregate ranges,
  and no names, ids, chat, credentials or coordinates appear below.

## Executive summary

1. The official server sends `poses_moving` to **every member of the realm, including the
   sender**. The sender's own entry is a delayed echo of its own `pose_motion`: same position,
   same `motion` value, yaw equivalent modulo 2π wrapped into `[0, 2π)`, repeated at the server
   tick (~20 Hz) rather than once per client packet. The local server deliberately excludes the
   sender (`_re/server.py:464`), relays once per packet, and forwards raw yaw.
2. Ground items are the largest safe, evidence-backed gap: the official capture shows a complete
   in-memory transaction shape (`ground_news` + `ground_dropped`/`ground_taken`, a shared
   monotonic `seq`, and an explicit failure form `seq: 0, stack: null`). The local server answers
   `get_ground_items` with an empty list and logs every other ground packet as unhandled
   (`_re/server.py:930-931`, `_re/server.py:1151-1152`). A non-authoritative, in-memory,
   realm-scoped ledger can reproduce the observed wire behaviour without inventing item grants,
   persistence or save changes.
3. Secondary cosmetic differences (outfits streaming cadence, bulk `wearing`, native
   `join_leave`) are low priority and not worth risky changes.

## 1. `poses_moving` and the sender's own id

### Official behaviour observed

| property | observation (sanitized) |
|---|---|
| sender included | `<own>` id appears in 63 394 of 64 084 S>C `poses_moving` frames in epoch 1 and 34 419 of 36 695 in epoch 2; most exceptions are empty-array frames or the first seconds before join |
| batching | 1–3 players per packet; 821 packets contained `<own>` together with a peer id; all 721 three-player packets contained `<own>` |
| own entry is an echo | the `motion` value of an S>C entry matches a preceding C>S `pose_motion` in 19 796 of 19 846 entries; for the matched source packet, position was exactly equal in 20 620 of 20 620 |
| echo delay | source packet lag (in client packets) mostly 1–3 (counts 2: 7 634, 1: 4 873, 0: 3 447, 3: 1 379, 4: 229) |
| yaw | S>C yaw lies in `[0.027, 6.260]` rad while C>S yaw accumulates unbounded (tail range `[13.196, 23.602]`); every source-matched pair differs by an exact multiple of 2π (−4π: 17 291, −6π: 3 229, −2π: 100) |
| cadence | S>C ~19–20 frames/s over the session (100 777 frames in the whole log) vs C>S ~8/s in the tail (7 543 in 16.4 min), i.e. ~2.5 repeats per client update; `motion` repeats in runs between client packets |
| plain `poses` | rare: 11 frames in the whole session vs 100 777 `poses_moving` frames |

Interpretation: the realm pose stream is a server-tick resampling of the latest pose of each
realm member, broadcast to all of them. It is a pure relay (positions match the client's packet
exactly), not server-side movement simulation.

### Local behaviour

`broadcast_pose` relays to same-realm peers but skips the sender:

`_re/server.py:463-464`
```
        for ident, peer in list(SESSIONS.items()):
            if ident != state["id"] and peer.get("joined") and peer.get("realm") == state["realm"]:
```

The client pose is stored and relayed unchanged (raw yaw, one packet per received packet):

`_re/server.py:897-900`
```
                if isinstance(pos, list) and len(pos) == 3:
                    state["pos"] = pos
                    state["yaw"] = msg.get("yaw", 0.0)
                    broadcast_pose(state, motion)
```

Existing wire test asserts the peer receives it, but does not assert anything about the sender:

`_re/test_server_protocol.py:1128-1130`
```
                msg = same.until("poses_moving")
                self.assertEqual(msg["players"], [{"id": PLAYER, "position": [1.0, 2.0, 3.0], "yaw": 0.5}])
                self.assertEqual(msg["motions"], [motion])
```

Documented state of the relay (also does not mention sender exclusion):

`PROTOCOL.md:89-93`
```
- In a transparent 1207 sample, `pose_motion` carried `position`, `yaw` and a
  nonnegative `motion` value fitting in 64 bits, and `poses_moving` carried parallel
  `players` and `motions` arrays. The local server relays that shape to peers
  in the same realm; older `pose` messages still use `poses`. This relay has
  isolated wire tests but has not yet been tested between real local clients.
```

### Safe, evidence-backed changes

1. **Include the sender in the realm relay** (highest value, tiny change): send the same
   `poses_moving`/`poses` packet to `state` as well, or loop without the `ident != state["id"]`
   exclusion. No item, chat, save or file effect. Add a wire test asserting the sender receives
   its own entry; verify visually with a real local client (the client already receives its own
   entry from the official server, so it must tolerate it, but local prediction could still
   jitter).
2. **Wrap relayed yaw modulo 2π** (`yaw % math.tau`) at relay time only, keeping the raw value in
   state. Official S>C yaw is exactly in `[0, 2π)`; every observed difference is a multiple of 2π.
3. Optional, lower value: batch multiple realm players into one packet and send empty arrays on
   realm transitions. Official does this, but the client already handles single-entry packets.
4. Do **not** add a 20 Hz resampler yet: it is more threads/traffic and no client-visible need has
   been demonstrated. A single echo per client packet is a strict subset of official behaviour.

## 2. Ground items

### Official wire behaviour (private capture, sanitized schema)

Observed in the fixed tail and the session log (counts per message in the tail: 22
`take_ground_item`, 22 `ground_taken`, 38 `ground_news`, 5 `ground_dropped`,
3 `drop_ground_item`, 2 `mine_ground_item`, 2 `release_ground_items`,
1 `settle_ground_item`; `get_ground_items` appears at session start in hall and home).
`lost:true` was never observed.

Synthetic examples (placeholders, shapes only):

```json
C>S {"type":"drop_ground_item","realm":{...},"item":{"id":<u64>,"stack":{"id":<int>,"n":<int>},"p":[x,y,z],"v":[x,y,z],"delay":<num>,"held":<bool>,"max":<int>}}
S>C {"type":"ground_dropped","realm":{...},"id":<u64>,"seq":<n>}
S>C {"type":"ground_news","realm":{...},"items":[{"id":<u64>,"stack":{"id":<int>,"n":<int>},"p":[x,y,z],"v":[x,y,z],"delay":<num>,"max":<int>}],"gone":[]}
C>S {"type":"take_ground_item","realm":{...},"request":<int>,"id":<u64>,"n":<int>,"lost":false}
S>C {"type":"ground_news","realm":{...},"items":[],"gone":[<u64>]}
S>C {"type":"ground_taken","realm":{...},"request":<int>,"id":<u64>,"stack":{"id":<int>,"n":<int>},"seq":<n>}
S>C {"type":"ground_taken","realm":{...},"request":<int>,"id":<u64>,"stack":null,"seq":0}
C>S {"type":"get_ground_items","realm":{...},"after":null}
S>C {"type":"ground_items","realm":{...},"items":[],"next":null}
```

Invariants observed:

- `seq` is one realm-scoped monotonic counter shared by `ground_dropped` and successful
  `ground_taken` (consecutive values observed, e.g. 493–502). A rejected take uses `seq: 0`.
- Failure form is exactly `{"stack":null,"seq":0}` echoing the same `request` and `id`; there is
  no error code or message. A duplicate take after a success produced this form.
- `ground_news` carries `items` (new/updated entries) and `gone` (removed ground ids, u64). It may
  appear before or after the corresponding `ground_dropped`/`ground_taken`; do not rely on order.
- The server-allocated ground id is a u64 and equals the `item.id` supplied by the client on
  drop/mine (verified for sampled drops). It is independent of `stack.id` (item type): two ground
  entries shared one `stack.id`.
- Entry fields: `id`, `stack{id,n}`, `p`, `v`, `delay`, `max`, optional `held`. `settle_ground_item`
  and `release_ground_items` update the entry in place: `v`/`held` are removed and `p` changes.
- `get_ground_items` with `after:null` returned `items:[]`, `next:null` in the sampled cases.
  Non-empty pagination/cursor semantics were **not** observed.
- The acting client receives its own `ground_news`/`ground_dropped`/`ground_taken` (the capture
  has a single client connection and the responses echo its `request`), so actor inclusion is
  evidenced, not inferred.

### Local behaviour

`_re/server.py:930-931`
```
            elif t == "get_ground_items":
                send(c, {"type": "ground_items", "realm": realm, "items": [], "next": None})
```

All mutation packets fall through to:

`_re/server.py:1151-1152`
```
            else:
                log(f"  (unhandled {t})")
```

`PROTOCOL.md:122-124` already warns:
```
ordering, sequence-number and partial-pickup rules remain unverified. The local
server currently returns an empty list and does **not** implement item drop/pickup;
do not assume the examples constitute a working transaction.
```

### Safe implementation design (non-authoritative, in-memory)

Goal: reproduce observed wire semantics for items the server itself created from this session's
client payloads. No persistence, no item creation from nothing, no save writes.

- Per-realm ledger under the existing `lock`: `{ground_id: entry}`, `next_id`, `seq`, and a
  bounded size (e.g. 256 entries/realm) to resist abuse.
- On `drop_ground_item` / `throw_ground_item` / `mine_ground_item`: validate types only
  (`stack.id` int, `stack.n` int > 0, `p`/`v` lists of 3 finite numbers, optional `delay`/`max`
  numbers, `held` bool, cap `n`); allocate a fresh u64 `ground_id` server-side (never trust
  `item.id`), insert a copy, `seq += 1`, then send to every joined member of that realm
  (including the actor): `ground_dropped {realm,id,seq}` and `ground_news {realm,items:[entry],gone:[]}`.
- On `get_ground_items`: return entries for the requested realm, honouring `after:null` only;
  return `next:null` until a non-empty cursor is observed (do not invent a cursor format).
- On `take_ground_item`: under the lock, if the id exists, the realm matches and
  `n == entry.stack.n`, remove it, `seq += 1`, send `ground_news {gone:[id]}` and
  `ground_taken {request,id,stack,seq}` to the realm (including the actor). Otherwise send
  `ground_news {gone:[id]}` and `ground_taken {request,id,stack:null,seq:0}` and change nothing.
  For `n < stack.n` or `lost:true` (unobserved) do not guess: log and return the failure form.
- On `settle_ground_item` / `release_ground_items`: update existing entries (set `p`, remove
  `v`/`held`) and broadcast the updated entry via `ground_news`; ignore unknown ids.
- Keep the ledger in memory only; it dies with the process, so restarts cannot duplicate items.

Guardrails that satisfy the "no fabricated success/loss/duplication/save change" requirement:
never emit a success without removing a real ledger entry; never insert an entry except from a
client payload; never persist the ledger or touch progress files; run tests with a separate
`PEBBLE_SAVES` directory because the client can still save whatever it holds in inventory
(`_re/server.py` accepts client-saved inventory unchanged).

## 3. Other observed differences (secondary)

- **Outfits**: official streamed 5 877 single-player `outfits` entries over 38 distinct players
  (each repeated 150–388 times) in the 16-minute tail. Local sends a snapshot and live changes,
  batched up to 32 per packet (`_re/server.py:420-434`). Cosmetic only; leave unless bandwidth
  parity matters.
- **Wearing**: official S>C `wearing` packets list 5–8 players with `{id,cape}` (98 entries).
  Local sends only the viewer's gold cape at hello (`_re/server.py:865`). Cosmetic.
- **Join/leave notices**: official sends native `join_leave {name,joined}` plus optional
  `first`/`style` (25/3/2 in the tail). Local synthesises `styled_chat` notices instead
  (`_re/server.py:470-483`). `PROTOCOL.md:215-222` notes the native form was not visible in the
  local client, so this is low value.
- **Content/economy messages** (`shared_book`, `painting_shared`, `auction_board`) carry real
  user/economy data; do not fabricate them. `shop_ask`/`creative_stack` are correctly rejected
  or stubbed today (`_re/server.py:986-993`, `1068-1071`).
- **Simulation messages** (`living_mobs`, `clock`, `block_damage`, `mob_fell`, `vitals`,
  `milestone`, `find_bottle`) are covered only partially by `PEBBLE_SYNC_SIM`; they need decoded
  semantics before any relay change.

## Prioritized actionable steps

1. **P0 – poses self-inclusion + yaw wrap** in `broadcast_pose`/the pose handler; add a wire
   test that the sender receives its own `poses_moving`; verify in a real local client. Small,
   isolated, no save/item/chat impact.
2. **P1 – ground ledger** (drop/mine insert, `get_ground_items` listing, take success/failure with
   the exact observed forms, actor included, realm-scoped, in-memory, bounded). Add wire tests
   for: success removes the entry; duplicate take returns `seq:0, stack:null`; unknown id changes
   nothing; counts never increase except from a client drop.
3. **P2 – settle/release updates** and `ground_items` pagination once a non-empty cursor is
   observed in a future capture.
4. **P3 – cosmetic parity** (outfits cadence, bulk `wearing`, native `join_leave`) only if a real
   client test shows a visible benefit.
5. **Do not implement**: auction/shop/painting/creative grants, ground-item persistence, or any
   ground-item auto-spawn at login.

## Remaining uncertainties

- Whether the official own-id entry is a deliberate broadcast to the sender or a separate
  self-echo; the observable is identical with one client.
- Whether the local client consumes its own `poses_moving` entry (needs a real-client test);
  tick rate is estimated at ~20 Hz, not confirmed by a protocol constant.
- Ground rules still unverified: partial pickup (`n < stack.n`), `lost:true`, distance/reach and
  authority checks, rejection reasons (only `seq:0, stack:null` is observed), non-empty
  `ground_items` cursor format, and whether ground items persist across reconnects officially.
- The local server is not inventory-authoritative, so a ground ledger is a testing aid, not a
  secure item economy.
