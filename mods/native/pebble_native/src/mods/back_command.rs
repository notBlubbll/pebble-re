//! back-command: `.back`/`/back` (return to the death point in the same realm)
//! and `.kill`/`/kill` (die through the client's own damage path), ported from
//! the assembly stub of `back_command_1207`.
//!
//! The Python mod hooks the chat-formatter call at `0x14003FB82`
//! (`e8 19 b6 6d 00`, `call 0x14071B1A0`) and jumps into its stub.  The stub
//! matches two 5-byte commands (case-folded, optionally followed by
//! whitespace):
//!
//! * `.back`: reads the DeathOrigin record at `client+0x13E40` (eyes position
//!   at `+0x0`, realm key length at `+0x10`, key pointer at `+0x18`; `-2`
//!   means no death).  When the recorded realm matches the current one
//!   (`client+0x1CC0` tag, key at `+0x1CD8`/`+0x1CE0`) it snaps position and
//!   previous position to the death point (+0.5 y), zeroes velocity and
//!   prints `Back to where you died.`; a death elsewhere prints the
//!   "another world" line; a missing record prints `No death to go back to.`.
//! * `.kill`: enters the client's damage/death function at `0x1402A2BD6` -
//!   past the entry where god-mode's native `damage` hook sits, so an explicit
//!   kill can never be suppressed - with lethal damage and the `void` cause,
//!   after clearing the hurt cooldown and the two creative-fly guards (which
//!   are restored when the call returns).
//! * anything else: the formatter is called as before.
//!
//! Registers: the client is read from `[rsp+0x70]` exactly like the stub does.
//! `Context` does not carry `rsp`, but the trampoline frame is fixed and
//! documented (`src/context.rs`), so the hook site's stack pointer is
//! `ctx + 0xC0` ([`CONTEXT_TO_HOOK_RSP`]).  `rax` cannot be used for the
//! client: the stubs earlier in the chat chain (god-mode, hub-speed, summon)
//! clobber it before this hook (verified in game - a `rax`-based read crashed
//! on `.hub`).
//!
//! The "command consumed" path returns [`ACTION_RETURN`] with `rdx = 0`: the
//! resumed code at `0x14003FB87` is `test rdx,rdx; je 0x140046DB7`, the chat
//! epilogue the stub jumped to directly - the same continuation with no
//! register-state guesswork.
//!
//! Alignment note for `.kill`: the stub aligns the stack to 16 and enters the
//! damage function with the three entry pushes already on the stack, so the
//! callee's `movaps` spills are aligned; [`kill_call`] builds exactly that
//! frame.  Build 1602 only (`"builds": ["1602"]`); the 2001 table keeps its
//! own addresses and stays Python.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Context, Entry, Hook, JmpContext, ACTION_CALL_ORIGINAL, ACTION_RETURN,
            ACTION_SKIP};

pub const MOD_NAME: &str = "back-command";
pub const HOOK_ID: &str = "back_command.chat";

/// `call 0x14071B1A0` - the 5 bytes displaced by the hook.
pub const HOOK_VA: usize = 0x14003FB82;
pub const ORIGINAL: &[u8] = &[0xE8, 0x19, 0xB6, 0x6D, 0x00];
/// The instruction after the hooked call.
pub const RESUME_VA: usize = 0x14003FB87;
/// The chat formatter the displaced call reaches.
pub const FORMATTER_VA: usize = 0x14071B1A0;
/// Chat epilogue reached by the consumed path (`test rdx,rdx; je`).
pub const EPILOGUE_VA: usize = 0x140046DB7;
/// Local chat printer: `(client, text, len)`.
pub const PRINTER_VA: usize = 0x1402C37B0;
/// The damage/death function, entered after its three entry pushes.
pub const DAMAGE_RESUME_VA: usize = 0x1402A2BD6;

// Client fields (1602).
pub const DEATH_POS: usize = 0x13E40;
pub const DEATH_REALM_LEN: usize = 0x13E50;
pub const DEATH_REALM_PTR: usize = 0x13E58;
pub const REALM_TAG: usize = 0x1CC0;
pub const REALM_LEN: usize = 0x1CD8;
pub const REALM_PTR: usize = 0x1CE0;
pub const POSITION: usize = 0x14550;
pub const PREVIOUS: usize = 0x1455C;
pub const VELOCITY: usize = 0x14568;
pub const HEALTH: usize = 0x145A4;
pub const HURT_COOLDOWN: usize = 0x145AC;
pub const DEAD: usize = 0x1460C;
pub const FLY_CAPABILITY: usize = 0x14DF5;
pub const FLY_TOGGLE: usize = 0x14DF6;
/// The client pointer lives at `[rsp+0x70]` at the hook site.
pub const CLIENT_STACK_OFFSET: usize = 0x70;

/// `-2` in the record's realm length: no death recorded.
pub const TAG_NONE: u64 = u64::MAX - 1;
/// Longest realm key the stub accepts (`cmp rax, 0x1000; ja`).
pub const MAX_REALM_KEY: u64 = 0x1000;
/// `void` death-cause table index.
pub const CAUSE_INDEX: u64 = 31;
pub const CAUSE: &[u8] = b"void";

pub const MSG_OK: &[u8] = b"\xc2\xa7aBack to where you died.";
pub const MSG_NONE: &[u8] = b"\xc2\xa77No death to go back to.";
pub const MSG_OTHER: &[u8] =
    b"\xc2\xa7cYou died in another world. Go back there first, then /back.";

/// The client-struct offsets one build's stub reads and writes.
///
/// The logic is identical on every build; only where it reads and writes moved
/// (the client struct changed between builds), so it is a per-build table
/// instead of a second transcription.
#[derive(Clone, Copy)]
pub struct BackLayout {
    pub death_pos: usize,
    pub death_realm_len: usize,
    pub death_realm_ptr: usize,
    pub realm_tag: usize,
    pub realm_len: usize,
    pub realm_ptr: usize,
    pub position: usize,
    pub previous: usize,
    pub velocity: usize,
    pub health: usize,
    pub hurt_cooldown: usize,
    pub dead: usize,
    pub fly_capability: usize,
    pub fly_toggle: usize,
    /// Where the damage function's stack arguments sit in the kill frame
    /// ([`kill_call`]): 0x20 for the 1602 frame, 0x40 for the larger
    /// 2001/2103 frame.
    pub damage_arg_offset: usize,
}

pub const BACK_LAYOUT_1602: BackLayout = BackLayout {
    death_pos: DEATH_POS,
    death_realm_len: DEATH_REALM_LEN,
    death_realm_ptr: DEATH_REALM_PTR,
    realm_tag: REALM_TAG,
    realm_len: REALM_LEN,
    realm_ptr: REALM_PTR,
    position: POSITION,
    previous: PREVIOUS,
    velocity: VELOCITY,
    health: HEALTH,
    hurt_cooldown: HURT_COOLDOWN,
    dead: DEAD,
    fly_capability: FLY_CAPABILITY,
    fly_toggle: FLY_TOGGLE,
    damage_arg_offset: 0x20,
};

// Build 2103 client fields (port-gods: player block -0x60, realm -0x3D0,
// DeathOrigin -0x60).
pub const DEATH_POS_2103: usize = 0x195E8;
pub const DEATH_REALM_LEN_2103: usize = 0x195F8;
pub const DEATH_REALM_PTR_2103: usize = 0x19600;
pub const REALM_TAG_2103: usize = 0xE780;
pub const REALM_LEN_2103: usize = 0xE7A8;
pub const REALM_PTR_2103: usize = 0xE7A0;
pub const POSITION_2103: usize = 0x19D3C;
pub const PREVIOUS_2103: usize = 0x19D48;
pub const VELOCITY_2103: usize = 0x19D54;
pub const HEALTH_2103: usize = 0x19D90;
pub const HURT_COOLDOWN_2103: usize = 0x19D98;
pub const DEAD_2103: usize = 0x19DF8;
pub const FLY_CAPABILITY_2103: usize = 0x1A389;
pub const FLY_TOGGLE_2103: usize = 0x1A38A;

pub const BACK_LAYOUT_2103: BackLayout = BackLayout {
    death_pos: DEATH_POS_2103,
    death_realm_len: DEATH_REALM_LEN_2103,
    death_realm_ptr: DEATH_REALM_PTR_2103,
    realm_tag: REALM_TAG_2103,
    realm_len: REALM_LEN_2103,
    realm_ptr: REALM_PTR_2103,
    position: POSITION_2103,
    previous: PREVIOUS_2103,
    velocity: VELOCITY_2103,
    health: HEALTH_2103,
    hurt_cooldown: HURT_COOLDOWN_2103,
    dead: DEAD_2103,
    fly_capability: FLY_CAPABILITY_2103,
    fly_toggle: FLY_TOGGLE_2103,
    damage_arg_offset: 0x40,
};

