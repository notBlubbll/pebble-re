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
use crate::{Context, Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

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
    let base = client as usize;
    let record_len = field(base, DEATH_REALM_LEN);
    if record_len == TAG_NONE {
        return BackOutcome::NoDeath;
    }
    if (record_len as i64) <= 0 {
        return if field(base, REALM_TAG) != u64::MAX {
            BackOutcome::OtherRealm
        } else {
            BackOutcome::Snap
        };
    }
    if record_len > MAX_REALM_KEY {
        return BackOutcome::OtherRealm;
    }
    if field(base, REALM_TAG) == u64::MAX {
        return BackOutcome::OtherRealm;
    }
    if record_len != field(base, REALM_LEN) {
        return BackOutcome::OtherRealm;
    }
    let recorded = field(base, DEATH_REALM_PTR);
    let current = field(base, REALM_PTR);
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
    let base = client as usize;
    let source = (base + DEATH_POS) as *const f32;
    let x = core::ptr::read_unaligned(source);
    let y = core::ptr::read_unaligned(source.add(1)) + 0.5;
    let z = core::ptr::read_unaligned(source.add(2));
    for destination in [POSITION, PREVIOUS] {
        let target = (base + destination) as *mut f32;
        core::ptr::write_unaligned(target, x);
        core::ptr::write_unaligned(target.add(1), y);
        core::ptr::write_unaligned(target.add(2), z);
    }
    // movlps [vel], xmm0 (8 bytes) + movss [vel+8], xmm0 (4 bytes).
    core::ptr::write_bytes((base + VELOCITY) as *mut u8, 0, 12);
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
unsafe fn kill<E: Effects>(client: *mut u8, effects: &mut E) {
    let base = client as usize;
    if core::ptr::read_unaligned((base + DEAD) as *const u8) != 0 {
        return;
    }
    let fly_capability = core::ptr::read_unaligned((base + FLY_CAPABILITY) as *const u8);
    let fly_toggle = core::ptr::read_unaligned((base + FLY_TOGGLE) as *const u8);
    core::ptr::write_unaligned((base + FLY_CAPABILITY) as *mut u8, 0);
    core::ptr::write_unaligned((base + FLY_TOGGLE) as *mut u8, 0);
    core::ptr::write_unaligned((base + HURT_COOLDOWN) as *mut u32, 0);
    let health = core::ptr::read_unaligned((base + HEALTH) as *const u32);
    let zero_vec = [0u8; 16];
    let mut cause = [0u8; 4];
    cause.copy_from_slice(CAUSE);
    effects.damage(client, health.wrapping_add(1000), zero_vec.as_ptr(),
                   cause.as_ptr(), CAUSE_INDEX);
    core::ptr::write_unaligned((base + FLY_CAPABILITY) as *mut u8, fly_capability);
    core::ptr::write_unaligned((base + FLY_TOGGLE) as *mut u8, fly_toggle);
}

/// The stub's effectful half: match, then run the command through `effects`.
///
/// # Safety
/// `client` must point to the mapped client struct (or be null) and `effects`
/// must accept the client pointer.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], effects: &mut E) -> Action {
    if client.is_null() {
        return Action::Formatter;
    }
    match command(line) {
        None => Action::Formatter,
        Some(Command::Back) => {
            match back_outcome(client) {
                BackOutcome::Snap => {
                    snap(client);
                    effects.print(client, MSG_OK);
                }
                BackOutcome::NoDeath => effects.print(client, MSG_NONE),
                BackOutcome::OtherRealm => effects.print(client, MSG_OTHER),
            }
            Action::Consumed
        }
        Some(Command::Kill) => {
            kill(client, effects);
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
}

impl DamageProbe {
    pub const fn zero() -> Self {
        DamageProbe { rcx: 0, rdx: 0, r8: 0, r9: 0, arg5: 0, arg6: 0, rsp_mod16: 0 }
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

/// Enter the damage function at [`DAMAGE_RESUME_VA`] with the stub's frame,
/// then return once it unwinds to the cleanup label.
///
/// The callee expects the three entry pushes already done, its stack arguments
/// at `[rsp+0x20]`/`[rsp+0x28]`, and a 16-aligned `rsp`; the frame's cleanup
/// address at `[rsp+0x18]` is where its epilogue returns to.  `r13`/`r14`/`r15`
/// are popped from the frame by the epilogue, so they are declared clobbers and
/// the compiler keeps the caller's values.
///
/// # Safety
/// `damage` must be the live damage entry (or the test probe) and the pointers
/// readable.
#[inline(never)]
pub unsafe fn kill_call(client: *mut u8, amount: u32, zero_vec: *const u8,
                        cause: *const u8, cause_index: u64, damage: usize) {
    core::arch::asm!(
        "mov r12, rsp",
        "and rsp, -16",
        // The section 0x40 layout starts at the entry rsp; the extra 0x1C0
        // bytes keep even the callee's shadow-space accesses below the
        // aligned base (nothing it writes can reach this handler's frame).
        "sub rsp, 0x200",
        "mov qword ptr [rsp], 0",
        "mov qword ptr [rsp + 8], 0",
        "mov qword ptr [rsp + 0x10], 0",
        "lea rax, [rip + 2f]",
        "mov [rsp + 0x18], rax",
        "mov qword ptr [rsp + 0x20], 4",
        "mov [rsp + 0x28], {cause_index}",
        "jmp {damage}",
        "2:",
        "mov rsp, r12",
        // The contest routine's entry arguments, already in their slots.
        inlateout("rcx") client => _,
        inlateout("rdx") amount => _,
        inlateout("r8") zero_vec => _,
        inlateout("r9") cause => _,
        cause_index = in(reg) cause_index,
        damage = in(reg) damage,
        out("rax") _, lateout("r10") _, lateout("r11") _,
        lateout("r12") _,
        lateout("r13") _, lateout("r14") _, lateout("r15") _,
        out("xmm0") _, out("xmm1") _, out("xmm2") _, out("xmm3") _,
        out("xmm4") _, out("xmm5") _,
        options(nostack),
    );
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
#[no_mangle]
pub unsafe extern "C" fn pebble_test_back_command(
    line: *const u8,
    len: usize,
    client: *const u8,
    out: *mut Outcome,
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
        let mut recorder = Recorder { out, damage: probe };
        apply(client as *mut u8, text, &mut recorder)
    };
    out.path = match action {
        Action::Formatter => 0,
        Action::Consumed => 1,
    };
    out.path
}

/// [`Effects`] that records the printer and runs the damage entry against the
/// probe.
struct Recorder<'a> {
    out: &'a mut Outcome,
    damage: usize,
}

impl Effects for Recorder<'_> {
    unsafe fn print(&mut self, _client: *mut u8, text: &[u8]) {
        let take = text.len().min(self.out.msg.len());
        self.out.msg[..take].copy_from_slice(&text[..take]);
        self.out.msg_len = take as u32;
    }

    unsafe fn damage(&mut self, client: *mut u8, amount: u32, zero_vec: *const u8,
                     cause: *const u8, cause_index: u64) {
        kill_call(client, amount, zero_vec, cause, cause_index, self.damage);
        let probe = core::ptr::read(&raw const PEBBLE_TEST_DAMAGE_PROBE);
        self.out.damage_client = probe.rcx;
        self.out.damage_amount = probe.rdx as u32;
        self.out.damage_arg5 = probe.arg5;
        self.out.damage_arg6 = probe.arg6;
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
        kill_call(client, amount, zero_vec, cause, cause_index, damage);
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

extern "C" {
    fn pebble_tramp_back_command();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_BACK_COMMAND: unsafe extern "C" fn() = pebble_tramp_back_command;

crate::pebble_trampoline!(
    pebble_tramp_back_command,
    pebble_handler_back_command,
    PEBBLE_ORIGINAL_BACK_COMMAND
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
}
