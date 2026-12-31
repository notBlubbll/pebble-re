# 2801 port - znw style group (hub_online_list_style, hub_night_vision, hub_speed, superflat_plain)

## Reports written (pebble-re)

- `docs/builds/2801/pins-znw-style.md` - 17-row byte-patch table (2301 VA, drift, 2801 VA,
  2801 original bytes, function, evidence), long wrapper/stub patch hex, verification.
- `docs/builds/2801/native-hooks-znw-style.md` - 8-hook table (2301/2801 VA, drift, 2801
  original, entry/resume/skip, function, evidence), 2801 client-struct offsets, mechanism,
  verification, changed files.

## Code changes

### znw_pb-server (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server`)

- `mods/hub_speed/native/mod.rs` - added the `_2801` constants (chat hook `0x14008A3BA` /
  original `e8615c4200` / resume `0x14008A3BF` / epilogue `0x14008A808`, stat hook
  `0x1403E628B` / original `f3410f1187f4bc0100` / resume `0x1403E6294`, realm `0x40D0`,
  stat `0x1BCF4`, pos `0x1BC50`, creative `0xD814`, printer `0x1403C5F60`, stub
  `0x143D0D010`), a 2801 module-doc section and two tests
  (`the_2801_constants_are_self_consistent`, `stat_seam_serves_the_2801_offsets`).
- `mods/hub_online_list_style/hub_online_list_style_1602.py` - fixed the 2801 wrapper's four
  RIP-relative store displacements (they targeted `GLOBALS+4`/`+8`; now `GLOBALS`/`+4`
  exactly), added 2801 `MAIN_COLOR_ORIGINAL` (`418daeffffff00`) /
  `SHADOW_COLOR_ORIGINAL` (`4181ce3f3f3f00`), and made `patch_image()` / `mods()` read
  per-build originals/patch through `table`.
- `mods/hub_online_list_style/native/native_check.py` - added `...@2801` entry with all 7
  cases; root-precedence fix in the entry-module import helper.
- `mods/hub_night_vision/native/native_check.py` - added `"2801": (400, 1)` to
  `INTERVAL_CALLS`, `"2801": 0x40D0` to `REALM_OFFSET`, `"2801": 0x1BCF8` to `STAT_OFFSET`,
  and `...@2801` entry with 7 cases; root-precedence fix.
- `mods/hub_speed/native/native_check.py` - `EPILOGUES["2801"] = 0x14008A808`, per-build
  `POS` (`0x19EF4` for 1602/2001/2103/2301, `0x1BC50` for 2801), `...@2801` chat (9 cases)
  and stat (8 cases, including the arena case) entries; root-precedence fix.
- `mods/superflat_plain/native/native_check.py` - per-build `LAYOUTS` for 2301/2801 (client
  buffers `0x1A549` / `0x1C2A0`), writes `PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD` through
  `ctypes.c_uint64.in_dll` per native call (0 / 2801), and `@2801` entries for all four hooks
  (park 3, wipe 6, quiet-realm 4, quiet-tick 17 cases each).
- `mods/superflat_plain/native/manifest-2801.json` - reworded the wipe description to the
  2801 site: camp builder call `0x141007860` (2801 twin of 2301 `0x141912e10`), hook
  `0x14200B55A`, resume `0x14200B563`; companion hooks `0x14023F940`, `0x140462469` /
  `0x14046246E`, `0x1403D5970`.

(Already on disk from the previous agent and verified: the four Python 2801 tables/`BUILD_IDS`,
the four `native/manifest-2801.json` files, and `superflat_plain/native/mod.rs`'s 2801
layout/`PEBBLE_SUPERFLAT_PLAIN_CLIENT_BUILD`.)

### pebble-re (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`)

- `docs/builds/2801/pins-znw-style.md` (new)
- `docs/builds/2801/native-hooks-znw-style.md` (new)
- Deleted untracked scratch decompiles `_re/decompiled/zword/2801/flat_with_features_2801.c`
  and `_re/decompiled/zword/2801/quiet_tick_2801.c` (false matches).

## Verification totals

- `cargo test --release` in `mods/native/pebble_native` with
  `PEBBLE_EXTRA_MODS='C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'`:
  **426 passed, 0 failed** (lib tests), **2 passed, 0 failed** (contract tests),
  **0 passed, 1 ignored** (doc-tests), exit 0.
- znw mod tests (PYTHONPATH = pebble-re root): hub_online_list_style 3 OK,
  hub_night_vision 6 OK (3 skipped), hub_speed 13 OK, superflat_plain 5 OK (1 skipped) -
  **27 run, 4 skipped, 0 failures**.
- `python -m _re.native_check` for the 8 hooks and their `@2801` twins:
  **172 cases, 1226 PASS, 0 FAIL** (`result: PASS`, exit 0).  @2801 cases: 61; base cases: 111.
- `native_mods.verify_sites`: `verify_sites checked 8 hooks on 2801`; `check_displaced` passed
  all 8 originals; all manifest slot exports exist in the built DLL.
- Launcher dry run (2801 exe, `--native-mods all`): all 2801 byte patches apply, then fails in
  `verify_sites` only on other groups' hooks - `chat_notice.dispatch` at `0x140341aa1` and
  `hub_potlings.immune` at `0x140ce211f` (both still 2301 bytes).

## Unresolved / notes

- Full launcher dry-run summary line is blocked by the other groups' `chat_notice` and
  `hub_potlings` 2801 manifests; no hook of this group is reported.
- No game was launched (per the brief).
- Drift corrections recorded in both reports: max-effect-duration candidate `0x142E782C8` is
  0.6f (real `0x142E78324` = 8.0f); park_setup candidate `0x14022C290` is not the park
  builder (real `0x14023F940`); quiet_test_realm candidate `0x140462466` is `mov rcx,r13`
  (real call `0x140462469`).
