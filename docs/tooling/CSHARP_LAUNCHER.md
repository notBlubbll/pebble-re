# C# mod launcher - design

Status: **design only** (no launcher code is written by this document).
Scope: replace the Python launcher at play time with a packaged C# program
that starts Pebble with the byte-patch roster and the Rust native DLL, and
fill the launcher-side gaps the mods cannot do alone.

The division of labour is fixed by this design:

* **Python computes the plan.** Mod tables, stub builders, cave allocation,
  ASLR/overlap guards and their tests stay in
  `mods/clientside/src/` and `_re/`. The launcher exports one plan as JSON.
* **C# applies the plan, fail-closed.** It never derives a patch target from a
  mod's constants; it only performs the runtime-dependent arithmetic Python
  performs today (live image base + exported RVA, thunk allocation, `rel32`
  encoding), and that arithmetic is locked by parity tests (section 5).

---

## 1. Inventory: what the Python launcher does today

The entry points are `mods/launch.cmd` (a thin wrapper,
`mods/launch.cmd:17-21`) and `mods/clientside/src/launcher.py`. Memory mode is
implemented by `memory_patch.py`; the mod/plan layer by `build_pbmod.py`,
`pbmod.py`, `builds.py`, `caves.py` and `native_mods.py`.

### 1.1 Responsibilities

| # | Responsibility | Where | Inputs -> outputs | Needed at play time? |
|---|---|---|---|---|
| 1 | Resolve the target build | `builds.py:154-180` (`resolve`), `builds.py:93-99` (`find_exe`) | `--build`, exe bytes, registry -> `Build` | yes (which exe to start) |
| 2 | Identify by SHA-256, not path | `builds.py:140-151` | exe bytes -> `Build` or `UnknownBuild` | yes (plan validation) |
| 3 | Resolve game/assets defaults | `launcher.py:31-38`, `201-207` | build registry -> `Pebble.exe`, `assets/` | yes |
| 4 | Resolve saves root | `launcher.py:212-234`, `315-316`; `LOGIN.md:56-61` | `--saves`, preset -> directory (created) | yes |
| 5 | Discover mods | `launcher.py:62-68`, `71-86` | `--mod`, `--mods-dir`, or the built-in roster | yes (roster) |
| 6 | Build the byte-patch roster | `build_pbmod.py:925-980` (`default_mods`), `955-969` roster | exe bytes, build, routing -> `[mod dict]` | yes |
| 7 | Load extra/server-owned mods | `build_pbmod.py:776-922`; `LAUNCHING.md:123-147` | extra-mod roots -> mods | yes |
| 8 | Merge superseded patches | `build_pbmod.py:831-867` | mods -> mods | yes |
| 9 | Validate + apply byte patches | `pbmod.py:175-228` (`apply_mods`) | exe bytes, mods -> patched bytes + report | yes (validation) |
| 10 | Target-hash guard | `pbmod.py:177-181` | each mod's `target_sha256` | yes |
| 11 | Same-length guard | `pbmod.py:193-197` | original/patch lengths | yes |
| 12 | Absolute-image-pointer guard | `pbmod.py:161-172`, `198-206` | patch bytes, image base/size | yes |
| 13 | Overlap guard | `pbmod.py:216-219` | all patches -> disjoint ranges | yes |
| 14 | Original-byte guard | `pbmod.py:220-224` | patched-so-far bytes | yes (also live memory, §1.3) |
| 15 | Mapped zero-tail handling | `pbmod.py:141-158`, `207-212` | RVA outside raw data -> file offset + `virtual_tail` | yes |
| 16 | Cave map + audit status | `caves.py:61-399`, `423-455`; per-mod fit checks e.g. `build_pbmod.py:261-274` | build id -> cave families, runtime-verified/proposed | yes (report) |
| 17 | Select native hooks | `native_mods.py:74-81`, `159-187`, `332-363` | CLI/env/build/mods -> hooks | yes |
| 18 | Merge native manifests | `native_mods.py:253-307` | per-mod manifests -> hooks with `source` | yes |
| 19 | Drop superseded byte patches | `native_mods.py:366-382` | hooks, mods -> filtered mods | yes |
| 20 | Validate hook shape | `native_mods.py:96-112`, `115-145` | hook entry -> kind, slots | yes (before launch) |
| 21 | Build/locate the native DLL | `native_mods.py:467-492`, `495-505` | cargo -> `pebble_native.dll`, exports | yes (DLL must exist) |
| 22 | Resolve exports | `native_mods.py:453-464` | DLL PE -> `{export: RVA}` | yes |
| 23 | `--list` | `launcher.py:256-270` | mods/hooks -> stdout | no (inspection) |
| 24 | `--dry-run` | `launcher.py:241-302` | everything -> stdout, no writes | no (but the plan source) |
| 25 | `--copy` on-disk mode | `launcher.py:101-124`, `306-313`; `pbmod.py:231-261` | mods -> cached exe | optional (dev) |
| 26 | WorldEdit routing | `launcher.py:45-59` | preset/server -> `local`/`server` | yes (plan input) |
| 27 | Build the child environment | `launcher.py:317-338` | flags -> env block | yes |
| 28 | Show-state of the child window | `launcher.py:339-346` | `STARTUPINFO` `SW_SHOWNORMAL` | yes (hidden parent otherwise) |
| 29 | Start suspended | `memory_patch.py:440-452` | exe, cwd, env -> child pid | yes |
| 30 | Read the ASLR image base | `memory_patch.py:118-146` | PEB -> `ImageBaseAddress` | yes |
| 31 | Verify live original bytes | `memory_patch.py:187-192` | `ReadProcessMemory` vs plan | yes |
| 32 | Set page permissions | `memory_patch.py:194-207` | touched pages -> `PAGE_EXECUTE_READWRITE` | yes |
| 33 | Write patches | `memory_patch.py:208-209` | `WriteProcessMemory` | yes |
| 34 | Flush instruction cache | `memory_patch.py:210-215` | image range | yes |
| 35 | Inject the native DLL | `memory_patch.py:221-272` | DLL path -> module base | yes (Rust mods) |
| 36 | Allocate thunk page | `memory_patch.py:275-293` | hook VAs -> RWX page in `rel32` range | yes |
| 37 | Write thunks/trampolines/sleds | `memory_patch.py:296-424`; `native_mods.py:385-450` | hooks, exports -> hook patches + slots | yes |
| 38 | Resume the process | `memory_patch.py:427-437` | `NtResumeProcess` | yes |
| 31-38 retry window | loader not ready for a few ms | `memory_patch.py:456-466` (100 x 10 ms) | retry | yes |
| 39 | Autologin (title menu) | `launcher.py:376-390`; `autologin.py` | pid/title/presses -> Enter keys | 1602 only |
| 40 | Wait for exit | `launcher.py:391` | game exit code | yes |
| 41 | `bglogin` (form sign-in, chat) | `bglogin.py:283-348`; Rust `mods/bglogin/native` | window, saves, user -> session | 2103/2001 sign-in |
| 42 | In-game verification | `verify_ingame.py`; `INGAME_VERIFICATION.md:132-145` | throwaway run -> PASS/FAIL | no (agents) |
| 43 | Marker relay | `snowman_relay.py:1-23` | relayed TCP -> marker | no (agents) |
| 44 | Local login service | `_re/local_auth.py` | HTTP 28081 -> ticket | local preset |
| 45 | Local/server stack | `_re/start_local.ps1:42-106` | auth + server + client | local preset |

