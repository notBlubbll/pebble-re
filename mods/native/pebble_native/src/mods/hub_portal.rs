//! hub-portal: new Home-world portals default to OUR Hub dimension.
//!
//! "The Hub as a dimension" makes the server's imported Hub map a normal
//! DIMENSION realm instead of the built-in Hall terrain.  The client's
//! owner-side portal preview and outgoing `portal_lead` are built from a local
//! portal record, and the server never echoes the owner's own lead back (see
//! `docs/builds/2103/hub-as-dimension-research.md`), so the default
//! destination has to be changed in the client.
//!
//! The dimension key is `zhub`, not `hub`: the realm-key normaliser
//! `0x1402CF5F0` (`src/multiplayer/realms.rs`) folds a key of exactly `"hub"
//! into `"hall"` (`0x1402CF70B`), and the official client treats `"hub"` as a
//! Hall alias in several places (`0x1401F28D0`, `0x140307020`).  `zhub` is an
//! ordinary dimension key and is passed through untouched.
//!
//! In memory a realm is a plain key String: `"hall"`, `"home:<owner>"` or the
//! dimension key (the client compares `len == 4 && *(u32*)ptr == "hall"` all
//! over the portal code, e.g. `0x1401f28d0`).  Two sites in build 2103
//! allocate the 4-byte `"hall"` buffer and stamp len/ptr/cap:
//!
//! * [`HOOK_A`] `0x1402FC922` and [`HOOK_B`] `0x1402FA102` - inside the
//!   portal-block resolution (`src/game.rs` / `src/portalgame.rs`): when a
//!   portal id has no record yet, the new record's destination defaults to
//!   the Hall.  `client` is at `[rsp+0x40]`; the length word is
//!   `[rsp+0x720]` (A) / `[rsp+0xf0]` (B), followed by ptr and cap stores.
//!
//! Every hook is gated on the CURRENT realm being a Home world
//! (`[client+0x6D00] == 0`; Hall is 1, dimension 2 - see
//! `docs/builds/2103/commands-anchors.md`).  In any other realm the original
//! instruction is replayed unchanged, so the official Hub/Hall flows keep
//! their behaviour and only Home portals are redirected.
//!
//! The rewrite is done in place in the buffer the site just allocated.  The
//! key `zhub` is exactly as long as `hall` (4 bytes), so the resumed length
//! store still writes 4 and the hook only skips the displaced store
//! (`skip_va == resume_va`); capacity 4 stays the allocation's own layout.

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
/// `"zhub"` as the little-endian dword this hook stores instead.
pub const ZHUB_KEY: u32 = 0x6275_687A;

// ------------------------------------------------------------------------- //
// Site A: new portal record, stack frame 0x720
// ------------------------------------------------------------------------- //

pub const HOOK_A: usize = 0x1402FC922;
pub const RESUME_A: usize = 0x1402FC928;
/// Same as the resume: the length store (4) still runs, only the displaced
/// `mov [rax], "hall"` is skipped on the rewrite path.
pub const SKIP_A: usize = RESUME_A;
pub const LEN_SLOT_A: usize = 0x720;
/// Client pointer in this function's frame (`mov rbp, [rsp+0x40]`).
pub const CLIENT_SLOT: usize = 0x40;

// ------------------------------------------------------------------------- //
// Site B: new portal record, stack frame 0xf0
// ------------------------------------------------------------------------- //

pub const HOOK_B: usize = 0x1402FA102;
pub const RESUME_B: usize = 0x1402FA108;
/// Same as the resume (see [`SKIP_A`]).
pub const SKIP_B: usize = RESUME_B;
pub const LEN_SLOT_B: usize = 0xF0;

// ------------------------------------------------------------------------- //
// Site C: portal preview skips a Hall destination
// ------------------------------------------------------------------------- //

