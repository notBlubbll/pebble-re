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

/// 1602 `god-mode` stub: the mapped zero tail of `.reloc`
/// (`god_mode_1207.STUB_ADDRESS`).
pub const STUB_VA: usize = 0x142B8E910;
/// Offset of the god flag inside the stub (every build).
pub const FLAG_OFFSET: usize = 0x19B;
/// The god-mode flag byte the Python stub toggles:
/// `god_mode_1207.STUB_ADDRESS + FLAG_OFFSET (0x19B)`.
pub const FLAG_VA: usize = STUB_VA + FLAG_OFFSET;

// Build 2103: the same function and the same stub layout, moved.
// `manifest/god_mode-2103.json` overrides the base manifest for that build.

/// 2103 entry of the local damage/death function (`0x1403079B0`).
pub const HOOK_VA_2103: usize = 0x1403079B0;
/// First instruction after the 2103 prologue prefix (`push r15/r14/r13`).
pub const RESUME_VA_2103: usize = 0x1403079B6;
/// 2103 client realm discriminant.
pub const REALM_OFFSET_2103: usize = 0x6D00;
/// 2103 `god-mode` stub (`god_mode_1207._H2103["STUB_ADDRESS"]`).
pub const STUB_VA_2103: usize = 0x143463B10;
/// 2103 flag byte: the stub's.
pub const FLAG_VA_2103: usize = STUB_VA_2103 + FLAG_OFFSET;

// Build 2301: the same damage function moved again; `manifest/god_mode-2301.json`
// overrides the base manifest for that build.

/// 2301 entry of the local damage/death function.
pub const HOOK_VA_2301: usize = 0x140306950;
/// First instruction after the 2301 prologue prefix (`push r15/r14/r13`).
pub const RESUME_VA_2301: usize = 0x140306956;
/// 2301 client realm discriminant (`cmp dword [rsi+0xB510],-1` in the damage
/// function; the Hall test `cmp dword [rsi+0xB510],1` elsewhere).
pub const REALM_OFFSET_2301: usize = 0xB510;
/// 2301 `god-mode` stub: `text_padding + 0x380` (`caves.py`). It started in
/// the `.rdata` run `0x142E68755`, which the 2026-12-23 runtime cave audit
/// found occupied by a relocated pointer, and then moved.
pub const STUB_VA_2301: usize = 0x142626CD0;
/// 2301 flag byte: the stub's. On every build the game's local-command rows
/// dispatch `.godmode`/`.god` to the stub, so the stub - not the native chat
/// hook - toggles this byte; reading any other address silently disables god
/// mode (seen live on 2301 on 2026-12-23: `God mode enabled.` printed, a fall
/// still cost four hearts).
pub const FLAG_VA_2301: usize = STUB_VA_2301 + FLAG_OFFSET;

// Build 2801: the same damage function moved again; `manifest/god_mode-2801.json`
// overrides the base manifest for that build.

/// 2801 entry of the local damage/death function (the real entry; the drift
/// candidate 0x1403aa320 is a 2-byte ud2 function in front of it).
pub const HOOK_VA_2801: usize = 0x1403AA330;
/// First instruction after the 2801 prologue prefix (`push r15/r14/r13`).
pub const RESUME_VA_2801: usize = 0x1403AA336;
/// 2801 client realm discriminant (2301 0xB510, offsets.md 0xB510 -> 0x40D0,
/// 74 supports; Hall = 1).
pub const REALM_OFFSET_2801: usize = 0x40D0;
/// 2801 `god-mode` stub: `text_padding` 0x142DCD4D0 + 0x380 (caves.py).
pub const STUB_VA_2801: usize = 0x142DCD850;
/// 2801 flag byte: the stub's (`0x142DCD850 + 0x19B`).
pub const FLAG_VA_2801: usize = STUB_VA_2801 + FLAG_OFFSET;

/// The flag addresses the four builds' damage hooks read, exported for
/// `_re/native_check.py`, which asserts that each equals the Python mod's
/// `STUB_ADDRESS + FLAG_OFFSET` for that build
/// (`mods/clientside/src/god_mode_1207.py`). A cave move changes the Python
/// table; this check makes it fail until the Rust constant follows.
#[no_mangle]
pub static PEBBLE_GOD_MODE_FLAG_VA: AtomicU64 = AtomicU64::new(FLAG_VA as u64);
/// 2103 flag address (see [`PEBBLE_GOD_MODE_FLAG_VA`]).
#[no_mangle]
pub static PEBBLE_GOD_MODE_FLAG_VA_2103: AtomicU64 = AtomicU64::new(FLAG_VA_2103 as u64);
/// 2301 flag address (see [`PEBBLE_GOD_MODE_FLAG_VA`]).
#[no_mangle]
pub static PEBBLE_GOD_MODE_FLAG_VA_2301: AtomicU64 = AtomicU64::new(FLAG_VA_2301 as u64);
/// 2801 flag address (see [`PEBBLE_GOD_MODE_FLAG_VA`]).
#[no_mangle]
pub static PEBBLE_GOD_MODE_FLAG_VA_2801: AtomicU64 = AtomicU64::new(FLAG_VA_2801 as u64);

