# Supporter status in the Pebble protocol

Date: 2026-12-13
Target: installed build **2026121207**,
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(`Get-FileHash`, read-only).
Local emulator: `_re/server.py`. Private captures used only as protocol evidence.

## Executive summary

- **There is no single "is supporter" boolean on the wire.** Supporter status is a
  bundle of presentation metadata and reward records, not an account flag in the
  protocol.
- The supporter markers are: `NameStyle::Gold` in `name_styles` / `join_leave` /
  `styled_chat`, the `gold` cape in the server-to-client `wearing` message, the
  `supporter_chat` / `supporter_direct_chat` message variants, `supporter_reward`
  (an empty/unit server message, no serde field metadata exists for it) and
  `tier_cape` (`cape` field, enum `early_days | pebble`).
- **Operator is independent.** The official server sent `{"type":"operator","op":false}`
  to a normal account (`_re/captures/handshake.log:32`), while gold name/cape players
  were present in the same session. `_re/server.py:262` and `:565` currently force
  `op:true`, which conflates operator with supporter.
- **`pebble` is a separate tier from `gold`.** `NameStyle` = `plain | gold | pebble`;
  gold is the supporter perk ("a gold name in chat", shop product text), pebble is
  the Pebble Cape / server-staff tier (also used by the server's own announcements,
  e.g. `_re/captures/session-20261213-022347.log:2600`).
- **Progress has no supporter flag and no badge field.** It has
  `kofi_reward_received` (bool), `kofi_trophy_received` (bool), `shop_received`
  (list) and `tier_capes_received` (list), plus `inventory.cape` as a normal item.

## Message catalogue (verified from the installed binary)

The server tag table is a 132-entry `(ptr,len)` array at VA `0x142211400` in the
installed binary. The relevant tags, in table order:

```
supporter_chat        (0x1422117e0)
styled_chat           (0x1422117f0)
name_styles           (0x142211800)
join_leave            (0x142211810)
supporter_direct_chat (0x142211820)
supporter_reward      (0x142211830)
shop_grants           (0x142211840)
shop_state            (0x142211850)
tier_cape             (0x142211860)
wearing               (0x142211870)
...
operator              (0x142211980)
```

**This corrects `PROTOCOL.md:212-213`**, which was a mis-split of the concatenated
blob: the real tags are `supporter_chat`, `styled_chat`, `name_styles` – not
`supporter`, `chat_styled`, `chat_name_styles`. The blob itself reads
`supporter_chatstyled_chatname_stylesjoin_leavesupporter_direct_chatsupporter_rewardshop_grantsshop_statetier_capedeath_notice...`
(VA `0x142211199`, verified by reading the mapped `.rdata`).

### Server -> client

