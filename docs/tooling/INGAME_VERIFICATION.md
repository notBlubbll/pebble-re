# In-game verification from an agent shell

A build that reaches the main menu has not been verified. This note describes
the background driver and the end-to-end checker
(`mods/clientside/src/verify_ingame.py`) that prove a client actually joins a
world and stays there.

The driver is the Rust tool `bglogin`, which lives in znw_pb-server
(`mods/bglogin/native/`) with the other server-owned tools. pebble-re's
`mods/clientside/src/bglogin.py` is a thin shim: it finds the crate through the
extra-mod roots, builds it (`cargo build --release`) when the binary is missing
or stale, and wraps its subcommands for `verify_ingame.py`. The tool keeps every
safety rule of the original Python driver (see the sections below).

## Why not `autologin.py`

`autologin.py` sends keys with `keybd_event`, which delivers them to the
foreground window. An agent shell cannot bring the game window forward
(`SetForegroundWindow` is refused, `OSError: could not foreground window`), and
foregrounding would also take the keyboard away from the user.

## The input method: `PostMessageW`

The winit client processes ordinary window messages, so the driver posts the
same messages a focused window receives directly to the top-level HWND:

| step | messages |
|---|---|
| text | `WM_KEYDOWN(vk)` + `WM_CHAR(code)` + `WM_KEYUP(vk)` |
| Enter / Tab / Backspace | `WM_KEYDOWN` + (for Enter) `WM_CHAR(0x0d)` + `WM_KEYUP` |

This was verified against build 2026121602 and works the same on 2001, the
current build: the driver walked the main menu, the multiplayer notice, the
sign-in form, "Play as <name>", the realm select and chat commands while the
window was never focused (`GetForegroundWindow` stayed on another process) and
was later moved off-screen entirely.

The alternatives were not needed and are not implemented: `AttachThreadInput`
+ `SetForegroundWindow` still disturbs the user, and UI Automation or
`SetCursorPos` + `mouse_event` clicks steal the pointer.

Notes:

- The client first shows a `Loading Pebble…` window and later the real
  `Pebble` window with a different HWND; the driver waits for the first frame
  (`startup.txt`) and then resolves the exact-title window.
- The launcher starts the game as a child process, so `--pid` may be the
  launcher pid: descendants are searched too.
- Several clients can run at once and all are titled `Pebble`; always narrow by
  pid and refuse to guess.

## The verification script

```powershell
python -m mods.clientside.src.verify_ingame --user znwtest1 --duration 90
```

It launches the modded client through the launcher with a throwaway saves root,
signs in (guest mode accepts `[A-Za-z0-9_]{3,24}`), joins Home and sends `.hub`,
then watches for `--duration` seconds. The target build defaults to
`builds.DEFAULT_ID` (2301 since 2026-12-23).
Useful flags:

| flag | effect |
|---|---|
| `--build ID` | target a registered build (`2103` default, `2001`, `1602`); it selects the client install, turns on the 2001-generation sign-in flow and chat key |
| `--native-mods IDS` | pass a hook list (or `all`) to the launcher |
| `--no-extra-mods` | built-in roster only |
| `--mods-dir DIR` | explicit `.pbmod` packages |
| `--launcher-cwd DIR` | run another checkout's launcher (e.g. the pre-move worktree as a control) |
| `--saves DIR` | reuse a throwaway profile; accounts are re-signed-in unless `--resume` |
| `--server HOST:PORT`, `--web-url URL` | point at a server or a relay |
| `--no-park` | leave the test window on screen (default: moved off-screen) |
| `--visible` | place the window in free on-screen space without activating it; the window is resized to fit (largest 16:9 size, min 960x540) and placement is retried while another Pebble window blocks the desktop |
| `--visible-wait SECONDS` | how long `--visible` retries before giving up (default 120); then it parks, or fails with `--no-park` |
| `--screenshot PATH` | save a PrintWindow capture of the test window at the end of the run |
| `--shots DIR` | save a timestamped capture every 10 s of the watch |
| `--linger SECONDS` | stay in Home before joining the Hall (portal previews draw there) |
| `--walk/--turn/--look SECONDS` | try to move/rotate the camera with background input, starting `--walk-after` seconds after the join (default 40, while the Hall loads the keys are ignored); `--walk-key w/a/s/d` picks the movement key |
| `--inject-marker` | relay the connection and inject the Hall snowman marker (`_re/snowman_relay.py`) |
| `--relay-drop TYPES` | relay and suppress these server frame types (comma list); a diagnostic for a client that drops on one frame, not needed for a normal run |
| `--screenshots DIR` | PrintWindow captures of each drive step |
| `--keep` | leave the client running for debugging |

Exit code 0 is PASS, 1 is FAIL; `--json` prints a machine-readable summary.

## Unattended / locked session (slow mode)

