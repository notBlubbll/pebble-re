//! hub-portal: new Home-world portals default to OUR Hub dimension.
//!
//! "The Hub as a dimension" makes the server's imported Hub map a normal
//! DIMENSION realm (key `hub`) instead of the built-in Hall terrain.  The
//! client's owner-side portal preview and outgoing `portal_lead` are built
//! from a local portal record, and the server never echoes the owner's own
//! lead back (see `docs/builds/2103/hub-as-dimension-research.md`), so the
//! default destination has to be changed in the client.
//!
//! In memory a realm is a plain key String: `"hall"`, `"home:<owner>"` or the
//! dimension key (the client compares `len == 4 && *(u32*)ptr == "hall"` all
//! over the portal code, e.g. `0x1401f28d0`).  Three sites in build 2103
//! allocate the 4-byte `"hall"` buffer and stamp len/ptr/cap:
//!
//! * [`HOOK_A`] `0x1402FC922` and [`HOOK_B`] `0x1402FA102` - inside the
//!   portal-block resolution (`src/game.rs` / `src/portalgame.rs`): when a
//!   portal id has no record yet, the new record's destination defaults to
//!   the Hall.  `client` is at `[rsp+0x40]`; the length word is
//!   `[rsp+0x720]` (A) / `[rsp+0xf0]` (B), followed by ptr and cap stores.
//! * [`HOOK_C`] `0x1402CF70B` - inside the realm-key normaliser
//!   `0x1402CF5F0` (`src/multiplayer/realms.rs`): a key of exactly `"hub"` is
//!   rewritten to `"hall"`.  `client` is `rdx`, the output String is `rsi`
//!   (len at `[rsi]`, ptr at `[rsi+8]`, cap at `[rsi+0x10]`).
//!
//! Every hook is gated on the CURRENT realm being a Home world
//! (`[client+0x6D00] == 0`; Hall is 1, dimension 2 - see
//! `docs/builds/2103/commands-anchors.md`).  In any other realm the original
//! instruction is replayed unchanged, so the official Hub/Hall flows keep
//! their behaviour and only Home portals are redirected.
//!
//! The rewrite is done in place in the buffer the site just allocated (4
//! bytes for "hub" + NUL): byte 3 is only a convenience NUL, the length word
//! is set to 3 and the capacity stays 4, so the later deallocation uses the
//! exact layout the allocation was made with.

use core::sync::atomic::AtomicU64;

use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "hub_portal";

/// Client realm discriminant (`cmp dword [client+0x6D00], 1` is the Hall).
pub const REALM_OFFSET: usize = 0x6D00;
/// `Realm::Home { owner }` - the only realm the rewrite applies to.
pub const HOME_REALM: u32 = 0;

/// The displaced instruction at every site: `mov dword ptr [rax], 0x6C6C6168`.
pub const ORIGINAL: &[u8] = &[0xC7, 0x00, 0x68, 0x61, 0x6C, 0x6C];
/// `"hall"` as the little-endian dword the original stores.
pub const HALL_KEY: u32 = 0x6C6C_6168;
/// `"hub"` + NUL as the little-endian dword this hook stores instead.
pub const HUB_KEY: u32 = 0x0062_7568;

// ------------------------------------------------------------------------- //
// Site A: new portal record, stack frame 0x720
// ------------------------------------------------------------------------- //

pub const HOOK_A: usize = 0x1402FC922;
pub const RESUME_A: usize = 0x1402FC928;
/// The pointer store (`[rsp+0x728] = rax`); the length store is skipped.
pub const SKIP_A: usize = 0x1402FC934;
pub const LEN_SLOT_A: usize = 0x720;
/// Client pointer in this function's frame (`mov rbp, [rsp+0x40]`).
pub const CLIENT_SLOT: usize = 0x40;

// ------------------------------------------------------------------------- //
// Site B: new portal record, stack frame 0xf0
// ------------------------------------------------------------------------- //

pub const HOOK_B: usize = 0x1402FA102;
pub const RESUME_B: usize = 0x1402FA108;
/// The pointer store (`[rsp+0xf8] = rax`); the length store is skipped.
pub const SKIP_B: usize = 0x1402FA114;
pub const LEN_SLOT_B: usize = 0xF0;