| wire tag | Rust variant | serde fields | semantics / evidence |
|---|---|---|---|
| `name_styles` | `NameStyles` (1 elem) | `players` | per-player name style. Captured: `{"type":"name_styles","players":[{"id":"7177…","style":"gold"},{"id":"dc35…","style":"gold"}]}` (`_re/captures/handshake.log:30`); also `style":"pebble"` (`_re/captures/session-20261213-022347.log:154`). Outer field table: lone entry `players` at VA `0x1422123a0`. |
| `wearing` | `Wearing` (1 elem) | `players` | per-player cape. Captured: `{"type":"wearing","players":[{"id":"…","cape":"plain"},…,{"id":"7177…","cape":"gold"}]}` (`_re/captures/handshake.log:31`), `"cape":"pebble"` (`_re/captures/session-20261213-022347.log:161`). |
| `join_leave` | `JoinLeave` (5 elems) | `name`, `style`, `joined`, `realm`, `first` | join/leave notice. Field matcher `sub_14113b042` maps name=0, style=1, joined=2, realm=3, first=4. Captured: `{"type":"join_leave","name":"oimate","style":"gold","joined":true}` (`_re/captures/session-20261213-025903.log:22899`); minimal form omits optional fields (`_re/captures/session-20261212-230234.log:1782`). |
| `styled_chat` | `StyledChat` (6 elems) | `from`, `text`, `global`, `look`, `style`, `friends` | chat with explicit style metadata. Field matcher `sub_14113a427`. Captured with `from`,`text`,`global` only (`_re/captures/server-20261212-231811.log:15`), and with `look`+`style` (`_re/captures/session-20261213-022347.log:2600`). |
| `supporter_chat` | `SupporterChat` (2 elems) | `from`, `text` | chat variant, same two field names as `Chat` (matcher `sub_14113a1df`, table `0x142212430` count 2). Not seen in the available captures. Presumed supporter-styled rendering. |
| `supporter_direct_chat` | `SupporterDirectChat` (4 elems) | `from`, `to`, `text`, `to_supporter` | DM variant. Field matcher `sub_14113b190` maps from=0, to=1, text=2, to_supporter=3 (table `0x142212630` count 4). The type/semantics of `to_supporter` are unverified. |
| `tier_cape` | `TierCape` (1 elem) | `cape` | grants/announces a tier cape. One-field matcher `sub_14113c630` matches literal `cape` and table `0x142212848` count 1. `TierCape` enum table at VA `0x142210488` has exactly two entries: `early_days` (10) and `pebble` (6). So the frames are `{"type":"tier_cape","cape":"early_days"}` or `{"type":"tier_cape","cape":"pebble"}`. |
| `supporter_reward` | `SupporterReward` | none found | Tag index `0x43` in the tag matcher. No `struct variant`/`tuple variant` metadata string exists for it, so it is a unit variant: `{"type":"supporter_reward"}` (strongly indicated, not code-executed). Its client effect is unverified. |
| `operator` | `Operator` (1 elem) | `op` (bool) | operator status, independent of supporter. Official capture: `{"type":"operator","op":false}` (`_re/captures/handshake.log:32`). |
| `shop_grants` | `ShopGrants` (1 elem) | `grants` | item grants (already documented in `.opencode-findings/shop-protocol-static.md`). |
| `shop_state` | `ShopState` (1 elem) | `view` | shop UI state. |

### Client -> server

| wire tag | fields | semantics |
|---|---|---|
| `wearing` | `cape` | the local player's cape choice. `CapeLook` enum at VA `0x1422104a8`: `none`, `snowfall`. Captured: `{"type":"wearing","cape":"none"}` (`_re/captures/handshake.log:55`). This is a different enum from the server->client cape values (`plain/gold/pebble`). |

## How "supporter" is actually expressed

1. **Name style (primary chat marker).** `NameStyle` enum at VA `0x14220fed1`
   is the concatenated literal `plaingoldpebble`. The embedded shop product text
   states the perk: "A monthly Ko-fi membership: **a gold name in chat**, the Gold
   Supporter Pouch with the Gold Cape, Golden Pickaxe and Golden Trophy"
   (supporter product JSON in the installed binary, also `docs/ITEMS.md:311-312`).
   `name_styles` is a per-player list, so it is not a global account flag; the
   server decides who is gold.
2. **Cape.** The S->C `wearing` list carries `gold` for supporter accounts and
   `pebble` for the Pebble tier. It is cosmetic and separate from the `cape` item
   in the inventory (`inventory.cape` = `{id,n,data}` in the progress snapshot).
3. **Chat variants.** `styled_chat` carries an explicit `style`; `supporter_chat`
   and `supporter_direct_chat` are distinct variants with no style field, so the
   client must apply supporter presentation itself.
4. **Reward records.** `tier_cape` and `supporter_reward` are the grant/notify
   messages; the client persists receipt in the progress fields below.
5. **Operator is not supporter.** `operator`/`operator_changed` are separate
   messages; the real server sent `op:false` to a normal player while gold players
   were online. The local emulator's unconditional `op:true` is a local choice,
   not evidence about supporter status.

## Client progress fields / badges

