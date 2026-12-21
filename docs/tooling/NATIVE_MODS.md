# Native Rust mods (experimental, opt-in)

Compiled Rust replacements for the hand-assembled x86 stubs of the Python
memory mods. The goal is **1:1 behaviour**: a native hook must do exactly what
the assembly stub did, byte for byte in its observable effects, while being
written, reviewed and tested as Rust instead of hex.

Status: **pipeline verified; per-mod manifests, per-mod checks and extra-root
discovery in place**. The `hub_snowman.immune` actor-hit immunity hook and the
five `hub_preview.*` portal-preview hooks are native and server-owned (they ship
in znw_pb-server, see section 8). The logic-bearing Python mods are ported one at
a time; each port is an independent agent job. The first pebble-re-owned port is
the `god_mode.damage` pilot (`src/mods/god_mode.rs`), the worked example of
[section 6](#6-porting-a-python-stub-to-rust-step-by-step).

A native hook can be **opt-in** (`--native-mods a,b`), **on by default** for a mod
that declares its port ready (`"default": true` in its manifest entry, switched
off with `--no-native`) or **restricted to some builds** (`"builds": ["1602"]`).
Without any of that the launcher applies exactly the historical byte-patch
roster.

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
  src/context.rs                  Context: volatile registers saved by the trampoline
  src/game.rs                     module base, VA helpers, GameFns, struct offsets
  src/trampoline.rs               pebble_trampoline! macro: shared x86-64 glue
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

`Entry::Jmp { resume }` documents the other hook shape (the assembly immune
stub uses it): the trampoline pushes `resume` as a fake return address before
the same glue applies.

### 3.3 Registry and manifest merge

`registry()` in Rust is the runtime truth; the manifest is the launcher's copy.

* Each mod owns one `manifest/<mod>.json` (or `native/manifest.json` in znw):
  a JSON array of hook entries with `id`, `mod`, `hook_va`, `original` bytes,
  `entry` (`call`/`jmp` + `resume_va`), `trampoline_export`, `exclude_patches`
  and a description.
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

**ASLR**: the only fixed numbers are image-base VAs from the 1602 build. The
live game base comes from the child's PEB (`ImageBaseAddress`), the DLL base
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

### 3.8 Hook shapes: `Entry::Call` and `Entry::Function`

| entry | hook site | launcher writes | trampoline entry `rsp % 16` |
|---|---|---|---|
| `call` | a 5-byte-plus `call` | `call rel32` (+ `nop`s) | 8 (the call pushed a return address) |
| `function` | a **function entry** | `jmp rel32` (+ `nop`s over the prologue prefix) | 8 (the game's `call` pushed it) |
| `jmp` | anything else | **refused** | unknown |

Both supported shapes are entered exactly like a callee, so the shared `0xD8`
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

`Entry::Jmp` is the retired fake-return shape ("push `resume`, then run the
glue"). It misaligns the frame at a function entry (`hub_potlings.immune`
crashed in `movaps`) and its abort path would return to the fake address. Never
push a fake return address before the glue, and the launcher refuses `"jmp"`
entries with that message. Mid-function `jmp` hook sites stay ported in Python
unless their stack alignment at the site can be proven and a matching
trampoline variant exists.

## 4. The native mod contract (frozen public API)

A native mod is `native/mod.rs` exposing `pub fn registry() -> Vec<Hook>` and
compiled into `pebble_native.dll`. It may use **only** the public API below;
`tests/contract.rs` + `tests/contract/example_mod.rs` compile a mod outside the
crate against exactly this list, so a break is caught by `cargo test`:

| item | what a mod uses it for |
|---|---|
| `Context` | the handler's first argument: saved `rcx, rdx, r8, r9, r10, r11, rax, xmm[0..6]`; read, and write back to change what the resumed code sees. |
| `ACTION_RETURN`, `ACTION_CALL_ORIGINAL` | the handler's return value: answer the call yourself (set `Context::rax`) or tail-jump to the original. |
| `Hook`, `Entry::{Call, Function { resume }}` | describe one hook for `registry()` (id, owning mod, hook VA, original bytes, entry shape, trampoline export, `exclude_patches`). |
| `pebble_trampoline!(tramp, handler, original_slot)` | emits the shared trampoline; pair it with `extern "C" { fn tramp(); }`, an exported `static PEBBLE_TRAMP_*: unsafe extern "C" fn() = tramp;` and a `#[no_mangle] static AtomicU64` slot holding the original address. |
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
| `god-mode` (pebble-re) | stub 412 B @ `.reloc` tail `0x142B8E910`; `chat-hook` 5 B @ `0x14003FB6D`; `damage-hook` 6 B @ `0x1402A2BD0` | toggles the flag, `.heal`, damage immunity | logic | **pilot done**: `god_mode.damage` = `Entry::Function` @ `0x1402A2BD0` (abort = `ret`, sled replays 3 pushes). Next: `god_mode.chat` (multi-exit, mid-function) - its logic and differential seam are ported in `src/mods/god_mode_chat.rs` (`pebble_test_god_mode_chat`, not registered: needs `Entry::Jmp`) | damage low; chat medium (calls max-health + printer) | 1 / 8 |
| `hub-night-vision` (znw) | stub 71 B @ `.data` `0x14233B3B8`; `hook` 8 B @ `0x1402D92B1`; 3 data patches | keeps the night-vision effect alive in the Hall | logic | mid-function hook; needs the dynamic-alignment shape (6.4); handler = effect-vector state check | low logic, blocked shape | 2 |
| `hub-online-list-style` (znw) | wrapper 98 B @ `.text` padding; `call-hook` 5 B @ `0x1400AE255`; 3 color patches | recolors the viewer's own roster name | logic | **`Entry::Call`** at the call-hook; handler rewrites the color globals it already patches | low (small, call site) | 3 |
| `chat-notice` (znw) | stub 106 B @ `.reloc`; helper 101 B @ `.rdata`; `hook` 8 B @ `0x140341AA1`; 13 marker-table inits | injects server marker lines, dispatches extension markers | logic + data | marker tables stay data; the stub+helper are one handler on a mid-function hook - still Python until the mid-function `Entry::Jmp` shape lands (HLIL of `0x140341AA1` confirms a mid-function `mov rax,[rsp+0x1c0]`, not a call/function entry) | medium (marker table ABI) | 4 |
| `v-trigger` (pebble-re, mitm) | stub 102 B @ PE header slack; `hook` 15 B @ `0x14006CF7C` | matches `/v`, sends the vanish ping nonce | logic | mid-function hook (15 B, 3 exits); blocked shape. Handler = token match + `Send` call. Logic and seam are ported in `src/mods/v_trigger.rs` (`pebble_test_v_trigger`, not registered: needs `Entry::Jmp`) | low logic | 5 |
| `summon-1602` (pebble-re) | stub 461 B @ `.rdata` `0x14262E120`; name table 373 B; `hook` 6 B @ `0x14003FB7C` | parses `.s <mob>`, spawns mob/critter, sends the SYNC ping | logic + data | table embedded in `src/mods/summon.rs`; parser, spawn/ping effects and seam ported (`pebble_test_summon_1602`, not registered). The hook site `0x14003FB7C` is mid-function (`mov rcx,r15; mov rdx,rdi` before the `call 0x14071B1A0` at `0x14003FB82`), needs `Entry::Jmp` | medium | 6 |
| `hub-speed` (znw) | stub 417 B @ `.tls`; `chat-hook` 10 B @ `0x14003FB72`; `stat-hook` 8 B @ `0x1402D92A9` | `.speed`, Hall speed stat | logic | two mid-function hooks (blocked shape); handler writes the stat field | medium | 7 |
| `back-command` (pebble-re) | stub 709 B @ `.rdata`; data 158 B; `chat-hook` 5 B @ `0x14003FB82` | `.back`/`.kill`, stores the previous pose, prints | logic | **`Entry::Call`** at the chat-hook (`e8 19 b6 6d 00` is a real call); handler keeps a pose ring buffer (data slot) | medium (big handler, printer) | 9 |
| `tp-command` (pebble-re) | stub 252 B @ `.reloc`; player stub 763 B; player data 137 B; `hook` 13 B @ `0x14003FB60` | parses coordinates/names, calls the teleport routine | logic | mid-function hook (blocked shape); heavy float parsing, 2 game calls | high | 10 |
| `hub-snowman` (znw) | marker 8 B; gate 64 B; handler 202 B; immune-stub 35 B; `snowman-immune` 5 B (native); rightclick 60 B; rightclick nop 5 B | spawns/guards the Hall snowman | logic + data | `hub_snowman.immune` and `hub_snowman.rightclick` (`Entry::Call` @ `0x14031C544`, 1602 only) are native; the gate/handler remain (reached only through chat_notice's mid-function marker dispatch) | medium | 11 |
| `hub-potlings` (znw) | stub 922 B @ `.rdata`; 2 marker inits | Hub potling cycle + damage rule | logic | its entry hook is the cautionary tale (crashed); port last, in game only | high | 12 |
| `styled-chat-format` (pebble-re) | stub 544 B; extra 258 B; `hook` 5 B @ `0x14031E4A6`; color-parse 6 B; gradient hooks 8/10 B; gradient code 697 B | rewrites chat entry `String`s, calls the allocator, gradient palettes | logic + data | the palette table stays data; handler calls alloc/dealloc and rewrites `String` fields; mid-function hooks (blocked shape) | very high (allocator + string ownership) | 13 |
| `slash-prefix` (pebble-re) | 8 stubs (main 411 B, spawn 253, gold 100, clear 152, WorldEdit 127, router 143, trampoline 42, helper 928) + 3 section-header patches + 5 hooks | `/` prefix rewriting, `/hub` snap, `/spawn`, `/gold`, `/setspawn`, `/fly`, tick helper | logic + data | many interconnected mid-function hooks, a per-tick hook and a launch-mode-dependent stub; port last | very high | 14 |
| `creative-unlocker`, `test-realm`, `pose-motion`, `tpa-unlocker`, `chat-channels`, `no-splash`, `hub-signs` (pebble-re/znw) | scalar branch/flag patches only (2-9 B each, 24+1+1+6+1+1+2 patches) | remove client gates / flip branches | data | none - stays byte patches (a native hook would only add risk) | - | - |

Priority is smallest/safest first. `hub_preview.*` is already native (section
8). The single biggest blocker is the hook shape: most remaining stubs hook a
**mid-function** site with a `jmp`, and the current trampoline only has a
proven shape for `call` sites and function entries (section 3.8).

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
   function entry (`Entry::Function`), or stop - a mid-function `jmp` site is
   refused until the dynamic-alignment shape exists. Record the alignment
   proof in the module docs.
4. **Write the `decide`/`apply` Rust transcription** of the stub, constants
   first (hook VA, resume, original bytes, field offsets), then a pure
   `decide(...) -> Decision` that is unit-testable without the game.
5. **Add the handler** `#[no_mangle] unsafe extern "C" fn
   pebble_handler_<mod>_<hook>(ctx: *mut Context, client: *mut u8) -> u32`
   returning `ACTION_RETURN`/`ACTION_CALL_ORIGINAL`. Validate pointers, fail
   closed, never unwind.
6. **Pair it with the exported trampoline**: `extern "C" { fn pebble_tramp_...; }`,
   `#[no_mangle] static PEBBLE_TRAMP_...: unsafe extern "C" fn() = ...;`, the
   `AtomicU64` slot (`original_export` for a function-entry hook) and
   `pebble_trampoline!(...)`.
7. **Add a `pebble_test_<hook>` seam** that routes "call original" through a
   caller-supplied function pointer, so ctypes can drive the decision.
8. **Implement `registry()`** and list every hook in the manifest:
   `id`, `mod`, `hook_va`, `original`, `entry`, `resume_va` (function/jmp),
   `original_export` (function), `trampoline_export`, `exclude_patches`
   (every assembly patch it replaces), optional `builds`, optional `default`.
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

### 6.4 The mid-function shape (open design)

Most remaining stubs hook an arbitrary instruction in the middle of a
function. Neither supported entry kind covers them: a `call` hook needs a real
`call` site, and a function-entry abort (`ret`) is meaningless mid-function.
The candidate is a dynamically aligned trampoline (`push rbp; mov rbp, rsp; and
rsp, -16; ...; mov rsp, rbp; pop rbp; ret|jmp [slot]`) where the handler writes
its continuation address (resume, epilogue or another path) into the hook's
slot, so one hook can reproduce the stub's multiple exits. It is statically
sound but has never run in the client, so `"jmp"` entries are a hard launcher
error for now. Port agents: if your stub needs it, write the design and the
alignment proof in your findings, keep the Python stub enabled, and port the
parts that fit a `call`/function shape first.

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
| `hub_snowman` | `mods/hub_snowman/native/` | Hall snowman damage immunity (`hub_snowman.immune`) and right-click speech nop (`hub_snowman.rightclick`, 1602) |
| `hub_potlings` | `mods/hub_potlings/native/` | RETIRED - `hub_potlings.immune` crashed the client (unaligned trampoline stack at a function-entry hook; a post-prologue site was also tried and faulted with a garbage saved rcx); not registered |
| `hub_preview` | `mods/hub_preview/native/` | Hall portal preview draws OUR Hub (`hub_preview.*`) |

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
* **Build coupling**: every VA is pinned to the exact 2026121602 build
  (SHA-256 `ddda...23bd`); a client update invalidates the manifests and the
  Rust constants together. Re-harvest with `_re/harvest_offsets.py`.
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

* **The `hub_preview` hooks do not reach a stand portal's surface** (verified
  live 2026-12-20): with all five hooks installed and the Hall-leading stand
  portal at `[1228,84,1247]` in view, none of the five sites ran,
  `sub_140199f30` was never called and no Hall-sized world was read through
  `sub_1417009f0`; the surface reuses the Hall world meshed at startup. See
  `znw_pb-server/mods/hub_preview/native/README.md` ("Known limit").

Assumed / not verified:

* **`Entry::Function` in game**: the ABI argument is static (alignment,
  callee-saved registers, `ret` to the caller) and the decision is
  differentially checked, but the first real launch of `god_mode.damage` must
  confirm the abort and the sled replay (damage taken with the flag off, none
  with it on, no crash in the Hall).
* **In-game behaviour**: the differential and table checks prove the Rust
  decisions match their oracles for the tested inputs; a human still has to hit
  the snowman and look at a Home portal's Hub preview in game.
