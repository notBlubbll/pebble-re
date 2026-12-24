# /api/game-login schemas + config/account directory resolution (current binary)

Target: `Pebble.exe`, SHA256 `7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA`,
40,798,208 bytes (`Get-FileHash`). The running client
(`%APPDATA%\Pebble\updates\2026121206\Pebble\Pebble.exe`, PID observed) has the **same**
hash, so this analysis reflects the live client. Image base `0x140000000`; addresses are VAs.

Method: one Binary Ninja headless session on this binary (`tools.bn.open(analyze:true)`),
HLIL + xrefs, decompiled functions saved under `_re/decompiled/`. No tokens, passwords or
account values are printed here. Disk stayed at ~15.8 GB free (limit: stop below 6 GB);
BN session was stopped afterwards.

## Executive summary

- `POST {website}/api/game-login` request body is hand-built JSON:
  `{"username":<str>,"password":<str>,"install":<str>?}` - `install` is the 32-hex
  install-id and is only appended when it is available.
- Response body is the serde type `WebAccount` with exactly 2 fields:
  `{"username":<str>,"ticket":<str>}`. `username` must equal the requested username
  (case-insensitive) and `ticket` must be `pb_` + 64 lowercase hex (67 chars).
- HTTP status drives the error text: 400/401 -> "Username or password is incorrect.",
  429 -> "Too many sign-in attempts. Try again soon.", any other non-200 ->
  "Could not reach Pebble. Try again.", 200 + bad body ->
  "Pebble sent an invalid sign-in response."
