# Mailbox (Social GUI inbox) — round 6

## Verified state (2026-12-24) — later commits

Everything below (2301 + 2103 tables, View types, both live proofs) stands as written. Added
since that round:

- **`a789d02`** ("mailbox: accept the recipient field the client sends; /msg reaches the inbox",
  10:25): Send from the inbox emits the recipient under the key `player`, not `to` (`to` belongs
  to the S>C frame) — the server had read `to` and dropped every such message; `/msg` (`.w`,
  `/msg`, `.r`) now also stores into the recipient's inbox.
- **`f70ea74`** ("mailbox: conversations show both sides; started conversations listed; Block
  persisted", 10:58).
- **`e40616a`** ("dev profile: switch the inbox reply on", 12:20) — `MailboxReply` is ON in the
  dev profile; the flag default remains OFF in code.
- **UI verification** (memory `inbox-ui-driven-by-mailbox-reply`; real 2301 client, znw `1099102`,
  `MailboxReply` on, lab `%TEMP%\opencode\live-lab\ui1`, screenshots
  `%TEMP%\opencode\cc-verify\ui-shots\04-social.png`, `05-messages-tab.png`, `06-alice.png`): the
  client's Social -> Messages tab (its inbox, `src/multiplayer/inbox.rs`) is driven entirely by
  the `mailbox` poll — the tab reads "Messages (3)" from `unread`; the Conversations list shows
  one row per `threads` entry with its unread count; clicking a row sends `mailbox` with
  `view.name = <partner>` and `view.read = <id of a message to mark read>` and shows `rows` as
  "<from> <text>" with Report buttons, plus Block / Back / Private message + Send; the bottom
  "Player name" field + Open requests `view.name` for any player. Pressing E (Social screen)
  makes the client poll `mailbox`.
- Real-2103 cross-check (u2103b log, client `h103`, `hello ... "build":2026122103`):
  `12:00:54.081 S>C {"type":"direct_chat","from":"Alice","to":"h103","text":"hello from Alice"}`
  and the mailbox page with `threads:[["Bob",1],["Alice",2]]`, `rows` carrying messages from both
  sides — conversations show both sides on 2103 too.

Quoted verbatim from the memory, still unverified live: "**Still to verify live**: the send round
trip between two real clients, live arrival on the recipient, the meaning of
Latest/Older/Previous/Next, Block/Report requests (`view.block` Option<bool>, `view.report`
Option<u64> - only logged by the server)."

Reply: `{"type":"mailbox","page":{"name":<String>,"before":<u64>,"offset":<u32>,"unread":<u32>,"more":<bool>,"blocked":<bool>,"unavailable":<bool>,"threads":[[<String>,<u32>]],"rows":[[<u64>,<String>,<String>]]}}`
— nine required keys; `unavailable` is a boolean (a list aborts the client); rows = `[id, from, text]` and threads = `[partner, unreadCount]` deserialize only from JSON arrays.
The shape is identical on build 2301 and build 2103: **one reply serves both builds** (no per-client `build` dispatch from the `hello` frame is needed).

## 2301 (static, `Pebble-2301\Pebble\Pebble.exe`, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`)

Page parser `0x140862940..0x140864af2` (8626 bytes), jump table `0x14271b96c` in field order.

| # | key | handler | kind | helper |
|---|-----|---------|------|--------|
| 1 | name | 0x140862be7 | String | 0x14097bee0 |
| 2 | before | 0x140862f16 | u64 | 0x140861070 |
| 3 | offset | 0x140862d49 | u32 | 0x140860ec0 |
| 4 | unread | 0x140862dd8 | u32 | |
| 5 | more | 0x140862c89 | bool (tag 0) | |
| 6 | blocked | 0x140862f9b | bool | |
| 7 | unavailable | 0x140863006 | bool (BOOL; a list aborts the client) | |
| 8 | threads | 0x140862e6d | list of (String, u32) | 0x140970240 -> 0x1416f3b80 -> 0x1409dfdd0 |
| 9 | rows | 0x1408630a3 | list of (u64, String, String) | 0x1409709b0 -> 0x1416f55b0 -> 0x1409e0cf0 |

Mailbox variant: `struct variant ServerMessage::Mailbox with 1 element` (0x14272fa00, referenced at 0x14089294c); key `page` compared at 0x14089278f / 0x1408928f3.

## 2103 (static, `Pebble-2103\Pebble\Pebble.exe`)

Same shape, same nine fields, same parser kinds, same order.

- Key run at 0x142eecc40: `...name before offset read block report unread more blocked unavailable threads rows...`
  — name 0x142eecc51, before 0x142eecc55, offset 0x142eecc5b, read 0x142eecc61, block 0x142eecc65, report 0x142eecc6a,
  unread 0x142eecc70, more 0x142eecc76, blocked 0x142eecc7a, unavailable 0x142eecc81, threads 0x142eecc8c, rows 0x142eecc93.
- Expecting strings: `struct Page with 9 elements` at 0x142eedeb2 (location struct 0x142eeded0, 9 references inside the Page parser);
  `struct variant ServerMessage::Mailbox with 1 element` at 0x142ef07c6 (location struct 0x142ef07e0, referenced at 0x141644f2c inside the Mailbox variant parser 0x1416449e0..0x1416454b0).
- Page parser `0x141619cb0..0x14161be62` (8626 bytes, identical size to 2301). It makes the same 16 calls at the same 16 function
  offsets as 2301, with callees of identical sizes: String parser 0x14172da40 (0x12F bytes), u32 0x141618320 (0x1AF),
  u64 0x1416184d0 (0x15A), list parsers 0x141721d40 and 0x1417224b0 (0x199 each), token dispose 0x141612a90 (0x1FD).

| # | key | kind (same as 2301) |
|---|-----|---------------------|
| 1 | name | String |
| 2 | before | u64 |
| 3 | offset | u32 |
| 4 | unread | u32 |
| 5 | more | bool |
| 6 | blocked | bool |
| 7 | unavailable | bool |
| 8 | threads | list of (String, u32) |
| 9 | rows | list of (u64, String, String) |

## View (the request `{"type":"mailbox","view":{...}}`)

The "View parser" is the struct's **Serialize** impl (client -> server only; in 2103 `read`, `block`, `report` are referenced only
from it, so the View has no Deserialize impl). Serializer bounds: 2301 `0x1408543c0..0x140854518` (344 bytes, keys at 0x14272b5f8
name, 0x14272b67c before, 0x14272ba05 offset, 0x14272ba0b read, 0x14272ba0f block, 0x14272ba14 report); 2103
`0x1416151a0..0x1416152f8` (344 bytes, keys from the run above).