On a disconnected or locked Windows session (`query user` shows the `>` row as
`Disc`/`Locked`, or `LogonUI.exe` is running) Windows composes no window: a test
client runs about **one tick per second**, its first pose arrives about 90-95 s
after the server's `join ... for <player>` line (healthy: 0.1-1.3 s), every
PrintWindow capture is a black PNG (typically 5501 bytes) and typed input can
drop keystrokes. `verify_ingame` detects this at start (also via the measured
join-to-first-pose delay) and prints one line:

```
environment: session disconnected/locked - the client will run at about one tick per second (expected ~95 s to first pose, no window captures)
```

In slow mode the waits are scaled (first pose 180 s, login 180 s, default
`--duration` 120 s, etc.) and the PASS/FAIL line names the mode. Connected
sessions keep the fast timings unchanged.

- **Sign-in retry.** If the form produces a different account name (a dropped
  keystroke), the driver closes that client and retries with `name2`, `name3`
  (at most 3 attempts) instead of raising.
- **Keystroke pacing.** `bglogin --slow` spaces every typed character 1.5 s
  apart for chat opening, command text and Enter, as well as the sign-in form.
- **Delivery verification.** After each chat command `verify_ingame` waits for
  the client's `channel_chat` frame with the exact command text in the server
  log, retries up to 3 times, and reports the attempt count and delivery result
  in the PASS/FAIL evidence; an undelivered command is an explicit FAIL.
- **Capture honesty.** An all-black PrintWindow result is recorded as
  `screenshot: BLACK (session not composed)`. The fallback is the game's own
  screenshot: posting `F2` (`VK 0x71`) makes the client write a real PNG to
  `<saves>\screenshots\pebble-<epoch-ms>.png`, and the evidence says it came
  from the game.

## Build 2301 (the default), 2103 and 2001

Build `2026122301` is THE build: `verify_ingame` and the launcher default to it,
so `--build 2301` is normally unnecessary; pass `--build 2103` or `--build 2001`
for the previous builds. All three are driven the same way (posted messages
only); 2103 and 2301 keep 2001's start-up and menu flow (the password form, T
opens chat, the world joins right after sign-in - `bglogin drive::modern` lists
them). Run from a worktree, pass `--server-log-dir` or the tool reads the
server log next to that worktree and finds no `hello`:

- **No title-menu sign-in.** Play goes to the server list; selecting the server
  opens a winit-drawn sign-in form (no child controls). The form's text fields
  only accept typed text after a posted **left click** focuses them
  (`WM_MOUSEMOVE` + `WM_LBUTTONDOWN`/`WM_LBUTTONUP` with client coordinates, no
  `SendInput`, no cursor move), and the Sign in button is a posted click as well.
  The driver computes the widget positions as fractions of the client area
  (username/password fields and Sign in), so a resized window still works.
- **Account safety.** 2001 can fall back to its compiled-in default account
  (the shared dev account `test`) when no usable account file exists. `bglogin
  join --build 2001` therefore seeds an unparseable `account-<64 hex>.json`
  latch, which makes the client show the form instead. The form is then filled
  with the throwaway `--user` name, and `verify_ingame --build 2001` refuses to
  continue unless the server log shows a `hello` with that exact name.
- **Chat.** `T` opens chat (Enter opens the Game Menu in the world); Enter
  inside the chat box sends. `bglogin command --build 2001` does that.
- **Startup marker.** There is no `first frame shown` line any more; startup
  ends with `window presentation submitted` (`saves::first_frame_shown` accepts
  either). A failed or cancelled start (`could not start`, `start_failed`,
  `cancelled while loading`) stops the wait with the client's own message.
- **Startup window.** The splash is now an untitled 480x150 `STATIC` dialog
  ("Loading Pebble...", "Keep waiting" after 30 s, "Cancel"). It has no title,
  so the window search ignores it; the real window is still titled `Pebble`.
- **GPU retry files.** `gpu.lock` / `gpu-attempts.txt` in the saves root are the
  client's graphics retry bookkeeping. The launcher passes
  `PEBBLE_NO_DIAGNOSTICS=1` for 2001 and only clears the retry state with
  `--reset-gpu` (`PEBBLE_RESET_GPU=1`).
- **Parked vs visible.** Since the 2026-12-21 11:33 reboot the parked
  (off-screen) window ignores the posted Sign-in click, so a 2001 run must stay
  visible: pass `--visible` to `verify_ingame` (or `--no-park` to
  `bglogin join`, `park=False` from Python). The sign-in clicks are fractions of
  the client area aimed at the middle of each field row (username, password,
  Sign in); that placement is the fixed one in znw main (cf215f9). This applies
  to 2103 as well - a 2103 run verified on 2026-12-21 used `--visible`.

