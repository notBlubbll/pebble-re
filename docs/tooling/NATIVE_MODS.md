# Native Rust mods (experimental, opt-in)

Compiled Rust replacements for the hand-assembled x86 stubs of the Python
memory mods. The goal is **1:1 behaviour**: a native hook must do exactly what
the assembly stub did, byte for byte in its observable effects, while being
written, reviewed and tested as Rust instead of hex.

Status: **pipeline verified; per-mod manifests, per-mod checks and extra-root
discovery in place**. The `hub_snowman.immune` actor-hit immunity hook and the
five `hub_preview.*` portal-preview hooks are native and server-owned (they ship
in znw_pb-server, see section 8). The logic-bearing Python mods are ported one at
a time; each port is an independent agent job.

Nothing here is on by default. Without `--native-mods` (or
`PEBBLE_NATIVE_MODS`) the launcher applies exactly the historical byte-patch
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
  src/mods/mod.rs                 pebble-re-owned native mods (currently none)
  tests/contract.rs               compile test: a mod written against the
  tests/contract/example_mod.rs    public API from OUTSIDE the crate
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

## 4. The native mod contract (frozen public API)

A native mod is `native/mod.rs` exposing `pub fn registry() -> Vec<Hook>` and
compiled into `pebble_native.dll`. It may use **only** the public API below;
`tests/contract.rs` + `tests/contract/example_mod.rs` compile a mod outside the
crate against exactly this list, so a break is caught by `cargo test`:

| item | what a mod uses it for |
|---|---|
| `Context` | the handler's first argument: saved `rcx, rdx, r8, r9, r10, r11, rax, xmm[0..6]`; read, and write back to change what the resumed code sees. |
| `ACTION_RETURN`, `ACTION_CALL_ORIGINAL` | the handler's return value: answer the call yourself (set `Context::rax`) or tail-jump to the original. |
| `Hook`, `Entry::{Call, Jmp { resume }}` | describe one hook for `registry()` (id, owning mod, hook VA, original bytes, entry shape, trampoline export, `exclude_patches`). |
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

## 6. Adding a port (10-line recipe for port agents)

1. Read the Python mod and its unicorn oracle (`_re/test_<mod>_1207.py`); the oracle defines 1:1.
2. Pick the owning mod: pebble-re-owned -> `src/mods/<mod>.rs` + `manifest/<mod>.json`; server-owned -> `<znw>/mods/<name>/native/mod.rs` + `manifest.json`.
3. Write the `decide`/`apply` Rust transcription of the stub (constants first: hook VA, resume, stub bytes, field offsets).
4. Add the handler `#[no_mangle] extern "C" fn pebble_handler_<mod>_<hook>(ctx: *mut Context, client: *mut u8) -> u32` returning `ACTION_RETURN`/`ACTION_CALL_ORIGINAL`.
5. Pair it with the exported `PEBBLE_TRAMP_*` static, the `AtomicU64` original slot and `pebble_trampoline!(...)`.
6. Add a `pebble_test_<hook>` seam that routes "call original" through a caller-supplied function pointer.
7. Implement `registry()` in the module and list every hook in your manifest (`exclude_patches` = the assembly patches it replaces, by name from `build_pbmod.py` or the znw entry module).
8. Write ONE check file: `_re/native_checks/<mod>.py` (pebble-re) or `<mod>/native/native_check.py` (znw) with `HOOKS = {...}` - assembly runner, native ctypes runner, compared fields.
9. Unit-test every branch and null pointer, then run `cargo test`, `cargo build --release`, `python -m _re.native_check --hook <id>`, `python -m _re.test_native_mods`.
10. Dry-run, then 3 controlled launches with a throwaway `--saves` root: menu reached, no `crash.txt`, hook lines logged.

## 7. Calling-convention notes (what the glue relies on)

* Win64: args in `rcx, rdx, r8, r9`, then stack; `rax` is the return value;
  `rbx, rbp, rdi, rsi, r12-r15` and `xmm6-15` are callee-saved.
* `rsp % 16 == 8` at a function entry (after the call pushed the return
  address); the trampoline's `0xD8` frame restores alignment exactly.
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
| `hub_snowman` | `mods/hub_snowman/native/` | Hall snowman damage immunity (`hub_snowman.immune`) |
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
  Only opt-in.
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
* Default roster unchanged: `_re.test_pbmod` still sees 15 mods / 93 patches
  with no extra root; `_re.test_native_mods` covers the manifest merge and the
  root discovery.

* **The `hub_preview` hooks do not reach a stand portal's surface** (verified
  live 2026-12-20): with all five hooks installed and the Hall-leading stand
  portal at `[1228,84,1247]` in view, none of the five sites ran,
  `sub_140199f30` was never called and no Hall-sized world was read through
  `sub_1417009f0`; the surface reuses the Hall world meshed at startup. See
  `znw_pb-server/mods/hub_preview/native/README.md` ("Known limit").

Assumed / not verified:

* **In-game behaviour**: the differential and table checks prove the Rust
  decisions match their oracles for the tested inputs; a human still has to hit
  the snowman and look at a Home portal's Hub preview in game.
