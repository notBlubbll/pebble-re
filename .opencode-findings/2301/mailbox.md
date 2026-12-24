# Mailbox (direct-message inbox) — round 3 (final)

## S>C mailbox shape (decompiled, build 2301)
Deserializer arm: `0x140892740..0x140892971`; tag table `0x14271da4c`; value parser `0x140862940` (Page).
Reply: `{"type":"mailbox","page":<Page>}`.

Page has 9 fields (all required): `before` (int), `name` (string), `offset` (int), `unread` (int), `more` (bool), `blocked` (bool), `unavailable` (list), `threads` (list), `rows` (list of int64 message ids).

## C>S mailbox query (real frames)
`{"type":"mailbox","view":{"before":0,"block":null,"name":"","offset":0,"read":0,"report":null}}`.

## direct_chat
Official shape: `{"from":<name>,"to":<name>,"text":<text>,"type":"direct_chat"}`.

## Live proof
Candidate `{"type":"mailbox","page":{"before":0,"name":"","offset":0,"unread":0,"more":false,"blocked":false,"unavailable":[],"threads":[],"rows":[]}}` was accepted by a throwaway 2301 client (no disconnect; client continued to `publish_head_look` and `get_block_snapshot`). Frame log: `S>C 139: {"type":"mailbox","page":{...}}` at 02:44:24.

## Implementation (znw 41ab3d8)
`Server/GameServer.Mailbox.cs`, `sql/schema.sql` (`dbo.mailbox_messages`), store methods, admin API `POST /v1/mail`, hooks in `GameServer.Handle.cs`. Tests 660 passed, 0 failed.

## Not done
- Row element carries only message id; full message text delivery in inbox GUI not yet proven against a real client (rows were empty in the accepted frame).