```powershell
python -m mods.clientside.src.verify_ingame --user znwtest2001x `
    --duration 60 --shots C:\temp\shots --command .home --command .hub
```

## What PASS proves

- the game process is alive after the watch window,
- the server log keeps receiving `poses_moving` entries for that account (no
  gap over 10 s; it catches a hung or disconnected client),
- no `close` lines appear after the join,
- no new `Pebble.exe.*.dmp` in `%LOCALAPPDATA%\CrashDumps` and no
  `<saves>\crash.txt` (the client's panic report).

The server log is read from the sibling `znw_pb-server\runtime\logs`
(`--server-log-dir` overrides it). Attribution is by the account name in
`hello`/`welcome` and by the player id in `poses_moving`; `joined` frames carry
no player id, so a concurrent join of the same realm by another client is the
one ambiguity - in practice the join happens right after our command.

## The marker relay (`--inject-marker`)

The shared dev server sends the Hall snowman marker only to the first client
in the Hall (`_hallSnowmanActive`), so a test client joining later never
exercises the marker path - the path that crashed relocated clients. With
`--inject-marker`, `_re/snowman_relay.py` relays the client's connection and
injects the same `error` frame after its Hall `joined` frame (it also rewrites
an old `\u0001\u0003snowman` marker to the current `\u0001\u0010snowman`). The
relay log is evidence: `snowman marker injected by relay: True`. The relay also
records which realms the client joined and which chat lines it sent, which
attributes frames the server log cannot.

## Aiming and clicking (`look`, `bglogin click`)

A background client cannot turn the camera with the mouse, and world clicks were
not possible at all. Two additions close that gap on 2103:

- `look.command` (native, opt-in with `--native-mods look.command`):
  `.look <yaw> [pitch]` / `.look at <x> <y> <z>` writes the camera angles
  directly (see `MOD_COMMANDS.md`). Proven in game: `.look 90` turned the view,
  `.look 0 -90` looked down and `.look 0 90` up.
- `bglogin click --hwnd N [--x N --y N]` (Python `bglogin.click(hwnd)`): posts
  `WM_MOUSEMOVE` + `WM_LBUTTONDOWN`/`WM_LBUTTONUP` at the window centre (or at
  client coordinates). Verified in game on 2103: a left click broke the block
  under the crosshair in the editable Hub (`/edit`), so posted clicks do drive
  world interaction. `bglogin type` and `key --tab/--enter` also work while the
  window is parked: on 2103 the username field has focus when the sign-in form
  appears, so type, Tab, type, Enter signs in without any click.

## Known limits

- Portal previews only draw when a portal is in the client's view. Background
  input cannot reliably aim the camera, so a `hub_preview.*` hook may be
  injected without ever executing; `--look` / `--turn` try to rotate the view
  and `peek_realm` lines in the relay log show whether a preview was drawn.
- Which realm the client enters after sign-in is not fully deterministic: the
  welcome carries the last realm, and the realm-select Enter may join it
  instead of Home. `.hub` is therefore always sent, and `--linger` only has an
  effect when Home is actually entered.
- The client clears held movement keys when it loses focus, so walking is
  best-effort (`--walk` repeats `WM_KEYDOWN`).
- Chat typed while a realm is still loading is lost; the driver waits for the
  Home `joined` frame before sending commands.
- `--visible` can only place the window if some desktop area is free; a
  maximised game covers the whole work area, and then the window is parked
  instead of covering the user's game.  Only windows titled exactly `Pebble`
  count as blockers (a Discord window for a "Pebble" server does not), and the
  client window is resized when it is larger than the free area.
- The on-screen client still stalls for tens of seconds while the Hall
  snapshot loads; a pose gap during the join is a load stall, not a crash
  (process alive and poses resume afterwards).
- The relay also logs a sparse pose series (`pose [x,y,z] yaw ...`), the first
  frames after each `joined`, and every chat line, which is the attribution the
  truncated server log cannot give.
- `--relay-marker TEXT` (repeatable) starts the same relay and injects one more
  error-frame marker after the Hall join, Python escapes decoded - for the
  marker paths the server does not send to a test client on demand. On
  2026-12-23 `--inject-marker --relay-marker '\u0001\u0011CA#00000000'` drove
  both the snowman and the Hub potling path on 2301 (the potling stub's
  spawner call had crashed the client; znw `9bd5002`). The relay log names
  each injected marker.

## Safety rules

- Always use a throwaway `--saves` root. The script forces it on the launcher
  command line and deletes remembered accounts there unless `--resume`.
- Only close processes this script started (the launcher pid and its children).
  It never enumerates or kills other `Pebble.exe` processes.
- The window is moved off-screen by default so the user cannot close it by
  accident and it does not steal attention.
- Test accounts should be obviously synthetic (`znwtest1`, `agent...`): they
  appear in the user's roster and join notices.
