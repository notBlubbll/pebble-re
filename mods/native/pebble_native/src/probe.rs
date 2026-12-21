//! Test seam for the mid-function (`Entry::Jmp`) trampoline shape.
//!
//! This module registers **no hook**: `registry()` is empty, so the launcher
//! can never install it in a game.  It only exports one trampoline built by
//! [`crate::pebble_jmp_trampoline!`] plus its two target slots, so the offline
//! checks (`_re/test_native_mods.py`, `_re/native_check.py`) can emulate the
//! *real* compiled trampoline bytes in unicorn for both entry parities
//! (`rsp % 16 == 0` and `== 8`) and assert register/flag fidelity at the
//! continuation sled and at the skip target.
//!
//! The handler itself is deliberately trivial (it continues); the emulation
//! replaces the `call` target with its own stub to stress alignment and
//! register clobbering.

use core::sync::atomic::AtomicU64;

use crate::{JmpContext, ACTION_CONTINUE};

/// Continuation sled address (displaced instructions + `jmp resume`), written
/// by whoever emulates or installs the trampoline.
#[no_mangle]
pub static PEBBLE_SLED_JMP_PROBE: AtomicU64 = AtomicU64::new(0);
/// Skip target, written the same way.
#[no_mangle]
pub static PEBBLE_SKIP_JMP_PROBE: AtomicU64 = AtomicU64::new(0);

/// Trivial handler: every invocation continues the original code.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_jmp_probe(
    _ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    ACTION_CONTINUE
}

extern "C" {
    fn pebble_tramp_jmp_probe();
}

/// Export read by the checks: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_JMP_PROBE: unsafe extern "C" fn() = pebble_tramp_jmp_probe;

crate::pebble_jmp_trampoline!(
    pebble_tramp_jmp_probe,
    pebble_handler_jmp_probe,
    PEBBLE_SLED_JMP_PROBE,
    PEBBLE_SKIP_JMP_PROBE
);
