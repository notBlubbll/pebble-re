//! chat-notice: Hall snowman damage immunity, ported 1:1 from the assembly stub
//! `chat_notice_1207.IMMUNE_STUB` (`mods/clientside/src/chat_notice_1207.py`).
//!
//! Assembly stub (35 bytes, jmp-entered):
//!
//! ```text
//! 83be7085000001    cmp dword [rsi+0x8570], 1   ; Hall?
//! 7510              jne call_original
//! 80b9e202000000    cmp byte [rcx+0x2E2], 0     ; actor kind 0 (snowman)?
//! 7507              jne call_original
//! 31c0              xor eax, eax               ; return al=0
//! e96acecefd        jmp 0x14031B453            ; resume
//! call_original:
//! e862dd54fe        call 0x140b7c350
//! e960cecefd        jmp 0x14031B453
//! ```
//!
//! The native version replaces the same 5-byte `call 0x140b7c350` at
//! `0x14031B44E` with a `call` into the trampoline, so the trampoline (not the
//! handler) performs the original call: it restores every volatile register
//! first and jumps to the original with the resume address still on the stack.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::context::Context;
use crate::game;
use crate::{Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

pub const MOD_NAME: &str = "chat-notice";
pub const HOOK_ID: &str = "chat_notice.immune";

/// `call 0x140b7c350` (the actor-hit call).
pub const HOOK_VA: usize = 0x14031B44E;
pub const ORIGINAL: &[u8] = &[0xE8, 0xFD, 0x0E, 0x86, 0x00];
/// The instruction after the hook site; the original returns here.
pub const RESUME_VA: usize = 0x14031B453;
/// Actor-hit function (image-base RVA).
pub const ACTOR_HIT_RVA: usize = 0x00B7C350;

/// Client realm discriminant; 1 means Hall (`cmp dword [rsi+0x8570], 1`).
pub const REALM_OFFSET: usize = 0x8570;
/// Actor kind byte; 0 is the snowman (`cmp byte [rcx+0x2E2], 0`).
pub const ACTOR_KIND_OFFSET: usize = 0x2E2;

/// Original actor-hit address, resolved on first use from the module base.
#[no_mangle]
pub static PEBBLE_ORIGINAL_CHAT_NOTICE_IMMUNE: AtomicU64 = AtomicU64::new(0);

/// The stub's decision, re-expressed in Rust.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Skip the original call and return this value in al.
    Return(u8),
    /// Call the original with the untouched arguments.
    CallOriginal,
}

/// Read the realm discriminant the same width the stub uses (`dword`) and the
/// actor kind byte. Null pointers are never dereferenced: they take the
/// original path, like any other non-immune actor.
///
/// # Safety
/// `actor` and `client` must be null or point to mapped game memory.
pub unsafe fn decide(actor: *const u8, client: *const u8) -> Decision {
    if actor.is_null() || client.is_null() {
        return Decision::CallOriginal;
    }
    let realm = core::ptr::read_unaligned(client.add(REALM_OFFSET).cast::<u32>());
    let kind = core::ptr::read_unaligned(actor.add(ACTOR_KIND_OFFSET));
    if realm == 1 && kind == 0 {
        Decision::Return(0)
    } else {
        Decision::CallOriginal
    }
}

/// Resolve (once) and return the live actor-hit address, or 0.
fn original_actor_hit() -> usize {
    let slot = PEBBLE_ORIGINAL_CHAT_NOTICE_IMMUNE.load(Ordering::Relaxed) as usize;
    if slot != 0 {
        return slot;
    }
    let base = game::module_base();
    if base == 0 {
        return 0;
    }
    let resolved = base + ACTOR_HIT_RVA;
    PEBBLE_ORIGINAL_CHAT_NOTICE_IMMUNE.store(resolved as u64, Ordering::Relaxed);
    resolved
}

/// Trampoline handler: `ctx` holds the saved hook-site registers, `client` is
/// rsi (callee-saved, so still live).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_chat_notice_immune(
    ctx: *mut Context,
    client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    let actor = (*ctx).rcx as *const u8;
    match decide(actor, client) {
        Decision::Return(value) => {
            (*ctx).rax = value as u64;
            ACTION_RETURN
        }
        Decision::CallOriginal => {
            if original_actor_hit() == 0 {
                // Module base unavailable: fail closed instead of jumping to 0.
                (*ctx).rax = 0;
                ACTION_RETURN
            } else {
                ACTION_CALL_ORIGINAL
            }
        }
    }
}

