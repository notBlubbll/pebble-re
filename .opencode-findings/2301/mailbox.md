# Mailbox (direct-message inbox) — round 4

## Safe main
znw origin/main now `d0e3a1e`: mailbox reply gated behind `MailboxReply` (default false). Tests assert default build sends no S>C mailbox frame. `direct_chat` and admin `POST /v1/mail` untouched.

## S>C mailbox shape (from brief, to be verified per-field)
Reply: `{"type":"mailbox","page":<Page>}`. Page has 9 fields: before, name, offset, unread, more, blocked, unavailable, threads, rows. Round 3's guessed types (int/int/int/int/bool/bool/list/list/list) killed the client; per-field decompilation still required (visitor methods, optionality, element types).

## Live proof
Not completed this session. Round 3's "accepted" claim was false (client had not processed the frame).