//! summon-1602: `.s <mob>` mob/critter spawn + SYNC ping, ported from the
//! assembly stub of `summon_1602` (`mods/clientside/src/summon_1602.py`).
//!
//! The Python mod hooks the connected-chat path at `0x14003FB7C` - the
//! six-byte `mov rcx,r15; mov rdx,rdi` right before the dispatcher
//! `call 0x14071B1A0` - and jumps into its stub.  The stub parses
//! `.s <mob> [args...]` (the same form slash-prefix rewrites `/summon` into),
//! spawns one mob or critter 1.5 units east/south of the player, sends the
//! reserved SYNC ping nonce and jumps to the chat epilogue; every non-match
//! falls back to `mov rcx,r15; mov rdx,rdi; jmp 0x14003FB82`.
//!
//! The hook site is **mid-function** (the next instruction is a `call`), so it
//! uses the mid-function entry ([`Entry::Jmp`]): the handler chooses its
//! continuation (epilogue or resume) and it reads the client from
//! `[rsp+0x70]` at the hook site, which [`JmpContext::rsp`] exposes.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "summon-1602";
pub const HOOK_ID: &str = "summon_1602.dot_s";

/// `mov rcx,r15; mov rdx,rdi` - the six bytes the Python hook displaces.
pub const HOOK_VA: usize = 0x14003FB7C;
pub const ORIGINAL: &[u8] = &[0x4C, 0x89, 0xF9, 0x48, 0x89, 0xFA];
/// The dispatcher call, i.e. where the no-match path resumes.
pub const RESUME_VA: usize = 0x14003FB82;
/// Chat epilogue the "consumed" path jumps to.
pub const EPILOGUE_VA: usize = 0x140046DB7;

/// Local mob spawner: `(client+0x400, client+0x29C0, kind, &pos)`.
pub const SPAWN_VA: usize = 0x140CD6670;
/// Local critter spawner: `(client+0x778, kind & 0x7F, &pos)`.
pub const SPAWN_CRITTER_VA: usize = 0x140C9DED0;
/// Connection send: `(client+0x41F0, &message)`.
pub const SEND_VA: usize = 0x1406BF720;

/// Mob container (Vec) of the mob spawner's first argument.
pub const CONTAINER_OFFSET: usize = 0x400;
/// Mob registry/context passed by the engine spawners.
pub const REGISTRY_OFFSET: usize = 0x29C0;
/// Critter/pig collection manager.
pub const CRITTER_MANAGER_OFFSET: usize = 0x778;
/// Connection object the SYNC ping is sent through.
pub const CONNECTION_OFFSET: usize = 0x41F0;
/// Player position (three `f32`: x, y, z).
pub const POSITION_OFFSET: usize = 0x14550;
/// The client pointer lives at `[rsp+0x70]` at the hook site.
pub const CLIENT_STACK_OFFSET: usize = 0x70;

/// First qword of the ping payload (the ping variant byte in a qword).
pub const PING_VARIANT: u64 = 0x56;
/// Second qword: the reserved SYNC nonce the local server reads.
pub const SYNC_NONCE: u64 = 0x53594E43;
/// Spawn offset east and south of the player.
pub const SPAWN_DELTA: f32 = 1.5;

/// Mob-name table, in the stub's lookup order.
///
/// Each entry is `(kind byte, name)`: the low 7 bits are the spawner kind and
/// bit 7 selects the critter collection.  This is the same table the Python
/// mod writes at `0x14266A3C0` (`summon_1602.make_table`), embedded here so
/// the native hook owns the data it reads.
pub const TABLE: &[(u8, &[u8])] = &[
    (0, b"sneak_bomb"),
    (1, b"sneak_stone"),
    (2, b"sneak_redshell"),
    (3, b"sneak_greenshell"),
    (4, b"jelly"),
    (5, b"fire_jelly"),
    (6, b"water_jelly"),
    (7, b"gold_jelly"),
    (8, b"sneak"),
    (8, b"sneak_chest"),
    (9, b"ghost"),
    (10, b"lava_monster"),
    (11, b"skull"),
    (12, b"fire_bat"),
    (13, b"potted_bitebloom"),
    (14, b"bitebloom"),
    (15, b"potling"),
    (16, b"angler"),
    (17, b"angler_pup"),
    (18, b"flying_fish"),
    (19, b"peeper"),
    (20, b"bounder"),
    (21, b"thornback"),
    (22, b"lurker"),
    (23, b"spiderling"),
    (24, b"gazer"),
    (25, b"bat"),
    (26, b"paintling"),
    (0x80 | 3, b"pig"),
    (0x80 | 4, b"skeleton"),
    (0x80 | 4, b"red_skeleton"),
    (0x80 | 5, b"goblin"),
    (0x80 | 6, b"mage"),
    (0x80 | 6, b"goblin_mage"),
    (0x80 | 7, b"horse"),
    (0x80 | 8, b"deer"),
];

