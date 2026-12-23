//! god-mode: local damage/death immunity, ported from the damage half of the
//! assembly stub `god_mode_1207.STUB` (`mods/clientside/src/god_mode_1207.py`).
//!
//! The Python mod hooks the entry of the local damage/death function at
//! `0x1402A2BD0` (`push r15; push r14; push r13`, 6 bytes) with a `jmp` into
//! its stub.  The stub reads the one-byte god flag and the realm discriminant
//! `[rcx+0x8570]`, and either
//!
//! * returns immediately (`ret`) - damage and death are skipped -, or
//! * replays the three pushes and continues at `0x1402A2BD6`.
//!
//! This is a **function entry** hook: the game reaches it with `call`, so
//! `rsp % 16 == 8`, the shared trampoline's `0xD8` frame is correctly aligned,
//! `ACTION_RETURN` returns to the real caller and `ACTION_CALL_ORIGINAL` jumps
//! to the launcher-built continuation sled (the original six bytes followed by
//! `jmp 0x1402A2BD6`).  See `Entry::Function` in `lib.rs`.
//!
//! The flag byte is still owned by the Python chat stub (the `.godmode` /
//! `.god` toggle): it lives at `STUB_ADDRESS + FLAG_OFFSET` of
//! `god_mode_1207`, a fixed image-base VA.  Only the `damage-hook` byte patch
//! is superseded here; the `stub` and `chat-hook` patches stay.  When the chat
//! side is ported too, the flag must move into this module.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Context, Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

pub const MOD_NAME: &str = "god-mode";
pub const HOOK_ID: &str = "god_mode.damage";

/// Entry of the local damage/death function.
pub const HOOK_VA: usize = 0x1402A2BD0;
/// `push r15; push r14; push r13` - the prologue prefix the hook displaces.
pub const ORIGINAL: &[u8] = &[0x41, 0x57, 0x41, 0x56, 0x41, 0x55];
/// First instruction after the displaced prologue.
pub const RESUME_VA: usize = 0x1402A2BD6;

/// Client realm discriminant (`cmp dword [rcx+0x8570], 1`).
pub const REALM_OFFSET: usize = 0x8570;
/// Realm value of the Hall / our Hub.
pub const HALL_REALM: u32 = 1;

/// The god-mode flag byte the Python chat stub toggles:
/// `god_mode_1207.STUB_ADDRESS (0x142B8E910) + FLAG_OFFSET (0x19B)`.
pub const FLAG_VA: usize = 0x142B8EAAB;

// Build 2103: the same function and the same stub layout, moved.
// `manifest/god_mode-2103.json` overrides the base manifest for that build.

/// 2103 entry of the local damage/death function (`0x1403079B0`).
pub const HOOK_VA_2103: usize = 0x1403079B0;
/// First instruction after the 2103 prologue prefix (`push r15/r14/r13`).
pub const RESUME_VA_2103: usize = 0x1403079B6;
/// 2103 client realm discriminant.
pub const REALM_OFFSET_2103: usize = 0x6D00;
/// 2103 flag byte: `god-mode` stub `0x143463B10` + `0x19B`.
pub const FLAG_VA_2103: usize = 0x143463CAB;

// Build 2301: the same damage function moved again; `manifest/god_mode-2301.json`
// overrides the base manifest for that build.

/// 2301 entry of the local damage/death function.
pub const HOOK_VA_2301: usize = 0x140306950;
/// First instruction after the 2301 prologue prefix (`push r15/r14/r13`).
pub const RESUME_VA_2301: usize = 0x140306956;
/// 2301 client realm discriminant (`cmp dword [rsi+0xB510],-1` in the damage
/// function; the Hall test `cmp dword [rsi+0xB510],1` elsewhere).
pub const REALM_OFFSET_2301: usize = 0xB510;
/// 2301 flag byte: `god-mode` stub `0x142E68755` (docs/builds/2301/pins.md,
/// rdata_god_stub) + `0x19B`.
pub const FLAG_VA_2301: usize = 0x142E688F0;

/// Continuation sled address, written by the launcher into this exported slot
/// (the manifest's `original_export`).  Zero until the launcher installs it.
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_DAMAGE: AtomicU64 = AtomicU64::new(0);

/// The decision of the damage stub.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Skip the function: return to the caller with the entry `rax`.
    Abort,
    /// Replay the displaced prologue and continue at [`RESUME_VA`].
    Continue,
}

/// Read the flag and the realm discriminant the same widths the stub uses
/// (`byte` flag, `dword` realm).
///
/// A null client takes the original path - the stub would fault, and letting
/// the game run its own damage code is the only non-crashing answer.
///
/// # Safety
/// `client` must be null or point to mapped game memory.
pub unsafe fn decide(client: *const u8, flag: u8) -> Decision {
    decide_with(client, flag, REALM_OFFSET)
}

