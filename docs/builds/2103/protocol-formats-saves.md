# Build 2103 - wire protocol, formats and saves

> Derived from the 2103 exe, 2026-12-21. Static re-derivation only: no 2103
> client was run and no capture exists.

- build: `2026122103`, `Pebble.exe` 54,910,976 bytes, SHA-256
  `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
  image base `0x140000000`, rustc 1.100.1, built 2026-12-21 09:28 UTC.
- baseline: build `2026122001` (2001), SHA-256 `25bc1854...`.
- all addresses are preferred-base VAs (`0x140000000` + RVA) unless marked "file".

## 1. Where the message vocabulary lives in 2103

| item | 2001 | 2103 |
|---|---|---|
| ServerMessage name pool | `0x142E597A0` (file `0x2E577A0`), 2074 B | `0x142E2D278` (file `0x2E2BA78`), 2074 B |
| ServerMessage tag table (16-byte `(ptr,len)`) | `0x142E59FC0`, 190 entries | `0x142E2DA98`, 190 entries |
| ClientMessage name/field pool | `0x142E56420`, 3069 B | `0x142E2B460` (file `0x2E29C60`), 3065 B |
| ClientMessage serializer dispatch | `0x1419328C2`, table `0x142E4C664` | function `0x141211DD0`, table `0x142E25030` |

Method: the pools are packed printable runs with no separators. Every 16-byte
`(ptr,len)` record pointing into a pool was decoded; the ServerMessage tag
table is the ordered array right after its pool (in both builds it reproduces
the 2001 list exactly). The ClientMessage pool is compared byte-wise with
`difflib.SequenceMatcher`. The serializer dispatch is the
`sub rax,3; mov ecx,0xa3; cmovae rcx,rax; movsxd; add; jmp` sequence
(`0x141211DE1`..`0x141211E02` in 2103, `0x1419328B?` in 2001).

## 2. ServerMessage - unchanged (190 entries)

- 2001 and 2103 pools are **byte-identical** (2074 bytes).
- The 2103 tag table at `0x142E2DA98` has the same 190 names in the same
  order as 2001 (`0x142E59FC0`): `protection_locks` (0), `welcome` (3),
  `joined` (4), `homes` (81), `teleported` (112), `poses` (114),
  `poses_moving` (115), `error` (121), `clock` (159), ... `sleepers` (189).
- The deserializer at `0x141220F73` passes the table and count to the tag
  matcher: `lea r10,[rel 0x142e2da98]; mov r9d,0xbe; ... call 0x14192ea90`
  (`0xbe` = 190).

## 3. ClientMessage - same tags, dedup-only pool change

Pool 3069 -> 3065 bytes; the full opcode list from `SequenceMatcher`:

| op | 2001 | 2103 | context |
|---|---|---|---|
| delete | `seal` | - | `find_bottle receive_bottle [seal] get_auction` |
| delete | `cell` | - | `drive_cart cart push cage_exit [cell] offerside balloon_intent` |
| insert | - | `site` | `share_protection change set_bed_claim [site] put_work` |
| delete | `world` | - | `checkpoint get_homes switch_home [world] make_home chat` |
| insert | - | `seen` | `throw_ground_coins take_ground_items claims [seen] take_ground_item` |

Net -4 bytes (a trailing `0` follows `...GraveReturnOffer`, the printable-run
boundary, not a message name). These are **pool/dedup movements, not proven
field removals**: `seal` is still a `Book` field in 2103 (Book field table at
`0x142E2AD58` =
`id|title|author|pages|seal|dim|dim_name|old_key|ink|from|day|art|out`,
identical to 2001, and `struct Book with 21 elements`), and `world` / `cell`
still exist as `(ptr,len)` literals elsewhere (`0x142E2AE40` =
`list|copied|next|shelves|world|cell|day|chest`). No tag name was added or
removed.

`hello`: the arm at `0x141211E04` (table entry 0) writes `hello` then fields
with lengths 7,4,6,9 = `version,invite,reconnect,build`. The dispatch default
index is still `0xa3` (163), the 2001 value, so there is no new arm.

## 4. Shape evidence

- Serde variant metadata (`struct [variant] ServerMessage::X with N
  elements`): 184 entries in 2001 and 184 in 2103, **identical set**. Every
  ServerMessage variant keeps its exact field count. E.g.
  `ServerMessage::Homes with 1 element` (`0x142EEFD5C`) and
  `struct List with 5 elements` (`0x142EEE158`) - the `homes` payload is still
  the struct `{active, worlds:[{world, kind, locked}], slots, used, test}`.
- Every 2001 field table is still present in 2103 as the same token sequence,
  possibly split across adjacent tables by dedup changes. Only 4 non-protocol
  tokens vanished from all tables: `shield_out`, `sil`, `outfit` (singular),
  `PostAttachments`; none is a ServerMessage variant field.
- Save/format struct counts, 2001 -> 2103: `Snapshot` 24 -> 24
  (`0x142EFEDEC`), `PlayerSave` 43 -> 43 (`0x142EFDE0C`), `Inventory` 22 -> 22
  (`0x142EFE6AA`), `Dim` 27 -> 27, `Location` 4 -> 4, `Book` 21 -> 21
  (`0x142EFDCA0`).

## 5. Per-frame verdict

All ServerMessage frames are unchanged (same tag name, index and field list):
`welcome`, `joined`, `homes`, `home_rejected`, `teleported`,
`teleport_landing`, `prepare_teleport`, `error`, `update_required`,
`styled_chat`, `chat`, `supporter_chat`, `name_styles`, `poses`,
`poses_moving`, `watched_poses`, `block_snapshot_page`,
`block_snapshot_cells`, `blocks_changed`, `blocks_rejected`,
`blocks_flushed`, `realm_peek`, `preview_clock`, `clock`, `roster`,
`friends`, `friends_page`, `leaderboard`, `dimension_about`, `mob_snapshot`,
`mob_hit`, `mob_notes`, `mob_frame`, `chests`, `chests_changed`,
`chest_opened`, `chest_refused`, `chest_prepared`, `chest_committed`,
`chest_slots`, `signs`, `sign_changed`, `sign_rejected`, `portal_opened`,
`portal_closed`, `portal_lead`, `dungeon`, `dungeon_prize`, `ground_items`,
`ground_taken`, `pong`, `progress`, `progress_saved`, `inventory_corrected`,
`realm_props`, `vehicles`, ...

Client -> server frames are unchanged as well: the ClientMessage tag set and
arm table are unchanged (only the pool dedup layout moved), so the messages
the servers answer keep their shape.

## 6. `hello` build value

`build: 2026122103` (ASCII `2026122103` at `0x142E3C84E` and
`0x142FA2FC9`). Both servers accept any integer build; the only build-keyed
behaviour is the terrain clamp (`build < 2026122001`), so a 2103 client is not
clamped. Neither server has an `update_required` gate.

## 7. Confidence and gaps

High confidence: the ServerMessage tag table (190, identical), the
ServerMessage variant arity set (184, identical), the ClientMessage tag set,
and the save struct counts.

Open: arm-level field lists are LEA-derived and can miss an outlined field;
the four vanished tokens (`shield_out`, `sil`, `outfit`, `PostAttachments`)
were not attributed to a message. No 2103 runtime exists for confirmation.