/// Highest numeric mob kind the stub accepts (`cmp r11d, 0x1A; ja fallback`).
pub const MAX_NUMERIC_KIND: u32 = 0x1A;

/// What the stub decided to do with one chat line.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Not a `.s <mob>` line: replay the displaced instructions and resume at
    /// [`RESUME_VA`].
    Fallback,
    /// Spawn `kind` through the mob spawner (bit 7 clear) or the critter
    /// collection (bit 7 set), then send the SYNC ping and jump to the
    /// epilogue.
    Summon(u8),
}

/// Exact table lookup: length, then bytes like the stub's compare loop
/// (`input == table_char`, else `input | 0x20 == table_char`).
///
/// The fold is one-sided and only lowercases the *input*, and only after the
/// exact compare failed - so any table byte matches itself and uppercase
/// letters match their lowercase table entry.
pub fn lookup_name(token: &[u8]) -> Option<u8> {
    for &(kind, name) in TABLE {
        if name.len() != token.len() {
            continue;
        }
        if token
            .iter()
            .zip(name)
            .all(|(&input, &want)| input == want || (input | 0x20) == want)
        {
            return Some(kind);
        }
    }
    None
}

/// Parse one chat line exactly like the stub (`.s <mob>` with leading
/// spaces/tabs skipped, numeric kind or case-folded name).
///
/// The numeric parse accumulates in 32 bits with wrapping, like the stub's
/// `imul r11d, r11d, 10; add r11d, eax`, and only then rejects `> 0x1A`.
pub fn decide(line: &[u8]) -> Decision {
    if line.len() < 4 || line[0] != b'.' || (line[1] | 0x20) != b's' {
        return Decision::Fallback;
    }
    if line[2] != b' ' && line[2] != b'\t' {
        return Decision::Fallback;
    }
    let body = &line[3..];
    let start = body
        .iter()
        .position(|&byte| byte != b' ' && byte != b'\t')
        .unwrap_or(body.len());
    let body = &body[start..];
    let end = body
        .iter()
        .position(|&byte| byte == b' ' || byte == b'\t')
        .unwrap_or(body.len());
    let token = &body[..end];
    if token.is_empty() {
        return Decision::Fallback;
    }
    let kind = if token[0].is_ascii_digit() {
        let mut value: u32 = 0;
        for &byte in token {
            if !byte.is_ascii_digit() {
                return Decision::Fallback;
            }
            value = value.wrapping_mul(10).wrapping_add(u32::from(byte - b'0'));
        }
        if value > MAX_NUMERIC_KIND {
            return Decision::Fallback;
        }
        value as u8
    } else {
        match lookup_name(token) {
            Some(kind) => kind,
            None => return Decision::Fallback,
        }
    };
    Decision::Summon(kind)
}

/// The game calls the stub makes, behind one boundary: the handler runs them
/// for real, the differential seam records them.
pub trait Effects {
    /// Spawn one mob: `(client+0x400, client+0x29C0, kind, &pos)`.
    ///
    /// # Safety
    /// The pointers are valid for the running client.
    unsafe fn spawn(&mut self, container: *mut u8, registry: *mut u8,
                    kind: u32, pos: *const f32);
    /// Spawn one critter: `(client+0x778, kind & 0x7F, &pos)`.
    ///
    /// # Safety
    /// The pointers are valid for the running client.
    unsafe fn spawn_critter(&mut self, manager: *mut u8, kind: u32,
                            pos: *const f32);
    /// Send the reserved ping: `(client+0x41F0, &[variant, nonce])`.
    ///
    /// # Safety
    /// The pointers are valid for the running client.
    unsafe fn send_ping(&mut self, connection: *mut u8, message: *const u64);
}

/// The continuation the stub takes after [`apply`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// Replay the displaced instructions and resume at [`RESUME_VA`].
    Fallback,
    /// The line was handled: jump to [`EPILOGUE_VA`].
    Consumed,
}

