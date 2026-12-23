# Live 2103 client session on the locked desktop: game mode, signed books, portal stand (2026-12-23)

Real client build 2103, full mod roster, driven without a mouse or keyboard focus.
Accounts `znwprobe1` / `gamemode1` / `znwwire1` (throwaways) on the dev server and on an
isolated copy of the new server build (ports 28644/28681/28686, database `znwprobe`).
The user's game (pid 1184, `test`) was never touched and stayed online all day.

## 1. Running the game while the screen is locked

- `bglogin join --park` signs in through the password form with posted window messages.
- **F2 is the game's own screenshot key**: `saves\screenshots\pebble-*.png` gives full
  visual feedback where PrintWindow returns black.
- Keys work as posted messages (T chat, E inventory, 1-9 hotbar, Q drop, R view, Esc).
- **Posted mouse buttons never reach the world** (no place, no break, no pencil), and
  posted mouse moves do not turn the camera. The `.look at <x> <y> <z>` native command
  aims; blocks are placed/broken by binding keys instead (section 4).
- **Frame rate**: with the physical display off (`Screen` reports 640x480,
  `GetForegroundWindow()==0`) the client renders about one frame per 4 seconds. A press
  and release inside one frame is not a click: hold UI buttons >= 9 s after hovering
  >= 4 s, type with 30 ms+ between keys, hold movement keys for seconds. With a remote
  display active the same client runs at full speed.
- The sign-in drive is flaky at low frame rate; verify `hello` on the server log right
  after launch (one launch typed into the sign-in form and created an account `gamemode1`).

## 2. Game mode (verified in the client)

| typed | client sends | server answers | client |
|---|---|---|---|
| `/gamemode 1` | `channel_chat ".gamemode 1"` | `game_mode creative` | "Game mode set to Creative.", walk + double-Space flight, hotbar, chat works |
| `.gamemode creative`, `/gm creative` | same frame | `game_mode creative` | same |
| `/gamemode 0`, `/gamemode survival` | `.gamemode 0` | `game_mode survival` | survival |
| `/gm 2` | `.gamemode 2` | `game_mode spectator` | "Game mode set to Spectator. The others can't see you." |

`.gamemode creative` and `/gamemode 1` are the same command on both servers
(`GameServer.Social.cs:2068-2073`, `_re/server.py:5044-5046`); eight switches in a row,
no crash. The earlier "creative crashes" reports were the chat-notice `r13` reconnect bug.

**Spectator trap**: from the moment the client enters spectator, typed lines are not sent
(`channel_chat` never leaves; T still opens the box, the local echo `<Players> ...` still
appears). `/c` and `/s` (slash-prefix local commands) bring the HUD back but the next
typed line is still not sent, and dying + respawning does not clear it. Only a client
restart restores chat. `MOD_COMMANDS.md` and `docs/builds/2103/gamemode-spectator-chat.md`
hold the addresses found so far (`spectator-chat-gate.md`); no fix was shipped.

## 3. Signed books

- Creative inventory (E in creative): search `book`, take the Book (321), RMB (or the
  use key) opens the editor; the first line is the title.
- `Sign` -> "Sign book" (title, `by <name>`, "Signing locks this book.") -> `Sign` again:
  the held item becomes `written_book` 322 (`outfit held {id:322,data:N}`).
- Signing is client-side: no frame is sent. The record lives in the client's local edits
  (`multiplayer\account-*.edits-*.json`, encrypted blob, `links:[[slot,322,data]]`).
- The 2103 client uploads work with `put_work {local,index,total,data}` - **both servers
  ignore it** ("2001 request") - and never sends `save_progress`. So a signed book never
  reaches the server until a portal lead names its dimension.
- Q with a normal item: `throw_ground_item` -> `settle_ground_item` ->
  `take_ground_items` (auto pickup). Q with a signed book: **nothing is sent** and the
  book returns to the hand within ~4 frames, at the Hall-bound stand portal and away
  from it alike. An activated (drawn) portal is needed for the throw.

## 4. Portal stand

- `portal_stand` / `portal_stand_lit` are block ids 51/52; the creative search `portal`
  gives one item ("Portal Stand").
- Placed through a key bound to "Use / Place": one 3 s hold placed an L of four stands
  (the key auto-repeats) - a tap places one. Extra stands were broken with a key bound to
  "Attack / Mine" (`edit_blocks state 0`, server `blocks_changed`).
- With the yellow Magical Pencil (569, "Trace a closed doorway on stone to open a
  portal") aimed at the stand the hint reads **Draw Portal**, but neither a posted right
  button nor the Use/Place key triggers it: the in-world pencil takes the real mouse only.
  Activation is the one step that still needs a person at an unlocked desktop
  (right-click the stand with the pencil, then Q with the signed book).
- Keybinds live in `settings.json`: `"keybinds": {"Use / Place": {"Key": "KeyF"},
  "Attack / Mine": {"Key": "KeyG"}}`. Pressing a key while a keybind row waits rebinds
  that row (F2 rebound Screenshot once; "Reset Defaults" restores).

## 5. Server half (znw `fd42055` + `554d509`, pebble-re `7feffd8` + `b292f1f`)

Proven on the isolated copy with the real client and a wire client:

1. A wire client's `portal_lead` with `{"kind":"dimension","key":"book-..."}` makes the
   server register the dimension and broadcast
   `dimension_added {"key","title","seed","terrain"}`.
2. The real client's next `get_shared_books` is answered with
   `shared_book {"book":{"seal":[16],"destination":{...},"author","pages":[...]}}`.
3. The real client stayed alive through both frames (no application error, continued
   polling). Deployed to the dev server at 12:36 (outage 5.2 s); the user's game
   reconnected by itself.

## 6. Open

- The throw itself (`portal_ground_item` / `portal_lead` from the owner) on a real
  activated portal, and walking into the dimension.
- `put_work` handling (progress/work never reaches the server on 2103).
- The spectator chat gate.
