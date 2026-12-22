# Distribution, self-update and telemetry

How `Pebble.exe` ships, how it replaces itself, and what it tells the operator's
servers. All offsets are file offsets in the analysed binary.

Current target: build `2026121602`, `Pebble.exe` PE32+ x86-64, 45,645,824
bytes (`0x2B88000`), image base `0x140000000`, SHA-256
`DDDA72D416682BEFDC914A4129C1613493B32EB7446ACD2AC88463AB206F23BD`.

Historical: this document was first written against build `2026121203`
(SHA256 `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`,
40,777,216 bytes) and later notes used installed build `2026121207`
(SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
40,893,440 bytes). Offsets quoted for those builds are historical and are not
expected to match 2026121602; where an offset below was not re-measured on
2026121602 it is marked as such.

## Build 2103 - current default

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-22 (full survey in
> `.opencode-findings/2103/telemetry.md`).

Build `2026122103` (`Pebble.exe`, 54,910,976 bytes, image base `0x140000000`)
keeps the 2001 mechanism unchanged in kind. Every destination the client can
reach is derived from two configuration values - the **web base** and the
**server address** - so a private deployment redirects everything with
`PEBBLE_WEB_URL` + `PEBBLE_SERVER`:

| destination | scheme/host/port/path | trigger | what leaves the machine | gate | our launcher |
|---|---|---|---|---|---|
| game socket | `tls://pebbleworlds.com:28443` (default) / `PEBBLE_SERVER` | start, join, every frame | account ticket, player pose, chat, world edits, market/auction commands | `assets/shared-server.json`, `PEBBLE_SERVER` | redirected: `127.0.0.1:28444` |
| web base | `https://pebbleworlds.com` (`0x142e2313f`) / `PEBBLE_WEB_URL` | - | - | env | redirected: `http://127.0.0.1:28081` |
| sign-in | `POST <web>/api/device/start`, `/api/device/poll`, `/api/device/download`, `/api/game-login` (`0x142e3c425`, `0x142e3c3e1`, `0x142e3c570`, `0x142e3c584`) | user sign-in | install id, username, password or device code; ticket comes back | `PEBBLE_BROWSER_LOGIN`, user action | redirected |
| startup diagnostics | `POST <web>/api/startup/v1` (`0x142e3c471`) | every start, queued in `startup-queue` and retried | `install build windows-x64 events` = adapter, backend, deviceType, driver, route, badRoutes, scale, startup, first_frame, handedOff, version `0.1.0` | `PEBBLE_NO_DIAGNOSTICS`, Settings > Diagnostics (`diagnostics-off`) | redirected; the launcher does not disable it on 2103, and a live client on 2026-12-22 never queued a record: the writer only runs on the updater's resume handoff (`0x1411a7b90` looks for a `--resume` marker); the queue clears only on HTTP 200 (`0x141330290`) |
| telemetry / crash | `POST <web>/api/game-start`, `/api/game-crash`, `/api/game-report` (`0x142e34ad1`, `0x142e34ae0`, `0x142e34b39`) | first frame, crash, report; spool `pebble-reports` | install id, build, platform, event records (incl. adapter/backend/startup facts); the crash note | `PEBBLE_NO_DIAGNOSTICS` | redirected; no record was observed in the 2103 survey |
| update check | `GET <web>/api/latest` (`0x142e3c97a`) | start / update UI | nothing (a request) | `PEBBLE_HANDED_OFF` (handoff only) | redirected; answered "nothing newer" by our web listener |
| links (browser only) | `https://pebbleworlds.com/activate?code=`, `/shop`, `https://ko-fi.com/pebblegamer`, `/tiers` | user click | the URL, in the user's browser - not the client | `PEBBLE_NO_BROWSER` / `PEBBLE_BROWSER_LOGIN=0` | our launcher sets `PEBBLE_BROWSER_LOGIN=0` |

Local files / OS-side data: `shared-server.json`, `gpu.txt`, `startup.txt`,
`crash.txt`, `crash-sent.txt`, `installed.txt`, `portable.txt`,
`startup-queue/`, `pebble-reports/` all live in the assets or saves root;
`%LOCALAPPDATA%\CrashDumps` is Windows Error Reporting's own local dump - the
client uploads nothing there.

