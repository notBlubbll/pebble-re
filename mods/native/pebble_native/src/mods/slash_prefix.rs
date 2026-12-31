//! slash-prefix: two of the three real hook sites of the 1602 `/` prefix mod
//! (`mods/clientside/src/slash_prefix_1207.py`), ported 1:1 from its assembly
//! stubs.
//!
//! The Python mod is a woven web of caves: only three of its patches are hook
//! sites into the game - the main chat rewrite (`HOOK 0x14003FB58`), the
//! `//replace|copy|paste` router (`REPLACE_HOOK 0x1400416A9`) and the per-tick
//! `/hub` snap (`TICK_HOOK 0x1402D92B9`). Every other stub (spawn, gold, clear,
//! WorldEdit, trampoline, helper) is cave code reached by jumps from those three
//! sites. This module ports the two that stand alone:
//!
//! * [`ROUTER_HOOK`] - the `//replace`/`//copy`/`//paste` router. It reads the
//!   shifted text (`r15`, length `rdi`), matches the token case-insensitively,
//!   and either rewrites the first byte to `.` and jumps to the chat path, or
//!   replays the displaced `mov rcx, [rsp+0x70]` and resumes.
//! * [`TICK_HOOK`] - the bounded Hall-spawn snap. It shares the Python helper's
//!   data (Hall spawn, pending counter, Hub flag byte at fixed image-base VAs)
//!   exactly like `god_mode.damage` reads the chat stub's flag, so the Python
//!   chat stub keeps owning that state while this hook runs natively.
//!
//! The main chat hook stays in Python: it is all-or-nothing over *all* eight
//! stubs plus the shared helper state, and the `//` WorldEdit routing is a
//! launch mode (local vs server) that the launcher selects per preset. Porting
//! it means simultaneously porting every cave it jumps to (and the tick, which
//! owns the same state), which cannot be verified in game on this machine (no
//! 1602 client is present). See `docs/tooling/NATIVE_MODS.md`.
//!
//! Build 2103 gets its own handler variants ([`ROUTER_HOOK_2103`],
//! [`TICK_HOOK_2103`]) because the displaced instructions and the client-struct
//! offsets differ; `manifest/slash_prefix-2103.json` overrides the base
//! manifest for that build. The 2103 tick shares the Python helper data block
//! (the `/hub` arm and guard still live in the chat stub) and supersedes the
//! tick-hook patch plus the four helper pieces that hold only tick code, which
//! frees those cave slots.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "slash-prefix";

// ------------------------------------------------------------------------- //
// //replace | //copy | //paste router
// ------------------------------------------------------------------------- //

pub const ROUTER_HOOK_ID: &str = "slash_prefix.router";

/// `mov rcx, [rsp+0x70]` - the displaced instruction before the slash
/// dispatcher.
pub const ROUTER_HOOK: usize = 0x1400416A9;
pub const ROUTER_ORIGINAL: &[u8] = &[0x48, 0x8B, 0x4C, 0x24, 0x70];
/// First instruction after the displaced load.
pub const ROUTER_RESUME: usize = 0x1400416AE;
/// The chat path the hit case jumps to (the `summon_1602` hook site).
pub const CHAT_PATH: usize = 0x14003FB7C;
/// `[rsp+0x70]` is loaded into rcx by the displaced instruction.
pub const CLIENT_STACK_OFFSET: usize = 0x70;

/// What the router does with one (already single-slash) line.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Route {
    /// Not a WorldEdit token: replay the displaced load and resume.
    Resume,
    /// A `replace`/`copy`/`paste` token: rewrite the leading `/` to `.` and go
    /// to the chat path. `boundary` is the byte after the token that selected
    /// the hit (NUL, space or tab), the value the stub leaves in `eax`.
    Chat { boundary: u8 },
}

/// Read the byte at `index` like the stub's unchecked `movzx eax, byte
/// [r15+rax]`: past the end of the text the chat buffer holds its NUL
/// terminator, which is what the stub reads there.
#[inline]
fn byte_at(line: &[u8], index: usize) -> u8 {
    if index < line.len() { line[index] } else { 0 }
}

/// The router decision, transcribed from `make_replace_stub` (local routing).
///
/// The token compare folds the input with `| 0x20` before comparing, so it is
/// case-insensitive on the input and exact on the table.
pub fn route(line: &[u8]) -> Route {
    route_with(line, true)
}

/// [`route`] with the token boundary check optional.
///
/// The canonical 1602 stub checks that the token is followed by NUL, space or
/// tab. The per-build chain variants (`_make_router_2001` /
/// `_make_router_2103`) dropped that check to fit their cave - on 2103 the
/// router stub slot is exactly full (0x8F) - so the installed 2103 stub would
/// route `/copyx` to the chat path. The native 2103 handler restores the
/// canonical check ([`route`], `require_boundary = true`); the parameter stays
/// so the differential check can still model the installed stub.
pub fn route_with(line: &[u8], require_boundary: bool) -> Route {
    if line.len() < 5 {
        return Route::Resume;
    }
    let head = u32::from_le_bytes([line[0], line[1], line[2], line[3]]) | 0x2020_2020;
    let (index, tail_matches) = if head == u32::from_le_bytes(*b"/cop") {
        (5, (line[4] | 0x20) == b'y')
    } else if head == u32::from_le_bytes(*b"/pas") {
        (6, line.len() >= 6
            && (u16::from_le_bytes([line[4], line[5]]) | 0x2020)
                == u16::from_le_bytes(*b"te"))
    } else if head == u32::from_le_bytes(*b"/rep") {
        (8, line.len() >= 8
            && (u32::from_le_bytes([line[4], line[5], line[6], line[7]]) | 0x2020_2020)
                == u32::from_le_bytes(*b"lace"))
    } else {
        return Route::Resume;
    };
    if !tail_matches {
        return Route::Resume;
    }
    let byte = byte_at(line, index);
    if !require_boundary || byte == 0 || byte == b' ' || byte == b'\t' {
        Route::Chat { boundary: byte }
    } else {
        Route::Resume
    }
}

/// Observable result of one router seam run, mirrored field by field by the
/// assembly oracle in `_re/native_checks/slash_prefix.py`.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct RouterOutcome {
    /// 0 = resume, 1 = chat path.
    pub path: u32,
    /// `rcx` at the continuation (the displaced load's value on every path).
    pub rcx: u64,
    /// `rax` on the hit path (the boundary byte).
    pub rax: u64,
}

/// Differential seam for `_re/native_checks/slash_prefix.py`: the same
/// [`route`] the handler runs, writing the `.` rewrite into `text` on a hit.
///
/// Returns `out.path`.
///
/// # Safety
/// `text` must point to `len` writable bytes followed by at least one readable
/// terminator byte, and `out` to a writable [`RouterOutcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_router(
    text: *mut u8,
    len: usize,
    rcx_in: u64,
    out: *mut RouterOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = RouterOutcome::default();
    out.rcx = rcx_in;
    if text.is_null() {
        return 0;
    }
    let line = core::slice::from_raw_parts(text, len);
    match route(line) {
        Route::Resume => out.path = 0,
        Route::Chat { boundary } => {
            *text = b'.';
            out.path = 1;
            out.rax = u64::from(boundary);
        }
    }
    out.path
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written default, handler-selected on a hit).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_ROUTER: AtomicU64 = AtomicU64::new(0);

/// Mid-function handler at [`ROUTER_HOOK`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_router(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let text = state.r15 as *mut u8;
    if text.is_null() {
        return ACTION_CONTINUE;
    }
    let line = core::slice::from_raw_parts(text, state.rdi as usize);
    match route(line) {
        Route::Resume => ACTION_CONTINUE,
        Route::Chat { boundary } => {
            let target = game::va(CHAT_PATH) as u64;
            if target == 0 {
                return ACTION_CONTINUE; // fail closed: never jump to a null target
            }
            *text = b'.';
            state.rcx = core::ptr::read_unaligned(
                (state.rsp as usize + CLIENT_STACK_OFFSET) as *const u64);
            state.rax = u64::from(boundary);
            PEBBLE_SKIP_SLASH_PREFIX_ROUTER.store(target, Ordering::Relaxed);
            ACTION_SKIP
        }
    }
}

// ------------------------------------------------------------------------- //
// /hub | /hall Hall-spawn snap (tick)
// ------------------------------------------------------------------------- //

pub const TICK_HOOK_ID: &str = "slash_prefix.tick";

