# 2301 wire protocol diff - evidence (2103 -> 2301)

**Answer:** no wire change between 2103 and 2301. ServerMessage: 190 tags,
same names, same order (2301 table `0x142E55248`, 2103 `0x142E2DA98`).
ClientMessage: 164 serializer arms, same dispatch default `0xa3`, same field
lists in 163 arms; the one change is `get_market` (arm 12), which in 2301 no
longer writes the named `gallery` field. All 193 serde variant arities and all
save-struct counts are identical. `hello` build is `2026122301`
(`0x142E6502E`). The `/api/...` web routes are identical.

Build 2301: `Pebble.exe` 54,808,064 bytes, SHA-256
`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
image base `0x140000000`, PE timestamp 1798014926.
Build 2103: `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
54,910,976 bytes.

Summary table and server impact list: `docs/builds/2301/protocol.md`.

## Method

- `pefile` byte scans (no capstone section sweeps): printable runs, 16-byte
  `(ptr,len)` record chains (`inventory.py`), per-token record windows.
- `capstone` targeted windows only: the dispatch prologue, individual arms.
- `python -m _re.xrefs_rip <exe> <va>` for data references.
- `_re/bn_server` (Binary Ninja) disassembly for the string xrefs
  (`tools.bn.disasm`, `tools.bn.xrefs`); HLIL is unavailable for the huge
  connection-UI function `0x1403CE880` (Binary Ninja lifts no IL for it).

## 1. ServerMessage tag table - 190 entries, identical

`inventory.py` found the table by scanning for `(ptr,len)` chains into a
printable pool; the chain starting `protection_locks, protection_refused,
protection_corrections, welcome, joined` is the tag table.

2301 (`0x142E55248`):

```
0x142e55248: (0x142e54a28, 16) 'protection_locks'
0x142e55258: (0x142e54a38, 18) 'protection_refused'
0x142e55268: (0x142e54a4a, 22) 'protection_corrections'
0x142e55278: (0x142e54a60,  7) 'welcome'
0x142e55288: (0x142e54a67,  6) 'joined'
...
0x142e55e08: (0x142e5523f,  8) 'sleepers'      # entry 189
```

2103 (`0x142E2DA98`) decodes to the same 190 names in the same order
(`docs/builds/2103/protocol-formats-saves.md` section 2 records the same).
Index map (2301): welcome 3, joined 4, realms 5, dimension_directory 9,
shared_book 12, market_board 16, realm_peek 30, blocks_changed 34, progress 65,
progress_saved 67, personal_saved 75, roster 83, leaderboard 86,
dimension_about 87, name_styles 91, wearing 103, mailbox 105, poses 114,
poses_moving 115, outfits 116, error 121, update_required 122, operator 123,
portal_opened 140, portal_lead 142, mob_snapshot 144, clock 159,
ground_items 160, dimension_entries 185, dimension_added 186, sleepers 189.

Full 2301 list:

<details><summary>190 names</summary>

protection_locks, protection_refused, protection_corrections, welcome, joined,
realms, painting_shared, painting_rejected, recent_paintings,
dimension_directory, book_opened, book_rejected, shared_book, bottle_sent,
bottle_returned, shore_bottle, market_board, auction_board, auction_declined,
player_head_loot, player_head_look, player_heads, player_head_placed,
player_head_taken, placed_player_head, player_head_edit_rejected,
home_portal_opened, home_portal_rejected, realm_fire, preview_clock,
realm_peek, blocks, block_snapshot_page, block_snapshot_cells, blocks_changed,
fair_workers, deck_impact, build_carry, lab_carry, check_cage, cage_release,
balloon_flight, carry_actor, machine_power, block_flush_update_page,
blocks_rejected, blocks_refused, blocks_flushed, block_flush_rejected, signs,
sign_changed, sign_rejected, chests, chests_changed, chest_opened,
chest_refused, chest_prepared, chest_committed, chest_slots, furnaces,
furnace_changed, furnace_edited, pantry_stock, chest_edited, bed_claims,
progress, inventory_corrected, progress_saved, painting_available,
book_available, letter_available, traveler_created, work_ready,
work_content, work_unavailable, personal_saved, progress_rejected,
test_realm_changing, test_realm_rejected, profile_reset,
profile_reset_rejected, homes, home_rejected, roster, friends, friends_page,
leaderboard, dimension_about, chat, supporter_chat, styled_chat, name_styles,
join_leave, supporter_direct_chat, supporter_reward, shop_grants,
player_card, shop_state, gold_bag, gear_versions, gear_claim, recalled_item,
tier_cape, wearing, direct_chat, mailbox, death_notice, friend_invite,
friend_added, friend_removed, prepare_teleport, teleport_request, teleported,
teleport_landing, poses, poses_moving, outfits, watched_poses, voice,
blast_wave, pong, error, update_required, operator, operator_changed,
moderated, op_given, op_dimension_ready, op_samples_ready, op_healed,
op_cleared, op_done, op_summoned, op_where, op_inv_ask, op_inv_view,
op_inv_slot, game_mode, dimension_outline, portal_stroke, portal_opened,
portal_closed, portal_lead, mob_roles, mob_snapshot, mob_hit, mob_notes,
player_hurt, combatants, hit_refused, player_lead, player_slain, shots,
mob_frame, folk_buy, mob_bottle, dungeon, dungeon_prize, dungeon_volley,
clock, ground_items, fishing_line, fishing_bite, ground_preview, ground_news,
ground_dropped, ground_taken, hung_pictures, hung_picture_changed,
hung_picture_rejected, realm_props, realm_prop_changed, vehicles,
vehicle_news, carts_coupled, vehicle_placed, vehicle_ride, vehicle_moved,
vehicle_taken, mirror_glow, bound_returned, block_damage, block_motion,
block_motions_in_flight, pebble_showered, dimension_entries, dimension_added,
grave_owned, grave_returns, sleepers

