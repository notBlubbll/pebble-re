# Experimental local server API

The optional control API is separate from the local login API. It binds only to
`127.0.0.1`, is disabled by default, rejects browser-origin requests and requires
an `Authorization: Bearer <token>` header. Set `PEBBLE_ADMIN_API_PORT` and
`PEBBLE_ADMIN_API_TOKEN_FILE` before starting `_re/server.py`. The token file
must contain at least 32 printable ASCII characters; keep it private. This is
local testing tooling, not a hardened public API. Other programs running as the
same OS user may be able to read the token file. Chat payloads sent to clients
are recorded in the private game-server capture logs.

Current installed client: build `2026121602` (`Pebble.exe`, 45,645,824 bytes,
image base `0x140000000`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`). The 1602
client has been run live against the local server; the znw `chat_notice`
mod now renders the local server's marked `error` notices/greetings locally
(`\x01\x02<color><text>`), and `styled-chat-format` rewrites native
`styled_chat` lines with gold/plain styles. Other 1207 observations below
remain historical unless noted.

- `GET /v1/status`: names of currently joined local players plus `online`
  count: `{"players": ["Test"], "online": 1}`.
- `GET /v1/online` (alias `GET /api/online`): official-compatible online
  document with `online` entries (`name`, `style`), `counts`
  (`online`, `guests`, `bots`), `users`, `active` and `latest`. `counts.online`
  equals the online list length. The C# `znw_pb-server` admin API exposes the
  same paths with the same response shape.
- `POST /v1/chat`: JSON `{ "text": "...", "kind": "notice" }` sends the
  captured senderless `error` packet. It displays as an error, not necessarily
  normal chat. `kind` defaults to `notice`.
- `kind: "chat"`: send a global chat message with an empty synthetic sender
  name (or an optional `from_name`, max 24 chars). Optional `style` is `plain`
  (default), `gold`, `pebble`, `blue_cyan`, `sunset`, `emerald`, or `red_gold`
  (case-insensitive, trimmed). The four extra gradient palettes use the native
  `"pebble"` wire style plus a `"\ue000<id>"` sentinel prefix on `from.name`;
  the `styled-chat-format` mod consumes the sentinel and selects the palette
  (`3` blue→cyan, `4` sunset, `5` emerald, `6` red→gold). `text` may be empty
  for `kind: "chat"` (renders the gradient-only line); `notice` and
  `senderless` still require non-empty text. The user reported targeted
  empty-name style tests visible in the then-installed 1207 client; exact
  color and punctuation of arbitrary API chat styles remain unverified on
  1602. The `from` field remains present, so this is not senderless. The C#
  `znw_pb-server` admin API accepts the same style names and empty `chat`
  text.
- `kind: "senderless"`: test a `styled_chat` packet with `from` omitted. A
  `player` name is required to limit this unverified experiment to one client.
  **The client may reject the packet or disconnect.** This is not known to be
  a valid official packet.
- `GET /v1/hub/peek_page` / `POST /v1/hub/peek_page`: read or set the Hub
  dimension peek page size (`{ "size": n }`, 1..4096). It applies to the next
  `peek_realm`, no restart needed.
- `GET /v1/admin/list`: `{ "admins": [...], "granted": [...] }` (configured plus
  runtime operator names).
- `POST /v1/admin/grant` / `POST /v1/admin/revoke`: JSON `{ "name": "<player>" }`
  adds/removes a runtime operator grant, effective immediately (an online
  player gets an `operator` frame). Grants are in-memory only and are lost when
  the server restarts; the profile/env admin list is the durable source.

Optional `player` targets one joined local player by name; otherwise `notice`
and `chat` are sent to all joined players. Responses are JSON
`{ "sent": <n>, "kind": <kind>, "rendering_verified": false }`: `sent` is the
number of sockets written to, and the API never claims the client rendered the
message.

Example for the shared local test server (run from the project root):

```powershell
$token = (Get-Content -Raw '_re/local-profile/test-server-state/admin-api-token.txt').Trim()
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -Uri 'http://127.0.0.1:28086/v1/status' -Headers $headers
$body = @{ text = 'Test server notice'; kind = 'notice' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:28086/v1/chat' -Headers $headers -ContentType 'application/json' -Body $body
```

Do not publish the token, private server captures or player state.
