# Build 2801 - wire protocol and message inventory diff (2301 -> 2801)

> Derived from the 2801 exe, 2026-12-31. Static re-derivation only: no 2801
> client was run. Runtime facts that are older are labelled with the build
> they were observed on. No repository code was changed by this analysis;
> the one-off scripts live outside the repo in
> `%TEMP%\opencode\proto2801\`.

- build: `2026122801`, `Pebble.exe` 64,183,808 bytes, SHA-256
  `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
  image base `0x140000000`, PE timestamp 1798602158 (2026-12-30 03:42:38 UTC).
  Path: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`.
- baseline: build `2026122301` (`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  54,808,064 bytes, PE timestamp 1798014926, image base `0x140000000`), path
  `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`.
- all addresses are preferred-base VAs (`0x140000000` + RVA).
- drift report for the byte-patch side: `docs/builds/2801/drift.md` (`unchanged=21
  moved=63 ambiguous=43 not_found=20 cave=67`).

**Answer in one line:** 2801 is **not** wire-compatible with 2301. It is the first
build since 1602 that adds message variants: `ServerMessage` 190 -> 223 tags
(34 added, `check_cage` removed; `cage_release` 3 -> 6, `leaderboard` 1 -> 2,
`op_given` 2 -> 3), `ClientMessage` 164 -> 197 serializer-table entries
(36 frames added, `cage_exit`/`lay_track`/`lay_field` removed, three existing
frames changed fields: `drive_cart` +`yaw`, `op_give` +`data`, `leaderboard`
-`standing`), and the save structs keep `Snapshot`/`PlayerSave`/`Book` but grow
`Location` +`hub`, `Dim` +`card` +`parts`, `Inventory` +`campfire_fish`.
`hello` is unchanged and sends `build: 2026122801`. For our server the one frame
we send whose shape changed is `leaderboard`: it now needs a `places` field next
to `rows`, and the 2801 client no longer sends `standing` in its request.

## 0. Method

- `pefile` byte scans and direct VA reads; `capstone` 5.0.7 targeted disassembly.
- The two name pools were located by printable-run expansion from known tokens
  and the message tag table / serializer arm tables were decoded from the
  binaries (section 1).
- `ServerMessage` variants: ordered 16-byte `(ptr,len)` tag table (decoded in
  both builds); `serde` metadata `struct variant ServerMessage::X with N element(s)`
  (regex over the whole image, both builds).
- `ClientMessage` variants: the serializer dispatch (`sub rax,3 ; mov ecx,default ;
  cmovae rcx,rax ; ... ; movsxd rcx,[rax+rcx*4] ; add rcx,rax ; jmp rcx`), its
  rel32 arm table, and a CFG walk of every arm collecting `lea rdx,[rip+ptr]` +
  `mov r8d,len` field-name writes (plus the fixed-name helper calls described in
  section 3.3).
- `_re/xrefs_rip` for the build-string references.
- Save structs: the `(ptr,len)` field arrays of `Snapshot`, `PlayerSave`, `Book`,
  `Location`, `Dim`, `Inventory`, `List`, `Entry` found by their field sequences
  and compared between the builds.
- No game launch, no edits to the exes.
- The 2301 `build_drift.py` protocol probe reported `message-name pool ... -> new
  None` because `MESSAGE_POOL_HINT = 0x14237DB48` (`_re/build_drift.py:65`) is a
  1602 address: in 2301 that address holds a 2-byte printable run, so the seed
  search has nothing to find. The real pool is at the VAs in section 1.

## 1. Where the vocabulary lives in 2801, and the name delta

| item | 2301 | 2801 | delta |
|---|---|---|---|
| ClientMessage name/field pool | `0x142E52520`, 3092 B | `0x143737250`, 3598 B | +506 B |
| ServerMessage name pool | `0x142E54A28`, 2079 B | `0x14373A810`, 2366 B | +287 B |
| ServerMessage tag table (16-byte `(ptr,len)`) | `0x142E55248`, 190 entries | `0x14373B150`, 223 entries | +34 inserted, 1 removed |
| ClientMessage serializer dispatch | `0x14152AD44` in fn `0x14152AD30..0x14152FD02`, default `0xa3` (163) | `0x141ED9992` in fn `0x141ED9980..0x141EE2AE0`, default `0xc4` (196) | default arm +33 |
| ClientMessage arm table (rel32) | `0x142E4C6A8`, 164 entries (arms 0..162 + default 163) | `0x14372FC1C`, 197 entries (arms 0..195 + default 196) | +33 frames |
| ClientMessage panic arms | 3 (`PublishPainting`, `OpenBook`, `SendBottle`) | 3 (same) | none |
| `serde` metadata entries (`struct/enum ... with N element(s)`) | 473 | 576 | +103 |
| `ServerMessage::` metadata variants | 184 (6 unit variants have none) | 217 (same 6 unit variants) | +33 |
| build string (hello) | `0x142E6502E` `2026122301` | `0x143744A76` `2026122801` | value |

Pool starts (2801): `0x143737250` begins `typehelloversioninvitereconnectbuildjoinoperator_realm...`;
`0x14373A810` begins `protection_locksprotection_refusedprotection_correctionswelcomejoined...`.
The 2301 pools begin with the same bytes at `0x142E52520` / `0x142E54A28`.

### 1.1 Message-name delta (token level, authoritative)

**ServerMessage tag table** (`0x142E55248` 190 entries -> `0x14373B150` 223
entries): **34 names inserted, 1 name removed (`check_cage`), no renames or
reorderings of the common names**. Inserted (2801 index, tag-table entry VA):

| 2801 index | name | entry VA | 2801 index | name | entry VA |
|---:|---|---|---:|---|---|
| 34 | `build_choice` | `0x14373B370` | 147 | `op_wand_given` | `0x14373BA80` |
| 44 | `machine_news` | `0x14373B410` | 169 | `struck` | `0x14373BBE0` |
| 45 | `machine_turned` | `0x14373B420` | 170 | `body` | `0x14373BBF0` |
| 54 | `sign_replacement` | `0x14373B4B0` | 171 | `bag_kept` | `0x14373BC00` |
| 55 | `sign_board_changed` | `0x14373B4C0` | 172 | `bag_later` | `0x14373BC10` |
| 56 | `sign_board_rejected` | `0x14373B4D0` | 173 | `bag_whole` | `0x14373BC20` |
| 64 | `stowed` | `0x14373B550` | 182 | `odd_told` | `0x14373BCB0` |
| 68 | `tank_said` | `0x14373B590` | 184 | `passenger` | `0x14373BCD0` |
| 69 | `tank_clock` | `0x14373B5A0` | 188 | `false_moon` | `0x14373BD10` |
| 82 | `arms` | `0x14373B670` | 198 | `canvas_changed` | `0x14373BDB0` |
| 83 | `draft_ready` | `0x14373B680` | 218 | `grave_broken` | `0x14373BEF0` |
| 84 | `draft_signed` | `0x14373B690` | 221 | `golem` | `0x14373BF20` |
| 94 | `visit` | `0x14373B730` | 222 | `block_art` | `0x14373BF30` |
| 95 | `post` | `0x14373B740` | | | |
| 100 | `account_look` | `0x14373B790` | | | |
| 101 | `achievements` | `0x14373B7A0` | | | |
| 102 | `worlds_been` | `0x14373B7B0` | | | |
| 103 | `press_refused` | `0x14373B7C0` | | | |
| 133 | `emote` | `0x14373B9A0` | | | |
| 135 | `armor_preference` | `0x14373B9C0` | | | |
| 136 | `armor_combat` | `0x14373B9D0` | | | |

Removed: `check_cage`, 2301 index 39, entry `0x142E554B8`, string `0x142E54C3F`
(len 10). `arms`, `visit`, `post`, `emote`, `armor_preference`, `body`,
`golem`, `passenger` reuse strings outside the ServerMessage pool (the tag entry
points into the ClientMessage pool or another shared literal, e.g. `visit`
`0x143737880`, `post` `0x143737885`, `body` `0x143737963`, `emote`
`0x143737A2E`), which is why the raw ServerMessage-pool diff below does not show
every inserted name.

**ClientMessage arms** (`0x14152AD44` table 164 entries -> `0x141ED9992` table
197 entries): **36 frames added, 3 removed, no renames**. Removed:

| 2301 arm | disc | name | arm VA | 2301 fields |
|---:|---:|---|---|---|
| 42 | 45 | `cage_exit` | `0x14152ED73` | `realm, cell, offer, side` |
| 44 | 47 | `lay_track` | `0x14152F5D8` | `realm, at, state` |
| 45 | 48 | `lay_field` | `0x14152F8FC` | `realm, at, state, run` |

Added (2801 arm / disc / arm VA, fields in serializer order; the full table
including the shift of every common frame is Appendix B):

| arm | name | fields | arm | name | fields |
|---:|---|---|---:|---|---|
| 18 | `set_look` | look, number | 69 | `draft_write` | draft, pages, page, at, cut, text |
| 26 | `build_request` | realm, request | 70 | `draft_keep` | draft, hash |
| 27 | `orchard_floor` | realm, at, samples | 71 | `draft_sign` | draft, title, hash |
| 32 | `replace_sign` | realm, request, commit | 88 | `visit` | ask |
| 33 | `edit_sign_board` | realm, position, expected, back, lines, size, bold | 89 | `post` | ask |
| 39 | `break_grave` | realm, request, position, rest | 100 | `greeted` | (none) |
| 42 | `seed_loot_chest` | realm, request, store | 101 | `get_worlds_been` | from |
| 43 | `spill_player_head` | realm, position | 105 | `body` | report |
| 44 | `stow_chests` | realm, game, edit, groups, from, matching | 106 | `bag_open` | digest |
| 45 | `sort_chest` | realm, game, edit, cells | 107 | `bag_change` | seq, rev, owes, index, total, data |
| 52 | `cage_seen` | realm, cages | 108 | `bag_save` | seq |
| 53 | `cage_born` | realm, birth, ok | 120 | `emote` | seq, emote |
| 55 | `call_lift` | realm, at, gallery | 122 | `armor_preference` | hidden |
| 57 | `turn_machine` | realm, request, cell, seen | 136 | `op_wand` | words |
| 58 | `tank` | realm, game, edit, cell, ask | 163 | `mobs_seen` | (none) |
| 66 | `press_copy` | realm, position, work, item, slot | 164 | `odd_deal` | realm, actor, deal |
| 67 | `draft_open` | draft, work, book | 177 | `harvest_ground_item` | realm, item, cell, state, hand |
| 68 | `draft_paint` | draft, runs | 188 | `break_canvas` | realm, position, expected, tile |

