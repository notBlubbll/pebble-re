# Login and authentication

## Local login: current implementation

The client uses separate settings for the game socket and the website:

| Setting | Local test value | Purpose |
|---|---|---|
| `PEBBLE_SERVER` | `127.0.0.1:28444` | Game protocol socket |
| `PEBBLE_WEB_URL` | `http://127.0.0.1:28081` | Website login API |
| `PEBBLE_SAVES` | `_re/local-profile` (absolute path) | Separate client save/account root |
| `PEBBLE_BROWSER_LOGIN` | `0` | Use password UI, not browser/device flow |
| `PEBBLE_GPU` | `dx12` | Choose the DX12 graphics backend |
| `PEBBLE_SERVER_NAME` | `Pebble custom` | Title-screen label for the local server |

Setting `PEBBLE_SERVER` alone does **not** redirect website authentication. The
real-server proxy intentionally uses the official website; the local server must
set both addresses to loopback. `_re/start_local.ps1` configures these separately
and launches the client through the modded memory-patch launcher by default (use
`-NoMods` for a raw client). It keeps a precautionary backup of the real account
files and requires an explicit `-AllowSharedProfile` before launching the client.
To run only the services, use `_re/start_local.ps1 -NoGame`; use different ports
from the real-server proxy. `PEBBLE_STATE_DIR` can separately redirect
emulator-side progress and edits. See
[`mods/clientside/LAUNCHING.md`](../../mods/clientside/LAUNCHING.md) for manual
launch commands.

The password UI sends `POST /api/game-login` with `username`, `password`, and
optionally the `install` ID. The endpoint in `_re/local_auth.py` listens only on
`127.0.0.1`, does not log passwords, and returns:

```json
{"username":"OfflineTest","ticket":"pb_<64 lowercase hexadecimal digits>"}
```

By default `_re/start_local.ps1` starts both services with the same private
`PEBBLE_ACCOUNT_DB` SQLite database. The first login with a new username creates a
local account; later logins require its password. Passwords are salted and hashed
with scrypt; short-lived login tickets are single-use, and reconnect tokens rotate.
The database contains password hashes and token digests and must remain private.
Account creation is automatic, so reserve the intended admin names first; there is
no recovery or password-change UI yet. This account service is for loopback use,
not public deployment. Never use an official password. Device-code endpoints are
not implemented. Build `2026121207` has signed in to this mode using a fresh
local profile; password rejection and token rotation also have automated tests.
The installed build `2026121602` has not been run or signed in during this revision
(static verification only).

To retain the older **unauthenticated** test mode, start with `-GuestMode`, or run
both services directly without `PEBBLE_ACCOUNT_DB`; any valid name is then accepted
without checking the password. `-GameOnly` connects to the services already running
and does not change their authentication mode. Both services must use the same
database for password-protected mode. The client uses its login ticket as
`hello.invite`; the game server validates it and returns a reconnect token in
`welcome` when secure mode is active.
The client stores its account and install ID in `<PEBBLE_SAVES>/multiplayer`.
The **“Continue as” username is remembered client-side**, in an
`account-<digest>.json` file containing `name` and a reconnect `token`. The
token is a credential and must stay private; the account file does not contain
the password. With no `PEBBLE_SAVES` override, the default Windows location is
`%APPDATA%\Pebble\multiplayer`. Each separately configured save root has its own
remembered accounts. The game server still receives the username on connection
and the local emulator uses it to select guest progress; client-side storage
does not mean the username is hidden from the server.

Local test profiles under `_re/local-profile/` are Git-ignored. Keep account
files, captures, progress and tokens private.

**Observed:** build `2026121206` successfully signed in with a synthetic account,
connected to an isolated local server, and wrote the account and settings under the
test save root. The server acknowledged progress saves and block edits. No complete
network trace was made to prove the absence of every possible external request.
Build `2026121207` also connected to the local server with separate test save
roots; each root has its own account file with `name` and `token` fields. This
does not prove isolation of every possible client write or network request.

