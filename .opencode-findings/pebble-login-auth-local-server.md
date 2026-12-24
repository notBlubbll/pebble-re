# Pebble.exe login/auth path for a local server

Target: `Pebble.exe`, SHA256 `7749e10c25cd3f271e0388af6e32d9b91c95db97cbbcf4f077e4b72f370a7dca`
(40,798,208 bytes). Addresses are image-base VAs (`ImageBase = 0x140000000`) in THIS build;
the older `docs/LOGIN.md` addresses are for a previous SHA and have shifted.

Method: read-only PE parsing + Capstone 5.0.7 linear disassembly of `.text`, with function
boundaries from the PE exception directory (`.pdata`). No Binary Ninja analysis was run
(C: has ~2 GB free; the previous bulk BN decomp drove the pagefile to 40 GB). No
decompilation was produced; evidence below is exact disassembly plus string/data flow.
Helper scripts added: `_re/authscan.py` (string-xref scan) and `_re/disas.py` (range disasm).

## Executive summary (answers)

1. **`PEBBLE_SERVER` does NOT redirect the web login.** The server-config resolver reads
   three environment variables independently: `PEBBLE_SERVER_NAME` -> name,
   `PEBBLE_SERVER` -> **game address only**, `PEBBLE_WEB_URL` -> **website only**.
   With only `PEBBLE_SERVER=127.0.0.1:28443`, the website stays
   `https://pebbleworlds.com` (from `assets/shared-server.json`), so password sign-in
   still POSTs to `https://pebbleworlds.com/api/game-login`. The user's suspicion is correct.
2. **`/api/game-login` request body** is a JSON object with exactly two fields,
   `"username"` and `"password"` (both key lengths 8; object opened/closed at
   `0x140b843e3` / `0x140b845f0`).
3. **Response handling:** HTTP 400/401 -> "Username or password is incorrect.";
   429 -> "Too many sign-in attempts. Try again soon."; 200 -> parse JSON with fields
   `username` and `ticket`, verify username matches the requested name (case-insensitive)
   and ticket is `pb_` + 64 hex; any other status or unreadable body -> "Could not reach
   Pebble. Try again."; malformed/invalid body -> "Pebble sent an invalid sign-in response."
4. **HTTP loopback is explicitly accepted.** The URL validator allows plain `http` only
   when the host is literally `127.0.0.1` or `[::1]`, and the built-in fallback website
   when `shared-server.json` is missing is `http://127.0.0.1:4173` (game address
   `127.0.0.1:28080`). Use an explicit scheme and `127.0.0.1` (not `localhost`).

## 1. Server-config resolver (PEBBLE_* handling)

Function `0x140b49650`-`0x140b49d23` (called from the settings/UI code
`0x14028196e`, `0x1402831f2`, `0x140284218`, `0x14029c197`, `0x1402b1360`,
`0x1402c08f2`, and from `0x140b20a4f` where the result is immediately URL-validated).

String pool and environment reads:

| literal | VA | code reference |
|---|---|---|
| `shared-server.json` | `0x141f92df1` | `0x140b4968b` (`lea r9`) |
| `PEBBLE_SERVER_NAME` | `0x141f92e03` | `0x140b4989e` (`lea rdx`), len `0x12` at `0x140b498aa` |
| `PEBBLE_SERVER` | `0x141f92e15` | `0x140b499be` (`lea rdx`), len `0xd` at `0x140b499ca` |
| `PEBBLE_WEB_URL` | `0x141f92e22` | `0x140b49a30` (`lea rdx`), len `0xe` at `0x140b49a3c` |

Each read uses the same `std::env` helper `0x141e13220`; on success the returned String
replaces only that field. Final struct stores (three Rust Strings, 0x48 bytes):

- name: `[rsi]`/`[rsi+8]`/`[rsi+0x10]` at `0x140b49ad3`-`0x140b49ada`.
- **address**: from the `PEBBLE_SERVER` branch (`r12`, `r15`, `[rsp+0xb8]` set at
  `0x140b499e0`-`0x140b499ef`) stored at `[rsi+0x18]`/`[rsi+0x20]`/`[rsi+0x28]`
  (`0x140b49ade`-`0x140b49aee`).
- **website**: from the `PEBBLE_WEB_URL` branch (`rbx`, `r14`, `[rsp+0xc0]` set at
  `0x140b49a52`-`0x140b49a61`) stored at `[rsi+0x30]`/`[rsi+0x38]`/`[rsi+0x40]`
  (`0x140b49af2`-`0x140b49b02`).