The 3 error arms keep their names and positions in the table: arm 4
`ClientMessage::PublishPainting`, arm 6 `ClientMessage::OpenBook`, arm 8
`ClientMessage::SendBottle` (`the enum variant ClientMessage::<Name> cannot be
serialized`, 2301 `0x142E52564`/`0x142E525B5`/`0x142E52602`, 2801
`0x143737294`/`0x1437372E5`/`0x143737332`).

### 1.2 Raw pool diff (aligned char-level segments)

These are `difflib.SequenceMatcher` opcodes over the pool strings; they are
evidence for aligned insertions/deletions but not a message list (the pools are
concatenated literals with string interning, so a name that moves or is shared
elsewhere shows up as a delete+insert, e.g. `request`, `kind`, `hit`, `seen` in
the ClientMessage pool still exist in 2801). Token-level truth is 1.1.

ServerMessage pool `0x142E54A28` (2079) -> `0x14373A810` (2366):

```text
insert old[479:479] '' -> new[479:491] 'uild_choiceb'
   old: 'block_snapshot_pageblock_snapshot_cellsb'|''|'locks_changedfair_workersdeck_impactbuil'
   new: 'block_snapshot_pageblock_snapshot_cellsb'|uild_choiceb|'locks_changedfair_workersdeck_impactbuil'
delete old[536:546] 'heck_cagec' -> new[548:548] ''
   old: '_workersdeck_impactbuild_carrylab_carryc'|heck_cagec|'age_releaseballoon_flightcarry_actormach'
   new: '_workersdeck_impactbuild_carrylab_carryc'||'age_releaseballoon_flightcarry_actormach'
insert old[595:595] '' -> new[597:623] 'machine_newsmachine_turned'
   new ctx: 'seballoon_flightcarry_actormachine_power'|machine_newsmachine_turned|'block_flush_update_pageblocks_rejectedbl'
insert old[711:711] '' -> new[739:792] 'sign_replacementsign_board_changedsign_board_rejected'
   new ctx: 'h_rejectedsignssign_changedsign_rejected'|sign_replacementsign_board_changedsign_board_rejected|'chestschests_changedchest_openedchest_re'
insert old[796:796] '' -> new[877:883] 'stowed'
   new ctx: 'chest_preparedchest_committedchest_slots'|stowed|'furnacesfurnace_changedfurnace_editedtan'
insert old[833:833] '' -> new[920:939] 'tank_saidtank_clock'
   new ctx: 'wedfurnacesfurnace_changedfurnace_edited'|tank_saidtank_clock|'chest_editedbed_claimsprogressinventory_'
insert old[982:982] '' -> new[1088:1111] 'draft_readydraft_signed'
   new ctx: 'letraveler_createdwork_readywork_content'|draft_readydraft_signed|'work_unavailablepersonal_savedprogress_r'
insert old[1132:1132] '' -> new[1261:1309] 'account_lookachievementsworlds_beenpress_refused'
   new ctx: 't_rejectedhomeshome_rejectedfriends_page'|account_lookachievementsworlds_beenpress_refused|'dimension_aboutsupporter_chatstyled_chat'
insert old[1419:1419] '' -> new[1596:1608] 'armor_combat'
   new ctx: 'teleport_landingposesposes_movingoutfits'|armor_combat|'watched_posesblast_wavepongerrorupdate_r'
insert old[1493:1493] '' -> new[1682:1695] '_givenop_wand'
   new ctx: 'date_requiredoperator_changedmoderatedop'|_givenop_wand|'_givenop_dimension_readyop_samples_ready'
insert old[1648:1648] '' -> new[1850:1882] 'struckbag_keptbag_laterbag_whole'
   new ctx: 'odedimension_outlinemob_rolesplayer_hurt'|struckbag_keptbag_laterbag_whole|'combatantshit_refusedplayer_slainodd_tol'
insert old[1681:1681] '' -> new[1915:1923] 'odd_told'
insert old[1708:1708] '' -> new[1950:1960] 'false_moon'
insert old[1820:1820] '' -> new[2072:2086] '_changedcanvas'
   new ctx: 'pedground_takenhung_pictureshung_picture'|_changedcanvas|'_changedhung_picture_rejectedrealm_props'
insert old[2064:2064] '' -> new[2330:2342] 'brokengrave_'
   new ctx: '_entriesdimension_addedgrave_ownedgrave_'|brokengrave_|'returnssleepersblock_art'
insert old[2079:2079] '' -> new[2357:2366] 'block_art'
   new ctx: 'on_addedgrave_ownedgrave_returnssleepers'|block_art|''
```

ClientMessage pool `0x142E52520` (3092) -> `0x143737250` (3598): the aligned
segments are in the appendix (C). Highlights: `set_looknumber` inserted after
`publish_head_look`; `build_requestorchard_flooratsamples` after
`get_block_snapshot`; `replace_signcommitedit_sign_boardbacklinesbold` after
`edit_signexpectedsign`; `break_graverest`;
`seed_loot_chestspill_player_headstow_chestsgameeditgroupsfrommatchingsort_chest`;
`turn_machinecelltankask`; `press_copy...draft_signtitle`;
`world` / `visitpost`; `greetedget_worlds_been`;
`bodyreportbag_opendigestbag_changeseqrevowesbag_save`; `ticket`;
`emote`; `armor_preferencehidden`; `op_wandwords`;
`mobs_seentodd_dealactordeal`; `state`; `harvest_ground_itemhand`;
`break_canvastile`; `passengersay`; `golem`.

### 1.3 New field-name tokens

Only two new field-name tokens appear anywhere in the two 2801 pools that are
not substrings of any 2301 pool string:

- `cages` - `cage_seen` (2801 arm 52, `lea rdx` at `0x141EDC11D`)
- `digest` - `bag_open` (2801 arm 106, `lea rdx` at `0x141EDC8D3`)

All other added names are message names or fields of new messages that reuse
existing tokens (e.g. `yaw`, `seal`, `data`, `draft`, `hash`, `pages`, `line`,
`body`, `tank`, `samples`, `lines`, `bold`).

## 2. ServerMessage variants: 190 -> 223

Tag table 2301 `0x142E55248` (190 entries) vs 2801 `0x14373B150` (223 entries).
Token-level diff (tag order):

```text
insert 2301[34:34] [] -> 2801[34:35] ['build_choice']
delete 2301[39:40] ['check_cage'] -> 2801[40:40] []
insert 2301[44:44] [] -> 2801[44:46] ['machine_news', 'machine_turned']
insert 2301[52:52] [] -> 2801[54:57] ['sign_replacement', 'sign_board_changed', 'sign_board_rejected']
insert 2301[59:59] [] -> 2801[64:65] ['stowed']
insert 2301[62:62] [] -> 2801[68:70] ['tank_said', 'tank_clock']
insert 2301[74:74] [] -> 2801[82:85] ['arms', 'draft_ready', 'draft_signed']
insert 2301[83:83] [] -> 2801[94:96] ['visit', 'post']
insert 2301[87:87] [] -> 2801[100:104] ['account_look', 'achievements', 'worlds_been', 'press_refused']
insert 2301[116:116] [] -> 2801[133:134] ['emote']
insert 2301[117:117] [] -> 2801[135:137] ['armor_preference', 'armor_combat']
insert 2301[127:127] [] -> 2801[147:148] ['op_wand_given']
insert 2301[148:148] [] -> 2801[169:174] ['struck', 'body', 'bag_kept', 'bag_later', 'bag_whole']
insert 2301[156:156] [] -> 2801[182:183] ['odd_told']
insert 2301[157:157] [] -> 2801[184:185] ['passenger']
insert 2301[160:160] [] -> 2801[188:189] ['false_moon']
insert 2301[169:169] [] -> 2801[198:199] ['canvas_changed']
insert 2301[188:188] [] -> 2801[218:219] ['grave_broken']
insert 2301[190:190] [] -> 2801[221:223] ['golem', 'block_art']
```

### 2.1 Struct-variant metadata (`struct variant ServerMessage::X with N element(s)`)

- New in 2801 (34 names = the 34 new tags): `BuildChoice 5`, `MachineNews 2`,
  `MachineTurned 2`, `SignReplacement 3`, `SignBoardChanged 3`,
  `SignBoardRejected 3`, `Stowed 5`, `TankSaid 4`, `TankClock 1`, `Arms 1`,
  `DraftReady 2`, `DraftSigned 3`, `Visit 1`, `Post 1`, `AccountLook 3`,
  `Achievements 1`, `WorldsBeen 5`, `PressRefused 2`, `Emote 5`,
  `ArmorPreference 2`, `ArmorCombat 2`, `OpWandGiven 1`, `Struck 5`,
  `Body 1`, `BagKept 4`, `BagLater 2`, `BagWhole 5`, `OddTold 2`,
  `Passenger 2`, `FalseMoon 2`, `CanvasChanged 6`, `GraveBroken 4`,
  `Golem 2`, `BlockArt 1`.