// ------------------------------------------------------------------------- //
// Site C: the "hub" -> "hall" key normaliser
// ------------------------------------------------------------------------- //

pub const HOOK_C: usize = 0x1402CF70B;
pub const RESUME_C: usize = 0x1402CF711;
/// The pointer store (`[rsi+8] = rax`); the length store is skipped.
pub const SKIP_C: usize = 0x1402CF718;

#[inline]
unsafe fn realm_kind(client: *mut u8) -> u32 {
    core::ptr::read_unaligned(client.add(REALM_OFFSET).cast::<u32>())
}

/// Rewrite the just-allocated 4-byte key buffer to `"hub"`.
///
/// # Safety
/// `buf` must point to at least 4 writable bytes.
#[inline]
unsafe fn write_hub(buf: *mut u8) {
    core::ptr::write_unaligned(buf.cast::<u32>(), HUB_KEY);
}

/// The decision shared by every site: rewrite only in a Home world.
///
/// # Safety
/// `client` must be null or point to the running client struct, `buf` to at
/// least 4 writable bytes.
#[inline]
unsafe fn rewrite_in_home(client: *mut u8, buf: *mut u8) -> bool {
    if client.is_null() || buf.is_null() || realm_kind(client) != HOME_REALM {
        return false;
    }
    write_hub(buf);
    true
}

// ------------------------------------------------------------------------- //
// Handlers
// ------------------------------------------------------------------------- //

#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_A: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_RECORD_A: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_B: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_RECORD_B: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_NORMALISE: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_NORMALISE: AtomicU64 = AtomicU64::new(0);

/// Shared body for the two record sites: client at `[rsp+CLIENT_SLOT]`, the
/// key length word at `[rsp+len_slot]`.
unsafe fn record_handler(ctx: *mut JmpContext, len_slot: usize) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_SLOT) as *const u64) as *mut u8;
    let buf = state.rax as *mut u8;
    if !rewrite_in_home(client, buf) {
        return ACTION_CONTINUE;
    }
    let len = (state.rsp as usize + len_slot) as *mut u64;
    core::ptr::write_unaligned(len, 3);
    ACTION_SKIP
}

/// Mid-function handler at [`HOOK_A`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_a(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler(ctx, LEN_SLOT_A)
}

/// Mid-function handler at [`HOOK_B`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_b(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler(ctx, LEN_SLOT_B)
}

/// Mid-function handler at [`HOOK_C`] (`rdx` = client, `rsi` = out String).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_normalise(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let client = state.rdx as *mut u8;
    let buf = state.rax as *mut u8;
    if !rewrite_in_home(client, buf) {
        return ACTION_CONTINUE;
    }
    core::ptr::write_unaligned(state.rsi as *mut u64, 3);
    ACTION_SKIP
}

// ------------------------------------------------------------------------- //
// Differential seam
// ------------------------------------------------------------------------- //

/// What one hook run left behind.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct DestOutcome {
    /// The first 8 bytes of the key buffer ("hall" or "hub").
    pub realm: [u8; 8],
    /// The key length word the site stores.
    pub len: u64,
    /// 0 = continue (the sled replays the original), 1 = skip.
    pub action: u32,
}

/// The site a seam run models.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
#[repr(u32)]
pub enum Site {
    RecordA = 0,
    RecordB = 1,
    Normalise = 2,
}