/// Live diagnostics, read with a debugger
/// (`dq pebble_native!PEBBLE_GOD_MODE_DAMAGE_CALLS`): every damage-hook
/// run, the runs that returned early, and the flag byte and realm dword the
/// last run saw.
#[no_mangle]
pub static PEBBLE_GOD_MODE_DAMAGE_CALLS: AtomicU64 = AtomicU64::new(0);
/// Damage-hook runs that returned to the caller without running the game's code.
#[no_mangle]
pub static PEBBLE_GOD_MODE_DAMAGE_ABORTS: AtomicU64 = AtomicU64::new(0);
/// God flag byte as the last damage-hook run read it.
#[no_mangle]
pub static PEBBLE_GOD_MODE_DAMAGE_FLAG_LAST: AtomicU64 = AtomicU64::new(0);
/// Realm dword (`client + REALM_OFFSET`) as the last damage-hook run read it.
#[no_mangle]
pub static PEBBLE_GOD_MODE_DAMAGE_REALM_LAST: AtomicU64 = AtomicU64::new(0);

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

/// Damage-hook runs the registered exemption let through (see
/// [`PEBBLE_GOD_MODE_DAMAGE_EXEMPT`]).
#[no_mangle]
pub static PEBBLE_GOD_MODE_DAMAGE_EXEMPTED: AtomicU64 = AtomicU64::new(0);

/// An optional exemption from the damage hook, for a zone another mod owns: a
/// function answering whether this damage must go on whatever the god flag and
/// the realm's safe-zone rule say - OUR Hub's PvP arena (znw_pb-server
/// `hub_arena_pvp`, which stores it from its registry). `0`: no exemption;
/// otherwise an `unsafe extern "C" fn(*const u8) -> u8` taking the client and
/// answering 1 when the damage applies. pebble-re's own mods never set it, and
/// with it unset the decision is exactly the stub's.
#[no_mangle]
pub static PEBBLE_GOD_MODE_DAMAGE_EXEMPT: AtomicU64 = AtomicU64::new(0);