- Removed in 2801: `CheckCage` (2301 arity 3), metadata at `0x14272DF25`.
- **Changed arity (3 variants):**

| variant | 2301 metadata VA / arity | 2801 metadata VA / arity | 2301 fields | 2801 fields |
|---|---|---|---|---|
| `ServerMessage::CageRelease` | `0x14272DF73` / 3 | `0x142F02FD4` / 6 | `realm, at, mob` (FIELDS `0x142E56368..0x142E56388`) | `realm, cage, at, mob, birth, make` (FIELDS `0x14373C928..0x14373C978`) |
| `ServerMessage::Leaderboard` | `0x14272F420` / 1 | `0x142F0481E` / 2 | `rows` (FIELDS `0x142E577C0`) | `rows, places` (FIELDS `0x14373D270` -> `0x14373D260` len 4, `0x14373D264` len 6) |
| `ServerMessage::OpGiven` | `0x14273022D` / 2 | `0x142F05C95` / 3 | 2 fields, inline field `count` | 3 fields, inline field `count`; the new field name is not isolated (the added field is not inline; likely `data`, see the ClientMessage `op_give` change in 3.3 - unverified) |

The 6 unit variants with no metadata are the same in both builds:
`progress_saved`, `test_realm_changing`, `profile_reset`, `supporter_reward`,
`op_healed`, `op_cleared`.

#### Painting saves (follow-up, 2027-01-01)

Wall placement uses a separate exchange from signing. A live 2801
`edit_hung_picture` sent `expected:0` with `hung:{"wall":4,"extra":[1,1,0,0],"item":339}`.
The server stores the entry under the realm and position. `hung:null`
removes it. The client field tables are:

| 2801 VA | Structure | Fields |
|---|---|---|
| `0x143009F40` | Hung | wall, extra, item, art |
| `0x143009FA0` | HungEntry | position, revision, hung |
| `0x143009FD0` | HungArt | work_id, what, w, h, res, px, title, author, signed, player_signed, region |
| `0x14373CE40` | hung_picture_changed | realm, by, entry |
| `0x14373CE70` | hung_picture_rejected | realm, entry, reason |
| `0x14373E4E0` | canvas_changed | realm, by, position, entries, cut, pixels |

`HungArt` skips defaults (`0x1417EC768` onwards); `what` is a byte
(`0x1417EC791`), unlike the `"Painting"` string in a personal work.
Inline `px` is a string. A wall entry with just `art:{"work_id":[...]}`
causes the client to request `fetch_work`. The server retains a compressed
copy with the realm until the last reference is removed. Signing and
hanging do not publish the painting to the gallery.
`get_hung_pictures` returns a `hung_pictures` page with `realm`,
`revision`, `entries`, and `next`. The separate tile-cut operation
`break_canvas` remains unimplemented.

`draft_open` also carries `w,h` in live painting requests (`book:false`).
The reply tables at `0x14373CFD0` and `0x14373D1A0` give `draft_ready
{draft,ok}` and `draft_signed {draft,work,data}`. The pending sign times
out after eight seconds (`0x14012F390`, float at `0x142E7183C`).

`0x14012E940` initializes 256 palette bytes per tile to 63. `0x1418CEE40`
builds the differences; `0x14012F7F0` sends up to 1,800 per `draft_paint`
as base64 of `(offset:u16le, length:u8, colour:u8)` records. `0x141CC1570`
hashes the compact unsigned Art JSON with SHA-256. A 1x1 white painting
with pixel zero set to 24 (`AAABGA==`) hashes to
`799a0be5ba5487cfca6a9339a239f95d76f2186f3234404eb3c3d6a4871eec1c`.

The dev server test sent open, paint, keep and sign on a 2x3 canvas,
then reconnected and fetched the returned 16-byte work ID. The 2801
decoder (`0x14047823B`, calls `0x14173D8D0` and `0x1408B1E90`) under
Unicorn read the fetched base64/gzip Art JSON with all 1,536 pixels,
title, author and both signed flags intact. This tests the payload and
server exchange independently of the easel UI.

### 2.2 Key ServerMessage indices (2301 -> 2801)

`welcome` 3->3, `joined` 4->4, `realms` 5->5, `dimension_directory` 9->9,
`shared_book` 12->12, `market_board` 16->16, `realm_peek` 30->30,
`blocks` 31->31, `block_snapshot_page` 32->32, `block_snapshot_cells` 33->33,
`blocks_changed` 34->35, `progress` 65->73, `progress_saved` 67->75,
`personal_saved` 75->86, `progress_rejected` 76->87, `homes` 81->92,
`roster` 83->96, `friends` 84->97, `friends_page` 85->98,
`leaderboard` 86->99, `dimension_about` 87->104, `chat` 88->105,
`styled_chat` 90->107, `name_styles` 91->108, `wearing` 103->120,
`mailbox` 105->122, `teleported` 112->129, `teleport_landing` 113->130,
`poses` 114->131, `poses_moving` 115->132, `outfits` 116->134,
`error` 121->141, `update_required` 122->142, `operator` 123->143,
`game_mode` 137->158, `portal_opened` 140->161, `portal_lead` 142->163,
`mob_roles` 143->164, `mob_snapshot` 144->165, `clock` 159->187,
`ground_items` 160->189, `dimension_entries` 185->215,
`dimension_added` 186->216, `grave_owned` 187->217, `sleepers` 189->220.
The complete 2801 table is Appendix A.

## 3. ClientMessage arms: 164 -> 197 table entries

- 2301: dispatch `0x14152AD44` (`sub rax,3`), `mov ecx,0xa3` at `0x14152AD48`,
  arm table `0x142E4C6A8` (164 rel32 entries; 163 arms + default index 163 at
  `0x14152D4F4`), function `0x14152AD30..0x14152FD02`. 160 msg arms + 3 panic
  arms + default.
- 2801: dispatch `0x141ED9992` (`sub rax,3`), `mov ecx,0xc4` at
  `0x141ED9996`, `lea rax,[rip+0x1856273]` at `0x141ED99A2`, arm table
  `0x14372FC1C` (197 rel32 entries; 196 arms + default index 196 at
  `0x141EDECEC`), function `0x141ED9980..0x141EE2AE0`. 193 msg arms + 3 panic
  arms + default.
- `disc = arm + 3`; disc 0..2 map to the default arm (same scheme as 2001/2301).
  The wire protocol is JSON with a `type` string tag, so these indices are
  internal; our server dispatches by name.

### 3.1 Serializer shape change

