# Distribution, self-update and telemetry

How `Pebble.exe` ships, how it replaces itself, and what it tells the operator's
servers. All offsets are file offsets in the analysed binary
(SHA256 `5FAEE8DB2F796EFD1D1ECC3B363C9B47F87EB5B04D5AAF6512C6C076558270F3`).

## The artifact

| property | value |
|---|---|
| format | PE32+ x86-64, 40,777,216 bytes (`README.md:7`) |
| signature | unsigned — `Get-AuthenticodeSignature` returns `NotSigned` |
| application manifest | none — the strings `manifest`, `assemblyIdentity`, `requestedExecutionLevel` and `Microsoft.Windows.Common-Controls` do not occur anywhere in the image |
| version resource | `ProductName "Pebble"`, `CompanyName "Pebble"`, `InternalName "pebble"`, `OriginalFilename "Pebble.exe"`, `FileVersion 0.1.0.0`, language en-US |
| build stamp | `2026121203`, ASCII, file offset `0x21336440` |

The build stamp is not a resource; it is a bare `&str` slice in `.rdata` sitting
directly in front of the updater's own string block, and the crash banner
re-uses it: the format literal `Pebble 0.1.0 build ` at `0x21314cd` is followed by
` stopped (unix time .., thread ..):`, `Recent actions: ` and `panic: `.

`0x21336440`: `…2026121203….PEBBLE_BROWSER_INPUT_SOCKET.readyupdates..Pebble/Pebble.exe…`

## Install layout and self-update

The client does not run from wherever it was unzipped. It copies itself into the
per-user profile and relaunches from there, so the shipped folder is disposable
and the updatable copy lives under `%APPDATA%\Pebble\updates\<build>\Pebble\`.

Path pieces, in binary order, at `0x2136489`:

```
updates  ..  Pebble/Pebble.exe  Pebble/assets  fonts/dogicapixel.ttf  models/player.bbmodel  textures/blocks/stone.png
```

The `APPDATA` environment variable and the directory name `Pebble` (plus a
`.saves` extension and the `PEBBLE_SAVES` override) are collected in the same
region of the string table (`%TEMP%\pebble_strings.txt:88040`), and
`PEBBLE_ASSETS` overrides the asset root. Updater source module is
`src/multiplayer/updater.rs` (`_re/extracted/source_modules.txt:543`).

Update flow, reconstructed from the string block at `0x21364f0`:

| step | literal |
|---|---|
| ask the website what the newest build is | `/api/latest` |
| bad answer | `website answered `, `update_offered`, `the website's update details are invalid` |
| download beside the target | ` .zip.part` |
| size check | `the download is bigger than it should be` |
| content check | `the download doesn't match what the website described` |
| transport failure | `the connection stopped ` |
| unpack | `.unpacking`, `SystemRoot`, `C:\Windows\System32\tar.exe`, `-xf`, `-C`, `unpacking failed (`, `the download has no Pebble in it` |
| start failure | `Pebble update: could not open ` |

So the archive is fetched from the operator's website, staged as a `.zip.part`,
size- and content-verified, renamed, and expanded with the **system `tar.exe`** —
no bundled unzipper and no signed installer.

`build <n>` in `%APPDATA%\Pebble\gpu.txt` is the manual override of that build
number, and the gate message when the running binary is older than the pinned
build is:

```
build <n>: would not start on this computer: waiting for a newer one
```

(`build ` is a 6-byte slice at `0x21346e8`; the message is at `0x21365xx` in the
same block.) The server can also push `update_required` (`PROTOCOL.md:135`) and the
client reports `update_downloaded` back (`%TEMP%\pebble_strings.txt:86438`).

### `gpu.txt` — backend pinning and the build gate

