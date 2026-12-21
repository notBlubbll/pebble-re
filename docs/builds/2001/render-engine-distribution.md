# Build 2001 - renderer / backends / engine / startup / distribution

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Feature pass for build **2001** (`2026122001`), derived from the new executable and
compared against the 1602 documentation baseline.

| | 1602 (baseline) | 2001 (this pass) |
|---|---|---|
| file | `Pebble-2026121602\Pebble\Pebble.exe` | `Pebble-2001\Pebble\Pebble.exe` |
| size | 45,645,824 (`0x2B88000`) | 54,460,928 (`0x33EE000`) |
| SHA-256 | `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd` | `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |
| image base | `0x140000000` | `0x140000000` |
| build stamp | `2026121602` @ VA `0x1425075f4` | `2026122001` @ VA `0x142eb33f6` |
| SizeOfImage | `0x2b8f000` | `0x33f7000` |
| CheckSum | `0x2b8933f` | `0x33f892a` |
| TimeDateStamp | `0x6b23824f` | `0x6b2845be` |

Method: strings/byte-pattern work with `pefile` + `capstone` on both images, `.pdata`
for function boundaries, raw rip-relative xref scans for string and import-thunk
references. VAs are preferred-base. No Binary Ninja analysis of the 2001 image was
run (the shared `bn-2001` pack was still being built), so 2001 function-level claims
below are from bounded disassembly of the functions named, not whole-program analysis.

## 0. One-line summary of the diff

Same engine stack (wgpu 30.0.2 / naga 30.0.2 / winit 0.30.13, rustc `20ddd017`), but
the startup path is a rewrite: the 320x90 static splash became a **480x150 cancellable
startup dialog** with progress steps and buttons, a **GPU-retry / safe-graphics flow**
and a **startup-diagnostics queue** (`/api/startup/v1`, `PEBBLE_NO_DIAGNOSTICS`) were
added, the runtime assets can now be a **`Pebble.pak` bundle** (`package-manifest.json`,
`src/assets/pack.rs`), the updater gained `installed.txt`/`portable.txt` layout markers
and new repair messages, and the renderer gained `tile_pages.wgsl` and
`room_globals.wgsl`.

---

# 1. 1602 -> 2001 diff

## 1.1 PE shape (2001)

`SizeOfHeaders=0x400`, `FileAlignment=0x200`, `SectionAlignment=0x1000`,
`SizeOfImage=0x33f7000`, `DllCharacteristics=0x160`, `CheckSum=0x33f892a`.

| section | VA | VirtualSize | RawPtr | RawSize |
|---|---|---|---|---|
| .text | 0x140001000 | 0x25e1110 | 0x400 | 0x25e1200 |
| .data | 0x1425e3000 | 0x98940 | 0x25e1600 | 0x98a00 |
| .rdata | 0x14267c000 | 0xac38d0 | 0x267a000 | 0xac3a00 |
| .pdata | 0x143140000 | 0x9d710 | 0x313da00 | 0x9d800 |
| .xdata | 0x1431de000 | 0x1e7b54 | 0x31db200 | 0x1e7c00 |
| .bss | 0x1433c6000 | 0x5c0 | 0 | 0 |
| .idata | 0x1433c7000 | 0x52fc | 0x33c2e00 | 0x5400 |
| .tls | 0x1433cd000 | 0x10 | 0x33c8200 | 0x200 |
| .rsrc | 0x1433ce000 | 0xe580 | 0x33c8400 | 0xe600 |
| .reloc | 0x1433dd000 | 0x197e0 | 0x33d6a00 | 0x19800 |

Growth vs 1602: `.text` +0x33E1A0 (3,400,096), `.rdata` +0x4EF320 (5,173,024) - the
new startup/diagnostics/pack code and its text. Version resource unchanged
(`ProductName/CompanyName "Pebble"`, `FileVersion 0.1.0.0`).

## 1.2 Environment variables

Same substring-diff method on both images (string tables concatenate literals, so each
name below was checked as an exact substring; `*` marks names that are **new in 2001**).

| name | 1602 | 2001 | evidence (2001 VA) |
|---|---|---|---|
| `PEBBLE_GPU` | yes | yes | `0x142eb28b6` `PEBBLE_GPU` next to `WGPU_BACKEND` |
| `WGPU_BACKEND` | yes | yes | `0x142eb28c6` |
| `PEBBLE_NOCULL` | yes | yes | `0x142e63df0` |
| `PEBBLE_FRAMETIME` | yes | yes | `0x142e7b8e0`, `0x1426c77a8` |
| `PEBBLE_NO_DIALOG` | yes | yes | `0x142e63068` |
| `PEBBLE_RESET_GPU` * | - | yes | `0x142e6309e` at the end of `...gpu.lockgpu-attempts.txtPEBBLE_RESET_GPU` |
| `PEBBLE_CONNECTED_TEXTURES` * | - | yes | `0x142dd1a43` `PEBBLE_ASSETSassetstexturesPEBBLE_CONNECTED_TEXTURESNO_JOIN` (boundary against `NO_JOIN` not proven) |
| `PEBBLE_GRASS_OFF` * | - | yes | `0x1427223a0` |
| `PEBBLE_QUIRKS` | yes | yes | `0x142e24570` |
| `PEBBLE_WATERFIX`, `PEBBLE_CHEESE`, `PEBBLE_KEEP_CHEESE`, `PEBBLE_OLD_TERRAIN`, `PEBBLE_KEEP_LOOSE` | yes | yes | `0x142e24e78`, `0x142e24760`, `0x142de2088`, `0x142e24e78` |
| `PEBBLE_PARENT_LAUNCH` * | - | yes | `0x142e62840` |
| `PEBBLE_HANDED_OFF` | yes | yes | `0x1426c6d50`, `0x142eb345f` |
| `PEBBLE_NO_DIAGNOSTICS` * | - | yes | `0x142eb341f` (end of `...startup-queuePEBBLE_NO_DIAGNOSTICS`) |
| `PEBBLE_QA` * | - | yes | `0x142eb34c4` inside `portable.txtPEBBLE_SAVESPEBBLE_QAPEBBLE_WEB_URL...` |
| `PEBBLE_LAYOUT` | yes | yes | `0x142722d82` `PEBBLE_LAYOUTstreamednormal` |
| `PEBBLE_SAVES` | yes | yes | `0x1426c68ed`, `0x142eb34b3` |
| `PEBBLE_ASSETS` | yes | yes | `0x142dd1a28`, `0x142eb34e3` |
| `PEBBLE_PACK_DIR`, `PEBBLE_CEM_DIR` | yes | yes | `0x142e809d7` |
| `PEBBLE_SERVER`, `PEBBLE_SERVER_NAME` | yes | yes | `0x14276ecc0`, `0x142eb34d5` |
| `PEBBLE_WEB_URL` | yes | yes | `0x14276ecc0`, `0x142eb34cc` |
| `PEBBLE_BROWSER_LOGIN` | yes | yes | `0x1426b2b30` |
| `PEBBLE_BROWSER_INPUT_SOCKET` | yes | yes | `0x142eb34f9` |
| `PEBBLE_NO_BROWSER` | yes | yes | `0x142eb3170` |
| `PEBBLE_SNAPSHOT_LANGUAGE` *, `PEBBLE_PIXEL_ACTORS` * | - | yes | `0x1426c715f`, `0x1426c7182` (snapshot/screenshot options) |

New in 2001 that matter for this feature group: **`PEBBLE_NO_DIAGNOSTICS`**,
**`PEBBLE_RESET_GPU`**, **`PEBBLE_PARENT_LAUNCH`**, **`PEBBLE_QA`**,
**`PEBBLE_GRASS_OFF`**, **`PEBBLE_CONNECTED_TEXTURES`** (plus the snapshot pair).

Every env var our launcher sets today still exists in 2001: `PEBBLE_ASSETS`,
`PEBBLE_HANDED_OFF`, `PEBBLE_BROWSER_LOGIN`, `PEBBLE_SERVER`, `PEBBLE_SERVER_NAME`,
`PEBBLE_WEB_URL`, `PEBBLE_SAVES`, `PEBBLE_LAYOUT`.

## 1.3 `gpu.txt` grammar

Unchanged. The four directive prefixes are at
`0x142e7bf79` `build ` (6), `0x142e7bf84` `use ` (4), `0x142e7bf8d` `bad ` (4),
`0x142e7bf96` `trying ` (7) - 1602 had the same four at `0x142565661`.

Verbatim (2001, `0x142e7bf74`): `U…build use bad trying ` followed by
`Physical damage per hit.…` (the next unrelated literal).

What *did* change is the build-gate message: the 1602 text
`build <n>: would not start on this computer: waiting for a newer one`
(`0x14251291d`) has **0 matches** in 2001. 2001 instead has:

- `0x142eb36a6` `Build ` + `0x142eb36ad` `^ could not start. Reinstall from pebbleworlds.com to repair the game. Your saves are separate.`
- `0x142eb3782` `An installed update needs repair. Reinstall from pebbleworlds.com.`

## 1.4 Backends

- Backend enum names unchanged and still exactly five, in the same order:
  `dx12`, `vulkan`, `metal`, `gl`, `software` - now one contiguous 25-byte run at
  **`0x14276d7d0`** (`dx12vulkanmetalglsoftware`; 1602: `0x142589840`).
  Pointer array at `0x142770770` = {`0x14276d7d0`, `0x14276d7d4`, `0x14276d7da`,
  `0x14276d7df`, …}; parallel length bytes at `0x1427707a8`
  (`04 06 05 02 08` = 4,6,5,2,8).
- `PEBBLE_GPU` / `WGPU_BACKEND` still the env override (`0x142eb28b6`).
- Adapter-name heuristic list unchanged, at `0x1426df9e1`:
  `llvmpipe swiftshader softpipe basic render warp software apple m apple a intel uhd hd graphics iris mali adreno powervr vega radeon(tm)`.
- The alias word `directx` is **gone**: 0 matches in 2001 (1602 documented
  `dx`, `d3d12`, `directx`, `gles`, `opengl`, `cpu`, `warp`, `fallback` as aliases).
  No standalone `d3d12`/`opengl` alias strings survive outside wgpu's own messages,
  so the alias set is likely reduced or removed - unproven without decompiling the
  word matcher.
- Renderer log lines (2001 block at `0x142e63c53`):
  `no GPU: `, `no unused compatible adapter` (new), `adapter: .. (.., .., driver .. ..)`,
  `tiles .. in .. pages of .. px`, `limits: 2d textures up to .., .. tile layers, 3d up to ..`,
  `device_begin device_end surface_begin GPU device ready surface_end`,
  `unsupported graphics limits: ` (new), plus `no window surface: ` and
  `no GPU device on ..: ` (`0x142e6019d`).

## 1.5 Renderer

- Shader module names embedded in 2001 (11 vs 1602's 9): new **`tile_pages.wgsl`** and
  **`room_globals.wgsl`**; unchanged `common`, `post`, `sky`, `terrain`, `ui`,
  `void_skin`, `waterfx`, plus wgpu-internal `blit`, `timestamp_normalization`.
- New Rust modules: **`src/render/tile_pages.rs`** (`0x142e62a00`) and
  **`src/render/mist.rs`** (`0x142e5ff4c` region). `src/render.rs`, `src/render/mod.rs`,
  `src/render/atlas.rs`, `src/render/vis.rs` still present.
- The `tile_pages.wgsl` source is readable plain WGSL in `.rdata` this time
  (e.g. `0x142e62a50`):
  `// A single logical 16px tile per layer. Same clamp and sampler as grid 1`
  `// in tile_pages.wgsl, selected once when the tile texture is created.`
  `fn tile_in_bounds(id: u32) -> bool {` … `return id < textureNumLayers(tiles);`
  and a second grid variant `const TILE_EDGE = 16;` … `let grid = textureDimensions(tiles).x / u32(TILE_EDGE);`
  … `return textureLoad(tiles, origin + at, id / (grid * grid), 0);`.
  So block textures are now a **16px tile grid inside a texture array** with two
  layouts (1 tile per layer, or grid-per-layer) chosen at texture creation.