/// `lea rcx, [rsp+0x290]` - the displaced instruction.
pub const TICK_HOOK: usize = 0x1402D92B9;
pub const TICK_ORIGINAL: &[u8] = &[0x48, 0x8D, 0x8C, 0x24, 0x90, 0x02, 0x00, 0x00];
pub const TICK_RESUME: usize = 0x1402D92C1;

/// The Python helper cave: its data is shared with this hook.
pub const HELPER: usize = 0x142B8EC60;
/// Hall spawn point (three f32) in the helper data.
pub const HALL_SPAWN_OFFSET: usize = 0x300;
/// Pending snap counter (word).
pub const PENDING_OFFSET: usize = 0x310;
/// Hub flag byte: 0 outside the Hall, 1 our Hub, 2 the real Hall.
pub const HUB_FLAG_OFFSET: usize = 0x312;

/// Client realm discriminant (`cmp dword [rsi+0x8570], 1`).
pub const REALM_OFFSET: usize = 0x8570;
pub const HALL_REALM: u32 = 1;
pub const POSITION_OFFSET: usize = 0x14550;
pub const PREVIOUS_OFFSET: usize = 0x1455C;
pub const VELOCITY_OFFSET: usize = 0x14568;
pub const YAW_OFFSET: usize = 0x14574;
pub const PITCH_OFFSET: usize = 0x14578;

/// Facing the snap restores: yaw +pi/2 (the stub writes `0x3fc90fdb`), pitch 0.
pub const SNAP_YAW: f32 = f32::from_bits(0x3FC9_0FDB);
pub const SNAP_PITCH: f32 = 0.0;

/// The client-struct and helper-data offsets one build's snap works on.
///
/// The snap logic is identical on every build; only where it reads and writes
/// moves (the client struct grew, and the helper data block sits in another
/// cave), so it is a per-build table instead of a second transcription.
#[derive(Clone, Copy)]
pub struct TickLayout {
    pub realm: usize,
    pub position: usize,
    pub previous: usize,
    pub velocity: usize,
    pub yaw: usize,
    pub pitch: usize,
    pub hall_spawn: usize,
    pub pending: usize,
    pub hub_flag: usize,
    /// `String` pointer/length of the current realm key, when this build
    /// knows them: used to recognise the Hub DIMENSION (`kind == 2`, key
    /// `hub`) so the guard and the flag work there too. `None` keeps the
    /// historical Hall-only behaviour exactly (1602).
    pub realm_key: Option<(usize, usize)>,
}

/// 1602: helper cave data at `HELPER + 0x300`.
pub const TICK_LAYOUT_1602: TickLayout = TickLayout {
    realm: REALM_OFFSET,
    position: POSITION_OFFSET,
    previous: PREVIOUS_OFFSET,
    velocity: VELOCITY_OFFSET,
    yaw: YAW_OFFSET,
    pitch: PITCH_OFFSET,
    hall_spawn: HALL_SPAWN_OFFSET,
    pending: PENDING_OFFSET,
    hub_flag: HUB_FLAG_OFFSET,
    realm_key: None,
};

/// 2103: the helper data block starts at `HELPER_DATA_2103` (spawn +0x00,
/// pending +0x0C, Hub flag +0x0E) and the client block moved.
pub const TICK_LAYOUT_2103: TickLayout = TickLayout {
    realm: REALM_OFFSET_2103,
    position: POSITION_OFFSET_2103,
    previous: PREVIOUS_OFFSET_2103,
    velocity: VELOCITY_OFFSET_2103,
    yaw: YAW_OFFSET_2103,
    pitch: PITCH_OFFSET_2103,
    hall_spawn: HALL_SPAWN_OFFSET_2103,
    pending: PENDING_OFFSET_2103,
    hub_flag: HUB_FLAG_OFFSET_2103,
    realm_key: Some((REALM_KEY_PTR_2103, REALM_KEY_LEN_2103)),
};

/// Whether the current realm is the Hub DIMENSION (`kind == Dimension`,
/// key `hub`), for a layout that carries the realm-key offsets.
///
/// # Safety
/// `client` must point to the mapped client struct and `layout` be this
/// build's table.
unsafe fn in_hub_dimension(client: *mut u8, layout: &TickLayout) -> bool {
    let Some((ptr_offset, len_offset)) = layout.realm_key else {
        return false;
    };
    let len = core::ptr::read_unaligned(client.add(len_offset).cast::<usize>());
    if len != HUB_DIMENSION_KEY.len() {
        return false;
    }
    let ptr = core::ptr::read_unaligned(client.add(ptr_offset).cast::<usize>())
        as *const u8;
    if ptr.is_null() {
        return false;
    }
    core::slice::from_raw_parts(ptr, len) == HUB_DIMENSION_KEY
}

/// The per-tick snap, transcribed from the tick code of
/// `slash_prefix_1207`'s helper (offset `TICK_OFFSET`), for one build layout.
///
/// `client` is the client struct; `helper` is the Python helper/data block
/// base. The Python chat path owns the arm/guard state, so this reads and
/// writes exactly the same words it does. In the Hub dimension (2103 layout)
/// the flag is set to 1, and an armed pending counter (a `/hub` typed outside
/// the Hub) snaps once to the Hub arrival point and is drained; the guard then
/// answers `Already in the Hub.` for any later `/hub`.
///
/// # Safety
/// `client` and `helper` must point to the mapped client struct and helper
/// data of the running client.
pub unsafe fn tick_with(client: *mut u8, helper: *mut u8, layout: &TickLayout) {
    if client.is_null() || helper.is_null() {
        return;
    }
    let pending = helper.add(layout.pending) as *mut u16;
    let flag = helper.add(layout.hub_flag);
    let spawn = helper.add(layout.hall_spawn);
    let realm = core::ptr::read_unaligned(client.add(layout.realm).cast::<u32>());
    // A one-shot snap a native mod requested (crate::position_snap): performed
    // here, where the /hub snap writes - never on the requester's own thread,
    // the message loop. OUR Hub is what the flag below means by it: the Hall
    // alias or the hidden Hub dimension.
    if let Some((pose, hub_only)) = crate::position_snap::take() {
        let in_hub = realm == HALL_REALM || (realm == DIMENSION_REALM && in_hub_dimension(client, layout));
        if !hub_only || in_hub {
            write_pose(client, pose.x, pose.y, pose.z, pose.yaw, pose.pitch, layout);
            crate::position_snap::note_done();
        } else {
            crate::position_snap::note_skipped();
        }
    }
    if realm == DIMENSION_REALM && in_hub_dimension(client, layout) {
        // The Hub as a dimension: the guard and the flag treat it as OUR Hub.
        // An armed /hub (the pending counter, set outside the Hub) snaps ONCE
        // to the Hub arrival point - the same pose as the Hall snap - and is
        // drained; inside the Hub the guard forwards /hub without arming, so
        // an in-Hub switch never snaps.
        *flag = 1;
        if *pending != 0 {
            *pending = 0;
            snap_to_spawn(client, spawn, layout);
        }
        return;
    }
    if realm != HALL_REALM {
        *flag = 0;
        return;
    }
    if *flag == 0 {
        *flag = 1;
    }
    if *pending == 0 {
        return;
    }
    *pending = pending.read().wrapping_sub(1);
    let position = client.add(layout.position);
    let same_xy = core::ptr::read_unaligned(position.cast::<u64>())
        == core::ptr::read_unaligned(spawn.cast::<u64>());
    let same_z = core::ptr::read_unaligned(position.add(8).cast::<u32>())
        == core::ptr::read_unaligned(spawn.add(8).cast::<u32>());
    if same_xy && same_z {
        return;
    }
    *pending = 0;
    snap_to_spawn(client, spawn, layout);
}

/// Write the Hall-spawn pose: position and previous = spawn, velocity zero,
/// yaw [`SNAP_YAW`], pitch [`SNAP_PITCH`].
///
/// # Safety
/// `client` must point to the mapped client struct, `spawn` to three readable
/// `f32`, and `layout` be this build's table.
unsafe fn snap_to_spawn(client: *mut u8, spawn: *mut u8, layout: &TickLayout) {
    let mut values = [0.0f32; 3];
    for (index, value) in values.iter_mut().enumerate() {
        *value = core::ptr::read_unaligned(spawn.cast::<f32>().add(index));
    }
    write_pose(client, values[0], values[1], values[2], SNAP_YAW, SNAP_PITCH, layout);
}

