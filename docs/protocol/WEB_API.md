# Client web API

The HTTP surface the Pebble client talks to besides the game socket. Every
route is on the **web base** (`https://pebbleworlds.com` by default,
`PEBBLE_WEB_URL` overrides it), so a private deployment redirects the whole
family with one environment variable. Derived from build `2026122103`
(SHA-256 `3781888a...`); VAs are in that image.

Nothing here is forwarded to the official website. Our two servers answer the
same shapes and keep the diagnostic records:

- **C#** `ZnwPbServer` - `WebApi` (loopback, `webApiPort` in
  `profiles/*.json`, default `28081`) stores records in T-SQL table
  `dbo.client_telemetry`; `GET /v1/telemetry` on the admin API reads them.
- **Python** `_re/local_auth.py` - the dev front end on `28081` stores records
  in sqlite table `telemetry` (plus a JSONL mirror); `GET /v1/telemetry` on the
  same listener reads them.

## Routes

| method | path | request body | response the client parses | trigger / what the client does | recorded |
|---|---|---|---|---|---|
| POST | `/api/device/start` (`0x142e3c425`) | `{"install": "<install id>"}` | `{"deviceCode","userCode","expiresIn","interval"}` (`deviceCode userCode expiresIn interval`) | browser sign-in starts; the client opens `<web>/activate?code=<userCode>` and polls | no |
| POST | `/api/device/poll` (`0x142e3c3e1`) | `{"deviceCode": "<code>", "wait": <secs>}` | state object: `pending`, `approved`, `expired`, `slow_down`, `denied`, `approval_received` | repeats until approved/denied/expired, backs off on `slow_down` | no |
| POST | `/api/device/download` (`0x142e3c570`) | `{"downloadToken": "<token>", "install": "<id>"}` | `{"username","ticket"}` (`WebAccount`) | after approval; then connects to the game server | no |
| POST | `/api/game-login` (`0x142e3c584`) | `{"username","password"}` | `{"username","ticket"}` (`WebAccount`) | the sign-in form; then connects to the game server | no |
| POST | `/api/startup/v1` (`0x142e3c471`) | startup record: `install`, `build`, `platform`, `events`, `version`, graphics facts (`adapter backend deviceType driver route badRoutes scale startup first_frame handedOff`) | `200` clears the queue (anything else retries) | every start; queued in `startup-queue/`, retried | **yes** |
| POST | `/api/game-start` (`0x142e34ad1`) | event record: `install`, `build`, `platform`, `events` | none (`204`) | first frame; spooled from `pebble-reports/` | **yes** |
| POST | `/api/game-crash` (`0x142e34ae0`) | event record + the crash note | none (`204`) | after a crash (`crash.txt`, `crash-sent.txt`) | **yes** |
| POST | `/api/game-report` (`0x142e34b39`) | event record | none (`204`) | a manual report | **yes** |
| GET | `/api/latest` (`0x142e3c97a`) | - | `{"platforms": {"<platform>": {"build","url","sha256","size"}}}` (`Latest platforms Release url sha256 size`) | update check; a newer `windows-x64` build is downloaded, verified and unpacked | no |

`platform` is `windows-x64`; the version string is `0.1.0`.

## Seen from a real client (2026-12-22)

A real 2103 client (`3781888a...`) was driven against our own C# and Python
stacks. Only two of the nine routes were actually called:

| route | observed | notes |
|---|---|---|
| `GET /api/latest` | yes, every start (UA `ureq/3.6.0`) | no body |
| `POST /api/game-login` | yes, 82-byte body `{"username":..., "password":...}` | after it the client sent `hello` and joined the world on both stacks |
| `POST /api/startup/v1` | **no** | the writer runs only on the updater's resume handoff, not on an ordinary start |
| `POST /api/game-start` | **no** | `pebble-reports/` was never created |
| `POST /api/game-crash` | **no** | a real crash wrote `crash.txt` but posted nothing |
| `POST /api/game-report` | **no** | the `Report` button lives in the private-message inbox |
| `POST /api/device/start|poll|download` | **no** | the sign-in screen kept the password form even with `PEBBLE_BROWSER_LOGIN=1` |