### 1.2 The exact launch sequence (memory mode)

1. Read the game file and resolve the build
   (`launcher.py:226-227`; `memory_patch.py:447`).
2. Load the roster, select native hooks, filter superseded patches
   (`launcher.py:243-253`).
3. Assemble `env` (see 1.4) and the `STARTUPINFO`
   (`launcher.py:317-346`).
4. `pbmod.apply_mods(source, mods)` once for the report
   (`launcher.py:352`), then `native_mods.prepare(native_hooks)` builds or
   locates the DLL and resolves exports (`launcher.py:353`;
   `native_mods.py:495-505`).
5. `memory_patch.launch_patched(game, mods, env, cwd=game.parent,
   startupinfo, native=plan)` (`launcher.py:354-356`).
6. Inside it: `memory_patch_plan(game_bytes, mods)` runs `apply_mods` again as
   the single-source validator (`memory_patch.py:160-176`, `449`).
7. `subprocess.Popen([game], cwd, env, startupinfo,
   creationflags=CREATE_SUSPENDED)` (`memory_patch.py:450-452`).
8. Retry loop: `apply_memory_patches(pid, ...)` up to 100 times, 10 ms apart,
   until the loader has exposed the PEB fields
   (`memory_patch.py:456-466`).
9. `install_native(pid, plan, image_base)` while still suspended
   (`memory_patch.py:468-469`).
10. `resume_process(pid)` via `NtResumeProcess`
    (`memory_patch.py:427-437`, `470`).
11. Autologin thread if requested (`launcher.py:376-390`), then
    `return game.wait()` (`launcher.py:391`).

`--copy` is different: it writes a patched exe to
`%TEMP%\opencode\pbmod-cache\<first-mod>-<modset hash>.exe`, reuses it only
when the contents hash matches, and starts it with a plain `Popen`
(`launcher.py:39`, `101-124`, `306-313`, `370-373`).

### 1.3 Live-memory checks and writes

* Process access: `PROCESS_VM_OPERATION | PROCESS_VM_READ |
  PROCESS_VM_WRITE | PROCESS_QUERY_INFORMATION` (`memory_patch.py:183-185`);
  native adds `PROCESS_CREATE_THREAD` (`memory_patch.py:304-306`);
  resume uses `PROCESS_SUSPEND_RESUME` (`memory_patch.py:429`).
* Image base comes from the child PEB (`NtQueryInformationProcess` class 0,
  second pointer-sized field, then `+0x10` `ImageBaseAddress`)
  (`memory_patch.py:118-146`).
* Every patch's `original` bytes are read from `base + rva` and compared
  before any write (`memory_patch.py:187-192`).
