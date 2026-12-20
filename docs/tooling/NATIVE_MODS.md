# Native Rust mods (experimental, opt-in)

Compiled Rust replacements for the hand-assembled x86 stubs of the Python
memory mods. The goal is **1:1 behaviour**: a native hook must do exactly what
the assembly stub did, byte for byte in its observable effects, while being
written, reviewed and tested as Rust instead of hex.

Status: **pipeline verified, template port done, first non-port hook shipped**.
The `chat-notice` actor-hit immunity stub is ported, differentially tested and
live-verified at the menu; `hub-preview` (below) is a new hook with no assembly
counterpart. The other logic-bearing mods (`styled-chat-format`, `slash-prefix`,
`tp-command`, `god-mode`, `speed-command`, `summon-1602`, `v-trigger`) are
**pending**; their placeholder module files do not exist yet, and each one is
an independent port that drops a new file into `src/mods/`.

Nothing here is on by default. Without `--native-mods` (or
`PEBBLE_NATIVE_MODS`) the launcher applies exactly the historical byte-patch
roster.

## 1. Layout

```
mods/native/pebble_native/
  Cargo.toml            cdylib + rlib, no dependencies
  rust-toolchain.toml   1.100.1 (the client's compiler) + msvc target
  manifest.json         launcher source of truth: hook id, VA, original
                        bytes, trampoline export, omitted byte patches
  src/lib.rs            Hook/Entry types, registry() - the ONE aggregation
                        point at the bottom
  src/context.rs        Context: volatile registers saved by the trampoline
  src/game.rs           module base, VA helpers, GameFns (allocator, chat
                        printer) with a test seam
  src/trampoline.rs     pebble_trampoline! macro: the shared x86-64 glue
  src/mods/mod.rs       one line per ported mod
  src/mods/chat_notice.rs   template port (chat_notice.immune)
```

Parallel port agents touch **one new file** in `src/mods/`, one `pub mod` line
in `src/mods/mod.rs`, one `hooks.extend(...)` line in `lib.rs` and one
`manifest.json` entry. Nothing else is shared.

> **Ownership note:** Server-owned native mod sources (hub_preview, the snowman
> hit-immunity port) are scheduled to move to `znw_pb-server/mods/<name>/native/`
> together with the build-time discovery of native modules from extra-mods roots;
> until then they live here.

## 2. Toolchain and build

Checked on this machine (2026-12-19):

| tool | version |
|---|---|
| rustup | 1.29.3 |
| rustc / cargo (default) | 1.99.1 |
| rustc / cargo used here | **1.100.1** (installed via `rustup toolchain install 1.100.1`; the client was built with the same release, commit `20ddd0171`) |
| linker | MSVC `link.exe` 14.44.35207 from Visual Studio 2022 Build Tools (`C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools`) |

`rust-toolchain.toml` pins 1.100.1, so **run cargo from the crate directory**
(rustup resolves the toolchain from the current directory, not from
`--manifest-path`):

```powershell
cd mods\native\pebble_native
cargo test                 # unit tests
cargo build --release      # target\release\pebble_native.dll
```

The launcher builds the DLL on first use when `--native-mods` is passed and the
DLL is missing, and fails with an actionable message when `cargo` is absent.
The DLL is **not committed** (it is a build artifact; the crate builds in
seconds and `target/` is gitignored) - the launcher needs a Rust toolchain the
first time, like any other build step.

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
ports), though the template only reads `rcx`.

`Entry::Jmp { resume }` documents the other hook shape (the assembly immune
stub uses it today): the trampoline must first push `resume` as a fake return
address, then the same glue applies. No native port uses it yet.

### 3.3 Registry and manifest

`registry()` in Rust is the runtime truth; `manifest.json` is the launcher's
copy. Each `Hook`/manifest entry carries:

* `id` - CLI name (`chat_notice.immune`);
* `mod` - owning Python mod (`chat-notice`);
* `hook_va` - image-base VA of the patched instruction;
* `original` - the bytes expected before patching (verified live);
* `entry` - `call` or `jmp` (+ `resume_va`);
* `trampoline_export` - exported data symbol holding the trampoline address;
* `exclude_patches` - `(mod, patch)` byte patches omitted for that launch.