/// `cmp dword ptr [rcx], 0x6c6c6168` in `sub_1404825e0` (portal use/preview).
///
/// The client never peeks the built-in Hall from Home (0 `home -> hall` peeks
/// across all captures): for `len == 4 && key == "hall"` it takes the
/// no-image branch, so the aperture shows its own Hall template.  Our server
/// already answers `peek_realm {"kind":"hall"}` with OUR Hub page
/// (`docs/protocol/PROTOCOL.md`, "Real Hall peek"), which is how older builds
/// showed our map.  This hook keeps the key `hall` but falls through to the
/// normal preview path, so the client sends the peek and the aperture shows
/// our deck.  The Home's own Hall exit is unaffected (it is the same world).
pub const HOOK_C: usize = 0x1404835B1;
pub const RESUME_C: usize = 0x1404835B7;
/// The fall-through the `je` skips to: the ordinary (non-Hall) preview path.
pub const SKIP_C: usize = 0x1404835BD;
/// The displaced `cmp dword ptr [rcx], 0x6c6c6168`.
pub const ORIGINAL_C: &[u8] = &[0x81, 0x39, 0x68, 0x61, 0x6c, 0x6c];

// ------------------------------------------------------------------------- //
// Build 2301 constants
// ------------------------------------------------------------------------- //
//
// The client struct grew: the realm discriminant is 0xB510.  Both record
// sites stay inside the same portal-block function (the 2103 A/B relation),
// and their length words are 0x640 (A) / 0x140 (B); the client pointer is
// still at [rsp+0x40] (proven by `mov rbx,[rsp+0x40]` before the call at
// 0x1402FB7FD and the loop's `mov rbp,[rsp+0x40]`).

pub const REALM_OFFSET_2301: usize = 0xB510;
pub const CLIENT_SLOT_2301: usize = 0x40;
pub const HOOK_A_2301: usize = 0x1402FB77C;
pub const RESUME_A_2301: usize = 0x1402FB782;
pub const LEN_SLOT_A_2301: usize = 0x640;
pub const HOOK_B_2301: usize = 0x1402F8EE2;
pub const RESUME_B_2301: usize = 0x1402F8EE8;
pub const LEN_SLOT_B_2301: usize = 0x140;
pub const HOOK_C_2301: usize = 0x140481D83;
pub const RESUME_C_2301: usize = 0x140481D89;
pub const SKIP_C_2301: usize = 0x140481D8F;

// ------------------------------------------------------------------------- //
// Build 2801 constants
// ------------------------------------------------------------------------- //
//
// The 2801 portal-block function is 0x140381500..0x14038de29.  The client
// argument (`rcx`, moved to `rdi` at 0x140381572) is stored at [rsp+0x40] by
// `mov qword ptr [rsp+0x40], rdi` at 0x14038169d - the only store to that
// slot in the function - and every later read of it (e.g. `mov rdi,
// [rsp+0x40]` right before record_a at 0x14038cc85, `mov rax, [rsp+0x40];
// mov rax, [rax+0x920]` after it) treats it as the client.  The realm
// discriminant is 0x40D0.  record_a is the higher of the two new-record
// stores with its length word at [rsp+0x7a0] (2301: 0x640); record_b is the
// lower one with [rsp+0x140] (2301: 0x140).  The preview hook is in the
// 2801 twin of 2301 0x140481d83 (function 0x1402987c0..0x140299e1c), right
// after the resolver call 0x140257d40 at 0x1402989fc: `cmp qword [rsp+0x220],
// 4; jne; mov rcx, [rsp+0x218]; cmp dword [rcx], 'hall'; je 0x1402991ec`.