* Every touched 4 KiB page is `VirtualProtectEx`'d to
  `PAGE_EXECUTE_READWRITE` once, so stubs in `.rdata`/`.data`/`.tls`/`.pdata`
  can execute (`memory_patch.py:194-207`).
* Writes use `WriteProcessMemory`, then `FlushInstructionCache` over
  `[base, base + max(rva + len(patch)))` (`memory_patch.py:208-215`).
* On any exception the suspended child is killed and reaped
  (`memory_patch.py:473-479`).

### 1.4 Environment and saves

Base: `dict(os.environ)` (`launcher.py:317`). Always set:

| Variable | Value | Source |
|---|---|---|
| `PEBBLE_ASSETS` | `--assets` (default `<game>/assets`) | `launcher.py:318`, `201-207` |
| `PEBBLE_HANDED_OFF` | `1` (no updater handoff) | `launcher.py:319` |
| `PEBBLE_BROWSER_LOGIN` | `0` (password UI) | `launcher.py:320` |
| `PEBBLE_NO_DIAGNOSTICS` | `1` with `--no-telemetry`; 2001 always gets `1`; for 2103 `--local` drops an inherited value so the loopback web listener catches the records | `launcher.py` telemetry block |
| `PEBBLE_RESET_GPU` | `1` only with `--reset-gpu` (2001/2103) | `launcher.py:326-327` |
| `PEBBLE_SERVER` | `--server` / preset | `launcher.py:328-332` |
| `PEBBLE_SERVER_NAME` | `--server-name` / preset | `launcher.py:328-332` |
| `PEBBLE_WEB_URL` | `--web-url` / preset | `launcher.py:328-332` |
| `PEBBLE_SAVES` | `--saves` / preset, created first | `launcher.py:315-316`, `330` |
| `PEBBLE_LAYOUT` | `streamed` (default), `normal`, or removed for `none` | `launcher.py:333-338` |

Presets: `--local` fills `127.0.0.1:28444`, `http://127.0.0.1:28081`,
`Pebble custom`, `_re/local-profile` (`launcher.py:213-218`); `--proxy` fills
`127.0.0.1:28443`, `https://pebbleworlds.com`, `Pebble proxy`
(`launcher.py:219-222`). `--local` with a non-default build requires an
explicit `--saves` (`launcher.py:228-234`). Without `PEBBLE_SAVES` the client
uses `%APPDATA%\Pebble` (`LOGIN.md:56-61`).

### 1.5 Native injection mechanism (exact)

While the child is suspended (`memory_patch.py:221-272`):

1. The DLL path is made absolute and encoded UTF-16LE + NUL
   (`memory_patch.py:234-235`).
2. `VirtualAllocEx` three blocks: the path (`MEM_COMMIT|MEM_RESERVE`,
   `PAGE_READWRITE`), an 8-byte output slot, and the stub
   (`PAGE_EXECUTE_READWRITE`) (`memory_patch.py:236-249`).
3. The stub is
   `mov rax, LoadLibraryW; mov rcx, path; sub rsp, 0x28; call rax;
   add rsp, 0x28; mov rcx, out; mov [rcx], rax; ret`
   (`memory_patch.py:240-247`).
4. Write path, zero slot, stub; `CreateRemoteThread` at the stub;
   `WaitForSingleObject` (60 s); read the 8-byte `HMODULE` back; free all three
   blocks (`memory_patch.py:252-272`).
5. Why not simpler: `GetExitCodeThread` truncates the pointer to 32 bits, and
   a suspended process's PEB loader list is not initialised, so neither can be
   used to find the module; kernel32 is a KnownDLL at one address per boot
   session, so the local `LoadLibraryW` address is valid in the child
   (`memory_patch.py:221-233`).

Then, still suspended:

* Read each trampoline pointer from `dll_base + exports[trampoline_export]`
  (`memory_patch.py:312-318`).
* `hook_va = image_base + (hook_va_manifest - 0x140000000)`
  (`memory_patch.py:319`).
* Allocate one 0x1000 RWX page at the first candidate
  `base + {0x02000000, 0x08000000, 0x10000000, 0x20000000, -0x08000000,
  0x40000000}` (rounded down to 64 KiB) where every `base + index*16` is within
  signed 32-bit range of its `hook_va + 5`; free and retry otherwise
  (`memory_patch.py:275-293`).
* Thunk = `FF 25 00 00 00 00` + 8-byte trampoline address
  (`native_mods.py:67`, `385-389`).
* Per hook: write the thunk, verify the original bytes, build the hook patch
  (`E8`/`E9` + `rel32`, `native_mods.py:392-414`), and for `function`/`jmp`
  entries write a continuation sled `original + jmp resume` into the same page
  and store its address (and the skip target) in the DLL's exported
  `AtomicU64` slots (`memory_patch.py:328-406`; `native_mods.py:417-450`).
* `VirtualProtectEx` every hook page to RWX, write `patch + 0x90 * (len -
  len(patch))`, flush the instruction cache (`memory_patch.py:407-417`).