A Rust test (`every_registered_hook_is_described_in_the_manifest`) fails when
the two drift.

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
The three proof launches loaded the DLL at different bases
(`0x7ff9efc00000`, `0x7ff9efc00000`, `0x7ffa0b500000`) with the game at
`0x7ff6b35d0000`.

## 4. Using it

```powershell
# dry run: plan only (prints "native actor-hit hook active")
python -m mods.clientside.src.launcher --dry-run --native-mods chat_notice.immune

# launch the full default roster with the native immune hook
python -m mods.clientside.src.launcher --launch --local --native-mods chat_notice.immune

# every manifest hook (once more mods are ported)
python -m mods.clientside.src.launcher --launch --local --native-mods all

# same via the environment
$env:PEBBLE_NATIVE_MODS = "chat_notice.immune"
```

`--native-mods` needs memory mode; it is rejected together with `--copy`
(there is no on-disk form of the injection). The launcher log lines look
like:

```
Started Pebble.exe pid 7944 (memory: 89 patches from 15 mod(s))
native: injected pebble_native.dll at 0x7ff9efc00000 (1 hook(s), thunk page 0x7ff6bb2c0000)
native: hook chat_notice.immune at 0x7ff6b35db44e -> thunk 0x7ff6bb2c0000 -> trampoline 0x7ff9efc01000
```

## 5. Adding a port (recipe for port agents)

1. Read the Python mod (`mods/clientside/src/<mod>_1207.py` or `_1602.py`) and
   its unicorn oracle (`_re/test_<mod>_1207.py`). The oracle defines 1:1.
2. Create `src/mods/<mod>.rs`:
   * constants copied from the Python module (hook VA, resume, stub bytes,
     field offsets);
   * a `decide`/`apply` function that is the Rust transcription of the stub;
   * a `#[no_mangle] extern "C" fn pebble_handler_<hook>(ctx, client) -> u32`
     returning `ACTION_RETURN` / `ACTION_CALL_ORIGINAL` (or doing the work and
     returning `ACTION_RETURN`);
   * `extern "C" { fn pebble_tramp_<hook>(); }`, an exported
     `PEBBLE_TRAMP_<HOOK>` static holding it, and
     `crate::pebble_trampoline!(...)`;
   * a `#[no_mangle] pebble_test_<hook>(...)` seam that routes the "original"
     through a caller-supplied function pointer;
   * `pub fn registry() -> Vec<Hook>`;
   * unit tests with mock buffers (every branch + null pointers).
3. Add `pub mod <mod>;` to `src/mods/mod.rs` and
   `hooks.extend(mods::<mod>::registry());` in `lib.rs`.