pub const REALM_OFFSET_2801: usize = 0x40D0;
pub const CLIENT_SLOT_2801: usize = 0x40;
pub const HOOK_A_2801: usize = 0x14038CC91;
pub const RESUME_A_2801: usize = 0x14038CC97;
pub const LEN_SLOT_A_2801: usize = 0x7A0;
pub const HOOK_B_2801: usize = 0x140389D92;
pub const RESUME_B_2801: usize = 0x140389D98;
pub const LEN_SLOT_B_2801: usize = 0x140;
pub const HOOK_C_2801: usize = 0x140298A14;
pub const RESUME_C_2801: usize = 0x140298A1A;
pub const SKIP_C_2801: usize = 0x140298A20;

#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_A_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_RECORD_A_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_B_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_RECORD_B_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_PREVIEW_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_PREVIEW_2801: AtomicU64 = AtomicU64::new(0);

/// Shared body for the two 2801 record sites: client at `[rsp+0x40]`, realm
/// at `client+0x40d0`.
unsafe fn record_handler_2801(ctx: *mut JmpContext) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_SLOT_2801) as *const u64) as *mut u8;
    let buf = state.rax as *mut u8;
    if client.is_null() || buf.is_null() {
        return ACTION_CONTINUE;
    }
    if core::ptr::read_unaligned(client.add(REALM_OFFSET_2801).cast::<u32>()) != HOME_REALM {
        return ACTION_CONTINUE;
    }
    write_hub(buf);
    ACTION_SKIP
}

/// Mid-function handler at [`HOOK_A_2801`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_a_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler_2801(ctx)
}

/// Mid-function handler at [`HOOK_B_2801`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_b_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler_2801(ctx)
}

/// Mid-function handler at [`HOOK_C_2801`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_preview_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    if preview_should_fall_through((*ctx).rcx as *const u8) {
        ACTION_SKIP
    } else {
        ACTION_CONTINUE
    }
}

#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_A_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_RECORD_A_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_B_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_RECORD_B_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_PREVIEW_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_PREVIEW_2301: AtomicU64 = AtomicU64::new(0);

/// Shared body for the two 2301 record sites: client at `[rsp+0x40]`.
unsafe fn record_handler_2301(ctx: *mut JmpContext) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_SLOT_2301) as *const u64) as *mut u8;
    let buf = state.rax as *mut u8;
    if client.is_null() || buf.is_null() {
        return ACTION_CONTINUE;
    }
    if core::ptr::read_unaligned(client.add(REALM_OFFSET_2301).cast::<u32>()) != HOME_REALM {
        return ACTION_CONTINUE;
    }
    write_hub(buf);
    ACTION_SKIP
}

/// Mid-function handler at [`HOOK_A_2301`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_a_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler_2301(ctx)
}

/// Mid-function handler at [`HOOK_B_2301`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_b_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler_2301(ctx)
}

/// Mid-function handler at [`HOOK_C_2301`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_preview_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    if preview_should_fall_through((*ctx).rcx as *const u8) {
        ACTION_SKIP
    } else {
        ACTION_CONTINUE
    }
}

#[inline]
unsafe fn realm_kind(client: *mut u8) -> u32 {
    core::ptr::read_unaligned(client.add(REALM_OFFSET).cast::<u32>())
}

/// Rewrite the just-allocated 4-byte key buffer to `"zhub"`.
///
/// # Safety
/// `buf` must point to at least 4 writable bytes.
#[inline]
unsafe fn write_hub(buf: *mut u8) {
    core::ptr::write_unaligned(buf.cast::<u32>(), ZHUB_KEY);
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

/// Shared body for the two record sites: client at `[rsp+CLIENT_SLOT]`.
/// The length store at the resume still runs (both keys are 4 bytes).
unsafe fn record_handler(ctx: *mut JmpContext) -> u32 {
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
    ACTION_SKIP
}

/// Mid-function handler at [`HOOK_A`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_a(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler(ctx)
}

/// Mid-function handler at [`HOOK_B`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_record_b(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    record_handler(ctx)
}

#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PORTAL_PREVIEW: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_HUB_PORTAL_PREVIEW: AtomicU64 = AtomicU64::new(0);