---

## 2. Gaps the mods cannot do alone

These are the launcher-side jobs found in the code. "Owner" is the
recommendation for where the work should live.

| Gap | What happens today | Owner | Needed for "click Play"? |
|---|---|---|---|
| **Automatic sign-in** | 1602: `--autologin` presses Enter on the title menu (`launcher.py:376-390`). 2103/2001: no title-menu sign-in; the winit form is driven by `bglogin join`/`login` (`bglogin.py:283-348`; `INGAME_VERIFICATION.md:93-125`). | **Launcher** (orchestrates, owns the window/pid); form driving stays in the Rust `bglogin` until a C# driver is proven | yes |
| **Local login service** | `_re/local_auth.py` serves `/api/game-login`, `/api/online` and stub routes on `127.0.0.1:28081` (`local_auth.py:1-5`, `29-31`, `67-89`; `LOGIN.md:28-40`). | **Service** (a small C# service in `znw_pb-server`, using the existing account DB), Python kept for dev | yes for the local preset |
| **Start the local stack** | `_re/start_local.ps1` starts auth + server, backs up account files and launches the client (`start_local.ps1:42-106`). | **Launcher** starts services; **Service** hosts them | yes for the local preset |
| **Build registry / switch** | `builds.py:102-113` registry, `--build` (`launcher.py:133-136`), install/update candidates (`builds.py:64-99`), `%APPDATA%\Pebble\updates\<number>\Pebble`. | **Launcher** selects and validates; registry data is exported from Python, never re-typed in C# | yes |
| **Build updates** | The client updater is deliberately disabled for modded launches (`PEBBLE_HANDED_OFF=1`, `launcher.py:319`). | **Service** (update checker) or external; the launcher must never silently swap the exe under a running plan | no |
| **Save-root handling** | `--saves` is created (`launcher.py:315-316`); `start_local.ps1:55-59` backs up `account-*.json`; shared profiles require `-AllowSharedProfile` (`start_local.ps1:42-43`); each root has its own remembered account (`LOGIN.md:56-64`). | **Launcher** (isolation + backup + clear error); conversion stays external | yes for the local preset |
| **Crash monitoring** | `verify_ingame` checks `%LOCALAPPDATA%\CrashDumps\Pebble.exe.*.dmp` and `<saves>\crash.txt` (`INGAME_VERIFICATION.md:132-145`); `gpu.lock`/`gpu-attempts.txt` retry state (`INGAME_VERIFICATION.md:115-118`). | **Launcher** (detect, report, point at logs); no upload unless the user opts in | no, but needed for support |
| **Server status** | `PEBBLE_SERVER_NAME` is only a label (`launcher.py:328-332`); `_re/local_auth.py` exposes `/api/online` (`LOCAL_API.md:3-9`, `21-44`). | **Launcher** displays; **Service** provides the data | no |
| **Diagnostics opt-out** | `--no-telemetry` -> `PEBBLE_NO_DIAGNOSTICS=1`; `--local` keeps diagnostics on so `_re/local_auth.py` catches them (they never leave the machine). | **Launcher** (before the exe starts) | yes (privacy) |
| **GPU retry reset** | `--reset-gpu` -> `PEBBLE_RESET_GPU=1` (`launcher.py:197-199`, `326-327`). | **Launcher** (expose the flag) | no |
| **Marker relay** | `_re/snowman_relay.py` injects the Hall marker for tests (`snowman_relay.py:1-23`; `INGAME_VERIFICATION.md:147-157`). | **External** (test tooling) | no |

Minimum for a player to click Play: build selection (4), roster/plan
validation (9-14), memory patching (29-34), native injection when hooks are
default (35-38), env + diagnostics opt-out (27, 28), sign-in (41), and the
local stack only when the local preset is chosen.

---

## 3. Plan JSON contract

New Python output: `launcher --dry-run --json` (and `--plan-out FILE`). It is
the same computation as the current dry run (`launcher.py:241-302`) plus the
data memory mode needs, serialised instead of printed. `--dry-run` keeps its
human text output; `--json` switches stdout to one JSON document.

### 3.1 Schema (`pebble-launch-plan/1`)

```json
{
  "format": "pebble-launch-plan/1",
  "generator": {"module": "mods.clientside.src.launcher", "version": "..."},
  "generated_at": "2026-12-21T12:00:00Z",
  "plan_sha256": "<sha256 of the canonical JSON with this field empty>",

  "build": {
    "id": "2103", "number": 2026122103,
    "sha256": "3781...dada", "pe_timestamp": 1797845317, "size": 54910976
  },
  "game": {"path": "C:\\...\\Pebble.exe", "image_base": "0x140000000",
           "section_alignment": 4096, "file_alignment": 512},

  "mods": [
    {"name": "slash-prefix", "version": "0.6.9", "origin": "pebble-re",
     "target_build": 2026122103, "target_sha256": "3781...dada",
     "patch_count": 41}
  ],
  "skipped_mods": [{"name": "v-trigger", "build": "2103"}],

  "patches": [
    {"owner": "slash-prefix/stub", "mod": "slash-prefix", "name": "stub",
     "address_kind": "va", "va": "0x1434328E0", "rva": "0x34328E0",
     "original": "001122...", "patch": "aabbcc...",
     "section": ".xdata", "file_offset": 123456,
     "virtual_tail": false, "protect": "PAGE_EXECUTE_READWRITE"}
  ],
  "page_protections": [
    {"base_rva": "0x3432000", "size": 4096, "protect": "PAGE_EXECUTE_READWRITE"}
  ],

  "caves": [
    {"family": "rdata_block", "va": "0x142EC3A11", "size": 1927,
     "section": ".rdata", "status": "runtime-verified",
     "slots": [{"mod": "hub-snowman", "patch": "rightclick-stub",
                "offset": 1501, "size": 60}]}
  ],

  "native": {
    "enabled": true,
    "selection": "default | explicit | all | disabled",
    "requested": ["hub_snowman.hall_gate", "..."],
    "dll": {"path": "C:\\...\\pebble_native.dll", "sha256": "...",
            "size": 123456,
            "exports": {"PEBBLE_TRAMP_HUB_SNOWMAN_HALL_GATE": "0x1234"}},
    "thunk_page": {"size": 4096, "stride": 16,
                   "hints_rva": ["0x2000000", "0x8000000", "0x10000000",
                                  "0x20000000", "-0x8000000", "0x40000000"],
                   "rel32_check": "thunk_va - (hook_va + 5) in [-2^31, 2^31)"},
    "hooks": [
      {"id": "hub_snowman.hall_gate", "mod": "hub_snowman",
       "hook_va": "0x1400793BA", "hook_rva": "0x793BA",
       "original": "488b...", "entry": "jmp",
       "resume_va": "0x1400793C2", "resume_rva": "0x793C2",
       "skip_va": "0x1400793C2", "skip_rva": "0x793C2",
       "trampoline_export": "PEBBLE_TRAMP_HUB_SNOWMAN_HALL_GATE",
       "original_export": "PEBBLE_ORIGINAL_HUB_SNOWMAN_HALL_GATE",
       "skip_export": "PEBBLE_SKIP_HUB_SNOWMAN_HALL_GATE",
       "exclude_patches": [["hub-snowman", "hall-gate"]],
       "slots": {"PEBBLE_HUB_SNOWMAN_GATE_REALM": "0x8570"}}
    ]
  },

  "env": {"set": {"PEBBLE_ASSETS": "C:\\...\\assets", "PEBBLE_HANDED_OFF": "1",
                  "PEBBLE_BROWSER_LOGIN": "0", "PEBBLE_NO_DIAGNOSTICS": "1",
                  "PEBBLE_LAYOUT": "streamed"},
          "unset": [], "inherit": true},

  "saves": {"path": "C:\\...\\_re\\local-profile", "create": true},
  "launch": {"exe": "C:\\...\\Pebble.exe", "cwd": "C:\\...\\Pebble",
             "show_window": 1, "suspended": true},
  "checks": {
    "target_sha256": true, "original_bytes_in_memory": true,
    "overlaps": true, "pages_mapped": true, "native_exports_present": true,
    "native_rel32_range": true, "dll_sha256": true
  },
  "copy_mode": {"supported": false, "reason": "native hooks need memory mode"}
}
```

### 3.2 Rules

* **Required fields are checked, unknown fields ignored.** C# validates
  `format` (same major), every required key, non-empty `patches`, and that
  each patch has `rva`, `original`, `patch` with equal non-zero lengths.
* **Versioning**: breaking changes bump the major (`/2`); additive fields keep
  `/1`. The C# applier refuses a plan whose `format` major it does not know
  and never guesses defaults for missing required data.
* **Single source of truth**: Python computes `rva` from `va - ImageBase` for
  VA patches and from the PE section table for file-offset patches
  (`memory_patch.py:149-157`, `160-176`); it computes the page set, the hook
  RVAs (`hook_va - 0x140000000`, exactly `memory_patch.py:319`), resume/skip
  RVAs, and the slot values (`native_mods.py:115-145`). C# adds only the live
  module base from the PEB.
* **The one runtime exception**: thunk allocation and `rel32` encoding depend
  on addresses only known in the child. The plan carries the policy (hints,
  stride, range rule) and C# implements exactly the algorithms at
  `memory_patch.py:275-293` and `native_mods.py:392-414`. These are locked by
  generated vectors (section 5), so a divergence fails a test rather than a
  player's game.
* **Fail-closed fields**: `game.image_base`, `build.sha256`,
  `native.dll.sha256`, and every patch `original` are assertions, not hints.
* `plan_sha256` makes logs reproducible and lets the C# applier log exactly
  which plan it applied. It is an integrity check, not a signature; signing is
  a packaging decision.
* The plan contains no secrets: no account tokens, no passwords, no DB path
  contents. Server URLs and saves paths are included because the child needs
  them.

---

## 4. C# architecture

### 4.1 Location and projects

The launcher belongs to the client, so it lives in **pebble-re**; services that
belong to the server stay in **znw_pb-server**. It follows znw's C# toolchain
conventions (`net11.0` from `Directory.Build.props`, SDK `11.0.100` from
`global.json`, `scripts/build.ps1` / `scripts/test.ps1`; znw
`src/ZnwPbServer.Core` is the model for the shared library).

```
pebble-re/
  tools/PebbleLauncher/
    PebbleLauncher.slnx
    Directory.Build.props          net11.0, nullable, implicit usings
    global.json                   11.0.100, rollForward latestFeature
    src/PebbleLauncher.Core/      plan model, validator, injector, native installer, logging
    src/PebbleLauncher/          console exe (CLI parity, presets, orchestration)
    tests/PebbleLauncher.Tests/  console test harness (znw style, run with dotnet run)
    scripts/build.ps1           restore, build, publish single-file
    scripts/test.ps1            build + harness + Python parity tests
    plans/                      GENERATED at packaging time: builds.json,
                                1602.json, 2001.json, 2103.json
```

`PebbleLauncher.exe` is published self-contained, single-file, to `build/`
(gitignored). The user-facing copy is `mods\launch.exe`; `mods\launch.cmd`
stays as the development shim (`mods/launch.cmd:14-21`).

### 4.2 Components

| Component | Responsibility |
|---|---|
| `PlanModel` | Records for the schema in 3.1, `System.Text.Json` source generation |
| `PlanValidator` | Format major, required fields, patch lengths, page ranges, hook fields |
| `PlanSelector` | Picks a plan by exe SHA-256 from `plans/`; refuses an unknown build |
| `BuildRegistry` | Reads `plans/builds.json` (exported from `builds.py`); finds installs/updates; never re-types a SHA |
| `EnvironmentBuilder` | Exact env set/unset and preset rules of `launcher.py:213-234`, `317-338` |
| `ProcessLauncher` | `CreateProcessW` suspended, `STARTUPINFOW` show state, env block |
| `ProcessMemory` | P/Invoke `OpenProcess`, `ReadProcessMemory`, `WriteProcessMemory`, `VirtualProtectEx`, `VirtualAllocEx`, `VirtualFreeEx`, `FlushInstructionCache`, `NtQueryInformationProcess`, `NtResumeProcess` |
| `BytePatchApplier` | PEB base, live original-byte checks, page protect set, writes, flush, retry window |
| `NativeInstaller` | Remote `LoadLibraryW` stub, thunk page, thunks, hook patches, sleds, slots, export resolution |
| `LaunchLogger` | Console lines mirroring Python plus optional file log |
| `ExitCodes` | Stable codes (4.6) |
| `Cli` | argparse-compatible flags and presets |

### 4.3 P/Invoke surface

`CreateProcessW`, `ResumeThread` (optional; the Python equivalent uses
`NtResumeProcess` because it only keeps the pid - `memory_patch.py:427-437`),
`OpenProcess`, `CloseHandle`, `ReadProcessMemory`, `WriteProcessMemory`,
`VirtualProtectEx`, `VirtualAllocEx`, `VirtualFreeEx`, `CreateRemoteThread`,
`WaitForSingleObject`, `FlushInstructionCache`, `GetExitCodeProcess`,
`TerminateProcess`, `WaitForSingleObject` on the process, `NtQueryInformationProcess`,
`NtResumeProcess`, `LoadLibraryW` (only its address is used),
`QueryFullProcessImageNameW` (diagnostics).

The injector is a line-for-line port of `memory_patch.py:221-272` (same stub
bytes, same allocations, same 60 s wait, same free). Do not "improve" it to
`QueueUserAPC` or manual mapping in the first version: parity is the point.

### 4.4 Verification and fail-closed behaviour

Identical to Python, in this order:

1. Validate the plan structurally before touching the filesystem.
2. SHA-256 the exe; it must equal `build.sha256` (the `pbmod.py:177-181`
   guard, lifted to the whole plan).
3. Create the process suspended; on any later failure `TerminateProcess` +
   wait, then exit non-zero (`memory_patch.py:473-479` parity).
4. Read the PEB image base; it must be non-zero and page-aligned
   (`memory_patch.py:118-146`).
5. For every patch, read `base + rva`, compare to `original`; first mismatch
   names the owner, address, actual and expected bytes (same message shape as
   `memory_patch.py:190-192`).
6. Protect the planned pages (fail on any error), write, flush.
7. Native: DLL SHA-256 must match; every required export must exist; every
   trampoline pointer must be non-null; every hook site must verify; the
   thunk page must satisfy `rel32`; slots must have exports.
8. Only then `NtResumeProcess`.
9. Log a machine-readable summary line and, optionally, write
   `<saves>\launcher-<timestamp>.log`.

Nothing is ever written to the game file in memory mode. `--copy` is out of
scope for the first C# version (it stays in Python; the plan carries
`copy_mode.supported`).