// Build 2301 client fields (docs/tooling/OFFSETS.md, "Client field shifts
// (2103 -> 2301)"; the player block moved +0x1B8, the realm block to 0x29E0).
pub const DEATH_POS_2301: usize = 0x197A0;
pub const DEATH_REALM_LEN_2301: usize = 0x197B0;
pub const DEATH_REALM_PTR_2301: usize = 0x197B8;
pub const REALM_TAG_2301: usize = 0x29E0;
pub const REALM_LEN_2301: usize = 0x2A08;
pub const REALM_PTR_2301: usize = 0x2A00;
pub const POSITION_2301: usize = 0x19EF4;
pub const PREVIOUS_2301: usize = 0x19F00;
pub const VELOCITY_2301: usize = 0x19F0C;
pub const HEALTH_2301: usize = 0x19F48;
pub const HURT_COOLDOWN_2301: usize = 0x19F50;
pub const DEAD_2301: usize = 0x19FB0;
pub const FLY_CAPABILITY_2301: usize = 0x1A541;
pub const FLY_TOGGLE_2301: usize = 0x1A542;

pub const BACK_LAYOUT_2301: BackLayout = BackLayout {
    death_pos: DEATH_POS_2301,
    death_realm_len: DEATH_REALM_LEN_2301,
    death_realm_ptr: DEATH_REALM_PTR_2301,
    realm_tag: REALM_TAG_2301,
    realm_len: REALM_LEN_2301,
    realm_ptr: REALM_PTR_2301,
    position: POSITION_2301,
    previous: PREVIOUS_2301,
    velocity: VELOCITY_2301,
    health: HEALTH_2301,
    hurt_cooldown: HURT_COOLDOWN_2301,
    dead: DEAD_2301,
    fly_capability: FLY_CAPABILITY_2301,
    fly_toggle: FLY_TOGGLE_2301,
    damage_arg_offset: 0x40,
};

// Build 2801 client fields.  The DeathOrigin record was reordered: its realm
// String starts at 0x10090 (first word 0x10090, pointer 0x10098, third word
// 0x100A0) and the position is at 0x100B8; the player block is 0x1BC50 and
// the current realm Option 0xFD00.  Evidence: the 2801 damage function
// 0x1403AA330 and the DeathOrigin writer 0x1400520E0
// (`_re/decompiled/zword/2801/death_origin_2801.c:28-35`); the 2801 read path
// at 0x140103BCC..0x140103C1D and 0x140103F71.
pub const DEATH_POS_2801: usize = 0x100B8;
pub const DEATH_REALM_LEN_2801: usize = 0x10090;
pub const DEATH_REALM_PTR_2801: usize = 0x10098;
pub const REALM_TAG_2801: usize = 0xFD00;
pub const REALM_LEN_2801: usize = 0xFD28;
pub const REALM_PTR_2801: usize = 0xFD20;
pub const POSITION_2801: usize = 0x1BC50;
pub const PREVIOUS_2801: usize = 0x1BC5C;
pub const VELOCITY_2801: usize = 0x1BC68;
pub const HEALTH_2801: usize = 0x1BCAC;
pub const HURT_COOLDOWN_2801: usize = 0x1BCB4;
pub const DEAD_2801: usize = 0x1BD14;
pub const FLY_CAPABILITY_2801: usize = 0x1C299;
pub const FLY_TOGGLE_2801: usize = 0x1C29A;

pub const BACK_LAYOUT_2801: BackLayout = BackLayout {
    death_pos: DEATH_POS_2801,
    death_realm_len: DEATH_REALM_LEN_2801,
    death_realm_ptr: DEATH_REALM_PTR_2801,
    realm_tag: REALM_TAG_2801,
    realm_len: REALM_LEN_2801,
    realm_ptr: REALM_PTR_2801,
    position: POSITION_2801,
    previous: PREVIOUS_2801,
    velocity: VELOCITY_2801,
    health: HEALTH_2801,
    hurt_cooldown: HURT_COOLDOWN_2801,
    dead: DEAD_2801,
    fly_capability: FLY_CAPABILITY_2801,
    fly_toggle: FLY_TOGGLE_2801,
    damage_arg_offset: 0x40,
};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Command {
    Back,
    Kill,
}

/// Match `.back`/`/back`/`.kill`/`/kill` exactly like the stub: 5 bytes,
/// case-folded word, `.` or `/`, then end of line or whitespace.
pub fn command(line: &[u8]) -> Option<Command> {
    if line.len() < 5 {
        return None;
    }
    let word = [line[1] | 0x20, line[2] | 0x20, line[3] | 0x20, line[4] | 0x20];
    let name = match &word {
        b"back" => Command::Back,
        b"kill" => Command::Kill,
        _ => return None,
    };
    if line[0] != b'.' && line[0] != b'/' {
        return None;
    }
    if line.len() > 5 && line[5] != b' ' && line[5] != b'\t' {
        return None;
    }
    Some(name)
}

/// What `.back` decided to do.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum BackOutcome {
    /// Same realm: snap to the recorded death point.
    Snap,
    /// No death recorded (`-2`).
    NoDeath,
    /// A death exists but in another realm.
    OtherRealm,
}

/// Read a qword field of the client.
///
/// # Safety
/// `base + offset` must be readable.
unsafe fn field(base: usize, offset: usize) -> u64 {
    core::ptr::read_unaligned((base + offset) as *const u64)
}

/// The stub's realm decision for `.back`.
///
/// # Safety
/// `client` must be the mapped client struct.
pub unsafe fn back_outcome(client: *mut u8) -> BackOutcome {
    back_outcome_with(client, &BACK_LAYOUT_1602)
}

/// [`back_outcome`] with one build's client offsets.
///
/// # Safety
/// `client` must be the mapped client struct of that build.
pub unsafe fn back_outcome_with(client: *mut u8, layout: &BackLayout) -> BackOutcome {
    let base = client as usize;
    let record_len = field(base, layout.death_realm_len);
    if record_len == TAG_NONE {
        return BackOutcome::NoDeath;
    }
    if (record_len as i64) <= 0 {
        return if field(base, layout.realm_tag) != u64::MAX {
            BackOutcome::OtherRealm
        } else {
            BackOutcome::Snap
        };
    }
    if record_len > MAX_REALM_KEY {
        return BackOutcome::OtherRealm;
    }
    if field(base, layout.realm_tag) == u64::MAX {
        return BackOutcome::OtherRealm;
    }
    if record_len != field(base, layout.realm_len) {
        return BackOutcome::OtherRealm;
    }
    let recorded = field(base, layout.death_realm_ptr);
    let current = field(base, layout.realm_ptr);
    if recorded == 0 || current == 0 {
        return BackOutcome::OtherRealm;
    }
    for index in 0..record_len {
        let left = core::ptr::read_unaligned((recorded as usize + index as usize) as *const u8);
        let right = core::ptr::read_unaligned((current as usize + index as usize) as *const u8);
        if left != right {
            return BackOutcome::OtherRealm;
        }
    }
    BackOutcome::Snap
}

/// Write the death position into the position, previous-position and velocity
/// fields, adding 0.5 to y - the shared `position_snap_1207` writer.
///
/// # Safety
/// `client` must be the mapped client struct.
pub unsafe fn snap(client: *mut u8) {
    snap_with(client, &BACK_LAYOUT_1602)
}

/// [`snap`] with one build's client offsets.
///
/// # Safety
/// `client` must be the mapped client struct of that build.
pub unsafe fn snap_with(client: *mut u8, layout: &BackLayout) {
    let base = client as usize;
    let source = (base + layout.death_pos) as *const f32;
    let x = core::ptr::read_unaligned(source);
    let y = core::ptr::read_unaligned(source.add(1)) + 0.5;
    let z = core::ptr::read_unaligned(source.add(2));
    for destination in [layout.position, layout.previous] {
        let target = (base + destination) as *mut f32;
        core::ptr::write_unaligned(target, x);
        core::ptr::write_unaligned(target.add(1), y);
        core::ptr::write_unaligned(target.add(2), z);
    }
    // movlps [vel], xmm0 (8 bytes) + movss [vel+8], xmm0 (4 bytes).
    core::ptr::write_bytes((base + layout.velocity) as *mut u8, 0, 12);
}

/// The game calls the stub makes, behind one boundary: the handler runs them
/// for real, the differential seam records them.
pub trait Effects {
    /// The local chat printer: `(client, text, len)`.
    ///
    /// # Safety
    /// `client` is the mapped client struct.
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]);
    /// Enter the damage function past its entry with the stub's frame.
    ///
    /// # Safety
    /// `client` is the mapped client struct and the pointers are readable.
    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64);
}

/// The continuation after [`apply`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// Not a command: call the formatter as before.
    Formatter,
    /// The line was handled: return to `0x14003FB87` with `rdx = 0` so the
    /// resumed `test rdx,rdx; je` takes the chat epilogue.
    Consumed,
}

