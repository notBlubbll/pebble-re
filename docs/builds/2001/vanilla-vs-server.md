# 2001 vanilla client vs our 1602-era server - live behaviour report

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build under test: `Pebble.exe (build 2001 install)`
(51.9 MB, SHA-256 `25bc1854...`, PE timestamp 2026-12-20 21:16:46 UTC).
Reference build: `Pebble.exe (build 1602 baseline)`
plus `docs\protocol\PROTOCOL.md` (1602 enum rescan).
Server: dev `znw_pb-server` on `127.0.0.1:28444`, web/login `127.0.0.1:28081`
(`_re\local_auth.py --port 28081`), log `znw_pb-server\runtime\logs\server-20261221-002641-436.log`.

Launch: the 2001 exe started directly (no launcher, no byte patches) with the
settings the launcher seeds: `PEBBLE_ASSETS`, `PEBBLE_HANDED_OFF=1`,
`PEBBLE_BROWSER_LOGIN=0`, `PEBBLE_SERVER=127.0.0.1:28444`,
`PEBBLE_SERVER_NAME="Pebble custom"`, `PEBBLE_WEB_URL=http://127.0.0.1:28081`,
`PEBBLE_SAVES=<throwaway>`, `PEBBLE_NO_DIAGNOSTICS=1`, `PEBBLE_LAYOUT=streamed`.
One parked, unfocused client at a time; every client was closed afterwards
(`Get-Process Pebble` empty). No repo edits.

## Does it start / sign in / join?

Yes. It starts (`startup.txt`: `[ 0.00s] Pebble 0.1.0 build 2026122001 on
windows x86_64`), draws with dx12 on the GTX 1080, signs in, joins Home and the
Hall, streams the Hall block snapshot, and stays connected for 10+ minutes.
No crash: no new `Pebble.exe.*.dmp` in `%LOCALAPPDATA%\CrashDumps` and no
`crash.txt` in any throwaway saves root (baseline dumps are all from 12/20).

## Difference table

### Protocol level (frames / fields)

| # | Behaviour | 1602 | 2001 | Evidence |
|---|---|---|---|---|
| P1 | `hello` shape | `version, name, invite, reconnect, build` | identical fields, `build:2026122001` | 2001 `01:37:18.225 C>S 100: {"type":"hello","version":4,"name":"test","invite":"<redacted>","reconnect":null,"build":2026122001}` vs 1602 `01:00:08.289 C>S 100: ... "build":2026121602}` |
| P2 | `welcome` shape | `version, player{id,name,realm}, reconnect, home_seed, home_terrain, mirror` | identical | 2001 `01:37:18.853 S>C 207: {"type":"welcome","version":4,"player":{"id":"a4baae40...","name":"test","realm":{"kind":"hall"}},...}` |
| P3 | `joined` shape | `realm, seed, terrain, revision, editable, home_size` | identical | 2001 `01:47:29.107 S>C 109: {"type":"joined","realm":{"kind":"hall"},"seed":null,"revision":12050,"editable":true,"home_size":"streamed"}` vs 1602 `01:00:09.494` same shape |
| P4 | **New client frame `get_homes`** | absent | sent ~2 s after welcome; server logs `(unhandled get_homes)` | `01:11:47.131   (unhandled get_homes)` (first ever; 0 occurrences before 01:11) |
| P5 | **New client frame `get_market`** | absent | polled repeatedly; `(unhandled get_market)` | `01:45:50.297 C>S 36: {"type":"get_market","gallery":null}` then `01:45:50.300   (unhandled get_market)`; 63 occurrences, all from 01:11:49 on |
| P6 | **New client frame `mailbox`** | absent | polled repeatedly; `(unhandled mailbox)` | `01:45:50.389 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}` then `01:45:50.392   (unhandled mailbox)`; 104 occurrences, all from 01:11:49 on |
| P7 | **New client frame `put_work`** | absent | 47x; `(unhandled put_work)` | first `01:12:34.793`, last `01:21:04.560` |
| P8 | Pre-login `ping` probes | none seen | unauthenticated TCP connections send `ping` before `hello`; server answers `Log in first.` and closes; client retries every ~5 s | `01:36:50.096 C>S 43: {"type":"ping","nonce":...}` / `01:36:50.098 S>C 42: {"type":"error","message":"Log in first."}` / `01:36:50.101 close`, repeated to `01:37:11`, then hello at `01:37:18.225`; 0 `Log in first.` before 01:11 |
| P9 | `channel_chat` | `text, global, look` | identical (`look` present) | 2001 `01:47:29.096 C>S 68: {"type":"channel_chat","text":".hub","global":true,"look":236803472}` vs 1602 `00:41:20.352 C>S 69: {"type":"channel_chat","text":".pos1","global":true,"look":119755593}` |
| P10 | Login frame sequence after hello | `hello, ping..., list_realms, get_progress, ...` | same order | extracted 01:00:08-11 (1602) and 01:37:18-22 (2001) |
| P11 | Server frames in a Home/Hall session | documented 158-variant server enum | every S>C type seen is already in the 1602 list (`joined, roster, clock, mob_roles, block_snapshot_cells, signs, chests, chest_opened, chest_edited, blocks_changed, ground_news, ground_dropped, realm_props, vehicles, vehicle_news, vehicle_taken, furnaces, bed_claims, player_heads, hung_pictures, paintings, progress, realms, dimension_directory, friends_page, ...`) | 01:39:58-01:48 window |