`gpu.txt` is built from the config dir and read back by `gpu_txt_read`
(`0x140b0ea10`, `_re/decompiled/gpu_txt_read__140b0ea10.c:43` writes the literal
`gpu.txt`, `0x2135c20`) and parsed by `gpu_txt_parse_directives` (`0x140b0e270`).
The parser's directive prefixes are `&str` slices with length prefixes in
`.rdata` at `0x21346e8`:

```
06 "build "  04 "use "  04 "bad "  07 "trying "
```

The file is therefore both a backend preference (`use`/`trying`/`bad`, matched to
the backend enum by `0x140ab7de0`, see `_re/FINDINGS.md:63-80`) and a build pin
(`build`). Because the updater runs before the renderer comes up, a `build` line
newer than the running binary stops start-up instead of letting a stale client
talk to a newer server.

## Website funnel

- The startup screen sends users to the site rather than shipping an installer
  in the zip: `(Easier still: download Pebble-Windows-Setup.exe from
  pebbleworlds.com, which installs it for you.)` — `src/startup.rs`, offset
  `0x2135ac7`.
- Account linking is a device-code flow: `POST /api/device/start`, then
  `/api/device/poll` with `Content-Type: application/json`, a stored `install-id`,
  the scheme pair `http`/`https`, the `{"kind":"Hung"}` idle state, and the
  `pb_`-prefixed invite token; the user is handed
  `https://<site>/activate?code=<CODE>` (the UI shows the sample `ABCD-2345`,
  `%TEMP%\pebble_strings.txt:77750`). `PEBBLE_NO_BROWSER` suppresses the browser
  launch, and the last hop is `/api/game-login` (`0x2136200`-`0x2136320`).
  "Too many sign-in attempts. Try again soon." and "The Pebble website address is
  invalid." are the failure texts.
- Monetisation runs off Ko-fi, not a payment page in the client:
  `https://ko-fi.com/pebblegamer` (`src/multiplayer/kofi_page.rs`, `0x1f18761`),
  `https://ko-fi.com/pebblegamer/tiers`, and a `shop-items.json` catalogue
  **embedded in the binary** at `0x1f2997d` (`"currency": "USD"`, `"page"`,
  `"products"`, membership + coin packs, `kofi` field holding the `ko-fi.com/s/<code>`
  slug). Its own `about` text says grants are "keys from shop-items.json" and that
  prices are paid on Ko-fi.

## Telemetry and crash reporting

`src/multiplayer/telemetry.rs` (`_re/extracted/source_modules.txt:541`) drives
three endpoints, all posted to the configured website:

```
/api/game-start   /api/game-crash   /api/game-report
```

(`0x20fd551`.) The payload fields are visible as adjacent slices: `install`,
`build`, `windows-x64`, `events`, plus the start-time facts
`adapter backend deviceType driver route badRoutes scale startup`
(`0x21367e0` region, with `first_frame`, `handedOff` and the `0.1.0` version).
The report spool directory is `pebble-reports`.

Crash capture: the banner at `0x21314cd` is written to a local note, marked with
`crash-sent.txt`, and `this build stopped while starting` / `silent_start`
distinguish a hang before the first frame ("The last start never showed a frame
and left no crash note (see the start log)."). `PEBBLE_HANDED_OFF` and the
`.failed` suffix gate a one-shot hand-off so the next process does not re-report
the same crash.

## Server advertisement file

`assets/shared-server.json` (`0x21342b1`) carries `name` / `address` / `website` /
`build`. Built-in default is `Pebble Official` / `tls://pebbleworlds.com:28443` /
`https://pebbleworlds.com`; if the file is missing or unparsable the resolver
falls back to plain `127.0.0.1:28080` (`PROTOCOL.md:8-17`). The resolver
(`0x140ad9b70`) applies `PEBBLE_SERVER`, `PEBBLE_SERVER_NAME` and `PEBBLE_WEB_URL`
afterwards, so a private deployment needs no patch — and because the same record
feeds the updater and telemetry, `PEBBLE_WEB_URL` also decides where updates and
reports go.
