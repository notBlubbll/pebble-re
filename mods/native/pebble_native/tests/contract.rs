//! Compile test for the **native mod contract**.
//!
//! `contract/example_mod.rs` is a tiny native mod that lives OUTSIDE the
//! `pebble_native` library crate (an integration test is its own crate) and is
//! written against only the public API documented in
//! `docs/tooling/NATIVE_MODS.md`. If this stops compiling, the contract broke:
//! znw-owned mods compile into the DLL from their own directories and would
//! break with it.
//!
//! It is not part of the DLL: the real registry only includes modules
//! discovered by `build.rs`.

#[path = "contract/example_mod.rs"]
mod example_mod;

#[test]
fn example_mod_registers_one_hook_through_the_public_api() {
    let hooks = example_mod::registry();
    assert_eq!(hooks.len(), 1);
    assert_eq!(hooks[0].id, "contract.example");
    assert_eq!(hooks[0].hook_va, 0x140001000);
    assert_eq!(hooks[0].entry, pebble_native::Entry::Call);
    assert_eq!(hooks[0].original, &[0xE8, 0x00, 0x00, 0x00, 0x00]);
    assert_eq!(hooks[0].exclude_patches, &[("contract", "stub")]);
}