/// The stub's effectful half: parse, then spawn and ping through `effects`.
///
/// # Safety
/// `client` must point to the mapped client struct and `effects` must accept
/// the pointers derived from it.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], effects: &mut E)
    -> Action
{
    match decide(line) {
        Decision::Fallback => Action::Fallback,
        Decision::Summon(kind) => {
            let base = client as usize;
            let position = (base + POSITION_OFFSET) as *const f32;
            let pos = [
                core::ptr::read_unaligned(position) + SPAWN_DELTA,
                core::ptr::read_unaligned(position.add(1)),
                core::ptr::read_unaligned(position.add(2)) + SPAWN_DELTA,
            ];
            if kind & 0x80 != 0 {
                effects.spawn_critter(
                    (base + CRITTER_MANAGER_OFFSET) as *mut u8,
                    u32::from(kind & 0x7F), pos.as_ptr());
            } else {
                effects.spawn((base + CONTAINER_OFFSET) as *mut u8,
                              (base + REGISTRY_OFFSET) as *mut u8,
                              u32::from(kind), pos.as_ptr());
            }
            let message = [PING_VARIANT, SYNC_NONCE];
            effects.send_ping((base + CONNECTION_OFFSET) as *mut u8,
                              message.as_ptr());
            Action::Consumed
        }
    }
}

/// Observable result of one seam run, mirrored field by field by the assembly
/// oracle in `_re/native_checks/summon.py`.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct Outcome {
    /// 0 = fallback, 1 = mob spawner, 2 = critter collection.
    pub path: u32,
    /// Spawner kind (low 7 bits) as passed to the game.
    pub kind: u32,
    /// Spawn position: player position with +1.5 on x and z.
    pub pos: [f32; 3],
    /// First argument of the spawner (container or critter manager).
    pub target: u64,
    /// Second argument of the mob spawner (registry) or 0 for critters.
    pub registry: u64,
    /// Ping payload qwords written before the send.
    pub ping: [u64; 2],
    /// Connection pointer passed to the send.
    pub connection: u64,
    /// Registers the fallback path leaves for the resumed code.
    pub resume_rcx: u64,
    pub resume_rdx: u64,
    /// True when the stub ended in the chat epilogue instead of resuming.
    pub consumed: u32,
}

/// [`Effects`] that records every call into an [`Outcome`].
struct Recorder<'a> {
    out: &'a mut Outcome,
}

impl Effects for Recorder<'_> {
    unsafe fn spawn(&mut self, container: *mut u8, registry: *mut u8,
                    kind: u32, pos: *const f32) {
        self.out.path = 1;
        self.out.kind = kind;
        self.out.pos = [*pos, *pos.add(1), *pos.add(2)];
        self.out.target = container as u64;
        self.out.registry = registry as u64;
    }

    unsafe fn spawn_critter(&mut self, manager: *mut u8, kind: u32,
                            pos: *const f32) {
        self.out.path = 2;
        self.out.kind = kind;
        self.out.pos = [*pos, *pos.add(1), *pos.add(2)];
        self.out.target = manager as u64;
    }

    unsafe fn send_ping(&mut self, connection: *mut u8, message: *const u64) {
        self.out.ping = [*message, *message.add(1)];
        self.out.connection = connection as u64;
    }
}

/// Differential seam for `_re/native_checks/summon.py`: the same [`apply`]
/// the handler runs, with every game call recorded into `out` instead of
/// executed.
///
/// Returns `out.path`.
///
/// # Safety
/// `line` must point to `len` readable bytes, `client` to a mapped client
/// struct, and `out` to a writable [`Outcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_summon_1602(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = Outcome::default();
    if line.is_null() || client.is_null() {
        return 0;
    }
    let text = core::slice::from_raw_parts(line, len);
    let action = {
        let mut recorder = Recorder { out };
        apply(client as *mut u8, text, &mut recorder)
    };
    match action {
        Action::Fallback => {
            out.resume_rcx = line as u64;
            out.resume_rdx = len as u64;
            out.consumed = 0;
        }
        Action::Consumed => out.consumed = 1,
    }
    out.path
}

/// The real game calls behind [`Effects`].
struct GameEffects;

impl Effects for GameEffects {
    unsafe fn spawn(&mut self, container: *mut u8, registry: *mut u8,
                    kind: u32, pos: *const f32) {
        let call: SpawnFn = core::mem::transmute(game::va(SPAWN_VA));
        call(container, registry, kind, pos)
    }