/// Differential seam for `_re/native_checks/hub_portal.py`.
///
/// Builds the hook-site state (a frame with the client at `[rsp+0x40]` for the
/// record sites, `rdx`/`rsi` for the normaliser, `rax` = a 4-byte key buffer),
/// runs the real handler and reports the buffer, the length word and the
/// chosen exit.  On CONTINUE the seam replays the displaced `mov [rax],
/// "hall"` and the following length store, exactly like the continuation sled
/// plus the resumed code would.
///
/// # Safety
/// `client` must be null or point to a readable client image (at least
/// `REALM_OFFSET + 4` bytes), `out` to a writable [`DestOutcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_hub_portal_dest(
    client: *mut u8,
    site: u32,
    out: *mut DestOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = DestOutcome::default();
    // The game-allocated 4-byte key buffer (a test stand-in for the heap).
    static mut KEY_BUF: [u8; 4] = [0; 4];
    static mut FRAME: [u8; 0x800] = [0; 0x800];
    static mut OUT_STRING: [u64; 3] = [0; 3];
    let buf = core::ptr::addr_of_mut!(KEY_BUF) as *mut u8;
    let frame = core::ptr::addr_of_mut!(FRAME) as *mut u8;
    core::ptr::write_bytes(frame, 0, 0x800);
    core::ptr::write_unaligned((frame as usize + CLIENT_SLOT) as *mut u64,
                               client as u64);
    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = buf as u64;
    ctx.rsp = frame as u64;
    let (action, len_slot) = match site {
        0 => (pebble_handler_hub_portal_record_a(&mut ctx, core::ptr::null_mut()),
              LEN_SLOT_A),
        1 => (pebble_handler_hub_portal_record_b(&mut ctx, core::ptr::null_mut()),
              LEN_SLOT_B),
        2 => {
            let string = core::ptr::addr_of_mut!(OUT_STRING) as *mut u64;
            core::ptr::write_unaligned(string, 0);
            core::ptr::write_unaligned(string.add(1), buf as u64);
            core::ptr::write_unaligned(string.add(2), 4);
            ctx.rdx = client as u64;
            ctx.rsi = string as u64;
            (pebble_handler_hub_portal_normalise(&mut ctx, core::ptr::null_mut()),
             0)
        }
        _ => return 0,
    };
    if action == ACTION_SKIP {
        out.action = 1;
    } else {
        // The sled replays `mov [rax], "hall"`, then the resumed code stores
        // the length 4 (the record sites) - the normaliser's own stores do
        // the same after the displaced instruction.
        core::ptr::write_unaligned(buf.cast::<u32>(), HALL_KEY);
        match site {
            0 => core::ptr::write_unaligned(
                (frame as usize + LEN_SLOT_A) as *mut u64, 4),
            1 => core::ptr::write_unaligned(
                (frame as usize + LEN_SLOT_B) as *mut u64, 4),
            _ => {
                let string = core::ptr::addr_of_mut!(OUT_STRING) as *mut u64;
                core::ptr::write_unaligned(string, 4);
            }
        }
    }
    let len = match site {
        0 | 1 => core::ptr::read_unaligned(
            (frame as usize + len_slot) as *const u64),
        _ => core::ptr::read_unaligned(
            core::ptr::addr_of!(OUT_STRING) as *const u64),
    };
    for index in 0..4 {
        out.realm[index] = *buf.add(index);
    }
    out.len = len;
    out.action
}

// ------------------------------------------------------------------------- //
// Registration
// ------------------------------------------------------------------------- //

extern "C" {
    fn pebble_tramp_hub_portal_record_a();
    fn pebble_tramp_hub_portal_record_b();
    fn pebble_tramp_hub_portal_normalise();
}

#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_A: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_a;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_B: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_b;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_NORMALISE: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_normalise;

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_record_a,
    pebble_handler_hub_portal_record_a,
    PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_A,
    PEBBLE_SKIP_HUB_PORTAL_RECORD_A
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_record_b,
    pebble_handler_hub_portal_record_b,
    PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_B,
    PEBBLE_SKIP_HUB_PORTAL_RECORD_B
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_normalise,
    pebble_handler_hub_portal_normalise,
    PEBBLE_ORIGINAL_HUB_PORTAL_NORMALISE,
    PEBBLE_SKIP_HUB_PORTAL_NORMALISE
);