### 4.5 CLI parity

Every flag of `launcher.py:130-199` is accepted with the same meaning and
defaults: `--game`, `--build`, `--mod`, `--mods-dir`, `--cache`, `--saves`,
`--assets`, `--server`, `--server-name`, `--web-url`, `--local`, `--proxy`,
`--worldedit-routing`, `--launch`, `--memory`, `--copy`, `--autologin`,
`--autologin-presses`, `--autologin-title`, `--dry-run`, `--list`,
`--archived`, `--no-extra-mods`, `--world-size`, `--native-mods`,
`--no-native`, `--layout`, `--reset-gpu`. New:

| Flag | Meaning |
|---|---|
| `--plan FILE` | Apply this plan instead of selecting one |
| `--plan-out FILE` | (planner path) write the JSON plan |
| `--json` | Machine-readable output |
| `--log FILE` | Also write the log |
| `--signin` | Drive the 2103/2001 sign-in form after launch (via `bglogin`) |

How the packaged launcher gets a plan without Python:

* **Packaged**: `plans/<build>.json` is generated at release time from the
  exact roster and `pebble_native.dll` of that release; the launcher selects
  it by exe SHA-256. A changed mod set or a different `--native-mods` requires
  regenerating the plan.
* **Development**: `--plan-from-python` runs
  `python -m mods.clientside.src.launcher --dry-run --json ...` and applies
  its output, so a developer always exercises the current Python.