/// Write a pose: position and previous = `(x, y, z)`, velocity zero, the yaw
/// and pitch given. The `/hub` snap and every requested one-shot snap
/// (`crate::position_snap`) go through here.
///
/// # Safety
/// `client` must point to the mapped client struct and `layout` be this
/// build's table.
unsafe fn write_pose(client: *mut u8, x: f32, y: f32, z: f32, yaw: f32, pitch: f32, layout: &TickLayout) {
    let values = [x, y, z];
    for base in [client.add(layout.position), client.add(layout.previous)] {
        for (index, value) in values.iter().enumerate() {
            core::ptr::write_unaligned(base.cast::<f32>().add(index), *value);
        }
    }
    let velocity = client.add(layout.velocity).cast::<f32>();
    for index in 0..3 {
        core::ptr::write_unaligned(velocity.add(index), 0.0);
    }
    core::ptr::write_unaligned(client.add(layout.yaw).cast::<f32>(), yaw);
    core::ptr::write_unaligned(client.add(layout.pitch).cast::<f32>(), pitch);
}

/// The 1602 snap (the base table).
///
/// # Safety
/// As [`tick_with`].
pub unsafe fn tick(client: *mut u8, helper: *mut u8) {
    tick_with(client, helper, &TICK_LAYOUT_1602)
}

/// Differential seam for `_re/native_checks/slash_prefix.py`: run one [`tick`].
///
/// # Safety
/// `client` and `helper` as for [`tick`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_tick(
    client: *mut u8,
    helper: *mut u8,
) -> u32 {
    if client.is_null() || helper.is_null() {
        return 0;
    }
    tick(client, helper);
    1
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_TICK: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (unused: the tick always continues, but the entry shape
/// requires it).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_TICK: AtomicU64 = AtomicU64::new(0);

/// Mid-function handler at [`TICK_HOOK`] (`rsi` is the client there).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_tick(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let client = (*ctx).rsi as *mut u8;
    let helper = game::va(HELPER);
    if client.is_null() || helper.is_null() {
        return ACTION_CONTINUE;
    }
    tick(client, helper);
    ACTION_CONTINUE
}

// ------------------------------------------------------------------------- //
// build 2103
// ------------------------------------------------------------------------- //
//
// Same two hook sites as 1602, at the 2103 addresses (the 2001 chain shifted
// by -0xA20, plus the client-struct moves of `docs/builds/2103/commands-anchors.md`).
// The 2103 constants live in their own handlers rather than in slots: the
// router's displaced instruction is a different pair of `mov`s, so the two
// builds do not share a handler body. `manifest/slash_prefix-2103.json`
// overrides the base manifest for this build.

pub const ROUTER_HOOK_2103: usize = 0x14007898B;
/// `mov rsi, rax; mov rdi, rdx` - the displaced instruction pair.
pub const ROUTER_ORIGINAL_2103: &[u8] = &[0x48, 0x89, 0xC6, 0x48, 0x89, 0xD7];
pub const ROUTER_RESUME_2103: usize = 0x140078991;
/// The chat path a hit jumps to (the god-mode chat hook site).
pub const CHAT_PATH_2103: usize = 0x140078A46;

pub const TICK_HOOK_2103: usize = 0x1403434EF;
/// `mov rcx, [r15+0xd6f0]` - the displaced instruction.
pub const TICK_ORIGINAL_2103: &[u8] = &[0x49, 0x8B, 0x8F, 0xF0, 0xD6, 0x00, 0x00];
pub const TICK_RESUME_2103: usize = 0x1403434F6;

/// The helper data block (Hall spawn, pending snap, Hub flag, messages) in the
/// `.rdata` padding; the Python chat stub owns it and this hook shares it.
pub const HELPER_DATA_2103: usize = 0x142EC541C;
pub const HALL_SPAWN_OFFSET_2103: usize = 0x00;
pub const PENDING_OFFSET_2103: usize = 0x0C;
pub const HUB_FLAG_OFFSET_2103: usize = 0x0E;

pub const REALM_OFFSET_2103: usize = 0x6D00;
/// Current realm key `String` (Vec layout `cap +0x00, ptr +0x08, len +0x10`:
/// `[client+0x6D10]` pointer, `[client+0x6D18]` length - the AI's own
/// `.creative-test:` comparison at `0x1402FB4D0` reads exactly this pair).
pub const REALM_KEY_PTR_2103: usize = 0x6D10;
pub const REALM_KEY_LEN_2103: usize = 0x6D18;
/// `Realm::Home { owner }`.
pub const HOME_REALM: u32 = 0;
/// `Realm::Dimension { key }`.
pub const DIMENSION_REALM: u32 = 2;
/// Our Hub dimension's key on the server. `zhub`, not `hub`: the realm-key
/// normaliser folds a key of exactly `hub` into `hall`.
pub const HUB_DIMENSION_KEY: &[u8] = b"zhub";
pub const POSITION_OFFSET_2103: usize = 0x19D3C;
pub const PREVIOUS_OFFSET_2103: usize = 0x19D48;
pub const VELOCITY_OFFSET_2103: usize = 0x19D54;
pub const YAW_OFFSET_2103: usize = 0x19D60;
pub const PITCH_OFFSET_2103: usize = 0x19D64;

/// Upper bound for the chat line handed to `slice::from_raw_parts`: the router
/// reads at most 8 bytes, and a real chat line is far shorter, so this only
/// keeps a garbage length from forming an invalid slice.
const MAX_LINE: usize = 0x10000;

/// The 2103 router decision, observable at the two exits.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct RouterOutcome2103 {
    /// 0 = resumed at `ROUTER_RESUME_2103`, 1 = skipped to the chat path.
    pub path: u32,
    pub rax: u64,
    pub rsi: u64,
    pub rdi: u64,
    /// The skip slot after the run (the launcher's chat-path target).
    pub slot: u64,
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER_2103: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written from `skip_va`, read by the handler).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2103: AtomicU64 = AtomicU64::new(0);

/// The live chat-path target: the launcher's skip slot when written (the same
/// image-base VA under ASLR), else resolved from the module base.
fn chat_target_2103() -> u64 {
    let slot = PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2103.load(Ordering::Relaxed);
    if slot != 0 {
        return slot;
    }
    game::va(CHAT_PATH_2103) as u64
}

/// Mid-function handler at [`ROUTER_HOOK_2103`].
///
/// At this site the text pointer is `rax` and the length `rdx`: the displaced
/// `mov rsi, rax; mov rdi, rdx` is what publishes them to the chain (unlike
/// 1602, where the text is already in `r15`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_router_2103(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let text = state.rax as *mut u8;
    if text.is_null() {
        return ACTION_CONTINUE;
    }
    let len = (state.rdx as usize).min(MAX_LINE);
    let line = core::slice::from_raw_parts(text, len);
    match route(line) {
        Route::Resume => {
            // The stub's trailing `mov rax, rsi` (rsi was just replayed from
            // rax, so rax is the text pointer at the resume).
            state.rax = text as u64;
            ACTION_CONTINUE
        }
        Route::Chat { boundary } => {
            let target = chat_target_2103();
            if target == 0 {
                return ACTION_CONTINUE; // fail closed: never jump to a null target
            }
            *text = b'.';
            state.rsi = state.rax; // replayed `mov rsi, rax`
            state.rdi = state.rdx; // replayed `mov rdi, rdx`
            state.rax = u64::from(boundary);
            PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2103.store(target, Ordering::Relaxed);
            ACTION_SKIP
        }
    }
}

/// Differential seam for `_re/native_checks/slash_prefix.py` (build 2103).
///
/// Seeds the hook-site state (`rax` = text, `rdx` = len, `rsi`), pre-writes the
/// skip slot with `target` (the launcher's job), runs the real handler and
/// reports the state at the exit the handler chose; for the continue path it
/// also models the continuation sled's replay of the two displaced `mov`s.
///
/// # Safety
/// `text` must point to `len` readable bytes, `out` to a writable outcome.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_router_2103(
    text: *mut u8,
    len: usize,
    rsi_in: u64,
    target: u64,
    out: *mut RouterOutcome2103,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = RouterOutcome2103::default();
    if text.is_null() {
        return 0;
    }
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2103.store(target, Ordering::Relaxed);
    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = text as u64;
    ctx.rdx = len as u64;
    ctx.rsi = rsi_in;
    let action = pebble_handler_slash_prefix_router_2103(
        &mut ctx, core::ptr::null_mut());
    out.path = u32::from(action == ACTION_SKIP);
    out.rax = ctx.rax;
    out.slot = PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2103.load(Ordering::Relaxed);
    if action == ACTION_SKIP {
        out.rsi = ctx.rsi;
        out.rdi = ctx.rdi;
    } else {
        // The sled replays `mov rsi, rax; mov rdi, rdx` before the resume.
        out.rsi = ctx.rax;
        out.rdi = ctx.rdx;
    }
    out.path
}

