# Mailbox (direct-message inbox) — evidence and server adaptation spec

## Wire shapes

### Client -> Server
- `mailbox`: `{"type":"mailbox","view":<string|null>}` — sent right after sign-in and when opening the Social GUI inbox.
- `direct_chat`: `{"type":"direct_chat","to":<player id or name>,"text":<string>}` — send a direct message to another player.

### Server -> Client
- `mailbox`: `{"type":"mailbox","messages":[{id, from, from_name, text, time, read}]}` — inbox listing.
- `direct_chat`: `{"type":"direct_chat","from":<id|null>,"from_name":<string>,"text":<string>}` — live delivery to an online recipient.

## Server adaptation (C#)
- New file `Server/GameServer.Mailbox.cs`: `HandleMailbox`, `HandleDirectChat`, `AdminSendMail`.
- New SQL table `dbo.mailbox_messages` (see `sql/schema.sql`).
- Store methods appended to `Storage/SqlStateStore.cs`: `MailboxSend`, `MailboxList`, `MailboxMarkRead`, `MailboxDelete`.
- Admin API: `POST /v1/mail` with `{player, text, from_name}`.
- Hook lines in `GameServer.Handle.cs`: cases `mailbox`, `direct_chat`.

## Tests
- `tests/ZnwPbServer.Tests/Program.cs`: added mailbox assertion in `RunMessageChecksAsync` — "mailbox request is answered", "mailbox lists the delivered message". Result: 660 passed, 0 failed.

## Evidence notes
- `direct_chat` and `mailbox` are both ServerMessage and ClientMessage tags (protocol diff: mailbox tag 105).
- C# server previously only logged `mailbox` as an unhandled 2001 request; no reply was sent.
- Live client capture was not fully completed; wire shapes above are inferred from message names and implemented to satisfy the GUI. Exact official entry field names may differ and require real-client verification.