/// Whether the preview site must treat `key` as an ordinary destination.
///
/// The caller already tested `len == 4`; a `hall` key is the one the original
/// branch skips.  Keeping the key unchanged lets the server answer the peek
/// with our Hub page for the Hall alias.
///
/// # Safety
/// `key` must be null or point to 4 readable bytes.
pub unsafe fn preview_should_fall_through(key: *const u8) -> bool {
    !key.is_null() && core::ptr::read_unaligned(key.cast::<u32>()) == HALL_KEY
}

/// Mid-function handler at [`HOOK_C`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_portal_preview(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    if preview_should_fall_through((*ctx).rcx as *const u8) {
        ACTION_SKIP
    } else {
        ACTION_CONTINUE
    }
}

// ------------------------------------------------------------------------- //
// Differential seam
// ------------------------------------------------------------------------- //

/// What one hook run left behind.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct DestOutcome {
    /// The first 8 bytes of the key buffer ("hall" or "zhub").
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
}

/// Differential seam for `_re/native_checks/hub_portal.py`.
///
/// Builds the hook-site state (a frame with the client at `[rsp+0x40]`,
/// `rax` = a 4-byte key buffer), runs the real handler and reports the buffer,
/// the length word and the chosen exit.  On CONTINUE the seam replays the
/// displaced `mov [rax], "hall"` like the continuation sled would; the resumed
/// length store (4) runs on both paths, exactly like the game.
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
        _ => return 0,
    };
    if action == ACTION_SKIP {
        out.action = 1;
    } else {
        // The sled replays `mov [rax], "hall"`.
        core::ptr::write_unaligned(buf.cast::<u32>(), HALL_KEY);
    }
    // The resumed length store (4) runs on both paths: "zhub" is as long as
    // "hall", so skipping the displaced store is enough.
    core::ptr::write_unaligned((frame as usize + len_slot) as *mut u64, 4);
    let len = core::ptr::read_unaligned((frame as usize + len_slot) as *const u64);
    for index in 0..4 {
        out.realm[index] = *buf.add(index);
    }
    out.len = len;
    out.action
}

/// 2301 differential seam: the record sites with their 2301 length words.
///
/// # Safety
/// As for [`pebble_test_hub_portal_dest`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_hub_portal_dest_2301(
    client: *mut u8,
    site: u32,
    out: *mut DestOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = DestOutcome::default();
    static mut KEY_BUF: [u8; 4] = [0; 4];
    static mut FRAME: [u8; 0x800] = [0; 0x800];
    let buf = core::ptr::addr_of_mut!(KEY_BUF) as *mut u8;
    let frame = core::ptr::addr_of_mut!(FRAME) as *mut u8;
    core::ptr::write_bytes(frame, 0, 0x800);
    core::ptr::write_unaligned((frame as usize + CLIENT_SLOT_2301) as *mut u64,
                               client as u64);
    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = buf as u64;
    ctx.rsp = frame as u64;
    let (action, len_slot) = match site {
        0 => (pebble_handler_hub_portal_record_a_2301(&mut ctx, core::ptr::null_mut()),
              LEN_SLOT_A_2301),
        1 => (pebble_handler_hub_portal_record_b_2301(&mut ctx, core::ptr::null_mut()),
              LEN_SLOT_B_2301),
        _ => return 0,
    };
    if action == ACTION_SKIP {
        out.action = 1;
    } else {
        core::ptr::write_unaligned(buf.cast::<u32>(), HALL_KEY);
    }
    core::ptr::write_unaligned((frame as usize + len_slot) as *mut u64, 4);
    out.len = core::ptr::read_unaligned((frame as usize + len_slot) as *const u64);
    for index in 0..4 {
        out.realm[index] = *buf.add(index);
    }
    out.action
}