/// The `.kill` half: dead players do nothing, otherwise clear the guards,
/// enter the damage function and restore the fly flags.
///
/// # Safety
/// `client` must be the mapped client struct.
/// The `.kill` half with one build's client offsets.
///
/// # Safety
/// `client` must be the mapped client struct of that build.
unsafe fn kill_with<E: Effects>(client: *mut u8, effects: &mut E, layout: &BackLayout) {
    let base = client as usize;
    if core::ptr::read_unaligned((base + layout.dead) as *const u8) != 0 {
        return;
    }
    let fly_capability = core::ptr::read_unaligned((base + layout.fly_capability) as *const u8);
    let fly_toggle = core::ptr::read_unaligned((base + layout.fly_toggle) as *const u8);
    core::ptr::write_unaligned((base + layout.fly_capability) as *mut u8, 0);
    core::ptr::write_unaligned((base + layout.fly_toggle) as *mut u8, 0);
    core::ptr::write_unaligned((base + layout.hurt_cooldown) as *mut u32, 0);
    let health = core::ptr::read_unaligned((base + layout.health) as *const u32);
    let zero_vec = [0u8; 16];
    let mut cause = [0u8; 4];
    cause.copy_from_slice(CAUSE);
    effects.damage(client, health.wrapping_add(1000), zero_vec.as_ptr(),
                   cause.as_ptr(), CAUSE_INDEX);
    core::ptr::write_unaligned((base + layout.fly_capability) as *mut u8, fly_capability);
    core::ptr::write_unaligned((base + layout.fly_toggle) as *mut u8, fly_toggle);
}

/// The stub's effectful half: match, then run the command through `effects`.
///
/// # Safety
/// `client` must point to the mapped client struct (or be null) and `effects`
/// must accept the client pointer.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], effects: &mut E) -> Action {
    apply_with(client, line, effects, &BACK_LAYOUT_1602)
}

/// [`apply`] with one build's client offsets.
///
/// # Safety
/// `client` must point to the mapped client struct of that build (or be null)
/// and `effects` must accept the client pointer.
pub unsafe fn apply_with<E: Effects>(client: *mut u8, line: &[u8], effects: &mut E,
                                    layout: &BackLayout) -> Action {
    if client.is_null() {
        return Action::Formatter;
    }
    match command(line) {
        None => Action::Formatter,
        Some(Command::Back) => {
            match back_outcome_with(client, layout) {
                BackOutcome::Snap => {
                    snap_with(client, layout);
                    effects.print(client, MSG_OK);
                }
                BackOutcome::NoDeath => effects.print(client, MSG_NONE),
                BackOutcome::OtherRealm => effects.print(client, MSG_OTHER),
            }
            Action::Consumed
        }
        Some(Command::Kill) => {
            kill_with(client, effects, layout);
            Action::Consumed
        }
    }
}

/// Damage call captured by the test probe (`DamageProbe` field order).
#[repr(C)]
#[derive(Clone, Copy)]
pub struct DamageProbe {
    pub rcx: u64,
    pub rdx: u64,
    pub r8: u64,
    pub r9: u64,
    pub arg5: u64,
    pub arg6: u64,
    pub rsp_mod16: u64,
    /// The 2001/2103 frame slots (the damage function's stack args sit
    /// 0x20 higher there than in the 1602 frame).
    pub arg5_hi: u64,
    pub arg6_hi: u64,
}

impl DamageProbe {
    pub const fn zero() -> Self {
        DamageProbe { rcx: 0, rdx: 0, r8: 0, r9: 0, arg5: 0, arg6: 0,
                      rsp_mod16: 0, arg5_hi: 0, arg6_hi: 0 }
    }
}

/// Written by `pebble_test_damage_probe` (see the `global_asm!` below).
#[no_mangle]
pub static mut PEBBLE_TEST_DAMAGE_PROBE: DamageProbe = DamageProbe::zero();

core::arch::global_asm!(concat!(
    ".intel_syntax noprefix\n",
    ".text\n",
    ".p2align 4\n",
    ".global pebble_test_damage_probe\n",
    "pebble_test_damage_probe:\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE], rcx\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 8], rdx\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 16], r8\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 24], r9\n",
    "mov rax, qword ptr [rsp + 0x20]\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 32], rax\n",
    "mov rax, qword ptr [rsp + 0x28]\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 40], rax\n",
    "mov rax, qword ptr [rsp + 0x40]\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 56], rax\n",
    "mov rax, qword ptr [rsp + 0x48]\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 64], rax\n",
    "mov rax, rsp\n",
    "and rax, 15\n",
    "mov qword ptr [rip + PEBBLE_TEST_DAMAGE_PROBE + 48], rax\n",
    // Emulate the damage function's epilogue: pop its frame (three entry
    // pushes + our cleanup address) and jump to the cleanup.
    "mov rax, qword ptr [rsp + 0x18]\n",
    "lea rsp, [rsp + 0x20]\n",
    "jmp rax\n",
));

extern "C" {
    fn pebble_test_damage_probe();
}

/// One kill frame: the 1602 stub reserves 0x40 bytes below the aligned base
/// (arguments at `[rsp+0x20]`), the 2001/2103 stubs 0x50 (at `[rsp+0x40]`).
macro_rules! kill_frame {
    ($arg5:literal, $arg6:literal, $client:expr, $amount:expr, $zero_vec:expr,
     $cause:expr, $cause_index:expr, $damage:expr) => {
        core::arch::asm!(
            "mov r12, rsp",
            "and rsp, -16",
            // The stub's layout starts at the entry rsp; the extra 0x1B0
            // bytes keep even the callee's shadow-space accesses below the
            // aligned base (nothing it writes can reach this handler's frame).
            "sub rsp, 0x200",
            "mov qword ptr [rsp], 0",
            "mov qword ptr [rsp + 8], 0",
            "mov qword ptr [rsp + 0x10], 0",
            "lea rax, [rip + 2f]",
            "mov [rsp + 0x18], rax",
            concat!("mov qword ptr [rsp + ", $arg5, "], 4"),
            concat!("mov [rsp + ", $arg6, "], {cause_index}"),
            "jmp {damage}",
            "2:",
            "mov rsp, r12",
            // The damage routine's entry arguments, already in their slots.
            inlateout("rcx") $client => _,
            inlateout("rdx") $amount => _,
            inlateout("r8") $zero_vec => _,
            inlateout("r9") $cause => _,
            cause_index = in(reg) $cause_index,
            damage = in(reg) $damage,
            out("rax") _, lateout("r10") _, lateout("r11") _,
            lateout("r12") _,
            lateout("r13") _, lateout("r14") _, lateout("r15") _,
            out("xmm0") _, out("xmm1") _, out("xmm2") _, out("xmm3") _,
            out("xmm4") _, out("xmm5") _,
            options(nostack),
        )
    };
}

/// Enter the damage function at the build's damage entry with the stub's
/// frame, then return once it unwinds to the cleanup label.
///
/// The callee expects the three entry pushes already done, its stack arguments
/// at `arg_offset`/`arg_offset+8`, and a 16-aligned `rsp`; the frame's cleanup
/// address at `[rsp+0x18]` is where its epilogue returns to.  `r13`/`r14`/`r15`
/// are popped from the frame by the epilogue, so they are declared clobbers and
/// the compiler keeps the caller's values.
///
/// # Safety
/// `damage` must be the live damage entry (or the test probe) and the pointers
/// readable.
#[inline(never)]
pub unsafe fn kill_call(client: *mut u8, amount: u32, zero_vec: *const u8,
                        cause: *const u8, cause_index: u64, damage: usize,
                        arg_offset: usize) {
    match arg_offset {
        0x40 => kill_frame!("0x40", "0x48", client, amount, zero_vec, cause,
                             cause_index, damage),
        _ => kill_frame!("0x20", "0x28", client, amount, zero_vec, cause,
                         cause_index, damage),
    }
}

/// Observable result of one seam run, mirrored field by field by the assembly
/// oracle in `_re/native_checks/back_command.py`.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Outcome {
    /// 0 = formatter, 1 = the line was handled.
    pub path: u32,
    pub msg: [u8; 96],
    pub msg_len: u32,
    /// Client passed to the damage entry.
    pub damage_client: u64,
    /// Damage amount (`health + 1000`, wrapping).
    pub damage_amount: u32,
    /// Stack argument at `[rsp+0x20]` (cause length).
    pub damage_arg5: u64,
    /// Stack argument at `[rsp+0x28]` (cause index).
    pub damage_arg6: u64,
    /// Stack argument at `[rsp+0x40]` (cause length, 2001/2103 frame).
    pub damage_arg5_hi: u64,
    /// Stack argument at `[rsp+0x48]` (cause index, 2001/2103 frame).
    pub damage_arg6_hi: u64,
    /// `rsp % 16` at the damage entry (must be 0).
    pub damage_rsp_mod16: u32,
    /// The 16 bytes at the `r8` argument.
    pub damage_zero: [u8; 16],
    /// The 4 bytes at the `r9` argument.
    pub damage_cause: [u8; 4],
}

impl Outcome {
    pub const fn zero() -> Self {
        Outcome { path: 0, msg: [0; 96], msg_len: 0, damage_client: 0,
                  damage_amount: 0, damage_arg5: 0, damage_arg6: 0,
                  damage_arg5_hi: 0, damage_arg6_hi: 0,
                  damage_rsp_mod16: 0, damage_zero: [0; 16], damage_cause: [0; 4] }
    }
}