/// Whether the registered exemption lets this client's damage through.
///
/// # Safety
/// `client` must be non-null and point to mapped game memory; the slot must
/// hold either 0 or a valid function pointer of the documented type.
unsafe fn exempt(client: *const u8) -> bool {
    let registered = PEBBLE_GOD_MODE_DAMAGE_EXEMPT.load(Ordering::Relaxed);
    if registered == 0 {
        return false;
    }
    let exempt = core::mem::transmute::<u64, unsafe extern "C" fn(*const u8) -> u8>(registered);
    exempt(client) != 0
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
        if exempt(client) {
            Decision::Continue
        } else {
            Decision::Abort
        }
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
    PEBBLE_GOD_MODE_DAMAGE_CALLS.fetch_add(1, Ordering::Relaxed);
    PEBBLE_GOD_MODE_DAMAGE_FLAG_LAST.store(u64::from(flag), Ordering::Relaxed);
    if !client.is_null() {
        let realm = core::ptr::read_unaligned(client.add(realm_offset).cast::<u32>());
        PEBBLE_GOD_MODE_DAMAGE_REALM_LAST.store(u64::from(realm), Ordering::Relaxed);
    }
    match decide_with(client, flag, realm_offset) {
        Decision::Abort => {
            PEBBLE_GOD_MODE_DAMAGE_ABORTS.fetch_add(1, Ordering::Relaxed);
            ACTION_RETURN
        }
        Decision::Continue => {
            if flag != 0 || !client.is_null()
                && core::ptr::read_unaligned(client.add(realm_offset).cast::<u32>()) == HALL_REALM
            {
                // Only the exemption can let a god-flagged or Hall damage go on.
                PEBBLE_GOD_MODE_DAMAGE_EXEMPTED.fetch_add(1, Ordering::Relaxed);
            }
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

/// 2801 continuation sled slot (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801: AtomicU64 = AtomicU64::new(0);

/// 2801 handler at [`HOOK_VA_2801`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_damage_2801(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    damage_handler(ctx, REALM_OFFSET_2801, FLAG_VA_2801,
                   &PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801)
}

extern "C" {
    fn pebble_tramp_god_mode_damage_2801();
}

/// 2801 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_DAMAGE_2801: unsafe extern "C" fn() =
    pebble_tramp_god_mode_damage_2801;

crate::pebble_trampoline!(
    pebble_tramp_god_mode_damage_2801,
    pebble_handler_god_mode_damage_2801,
    PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2801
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

    /// 2301 seam: the same decision against the 2301 realm offset.
    ///
    /// # Safety
    /// As for [`pebble_test_god_mode_damage`].
    #[no_mangle]
    pub unsafe extern "C" fn pebble_test_god_mode_damage_2301(
        client: *mut u8,
        flag: u8,
        original: Option<unsafe extern "C" fn(*mut u8) -> u8>,
    ) -> u8 {
        match decide_with(client, flag, REALM_OFFSET_2301) {
            Decision::Abort => 0,
            Decision::Continue => match original {
                Some(run) => run(client),
                None => 0,
            },
        }
    }

    /// 2801 seam: the same decision against the 2801 realm offset.
    ///
    /// # Safety
    /// As for [`pebble_test_god_mode_damage`].
    #[no_mangle]
    pub unsafe extern "C" fn pebble_test_god_mode_damage_2801(
        client: *mut u8,
        flag: u8,
        original: Option<unsafe extern "C" fn(*mut u8) -> u8>,
    ) -> u8 {
        match decide_with(client, flag, REALM_OFFSET_2801) {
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

    /// Larger than the fields these tests write (`REALM_OFFSET + 4`): a registered
    /// exemption may read the player's position (hub_arena_pvp: `+0x19ef4`), and
    /// the test binary runs both modules' tests at once.
    const CLIENT_SIZE: usize = 0x1A000;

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

    /// The exemption answers only for a client image carrying this mark at
    /// `+0x100` (zero in every other test's buffer), so the process-wide slot
    /// never changes another test's answer.
    const MARK: u32 = 0x600D_5150;
    const MARK_AT: usize = 0x100;

    unsafe extern "C" fn marked_only(client: *const u8) -> u8 {
        u8::from(core::ptr::read_unaligned(client.add(MARK_AT).cast::<u32>()) == MARK)
    }

    #[test]
    fn the_exemption_lets_a_marked_hall_or_god_damage_go_on() {
        let mut marked = client_buf(1);
        marked[MARK_AT..MARK_AT + 4].copy_from_slice(&MARK.to_le_bytes());
        let mut marked_home = client_buf(0);
        marked_home[MARK_AT..MARK_AT + 4].copy_from_slice(&MARK.to_le_bytes());
        let plain = client_buf(1);
        unsafe {
            assert_eq!(decide(marked.as_ptr(), 0), Decision::Abort, "no exemption registered yet");
            PEBBLE_GOD_MODE_DAMAGE_EXEMPT.store(marked_only as usize as u64, Ordering::Relaxed);
            assert_eq!(decide(marked.as_ptr(), 0), Decision::Continue, "the Hub's arena: damage applies");
            assert_eq!(decide(marked.as_ptr(), 1), Decision::Continue, "god mode is off in the arena");
            assert_eq!(decide(marked_home.as_ptr(), 1), Decision::Continue);
            assert_eq!(decide(plain.as_ptr(), 0), Decision::Abort, "the Hall outside the arena");
            assert_eq!(decide(plain.as_ptr(), 1), Decision::Abort, "god mode elsewhere");
            PEBBLE_GOD_MODE_DAMAGE_EXEMPT.store(0, Ordering::Relaxed);
            assert_eq!(decide(marked.as_ptr(), 0), Decision::Abort, "unregistered again");
        }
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
        // CLIENT_SIZE, not the two offsets' max + 4: a registered exemption
        // reads the position at +0x19ef4.
        let mut client = vec![0u8; CLIENT_SIZE];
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
        // The flag is the 2301 stub's tail byte. The stub lives in
        // `text_padding` since the 2026-12-23 cave audit (it was 0x142E68755).
        assert_eq!(rva(STUB_VA_2301), 0x2626CD0);
        assert_eq!(FLAG_VA_2301, 0x142626CD0 + FLAG_OFFSET);
        assert_eq!(FLAG_VA_2301, 0x142626E6B);
        assert_eq!(FLAG_OFFSET, 0x19B);
        assert_eq!(REALM_OFFSET_2301, 0xB510);
        // The exported addresses are what the hooks read.
        assert_eq!(PEBBLE_GOD_MODE_FLAG_VA.load(Ordering::Relaxed), FLAG_VA as u64);
        assert_eq!(PEBBLE_GOD_MODE_FLAG_VA_2103.load(Ordering::Relaxed),
                   FLAG_VA_2103 as u64);
        assert_eq!(PEBBLE_GOD_MODE_FLAG_VA_2301.load(Ordering::Relaxed),
                   FLAG_VA_2301 as u64);
        // Each build's flag sits inside its own stub at the same offset.
        assert_eq!(FLAG_VA - STUB_VA, FLAG_OFFSET);
        assert_eq!(FLAG_VA_2103 - STUB_VA_2103, FLAG_OFFSET);
        assert_eq!(FLAG_VA, 0x142B8EAAB);
        assert_eq!(FLAG_VA_2103, 0x143463CAB);
    }

    #[test]
    fn damage_counters_track_a_run() {
        let mut client = vec![0u8; CLIENT_SIZE];
        client[REALM_OFFSET_2301..REALM_OFFSET_2301 + 4].copy_from_slice(&2u32.to_le_bytes());
        let before = PEBBLE_GOD_MODE_DAMAGE_CALLS.load(Ordering::Relaxed);
        let aborts = PEBBLE_GOD_MODE_DAMAGE_ABORTS.load(Ordering::Relaxed);
        assert_eq!(unsafe { damage_handler(core::ptr::null_mut(), REALM_OFFSET_2301,
                                           FLAG_VA_2301, &PEBBLE_ORIGINAL_GOD_MODE_DAMAGE_2301) },
                   ACTION_CALL_ORIGINAL);
        assert_eq!(PEBBLE_GOD_MODE_DAMAGE_CALLS.load(Ordering::Relaxed), before,
                   "a null context never reaches the game's flag");
    }

    #[test]
    fn decide_with_uses_the_2301_realm_offset() {
        let mut client = vec![0u8; CLIENT_SIZE];
        client[REALM_OFFSET_2301..REALM_OFFSET_2301 + 4].copy_from_slice(&1u32.to_le_bytes());
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2301) },
                   Decision::Abort, "the Hall outside the arena: a zeroed position is never inside it");
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2103) },
                   Decision::Continue);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2801), 0x3AA330);
        assert_eq!(rva(RESUME_VA_2801), 0x3AA336);
        assert_eq!(HOOK_VA_2801, IMAGE_BASE + 0x3AA330);
        assert_eq!(RESUME_VA_2801 - HOOK_VA_2801, ORIGINAL.len());
        // The flag is the 2801 stub's tail byte in text_padding.
        assert_eq!(rva(STUB_VA_2801), 0x2DCD850);
        assert_eq!(FLAG_VA_2801, 0x142DCD850 + FLAG_OFFSET);
        assert_eq!(FLAG_VA_2801, 0x142DCD9EB);
        assert_eq!(FLAG_VA_2801 - STUB_VA_2801, FLAG_OFFSET);
        assert_eq!(REALM_OFFSET_2801, 0x40D0);
        assert_eq!(PEBBLE_GOD_MODE_FLAG_VA_2801.load(Ordering::Relaxed),
                   FLAG_VA_2801 as u64);
        // The 2801 realm offset is not another build's.
        assert_ne!(REALM_OFFSET_2801, REALM_OFFSET);
        assert_ne!(REALM_OFFSET_2801, REALM_OFFSET_2103);
        assert_ne!(REALM_OFFSET_2801, REALM_OFFSET_2301);
    }

    #[test]
    fn decide_with_uses_the_2801_realm_offset() {
        // 0x1C000 covers the 2801 position (+0x1BC50) a registered exemption
        // may read.
        let mut client = vec![0u8; 0x1C000];
        client[REALM_OFFSET_2801..REALM_OFFSET_2801 + 4]
            .copy_from_slice(&1u32.to_le_bytes());
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2801) },
                   Decision::Abort);
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 1, REALM_OFFSET_2801) },
                   Decision::Abort);
        client[REALM_OFFSET_2801..REALM_OFFSET_2801 + 4]
            .copy_from_slice(&2u32.to_le_bytes());
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2801) },
                   Decision::Continue);
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 1, REALM_OFFSET_2801) },
                   Decision::Abort);
        // The 2301 offset is zero here: the 2801 decision must not read it.
        assert_eq!(unsafe { decide_with(client.as_mut_ptr(), 0, REALM_OFFSET_2301) },
                   Decision::Continue);
    }
}