    unsafe fn spawn_critter(&mut self, manager: *mut u8, kind: u32,
                            pos: *const f32) {
        let call: SpawnCritterFn = core::mem::transmute(game::va(SPAWN_CRITTER_VA));
        call(manager, kind, pos)
    }

    unsafe fn send_ping(&mut self, connection: *mut u8, message: *const u64) {
        let call: SendFn = core::mem::transmute(game::va(SEND_VA));
        call(connection, message)
    }
}

/// Mob spawner signature: `(container, registry, kind, &pos)`.
pub type SpawnFn = unsafe extern "C" fn(*mut u8, *mut u8, u32, *const f32);
/// Critter spawner signature: `(manager, kind, &pos)`.
pub type SpawnCritterFn = unsafe extern "C" fn(*mut u8, u32, *const f32);
/// Connection send signature: `(connection, &message)`.
pub type SendFn = unsafe extern "C" fn(*mut u8, *const u64);

/// Continuation sled slot (displaced instructions + `jmp resume`), written by
/// the launcher (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_SUMMON_1602: AtomicU64 = AtomicU64::new(0);
/// Skip target slot, written by the launcher (manifest `skip_export`) and by
/// the handler when it leaves the function.
#[no_mangle]
pub static PEBBLE_SKIP_SUMMON_1602: AtomicU64 = AtomicU64::new(0);

/// Mid-function handler at `0x14003FB7C`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_summon_1602(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_STACK_OFFSET) as *const usize) as *mut u8;
    let line = match (client.is_null(), state.r15, state.rdi) {
        (true, _, _) | (_, 0, _) | (_, _, 0) => return ACTION_CONTINUE,
        (false, line, len) => core::slice::from_raw_parts(line as *const u8, len as usize),
    };
    match apply(client, line, &mut GameEffects) {
        Action::Fallback => ACTION_CONTINUE,
        Action::Consumed => {
            let target = game::va(EPILOGUE_VA) as u64;
            if target != 0 {
                PEBBLE_SKIP_SUMMON_1602.store(target, Ordering::Relaxed);
            }
            ACTION_SKIP
        }
    }
}