/// Differential seam for `_re/native_checks/back_command.py`: the same
/// [`apply`] the handler runs, with the printer recorded and the damage call
/// run against [`pebble_test_damage_probe`] instead of the game.
///
/// Returns `out.path`.
///
/// # Safety
/// `line` must point to `len` readable bytes, `client` to a mapped client
/// struct and `out` to a writable [`Outcome`].
unsafe fn seam(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
    layout: &BackLayout,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = Outcome::zero();
    if line.is_null() || client.is_null() {
        return 0;
    }
    let text = core::slice::from_raw_parts(line, len);
    let probe = pebble_test_damage_probe as unsafe extern "C" fn() as usize;
    let action = {
        let mut recorder = Recorder { out, damage: probe,
                                      arg_offset: layout.damage_arg_offset };
        apply_with(client as *mut u8, text, &mut recorder, layout)
    };
    out.path = match action {
        Action::Formatter => 0,
        Action::Consumed => 1,
    };
    out.path
}

#[no_mangle]
pub unsafe extern "C" fn pebble_test_back_command(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
) -> u32 {
    seam(line, len, client, out, &BACK_LAYOUT_1602)
}

/// 2103 seam: the same run against the 2103 client layout.
///
/// # Safety
/// As for [`pebble_test_back_command`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_back_command_2103(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
) -> u32 {
    seam(line, len, client, out, &BACK_LAYOUT_2103)
}

/// 2301 seam: the same run against the 2301 client layout.
///
/// # Safety
/// As for [`pebble_test_back_command`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_back_command_2301(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
) -> u32 {
    seam(line, len, client, out, &BACK_LAYOUT_2301)
}

/// 2801 seam: the same run against the 2801 client layout.
///
/// # Safety
/// As for [`pebble_test_back_command`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_back_command_2801(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
) -> u32 {
    seam(line, len, client, out, &BACK_LAYOUT_2801)
}

/// [`Effects`] that records the printer and runs the damage entry against the
/// probe.
struct Recorder<'a> {
    out: &'a mut Outcome,
    damage: usize,
    /// The kill frame's stack-argument offset of this build.
    arg_offset: usize,
}

impl Effects for Recorder<'_> {
    unsafe fn print(&mut self, _client: *mut u8, text: &[u8]) {
        let take = text.len().min(self.out.msg.len());
        self.out.msg[..take].copy_from_slice(&text[..take]);
        self.out.msg_len = take as u32;
    }

    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64) {
        kill_call(client, amount, zero_vec, cause, cause_index, self.damage,
                   self.arg_offset);
        let probe = core::ptr::read(&raw const PEBBLE_TEST_DAMAGE_PROBE);
        self.out.damage_client = probe.rcx;
        self.out.damage_amount = probe.rdx as u32;
        self.out.damage_arg5 = probe.arg5;
        self.out.damage_arg6 = probe.arg6;
        self.out.damage_arg5_hi = probe.arg5_hi;
        self.out.damage_arg6_hi = probe.arg6_hi;
        self.out.damage_rsp_mod16 = probe.rsp_mod16 as u32;
        for index in 0..16 {
            self.out.damage_zero[index] =
                core::ptr::read_unaligned((probe.r8 as usize + index) as *const u8);
        }
        for index in 0..4 {
            self.out.damage_cause[index] =
                core::ptr::read_unaligned((probe.r9 as usize + index) as *const u8);
        }
    }
}

/// The real game calls behind [`Effects`].
struct GameEffects;

impl Effects for GameEffects {
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA));
        call(client, text.as_ptr(), text.len())
    }

    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64) {
        let damage = game::va(DAMAGE_RESUME_VA) as usize;
        if damage == 0 {
            return;
        }
        kill_call(client, amount, zero_vec, cause, cause_index, damage, 0x20);
    }
}

/// Chat printer signature: `(client, text, len)`.
pub type PrintFn = unsafe extern "C" fn(*mut u8, *const u8, usize);

/// Continuation slot (manifest `original_export`): the launcher writes nothing
/// for a `call` entry, so the handler resolves [`FORMATTER_VA`] itself before
/// it returns [`ACTION_CALL_ORIGINAL`] (the trampoline jumps through it).
#[no_mangle]
pub static PEBBLE_ORIGINAL_BACK_COMMAND: AtomicU64 = AtomicU64::new(0);

/// The live formatter address, cached in the trampoline slot; 0 when the game
/// module is not loaded.
fn original_formatter() -> usize {
    let cached = PEBBLE_ORIGINAL_BACK_COMMAND.load(Ordering::Relaxed) as usize;
    if cached != 0 {
        return cached;
    }
    let base = game::module_base();
    if base == 0 {
        return 0;
    }
    let resolved = base + game::rva(FORMATTER_VA);
    PEBBLE_ORIGINAL_BACK_COMMAND.store(resolved as u64, Ordering::Relaxed);
    resolved
}

/// Distance from a `call`-entry `Context` to the hook site's `rsp`.
///
/// The trampoline runs `sub rsp, 0xD8` from `hook_rsp - 8` (the launcher's
/// `call` pushed the resume address), saves `Context` at `rsp + 0x20` and then
/// `call`s the handler - so `ctx = hook_rsp - 8 - 0xD8 + 0x20 = hook_rsp - 0xC0`.
/// Verified in game against the dumped client struct (its position field at
/// `+0x14550` held the client's own pose).
pub const CONTEXT_TO_HOOK_RSP: usize = 0xC0;

/// The client pointer at `[hook_rsp + 0x70]`.
///
/// # Safety
/// `ctx` is the trampoline's context of a `call` entry.
unsafe fn client_at(ctx: *mut Context) -> *mut u8 {
    let hook_rsp = ctx as usize + CONTEXT_TO_HOOK_RSP;
    core::ptr::read_unaligned((hook_rsp + CLIENT_STACK_OFFSET) as *const usize) as *mut u8
}

/// Call-entry handler at `0x14003FB82`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_back_command(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    let state = &mut *ctx;
    let client = client_at(ctx);
    let line: &[u8] = if state.rdx == 0 || state.rcx == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rcx as *const u8, state.rdx as usize)
    };
    match apply(client, line, &mut GameEffects) {
        Action::Formatter => {
            if original_formatter() == 0 {
                // Fail closed: never jump through an unresolved slot.
                return ACTION_RETURN;
            }
            ACTION_CALL_ORIGINAL
        }
        Action::Consumed => {
            // `test rdx,rdx; je <epilogue>` at the resume address.
            state.rdx = 0;
            ACTION_RETURN
        }
    }
}

// --------------------------------------------------------------------------- //
// build 2103
// --------------------------------------------------------------------------- //
//
// The 2103 hook is the post-dispatcher site 0x14007899F
// (`test al,al; jne epilogue`), a mid-function entry: the displaced branch is
// relative and cannot be replayed, so every path is ACTION_SKIP with its exact
// target selected.  The stub, its data block and the local-command rows stay
// Python (the rows own the stub entry and the flag-free data); only
// `back-command/chat-hook` is superseded.

pub const HOOK_VA_2103: usize = 0x14007899F;
/// `test al,al; jne 0x140078DE8` - the displaced bytes.
pub const ORIGINAL_2103: &[u8] =
    &[0x84, 0xC0, 0x0F, 0x85, 0x41, 0x04, 0x00, 0x00];
/// Continue of a non-command line (`cmp byte [rsi], 0x2f`).
pub const RESUME_VA_2103: usize = 0x1400789A7;
/// Chat epilogue of the 2103 chat-submit function.
pub const EPILOGUE_VA_2103: usize = 0x140078DE8;
/// 2103 local chat printer.
pub const PRINTER_VA_2103: usize = 0x14032BDB0;
/// 2103 damage function, entered after its three entry pushes.
pub const DAMAGE_RESUME_VA_2103: usize = 0x1403079B6;
/// The client pointer at `[rsp+0x70]` (the stub's source).
pub const CLIENT_STACK_OFFSET_2103: usize = 0x70;

/// 2103 continuation sled slot (unused: the displaced branch is never
/// replayed, but the entry shape requires it).
#[no_mangle]
pub static PEBBLE_ORIGINAL_BACK_COMMAND_2103: AtomicU64 = AtomicU64::new(0);
/// 2103 skip target slot (launcher default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_BACK_COMMAND_2103: AtomicU64 = AtomicU64::new(0);

fn select_2103(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_BACK_COMMAND_2103.store(target, Ordering::Relaxed);
    }
}

/// The real 2103 game calls behind [`Effects`].
struct GameEffects2103;

impl Effects for GameEffects2103 {
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA_2103));
        call(client, text.as_ptr(), text.len())
    }

    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64) {
        let damage = game::va(DAMAGE_RESUME_VA_2103) as usize;
        if damage == 0 {
            return;
        }
        kill_call(client, amount, zero_vec, cause, cause_index, damage, 0x40);
    }
}

