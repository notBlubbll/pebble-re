# Creative item delivery options for unmodified build 2026121207

Scope: can an unmodified 1207 client be given arbitrary items by a server, using only
wire messages? Static work on the installed 1207 binary
(`%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`, SHA256 `8ADE0046…535610`)
with Binary Ninja, plus re-decoding of the private official captures. No client or
server state was changed, no transaction was implemented, and no binary was modified.

## Executive summary

| Option | Status | Verdict |
|---|---|---|
| `creative_stack` as a grant | 1207: client self-grants, server can only accept/reject; no server-side grant message exists | **Not a delivery channel** |
| Ground items (`ground_news` → `take_ground_item` → `ground_taken`) | Official captures show the full round trip; decoded saves show the stack landing in inventory (+n per pickup) on 2026121204; 1207 schema confirmed in BN | **Only verified live server-only delivery path**, with limits below |
| `shop_grants` | 1207 schema recovered (`grants`, then `ShopGrant {grant,item,n}`); no captured instance; client effect not verified | **Unknown, do not use yet** |
| `progress` payload at join | Existing local server mechanism; inventory is server-authored and the client applies it | **Verified at join only**, replaces client inventory |

No path was found that lets a server *push* a creative stack into the client's live
inventory by itself. Ground items require the client to initiate the pickup, and the
shop-grant path is not proven.

## 1. `creative_stack` is client→server, not a grant

- The 1207 `ServerMessage` variant table has 132 entries at VA `0x142211400`
  (BN: `bn.xrefs` on that address; the tag matcher at `0x141130968` falls back to
  `sub_14073f170(..., &data_142211400, 0x84)`). It contains no `creative*` variant.
  `shop_grants` is index 68, `ground_news` 110, `ground_taken` 112.
- `creative_stack` is a client message (`{"type":"creative_stack","item":<u16>,
  "count":<n>}`), handled by the local server as an explicit error:
  `_re/server.py:544-547` ("Creative item grants are not implemented…"),
  covered by `_re/test_server_protocol.py:176-179`.
- Build 1207 restricts what the creative UI may request before sending
  (`PROTOCOL.md:167-174`). Captured on 1207:
  `_re/captures/session-20261213-105245.log:8590` and `:9012` sent item 45, count 64;
  the official server sent **no reply**. Decoded progress saves at
  `:8621` (10:56:39.815) and `:9022` (10:56:46.323) already contain id 45 ×64 and
  ×128: the **client** added the stacks, then told the server.
- On 2026121206, item 3 was sent (`session-20261213-050019.log:50123`) and the official
  server answered `session-20261213-050019.log:50132`:
  `{"type":"error","message":"That stack is unavailable in live creative mode."}`
  That is a rejection, not a grant.

Consequence: a server can refuse a creative stack, but cannot cause one to appear.
The only way this message helps a server is if the item is already in the client's
creative menu and the player takes it.

## 2. Ground items: the verified live path

Wire transaction observed in the official capture (anonymized; player/realm ids
replaced, stack ids kept):

```json
S>C {"type":"ground_news","realm":{"kind":"home","owner":"<realm>"},
     "items":[{"id":<entity>,"stack":{"id":5,"n":1},
               "p":[<x>,<y>,<z>],"v":[<vx>,<vy>,<vz>],
               "delay":0.016666604,"held":true,"max":64}],"gone":[]}
C>S {"type":"take_ground_item","realm":{"kind":"home","owner":"<realm>"},
     "request":1,"id":<entity>,"n":1,"lost":false}
S>C {"type":"ground_news","realm":{"kind":"home","owner":"<realm>"},
     "items":[],"gone":[<entity>]}
S>C {"type":"ground_taken","realm":{"kind":"home","owner":"<realm>"},
     "request":1,"id":<entity>,"stack":{"id":5,"n":1},"seq":40}
```

Evidence (`_re/captures/session-20261212-224756.log`, official, build 2026121204):
lines 1788 (ground_news), 1790 (take_ground_item), 1805 (ground_taken). The item
spawned at `[160.15,65.73,360.16]` while the player was at `[159.03,65.0,360.45]`
(~1 block), and the client took it 10 ms later. The client-generated `request` is
echoed by the server; `seq` is a per-realm monotonic sequence (39 → 40 here).

Inventory proof: reassembling the `save_progress` pages and gzip-decoding them
(scripts only, no files written) gives exact deltas in the same session
(`:1843`, `:2362`, `:2465`, `:2706`):

| Pickup (`ground_taken`) | Before | After | Delta |
|---|---|---|---|
| id 5, n 1 | 22:49:16.897 save | 22:49:18.330 save | id 5: 1 → 2 |
| id 3, n 1 | 22:49:18.330 | 22:49:30.339 | id 3: 7 → 8 |
| id 295, n 1 | 22:49:30.339 | 22:49:32.293 | id 295: 1 → 2 |
| id 599, n 3 | 22:49:32.293 | 22:49:37.451 | id 599: 2 → 5 |