- `PEBBLE_NOCULL` still present (`0x142e63df0`).

## 1.6 Window and startup sequence

This is the biggest change. The 1602 splash was a 320x90 `STATIC` window with
`CreateWindowExW(0x88, "STATIC", L"Loading Pebble…", 0x90800201, centered, 320, 90, …)`
created by thread entry `0x140600C60` (function `0x140600C60..0x140600EE1`, 0x281 bytes).

2001 equivalent: the startup UI lives in two adjacent functions
**`0x14098EFB0..0x14098F44D`** (0x49d) and **`0x14098F450..0x14098FB8E`** (0x73e);
the window-creating one is `0x14098F450`.

Verified from bounded disassembly of `0x14098F450`:

```
0x14098f473  lea rax,[rip+0x1d568e0]      -> 0x1426e5d5a  "STATIC"
0x14098f482  lea rax,[rip+0x1d568d7]      -> 0x1426e5d60  "Loading Pebble..."
0x14098f4a6  lea rcx,[rsp+0x68] ; lea rdx,[rsp+0x100] ; call 0x14069ec80   ; widen
0x14098f50b  c744243896000000  mov dword [rsp+0x38], 0x96    ; height 150
0x14098f513  c7442430e0010000  mov dword [rsp+0x30], 0x1e0   ; width  480
0x14098f51b  b988000000        mov ecx, 0x88               ; WS_EX_TOPMOST|WS_EX_TOOLWINDOW
0x14098f520  4889fa            mov rdx, rdi               ; class "STATIC"
0x14098f523  4531c0            xor r8d, r8d               ; title = NULL
0x14098f526  41b900008090      mov r9d, 0x90800000        ; WS_POPUP|WS_VISIBLE|WS_BORDER
0x14098f52c  e81be77401        call CreateWindowExW
```