extern "C" {
    fn pebble_tramp_summon_1602();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SUMMON_1602: unsafe extern "C" fn() = pebble_tramp_summon_1602;

crate::pebble_jmp_trampoline!(
    pebble_tramp_summon_1602,
    pebble_handler_summon_1602,
    PEBBLE_ORIGINAL_SUMMON_1602,
    PEBBLE_SKIP_SUMMON_1602
);

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Jmp { resume: RESUME_VA, skip: EPILOGUE_VA },
        trampoline_export: "PEBBLE_TRAMP_SUMMON_1602",
        exclude_patches: &[
            ("summon-1602", "hook"),
            ("summon-1602", "stub"),
            ("summon-1602", "name-table"),
        ],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn table_matches_the_python_stub_size() {
        // summon_1602.make_table() is 373 bytes: sum(2 + len(name)) + 1.
        let size: usize = TABLE.iter().map(|(_, name)| 2 + name.len()).sum::<usize>() + 1;
        assert_eq!(size, 373);
    }

    #[test]
    fn names_and_numeric_kinds_resolve() {
        assert_eq!(decide(b".s pig"), Decision::Summon(0x83));
        assert_eq!(decide(b".s PIG"), Decision::Summon(0x83));
        assert_eq!(decide(b".s Jelly"), Decision::Summon(4));
        assert_eq!(decide(b".s 26"), Decision::Summon(26));
        assert_eq!(decide(b".s 0"), Decision::Summon(0));
        assert_eq!(decide(b".s\thorse now"), Decision::Summon(0x87));
    }

    #[test]
    fn numeric_kind_is_bounded_and_wraps_like_the_stub() {
        assert_eq!(decide(b".s 27"), Decision::Fallback);
        // 4294967297 wraps to 1 in the stub's 32-bit accumulator.
        assert_eq!(decide(b".s 4294967297"), Decision::Summon(1));
        // Too long to wrap back into range.
        assert_eq!(decide(b".s 4294967328"), Decision::Fallback);
    }

    #[test]
    fn the_case_fold_is_one_sided() {
        // The loop folds only the input (`input | 0x20` after an exact
        // compare), so every lowercase name still matches uppercase input.
        assert_eq!(decide(b".s SNEAK"), Decision::Summon(8));
        assert_eq!(decide(b".s SNEAK_BOMB"), Decision::Summon(0));
        assert_eq!(decide(b".s sneak_bomb"), Decision::Summon(0));
        // A fold-only match: 0x11 | 0x20 == '1', so a control byte parses as
        // a digit in the name table (never reachable here: the first char
        // selects the numeric branch, but the quirk is real in the compare).
        assert_eq!(lookup_name(&[0x11, b'x']), None);
    }

    #[test]
    fn non_matches_fall_back() {
        for line in [&b""[..], b".s", b".s ", b".s\t", b".x pig", b".sx pig",
                     b".s nope", b".s item 1", b"x.s pig", b".s12 pig",
                     b".s 12x", b".s p"] {
            assert_eq!(decide(line), Decision::Fallback, "{line:?}");
        }
    }

    #[test]
    fn short_lines_fall_back_before_reading() {
        for line in [&b"."[..], b".s", b".s ", b".s1"] {
            assert_eq!(decide(line), Decision::Fallback);
        }
        assert_eq!(decide(b".s 1"), Decision::Summon(1));
    }

    #[test]
    fn seam_records_the_mob_path() {
        let mut client = vec![0u8; POSITION_OFFSET + 12];
        for (index, value) in [10.0f32, 64.0, 20.0].iter().enumerate() {
            let at = POSITION_OFFSET + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_ne_bytes());
        }
        let mut out = Outcome::default();
        let path = unsafe {
            pebble_test_summon_1602(b".s Jelly".as_ptr(), 8, client.as_ptr(), &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(out.kind, 4);
        assert_eq!(out.pos, [11.5, 64.0, 21.5]);
        assert_eq!(out.target, client.as_ptr() as u64 + CONTAINER_OFFSET as u64);
        assert_eq!(out.registry, client.as_ptr() as u64 + REGISTRY_OFFSET as u64);
        assert_eq!(out.ping, [PING_VARIANT, SYNC_NONCE]);
        assert_eq!(out.connection, client.as_ptr() as u64 + CONNECTION_OFFSET as u64);
        assert_eq!(out.consumed, 1);
    }

    #[test]
    fn seam_records_the_critter_path() {
        let client = vec![0u8; POSITION_OFFSET + 12];
        let mut out = Outcome::default();
        let path = unsafe {
            pebble_test_summon_1602(b".s horse".as_ptr(), 8, client.as_ptr(), &mut out)
        };
        assert_eq!(path, 2);
        assert_eq!(out.kind, 7);
        assert_eq!(out.target, client.as_ptr() as u64 + CRITTER_MANAGER_OFFSET as u64);
        assert_eq!(out.registry, 0);
        assert_eq!(out.consumed, 1);
    }

    #[test]
    fn seam_records_the_fallback() {
        let client = vec![0u8; POSITION_OFFSET + 12];
        let mut out = Outcome::default();
        let line = b".s nope";
        let path = unsafe {
            pebble_test_summon_1602(line.as_ptr(), line.len(), client.as_ptr(), &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(out.consumed, 0);
        assert_eq!(out.resume_rcx, line.as_ptr() as u64);
        assert_eq!(out.resume_rdx, line.len() as u64);
        assert_eq!(out.ping, [0, 0]);
    }

    #[test]
    fn seam_fails_closed_on_null_pointers() {
        let mut out = Outcome::default();
        let client = vec![0u8; POSITION_OFFSET + 12];
        assert_eq!(unsafe {
            pebble_test_summon_1602(core::ptr::null(), 4, client.as_ptr(), &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_summon_1602(b".s pig".as_ptr(), 6, core::ptr::null(), &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_summon_1602(b".s pig".as_ptr(), 6, client.as_ptr(), core::ptr::null_mut())
        }, 0);
    }

    #[test]
    fn documented_addresses_are_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA), 0x3FB7C);
        assert_eq!(rva(RESUME_VA), 0x3FB82);
        assert_eq!(rva(EPILOGUE_VA), 0x46DB7);
        assert_eq!(rva(SPAWN_VA), 0xCD6670);
        assert_eq!(rva(SPAWN_CRITTER_VA), 0xC9DED0);
        assert_eq!(rva(SEND_VA), 0x6BF720);
        assert_eq!(IMAGE_BASE + 0x3FB7C, HOOK_VA);
    }

    #[test]
    fn registry_describes_the_dot_s_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Jmp { resume: RESUME_VA, skip: EPILOGUE_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_SUMMON_1602");
        assert_eq!(hooks[0].exclude_patches,
                   &[("summon-1602", "hook"), ("summon-1602", "stub"),
                     ("summon-1602", "name-table")]);
    }
}