Build `2026121602` has now been run live against the local loopback server:
guest-mode sign-in with `femboix` and `femboi` both succeeded (separate player
ids and home seeds), and **Switch account** worked by signing in with the second
username. The client overwrote its active `account-<digest>.json` with the newly
selected name/token, so the menu's remembered login is effectively one active
account at a time; older account files in the same save root are left behind but
not offered as a selector. Local test profiles remain Git-ignored.

The save-root `settings.json` also contains `skip_multiplayer_notice` (boolean);
the local test profile was set to `true` and the client then skipped the
multiplayer notice. The checked “Remember me” flow writes the account file.

## Earlier binary research

The older detailed address tables below target `Pebble.exe` SHA256
`5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`.
Addresses are image-base VAs (`ImageBase = 0x140000000`) and do not apply unchanged
to the newer builds.

## Build 2026121602 status

The installed build is `2026121602` (`D:\Users\Administrator\AppData\Local\Programs\Pebble\Pebble.exe`,
SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`,
45,645,824 bytes, image base `0x140000000`). It has now been run live with the
modded launcher against the local server: password/guest sign-in, account
switching, `hello`/`welcome`, Hall/Home joins, progress saves and the
chat-notice greeting all worked. The older address tables elsewhere in this
document were not re-derived for 1602 and remain historical.

Verified changes relevant to the command/chat path (from the 2026121602 analysis reports):

| anchor | 1207 | 2026121602 |
|---|---:|---:|
| dispatcher entry | `0x1400685E0` | `0x14006CF30` |
| dispatcher function range | `0x1400685E0`-`0x140073D0D` | `0x14006CF30`-`0x14006F1B1` (split; neighbours are separate helpers) |
| chat submit cluster (`chat.slash_hook`) | `0x140038E0F` | `0x14003FB58` |
| `chat.slash_target` | `0x14003B7A3` | `0x1400416A9` |
| client connection-state field | `0x39C8` | `0x8328` |

The 1602 dispatcher now uses length-indexed jump tables, which is why the older
contiguous patterns no longer match, and the 1207 string
`That command is unavailable in this session.` is absent from 1602 (the generic
fallback now prints `Unknown command: /<cmd>.`).

**UNKNOWN addresses for 2026121602:** the sign-in, account-persistence,
device-login and multiplayer-client addresses in this document
(`/api/game-login`, `/api/device/*`, `account-*.json`, `hello`/`welcome`
handling) have not been re-derived from a 1602 report. They remain historical
1207-era addresses and must not be assumed to apply to 1602, although the
observable login/account behavior above is verified live. Client struct fields
did move substantially between builds (the verified connection-state example
above), so login-related field offsets should also be re-derived rather than
reused. No new login offsets are claimed here.

## Method (and a caveat)

Evidence in this document comes from three places:

- The shipped binary: PE section/`.pdata` tables plus x86-64 RIP-relative string
  cross-references (Capstone 5.0.7), so every address below is a real instruction or
  data address.
- Wire captures already in this repo (`_re/captures/`).
- Files the client wrote under `%APPDATA%\Pebble` on this machine.

Binary Ninja headless decompilation was **not available in this session**: every
`tools.bn.open` attempt failed with `Binary Ninja server did not start` (the bn plugin
log shows the bundled `bn_server.py` child exiting right after `opening ... Pebble.exe`).
So there are no HLIL listings here. Function boundaries come from the PE exception
directory (`.pdata`, 45 787 entries), function labels are descriptive and invented for
this document, and nothing was renamed in the binary.

## Flow at a glance

```
website (pebbleworlds.com)                      game server (TCP/TLS)
  /api/device/start  ── code ──┐                   hello {name, invite|reconnect, build}
  /activate?code=ABCD-2345    │                        │
  /api/device/poll  ── token ─┤                   welcome {player, reconnect, home_*}
  /api/game-login  ── token ──┘                        │
        │                                        (client reconnects with the last
        v                                         reconnect token, forever)
  %APPDATA%\Pebble\multiplayer\account-<sha256>.json
```

The website issues credentials; the game socket only speaks `hello`/`welcome`.

---

## 1. Credentials on disk

For executable SHA256 `7749e10c25cd3f271e0388af6e32d9b91c95db97cbbcf4f077e4b72f370a7dca`,
static analysis identifies `PEBBLE_SAVES` as the account/save root override;
otherwise the client uses `%APPDATA%\Pebble`. Its local password-login request
has `username`, `password`, and optionally `install`; a successful response has
`username` and a `ticket` of `pb_` plus 64 hex digits. HTTP is accepted for literal
loopback hosts. See the earlier-build evidence in
the save-root resolver at `0x1411302a0`, login function at `0x140b84320`, and
URL validator at `0x140b83b80`. These three addresses were not re-derived for the
installed build `2026121602`; see the build status above.
In a real build-2026121206 client, synthetic guest login succeeded and its account,
install ID, and settings were written under the `PEBBLE_SAVES` test root. Build
2026121207 has also connected with accounts stored in separate test roots; other
possible client writes remain unverified.

### 1.1 Account files

Observed on this machine (2026-12-12/13):

```
%APPDATA%\Pebble\multiplayer\account-<64 hex>.json      (93 bytes each)
%APPDATA%\Pebble\multiplayer\install-id                 (32 bytes)
```

Two account files existed side by side for the same player; example shape:

```json
{"name":"Player","token":"<64 hex>"}
```

(`token` is a 64-character lowercase hex string; the value is omitted here on purpose.
The two files have different tokens and different file-name digests.)

What is proven about the file name:

- It is the literal `account-` + 64 hex + `.json`.
- Two files for the *same* `name` coexist with different digests, so the digest is not a
  hash of the account name. What exactly is hashed (token, invite, server-issued id, …)
  is **unverified**; sha256 over the token text, the hex-decoded token, `pb_`+token and
  name+token did not reproduce either digest.

Binary literals involved (exact VAs in the merged string pool):

| literal | VA | reference |
|---|---|---|
| `account-` | `0x142135ca1` | no direct code xref resolved |
| `.json` (follows `account-` in the pool) | `0x142135cab` | no direct code xref resolved |
| `multiplayer` | `0x142134421` | `0x140b11493` in function `0x140b11460` |
| `install-id` | `0x142137c3e` | `0x140b114ba` in function `0x140b11460` |

Function `0x140b11460`–`0x140b11c0d` is the account/install-id persistence area: it is
the only code that references `install-id`, and it also references `multiplayer`.
It is called from `0x140736ea0` (sign-in orchestration, calls `/api/game-login` too),
`0x14073da40` (device sign-in orchestration), `0x1407405c0` and `0x1400de400`.
The `account-`/`.json` literals having no resolved xref means the final path assembly
was not located statically; treat that detail as **unverified**.

### 1.2 `install-id`

- 32 lowercase hex characters, written at `%APPDATA%\Pebble\multiplayer\install-id`.
- It is the value sent to the game server as
  `{"type":"client_info","install":"<32 hex>","platform":"windows-x64"}`
  (`_re/captures/handshake.log:51`). The file content and that field are byte-identical
  on this machine (value not repeated here).
- `install-id` mtime: 2026-12-12 20:59:05.

### 1.3 What is *not* on disk

`%APPDATA%\Pebble\settings.json` has no remember-me/login key (it is graphics, audio,
character and chat settings only). Sign-in persistence lives entirely in the
`multiplayer/account-*.json` files.

### 1.4 Reconnect persistence (observation that contradicts "memory only")

The `token` saved in an account file is exactly the `reconnect` value the client sends
in `hello`. Concretely:

- `_re/captures/server-20261213-001532.log:41-42` (00:22:08.947) records
  `hello ... "reconnect":"168a…"` answered by
  `welcome ... "reconnect":"4ff3…"`.
- `account-e85b…5265.json` contains that same `4ff3…` token and was written at
  00:22:08.987, 40 ms after the `welcome` line.
- `_re/captures/handshake.log:6-7` shows the first-login case instead:
  `invite` is set and `reconnect` is `null`; the `welcome` then returns a reconnect token.

So the reconnect token is at minimum kept in memory to be reused, and on this machine it
was also written back to the account file (the capture server generates a fresh random
reconnect per `welcome` — `_re/server.py:105-108` — so the equality cannot be a
coincidence). Whether the write-back only happens with "Remember me" enabled is
**unverified**.

---

## 2. Website sign-in (device-code flow)

All of this is plain HTTPS to the configured website (`https://pebbleworlds.com` by
default, `docs/protocol/PROTOCOL.md:10-17`), separate from the game socket.

### 2.1 Endpoints and literals

| literal | VA | referenced from |
|---|---|---|
| `http` | `0x142137c48` | `0x140a4f030` (device-login `0x140a4e890`) |
| `https` | `0x142137c4c` | `0x140a4f004` (device-login), `0x140b12ae8` (activate `0x140b12870`) |
| `/api/device/poll` | `0x142137c51` | `0x140a4f615` (device-login) |
| `/api/device/start` | `0x142137c95` | `0x140a4ea42` (device-login) |
| `/activate?code=` | `0x142137c84` | no exact-start xref resolved; the fragment sits in the same pool the activate functions read |
| `/api/game-login` | `0x142137d0a` | `0x140b13339` (game-login `0x140b13010`) |
| `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` | `0x142130f37` | 16 references in device-login (`0x140a4ecc1` first) |
| `ABCD-2345` | `0x141f25441` | inside the UI example string below |

Several UI fragments sit contiguously in the pool around `0x141f25401`
(`Waiting for you to approve it`, `Can't reach the server right now.`):

```
ABCD-2345   https://pebbleworlds.com/activate?code=ABCD-2345
```

with exact substrings `ABCD-2345` at `0x141f25441`, `https` at `0x141f2544a`,
`pebbleworlds.com` at `0x141f25452`, `/activate?code=` at `0x141f25462`.
Function `0x140152150` references the `pebbleworlds.com` (`0x1401521c9`) and
`/activate?code=` (`0x1401521be`) substrings.

### 2.2 Sequence (steps 2 and 4 partly inferred)

1. `POST {website}/api/device/start` (literal ref `0x140a4ea42`).
2. The response carries a code to show the user. Field names such as `device_code`,
   `user_code`, `expires_in` or `verification_uri` do **not** occur in the binary, so
   the exact JSON schema is **unverified**.
3. The client displays the code and opens
   `{website}/activate?code=<code>` in the browser (`https`/`http` selection at
   `0x140a4f004`/`0x140a4f030`).
4. `GET/POST {website}/api/device/poll` (`0x140a4f615`) until the browser approves.
5. On approval the client obtains an account credential. The relationship between
   the device flow and `/api/game-login` remains unverified for this older build.
6. The saved credential has `{name, token}` form in `account-<digest>.json` (§1.1).

`/api/game-login` is also used for classic username/password sign-in: the account UI
asks `Enter your Pebble username.` / `Enter your password.`
(refs `0x140282e3d`, `0x140282eb1` in `0x14027e890`) and errors with
`Username or password is incorrect.` (`0x14213444a`, ref `0x140b13708` in game-login,
also `0x140ab3e71` in `0x140ab1430`).

### 2.3 Code format

- Alphabet: `ABCDEFGHJKLMNPQRSTUVWXYZ23456789` (32 symbols, no `I` and no `O`),
  `0x142130f37`, heavily referenced in the device-login function.
- Displayed form is 8 symbols grouped 4-4 with a dash: `ABCD-2345`
  (`0x141f25441`, and the activate URL example above).

### 2.4 Environment switches

| variable | VA | behavior |
|---|---|---|
| `PEBBLE_BROWSER_LOGIN` | `0x141f29430` | read at `0x14029a1d2` in `0x140299f20`; only the value `1` (length 1, byte `0x31`) enables it (`0x14029a201`, `0x14029a218`) |
| `PEBBLE_NO_BROWSER` | `0x142137cd0` | read at `0x140a4f0cb` (device-login) and `0x140b1279c` (helper `0x140b12790`); when present the client does not launch a browser |

The browser sign-in runs on a thread named `pebble-browser-sign-in`
(`0x142135540`, referenced at `0x140ac55c2` in `0x140ac53a0`). A second env literal,
`PEBBLE_BROWSER_INPUT_SOCKET` (`0x142137e68`), is read by the multiplayer client
(`0x1402b5903`) and by `0x140b15590` (`0x140b15595`).

### 2.5 Failure strings

| string | VA | referenced from |
|---|---|---|
| `Waiting for you to approve it` | `0x141f25401` | UI pool (no exact-start xref resolved) |
| `That code ran out before it was approved. Start the browser sign-in again.` | `0x14212b8d8` | `0x140a4fd05`, `0x140a4fe3d` (device-login) |
| `The sign-in was cancelled` | `0x14212b922` | `0x140a4fea3` (device-login) |
| `Too many sign-in attempts. Try again soon.` | `0x142137ca6` | `0x140a4ebf5` (device-login), `0x140b13711` (game-login) |
| `The Pebble website address is invalid.` | `0x142137ce4` | `0x140b1298a` (activate `0x140b12870`), `0x140b12f3e` (activate `0x140b12cb0`) |

The website base URL is not hard-coded in these paths: it comes from
`assets/shared-server.json` and can be overridden by `PEBBLE_WEB_URL`, `PEBBLE_SERVER`
and `PEBBLE_SERVER_NAME` through the resolver at `0x140ad9b70` (`docs/protocol/PROTOCOL.md:15-17`).

---

## 3. From token to `hello`

### 3.1 `hello` schema

Wire shape (`docs/protocol/PROTOCOL.md:40-43`, sanitized from `_re/captures/handshake.log:6`):

```json
{"type":"hello","version":4,"name":"Player","invite":"pb_<64 hex>","reconnect":null,"build":2026121204}
```

That capture is from an older build. The `build` value sent by the installed
`2026121602` client is not verified in this document.

The serde tag table for the client message enum starts at `0x14212c09c`:
`hello version invite reconnect build join list_realms …`. Code references:
`0x140a54f24` (table start) in `0x140a54ec0`–`0x140a597e2`, `0x140a54f90` (`invite`
field, `0x14212c0a8`) and `0x140a54fb4` (`reconnect` field, `0x14212c0ae`).

### 3.2 `invite`

- Captured value: `pb_` + exactly 64 hex characters (67 chars total).
- The `pb_` literal is at `0x142137ce1` in the binary's string pool. No code reference
  to it was resolved, so whether the client *builds* `pb_`+token or receives the
  complete invite from the website is **unverified**.
- Account tokens are bare 64-hex strings (no `pb_`). The arithmetic is consistent with
  `invite = "pb_" + token`, but no capture shows both values in one session, so that
  identity is **unverified**.
- All post-login `hello` frames in the captures use `invite: null` and a `reconnect`
  value instead (e.g. `_re/captures/server-20261212-234903.log:29`,
  `_re/captures/server-20261212-231811.log:20`).

### 3.3 `reconnect`

- Issued by the server in `welcome` (`_re/captures/handshake.log:7`).
- The client sends the newest one in every subsequent `hello` and the server returns a
  fresh one in every `welcome`; the client follows the rotation:
  `server-20261212-234903.log:29-30` then `:8377-8378`.
- Welcome handling lives in `0x140b58e00`–`0x140b5a72e`; it references the `reconnect`
  field-name blob `0x142148645` at `0x140b59ce0` and `0x140b5a33b`.

### 3.4 Retry loop, rejection, no invite fallback

- Rapid repeated reconnects are visible in the captures, e.g.
  `server-20261212-234203.log` lines 5, 32, 61, 91, 124, 152 (23:45:57 → 23:46:28:
  six `hello`/`welcome` exchanges, each reusing the previous `welcome` reconnect).
- Rejection surface: `reconnect credentials were not accepted` /
  `Sign in again to join Pebble.` at `0x141f28f1f`, referenced at `0x1402a406b` in
  the multiplayer client `0x140299f20`–`0x1402c1496`.
- No invite fallback exists in the captured behavior: after the first successful login
  every retry `hello` has `invite: null` and only `reconnect`. If the server rejects it,
  the client can only ask the user to sign in again. Whether it also retries with the
  same rejected token is **unverified** (the retry loop was captured only against a
  server that accepted).

---

## 4. Sign-in UI

String pool `0x141f292e0`-ish in the account UI, plus the `Remember me` widget:

| UI string | VA | referenced from |
|---|---|---|
| `Remember me` | `0x1421354f1` | `0x140ac4d62`, `0x140ac4db3` in `0x140ac2e80` |
| `Signing in as ` | `0x141f292e6` | no exact-start xref resolved |
| `Play as ` | `0x141f292f7` | no exact-start xref resolved |
| `Switch account` | `0x141f29301` | `0x140282081` in `0x14027e890` |
| `Forget login` | `0x141f2930f` | `0x140282414` in `0x14027e890` |
| `Could not remove the saved sign-in.` | `0x141f2931b` | `0x1402824a7` in `0x14027e890` |
| `signin_shown` | `0x141f292ba` | `0x14027f38e` in `0x14027e890` |
| `signin_ok` | `0x141f2939b` | `0x14029a11f` in `0x140299f20` |
| `signin_failed` | `0x141f293a4` | `0x14029a191` in `0x140299f20` |
| `Enter your Pebble username.` … `Signing in…` … `Enter your password.` | `0x141f293c4`, `0x141f293ec` | `0x140282e3d`, `0x140282eb1` in `0x14027e890` |

`src/multiplayer.rs` is the panic site sitting next to the `signin_ok`/`signin_failed`
strings (`_re/extracted/panic_anchors.txt:265-266`), i.e. the sign-in UI lives in that
module.

---

## 5. Code map

### 5.1 Recovered source modules (`_re/extracted/source_modules.txt`)

| module | line | relevance |
|---|---|---|
| `src/multiplayer.rs` | 504 | sign-in UI/state (`signin_*`, `Remember me`) |
| `src/multiplayer/web_account.rs` | 545 | website account/device login (panic anchor `0x02129e08`, `_re/extracted/panic_anchors.txt:787-788`) |
| `src/multiplayer/resume.rs` | 530 | reconnect/resume path (name only; function not identified) |
| `src/multiplayer/client.rs` | 505 | socket client |
| `src/multiplayer/wire.rs` | 546 | protocol messages (`hello`/`welcome` serde) |
| `src/multiplayer/profile_reset.rs` | 524 | `Your website login stays.` reset text |
| `src/multiplayer/realms.rs` | 527 | realm state after login |

There is no `src/` tree in this repo; these names are recovered from panic-location
strings embedded in the binary.

### 5.2 Functions identified by string xrefs

Labels are descriptive only. Ranges are `.pdata` records.

| range | label | key evidence |
|---|---|---|
| `0x140a4e890`–`0x140a5008e` | device-code sign-in | `/api/device/start` `0x140a4ea42`, `/api/device/poll` `0x140a4f615`, `http`/`https` `0x140a4f030`/`0x140a4f004`, `PEBBLE_NO_BROWSER` `0x140a4f0cb`, code alphabet `0x140a4ecc1`, expiry/cancel messages |
| `0x140b13010`–`0x140b13a87` | username/password + `/api/game-login` | `/api/game-login` `0x140b13339`, `usernameticket` `0x140b130fa`, wrong-password error `0x140b13708`, rate-limit `0x140b13711` |
| `0x140b11460`–`0x140b11c0d` | account/install-id persistence | `multiplayer` `0x140b11493`, `install-id` `0x140b114ba` |
| `0x140b12790`–`0x140b127ed` | `PEBBLE_NO_BROWSER` helper | `0x140b1279c`, env call `0x141e07a90` |
| `0x140b12870`–`0x140b12ca9` | activate URL/host | `https` `0x140b12ae8`, `http` `0x140b12b07`, invalid-website error `0x140b1298a` |
| `0x140b12cb0`–`0x140b1300a` | activate request/response | invalid-website error `0x140b12f3e` |
| `0x140ac53a0`–`0x140ac590e` | browser sign-in thread | calls `0x140b12870` at `0x140ac53c6`; thread name `0x142135540` at `0x140ac55c2` |
| `0x140ac2e80`–`0x140ac50c2` | `Remember me` checkbox UI | `0x140ac4d62`, `0x140ac4db3` |
| `0x14027e890`–`0x14028366f` | sign-in / account UI | `Switch account` `0x140282081`, `Forget login` `0x140282414`, remove error `0x1402824a7`, username/password prompts, `signin_shown`; calls `0x140ac2e80` (`0x140282b09`, `0x140282b95`), `0x140b12790` (`0x140282617`), `0x140ac53a0` (`0x140281dec`) |
| `0x140299f20`–`0x1402c1496` | multiplayer client/session | `PEBBLE_BROWSER_LOGIN` `0x14029a1d2`, `signin_ok` `0x14029a11f`, `signin_failed` `0x14029a191`, reconnect-rejected `0x1402a406b`, `PEBBLE_BROWSER_INPUT_SOCKET` `0x1402b5903` |
| `0x140a54ec0`–`0x140a597e2` | wire serde helper | hello tag table `0x140a54f24`, `invite` `0x140a54f90`, `reconnect` `0x140a54fb4` |
| `0x140b58e00`–`0x140b5a72e` | `welcome` handling | `reconnect` field-name blob refs `0x140b59ce0`, `0x140b5a33b` |
| `0x140736ea0`–`0x140737dfa` | sign-in orchestration | calls `0x140b13010` (`0x140736f2b`) and `0x140b11460` (`0x140736efc`) |
| `0x14073da40`–`0x14073dbce` | device sign-in orchestration | calls `0x140a4e890` (`0x14073da96`) and `0x140b11460` (`0x14073da66`) |
| `0x140152150`–`0x140152395` | activate-URL UI/help | `pebbleworlds.com` `0x1401521c9`, `/activate?code=` `0x1401521be` |

---

## 6. Private server vs website

### Stays on the website (`https://pebbleworlds.com`, overridable with `PEBBLE_WEB_URL`)

- Device authorization: `/api/device/start`, the `/activate?code=…` page, `/api/device/poll`.
- Credential check and session/token issuance: `/api/game-login`.
- Account management (display name, token lifetime, "Switch account"/"Forget login"
  operate on locally cached copies).

The game client never speaks these endpoints to the game server; they are ordinary
HTTPS to the website.

### A private game server must implement

- Framing: 4-byte big-endian length + UTF-8 JSON (`docs/protocol/PROTOCOL.md:23-30`).
- `hello` handling (parse `version`, `name`, `invite`, `reconnect`, `build`) and a
  `welcome` reply carrying at least `player` and `reconnect`
  (`docs/protocol/PROTOCOL.md:32-53`; shape generated by `_re/server.py:105-108`).
- If it wants resume to work: remember issued `reconnect` values and accept them in a
  later `hello.reconnect`, rotating them per `welcome`. If it rejects one, the client
  surfaces `reconnect credentials were not accepted / Sign in again to join Pebble.`
- It does **not** have to validate `invite` (or anything from the website) on the
  socket: `docs/protocol/PROTOCOL.md:65-66` records that a server answering the frames is enough to
  reach the world, and no web-API token is validated on the socket.
- It receives `client_info.install` (the 32-hex install-id, `handshake.log:51`) and
  can use it for ban/identity purposes if it wants.

The client's `hello` can therefore carry either a website-issued `invite` (first
login) or a server-issued `reconnect` (resume); a private server may accept both
without any website at all, at the cost that the client's own sign-in UI still points
at the configured website for obtaining credentials.

---

## 7. Unverified / open

- Input of the `account-<sha256>.json` file-name digest.
- Exact JSON schema of `/api/device/start` and `/api/device/poll` responses and
  `/api/game-login` response (no `device_code`/`user_code`/`expires_in` literals exist).
- Whether `invite` is assembled client-side as `pb_` + token (the `pb_` literal has no
  resolved xref) or received complete from the website.
- Whether the reconnect write-back to the account file is conditional on
  "Remember me".
- Exact retry policy after a server rejects `reconnect` (same token vs. re-sign-in).
- Which `src/multiplayer/*` module maps to each address range (module names are only
  panic-location strings).