No hello/welcome/joined field was added, removed or renamed. The protocol
delta is **four new client frame types** (`get_homes`, `get_market`,
`mailbox`, `put_work`) plus the pre-login ping probes.

### Gameplay level (what a player notices)

| # | Behaviour | 1602 | 2001 |
|---|---|---|---|
| G1 | Start-up flow | title menu -> Play -> multiplayer notice -> sign-in form -> "Play as <name>" -> realm select | **no menu at all**: after loading it silently signs in with the built-in default account **"test"** and joins a realm (Hall in run 1, Hall then Home later). A fresh saves root gets `multiplayer/account-adc1afad....json {"name":"test","token":"..."}` written by the client itself ~3 min after launch (watched appearing at t≈180 s in a fresh dir) |
| G2 | Sign-in form | in-app username/password form, Enter submits | form exists ("Pebble custom", "Sign in with browser", "or with your Password", Username prefilled **test**, Password prefilled, Remember me, "Could not reach Pebble. Try again.", Sign in/Back) but **Enter/Tab/Space did not submit it** from posted messages; only a real mouse click would (posted click landed on the wrong widget because of the client-area scale) |
| G3 | Chat key | Enter opens chat (bglogin `run_command` assumes this) | **T opens chat**; Enter opens the Game Menu in world. `.hub` typed after T was accepted (`01:47:29.096 channel_chat ".hub"`) and the server answered `joined hall` |
| G4 | Pause menu | - | Enter in world -> Game Menu with Back to Game / Audio & Graphics / Voice Chat & Multiplayer Settings / Keybinds & Controller Settings / Save and Quit to Title |
| G5 | Market / mailbox UI | - | client polls `get_market` and `mailbox`; server never answers, so those screens have no data |
| G6 | Startup log | `startup.txt` ends with `first frame shown` | **no `first frame shown` line**; it ends at `window presentation submitted`. bglogin's first-frame wait (and `verify_ingame`) would time out on 2001 |
| G7 | Saves extras | - | `gpu.txt` written as `build 2026122001`, `gpu-attempts.txt`, `gpu.lock`, `music-history.txt` |
| G8 | Worlds / Hub / chests / signs / portals | working | working: Hall snapshot streamed, Home chests/signs/props/vehicles/mobs all round-tripped; `.home` and `.hub` both answered |

### Server impact (what our servers must change to serve 2001)