/// 2103 mid-function handler at [`HOOK_VA_2103`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_back_command_2103(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_STACK_OFFSET_2103) as *const usize) as *mut u8;
    let line: &[u8] = if state.rdi == 0 || state.rsi == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    let target = select_target_2103(
        state.rax as u8,
        apply_with(client, line, &mut GameEffects2103, &BACK_LAYOUT_2103));
    select_2103(target);
    ACTION_SKIP
}

/// The 2103 continuation: a handled line goes to the chat epilogue, and a
/// non-command replays the displaced `test al,al; jne epilogue` by choosing
/// between the epilogue and the resume.
pub fn select_target_2103(al: u8, action: Action) -> usize {
    match action {
        Action::Consumed => EPILOGUE_VA_2103,
        Action::Formatter => {
            if al != 0 {
                EPILOGUE_VA_2103
            } else {
                RESUME_VA_2103
            }
        }
    }
}

extern "C" {
    fn pebble_tramp_back_command();
    fn pebble_tramp_back_command_2103();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_BACK_COMMAND: unsafe extern "C" fn() = pebble_tramp_back_command;

crate::pebble_trampoline!(
    pebble_tramp_back_command,
    pebble_handler_back_command,
    PEBBLE_ORIGINAL_BACK_COMMAND
);

/// 2103 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_BACK_COMMAND_2103: unsafe extern "C" fn() =
    pebble_tramp_back_command_2103;

crate::pebble_jmp_trampoline!(
    pebble_tramp_back_command_2103,
    pebble_handler_back_command_2103,
    PEBBLE_ORIGINAL_BACK_COMMAND_2103,
    PEBBLE_SKIP_BACK_COMMAND_2103
);

// --------------------------------------------------------------------------- //
// build 2301
// --------------------------------------------------------------------------- //
//
// Same post-dispatcher site as 2103, moved: 0x140078F1F
// (`test al,al; jne epilogue`), a mid-function entry whose displaced branch is
// relative, so every path is ACTION_SKIP with its exact target selected.  The
// stub, its data block and the local-command rows stay Python; only
// `back-command/chat-hook` is superseded.

pub const HOOK_VA_2301: usize = 0x140078F1F;
/// `test al,al; jne 0x140079368` - the displaced bytes.
pub const ORIGINAL_2301: &[u8] =
    &[0x84, 0xC0, 0x0F, 0x85, 0x41, 0x04, 0x00, 0x00];
/// Continue of a non-command line (`cmp byte [rsi], 0x2f`).
pub const RESUME_VA_2301: usize = 0x140078F27;
/// Chat epilogue of the 2301 chat-submit function.
pub const EPILOGUE_VA_2301: usize = 0x140079368;
/// 2301 local chat printer.
pub const PRINTER_VA_2301: usize = 0x14032B0A0;
/// 2301 damage function, entered after its three entry pushes (the prologue
/// and 0x3E8 frame are identical to 2103).
pub const DAMAGE_RESUME_VA_2301: usize = 0x140306956;
/// The client pointer at `[rsp+0x70]` (identical 0x540 frame to 2103).
pub const CLIENT_STACK_OFFSET_2301: usize = 0x70;

/// 2301 continuation sled slot (unused: the displaced branch is never
/// replayed, but the entry shape requires it).
#[no_mangle]
pub static PEBBLE_ORIGINAL_BACK_COMMAND_2301: AtomicU64 = AtomicU64::new(0);
/// 2301 skip target slot (launcher default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_BACK_COMMAND_2301: AtomicU64 = AtomicU64::new(0);

fn select_2301(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_BACK_COMMAND_2301.store(target, Ordering::Relaxed);
    }
}

/// The real 2301 game calls behind [`Effects`].
struct GameEffects2301;

impl Effects for GameEffects2301 {
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA_2301));
        call(client, text.as_ptr(), text.len())
    }

    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64) {
        let damage = game::va(DAMAGE_RESUME_VA_2301) as usize;
        if damage == 0 {
            return;
        }
        kill_call(client, amount, zero_vec, cause, cause_index, damage, 0x40);
    }
}

/// 2301 mid-function handler at [`HOOK_VA_2301`].
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_back_command_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_STACK_OFFSET_2301) as *const usize) as *mut u8;
    let line: &[u8] = if state.rdi == 0 || state.rsi == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    let target = select_target_2301(
        state.rax as u8,
        apply_with(client, line, &mut GameEffects2301, &BACK_LAYOUT_2301));
    select_2301(target);
    ACTION_SKIP
}

/// The 2301 continuation: a handled line goes to the chat epilogue, and a
/// non-command replays the displaced `test al,al; jne epilogue` by choosing
/// between the epilogue and the resume.
pub fn select_target_2301(al: u8, action: Action) -> usize {
    match action {
        Action::Consumed => EPILOGUE_VA_2301,
        Action::Formatter => {
            if al != 0 {
                EPILOGUE_VA_2301
            } else {
                RESUME_VA_2301
            }
        }
    }
}

extern "C" {
    fn pebble_tramp_back_command_2301();
}

/// 2301 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_BACK_COMMAND_2301: unsafe extern "C" fn() =
    pebble_tramp_back_command_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_back_command_2301,
    pebble_handler_back_command_2301,
    PEBBLE_ORIGINAL_BACK_COMMAND_2301,
    PEBBLE_SKIP_BACK_COMMAND_2301
);

// --------------------------------------------------------------------------- //
// build 2801
// --------------------------------------------------------------------------- //
//
// Same post-dispatcher site, moved into the 2801 chat-submit function
// 0x14008A310: 0x14008A3BF (`test al,al; jne 0x14008A808`), resume
// 0x14008A3C7, epilogue 0x14008A808.  The 2801 chat function holds the client
// in `rbx` (`mov rbx,rcx` at 0x14008A384) and never writes `[rsp+0x70]`
// (where the 2301 handler reads it); the 2801 handler reads the client from
// the `JmpContext` register named by the launcher-written
// `PEBBLE_BACK_COMMAND_CLIENT_SLOT` slot (0x28 = rbx in
// `manifest/back_command-2801.json`).  The 2301 handler and manifest are
// unchanged.  Like 2103/2301 the stub, its data block and the local-command
// rows stay Python; only `back-command/chat-hook` is superseded.

pub const HOOK_VA_2801: usize = 0x14008A3BF;
/// `test al,al; jne 0x14008A808` - the displaced bytes.
pub const ORIGINAL_2801: &[u8] =
    &[0x84, 0xC0, 0x0F, 0x85, 0x41, 0x04, 0x00, 0x00];
/// Continue of a non-command line (`cmp byte [rsi], 0x2f`).
pub const RESUME_VA_2801: usize = 0x14008A3C7;
/// Chat epilogue of the 2801 chat-submit function.
pub const EPILOGUE_VA_2801: usize = 0x14008A808;
/// 2801 local chat printer.
pub const PRINTER_VA_2801: usize = 0x1403C5F60;
/// 2801 damage function, entered after its three entry pushes (the prologue
/// `push r15/r14/r13` is identical to 2301's).
pub const DAMAGE_RESUME_VA_2801: usize = 0x1403AA336;
/// `JmpContext` byte offset of the client register at the 2801 hook site
/// (`rbx` = 0x28), written from the manifest `slots` key
/// `PEBBLE_BACK_COMMAND_CLIENT_SLOT`.
pub const CLIENT_SLOT_2801: u64 = 0x28;

/// Byte offset of `JmpContext::rbx`.
pub const CTX_RBX: u64 = 0x28;
/// Byte offset of `JmpContext::rsi`.
pub const CTX_RSI: u64 = 0x38;
/// Byte offset of `JmpContext::rdi`.
pub const CTX_RDI: u64 = 0x40;
/// Byte offset of `JmpContext::r9`.
pub const CTX_R9: u64 = 0x50;
/// Byte offset of `JmpContext::r15`.
pub const CTX_R15: u64 = 0x80;

/// `JmpContext` byte offset of the client register at the 2801 hook site,
/// written by the launcher from the manifest `slots`
/// (`PEBBLE_BACK_COMMAND_CLIENT_SLOT` = `0x28`, `rbx`).  0 = fail closed.
#[no_mangle]
pub static PEBBLE_BACK_COMMAND_CLIENT_SLOT: AtomicU64 = AtomicU64::new(0);

/// Saved register `slot` of a `JmpContext`, by its byte offset.  An
/// unknown/unwritten slot is `None`: fail closed (the stock branch is
/// replayed, nothing is snapped or killed).
///
/// # Safety
/// `ctx` must be null or point at a live `JmpContext`.
unsafe fn register_at(ctx: *const JmpContext, slot: u64) -> Option<u64> {
    if ctx.is_null() {
        return None;
    }
    Some(match slot {
        CTX_RBX => (*ctx).rbx,
        CTX_RSI => (*ctx).rsi,
        CTX_RDI => (*ctx).rdi,
        CTX_R9 => (*ctx).r9,
        CTX_R15 => (*ctx).r15,
        _ => return None,
    })
}

