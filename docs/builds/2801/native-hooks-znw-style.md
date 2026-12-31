# 2801 native hook table - znw style group

The 8 native hooks of the four server-owned clientside mods in the znw_pb-server checkout
(`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`):
`hub_online_list_style` (1), `hub_night_vision` (1), `hub_speed` (2) and
`superflat_plain` (4).  Target build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`.  Ported from 2301
(`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`).

Every 2801 `original` below was read from the 2801 exe at the 2801 VA and matches byte for
byte.  All 8 hooks keep their 2301 hook ids; the 2801 values come from each mod's
`native/manifest-2801.json` (`"builds": ["2801"]`), which replaces the base/2301 manifest for
build 2801.  `native_mods.check_displaced` accepts every displaced stream and
`native_mods.verify_sites` checked all 8 sites against the raw 2801 image
(`verify_sites checked 8 hooks on 2801`); every `slots` export exists in the built
`pebble_native.dll`.

## Hook table

| mod | hook id | 2301 VA | drift | 2801 VA | 2801 original bytes | entry | resume | skip | function | evidence |
|---|---|---:|---|---:|---|---|---|---:|---|---|
| hub_online_list_style | `hub_online_list_style.self_name` | 0x1400B99C9 | ambiguous (0x14000105A, 0x1400010B9, 0x1400010D5; generic `e8`) | **0x1400CB280** | `e8dbae9601` (`call 0x141A36160`) | call | 0x1400CB285 | - | `0x14008EBB0..0x1400EA1EB` (Online-list row loop); name-style `0x141A36160..0x141A36C5B` | 2801 call at `0x1400CB280` in the row loop `0x14008EBB0`; target `0x141A36160` is the 2801 twin of 2301 name-style `0x140C8CDA0`.  `0x141A36160` plain-path colours: `0x141A365A7` `lea ebp,[r14+0xffffff]` and `0x141A3661C` `or r14d,0x3f3f3f`; colour globals `0x143D0D1E8` = `tls_padding + 0x1D8`; wrapper `0x142DCD4D0` = `text_padding + 0`.  Slots: name `0x141A36160`, main `0x143D0D1E8`, shadow `0x143D0D1EC`, resume `0x1400CB285`. |
| hub_night_vision | `hub_night_vision.hall_effect` | 0x140342816 | not_found | **0x1403E6294** | `f3410f118ff8bc0100` (`movss [r15+0x1BCF8],xmm1`) | jmp | 0x1403E629D | 0x1403E629D | `0x1403D5970..0x140413049` (simulation tick) | 2801 per-tick sequence: `0x1403E6286 call 0x1403C0040`, `0x1403E628B movss [r15+0x1BCF4],xmm0` (hub_speed.stat), `0x1403E6294 movss [r15+0x1BCF8],xmm1` (hook), `0x1403E629D mov rcx,[r15+0x19B48]`.  Slots: realm `0x40D0`, client slot `0x80` (`r15`), apply `0x14026E530`, interval `400`, calls `1`.  Counter lives in the DLL; `.bss` VirtualSize 0x640 -> 0x680 (`0x143D06A20` = `bss_nv_state + 0x20`); `.data` made executable; max duration 8.0f at `0x142E78324` raised to 60.0f. |
| hub_speed | `hub_speed.chat` | 0x140078F1A | moved -> 0x14008A3BA | **0x14008A3BA** | `e8615c4200` (`call 0x1404B0020`) | jmp | 0x14008A3BF | 0x14008A808 | `0x14008A310..0x14008CA0D` (chat-submit) | 2801 dispatcher call at `0x14008A3BA` (`call 0x1404B0020`); resume `0x14008A3BF` (`test al,al`); `0x14008A3C1 jne 0x14008A808` gives the epilogue.  The 2301 chat chain moved as a block (+0x114A0: 2301 `0x140078F1A` -> 2801 `0x14008A3BA`).  Slots: creative `0xD814`, printer `0x1403C5F60`; stub `0x143D0D010` = `tls_padding`.  The 2801 stub is the 2301 stub relinked at the new `.tls` cave. |
| hub_speed | `hub_speed.stat` | 0x14034280D | not_found | **0x1403E628B** | `f3410f1187f4bc0100` (`movss [r15+0x1BCF4],xmm0`) | jmp | 0x1403E6294 | 0x1403E6294 | `0x1403D5970..0x140413049` (simulation tick) | 2801 store `movss [r15+0x1BCF4],xmm0` at `0x1403E628B`, resume `0x1403E6294` (the night-vision store).  Slots: realm `0x40D0`, feet `0x1BC50`, arena `min (1,65,98)`, `max (31,69,127)`.  The 2801 Rust constants live in `mods/hub_speed/native/mod.rs` (`CHAT_HOOK_VA_2801`, `STAT_HOOK_VA_2801`, `REALM_OFFSET_2801`, `STAT_OFFSET_2801`, `POS_OFFSET_2801`, `PRINTER_VA_2801`, `STUB_ADDRESS_2801`). |
| superflat_plain | `superflat_plain.park_setup_creative` | 0x1401D3B50 | moved -> 0x14022C290 (**wrong**) | **0x14023F940** | `415741564155` (`push r15; push r14; push r13`) | function | 0x14023F946 | - | `0x14023F940..0x140246BE2` (automation park setup) | The 2801 park setup entry `0x14023F940` is called from the Test-realm load `0x140460070` at `0x140462469` and from the dims loader `0x1401F1530` at `0x1401F1C67`; its prologue is `push r15; push r14; push r13` and it calls `0x140434600(client,1,0)` for creative/flying.  The drift candidate `0x14022C290` starts `56 57 53 48 83 ec 60` (`push rsi; push rdi; push rbx; sub rsp,0x60`) and is not the park builder.  Slot: `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` = 2801. |
| superflat_plain | `superflat_plain.wipe_test_world` | 0x1417BED3A | ambiguous (0x14000102C, 0x140001031, 0x140001039; generic) | **0x14200B55A** | `4883bc242016000000` (`cmp qword [rsp+0x1620],0`) | jmp | 0x14200B563 | 0x14200B563 | `0x14200B0E0..0x14200B8AD` (dims preview builder) | 2801 builder `0x14200B0E0`: `0x14200B555 call 0x141007860` (the 2801 twin of 2301 `0x141912e10`), then `0x14200B55A cmp qword [rsp+0x1620],0` (hook), `0x14200B563 je 0x14200B5B7` (resume/skip).  Handler calls `flat_world` 2801 `0x141A93690` on `&world` at `rsp+0x380` with the size from `world+0x1784` (2301 `0x1844`), 1..=256, then replays the `cmp` (`ACTION_CONTINUE`).  Slot: `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` = 2801. |
| superflat_plain | `superflat_plain.quiet_test_realm` | 0x1403BDA61 | moved -> 0x140462466 (**the `mov rcx,r13` before the call**) | **0x140462469** | `e8d2d4ddff` (`call 0x14023F940`) | call | 0x14046246E | - | `0x140460070..0x14046E0F7` (Test-realm load) | 2801 Test-realm load `0x140460070`: `0x140462466 mov rcx,r13`, `0x140462469 call 0x14023F940` (the park setup), hook at the call.  Handler writes `Dim.day = 0` (`0xFE9C`), `Dim.hour = 1000` (`0xFEA0`), time `1000.0` (`0x1B930`), weather phase `0` (`0x1A844`) and secondary `0x0A` (`0x1A845`), then calls the original callee (`0x14023F940`, resolved by the handler because a `call` entry gets no original slot).  Slot: `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` = 2801. |
| superflat_plain | `superflat_plain.quiet_tick` | 0x14032FCF0 | ambiguous (0x140CF5E30, 0x140CF5730, 0x140CF4090; generic prologue in .rdata) | **0x1403D5970** | `415741564155` (`push r15; push r14; push r13`) | function | 0x1403D5976 | - | `0x1403D5970..0x140413049` (fixed-step simulation tick) | 2801 simulation tick entry `0x1403D5970` (`rcx` = client; the only caller is the frame loop `0x140362250`).  Per-tick handler reads/writes the 2801 layout: `Dim.day/hour/kind` `0xFE9C/0xFEA0/0xFEC5`, time `0x1B930`, weather phase/secondary `0x1A844/0x1A845`, fly capability/toggle/flying `0x1C299/0x1C29A/0x1BD13`, server creative/spectator/operator latches `0xD816/0xD815/0xD814`; then runs the original tick through the continuation sled.  Slot: `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` = 2801. |

## 2801 client-struct offsets used by these hooks

| role | 2301 | 2801 |
|---|---:|---:|
| creative / operator byte (hub_speed chat; superflat operator) | 0xFB9C | 0xD814 |
| server spectator latch (superflat) | 0xFB9D | 0xD815 |
| server creative latch (superflat) | 0xFB9E | 0xD816 |
| realm kind / discriminant | 0xB510 | 0x40D0 |
| speed stat (`movss [r15+X], xmm0`) | 0x19F90 | 0x1BCF4 |
| companion / night-vision stat (`movss [r15+X], xmm1`) | 0x19F94 | 0x1BCF8 |
| local player's feet (x, y, z f32) | 0x19EF4 | 0x1BC50 |
| `Dim.day` / `Dim.hour` / `Dim.kind` | 0x2B2C / 0x2B30 / 0x2B55 | 0xFE9C / 0xFEA0 / 0xFEC5 |
| realm time (f64) | 0x19C50 | 0x1B930 |
| weather phase / secondary | 0x1F44 / 0x1F45 | 0x1A844 / 0x1A845 |
| may fly / fly toggle / flying | 0x1A541 / 0x1A542 / 0x19FAF | 0x1C299 / 0x1C29A / 0x1BD13 |
| world size field in the dims builder | 0x1844 | 0x1784 |

Evidence: `_re/offset_drift_2801.json` / `docs/builds/2801/offsets.md`, the 2801
instructions quoted above, and the 2801 decompiles under `_re/decompiled/zword/2801/`
(`name_style_2801.c`, `park_setup_2801.c`, `realm_load_2801__140460070.c`,
`chat_submit_2801.c`, `apply_effect_2801.c`).  The two false-match decompiles from the
previous agent (`flat_with_features_2801.c`, `quiet_tick_2801.c`) were deleted as untracked
scratch.

## Mechanism and Rust/check changes

- `hub_speed/native/mod.rs`: added the `_2801` constants beside the existing table
  (`CHAT_HOOK_VA_2801 = 0x14008A3BA`, `CHAT_ORIGINAL_2801 = e8615c4200`,
  `CHAT_RESUME_VA_2801 = 0x14008A3BF`, `CHAT_EPILOGUE_VA_2801 = 0x14008A808`,
  `STAT_HOOK_VA_2801 = 0x1403E628B`, `STAT_ORIGINAL_2801 = f3410f1187f4bc0100`,
  `STAT_RESUME_VA_2801 = 0x1403E6294`, `REALM_OFFSET_2801 = 0x40D0`,
  `STAT_OFFSET_2801 = 0x1BCF4`, `POS_OFFSET_2801 = 0x1BC50`,
  `CREATIVE_OFFSET_2801 = 0xD814`, `PRINTER_VA_2801 = 0x1403C5F60`,
  `STUB_ADDRESS_2801 = 0x143D0D010`).  The runtime uses the existing manifest slots
  (`PEBBLE_HUB_SPEED_CREATIVE`, `PEBBLE_HUB_SPEED_REALM`, `PEBBLE_HUB_SPEED_POS`,
  `PEBBLE_HUB_SPEED_PRINTER`); added `the_2801_constants_are_self_consistent` and
  `stat_seam_serves_the_2801_offsets` tests.
- `superflat_plain/native/mod.rs`: already had the previous agent's 2801 constants,
  `ClientLayout`, `CLIENT_LAYOUT_2801` and the `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` export
  (0 = 2301, 2801 = 2801); the manifest writes 2801 for all four hooks.
- `superflat_plain/native/manifest-2801.json`: reworded the wipe description to the 2801
  site (it still named the 2301 call `0x141912e10`); now names the 2801 twin
  `0x141007860`, hook `0x14200B55A`, resume `0x14200B563`, and the companion hooks
  `0x14023F940`, `0x140462469` / `0x14046246E`, `0x1403D5970`.
- `native_check.py` (all four mods): added `@2801` hook entries modelled on the 2301 ones:
  - `hub_online_list_style`: all 7 cases (`@2801`), call `0x1400CB280`, name-style
    `0x141A36160`, globals `0x143D0D1E8`.
  - `hub_night_vision`: `"2801": (400, 1)` in `INTERVAL_CALLS`, `"2801": 0x40D0` in
    `REALM_OFFSET`, `"2801": 0x1BCF8` in `STAT_OFFSET`, 7 cases.
  - `hub_speed`: `EPILOGUES["2801"] = 0x14008A808`, `POS` per build (`0x19EF4` for
    1602/2001/2103/2301, `0x1BC50` for 2801), 9 chat cases and 8 stat cases (including
    the arena case).
  - `superflat_plain`: per-build `LAYOUTS` dicts (`2301` and `2801`, client buffer
    `0x1A549` / `0x1C2A0`), `ctypes.c_uint64.in_dll(lib,
    "PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD").value` written per case (0 / 2801), and all
    four hooks exercised for both builds (3 park, 6 wipe, 4 quiet-realm, 17 quiet-tick
    cases each).
  - The three znw entry-module import helpers now insert `reversed(extra_mod_roots())`
    so the highest-precedence root (the znw_pb-server checkout) wins over the
    `mods/znw` submodule copy instead of being shadowed by it.

## Verification

- Rust crate with `PEBBLE_EXTRA_MODS='C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'`:
  `cargo test --release` in `mods/native/pebble_native` ->
  `test result: ok. 426 passed; 0 failed; 0 ignored` (lib tests),
  `test result: ok. 2 passed; 0 failed; 0 ignored` (contract tests),
  `0 passed; 0 failed; 1 ignored` (doc-tests).  Exit code 0.
- znw mod tests (`PYTHONPATH` = pebble-re root):
  `hub_online_list_style` 3 tests OK; `hub_night_vision` 6 tests OK (3 skipped);
  `hub_speed` 13 tests OK; `superflat_plain` 5 tests OK (1 skipped) - 27 tests run,
  4 skipped, 0 failures.
- `python -m _re.native_check --dll mods/native/pebble_native/target/release/pebble_native.dll`
  for the 8 base hook ids and their `@2801` twins: **172 cases, 1226 PASS, 0 FAIL**
  (`result: PASS`, exit 0):
  - `hub_online_list_style.self_name` 20 cases (2301/1602/2103) and `@2801` 7 cases;
  - `hub_night_vision.hall_effect` 22 cases and `@2801` 7 cases;
  - `hub_speed.chat` 24 cases and `@2801` 9 cases;
  - `hub_speed.stat` 15 cases and `@2801` 8 cases;
  - `superflat_plain.park_setup_creative` 3 cases and `@2801` 3 cases;
  - `superflat_plain.wipe_test_world` 6 cases and `@2801` 6 cases;
  - `superflat_plain.quiet_test_realm` 4 cases and `@2801` 4 cases;
  - `superflat_plain.quiet_tick` 17 cases and `@2801` 17 cases.
- Direct 2801 site check: `native_mods.check_displaced` passed all 8 originals;
  `native_mods.verify_sites` printed `verify_sites checked 8 hooks on 2801`; every slot
  export listed in the four `manifest-2801.json` files exists in the built DLL, and
  `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` is exported.
- Launcher dry run (pebble-re root, `PEBBLE_EXTRA_MODS` as above,
  `--game C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
  --native-mods all`): all four mods' 2801 byte patches apply, then the run stops in
  `native_mods.verify_sites` on other groups' hooks only -
  `chat_notice.dispatch` at `0x140341aa1` and `hub_potlings.immune` at `0x140ce211f`
  (both still carrying 2301 bytes).  None of the 8 hooks here is reported.

## Unverified / unresolved

- No game was launched (per the rules); live behaviour on 2801 is not exercised.
- The full launcher dry-run summary line is blocked by the `chat_notice` and `hub_potlings`
  groups, not by this group.
- `docs/builds/2801/drift.md` has three wrong candidates that this report does not use:
  `hub_night_vision.max-effect-duration` -> `0x142E782C8` (0.6f, not the 8.0f ceiling;
  real `0x142E78324`), `superflat_plain.park_setup_creative` -> `0x14022C290` (not the park
  builder; real `0x14023F940`), and `superflat_plain.quiet_test_realm` -> `0x140462466`
  (`mov rcx,r13`, not the call; real `0x140462469`).

## Changed files (znw_pb-server)

- `mods/hub_speed/native/mod.rs`: 2801 constants, module-doc 2801 section, 2 new tests.
- `mods/hub_online_list_style/hub_online_list_style_1602.py`: fixed 2801 wrapper
  displacements and added 2801 `MAIN_COLOR_ORIGINAL` / `SHADOW_COLOR_ORIGINAL`, with
  `patch_image()` / `mods()` reading them through the build table.
- `mods/hub_speed/native/native_check.py`: 2801 epilogue, per-build `POS`, `@2801` chat and
  stat entries, root-precedence fix.
- `mods/hub_online_list_style/native/native_check.py`: `@2801` entry (7 cases),
  root-precedence fix.
- `mods/hub_night_vision/native/native_check.py`: 2801 interval/realm/stat offsets,
  `@2801` entry (7 cases), root-precedence fix.
- `mods/superflat_plain/native/native_check.py`: per-build layouts, `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD`
  writes, `@2801` entries for all four hooks.
- `mods/superflat_plain/native/manifest-2801.json`: wipe description now names the 2801
  site (`0x141007860`, `0x14200B55A`, resume `0x14200B563`) and companion hooks.

## Changed files (pebble-re)

- `docs/builds/2801/native-hooks-znw-style.md` (this file).
- `docs/builds/2801/pins-znw-style.md` (byte-patch table).
- Deleted untracked scratch decompiles `_re/decompiled/zword/2801/flat_with_features_2801.c`
  and `_re/decompiled/zword/2801/quiet_tick_2801.c` (false matches).
