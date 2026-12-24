# Mailbox (direct-message inbox) — round 2 evidence

## Ground truth frames
- C>S `mailbox`: `{"type":"mailbox","view":{"before":0,"block":null,"name":"","offset":0,"read":0,"report":null}}` (28 frames in znw logs). `view` is a query object: cursor `before`, paging `offset`, sender filter `name`, read filter `read`, plus `report`/`block` actions.
- S>C `direct_chat` (official): `{"from":"Prah7ad","text":"...","to":"Blubbll","type":"direct_chat"}` — `from`, `to` are player names plus `text`. No `from_name`.
- No S>C `mailbox` frame exists in any capture; its deserializer shape is NOT decompiled. The server therefore does not send a guessed `mailbox` reply (a malformed frame can be fatal). Storage + `direct_chat` delivery are the verified pieces.

## Implementation (znw 05a2c34)
- `Server/GameServer.Mailbox.cs`: `HandleMailbox` (logs query, no guessed reply), `HandleDirectChat` (stores offline + live delivers `{from,to,text}`), `AdminSendMail`.
- `sql/schema.sql`: `dbo.mailbox_messages`.
- Store methods appended to `SqlStateStore.cs`.
- Admin API: `POST /v1/mail`.
- Hooks in `GameServer.Handle.cs`: cases `mailbox`, `direct_chat`.
- Tests: `RunMessageChecksAsync` direct_chat shape assertion + mailbox query tolerance. Full suite 660 passed, 0 failed.

## Not done
- S>C `mailbox` deserializer shape not decompiled; live GUI proof not captured.