/// 2801 continuation sled slot (unused: the displaced branch is never
/// replayed, but the entry shape requires it).
#[no_mangle]
pub static PEBBLE_ORIGINAL_BACK_COMMAND_2801: AtomicU64 = AtomicU64::new(0);
/// 2801 skip target slot (launcher default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_BACK_COMMAND_2801: AtomicU64 = AtomicU64::new(0);

fn select_2801(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_BACK_COMMAND_2801.store(target, Ordering::Relaxed);
    }
}

/// The real 2801 game calls behind [`Effects`].
struct GameEffects2801;

impl Effects for GameEffects2801 {
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA_2801));
        call(client, text.as_ptr(), text.len())
    }

    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64) {
        let damage = game::va(DAMAGE_RESUME_VA_2801) as usize;
        if damage == 0 {
            return;
        }
        kill_call(client, amount, zero_vec, cause, cause_index, damage, 0x40);
    }
}

/// 2801 mid-function handler at [`HOOK_VA_2801`] (client in the register
/// named by [`PEBBLE_BACK_COMMAND_CLIENT_SLOT`], `rsi`/`rdi` = line).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_back_command_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let line: &[u8] = if state.rdi == 0 || state.rsi == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    let slot = PEBBLE_BACK_COMMAND_CLIENT_SLOT.load(Ordering::Relaxed);
    let client = match register_at(ctx, slot) {
        Some(pointer) => pointer as *mut u8,
        None => core::ptr::null_mut(),   // unwritten slot: stock branch
    };
    let target = select_target_2801(
        state.rax as u8,
        apply_with(client, line, &mut GameEffects2801, &BACK_LAYOUT_2801));
    select_2801(target);
    ACTION_SKIP
}

/// The 2801 continuation: a handled line goes to the chat epilogue, and a
/// non-command replays the displaced `test al,al; jne epilogue` by choosing
/// between the epilogue and the resume.
pub fn select_target_2801(al: u8, action: Action) -> usize {
    match action {
        Action::Consumed => EPILOGUE_VA_2801,
        Action::Formatter => {
            if al != 0 {
                EPILOGUE_VA_2801
            } else {
                RESUME_VA_2801
            }
        }
    }
}

extern "C" {
    fn pebble_tramp_back_command_2801();
}

/// 2801 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_BACK_COMMAND_2801: unsafe extern "C" fn() =
    pebble_tramp_back_command_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_back_command_2801,
    pebble_handler_back_command_2801,
    PEBBLE_ORIGINAL_BACK_COMMAND_2801,
    PEBBLE_SKIP_BACK_COMMAND_2801
);