Children created through helper `0x140922610(parent, class, text_ptr, text_len, style, x, y, w, h)`:

| child | class | text | x,y | w,h | style |
|---|---|---|---|---|---|
| 1 (`0x14098f58f`) | STATIC | `Loading Pebble...` | 0x10,0xC | 0x1c1,0x4e | 0x11 |
| 2 (`0x14098f5d3`) | BUTTON | `Keep waiting` | 0x88,0x62 | 0x96,0x22 | 0xc |
| 3 (`0x14098f612`) | BUTTON | `Cancel` | 0x130,0x62 | 0x96,0x22 | 0x6 |

Message loop in the same function (`PeekMessageW` `0x14098f6bc`, `DispatchMessageW`
`0x14098f69c`, `TranslateMessage` `0x14098f6a4`). On `WM_LBUTTONUP` (`0x202`) on child 3
(`Cancel`) it sets a byte at `0x1433c6031` to 1 (`0x14098f6e7`); on child 2 it resets the
timer. `ShowWindow` at `0x14098fa11` is called on **child 2 only** with
`SW_SHOWNA` (8) once elapsed >= `0x1e`, else `SW_HIDE` (0) - i.e. the "Keep waiting"
button appears after 30 s; the splash itself is shown purely by `WS_VISIBLE`.

Startup step labels (`.rdata` `0x1426e5c60`, one 312-byte run):
`Drawing the first frame`, `Preparing the game`, `Preparing visual effects`,
`Loading textures`, `Preparing the window`, `Starting the graphics driver`,
`Finding compatible graphics`, `Opening the game window`, `Starting audio`,
`Loading fonts`, `Loading settings`, `Loading game files`
(actual order is the reverse of the table order).

