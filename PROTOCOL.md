# Pebble wire protocol — notes

Derived statically from `Pebble.exe`. Status: **transport and framing confirmed;
handshake field layout not yet captured** (needs a trusted TLS listener).

## Transport

- TCP. TLS is used when the server address carries a `tls://` scheme; TLS stack is
  `native-tls` → Windows SChannel (`schannel` crate, `tls_stream.rs`).
- Built-in default: name `Pebble Official`, address `tls://pebbleworlds.com:28443`,
  website `https://pebbleworlds.com`.
- Built-in fallback when config is missing/unparsable: `127.0.0.1:28080`.
- `assets/shared-server.json` ships the same record:
  `{"name","address","website","build"}`.
- Resolver at `0x140ad9b70` reads `shared-server.json` from the config dir, then
  applies env overrides: `PEBBLE_SERVER` (address), `PEBBLE_SERVER_NAME`,
  `PEBBLE_WEB_URL`. So a private server needs no binary patch.

The client dials the configured server at startup. Pointed at a plain-TCP listener it
connected and closed without sending (TLS expected); pointed at a TLS listener with
the default scheme it should send its handshake first.

## Framing

`0x140a50b50` (encode) / `0x140aa3750` (decode error path):

- 4-byte **big-endian** length prefix, then that many bytes of UTF-8 JSON
- frame cap `0x4000` = 16384 bytes → error `frame is too large`
- errors `invalid protocol message`, `cannot encode protocol message`
- JSON is a serde **internally tagged enum**, tag field `type`

## Handshake — confirmed by capture

Captured end-to-end through `_re/proxy.py` (see `_re/captures/handshake.log`).
The client speaks **plain TCP** whenever the configured address has no `tls://`
scheme — no certificate is needed to impersonate a server locally.

Client, first frame:
```json
{"type":"hello","version":4,"name":"Blubbll","invite":"pb_<64 hex>","reconnect":null,"build":2026121204}
```
`invite` is the website-issued credential; `reconnect` is a 64-hex session token
returned by `welcome` and reused on resume.

Server, reply:
```json
{"type":"welcome","version":4,
 "player":{"id":"<32 hex>","name":"Blubbll","realm":{"kind":"hall"}},
 "reconnect":"<64 hex>","home_seed":10090746429497901987,
 "home_terrain":8,"mirror":false}
```
then `friends`, `roster`, `poses`; the client answers with `list_realms`,
`get_progress`, `get_paintings`, `client_info`, `join`:
```json
{"type":"join","realm":{"kind":"home","owner":"<player id>"}}
```
and the server sends `joined`:
```json
{"type":"joined","realm":{"kind":"home","owner":"<id>"},"seed":<u64>,"terrain":8,"revision":57,"editable":true}
```
after which blocks stream as gzip pages: `get_block_snapshot` →
`block_snapshot_cells` (`cells` is base64 gzip), and `progress` pages use the
same `index`/`total`/`data` shape.

A server that accepts any `hello` and answers the frames above is enough to reach
the world; no web-API token is validated on the socket.

## MITM proxy

`_re/proxy.py` listens on `127.0.0.1:28443`, opens TLS to
`pebbleworlds.com:28443`, and logs every length-prefixed JSON frame both ways.

```
python _re/proxy.py
$env:PEBBLE_SERVER = "127.0.0.1:28443"
Pebble.exe
```

`_re/fake.py` is the same framing without an upstream, for replaying canned
replies. `_re/plain.py` just dumps the first bytes of a connection.


## Message catalog

Recovered verbatim from the serde tag table at `0x14212c098` (client) and the
following block (server). `type` + first variants:

Client:
```
hello version invite reconnect build join list_realms publish_painting painting
get_paintings open_book book title pages get_shared_books send_bottle letter
find_bottle receive_bottle seal get_auction auction_order order auction_claimed
receipts claim_player_head use_player_head publish_head_look get_player_head_look
owner get_player_heads after place_player_head take_player_head peek_realm cached
get_blocks get_block_snapshot edit_blocks edits block_flush_page complete get_signs
edit_sign expected sign get_chests open_chest cells chest_part store close_chest
changed open_live_chest seed_chest edit_chest game edit slot item shut_live_chest
get_furnaces edit_furnace record gave got finish get_bed_claims set_bed_claim site
get_progress save_progress index total data switch_test_realm reset_profile
confirmation chat text direct_chat player channel_chat global friends died cause
respawned roster leaderboard about_dimension key traits milestone stage
milestone_detail detail client_info install platform vitals dead night placed
leaving why friend_invite friend_accept friend_remove teleport_request
teleport_accept pose pose_motion motion outfit watch_realms realms voice_listen
enabled voice environment packet blast radius wearing cape ping nonce set_operator
op op_teleport set_game_mode mode moderate action seconds spy portal_stroke stroke
portal_opened portal fresh portal_closed portal_lead lead mob_snapshot full mobs
gone mob_hit hit mob_notes notes player_hit target shots mob_frame frame folk_buy
buy mob_bottle bottle clock set_clock get_ground_items drop_ground_item break_loot
cell state living_mobs live mob_fell mob pburnt killer mine_ground_item
throw_ground_item settle_ground_item take_ground_item lost release_ground_items ids
get_hung_pictures edit_hung_picture hung get_realm_props edit_realm_prop prop clear
get_vehicles place_vehicle vehicle ride_vehicle on move_vehicle take_vehicle dungeon
msg shop_ask act bound_return block_damage at amount block_motion pebble_shower
lookup_dimensions names
```

Server:
```
welcome joined painting_shared painting_rejected recent_paintings
dimension_directory book_opened book_rejected shared_book bottle_sent
bottle_returned shore_bottle auction_board auction_declined player_head_loot
player_head_look player_heads player_head_placed player_head_taken
placed_player_head player_head_edit_rejected home_portal_opened
home_portal_rejected preview_clock realm_peek blocks block_snapshot_page
block_snapshot_cells blocks_changed block_flush_update_page blocks_rejected
blocks_flushed block_flush_rejected signs sign_changed sign_rejected chests
chests_changed chest_opened chest_refused chest_prepared chest_committed
chest_slots furnaces furnace_changed furnace_edited chest_edited bed_claims
progress progress_saved progress_rejected test_realm_changing
test_realm_rejected profile_reset profile_reset_rejected friends_page
dimension_about supporter chat_styled chat_name_styles join_leave supporter
supporter_direct_chat supporter_reward shop_grants shop_state tier_cape
death_notice friend_added friend_removed teleported poses poses_moving outfits
watched_poses blast_wave pong error update_required operator operator_changed
moderated game_mode mob_roles player_hurt player_slain dungeon_prize ground_items
ground_news ground_dropped ground_taken hung_pictures hung_picture_changed
hung_picture_rejected realm_props realm_prop_changed vehicles vehicle_news
vehicle_placed vehicle_ride vehicle_moved vehicle_taken bound_returned
pebble_showered dimension_entries dimension_added grave_owned grave_returns
```

## Open questions

- whether `invite` can be self-issued (a random `pb_` value) or must come from
  `/api/game-login`
- `update_required` handling and the build gate
- voice payloads (`voice`, `voice_listen`) and their codec
- TLS hostname verification behaviour against a user-installed root