* If neither a matching plan nor Python is available, the launcher exits with
  "no plan for this build" instead of falling back to a partial patch.

### 4.6 Logging and exit codes

Log lines mirror the Python text (`Build ...`, `skipped ...`,
`Verified N patches from M mod(s)`, `WorldEdit routing: ...`,
`caves ...`, `Started Pebble.exe pid N (memory: ...)`,
`native: injected ...`, per-hook `native: hook ...`). Exit codes:

| Code | Meaning |
|---|---|
| 0 | success (dry run/list/plan) or the game exited 0 |
| 2 | CLI usage error (argparse exits 2 today) |
| 3 | plan invalid or missing |
| 4 | exe SHA-256 / build mismatch |
| 5 | original-byte mismatch in memory |
| 6 | memory operation failed (open/read/protect/write/flush) |
| 7 | native DLL missing, hash mismatch, or export missing |
| 8 | native injection / thunk allocation failed |
| 9 | process creation or resume failed |
| other | after a successful resume, the game's own exit code (`launcher.py:391` parity) |

### 4.7 The Rust driver (`bglogin`)

`bglogin` is a stand-alone Rust tool, not a native mod: crate
`<extra-mod-root>/bglogin/native`, binary `target/release/bglogin.exe`, source
stamp `target/release/.bglogin-source-hash`
(`bglogin.py:31-36`, `75-108`, `119-144`; `NATIVE_MODS.md:736-740`). Roots in
precedence order: `PEBBLE_EXTRA_MODS`, sibling `../znw_pb-server/mods`, the
`mods/znw/mods` submodule (`bglogin.py:41-63`).