/// Differential seam for the 2301 router (same shape as the 2103 one).
///
/// # Safety
/// `text` must point to `len` readable bytes, `out` to a writable outcome.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_router_2301(
    text: *mut u8,
    len: usize,
    rsi_in: u64,
    target: u64,
    out: *mut RouterOutcome2103,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = RouterOutcome2103::default();
    if text.is_null() {
        return 0;
    }
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2301.store(target, Ordering::Relaxed);
    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = text as u64;
    ctx.rdx = len as u64;
    ctx.rsi = rsi_in;
    let action = pebble_handler_slash_prefix_router_2301(
        &mut ctx, core::ptr::null_mut());
    out.path = u32::from(action == ACTION_SKIP);
    out.rax = ctx.rax;
    out.slot = PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2301.load(Ordering::Relaxed);
    if action == ACTION_SKIP {
        out.rsi = ctx.rsi;
        out.rdi = ctx.rdi;
    } else {
        out.rsi = ctx.rax;
        out.rdi = ctx.rdx;
    }
    out.path
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_TICK_2103: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (unused: the tick always continues, but the entry shape
/// requires it).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_TICK_2103: AtomicU64 = AtomicU64::new(0);

/// Differential seam for the 2103 tick: run one snap.
///
/// # Safety
/// `client` and `helper` must point to mapped client struct / helper data.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_tick_2103(
    client: *mut u8,
    helper: *mut u8,
) -> u32 {
    if client.is_null() || helper.is_null() {
        return 0;
    }
    tick_with(client, helper, &TICK_LAYOUT_2103);
    1
}

/// Mid-function handler at [`TICK_HOOK_2103`] (`r15` is the client there).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_tick_2103(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let client = (*ctx).r15 as *mut u8;
    let helper = game::va(HELPER_DATA_2103);
    if client.is_null() || helper.is_null() {
        return ACTION_CONTINUE;
    }
    tick_with(client, helper, &TICK_LAYOUT_2103);
    ACTION_CONTINUE
}

// ------------------------------------------------------------------------- //
// build 2301
// ------------------------------------------------------------------------- //
//
// Same two hook sites, moved again. The displaced router pair is byte-identical
// to 2103; the tick load's client field changed (`[r15+0x1950]`). The helper
// data block is at rdata_padding + 0x70 with the 2001 internal layout
// (hall_spawn +0x00, pending +0x0C, hub flag +0x0E).
// `manifest/slash_prefix-2301.json` overrides the base manifest for this build.

pub const ROUTER_HOOK_2301: usize = 0x140078F0B;
/// `mov rsi, rax; mov rdi, rdx` - the displaced instruction pair.
pub const ROUTER_ORIGINAL_2301: &[u8] = &[0x48, 0x89, 0xC6, 0x48, 0x89, 0xD7];
pub const ROUTER_RESUME_2301: usize = 0x140078F11;
/// The chat path a hit jumps to (the god-mode chat hook site).
pub const CHAT_PATH_2301: usize = 0x140078FC6;

pub const TICK_HOOK_2301: usize = 0x14034281F;
/// `mov rcx, [r15+0x1950]` - the displaced instruction.
pub const TICK_ORIGINAL_2301: &[u8] = &[0x49, 0x8B, 0x8F, 0x50, 0x19, 0x00, 0x00];
pub const TICK_RESUME_2301: usize = 0x140342826;

/// The helper data block in the `.rdata` padding; the Python chat stub owns it
/// and this hook shares it (`_H2301_DATA = _H2001_DATA` in
/// `slash_prefix_1207.py`).
pub const HELPER_DATA_2301: usize = 0x142E39324;
pub const HALL_SPAWN_OFFSET_2301: usize = 0x00;
pub const PENDING_OFFSET_2301: usize = 0x0C;
pub const HUB_FLAG_OFFSET_2301: usize = 0x0E;

pub const REALM_OFFSET_2301: usize = 0xB510;
/// Current realm key `String` pointer/length (`[client+0xB520]`/`[client+0xB528]`).
pub const REALM_KEY_PTR_2301: usize = 0xB520;
pub const REALM_KEY_LEN_2301: usize = 0xB528;
pub const POSITION_OFFSET_2301: usize = 0x19EF4;
pub const PREVIOUS_OFFSET_2301: usize = 0x19F00;
pub const VELOCITY_OFFSET_2301: usize = 0x19F0C;
pub const YAW_OFFSET_2301: usize = 0x19F18;
pub const PITCH_OFFSET_2301: usize = 0x19F1C;

pub const TICK_LAYOUT_2301: TickLayout = TickLayout {
    realm: REALM_OFFSET_2301,
    position: POSITION_OFFSET_2301,
    previous: PREVIOUS_OFFSET_2301,
    velocity: VELOCITY_OFFSET_2301,
    yaw: YAW_OFFSET_2301,
    pitch: PITCH_OFFSET_2301,
    hall_spawn: HALL_SPAWN_OFFSET_2301,
    pending: PENDING_OFFSET_2301,
    hub_flag: HUB_FLAG_OFFSET_2301,
    realm_key: Some((REALM_KEY_PTR_2301, REALM_KEY_LEN_2301)),
};

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER_2301: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written from `skip_va`, read by the handler).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2301: AtomicU64 = AtomicU64::new(0);

fn chat_target_2301() -> u64 {
    let slot = PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2301.load(Ordering::Relaxed);
    if slot != 0 {
        return slot;
    }
    game::va(CHAT_PATH_2301) as u64
}

/// Mid-function handler at [`ROUTER_HOOK_2301`] (same shape as 2103).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_router_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let text = state.rax as *mut u8;
    if text.is_null() {
        return ACTION_CONTINUE;
    }
    let len = (state.rdx as usize).min(MAX_LINE);
    let line = core::slice::from_raw_parts(text, len);
    match route(line) {
        Route::Resume => {
            state.rax = text as u64;
            ACTION_CONTINUE
        }
        Route::Chat { boundary } => {
            let target = chat_target_2301();
            if target == 0 {
                return ACTION_CONTINUE;
            }
            *text = b'.';
            state.rsi = state.rax;
            state.rdi = state.rdx;
            state.rax = u64::from(boundary);
            PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2301.store(target, Ordering::Relaxed);
            ACTION_SKIP
        }
    }
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_TICK_2301: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (unused: the tick always continues).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_TICK_2301: AtomicU64 = AtomicU64::new(0);

/// Differential seam for the 2301 tick: run one snap.
///
/// # Safety
/// `client` and `helper` must point to mapped client struct / helper data.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_tick_2301(
    client: *mut u8,
    helper: *mut u8,
) -> u32 {
    if client.is_null() || helper.is_null() {
        return 0;
    }
    tick_with(client, helper, &TICK_LAYOUT_2301);
    1
}

/// Mid-function handler at [`TICK_HOOK_2301`] (`r15` is the client there).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_tick_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let client = (*ctx).r15 as *mut u8;
    let helper = game::va(HELPER_DATA_2301);
    if client.is_null() || helper.is_null() {
        return ACTION_CONTINUE;
    }
    tick_with(client, helper, &TICK_LAYOUT_2301);
    ACTION_CONTINUE
}

// ------------------------------------------------------------------------- //
// build 2801
// ------------------------------------------------------------------------- //
//
// Same two hook sites, moved again. The displaced router pair is byte-identical
// to 2301; the tick load's client field changed (`[r15+0x19b48]`, 2301
// `[r15+0x1950]`). The helper data block is at rdata_padding + 0x70
// (`0x14372DECC`) with the 2001 internal layout (hall_spawn +0x00, pending
// +0x0C, hub flag +0x0E). `manifest/slash_prefix-2801.json` overrides the
// base manifest for this build.

pub const ROUTER_HOOK_2801: usize = 0x14008A3AB;
/// `mov rsi, rax; mov rdi, rdx` - the displaced instruction pair.
pub const ROUTER_ORIGINAL_2801: &[u8] = &[0x48, 0x89, 0xC6, 0x48, 0x89, 0xD7];
pub const ROUTER_RESUME_2801: usize = 0x14008A3B1;
/// The chat path a hit jumps to (the god-mode chat hook site).
pub const CHAT_PATH_2801: usize = 0x14008A466;