/// 2801 differential seam: the record sites with their 2801 length words and
/// the 2801 realm offset.
///
/// # Safety
/// As for [`pebble_test_hub_portal_dest`]; `client` must point to at least
/// `REALM_OFFSET_2801 + 4` bytes.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_hub_portal_dest_2801(
    client: *mut u8,
    site: u32,
    out: *mut DestOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = DestOutcome::default();
    static mut KEY_BUF_2801: [u8; 4] = [0; 4];
    static mut FRAME_2801: [u8; 0x800] = [0; 0x800];
    let buf = core::ptr::addr_of_mut!(KEY_BUF_2801) as *mut u8;
    let frame = core::ptr::addr_of_mut!(FRAME_2801) as *mut u8;
    core::ptr::write_bytes(frame, 0, 0x800);
    core::ptr::write_unaligned((frame as usize + CLIENT_SLOT_2801) as *mut u64,
                               client as u64);
    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = buf as u64;
    ctx.rsp = frame as u64;
    let (action, len_slot) = match site {
        0 => (pebble_handler_hub_portal_record_a_2801(&mut ctx, core::ptr::null_mut()),
              LEN_SLOT_A_2801),
        1 => (pebble_handler_hub_portal_record_b_2801(&mut ctx, core::ptr::null_mut()),
              LEN_SLOT_B_2801),
        _ => return 0,
    };
    if action == ACTION_SKIP {
        out.action = 1;
    } else {
        core::ptr::write_unaligned(buf.cast::<u32>(), HALL_KEY);
    }
    core::ptr::write_unaligned((frame as usize + len_slot) as *mut u64, 4);
    out.len = core::ptr::read_unaligned((frame as usize + len_slot) as *const u64);
    for index in 0..4 {
        out.realm[index] = *buf.add(index);
    }
    out.action
}

/// Differential seam for the preview site: report the action for one key.
///
/// `out` receives 0 (continue: replay the compare, the `je` runs) or 1 (skip:
/// fall through as a non-Hall destination).  Returns the same value.
///
/// # Safety
/// `key` must be null or point to 4 readable bytes, `out` to a writable u32.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_hub_portal_preview(
    key: *const u8,
    out: *mut u32,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let action = if preview_should_fall_through(key) { 1 } else { 0 };
    *out = action;
    action
}

// ------------------------------------------------------------------------- //
// Registration
// ------------------------------------------------------------------------- //

extern "C" {
    fn pebble_tramp_hub_portal_record_a();
    fn pebble_tramp_hub_portal_record_b();
    fn pebble_tramp_hub_portal_preview();
}

#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_A: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_a;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_B: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_b;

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

#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_PREVIEW: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_preview;

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_preview,
    pebble_handler_hub_portal_preview,
    PEBBLE_ORIGINAL_HUB_PORTAL_PREVIEW,
    PEBBLE_SKIP_HUB_PORTAL_PREVIEW
);

extern "C" {
    fn pebble_tramp_hub_portal_record_a_2301();
    fn pebble_tramp_hub_portal_record_b_2301();
    fn pebble_tramp_hub_portal_preview_2301();
}

#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_A_2301: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_a_2301;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_B_2301: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_b_2301;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_PREVIEW_2301: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_preview_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_record_a_2301,
    pebble_handler_hub_portal_record_a_2301,
    PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_A_2301,
    PEBBLE_SKIP_HUB_PORTAL_RECORD_A_2301
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_record_b_2301,
    pebble_handler_hub_portal_record_b_2301,
    PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_B_2301,
    PEBBLE_SKIP_HUB_PORTAL_RECORD_B_2301
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_preview_2301,
    pebble_handler_hub_portal_preview_2301,
    PEBBLE_ORIGINAL_HUB_PORTAL_PREVIEW_2301,
    PEBBLE_SKIP_HUB_PORTAL_PREVIEW_2301
);

extern "C" {
    fn pebble_tramp_hub_portal_record_a_2801();
    fn pebble_tramp_hub_portal_record_b_2801();
    fn pebble_tramp_hub_portal_preview_2801();
}

