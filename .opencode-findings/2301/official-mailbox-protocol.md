# The official mailbox protocol, captured 2026-12-24

**Status**: OBSERVED on the official server with two stock 2301 clients (build 2026122301, no
mods) through two transparent instances of `_re/proxy.py` (plain relay + frame log). The user
signed into both and exchanged test messages in the Social -> Messages tab. Everything below is
quoted from the two session logs; nothing is inferred from the binary.

- Logs: `%TEMP%\opencode\official\mailbox-a\captures\session-20261224-152715.log` (client A =
  Alice123, game pid 16568 -> proxy 127.0.0.1:28451) and `...\mailbox-b\captures\...` (client B =
  Bob123, game pid 13308 -> proxy 28452). They hold full frame payloads including sign-in tokens:
  keep them local, never quote `reconnect` / `invite` values.
- Official server answer to the title-screen ping: `{"players_7d":180,"dimensions":5647,"blocks_mined":2772999}`.

## Frames

Client -> server (poll; every value present every time):

```
{"type":"mailbox","view":{"name":"","before":0,"offset":0,"read":0,"block":null,"report":null}}
```

Server -> client (one page per poll):

```
{"type":"mailbox","page":{"name":"","before":0,"offset":0,"unread":0,"more":false,"blocked":false,"unavailable":false,"threads":[],"rows":[]}}
```

Send: `{"type":"direct_chat","player":"Bob123","text":"test"}` (fields `player`, `text`).
Delivery: `{"type":"direct_chat","from":"Bob123","to":"Alice123","text":"test"}`.

Our reply already has exactly these nine `page` keys with the same types (derived from the 2301
image earlier; the official frames confirm it).

## Sequence (replayed from the logs)

| time | client | frame | what it shows |
|---|---|---|---|
| 15:30:52 - 15:31:20 | A | `view name="Alice123"` x14 | a view naming the viewer themself |
| (none) | A | - | **no reply at all** to those 14 polls |
| 15:30:58, 15:31:02 | B | `direct_chat player="Bob123"` x2 | a message to yourself |
| (none) | B | - | **ignored**: no frame back, nothing stored, no thread |
| 15:31:11.135 | B | `direct_chat player="Alice123" text="test"` | |
| 15:31:11.801 | A | `direct_chat from="Bob123" to="Alice123" text="test"` | delivered to the recipient 0.67 s later |
| 15:31:11.802 | B | the same frame | **and to the sender** |
| 15:31:13.809 | B | page `name=""` `unread:0` `threads:[["Alice123",0]]` | a conversation the viewer started is listed with 0 |
| 15:31:21.822 | A | page `name=""` `unread:1` `threads:[["Bob123",1]]` | overview: total unread + per thread, `rows:[]` |
| 15:31:33.843 | A | page `name="Bob123"` `unread:1` `threads:[]` `rows:[[327,"Bob123","test"]]` | conversation page: no threads, rows oldest first |
| 15:31:55.651 | A | `view name="Bob123" read=327` | `read` = the newest row the client shows |
| 15:31:55.882 | A | page `unread:0`, same rows | that message is read |
| 15:32:21.143 | A | `direct_chat player="Bob123" text="test"` | |
| 15:32:21.943 | A + B | `direct_chat from="Alice123" to="Bob123" text="test"` | delivery to both |
| 15:32:23.946 | A | page `rows:[[327,...],[328,"Alice123","test"]]` `unread:0` | own messages are rows under the sender's name |
| 15:32:23.974 | A | `read=328` | |
| 15:32:31.960 | B | page `name="Alice123"` `unread:1` | the thread's unread count before `read` |
| 15:32:33.378 | B | `read=328` -> page `unread:0` | |
| 15:32:47.992 | both | page `rows:[[327,"Bob123","test"],[328,"Alice123","test"],[329,"Alice123","cool"]]` | **oldest first** (ids ascending) |
| 15:34:14.173 | A | page `name=""` `unread:0` `threads:[["Bob123",0]]` | a read conversation stays listed with 0 |

Timing: the official server answered a `mailbox` poll about 2 s after it (15:28:43.584 ->
15:28:45.623; 15:31:20.039 -> 15:31:21.822) and delivered a `direct_chat` 0.67 - 0.8 s after the
client's frame. The client polls the open view roughly every 2 s while messages arrive and
slower (about 10 - 15 s) when nothing changes.

## Semantics

1. `view.name` empty = the overview; a player name = that conversation.
2. Overview pages: `rows` is empty; `threads` lists `[partner, unreadCount]`; `unread` is the
   total. A conversation the viewer only wrote to is listed with count 0. A fully read
   conversation stays listed with 0.
3. Conversation pages: `threads` is empty; `rows` are `[id, from, text]`, both sides, oldest
   first; `unread` counts the partner's unread messages in that thread.
4. `view.read` is the newest row id the client is showing; the server marks it read.
5. A `direct_chat` is delivered to the recipient AND echoed to the sender with the same
   `{from,to,text}` frame.
6. A `direct_chat` to yourself is ignored entirely.
7. A view naming the viewer themself gets no reply.

## Alignment of our C# server (znw branch `mailbox-official`, 2026-12-24)

Our reply shape already matched. Six behaviours differed and were changed in
`src/ZnwPbServer.Core/Server/GameServer.Mailbox.cs`, `Storage/SqlStateStore.cs` and the suite:

| behaviour | before | now |
|---|---|---|
| message to yourself | stored, echoed back | ignored |
| sender confirmation | none (next poll showed it) | same `direct_chat` frame to the sender |
| overview `rows` | up to 50 incoming rows | empty |
| conversation `threads` | the thread list | empty |
| row order | newest first | oldest first (page still chosen from the newest end) |
| `read` | exactly that id | that id and everything older from the partner |

Suite: 787 passed, 0 failed (`ZNW_TEST_DATABASE=znwtest_mboxoff`); landed on znw main as merge `27ac353` (branch commit `8772eec`, 2026-12-24 16:12).

## Not observed

- `block` / `report` payloads (every captured view had both null) - do not press Report on the
  official server: it files a real report.
- `more: true`, `before` / `offset` paging, long threads (which end of a long conversation the
  first page holds), several conversations at once and their order.
- Unknown recipient, recipient offline, messages longer than a few words.