`PEBBLE_SERVER` never writes into the website triple, and `PEBBLE_WEB_URL` never writes
into the address triple. The two settings are fully independent.

When `shared-server.json` is missing/unparsable, the same function builds local defaults:

- `"Pebble Official"` (`0x140b497d6`-`0x140b497ee`),
- `"127.0.0.1:28080"` (`0x140b49812`-`0x140b4982a`),
- **`"http://127.0.0.1:4173"`** (`0x140b4985a`-`0x140b49872`: 16-byte literal at
  `0x141f9382b` = `http://127.0.0.1`, then `"0.1:4173"` written at `+0xd`).

Shipped config `assets/shared-server.json` (verbatim):
`{"name": "Pebble Official", "address": "tls://pebbleworlds.com:28443", "website": "https://pebbleworlds.com", "build": 2026121203}`

So the website is official HTTPS unless the operator changes `website` in
`shared-server.json` or sets `PEBBLE_WEB_URL`.

## 2. `/api/game-login`: request, response, status

Function `0x140b84320`-`0x140b84d97`, called from the sign-in orchestration at
`0x1409dd77b` (which first calls the account/install-id persistence helper
`0x140b82760` at `0x1409dd74c`). `/api/game-login` literal `0x141f94e64`, reference
`0x140b84649`.

### Request

- JSON object started with `{` at `0x140b843e3`; `}` appended at `0x140b845f0`.
- Field 1: key at `0x140b8440a` -> `0x141f88ae2`, key length `8` (`0x140b84421`)
  => `"username"`. Value is the `&str` built at `0x140b843ae`-`0x140b843b8`
  (ptr in `r9`, length from stack arg `[rsp+0x460]`).
- Field 2: key at `0x140b84439` -> `0x141f8a858`, key length `8` (`0x140b84448`)
  => `"password"`. Value is the 32-byte struct assembled at
  `0x140b84392`-`0x140b843ce` from `[rsp+0x468]`/`[rsp+0x470]`.
- Serializer calls: `0x140b84427` and `0x140b8444e` (both `0x140bfa100`).
- Effective body shape: `{"username":<string>,"password":<value>}`.
  (The exact second value type - likely an enum/newtype carrying the password or a
  saved ticket - is not fully resolved.)

### URL and transport

`0x140b84649`-`0x140b84661`:
`lea r8, "/api/game-login"; mov r9d, 0xf; mov rdx, r13; call 0x140b83fc0`.
`r13` is the second argument of the game-login function, i.e. the base URL supplied
by the sign-in caller (`0x1409dd6f0`: `rdi = rcx+0x40`, then `rdx = rdi` at
`0x1409dd775`). The game server address is not referenced anywhere in this function.
The base is parsed/joined at `0x140b84352` (`0x140b82f10`) and the request is built at
`0x140b83fc0`; an invalid base yields
"The Pebble website address is invalid." (`0x141f94e3e`, set at `0x140b8424e`).
Actual send: `0x140a8ef20` (`0x140b846f3`), `0x140a8f970` (`0x140b8471a`),
`0x140a90b50` (`0x140b8473b`).

### Response status

Status is a `u16` read at `0x140b848ba` (`movzx eax, word ptr [rsp+0xe8]`):

| status | branch | error text |
|---|---|---|
| 400 or 401 | `0x140b848c2`-`0x140b848cb` -> `0x140b84a18` | "Username or password is incorrect." `0x141f917b2` |
| 429 | `0x140b848d1` -> `0x140b84a21` | "Too many sign-in attempts. Try again soon." `0x141f94e00` (len `0x2a`) |
| 200 | `0x140b848dc`-`0x140b848e1` | parse body: `call 0x1418e6000` at `0x140b84975` |
| anything else | `0x140b848e1` -> `0x140b84a36` | "Could not reach Pebble. Try again." `0x141f8873b` (len `0x22`) |

Additional 200-path failures:
- body read/parse error: `0x140b849fc` -> `0x141f8873b` ("Could not reach Pebble. Try again.")
- invalid JSON / missing fields / name mismatch / bad ticket:
  "Pebble sent an invalid sign-in response." `0x141f88713` (len `0x28`) at
  `0x140b84995`, `0x140b84b50`, `0x140b84c40`.

### 200 response fields

The JSON body is deserialized through visitor `0x14050e880` (called via
`0x140442de0` at `0x140b84aab`). It accepts exactly two field names:

