# Native crate build + checks, rerun after fix (2026-12-30)

## Edit

File: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\entry_landing\native\mod.rs`
(replaced all 3 occurrences of `u32::from_le_bytes(client[YAW_AT..YAW_AT + 4])` with
`u32::from_le_bytes(client[YAW_AT..YAW_AT + 4].try_into().unwrap())`; no other file touched, nothing committed).

## Verification of the edit

```
new occurrences: 3
657
old exact occurrences: 0
```

(657 lines; new text 3 times; old exact pattern 0 times.) The edit tool reported: `Edited C:/Users/User/Desktop/EXPERIMENTS/PEBBLE/znw_pb-server/mods/entry_landing/native/mod.rs (3 replacements)`.

## Rerun of STEP 1 - cargo test --release (mods/native/pebble_native)

```
exit 0
   warning: pebble_native@0.1.0: native mod entry_landing already found in a higher-priority root; skipping C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\znw\mods\entry_landing
     --> C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\entry_landing\native\mod.rs:82:11
     --> C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\entry_landing\native\mod.rs:84:11
     --> C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\entry_landing\native\mod.rs:86:11
   running 397 tests
   test extra_native_mods::chat_notice::tests::an_entry_landing_without_the_realm_slot_is_asked_from_no_realm ... ok
   test extra_native_mods::chat_notice::tests::snap_marker_with_the_entry_bit_is_an_entry_landing ... ok
   test extra_native_mods::entry_landing::tests::a_latched_landing_faces_the_hub_way_and_nothing_else_does ... ok
   test extra_native_mods::entry_landing::tests::a_new_request_replaces_the_one_waiting ... ok
   test extra_native_mods::entry_landing::tests::a_null_client_or_stack_is_the_game_s_own_placement ... ok
   test extra_native_mods::entry_landing::tests::documented_addresses ... ok
   test extra_native_mods::entry_landing::tests::the_first_placement_in_the_target_kind_lands_on_the_latch_once ... ok
   test extra_native_mods::entry_landing::tests::the_slot_takes_the_latched_place_and_nothing_else ... ok
   test extra_native_mods::entry_landing::tests::a_placement_in_the_kind_the_latch_was_asked_in_never_serves_it ... ok
   test extra_native_mods::entry_landing::tests::a_sign_in_asks_from_no_realm ... ok
   test extra_native_mods::entry_landing::tests::the_latch_expires_after_the_budget_of_other_placements ... ok
   test extra_native_mods::entry_landing::tests::the_manifests_carry_the_hook_and_the_slots ... ok
   test extra_native_mods::entry_landing::tests::without_a_latch_every_placement_is_the_game_s_own ... ok
   test result: ok. 397 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.91s
   running 2 tests
   test result: ok. 2 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s
   test result: ok. 0 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.00s
DLL present: True
```

No errors, no FAILED/panicked lines.

## Build result

PASS - exit 0, `test result: ok. 397 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 1.91s`.