# Discord webhook bridge

The local server can forward explicit global in-game chat and newly published
in-game paintings to a Discord webhook. Paintings are rendered to PNG with the
server's `painting_png` exporter and uploaded as a `multipart/form-data`
attachment with a short `**author** published "title" (WxH)` caption; identical
republishes are not posted again. Set `"paintings": false` in the local config
to forward chat only. The bridge does not read Discord messages or forward world
chat, friends chat, direct messages, join/leave notices, other commands, or
ambiguous untagged chat. In particular, `PEBBLE_UNTAGGED_CHAT=global` does
**not** cause untagged messages to be sent to Discord: the client did not
identify their intended audience. The server recognizes forwarded
`/global your message` as explicit global chat, but the tested unmodified
client intercepted slash commands before sending them; this is not a verified
in-game workaround. Tagged global chat is forwarded too.

Place a private `discord-webhook.json` in the server's `PEBBLE_STATE_DIR`
(`_re/state` when that variable is unset):

```json
{"enabled": true, "url": "https://discord.com/api/webhooks/WEBHOOK_ID/WEBHOOK_TOKEN"}
```

Replace the placeholders with the webhook URL. Treat the whole URL as a secret;
never commit the config or paste it in logs. The local profile and default
state directory are gitignored. Missing or disabled config leaves the bridge
off. Config is loaded at server startup, so changing it requires a restart.

Only `https://discord.com/api/webhooks/...` URLs are accepted. Sends run on a
bounded background queue with a short timeout and no automatic retry; network
failures and queue overflow drop messages instead of blocking gameplay. Discord
mentions are disabled. Oversized messages are truncated to fit Discord's limit.
The webhook is best effort, not a persistent message archive. The webhook URL
and config stay entirely local in the ignored state directory.