/// [`decide`] with the build's realm offset (the client struct moved between
/// builds; the logic is identical).
///
/// # Safety
/// `client` must be null or point to mapped game memory.
pub unsafe fn decide_with(client: *const u8, flag: u8, realm_offset: usize) -> Decision {
    if client.is_null() {
        return Decision::Continue;
    }
    let realm = core::ptr::read_unaligned(client.add(realm_offset).cast::<u32>());
    if flag != 0 || realm == HALL_REALM {
        Decision::Abort
    } else {
        Decision::Continue
    }
}

/// Trampoline handler: `ctx` holds the saved hook-site registers (rcx is the
/// client at this entry).
unsafe fn damage_handler(
    ctx: *mut Context,
    realm_offset: usize,
    flag_va: usize,
    original: &AtomicU64,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    let client = (*ctx).rcx as *const u8;
    let flag_ptr = game::va(flag_va) as *const u8;
    if flag_ptr.is_null() {
        return ACTION_RETURN; // fail closed: never jump to a null sled
    }
    let flag = core::ptr::read_unaligned(flag_ptr);
    match decide_with(client, flag, realm_offset) {
        Decision::Abort => ACTION_RETURN,
        Decision::Continue => {
            if original.load(Ordering::Relaxed) == 0 {
                // The launcher did not install the continuation sled.
                ACTION_RETURN
            } else {
                ACTION_CALL_ORIGINAL
            }
        }
    }
}

#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_damage(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    damage_handler(ctx, REALM_OFFSET, FLAG_VA, &PEBBLE_ORIGINAL_GOD_MODE_DAMAGE)
}

/// 2103 continuation sled slot (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2103: AtomicU64 = AtomicU64::new(0);

/// 2103 handler at [`HOOK_VA_2103`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_damage_2103(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    damage_handler(ctx, REALM_OFFSET_2103, FLAG_VA_2103,
                   &PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2103)
}

extern "C" {
    fn pebble_tramp_god_mode_damage();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_DAMAGE: unsafe extern "C" fn() = pebble_tramp_god_mode_damage;

crate::pebble_trampoline!(
    pebble_tramp_god_mode_damage,
    pebble_handler_god_mode_damage,
    PEBBLE_ORIGINAL_GOD_MODE_DAMAGE
);

extern "C" {
    fn pebble_tramp_god_mode_damage_2103();
}

/// 2103 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_DAMAGE_2103: unsafe extern "C" fn() =
    pebble_tramp_god_mode_damage_2103;

crate::pebble_trampoline!(
    pebble_tramp_god_mode_damage_2103,
    pebble_handler_god_mode_damage_2103,
    PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2103
);

/// 2301 continuation sled slot (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2301: AtomicU64 = AtomicU64::new(0);

/// 2301 handler at [`HOOK_VA_2301`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_damage_2301(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    damage_handler(ctx, REALM_OFFSET_2301, FLAG_VA_2301,
                   &PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2301)
}

extern "C" {
    fn pebble_tramp_god_mode_damage_2301();
}

/// 2301 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_DAMAGE_2301: unsafe extern "C" fn() =
    pebble_tramp_god_mode_damage_2301;

crate::pebble_trampoline!(
    pebble_tramp_god_mode_damage_2301,
    pebble_handler_god_mode_damage_2301,
    PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2301
);

/// Test seam for `_re/native_check.py`: the same decision, with the flag
/// supplied directly and the "original" a caller-provided function pointer.
///
/// Returns 0 on abort, the original's value on continue.
///
/// # Safety
/// `client` as for [`decide`]; `original` must be a valid function pointer
/// when the decision is `Continue`.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_god_mode_damage(
    client: *mut u8,
    flag: u8,
    original: Option<unsafe extern "C" fn(*mut u8) -> u8>,
) -> u8 {
    match decide(client, flag) {
        Decision::Abort => 0,
        Decision::Continue => match original {
            Some(run) => run(client),
            None => 0,
        },
    }
}

