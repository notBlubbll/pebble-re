# Pebble website API endpoints

Reverse-engineered from the installed **2026121602** Windows client
(`Pebble.exe`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`), plus
public endpoint checks made on 2026-12-16 and 2026-12-18 (the `/api/online`
shape was re-checked live on 2026-12-18).

The website base URL is the `website` field in `assets/shared-server.json`
(default `https://pebbleworlds.com`; override with `PEBBLE_WEB_URL`). Website
checks for `/api/online` were refreshed on 2026-12-18; website
requests are ordinary HTTP(S) and separate from the game socket
(`tls://pebbleworlds.com:28443` by default). In the table below, offsets are
file offsets in the installed 2026121602 `Pebble.exe`, not image-base VAs.

## Summary

| Endpoint | Method | In 2026121602 binary | Purpose |
|---|---|---|---|
| `/api/latest` | `GET` | `0x251106d` | update manifest / newest build check |
| `/api/device/start` | `POST` | `0x2510c74` | begin device-code sign-in |
| `/api/device/poll` | `GET`/`POST` | `0x2510c30` | poll device-code sign-in until approved |
| `/api/game-login` | `POST` | `0x2510ce9` | username/password sign-in and token/ticket issuance |
| `/api/game-start` | `POST` | `0x250a29f` | start-up telemetry |
| `/api/game-crash` | `POST` | `0x250a2ae` | crash report upload |
| `/api/game-report` | `POST` | `0x250a2e9` | event/report upload |
| `/api/online` | `GET` | not in client | public online-player list; used by the local proxy owner warning |

A full `/api/` string scan of the 2026121602 image finds the same seven client
endpoints above and no new website endpoint; the additional `/api/...` strings
in the image are wgpu (`/api/adapter`, `/api/buffer`, etc.), not Pebble HTTP
routes.

## Update manifest: `/api/latest`

The updater (`src/multiplayer/updater.rs`) asks the configured website for the
newest build. The live endpoint returned this JSON on 2026-12-16, when the
newest advertised build was 2026121207:

```json
{
  "platforms": {
    "macos-arm64": {
      "build": 2026121207,
      "url": "/updates/Pebble-macOS-arm64-2026121207.zip",
      "sha256": "80398ae60c430ad173d49540a32a47ef6595c710637a1dfed9b679fb367809b2",
      "size": 324307688
    },
    "windows-x64": {
      "build": 2026121207,
      "url": "/updates/Pebble-Windows-x64-2026121207.zip",
      "sha256": "f07f53a6881f5acfca61f3b3d1a787fddde363ea5e98e9516fde52616cb19dc2",
      "size": 347600520
    }
  }
}
```

In the 2026121602 client `/api/latest` is at file offset `0x251106d` and the
surrounding updater literals run from `0x2511079` (`website answered `) to
`0x2511240` (`the download is bigger than it should be`). The manifest schema
literals are still present in `.rdata`: `Latest`/`platforms` at `0x237d530`
and `Release`/`url`/`sha256`/`size` at `0x237d550`, matching the
`platforms` -> `build`/`url`/`sha256`/`size` shape above. The live endpoint was not fetched during this update, but the recorded
2026121602 manifest in [`docs/src/game/DISTRIBUTION.md`](../src/game/DISTRIBUTION.md) lists
`windows-x64` build `2026121602`, size `362624045`, SHA-256
`84C76970DBFE02B45906E79D14A4324E394FD16C4E6CE5EF6446E35208B040095`;
the `macos-arm64` archive/size/SHA-256 for 2026121602 remain UNKNOWN. The
block above is the last observed full JSON (2026121207) and must not be assumed
current.

The client treats a bad or malformed response as `update_offered` /
`the website's update details are invalid`. It downloads the archive beside
the target as `*.zip.part`, checks the advertised size and SHA-256, and expands
it with the system `C:\Windows\System32\tar.exe -xf`. `PEBBLE_WEB_URL` also
moves update checks to the configured website. `_re/legacy_web_bridge.py`
deliberately answers `/api/latest` with `404` so an old test client does not
try to update.

## Sign-in: `/api/device/start`, `/api/device/poll`, `/api/game-login`

### Device-code flow

1. `POST {website}/api/device/start`.
2. The client displays an 8-symbol code using alphabet
   `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (no `I` or `O`), shown as
   `ABCD-2345`, and opens `{website}/activate?code=<CODE>` in the browser.
3. It polls `/api/device/poll` with `Content-Type: application/json`, a stored
   `install-id`, and an idle state `{"kind":"Hung"}` until the browser approves.
4. On approval the client obtains an account credential / `pb_`-prefixed invite
   token. The final hop in the observed flow is `/api/game-login`.

`PEBBLE_NO_BROWSER` suppresses the browser launch. The exact request and
response field names for `device/start` and `device/poll` are not present as
literals in the 1602 binary, so those schemas remain unverified there. Build
2001 does carry `struct DeviceStart with 4 elements` with the fields
`deviceCode`, `userCode`, `expiresIn`, `interval` (metadata pool around file
offset `0x2E53E60`), which is the `device/start` response shape; the
`device/poll` response shape is still unverified. `_re/local_auth.py` absorbs
`device/start`, `device/poll`, `device/download` and the telemetry endpoints
locally (it never forwards to the official website). Failure strings
include:

- `That code ran out before it was approved. Start the browser sign-in again.`
- `The sign-in was cancelled`
- `Too many sign-in attempts. Try again soon.`
- `The Pebble website address is invalid.`

### Username/password flow

`POST {website}/api/game-login` with JSON containing `username`, `password`,
and optionally the `install` ID. The response shape used by the client and the
local emulator is:

```json
{"username":"Player","ticket":"pb_<64 lowercase hexadecimal digits>"}
```

The ticket becomes `hello.invite` on the game socket. Wrong credentials show
`Username or password is incorrect.`; repeated attempts can show
`Too many sign-in attempts. Try again soon.`. The device-code flow also ends at
`/api/game-login`; the exact relationship between the device response and the
final login request is not fully verified.

## Telemetry: `/api/game-start`, `/api/game-crash`, `/api/game-report`

`src/multiplayer/telemetry.rs` posts to these three endpoints on the configured
website. Visible payload/field literals include `install`, `build`,
`windows-x64`, `events`, `adapter`, `backend`, `deviceType`, `driver`, `route`,
`badRoutes`, `scale`, `startup`, `first_frame`, `handedOff`, and the `0.1.0`
version string. Reports are spooled under `pebble-reports`.

Crash handling uses a local crash note, `crash-sent.txt`, and the
`PEBBLE_HANDED_OFF` / `.failed` one-shot hand-off marker so the next process
does not re-send the same crash. The local emulator does not require any of
these telemetry endpoints.

## Online list: `/api/online`

`/api/online` is **not referenced by the 2026121602 client** (the literal is
absent from the 45,645,824-byte image; it was also absent from 2026121207). It is a public
website endpoint used by the website's `online-bar.js` and by `_re/proxy.py`'s
owner-warning poller. `GET https://pebbleworlds.com/api/online` returned JSON on
2026-12-16 and again on 2026-12-18 with this shape:

```json
{
  "online": [
    {"name": "88Fruits", "style": "plain"},
    {"name": "pebble", "style": "pebble"}
  ],
  "counts": {"online": 14, "guests": 8, "bots": 4},
  "users": 3583,
  "active": 3583,
  "latest": {"name": "roadkillr", "style": "plain"}
}
```

Live 2026-12-18 checks: `counts.online` matched the length of the `online`
array (for example 14 online / `counts.online: 14`), `online` is sorted
case-insensitively by name and uses `style` values `plain` and `pebble`,
`counts` also carries `guests` and `bots`, and `users`/`active` were equal in
the observed responses. Query strings such as `?count=1` or `?simple` are
ignored and return the same document. `GET /api/online` is the only public
website endpoint found that reports an online count; `/api/online/`,
`/api/online/count`, `/api/status`, `/api/stats` and similar paths return 404,
while `/api/session` returns website/server configuration (`serverName`,
`serverAddress`) rather than counts.

The proxy polls this endpoint immediately on connection and then every 300
seconds by default. If an `online[].name` matches the configured owner name
(case-insensitive, default `pebble`), it sends a local-only error frame to the
client:

```json
{"type":"error","message":"Owner warning: pebble is online!"}
```

The poller never forwards anything upstream. It is controlled by:

| Environment variable | Default | Meaning |
|---|---|---|
| `PEBBLE_PROXY_OWNER_WARNING` | `1` | set `0` to disable the poller |
| `PEBBLE_PROXY_OWNER_WARNING_URL` | `https://pebbleworlds.com/api/online` | online-list URL |
| `PEBBLE_PROXY_OWNER_WARNING_INTERVAL` | `300` | poll interval in seconds |
| `PEBBLE_PROXY_OWNER_WARNING_TIMEOUT` | `10` | HTTP timeout in seconds |
| `PEBBLE_PROXY_OWNER_NAME` | `pebble` | account name to watch for |

## Local server online-count API

Our local server implementations expose the same online-count information:

- **C# `znw_pb-server` admin API** (loopback, bearer token from
  `runtime/<profile>/admin-api-token.txt`):
  - `GET /v1/status` → `{"players": ["test"], "online": 1}`
  - `GET /v1/online` (alias `GET /api/online`) → official-compatible document:
    ```json
    {
      "online": [{"name": "test", "style": "pebble"}],
      "counts": {"online": 1, "guests": 0, "bots": 0},
      "users": 12,
      "active": 12,
      "latest": {"name": "test", "style": "pebble"}
    }
    ```
    `online` is sorted case-insensitively and includes only joined sessions;
    `counts.online` is its length; `guests` and `bots` are `0` (the server has
    no separate guest/bot pool); `users` and `active` are counts from
    `dbo.players`; `latest` is the newest `dbo.players` row by `first_seen`.
  - `POST /v1/chat` remains the local chat/notice control.