</details>

## 2. ClientMessage serializer - 164 arms, 1 changed arm

2301 dispatch `0x14152AD44` (function region `0x14152AD30`), arm table
`0x142E4C6A8`:

```
0x14152ad44: sub   rax, 3
0x14152ad48: mov   ecx, 0xa3
0x14152ad4d: cmovae rcx, rax
0x14152ad54: lea   rax, [rip + 0x192194d]      ; 0x142e4c6a8
0x14152ad5b: movsxd rcx, dword [rax + rcx*4]
0x14152ad5f: add   rcx, rax
0x14152ad62: jmp   rcx
```

2103: `sub rax,3` at `0x141211DE4`, `mov ecx,0xa3` at `0x141211DE8`, table
`0x142E25030` - same default index, 164 entries, 164 unique arms in both.

Arm 0 (`hello`) in both builds:

```
2301 0x14152ad8e: lea rdx,[rip+0x192778f] ; 0x142e52524 'hello...'   mov r8d,5
     0x14152adad: lea rdx,[rip+0x1927775] ; 0x142e52529 'version...'  mov r8d,7
     0x14152adcf: lea rdx,[rip+0x1927458] ; 0x142e5222e 'name...'     mov r8d,4
     0x14152ade4: lea rdx,[rip+0x1927745] ; ... 'invite...'         mov r8d,6
     0x14152adfc: lea rdx,[rip+0x1927733] ; ... 'reconnect...'      mov r8d,9
     0x14152ae20: lea rdx,[rip+0x1927718] ; ... 'build...'          mov r8d,5
2103 0x141211E04.. : hello|version|name|invite|reconnect|build (identical)
```

Arm-by-arm comparison of all 164 field lists:

| disc | message | 2103 fields | 2301 fields |
|---|---|---|---|
| 12 | get_market | `gallery` | *(none - two positional u16)* |

All other 163 arms compare equal (e.g. 0 `hello`, 1 `join`, 2
`operator_realm|key`, 3 `list_realms`, 5 `get_paintings`, 21
`take_player_head|request|position`, 47 `get_bed_claims|get_protection|...`,
102 `ping|nonce`, 115 `op_inv_set|player|slot|before|after`).

### get_market

2103 arm `0x141211F19`:

```
0x141211f3c: lea rdx,[rip+0x1c19662] ; 0x142e2b5a5 'get_marketgallery...'
0x141211f48: mov r8d, 0xa                  ; "get_market"
0x141211f51: call 0x141247a00
0x141211f56: lea rdx,[rip+0x1c19652] ; 0x142e2b5af 'gallery...'
0x141211f5d: mov r8d, 7                    ; "gallery"
0x141211f66: mov r9, rsi
0x141211f69: call 0x141284720             ; named struct field
```

2301 arm `0x14152AE84`:

```
0x14152aea3: lea rdx,[rip+0x19277bb] ; 0x142e52665 'get_market...'
0x14152aeaf: mov r8d, 0xa                  ; "get_market"
0x14152aeb8: call 0x141569540
0x14152aebd: movzx edx, word [rsi+8]       ; u16 #1
0x14152aec1: movzx r8d, word [rsi+0xa]     ; u16 #2
0x14152aec9: call 0x141565d80             ; unnamed values
```

The variant arity metadata for `get_market` is identical in both builds, so
the variant did not gain or lose an element; only its serialization changed
from a named field to two positional `u16`s.

## 3. Variant arity + save structs

`variant_meta.py` scans for `(struct|enum)( variant)? <Name> with N element`.
193 entries in each build, `Compare-Object` empty. Examples: `Book 21`,
`Dim 27`, `DimensionInfo 6`, `Inventory 22`, `Listing 6`, `Location 4`,
`PlayerSave 43`, `Snapshot 24`, `List 5`, and every
`ServerMessage::X` / `ClientMessage::X`.

## 4. welcome shape and realm kinds

`welcome` field table 2301 `0x142E58878` (records):

```
(0x142e52529, 7)  'version'
(0x142e52a48, 6)  'player'
(0x142e52536, 9)  'reconnect'
(0x142e53e44, 9)  'home_seed'
(0x142e58860, 12) 'home_terrain'
(0x142e5886c, 6)  'mirror'
```

