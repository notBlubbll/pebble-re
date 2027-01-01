# Native Rust mods

Compiled Rust replacements for the hand-assembled x86 stubs of the Python
memory mods. The goal is **1:1 behaviour**: a native hook must do exactly what
the assembly stub did, byte for byte in its observable effects, while being
written, reviewed and tested as Rust instead of hex.

Status: **pipeline verified; per-mod manifests, per-mod checks and extra-root
discovery in place; eleven hooks are on by default on build 2103** after their
in-game verification (2026-12-21). The `hub_snowman.immune` actor-hit immunity
hook and the five `hub_preview.*` portal-preview hooks are native and
server-owned (they ship in znw_pb-server, see section 8). The logic-bearing
Python mods are ported one at a time; each port is an independent agent job.
The first pebble-re-owned port is the `god_mode.damage` pilot
(`src/mods/god_mode.rs`), the worked example of
[section 6](#6-porting-a-python-stub-to-rust-step-by-step). All three hook
shapes the stubs need are implemented: `call`, function entry and the
mid-function `jmp` entry with dynamic stack alignment (section 6.4).

A native hook can be **opt-in** (`--native-mods a,b`), **on by default** for a mod
that declares its port ready (`"default": true` in its manifest entry, switched
off with `--no-native`) or **restricted to some builds** (`"builds": ["1602"]`).
Without any of that the launcher applies exactly the historical byte-patch
roster.

### Desktop refresh and VSync (2801, Windows Vulkan and DX12)

Select `--native-mods desktop_sync` or append `,desktop_sync` to a custom
list. `--native-mods all` includes both backends on 2801. For DX12 alone,
select `desktop_sync.dx12`. The game keeps its own VSync setting.

* `desktop_sync.window` gets the HWND from `VkWin32SurfaceCreateInfoKHR`
  at `0x1424fb23c`. Windows supplies the active path's rational refresh
  rate via `QueryDisplayConfig`. The subclass checks for a different monitor
  on `WM_WINDOWPOSCHANGED` and refreshes on display-mode or DPI changes.
  A missing rate disables the software guard. Cloned outputs use the slowest
  matching active rate.
* `desktop_sync.configure` at `0x142585896` maps Vulkan relaxed FIFO to
  strict FIFO at swapchain creation. Immediate and mailbox stay unchanged.
* `desktop_sync.present` at `0x142587fba` uses the cached period before
  `vkQueuePresentKHR`.
* `desktop_sync.dx12.window` at `0x1425284ed` captures the Win32 HWND in
  `rdi` before wgpu chooses its DXGI presentation system. It uses the same
  monitor cache and Windows notifications as Vulkan.
* `desktop_sync.dx12.present` at `0x14252ebcb` reads `edx` (interval) and
  `r8d` (flags) before the `IDXGISwapChain::Present` wrapper `0x142cc32c0`.
  Synchronized frames use interval 1 with `DXGI_PRESENT_ALLOW_TEARING`
  cleared. Interval 0 keeps the game's flags and bypasses pacing.

On either backend, a synchronized frame more than half a period ahead
waits once; the driver handles scanout. Slow frames reset the deadline.
This limits sustained presentation and cannot guarantee a render rate.
The mod never polls the monitor or spins waiting for a refresh.

`python -m _re.native_check --hook desktop_sync.window@2801 --hook desktop_sync.dx12.window@2801`
tests a hidden HWND and a simulated mode change. To measure a running modded game:

```powershell
$p = Get-Process Pebble
$m = $p.Modules | Where-Object ModuleName -eq 'pebble_native.dll'
python -m _re.display_stats $p.Id $m.BaseAddress.ToInt64() $m.FileName --seconds 10
```

The counters report submissions, guard waits and the mod's display queries.
On 2027-01-01 the Hub on a GTX 1080 reported Vulkan mode 2 (FIFO),
16,679,454 ns (59.954 Hz), and one display query across three samples
at 41–47 submissions/s. No physical monitor switch was tested.

## 1. Layout

```
mods/native/pebble_native/          the DLL crate (pebble-re)
  Cargo.toml                       cdylib + rlib, no dependencies
  rust-toolchain.toml              1.100.1 (the client's compiler) + msvc target
  build.rs                        discovers extra native mods; generates
                                  $OUT_DIR/extra_native_mods.rs and manifest.json
  manifest/README.md              format of a per-mod manifest
  manifest/<mod>.json             one JSON array of hook entries per
                                  pebble-re-owned native mod
  manifest.json                   GENERATED (gitignored): every merged hook
  src/lib.rs                      Hook/Entry types, public constants, registry()
  src/context.rs                  Context (call/function glue) and JmpContext
                                  (mid-function glue): registers the trampolines save
  src/game.rs                     module base, VA helpers, GameFns, struct offsets
  src/trampoline.rs               pebble_trampoline! / pebble_jmp_trampoline!
                                  macros: the shared x86-64 glue
  src/probe.rs                    test seam: a jmp trampoline with no hook (the
                                  offline emulation checks run its real bytes)
  src/mods/mod.rs                 pebble-re-owned native mods (one file per mod)
  src/mods/god_mode.rs            the `god_mode.damage` pilot (function entry)
  tests/contract.rs               compile test: a mod written against the
  tests/contract/example_mod.rs    public API from OUTSIDE the crate
```

The Python-side pieces live next to the mods they check:

```
mods/clientside/src/native_mods.py     manifest merge, selection, thunk bytes
mods/clientside/src/memory_patch.py    inject + install hooks in the child
_re/native_check.py                   differential harness (assembly vs Rust)
_re/native_checks/<mod>.py             ONE check file per pebble-re-owned hook
```

A native mod ships next to the mod it belongs to:

* **pebble-re-owned** (no server counterpart): `src/mods/<mod>.rs` +
  `manifest/<mod>.json` + `_re/native_checks/<mod>.py` here.
* **znw-owned** (a znw_pb-server mod, e.g. Hub hooks):
  `<znw_pb-server>/mods/<name>/native/{mod.rs,manifest.json,native_check.py}`
  plus its data files. `build.rs` finds it through the extra-mod roots and
  compiles it into the DLL.

Parallel port agents touch **only their own mod's files**: no shared registry
file, no shared manifest, no shared check module.

> **Ownership note:** Server-owned native mod sources (hub_preview, the snowman
> hit-immunity port) are scheduled to move to `znw_pb-server/mods/<name>/native/`
> together with the build-time discovery of native modules from extra-mods roots;
> until then they live here.

## 2. Toolchain and build

Checked on this machine (2026-12-20):

| tool | version |
|---|---|
| rustup | 1.29.3 |
| rustc / cargo (default) | 1.99.1 |
| rustc / cargo used here | **1.100.1** (pinned by `rust-toolchain.toml`; the client was built with the same release, commit `20ddd0171`) |
| linker | MSVC `link.exe` 14.44.35207 from Visual Studio 2022 Build Tools (`C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`) |

`rust-toolchain.toml` pins 1.100.1, so **run cargo from the crate directory**
(rustup resolves the toolchain from the current directory, not from
`--manifest-path`):

```powershell
cd mods\native\pebble_native
cargo test                 # unit + contract tests
cargo build --release      # target\release\pebble_native.dll
```

The launcher builds the DLL through `native_mods.build_dll`, which runs
`cargo build --release` every time it is needed (an incremental no-op takes
under a second, and a DLL built before a hook was added can never be used
silently), and fails with an actionable message when `cargo` is absent.
The DLL is **not committed** (it is a build artifact; `target/` is gitignored).

**This machine has no Windows SDK files (seen 2026-12-26).** `C:\Program
Files (x86)\Windows Kits\10` has not existed since 2026-12-24 20:21, while the
SDK is still registered as installed. With no SDK found, rustc emits **no
library search path at all**, so every link that names `kernel32.lib`,
`ntdll.lib`, `userenv.lib` or `ucrt.lib` fails: a `cargo test` harness, a build
script compiled into a fresh target directory - and the release
`pebble_native.dll` itself (checked 2026-12-26 17:52, the crate alone in a warm
private target with `LIB` empty: `lld-link: error: could not open
'kernel32.lib'`). So the launcher could not build its DLL from a plain shell
while the SDK was gone; the game started on this PC that day was started by a
script that sets `LIB` to stand-in libraries. (Until 2026-12-26 18:00 this
note claimed the release DLL still links without the SDK. That was wrong.)

**Restored on 2026-12-26 (about 21:00).** The SDK was installed again from
Microsoft's `winsdksetup.exe` (10.0.26100.4188; features
`OptionId.DesktopCPPx64`, `OptionId.DesktopCPPx86`, `OptionId.SigningTools`):
`kernel32.lib`, `ucrt.lib`, the headers and the tools are back under
`C:\Program Files (x86)\Windows Kits\10\10.0.26100.0`, and cargo links with
`LIB` empty. A repair had been impossible: on 2026-12-24 20:21
`C:\Windows\Installer` and `C:\ProgramData\Package Cache` had been emptied
(442 of 443 registered products lost their cached installer), so
`%TEMP%\opencode\sdk-setup\sdk_cleanup.ps1` first removed the SDK's dead
registrations (116 products and 3 bundles; `.reg` backups beside it). **Other
MSI-based software is still affected**: repairs, updates and uninstalls of
Visual Studio, the .NET runtimes and the like will fail until their caches
are restored too.
Until the SDK's "Desktop Libs x64" component is installed again, run cargo
through `_re\cargo_sdkless.ps1`: it gives that one process a private `LIB`
(the toolset's own folder, then import libraries `_re\make_sdk_libs.ps1`
synthesizes from the system DLLs) and, by default, a private target directory,
so the launcher's `target\release` - the DLL a running game has loaded - is
never touched:

```powershell
_re\cargo_sdkless.ps1                                   # cargo test
_re\cargo_sdkless.ps1 -CargoArgs build,--release
_re\cargo_sdkless.ps1 -ExtraMods "C:\src\other-mods;C:\src\Pebble\mods\znw\mods" -CargoArgs test,arena_keep_inventory
# only while no game runs (it has that DLL loaded): build into the launcher's own
# target once, so its next plain-shell `cargo build --release` is a no-op
_re\cargo_sdkless.ps1 -LauncherTarget -CargoArgs build,--release
```