/// Registry entry: the stub, its data and the chat hook are all superseded.
pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Call,
        trampoline_export: "PEBBLE_TRAMP_BACK_COMMAND",
        exclude_patches: &[
            ("back-command", "stub"),
            ("back-command", "data"),
            ("back-command", "chat-hook"),
        ],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn commands_match_case_insensitively_with_trailing_space() {
        for line in [&b".back"[..], b"/back", b".BACK", b".back ", b"/Back\tx",
                     b".kill", b"/kill", b".KILL", b".kill  "] {
            assert!(command(line).is_some(), "{line:?}");
        }
        assert_eq!(command(b".back"), Some(Command::Back));
        assert_eq!(command(b"/kill"), Some(Command::Kill));
    }

    #[test]
    fn non_commands_do_not_match() {
        for line in [&b""[..], b"back", b".backx", b".killx", b".tp 1 2 3",
                     b"hello", b".bac", b".killy", b"xback", b".back9"] {
            assert_eq!(command(line), None, "{line:?}");
        }
    }

    #[test]
    fn back_outcome_covers_every_realm_branch() {
        let mut client = vec![0u8; DEATH_REALM_PTR + 8];
        let write = |client: &mut [u8], offset: usize, value: u64| {
            client[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        };
        // No death recorded.
        write(&mut client, DEATH_REALM_LEN, TAG_NONE);
        assert_eq!(unsafe { back_outcome(client.as_mut_ptr()) }, BackOutcome::NoDeath);
        // Zero key: same realm only when the current tag is absent (-1).
        write(&mut client, DEATH_REALM_LEN, 0);
        write(&mut client, REALM_TAG, u64::MAX);
        assert_eq!(unsafe { back_outcome(client.as_mut_ptr()) }, BackOutcome::Snap);
        write(&mut client, REALM_TAG, 0);
        assert_eq!(unsafe { back_outcome(client.as_mut_ptr()) }, BackOutcome::OtherRealm);
        // Keyed record: length, tag and bytes must all match.
        let key = [1u8, 2, 3, 4];
        let recorded = client.len();
        client.extend_from_slice(&key);
        let current = client.len();
        client.extend_from_slice(&key);
        let base = client.as_ptr() as usize;
        write(&mut client, DEATH_REALM_PTR, (base + recorded) as u64);
        write(&mut client, DEATH_REALM_LEN, key.len() as u64);
        write(&mut client, REALM_LEN, key.len() as u64);
        write(&mut client, REALM_PTR, (base + current) as u64);
        write(&mut client, REALM_TAG, 0);
        assert_eq!(unsafe { back_outcome(client.as_mut_ptr()) }, BackOutcome::Snap);
        client[current + 3] = 9;
        assert_eq!(unsafe { back_outcome(client.as_mut_ptr()) }, BackOutcome::OtherRealm);
        // Too long a key is refused.
        client[current + 3] = 4;
        write(&mut client, DEATH_REALM_LEN, MAX_REALM_KEY + 1);
        assert_eq!(unsafe { back_outcome(client.as_mut_ptr()) }, BackOutcome::OtherRealm);
    }

    #[test]
    fn snap_writes_position_previous_and_zero_velocity() {
        let mut client = vec![0u8; VELOCITY + 12];
        let death = [10.0f32, 20.0, 30.0];
        for (index, value) in death.iter().enumerate() {
            let at = DEATH_POS + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        unsafe { snap(client.as_mut_ptr()) };
        let read = |offset: usize, count: usize| -> Vec<f32> {
            (0..count).map(|index| {
                let at = offset + index * 4;
                f32::from_le_bytes(client[at..at + 4].try_into().unwrap())
            }).collect()
        };
        assert_eq!(read(POSITION, 3), vec![10.0, 20.5, 30.0]);
        assert_eq!(read(PREVIOUS, 3), vec![10.0, 20.5, 30.0]);
        assert_eq!(read(VELOCITY, 3), vec![0.0, 0.0, 0.0]);
    }

    #[test]
    fn seam_runs_the_kill_frame_through_the_probe() {
        let mut client = vec![0u8; FLY_TOGGLE + 2];
        client[HEALTH..HEALTH + 4].copy_from_slice(&7u32.to_le_bytes());
        client[FLY_CAPABILITY] = 1;
        client[FLY_TOGGLE] = 1;
        client[HURT_COOLDOWN..HURT_COOLDOWN + 4].copy_from_slice(&9u32.to_le_bytes());
        let mut out = Outcome::zero();
        let line = b".kill";
        let path = unsafe {
            pebble_test_back_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(out.damage_client, client.as_ptr() as u64);
        assert_eq!(out.damage_amount, 1007);
        assert_eq!(out.damage_arg5, 4);
        assert_eq!(out.damage_arg6, CAUSE_INDEX);
        assert_eq!(out.damage_rsp_mod16, 0);
        assert_eq!(out.damage_zero, [0u8; 16]);
        assert_eq!(&out.damage_cause, b"void");
        // The fly flags and the cooldown were cleared for the call and the
        // flags restored afterwards.
        assert_eq!(&client[FLY_CAPABILITY..FLY_TOGGLE + 1], &[1u8, 1]);
    }

    #[test]
    fn seam_kill_while_dead_does_nothing() {
        let mut client = vec![0u8; DEAD + 1];
        client[DEAD] = 1;
        let mut out = Outcome::zero();
        let line = b".kill";
        unsafe {
            pebble_test_back_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        };
        assert_eq!(out.damage_client, 0);
    }

    #[test]
    fn seam_records_back_replies() {
        let mut client = vec![0u8; DEATH_REALM_PTR + 8];
        client[DEATH_REALM_LEN..DEATH_REALM_LEN + 8]
            .copy_from_slice(&TAG_NONE.to_le_bytes());
        let mut out = Outcome::zero();
        let line = b".back";
        let path = unsafe {
            pebble_test_back_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(&out.msg[..out.msg_len as usize], MSG_NONE);
    }

    #[test]
    fn seam_passes_non_commands() {
        let mut client = vec![0u8; DEATH_REALM_PTR + 8];
        let mut out = Outcome::zero();
        let line = b"hello";
        let path = unsafe {
            pebble_test_back_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(out.msg_len, 0);
    }

    #[test]
    fn documented_addresses_are_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x3FB82);
        assert_eq!(rva(RESUME_VA), 0x3FB87);
        assert_eq!(rva(FORMATTER_VA), 0x71B1A0);
        assert_eq!(rva(EPILOGUE_VA), 0x46DB7);
        assert_eq!(rva(PRINTER_VA), 0x2C37B0);
        assert_eq!(rva(DAMAGE_RESUME_VA), 0x2A2BD6);
        assert_eq!(DEATH_POS, 0x13E40);
        assert_eq!(DEATH_REALM_LEN, 0x13E50);
        assert_eq!(DEATH_REALM_PTR, 0x13E58);
        assert_eq!(REALM_TAG, 0x1CC0);
        assert_eq!(REALM_LEN, 0x1CD8);
        assert_eq!(REALM_PTR, 0x1CE0);
        assert_eq!(POSITION, 0x14550);
        assert_eq!(PREVIOUS, 0x1455C);
        assert_eq!(VELOCITY, 0x14568);
        assert_eq!(HEALTH, 0x145A4);
        assert_eq!(HURT_COOLDOWN, 0x145AC);
        assert_eq!(DEAD, 0x1460C);
        assert_eq!(FLY_CAPABILITY, 0x14DF5);
        assert_eq!(FLY_TOGGLE, 0x14DF6);
    }

    #[test]
    fn registry_describes_the_chat_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Call);
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_BACK_COMMAND");
        assert_eq!(hooks[0].exclude_patches,
                   &[("back-command", "stub"), ("back-command", "data"),
                     ("back-command", "chat-hook")]);
    }

    // --- build 2103 ------------------------------------------------------ //

    #[test]
    fn documented_2103_addresses_match_the_python_stub() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2103), 0x7899F);
        assert_eq!(rva(RESUME_VA_2103), 0x789A7);
        assert_eq!(rva(EPILOGUE_VA_2103), 0x78DE8);
        assert_eq!(rva(PRINTER_VA_2103), 0x32BDB0);
        assert_eq!(rva(DAMAGE_RESUME_VA_2103), 0x3079B6);
        assert_eq!(IMAGE_BASE + 0x7899F, HOOK_VA_2103);
        assert_eq!(HOOK_VA_2103 + ORIGINAL_2103.len(), RESUME_VA_2103);
        // A different table, not the 1602 one.
        assert_ne!(BACK_LAYOUT_2103.position, BACK_LAYOUT_1602.position);
        assert_ne!(BACK_LAYOUT_2103.realm_tag, BACK_LAYOUT_1602.realm_tag);
        assert_ne!(BACK_LAYOUT_2103.death_pos, BACK_LAYOUT_1602.death_pos);
    }

    #[test]
    fn back_outcome_2103_reads_the_2103_layout() {
        let size = [DEATH_REALM_LEN_2103, DEATH_REALM_PTR_2103, REALM_TAG_2103,
                    REALM_LEN_2103, REALM_PTR_2103].into_iter().max().unwrap() + 8;
        let mut client = vec![0u8; size];
        let write = |client: &mut [u8], offset: usize, value: u64| {
            client[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        };
        write(&mut client, DEATH_REALM_LEN_2103, TAG_NONE);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2103) },
                   BackOutcome::NoDeath);
        // The 1602 offset must not be consulted: a zero-key record there is a
        // snap only when the 2103 realm tag is absent.
        write(&mut client, DEATH_REALM_LEN_2103, 0);
        write(&mut client, REALM_TAG_2103, u64::MAX);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2103) },
                   BackOutcome::Snap);
        write(&mut client, REALM_TAG_2103, 0);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2103) },
                   BackOutcome::OtherRealm);
        // Keyed record: length, tag and bytes must all match.
        let key = [1u8, 2, 3, 4];
        let recorded = client.len();
        client.extend_from_slice(&key);
        let current = client.len();
        client.extend_from_slice(&key);
        let base = client.as_ptr() as usize;
        write(&mut client, DEATH_REALM_PTR_2103, (base + recorded) as u64);
        write(&mut client, DEATH_REALM_LEN_2103, key.len() as u64);
        write(&mut client, REALM_LEN_2103, key.len() as u64);
        write(&mut client, REALM_PTR_2103, (base + current) as u64);
        write(&mut client, REALM_TAG_2103, 0);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2103) },
                   BackOutcome::Snap);
        client[current + 3] = 9;
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2103) },
                   BackOutcome::OtherRealm);
    }

    #[test]
    fn snap_2103_writes_the_2103_position_fields() {
        let mut client = vec![0u8; VELOCITY_2103 + 12];
        let death = [10.0f32, 20.0, 30.0];
        for (index, value) in death.iter().enumerate() {
            let at = DEATH_POS_2103 + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        unsafe { snap_with(client.as_mut_ptr(), &BACK_LAYOUT_2103) };
        let read = |offset: usize, index: usize| -> f32 {
            let at = offset + index * 4;
            f32::from_le_bytes(client[at..at + 4].try_into().unwrap())
        };
        assert_eq!([read(POSITION_2103, 0), read(POSITION_2103, 1),
                    read(POSITION_2103, 2)], [10.0, 20.5, 30.0]);
        assert_eq!([read(PREVIOUS_2103, 0), read(PREVIOUS_2103, 1),
                    read(PREVIOUS_2103, 2)], [10.0, 20.5, 30.0]);
        assert_eq!([read(VELOCITY_2103, 0), read(VELOCITY_2103, 1),
                    read(VELOCITY_2103, 2)], [0.0, 0.0, 0.0]);
    }

    #[test]
    fn documented_2301_addresses_and_layout() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2301), 0x7899F + 0x580);
        assert_eq!(rva(RESUME_VA_2301), 0x789A7 + 0x580);
        assert_eq!(rva(EPILOGUE_VA_2301), 0x78DE8 + 0x580);
        assert_eq!(rva(PRINTER_VA_2301), 0x32B0A0);
        assert_eq!(rva(DAMAGE_RESUME_VA_2301), 0x306956);
        assert_eq!(IMAGE_BASE + 0x78F1F, HOOK_VA_2301);
        assert_eq!(HOOK_VA_2301 + ORIGINAL_2301.len(), RESUME_VA_2301);
        // The 2301 layout is a different table, not the 2103 one.
        assert_ne!(BACK_LAYOUT_2301.position, BACK_LAYOUT_2103.position);
        assert_ne!(BACK_LAYOUT_2301.realm_tag, BACK_LAYOUT_2103.realm_tag);
        assert_ne!(BACK_LAYOUT_2301.death_pos, BACK_LAYOUT_2103.death_pos);
        assert_eq!(BACK_LAYOUT_2301.damage_arg_offset, 0x40);
    }

    #[test]
    fn back_outcome_2301_reads_the_2301_layout() {
        let size = [DEATH_REALM_LEN_2301, DEATH_REALM_PTR_2301, REALM_TAG_2301,
                    REALM_LEN_2301, REALM_PTR_2301].into_iter().max().unwrap() + 8;
        let mut client = vec![0u8; size];
        let write = |client: &mut [u8], offset: usize, value: u64| {
            client[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        };
        write(&mut client, DEATH_REALM_LEN_2301, TAG_NONE);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2301) },
                   BackOutcome::NoDeath);
        write(&mut client, DEATH_REALM_LEN_2301, 0);
        write(&mut client, REALM_TAG_2301, u64::MAX);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2301) },
                   BackOutcome::Snap);
    }

    #[test]
    fn the_2301_selection_replays_the_displaced_branch() {
        assert_eq!(select_target_2301(0, Action::Formatter), RESUME_VA_2301);
        assert_eq!(select_target_2301(1, Action::Formatter), EPILOGUE_VA_2301);
        assert_eq!(select_target_2301(0, Action::Consumed), EPILOGUE_VA_2301);
        assert_eq!(select_target_2301(1, Action::Consumed), EPILOGUE_VA_2301);
    }

    #[test]
    fn the_2103_selection_replays_the_displaced_branch() {
        assert_eq!(select_target_2103(0, Action::Formatter), RESUME_VA_2103);
        assert_eq!(select_target_2103(1, Action::Formatter), EPILOGUE_VA_2103);
        assert_eq!(select_target_2103(0, Action::Consumed), EPILOGUE_VA_2103);
        assert_eq!(select_target_2103(1, Action::Consumed), EPILOGUE_VA_2103);
    }

    #[test]
    fn seam_2103_kill_uses_the_2103_fields() {
        let mut client = vec![0u8; FLY_TOGGLE_2103 + 1];
        client[HEALTH_2103..HEALTH_2103 + 4].copy_from_slice(&7u32.to_le_bytes());
        client[FLY_CAPABILITY_2103] = 1;
        client[FLY_TOGGLE_2103] = 1;
        let mut out = Outcome::zero();
        let line = b".kill";
        let path = unsafe {
            pebble_test_back_command_2103(line.as_ptr(), line.len(),
                                          client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(out.damage_amount, 1007);
        assert_eq!(out.damage_rsp_mod16, 0);
        assert_eq!(&client[FLY_CAPABILITY_2103..FLY_TOGGLE_2103 + 1], &[1u8, 1]);
    }

    // --- build 2801 ------------------------------------------------------ //

    #[test]
    fn documented_2801_addresses_and_layout() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2801), 0x8A3BF);
        assert_eq!(rva(RESUME_VA_2801), 0x8A3C7);
        assert_eq!(rva(EPILOGUE_VA_2801), 0x8A808);
        assert_eq!(rva(PRINTER_VA_2801), 0x3C5F60);
        assert_eq!(rva(DAMAGE_RESUME_VA_2801), 0x3AA336);
        assert_eq!(IMAGE_BASE + 0x8A3BF, HOOK_VA_2801);
        assert_eq!(HOOK_VA_2801 + ORIGINAL_2801.len(), RESUME_VA_2801);
        assert_eq!(CLIENT_SLOT_2801, 0x28);
        // The 2801 layout is its own table, not the 2301 one.
        assert_ne!(BACK_LAYOUT_2801.position, BACK_LAYOUT_2301.position);
        assert_ne!(BACK_LAYOUT_2801.realm_tag, BACK_LAYOUT_2301.realm_tag);
        assert_ne!(BACK_LAYOUT_2801.death_pos, BACK_LAYOUT_2301.death_pos);
        assert_eq!(BACK_LAYOUT_2801.damage_arg_offset, 0x40);
        assert_eq!(BACK_LAYOUT_2801.death_pos, 0x100B8);
        assert_eq!(BACK_LAYOUT_2801.death_realm_len, 0x10090);
        assert_eq!(BACK_LAYOUT_2801.death_realm_ptr, 0x10098);
        assert_eq!(BACK_LAYOUT_2801.realm_tag, 0xFD00);
        assert_eq!(BACK_LAYOUT_2801.realm_ptr, 0xFD20);
        assert_eq!(BACK_LAYOUT_2801.realm_len, 0xFD28);
        assert_eq!(BACK_LAYOUT_2801.health, 0x1BCAC);
        assert_eq!(BACK_LAYOUT_2801.dead, 0x1BD14);
        assert_eq!(BACK_LAYOUT_2801.fly_capability, 0x1C299);
        assert_eq!(BACK_LAYOUT_2801.fly_toggle, 0x1C29A);
    }

    #[test]
    fn back_outcome_2801_reads_the_2801_layout() {
        let size = [DEATH_REALM_LEN_2801, DEATH_REALM_PTR_2801, REALM_TAG_2801,
                    REALM_LEN_2801, REALM_PTR_2801].into_iter().max().unwrap() + 8;
        let mut client = vec![0u8; size];
        let write = |client: &mut [u8], offset: usize, value: u64| {
            client[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
        };
        write(&mut client, DEATH_REALM_LEN_2801, TAG_NONE);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2801) },
                   BackOutcome::NoDeath);
        write(&mut client, DEATH_REALM_LEN_2801, 0);
        write(&mut client, REALM_TAG_2801, u64::MAX);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2801) },
                   BackOutcome::Snap);
        write(&mut client, REALM_TAG_2801, 0);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2801) },
                   BackOutcome::OtherRealm);
        let key = [1u8, 2, 3, 4];
        let recorded = client.len();
        client.extend_from_slice(&key);
        let current = client.len();
        client.extend_from_slice(&key);
        let base = client.as_ptr() as usize;
        write(&mut client, DEATH_REALM_PTR_2801, (base + recorded) as u64);
        write(&mut client, DEATH_REALM_LEN_2801, key.len() as u64);
        write(&mut client, REALM_LEN_2801, key.len() as u64);
        write(&mut client, REALM_PTR_2801, (base + current) as u64);
        write(&mut client, REALM_TAG_2801, 0);
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2801) },
                   BackOutcome::Snap);
        client[current + 3] = 9;
        assert_eq!(unsafe { back_outcome_with(client.as_mut_ptr(), &BACK_LAYOUT_2801) },
                   BackOutcome::OtherRealm);
    }

    #[test]
    fn snap_2801_writes_the_2801_position_fields() {
        let mut client = vec![0u8; VELOCITY_2801 + 12];
        let death = [10.0f32, 20.0, 30.0];
        for (index, value) in death.iter().enumerate() {
            let at = DEATH_POS_2801 + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        unsafe { snap_with(client.as_mut_ptr(), &BACK_LAYOUT_2801) };
        let read = |offset: usize, index: usize| -> f32 {
            let at = offset + index * 4;
            f32::from_le_bytes(client[at..at + 4].try_into().unwrap())
        };
        assert_eq!([read(POSITION_2801, 0), read(POSITION_2801, 1),
                    read(POSITION_2801, 2)], [10.0, 20.5, 30.0]);
        assert_eq!([read(PREVIOUS_2801, 0), read(PREVIOUS_2801, 1),
                    read(PREVIOUS_2801, 2)], [10.0, 20.5, 30.0]);
        assert_eq!([read(VELOCITY_2801, 0), read(VELOCITY_2801, 1),
                    read(VELOCITY_2801, 2)], [0.0, 0.0, 0.0]);
    }

    #[test]
    fn the_2801_selection_replays_the_displaced_branch() {
        assert_eq!(select_target_2801(0, Action::Formatter), RESUME_VA_2801);
        assert_eq!(select_target_2801(1, Action::Formatter), EPILOGUE_VA_2801);
        assert_eq!(select_target_2801(0, Action::Consumed), EPILOGUE_VA_2801);
        assert_eq!(select_target_2801(1, Action::Consumed), EPILOGUE_VA_2801);
    }

    #[test]
    fn seam_2801_kill_uses_the_2801_fields() {
        let mut client = vec![0u8; FLY_TOGGLE_2801 + 1];
        client[HEALTH_2801..HEALTH_2801 + 4].copy_from_slice(&7u32.to_le_bytes());
        client[FLY_CAPABILITY_2801] = 1;
        client[FLY_TOGGLE_2801] = 1;
        let mut out = Outcome::zero();
        let line = b".kill";
        let path = unsafe {
            pebble_test_back_command_2801(line.as_ptr(), line.len(),
                                           client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(out.damage_amount, 1007);
        assert_eq!(out.damage_arg5_hi, 4);
        assert_eq!(out.damage_arg6_hi, CAUSE_INDEX);
        assert_eq!(out.damage_rsp_mod16, 0);
        assert_eq!(&out.damage_cause, b"void");
        assert_eq!(&client[FLY_CAPABILITY_2801..FLY_TOGGLE_2801 + 1], &[1u8, 1]);
    }

    #[test]
    fn seam_2801_records_back_replies() {
        let mut client = vec![0u8; DEATH_REALM_PTR_2801 + 8];
        client[DEATH_REALM_LEN_2801..DEATH_REALM_LEN_2801 + 8]
            .copy_from_slice(&TAG_NONE.to_le_bytes());
        let mut out = Outcome::zero();
        let line = b".back";
        let path = unsafe {
            pebble_test_back_command_2801(line.as_ptr(), line.len(),
                                           client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(&out.msg[..out.msg_len as usize], MSG_NONE);
    }

    #[test]
    fn the_2801_client_register_slot_names_rbx() {
        let mut ctx: JmpContext = unsafe { core::mem::zeroed() };
        ctx.rbx = 0x1234_5678;
        ctx.rsi = 0x1111_1111;
        ctx.rdi = 0x2222_2222;
        assert_eq!(unsafe { register_at(&ctx, CTX_RBX) }, Some(0x1234_5678));
        assert_eq!(unsafe { register_at(&ctx, CTX_RSI) }, Some(0x1111_1111));
        assert_eq!(unsafe { register_at(&ctx, CTX_RDI) }, Some(0x2222_2222));
        assert_eq!(unsafe { register_at(&ctx, 0) }, None, "unwritten slot fails closed");
        assert_eq!(unsafe { register_at(&ctx, 0x70) }, None, "unknown slot fails closed");
        assert_eq!(unsafe { register_at(core::ptr::null(), CTX_RBX) }, None);
    }

    #[test]
    fn the_2801_manifest_carries_the_hook_and_slot() {
        let manifest = include_str!("../../manifest/back_command-2801.json");
        assert!(manifest.contains("\"id\": \"back_command.chat\""));
        assert!(manifest.contains("\"hook_va\": \"0x14008A3BF\""));
        assert!(manifest.contains("\"original\": \"84c00f8541040000\""));
        assert!(manifest.contains("\"resume_va\": \"0x14008A3C7\""));
        assert!(manifest.contains("\"skip_va\": \"0x14008A808\""));
        assert!(manifest.contains("\"original_export\": \"PEBBLE_ORIGINAL_BACK_COMMAND_2801\""));
        assert!(manifest.contains("\"skip_export\": \"PEBBLE_SKIP_BACK_COMMAND_2801\""));
        assert!(manifest.contains("\"trampoline_export\": \"PEBBLE_TRAMP_BACK_COMMAND_2801\""));
        assert!(manifest.contains("\"PEBBLE_BACK_COMMAND_CLIENT_SLOT\": \"0x28\""));
        assert!(manifest.contains("\"builds\": [\"2801\"]"));
        assert!(manifest.contains("[\"back-command\", \"chat-hook\"]"));
    }
}