- **Python `_re/server.py` admin API** (loopback, bearer token from
  `PEBBLE_ADMIN_API_PORT` / `PEBBLE_ADMIN_API_TOKEN_FILE`):
  - `GET /v1/status` → `{"players": [...], "online": N}`
  - `GET /v1/online` (alias `GET /api/online`) → the same official-compatible
    shape; `users`/`active` count local `player*.json` state files and
    `latest` is best-effort when the newest player is online.
  - `POST /v1/chat` remains unchanged.
- **`_re/local_auth.py` website API** (`http://127.0.0.1:28081`):
  - `POST /api/game-login` (guest or optional SQLite password accounts).
  - `GET /api/online` returns the official-compatible document. By default it
    is empty (`online: []`, zero counts); set `PEBBLE_ONLINE_URL` (for example
    `http://127.0.0.1:28086/v1/online`) and
    `PEBBLE_ADMIN_API_TOKEN_FILE` to bridge it to a local game server's admin
    API.
  - It does not implement device-code or telemetry endpoints.
- **`_re/legacy_web_bridge.py`** forwards `/api/game-login`,
  `/api/device/start`, `/api/device/poll`, `/api/game-start`,
  `/api/game-crash`, `/api/game-report` and `/api/online` to the official
  website over HTTPS, and returns `404` for `/api/latest`.
- `_re/server.py` is a game-protocol emulator; it does not validate website
  tickets on the socket and does not serve website `/api/` endpoints directly
  (use its admin API or `_re/local_auth.py`).

## Open / unverified

- Exact JSON schemas and headers for `/api/device/start` and
  `/api/device/poll`.
- Exact official `/api/game-login` error/response fields beyond
  `username`/`ticket` (the local implementation matches the observed client
  contract).
- Whether the client sends any authentication header on telemetry endpoints,
  and the exact event/report payloads.
- The current `/api/latest` manifest for build 2026121602 (JSON, per-platform
  sizes and SHA-256 values); only the 2026-12-16 manifest for 2026121207 was
  observed.
- Stability and rate limits of `/api/online`; its response fields above are
  observed, not documented by the operator.
