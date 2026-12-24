# Network features: unused ServerMessage tags, chat channels, gamemode & server switching

Research-only. Client build 2301 (Pebble-2301), server znw 161afc5. "Network code only" = message deserializers/serializers and direct handlers.

## 1. ServerMessage tags our servers never send (or only stub)

Cross-check: znw src/ and _re/server.py grepped for each of the 190 tag names as the JSON string "tag". 91 tags appear in neither (or only as test stubs). The tags our servers DO send (99 in _re/server.py) are excluded. Rank below is by usefulness to a 2-player private server.

### High value (implement next)
- supporter_chat / supporter_direct_chat (unused cousins of styled_chat): supporter-packets.md: supporter_chat = {from, text} (2 elements, "a malformed frame is fatal"), supporter_direct_chat = {from, to, text, to_supporter} (4). Useful for a supporter-only channel; name_styles already colours names gold.
- join_leave (92) - presence notice. Our server uses error/styled notices. Medium.
- teleport_landing, prepare_teleport - teleport visuals. Medium.
- home_rejected, home_portal_rejected - error UX. Medium.
- personal_saved, inventory_corrected, progress_rejected - save UX. Medium.
- blocks/blocks_rejected/blocks_refused/blocks_flushed/block_flush_* - block edit error UX. Medium.
- chest_refused, chest_slots, furnace_changed, furnace_edited, sign_rejected - container/sign error UX. Medium.
- player_head_loot - player heads. Low-medium.
- tier_cape/shop_grants/player_card/gold_bag/gear_versions/gear_claim/recalled_item - supporter/shop extras. Medium.
- painting_available, book_opened/book_rejected/book_available, market_board - content. Low-medium.
- voice - voice chat. Low (not implemented).
- sleepers, grave_returns, carts_coupled, portal_closed, portal_stroke, dimension_outline, ground_preview, fishing_line/fishing_bite, mob_bottle, folk_buy, combatants, hit_refused, mob_notes, mob_snapshot, blast_wave, update_required, moderated, op_given, op_* (many), operator_changed - low.

### JSON shapes
For unused tags, field lists are in the protocol enum metadata; many documented in docs/builds/2301/protocol.md and supporter-packets.md. Where a tag is a one-element struct (PlayerCard with 6 elements etc.) the shape is known from supporter-packets.md. For the rest, exact field names require a Binary Ninja pass over the deserializer; not decompiled for all 91. Marked unverified where not pinned.

## 2. Chat channels via packets

### ClientMessage serializers (client -> server)
- channel_chat: sends text (string), global (bool), and a packed look; friends-only also sets friends:true (PROTOCOL.md ~line 500). Verified with a 2026121207 official client.
- chat (untagged): sends text only. Whether the client sends chat vs channel_chat depends on a session latch (client+0xB982 on 1602; client+0xC969 on 2103 per port-chat.md "chat-channels"). PROTOCOL.md ~507-510. An untagged packet never includes the selected channel.
- direct_chat: ClientMessage arm; fields not decompiled here - assumed {to, text}. unverified.

Trigger for channel_chat vs chat: the latch. The clientside chat-channels mod forces the channel-aware send branch so Global/World/Friends selections arrive as channel_chat with flags; in 1602 it NOPs the branch at 0x140047CFD (je 0x140047FD5). PROTOCOL.md ~525-527. What sets the latch in an unmodded client is "not yet established" (PROTOCOL.md ~508-510): in one modified proxy capture a 1207 client sent channel_chat before the first incoming styled_chat.

### ServerMessage deserializers (server -> client)
- styled_chat: {from: {id, name, realm}, text, global (bool), style, look?}. style values: plain/pebble/gold (and gradient via encode_styled_chat_style which packs a name sentinel). Renders a chat line with sender name, portrait (from look), global vs realm from global. PROTOCOL.md ~726-733.
- channel_chat: there is NO channel_chat ServerMessage (the 190-tag table has chat, supporter_chat, styled_chat only). The server relays as styled_chat. This is the key finding: channels are client-side selection, server relays as styled_chat with global/friends flags.
- supporter_chat: {from, text} (2 elements). supporter-packets.md.
- supporter_direct_chat: {from, to, text, to_supporter} (4). supporter-packets.md.
- direct_chat (ServerMessage): direct message to a player. Fields not fully pinned; likely {from, to, text}. unverified.
- chat (ServerMessage 88): plain chat line. Fields likely {from, text}. unverified.

### Channel names in the multiplayer module
The client's channel switcher UI strings (Local/Global/World/Friends/Trade/Help/party/channel/tab) are rendering strings, not network code; the network code only carries global and friends booleans. So per-channel tabs/colours/prefixes are NOT driven by packets beyond those two booleans plus style. The client can show a global vs realm distinction from global, and friends-only from friends; "Trade/Help/party" channels are not selectable via packets - the client has no packet field for a channel name. Unverified whether a style string can name a channel; styles are colour styles (plain/pebble/gold/gradient), not channel names.

### Slash commands
docs/builds/2301/slash-prefix.md documents the chat-submit chain (HOOK at 0x140078EED etc.) and how /global, /world, /friends text is parsed client-side and re-sent. PROTOCOL.md ~500-522: explicit /global, /world, /friends are routed to respective channels if forwarded as chat; .global/.world/.friends handled server-side. Slash text reaches the server as untagged chat with the slash text intact (client does not strip); server parses the leading /global etc. znw GameServer.Handle.cs HandleUntaggedChat around line 695 turns slash commands into channel_chat relays.