| # | Item | Needed change |
|---|---|---|
| S1 | `get_market`, `mailbox`, `put_work`, `get_homes` are unhandled | implement them (or at least answer with empty market/mailbox/work/home-list frames). Today the server only logs `(unhandled ...)`; the client's new UI has nothing to show |
| S2 | Pre-login `ping` probes | answer `pong` (or keep the connection open) for an unauthenticated ping instead of `Log in first.` + close; the client otherwise retries for minutes before sending `hello` |
| S3 | Web login | `local_auth.py` only serves `/api/online` and `/api/game-login`. The 2001 binary also contains `/api/device/start`, `/api/device/poll`, `/api/device/download`, `/api/game-start`, `/api/game-crash`, `/api/startup/v1`; the form's "Could not reach Pebble" is consistent with the browser/device flow failing against local_auth |
| S4 | Block-edit save errors | `01:40:17.666/794/969 S>C 55: {"type":"error","message":"Could not save block edits"}` right after joining the Hall; needs a server-side look (could be edits arriving for a realm the client just left) |
| S5 | Everything else works unchanged | our 1602 protocol already serves 2001: welcome, list_realms, progress, joined, block_snapshot_cells, poses, chests, signs, realm props, vehicles, mob roles |

## Log line citations

- 2001 connect: `01:37:18.225 C>S 100: {"type":"hello",...,"build":2026122001}`
- 2001 welcome: `01:37:18.853 S>C 207: {"type":"welcome","version":4,...}`
- 2001 Home join: `01:39:58.058 S>C 178: {"type":"joined","realm":{"kind":"home","owner":"a4baae40..."},...,"home_size":"streamed"}`
- 2001 Hall join via `.hub`: `01:47:29.096 C>S 68: {"type":"channel_chat","text":".hub",...}` -> `01:47:29.107 S>C 109: {"type":"joined","realm":{"kind":"hall"},...}`
- Unhandled: `01:11:47.131 (unhandled get_homes)`, `01:45:50.300 (unhandled get_market)`, `01:45:50.392 (unhandled mailbox)`, `01:12:34.793 (unhandled put_work)`
- `Log in first.`: `01:11:08.941`, `01:11:13.947`, `01:11:18.950`, then `01:35:39.302` ... `01:37:11.837`
- 1602 control: `01:00:08.289 hello build 2026121602`, `01:00:09.494 joined hall`

## Screenshots

All under `the analysis temp folder `:

- `pebble-2001-shots4\01-state.png` - **sign-in form** ("Pebble custom", username `test`, "Could not reach Pebble. Try again.")
- `pebble-2001-shots4\04-filled.png` - form filled as `znwtest2001a`
- `pebble-2001-shots3\01-menu.png` - "Opening the Hallway" loading screen
- `pebble-2001-shots\00-before-drive.png` and `pebble-2001-shots3\02-after30.png` - Hall (Hub) in world
- `pebble-2001-shots3\06-esc1.png` - Hall isometric overview
- `pebble-2001-shots3\07-esc2.png` - Game Menu
- `pebble-2001-shots3\03-after-home.png` / `04-after-hub.png` - Home beach
- `pebble-2001-shots3\09-after-enter.png` - Enter opens the Game Menu (not chat)
- `pebble-2001-shots3\10-after-t.png` and `13-typed-hub.png` - T opens chat; `.hub` typed
- `pebble-2001-shots3\18-hub3.png` - back in Home

## Notes / limits

- The account was the client's built-in default `test` (a shared dev account), not `znwtest2001a`, because 2001 signs in silently. Pre-seeding a remembered account as `znwtest2001a` produced the sign-in form instead, but the form could not be submitted without a real mouse click.
- The client was driven only with posted window messages (no focus, no SendInput). Posted keys reached the UI, but blind sequences sometimes opened the inventory/settings instead of chat; the frame evidence above is from the server log, not from UI guesses.
- Other agents were working on the 2001 binary in parallel; no other Pebble process was running during these tests.