The C# launcher locates it with the same roots and stamp check, and either
runs the existing binary or reports how to build it. It does not re-implement
the driver in C# initially: `bglogin` already is Rust, keeps the safety rules
(never foregrounds, posts only to the selected HWND, refuses ambiguous
windows - `bglogin.py:1-15`), and is the tested path used by
`verify_ingame`. A C# sign-in driver is only justified later if the Rust tool
cannot be shipped. The launcher passes `--launcher-arg` values so `bglogin`
starts the same plan-backed client, or attaches to the pid the launcher just
started (`bglogin.py:155-186`).

---

## 5. Parity testing

Goal: for the same build and plan, the C# applier leaves byte-identical
memory to the Python one.

1. **Plan golden files.** `launcher --dry-run --json` for each registered
   build with the default roster, with `--no-native`, and with
   `--native-mods all`; store the plans as test fixtures. The C# validator and
   selector must accept exactly these and reject mutated copies (bad major,
   missing patch bytes, wrong build hash, page outside image).
2. **Byte-level memory dump comparison.** A test harness launches the client
   twice with a throwaway saves root: once through the Python launcher, once
   through C#. While the process is still suspended (or at a fixed breakpoint
   before resume), dump every planned page (`ReadProcessMemory`) and compare
   SHA-256 per page and the full concatenation. The two dumps must be equal,
   including native thunks/sleds when the ASLR base and thunk page can be
   forced equal (run both with the same image base if the OS allows; otherwise
   compare the patched regions relative to their bases and compare the
   *contents* of the thunk page after normalising the absolute addresses that
   are by construction different).
3. **Pure-function vectors.** Generate `(hook_va, thunk_va) -> call/jmp bytes`
   and `(original, resume_va, sled_va, source_va) -> sled bytes` from Python
   for hundreds of cases (including the relocated `E8`/`E9` case) and assert
   the C# encoder matches. Same for the thunk-page candidate/`rel32` decision
   on synthetic address sets.
4. **Failure-path parity.** Inject one wrong original byte, an out-of-range
   thunk hint, a missing export, a null trampoline pointer, a truncated plan:
   both implementations must refuse and neither may resume the process. The
   child must be terminated in both.
