//! A minimal native mod written against pebble_native's public API only.
//!
//! It is the executable form of the native mod contract: a znw-owned mod at
//! `<znw_pb-server>/mods/<name>/native/mod.rs` is compiled into
//! `pebble_native.dll` with `#[path = "..."] pub mod <name>;` and may use
//! exactly what this file uses - and nothing from `crate::` internals.
//!
//! Allowed: `Context`, `Entry`, `Hook`, `ACTION_RETURN`, `ACTION_CALL_ORIGINAL`,
//! `pebble_trampoline!`, and the documented `game` helpers. Everything else is
//! private to the crate.

use core::sync::atomic::AtomicU64;

use pebble_native::{
    pebble_trampoline, Context, Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN,
};

/// Original-function slot the trampoline tail-jumps to.
#[no_mangle]
pub static PEBBLE_ORIGINAL_CONTRACT_EXAMPLE: AtomicU64 = AtomicU64::new(0);

/// Trampoline handler: called with the saved registers of the hook site.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_contract_example(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    // Answer the call with 0 instead of running the original.
    (*ctx).rax = 0;
    ACTION_RETURN
}

extern "C" {
    fn pebble_tramp_contract_example();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_CONTRACT_EXAMPLE: unsafe extern "C" fn() =
    pebble_tramp_contract_example;

pebble_trampoline!(
    pebble_tramp_contract_example,
    pebble_handler_contract_example,
    PEBBLE_ORIGINAL_CONTRACT_EXAMPLE
);

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: "contract.example",
        mod_name: "contract",
        hook_va: 0x140001000,
        original: &[0xE8, 0x00, 0x00, 0x00, 0x00],
        entry: Entry::Call,
        trampoline_export: "PEBBLE_TRAMP_CONTRACT_EXAMPLE",
        exclude_patches: &[("contract", "stub")],
    }]
}