extern "C" {
    fn pebble_tramp_chat_notice_immune();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_CHAT_NOTICE_IMMUNE: unsafe extern "C" fn() =
    pebble_tramp_chat_notice_immune;

crate::pebble_trampoline!(
    pebble_tramp_chat_notice_immune,
    pebble_handler_chat_notice_immune,
    PEBBLE_ORIGINAL_CHAT_NOTICE_IMMUNE
);

/// Test seam for the differential harness (`_re/native_check.py`): same
/// decision, but the "original" is a caller-supplied function pointer, so the
/// harness can route it to the same Python fake the unicorn test uses.
///
/// # Safety
/// `actor`/`client` as for [`decide`]; `original` must be a valid function
/// pointer when the decision is `CallOriginal`.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_chat_notice_immune(
    actor: *mut u8,
    client: *mut u8,
    original: Option<unsafe extern "C" fn(*mut u8, *mut u8) -> u8>,
) -> u8 {
    match decide(actor, client) {
        Decision::Return(value) => value,
        Decision::CallOriginal => match original {
            Some(f) => f(actor, client),
            None => 0,
        },
    }
}

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Call,
        trampoline_export: "PEBBLE_TRAMP_CHAT_NOTICE_IMMUNE",
        exclude_patches: &[
            ("chat-notice", "snowman-immune"),
            ("chat-notice", "immune-stub"),
        ],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    const CLIENT_SIZE: usize = REALM_OFFSET + 0x10;
    const ACTOR_SIZE: usize = ACTOR_KIND_OFFSET + 0x10;

    fn client_buf(realm: u32) -> Vec<u8> {
        let mut buffer = vec![0u8; CLIENT_SIZE];
        buffer[REALM_OFFSET..REALM_OFFSET + 4].copy_from_slice(&realm.to_le_bytes());
        buffer
    }

    fn actor_buf(kind: u8) -> Vec<u8> {
        let mut buffer = vec![0u8; ACTOR_SIZE];
        buffer[ACTOR_KIND_OFFSET] = kind;
        buffer
    }

    /// Runs the decision and the fake original exactly like the trampoline:
    /// `CallOriginal` invokes the original and returns its result.
    fn emulate(actor: &mut [u8], client: &mut [u8], calls: &mut u32) -> u8 {
        let mut original = || {
            *calls += 1;
            0x5A
        };
        match unsafe { decide(actor.as_ptr(), client.as_ptr()) } {
            Decision::Return(value) => value,
            Decision::CallOriginal => original(),
        }
    }

    #[test]
    fn hall_kind_zero_is_immune() {
        let (mut a, mut c) = (actor_buf(0), client_buf(1));
        let mut calls = 0;
        assert_eq!(emulate(&mut a, &mut c, &mut calls), 0);
        assert_eq!(calls, 0);
    }

    #[test]
    fn hall_other_kind_calls_original() {
        for kind in [1u8, 2, 7, 255] {
            let (mut a, mut c) = (actor_buf(kind), client_buf(1));
            let mut calls = 0;
            assert_eq!(emulate(&mut a, &mut c, &mut calls), 0x5A, "kind {kind}");
            assert_eq!(calls, 1, "kind {kind}");
        }
    }

    #[test]
    fn outside_the_hall_calls_original_for_kind_zero() {
        for realm in [0u32, 2, 0x0101] {
            let (mut a, mut c) = (actor_buf(0), client_buf(realm));
            let mut calls = 0;
            assert_eq!(emulate(&mut a, &mut c, &mut calls), 0x5A, "realm {realm}");
            assert_eq!(calls, 1, "realm {realm}");
        }
    }

    #[test]
    fn realm_is_read_as_a_dword() {
        // 0x00000101 must not compare equal to 1 (a byte read would).
        let (mut a, mut c) = (actor_buf(0), client_buf(0x101));
        let mut calls = 0;
        assert_eq!(emulate(&mut a, &mut c, &mut calls), 0x5A);
        assert_eq!(calls, 1);
    }

    #[test]
    fn null_pointers_call_original() {
        let mut a = actor_buf(0);
        let mut c = client_buf(0);
        let mut calls = 0;
        assert_eq!(emulate(&mut a, &mut c, &mut calls), 0x5A);
        assert_eq!(unsafe { decide(core::ptr::null(), c.as_mut_ptr()) }, Decision::CallOriginal);
        assert_eq!(unsafe { decide(a.as_mut_ptr(), core::ptr::null()) }, Decision::CallOriginal);
        assert_eq!(unsafe { decide(core::ptr::null(), core::ptr::null()) }, Decision::CallOriginal);
    }

    unsafe extern "C" fn fake_original(actor: *mut u8, client: *mut u8) -> u8 {
        assert!(!actor.is_null() && !client.is_null());
        0x5A
    }

    #[test]
    fn test_export_calls_original_through_the_function_pointer() {
        let (mut a, mut c) = (actor_buf(0), client_buf(0));
        let result = unsafe {
            pebble_test_chat_notice_immune(a.as_mut_ptr(), c.as_mut_ptr(), Some(fake_original))
        };
        assert_eq!(result, 0x5A);

        let (mut a, mut c) = (actor_buf(0), client_buf(1));
        let result = unsafe {
            pebble_test_chat_notice_immune(a.as_mut_ptr(), c.as_mut_ptr(), Some(fake_original))
        };
        // Hall + kind 0 never reaches the original, even with a pointer set.
        assert_eq!(result, 0);
    }

    #[test]
    fn test_export_without_original_returns_zero() {
        let (mut a, mut c) = (actor_buf(3), client_buf(0));
        let result = unsafe {
            pebble_test_chat_notice_immune(a.as_mut_ptr(), c.as_mut_ptr(), None)
        };
        assert_eq!(result, 0);
    }
}