5. **Existing Python contract tests** define the semantics the plan must
   preserve: `_re/test_pbmod.py` (manifest validation, guards),
   `_re/test_builds.py` (registry, per-build tables),
   `_re/test_native_mods.py` (manifest merge, selection, thunk bytes),
   `_re/test_launcher_build_switch.py` (build switch, dry-run text, env
   passed to a fake `launch_patched`), `_re/test_extra_mods.py`,
   `_re/test_bglogin_shim.py`, `_re/test_local_auth.py`.
6. **Wiring in `scripts/test.ps1`**: `dotnet run --project
   tests/PebbleLauncher.Tests` plus `python -m _re.test_pbmod`,
   `_re.test_native_mods`, `_re.test_builds` and the parity harness. The
   game-dependent parity runs skip when the exe is absent (the existing
   tests already do this, e.g. `test_launcher_build_switch.py:25-29`).

---

## 6. Rollout plan

Estimates are rough developer-days; they assume the Python side keeps working
throughout.

| # | Task | Estimate | Done when |
|---|---|---|---|
| 1 | **Plan export**: `--json` / `--plan-out`, schema module, golden files, doc of the schema | 2-3 | three plans (default, no-native, all-native) are reproducible and tested |
| 2 | **C# skeleton**: solution, Core model + validator, CLI parity, plan selector, logging, exit codes | 2-3 | `--dry-run --plan` prints the Python-equivalent summary; validator tests pass |
| 3 | **Byte-patch applier**: `CreateProcessW` suspended, PEB base, verify/protect/write/flush, retry, fail-closed cleanup | 3-5 | C# memory dump equals Python for the default roster |
| 4 | **Native installer**: remote `LoadLibraryW`, exports, thunk page, thunks, `call`/`jmp`/sleds, slots | 4-6 | C# dump equals Python with `--native-mods all` (normalised as in 5.2) |
| 5 | **Parity harness** in `scripts/test.ps1` + failure-path cases | 2 | the harness fails on any byte difference or resumed-on-error |
| 6 | **Driver integration**: locate/build/run `bglogin`, `--signin`, autologin parity, window show state | 2-3 | a throwaway client reaches a realm from C# alone |
| 7 | **Build registry + plans**: `builds.json`, install/update discovery, build switch, plan bundles per build | 2 | 1602/2001/2103 each select a matching plan or refuse clearly |
| 8 | **Services**: C# local login endpoint (+ start the game server), server status | 5-8 | `--local` starts the stack and a fresh account signs in |
| 9 | **Save-root safety + crash monitor**: isolation, account backup, `crash.txt` / dump detection, GPU reset hint | 2-3 | a shared profile is refused without an explicit flag; a crash is reported with its log |
| 10 | **Packaging**: single-file self-contained publish, `mods\launch.exe`, version stamp, code signing, AV check | 2-3 | one exe launches a modded client on a clean machine |

First five: **1 -> 2 -> 3 -> 4 -> 5** (parity harness right after the first
native write).

What stays in Python, and for how long:

* Forever: mod tables, stub builders, cave map, drift/porting tools, and the
  plan generator - they are the single source of truth.
* During the transition: `--copy`, `--list` text formatting, `bglogin`'s
  Python shim, the local emulator and auth service, `verify_ingame` and the
  marker relay.
* The C# launcher replaces only the *play-time apply path* (and later the
  interactive services). `mods\launch.cmd` keeps working as the dev entry.

### Risks

| Risk | Mitigation |
|---|---|
| Antivirus flags `CreateRemoteThread` + `LoadLibraryW` injection (`NATIVE_MODS.md:742-747`) | Keep it opt-in by hook policy, sign the binary, document the behaviour, ship the same known technique the Python launcher uses |
| DLL build artefacts are not committed (`NATIVE_MODS.md:99-103`) | The release plan records the DLL SHA-256; packaging fails if the shipped DLL does not match |
| Build switch mistakes (2103 vs 2001 vs 1602) | The plan is selected by exe SHA-256, never by path or `--build` alone; a mismatch is exit 4 |
| Dev DB / credentials leak (`LOGIN.md:36-44`) | The launcher never logs passwords or tokens; the account DB stays in the server/service; local service binds loopback only |
| Drift between a plan and the current mods | Plans are generated at packaging time from the exact roster; dev mode regenerates from Python; the plan hash is logged |
| `rel32` / thunk allocation fails under a different ASLR base | Exact Python algorithm + fail closed (exit 8), never skip a hook silently |
| `net11.0` SDK not on the target machine | Self-contained single-file publish |
| Loader not ready in the retry window | Same 100 x 10 ms retry as `memory_patch.py:456-466` |
| Shared saves root corrupts a real account | Refuse a shared profile without an explicit flag, back up `account-*.json` (`start_local.ps1:42-59`) |

### User-facing result

One executable: `mods\launch.exe` (or a desktop shortcut). Double-click starts
the default build with the default roster and native defaults, signs in,
and joins. `mods\launch.cmd --dry-run` remains the developer view, and the
Python launcher remains the reference implementation until the parity harness
is green for every registered build.