A differential check then takes the private DLL explicitly:
`python -m _re.native_check --hook <id> --dll <target>\release\pebble_native.dll`
(left unsaid it would build the launcher's DLL).

## 3. Architecture

### 3.1 Hook site and thunk

For a `call`-style hook the launcher writes a 5-byte `call rel32` over the
original call. It points at a thunk allocated in the target process:

```
thunk:  FF 25 00 00 00 00   jmp qword ptr [rip+0]
        <8-byte trampoline address>
```

The thunk is a **register-preserving absolute jump** (no `rax` clobber), so the
trampoline sees the hook site's registers untouched and the resume address
still on top of the stack - exactly as if the game had called the trampoline.
The thunk page is `VirtualAllocEx`'d within ±2 GB of the hook so the `call`
rel32 fits.

### 3.2 Trampoline (shared glue, `src/trampoline.rs`)

1. `sub rsp, 0xD8` (16-byte alignment; `movaps` spills are aligned).
2. Save `rax, rcx, rdx, r8, r9, r10, r11` and `xmm0-5` (all volatile under the
   Win64 ABI). `rbx/rbp/rdi/rsi/r12-r15` are callee-saved, so the Rust handler
   preserves them by ABI; `rsi` (the client in this hook) is passed to the
   handler as the second argument.
3. `call` the Rust handler with `(Context*, rsi)`.
4. Restore every saved register, then:
   * action `RETURN` (`0`): `ret` to the resume address (the handler set
     `Context::rax`);
   * action `CALL_ORIGINAL` (`1`): `jmp [original]` - the resume address is
     still on the stack, so the original function returns to the resume
     address itself, **and the stack arguments keep the exact offsets the
     original call site would have produced** (the trampoline adds no extra
     return address below them).

`Context` (see `src/context.rs`) exposes the saved registers to Rust; a
handler may rewrite them before returning `CALL_ORIGINAL` (argument-rewriting
ports).

Mid-function sites cannot use this glue (the entry parity is unknown), so
`pebble_jmp_trampoline!` is a second glue with its own context
(`JmpContext`, every GPR + `rflags` + `xmm0-15`), a dynamic stack alignment and
two exits. Its contract is section 6.4.

### 3.3 Registry and manifest merge

`registry()` in Rust is the runtime truth; the manifest is the launcher's copy.

* Each mod owns one `manifest/<mod>.json` (or `native/manifest.json` in znw):
  a JSON array of hook entries with `id`, `mod`, `hook_va`, `original` bytes,
  `entry` (`call`/`jmp` + `resume_va`), `trampoline_export`, `exclude_patches`
  and a description. An optional `group` lets one id select several hooks
  (`--native-mods profile_save` selects all eleven `profile_save.*` hooks:
  the three hooks of group `profile_save` plus the nine probes of group
  `profile_save.probe`, because a group also matches its dotted subgroups;
  `--native-mods profile_save.probe` still selects the nine probe hooks).
* `build.rs` merges those arrays (pebble-re files sorted, then each extra root
  in precedence order) into the generated `manifest.json`, and generates
  `$OUT_DIR/extra_native_mods.rs` with `#[path = "<absolute mod.rs>"] pub mod
  <mod>;` lines and their `registry()` calls. Duplicate hook ids fail the
  build.
* The launcher merges the same sources in memory (`native_mods.load_manifest`)
  and tags every hook with a `source` label shown in `--dry-run`/`--list`; it
  never reads a stale generated file.
* A Rust test (`every_registered_hook_is_described_in_the_manifest`) fails when
  the registry and the merged manifest drift.

### 3.4 Injection and patching (launcher)

All in `mods/clientside/src/memory_patch.py`, while the child is
`CREATE_SUSPENDED`:

1. Apply the remaining byte patches (the native hook's patches are excluded).
2. `VirtualAllocEx` a remote path buffer, an output slot and a small stub that
   calls `LoadLibraryW` and stores the returned `HMODULE` in the output slot;
   run it with `CreateRemoteThread`, wait, read the module base back.
   (`GetExitCodeThread` truncates the pointer to 32 bits and the suspended
   process's PEB loader list is not initialized yet, so neither can be used.)
   kernel32 is a KnownDLL mapped at one address for all processes of the boot
   session, so the local `LoadLibraryW` address is valid in the child.
3. Resolve each trampoline: read the 8-byte pointer at
   `dll_base + export_rva` (the exported static is relocated by the loader).
4. Allocate one RWX thunk page within rel32 range, write one thunk per hook.
5. Verify the original bytes at every hook site, `VirtualProtectEx` the pages
   RWX, write the `call`s, flush the instruction cache.
6. Resume the process.

**ASLR**: the only fixed numbers are image-base VAs, written per build (2001 is
the current build; the 1602 constants are the base table the module declares).
The live game base comes from the child's PEB (`ImageBaseAddress`), the DLL base
from `LoadLibraryW`'s return value, and every address is derived from them.

### 3.5 Superseding a mod's Python stubs

`exclude_patches` is the supersede mechanism: each hook lists the
`(mod, patch)` byte patches it replaces, and the launcher drops exactly those
from the plan (`native_mods.excluded_patches` + `filter_mods`) while every
other patch of the mod stays. The `god_mode.damage` pilot supersedes only
`god-mode/damage-hook`: the mod's `stub` and `chat-hook` patches are still
written, because the chat stub owns the flag the native damage handler reads.

A fully ported mod keeps its mod entry with zero patches: `pbmod.apply_mods`
still checks its `target_sha256`, so a native port on the wrong build fails
loudly. Port agents must list **every** patch the native hook replaces - a
missing entry means the assembly stub and the Rust hook both run and the
second one patches already-patched bytes.

### 3.6 On by default, and `--no-native`

A hook is opt-in unless its manifest entry has `"default": true`. Then
`native_mods.resolve_requested` enables it (for the target build) when neither
`--native-mods` nor `PEBBLE_NATIVE_MODS` is given:

```powershell
python -m mods.clientside.src.launcher --launch --local          # defaults on
python -m mods.clientside.src.launcher --launch --local --no-native  # Python stubs
```

`"explicit_only": true` keeps a hook out of `--native-mods all`: it is installed
only when its id is named. That is where a hook stays while its in-game proof is
missing or its displaced instruction cannot be replayed elsewhere (2026-12-23:
`profile_save.send` displaced the rip-relative import-thunk `jmp` of
`ws2_32!send`, the sled jumped into invalid memory and the client faulted at
startup; it now hooks the `ClientMessage` serializer entry, and the launcher
rejects such streams at plan time - see 3.8).

`--no-native` wins over the environment too and is mutually exclusive with
`--native-mods`. An explicit list always wins over defaults, so
`--native-mods god_mode.damage` on an otherwise-default roster enables only
that hook. A default hook is only enabled when its owning Python mod (the
manifest `mod` field) is in the loaded roster, so a native hook that depends
on its mod's data patches never runs without them. Mark a hook `default` only
after its differential check and its in-game verification; the pilot
deliberately is not default.

### 3.7 Per-build hooks

`native_mods.manifest_sources` already selects `manifest/<mod>-<build>.json`
next to `manifest/<mod>.json` (and `native/manifest-<build>.json` for znw
mods): an override file **replaces** the base file for that build, so keep
every hook id the new build still needs in it. On top of that a hook entry may
declare

```json
"builds": ["1602"]
```

when its Rust constants exist for some builds only: `select`/`default_ids`
hide it on other builds (`native_mods.hook_applies`), and explicitly asking for
it on the wrong build is an error naming the build, never a silent skip. The
Rust handler still carries the constants of one build; `builds` is the safety
net that keeps it away from the others. `build.rs` merges only the base
manifests (override files are the launcher's business).

A hook that must run on several builds with different game addresses keeps
**one compiled handler** and gets the per-build numbers from `slots`:

```json
"slots": {"PEBBLE_HUB_SNOWMAN_GATE_REALM": "0x8570"}
```

Each key is an `AtomicU64` static the Rust module exports (`#[no_mangle]`); the
launcher writes every value into the injected DLL before resuming the process
(`native_mods.hook_slots`, `memory_patch.install_native`), exactly like the
continuation-sled slot. `manifest-<build>.json` then supplies that build's
values for the same exports, so the handler never hard-codes one build's
addresses. The Rust side reads the slots at hook time and fails closed while
any of them is still zero.

### 3.7.1 Build 2301

Build 2301 (`2026122301`) carries the same eighteen hooks as per-build override
files (`manifest/<mod>-2301.json`, `_2301` constants in the Rust sources; the
port table is `docs/builds/2301/pins.md`). `--native-mods all` on 2301 gives
`native: 18 hooks from 12 mods; byte patches: 122`; a plain launch gives
`native: 11 hooks from 9 mods; byte patches: 129` - the same eleven hooks that
are default on 2103 (pebble-re `ec68306`, znw `aad21c3`), verified by
`verify_ingame --build 2301 --inject-marker --relay-marker '\u0001\u0011CA#00000000'`
(PASS). 2301 is the default build since pebble-re's `2301-default` commit.

**A native-only mod (2026-12-27): `sprint`.** Not every native mod ports a
Python stub. `sprint` (`src/mods/sprint.rs`, `manifest/sprint.json`,
`_re/native_checks/sprint.py`) is new and has three `Entry::Call` hooks.
`sprint.speed` sits on one of the game's own calls whose handler makes that
call itself (through `game::va`, with the client's Rust ABI) and answers it
with a changed result. `sprint.walk` (`0x140078301`, `movss xmm0,[rip+...]`
loading 4.4 from `0x1426c29a8`, resume `0x140078309`, client in `rsi`) and
`sprint.fly` (`0x1403489cc`, `movss xmm1,[rip+...]` loading 1/60 from
`0x1426d55d0`, resume `0x1403489d4`, client in `rdi`) rewrite the loaded
constant in the target xmm register (`4.4 x PEBBLE_SPRINT_MOVE_FACTOR` /
`dt x PEBBLE_SPRINT_MOVE_FACTOR`, both default `1.5`) instead of letting the
RIP-relative load replay. They use the `call` shape on purpose: the
launcher's 5-byte `call` plus three `nop`s leaves the 8-byte original's tail
as padding, so the trampoline returns to `hook_va + 5`, executes the nops and
reaches `resume_va = hook_va + 8`; `native_mods.check_displaced` refuses
RIP-relative displaced streams for `jmp` entries. The walk/fly switches are
`PEBBLE_SPRINT_MOVE_FACTOR` (f32 bits, default 1.5), `PEBBLE_SPRINT_FLY`
(default 1) and `PEBBLE_SPRINT_ENABLED` (default 1); counters are
`PEBBLE_SPRINT_DBG_WALK_*`, `..._FLY_*` and `..._ACTIVE_TICKS`. Two things
such a hook needs that a port inherits from its stub: a `call` entry gets no
launcher-written slot, so a handler that can return `ACTION_CALL_ORIGINAL`
must fill its original slot itself before anything jumps through it; and its
check file has no assembly oracle, so `HOOKS` uses an `expected` model (the
documented rule) against the DLL's test seams. Details, the rule, the
addresses and the run-time switches:
[`docs/builds/2301/native-hooks.md`](../builds/2301/native-hooks.md).

**Another native-only mod (2026-12-27): `instant_pickup`.** `instant_pickup`
(`src/mods/instant_pickup.rs`, `manifest/instant_pickup.json`,
`_re/native_checks/instant_pickup.py`) is also new with no Python counterpart:
an `Entry::Jmp` hook at `0x1401B0808` in the per-frame ground-item update
`sub_1401aea00` (the `lea rcx,[rsi+0x53d0]` just before the `mine_ground_item`
send `call 0x14079e380`). For a `mine_ground_item` message (tag `0x94` at
`rbx`, built only after the server confirmed the break) it adds the 32-byte
`ItemStack` at `rbx+0x60` to the local inventory through the game's own pickup
wrapper `sub_1402ee0f0`, marks the local ground-item entry (`entry[0x3fe] = 1`,
index `r14`, bound-checked against `client+0x18938`), sets `rax = 1` and
skips the send to `0x1401b0817`; a full inventory sends the message unchanged
and a partial add writes the leftover count back at `rbx+0x76` before sending.
The run-time switch is `PEBBLE_INSTANT_PICKUP_ENABLED` (`instant_pickup.enabled`,
default 1), counters are `PEBBLE_INSTANT_PICKUP_DBG_*`. Checked by
`_re/native_checks/instant_pickup.py` (16 rule cases against the DLL seams and
the manifest/Rust/exe address tie); details and the two UNVERIFIED items:
[`docs/builds/2301/native-hooks.md`](../builds/2301/native-hooks.md).

`intro_skip` (`src/mods/intro_skip.rs`, `manifest/intro_skip.json`,
`_re/native_checks/intro_skip.py`, 2026-12-30) is another native-only mod: an
`Entry::Jmp` hook at `0x14037A7C4` at the head of the new-world intro's
per-frame Pause check in the player update `0x140377330`. The portal loading
scene a realm entry shows is that intro; the client's own way out is the Pause
key, which sets the intro's skipped byte (`[rsp+0x3c92]` on the update's frame)
and lets the step `0x14016d910` take "straight in once the world is there".
The hook is that key press, automatic at the first frame the game looks for it
(0.35 s in): with an intro in the frame (`[rsp+0x1fc0] != -2`) and the switch
on it raises the byte and jumps to the scene gate `0x14037B29C`. `PEBBLE_INTRO_SKIP`
set to `0`/`off`/`false`/`no`/`never` passes everything through. Counters
`PEBBLE_INTRO_SKIP_DBG_SKIPS`, `_PASSED`, `_STATE_MASK`. Proven live on
2026-12-30 (throwaway account, parked window): the sign-in into a Home went
from 21.7 s to control to 10.2 s, the hook skipping once. It does not reach the
Home -> Hub switch of a typed `/hub` (that path never runs the Pause check:
18.5 s to control there, unskipped). Details:
[`docs/builds/2301/native-hooks.md`](../builds/2301/native-hooks.md).

The first patched 2301 client ran on 2026-12-23 (throwaway account, parked
window, server wire log and the game's own F2 screenshots as evidence):

| hook | 2301 site | live evidence |
|---|---|---|
| `god_mode.damage` | `function` @ `0x140306950`, resume `0x140306956` | **proven**: a 10-block fall with god on ran the hook once and returned early (`PEBBLE_GOD_MODE_DAMAGE_CALLS 1`, `..._ABORTS 1`, `..._FLAG_LAST 1`, `..._REALM_LAST 0`) and all ten hearts stayed; the same fall with god off cost four hearts (`CALLS 2`, `ABORTS 1`, flag 0); `.heal` restored ten. |
| `god_mode.chat` | `jmp` @ `0x140078FC6` | `God mode enabled.` / `God mode disabled.` and the flag byte `0x142626E6B` 0 -> 1 -> 0. The game dispatches `.god` to the Python stub through its local-command rows, so the stub toggles the byte; the native hook is the path when those rows are absent. |
| `tp_command.chat` | `jmp` @ `0x140078F02` | `Teleported to 1189 76 1239.` and the pose at y=76, then the fall. |
| `back_command.chat` | `jmp` @ `0x140078F1F` | `No death to go back to.` in Home and in the Hub (the reply after a death is not exercised). |
| `slash_prefix.router` | `jmp` @ `0x140078F0B` | `/gamemode 1`, `/gamemode 0` reach the server as `.gamemode 1` / `.gamemode 0`; the server's `game_mode` frames switch the HUD (creative: no hearts; survival: hearts). |
| `styled_chat_format.format` | `call` @ `0x14038DD46` | `<Players>` chat label, the own echo and styled server replies render. |
| `look.command` | `0x14322C45B` | `.look 90` prints `Looking 1.571, 0.000.` and turns the view (pose yaw 1.5708). |
| `hub_portal.preview_hall` | `0x140481D83` | the Home portal's preview sphere and the other portals' previews draw in the Hub. |
| `hub_speed.chat` | `jmp` @ `0x140078F1A` | `.speed 3` passes through to the server (`Speed is admin-only.` on a non-operator account). |
| `hub_speed.stat`, `hub_night_vision.hall_effect`, `slash_prefix.tick` | `0x14034280D`, `0x140342816`, `0x14034281F` | ran for minutes in the Hub without a crash; their visible effects are not judged from a parked window. |
| `chat_notice.dispatch` | `jmp` @ `0x1403D3E31` | **proven**: the Hub potling cycle marker (injected by the relay) reached the potlings stub through this hook; the first run crashed on the stub's stale registry offset (znw `9bd5002`), the controlled re-run passed. |
| `hub_snowman.hall_gate` | `0x1427188A0` | **proven**: the snowman marker injected by the relay after the Hub join; no crash, poses continue. |
| `hub_online_list_style.self_name`, `hub_portal.record_a`, `hub_portal.record_b`, `hub_snowman.rightclick` | - | installed, no crash; **not yet exercised** on 2301 (posted input cannot hold Tab; no portal-destination rewrite or right-click happened in a run). |

**Cave-placed state is shared state.** The Rust hooks read bytes that Python
stubs own: the god flag lives at `STUB_ADDRESS + FLAG_OFFSET` of
`god_mode_1207`. The 2026-12-23 runtime cave audit moved that stub out of
`.rdata` (it held a relocated pointer); the Python table followed, the Rust
constant did not, and god mode silently stopped working on 2301 (`God mode
enabled.` printed, a fall still cost four hearts). `_re/native_checks/god_mode.py`
now has a `god_mode.flag-address` check that compares, per build, the address
the DLL exports with the Python table, and 2301 differential cases for both
god-mode hooks (`god_mode.damage@2301`, `god_mode.chat@2301`). After moving a
cave, or changing any address a hook shares with a stub, run
`python -m _re.native_check --all`. Differential checks exist for every hook on
1602, 2103 and 2301 since pebble-re `04707fc` (`python -m _re.native_check --all`).
They compare the Rust seam with the Python table - which is not evidence that a
struct offset is right: the potlings registry (below) matched its table and still
crashed. `_re/offset_drift.py` compares offsets with the game code.

**`god_mode.damage` has one exemption slot (2026-12-30).** The stub's rule is
"skip the damage when the god flag is set *or* the realm is the Hall" - the
Hub's safe zone, whatever the flag says. znw_pb-server's `hub_arena_pvp`
owns a zone inside the Hub where damage must apply (the PvP arena: "disable
godmode while in arena"), so the hook takes an optional function of the client,
`PEBBLE_GOD_MODE_DAMAGE_EXEMPT` (`unsafe extern "C" fn(*const u8) -> u8`), and
lets a damage through when it answers 1; `PEBBLE_GOD_MODE_DAMAGE_EXEMPTED`
counts those. pebble-re's own mods never set the slot, and with it unset the
decision is exactly the stub's. The mod that owns the zone stores it from its
hook handlers - not from its `registry()`: the launcher plans from the
manifest and never calls `registry()` in the game (seen live: the slot stayed
0 until the handlers made the loan). Proven on 2301: four relayed
`player_hurt`s in the arena ran the damage hook `CALLS 4, ABORTS 0, EXEMPTED 4`
and the client died (`player_slain ... by znwdummy`); the god flag was off, so
this is the Hall rule being lifted, and `.god` is lifted in the arena by the
same slot.

### 3.7.2 Build 2801

Build 2801 (`2026122801`) is the **default build since 2026-12-31**
(`DEFAULT_ID = "2801"` in `mods/clientside/src/builds.py`); 2301 stays
registered and fully ported (`--build 2301`). Identity: SHA-256
`bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, image base `0x140000000`, PE timestamp 1798602158. The port
tables are `docs/builds/2801/pins-*.md`, the native hook tables
`docs/builds/2801/native-hooks-*.md`, the constant audits
`docs/builds/2801/native-constants-*.md`, the cave map
`docs/builds/2801/caves.md` and the ladder record
`docs/builds/2801/verification.md`.

**Per-build override files.** Every 2801 hook keeps its 2301 hook id and is
selected through an override manifest with `"builds": ["2801"]`; the base and
2301 manifests are untouched. The one 2801-only hook with no 2301 id is `lookup_guard.null_identity` (`manifest/lookup_guard.json` + `manifest/lookup_guard-2801.json`, see [`docs/builds/2801/native-hooks-lookup-guard.md`](../builds/2801/native-hooks-lookup-guard.md)).

- pebble-re (`mods/native/pebble_native/manifest/`): `tp_command-2801.json`,
  `back_command-2801.json`, `god_mode-2801.json`, `god_mode_chat-2801.json`,
  `slash_prefix-2801.json`, `sprint-2801.json`, `hub_portal-2801.json`,
  `look-2801.json`, `styled_chat_format-2801.json`, `summon_1602-2801.json`
  (parked, no hook address), `instant_pickup-2801.json`,
  `intro_skip-2801.json`, `lookup_guard-2801.json`.
- znw_pb-server (`mods/<name>/native/manifest-2801.json`): `hub_arena_pvp`,
  `entry_landing`, `arena_keep_inventory`, `creative_keep_inventory`,
  `flat_world`, `hub_backdrop`, `hub_preview` (five hooks, ported
  2026-12-31: `docs/builds/2801/native-hooks-znw-preview.md`),
  `chat_notice`, `hub_potlings` (`[]`, retired), `hub_snowman`, `hub_signs`,
  `hub_online_list_style`, `hub_night_vision`, `hub_speed`,
  `superflat_plain`.

**Counts on 2801** (`docs/builds/2801/verification.md:24` and
`docs/builds/2801/menu-launches.md`):

| configuration | launcher result |
|---|---|
| `--native-mods all` | **131 patches from 21 mods, 58 native hooks from 24 mods (53 without the five `hub_preview.*` hooks; 49 before the hub_preview port on 2026-12-31)** |
| default launch (plain `mods\launch.cmd --launch --local`) | **138 patches, 15 hooks from 10 mods** |
| `--no-native` | **162 patches** |

`caves 2801: 23 runtime-verified, 0 proposed`; only `v-trigger` is skipped
(no 2801 table, as on 2301). Six menu launches passed (6 of 6 alive after 40 s,
three with 138 patches / 15 hooks and three with 131 patches / 49 hooks,
no dump), and `verify_ingame --build 2801` passed twice (default flags and
`--native-mods all`). The last rung, the user in game, is open
(`docs/builds/2801/verification.md:20-28`).

**One compiled DLL for every build.** The per-build values travel as manifest
`slots` (each an exported `AtomicU64` the launcher writes before resuming the
process); **a slot value of 0 means the older (2301) constant**, so the 2301
manifests carry none of the new keys and keep the 2301 behaviour. This is the
rule for `arena_keep_inventory` / `creative_keep_inventory`
(`native/manifest-2801.json`, `mods/arena_keep_inventory/native/mod.rs`), for
`flat_world` / `hub_backdrop` (`native/manifest-2801.json`), and for the
register-map slots of `hub_arena_pvp` / `entry_landing` / `chat_notice` /
`hub_snowman` / `hub_online_list_style` / `hub_night_vision` / `hub_speed` /
`superflat_plain`
(`docs/builds/2801/native-constants-znw-arena-b.md`: "A slot value of 0 means
the 2301 behaviour"; `docs/builds/2801/native-constants-znw-flat.md`: "slot 0
means the 2301 constant"). pebble-re's own `_2801` constants for
`tp_command`, `back_command`, `god_mode`, `god_mode_chat` are built into the
same DLL beside the 2301 constants and selected by the `-2801.json` manifests.
Examples of per-build values carried by slots on 2801: `hub_arena_pvp`'s client
registers (`sender` `0x40` instead of `0x38`, `receiver` `0x18` instead of
`0x50`) and realm `0x40D0` / position `0x1BC50`; `arena_keep_inventory`'s
`NO_GRAVE_MODE = 1` and `DRAINED_AT = 0xA0`; `creative_keep_inventory`'s
client inventory `0x19750` and restore register `r13` (`0x70`); `flat_world`'s
world size `0x1784` and descriptor offsets; `hub_snowman`'s actor stride
`0x2C8` and kind `0x2BA`; `chat_notice`'s message slots `0x2C8/0x2D0/0x2D8`;
`superflat_plain`'s `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD = 2801`.
Patches that straddle the file-backed end of their section are written by VA in
memory mode (`mapped: true`): the slash-prefix main stub (0x7E bytes at
`0x143D05DE4`, 0x1C file-backed bytes in `.xdata`), the local-command scan
(`0x143ACD9D0`, 0x30 in `.pdata`), `slash-prefix`'s `spawn-helper-4`
(`0x142E687C0`, `.data`), `god-mode`'s stub (`0x142DCD850`, mapped `.text`
tail) and `hub_potlings`' `spawn-stub-tail` (`0x143D0C400`, `idata_padding` +
0x104; `docs/builds/2801/pins-znw-markers-a.md:28`). `hub_preview` carries its
five 2801 hooks (`manifest-2801.json`, `docs/builds/2801/native-hooks-znw-preview.md`)
and `hub_potlings.immune` is retired on 2801 (`manifest-2801.json` = `[]`).

**Native sweep totals.** The full differential sweep recorded on 2026-12-31 had
**184 registered hook entries, 20,997 field comparisons**: its first run ended
`result: FAIL (6 field mismatch(es))`, all 6 in the `flat_world.superflat_*@2801`
entries (`size_others`, `header_others`) - the check's expected model still
hard-coded the 2301 dummy `rsp` (`docs/builds/2801/native-hooks-native-b.md:66-72`,
`docs/builds/2801/native-constants-native-b.md:87-90`). After the expected
model in znw `mods/flat_world/native/native_check.py` was made layout-aware, the
re-run of the three superflat entries and of the full sweep ended
`result: PASS` (`docs/builds/2801/native-hooks-znw-flat.md`). Per-group sweeps that
reported PASS: znw style group 172 cases / 1,226 comparisons (`native-hooks-znw-style.md`),
arena-a 46 hook entries / 236 cases / 340 comparisons (`native-hooks-znw-arena-a.md`),
god-mode 1,916 PASS lines (`pins-chat-b.md`), `chat_notice.dispatch` 260
cases, `hub_snowman.rightclick` 42, `hub_snowman.hall_gate` 40,
`hub_potlings.immune` 10 (`native-hooks-znw-markers.md`). The
Rust crate ran 468 tests + 2 contract tests (`native-hooks-native-b.md:54-65`),
and the launcher's 2801 acceptance suite is `_re/test_build_2801.py` (10 tests).

### 3.8 Displaced bytes must be position independent

The continuation sled replays a hook's `original` bytes at a *different*
address than the hook site. `native_mods.check_displaced` (run by
`native_mods.select`, i.e. at plan/dry-run time) decodes every `jmp` and
`function` hook's `original` with capstone (or a conservative built-in
length/ModRM decoder when capstone is absent) and raises `NativeModError`
naming the hook when

* an instruction has a RIP-relative operand (`jmp qword [rip+...]`,
  `lea rax, [rip+...]`, ...),
* there is a short `jmp` (`eb`), a loop branch (`e0..e3`), or a direct branch
  form the check does not know,
* the bytes do not decode to whole instructions covering exactly
  `len(original)`.

`rel32` branches/calls are allowed: `make_continuation` re-encodes each of them
for the sled address (and refuses one that targets the displaced stream
itself). So is a short `jcc` (`70..7f`, two bytes) since 2026-12-30: the sled
replays it as `0f 8x rel32` to the same target, which shifts what follows it
in the sled - `hub_arena_pvp.target` displaces `cmp dword ptr [rsi],1; je`
(znw_pb-server), and that is what made the widening necessary. A short
`jmp` stays refused (an unconditional branch ends the stream; move the hook).
`call` entries are not checked - the launcher relocates the call
itself. A hook that fails the check must be moved to a position-independent
site; never widen the check beyond these two forms.

`hook_entry` also requires `resume_va == hook_va + len(original)` for `jmp`
and `function` entries: a resume past the displaced bytes skips instructions
whose stack effects the function's epilogue still undoes (round 4: a 10-byte
probe prefix resumed at +12, skipped `push rbp; push rbx`, and the worker's
epilogue popped them anyway).



What exists for 2001 today (the current build; no hook is on by default there):

| hook | 2001 | where |
|---|---|---|
| `chat_notice.dispatch` | available, `native/manifest-2001.json` | znw `mods/chat_notice` |
| `hub_snowman.hall_gate` | available, `native/manifest-2001.json` (gate + spawn; the immune/right-click hooks are not registered) | znw `mods/hub_snowman` |
| `hub_snowman.immune`, `hub_snowman.rightclick` | 1602 only | znw `mods/hub_snowman` |
| `hub_night_vision.hall_effect`, `hub_online_list_style.self_name` | 1602 only (`"builds": ["1602"]`) | znw |
| `hub_potlings.*`, `hub_preview.*` | no 2001 entries (`manifest-2001.json` is `[]`) | znw |
| `god_mode.damage`, `god_mode.chat`, `slash_prefix.router/tick`, `styled_chat_format.format`, `summon_1602.dot_s`, `tp_command.chat`, `back_command.chat`, `v_trigger.vanish` | 1602 only (`"builds": ["1602"]`) | pebble-re `mods/native/pebble_native` |

`slash_prefix.router` and `slash_prefix.tick` also exist for 2103 through
`manifest/slash_prefix-2103.json` (the override replaces the base file for that
build): same hook ids, the 2103 hook sites and trampoline exports
(`PEBBLE_TRAMP_SLASH_PREFIX_*_2103`), because the router's displaced
instructions and every client-struct offset moved.  On 2103 the tick handler
also supersedes the four helper pieces that hold only tick code, so those cave
slots are free (see section 10).

`--native-mods all` on 2001 therefore enables exactly two hooks (2 hooks from
2 mods, 127 byte patches): every other port still carries 1602 constants.

What exists for 2103 (a per-build override file replaces its base manifest for
that build). Eleven hooks are `"default": true` there since the 2026-12-21
in-game run proved them; three stay opt-in because the in-game evidence is
incomplete:

| hook | 2103 | where |
|---|---|---|
| `chat_notice.dispatch` | **default** (proven: marker path ran, snowman spawned, no crash), `native/manifest-2103.json` | znw `mods/chat_notice` |
| `hub_snowman.hall_gate` | **default** (proven: the Hall snowman spawn request), `native/manifest-2103.json` | znw `mods/hub_snowman` |
| `hub_snowman.rightclick` | available, opt-in - the installer/survival was proven but no background right-click ever hit the actor | znw `mods/hub_snowman` |
| `hub_snowman.immune` | 1602 only | znw `mods/hub_snowman` |
| `hub_night_vision.hall_effect` | **default** (proven: the night-vision icon in the Hall), `native/manifest-2103.json` | znw `mods/hub_night_vision` |
| `hub_online_list_style.self_name` | **default** (proven: own name orange in the Tab list), `native/manifest-2103.json` | znw `mods/hub_online_list_style` |
| `hub_speed.chat`, `hub_speed.stat` | available, opt-in - they share one stub, so they are selected together; `.speed 3` passed through to the server (non-admin dev account, "Speed is admin-only."), the stat field read the Hall factor 2.0, but the `Speed set.` branch was never reachable | znw `mods/hub_speed` |
| `hub_potlings.*`, `hub_preview.*` | no 2103 entries (`manifest-2103.json` is `[]`) | znw |
| `god_mode.damage` | **default** (proven: a 120-block fall is harmless with god on, lethal with it off), `function` @ `0x1403079B0`, resume `0x1403079B6`; supersedes `god-mode/damage-hook` | `manifest/god_mode-2103.json` |
| `god_mode.chat` | **default** (proven: `God mode enabled./disabled.` and the flag byte 0->1->0), `jmp` @ `0x140078A46`, resume `0x140078A4E`; supersedes `god-mode/chat-hook` | `manifest/god_mode_chat-2103.json` |
| `back_command.chat` | **default** (proven: `No death to go back to.`), `jmp` @ `0x14007899F`, resume `0x1400789A7`; supersedes `back-command/chat-hook` | `manifest/back_command-2103.json` |
| `tp_command.chat` | **default** (proven: `Teleported to 100 65 100.` and the client at x=z=100), `jmp` @ `0x140078982`, resume `0x14007898B`; supersedes `tp-command/hook`, `stub`, `player-stub`, `player-data` | `manifest/tp_command-2103.json` |
| `styled_chat_format.format` | **default** (proven: the own-echo yellow name, `>>` and head portrait, plain server reply), `call` @ `0x14038EB06` (the Python hook is at `0x14038EB0B`); supersedes `styled-chat-format/stub`, `stub-extra`, `hook` | `manifest/styled_chat_format-2103.json` |
| `slash_prefix.router` / `.tick` | **default** (router proven: `//copy` delivered as `.copy`; tick proven: the exact Hall spawn pose/yaw and the drained helper counter), `jmp` @ `0x14007898B` / `0x1403434EF`; router supersedes `slash-we-replace`, `slash-we-replace-hook`, tick `tick-hook` + `spawn-helper-5..7` | `manifest/slash_prefix-2103.json` |
| `look.command` | available, opt-in - `.look <yaw> [pitch]` / `.look at <x> <y> <z>`, proven in game (view turned; pitch sign) | `manifest/look.json` |
| `profile_save.capture` / `.send` | explicit only (`"explicit_only": true`, never selected by `all`) until the live proof; ported to 2301 and 2801 on 2026-12-31 (`profile_save-2301.json`, `profile_save-2801.json`, `docs/builds/2801/native-hooks-profile-save.md`). The addresses in this row are 2103's. Capture: `jmp` @ `0x14024D8D9` (after the progress serializer) stores the client's own JSON as pending save pages; the 2026-12-23 live run showed it never runs, so the capture site is under review. Send: `jmp` @ `0x141211DD0` (the `ClientMessage` JSON serializer entry; displaced prologue `push r15; push r14; push r12` is position independent). The handler only reads the message after the return address `[ctx.rsp]` passes the call-site allow-list and both pointers pass a sanity check; for `pose_motion` it writes one `save_progress` page and `ACTION_SKIP`s to the epilogue `retn`, replacing the pose (every second pose is kept). Live counters are exported as `PEBBLE_PROFILE_SAVE_DBG_*` | `manifest/profile_save.json` |
| `profile_save.probe.*` | explicit only; group `profile_save.probe` selects all nine (group `profile_save` selects them plus `.capture`/`.send`). Counting-only hooks: function-entry probes (`push r15;r14;r13;r12;rsi;rdi;rbp;rbx` prologue - the whole register save, so the epilogue's eight pops stay balanced) at `0x14024B360`, `0x1411EFB10`, `0x1402499A0`, `0x141341780`, `0x140255360`, `0x141343B70`, `0x141346A80`, `0x141344880`, and a mid-function probe at `0x14024D5A2` (the branch that decides whether the profile serializer runs). Export `PEBBLE_PROFILE_SAVE_PROBE_*` AtomicU64 counters. 2301/2801 sites: [`docs/builds/2301/native-hooks-profile-save.md`](../builds/2301/native-hooks-profile-save.md), [`docs/builds/2801/native-hooks-profile-save.md`](../builds/2801/native-hooks-profile-save.md) | `manifest/profile_save.json` |
| `summon_1602.dot_s`, `v_trigger.vanish` | 1602 only (`"builds": ["1602"]`) | pebble-re `mods/native/pebble_native` |
| `hub_portal.record_a`, `hub_portal.record_b` | available, opt-in - the Home portal default-destination rewrite (Hall -> `zhub`); in-game proof pending | `manifest/hub_portal.json` | pebble-re `mods/native/pebble_native` |

`--native-mods all` on 2103 therefore enables all sixteen hooks: the eleven
default ones above plus `hub_snowman.rightclick`, `hub_speed.chat`,
`hub_speed.stat` and the two `hub_portal.*` hooks. A plain launch enables the eleven default hooks only
(`Verified 120 patches from 19 mod(s), skipped 1`, `native: 11 hooks from 9
mod(s)`); `--no-native` restores the full Python roster (`Verified 148 patches
from 19 mod(s), skipped 1`).

The god-mode and back-command stubs stay on 2103: they own the flag byte and
the local-command rows (`local-row-godmode/god/heal/back/kill`) the native chat
hooks do not replace. `summon_1602.dot_s` has no 2103 entry: on that build
`.summon`/`.s` are rows of the local-command table routed into the summon stub
inside the slash-prefix chain, whose scan/router stubs are still Python - a
native summon would need a new hook in that chain, not a re-pin of the 1602
`Entry::Jmp` site.

**2301 (2026-12-23):** all eighteen 2103 native hooks have 2301 manifests and
`_2301` Rust constants/trampolines; `--native-mods all --build 2301` prints
`native: 18 hooks from 12 mods`.  No 2301 hook is `"default": true` yet (no
in-game proof), so a plain 2301 launch keeps the Python stubs.  The hook table,
ported client fields and evidence are in
[`docs/builds/2301/native-hooks.md`](../builds/2301/native-hooks.md).
`profile_save.*` is ported to 2301 and 2801 on 2026-12-31 through
`manifest/profile_save-2301.json` and `manifest/profile_save-2801.json` (all
eleven hook ids, `"builds": ["2301"]` / `["2801"]`; the 2103 base manifest and
every 2103 constant/handler are unchanged).  It stays explicit-only and is not
part of `--native-mods all`; `--native-mods profile_save` selects all eleven.
The 2301/2801 sites, allow-lists, tags and evidence are in
[`docs/builds/2301/native-hooks-profile-save.md`](../builds/2301/native-hooks-profile-save.md)
and
[`docs/builds/2801/native-hooks-profile-save.md`](../builds/2801/native-hooks-profile-save.md).
Capture and send use per-build handlers and `*_2301` / `*_2801` trampoline and
slot exports (`PEBBLE_TRAMP_PROFILE_SAVE_{CAPTURE,SEND}_{2301,2801}`, ...); the
nine probe function-entry hooks reuse the build-independent
`PEBBLE_TRAMP_PROFILE_SAVE_PROBE_*` trampolines.  **2801 difference:** the
profile guard is still the `Option` compare before the serializer, but on 2801
the compiler keeps the `Option` in `rdi` (`cmp rdi,-1` at `0x140327BBD`), not
in a frame slot, so `GUARD_OPTION_IN_RDI_2801 = true` and the 2801 guard
handler reads `JmpContext::rdi` (2103 reads `[rsp+0x520]`, 2301
`[rsp+0x890]`).  **Unhooked:** 2801 also has a second `ClientMessage`-shaped
serializer at `0x141EE2AE0` (same variant-name list, 196-arm table); it is only
reached through `0x140B79ED0` from the 4-arm wrapper `0x141F04120` and is not
the game's message-encoder path, so the send hook stays on `0x141ED9980`.

Re-checked in the 2026-12-21 final acceptance run (znw main cf215f9,
`PEBBLE_EXTRA_MODS` set): the 2001 inventory is unchanged - only
`chat_notice.dispatch` and `hub_snowman.hall_gate` have 2001 slots, and no hook
is on by default there. `hub_preview.*`, `hub_potlings.*`, `hub_snowman.immune` /
`hub_snowman.rightclick` and the pebble-re ports remain 1602-only.

What exists for **2103** (the current build) in the znw mods:
`chat_notice.dispatch`, `hub_snowman.hall_gate`, `hub_snowman.rightclick`,
`hub_night_vision.hall_effect` and `hub_online_list_style.self_name` have
`native/manifest-2103.json`, `hub_speed.chat` / `hub_speed.stat` declare
`"builds": ["2103"]` in `native/manifest.json`, and `hub_potlings` /
`hub_preview` declare an empty 2103 manifest on purpose. `hub_snowman.immune`
remains 1602-only. In pebble-re's `pebble_native`, the native chain port gives
2103 slots to `back_command`, `god_mode`, `god_mode_chat`, `slash_prefix`,
`styled_chat_format` and `tp_command` (`manifest/*-2103.json`);
`summon_1602` and `v_trigger` have no 2103 native manifest.

### 3.8.1 The bytes must also be the ones at the site

`check_displaced` only looks at the manifest. `native_mods.verify_sites` compares
every selected hook's `original` with the bytes at `hook_va` in the executable,
after the byte patches are applied (`mapped` stub patches are overlaid), and it
runs in `--dry-run` and before `--launch` starts anything. Before it existed a
manifest could name the wrong prologue and only the comparison inside the
suspended process caught it, after the client had been created: on 2026-12-23
`profile_save.probe.journal_live` declared `56 57 53 48 83 ec 80` where
`0x141343B70` begins with `56 57 53 48 81 ec 80 ...` (a `sub rsp, imm32`, so the
declared seven bytes would have cut an instruction in half).

### 3.8 Hook shapes: `Entry::Call`, `Entry::Function` and `Entry::Jmp`

| entry | hook site | launcher writes | trampoline | entry `rsp % 16` |
|---|---|---|---|---|
| `call` | a 5-byte-plus `call` | `call rel32` (+ `nop`s) | `pebble_trampoline!` | 8 (the call pushed a return address) |
| `function` | a **function entry** | `jmp rel32` (+ `nop`s over the prologue prefix) | `pebble_trampoline!` | 8 (the game's `call` pushed it) |
| `jmp` | any instruction boundary **mid-function** | `jmp rel32` (+ `nop`s over the displaced instructions) | `pebble_jmp_trampoline!` | **0 or 8** - whatever the function's frame has |

`call` and `function` are entered exactly like a callee, so the shared `0xD8`
trampoline frame is correctly aligned (section 7). The difference is what
happens at the end:

* `Entry::Call`: `ACTION_RETURN` returns to the resume address; the handler
  answers the call. `ACTION_CALL_ORIGINAL` tail-jumps to the original
  function, which returns to the resume address.
* `Entry::Function`: there is no fake return address. `ACTION_RETURN` is a
  real `ret` to the caller - the **abort** path, with `Context::rax` as the
  function's result - and `ACTION_CALL_ORIGINAL` jumps to a **continuation
  sled** the launcher writes into its RWX thunk page:
  `<original prologue bytes>; jmp <resume_va>`. The launcher stores the sled
  address in the hook's exported `original_export` slot (an
  `AtomicU64` static in the Rust module, e.g.
  `PEBBLE_ORIGINAL_GOD_MODE_DAMAGE`).

A function entry is safe to abort because the prologue has not run yet: no
stack frame to undo, and every nonvolatile register / `xmm6-15` is unchanged
(the trampoline touches only volatiles; the Rust handler preserves them by the
Win64 ABI). The abort result is exactly the value `rax` had at entry unless the
handler sets it.

`original` may be longer than 5 bytes (the prologue prefix); the sled copies it
**verbatim**, so the hooked prefix must be position-independent (pushes,
register moves, `sub rsp, imm`, ...). A rip-relative or relative-branch
instruction in the prefix cannot be replayed this way - move the hook after it.

* `Entry::Jmp`: there is no return address to pop and no prologue to replay -
  the site is an arbitrary instruction boundary, and `rsp % 16` is 0 or 8
  depending on the function's frame, so the glue aligns dynamically and saves
  the complete register state. `ACTION_CONTINUE` (2) replays the displaced
  instructions through the sled and resumes; `ACTION_SKIP` (3) jumps to the
  hook's skip target instead (the function's epilogue, or a target the handler
  selected in the skip slot). The full contract and its alignment proof are in
  [section 6.4](#64-the-mid-function-shape-entryjmp-implemented).

Never push a fake return address before the glue: it misaligns the frame at a
function entry (`hub_potlings.immune` crashed in `movaps`) and its abort path
would return to the fake address. The launcher supports a mid-function `jmp`
hook only with the fields that kind needs (`resume_va`, `skip_va`,
`original_export`, `skip_export`), and refuses an incomplete entry before
starting a game.

## 4. The native mod contract (frozen public API)

A native mod is `native/mod.rs` exposing `pub fn registry() -> Vec<Hook>` and
compiled into `pebble_native.dll`. It may use **only** the public API below;
`tests/contract.rs` + `tests/contract/example_mod.rs` compile a mod outside the
crate against exactly this list, so a break is caught by `cargo test`:

| item | what a mod uses it for |
|---|---|
| `Context` | the handler's first argument: saved `rcx, rdx, r8, r9, r10, r11, rax, xmm[0..6]`; read, and write back to change what the resumed code sees. |
| `JmpContext` | the mid-function handler's first argument: every general-purpose register, `rflags` and `xmm0-15` at the hook site, plus the hook-site `rsp`; read, and write the volatile fields back to change what the resumed code sees. |
| `ACTION_RETURN`, `ACTION_CALL_ORIGINAL` | the handler's return value: answer the call yourself (set `Context::rax`) or tail-jump to the original. |
| `ACTION_CONTINUE`, `ACTION_SKIP` | the mid-function handler's return value: replay the displaced instructions and resume, or jump to the skip target. Any other value continues (fail closed). |
| `Hook`, `Entry::{Call, Function { resume }, Jmp { resume, skip }}` | describe one hook for `registry()` (id, owning mod, hook VA, original bytes, entry shape, trampoline export, `exclude_patches`). |
| `pebble_trampoline!(tramp, handler, original_slot)` | emits the shared trampoline; pair it with `extern "C" { fn tramp(); }`, an exported `static PEBBLE_TRAMP_*: unsafe extern "C" fn() = tramp;` and a `#[no_mangle] static AtomicU64` slot holding the original address. |
| `pebble_jmp_trampoline!(tramp, handler, sled_slot, skip_slot)` | emits the mid-function trampoline; pair it with the same exported trampoline static and two `#[no_mangle] static AtomicU64` slots (continuation sled, skip target) whose exports the manifest names as `original_export` / `skip_export`. |
| `game::{IMAGE_BASE, module_base, rva, va}` | convert documented image-base VAs to live pointers (ASLR-safe). |
| `game::GameFns` (+ `AllocFn`, `DeallocFn`, `ChatPrinterFn`, `game::{ALLOC, DEALLOC, CHAT_PRINTER}`) | call the client's allocator/chat printer; construct it with doubles in unit tests. |
| `game::{VEC_CAP, VEC_PTR, VEC_LEN}` | Rust `Vec`/`String` field offsets. |

Rules every native mod follows:

* The handler is `#[no_mangle] unsafe extern "C" fn(ctx: *mut Context, client:
  *mut u8) -> u32`; validate every pointer, fail closed (`ACTION_CALL_ORIGINAL`
  or a zero answer), and never unwind - `panic = "abort"` and a panic across
  the FFI boundary would abort the game.
* It runs on the game thread with a small stack budget: keep it
  allocation-free unless the port genuinely needs the game allocator.
* Exported symbol names are global to the DLL: prefix them with the mod
  (`PEBBLE_TRAMP_<MOD>_<HOOK>`, `pebble_handler_<mod>_<hook>`).
* Every hook in `registry()` appears in the mod's manifest with the same id,
  export and `exclude_patches` (the `(mod, patch)` byte patches it replaces).
* `crate::` paths inside the file resolve to `pebble_native` because it is
  compiled in with `#[path]`; external mods cannot use `crate::` internals
  beyond the table above.

## 5. Using it

```powershell
# dry run: plan only, one line per hook with its source
python -m mods.clientside.src.launcher --dry-run --native-mods all

# launch the full default roster with every native hook
python -m mods.clientside.src.launcher --launch --local --native-mods all

# one hook
python -m mods.clientside.src.launcher --launch --local --native-mods hub_preview.section_block

# same via the environment
$env:PEBBLE_NATIVE_MODS = "hub_preview.section_block"

# force the Python stubs even for hooks that are native by default
python -m mods.clientside.src.launcher --launch --local --no-native
```

`--native-mods` needs memory mode; it is rejected together with `--copy`
(there is no on-disk form of the injection). The launcher log lines look like:

```
Started Pebble.exe pid 7944 (memory: 89 patches from 15 mod(s))
native: injected pebble_native.dll at 0x7ff9efc00000 (6 hook(s), thunk page 0x7ff6bb2c0000)
native: hook hub_preview.section_block at 0x7ff6b35dbacb -> thunk 0x7ff6bb2c0010 -> trampoline 0x7ff9efc01000
```

The dry run prints where each hook came from:

```
native hook hub_preview.section_block at 0x140197ACB -> PEBBLE_TRAMP_HUB_PREVIEW_SECTION_BLOCK (omits: none) [znw_pb-server (sibling): mods/hub_preview/native]
```

## 6. Porting a Python stub to Rust, step by step

### 6.1 Inventory: Python stubs to port

Every Python mod's patch list, classified. `logic` means the mod emits a code
cave/stub that a Rust handler must reproduce; `data` means pure byte flips or
table initialisation that stays a byte patch (no native hook needed). Patch
names and sizes are from the 1602 roster (`build_pbmod.default_mods`); a mod's
2001 table is the port agents' work and does not change the classification.

| mod (owner) | stub / cave patches (1602) | what the stub does | kind | proposed native replacement | risk | prio |
|---|---|---|---|---|---|---|
| `god-mode` (pebble-re) | stub 412 B @ `.reloc` tail `0x142B8E910`; `chat-hook` 5 B @ `0x14003FB6D`; `damage-hook` 6 B @ `0x1402A2BD0` | toggles the flag, `.heal`, damage immunity | logic | **native** (opt-in): `god_mode.chat` = `Entry::Jmp` @ `0x14003FB6D` (`Action::Skip` to the call site, the next hook or the epilogue; supersedes `chat-hook`) and `god_mode.damage` = `Entry::Function` @ `0x1402A2BD0` (abort = `ret`, sled replays 3 pushes; supersedes `damage-hook`). The `stub` patch stays: it owns the flag byte both hooks read. | damage low; chat medium (calls max-health + printer) | 1 / 8 |
| `hub-night-vision` (znw) | stub 71 B @ `.data` `0x14233B3B8`; `hook` 8 B @ `0x1402D92B1`; 3 data patches | keeps the night-vision effect alive in the Hall | logic | **ported 1602**: `hub_night_vision.hall_effect` = `Entry::Jmp` at the per-tick store; the handler keeps the 16-bit counter in the DLL, calls apply twice with Night Vision every 1799 ticks and always continues to the displaced store. Supersedes `stub` + `hook` + `bss-state-space` + `data-executable`; `max-effect-duration` stays | low logic | 2 |
| `hub-online-list-style` (znw) | wrapper 98 B @ `.text` padding; `call-hook` 5 B @ `0x1400AE255`; 3 color patches | recolors the viewer's own roster name | logic | **ported 1602**: `hub_online_list_style.self_name` = `Entry::Call` at the call-hook; the handler reads the stack arguments through the call-entry frame, calls name-style with style 0 between the global writes and restores them. Supersedes `wrapper` + `call-hook`; the colour/globals data patches stay | low (small, call site) | 3 |
| `chat-notice` (znw) | stub 106 B @ `.reloc`; helper 101 B @ `.rdata`; `hook` 8 B @ `0x140341AA1`; 13 marker-table inits | injects server marker lines, dispatches extension markers | logic + data | **ported**: `chat_notice.dispatch` = `Entry::Jmp` at `0x140341AA1` (resume `0x140341AA9`, skip = message-loop head); supersedes stub + helper + hook, the marker table/ret/claims stay data. Per-build slots (`manifest-2001.json`) | medium (marker table ABI) | 4 |
| `v-trigger` (pebble-re, mitm) | stub 102 B @ PE header slack; `hook` 15 B @ `0x14006CF7C` | matches `/v`, sends the vanish ping nonce | logic | **native** (opt-in): `v_trigger.vanish` = `Entry::Jmp` @ `0x14006CF7C`, always `Action::Skip` (offline `0x14006E238`, connected `0x14006CF8B`, sent `0x14006ECD5`; the displaced `je` cannot be replayed by the sled); supersedes `hook` and `stub` | low logic | 5 |
| `summon-1602` (pebble-re) | stub 461 B @ `.rdata` `0x14262E120`; name table 373 B; `hook` 6 B @ `0x14003FB7C` | parses `.s <mob>`, spawns mob/critter, sends the SYNC ping | logic + data | **native** (opt-in): `summon_1602.dot_s` = `Entry::Jmp` @ `0x14003FB7C`; non-matches use `Action::Continue` (sled replays `mov rcx,r15; mov rdx,rdi`), matches spawn + ping and skip to the epilogue. Name table embedded in Rust; supersedes `hook`, `stub` and `name-table` | medium | 6 |
| `hub-speed` (znw) | stub 417 B @ `.tls`; `chat-hook` 10 B @ `0x14003FB72`; `stat-hook` 8 B @ `0x1402D92A9` | `.speed`, Hall speed stat | logic | two mid-function hooks (`Entry::Jmp`); handler writes the stat field | medium | 7 |
| `back-command` (pebble-re) | stub 709 B @ `.rdata`; data 158 B; `chat-hook` 5 B @ `0x14003FB82` | `.back`/`.kill`, stores the previous pose, prints | logic | **ported 1602, opt-in**: `back_command.chat` = `Entry::Call` at `0x14003FB82`; the handler does the whole stub (DeathOrigin/realm compare, position snap, replies, and the `.kill` damage entry at `0x1402A2BD6` past god-mode's guard, built on a 16-aligned frame) and tail-jumps to the formatter otherwise. Supersedes `stub`, `data`, `chat-hook` | medium (big handler, printer) | 9 |
| `tp-command` (pebble-re) | stub 252 B @ `.reloc` tail `0x142B8E800`; player stub 763 B; player data 137 B; `hook` 13 B @ `0x14003FB60` | parses coordinates/names, calls the teleport routine | logic | **ported 1602, opt-in**: `tp_command.chat` = `Entry::Jmp` @ `0x14003FB60`; one handler for the whole chain (coordinate parse + `0x14006F1C0` call, roster/remote-entry player snap, replies) selecting its continuation per path (the displaced `je` cannot be replayed). Supersedes `hook`, `stub`, `player-stub`, `player-data` | high | 10 |
| `hub-snowman` (znw) | marker 8 B; gate 64 B; handler 202 B; immune-stub 35 B (37 B on 2001/2103: the hook site keeps the client at `[rsp+0x50]` there and `rsi` is the actor index - the 1602-shaped stub crashed every left click on an NPC); `snowman-immune` 5 B (native); rightclick 60 B; rightclick nop 5 B | spawns/guards the Hall snowman | logic + data | `hub_snowman.immune` and `hub_snowman.rightclick` (`Entry::Call` @ `0x14031C544`, native hook 1602 only; the assembly stub is ported to 2001) are native; the gate/handler remain (reached only through chat_notice's mid-function marker dispatch, `Entry::Jmp`) | medium | 11 |
| `hub-potlings` (znw) | stub 922 B @ `.rdata`; 2 marker inits | Hub potling cycle + damage rule | logic | its entry hook is the cautionary tale (crashed); port last, in game only | high | 12 |
| `styled-chat-format` (pebble-re) | stub 544 B; extra 258 B; `hook` 5 B @ `0x14031E4A6`; color-parse 6 B; gradient hooks 8/10 B; gradient code 697 B | rewrites chat entry `String`s, calls the allocator, gradient palettes | logic + data | **formatter ported**: `styled_chat_format.format` = `Entry::Call` at the entry-copy call `0x14031E4A1` (the stub's site is the next instruction); handler copies the entry and rewrites the `String`s through the client allocator. The gradient style/colour hooks stay Python for now (`Entry::Jmp` sites; the style hook also needs the hook site's own `rsp`); the palette table stays data | very high (allocator + string ownership) | 13 |
| `slash-prefix` (pebble-re) | 8 stubs (main 411 B, spawn 253, gold 100, clear 152, WorldEdit 127, router 143, trampoline 42, helper 928) + 3 section-header patches + 5 hooks | `/` prefix rewriting, `/hub` snap, `/spawn`, `/gold`, `/setspawn`, `/fly`, tick helper | logic + data | many interconnected mid-function hooks, a per-tick hook and a launch-mode-dependent stub; port last. **Partial**: `slash_prefix.router` (Entry::Jmp @ `0x1400416A9`) and `slash_prefix.tick` (Entry::Jmp @ `0x1402D92B9`) are native, with 2103 variants in `manifest/slash_prefix-2103.json` (`0x14007898B` / `0x1403434EF`); on 2103 the tick supersedes the four tick-only helper pieces and frees those caves. The main chat hook stays Python (all-or-nothing over all 8 stubs + the shared helper state + the launch-mode `//` routing) | very high | 14 |
| `creative-unlocker`, `test-realm`, `pose-motion`, `tpa-unlocker`, `chat-channels`, `no-splash`, `hub-signs` (pebble-re/znw) | scalar branch/flag patches only (2-9 B each, 24+1+1+6+1+1+2 patches) | remove client gates / flip branches | data | none - stays byte patches (a native hook would only add risk) | - | - |

Priority is smallest/safest first. `hub_preview.*` is already native (section
8). The hook shape is no longer a blocker: the mid-function entry
(`Entry::Jmp`, section 6.4) is implemented and proven in the client, so every
row with a `jmp`-style site is portable. What remains per row is handler work -
multi-exit logic (use the skip slot), game calls, allocator/string ownership -
plus the in-game verification each port needs before it can go `default`.

### 6.2 The steps

1. **Read the Python mod and its unicorn oracle** (`_re/test_<mod>_1207.py`);
   the oracle defines 1:1. Collect the hook VA, the displaced original bytes,
   the resume address(es), every game function the stub calls, and every
   client-struct offset.
2. **Pick the owning mod**: pebble-re-owned -> `src/mods/<mod>.rs` +
   `manifest/<mod>.json` + `_re/native_checks/<mod>.py`; server-owned ->
   `<znw>/mods/<name>/native/{mod.rs,manifest.json,native_check.py}`. Touch only
   your own mod's files.
3. **Choose the hook shape** (section 3.8): a `call` site (`Entry::Call`), a
   function entry (`Entry::Function`) or an arbitrary mid-function boundary
   (`Entry::Jmp`, section 6.4 - the safest choice there is a single displaced
   instruction of 5+ bytes, because then no branch target can land inside the
   patched range). Record the alignment note in the module docs.
4. **Write the `decide`/`apply` Rust transcription** of the stub, constants
   first (hook VA, resume, original bytes, field offsets), then a pure
   `decide(...) -> Decision` that is unit-testable without the game.
5. **Add the handler** `#[no_mangle] unsafe extern "C" fn
   pebble_handler_<mod>_<hook>(ctx: *mut Context, client: *mut u8) -> u32`
   returning `ACTION_RETURN`/`ACTION_CALL_ORIGINAL`. Validate pointers, fail
   closed, never unwind.
6. **Pair it with the exported trampoline**: `extern "C" { fn pebble_tramp_...; }`,
   `#[no_mangle] static PEBBLE_TRAMP_...: unsafe extern "C" fn() = ...;`, the
   `AtomicU64` slots (`original_export` for a function-entry hook; both
   `original_export` and `skip_export` for a mid-function hook) and
   `pebble_trampoline!(...)` / `pebble_jmp_trampoline!(...)`.
7. **Add a `pebble_test_<hook>` seam** that routes "call original" through a
   caller-supplied function pointer, so ctypes can drive the decision.
8. **Implement `registry()`** and list every hook in the manifest:
   `id`, `mod`, `hook_va`, `original`, `entry`, `resume_va` (function/jmp),
   `original_export` (function/jmp), `skip_va` + `skip_export` (jmp),
   `trampoline_export`, `exclude_patches` (every assembly patch it replaces),
   optional `builds`, optional `default`.
9. **Write ONE check file** (`_re/native_checks/<mod>.py` or
   `<mod>/native/native_check.py`) with `HOOKS = {...}`: an assembly runner
   (unicorn, from the oracle), a native ctypes runner, and the compared fields.
   Compare the semantics (path, calls, values written), never the raw stack.
10. **Test**: `cargo test` in the crate (unit tests, manifest drift, contract),
    `python -m _re.native_check --hook <id>`,
    `python -m _re.test_native_mods`, then the launcher dry run with
    `--native-mods <id>` (patch count must drop by exactly the superseded
    patches) and finally 3 controlled launches with a throwaway `--saves` root
    (menu reached, no `crash.txt`, hook lines logged). Only then consider
    `"default": true`.

### 6.3 The pilot: `god_mode.damage`

Files (all new except the two registration lines):

| file | content |
|---|---|
| `mods/native/pebble_native/src/mods/god_mode.rs` | `decide`, handler, trampoline, ctypes seam, unit tests |
| `mods/native/pebble_native/manifest/god_mode.json` | one hook entry (`entry: "function"`, `resume_va`, `original_export`, `exclude_patches: [["god-mode","damage-hook"]]`, `builds: ["1602"]`) |
| `_re/native_checks/god_mode.py` | assembly oracle (the damage section of the Python stub in unicorn) vs `pebble_test_god_mode_damage` |

What it does: the game calls the damage function at `0x1402A2BD0`; the
launcher overwrote the six prologue bytes with `jmp thunk; nop`. The
trampoline is entered with `rsp % 16 == 8` (the game's `call`), saves the
volatiles, calls the handler. The handler reads the god flag (still owned by
the Python chat stub at `0x142B8EAAB`) and `[rcx+0x8570]`, and returns
`ACTION_RETURN` (the trampoline `ret`s to the caller - damage skipped) or
`ACTION_CALL_ORIGINAL` (the trampoline jumps to the continuation sled
`41 57 41 56 41 55; jmp 0x1402A2BD6`).

Wiring it into the mod's own roster is one manifest flag, left to the mod's
owner: add `"default": true` to the hook entry to enable it by default (then
`--no-native` restores the Python stub), or enable it per launch with
`--native-mods god_mode.damage`. The Python `god_mode_1207.py` is NOT edited:
its `damage-hook` patch is superseded through the manifest while `stub` and
`chat-hook` stay.

Checks: `cargo test` (7 pilot unit tests), `python -m _re.native_check --hook
god_mode.damage` (6 differential cases: flag on/off x home/Hall/other
realm/0x101), `python -m _re.test_native_mods`, launcher dry run
(`--native-mods god_mode.damage` -> `Verified 120 patches from 20 mod(s)`
instead of 121, native hook line `omits: god-mode/damage-hook`).

### 6.4 The mid-function shape: `Entry::Jmp` (implemented)

Most remaining stubs hook an arbitrary instruction in the middle of a
function: neither a `call` site nor a function entry. The launcher writes a
5-byte `jmp rel32` there (plus `nop`s over the displaced instructions) and
`pebble_jmp_trampoline!` is entered by that jump - no return address is
pushed, and `rsp % 16` is whatever the function's frame has (0 or 8).

**Manifest entry** (`manifest/<mod>.json`):

```json
{
  "id": "example.mid",
  "mod": "example",
  "hook_va": "0x1403B7861",
  "original": "b84c000000",
  "entry": "jmp",
  "resume_va": "0x1403B7866",
  "skip_va": "0x1403B7866",
  "original_export": "PEBBLE_SLED_EXAMPLE_MID",
  "skip_export": "PEBBLE_SKIP_EXAMPLE_MID",
  "trampoline_export": "PEBBLE_TRAMP_EXAMPLE_MID",
  "exclude_patches": [["example", "stub"]]
}
```

`original` is the displaced instruction stream (5 bytes or more, complete
instructions, position-independent - the sled replays it verbatim), `resume_va`
the address after it, `skip_va` the `ACTION_SKIP` target, and the two exports
name the `AtomicU64` slots the launcher fills: `original_export` with the
continuation sled address (`<original>; jmp <resume_va>` in the RWX thunk page,
shared with the function-entry sleds) and `skip_export` with the live skip
target. `native_mods.hook_entry` validates these fields at selection time, so
an incomplete entry fails before a game starts.

**Rust side** (`src/mods/<mod>.rs` or `<znw>/mods/<name>/native/mod.rs`): the
handler is `unsafe extern "C" fn(ctx: *mut JmpContext, client: *mut u8) -> u32`,
`client` being whatever `rsi` held at the hook site. It returns

| action | constant | effect |
|---|---|---|
| CONTINUE | `ACTION_CONTINUE` (2) | restore the complete saved state, then jump to the continuation sled: the displaced instructions run and the code resumes at `resume_va`. |
| SKIP | `ACTION_SKIP` (3) | restore the complete saved state, then jump to the skip target (normally the function's epilogue, or whatever the handler stored in the skip slot). |

Any other return value continues (fail closed). The handler may rewrite the
volatile fields of `JmpContext` (`rax`, `rcx`, `rdx`, `r8-r11`, the xmm
registers) and the restored values take effect - that is the argument-rewriting
mechanism. It must not write `rsp` (it is restored from the context) and must
not depend on `Entry::Jmp` returning to it: the trampoline never returns.

There is no separate RETURN action, deliberately. A mid-function "leave the
function" stub must jump to the function's epilogue (or another exit the mod
author has verified): the trampoline cannot know the frame that has to be
unwound, and returning past the epilogue would leave the function's saved
callee-saved registers unrestored. Express it as `ACTION_SKIP` with the
epilogue as the skip target - that is the "exact epilogue expectations"
contract, and it is refused otherwise because the honest answer for an
arbitrary site is "continue".

**Alignment and register fidelity (by construction).** At entry
`R = rsp` with `R % 16` in `{0, 8}`:

1. `push rbp; mov rbp, rsp` - `rbp = R - 8`; `push rax` - the original `rax`
   sits at `[R-0x10]`; `pushfq; pop rax` - the flags are read into `rax`
   **before** anything rewrites them (`and` would).
2. `and rsp, -16` - whatever the parity, the base is now 16-aligned (the stack
   is `R-0x10` here, so the base is `R-0x10` or `R-0x18`).
3. `sub rsp, 0x1B8; add rsp, 8` - `E = base - 0x1B0` is still 16-aligned; the
   frame is `[E, base)`: 8 scratch bytes at `[E-8, E)`, 32 bytes of shadow
   space at `[E, E+0x20)`, and the `0x190`-byte `JmpContext` at `E+0x20`.
4. Every GPR, `rflags` and `xmm0-15` is stored into the context. The
   `movaps` slots are all `E+0x20+16k`, so they are 16-byte aligned by step 3
   (`Context` layout: `src/context.rs`).
5. `lea rcx, [ctx]; mov rdx, rsi; call handler` - at the call `rsp == E` and
   `E % 16 == 0`, so the handler sees the Win64 entry alignment
   (`rsp % 16 == 8`) and its shadow space is `[E, E+0x20)`.
6. After the handler: the chosen target (skip slot for `ACTION_SKIP`, sled slot
   otherwise) is stashed at `[R-8]` - the slot the entry `push rbp` wrote and
   that nothing below `rsp` owns. Then every GPR, `xmm0-15` and finally the
   flags are restored (`push [ctx+flags]; popfq` uses `[E-8]`), `rsp` is
   restored from the context with `mov rsp, [rsp+0x20]` (the effective address
   is computed before `rsp` changes), and `jmp [rsp-8]` jumps through the
   stash with no register to restore afterwards.

The glue writes nothing above the hook-site `rsp` (its frame is entirely
below, and `[R-8]`/`[R-0x10]` are its own pushes), and it restores
nonvolatile registers and `xmm6-15` exactly - even a handler that clobbers
them cannot leak that into the game.

**Proof.** `_re/native_checks/jmp_entry.py` emulates the real compiled
trampoline bytes of `src/probe.rs` in unicorn for `rsp % 16 == 0` and `== 8`,
with a fake handler that does aligned `movaps` spills in its own frame, uses
the stack and clobbers `xmm0`/`xmm6`: every GPR, all 16 xmm registers,
`rflags` and `rsp` must be identical at the sled, the same holds for the skip
target, the bytes above the hook-site `rsp` must be untouched and the handler's
frame must be 16-byte aligned. `_re/test_native_mods` runs the same emulation
plus a negative control (the alignment instruction removed) that must fail.
`python -m _re.native_check --all` runs it with every other check.

## 7. Calling-convention notes (what the glue relies on)

* Win64: args in `rcx, rdx, r8, r9`, then stack; `rax` is the return value;
  `rbx, rbp, rdi, rsi, r12-r15` and `xmm6-15` are callee-saved.
* `rsp % 16 == 8` at a function entry (after the call pushed the return
  address); the trampoline's `0xD8` frame restores alignment exactly.
* A `call` hook site and a `function` entry are both entered with
  `rsp % 16 == 8`, which is why one trampoline serves both. For
  `Entry::Function` the abort path is a plain `ret` (the caller's return
  address is on the stack) and the continue path jumps to the launcher's sled.
  Do **not** push a fake return address before the glue: it makes the frame
  `rsp % 16 == 0` and `movaps` faults (the `hub_potlings.immune` crash).
* On an abort, nonvolatile registers and `xmm6-15` are intact: the glue only
  touches volatiles, and the Rust handler preserves the callee-saved set by
  the ABI. `rax` is whatever the handler leaves in `Context::rax`.
* A mid-function site has **no** alignment guarantee: `rsp % 16` is 0 or 8.
  `pebble_jmp_trampoline!` aligns dynamically, so the handler still gets a
  16-aligned frame; the proof is in section 6.4. `and rsp, -16` rewrites the
  flags, which is why the flags are saved first.
* The mid-function glue restores every register, `rflags` and `rsp` from
  `JmpContext`; the displaced instructions must not be a branch target from
  outside (a single 5+ byte instruction guarantees that). `make_continuation`
  relocates a leading `call rel32` / `jmp rel32` for the sled address (the
  hub_speed chat hook's displaced dispatcher call is exactly that); every other
  relative form must already be position-independent or the hook must use
  `ACTION_SKIP` with explicit targets. It never returns to the handler, so a
  "leave the function" stub is `ACTION_SKIP` to the epilogue.
* The trampoline tail-jumps to the original instead of calling it so the
  original sees the same stack-argument offsets and the same return address
  (the resume address) it would see at the hook site.
* `xmm0-5` are saved/restored as 128-bit `movaps`; AVX upper halves are not
  touched because the Rust code is compiled for the baseline x86-64 target
  (no AVX), and legacy SSE stores leave the upper halves unchanged.
* The handler must not unwind: `panic = "abort"` in release, and any Rust
  panic across the FFI boundary would abort the game. Handlers validate
  pointers and fail closed.

## 8. Server-owned native mods (znw_pb-server)

Hub-specific native hooks belong to the znw_pb-server mod they serve and live
in that repo:

| mod | native source | documents |
|---|---|---|
| `hub_snowman` | `mods/hub_snowman/native/` | Hall snowman damage immunity (`hub_snowman.immune`), right-click speech nop (`hub_snowman.rightclick`) and the 2001 gate + spawn hook (`hub_snowman.hall_gate`); each hook's build list lives in its manifest |
| `hub_online_list_style` | `mods/hub_online_list_style/native/` | Online-list self-name recolour (`hub_online_list_style.self_name`) |
| `hub_night_vision` | `mods/hub_night_vision/native/` | Hall Night Vision refresh (`hub_night_vision.hall_effect`) |
| `hub_potlings` | `mods/hub_potlings/native/` | RETIRED - `hub_potlings.immune` crashed the client (unaligned trampoline stack at a function-entry hook; a post-prologue site was also tried and faulted with a garbage saved rcx); not registered |
| `hub_preview` | `mods/hub_preview/native/` | Hall portal preview draws OUR Hub (`hub_preview.*`) |
| `chat_notice` | `mods/chat_notice/native/` | the error-arm marker dispatcher (`chat_notice.dispatch`, every build: chat lines, killall, extension table, dealloc) |
| `hub_speed` | `mods/hub_speed/native/` | `.speed 1-5` chat parser and the per-tick speed-stat multiplier (`hub_speed.chat`, `hub_speed.stat`, 2103) |
| `flat_world` | `mods/flat_world/native/` | the flat Creative Home and its 64 x 64 Superflat (`flat_world.*`, 2301) |
| `arena_keep_inventory` | `mods/arena_keep_inventory/native/` | a death in the PvP arena leaves the inventory alone (`arena_keep_inventory.no_grave` + `.no_drain`, 2301; znw `main` since f531b53) - proven in the lab on 2026-12-26: `died`, no grave, no drop, respawn, client alive; a Home death is unchanged. Still to be seen: the hotbar contents after an arena death on an account that holds items. Since 2026-12-28 the arena is also the one in the Hub: the Hall kind with the dead player's feet inside the arena box (slots), or the old `pvp-arena` key |
| `hub_arena_pvp` | `mods/hub_arena_pvp/native/` | PvP inside the arena of OUR Hub, nowhere else in it (`hub_arena_pvp.sender` at `0x14036B088` + `.receiver` at `0x14010C087`, 2301): each hook displaces exactly the `jcc rel32` that skips the hit in a Hall-kind realm and replaces only its decision - `skip_va == resume_va` is the branch not taken, `ACTION_CONTINUE` replays the branch from the sled (the launcher re-encodes its `rel32`). The box comes from the slots (`worlds/hub/hub_arena.json`). Unit tests + `native_check` pass (2026-12-28); not yet seen in game |

Each has its own `README.md` next to the Rust module. The roots are discovered
by both the Python-mod loader and the DLL build:

1. `PEBBLE_EXTRA_MODS` (os.pathsep-separated) when set - an explicitly empty
   value disables extra mods entirely;
2. otherwise the sibling `../znw_pb-server/mods` checkout;
3. always the `mods/znw/mods` submodule checkout.

`build_dll` passes nothing special: `cargo build` inherits the environment, and
`build.rs` reads `PEBBLE_EXTRA_MODS` itself. A folder is a native mod when it
contains `native/mod.rs`; a folder name is claimed by the highest-priority root
(the submodule and the sibling are usually the same repo).

The same roots also locate stand-alone Rust tools that ship in a mod folder
without being native mods, e.g. `mods/bglogin/native/` (the background driver
behind in-game verification, see [`INGAME_VERIFICATION.md`](INGAME_VERIFICATION.md)).
Those crates have no `native/mod.rs`, are built on their own
(`cargo build --release`), and are never part of the DLL build.

## 9. Risks

* **Injection**: `CreateRemoteThread` + `LoadLibraryW` in a suspended process is
  a well-known technique but is still code injection; antivirus may flag it.
  It is enabled per hook: opt-in, or on by default only once a port declares
  itself ready (`--no-native` disables every hook).
* **Live code patching**: a wrong thunk/rel32 or a race would crash the client;
  all writes happen while the process is suspended.
* **Build coupling**: every VA is pinned to one exact build. 2001
  (SHA-256 `25bc...1816`) is the current build; the older 1602
  (`ddda...23bd`) constants are still the base of most manifests, so a client
  update invalidates the manifests and the Rust constants together. Re-harvest
  with `_re/harvest_offsets.py`.
* **Rust handler bugs** in pointer validation would be native crashes, not
  Python exceptions - keep the unit tests exhaustive.
* The handler runs on the game's own thread with a small stack budget; keep
  it allocation-free.

## 10. Verified vs assumed

Verified on this machine (2026-12-20):

* `cargo test` and `cargo build --release` pass (unit tests, the manifest drift
  test and the outside-the-crate contract test).
* The extra-root build compiles a znw-owned module into the DLL through
  `#[path]` (all `hub_preview.*` trampolines and handlers exported).
* `python -m _re.native_check --all` passes for every discovered hook
  (`hub_snowman.immune` differential against the assembly oracle, the five
  `hub_preview.*` hooks against the embedded cell table).
* Default roster unchanged: `_re.test_pbmod` still sees 20 mods / 121 patches
  with the sibling znw root; `_re.test_native_mods` covers the manifest merge,
  the root discovery, the per-build filter and the default/no-native selection.

Verified on this machine (2026-12-21, pilot):

* `cargo test` passes with and without `PEBBLE_EXTRA_MODS` (12 tests without
  the znw roots - including the 7 `god_mode` ones - and 36 with them, adding
  the server-owned mods' own tests; the contract test passes in both).
* `python -m _re.native_check --hook god_mode.damage` passes 6 differential
  cases against the Python stub's damage section in unicorn; `--all` passes
  for every discovered hook.
* Launcher dry run: `Verified 121 patches from 20 mod(s)` unchanged;
  `--native-mods god_mode.damage` -> 120 patches and one native hook line
  (`omits: god-mode/damage-hook`); `--no-native` -> 121.
* `_re.test_pbmod`, `_re.test_builds` and `_re.test_doc_links` pass.
* The function-entry install path (`jmp` write, continuation sled, slot write)
  is covered by unit tests of its byte builders only - it was never run in a
  game in this change (no launches were allowed).

Verified on this machine (2026-12-21, `rust-port-1`: `summon-1602`,
`god-mode` chat, `v-trigger`):

* `cargo test`: 44 tests pass (parsers, embedded table, effect boundaries,
  seams and registry entries of the three ports).
* `python -m _re.native_check --all` passes: `summon_1602.dot_s` 101,
  `god_mode.chat` 81 and `v_trigger.vanish` 60 differential cases against their
  assembly stubs in unicorn (every branch plus a seeded fuzz set).
* Dry run: `Verified 121 patches from 20 mod(s)` unchanged;
  `--native-mods summon_1602.dot_s,god_mode.chat,v_trigger.vanish` -> 115
  patches and the three native hook lines; `--no-native` -> 121.
* In game (1602, throwaway client, dev server, game launch lock held): a
  `verify_ingame` run with all three hooks PASSed - client alive after 80 s,
  1500 poses, healthy server connection, no new crash dump, no `crash.txt` -
  with `.home`, `.summon pig`, `.godmode`, `.heal`, `/v` and `.godmode` typed
  through the driver. Two further runs typed `.s pig`, `.s horse`, `.godmode`,
  `.heal` and `/v`; the god flag byte read from the live process was 1 after
  `.godmode`, so the chat handler demonstrably ran in game.
* Not verified in game: the visible effect of `.s <mob>` and `/v` (the
  commands were typed and the client survived, but no direct evidence shows the
  spawn or the vanish send). All three hooks stay opt-in for that reason.

* **The `hub_preview` hooks do not reach a stand portal's surface** (verified
  live 2026-12-20): with all five hooks installed and the Hall-leading stand
  portal at `[1228,84,1247]` in view, none of the five sites ran,
  `sub_140199f30` was never called and no Hall-sized world was read through
  `sub_1417009f0`; the surface reuses the Hall world meshed at startup. See
  `znw_pb-server/mods/hub_preview/native/README.md` ("Known limit").

Verified on this machine (2026-12-21, `rust-port-5`: `tp-command`, `back-command`):

* `cargo test`: 119 tests pass with the znw roots (the two ports add their
  parsers, realm branches, snap writer, the real `.kill` entry frame against
  its probe and their registry entries).
* `python -m _re.native_check --all` passes: `tp_command.chat` 33 and
  `back_command.chat` 27 differential cases against the assembly chain/stub in
  unicorn (coordinate forms, `~`, garbage, token counts, player names exact /
  prefix / ambiguous / not in world / several remotes, offline; `/back` same
  realm / other realm / no death / over-long key, `/kill` args, `rsp % 16` and
  fly restore, non-commands).
* Dry runs: `Verified 75 patches from 13 mod(s)` unchanged without native
  hooks (znw submodule present: 121 from 20 in the main checkout);
  `--native-mods tp_command.chat,back_command.chat` -> 68 and the two native
  hook lines; `--no-native` -> 75; build 2001 stays 62, and asking for a
  1602-only hook on 2001 is an error naming the build.
* In game (1602, throwaway client, Python parity server `_re/server.py` on an
  isolated port with a temp STATE - the shared dev server could not log anyone
  in that day - game launch lock held): `verify_ingame` PASS with both hooks
  and `.tp 72 65 66`, `.tp ~5 ~ ~-3`, `.tp nobody`, `.back`; the pose series
  jumped to `72.5,65,66.5` and then `77.5,65,63.5` and stayed, no crash dump,
  no `crash.txt`. A second run typed `.tp 80 65 70` and `.kill`: the pose went
  to `80.5,65,70.5` and the death screen plus the client's own `died` frame
  appeared, again with no crash.
* Not verified in game: the `.back` snap after a real death - the death
  screen's Respawn button cannot be activated with background input (posted
  keys and clicks are ignored), so the post-respawn `/back` was not driven.
  Both hooks stay opt-in for that reason.
* Two in-game crashes during the port were traced to the handler, not the
  contracts: `rax` is not the client at this chain position (earlier stubs
  clobber it) and a `call` entry has no launcher-written original slot. The
  final handler reads `[ctx+0xC0+0x70]` and resolves the formatter itself.

Verified on this machine (2026-12-21, mid-function entry):

* `_re/native_checks/jmp_entry.py` emulates the probe trampoline's real
  compiled bytes (from `pebble_native.dll`) in unicorn for `rsp % 16 == 0` and
  `== 8`, with a handler that does aligned `movaps` spills, uses the stack and
  clobbers `xmm0`/`xmm6`: every GPR, all 16 xmm registers, `rflags` and `rsp`
  are identical at the continuation sled **and** at the skip target, the game
  stack above the hook-site `rsp` is untouched and the handler's frame is
  16-byte aligned. `python -m _re.native_check --all` passes; a negative
  control with the dynamic alignment removed is caught
  (`_re/test_native_mods.py`).
* In game on the 1602 client: a throwaway probe (a temp extra-mod root, never
  committed) hooked the pose builder's `mov eax, 0x4c` at `0x1403B7861` - one
  5-byte instruction, `rsp % 16 == 0` at the site - with a handler that only
  counts and continues. `verify_ingame` **PASS**: the client stayed 63 s in the
  Hall (974 `poses_moving` frames, max gap 1.0 s), no new crash dump, no
  `crash.txt`, and the hook fired 1085 times (~17 Hz, the pose rate - not a hot
  loop).
* Launcher: `Verified 121 patches from 20 mod(s)` unchanged without native
  hooks; a mid-function hook is additive (omits nothing) and the launcher
  writes its thunk, continuation sled and both slots into the thunk page
  (`native: hook ... -> thunk ... -> trampoline ... -> sled ...` in the log).

Verified on this machine (2026-12-21, build 2103 `native-slash-2103`):

* `slash_prefix.router` and `slash_prefix.tick` have 2103 manifest entries
  (`manifest/slash_prefix-2103.json`, `Entry::Jmp` at `0x14007898B` / original
  `4889c64889d7`, resume `0x140078991`, skip `0x140078A46`; and at
  `0x1403434EF` / original `498b8ff0d60000`, resume `0x1403434F6`).
* `python -m _re.native_check` passes both 2103 hooks against the 2103 Python
  stubs in unicorn at the preferred image base **and** relocated by
  `0x40000000`: router 168 cases (84 x 2), tick 98 cases (49 x 2); the 1602
  checks are unchanged (84 + 49).
* **No caves for the snap on 2103**: the tick supersedes `tick-hook` plus the
  helper pieces `spawn-helper-4..7` - the pieces from the tick entry onward
  (`.idata +0xC0`, `.pdata +0xC6` 0x26, `.rsrc +0x5F` 0x20, `.text +0x00` 0x6B, the last shared
  with hub-online-list-style). `spawn-helper-4` was kept while the `/edit` arrival arm shared
  that `.idata` piece with the tick entry; the guard now forwards in-Hub lines without
  arming, so the arm code sits before the piece and it is tick-only again. The instruction stream up to the tick entry (dispatch, `/hub`, `/hall`, `/fly`,
  `/spawn`, the arm and the guard) still goes into `.reloc`, `.xdata`, `.data`
  and `.rdata`, and every page-permission patch stays because other stubs need
  those sections. The tick's arm counter and Hub flag byte still live in the
  helper data block (`0x142EC541C`: spawn +0x00, pending +0x0C, flag +0x0E):
  the `/hub` arm and the in-Hub guard are chat-path code, so moving that state
  into the DLL needs the main-stub port, not this one.
* `_re/test_slash_prefix_1207.py`: 59 tests pass, including a check that
  zeroing the superseded pieces leaves every chat-chain path unchanged.
* Launcher dry run on 2103: `Verified 102 patches from 12 mod(s)` without
  native hooks, `95` with `--native-mods slash_prefix.router,slash_prefix.tick`
  (`--native-mods all` selects exactly those two on 2103), back to `102` with
  `--no-native`. 1602 unchanged (75 / 72).



Verified on this machine (2026-12-21, `native-chain-2103`: `god_mode.damage`,
`god_mode.chat`, `back_command.chat`, `tp_command.chat`,
`styled_chat_format.format`):

* `cargo test` with the znw roots: 169 tests pass (each 2103 variant adds its
  constant, per-build layout and seam tests; the 1602 tests are unchanged).
* `python -m _re.native_check --all` (pebble-re checks): PASS, every 2103
  differential run at the preferred and a relocated image base:
  `god_mode.damage@2103` 12, `god_mode.chat@2103` 58,
  `back_command.chat@2103` 46, `tp_command.chat@2103` 48 and
  `styled_chat_format.format@2103` 36 cases (the znw-owned checks are separate;
  `hub_snowman.immune` failed in the concurrently edited sibling checkout, not
  in this port).
* Dry runs with `--no-extra-mods`: 2103 `Verified 102 patches from 12 mod(s)`
  without native hooks; with
  `--native-mods god_mode.damage,god_mode.chat,back_command.chat,tp_command.chat,styled_chat_format.format`
  -> 92 patches and the five native hook lines (10 superseded patches);
  `--no-native` -> 102. 1602 (75 patches / 13 mods) and 2001 (94 / 12) are
  identical to origin/main.
* The `default` flag is set only on the eleven 2103 hooks proven in game (see
  the next block); the 1602 ports stay opt-in.

Assumed / not verified:

* **`Entry::Function` in game**: resolved for `god_mode.damage` on 2103 (the
  fall test below). No other build runs it in game yet.
* **In-game behaviour**: the differential and table checks prove the Rust
  decisions match their oracles for the tested inputs; a human still has to hit
  the snowman and look at a Home portal's Hub preview in game.
* **A ported stub on `Entry::Jmp`**: the shape itself is proven (above), but a
  real port still needs its own differential check (`_re.native_check`) and its
  own in-game verification before it can be `default`.

Verified on this machine (2026-12-21, build 2103 in-game native run):

* **Router boundary check restored.** The 2103 native handler now uses the
  canonical `route_with(line, true)`; the installed 2103 stub dropped the
  token-boundary check only because its cave is exactly full. The 2103
  differential oracle is the installed stub with that one documented
  correction (the canonical 1602 stub decides the boundary): `slash_prefix.router@2103`
  runs 190 cases, and a cargo test drives `/copyx` through the 2103 seam as a
  resume.
* **Continuation-sled rel32 relocation.** `make_continuation` now re-encodes a
  leading `call rel32` / `jmp rel32` for the sled address (it takes
  `source_va`). The hub_speed chat hook displaces `call 0x1404000B0`; copied
  verbatim, the call jumped to free address space and the first chat line
  DEP-faulted the client (two dumps, 0x7ff66d4c7726-type addresses). Covered by
  `_re/test_native_mods`; the hub_speed pair then survived in game.
* **`back_command.chat@2103` check fixed**: its assembly oracle still mapped
  the old router `0x143463D98` as the stub exit, but the 2103 stub exits
  through the shared handler router `0x1434328E8` (`.xdata + 0x80`).
  `python -m _re.native_check --all` now passes completely.
* **In game** (dev server `127.0.0.1:28444`, visible throwaway clients, game
  launch lock held, all 14 hooks installed; screenshots under
  `.opencode-findings/native-2103/`):
  - `slash_prefix.tick`: `.hub` snap to `(70.7053, 65, 64.4698)`, yaw `+pi/2`,
    pitch 0, helper pending counter 0 and Hub flag 1 read live.
  - `slash_prefix.router`: `//copy` delivered as `.copy` (`<Player> .copy`
    echo, `WorldEdit is admin-only.` reply).
  - `god_mode.chat`: `God mode enabled.` / `God mode disabled.` and the flag
    byte `0x143463CAB` read 1 then 0.
  - `god_mode.damage`: a 120-block fall with god on survived at full hearts;
    the same fall with god off showed the death screen (`fell from a high
    place`).
  - `back_command.chat`: `No death to go back to.`
  - `tp_command.chat`: `Teleported to 100 65 100.`; the client position read
    `100, 50, 100` (x/z exact, y clamped by the terrain).
  - `styled_chat_format.format`: the own echo in a yellow name with `>>` and a
    head portrait; the server reply plain.
  - `hub_night_vision.hall_effect`: the night-vision icon in the Hall.
  - `hub_online_list_style.self_name`: the own name orange in the Tab list.
  - `hub_snowman.hall_gate`: the server logged the Hall snowman spawn request.
  - `chat_notice.dispatch`: the marker path ran (the snowman reached the gate)
    and the client survived.
  - `hub_speed.chat`: `.speed 3` handled and passed through (the dev account
    is not admin, so the server answered `Speed is admin-only.`); the
    `Speed set.` branch is unreachable there. `hub_speed.stat`: the stat field
    read `2.0` (the Hall factor). The pair stays opt-in.
  - `hub_snowman.rightclick`: installed and survived right-clicks at the
    crosshair and around it, but no background right-click hit the actor, so
    there is no direct proof; it stays opt-in.

Dry runs with `PEBBLE_EXTRA_MODS` = the znw main checkout: 2103 default
`Verified 120 patches from 19 mod(s), skipped 1` (`native: 11 hooks from 9
mod(s)`); `--no-native` 148; 2001 140; 1602 119 plus its one 1602 default hook.

