# Build 2001 - wire protocol, formats and saves (re-derived against 1602)

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Status: static re-derivation from the 2001 binary. No 2001 client was ever run and no 2001
capture exists, so every 2001 statement here is static evidence (string pools, serde
`(ptr,len)` tables, the serializer jump table). 1602 statements are the documented baseline.

- new build: `2026122001` (called "2001" below), `Pebble.exe` 54,460,928 bytes,
  SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
  image base `0x140000000`.
- baseline: build `2026121602` (1602), 45,645,824 bytes,
  SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`.
- all addresses are preferred-base VAs (`0x140000000` + RVA) unless marked "file".

## 1. Where the message vocabulary lives in 2001

| item | 1602 | 2001 |
|---|---|---|
| ClientMessage name/field pool | `0x14237D8A0` (file `0x237C0A0`, 2365 B) | `0x142E56420` (file `0x2E54420`, 3069 B) |
| ServerMessage name pool | `0x14237F1E0` (file `0x237D9E0`, 1747 B) | `0x142E597A0` (file `0x2E577A0`, 2074 B) |
| ServerMessage tag table (16-byte `(ptr,len)`) | `0x14237F8B8`, 158 entries | `0x142E59FC0`, 190 entries |
| ClientMessage serializer dispatch | `0x140622440` (table `0x142377884`) | `0x1419328C2` LEA of table `0x142E4C664` (function region starts ~`0x1419328A0`) |
| ClientMessage codec region (LEA cluster) | `0x14062249D..0x14062BA2D` | `0x141932907..0x141940A85` |

Method: the pools are single packed runs with no separators. Every 16-byte `(ptr,len)`
record in the image that points into a pool was decoded; for the ServerMessage enum the
`(ptr,len)` array right after the pool is the complete ordered tag table (read in both
builds; the 1602 read reproduces the documented 158 entries exactly). The ClientMessage
list comes from the serializer jump table (`sub rax,3; cmovae; movsxd; add; jmp`), whose
entries were resolved to arm addresses and then to the tag literal each arm writes.
Cross-check: in 1602 this method puts `get_signs` at arm 25 (discriminant 28) and
`edit_sign` at arm 26 (discriminant 29), matching the known values.

## 2. ServerMessage - exact 2001 tag table (190 entries, ordered)

Pure insertions relative to 1602: nothing removed, renamed or reordered. Full 2001 order
(the 32 new names marked `*`):

```
 0 protection_locks            48 block_flush_rejected      96 player_card
 1 protection_refused          49 signs                    97 shop_state
 2 protection_corrections      50 sign_changed             98 gold_bag
 3 welcome                     51 sign_rejected            99 gear_versions
 4 joined                      52 chests                  100 gear_claim
 5 realms                      53 chests_changed          101 recalled_item
 6 painting_shared             54 chest_opened            102 tier_cape
 7 painting_rejected           55 chest_refused           103 wearing
 8 recent_paintings            56 chest_prepared          104 direct_chat
 9 dimension_directory         57 chest_committed         105 mailbox *