That is four independent pickups with exactly the announced `n`, on an unmodified
official client. The only server work needed is authoritative ground-item state,
the `request` echo, and `seq`/gone bookkeeping.

1207 confirmation (static): `GroundTaken` field array at `0x142212d18` is
`realm, request, id, stack, seq`; `GroundItem` FIELDS at `0x142210c88` is
`id, stack, p, v, delay, held, max, carried` (deserializer `sub_14071aa00`);
`GroundStack` FIELDS at `0x142210bb0` is
`id, n, data, trim, mat, armor, surface, origin, cosmetic` (deserializer
`sub_140718760`). Optional stack fields may be omitted (the capture's minimal
`{"id":5,"n":1}` works).

Limits / unknowns:
- Creative-mode pickup was not cleanly verified. In the build-1207 creative
  session, five `ground_taken` of id 45 at 11:02:41 (`session-20261213-105245.log:28960-28970`)
  left the saved id-45 count at 128 (two full 64 stacks); id 183 counts did move
  (63→50→63) across throw/take. Whether this is a stack-limit rule or a creative-mode
  rule is **unverified**.
- The server must not fabricate `ground_taken`; the client initiates
  `take_ground_item`. Whether an unsolicited `ground_taken` is ignored is unverified.
- Ground delivery is a normal gameplay path, not a bypass: it respects inventory
  capacity and is saved by the client into progress.

## 3. `shop_grants`: schema known, behavior unknown

Recovered from 1207 with BN:
- Server tag index 68 (`shop_grants`, table `0x142211400`).
- Variant field array at `0x142212820`: `["grants"]`.
- `ShopGrant` fields at `0x142210530`: `["grant","item","n"]`, matched by
  `0x141133c20` (field index 0=`grant`, 1=`item`, 2=`n`; error path
  `0x141133c76`).
- `ShopView` fields at `0x142210598`: `pebbles, daily, products, said, claimed`;
  `ShopDaily` at `0x142210610`: `streak, next, day, ready, reward`.

So the wire shape is `{"type":"shop_grants","grants":[{"grant":…,"item":…,"n":…}]}`
(element vs single value and the type of `grant` not yet recovered). No capture
contains `shop_grants` (all official sessions only ever sent `shop_ask` with
`act:"Look"`/`"Daily"`, answered by `shop_state`).

Client-side hints only: the 1207 binary contains the shop texts
`"Shop: " … " delivered. Thank you!"` (`0x141f43ae3`, `0x141f43aec`) and
`"Shop: " … " is waiting for room in your inventory"` (`0x141f43b06`, `0x141f43b0e`),
referenced inside `sub_14029cba0` at `0x1402b5a19`/`0x1402b5a8c`. This suggests grants
do reach inventory (with a room check), but the function is too large for BN HLIL, so
the link from `ShopGrants` to that code is **not verified**. Treat `shop_grants` as
unknown until tested on a disposable profile.

## 4. Progress payload (existing, join-time)

`get_progress` → N × `progress` pages is how the local server already hands the client
its inventory (`_re/server.py:544-550`); `PEBBLE_GUEST_MIRROR` inserts
`{"id":500,"n":1,"data":0}` into an empty main slot (`_re/server.py:225-259`).
This is a verified server-only way to deliver items to an unmodified client at
join, but it replaces the client's inventory with the server's payload, so it is
only safe for a server-owned profile (and not a live grant).

## 5. Item numeric IDs

- The wire uses numeric stack ids (`{"id":<int>,"n":<int>}`), not the shop's string
  ids (`cosmetic:*`, `cape:*`, `item:*`).
- Verified numeric ids seen in official traffic: 3, 5, 45, 295, 339, 599, 600.
  Only id 500 has a confirmed name: **Magic Mirror** (`_re/server.py:240-247`,
  `PROTOCOL.md:160`).
- Full name→numeric mapping: **unknown / not recovered**. The client's item
  name table is a concatenated literal at `0x1422043f8` (e.g.
  `magic_mirrorMagic Mirror` at `0x142204be3`); its order did not yield a
  verifiable index mapping, so no creative item name can be safely translated to a
  numeric id from this analysis.
- For ground delivery, any id the client already accepts (e.g. 45, 5) is valid;
  sending an unregistered id is unverified and should be avoided.

## 6. Bottom line

- Safe, verified today: ground-item delivery for an item the player picks up
  (payload in §2), on a server that owns ground state; and join-time `progress`
  seeding for server-owned profiles.
- `creative_stack` cannot deliver items to the client; it is a client→server sync.
- `shop_grants` is the most promising direct grant, but its semantics are
  unverified; do not implement it speculatively.
- Creative item numeric IDs remain unknown beyond the wire ids listed above.