Realm kind variants (2301): records `0x142E55EA0 'home'`, `0x142E55EB0 'hall'`,
`0x142E55EC0 'dimension'` pointing at strings `0x142E5347D`, `0x142E53481`,
`0x142E53485`. 2103 has the same three (records around `0x142E2E6F0`).

`Server version or realm unavailable.` (`0x1426F6BAB`, 36 bytes) has one
reference:

```
0x1403edc4a: movups xmm0, [rel 0x1426f6bbb]
0x1403edc55: movups xmm0, [rel 0x1426f6bab]     ; <- the message
0x1403edc5f: mov dword [rax+0x20], 0x2e656c62
0x1403edc8d: mov qword [rsi+0xff40], 0x24        ; status text len
0x1403edc98: mov qword [rsi+0xff48], rdi         ; ptr
0x1403edc9f: mov qword [rsi+0xff50], 0x24
```

The block is entered from the join `0x1403EDBDE` (7 predecessors:
`0x1403D7E66`, `0x1403DB122`, `0x1403DB134`, `0x1403DB13E`, `0x1403DB158`,
`0x1403DC020`, `0x1403DB18C`). Around it:

```
0x1403db128: cmp byte [rax+0x1a540], 0
0x1403db134: jne 0x1403edbde
0x1403db13a: cmp rsi, -1
0x1403db13e: je  0x1403edbde
0x1403db149: mov rdx, [rax+0x10cc0]      ; String len
0x1403db150: cmp rdx, [rsp+0x2c0]
0x1403db158: jne 0x1403edbde
0x1403db163: mov rcx, [rax+0x10cb8]      ; String ptr
0x1403db16a: mov r8,  [rsp+0x2b8]
0x1403db172: cmp rdx, 0xf
0x1403db176: jbe 0x1403dbfe6           ; byte-wise case-folded compare
0x1403dbfed: movzx r9d,[rcx+rax] ... cmp r10b,r11b
0x1403dc020: jne 0x1403edbde
```

and on the success path the client compares the server address and web URL
with the local dev values:

```
0x1403dc0c4: cmp qword [r8+0x10bf8], 0xf
0x1403dc0d5: mov rcx, 0x2e302e302e373231   ; "127.0.0.1."
0x1403dc0e2: mov rdx, 0x30383039323a312e   ; ".1:29080"
0x1403dc106: movdqu xmm0, [rax]
0x1403dc10f: pcmpeqb xmm1, [rel 0x1426d9010] ; "//127.0.0.1:4273"
0x1403dc117: pcmpeqb xmm0, [rel 0x1426d9020] ; "http://127.0.0.1"
```

No comparison of the welcome `version` value against a constant was found on
this path; the `welcome` shape and the realm enum are unchanged from 2103.

Runtime evidence (2103, real client): a `welcome` naming a Home produced this
message and a drop 0.6-0.9 s later without a `join`; `hall` proceeded
(`.opencode-findings/2103/welcome-realm-token-signin.md`). Official captures:
235/235 `welcome` frames carry `{"kind":"hall"}`.

## 5. shared_book

The client's book-dimension test is `(seed >> 40) == 0xb3e62f`. 2301 sites
(same instruction shape as 2103):

```
0x14074d75b: shr rax,0x28 ; cmp eax,0xb3e62f ; jne      (2103 0x14074e52b)
0x14074f0cb: shr rax,0x28 ; cmp eax,0xb3e62f ; jne      (2103 0x14074fdeb)
0x140d7a9e0: shr rcx,0x28 ; cmp ecx,0xb3e62f ; jne      (2103 0x140f34f00)
0x141208dac: shr rax,0x28 ; cmp eax,0xb3e62f ; jne      (2103 0x141ac707c)
```

and 16 movabs/imm sites compare against `0xB3E62F0000000000` in each build.
Observed (2103): an untagged `book-00000000000000aa` destination closed the
connection in 100 ms; a tagged entry did not
(`.opencode-findings/2103/shared-book-incident.md`). `seal` is a 16-byte array
on the wire.

## 6. hello build string

```
2103: 0x142e3c84e '2026122103' (xref 0x1413336a4 in 0x1413336a0),
      0x142fa2fc9 '2026122103' (0 references)
2301: 0x142e6502e '2026122301' (xref 0x141639e94 in 0x141639e90)
```

The 2103 second copy is dead; 2301 has a single deduplicated literal with one
reference, so nothing about the hello build site changed in kind.

## 7. Web routes

Identical `/api/...` route literals in both builds: `/api/latest`,
`/api/startup/v1`, `/api/device/start`, `/api/device/poll`,
`/api/device/download`, `/api/game-login`, `/api/game-start`,
`/api/game-crash`, `/api/game-report`; host `https://pebbleworlds.com`.
New nearby strings only: `PEBBLE_SAVE`, `pebble-gear-recall-v1`,
`pebble-test-id-v1`.

## 8. Gaps

- Arm field lists are LEA-derived; a field written by a shared helper reached
  only through `call` could be missed (none surfaced in the 164-arm compare).
- No 2301 client was run: the `welcome`/`shared_book` drop behaviour is the
  2103 observation applied to an unchanged type/registry rule.
- Binary Ninja produces no IL for `0x1403CE880`, so its conditions were read
  from disassembly.