pub fn registry() -> Vec<Hook> {
    vec![
        Hook {
            id: "hub_portal.record_a",
            mod_name: MOD_NAME,
            hook_va: HOOK_A,
            original: ORIGINAL,
            entry: Entry::Jmp { resume: RESUME_A, skip: SKIP_A },
            trampoline_export: "PEBBLE_TRAMP_HUB_PORTAL_RECORD_A",
            exclude_patches: &[],
        },
        Hook {
            id: "hub_portal.record_b",
            mod_name: MOD_NAME,
            hook_va: HOOK_B,
            original: ORIGINAL,
            entry: Entry::Jmp { resume: RESUME_B, skip: SKIP_B },
            trampoline_export: "PEBBLE_TRAMP_HUB_PORTAL_RECORD_B",
            exclude_patches: &[],
        },
        Hook {
            id: "hub_portal.normalise",
            mod_name: MOD_NAME,
            hook_va: HOOK_C,
            original: ORIGINAL,
            entry: Entry::Jmp { resume: RESUME_C, skip: SKIP_C },
            trampoline_export: "PEBBLE_TRAMP_HUB_PORTAL_NORMALISE",
            exclude_patches: &[],
        },
    ]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::game::{rva, IMAGE_BASE};

    const HALL: u32 = 1;
    const DIMENSION: u32 = 2;

    fn client(realm: u32) -> Vec<u8> {
        let mut client = vec![0u8; REALM_OFFSET + 4];
        client[REALM_OFFSET..REALM_OFFSET + 4].copy_from_slice(&realm.to_le_bytes());
        client
    }

    fn run(client: &mut [u8], site: Site) -> DestOutcome {
        let mut out = DestOutcome::default();
        unsafe {
            pebble_test_hub_portal_dest(client.as_mut_ptr(),
                                        site as u32, &mut out)
        };
        out
    }

    #[test]
    fn home_portal_defaults_to_hub_at_both_record_sites() {
        for site in [Site::RecordA, Site::RecordB] {
            let out = run(&mut client(HOME_REALM), site);
            assert_eq!(&out.realm[..4], b"hub\0", "{site:?}");
            assert_eq!(out.len, 3, "{site:?}");
            assert_eq!(out.action, 1, "{site:?}");
        }
    }

    #[test]
    fn other_realms_keep_the_hall_default() {
        for realm in [HALL, DIMENSION, 0x101] {
            for site in [Site::RecordA, Site::RecordB] {
                let out = run(&mut client(realm), site);
                assert_eq!(&out.realm[..4], b"hall", "{realm} {site:?}");
                assert_eq!(out.len, 4, "{realm} {site:?}");
                assert_eq!(out.action, 0, "{realm} {site:?}");
            }
        }
    }

    #[test]
    fn hub_key_stays_hub_in_home_and_normalises_elsewhere() {
        let out = run(&mut client(HOME_REALM), Site::Normalise);
        assert_eq!(&out.realm[..4], b"hub\0");
        assert_eq!(out.len, 3);
        assert_eq!(out.action, 1);

        let out = run(&mut client(HALL), Site::Normalise);
        assert_eq!(&out.realm[..4], b"hall");
        assert_eq!(out.len, 4);
        assert_eq!(out.action, 0);
    }

    #[test]
    fn null_client_fails_closed() {
        let mut out = DestOutcome::default();
        unsafe {
            pebble_test_hub_portal_dest(core::ptr::null_mut(),
                                        Site::RecordB as u32, &mut out)
        };
        assert_eq!(out.action, 0);
        assert_eq!(&out.realm[..4], b"hall");
        assert_eq!(out.len, 4);
    }

    #[test]
    fn documented_addresses() {
        assert_eq!(rva(HOOK_A), 0x2FC922);
        assert_eq!(rva(HOOK_B), 0x2FA102);
        assert_eq!(rva(HOOK_C), 0x2CF70B);
        assert_eq!(rva(RESUME_A), 0x2FC928);
        assert_eq!(rva(RESUME_B), 0x2FA108);
        assert_eq!(rva(RESUME_C), 0x2CF711);
        assert_eq!(IMAGE_BASE + 0x2FA102, HOOK_B);
        // Every site displaces the same 6-byte store.
        assert_eq!(ORIGINAL.len(), 6);
        assert_eq!(HALL_KEY.to_le_bytes(), *b"hall");
        assert_eq!(HUB_KEY.to_le_bytes(), *b"hub\0");
    }

    #[test]
    fn registry_describes_three_hooks() {
        let hooks = registry();
        assert_eq!(hooks.len(), 3);
        assert_eq!(hooks[0].id, "hub_portal.record_a");
        assert_eq!(hooks[0].entry,
                   Entry::Jmp { resume: RESUME_A, skip: SKIP_A });
        assert_eq!(hooks[1].entry,
                   Entry::Jmp { resume: RESUME_B, skip: SKIP_B });
        assert_eq!(hooks[2].entry,
                   Entry::Jmp { resume: RESUME_C, skip: SKIP_C });
        for hook in hooks {
            assert_eq!(hook.original, ORIGINAL);
            assert!(hook.exclude_patches.is_empty());
        }
    }
}