- Config root: `PEBBLE_SAVES` env var overrides; otherwise `%APPDATA%\Pebble`.
  Account state lives in `<root>\multiplayer\`: `install-id` (32 hex) and
  `account-<sha256>.json` files containing `{"name":...,"token":...}`.
- The account file-name digest is SHA-256 over two String fields of an in-memory
  account struct (offset +0x38 first, then +0x20), hex-encoded. Which two semantic
  values those fields hold is **unverified** (see §7).

---

## 1. `/api/game-login` request

Function: `sub_140b84320` (0x140b84320-0x140b84d97), only called from `sub_1409dd6f0`
at `0x1409dd77b` (sign-in task). Path literal `/api/game-login` is referenced at
`0x140b84649`:

> `_re/decompiled/sub_140b84320__140b84320.c:56`
> `sub_140b83fc0(&var_388, arg2, "/api/game-login", 0xf)`

Body construction (JSON written by hand, `{` = 0x7b, `}` = 0x7d):

> `sub_140b84320__140b84320.c:26` `*rax = 0x7b`
> `sub_140b84320__140b84320.c:31` `sub_140bfa100(&var_228, &data_141f88ad8[0xa], 8, &var_388)`
> `sub_140b84320__140b84320.c:32` `sub_140bfa100(&var_228, "passwordfield index 0 <= i < 5", 8, &var_378)`
> `sub_140b84320__140b84320.c:35` `sub_140befc90(&var_228, "installplatformvitalsdeadnightplaced...", 7, &var_368)`
> `sub_140b84320__140b84320.c:45` `rsi_3[1][rdx_4] = 0x7d`

Key literals (length argument selects the key):
- `0x141f88ad8` = `WebAccountusernameticket...`; `+0xa` = `username` (8 bytes).
- `0x141f8a858` = `passwordfield index 0 <= i < 5`; 8 bytes = `password`.
- `installplatformvitals...`; 7 bytes = `install` (same literal pool as the wire
  `client_info` fields).

`install` is conditional: `rbx = *arg7` is a niche/sentinel; `rbx == -1` means "not
available" (`sub_140b82760` writes `-1` on failure at `sub_140b82760__140b82760.c:170`).
When present, the value bytes are `(arg7[1], arg7[2])` (ptr, len) - i.e. the 32-hex
install-id. Caller passes it in:

> `_re/decompiled/sub_1409dd6f0__1409dd77b.c:7` `sub_140b82760(&var_228)`
> `sub_1409dd6f0__1409dd77b.c:9` `int64_t r9_1 = sub_140b84320(&var_1d0, &arg1[8], &var_168, arg1[3], arg1[4], &var_288, &var_228)`

Verified request schema:

```json
{"username": "<string>", "password": "<string>", "install": "<32 lowercase hex>"}
```

`install` is optional (omitted when install-id could not be loaded/generated). Key
order is username, password, install. HTTP method/headers were not decompiled
(unverified: method is presumably POST; `Content-Type: application/json` literal exists
at `0x141f94dc7`).

## 2. `/api/game-login` response

Deserializer: `sub_14050e880` (serde impl for the struct), wrapper at
`sub_140abc010`:

> `_re/decompiled/sub_140abc010__140abc02d.c:2` `void** const var_18 = &data_141f88af0`
> `sub_140abc010__140abc02d.c:6` `sub_14050e880(arg1, arg2, rbp, r12)`

Type name strings:
- `0x141f3f3ff` `WebAccount with 2 elements`
- `0x141f88ad8` `WebAccountusernameticket`

Field-name list used by the deserializer's error path:

> `_re/decompiled/sub_14050e880__14050e880.c:169`
> `char const* const var_68_1 = "usernameticketdeviceCodeuserCodeexpiresInintervalitemshomes..."`
> `sub_14050e880__14050e880.c:247` `if (var_b8 != 8 || *r13_1 != 0x656d616e72657375)`  // "username"
> `sub_14050e880__14050e880.c:310` `if (((zx.d(*(r13_1 + 4)) ^ 0x7465) | (*r13_1 ^ 0x6b636974)) != 0)`  // "ticket"

Verified response schema:

```json
{"username": "<string>", "ticket": "pb_<64 lowercase hex>"}
```

Post-parse validation in `sub_140b84320`:
- parsed `username` is compared to the requested username case-insensitively
  (`sub_140b84320__140b84320.c:286-303`);
- username charset/length via `sub_140b6c4d0` (3..24 chars `[A-Za-z0-9_]`):
  > `sub_140b6c4d0__140b6c4d0.c:2` `if (arg2 - 3 u> 0x15) return 0`
- ticket format via `sub_140b83b00` (`pb_` prefix, exact length 0x43 = 67, 64 hex):
  > `sub_140b83b00__140b83b00.c:2` `if (arg2 u< 3 || ((zx.w(arg1[1].b) ^ 0x5f) | (*arg1 ^ 0x6270)) != 0 || arg2 != 0x43)`
- on success the two fields are returned to the caller:
  > `sub_140b84320__140b84320.c:312-314` `arg1[2] = var_3a0_1:8.o; arg1[1] = rcx_33.o; *arg1 = zmm0_4`

The persisted account form is a different 2-element type `Credential`
(`0x141f3e634` `Credential with 2 elements`, `0x141f88948` `Credentialtoken`), whose
deserializer checks the keys `token` and `name`:

> `_re/decompiled/sub_1404e3c70__1404e3c70.c:206` `if (var_f8 == 5 && ((zx.d(*(r12 + 4)) ^ 0x6e) | (*r12 ^ 0x656b6f74)) == 0)`
> `sub_1404e3c70__1404e3c70.c:263` `else if (*r12 == 0x656d616e)`  // "name"

i.e. on-disk `{"name":..., "token":...}` (matches the 93-byte files on this machine).

## 3. HTTP status / error handling

> `sub_140b84320__140b84320.c:198-199` `if (rax_9 - 0x190 u< 2) rax_12 = "Username or password is incorrect."`  // 400, 401
> `sub_140b84320__140b84320.c:208-209` `if (rax_9 == 0x1ad) *(arg1 + 8) = "Too many sign-in attempts. Try again soon...."`  // 429
> `sub_140b84320__140b84320.c:213-214` `if (rax_9 != 0xc8) rax_12 = "Could not reach Pebble. Try again...."`  // != 200
> `sub_140b84320__140b84320.c:244` `*(arg1 + 8) = "Pebble sent an invalid sign-in response...."`  // 200, bad body
> `sub_140b84320__140b84320.c:265` same string on field/UTF-8 mismatch
> `sub_140b84320__140b84320.c:280` same string when parsed username != requested

The client does not parse an error JSON body: the status code alone selects the
message (fixed strings above).

## 4. Config / saves root resolution

Function `sub_1411302a0`:

> `_re/decompiled/sub_1411302a0__1411302a0.c:3` `sub_141e0dca0(&var_38, "PEBBLE_SAVESAPPDATAPebble.saves", 0xc)`  // getenv("PEBBLE_SAVES")
> `sub_1411302a0__1411302a0.c:7` `sub_141e0dca0(&var_38, "APPDATAPebble.saves", 7)`  // getenv("APPDATA")
> `sub_1411302a0__1411302a0.c:30` `sub_141deb160(arg1, var_30, var_28.q, "Pebble.saves", 6)`  // join with "Pebble"

Resolution order:
1. `PEBBLE_SAVES` env var, used verbatim if set;
2. else `%APPDATA%` + `Pebble` = `C:\Users\User\AppData\Roaming\Pebble`;
3. if `APPDATA` is missing, a fallback path (data at `0x141e6d418/0x141e6d420`) is
   used - exact fallback string not resolved.

`multiplayer` subdirectory:

> `_re/decompiled/sub_140b82760__140b82760.c:5` `sub_1411302a0(&var_b8)`
> `sub_140b82760__140b82760.c:10` `sub_141deb160(&var_98, rsi, var_a8, "multiplayerFern_Explorera long passphrase...", 0xb)`

so `<root>\multiplayer` (observed on disk:
`%APPDATA%\Pebble\multiplayer\{install-id, account-<64 hex>.json}`).

## 5. `install-id`

Function `sub_140b82760` (0x140b82760-0x140b82f0d):
- path `<root>\multiplayer\install-id`:
  > `sub_140b82760__140b82760.c:14` `sub_141deb160(&var_60, var_90, var_88, "install-idhttphttps/api/device/pollContent-Typeapplication/json", 0xa)`
- read existing file; content must be 32 chars (loop at `:46-142`; last char must be
  `[0-9a-f]` at `:142`);
- if invalid/missing: 16 random bytes from `ProcessPrng` and hex format:
  > `sub_140b82760__140b82760.c:169` `if (ProcessPrng(&pbData, 0x10) != 1)`
  > `sub_140b82760__140b82760.c:179` `sub_141e4a1e0(&var_98, &data_141fccc18, &var_b8)`
- then creates/writes the file (`:224` `sub_141e13070(var_58, var_50, r15_1, r12_3)`).

The same 32-hex value is used as the `install` field in the login request and as
`client_info.install` on the game socket (prior capture notes).

## 6. `account-<sha256>.json` path

Function `sub_140b48b90` (0x140b48b90-0x140b49145):
- SHA-256 (standard IV inline at `:3`);
- hashes two strings from the account struct: first `(arg2+0x38, arg2+0x40)`, then
  `(arg2+0x20, arg2+0x28)`:
  > `sub_140b48b90__140b48b90.c:6` `int128_t* rdx = *(arg2 + 0x38)`
  > `sub_140b48b90__140b48b90.c:7` `void* _Size_4 = *(arg2 + 0x40)`
  > `sub_140b48b90__140b48b90.c:85` `rax_3, _Size = sub_140df2e90(*(arg2 + 0x20), *(arg2 + 0x28))`
- hex digest is formatted into the file name:
  > `sub_140b48b90__140b48b90.c:161` `sub_1411302a0(&var_138)`
  > `sub_140b48b90__140b48b90.c:163` `sub_141deb160(&var_98, rdi_2, var_198[0].q, "multiplayer...", 0xb)`
  > `sub_140b48b90__140b48b90.c:168` `sub_141e4a1e0(&var_c0, &data_141f92de0, &var_a8)`

The compressed format template at `0x141f92de0` expands to `account-<hex>.json`
(adjacent pool bytes `08 61 .. 6e 74 2d c0 05 2e 6a 73 6f 6e 00` = "account-" ... ".json";
format-string expander `sub_141e4a1e0`).

Account file writer `sub_140b6bde0` serializes `{"name":...,"token":...}`:

> `_re/decompiled/sub_140b6bde0__140b6bde0.c:78` `sub_140bf5220(&var_b0, "nameaddresswebsite", 4, arg2)`
> `sub_140b6bde0__140b6bde0.c:79` `sub_140bf5220(&var_b0, "token", 5, arg2 + 0x18)`
> `sub_140b6bde0__140b6bde0.c:28` `sub_141dcf420(0x2a, "could not prepare private sign-in storage...", 0x29)`

Reader `sub_140b49150` opens `<root>\multiplayer\account-<hex>.json`, parses the JSON
and validates `name` (alnum/underscore) and `token` (exactly 0x40 hex chars, checked as
pairs at `:143-172`).

## 7. Digest input - what is verified vs not

Verified: the file name is the hex SHA-256 of exactly two byte strings taken from a
struct at `+0x38` (hashed first) and `+0x20` (hashed second). The same struct is embedded
in the app state (`arg1[0xb8c]`, byte offset 0x5c60) and read via:

> `_re/decompiled/sub_140280e30__1402849fd.c:410` `sub_140b49150(&var_388, &arg1[0xb8c])`
> `sub_140280e30__1402849fd.c:926` `sub_140b48b90(&var_388, &arg1[0xb8c])`
> `sub_140280e30__1402849fd.c:407` `sub_1406316f0(&arg1[0x740], arg1[0xb90], arg1[0xb91])`
> `sub_140280e30__1402849fd.c:1084` `zmm1_20 = sub_140b35e60(&var_388, arg1[0xb93], arg1[0xb94])`

Unverified: which semantic values those strings hold. Candidates are the account
`name`/`token` (the writer uses `arg2+0` for name and `arg2+0x18` for token), or a
server address plus token. Empirical reproduction against the four account files on
this machine failed for all tested combinations of name, token, `pb_`+token,
install-id, server address/website (both orders, several separators, UTF-8/UTF-16,
raw JSON). The likely reason is that the stored `token` is the rotating reconnect
token (rewritten on each `welcome`) while the file name digest was fixed when the file
was created - so current file content no longer reproduces the name. Treat the exact
digest fields as open.

## 8. Code map (current binary)

| range / address | role | key evidence |
|---|---|---|
| `0x140b84320-0x140b84d97` | `/api/game-login` request build + response handling | path ref `0x140b84649`; keys at `:31,:32,:35` |
| `0x1409dd6f0`-... | sign-in task calling install-id loader + game-login | `sub_1409dd6f0__1409dd77b.c:7,9` |
| `0x14050e880` | `WebAccount` deserializer (username, ticket) | field checks `:247,:310` |
| `0x140abc010` | serde wrapper for WebAccount | `sub_140abc010__140abc02d.c:6` |
| `0x1404e3c70` | `Credential` deserializer (name, token) | `:206,:263` |
| `0x140b6c4d0` | username validator (3..24, alnum/_) | `:2` |
| `0x140b83b00` | ticket validator (`pb_`+64 hex, len 67) | `:2` |
| `0x140b82760-0x140b82f0d` | `install-id` load/generate/write | `:10,:14,:169` |
| `0x140b48b90-0x140b49145` | account path = sha256(name/token fields) -> `account-<hex>.json` | `:6,:85,:163,:168` |
| `0x140b49150` | read/parse one account file | `:140-182` |
| `0x140b6bde0` | write account JSON `{name, token}` | `:78,:79` |
| `0x1411302a0` | saves root (`PEBBLE_SAVES` / `%APPDATA%\Pebble`) | `:3,:7,:30` |
| `0x140280e30` | account UI/state owner of the embedded account struct | `:410,:926` |

## 9. Open items

- Exact identity of the two strings hashed for the account file name (see §7).
- HTTP method/headers of the `/api/game-login` request (body schema is verified).
- Fallback path when `APPDATA` is unset (`sub_1411302a0` else-branch).
- Relationship between the website `ticket` (`pb_`+64 hex) and the on-disk `token`
  (64 hex) - the client validates both formats but the strip/store step was not
  decompiled here.
