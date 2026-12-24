# Shop protocol static findings — Pebble.exe (updated binary)

Date: 2026-12-13. Target: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\Pebble.exe`,
SHA256 `7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA`
(verified with `Get-FileHash`, matches the root hash given in the task).

## Executive summary

- **Verified from the binary's serde metadata**: client `shop_ask` carries a field
  `act`; server `shop_grants` carries `grants`; server `shop_state` carries `view`.
- **Verified struct shapes**: `ShopGrant` = 3 elements, `ShopView` = 5 elements,
  `ShopDaily` = 5 elements, `ShopProduct` = 10 elements.
- **Verified field names** (adjacent serde string runs): `ShopView`: `pebbles`,
  `daily`, `products`, `said`, `claimed`; `ShopDaily`: `streak`, `next`, `day`,
  `ready`, `reward`; `ShopProduct`: `cost`, `bundle`, `name`, `group`, `new`
  (5 of 10); `ShopGrant`: `grant` (1 of 3).
- **Verified embedded catalogue**: `shop-items.json` is embedded at file offset
  `0x1f2fdd6`–`0x1f322d0` in this build (the old docs cite `0x1f2997d` for the
  previous SHA). It parses as JSON with keys `about`, `currency`, `page`,
  `products`; product grants are `{ "item": ..., "n": ... }`.
- **Not verified / speculation**: the exact `act` variant set and order
  (`Look`, `Buy`, `Daily` are strongly suggested; `product` is probably a field
  of the `Buy` variant), the remaining `ShopGrant`/`ShopProduct` field names, and
  all serialization function addresses. No decompilation completed.

## Method and interruption

1. PE/string inspection with Python (`_re/shop_probe.py`): section-aware
   file-offset → printable-run extraction, plus JSON recovery of the embedded
   `shop-items.json`.
2. Binary Ninja headless via `_re/bnlib.py` (`_re/shop_bn.py`) was started to
   resolve code xrefs and decompile the shop serializers, and a full-.text
   capstone xref scan (`_re/shop_xrefs.py`) was started in parallel.
3. **Both long-running jobs were stopped when C: filled up** (per the user's
   urgent instruction). They produced no usable output. No large files were
   written; no existing files were modified. `server.py` was only read.

## Evidence (file offsets are into Pebble.exe)

### 1. `shop_ask` client message: field `act`

`Pebble.exe@0x1f87d56` (client message tag table, verbatim run):

```
...dungeonmsgshop_askactbound_returnblock_damageatamountblock_motionpebble_showerlookup_dimensionsnamesinternally tagged enum ServerMessage...
```

`shop_ask` is immediately followed by `act`, matching `PROTOCOL.md:136`
(`msg shop_ask act bound_return ...`) and the local server's read of
`msg.get("act")` (`_re/server.py:287`).

### 2. `shop_state` and `shop_grants` server messages

`Pebble.exe@0x1f89474` (server tag table):

```
...supporter_direct_chatsupporter_rewardshop_grantsshop_statetier_capedeath_notice...
```

`Pebble.exe@0x1f62600` and `@0x1f62650` (serde variant metadata):

```
grantsstruct variant ServerMessage::ShopGrants with 1 element
viewstruct variant ServerMessage::ShopState with 1 element
```

So the wire shapes are `{"type":"shop_grants","grants":[...]}` and
`{"type":"shop_state","view":{...}}` (field-to-variant assignment is explicit
here, not inferred).

### 3. Shop struct shapes

`Pebble.exe@0x1f605c0` onward:

```
grantstruct ShopGrant with 3 elements
struct ShopView with 5 elements
struct ShopDaily with 5 elements
costbundlenamesgroupnewstruct ShopProduct with 10 elements
```

### 4. Shop field-name runs

`Pebble.exe@0x1f60032` (merged struct field run):

```
...itemspebblesdailyproductssaidclaimedstreaknextdayreadyreward...
```

`Pebble.exe@0x1f88500` / `@0x1f88540` / `@0x1f885c8` / `@0x1f88640`:

```
ShopGrantgrant
LookBuyproductDailyShopViewdailyproductssaidclaimed
ShopDailystreaknextdayreadyreward
ShopProductcostbundlegroupnew
```

Strongly indicated (serde ordering, not code-verified): `ShopView` fields are
`pebbles`, `daily`, `products`, `said`, `claimed`; `ShopDaily` fields are
`streak`, `next`, `day`, `ready`, `reward`. This matches the local server's
shape at `_re/server.py:290-293` (which was written from earlier captures, not
from this analysis).

### 5. Embedded `shop-items.json`

Recovered from `Pebble.exe@0x1f2fdd6`–`0x1f322d0` (contiguous JSON; parsed
successfully). Top-level keys: `about`, `currency`, `page`, `products`.
Representative product (cosmetic):

```
"id": "santa_hat",
"name": "Santa Hat",
"group": "Christmas",
"fits": "any helmet",
"about": "...",
"image": "/assets/shop/santa_hat.png",
"grants": [ { "item": "cosmetic:santa_hat", "n": 1 } ],
"until": "2027-01-06",
"cost": 200,
"spin": "/assets/shop/spin/santa_hat.png",
"new": true
```

Membership/coin products instead use `kind`, `price`, `coins`, `kofi`.
`docs/ITEMS.md:54-55` already notes `item` and `n` in grants and gives
`"n": 1`, `:78154`, etc. from the previous binary's strings; those grant
schemas are re-confirmed here in the current build.

## Verified vs speculation

| Claim | Status |
|---|---|
| `shop_ask` has field `act` | **verified** (`0x1f87d56`) |
| `shop_grants` has field `grants`; `shop_state` has field `view` | **verified** (`0x1f62600`, `0x1f62650`) |
| `ShopView`=5, `ShopDaily`=5, `ShopProduct`=10, `ShopGrant`=3 elements | **verified** (`0x1f605c0`+) |
| `ShopView`/`ShopDaily` field names | **strongly indicated** by serde string runs (`0x1f60032`, `0x1f88540`) |
| `ShopProduct` has `cost`, `bundle`, `name`, `group`, `new` | **verified names**, remaining 5 fields unverified |
| `ShopGrant` has a `grant` field | **verified name**, other 2 fields unverified |
| `act` variants are `Look`, `Buy`, `Daily` and `Buy` carries `product` | **speculation** from `LookBuyproductDaily` (`0x1f88540`); not code-verified |
| Wire `ShopProduct` equals the JSON catalogue product | **speculation**; the JSON is the static catalogue, the 10-element wire struct is separate |
| `ShopGrant` third field is `data`/stack metadata | **speculation**; JSON grants only have `item` + `n` |

## Gaps / next steps

- `unverified: exact ShopAct enum variant names, discriminants and payload fields`
- `unverified: full ShopGrant, ShopProduct and ShopView field lists`
- `unverified: serialization/deserialization function addresses and match code`

A short targeted pass (not a full decompilation) would resolve these: scan
`.text` for RIP-relative references to the string VAs above, map hits through
`.pdata`, then decompile only those functions with `_re/bnlib.py`. That is the
natural next step once disk space is stable.

## Files touched

- Created: `_re/shop_probe.py`, `_re/shop_bn.py`, `_re/shop_xrefs.py`
  (analysis scripts only; no binary replacement, no server.py edit).
- No shop decompilation output files were produced before the jobs were stopped.