2301 serializes through hand-written helpers that pass the tag name to
`0x141569540` (which writes the literal `type` at `0x142E52520` len 4, a colon,
then the caller's name) and pass field names to `0x141565F20` /
`0x141561A50` (generic named-field writers) or to fixed-name helpers. 2801 uses
serde-json style helpers: the arm writes `"type"` (`lea rdx` `0x143737250` len 4
+ `lea r9` tag name + `r8d=4`) and every field name is an explicit `lea rdx` +
`mov r8d,len` before a value serializer (no shared name table for fields).
Examples (2801 arm 0 `hello` at `0x141ED99B2`): `0x141ED99E7 lea rdx,[rip]
-> 0x143737250 'type'`, `0x141ED99EE lea r9,[rip] -> 0x143737254 'hello'`,
`0x141ED9A12 lea rdx -> 0x143737259 'version'` len 7, `0x141ED9A36 -> 'name'`
len 4, `0x141ED9A5A -> 'invite'` len 6, `0x141ED9A7E -> 'reconnect'` len 9,
`0x141ED9AAA -> 'build'` len 5. The 2301 equivalent is arm 0 at `0x14152AD64`
(`0x14152AD8E -> 0x142E52524 'hello'` len 5, `0x14152ADAD -> 'version'`,
`0x14152ADCF -> 'name'`, `0x14152ADE4 -> 'invite'`, `0x14152ADFC ->
'reconnect'`, `0x14152AE20 -> 'build'`).

### 3.2 Arm name diff

The token-level diff is in section 1.1. Complete 2801 arm list, with fields,
in Appendix B.

### 3.3 Field changes on common ClientMessage frames

A naive LEA comparison flags 11 frames; three are real changes and the other 7
are artifacts of 2301 helper-hidden fields. Evidence:

**Real changes (3):**

| frame | 2301 arm / disc / VA | 2301 fields | 2801 arm / disc / VA | 2801 fields | evidence |
|---|---|---|---|---|---|
| `drive_cart` | 41 / 44 / `0x14152B43A` | realm, cart, push | 51 / 54 / `0x141EE1EDE` | realm, cart, push, **yaw** | 2301 arm writes `0x14152B48A -> 'cart'` len 4 and `0x14152B49F -> 'push'` len 4, then `call 0x1415BCB70`; no `yaw`. 2801 arm writes `0x141EE1F9D lea rdx -> 0x14373704C 'yaw'` len 3 (`mov r8d,3` at `0x141EE1FA9`), `0x141EE1F99 add rsi,0x30`, `call 0x140B6D870`. |
| `leaderboard` | 77 / 80 / `0x14152F41E` | standing | 97 / 100 / `0x141EE0608` | (none) | 2301 arm writes tag `0x142E52A8A 'leaderboard'` then `call 0x141567F40` at `0x14152F461`; `0x141567F40` writes literal `'standing'` (`0x142E522B4` len 8, `mov r9d,8` at `0x141567F84`) and an object of two u32s (`mov edx,[rsi+8]`, `mov r8d,[rsi+0xc]` at `0x14152F457-0x14152F45E`). 2801 arm `0x141EE0608` writes only `"type":"leaderboard"` (`lea r9` `0x141EE0637 -> 0x1437378DA`) and returns. |
| `op_give` | 107 / 110 / `0x14152C0A4` | player, item, count | 135 / 138 / `0x141EE1420` | player, item, count, **data** | 2301 arm writes `player` (`0x14152C0EA`), `item` (`0x14152C104`), `count` (`0x14152C11E`) and ends (`jmp 0x14152FC65`). 2801 arm writes `player` (`0x141EE1480`), `item` (`0x141EE14A4`), `count` (`0x141EE14C8`), then tests `ebx = [rsi+0x20]` (`0x141EE1420 mov ebx,[rsi+0x20]`, `0x141EE14E8 test ebx,ebx`, `0x141EE14EA je 0x141EE1513`) and only then writes `0x141EE14F0 lea rdx -> 0x1437371B0 'data'` len 4 (`call 0x140B6DE60`, `0x141EE1505`). |

**Flagged by naive compare, verified unchanged (7):** `fetch_work` (arm 53),
`fetch_book` (59), `fetch_painting` (58), `fetch_letter` (61), `open_work` (54),
`send_work` (56), `publish_work` (57) all serialize field `work`, and
`receive_bottle` (arm 10) and `use_player_head` (arm 16) serialize `seal`; in
2301 these go through the shared helper `0x1415618B0`, which writes the caller's
name in `rdx` with a hardcoded `mov r9d, 4` at `0x1415618E9` (no `mov r8d` at
the call site, so a `lea rdx`+`mov r8d` scan misses them). Sites:
`0x14152EF52 lea rdx -> 0x142E52954 'work'` (the shared `work` tail reached from
arms 53-59 at `0x14152E5CD -> 0x14152EF4A`), `0x14152B9F6 lea rdx ->
0x142E51F3E 'seal'` (`receive_bottle`, call at `0x14152EF5F`), `0x14152F8DA lea
rdx -> 0x142E51F3E 'seal'` (`use_player_head`, call at `0x14152F8E7`). 2801
writes the same field names directly (`fetch_work` arm 65 at `0x141EDCDCA` ->
`0x143737734 'work'`; `receive_bottle` arm 10 at `0x141ED9DB6 -> 0x143736D70
'seal'`; `use_player_head` arm 16 at `0x141EDE3DE -> 0x143736D70 'seal'`).

**2301 baseline note - `get_market`:** the 2301 record
(`docs/builds/2301/protocol.md` section 2) says 2301 lost the named `gallery`
field. That is not what the 2301 code does: 2301 arm 12 (`0x14152AE84`) calls
`0x141565D80` at `0x14152AEC9`, and that helper writes the literal `gallery`
(`0x142E5266F` len 7: `lea r8,[rip+0x18ec8ac]` at `0x141565DBC`, `mov r9d,7`
at `0x141565DC3`) before the value. The 2103 arm wrote `gallery` at the call
site; 2301 moved the literal into the helper. 2801 arm 12 (`0x141EE177D`)
writes `gallery` directly (`0x141EE17D0 lea rdx -> 0x143737278`). So
`get_market` is unchanged 2301 -> 2801.

### 3.4 Frames we care about - 2801 field lists (full, serializer order)

All compared against 2301 (same extraction, helpers resolved):

| frame | 2301 arm | 2801 arm | 2801 fields | verdict |
|---|---:|---:|---|---|
| `hello` | 0 | 0 | version, name, invite, reconnect, build | identical |
| `join` | 1 | 1 | realm | identical (2301 writes `realm` via helper `0x141567340`, literal `0x142E52232` len 5) |
| `operator_realm` | 2 | 2 | key | identical |
| `get_progress` | 62 | 80 | (none) | identical |
| `save_progress` | 63 | 81 | index, total, data | identical |
| `pose` | 92 | 118 | position, yaw | identical |
| `pose_motion` | 93 | 119 | position, yaw, motion | identical |
| `player_hit` | 127 | 156 | target, hit | identical |
| `died` | 74 | 94 | cause | identical |
| `respawned` | 75 | 95 | (none) | identical |
| `get_blocks` | 23 | 24 | realm, after | identical |
| `get_block_snapshot` | 24 | 25 | realm | identical |
| `edit_blocks` | 25 | 28 | realm, edits | identical |
| `block_flush_page` | 26 | 29 | realm, request, edits, complete | identical |
| `chat` | 70 | 90 | text | identical |
| `channel_chat` | 73 | 93 | text, global, look, friends | identical |
| `direct_chat` | 71 | 91 | player, text | identical |
| `get_homes` | 67 | 85 | (none) | identical |
| `switch_home` | 68 | 86 | world | identical |
| `mailbox` | 72 | 92 | view | identical |
| `set_game_mode` | 105 | 133 | mode | identical |
| `wearing` | 101 | 129 | cape | identical |
| `wearing_gear` | 100 | 128 | cape, token | identical |
| `client_info` | 81 | 103 | install, platform | identical |
| `vitals` | 82 | 104 | dead, night, placed | identical |
| `milestone` | 79 | 99 | stage | identical |
| `ping` | 102 | 130 | nonce | identical |
| `leaving` | 83 | 109 | why | identical |
| `outfit` | 94 | 121 | outfit | identical (2301 helper `0x141568D50`) |
| `watch_realms` | 96 | 124 | realms | identical |
| `take_player_head` | 21 | 22 | realm, request, position | identical |
| `place_player_head` | 20 | 21 | realm, request, position, yaw, height, seal | identical |
| `use_player_head` | 16 | 16 | request, seal | identical (2301 `seal` via `0x1415618B0`) |
| `claim_player_head` | 15 | 15 | request | identical |
| `get_ground_items` | 137 | 168 | realm, after | identical |
| `take_ground_item` | 151 | 183 | realm, request, id, lost | identical |
| `edit_realm_prop` | 157 | 190 | realm, position, expected, prop, clear | identical |
| `break_realm_prop` | 160 | 193 | realm, broken | identical |
| `get_realm_props` | 156 | 189 | realm, after | identical |
| `get_signs` | 27 | 30 | realm, after | identical |
| `edit_sign` | 28 | 31 | realm, position, expected, sign | identical |

ServerMessage frames (metadata arity and FIELDS record chains):

| frame | 2301 arity | 2801 arity | field names (2301 = 2801 where compared) | verdict |
|---|---:|---:|---|---|
| `welcome` | 6 | 6 | version, player, reconnect, home_seed, home_terrain, mirror (2801 FIELDS `0x14373E400`; 2301 `0x142E58878`; `player` = `id,name,realm`, 2801 `0x143736F68`, 2301 `0x142E52238`) | identical |
| `joined` | 6 | 6 | realm, seed, terrain, revision, editable, home_size (2801 `0x14373E868`; 2301 `0x142E58A30`) | identical |
| `teleported` | 1 | 1 | field name not separately isolated (single-field FIELDS arrays are interned); 2301/2801 both carry `target` in the pool and the server sends `target` | arity identical; field name unverified |
| `progress` | 3 | 3 | index, total, data (2301 `0x142E575B8`; 2801 `0x14373D170`) | identical |
| `progress_saved` | unit | unit | (none) | identical |
| `progress_rejected` | 1 | 1 | (not sent by our server) | arity identical |
| `player_hurt` | 3 | 3 | realm, by, hit (2301 `0x142E57F00`; 2801 `0x14373DB10`) | identical |
| `styled_chat` | 6 | 6 | from, text, global, look, style, friends (2301 `0x142E57A08`; 2801 `0x14373D420`) | identical |
| `chat` | 2 | 2 | from, text (both) | identical |
| `mob_roles` | 3 | 3 | realm, authority, peers (2301 `0x142E57E90`; 2801 `0x14373DAA0`) | identical |
| `mob_snapshot` | 4 | 4 | realm, full, mobs, gone (2301 `0x142E57EC0`; 2801 `0x14373DAD0`) | identical |
| `outfits` | 1 | 1 | players (2801 `0x142F027A0` / `0x14373D228`; 2301 `0x142E577A0`) | identical |
| `poses_moving` | 2 | 2 | players, motions (2301 `0x142E57D28`; 2801 `0x14373D8C0`) | identical |
| `game_mode` | 1 | 1 | mode | identical |
| `ground_taken` | 6 | 6 | realm, request, id, stack, seq, carried (2301 `0x142E582C0`; 2801 `0x14373E478`) | identical |
| `mailbox` | 1 | 1 | page (both, in the `...from,to,text,page` field run) | identical |
| `homes` | 1 | 1 | list; `List` = active, worlds, slots, used, test (2301 `0x142E1C158`; 2801 `0x14305C900`); entry = world, kind, locked (2301 `0x142E1C108`; 2801 `0x14305C8B0`) | identical |
| `error` (all marker frames `\u0001...`, snap marker `\u0001\u001f`, entry-landing marker) | 1 | 1 | message | identical |
| `blocks`, `blocks_changed`, `blocks_rejected`, `blocks_refused`, `blocks_flushed`, `block_flush_rejected`, `block_snapshot_page`, `block_snapshot_cells`, `block_flush_update_page` | 4/4/2/3/3/3/4/5/5 | 4/4/2/3/3/3/4/5/5 | field run `...realm request id stack seq...`, `realm revision edits next`, `realm revision edits complete` is identical in the 2301 (`0x142e564d0`) and 2801 (`0x14373cab8`) tables | arity identical; key tables identical |

## 4. `hello` frame, build string and sites

- 2801 build string: `2026122801` at `0x143744A76`, **one** reference:
  `0x141FE4354 lea rcx, [rip + 0x176071B]` in function `0x141FE4350` (parses the
  decimal string to `u64` at run time, same shape as 2301).
- 2301 build string: `2026122301` at `0x142E6502E`, one reference:
  `0x141639E94 lea rcx, [rip + 0x182B193]` in function `0x141639E90`.
- `hello` field list is **identical** in both builds:
  `version, name, invite, reconnect, build` (2801 arm 0 at `0x141ED99B2`;
  2301 arm 0 at `0x14152AD64`). No field was added or reordered.
- The `build` field is written only when the value is non-zero in both builds:
  2301 `0x14152AE14 test ebp,ebp ; je 0x14152FC44 ; add rsi,0x50 ; lea rdx ->
  'build' ; call 0x1415AB6C0`; 2801 `0x141ED9A9E test ebx,ebx ; je
  0x141EDBB95 ; add rsi,0x50 ; lea rdx -> 0x14373726F 'build' ; call
  0x140B56FC0`. The value is `[rsi+0x50]` in both.
- `version` is read from `[rsi+0x58]` in both (2301 `movzx r9d, word [rsi+0x58]`
  at `0x14152ADA8`; 2801 `lea r9, [rsi+0x58]` at `0x141ED9A0E`); the integer
  value the client sends (protocol version 4 in 2301) was not re-measured
  statically. Our server does not validate it (`HandleHello` reads only `name`,
  `reconnect`, `invite` and `build`: `GameServer.Social.cs:74 state.Build =
  Json.ULong(msg, "build");`) and answers `welcome` with `("version", 4)`
  (`GameServer.Social.cs:132`).

## 5. Progress / save codec and the build number

- The 2801 client still uses the 2301 stream tags: `PWI2` at `0x143744AC5`
  (2301 `0x142E65053`) and `PWD2` at `0x1437425CA` (2301 `0x142E5D7B4`), with
  `PWD1` still present next to `PWD2`; no `PWI3`/`PWD3` exists in either.
- `Snapshot` (the progress payload) is **identical**: 24 fields at 2301
  `0x142E53E60` and 2801 `0x143738E88` (`location, inventory, book, arts, wands,
  bound_returns, graves, health, mana, bonus_health, bonus_mana, portal_origins,
  stand_portals, world_objects, heads, auction, kofi_reward_received,
  kofi_trophy_received, shop_received, grave_returned, tier_capes_received,
  home_time, home_seed, chest_commit`).
- `PlayerSave` is **identical**: 43 fields at 2301 `0x142EE5BF0` and 2801
  `0x142EDEA10`.
- `Book` is **identical**: 21 fields; 2301 `0x142E535E8` and 2801 `0x143738588`
  both start `seal, destination, author, pages`.
- Three nested save structs changed:

| struct | 2301 (VA, count) | 2801 (VA, count) | new fields |
|---|---|---|---|
| `Location` | `0x142E53D18`, 4 | `0x143738D38`, 5 | `hub` (after `pitch`) |
| `Dim` | `0x142DCAF50`, 27 | `0x142EDE438`, 29 | `card`, `parts` (between `custom` and `original_version`) |
| `Inventory` | `0x142EE62D0`, 22 | `0x14305C390`, 23 | `campfire_fish` (after `campfire_pork`) |

- Conclusion: the 2801 progress decode path (PWI2 gzip with a PWD2 delta
  option, and the `progress` reply pages `index/total/data`) is the same as
  2301's, but the JSON is not byte-identical: a 2801 save may carry
  `location.hub`, `dim.card`, `dim.parts` and `inventory.campfire_fish`. Whether
  these four fields are required by the 2801 deserializer (serde errors on a
  missing field unless `#[serde(default)]`) was **not verified** statically. A
  stored save last written by a 2301 client lacks them.
- Build number: a 2801 client sends `build: 2026122801`. It must be treated as a
  **>= 2026122301 ("tagged") client**, i.e. the existing lower-bound checks
  already classify it correctly:
  - `ProgressCodec.TaggedBuild = 2026122301` (`Features/ProgressCodec.cs:48`);
    `ServeFor` (`:64-74`) returns `Projection` for `build >= TaggedBuild`, so
    `HandleGetProgress` (`GameServer.World.cs:3939-3946`) serves
    `ProgressCodec.ProjectPages`. No constant change is needed; do **not** raise
    it to 2026122801 unless the live test shows the 2801 save differs.
  - `BookDimensions.ReferenceBuild = 2026122001`
    (`Features/BookDimensions.cs:100`): 2801 >= reference -> `shared_book`
    carries `reference`.
  - `RealmPropRules.Build2301 = 2026122301`, `UsesContentFingerprint(build) =>
    build is >= Build2301` (`Server/GameServer.RealmProps.cs:30-33`): 2801 uses
    the 2301 content-fingerprint rule.
  - The server tests already assert the forward-compatible rule for a newer
    build: `tests/ZnwPbServer.Tests/ArrivalsPureTests.cs:53-55` ("A newer build
    than 2301 is a 2301-style client too (>= ProgressCodec.TaggedBuild)").

## 6. `welcome` and `shared_book` acceptance rules

- `welcome` FIELDS are identical in both builds (section 3.4). The realm-kind
  set is identical: the `(ptr,len)` records at `0x142E55E90` (2301) and
  `0x14373BFD0` (2801) both read `home, hall, dimension`. The message
  `Server version or realm unavailable.` still exists once (2301 `0x1426F6BAB`;
  2801 `0x142EA75A4`). Keep the rule: always send `{"kind":"hall"}` in
  `welcome.player.realm`; the realm choice belongs in the client's `join`
  (`GameServer.Social.cs:129-137` already does this).
- `shared_book` metadata arity is 4 in both; FIELDS `seal, destination, author,
  pages` are identical (2301 `0x142E535E8`, 2801 `0x143738588`), so the two-field
  `book` + `reference` frame from build 2001 stays valid for 2801
  (`BookDimensions.ReferenceBuild = 2026122001`).

## 7. Web / HTTP

The `/api/...` route literals and host are present exactly once each in both
builds: `/api/latest`, `/api/startup/v1`, `/api/device/start`, `/api/device/poll`,
`/api/device/download`, `/api/game-login`, `/api/game-start`, `/api/game-crash`,
`/api/game-report`, host `https://pebbleworlds.com` (6 occurrences in both).
`PEBBLE_SERVER` (3), `PEBBLE_WEB_URL` (2), `PEBBLE_SERVER_NAME` (1) and
`127.0.0.1:28080` (1) are also identical. => `WebApi.cs` needs no change.

## 8. World / terrain version, home size, seed handling (GameServer.World.cs)

All build checks in `Server/GameServer.World.cs` are lower bounds; none compares
the build for equality, so a 2801 client takes the 2301 path everywhere:

| file:line | code | 2801 behaviour | change for 2801 |
|---|---|---|---|
| `GameServer.World.cs:120-121` | `public const int DefaultTerrain = 33; public const int LegacyTerrain = 8;` | unchanged | none |
| `GameServer.World.cs:130-134` | `WireTerrain`: `if (viewer?.Build is { } build && build < 2026122001) return Math.Min(terrain, DefaultTerrain);` | 2026122801 is not `< 2026122001` -> terrain is sent as stored/configured (33 for new worlds) | none; verify live that 2801 generates terrain 33 |
| `GameServer.World.cs:174-190` | `CreativeHomeSeed` / `CreativeHomeWireSeed` (`CreativeHomeFlatSeedMarker = 0xFFFF_0000_0000_0000UL`) | no build check | none |
| `GameServer.World.cs:830-875` | `HomeSeed` / `NewHomeSeed` | no build check | none |
| `GameServer.World.cs:266-267` | `AskClientToReconnect`: `state.Build < ProgressCodec.TaggedBuild` | false -> 2801 is eligible for the 2301+ reconnect-by-taken-frame flow | none |
| `GameServer.World.cs:399-400` | `SnapClient`: `build >= ProgressCodec.TaggedBuild` | true | none |
| `GameServer.World.cs:660` | `ApplySlotFrames`: `state.Build is null \|\| state.Build < ProgressCodec.TaggedBuild` -> `return false` | proceeds (2301 path) | none |
| `GameServer.World.cs:692` | `ServeStoredProgress`: `build >= ProgressCodec.TaggedBuild` -> `ProjectPages` | true -> projected | none |
| `GameServer.World.cs:1070` | `HandleTowerBook`: `state.Build >= ProgressCodec.TaggedBuild` | true | none |
| `GameServer.World.cs:1109` | `SendSharedBook`: `state.Build >= BookDimensions.ReferenceBuild` | true -> includes `reference` | none |
| `GameServer.World.cs:1335` | hub refresh in process: `peer.Build >= ProgressCodec.TaggedBuild` | true | none |
| `GameServer.World.cs:3939` | `HandleGetProgress`: `ProgressCodec.ServeFor(state.Build, _profile.Progress2301)` | `Projection` (`build >= TaggedBuild`) | verify live |
| `GameServer.Social.cs:611`, `GameServer.Features.cs:1571` | `if (_profile.HomeSize.Length > 0) joined["home_size"] = _profile.HomeSize;` | no build check; default `"streamed"` (`Config.cs:230`); `joined` FIELDS identical in 2801 | none; verify live |
| `Config.cs:231-234` | `public int? WorldVersion { get; set; }` (33 default, comment says 2001 writes 39) | no build check | none |

The 2801 `joined` field table is identical to 2301's
(`realm, seed, terrain, revision, editable, home_size` at `0x14373E868`), and
`home_size` is still a field there.

## 9. Server impact summary

Detailed `file:line` change list:
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\.opencode-findings\protocol-2801-server-changes.md`.
Summary:

1. **Must change - `leaderboard` reply**
   (`Server/GameServer.Features.cs:1379-1400`): 2801 `ServerMessage::Leaderboard`
   has 2 fields `rows, places` (2301: `rows`); add `places` to the reply (type
   not yet determined statically).
2. **Must change - `leaderboard` request**
   (`Server/GameServer.Features.cs:1383-1389`): 2801 `ClientMessage::leaderboard`
   sends no `standing` (2301 arm 77 wrote `standing {worth, worlds}` through
   `0x141567F40`), so the standing save branch never runs for 2801. Derive the
   standing from something else or accept that the 2801 client never reports it.
3. **Should change - logging of the 36 new client frames**
   (`Server/GameServer.Handle.cs:26-68` `New2001Messages`, `:591-607` default):
   a 2801 session takes the `state.Build >= Build2103` branch and logs
   `2103 <type> <json>` for every new 2801 frame. Add a 2801 decision table
   (notify/request) and never answer an unknown frame with a guessed shape.
4. **Verify live - progress projection**
   (`Features/ProgressCodec.cs:48,64-74,102-140`): 2801 >= `TaggedBuild` so it
   gets `Projection`; keep `TaggedBuild = 2026122301`. Test a 2801 client with a
   save written by 2301 (missing `location.hub`, `dim.card`, `dim.parts`,
   `inventory.campfire_fish`) and with its own 2801 save.
5. **Verify live - terrain/home_size**: 2801 is not clamped by `WireTerrain`
   and gets `home_size: "streamed"`; check the 2801 client accepts terrain 33
   and the joined frame.
6. **No change - tags we send**: none of the removed/changed ServerMessage
   variants (`check_cage`, `cage_release`, `op_given`) is sent by our server.
   None of the 34 new tags is required for the current server features.
7. **No change - lower-bound gates**: `TaggedBuild` (2301), `ReferenceBuild`
   (2001), `Build2301` (realm props), `WireTerrain` (2001),
   `HubSparringDummy.Build` (the dummy's own hello, not a gate).

## 10. Confidence and gaps

High confidence (direct binary measurement in both builds): the pool VAs and
sizes; the 190 -> 223 ServerMessage tag table and its name diff; the 164 -> 197
ClientMessage arm table, the 36/3 name diff and the 3 real field changes
(`drive_cart`, `leaderboard`, `op_give`); the `hello` field list and build
string VA; the `Snapshot` (24), `PlayerSave` (43), `Book` (21) field lists; the
`Location` (+`hub`), `Dim` (+`card`,`parts`), `Inventory` (+`campfire_fish`)
changes; the `PWI2`/`PWD2` tag strings; the welcome/shared_book field tables;
the web route literals.

Open / unverified:

- No 2801 client was run: the welcome/joined/terrain acceptance and the
  progress projection are static conclusions only.
- `ServerMessage::Leaderboard`'s new `places` field type and whether it is
  required, and whether the 2801 client tolerates a missing one, are
  unverified.
- `ServerMessage::OpGiven`'s new field name is not isolated (its metadata
  arity is 2 -> 3; the ClientMessage `op_give` gained a conditional `data`
  field, which is only an inference for the server reply).
- `ServerMessage::Teleported`'s field name could not be isolated from a
  single-record FIELDS array; arity is 1 in both and the pool still has
  `target`.
- Whether the 2801 deserializer requires the four new save fields (serde
  `missing field` vs `#[serde(default)]`) is unverified.
- ClientMessage arm field lists are serializer-LEA derived; 2301 helper-hidden
  fields were resolved where found (section 3.3). A field written through a
  helper reached only by a call path the CFG walk did not follow could still be
  missed in either build.
- `welcome.version` the 2801 client sends and accepts was not re-measured
  (the field is present with the same name; our server sends 4 and does not
  validate the client's value).

### Appendix A - ServerMessage tag table, 2801 (223 entries, table 0x14373b150)

Format: `2801 index name (2301 index)`; `new` = not in 2301, `-` = removed.

  0 protection_locks (0)
  1 protection_refused (1)
  2 protection_corrections (2)
  3 welcome (3)
  4 joined (4)
  5 realms (5)
  6 painting_shared (6)
  7 painting_rejected (7)
  8 recent_paintings (8)
  9 dimension_directory (9)
 10 book_opened (10)
 11 book_rejected (11)
 12 shared_book (12)
 13 bottle_sent (13)
 14 bottle_returned (14)
 15 shore_bottle (15)
 16 market_board (16)
 17 auction_board (17)
 18 auction_declined (18)
 19 player_head_loot (19)
 20 player_head_look (20)
 21 player_heads (21)
 22 player_head_placed (22)
 23 player_head_taken (23)
 24 placed_player_head (24)
 25 player_head_edit_rejected (25)
 26 home_portal_opened (26)
 27 home_portal_rejected (27)
 28 realm_fire (28)
 29 preview_clock (29)
 30 realm_peek (30)
 31 blocks (31)
 32 block_snapshot_page (32)
 33 block_snapshot_cells (33)
 34 build_choice (new)
 35 blocks_changed (34)
 36 fair_workers (35)
 37 deck_impact (36)
 38 build_carry (37)
 39 lab_carry (38)
 40 cage_release (40)
 41 balloon_flight (41)
 42 carry_actor (42)
 43 machine_power (43)
 44 machine_news (new)
 45 machine_turned (new)
 46 block_flush_update_page (44)
 47 blocks_rejected (45)
 48 blocks_refused (46)
 49 blocks_flushed (47)
 50 block_flush_rejected (48)
 51 signs (49)
 52 sign_changed (50)
 53 sign_rejected (51)
 54 sign_replacement (new)
 55 sign_board_changed (new)
 56 sign_board_rejected (new)
 57 chests (52)
 58 chests_changed (53)
 59 chest_opened (54)
 60 chest_refused (55)
 61 chest_prepared (56)
 62 chest_committed (57)
 63 chest_slots (58)
 64 stowed (new)
 65 furnaces (59)
 66 furnace_changed (60)
 67 furnace_edited (61)
 68 tank_said (new)
 69 tank_clock (new)
 70 pantry_stock (62)
 71 chest_edited (63)
 72 bed_claims (64)
 73 progress (65)
 74 inventory_corrected (66)
 75 progress_saved (67)
 76 painting_available (68)
 77 book_available (69)
 78 letter_available (70)
 79 traveler_created (71)
 80 work_ready (72)
 81 work_content (73)
 82 arms (new)
 83 draft_ready (new)
 84 draft_signed (new)
 85 work_unavailable (74)
 86 personal_saved (75)
 87 progress_rejected (76)
 88 test_realm_changing (77)
 89 test_realm_rejected (78)
 90 profile_reset (79)
 91 profile_reset_rejected (80)
 92 homes (81)
 93 home_rejected (82)
 94 visit (new)
 95 post (new)
 96 roster (83)
 97 friends (84)
 98 friends_page (85)
 99 leaderboard (86)
100 account_look (new)
101 achievements (new)
102 worlds_been (new)
103 press_refused (new)
104 dimension_about (87)
105 chat (88)
106 supporter_chat (89)
107 styled_chat (90)
108 name_styles (91)
109 join_leave (92)
110 supporter_direct_chat (93)
111 supporter_reward (94)
112 shop_grants (95)
113 player_card (96)
114 shop_state (97)
115 gold_bag (98)
116 gear_versions (99)
117 gear_claim (100)
118 recalled_item (101)
119 tier_cape (102)
120 wearing (103)
121 direct_chat (104)
122 mailbox (105)
123 death_notice (106)
124 friend_invite (107)
125 friend_added (108)
126 friend_removed (109)
127 prepare_teleport (110)
128 teleport_request (111)
129 teleported (112)
130 teleport_landing (113)
131 poses (114)
132 poses_moving (115)
133 emote (new)
134 outfits (116)
135 armor_preference (new)
136 armor_combat (new)
137 watched_poses (117)
138 voice (118)
139 blast_wave (119)
140 pong (120)
141 error (121)
142 update_required (122)
143 operator (123)
144 operator_changed (124)
145 moderated (125)
146 op_given (126)
147 op_wand_given (new)
148 op_dimension_ready (127)
149 op_samples_ready (128)
150 op_healed (129)
151 op_cleared (130)
152 op_done (131)
153 op_summoned (132)
154 op_where (133)
155 op_inv_ask (134)
156 op_inv_view (135)
157 op_inv_slot (136)
158 game_mode (137)
159 dimension_outline (138)
160 portal_stroke (139)
161 portal_opened (140)
162 portal_closed (141)
163 portal_lead (142)
164 mob_roles (143)
165 mob_snapshot (144)
166 mob_hit (145)
167 mob_notes (146)
168 player_hurt (147)
169 struck (new)
170 body (new)
171 bag_kept (new)
172 bag_later (new)
173 bag_whole (new)
174 combatants (148)
175 hit_refused (149)
176 player_lead (150)
177 player_slain (151)
178 shots (152)
179 mob_frame (153)
180 folk_buy (154)
181 mob_bottle (155)
182 odd_told (new)
183 dungeon (156)
184 passenger (new)
185 dungeon_prize (157)
186 dungeon_volley (158)
187 clock (159)
188 false_moon (new)
189 ground_items (160)
190 fishing_line (161)
191 fishing_bite (162)
192 ground_preview (163)
193 ground_news (164)
194 ground_dropped (165)
195 ground_taken (166)
196 hung_pictures (167)
197 hung_picture_changed (168)
198 canvas_changed (new)
199 hung_picture_rejected (169)
200 realm_props (170)
201 realm_prop_changed (171)
202 vehicles (172)
203 vehicle_news (173)
204 carts_coupled (174)
205 vehicle_placed (175)
206 vehicle_ride (176)
207 vehicle_moved (177)
208 vehicle_taken (178)
209 mirror_glow (179)
210 bound_returned (180)
211 block_damage (181)
212 block_motion (182)
213 block_motions_in_flight (183)
214 pebble_showered (184)
215 dimension_entries (185)
216 dimension_added (186)
217 grave_owned (187)
218 grave_broken (new)
219 grave_returns (188)
220 sleepers (189)
221 golem (new)
222 block_art (new)

Removed from 2301: 39 check_cage (2301 tag entry 0x142e554b8, string 0x142e54c3f len 10).

### Appendix B - ClientMessage arm table, 2801 (197 entries: arms 0..195 + default 196 at 0x14372fc1c)

Format: `arm disc name @ armVA fields`. `disc = arm + 3`; arms 0..195 are table indices 0..195, default index 0xc4 = 196 (disc 0..2 use the default). 2301 had 164 entries: arms 0..162 + default index 0xa3 = 163.

  0   3 hello @ 0x141ed99b2 [version, name, invite, reconnect, build]
  1   4 join @ 0x141ee2a09 [realm]
  2   5 operator_realm @ 0x141eda133 [key]
  3   6 list_realms @ 0x141ee2125 []
  4   7 <error:PublishPainting> @ 0x141ee2ab5
  5   8 get_paintings @ 0x141ee2611 []
  6   9 <error:OpenBook> @ 0x141ee2ac3
  7  10 get_shared_books @ 0x141ee09dc []
  8  11 <error:SendBottle> @ 0x141ee2aa7
  9  12 find_bottle @ 0x141edd7a6 []
 10  13 receive_bottle @ 0x141ed9d63 [seal]
 11  14 get_auction @ 0x141ee187e []
 12  15 get_market @ 0x141ee177d [gallery]
 13  16 auction_order @ 0x141ee1fc5 [order]
 14  17 auction_claimed @ 0x141ee1da0 [receipts]
 15  18 claim_player_head @ 0x141ee0d16 [request]
 16  19 use_player_head @ 0x141ede367 [request, seal]
 17  20 publish_head_look @ 0x141ee1b89 [look]
 18  21 set_look @ 0x141ee1aea [look, number]
 19  22 get_player_head_look @ 0x141ed9dde [owner]
 20  23 get_player_heads @ 0x141ee24d3 [realm, after]
 21  24 place_player_head @ 0x141ee2179 [realm, request, position, yaw, height, seal]
 22  25 take_player_head @ 0x141ed9e59 [realm, request, position]
 23  26 peek_realm @ 0x141edbcda [request, realm, after, cached]
 24  27 get_blocks @ 0x141ed9ad2 [realm, after]
 25  28 get_block_snapshot @ 0x141ee2458 [realm]
 26  29 build_request @ 0x141ee2572 [realm, request]
 27  30 orchard_floor @ 0x141eda9d2 [realm, at, samples]
 28  31 edit_blocks @ 0x141ede0e4 [realm, edits]
 29  32 block_flush_page @ 0x141eda514 [realm, request, edits, complete]
 30  33 get_signs @ 0x141edacf4 [realm, after]
 31  34 edit_sign @ 0x141ee22a8 [realm, position, expected, sign]
 32  35 replace_sign @ 0x141eda1ae [realm, request, commit]
 33  36 edit_sign_board @ 0x141ed9b71 [realm, position, expected, back, lines, size, bold]
 34  37 get_chests @ 0x141eda5fb [realm, after]
 35  38 open_chest @ 0x141ee2395 [realm, request, cells]
 36  39 chest_part @ 0x141edbdc1 [realm, request, store]
 37  40 close_chest @ 0x141edd5fe [realm, request, changed]
 38  41 open_live_chest @ 0x141ed9f1c [realm, request, cells]
 39  42 break_grave @ 0x141ee0d91 [realm, request, position, rest]
 40  43 pantry_stock @ 0x141edf9c6 [realm, request, cells]
 41  44 seed_chest @ 0x141ee1e1b [realm, request, store]
 42  45 seed_loot_chest @ 0x141edf859 [realm, request, store]
 43  46 spill_player_head @ 0x141edc145 [realm, position]
 44  47 stow_chests @ 0x141edab3f [realm, game, edit, groups, from, matching]
 45  48 sort_chest @ 0x141edb932 [realm, game, edit, cells]
 46  49 edit_chest @ 0x141edafaa [realm, game, edit, position, slot, expected, item]
 47  50 shut_live_chest @ 0x141ed9cc4 [realm, request]
 48  51 get_furnaces @ 0x141ee2991 [realm]
 49  52 couple_carts @ 0x141ee26dc [realm, request, ends, rope, release]
 50  53 fair_clay @ 0x141ee28aa [realm, at, item, revision]
 51  54 drive_cart @ 0x141ee1ede [realm, cart, push, yaw]
 52  55 cage_seen @ 0x141edc0a6 [realm, cages]
 53  56 cage_born @ 0x141edad93 [realm, birth, ok]
 54  57 balloon_intent @ 0x141edb34f [realm, status]
 55  58 call_lift @ 0x141ee27e7 [realm, at, gallery]
 56  59 edit_furnace @ 0x141eda271 [realm, game, edit, position, expected, record, gave, got, finish]
 57  60 turn_machine @ 0x141edb3ee [realm, request, cell, seen]
 58  61 tank @ 0x141edb821 [realm, game, edit, cell, ask]
 59  62 get_bed_claims @ 0x141ee1658 [realm]
 60  63 get_protection @ 0x141ede536 [realm]
 61  64 magic_lock @ 0x141edba9f [realm, target, kind, house]
 62  65 share_protection @ 0x141edc1e4 [realm, target, kind, change]
 63  66 set_bed_claim @ 0x141ede5b1 [site]
 64  67 put_work @ 0x141eda69a [local, index, total, data]
 65  68 fetch_work @ 0x141edcd77 [work]
 66  69 press_copy @ 0x141eda78c [realm, position, work, item, slot]
 67  70 draft_open @ 0x141ee1c04 [draft, work, book]
 68  71 draft_paint @ 0x141ee0a30 [draft, runs]
 69  72 draft_write @ 0x141edfa89 [draft, pages, page, at, cut, text]
 70  73 draft_keep @ 0x141edc351 [draft, hash]
 71  74 draft_sign @ 0x141ee1090 [draft, title, hash]
 72  75 open_work @ 0x141ee1a64 [work]
 73  76 create_traveler @ 0x141ee2665 []
 74  77 send_work @ 0x141edccf1 [work]
 75  78 publish_work @ 0x141eda94c [work]
 76  79 fetch_painting @ 0x141edaf24 [work]
 77  80 fetch_book @ 0x141ee0b84 [work]
 78  81 tower_book @ 0x141edd0af [seed]
 79  82 fetch_letter @ 0x141ee18d2 [work]
 80  83 get_progress @ 0x141ee2040 []
 81  84 save_progress @ 0x141eda446 [index, total, data]
 82  85 switch_test_realm @ 0x141ed9fdf [index, total, data]
 83  86 reset_profile @ 0x141edd135 [confirmation]
 84  87 reset_profile_scoped @ 0x141edd8a4 [confirmation, checkpoint]
 85  88 get_homes @ 0x141edfc22 []
 86  89 switch_home @ 0x141edde84 [world]
 87  90 make_home @ 0x141edfbc3 []
 88  91 visit @ 0x141ede6fd [ask]
 89  92 post @ 0x141ee0e78 [ask]
 90  93 chat @ 0x141eda0ad [text]
 91  94 direct_chat @ 0x141edaa95 [player, text]
 92  95 mailbox @ 0x141eddaea [view]
 93  96 channel_chat @ 0x141edb57f [text, global, look, friends]
 94  97 died @ 0x141edff29 [cause]
 95  98 respawned @ 0x141ee0035 []
 96  99 roster @ 0x141edd747 []
 97 100 leaderboard @ 0x141ee0608 []
 98 101 about_dimension @ 0x141edfe7f [key, traits]
 99 102 milestone @ 0x141edc2cb [stage]
100 103 greeted @ 0x141edc481 []
101 104 get_worlds_been @ 0x141edffaf [from]
102 105 milestone_detail @ 0x141ee0ada [stage, detail]
103 106 client_info @ 0x141eda8a2 [install, platform]
104 107 vitals @ 0x141edae56 [dead, night, placed]
105 108 body @ 0x141edc3fb [report]
106 109 bag_open @ 0x141edc880 [digest]
107 110 bag_change @ 0x141edb215 [seq, rev, owes, index, total, data]
108 111 bag_save @ 0x141edb715 [seq]
109 112 leaving @ 0x141ee128e [why]
110 113 friend_invite @ 0x141ee139a [player]
111 114 friend_accept @ 0x141edc020 [player]
112 115 friend_decline @ 0x141ee1528 [player]
113 116 friend_remove @ 0x141ee17f8 [player]
114 117 teleport_ready @ 0x141ee209f [player]
115 118 teleport_request @ 0x141edeb84 [player]
116 119 teleport_accept @ 0x141ee1d1a [player]
117 120 teleport_arrived @ 0x141edb68f [ticket]
118 121 pose @ 0x141ee16d3 [position, yaw]
119 122 pose_motion @ 0x141eded95 [position, yaw, motion]
120 123 emote @ 0x141edbbaa [seq, emote]
121 124 outfit @ 0x141edeafe [outfit]
122 125 armor_preference @ 0x141edb18f [hidden]
123 126 view_player @ 0x141ee1958 [target]
124 127 watch_realms @ 0x141ee19de [realms]
125 128 voice_listen @ 0x141edbe84 [enabled]
126 129 voice @ 0x141ee115e [environment, packet]
127 130 blast @ 0x141edfdd5 [position, radius]
128 131 wearing_gear @ 0x141edfc81 [cape, token]
129 132 wearing @ 0x141edac6e [cape]
130 133 ping @ 0x141edb109 [nonce]
131 134 set_operator @ 0x141edd94e [player, op]
132 135 op_teleport @ 0x141eddb70 [player]
133 136 set_game_mode @ 0x141edc5ae [mode]
134 137 op_teleport_player @ 0x141edb4d5 [player, to]
135 138 op_give @ 0x141ee1420 [player, item, count, data]
136 139 op_wand @ 0x141edba19 [words]
137 140 op_new_dimension @ 0x141edef0d [set]
138 141 op_samples @ 0x141edca7e [request, stacks]
139 142 op_heal @ 0x141ee1208 [player]
140 143 op_clear @ 0x141ee100a [player]
141 144 op_where @ 0x141ee0c0a [player]
142 145 op_summon @ 0x141edc634 [kind, count, at]
143 146 op_inv @ 0x141edb79b [player]
144 147 op_inv_set @ 0x141edcdfd [player, slot, before, after]
145 148 op_inv_show @ 0x141ee15ae [operator, slots]
146 149 creative_stack @ 0x141edd2b3 [item, count]
147 150 moderate @ 0x141edc4e0 [player, action, seconds]
148 151 spy @ 0x141edf16d [player]
149 152 portal_stroke @ 0x141eddfd8 [stroke]
150 153 portal_opened @ 0x141ede783 [portal, fresh]
151 154 portal_closed @ 0x141edf1f3 [id]
152 155 portal_lead @ 0x141edf03d [id, lead]
153 156 mob_snapshot @ 0x141eddf0a [full, mobs, gone]
154 157 mob_hit @ 0x141ee0318 [hit]
155 158 mob_notes @ 0x141edd7fa [player, notes]
156 159 player_hit @ 0x141ee01e8 [target, hit]
157 160 player_lead @ 0x141edc9d4 [target, following]
158 161 shots @ 0x141ee0c90 [shots]
159 162 portal_shot @ 0x141ee0875 [realm, maker, portal, reverse, entity, hostile, shot]
160 163 mob_frame @ 0x141edc7fa [frame]
161 164 folk_buy @ 0x141ee0efe [buy]
162 165 mob_bottle @ 0x141ee1314 [bottle]
163 166 mobs_seen @ 0x141edbc54 []
164 167 odd_deal @ 0x141eddbf6 [realm, actor, deal]
165 168 clock @ 0x141edd6c1 [clock]
166 169 realm_fire @ 0x141edc906 [realm, cell, effect]
167 170 set_clock @ 0x141ee0f84 [clock]
168 171 get_ground_items @ 0x141edf91c [realm, after]
169 172 drop_ground_item @ 0x141edd35d [realm, item]
170 173 fish_cast @ 0x141edbf0a [realm, at, habitat, bait, request]
171 174 fish_hook @ 0x141ee0292 [ticket]
172 175 fish_reel @ 0x141edee63 [ticket, trace]
173 176 break_loot @ 0x141edddb6 [realm, cell, state]
174 177 living_mobs @ 0x141ee0094 [realm, lives]
175 178 mob_fell @ 0x141ee0667 [realm, mob, burnt, killer]
176 179 mine_ground_item @ 0x141edc702 [realm, item, cell, state]
177 180 harvest_ground_item @ 0x141edcbd2 [realm, item, cell, state, hand]
178 181 throw_ground_item @ 0x141edcb28 [realm, item]
179 182 settle_ground_item @ 0x141edcfe1 [realm, id]
180 183 portal_ground_item @ 0x141edd4d5 [realm, id, maker, portal, reverse]
181 184 throw_ground_coins @ 0x141edf7af [realm, coins]
182 185 take_ground_items @ 0x141edec0a [realm, claims, seen]
183 186 take_ground_item @ 0x141edf699 [realm, request, id, lost]
184 187 release_ground_items @ 0x141ee055e [realm, ids]
185 188 get_hung_pictures @ 0x141ee04b4 [realm, after]
186 189 take_built_picture @ 0x141edceef [realm, position, item, projectile]
187 190 edit_hung_picture @ 0x141ee077d [realm, position, expected, hung]
188 191 break_canvas @ 0x141ede275 [realm, position, expected, tile]
189 192 get_realm_props @ 0x141ede406 [realm, after]
190 193 edit_realm_prop @ 0x141ee039e [realm, position, expected, prop, clear]
191 194 take_shelf_item @ 0x141edfd2b [realm, take]
192 195 edit_built_prop @ 0x141edf279 [realm, position, built, prop]
193 196 break_realm_prop @ 0x141edef93 [realm, broken]
194 197 get_vehicles @ 0x141ee013e [realm, after]
195 198 hitch_creature @ 0x141edf477 [realm, id, post]
196 - <default> @ 0x141edecec

### Appendix C - raw ClientMessage pool diff (0x142E52520 3092 -> 0x143737250 3598)

```text
delete old[400:407] 'request' -> new[400:400] ''
   old ctx: 'auction_claimedreceiptsclaim_player_head'|request|'use_player_headpublish_head_lookget_play'
   new ctx: 'auction_claimedreceiptsclaim_player_head'||'use_player_headpublish_head_lookset_look'
insert old[439:439] '' -> new[432:446] 'set_looknumber'
   old ctx: 'drequestuse_player_headpublish_head_look'||'get_player_head_lookownerget_player_head'
   new ctx: 'yer_headuse_player_headpublish_head_look'|set_looknumber|'get_player_head_lookownerget_player_head'
insert old[568:568] '' -> new[575:610] 'build_requestorchard_flooratsamples'
   old ctx: '_realmcachedget_blocksget_block_snapshot'||'edit_blockseditsblock_flush_pagecomplete'
   new ctx: '_realmcachedget_blocksget_block_snapshot'|build_requestorchard_flooratsamples|'edit_blockseditsblock_flush_pagecomplete'
insert old[638:638] '' -> new[680:726] 'replace_signcommitedit_sign_boardbacklinesbold'
   old ctx: 'gecompleteget_signsedit_signexpectedsign'||'get_chestsopen_chestcellschest_partstore'
   new ctx: 'gecompleteget_signsedit_signexpectedsign'|replace_signcommitedit_sign_boardbacklinesbold|'get_chestsopen_chestcellschest_partstore'
insert old[711:711] '' -> new[799:814] 'break_graverest'
   old ctx: 'rtstoreclose_chestchangedopen_live_chest'||'pantry_stockseed_chestedit_chestgameedit'
   new ctx: 'rtstoreclose_chestchangedopen_live_chest'|break_graverest|'pantry_stockseed_chestseed_loot_chestspi'
insert old[733:733] '' -> new[836:915] 'seed_loot_chestspill_player_headstow_chestsgameeditgroupsfrommatchingsort_chest'
   old ctx: 'gedopen_live_chestpantry_stockseed_chest'||'edit_chestgameeditslotshut_live_chestget'
   new ctx: 'estbreak_graverestpantry_stockseed_chest'|seed_loot_chestspill_player_headstow_chestsgameeditgroupsfrommatchingsort_chest|'edit_chestslotshut_live_chestget_furnace'
delete old[742:750] 'tgameedi' -> new[924:924] ''
delete old[818:820] 'at' -> new[992:992] ''
insert old[851:851] '' -> new[1023:1024] 's'
replace old[852:853] 'x' -> new[1025:1042] 'encagescage_bornb'
replace old[856:864] 'fferside' -> new[1047:1048] 'k'
insert old[884:884] '' -> new[1068:1070] 'ca'
replace old[885:887] 'ay' -> new[1071:1072] 'l'
delete old[888:899] 'trackstatec' -> new[1073:1073] ''
delete old[900:908] 'earlay_f' -> new[1074:1074] ''
delete old[909:918] 'eldrunsha' -> new[1075:1075] ''
insert old[951:951] '' -> new[1108:1131] 'turn_machinecelltankask'
delete old[995:999] 'kind' -> new[1175:1175] ''
insert old[1080:1080] '' -> new[1256:1358] 'press_copydraft_opendraftbookwhdraft_paintrunsdraft_writepagespagecuttextdraft_keephashdraft_signtitle'
insert old[1292:1292] '' -> new[1570:1575] 'world'
insert old[1301:1301] '' -> new[1584:1593] 'visitpost'
delete old[1304:1308] 'ttex' -> new[1596:1596] ''
insert old[1432:1432] '' -> new[1720:1742] 'greetedget_worlds_been'
insert old[1501:1501] '' -> new[1811:1863] 'bodyreportbag_opendigestbag_changeseqrevowesbag_save'
insert old[1625:1625] '' -> new[1987:1993] 'ticket'
insert old[1646:1646] '' -> new[2014:2019] 'emote'
insert old[1652:1652] '' -> new[2025:2047] 'armor_preferencehidden'
insert old[1844:1844] '' -> new[2239:2251] 'op_wandwords'
delete old[2097:2100] 'hit' -> new[2504:2504] ''
insert old[2230:2230] '' -> new[2634:2661] 'mobs_seentodd_dealactordeal'
insert old[2345:2345] '' -> new[2776:2781] 'state'
insert old[2400:2400] '' -> new[2836:2859] 'harvest_ground_itemhand'
delete old[2494:2498] 'seen' -> new[2953:2953] ''
insert old[2607:2607] '' -> new[3062:3078] 'break_canvastile'
insert old[2641:2641] '' -> new[3112:3117] 'clear'
delete old[2729:2733] 'ostp' -> new[3205:3205] ''
insert old[2800:2800] '' -> new[3272:3284] 'passengersay'
insert old[2975:2975] '' -> new[3459:3464] 'golem'
replace old[3076:3077] 'R' -> new[3565:3567] 'Br'
insert old[3078:3078] '' -> new[3568:3580] 'akspilledemp'
insert old[3079:3079] '' -> new[3581:3584] 'yyo'
replace old[3081:3083] 'nO' -> new[3586:3593] 'sbusyre'
replace old[3084:3085] 'f' -> new[3594:3596] 'us'
replace old[3086:3092] 'ritems' -> new[3597:3598] 'd'
```

(The trailing `d` segments are the change of the tail `...GraveReturnOfferitems` to
`...GraveBreakspilledemptyyoursbusyrefused` at the end of the pool.)