The nine HTTP routes (`/api/device/start|poll|download`, `/api/game-login`,
`/api/startup/v1`, `/api/game-start|crash|report`, `/api/latest`) and their
request/response shapes are tabulated in
[`docs/protocol/WEB_API.md`](../../protocol/WEB_API.md). Our servers answer
them all: the C# `WebApi` (T-SQL `dbo.client_telemetry`) and the Python
`_re/local_auth.py` (sqlite `telemetry`), each with `GET /v1/telemetry`.

There is **no third-party analytics SDK and no hardcoded vendor IP**: the only
dotted-quad literals in the whole image are `127.0.0.1` variants (a regex over
all 54,910,976 bytes finds 12 x `127.0.0.1`, 1 x `127.0.0.12`, 1 x `27.0.0.1`),
the only hosts are `pebbleworlds.com`, `ko-fi.com` and library doc links
(`github.com/gfx-rs/wgpu`, `registry.khronos.org`, `www.w3.org`), and the only
network imports are `ws2_32` (`connect`, `getaddrinfo`, `send`, ...) plus
SChannel (`secur32`, `crypt32`, `ncrypt`) - no WinHTTP/InternetOpen second
stack. `g.shift.xyz`, `pl.xyz`, `in.light.xyz` etc. are WGSL swizzles
(`g.shift.xyz` inside shader source at `0x142e82120`), not hosts.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Build `2026122001` (`Pebble.exe`, 54,460,928 bytes, image base
`0x140000000`, build stamp at VA `0x142EB33F6`) keeps the update mechanism but
changes its layout markers and texts: `installed.txt` / `portable.txt` (the
shipped zip has `portable.txt` = `zip`), the archive may carry
`Pebble/Pebble.pak`, and the failure texts were rewritten (`Build <n> could not
start. Reinstall from pebbleworlds.com ...`). **Startup diagnostics** are new:
a queued record posted to `/api/startup/v1` (disable with Settings >
Diagnostics or `PEBBLE_NO_DIAGNOSTICS=1`). Telemetry endpoints are unchanged.
Details: [`docs/builds/2001/render-engine-distribution.md`](../../builds/2001/render-engine-distribution.md).

## The artifact

| property | value |
|---|---|
| format | PE32+ x86-64, 45,645,824 bytes (`0x2B88000`), image base `0x140000000` |
| SHA-256 | `DDDA72D416682BEFDC914A4129C1613493B32EB7446ACD2AC88463AB206F23BD` |
| signature | unsigned — `Get-AuthenticodeSignature` returns `NotSigned` |
| application manifest | none — the strings `manifest`, `assemblyIdentity`, `requestedExecutionLevel` and `Microsoft.Windows.Common-Controls` do not occur anywhere in the image |
| version resource | `ProductName "Pebble"`, `CompanyName "Pebble"`, `InternalName "pebble"`, `OriginalFilename "Pebble.exe"`, `FileDescription "Pebble"`, `FileVersion 0.1.0.0`, language en-US |
| build stamp | `2026121602`, ASCII, file offset `0x2505E54` |

The build stamp is not a resource; it is a bare `&str` slice in `.rdata`
sitting inside the assets/textures string block, and the crash banner re-uses
it: the format literal `Pebble 0.1.0 build ` at `0x255FE95` is followed by
` stopped (unix time .., thread ..):` (`0x255FEAA`), `Recent actions: `
(`0x255FED8`) and `panic: ` (`0x255FEF0`).

`0x2505E54`: `…fonts/dogicapixel.ttf.Pebble.PEBBLE_ASSETS.assets.textures.2026121602.textures/blocks/portal_stand_top.png.textures/ui/hud_hearts.png…`

Unlike 2026121203, the stamp is no longer adjacent to
`PEBBLE_BROWSER_INPUT_SOCKET` / `readyupdates`; in 2026121602 those live in
the updater block at `0x2510FC7` / `0x2382573`. The binary also embeds its
build tree name, `/tmp/pebble-public-2026121602/cargo/x86_64-pc-windows-gnu/release/…`
(`0x270F1E8`). The build host user is UNKNOWN for this build: no `/Users/…`
path occurs in the image (2026121203 recorded `/Users/gam0295`).

## Install layout and self-update