- `"username"` (len 8): length check `0x14050e9c9`/`0x14050e9cd`, byte compare at
  `0x14050e9d3` (`movabs 0x656d616e72657375` = "username").
- `"ticket"` (len 6): length check `0x14050e9bb`-`0x14050e9c7`, compare at
  `0x14050ea40` (`0x6b636974` = "tick", `0x7465` = "et").

Field-name pool: `0x141f3de3a` = `usernameticketdeviceCodeuserCodeexpiresIninterval...`
(the device-flow names `deviceCode`/`userCode`/`expiresIn`/`interval` are adjacent).

Post-parse validation in game-login:

- Response `username` must equal the requested username, case-insensitively:
  length compare `0x140b84b0e`, fast compare call `0x140b84b2b` (`0x140a8f520`) for
  long names, inline ASCII-fold loop `0x140b84b76`-`0x140b84bb6`.
- Username syntax validation `0x140b6c4d0` (length 3..24, allowed chars) at
  `0x140b84bb8`.
- **Ticket must be `pb_` + 64 hex (67 chars)**: validator `0x140b83b00`-`0x140b83b79`,
  called at `0x140b84bd4`. Checks: length >= 3 (`0x140b83b00`), `"pb_"` compare
  (`0x140b83b06`-`0x140b83b1b`), total length `0x43` (`0x140b83b1d`), hex loop
  (`0x140b83b30`-`0x140b83b75`).
- On success the response struct is copied to the caller's out pointer at
  `0x140b84bdd`-`0x140b84bfd`.

## 3. HTTP loopback acceptance

URL validator function `0x140b83b80`-`0x140b83fb9`. It is called right after the server
resolver at `0x140b20a4f` -> `0x140b20a6c` (website ptr/len taken from the resolver
output at `[rsp+0x8d8]`/`[rsp+0x8e0]`, i.e. the website String).

Logic:

- max URL length `0x12c` (300) at `0x140b83b9f`; parse at `0x140b83cc2`-`0x140b83cdd`.
- host extraction `r14`/`rdi` at `0x140b83d52`-`0x140b83d6b`.
- loopback host compare: `"127.0.0.1"` (`0x140b83d82`, `movabs 0x2e302e302e373231`)
  and `"[::1]"` (`0x140b83da8`, `movabs`/`0x313a3a5b`).
- scheme strings: `"https"` `0x141f94da6` ref `0x140b83df8`; `"http"` `0x141f94da2`
  ref `0x140b83e17`.
- **http gate** at `0x140b83e1e`-`0x140b83e2c`:
  `cmp dword ptr [rcx], 0x70747468; sete cl; and cl, al; cmp cl, 1; jne error`
  -> a scheme of `"http"` is accepted only when the loopback flag (`al`) is set.
- path must start with `/` (`0x140b83e46`), port/path checks `0x140b95a80`,
  `0x140ae1550`.
- failure -> "The Pebble website address is invalid." `0x141f94e3e` at `0x140b83c9a`,
  `0x140b83f23`.

Combined with the fallback default `http://127.0.0.1:4173`, plain HTTP to loopback is
an intended configuration; plain HTTP to a non-loopback host is rejected by this
validator. `localhost` is not one of the two literal loopback hosts compared here -
use `127.0.0.1` (or `[::1]`).

## 4. Practical implication for a local server

To make the client's web sign-in (and device flow/telemetry/updater) hit a local web
service, set `PEBBLE_WEB_URL` explicitly, e.g.:

```
PEBBLE_SERVER=127.0.0.1:28443
PEBBLE_WEB_URL=http://127.0.0.1:<web-port>
```

Setting only `PEBBLE_SERVER` leaves all web calls on `https://pebbleworlds.com`.
The local web service must implement `/api/game-login` (and the device endpoints
`/api/device/start`, `/api/device/poll`, `/activate?code=` if the browser flow is used).
Do not point a real sign-in at the official API while testing.

## 5. Unverified / open

- Exact type/semantics of the second request value (the 32-byte struct at
  `0x140b84392`-`0x140b843ce`); the keys `username`/`password` are verified.
- Whether the returned `ticket` (`pb_`+64 hex) is stored as-is or stripped of `pb_`
  before being written to `%APPDATA%\Pebble\multiplayer\account-*.json`.
- Exact owner of the sign-in struct field at `+0x40` passed as the base URL; it is the
  value used for `/api/game-login`, and the game address is never referenced in that
  function, but the field's assignment site was not traced.
- No decompilation was produced (resource constraint); all addresses above come from
  Capstone disassembly and `.pdata` function boundaries.