| key | 2301 callee | 2103 callee | JSON type |
|-----|-------------|-------------|-----------|
| name | 0x1415b7090 (str/String) | 0x14128e0e0 (str/String) | string |
| before | 0x1415bd470 -> utoa_u64 0x1423e5230 (20-digit buffer) | 0x1412968a0 -> utoa_u64 0x1423e3cb0 (20-digit buffer) | u64 |
| offset | 0x1415bd720 -> utoa_u32 0x1423e5160 (10-digit buffer) | 0x141296b50 -> utoa_u32 0x1423e3be0 (10-digit buffer) | u32 |
| read | 0x1415bd470 (same as `before`) | 0x1412968a0 (same as `before`) | u64 |
| block | 0x1415aadc0 (writes null / true / false) | 0x141283c70 (writes null / true / false) | Option<bool> |
| report | 0x1415ab870 (writes null, or u64 via 0x1423e5230) | 0x1412848d0 (writes null, or u64 via 0x1423e3cb0) | Option<u64> |

Observed live in both logs, every mailbox request is the default poll view:
`{"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}` (3 requests in mblab, 33 in final1).
The server's reading — nonzero `read` = message id to mark read, `block`/`report` only logged — is consistent with the static types
(read is an integer id; block is a bool-or-null; report is an integer-or-null), but **what the client UI actually sends for
"mark as read", "block player" and "report message" is not shown from client code** (see NOT proven).

## Live proofs (exact log lines)

Proof A — harness frame, real 2301 client `walker`, `%TEMP%\opencode\live-lab\mblab\logs\server-20261224-082237-538.log`:

```
286: 08:31:50.357 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
293: 08:31:51.645 S>C 142: {"type":"mailbox","page":{"name":"","before":0,"offset":0,"unread":0,"more":false,"blocked":false,"unavailable":false,"threads":[],"rows":[]}}
294: 08:31:57.196 S>C 185: {"type":"mailbox","page":{"name":"","before":0,"offset":0,"unread":1,"more":false,"blocked":false,"unavailable":false,"threads":[["Alice",1]],"rows":[[1,"Alice","hello from the lab"]]}}
297: 08:32:02.752 S>C 203: {"type":"mailbox","page":{"name":"Alice","before":0,"offset":0,"unread":1,"more":false,"blocked":false,"unavailable":false,"threads":[["Alice",1]],"rows":[[2,"Bob","hi there"],[1,"Alice","hello back"]]}}
338: 08:33:21.900 C>S 42: {"type":"milestone","stage":"got_control"}
362: 08:33:25.420 C>S 68: {"type":"channel_chat","text":".hub","global":true,"look":111288641}
372: 08:33:25.637 join hall for walker in 171.5 ms
1235: 08:34:20.427 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
1765: 08:36:50.494 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
```

