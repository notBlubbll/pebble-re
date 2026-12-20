# Discord webhook bridge

The local server can forward server join/leave notices, explicit global in-game
chat, and newly published in-game paintings to Discord webhooks. Chat and
presence use `chat_url` (falling back to `url`); paintings use
`paintings_url` (falling back to `url`), so they can target separate
channels. Join/leave posts use `**Name** joined the server` / `**Name** left the
server` and obey the same reconnect grace as the in-game notice. Global chat
posts use `**Name**: text`. Paintings are rendered to PNG with the server's
`painting_png` exporter, nearest-neighbour upscaled so the longest side is
512 px (square paintings are 512x512), and uploaded as a `multipart/form-data` attachment
with a short `**author** published "title" (WxH)` caption; identical
republishes are not posted again. The image payload includes `thread_name`
(the painting title, or `Untitled painting by <author>`) so the image webhook
can target a Discord forum channel and create a new post per painting. Set `"paintings": false` in the local config
to skip images. The bridge does not read Discord messages or forward world
chat, friends chat, direct messages, other commands, or ambiguous untagged chat.
In particular, `PEBBLE_UNTAGGED_CHAT=global` does **not** cause untagged
messages to be sent to Discord: the client did not identify their intended
audience. The server recognizes forwarded `/global your message` as explicit
global chat, but the tested unmodified client intercepted slash commands before
sending them; this is not a verified in-game workaround. Tagged global chat is
forwarded too.

Place a private `discord-webhook.json` in the server's `PEBBLE_STATE_DIR`
(`_re/state` when that variable is unset):

```json
{"enabled": true,
 "url": "https://discord.com/api/webhooks/WEBHOOK_ID/WEBHOOK_TOKEN",
 "chat_url": "https://discord.com/api/webhooks/CHAT_ID/CHAT_TOKEN",
 "paintings_url": "https://discord.com/api/webhooks/IMAGE_ID/IMAGE_TOKEN"}
```

Replace the placeholders with the webhook URLs. `chat_url` and `paintings_url`
are optional and each falls back to `url` when omitted. Treat the whole URL as a secret;
never commit the config or paste it in logs. The local profile and default
state directory are gitignored. Missing or disabled config leaves the bridge
off. Config is loaded at server startup, so changing it requires a restart.

Only `https://discord.com/api/webhooks/...` URLs are accepted. Sends run on a
bounded background queue with a short timeout and no automatic retry; network
failures and queue overflow drop messages instead of blocking gameplay. Discord
mentions are disabled. Oversized messages are truncated to fit Discord's limit.
The webhook is best effort, not a persistent message archive. The webhook URL
and config stay entirely local in the ignored state directory.

Verified against Pebble `0.1.0` build `2026121602` (Pebble.exe SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes, image base 0x140000000). The bridge itself is local-server
code (`_re/discord_webhook.py`), independent of the client build, so the
behaviour above is unchanged by the update. Static analysis of the 1602 client
confirms the chat submit path still routes `/`-prefixed input to its local
command dispatcher (entry 0x14006CF30), so the note that slash commands are
intercepted client-side still applies. The old 1207 refusal string `That
command is unavailable in this session.` no longer occurs in the 1602 image;
unknown commands now print `Unknown command: /<cmd>.` New 1602 content (item
ids 650-749, new blocks and mobs) has no documented effect on the bridge, which
forwards explicit global chat text only.