pub const TICK_HOOK_2801: usize = 0x1403E629D;
/// `mov rcx, [r15+0x19b48]` - the displaced instruction.
pub const TICK_ORIGINAL_2801: &[u8] = &[0x49, 0x8B, 0x8F, 0x48, 0x9B, 0x01, 0x00];
pub const TICK_RESUME_2801: usize = 0x1403E62A4;

/// The helper data block in the `.rdata` padding; the Python chat stub owns it
/// and this hook shares it (`_H2801_DATA = _H2001_DATA` in
/// `slash_prefix_1207.py`).
pub const HELPER_DATA_2801: usize = 0x14372DECC;
pub const HALL_SPAWN_OFFSET_2801: usize = 0x00;
pub const PENDING_OFFSET_2801: usize = 0x0C;
pub const HUB_FLAG_OFFSET_2801: usize = 0x0E;

pub const REALM_OFFSET_2801: usize = 0x40D0;
/// Current realm key `String` pointer/length (`[client+0x40E0]`/`[client+0x40E8]`).
pub const REALM_KEY_PTR_2801: usize = 0x40E0;
pub const REALM_KEY_LEN_2801: usize = 0x40E8;
pub const POSITION_OFFSET_2801: usize = 0x1BC50;
pub const PREVIOUS_OFFSET_2801: usize = 0x1BC5C;
pub const VELOCITY_OFFSET_2801: usize = 0x1BC68;
pub const YAW_OFFSET_2801: usize = 0x1BC74;
pub const PITCH_OFFSET_2801: usize = 0x1BC78;

pub const TICK_LAYOUT_2801: TickLayout = TickLayout {
    realm: REALM_OFFSET_2801,
    position: POSITION_OFFSET_2801,
    previous: PREVIOUS_OFFSET_2801,
    velocity: VELOCITY_OFFSET_2801,
    yaw: YAW_OFFSET_2801,
    pitch: PITCH_OFFSET_2801,
    hall_spawn: HALL_SPAWN_OFFSET_2801,
    pending: PENDING_OFFSET_2801,
    hub_flag: HUB_FLAG_OFFSET_2801,
    realm_key: Some((REALM_KEY_PTR_2801, REALM_KEY_LEN_2801)),
};

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER_2801: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written from `skip_va`, read by the handler).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2801: AtomicU64 = AtomicU64::new(0);

fn chat_target_2801() -> u64 {
    let slot = PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2801.load(Ordering::Relaxed);
    if slot != 0 {
        return slot;
    }
    game::va(CHAT_PATH_2801) as u64
}

/// Mid-function handler at [`ROUTER_HOOK_2801`] (same shape as 2301).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_router_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    let text = state.rax as *mut u8;
    if text.is_null() {
        return ACTION_CONTINUE;
    }
    let len = (state.rdx as usize).min(MAX_LINE);
    let line = core::slice::from_raw_parts(text, len);
    match route(line) {
        Route::Resume => {
            state.rax = text as u64;
            ACTION_CONTINUE
        }
        Route::Chat { boundary } => {
            let target = chat_target_2801();
            if target == 0 {
                return ACTION_CONTINUE;
            }
            *text = b'.';
            state.rsi = state.rax;
            state.rdi = state.rdx;
            state.rax = u64::from(boundary);
            PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2801.store(target, Ordering::Relaxed);
            ACTION_SKIP
        }
    }
}

/// Differential seam for the 2801 router (same shape as the 2301 one).
///
/// # Safety
/// `text` must point to `len` readable bytes, `out` to a writable outcome.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_router_2801(
    text: *mut u8,
    len: usize,
    rsi_in: u64,
    target: u64,
    out: *mut RouterOutcome2103,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = RouterOutcome2103::default();
    if text.is_null() {
        return 0;
    }
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2801.store(target, Ordering::Relaxed);
    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = text as u64;
    ctx.rdx = len as u64;
    ctx.rsi = rsi_in;
    let action = pebble_handler_slash_prefix_router_2801(
        &mut ctx, core::ptr::null_mut());
    out.path = u32::from(action == ACTION_SKIP);
    out.rax = ctx.rax;
    out.slot = PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2801.load(Ordering::Relaxed);
    if action == ACTION_SKIP {
        out.rsi = ctx.rsi;
        out.rdi = ctx.rdi;
    } else {
        out.rsi = ctx.rax;
        out.rdi = ctx.rdx;
    }
    out.path
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SLASH_PREFIX_TICK_2801: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (unused: the tick always continues).
#[no_mangle]
pub static PEBBLE_SKIP_SLASH_PREFIX_TICK_2801: AtomicU64 = AtomicU64::new(0);

/// Differential seam for the 2801 tick: run one snap.
///
/// # Safety
/// `client` and `helper` must point to mapped client struct / helper data.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_slash_prefix_tick_2801(
    client: *mut u8,
    helper: *mut u8,
) -> u32 {
    if client.is_null() || helper.is_null() {
        return 0;
    }
    tick_with(client, helper, &TICK_LAYOUT_2801);
    1
}

/// Mid-function handler at [`TICK_HOOK_2801`] (`r15` is the client there).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_slash_prefix_tick_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let client = (*ctx).r15 as *mut u8;
    let helper = game::va(HELPER_DATA_2801);
    if client.is_null() || helper.is_null() {
        return ACTION_CONTINUE;
    }
    tick_with(client, helper, &TICK_LAYOUT_2801);
    ACTION_CONTINUE
}

// ------------------------------------------------------------------------- //
// Registration
// ------------------------------------------------------------------------- //

extern "C" {
    fn pebble_tramp_slash_prefix_router();
    fn pebble_tramp_slash_prefix_tick();
    fn pebble_tramp_slash_prefix_router_2103();
    fn pebble_tramp_slash_prefix_tick_2103();
    fn pebble_tramp_slash_prefix_router_2301();
    fn pebble_tramp_slash_prefix_tick_2301();
    fn pebble_tramp_slash_prefix_router_2801();
    fn pebble_tramp_slash_prefix_tick_2801();
}

#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_ROUTER: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_router;
#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_TICK: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_tick;
#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_ROUTER_2103: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_router_2103;
#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_TICK_2103: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_tick_2103;

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_router,
    pebble_handler_slash_prefix_router,
    PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER,
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_tick,
    pebble_handler_slash_prefix_tick,
    PEBBLE_ORIGINAL_SLASH_PREFIX_TICK,
    PEBBLE_SKIP_SLASH_PREFIX_TICK
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_router_2103,
    pebble_handler_slash_prefix_router_2103,
    PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER_2103,
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2103
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_tick_2103,
    pebble_handler_slash_prefix_tick_2103,
    PEBBLE_ORIGINAL_SLASH_PREFIX_TICK_2103,
    PEBBLE_SKIP_SLASH_PREFIX_TICK_2103
);

#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_ROUTER_2301: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_router_2301;
#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_TICK_2301: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_tick_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_router_2301,
    pebble_handler_slash_prefix_router_2301,
    PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER_2301,
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2301
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_tick_2301,
    pebble_handler_slash_prefix_tick_2301,
    PEBBLE_ORIGINAL_SLASH_PREFIX_TICK_2301,
    PEBBLE_SKIP_SLASH_PREFIX_TICK_2301
);

#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_ROUTER_2801: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_router_2801;
#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_TICK_2801: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_tick_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_router_2801,
    pebble_handler_slash_prefix_router_2801,
    PEBBLE_ORIGINAL_SLASH_PREFIX_ROUTER_2801,
    PEBBLE_SKIP_SLASH_PREFIX_ROUTER_2801
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_slash_prefix_tick_2801,
    pebble_handler_slash_prefix_tick_2801,
    PEBBLE_ORIGINAL_SLASH_PREFIX_TICK_2801,
    PEBBLE_SKIP_SLASH_PREFIX_TICK_2801
);