#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_A_2801: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_a_2801;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_RECORD_B_2801: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_record_b_2801;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PORTAL_PREVIEW_2801: unsafe extern "C" fn() =
    pebble_tramp_hub_portal_preview_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_record_a_2801,
    pebble_handler_hub_portal_record_a_2801,
    PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_A_2801,
    PEBBLE_SKIP_HUB_PORTAL_RECORD_A_2801
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_record_b_2801,
    pebble_handler_hub_portal_record_b_2801,
    PEBBLE_ORIGINAL_HUB_PORTAL_RECORD_B_2801,
    PEBBLE_SKIP_HUB_PORTAL_RECORD_B_2801
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_hub_portal_preview_2801,
    pebble_handler_hub_portal_preview_2801,
    PEBBLE_ORIGINAL_HUB_PORTAL_PREVIEW_2801,
    PEBBLE_SKIP_HUB_PORTAL_PREVIEW_2801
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
            id: "hub_portal.preview_hall",
            mod_name: MOD_NAME,
            hook_va: HOOK_C,
            original: ORIGINAL_C,
            entry: Entry::Jmp { resume: RESUME_C, skip: SKIP_C },
            trampoline_export: "PEBBLE_TRAMP_HUB_PORTAL_PREVIEW",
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
    fn home_portal_defaults_to_zhub_at_both_record_sites() {
        for site in [Site::RecordA, Site::RecordB] {
            let out = run(&mut client(HOME_REALM), site);
            assert_eq!(&out.realm[..4], b"zhub", "{site:?}");
            assert_eq!(out.len, 4, "{site:?}");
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
        assert_eq!(rva(RESUME_A), 0x2FC928);
        assert_eq!(rva(RESUME_B), 0x2FA108);
        assert_eq!(IMAGE_BASE + 0x2FA102, HOOK_B);
        // Every site displaces the same 6-byte store.
        assert_eq!(ORIGINAL.len(), 6);
        assert_eq!(HALL_KEY.to_le_bytes(), *b"hall");
        assert_eq!(ZHUB_KEY.to_le_bytes(), *b"zhub");
        // Both keys are 4 bytes: the resumed length store still fits.
        assert_eq!(ZHUB_KEY.to_le_bytes().len(), HALL_KEY.to_le_bytes().len());
        // The skip target is the length store's own address.
        assert_eq!(SKIP_A, RESUME_A);
        assert_eq!(SKIP_B, RESUME_B);
    }

    #[test]
    fn documented_2301_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_A_2301), 0x2FB77C);
        assert_eq!(rva(HOOK_B_2301), 0x2F8EE2);
        assert_eq!(rva(HOOK_C_2301), 0x481D83);
        assert_eq!(IMAGE_BASE + 0x2FB77C, HOOK_A_2301);
        assert_eq!(HOOK_A_2301 + ORIGINAL.len(), RESUME_A_2301);
        assert_eq!(HOOK_B_2301 + ORIGINAL.len(), RESUME_B_2301);
        assert_eq!(HOOK_C_2301 + ORIGINAL_C.len(), RESUME_C_2301);
        // The preview's skip is the `je` fall-through.
        assert_eq!(SKIP_C_2301, RESUME_C_2301 + 6);
        assert_eq!(REALM_OFFSET_2301, 0xB510);
        assert_eq!(CLIENT_SLOT_2301, 0x40);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_A_2801), 0x38CC91);
        assert_eq!(rva(HOOK_B_2801), 0x389D92);
        assert_eq!(rva(HOOK_C_2801), 0x298A14);
        assert_eq!(IMAGE_BASE + 0x38CC91, HOOK_A_2801);
        assert_eq!(HOOK_A_2801 + ORIGINAL.len(), RESUME_A_2801);
        assert_eq!(HOOK_B_2801 + ORIGINAL.len(), RESUME_B_2801);
        assert_eq!(HOOK_C_2801 + ORIGINAL_C.len(), RESUME_C_2801);
        // The preview's skip is the `je` fall-through.
        assert_eq!(SKIP_C_2801, RESUME_C_2801 + 6);
        assert_eq!(REALM_OFFSET_2801, 0x40D0);
        assert_eq!(CLIENT_SLOT_2801, 0x40);
        assert_eq!(LEN_SLOT_A_2801, 0x7A0);
        assert_eq!(LEN_SLOT_B_2801, 0x140);
    }

    #[test]
    fn the_2801_seam_uses_the_2801_realm_offset() {
        let mut data = vec![0u8; REALM_OFFSET_2801 + 4];
        data[REALM_OFFSET_2801..REALM_OFFSET_2801 + 4]
            .copy_from_slice(&(HOME_REALM as u32).to_le_bytes());
        for site in [0u32, 1] {
            let mut out = DestOutcome::default();
            unsafe {
                pebble_test_hub_portal_dest_2801(data.as_mut_ptr(), site, &mut out);
            }
            assert_eq!(&out.realm[..4], b"zhub", "site {site}");
            assert_eq!(out.len, 4, "site {site}");
            assert_eq!(out.action, 1, "site {site}");
        }
        data[REALM_OFFSET_2801..REALM_OFFSET_2801 + 4]
            .copy_from_slice(&(HALL as u32).to_le_bytes());
        let mut out = DestOutcome::default();
        unsafe {
            pebble_test_hub_portal_dest_2801(data.as_mut_ptr(), 0, &mut out);
        }
        assert_eq!(&out.realm[..4], b"hall");
        assert_eq!(out.action, 0);
    }

    #[test]
    fn registry_describes_three_hooks() {
        let hooks = registry();
        assert_eq!(hooks.len(), 3);
        assert_eq!(hooks[0].id, "hub_portal.record_a");
        assert_eq!(hooks[0].entry,
                   Entry::Jmp { resume: RESUME_A, skip: SKIP_A });
        assert_eq!(hooks[1].id, "hub_portal.record_b");
        assert_eq!(hooks[1].entry,
                   Entry::Jmp { resume: RESUME_B, skip: SKIP_B });
        assert_eq!(hooks[2].id, "hub_portal.preview_hall");
        assert_eq!(hooks[2].entry,
                   Entry::Jmp { resume: RESUME_C, skip: SKIP_C });
        for hook in &hooks[..2] {
            assert_eq!(hook.original, ORIGINAL);
        }
        for hook in hooks {
            assert!(hook.exclude_patches.is_empty());
        }
    }

    #[test]
    fn preview_falls_through_only_for_the_hall_key() {
        assert!(unsafe { preview_should_fall_through(b"hall".as_ptr()) });
        assert!(!unsafe { preview_should_fall_through(b"zhub".as_ptr()) });
        assert!(!unsafe { preview_should_fall_through(b"book".as_ptr()) });
        assert!(!unsafe { preview_should_fall_through(core::ptr::null()) });
        // The seam reports the same decision as the action.
        let mut out = 0u32;
        assert_eq!(unsafe { pebble_test_hub_portal_preview(b"hall".as_ptr(), &mut out) }, 1);
        assert_eq!(out, 1);
        assert_eq!(unsafe { pebble_test_hub_portal_preview(b"zhub".as_ptr(), &mut out) }, 0);
        assert_eq!(out, 0);
    }

    #[test]
    fn preview_site_displaces_the_hall_compare() {
        use crate::game::rva;
        assert_eq!(rva(HOOK_C), 0x4835B1);
        assert_eq!(HOOK_C + ORIGINAL_C.len(), RESUME_C);
        assert_eq!(ORIGINAL_C, &[0x81, 0x39, 0x68, 0x61, 0x6c, 0x6c]);
        // The skip target is the fall-through after the `je`.
        assert_eq!(SKIP_C, 0x1404835BD);
    }
}
