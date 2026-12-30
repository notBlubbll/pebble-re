# entry_landing.facing - implementation report (2026-12-30)

All edits under `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\entry_landing\`.
No cargo, launcher, test or game process was run. No new files were created.
Nothing was committed.

## Preconditions
All "already present" items in `native\mod.rs` were verified before editing (imports,
`FACING_HOOK_ID`, `FACING_VA`/`FACING_ORIGINAL`/`FACING_RESUME`/`YAW_OFFSET`/`GAME_FACING`/
`LANDING_FACING`, `PEBBLE_ENTRY_LANDING_YAW`/`PEBBLE_ENTRY_LANDING_FACING`, `LANDED`,
`place_and_note`). None was missing or invented.

## Steps

### STEP 1 - `native\mod.rs`
- Line 295 (`pebble_handler_entry_landing_place`): replaced
  `place_with(realm, slot_x, slot_z, (*ctx).rdi as *const u8, (*ctx).rsp as *mut u8);`
  with
  `place_and_note(realm, slot_x, slot_z, (*ctx).rdi as *const u8, (*ctx).rsp as *mut u8);`
- Line count after edit: 512 (not empty).

### STEP 2 - `native\mod.rs`
- Lines 436-442 (`pebble_test_entry_landing_place`): replaced `place_with(` with
  `place_and_note(`; remaining argument lines and `) as u32` unchanged.
- Line count after edit: 512 (not empty).

### STEP 3 - `native\mod.rs`
- Inserted the complete specified block (doc comments, `facing_with`, `facing_hook`,
  `PEBBLE_SLED_ENTRY_LANDING_FACING`, `PEBBLE_SKIP_ENTRY_LANDING_FACING`,
  `pebble_handler_entry_landing_facing`, `extern "C" { fn pebble_tramp_entry_landing_facing(); }`,
  `PEBBLE_TRAMP_ENTRY_LANDING_FACING`, and the `pebble_jmp_trampoline!` for
  `pebble_tramp_entry_landing_facing`) at lines 315-378, immediately after the
  place trampoline macro and before `/// The hooks of this mod.`
- Line count after edit: 577 (not empty).

### STEP 4 - `native\mod.rs`
- Lines 381-408: `registry()` now returns two `Hook`s: `HOOK_ID` at `PLACE_VA`
  and `FACING_HOOK_ID` at `FACING_VA` (entry `Entry::Jmp` resume = skip =
  `FACING_RESUME`, `trampoline_export: "PEBBLE_TRAMP_ENTRY_LANDING_FACING"`,
  `exclude_patches: &[]`). Existing registry call sites in the rest of the file
  were untouched.
- Line count after edit: 591 (not empty).

### STEP 5 - `native\mod.rs`
- Inserted `pebble_test_entry_landing_facing` (doc comment + `#[no_mangle]` +
  body) at lines 445-464, immediately before the `#[no_mangle]` line 466 that
  precedes `pebble_test_entry_landing_pending` (line 467).
- Line count after edit: 612 (not empty).

### STEP 6 - `native\mod.rs` tests
- `documented_addresses` (lines 584-604): `registry().len()` is now 2; appended the
  specified FACING asserts at lines 595-603; `let hook = &registry()[0];` unchanged.
- `the_manifests_carry_the_hook_and_the_slots` (lines 639-656): inserted the six
  facing manifest asserts at lines 648-653 right after the
  `PEBBLE_ENTRY_LANDING_REALM` assert.
- New test `a_latched_landing_faces_the_hub_way_and_nothing_else_does` at lines
  606-634, immediately before the manifest test's doc comment (line 636).
- Final line count of `native\mod.rs`: 657 (not empty).

### STEP 7 - manifests
- `native\manifest.json` and `native\manifest-2301.json`: first object's closing brace
  changed to `  },` and the specified second object (`entry_landing.facing`) appended.
- Both files: 43 lines each. JSON parse check lists
  `['entry_landing.place', 'entry_landing.facing']` for both. `fc /b`: no differences
  encountered (byte-identical).

### STEP 8 - `native\native_check.py`
- (a) Lines 33-34: `YAW, FACING, GAME_FACING = ...` and `SKIP, CONTINUE = ...` after
  `BUDGET = 6`.
- (b) `_model` lines 63-84: `facings, yaws = [], []` added; lines 81-83 compute
  `placed_now = outcomes[-1] == PLACED`, append SKIP/FACING or CONTINUE/GAME_FACING;
  return dict extended with `"facing"` and `"yaw"`. `_stock` lines 91-98 extended with
  `"facing": (CONTINUE,) * 4, "yaw": (GAME_FACING,) * 4`.
- (c) `_seam` lines 115-118: `facing = lib.pebble_test_entry_landing_facing` with
  argtypes `[c_void_p] + [c_uint64]*2` and restype `c_uint32`; returns 5-tuple.
  All three unpackings updated (lines 132, 165, 195).
- (d) Runners:
  - `native` (lines 142-154): `facings, yaws = [], []`; facing call/pack/unpack block added
    after `pendings.append(bool(pending()))`; return dict has `"facing"`/`"yaw"`.
  - `native_no_realm_offset` (lines 175-186): `facings, yaws = [], []`; facing block added
    after `slots.append(_slot(stack))`; return dict has `"facing"`/`"yaw"`.
  - `native_null_context` (lines 200-206): converted the list comprehension into a
    `for _kind in kinds:` loop; calls `facing(None, YAW, FACING)` and appends `GAME_FACING`
    to `yaws`; return dict has `"facing"`/`"yaw"`.
- (e) Lines 218, 227, 233: all three `"compare"` lists are now
  `["outcomes", "slots", "pending", "facing", "yaw"]`.
- (f) Module docstring line 17: appended
  `A placement that lands on the latch also turns the player to +pi/2 in place of the game's pi (the facing hook).`
- Python syntax check (`ast.parse`, `python -B`, no files written): syntax ok, 234 lines.

### STEP 9 - docs
- `native\README.md` lines 123-130: appended `## Facing (2026-12-30)` section with the
  required facts. Final: 130 lines.
- `README.md` lines 29-37: appended the same `## Facing (2026-12-30)` section.
  Final: 37 lines.

## Final checks
- `native\mod.rs` line count: 657 (> 472).
- `pub fn facing_with`: 1 (line 319).
- `pub unsafe fn facing_hook`: 1 (line 332).
- `fn a_latched_landing_faces_the_hub_way_and_nothing_else_does`: 1 (line 609).
- `place_with(realm, slot_x, slot_z, (*ctx)`: 0 occurrences.
- `place_and_note(realm, slot_x`: 1 occurrence (line 295, the handler).
- `pebble_handler_entry_landing_facing`: 2 lines - line 352 (fn definition) and line 375
  (argument to `pebble_jmp_trampoline!`).
- `pebble_tramp_entry_landing_facing`: 3 lines - line 366 (`extern "C"` decl), line 371
  (static initializer), line 374 (`pebble_jmp_trampoline!` argument).
- `PEBBLE_TRAMP_ENTRY_LANDING_FACING`: 3 lines - line 371 (static name), line 404
  (`registry()` `trampoline_export` string), line 603 (test assert).

## Deviations / notes
- The final-check instruction "confirm each of `pebble_handler_entry_landing_facing`,
  `pebble_tramp_entry_landing_facing`, `PEBBLE_TRAMP_ENTRY_LANDING_FACING` appears
  exactly once" cannot hold by construction: the required code itself names each symbol
  in its definition/declaration plus its trampoline-macro invocation (and registry string /
  test assert). They appear on 2, 3 and 3 lines respectively, with no duplicate definitions
  or duplicated code blocks (verified by line listing).
- In `native_null_context` there is no `client` buffer, so per the instructions the
  facing block there is `facing(None, YAW, FACING)` plus `yaws.append(GAME_FACING)`; the
  other two runners use the exact pack/unpack block given.
- Not run (by hard rule): cargo build/test, native_check, launcher, game. Compile/runtime
  correctness is unverified.