Two consequences encoded in the servers:

- `/api/startup/v1` must be answered **200**, not 204: the client clears its
  queue only when the status is `0xc8` (`0x141330290`). The other three
  telemetry routes take 204.
- A startup record is only written when the updater's resume marker is present
  (`0x1411a7b90` compares a `PEBBLE_*` value with `--resume`); a plain launch
  never queues one. Full evidence: `.opencode-findings/2103/telemetry-live.md`.

### Answering "nothing newer"

The updater looks the `windows-x64` entry up in `platforms` and does nothing
when it is absent, so both servers answer `{"platforms": {}}` (never `[]` -
`platforms` is a map).

### Not HTTP

- Browser links (opened by the user's browser, never by the client's HTTP
  stack): `https://<web>/activate?code=<CODE>` (`src/multiplayer/shared_chests.rs`),
  `https://<web>/shop`, `https://ko-fi.com/pebblegamer`, `.../tiers`.
  `PEBBLE_NO_BROWSER` / `PEBBLE_BROWSER_LOGIN=0` suppress the launch.
- Socket verbs on the game connection - `get_market`, `gallery`,
  `get_auction`, `auction_order`, `claim_player_head`, `find_bottle`,
  `receive_bottle`, ... (command-name table `0x142e2b560`) - and the Hub
  portal rotation feed. These are not web routes.
- Local files, not HTTP: `assets/shared-server.json` (server advertisement:
  `name`/`address`/`website`/`build`), `gpu.txt`, `startup.txt`, `crash.txt`,
  `crash-sent.txt`, `installed.txt`, `portable.txt`, `startup-queue/`,
  `pebble-reports/`, `multiplayer/install-id`.

## Redaction

Applied before a record reaches any store, at any depth of the JSON:

| kept | masked to `<redacted>` |
|---|---|
| `install` / `install_id` (names an install, not a person), `build`, `platform`, `version`, `events`, `adapter`, `backend`, `deviceType`, `driver`, `route`, `badRoutes`, `scale`, `startup`, `first_frame`, `handedOff`, `username` (copied to the `account` column, not stored in the payload twice) | `password`, `ticket`, `token`, `reconnect`, `deviceCode`, `userCode`, `authorization`, `cookie`, `session`, `secret` |

- Sign-in requests (`/api/device/*`, `/api/game-login`) are **never recorded**.
- A non-JSON body is kept as bounded text (4096 chars) under `{"text": ...}`.
- Bodies are capped at 256 KiB.

## Storage

| server | table | columns |
|---|---|---|
| C# (`sql/schema.sql`, migration 3) | `dbo.client_telemetry` | `id` identity, `route`, `account`, `install_id`, `build`, `platform`, `payload` (JSON), `received_at` UTC |
| Python (`_re/local_auth.py`) | sqlite `telemetry` in `$ZNW_TELEMETRY_DB`, else `$PEBBLE_ACCOUNT_DB`, else `<telemetry dir>/telemetry.sqlite3` | `id`, `route`, `account`, `install_id`, `build`, `platform`, `payload`, `received_at` UTC |

The JSONL mirror (`telemetry-YYYYMMDD.log`) is still written by the Python
listener for humans; sqlite is the queryable store.

## Querying

```
GET /v1/telemetry?limit=50&since=2026-12-22T00:00:00Z&route=/api/game-crash
-> {"entries":[{"id","route","account","install","build","platform","payload","received_at"}],
    "count": <returned>, "total": <matching rows>, "limit": ..., "since": ..., "route": ...}
```

`limit` is clamped to 1..1000 (default 50), entries are newest first, `since`
is compared against `received_at`, `route` is an exact path match.

The C# admin API listens on `adminApiPort` (`28086` dev) with the bearer token
from `runtime/<profile>/admin-api-token.txt`; the Python listener serves
`/v1/telemetry` on its own web port for loopback clients only.
