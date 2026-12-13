# Experimental local server API

The optional control API is separate from the local login API. It binds only to
`127.0.0.1`, is disabled by default, rejects browser-origin requests and requires
an `Authorization: Bearer <token>` header. Set `PEBBLE_ADMIN_API_PORT` and
`PEBBLE_ADMIN_API_TOKEN_FILE` before starting `_re/server.py`. The token file
must contain at least 32 printable ASCII characters; keep it private. This is
local testing tooling, not a hardened public API. Other programs running as the
same OS user may be able to read the token file. Chat payloads sent to clients
are recorded in the private game-server capture logs.

- `GET /v1/status`: names of currently joined local players.
- `POST /v1/chat`: JSON `{ "text": "...", "kind": "notice" }` sends the
  captured senderless `error` packet. It displays as an error, not necessarily
  normal chat. `kind` defaults to `notice`.
- `kind: "chat"`: send a global chat message with an empty synthetic sender
  name. Optional `style` is `plain` (default), `gold`, or `pebble`; other colors
  have not been established. The user reported targeted empty-name style tests
  visible in a 1207 client; exact color and punctuation remain unverified. The
  `from` field remains present, so this is not senderless.
- `kind: "senderless"`: test a `styled_chat` packet with `from` omitted. A
  `player` name is required to limit this unverified experiment to one client.
  **The client may reject the packet or disconnect.** This is not known to be
  a valid official packet.

Optional `player` targets one joined local player by name; otherwise `notice`
and `chat` are sent to all joined players. Responses report `sent`, the number
of sockets written to, and never claim the client rendered the message.

Example for the shared local test server (run from the project root):

```powershell
$token = (Get-Content -Raw '_re/local-profile/test-server-state/admin-api-token.txt').Trim()
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod -Uri 'http://127.0.0.1:28086/v1/status' -Headers $headers
$body = @{ text = 'Test server notice'; kind = 'notice' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:28086/v1/chat' -Headers $headers -ContentType 'application/json' -Body $body
```

Do not publish the token, private server captures or player state.