The client does not run from wherever it was unzipped. It copies itself into the
per-user profile and relaunches from there, so the shipped folder is disposable
and the updatable copy lives under `%APPDATA%\Pebble\updates\<build>\Pebble\`.

Path pieces, from the updater string block at `0x2510FC7`:

```
pebble-shop-v1  readyupdates  update.lock  Pebble/Pebble.exe  Pebble/assets  models/player.bbmodel  textures/blocks/stone.png  .failed
```

`fonts/dogicapixel.ttf` is in the separate asset block at `0x2505E1E`. The
`APPDATA` environment variable (`0x25109D8`), the directory name `Pebble`,
the `.saves`/`saves` extension (`0x25109DF`/`0x25109E0`) and the
`PEBBLE_SAVES` override (`0x251098B`) are collected in the same region of the
string table, and `PEBBLE_ASSETS` (`0x2505E39`) overrides the asset root.
Updater source module is `src/multiplayer/updater.rs`
(`_re/extracted/source_modules.txt:543`; the module mapping was established on
an older build and was not re-extracted for 2026121602).

Update flow, reconstructed from the string block at `0x251104B`:

| step | literal |
|---|---|
| ask the website what the newest build is | `/api/latest` (`0x251106D`) |
| bad answer | `website answered ` (`0x2511079`), `update_offered` (`0x251108C`), `the website's update details are invalid` (`0x251109A`) |
| download beside the target | `.zip.part` (`0x25110C4`) |
| size check | `the download is bigger than it should be` (`0x2511240`) |
| content check | `the download doesn't match what the website described` (`0x25111D5`) |
| transport failure | `the connection stopped ` (`0x2537DF4`) |
| unpack | `.unpacking`, `SystemRoot` (`0x2511181`), `tar.exe` (`0x251119D`), `-xf`, `-C`, `unpacking failed (` (`0x25111AA`), `the download has no Pebble in it` (`0x25110F5`) |
| start failure | `Pebble update: could not open ` (`0x251115B`) |

So the archive is fetched from the operator's website, staged as a `.zip.part`,
size- and content-verified, renamed, and expanded with the **system `tar.exe`** —
no bundled unzipper and no signed installer. The block also carries
`update.lock` (`0x2510FD3`) and a `.failed` suffix (`0x251102C`), which gate
the update attempt; the system tar path is assembled from `SystemRoot` rather
than stored as one literal.

### Current update manifest (`/api/latest`)

Recorded for this build revision (no network call was made while updating this
document):

| platform | build | archive | size | SHA-256 |
|---|---|---|---|---|
| windows-x64 | `2026121602` | Windows zip | `362624045` | `84C76970DBFE02B45906E79D14A4324E394FD16C4E6CE5EF6446E35208B040095` |
| macos-arm64 | `2026121602` | UNKNOWN | UNKNOWN | UNKNOWN |

For comparison, the installed executable is 45,645,824 bytes while the Windows
zip is 362,624,045 bytes, because the zip also carries `assets`. The archive URL
for 2026121602 is UNKNOWN; build 2026121207 used
`/updates/Pebble-Windows-x64-2026121207.zip` (historical).

`build <n>` in `%APPDATA%\Pebble\gpu.txt` is the manual override of that build
number, and the gate message when the running binary is older than the pinned
build is:

```
build <n>: would not start on this computer: waiting for a newer one
```

(`build ` is a 6-byte slice at `0x2563E61`; the message is at `0x251111F` in
the updater block.) The server can also push `update_required`
(`docs/protocol/PROTOCOL.md:135`, from an older build) and the client reports
`update_downloaded` back (`0x23791D0`).

### `gpu.txt` — backend pinning and the build gate

`gpu.txt` is built from the config dir and read back by `gpu_txt_read`
(`0x140bf3280` in 2026121602; `0x140b0ea10` in 2026121203,
`_re/decompiled/gpu_txt_read__140b0ea10.c:43` - 1602 dump, removed; regenerate) and parsed by
`gpu_txt_parse_directives` (`0x140bf2ae0` in 2026121602; `0x140b0e270` in
2026121203; see `docs/src/render/BACKENDS.md`). On the no-GPU Windows VM, 1602 `use dx12`
selects WARP and can hang ~250 s before crashing; `use vulkan` with Mesa
lavapipe works (see `docs/src/render/NO_GPU.md`). The literal `gpu.txt` is at
`0x256B110`, next to `HOME`,
`USER` and `startup.txt`. The parser's directive prefixes are `&str` slices
with length prefixes in `.rdata` at `0x2563E61`:

```
06 "build "  04 "use "  04 "bad "  07 "trying "
```