10 book_opened                 58 chest_slots             106 death_notice
11 book_rejected               59 furnaces                107 friend_invite
12 shared_book                 60 furnace_changed        108 friend_added
13 bottle_sent                 61 furnace_edited         109 friend_removed
14 bottle_returned             62 pantry_stock *         110 prepare_teleport
15 shore_bottle                63 chest_edited           111 teleport_request
16 market_board *              64 bed_claims             112 teleported
17 auction_board               65 progress               113 teleport_landing
18 auction_declined            66 inventory_corrected    114 poses
19 player_head_loot            67 progress_saved         115 poses_moving
20 player_head_look            68 painting_available *   116 outfits
21 player_heads                69 book_available *       117 watched_poses
22 player_head_placed          70 letter_available *     118 voice
23 player_head_taken           71 traveler_created *     119 blast_wave
24 placed_player_head          72 work_ready *           120 pong
25 player_head_edit_rejected   73 work_content *         121 error
26 home_portal_opened          74 work_unavailable *     122 update_required
27 home_portal_rejected        75 personal_saved *       123 operator
28 realm_fire                  76 progress_rejected       124 operator_changed
29 preview_clock               77 test_realm_changing     125 moderated
30 realm_peek                  78 test_realm_rejected     126 op_given *
31 blocks                      79 profile_reset          127 op_dimension_ready *
32 block_snapshot_page         80 profile_reset_rejected 128 op_samples_ready *
33 block_snapshot_cells        81 homes *                 129 op_healed *
34 blocks_changed              82 home_rejected *         130 op_cleared *
35 fair_workers *              83 roster                  131 op_done *
36 deck_impact *               84 friends                 132 op_summoned *
37 build_carry                 85 friends_page          133 op_where *
38 lab_carry                   86 leaderboard             134 op_inv_ask *
39 check_cage                  87 dimension_about         135 op_inv_view *
40 cage_release                88 chat                    136 op_inv_slot *
41 balloon_flight              89 supporter_chat          137 game_mode
42 carry_actor                 90 styled_chat             138 dimension_outline
43 machine_power               91 name_styles             139 portal_stroke
44 block_flush_update_page     92 join_leave              140 portal_opened
45 blocks_rejected             93 supporter_direct_chat   141 portal_closed
46 blocks_refused *            94 supporter_reward        142 portal_lead
47 blocks_flushed              95 shop_grants             143 mob_roles
```

(continue: 144 mob_snapshot, 145 mob_hit, 146 mob_notes, 147 player_hurt,
148 combatants, 149 hit_refused, 150 player_lead *, 151 player_slain, 152 shots,
153 mob_frame, 154 folk_buy, 155 mob_bottle, 156 dungeon, 157 dungeon_prize,
158 dungeon_volley *, 159 clock, 160 ground_items, 161 fishing_line *,
162 fishing_bite *, 163 ground_preview, 164 ground_news, 165 ground_dropped,
166 ground_taken, 167 hung_pictures, 168 hung_picture_changed,
169 hung_picture_rejected, 170 realm_props, 171 realm_prop_changed, 172 vehicles,
173 vehicle_news, 174 carts_coupled, 175 vehicle_placed, 176 vehicle_ride,
177 vehicle_moved, 178 vehicle_taken, 179 mirror_glow, 180 bound_returned,
181 block_damage, 182 block_motion, 183 block_motions_in_flight,
184 pebble_showered, 185 dimension_entries, 186 dimension_added, 187 grave_owned,
188 grave_returns, 189 sleepers *)

32 new server tags: `market_board`, `fair_workers`, `deck_impact`, `blocks_refused`,
`pantry_stock`, `painting_available`, `book_available`, `letter_available`,
`traveler_created`, `work_ready`, `work_content`, `work_unavailable`, `personal_saved`,
`homes`, `home_rejected`, `mailbox`, `op_given`, `op_dimension_ready`,
`op_samples_ready`, `op_healed`, `op_cleared`, `op_done`, `op_summoned`, `op_where`,
`op_inv_ask`, `op_inv_view`, `op_inv_slot`, `player_lead`, `dungeon_volley`,
`fishing_line`, `fishing_bite`, `sleepers`.

Note: `homes` (index 81) has no literal of its own in the server pool; its table entry
points to a merged `homes` literal elsewhere in .rdata (VA `0x142E55EF6`), which is why a
pool-only scan misses it. The 1602 table had the same shape for 27 shared names.

Discriminant impact: every 1602 tag keeps its relative order; a tag's 2001 index is its
1602 index plus the number of insertions before it. Insertion points (before the named
1602 tag): +1 before `auction_board`, +2 before `build_carry`, +1 before `blocks_flushed`,
+1 before `chest_edited`, +8 before `progress_rejected`, +2 before `roster`,
+1 before `death_notice`, +11 before `game_mode`, +1 before `player_slain`,
+1 before `dungeon_volley`(after `dungeon_prize`), +2 before `ground_preview`,
+1 after `grave_returns` (`sleepers`).

## 3. ClientMessage - 2001 arm list and discriminant shifts

179 serialized arms (1602: 139). Arms are listed as `arm:tag`; discriminant = arm + 3
(the dispatch does `sub rax,3`; see caveat below).

```
0:hello 1:join 2:operator 3:list_realms 4:<error:PublishPainting> 5:get_paintings
6:<error:OpenBook> 7:get_shared_books 8:<error:SendBottle> 9:find_bottle 10:receive_bottle
11:get_auction 12:get_market 13:auction_order 14:auction_claimed 15:claim_player_head
16:use_player_head 17:publish_head_look 18:get_player_head_look 19:get_player_heads
20:place_player_head 21:take_player_head 22:peek_realm 23:get_blocks 24:get_block_snapshot
25:edit_blocks 26:block_flush_page 27:get_signs 28:edit_sign 29:get_chests 30:open_chest
31:chest_part 32:close_chest 33:open_live_chest 34:pantry_stock 35:seed_chest
36:edit_chest 37:shut_live_chest 38:get_furnaces 39:couple_carts 40:fair_clay
41:drive_cart 42:cage_exit 43:balloon_intent 44:lay_track 45:lay_field 46:edit_furnace
47:get_bed_claims 48:get_protection 49:magic_lock 50:share_protection 51:set_bed_claim
52:put_work 53:fetch_work 54:open_work 55:create_traveler 56:send_work 57:publish_work
58:fetch_painting 59:fetch_book 60:tower_book 61:fetch_letter 62:get_progress
63:save_progress 64:switch_test_realm 65:reset_profile 66:reset_profile_scoped
67:get_homes 68:switch_home 69:make_home 70:chat 71:direct_chat 72:mailbox
73:channel_chat 74:died 75:respawned 76:roster 77:leaderboard 78:about_dimension
79:milestone 80:milestone_detail 81:client_info 82:vitals 83:leaving 84:friend_invite
85:friend_accept 86:friend_decline 87:friend_remove 88:teleport_ready
89:teleport_request 90:teleport_accept 91:teleport_arrived 92:pose 93:pose_motion
94:outfit 95:view_player 96:watch_realms 97:voice_listen 98:voice 99:blast
100:wearing_gear 101:wearing 102:ping 103:set_operator 104:op_teleport
105:set_game_mode 106:op_teleport_player 107:op_give 108:op_new_dimension
109:op_samples 110:op_heal 111:op_clear 112:op_where 113:op_summon 114:op_inv
115:op_inv_set 116:op_inv_show 117:creative_stack 118:moderate 119:spy
120:portal_stroke 121:portal_opened 122:portal_closed 123:portal_lead
124:mob_snapshot 125:mob_hit 126:mob_notes 127:player_hit 128:player_lead 129:shots
130:portal_shot 131:mob_frame 132:folk_buy 133:mob_bottle 134:clock 135:realm_fire
136:set_clock 137:get_ground_items 138:drop_ground_item 139:fish_cast 140:fish_hook
141:fish_reel 142:break_loot 143:living_mobs 144:mob_fell 145:mine_ground_item
146:throw_ground_item 147:settle_ground_item 148:portal_ground_item
149:throw_ground_coins 150:take_ground_items 151:take_ground_item
152:release_ground_items 153:get_hung_pictures 154:take_built_picture
155:edit_hung_picture 156:get_realm_props 157:edit_realm_prop 158:take_shelf_item
159:edit_built_prop 160:break_realm_prop 161:get_vehicles 162:hitch_creature
163:place_vehicle 164:ride_vehicle 165:move_vehicle 166:take_vehicle 167:dungeon
168:dungeon_floor 169:shop_ask 170:place_gold_bag 171:reclaim_gear 172:recall_item
173:mirror_glow 174:bound_return 175:block_damage 176:block_motion
177:pebble_shower 178:lookup_dimensions
```

40 new client variants, in insertion order:

| arm | disc | variant | notes |
|---|---|---|---|
| 2 | 5 | `operator` | fields seen: `key` (pool has `operator_realmkey` adjacent) |
| 12 | 15 | `get_market` | pool has `gallery` next to it |
| 34 | 37 | `pantry_stock` | |
| 40 | 43 | `fair_clay` | fields `at`, `revision` |
| 52-61 | 55-64 | `put_work` (`local,index,total`), `fetch_work` (`work`), `open_work` (`work`), `create_traveler`, `send_work` (`work`), `publish_work` (`work`), `fetch_painting` (`work`), `fetch_book` (`work`), `tower_book`, `fetch_letter` (`work`) | library / traveler system |
| 66-69 | 69-72 | `reset_profile_scoped` (`confirmation`), `get_homes`, `switch_home` (`world`), `make_home` | |
| 72 | 75 | `mailbox` | field `view` |
| 106-116 | 109-119 | `op_teleport_player` (`player`), `op_give` (`player,count`), `op_new_dimension` (`set`), `op_samples` (`stacks`), `op_heal` (`player`), `op_clear` (`player`), `op_where` (`player`), `op_summon` (`kind,count,at`), `op_inv` (`player`), `op_inv_set` (`player,slots,after`), `op_inv_show` (`operator,slots`) | operator command set |
| 128 | 131 | `player_lead` | field `following` |
| 130 | 133 | `portal_shot` | fields `maker,reverse,entity,hostile,shot` |
| 139-141 | 142-144 | `fish_cast` (`habitat,bait`), `fish_hook`, `fish_reel` | |
| 154 | 157 | `take_built_picture` | field `projectile` |
| 159-160 | 162-163 | `edit_built_prop` (`built`), `break_realm_prop` (`broken`) | |
| 162 | 165 | `hitch_creature` | field `post` |
| 168 | 171 | `dungeon_floor` | field `fan` |

Three 1602 variants now hit an error arm instead of a serializer: the arms at index 4, 6
and 8 emit `the enum variant ClientMessage::PublishPainting|OpenBook|SendBottle cannot be
serialized` (verbatim strings in the 2001 pool). Their tag-name literals
(`publish_painting`, `painting`, `open_book`, `book`, `title`, `pages`, `send_bottle`,
`letter`) are no longer in the client pool.

### get_signs / edit_sign (the numbers our mods use)

| | 1602 | 2001 |
|---|---|---|
| get_signs | arm 25, disc **28**, arm VA `0x1406236B2` | arm 27, disc **30**, arm VA `0x1419341A4` |
| edit_sign | arm 26, disc **29**, arm VA `0x140626595` | arm 28, disc **31**, arm VA `0x14193634C` |

Both shifted by +2 (the `operator` and `get_market` insertions precede them).

Caveat on discriminants: the dispatch maps `d` to table index `d-3`, and the default index
(`26` in 1602, `163` in 2001) is also a real arm index, so `d=0..2` share an arm with one
higher variant. The arm numbering above is authoritative; `disc = arm+3` is the value the
code compares, but the exact meaning of `d=0..2` was not resolved. Our mods should key on
the arm address, not the number.

## 4. `hello` build value

2001 sends build **2026122001**. Evidence: ASCII `2026122001` at file `0x2EB13F6`
(VA `0x142EB33F6`, next to `pebble-shop-v1`) and the build path
`/build/pebble-stability/build/release-2026122001/win-cargo/...` at file `0x2F3C0E9`
(VA `0x142F3E0E9`). 1602: `2026121602` at file `0x2505E54` (VA `0x142507654`) and
`/tmp/pebble-public-2026121602/...` at file `0x270F1F6`. The wire JSON is unchanged:
`{"type":"hello","version":4,"name":...,"invite":...,"reconnect":...,"build":2026122001}`.

## 5. Field-level changes

### 5.1 High confidence (pool insertion adjacent to the message, corroborated by arm)
- `lay_track` gains `state` (and the arm shows `at,state,clear`; 1602 had only `clear`).
- `lay_field` gains `at,state` (1602 arm had `runs,shaft`).
- `wearing_gear` gains `token` (arm `cape,token`).
- `pose_motion` gains `motion` (the `motion` literal is now written by this arm too).
- `edit_chest` field `slot` -> `slots` (arm evidence; 2001 literals contain `slots`).
- `switch_test_realm` gains `total`.
- `direct_chat` gains `text`.
- `ride_vehicle` and `move_vehicle` gain `state`.
- `place_gold_bag` gains `token` (arm `token,filled`).
- `block_damage` gains `at,state`; `block_motion` gains `at,state,motion`.
- `break_loot` and `mine_ground_item` gain `state`.
- `receive_bottle` gains `seal`; `get_player_heads` and `get_blocks` gain `after`;
  `get_signs` gains `after` (1602 had it too - the arm extraction just missed it there).
- New arms' fields are listed in section 3.

### 5.2 Unresolved but important: `request`
No 2001 ClientMessage arm references the field literal `request`, and `request` left the
client name pool (independent confirmation from the name-pool agent's diff). In 1602
15 arms wrote it (`use_player_head`, `place_player_head`, `take_player_head`,
`peek_realm`, `block_flush_page`, `open_chest`, `chest_part`, `close_chest`,
`open_live_chest`, `seed_chest`, `shut_live_chest`, `couple_carts`, `take_ground_item`,
`take_vehicle`, `lookup_dimensions`). Two readings remain open: (a) the request id was
renamed/restructured in 2001, or (b) the literal was merged/outlined and the arm scan
misses it. Do not assume either; the servers echo this value today.

Arm-level field lists are LEA-derived and incomplete: a field serialized through a
non-inlined helper, or whose literal was merged, can be missing from an arm even when the
field still exists. Only the changes above that also have a pool insertion are high
confidence.

## 6. PB v4 record tags (nonce mechanism)

Same mechanism (8-byte big-endian nonce `PB<tag>\0<version>`, server pongs with +1), but
the tag/version set changed. Extracted from `mov r64, imm64` immediates (the ASCII is
stored byte-reversed, so a plain text search fails). Unique tags: 119 in 1602, 143 in 2001.

New in 2001: `PBFISH`, `PBGLRY`, `PBGRSI`, `PBHAND`, `PBHOME`, `PBHORS`, `PBMAIL`,
`PBORIG`, `PBPNTR`, `PBQCRS`, `PBROPE`, `PBUNDO`.

Version shifts (1602 -> 2001) for records the servers special-case:
- `PBMOTN`: 1602 has v3 (request) and v4 (reply); 2001 has only the v4 immediate
  (`0x3DEB1F`). The v3 request may now be built from parts - unverified.
- `PBGRND`: 1602 has only v4; 2001 has v3 and v4.
- `PBCHST`: 1602 has v4; 2001 has v3 and v4.
- `PBLRST`: 03/04 -> 05/06; `PBGRAV`: 03/04 -> 04/06; `PBGRWH`: 04 -> 06;
  `PBCHLV`: 03/04/06 -> 06/08/09/0a; `PBCHBA`: 03/04 -> 05/06;
  `PBPVPH`: 03/04/06 -> 04/06/07/08; `PBOUTF`: 03/04/06 -> 04/05/06;
  `PBOPER`: 03/06 -> 05/06; `PBSTOP`: 03/04/05 -> 04/05; `PBMODE`: 04 -> 03/04.
- Gone as immediates in 2001: `PBDUNG 02/04/06`, `PBMOBS 03`, `PBPRET 01`,
  `PBCLOK 03`, `PBGRRW 01`, `PBMATL 03`, `PBPROT 03`.
Absence is not proof of removal - a nonce can be assembled at runtime - but the version
pairs clearly moved. The generic "+1 pong" rule still works if the server does not
hardcode versions.

## 7. Formats and saves

Run of the existing decoders on a stored 1602 save
(`_re/state/progress-a4baae40d69a21f45fbd2ae9262bc2c9.json`, `decode_progress.py --summary`):
it parses cleanly - 26 top-level keys (`location`, `inventory`, `arrows_in_play`, `book`,
`arts`, `wands`, `bound_returns`, `graves`, `health`, `mana`, `bonus_health`, `bonus_mana`,
`soul_crystals`, `portal_origins`, `stand_portals`, `world_objects`, `heads`, `auction`,
`kofi_reward_received`, `kofi_trophy_received`, `shop_received`, `grave_returned`,
`tier_capes_received`, `home_time`, `chest_commit`, `chest_live`), gzip pages, 11-page
payload. `python -m _re.test_decode_formats`: 21 tests, OK (1 skipped). `decode_pbw.py`
was not exercised - no PBW1 sample exists on this machine.

The decoder is schema-agnostic (it only unwraps pages, gunzips and walks JSON), so it
needs no code change for 2001. The documented field tables do:

| type | 1602 | 2001 | change |
|---|---|---|---|
| `Snapshot` (progress payload) | 23 elements | **24** | `home_seed` inserted before `chest_commit` |
| `Inventory` | 22 | 22 | unchanged field count; all documented fields still referenced |
| `PlayerSave` (offline) | 39 | **43** | `balloon_posts`, `carvings`, `fence_lines`, `leads` |
| `Dim` | 27 | 27 | unchanged |
| `Location` | 4 | 4 | unchanged |
| `settings.json` | - | - | `connected_textures`, `texture_overlays`, `pixel_actors`, `controller` |

Evidence: `struct Snapshot with 24 elements` at file `0x2DEDE3C` (1602: 23 at `0x2656CEB`);
`struct PlayerSave with 43 elements` at file `0x2DECE5C` and `0x2E1F2F0`;
`struct Inventory with 22 elements` at `0x2DED6FA`/`0x2E1F528`;
`struct Dim with 27 elements` at `0x2DECBC2`; `struct Location with 4 elements` at
`0x2DEDD58`. The new PlayerSave field names were also found as referenced literals in
2001 (4 additions = exactly 39 -> 43). The settings names come from the settings serde
run (`keybindsgraphicsconnected_texturestexture_overlays...pixel_actors...controller...`)
which now sits in front of `struct Inventory with 22 elements`.

Local save layout is unchanged in 2001: `PEBBLE_SAVES`, `settings.json`, `player.json`,
`world.bin.gz`, `dims.json` all still occur as literals (e.g. `PEBBLE_SAVES` at file
`0x26C48ED`, `0x26E1608`, `0x2EB14B8`).

What must be updated for 2001 in the docs: FORMATS.md 1.2 (Snapshot 24, `home_seed`),
1.6 (PlayerSave 43 + the four new fields), SAVES.md 3 (the four settings keys) and the
element counts in the evidence index. PBW1 (FORMATS.md 2) is unchanged as far as strings
show (`Dim` still 27); no 2001 world file was produced, so this is unverified at the
sample level. A 2001 save was not available - the running game's profile was not touched.

## 8. What both servers must change

Applies to `znw_pb-server` (C#, submodule not checked out in this working copy) and
`_re/server.py` (Python).

1. **Build number / version gate.** Any hardcoded `2026121602` (minimum build, update
   gate, `hello` validation, logs) must accept `2026122001`. `_re/server.py` does not gate
   on build today; check the C# server for a build check (`update_required`).
2. **New client messages (40).** The Python dispatcher's fallback
   (`_re/server.py:~6669`, `log(f"  (unhandled {t})")`) silently drops unknown types, so a
   2001 client retries forever on anything that expects a reply. Minimum: log and ignore
   them explicitly (no error frame). Recommended handlers, by feature:
   - homes: `get_homes`, `switch_home`, `make_home` (and send `homes`/`home_rejected`);
     the `homes` reply shape is now derived (section 8a)
   - mail: `mailbox` (and `mailbox`, `letter_available`)
   - library/traveler: `put_work`, `fetch_work`, `open_work`, `create_traveler`,
     `send_work`, `publish_work`, `fetch_painting`, `fetch_book`, `tower_book`,
     `fetch_letter` (and the matching `work_*`, `personal_saved`, `traveler_created`)
   - market: `get_market` (and `market_board`)
   - storage: `pantry_stock` (and `pantry_stock`)
   - fair: `fair_clay` (and `fair_workers`, `deck_impact`)
   - operator: `operator`, `op_teleport_player`, `op_give`, `op_new_dimension`,
     `op_samples`, `op_heal`, `op_clear`, `op_where`, `op_summon`, `op_inv`,
     `op_inv_set`, `op_inv_show` (and the `op_*` server replies)
   - misc: `player_lead`, `portal_shot`, `fish_cast`, `fish_hook`, `fish_reel`,
     `take_built_picture`, `edit_built_prop`, `break_realm_prop`, `hitch_creature`,
     `dungeon_floor`, `reset_profile_scoped` (and `player_lead`, `dungeon_volley`,
     `fishing_line`, `fishing_bite`, `sleepers`)
3. **`request` echo.** Both servers echo the client's `request` value in replies
   (`chest_opened`, `ground_taken`, `player_head_edit_rejected`, ...). If 2001 really
   dropped/renamed the field (section 5.2), every echo must follow the new shape; if it
   was only outlined, nothing changes. Confirm with one live 2001 client before editing.
4. **PB record pongs.** Keep the generic nonce+1 reply (never hardcode versions). Update
   any version table for `PBMOTN`, `PBGRND`, `PBCHST`, `PBMOBS`, `PBFRTV` and add the new
   records (`PBFISH`, `PBHORS`, `PBMAIL`, `PBHOME`, `PBHAND`, `PBGLRY`, `PBGRSI`,
   `PBORIG`, `PBPNTR`, `PBQCRS`, `PBROPE`, `PBUNDO`) to any allow/deny lists.
5. **Progress payload.** If the server parses the save JSON, it must tolerate the new
   `Snapshot.home_seed` (24 fields). Storing pages opaquely needs no change. The Home
   seed is now also inside the client's progress, so a server that keeps its own
   `home_seed` in `welcome`/`joined` should keep them consistent.
6. **New realm-scoped stores** (only if the features are implemented): homes directory,
   mailbox/letters, work/traveler boards, market, pantry, fair, fishing, sleepers.
7. **`homes` tag.** Add it to the server-message name tables if the C# server enumerates
   known ServerMessage tags - it is a new tag whose literal is not in the server pool.

## 8a. The `homes` reply (derived from the 2001 binary)

`list` is not an array. The client's serde code decodes it as a struct named `List`
with five required fields; an empty array fails with `invalid length 0, expected
struct List with 5 elements` and the client drops the connection (observed: 4
reconnects, then "Lost connection to the server").

```
ServerMessage::Homes { list: List }
List  { active: u32, worlds: [Entry], slots: u32, used: u32, test: bool }
Entry { world: u32, kind: Kind, locked: bool }
Kind  = "first" | "old" | "extra"
```

Evidence (image base `0x140000000`):
- `0x142782988` = `liststruct variant ServerMessage::Homes with 1 element` - the
  merged literal giving both the field name (`list`, len 4) and the serde metadata.
- `sub_141084260` is the Homes arm (it builds variant index 81) and `sub_141045FB0`
  is the `List` deserializer (only caller: the Homes arm). `List`'s field names come
  from the static array at `0x14277F7B8` (`active`,`worlds`,`slots`,`used`,`test`)
  and the error `struct List with 5 elements`.
- Field types: `active`/`slots`/`used` go through `sub_141041F10` (an integer
  visitor that rejects values above `0xffffffff`, i.e. u32); `worlds` through
  `sub_141146E30` -> `sub_1407A5750` (`Vec<Entry>`); `test` through `sub_1407AFE40`
  (bool, accepts only the bool content kind).
- `Entry`: `sub_1411B9BF0` matches `world` (`0x14277F777`), `kind`, `locked`
  (`0x14277F788`); `world` is deserialized as u32, `kind` by `sub_141045760`
  (externally tagged enum, names `first`/`old`/`extra` at `0x14277F828`), `locked`
  as a bool.
- Consumer: the homes menu `src_multiplayer_homes_menu_rs_389` (`0x14045B440`)
  compares `active` with each entry's `world` to label a row "Active", offers
  "Create" while `used < slots` and shows "No free slots" otherwise, and shows
  "Mirror required" for a locked entry.

`world` is an opaque u32 token; the client echoes it back in `switch_home { world }`.
One Home per player: `{"active":1,"worlds":[{"world":1,"kind":"first","locked":false}],
"slots":1,"used":1,"test":false}`. `home_rejected` has one field (`struct variant
ServerMessage::HomeRejected with 1 element`, `0x1427829D0`), but its field name and
type are not derived yet, so `switch_home`/`make_home` stay unanswered.

## 9. Confidence and gaps

High confidence (structural, reproduced in both builds):
- ServerMessage table: 158 -> 190 entries, pure insertions (the 1602 read reproduces the
  documented list exactly).
- ClientMessage arm table: 139 -> 179 arms, with the listed 40 insertions; get_signs
  28 -> 30 and edit_sign 29 -> 31 (1602 values validated).
- Build value 2026122001; pool/table VAs; the three error arms.
- Save struct counts 24 / 22 / 43 / 27 / 4 and the new field names.

Lower confidence / open:
- Exact per-message field lists of existing variants: LEA-derived, incomplete, and
  affected by literal merging. `request` is the biggest open item (section 5.2).
- Discriminants `d=0..2` (the default arm) are not explained; use arm addresses.
- The PB tag set is from imm64 immediates only; runtime-assembled nonces are invisible.
- No 2001 runtime exists for confirmation: no capture, no save, no live handshake.
- The shared Binary Ninja database (`bn-2001/Pebble-2001.bndb`) was still being built
  when this pass ended; HLIL confirmation of the serializer arms, the `request` question
  and the exact field schemas should be done with it when it is available.