Decompressed from `_re/state/progress-b1fa4218b9051db29b355a396563d9bd.json`
(structure and types only; values not reproduced):

| field | type | note |
|---|---|---|
| `kofi_reward_received` | bool | Ko-fi supporter reward receipt |
| `kofi_trophy_received` | bool | Ko-fi trophy receipt |
| `shop_received` | list | shop purchases/receipts |
| `grave_returned` | list | unrelated |
| `tier_capes_received` | list | tier capes already received (likely `early_days` / `pebble`) |
| `home_time` | float | unrelated |

The Snapshot has 23 top-level keys (`docs/SAVES.md:374-380`); there is **no
`supporter` boolean and no badge field**. `inventory.cape` is an ordinary saved
stack. No badge UI string was found for supporter; "badge" only appears as a gear
effect ("Fern Badge").

## What the local emulator should send

The current `_re/server.py` already sends gold style and gold cape at hello
(`_re/server.py:259-260`) and forces operator at `:262` and `:565`. To model
supporter without implying operator:

```json
{"type":"name_styles","players":[{"id":"<player id>","style":"gold"}]}
{"type":"wearing","players":[{"id":"<player id>","cape":"gold"}]}
{"type":"join_leave","name":"<name>","style":"gold","joined":true}
{"type":"tier_cape","cape":"early_days"}
{"type":"supporter_reward"}
```

Recommended separation: make `operator` a separate environment option instead of
always `op:true`; optionally emit `tier_cape` once per login and `join_leave`
style only when a join/leave event is actually generated. `supporter_reward` is
safe to try but its effect is unverified.

## Privacy concerns

- The private captures under `_re/captures/` and the local profile contain real
  player names/ids, account invite/reconnect tokens, world data and progress.
  `hello` frames carry the website credential in `invite`; progress contains
  inventory and location. These must stay private and must not be committed.
- `name_styles`, `wearing` and `join_leave` frames contain pseudonymous player ids
  and display names. They are linkable across sessions; treat them as personal data.
- No credentials or private values are reproduced in this note. The installed
  binary itself contains only public product/UI strings.

## Verified vs unverified

| claim | status |
|---|---|
| Real tag names `supporter_chat`, `styled_chat`, `name_styles`, `join_leave`, `supporter_direct_chat`, `supporter_reward`, `tier_cape` | **verified** (tag table `0x142211400`) |
| `NameStyle` = plain/gold/pebble; gold is the supporter chat colour | **verified enum + product text** |
| `join_leave` fields name/style/joined/realm/first | **verified** (field matcher `sub_14113b042`) |
| `styled_chat` fields from/text/global/look/style/friends | **verified** (field matcher `sub_14113a427`) |
| `supporter_direct_chat` fields from/to/text/to_supporter | **verified names** (matcher `sub_14113b190`); types unverified |
| `tier_cape` field `cape`, enum `early_days`/`pebble` | **verified** (matcher `sub_14113c630`, enum table `0x142210488`) |
| `supporter_reward` is a unit variant | **strongly indicated** (tag exists, no serde field metadata) |
| `supporter_reward` effect on progress/rewards | **unverified** |
| `supporter_chat` is rendered with automatic gold styling | **unverified** (variant split is verified; rendering not traced) |
| `tier_cape` records into `tier_capes_received` / equips the cape | **unverified** (field and enum verified, handler effect not traced) |
| `to_supporter` is a bool / player object / style | **unverified** |

## Method

- One Binary Ninja headless analysis session on the installed build (via the repo
  `bn` plugin tools), then static queries only: string search, xrefs, field-matcher
  decompilation for `join_leave`, `styled_chat`, `supporter_direct_chat` and
  `tier_cape`.
- PE section mapping was used to read `.rdata` tables directly (read-only); the
  serde tag/field tables are `(ptr,len)` arrays, cross-checked against the
  decompiled matchers.
- Private captures were searched for the corresponding frames; no binary was
  modified and no purchase/account action was performed.