### Spec for a server wanting channels (local/global/trade/help/staff)
Frames:
- Player speaks in channel X: client sends channel_chat {text, global: (X==global), friends: (X==friends), look} (only global/friends expressible). For trade/help/staff, the client cannot select them; server must define its own command (/trade, /help, /staff) parsed in HandleUntaggedChat and relayed as styled_chat with a distinguishing style or synthetic sender name (e.g. style:"pebble" for staff).
- Server relay: for each recipient, send styled_chat {from, text, global, style, look}. Use global:true for global/trade/help/staff broadcasts, global:false for realm-local. Friends-only additionally sets friends:true (our code does) - but note styled_chat has no documented friends field in client deserializer? Our relay sets packet["friends"]=True on styled_chat; unverified whether client reads it.
- Switching: client has no packet to switch channels; switching is client-side UI/latch. Server cannot push a channel switch. Staff channel is server-pushed only.
- Who receives what: global/trade/help/staff -> all connected (or permission-gated for staff); local/world -> same realm; friends -> accepted friends + sender.

## 3. Gamemode and server switching

### game_mode
- ServerMessage game_mode = {"type":"game_mode","mode":<string>} (GameServer.Social.cs:1072: Send(state, Json.Obj(("type","game_mode"),("mode", view ?? mode)))). Modes: survival/creative/spectator (client sends set_game_mode with mode 0/1/2 or string; GameServer.Handle.cs:422).
- Client application: deserializer stores mode; MODE_APPLY at 2103 0x14038DE80 (slash-prefix.md). Where stored: client field not pinned in my notes; the mode field is read by game logic (restrictions). "unverified" exact storage offset in 2301. When reset: realm join does NOT send game_mode (PROTOCOL.md ~761: "The server does not send game_mode on realm join, so joining never enforces a mode on the client"). Mode persists in player save (player["mode"] in znw) and is applied via... actually server sends game_mode only on set_game_mode. So on re-login, mode is NOT pushed; client uses saved progress? The client's welcome.player has no mode field (znw welcome builder shows no mode). So mode on re-login comes from... unverified; probably client default survival until server sends. Hmm. PROTOCOL.md ~759-761.
- welcome.player.mode: NOT sent by znw (welcome builder has no mode). So "welcome.player.mode" does not exist in our protocol. The client deserializer may accept it but official never sends it. Unverified whether client reads mode from welcome.player; official captures show welcome.player = {id,name,realm} only.

### BungeeCord-style proxy / server switching
- No ServerMessage makes the client re-handshake or reconnect to another address. There is no "redirect to host:port" frame. Movement between backends is done by closing the TCP connection without an error frame: client reconnects with the same reconnect token and hello.reconnect; server sends welcome with welcome.player.realm = remembered realm (or Hall). PROTOCOL.md ~133-142, rejoin-remember-realm.md.
- hello has reconnect field (64-hex token) for resume; welcome returns reconnect. Retry: pre-login ping retry ~5s (PROTOCOL.md ~1648); connection close triggers client auto-reconnect (no documented timing, but reconnects in a loop per rejoin doc).
- With vs without preceding error frame: if server sends error then closes, client shows the error message? If closes without error, client silently reconnects. For a proxy switching backends, close without error (like profile_reset) so client reconnects to the (possibly different) address. But the client connects to a fixed address from config; a proxy in front can route. Re-handshake not supported natively.
- Accept a second welcome: the client handles re-welcome on reconnect (rejoin flow). Not mid-session.
- Mode reset on realm join/respawn/re-login: mode is not pushed on join; set_game_mode is the only push. Respawn/death: unverified whether mode resets. Mark unverified.

### Realm selection right after sign-in
- welcome.player.realm is always Hall (235/235 captures). Client chooses realm in the join it sends. Server remembers last realm (last_realm) and after first join moves player there (unless join already named it). PROTOCOL.md ~133-136, rejoin-remember-realm.md. So the client's first join after welcome is join with the Hall realm (from welcome) OR the menu's choice; server then redirects via joined to remembered realm.

## Implementation specs

### Spec A - unused tags
Prioritise supporter_chat/supporter_direct_chat (supporter channel) and join_leave/teleport_landing/home_rejected for polish. Each requires decompiling the deserializer to confirm field order; use python _re/ghidra.py decompile <handler> or BN. No server changes in this research.

### Spec B - channels server
1. Parse incoming channel_chat {text, global, friends?, look} and untagged chat {text}.
2. Slash handling in HandleUntaggedChat: /global, /world, /friends (and /trade, /help, /staff if desired) -> set flags accordingly and relay as styled_chat.
3. Relay rules:
   - global/trade/help/staff: styled_chat {from, text, global:true, style, look} to all connected (permission-gated for staff).
   - local/world: global:false, recipients in same realm.
   - friends: friends:true, recipients = accepted friends + sender.
4. Client cannot switch channels via packets; provide text commands only. Trade/help/staff need a distinguishing style or synthetic sender.
5. look must be included or client falls back to globe.

### Spec C - gamemode & proxy switching
1. Push mode changes with game_mode {mode} only.
2. Never send mode in welcome.
3. To move a client between backends, close the TCP connection without an error frame; client reconnects with hello.reconnect token; server responds welcome with remembered realm. Do not send error before close if you want silent reconnect.
4. Realm after sign-in: client sends join with welcome's Hall realm; server may redirect to remembered realm via joined.
5. Retry timing: pre-login ping ~5s; post-close reconnect is client-driven (no server control). Mode on re-login is not pushed; persist in player save.

## Unverified
- Exact storage offset of mode in 2301 client (MODE_APPLY 0x14038DE80) and whether mode resets on respawn/death/realm-join.
- Whether styled_chat client reads friends field (we set it; unverified).
- Client serializer fields for direct_chat (assumed {to,text}).
- Field order for the 91 unused tags (not decompiled).
- Whether client can show per-channel tabs from packets (conclusion: no, only global/friends booleans + style).
- Retry timing after a mid-session close (not documented).