The real 2301 client received the 08:32:02.752 page (`unavailable:false`, `threads:[["Alice",1]]`, two rows), then sent `got_control`,
`.hub` -> `join hall`, and kept polling `mailbox` (08:34:20, 08:36:50).

Proof B — the real server reply (znw `55c5674`, `MailboxReply` flag on in the lab), `%TEMP%\opencode\live-lab\final1\logs\server-20261224-090654-876.log`:

```
285: 09:09:28.110 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
287: 09:09:28.159 S>C 142: {"type":"mailbox","page":{"name":"","before":0,"offset":0,"unread":0,"more":false,"blocked":false,"unavailable":false,"threads":[],"rows":[]}}
296: 09:09:37.114 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
298: 09:09:37.161 S>C 185: {"type":"mailbox","page":{"name":"","before":0,"offset":0,"unread":1,"more":false,"blocked":false,"unavailable":false,"threads":[["Alice",1]],"rows":[[1,"Alice","hello from the lab"]]}}
1262: 09:12:07.189 C>S 95: {"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
1264: 09:12:07.240 S>C 185: {"type":"mailbox","page":{"name":"","before":0,"offset":0,"unread":1,"more":false,"blocked":false,"unavailable":false,"threads":[["Alice",1]],"rows":[[1,"Alice","hello from the lab"]]}}
1729: 09:14:19.237 C>S 96: {"type":"pose_motion","position":[64.5,66.0,58.5],"yaw":1.5707964,"motion":11249991869171499008}
1731: 09:14:19.341 S>C 131: {"type":"roster","players":[{"id":"8bb18a66cc52725eae6035081f3ed475","name":"f1a","realm":{"kind":"dimension","key":"pvp-arena"}}]}
```

The message was stored through the admin `POST /v1/mail`; the client received the real server's reply (185-byte page with
`rows:[[1,"Alice","hello from the lab"]]`) and kept playing — it went to the arena through the Hub's obsidian frame at 09:14:19.

## Implementation (znw)

- znw `55c5674` `src\ZnwPbServer.Core\Server\GameServer.Mailbox.cs` (verified: 55c5674 exists, is an ancestor of current
  `origin/main` `526a569`, and the file and flag are still present there).
- Page built from stored messages: rows newest first `[id, from_name, text]`; threads `[partner, unreadCount]` grouped over the
  inbox; `unread` of the requested view; paging by `before` (ids below) and `offset` (page size 50).
- `view.read` nonzero is taken as a message id to mark read; block/report are only logged.
- Flag `MailboxReply` default **OFF** (`if (!_profile.MailboxReply) return;`); it was enabled in the lab for proofs A/B.
- 13 wire tests in `tests\ZnwPbServer.Tests\Program.cs` (per main-session summary; mailbox test lines present at origin/main).

## History

- Rounds 3-5 lived in this file before. Round 3 claimed the reply was "accepted" by the client — **retracted**: before
  2026-12-24 08:32 the client had not been observed processing a mailbox frame. Round 4 noted `MailboxReply` default off and that
  live proof was not completed. Round 5/2301 derivation produced the 2301 Page table above. Round 6 (this file) adds the 2103
  table, the View field types, and both live proofs.

## NOT proven

- **Pixels**: the inbox UI actually rendering a message row has not been captured as pixels yet (no screenshot of the Social GUI
  showing the thread/message). The frames were accepted and the client kept playing; rendering is not shown.
- **Client-side meaning/values of `view.read`, `view.block`, `view.report`**: only the default `{read:0, block:null, report:null}`
  poll is observed in the logs. The JSON types are proven statically (u64, Option<bool>, Option<u64>), but which client actions set
  them (mark as read / block player / report message) and what they carry (e.g. message id vs player name) is not shown from code.
  The server's interpretation (nonzero read = message id; block/report logged only) is consistent with the types, not confirmed
  against client behaviour.
- `before`/`offset` paging, `more`, `blocked` semantics beyond the static parser and server code: `more`, `blocked`, `unavailable`
  were only ever seen `false` live.
- 2103 is verified statically only; no 2103 client was run for these proofs.