4. Add the manifest entry (id, VA, original bytes, trampoline export,
   `exclude_patches` = every `(mod, patch)` pair the native hook replaces -
   find them by patch name in `build_pbmod.py`'s `<mod>(source)` function).
5. Extend the differential harness `_re/native_check.py`: add an entry to
   `HOOKS` with the case list, a unicorn runner (reuse the existing test's
   setup) and a native runner (load the DLL with ctypes, call the test seam
   with a `CFUNCTYPE` fake original), and the fields to compare.
6. Run, from the repo root:
   ```powershell
   cd mods\native\pebble_native; cargo test; cargo build --release; cd ..\..\..
   python -m _re.native_check --hook <id>
   python -m _re.test_<mod>_1207
   python -m _re.test_native_mods
   ```
7. Live-verify: `--dry-run` then 3 controlled launches with a throwaway
   `--saves` root, checking `startup.txt` reaches `first frame shown`, no
   `crash.txt`, and the launcher log shows the injection and hook lines.

## 6. Calling-convention notes (what the glue relies on)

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

## 7. hub-preview: Hall portal previews show OUR Hub

A portal whose destination is `{"kind":"hall"}` is previewed from the client's
own Hall world - the preview never sends `peek_realm` for a Hall-kind
destination, so the baked-in Hall template is drawn even though the server
would answer a peek with OUR Hub. `hub-preview` replaces the preview's cell
source with OUR Hub's cells.

The preview function is `sub_140196e40` (`src/multiplayer/portal_preview.rs:121`,
range `0x140196E40..0x140199C64`). It works on **16x16x16 sections**, not
individual blocks, and reads the destination world only through

* `sub_1400f1180(world, x_chunk, z_chunk)` - section-column presence, and
* `sub_1417009f0(world, &section_pos)` - the 32-byte section record
  `{u8 kind, u16 state @2, u16 *blocks @8}` (kind 0: uniform `state`; else
  4096 `u16` states indexed `(x&15) | ((z&15) << 4) | ((y&15) << 8)` at
  `blocks`), indexed `(z_chunk * 8 + x_chunk) * 8 + y_chunk`.

Five call-site hooks (`hub_preview.section_count/_draw/_block/_fog_near/
_fog_far`) cover every world read in that function; nothing else in the client
is patched, so the real Hall (`/hall`) keeps the official template. Sections
with `y_chunk >= 3` (our cells start at `y = 48`) are answered from OUR Hub;
anything else returns `ACTION_CALL_ORIGINAL` (template fallback).

Data: `_re/export_hub_preview_cells.py --source <hall cells>` writes
`src/mods/hub_preview_cells.bin` (magic `HUBP`, version 1, cell/run counts,
then per run `varint delta_key, varint run_length, u16 state`; key is
`x | y<<7 | z<<14`, air dropped). The 1602 Hub is 314,315 non-air cells in
41k runs / 115 KB; the DLL expands it once into a 4 MiB BSS table. Regenerate
after a Hub map change and run `python -m _re.test_hub_preview_cells`.

Launch with `--native-mods hub_preview.section_count,hub_preview.section_draw,
hub_preview.section_block,hub_preview.section_fog_near,hub_preview.section_fog_far`
(or `all`). The in-game preview is only checkable by the user: stand at a Home
portal that leads to the Hub and look at the preview - it should show OUR Hub
around the arrival point, while `/hall` still shows the official Hall.

> **Ownership note:** Server-owned native mod sources (hub_preview, the snowman
> hit-immunity port) are scheduled to move to `znw_pb-server/mods/<name>/native/`
> together with the build-time discovery of native modules from extra-mods roots;
> until then they live here.

## 8. Risks

* **Injection**: `CreateRemoteThread` + `LoadLibraryW` in a suspended process is
  a well-known technique but is still code injection; antivirus may flag it.
  Only opt-in.
* **Live code patching**: a wrong thunk/rel32 or a race would crash the client;
  all writes happen while the process is suspended.
* **Build coupling**: every VA is pinned to the exact 2026121602 build
  (SHA-256 `ddda...23bd`); a client update invalidates the manifest and the
  Rust constants together. Re-harvest with `_re/harvest_offsets.py`.
* **Rust handler bugs** in pointer validation would be native crashes, not
  Python exceptions - keep the unit tests exhaustive.
* The handler runs on the game's own thread with a small stack budget; keep
  it allocation-free (the template does no allocation).

## 9. Verified vs assumed

Verified on this machine (2026-12-19):

* Toolchain builds and links (Rust 1.100.1 + MSVC 14.44.35207); 12 Rust unit
  tests pass; the DLL exports the trampoline, handler and test seam.
* Differential harness: 6 cases (`Hall/kind 0`, `Hall/kind 1`,
  `Hall/kind 255`, `outside Hall/kind 0`, `other realm`, `realm 0x101`) agree
  with the unicorn-emulated assembly stub on call count, return value and
  untouched memory.
* 3/3 controlled launches of the full 15-mod roster with the native immune
  hook reached the menu (`startup.txt` "first frame shown", no `crash.txt`),
  with the DLL injected and the hook written.
* Default roster unchanged: the existing `_re.test_chat_notice_1207`,
  `_re.test_pbmod` and `_re.test_native_mods` suites pass, and a dry run
  without `--native-mods` still verifies all 91 patches.

Assumed / not verified:

* **In-game behaviour**: nobody has hit the snowman in the Hall or another
  actor with the native hook active. The differential test proves the Rust
  decision matches the assembly stub for the same inputs; the assembly stub
  was live-verified separately. The user's check: in the Hub, hit the
  snowman - no damage; hit other actors elsewhere - damage as before.
* The original actor-hit function only depends on state the trampoline
  preserves (differential + ABI argument; not proven by a live hit).