pub fn registry() -> Vec<Hook> {
    vec![
        Hook {
            id: ROUTER_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: ROUTER_HOOK,
            original: ROUTER_ORIGINAL,
            entry: Entry::Jmp { resume: ROUTER_RESUME, skip: CHAT_PATH },
            trampoline_export: "PEBBLE_TRAMP_SLASH_PREFIX_ROUTER",
            exclude_patches: &[
                ("slash-prefix", "slash-we-replace"),
                ("slash-prefix", "slash-we-replace-hook"),
            ],
        },
        Hook {
            id: TICK_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: TICK_HOOK,
            original: TICK_ORIGINAL,
            entry: Entry::Jmp { resume: TICK_RESUME, skip: TICK_RESUME },
            trampoline_export: "PEBBLE_TRAMP_SLASH_PREFIX_TICK",
            exclude_patches: &[("slash-prefix", "tick-hook")],
        },
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    // --- router --------------------------------------------------------- //

    fn chat(boundary: u8) -> Route {
        Route::Chat { boundary }
    }

    #[test]
    fn router_routes_replace_copy_paste() {
        assert_eq!(route(b"/replace stone"), chat(b' '));
        assert_eq!(route(b"/REPLACE"), chat(0));
        assert_eq!(route(b"/copy"), chat(0));
        assert_eq!(route(b"/COPY 1 2 3"), chat(b' '));
        assert_eq!(route(b"/paste -a"), chat(b' '));
        assert_eq!(route(b"/PASTE"), chat(0));
        assert_eq!(route(b"/copy\tx"), chat(b'\t'));
    }

    #[test]
    fn router_leaves_other_commands_alone() {
        for line in [&b"/replacex"[..], b"/replace-me", b"/copyx", b"/copy-me",
                     b"/pasted", b"/paste-me", b"/cop", b"/pas", b"/set stone",
                     b"/pos10", b"/foo", b"/undone", b"", b"/"] {
            assert_eq!(route(line), Route::Resume, "{line:?}");
        }
    }

    #[test]
    fn router_boundary_past_the_end_reads_the_terminator() {
        // "//copy" shifted is "/copy" (len 5): the stub reads [r15+5], the NUL.
        assert_eq!(route(b"/copy"), chat(0));
        // Same overread for /paste and /replace.
        assert_eq!(route(b"/paste"), chat(0));
        assert_eq!(route(b"/replace"), chat(0));
    }

    #[test]
    fn router_seam_rewrites_and_reports() {
        let mut line = *b"/copy 1";
        let mut out = RouterOutcome::default();
        let path = unsafe {
            pebble_test_slash_prefix_router(line.as_mut_ptr(), line.len(), 0x1234,
                                            &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(line[0], b'.');
        assert_eq!(out.rcx, 0x1234);
        assert_eq!(out.rax, u64::from(b' '));

        let mut miss = *b"/foo";
        let mut out = RouterOutcome::default();
        let path = unsafe {
            pebble_test_slash_prefix_router(miss.as_mut_ptr(), miss.len(), 0x99,
                                            &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(miss, *b"/foo");
        assert_eq!(out.rcx, 0x99);
        assert_eq!(out.rax, 0);
    }

    #[test]
    fn router_seam_fails_closed_on_null_pointers() {
        let mut out = RouterOutcome::default();
        assert_eq!(unsafe {
            pebble_test_slash_prefix_router(core::ptr::null_mut(), 4, 0, &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_slash_prefix_router(b"/copy".as_ptr() as *mut u8, 5, 0,
                                            core::ptr::null_mut())
        }, 0);
    }

    // --- tick ----------------------------------------------------------- //

    const CLIENT_SIZE: usize = PITCH_OFFSET + 4;
    const HELPER_SIZE: usize = HUB_FLAG_OFFSET + 1;

    struct Fixture {
        client: Vec<u8>,
        helper: Vec<u8>,
    }

    impl Fixture {
        fn new(realm: u32, position: [f32; 3], pending: u16, flag: u8) -> Self {
            let mut client = vec![0u8; CLIENT_SIZE];
            let mut helper = vec![0u8; HELPER_SIZE];
            client[REALM_OFFSET..REALM_OFFSET + 4].copy_from_slice(&realm.to_le_bytes());
            for (index, value) in position.iter().enumerate() {
                let at = POSITION_OFFSET + index * 4;
                client[at..at + 4].copy_from_slice(&value.to_le_bytes());
            }
            helper[PENDING_OFFSET..PENDING_OFFSET + 2].copy_from_slice(&pending.to_le_bytes());
            helper[HUB_FLAG_OFFSET] = flag;
            for (index, value) in [70.7053f32, 65.0, 64.4698].iter().enumerate() {
                let at = HALL_SPAWN_OFFSET + index * 4;
                helper[at..at + 4].copy_from_slice(&value.to_le_bytes());
            }
            Fixture { client, helper }
        }

        fn run(&mut self) {
            unsafe { tick(self.client.as_mut_ptr(), self.helper.as_mut_ptr()) }
        }

        fn pending(&self) -> u16 {
            u16::from_le_bytes([self.helper[PENDING_OFFSET], self.helper[PENDING_OFFSET + 1]])
        }

        fn flag(&self) -> u8 {
            self.helper[HUB_FLAG_OFFSET]
        }

        fn f32_at(&self, offset: usize) -> f32 {
            f32::from_le_bytes(self.client[offset..offset + 4].try_into().unwrap())
        }
    }

    #[test]
    fn tick_snaps_once_then_disarms() {
        let mut fixture = Fixture::new(1, [1.0, 2.0, 3.0], 5, 0);
        fixture.run();
        assert!((fixture.f32_at(POSITION_OFFSET) - 70.7053).abs() < 1e-3);
        assert_eq!(fixture.f32_at(YAW_OFFSET), SNAP_YAW);
        assert_eq!(fixture.f32_at(PITCH_OFFSET), SNAP_PITCH);
        assert_eq!(fixture.flag(), 1);
        assert_eq!(fixture.pending(), 0);
        // A later tick must not touch the player.
        let yaw = fixture.f32_at(YAW_OFFSET);
        fixture.client[POSITION_OFFSET..POSITION_OFFSET + 4]
            .copy_from_slice(&9.0f32.to_le_bytes());
        fixture.run();
        assert_eq!(fixture.f32_at(POSITION_OFFSET), 9.0);
        assert_eq!(fixture.f32_at(YAW_OFFSET), yaw);
    }

    #[test]
    fn tick_counter_drains_when_already_on_the_spawn() {
        let mut fixture = Fixture::new(1, [70.7053, 65.0, 64.4698], 3, 0);
        for expected in [2u16, 1, 0] {
            fixture.run();
            assert_eq!(fixture.pending(), expected);
        }
        // Expired: stepping away no longer snaps.
        fixture.client[POSITION_OFFSET..POSITION_OFFSET + 4]
            .copy_from_slice(&1.0f32.to_le_bytes());
        fixture.run();
        assert_eq!(fixture.f32_at(POSITION_OFFSET), 1.0);
    }

    #[test]
    fn tick_flag_tracks_the_realm() {
        let mut fixture = Fixture::new(0, [1.0, 2.0, 3.0], 5, 2);
        fixture.run();
        assert_eq!(fixture.flag(), 0);
        assert_eq!(fixture.pending(), 5);

        let mut hall = Fixture::new(1, [1.0, 2.0, 3.0], 0, 2);
        hall.run();
        // The /hall marker survives ticks while the counter is idle.
        assert_eq!(hall.flag(), 2);

        let mut entry = Fixture::new(1, [1.0, 2.0, 3.0], 0, 0);
        entry.run();
        // A Hall entry without a command (portal) counts as our Hub.
        assert_eq!(entry.flag(), 1);
    }

    #[test]
    fn tick_leaves_other_realms_alone() {
        let mut fixture = Fixture::new(0, [1.0, 2.0, 3.0], 5, 0);
        fixture.run();
        assert_eq!(fixture.pending(), 5);
        assert_eq!(fixture.f32_at(POSITION_OFFSET), 1.0);
    }

    /// A one-shot snap a native mod requested (crate::position_snap) is
    /// written where the /hub snap writes - in OUR Hub (the Hall alias) - and
    /// a Hub-only request is spent unread in any other realm.
    #[test]
    fn a_requested_snap_is_written_in_the_hall_and_refused_elsewhere() {
        use crate::position_snap::{pending, request, take, Pose};
        while take().is_some() {}
        let arena = Pose { x: 15.5, y: 65.0, z: 112.5, yaw: 0.25, pitch: 0.5 };

        let mut hall = Fixture::new(HALL_REALM, [1.0, 2.0, 3.0], 0, 0);
        request(arena, true);
        hall.run();
        assert_eq!(hall.f32_at(POSITION_OFFSET), 15.5);
        assert_eq!(hall.f32_at(POSITION_OFFSET + 4), 65.0);
        assert_eq!(hall.f32_at(POSITION_OFFSET + 8), 112.5);
        assert_eq!(hall.f32_at(PREVIOUS_OFFSET), 15.5);
        assert_eq!(hall.f32_at(VELOCITY_OFFSET), 0.0);
        assert_eq!(hall.f32_at(YAW_OFFSET), 0.25);
        assert_eq!(hall.f32_at(PITCH_OFFSET), 0.5);
        assert!(!pending());

        let mut away = Fixture::new(0, [1.0, 2.0, 3.0], 0, 0);
        request(arena, true);
        away.run();
        assert_eq!(away.f32_at(POSITION_OFFSET), 1.0);
        assert!(!pending());
    }

    #[test]
    fn documented_addresses_match_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(ROUTER_HOOK), 0x416A9);
        assert_eq!(rva(ROUTER_RESUME), 0x416AE);
        assert_eq!(rva(CHAT_PATH), 0x3FB7C);
        assert_eq!(rva(TICK_HOOK), 0x2D92B9);
        assert_eq!(rva(TICK_RESUME), 0x2D92C1);
        assert_eq!(rva(HELPER), 0x2B8EC60);
        assert_eq!(IMAGE_BASE + 0x416A9, ROUTER_HOOK);
        // `mov rcx, [rsp+0x70]` is 5 bytes; the resume is right after it.
        assert_eq!(ROUTER_ORIGINAL.len(), 5);
        assert_eq!(ROUTER_RESUME, ROUTER_HOOK + ROUTER_ORIGINAL.len());
        // `lea rcx, [rsp+0x290]` is 8 bytes.
        assert_eq!(TICK_ORIGINAL.len(), 8);
        assert_eq!(TICK_RESUME, TICK_HOOK + TICK_ORIGINAL.len());
    }

    #[test]
    fn registry_describes_both_hooks() {
        let hooks = registry();
        assert_eq!(hooks.len(), 2);
        assert_eq!(hooks[0].id, ROUTER_HOOK_ID);
        assert_eq!(hooks[0].entry,
                   Entry::Jmp { resume: ROUTER_RESUME, skip: CHAT_PATH });
        assert_eq!(hooks[0].exclude_patches,
                   &[("slash-prefix", "slash-we-replace"),
                     ("slash-prefix", "slash-we-replace-hook")]);
        assert_eq!(hooks[1].id, TICK_HOOK_ID);
        assert_eq!(hooks[1].entry,
                   Entry::Jmp { resume: TICK_RESUME, skip: TICK_RESUME });
        assert_eq!(hooks[1].exclude_patches, &[("slash-prefix", "tick-hook")]);
    }

    // --- build 2103 ------------------------------------------------------ //

    #[test]
    fn documented_2301_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(ROUTER_HOOK_2301), 0x78F0B);
        assert_eq!(rva(ROUTER_RESUME_2301), 0x78F11);
        assert_eq!(rva(CHAT_PATH_2301), 0x78FC6);
        assert_eq!(rva(TICK_HOOK_2301), 0x34281F);
        assert_eq!(rva(TICK_RESUME_2301), 0x342826);
        assert_eq!(rva(HELPER_DATA_2301), 0x2E39324);
        assert_eq!(IMAGE_BASE + 0x78F0B, ROUTER_HOOK_2301);
        assert_eq!(ROUTER_ORIGINAL_2301.len(), 6);
        assert_eq!(ROUTER_RESUME_2301, ROUTER_HOOK_2301 + ROUTER_ORIGINAL_2301.len());
        assert_eq!(TICK_ORIGINAL_2301.len(), 7);
        assert_eq!(TICK_RESUME_2301, TICK_HOOK_2301 + TICK_ORIGINAL_2301.len());
        assert_ne!(TICK_LAYOUT_2301.position, TICK_LAYOUT_2103.position);
        assert_ne!(TICK_LAYOUT_2301.realm, TICK_LAYOUT_2103.realm);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(ROUTER_HOOK_2801), 0x8A3AB);
        assert_eq!(rva(ROUTER_RESUME_2801), 0x8A3B1);
        assert_eq!(rva(CHAT_PATH_2801), 0x8A466);
        assert_eq!(rva(TICK_HOOK_2801), 0x3E629D);
        assert_eq!(rva(TICK_RESUME_2801), 0x3E62A4);
        assert_eq!(rva(HELPER_DATA_2801), 0x372DECC);
        assert_eq!(IMAGE_BASE + 0x8A3AB, ROUTER_HOOK_2801);
        assert_eq!(ROUTER_ORIGINAL_2801.len(), 6);
        assert_eq!(ROUTER_RESUME_2801, ROUTER_HOOK_2801 + ROUTER_ORIGINAL_2801.len());
        assert_eq!(TICK_ORIGINAL_2801.len(), 7);
        assert_eq!(TICK_RESUME_2801, TICK_HOOK_2801 + TICK_ORIGINAL_2801.len());
        // The 2801 layout is its own table, not the 2301 one.
        assert_ne!(TICK_LAYOUT_2801.position, TICK_LAYOUT_2301.position);
        assert_ne!(TICK_LAYOUT_2801.realm, TICK_LAYOUT_2301.realm);
        assert_ne!(TICK_LAYOUT_2801.velocity, TICK_LAYOUT_2301.velocity);
        assert_eq!(TICK_LAYOUT_2801.realm_key,
                   Some((REALM_KEY_PTR_2801, REALM_KEY_LEN_2801)));
    }

    #[test]
    fn documented_2103_addresses_match_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(ROUTER_HOOK_2103), 0x7898B);
        assert_eq!(rva(ROUTER_RESUME_2103), 0x78991);
        assert_eq!(rva(CHAT_PATH_2103), 0x78A46);
        assert_eq!(rva(TICK_HOOK_2103), 0x3434EF);
        assert_eq!(rva(TICK_RESUME_2103), 0x3434F6);
        assert_eq!(rva(HELPER_DATA_2103), 0x2EC541C);
        assert_eq!(IMAGE_BASE + 0x7898B, ROUTER_HOOK_2103);
        // `mov rsi, rax; mov rdi, rdx` is 6 bytes; `mov rcx, [r15+0xd6f0]` 7.
        assert_eq!(ROUTER_ORIGINAL_2103.len(), 6);
        assert_eq!(ROUTER_RESUME_2103, ROUTER_HOOK_2103 + ROUTER_ORIGINAL_2103.len());
        assert_eq!(TICK_ORIGINAL_2103.len(), 7);
        assert_eq!(TICK_RESUME_2103, TICK_HOOK_2103 + TICK_ORIGINAL_2103.len());
        // The 2103 layout is a different table, not the 1602 one.
        assert_ne!(POSITION_OFFSET_2103, POSITION_OFFSET);
        assert_ne!(REALM_OFFSET_2103, REALM_OFFSET);
        assert_ne!(PENDING_OFFSET_2103, PENDING_OFFSET);
    }

    #[test]
    fn router_2103_seam_skips_or_replays() {
        // The installed 2103 stub has no token boundary check (its cave is
        // exactly full); the handler restores the canonical 1602 behaviour, so
        // `/copyx` resumes through the seam while the raw stub-level rule with
        // require_boundary = false still hits.
        assert_eq!(route(b"/copyx"), Route::Resume);
        assert_eq!(route_with(b"/copyx", false), chat(b'x'));

        let mut boundary = *b"/copyx";
        let text = boundary.as_mut_ptr() as u64;
        let mut out = RouterOutcome2103::default();
        let path = unsafe {
            pebble_test_slash_prefix_router_2103(boundary.as_mut_ptr(), boundary.len(),
                                                 0x1111, 0x2222, &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(boundary, *b"/copyx");
        assert_eq!(out.rax, text);
        assert_eq!(out.rsi, text);
        assert_eq!(out.rdi, boundary.len() as u64);

        let mut hit = *b"/copy 1";
        let text = hit.as_mut_ptr() as u64;
        let mut out = RouterOutcome2103::default();
        let path = unsafe {
            pebble_test_slash_prefix_router_2103(hit.as_mut_ptr(), hit.len(), 0x1111,
                                                 0x2222, &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(hit[0], b'.');
        assert_eq!(out.rsi, text);
        assert_eq!(out.rdi, hit.len() as u64);
        assert_eq!(out.slot, 0x2222);

        let mut miss = *b"/foo";
        let text = miss.as_mut_ptr() as u64;
        let mut out = RouterOutcome2103::default();
        let path = unsafe {
            pebble_test_slash_prefix_router_2103(miss.as_mut_ptr(), miss.len(), 0x1111,
                                                 0x2222, &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(miss, *b"/foo");
        // The stub's `mov rax, rsi` leaves the text pointer in rax.
        assert_eq!(out.rax, text);
        assert_eq!(out.rsi, text);
        assert_eq!(out.rdi, miss.len() as u64);

        // Past the end of the text the stub reads the NUL terminator.
        let mut bare = *b"/paste";
        let mut out = RouterOutcome2103::default();
        let path = unsafe {
            pebble_test_slash_prefix_router_2103(bare.as_mut_ptr(), bare.len(), 0, 1,
                                                 &mut out)
        };
        assert_eq!(path, 1);
    }

    #[test]
    fn tick_2103_snaps_once_with_the_2103_layout() {
        let mut client = vec![0u8; PITCH_OFFSET_2103 + 4];
        let mut helper = vec![0u8; HUB_FLAG_OFFSET_2103 + 1];
        client[REALM_OFFSET_2103..REALM_OFFSET_2103 + 4]
            .copy_from_slice(&1u32.to_le_bytes());
        for (index, value) in [1.0f32, 2.0, 3.0].iter().enumerate() {
            let at = POSITION_OFFSET_2103 + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        helper[PENDING_OFFSET_2103..PENDING_OFFSET_2103 + 2]
            .copy_from_slice(&5u16.to_le_bytes());
        for (index, value) in [70.7053f32, 65.0, 64.4698].iter().enumerate() {
            let at = HALL_SPAWN_OFFSET_2103 + index * 4;
            helper[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        unsafe {
            pebble_test_slash_prefix_tick_2103(client.as_mut_ptr(),
                                               helper.as_mut_ptr())
        };
        let position = f32::from_le_bytes(
            client[POSITION_OFFSET_2103..POSITION_OFFSET_2103 + 4].try_into().unwrap());
        assert!((position - 70.7053).abs() < 1e-3);
        let yaw = f32::from_le_bytes(
            client[YAW_OFFSET_2103..YAW_OFFSET_2103 + 4].try_into().unwrap());
        assert_eq!(yaw, SNAP_YAW);
        let pending = u16::from_le_bytes(
            [helper[PENDING_OFFSET_2103], helper[PENDING_OFFSET_2103 + 1]]);
        assert_eq!(pending, 0);
        assert_eq!(helper[HUB_FLAG_OFFSET_2103], 1);
    }

    struct Zhub {
        client: Vec<u8>,
        helper: Vec<u8>,
    }

    impl Zhub {
        fn new(key: &[u8; 4], pending: u16, position: [f32; 3]) -> Self {
            const KEY_AT: usize = 0x400;
            let size = REALM_KEY_LEN_2103.max(PITCH_OFFSET_2103) + 8;
            let mut client = vec![0u8; size];
            let mut helper = vec![0u8; HUB_FLAG_OFFSET_2103 + 1];
            client[REALM_OFFSET_2103..REALM_OFFSET_2103 + 4]
                .copy_from_slice(&DIMENSION_REALM.to_le_bytes());
            client[KEY_AT..KEY_AT + 4].copy_from_slice(key);
            let key_ptr = client.as_ptr() as usize + KEY_AT;
            client[REALM_KEY_PTR_2103..REALM_KEY_PTR_2103 + 8]
                .copy_from_slice(&(key_ptr as u64).to_le_bytes());
            client[REALM_KEY_LEN_2103..REALM_KEY_LEN_2103 + 8]
                .copy_from_slice(&4u64.to_le_bytes());
            for (index, value) in position.iter().enumerate() {
                let at = POSITION_OFFSET_2103 + index * 4;
                client[at..at + 4].copy_from_slice(&value.to_le_bytes());
            }
            helper[PENDING_OFFSET_2103..PENDING_OFFSET_2103 + 2]
                .copy_from_slice(&pending.to_le_bytes());
            for (index, value) in [70.7053f32, 65.0, 64.4698].iter().enumerate() {
                let at = HALL_SPAWN_OFFSET_2103 + index * 4;
                helper[at..at + 4].copy_from_slice(&value.to_le_bytes());
            }
            Zhub { client, helper }
        }

        fn run(&mut self) {
            unsafe {
                tick_with(self.client.as_mut_ptr(), self.helper.as_mut_ptr(),
                          &TICK_LAYOUT_2103)
            };
        }

        fn position(&self) -> [f32; 3] {
            let mut out = [0.0f32; 3];
            for (index, value) in out.iter_mut().enumerate() {
                let at = POSITION_OFFSET_2103 + index * 4;
                *value = f32::from_le_bytes(
                    self.client[at..at + 4].try_into().unwrap());
            }
            out
        }

        fn pending(&self) -> u16 {
            u16::from_le_bytes([self.helper[PENDING_OFFSET_2103],
                                self.helper[PENDING_OFFSET_2103 + 1]])
        }
    }

    #[test]
    fn tick_2103_zhub_arrival_snaps_once_and_drains() {
        let mut hub = Zhub::new(b"zhub", 5, [1.0, 2.0, 3.0]);
        hub.run();
        for (got, want) in hub.position().iter().zip([70.7053, 65.0, 64.4698]) {
            assert!((got - want).abs() < 1e-3);
        }
        assert_eq!(hub.helper[HUB_FLAG_OFFSET_2103], 1);
        assert_eq!(hub.pending(), 0);
        let yaw = f32::from_le_bytes(
            hub.client[YAW_OFFSET_2103..YAW_OFFSET_2103 + 4].try_into().unwrap());
        assert_eq!(yaw, SNAP_YAW);
        // The next tick does not move the player again.
        hub.client[POSITION_OFFSET_2103..POSITION_OFFSET_2103 + 4]
            .copy_from_slice(&9.0f32.to_le_bytes());
        hub.run();
        assert_eq!(hub.position()[0], 9.0);
    }

    #[test]
    fn tick_2103_zhub_does_not_snap_without_an_arm() {
        let mut hub = Zhub::new(b"zhub", 0, [1.0, 2.0, 3.0]);
        hub.run();
        assert_eq!(hub.position(), [1.0, 2.0, 3.0]);
        assert_eq!(hub.helper[HUB_FLAG_OFFSET_2103], 1);
        assert_eq!(hub.pending(), 0);
    }

    #[test]
    fn tick_2103_hall_does_not_snap_without_an_arm() {
        // /hub from /edit: the chat guard forwards the line without arming,
        // so the tick in the Hall-kind Hub leaves the player where they are.
        let mut client = vec![0u8; PITCH_OFFSET_2103 + 4];
        let mut helper = vec![0u8; HUB_FLAG_OFFSET_2103 + 1];
        client[REALM_OFFSET_2103..REALM_OFFSET_2103 + 4]
            .copy_from_slice(&1u32.to_le_bytes());
        for (index, value) in [1.0f32, 2.0, 3.0].iter().enumerate() {
            let at = POSITION_OFFSET_2103 + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        helper[HUB_FLAG_OFFSET_2103] = 1;
        for (index, value) in [70.7053f32, 65.0, 64.4698].iter().enumerate() {
            let at = HALL_SPAWN_OFFSET_2103 + index * 4;
            helper[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        unsafe {
            tick_with(client.as_mut_ptr(), helper.as_mut_ptr(), &TICK_LAYOUT_2103)
        };
        let position = f32::from_le_bytes(
            client[POSITION_OFFSET_2103..POSITION_OFFSET_2103 + 4].try_into().unwrap());
        assert_eq!(position, 1.0);
        assert_eq!(helper[HUB_FLAG_OFFSET_2103], 1);
    }

    #[test]
    fn tick_2103_other_dimensions_are_not_the_hub() {
        // A different dimension is not our Hub - and neither is the official
        // "hub" key, which the client folds into the Hall.
        for key in [&b"abcd"[..], b"hub\0"] {
            let key: &[u8; 4] = key.try_into().unwrap();
            let mut dimension = Zhub::new(key, 5, [1.0, 2.0, 3.0]);
            dimension.run();
            assert_eq!(dimension.position(), [1.0, 2.0, 3.0]);
            assert_eq!(dimension.helper[HUB_FLAG_OFFSET_2103], 0);
            assert_eq!(dimension.pending(), 5);
        }
    }
}