Elapsed-time formats: `0x1426e5d9a` ` (`, `s)`, `0x1426e5da3` ` (`, `]s)`,
`0x1426e5daa` `If the driver stops responding, close Pebble and reopen it to try another graphics option.`,
`0x1426e5e05` `Cancelling when the current step returns...` next to thread name
`startup-watch` and `cancel`.

Thread teardown (same code shape as 1602's `0x140C0A2E0`, same size 0x9d):
**`0x141A97C50..0x141A97CED`**, `PostThreadMessageW(thread_id, 0x12 /*WM_QUIT*/, 0, 0)`
at `0x141a97c81`, then join.

`pebble-splash` thread name exists in both builds (1602 `0x142562f27`,
2001 `0x142e631b0`).

### 1.6.1 `no-splash` patch site for 2001 (exact bytes)

`41 B9 00 00 80 90` (`mov r9d, 0x90800000`) occurs **exactly once** in the 2001 image.

- instruction VA **`0x14098F526`**, file offset `0x98E926`
- original bytes: `41 B9 00 00 80 90`
- patch (clear `WS_VISIBLE` 0x10000000): `41 B9 00 00 80 80`
- minimal patch range: VA **`0x14098F528`**, original `00 00 80 90` -> `00 00 80 80`
  (file offset `0x98E928`)

The `ShowWindow` in this function targets the "Keep waiting" button, so clearing
`WS_VISIBLE` at creation is sufficient to hide the splash (children are `WS_CHILD`).
This is the same technique as the 1602 mod, only the site and the style value changed.
No 2001 equivalent of the "320x90 / SS_CENTER" style bits exists any more - the text is
in child controls.

### 1.6.2 "first frame shown" path

The startup-log writer in 2001 is function **`0x141A59F10..0x141A5B8DD`**; it
references the log literal block at `0x142eb28b6`:

`could not start: start_failed first frame shown window presentation submitted cancelled while loading panic: crash.txt starting`

`0x141a5a6ea` loads the address of `first frame shown` (`0x142eb28e8`).
New markers vs 1602: `window presentation submitted`, `cancelled while loading`,
`awaiting first window presentation` (`0x142eb35e2`), `startup-watch`,
`startup-delivery`, `handoff pending` (`0x142eb370d`), all 0 matches in 1602.
`startup.txt` is still `%APPDATA%\Pebble\startup.txt` (`0x142eb2c40` `gpu.txt`, `HOME`,
`USER`, `startup.txt`).

## 1.7 Startup diagnostics (new in 2001)

Endpoint: **`/api/startup/v1`** (`0x142eb31ac`; 0 matches in 1602) on the configured
website. Queue and delivery literals (`0x142eb33e8`..`0x142eb3490`):

```
pebble-shop-v1  2026122001  diagnostics-off  off  startup-queue  PEBBLE_NO_DIAGNOSTICS
offline  .lock  PEBBLE_HANDED_OFF  startup-delivery  .tmp
https://pebbleworlds.com  installed.txt  portable.txt  PEBBLE_SAVES  PEBBLE_QA  ...
```

Payload field names (adjacent slices, `0x142eb3868` / `0x142eb38a8`):
`adapter backend deviceType driver route badRoutes scale startup first_frame handedOff`
and `install build windows-x64 events 0.1.0`.

README.txt of the 2001 zip states the policy verbatim:

> Startup diagnostics use a random install ID, build, graphics category and timing
> to identify launch problems. Turn Diagnostics off in Settings to clear the queue.
> For an offline first start, set PEBBLE_NO_DIAGNOSTICS=1 before launching.

In-game: Settings has a `Diagnostics` toggle (`0x1426a4ef`, with
`Restart the game to apply changes.`), and the failure dialog shows
`Diagnostic code ` + `Copy diagnostic code `.

## 1.8 Update and distribution

The update mechanism is unchanged in kind - `/api/latest` on the web URL, a zip staged
as `.zip.part`, size + content verification, unpack with the system
`%SystemRoot%\System32\tar.exe -xf -C` - but 2001 changes the layout markers and the
failure texts.

2001 updater block (`0x142eb35c0`..`0x142eb3900`), verbatim runs:

```
awaiting first window presentation  Pebble/Pebble.pak  Pebble/Pebble.exe  this build stopped while starting
/api/latest  website answered   the website's update details are invalid  .zip.part  .unpacking
Build  ^ could not start. Reinstall from pebbleworlds.com to repair the game. Your saves are separate.
handoff pending  Pebble update: could not open   : 
SystemRoot C:\Windows System32 tar.exe -xf -C  unpacking failed (  )
the download has no Pebble in it  An installed update needs repair. Reinstall from pebbleworlds.com.
download answered   save_ms diag_save_raw_bytes identities  PWI2
first_frame  definition deviceType driver route badRoutes scale  Pebble build   0.1.0
startup  pebble-reports  handedOff  radeon basic render llvmpipe swiftshader
```

and (`0x142eb3487`):

```
https://pebbleworlds.com  installed.txt  portable.txt  PEBBLE_SAVES  PEBBLE_QA  PEBBLE_WEB_URL
PEBBLE_SERVER  PEBBLE_ASSETS  PEBBLE_BROWSER  PEBBLE_BROWSER_INPUT_SOCKET
The downloaded build could not be verified. Reinstall Pebble from pebbleworlds.com. Your saves are separate.
.ready  updates  update.lock  .failed
```

New or changed vs 1602:

| item | 1602 | 2001 |
|---|---|---|
| layout markers | none | `installed.txt`, `portable.txt` (shipped zip has `portable.txt` = `zip`) |
| archive payload path | `Pebble/Pebble.exe`, `Pebble/assets` | `Pebble/Pebble.exe`, `Pebble/Pebble.pak` |
| build in updater block | not there | `2026122001` at `0x142eb33f6` |
| build gate text | `build <n>: would not start on this computer: waiting for a newer one` | `Build <n> could not start. Reinstall from pebbleworlds.com to repair the game.` |
| verification failure | `the download doesn't match what the website described` | still present? (not found as one run; `The downloaded build could not be verified. …` is new) |
| update UI failure | `The update didn't download.Try again` | `Update failed. Reinstall from pebbleworlds.com.Try again` (`0x1426b2c3c`) |
| zip-in-place check | none | `run from inside the zip` / `Pebble is still inside the zip file, so it can't start.` / `Close this, go to your Downloads folder, right-click the Pebble zip and choose "Extract All...", then open the new Pebble folder and double-click Pebble.exe.` (`0x142eb2978`) |

Update UI strings (`0x1426b2bb8`): `This server runs a newer Pebble.`, `Finding the update`,
`Download the newest one from pebbleworlds.com.`, `Downloading the update... {progress}%`,
`The update is ready. Restart to play.`, `Update failed. Reinstall from pebbleworlds.com.`,
`Try again`.

Account/sign-in flow (`0x142eb30f0`..`0x142eb32f0`): `{"kind":"Hung"`, `install-id`,
`http`, `https`, `/api/device/poll`, `Content-Type`, `application/json`,
`/api/device/start`, `/api/device/download`, `/api/game-login`, `/activate?code=`,
`downloadToken`, `pb_`, `Pebble.app/Contents/MacOS/pebble`, `Pebble.exe`, `Pebble.signin`.
The `Content-Type: application/json` header and the `{"kind":"Hung"}` idle state, which
DISTRIBUTION.md recorded as non-contiguous for 1602, are now contiguous ASCII.

Telemetry endpoints unchanged: `/api/game-start`, `/api/game-crash`, `/api/game-report`
next to `src/multiplayer/telemetry.rs` (`0x1426c6d61`..), spool `pebble-reports`
(`0x142eb38af`).

## 1.9 Asset bundle (new in 2001)

```
0x142eb3b30  Pebble runtime asset bundle v1
0x142eb3b58  package-manifest.json  textures/blocks  textures/items  textures/fx
             Required game files are missing.  These game files belong to a different version.
             Some game files are damaged.  Pebble cannot read its game files. Check folder permissions.
             A required texture is missing.  A required font is missing.
0x142eb3c79  Reinstall the complete game from https://pebbleworlds.com. Keep your saves, settings and sign-in folder.
```

with `src/assets/pack.rs` (`0x142e62988`) and the updater's `Pebble/Pebble.pak` path.
The shipped 2001 zip does **not** contain a `.pak` - it ships `assets\` next to the exe
and `portable.txt` = `zip` - so the bundle is an alternative packaging read by the same
loader (assets dir or pak).

## 1.10 Engine / stack

No crate version changed: `wgpu-hal-30.0.2`, `naga-30.0.2`, `winit-0.30.13`,
`rodio-0.23.0`, `image-0.25.10`, `base64-0.23.1`, rustc commit `20ddd017…` all still
occur. What changed is the build tree name embedded in the binary:

- 1602: `/tmp/pebble-public-2026121602/cargo/x86_64-pc-windows-gnu/release/...`
- 2001: `/build/pebble-stability/build/release-2026122001/win-cargo/x86_64-pc-windows-gnu/release/...`
  (`0x142f3e0a8`)

No `/Users/…` path occurs in 2001 either (build host user unknown).

---

# 2. Complete 2001 content per document

## 2.1 `docs/src/render/RENDERER.md` (2001)

> # Renderer and shader layer
>
> Target: build `2026122001` (`Pebble.exe`, 54,460,928 bytes, image base `0x140000000`,
> SHA-256 `25bc1854…1816`).
>
> Shader modules named in the image (11): `common.wgsl`, `post.wgsl`, `sky.wgsl`,
> `terrain.wgsl`, `ui.wgsl`, `void_skin.wgsl`, `waterfx.wgsl`,
> **`tile_pages.wgsl`** and **`room_globals.wgsl`** (new in 2001), plus the wgpu-internal
> `blit.wgsl` and `timestamp_normalization.wgsl`.
>
> Block texturing now goes through a tile-page layer (`src/render/tile_pages.rs`,
> `0x142e62a00`). Two layouts are selected once when the tile texture is created:
> one logical 16px tile per array layer, or a square grid of 16px cells per layer.
> Readable WGSL in `.rdata` at `0x142e62a50`:
>
> ```wgsl
> // A single logical 16px tile per layer. Same clamp and sampler as grid 1
> // in tile_pages.wgsl, selected once when the tile texture is created.
> fn tile_in_bounds(id: u32) -> bool {
>     return id < textureNumLayers(tiles);
> }
> fn tile_load(pixel: vec2<i32>, id: i32) -> vec4<f32> {
>     let at = clamp(pixel, vec2<i32>(0), vec2<i32>(15));
>     return textureLoad(tiles, at, id, 0);
> }
> ```
>
> and the grid variant (`0x142e60c99`):
>
> ```wgsl
> const TILE_EDGE = 16;
> fn tile_in_bounds(id: u32) -> bool {
>     let grid = textureDimensions(tiles).x / u32(TILE_EDGE);
>     return id < grid * grid * textureNumLayers(tiles);
> }
> fn tile_load(pixel: vec2<i32>, id: i32) -> vec4<f32> {
>     let grid = i32(textureDimensions(tiles).x) / TILE_EDGE;
>     let slot = id % (grid * grid);
>     let origin = TILE_EDGE * vec2<i32>(slot % grid, slot / grid);
>     let at = clamp(pixel, vec2<i32>(0), vec2<i32>(TILE_EDGE - 1));
>     return textureLoad(tiles, origin + at, id / (grid * grid), 0);
> }
> ```
>
> `room_globals.wgsl` is new and suggests the room/cutaway globals were split out of
> `terrain.wgsl`. New render module `src/render/mist.rs` (`0x142e5ff4c` region).
> No shader text-window re-extraction was done for 2001 in this pass; the 1203-based
> windows in the old document remain unverified for 2001 (gap).

## 2.2 `docs/src/render/BACKENDS.md` (2001)

> # Choosing a GPU backend
>
> Current build: `2026122001` (`Pebble.exe`, 54,460,928 bytes, image base `0x140000000`,
> SHA-256 `25bc1854…1816`).
>
> Precedence (unchanged): `PEBBLE_GPU` env, then `WGPU_BACKEND` env, then
> `%APPDATA%\Pebble\gpu.txt`.
>
> Backend names (enum order unchanged) at `0x14276d7d0`:
> `dx12`, `vulkan`, `metal`, `gl`, `software`; pointer array `0x142770770`,
> length bytes `0x1427707a8` = 4,6,5,2,8.
>
> ## gpu.txt
>
> One directive per line: `use <backend>`, `trying <backend>` (synonym), `bad <backend>`
> (exclusion), `build <n>` (apply only to that build). Prefix literals at
> `0x142e7bf79` (`build `), `0x142e7bf84` (`use `), `0x142e7bf8d` (`bad `),
> `0x142e7bf96` (`trying `).
>
> Example:
> ```
> build 2026122001
> use vulkan
> ```
>
> Adapter-type classification is unchanged (`llvmpipe`, `swiftshader`, `softpipe`,
> `warp`, `basic render`, `apple m`, `intel uhd`, `nvidia geforce`, `radeon`, …).
>
> Log lines: `adapter: <name> (<backend>, <type>, driver <ver>)`,
> `limits: 2d textures up to <n>, <n> tile layers, 3d up to <n>`,
> `GPU device ready`, `unsupported graphics limits: <n>` (new), and on failure
> `no window surface: …`, `no GPU device on <backend>: …`, `no unused compatible adapter`.
>
> ## Graphics failure recovery (new in 2001)
>
> `Pebble could not start graphics.` dialog with `Try safe graphics once`,
> `Copy diagnostic code`, `Close` and `Help at https://pebbleworlds.com`; texts
> `No compatible graphics adapter was available.` and
> `Update your graphics driver or visit https://pebbleworlds.com for help.`
> (`0x142e630c6`, `0x142e63119`). Retry bookkeeping: `gpu.lock`, `gpu-attempts.txt`,
> `explicit-retry`, `PEBBLE_RESET_GPU`, `PEBBLE_NO_DIALOG` (`0x142e63068`).

## 2.3 `docs/src/render/NO_GPU.md` (2001)

Same procedure as 1602 (Mesa lavapipe + ICD registration + `use vulkan`) with the
build number updated:

```
build 2026122001
use vulkan
```

The expected log now reads `adapter: llvmpipe (…, Vulkan, Cpu, driver …)` /
`limits: …` / `GPU device ready` (the 1602 document's `GPU device ready` line is
still correct; there was never a literal `pebbleGPU device ready` in either binary -
0 matches in both).

## 2.4 `docs/src/ENGINE.md` (2001)

> # Engine architecture
>
> Pebble runs on its own Rust engine in one `pebble` crate and one binary.
> Target: build `2026122001`, PE32+ x86-64, 54,460,928 bytes, image base
> `0x140000000`, SHA-256 `25bc1854…1816`.
>
> Stack unchanged from 1602: wgpu 30.0.2 (wgpu-core, wgpu-hal, naga),
> winit 0.30.13, glow/glutin_wgl_sys GL fallback, glam, image 0.25.10 + fontdue,
> rodio 0.23.0 + cpal/WASAPI + symphonia, hyper-style HTTP client + native-tls
> (SChannel), serde. rustc `20ddd017…` from 2026-11-25, x86_64-pc-windows-gnu.
>
> New first-party modules in 2001: `src/assets/pack.rs`, `src/render/tile_pages.rs`,
> `src/render/mist.rs`, `src/startup/package.rs` (`src/startup.rs` still exists).
>
> Install layout now has two markers: `installed.txt` (installed copy) and
> `portable.txt` (shipped zip has `portable.txt` containing `zip`); the game also
> refuses to run from inside a zip (`Pebble is still inside the zip file, so it can't start.`).
> Runtime assets may be an `assets\` directory or a `Pebble.pak` bundle
> (`Pebble runtime asset bundle v1` + `package-manifest.json`).

## 2.5 `docs/src/README.md` (2001 index rows that change)

| Rust source (2001) | Our docs |
|---|---|
| `src/render/mod.rs`, `src/render/tile_pages.rs`, `src/render/mist.rs` | `render/RENDERER.md`, `render/BACKENDS.md`, `render/NO_GPU.md` |
| `src/startup.rs`, `src/startup/package.rs` | `loadbar.md`, `game/DISTRIBUTION.md` |
| `src/assets.rs`, `src/assets/pack.rs` | `ENGINE.md`, `game/DISTRIBUTION.md` |
| `src/game.rs` | `game/DISTRIBUTION.md`, `game/UPDATE_ARCHIVE.md` |

Counts are not available for 2001 yet (the 2001 source map is being built by the
shared BN pass - gap).

## 2.6 `docs/src/loadbar.md` (2001)

> # `src/loadbar.rs` - startup loading bar
>
> In 2001 the native startup window is no longer a bare splash: it is a 480x150
> `STATIC` popup (`0x14098F450`) with a `Loading Pebble...` label, a progress line
> driven by 12 step labels, and `Keep waiting` / `Cancel` buttons; it can cancel
> start-up (`Cancelling when the current step returns...`, log marker
> `cancelled while loading`). The `src/loadbar.rs` module still exists in 2001
> (the adapter-name table at `0x1426df9e1` sits next to its path string).
> The 1602 `src/loadbar.rs:246:33` `RefCell already mutably borrowed` panic was not
> re-verified on 2001 (gap: needs the 2001 source map).

## 2.7 `docs/src/game/DISTRIBUTION.md` (2001)

> # Distribution, self-update and telemetry
>
> Current target: build `2026122001`, `Pebble.exe` 54,460,928 bytes,
> image base `0x140000000`, SHA-256 `25bc1854…1816`.
>
> ## Artifact
> PE32+ x86-64, unsigned, no manifest, version resource `Pebble 0.1.0`, language
> en-US. Build stamp `2026122001` at VA `0x142eb33f6` (inside the updater string
> block, next to `pebble-shop-v1` and `diagnostics-off`), and again in the build
> path at `0x142f3e0e9`.
>
> ## Install layout
> `%APPDATA%\Pebble\updates\<build>\Pebble\` holds the updatable copy
> (`Pebble/Pebble.exe`, `Pebble/Pebble.pak`). `installed.txt` marks an installed
> copy, `portable.txt` a portable/zip copy (the 2001 zip ships `portable.txt`
> containing `zip`). `%APPDATA%\Pebble\` holds `gpu.txt`, `startup.txt`,
> `crash.txt`, `crash-sent.txt`, `pebble-reports\`, `updates\`.
>
> ## Update flow
> 1. `GET <web>/api/latest` -> manifest with per-platform `build`, `url`, `sha256`, `size`
>    (field names `platforms build url sha256 size`, `0x142e57dd2`).
> 2. Download to `.zip.part` beside the target; verify size and content
>    (`The downloaded build could not be verified. Reinstall Pebble from pebbleworlds.com. Your saves are separate.`).
> 3. Rename, unpack with `%SystemRoot%\System32\tar.exe -xf <zip> -C <dir>`
>    (`.unpacking`, `unpacking failed (`, `the download has no Pebble in it`).
> 4. `.ready` marker, `update.lock`, `.failed` suffix; relaunch (`handoff pending`,
>    `PEBBLE_HANDED_OFF`, `startup-delivery`).
>
> Failure texts: `Build <n> could not start. Reinstall from pebbleworlds.com to repair the game. Your saves are separate.`,
> `An installed update needs repair. Reinstall from pebbleworlds.com.`,
> `The update is ready. Restart to play.`, `Update failed. Reinstall from pebbleworlds.com.`
>
> ## Startup diagnostics (new)
> The client posts a startup record to `<web>/api/startup/v1` with a random install
> ID, build, graphics category and timing (`install`, `build`, `windows-x64`,
> `events`, `adapter`, `backend`, `deviceType`, `driver`, `route`, `badRoutes`,
> `scale`, `startup`, `first_frame`, `handedOff`, `0.1.0`). The record is queued in
> `startup-queue` (with `.lock`, `offline`, `.tmp`, `startup-delivery`) and retried
> later. Disable: Settings > Diagnostics (writes `diagnostics-off`; takes effect
> after restart) or `PEBBLE_NO_DIAGNOSTICS=1` in the environment.
>
> ## Telemetry and crash reporting
> `/api/game-start`, `/api/game-crash`, `/api/game-report` (unchanged), spool
> `pebble-reports`, markers `first_frame`, `handedOff`.
>
> ## Website funnel
> Unchanged: device-code sign-in (`/api/device/start`, `/api/device/poll`,
> `/activate?code=`, `/api/game-login`), `PEBBLE_NO_BROWSER` suppresses the browser,
> Ko-fi monetisation (`https://ko-fi.com/pebblegamer`, `shop-items.json` embedded).

## 2.8 `docs/src/game/UPDATE_ARCHIVE.md` (2001)

> # Update archive and sync-fix retirement checklist
>
> The 1602 sync-fix status section carries over unchanged for 2001 in kind
> (the sync-fix table is about server/client protocol fixes, not this feature
> group). Update procedure: replace the build number and hash with
> `TARGET_BUILD = 2026122001`, `SOURCE_SHA256 = 25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
> re-run `_re/harvest_offsets.py`, then `python -m mods.clientside.src.launcher --dry-run`
> against the 2001 exe and rebuild every patcher whose byte anchors moved - starting
> with `no_splash` (new site `0x14098F528`).
> Note `portable.txt` (content `zip`) must stay next to the exe when running from an
> extracted zip, and the `gpu.txt` `build` line must be `2026122001`.

---

# 3. What our launcher / driver must change for 2001

1. **Build constants** - `mods/clientside/src/launcher.py`: `BUILD = "2026122001"`;
   install-root candidates become `%APPDATA%\Pebble\updates\2026122001\Pebble` then
   `%LOCALAPPDATA%\Programs\Pebble`.
2. **`no-splash`** - replace `no_splash_1602.py` with a 2001 version:
   `SOURCE_SHA256 = 25bc1854…1816`, `TARGET_BUILD = 2026122001`,
   `SPLASH_STYLE_VA = 0x14098F528` (or patch the full instruction at `0x14098F526`),
   original `00 00 80 90` -> `00 00 80 80`
   (`mov r9d, 0x90800000` -> `0x80800000`).
3. **Window finding / autologin** - the splash top-level window now has **no title**
   (title = NULL) and is 480x150; the real winit window is still titled `Pebble`.
   Keep filtering on `IsWindowVisible` + title `Pebble`.
4. **Startup waits** - startup can now be *cancelled* and can show a modal graphics
   failure dialog (`Pebble could not start graphics.`). A driver that waits for
   `first frame shown` in `startup.txt` should also handle `start_failed`,
   `cancelled while loading` and `awaiting first window presentation`.
5. **Environment** - all current launcher env vars still work. Add
   `PEBBLE_NO_DIAGNOSTICS=1` for offline/test runs (otherwise the client queues a
   startup record for `/api/startup/v1`), and consider `PEBBLE_RESET_GPU` when
   clearing a stuck `gpu.lock`/`gpu-attempts.txt`.
6. **`gpu.txt`** - write `build 2026122001` (the old `build <n>` gate text is gone but
   the directive is still parsed).
7. **`portable.txt`** - when launching from an extracted folder, keep the shipped
   `portable.txt` (content `zip`) next to the exe; `installed.txt` marks an installed copy.

---

# 4. Confidence and gaps

**High confidence** (byte-verified, unique occurrences):
- build `2026122001`; PE layout; sizes/hashes; unchanged crate versions.
- no-splash patch site `0x14098F526` (`41 B9 00 00 80 90`, unique) and the 480x150
  STATIC window with its three children; teardown `0x141A97C50`.
- `gpu.txt` directive set; backend name table `0x14276d7d0`; adapter heuristic list.
- presence/absence of each quoted literal (substring search on the full image).
- `directx` alias gone (0 matches); `would not start on this computer` gone (0 matches).
- new `/api/startup/v1`, `PEBBLE_NO_DIAGNOSTICS`, `installed.txt`/`portable.txt`,
  `Pebble.pak`, `package-manifest.json`, `src/startup/package.rs`, `src/assets/pack.rs`,
  `src/render/tile_pages.rs`, `tile_pages.wgsl`, `room_globals.wgsl`, `src/render/mist.rs`.

**Medium confidence** (inferred):
- The exact literal boundaries of concatenated env names (`PEBBLE_CONNECTED_TEXTURES`
  vs `…_NO_JOIN`, `PEBBLE_SNAPSHOT_LANGUAGE`, `PEBBLE_PIXEL_ACTORS`, `PEBBLE_QA`).
- That clearing `WS_VISIBLE` alone hides the splash (the only `ShowWindow` in that
  function targets the "Keep waiting" button; no `ShowWindow` on the splash hwnd was
  found in the two startup-UI functions).
- The startup step order (the table order is reversed relative to execution).

**Gaps**:
- No 2001 source map / decompilation in this pass, so no 2001 function names for the
  backend resolver or the word matcher, and no re-verification of the `loadbar.rs:246`
  panic.
- Alias words for backends could not be confirmed removed (only `directx` is provably
  absent).
- Shader text windows were not re-extracted for 2001 (only the readable `tile_pages`
  and `tile_pages.wgsl` fragments were quoted).
- The `/api/latest` manifest for build 2001 was not fetched (no network call made);
  the archive URL and SHA-256 for 2001 are unknown.
- `installed.txt` / `portable.txt` semantics are inferred from their presence next to
  the updater strings and the shipped `portable.txt` = `zip`; not decompiled.
