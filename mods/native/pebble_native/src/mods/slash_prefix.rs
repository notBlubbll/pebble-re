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
    if line.len() < 5 {
        return Route::Resume;
    }
    let head = u32::from_le_bytes([line[0], line[1], line[2], line[3]]) | 0x2020_2020;
    if head == u32::from_le_bytes(*b"/cop") {
        if (line[4] | 0x20) != b'y' {
            return Route::Resume;
        }
        return boundary(line, 5);
    }
    if head == u32::from_le_bytes(*b"/pas") {
        if line.len() < 6 {
            return Route::Resume;
        }
        let word = u16::from_le_bytes([line[4], line[5]]) | 0x2020;
        if word != u16::from_le_bytes(*b"te") {
            return Route::Resume;
        }
        return boundary(line, 6);
    }
    if head == u32::from_le_bytes(*b"/rep") {
        if line.len() < 8 {
            return Route::Resume;
        }
        let tail = u32::from_le_bytes([line[4], line[5], line[6], line[7]]) | 0x2020_2020;
        if tail != u32::from_le_bytes(*b"lace") {
            return Route::Resume;
        }
        return boundary(line, 8);
    }
    Route::Resume
}

/// The shared tail: the byte after the token must be NUL, space or tab.
fn boundary(line: &[u8], index: usize) -> Route {
    let byte = byte_at(line, index);
    if byte == 0 || byte == b' ' || byte == b'\t' {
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

/// The per-tick snap, transcribed from the tick code of
/// `slash_prefix_1207.HELPER_TEMPLATE` (offset `TICK_OFFSET`).
///
/// `client` is `rsi` at the hook site; `helper` is the Python helper cave base.
/// The Python chat path owns the helper data, so this reads and writes exactly
/// the same words it does.
///
/// # Safety
/// `client` and `helper` must point to the mapped client struct and helper
/// cave of the running client.
pub unsafe fn tick(client: *mut u8, helper: *mut u8) {
    if client.is_null() || helper.is_null() {
        return;
    }
    let pending = helper.add(PENDING_OFFSET) as *mut u16;
    let flag = helper.add(HUB_FLAG_OFFSET);
    let spawn = helper.add(HALL_SPAWN_OFFSET);
    let realm = core::ptr::read_unaligned(client.add(REALM_OFFSET).cast::<u32>());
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
    let position = client.add(POSITION_OFFSET);
    let same_xy = core::ptr::read_unaligned(position.cast::<u64>())
        == core::ptr::read_unaligned(spawn.cast::<u64>());
    let same_z = core::ptr::read_unaligned(position.add(8).cast::<u32>())
        == core::ptr::read_unaligned(spawn.add(8).cast::<u32>());
    if same_xy && same_z {
        return;
    }
    *pending = 0;
    let mut values = [0.0f32; 3];
    for (index, value) in values.iter_mut().enumerate() {
        *value = core::ptr::read_unaligned(spawn.cast::<f32>().add(index));
    }
    for base in [position, client.add(PREVIOUS_OFFSET)] {
        for (index, value) in values.iter().enumerate() {
            core::ptr::write_unaligned(base.cast::<f32>().add(index), *value);
        }
    }
    let velocity = client.add(VELOCITY_OFFSET).cast::<f32>();
    for index in 0..3 {
        core::ptr::write_unaligned(velocity.add(index), 0.0);
    }
    core::ptr::write_unaligned(client.add(YAW_OFFSET).cast::<f32>(), SNAP_YAW);
    core::ptr::write_unaligned(client.add(PITCH_OFFSET).cast::<f32>(), SNAP_PITCH);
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
// Registration
// ------------------------------------------------------------------------- //

extern "C" {
    fn pebble_tramp_slash_prefix_router();
    fn pebble_tramp_slash_prefix_tick();
}

#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_ROUTER: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_router;
#[no_mangle]
pub static PEBBLE_TRAMP_SLASH_PREFIX_TICK: unsafe extern "C" fn() =
    pebble_tramp_slash_prefix_tick;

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
}