/// 2103 seam: the same decision against the 2103 realm offset.
///
/// # Safety
/// As for [`pebble_test_god_mode_damage`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_god_mode_damage_2103(
    client: *mut u8,
    flag: u8,
    original: Option<unsafe extern "C" fn(*mut u8) -> u8>,
) -> u8 {
    match decide_with(client, flag, REALM_OFFSET_2103) {
        Decision::Abort => 0,
        Decision::Continue => match original {
            Some(run) => run(client),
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
        entry: Entry::Function { resume: RESUME_VA },
        trampoline_export: "PEBBLE_TRAMP_GOD_MODE_DAMAGE",
        exclude_patches: &[("god-mode", "damage-hook")],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    const CLIENT_SIZE: usize = REALM_OFFSET + 4;

    fn client_buf(realm: u32) -> Vec<u8> {
        let mut buffer = vec![0u8; CLIENT_SIZE];
        buffer[REALM_OFFSET..REALM_OFFSET + 4].copy_from_slice(&realm.to_le_bytes());
        buffer
    }

    #[test]
    fn flag_on_aborts_for_every_realm() {
        for realm in [0u32, 1, 2, 0x101] {
            let mut client = client_buf(realm);
            assert_eq!(unsafe { decide(client.as_mut_ptr(), 1) }, Decision::Abort,
                       "realm {realm}");
        }
    }

    #[test]
    fn hall_realm_aborts_even_with_the_flag_off() {
        let mut client = client_buf(1);
        assert_eq!(unsafe { decide(client.as_mut_ptr(), 0) }, Decision::Abort);
    }

    #[test]
    fn other_realms_continue_with_the_flag_off() {
        for realm in [0u32, 2, 0x101] {
            let mut client = client_buf(realm);
            assert_eq!(unsafe { decide(client.as_mut_ptr(), 0) }, Decision::Continue,
                       "realm {realm}");
        }
    }

    #[test]
    fn realm_is_read_as_a_dword() {
        let mut client = client_buf(0x101); // a byte read would see 1
        assert_eq!(unsafe { decide(client.as_mut_ptr(), 0) }, Decision::Continue);
    }

    #[test]
    fn null_client_continues() {
        assert_eq!(unsafe { decide(core::ptr::null(), 1) }, Decision::Continue);
    }

    unsafe extern "C" fn fake_original(client: *mut u8) -> u8 {
        assert!(!client.is_null());
        0x5A
    }

    #[test]
    fn seam_runs_the_original_only_when_continuing() {
        let mut client = client_buf(0);
        assert_eq!(unsafe {
            pebble_test_god_mode_damage(client.as_mut_ptr(), 0, Some(fake_original))
        }, 0x5A);
        assert_eq!(unsafe {
            pebble_test_god_mode_damage(client.as_mut_ptr(), 1, Some(fake_original))
        }, 0);
        let mut hall = client_buf(1);
        assert_eq!(unsafe {
            pebble_test_god_mode_damage(hall.as_mut_ptr(), 0, Some(fake_original))
        }, 0);
        assert_eq!(unsafe {
            pebble_test_god_mode_damage(client.as_mut_ptr(), 0, None)
        }, 0);
    }

    #[test]
    fn registry_describes_the_pilot_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Function { resume: RESUME_VA });
        assert_eq!(hooks[0].exclude_patches, &[("god-mode", "damage-hook")]);
    }

    #[test]
    fn documented_2103_addresses_match_the_python_stub() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2103), 0x3079B0);
        assert_eq!(rva(RESUME_VA_2103), 0x3079B6);
        assert_eq!(HOOK_VA_2103, IMAGE_BASE + 0x3079B0);
        assert_eq!(RESUME_VA_2103 - HOOK_VA_2103, ORIGINAL.len());
        // The flag is the 2103 stub's tail byte (0x143463B10 + 0x19B).
        assert_eq!(FLAG_VA_2103, 0x143463CAB);
        assert_eq!(REALM_OFFSET_2103, 0x6D00);
    }

    #[test]
    fn decide_with_uses_the_2103_realm_offset() {
        let mut client = vec![0u8; REALM_OFFSET.max(REALM_OFFSET_2103) + 4];
        // The 1602 offset is nonzero but the 2103 one is not: continues.
        client[REALM_OFFSET..REALM_OFFSET + 4].copy_from_slice(&1u32.to_le_bytes());
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2103) },
                   Decision::Continue);
        // The Hall realm at the 2103 offset aborts even with the flag off.
        client[REALM_OFFSET_2103..REALM_OFFSET_2103 + 4]
            .copy_from_slice(&1u32.to_le_bytes());
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2103) },
                   Decision::Abort);
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 1, REALM_OFFSET_2103) },
                   Decision::Abort);
    }

    #[test]
    fn documented_2301_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2301), 0x306950);
        assert_eq!(rva(RESUME_VA_2301), 0x306956);
        assert_eq!(HOOK_VA_2301, IMAGE_BASE + 0x306950);
        assert_eq!(RESUME_VA_2301 - HOOK_VA_2301, ORIGINAL.len());
        // The flag is the 2301 stub's tail byte (0x142E68755 + 0x19B).
        assert_eq!(FLAG_VA_2301, 0x142E688F0);
        assert_eq!(REALM_OFFSET_2301, 0xB510);
    }

    #[test]
    fn decide_with_uses_the_2301_realm_offset() {
        let mut client = vec![0u8; REALM_OFFSET_2301 + 4];
        client[REALM_OFFSET_2301..REALM_OFFSET_2301 + 4].copy_from_slice(&1u32.to_le_bytes());
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2301) },
                   Decision::Abort);
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2103) },
                   Decision::Continue);
    }
}
