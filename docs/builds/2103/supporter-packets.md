# Build 2103 - supporter ("premium" / Ko-fi) packets

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-22 (Binary Ninja
> 5.3.9757, headless; `_re/rust_source_map.json` for module labels).

How the client learns that an account is a supporter, what the official server
sends, and what the client does with it. Everything here is static evidence
(tag table, serde `(ptr,len)` field tables, Debug labels, the embedded shop
catalogue) unless marked *captured* or *verified in game*.

## 1. Where the vocabulary lives

| item | VA |
|---|---|
| `ServerMessage` tag table (190 `(ptr,len)` entries) | `0x142e2da98` |
| `ServerMessage` tag pool | `0x142e2d288` |
| `ServerMessage` Debug labels (`struct variant ServerMessage::X`) | `0x142e3e0a0`-ish |
| Supporter reward names (display) | `0x142ed93cc` |
| Ko-fi page benefits (`holds the rest`, `on your back`, `never breaks`, `set it on show`, `in chat`) | `0x142dddad1` |
| `shop-items.json` (embedded catalogue, supporter membership entry) | `0x142dc5800`- |

Method: the tag table is the ordered `(ptr,len)` array right after the tag
pool; decoding it with the pool reproduces the documented 1602 list plus the
new tags. The 2103 tag indices (0-based) around the supporter block are (the same as
2001's 190-entry table):

```
 88 chat                 93 supporter_direct_chat    98 gold_bag
 89 supporter_chat       94 supporter_reward         99 gear_versions
 90 styled_chat          95 shop_grants              100 gear_claim
 91 name_styles          96 player_card              101 recalled_item
 92 join_leave           97 shop_state               102 tier_cape
                                                    103 wearing
                                                    104 direct_chat
                                                    105 mailbox
```

## 2. Frame table

Element counts come from the serde Debug labels (`struct variant
ServerMessage::X with N elements`); field names from the serde field tables
(a `(ptr,len)` record for each `&str` field name). "Unknown" means the field
table was not located with certainty.

| frame | elements | fields found | what it does (client side) |
|---|---|---|---|
| `supporter_chat` | 2 | `from`, `text` | support-only chat line; a malformed one is fatal to the connection (noted in `_re/server.py`, `notice_test_frames`) |
| `styled_chat` | 6 | `from`, `text`, `global`, `look`, `style`, `friends` | ordinary chat, for comparison |
| `name_styles` | 1 | `players` (`[{id, style}]`) | per-viewer name colour (`pebble`/`gold`) |
| `join_leave` | 5 | `joined`, `name`, `realm`, `first`, ... | presence notice |
| `supporter_direct_chat` | 4 | `from`, `to`, `text`, `to_supporter` | direct message to/from a supporter |
| `supporter_reward` | unknown | not recovered | the Ko-fi reward frame (see below) |
| `shop_grants` | 1 | `grants` | item grants, the same shape a shop purchase delivers |
| `player_card` | 6 | `id`, `coins`, `worlds`, `health`, `mana`, `earned` | the profile card |
| `shop_state` | 1 | `view` | the shop view (products, "Day" deals) |
| `gold_bag` | 3 | unknown (`realm`,`position`,`token` is the *client* `place_gold_bag` shape) | a gold bag on the ground |
| `tier_cape` | 1 | `cape` | selects the tier cape |

`TierCape` is a plain enum with the (only) variant `early_days`
(`TierCapeearly_days`, `0x142e2c8b8`). The cape textures are
`items/gold_cape`, `items/early_days_cape`, `items/pebble_cape`,
`items/snowfall_cape` (`0x142775d40`).

## 3. What the client does on receipt

- `tier_cape` / `supporter_reward` / `shop_grants` feed `src/kofi_reward.rs`
  (`0x140bba260` reward/cape texture builder, `0x140bb9260` the per-frame
  tick that applies the gold cape pigment, `0x140bb8e00` the Ko-fi page
  refresh) and `src/tier_capes.rs` (`0x140bb9680`, `0x140bb54c0`,
  `0x140bb5880`, `0x140bb5dc0`).
- The tick (`0x140407110`) runs only with a live world:
  `*(client + 0xc952) != 0` (supporter state), connection state
  `*(client + 0x1a388) == 1`, `*(client + 0x4af8) != 0`, and a queued reward
  list at `client + 0xd310`; it then looks up the wearer's cape item and the
  `gold` material pigment (`0x140bb9260`).
- The client persists the outcome in its progress Snapshot:
  `kofi_reward_received`, `kofi_trophy_received` (bool), `shop_received`,
  `grave_returned`, `tier_capes_received` (arrays) - the same fields the
  server stores (see `docs/protocol/FORMATS.md` section 1.2, `SAVES.md` 466).

## 4. What "redeemed" means

The purchase itself is web-side: the client only opens
`https://ko-fi.com/pebblegamer/tiers` and `https://pebbleworlds.com/activate?code=`
(or `/shop`) in the browser (`src/multiplayer/kofi_page.rs`,
`src/multiplayer/shared_chests.rs`). The account is then marked by the
official server, which sends the supporter frames on the next sign-in (or
live). The one-shot callbacks are the Snapshot flags above; the continuous
ones are the name colour, the cape, the pouch/pickaxe/trophy items and the
supporters chat channel.

Which exact frame sets `kofi_reward_received` / `kofi_trophy_received`
(`supporter_reward` with a reward list, or a `welcome` flag) is **not
established**: no official supporter frame exists in our captures and the
`supporter_reward` field table was not recovered.

## 5. Tiers (embedded catalogue, `0x142dc5800`)

`shop-items.json` has one membership product:

```
id "supporter", kind "membership", name "Supporter membership", price "9.99",
about: "A monthly Ko-fi membership: a gold name in chat, the Gold Supporter
Pouch with the Gold Cape, Golden Pickaxe and Golden Trophy, and the thanks of
everyone who works on Pebble."
page: https://ko-fi.com/pebblegamer
```

The Ko-fi page UI lists the same benefits (`0x142dddad1`) and the reward
names (`0x142ed93cc`): Gold Supporter Pouch, Gold Cape, Early Days Cape,
Pebble Cape, Golden Pickaxe, Golden Trophy. The client has no tier *ladder*
in the catalogue - tiers are a Ko-fi side concept, and the three capes are
the only per-tier item the client names.

## 6. Our server

`supporter_reward` is not sent by our server (the shape is unproven; a
malformed variant can kill the connection). What we send is documented in
[`PROTOCOL.md`](../../protocol/PROTOCOL.md) section "Supporter accounts"
(`tier_cape`, `shop_grants`, the gold `name_styles` style) from a per-account
record managed with `.supporter` (admin only).