The file is therefore both a backend preference (`use`/`trying`/`bad`, matched to
the backend enum by `0x140ab7de0` in 2026121203, see `_re/FINDINGS.md:63-80`)
and a build pin (`build`). Because the updater runs before the renderer comes up,
a `build` line newer than the running binary stops start-up instead of letting a
stale client talk to a newer server.

## Website funnel

- The startup screen sends users to the site rather than shipping an installer
  in the zip: `(Easier still: download Pebble-Windows-Setup.exe from
  pebbleworlds.com, which installs it for you.)` — `src/startup.rs`, offset
  `0x256AF27` (`Pebble-Windows-Setup.exe` at `0x256AF3F`).
- Account linking is a device-code flow: `POST /api/device/start`
  (`0x2510C74`), then `/api/device/poll` (`0x2510C30`) with a stored
  `install-id` (`0x2510C1D`), the scheme pair `http`/`https`, and the
  `pb_`-prefixed invite token (`0x2510CC0`); the user is handed
  `https://<site>/activate?code=<CODE>` (`0x2362687`; the UI shows the sample
  `ABCD-2345`, `0x2362665`). `PEBBLE_NO_BROWSER` (`0x2510CAF`) suppresses
  the browser launch, and the last hop is `/api/game-login` (`0x2510CE9`).
  "Too many sign-in attempts. Try again soon." (`0x2510C85`) and "The Pebble
  website address is invalid." (`0x2510CC3`) are the failure texts. The
  `Content-Type: application/json` header and the `{"kind":"Hung"}` idle state
  recorded for 2026121207 do not occur as contiguous ASCII in 2026121602, so
  their exact encoding here is UNKNOWN (see also `docs/server/API.md`).
- Monetisation runs off Ko-fi, not a payment page in the client:
  `https://ko-fi.com/pebblegamer` (`src/multiplayer/kofi_page.rs`, `0x235B0BA`),
  `https://ko-fi.com/pebblegamer/tiers` (same block), and a `shop-items.json`
  catalogue **embedded in the binary** at `0x2507ECE` (`"currency": "USD"`,
  `0x2507EFB`; `"page"`, `"products"`, membership + coin packs, `kofi` field
  holding the `ko-fi.com/s/<code>` slug). Its own `about` text says grants are
  "keys from shop-items.json" and that prices are paid on Ko-fi.

## Telemetry and crash reporting

`src/multiplayer/telemetry.rs` (`_re/extracted/source_modules.txt:541`) drives
three endpoints, all posted to the configured website:

```
/api/game-start   /api/game-crash   /api/game-report
```

(`0x250A29F`, `0x250A2AE`, `0x250A2E9`.) The payload fields are visible as
adjacent slices: `install`, `build`, `windows-x64`, `events`, plus the
start-time facts `adapter backend deviceType driver route badRoutes scale startup`
(with `first_frame`, `handedOff` and the `0.1.0` version, `0x235C564`).
The report spool directory is `pebble-reports` (`0x25112E0`).

Crash capture: the banner format at `0x255FE95` is written to a local note, marked with
`crash-sent.txt` (`0x256B198`), and `this build stopped while starting`
(`0x251104B`) / `silent_start` (`0x255FE87`) distinguish a hang before the
first frame ("The last start never showed a frame and left no crash note (see
the start log)."). `PEBBLE_HANDED_OFF` (`0x250A28E`) and the `.failed` suffix
gate a one-shot hand-off so the next process does not re-report the same crash.

## Server advertisement file

`assets/shared-server.json` (`0x251084B`) carries `name` / `address` /
`website` / `build`. Built-in default is `Pebble Official` /
`tls://pebbleworlds.com:28443` / `https://pebbleworlds.com`; if the file is
missing or unparsable the resolver falls back to plain `127.0.0.1:28080`
(`0x2382930`, `docs/protocol/PROTOCOL.md:8-17`). The resolver (`0x140ad9b70` in 2026121203)
applies `PEBBLE_SERVER` / `PEBBLE_SERVER_NAME` (`0x251085D`) and
`PEBBLE_WEB_URL` (`0x251087C`) afterwards, so a private deployment needs no
patch — and because the same record feeds the updater and telemetry,
`PEBBLE_WEB_URL` also decides where updates and reports go. The site name
`pebbleworlds.com` is at `0x2362676`; the default socket URI is assembled
rather than stored as one literal in 2026121602.
