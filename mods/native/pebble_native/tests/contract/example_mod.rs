//! A minimal native mod written against pebble_native's public API only.
//!
//! It is the executable form of the native mod contract: a znw-owned mod at
//! `<znw_pb-server>/mods/<name>/native/mod.rs` is compiled into
//! `pebble_native.dll` with `#[path = "..."] pub mod <name>;` and may use
//! exactly what this file uses - and nothing from `crate::` internals.
//!
//! Allowed: `Context`, `JmpContext`, `Entry`, `Hook`, `ACTION_RETURN`,
//! `ACTION_CALL_ORIGINAL`, `ACTION_CONTINUE`, `ACTION_SKIP`,
//! `pebble_trampoline!`, `pebble_jmp_trampoline!`, and the documented `game`
//! helpers. Everything else is private to the crate.

use core::sync::atomic::AtomicU64;

use pebble_native::{
    pebble_jmp_trampoline, pebble_trampoline, Context, Entry, Hook, JmpContext,
    ACTION_CALL_ORIGINAL, ACTION_CONTINUE, ACTION_RETURN,
};

/// Original-function slot the call trampoline tail-jumps to.
#[no_mangle]
pub static PEBBLE_ORIGINAL_CONTRACT_EXAMPLE: AtomicU64 = AtomicU64::new(0);
/// Continuation sled slot of the mid-function trampoline.
#[no_mangle]
pub static PEBBLE_SLED_CONTRACT_MID: AtomicU64 = AtomicU64::new(0);
/// Skip target slot of the mid-function trampoline.
#[no_mangle]
pub static PEBBLE_SKIP_CONTRACT_MID: AtomicU64 = AtomicU64::new(0);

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

/// Mid-function handler: the full register state, continue by default.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_contract_mid(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if !ctx.is_null() {
        // A mid-function handler may rewrite the volatile registers the
        // displaced instructions will see.
        (*ctx).rax = 0;
    }
    ACTION_CONTINUE
}

extern "C" {
    fn pebble_tramp_contract_example();
    fn pebble_tramp_contract_mid();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_CONTRACT_EXAMPLE: unsafe extern "C" fn() =
    pebble_tramp_contract_example;
/// Export read by the launcher: holds the mid-function trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_CONTRACT_MID: unsafe extern "C" fn() = pebble_tramp_contract_mid;

pebble_trampoline!(
    pebble_tramp_contract_example,
    pebble_handler_contract_example,
    PEBBLE_ORIGINAL_CONTRACT_EXAMPLE
);

pebble_jmp_trampoline!(
    pebble_tramp_contract_mid,
    pebble_handler_contract_mid,
    PEBBLE_SLED_CONTRACT_MID,
    PEBBLE_SKIP_CONTRACT_MID
);

pub fn registry() -> Vec<Hook> {
    vec![
        Hook {
            id: "contract.example",
            mod_name: "contract",
            hook_va: 0x140001000,
            original: &[0xE8, 0x00, 0x00, 0x00, 0x00],
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_CONTRACT_EXAMPLE",
            exclude_patches: &[("contract", "stub")],
        },
        Hook {
            id: "contract.mid",
            mod_name: "contract",
            hook_va: 0x140002000,
            original: &[0x48, 0x8B, 0x45, 0x10, 0x48, 0x89, 0x45, 0x18],
            entry: Entry::Jmp { resume: 0x140002008, skip: 0x140003000 },
            trampoline_export: "PEBBLE_TRAMP_CONTRACT_MID",
            exclude_patches: &[],
        },
    ]
}
