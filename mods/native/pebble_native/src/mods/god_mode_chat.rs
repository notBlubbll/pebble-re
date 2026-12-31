//! god-mode chat half: `.godmode`/`.god` toggle and `.heal`, ported from the
//! chat section of the assembly stub `god_mode_1207.STUB`
//! (`mods/clientside/src/god_mode_1207.py`).
//!
//! The Python mod hooks the connected plain-chat path at `0x14003FB6D`
//! (`test rdi,rdi; je 0x14003FB7C`, 5 bytes) and jumps into the stub.  The
//! stub
//!
//! * with an empty line (`rdi == 0`) jumps to `0x14003FB7C` (the call site),
//! * with a line that is not `.`/`/`-prefixed jumps to `0x14003FB72` (the
//!   next hook in the chain),
//! * toggles the one-byte god flag on `.godmode`/`.god` and prints
//!   `God mode enabled.`/`God mode disabled.`,
//! * calls the client's max-health routine, stores the result in
//!   `client+0x145A4` and prints `Healed.` on `.heal`,
//! * and jumps to the chat epilogue after either command.
//!
//! This completes the mod whose damage half is `god_mode.damage`
//! (`src/mods/god_mode.rs`, the pilot).  The flag lives at the same address
//! the pilot reads (`0x142B8EAAB`, the Python stub's tail), so both hooks see
//! one flag; the pilot's doc records that the chat side owns it.
//!
//! The hook site is **mid-function**: the handler selects its continuation
//! (call site, next hook, or epilogue) instead of returning to one resume
//! address, and it reads the client from `[rsp+0x70]` at the hook site, which
//! [`JmpContext::rsp`] exposes ([`Entry::Jmp`]).
//!
//! The displaced `test rdi,rdi; je` contains a relative branch, so the
//! continuation sled must never run: every path returns `ACTION_SKIP` with the
//! exact target written into the skip slot.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "god-mode";
pub const HOOK_ID: &str = "god_mode.chat";

/// `test rdi,rdi; je 0x14003FB7C` - the five bytes the Python hook displaces.
pub const HOOK_VA: usize = 0x14003FB6D;
pub const ORIGINAL: &[u8] = &[0x48, 0x85, 0xFF, 0x74, 0x0A];
/// The `je` target for an empty line (the dispatcher call site).
pub const EMPTY_TARGET_VA: usize = 0x14003FB7C;
/// Where the non-empty, non-command path continues (the next hook).
pub const RESUME_VA: usize = 0x14003FB72;
/// Chat epilogue the command paths jump to.
pub const EPILOGUE_VA: usize = 0x140046DB7;

/// Max-health routine: `(client) -> i32`.
pub const MAX_HEALTH_VA: usize = 0x1400CF400;
/// Local chat printer: `(client, text, len)`.
pub const PRINTER_VA: usize = 0x1402C37B0;
/// Current/max health field `.heal` writes.
pub const HEALTH_OFFSET: usize = 0x145A4;
/// The client pointer lives at `[rsp+0x70]` at the hook site.
pub const CLIENT_STACK_OFFSET: usize = 0x70;

/// The god flag byte (shared with `god_mode.damage`).
pub const FLAG_VA: usize = 0x142B8EAAB;

// Build 2103: the chat-submit chain moved; `manifest/god_mode_chat-2103.json`
// overrides the base manifest for that build.
//
// The 2103 hook is at the plain-chat display path (`0x140078A46`), right before
// the `declined-dot mark` hook owned by slash-prefix (`0x140078A4E`).  The
// displaced `lea rax,[rsp+0x190]` is position-independent, so unlike 1602 the
// ordinary-chat path can replay it (`ACTION_CONTINUE`).

/// 2103 hook site (`lea rax,[rsp+0x190]`).
pub const HOOK_VA_2103: usize = 0x140078A46;
pub const ORIGINAL_2103: &[u8] =
    &[0x48, 0x8D, 0x84, 0x24, 0x90, 0x01, 0x00, 0x00];
/// The instruction after the displaced `lea` (the mark hook site).
pub const RESUME_VA_2103: usize = 0x140078A4E;
/// Chat epilogue of the 2103 chat-submit function.
pub const EPILOGUE_VA_2103: usize = 0x140078DE8;
/// 2103 max-health routine: `(client) -> i32`.
pub const MAX_HEALTH_VA_2103: usize = 0x1400E94F0;
/// 2103 local chat printer.
pub const PRINTER_VA_2103: usize = 0x14032BDB0;
/// 2103 current/max health field `.heal` writes.
pub const HEALTH_OFFSET_2103: usize = 0x19D90;
/// 2103 god flag byte (`god-mode` stub `0x143463B10` + `0x19B`).
pub const FLAG_VA_2103: usize = 0x143463CAB;
/// The client pointer at `[rsp+0x70]` (same frame layout as 1602).
pub const CLIENT_STACK_OFFSET_2103: usize = 0x70;

// Build 2301: the chat-submit function moved by +0x580 with an identical
// prologue and 0x540 frame; `manifest/god_mode_chat-2301.json` overrides the
// base manifest for that build.

/// 2301 hook site (`lea rax,[rsp+0x190]`).
pub const HOOK_VA_2301: usize = 0x140078FC6;
pub const ORIGINAL_2301: &[u8] =
    &[0x48, 0x8D, 0x84, 0x24, 0x90, 0x01, 0x00, 0x00];
/// The instruction after the displaced `lea` (the mark hook site).
pub const RESUME_VA_2301: usize = 0x140078FCE;
/// Chat epilogue of the 2301 chat-submit function (`jne` target at the hook).
pub const EPILOGUE_VA_2301: usize = 0x140079368;
/// 2301 max-health routine: `(client) -> i32` (same prologue and 0x128 frame
/// as the 2103 twin 0x1400E94F0).
pub const MAX_HEALTH_VA_2301: usize = 0x1400E93F0;
/// 2301 local chat printer.
pub const PRINTER_VA_2301: usize = 0x14032B0A0;
/// 2301 current/max health field `.heal` writes.
pub const HEALTH_OFFSET_2301: usize = 0x19F48;
    /// 2301 god flag byte: the `god-mode` stub's
    /// (`god_mode.damage::FLAG_VA_2301`, `text_padding + 0x380 + 0x19B`). The
    /// stub moved on 2026-12-23; the stub patch is what keeps that byte
    /// writable, and `god_mode.damage` reads the same address.
    pub const FLAG_VA_2301: usize = crate::mods::god_mode::FLAG_VA_2301;
/// The client pointer at `[rsp+0x70]` (identical 0x540 frame to 2103).
pub const CLIENT_STACK_OFFSET_2301: usize = 0x70;

// Build 2801: the chat-submit function is 0x14008a310 (2301 0x140078e70 +
// 0x114a0); `manifest/god_mode_chat-2801.json` overrides the base manifest
// for that build.
//
// On 2801 the chat function holds the client in `rbx` (`mov rbx,rcx` at
// 0x14008a384) and never writes `[rsp+0x70]` before the hook, so the handler
// reads the client from the register named by the launcher-written
// `PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` slot (JmpContext byte offset; 0x28 =
// rbx on 2801).  An unwritten/unknown slot fails closed (ACTION_CONTINUE).

/// 2801 hook site (`lea rax,[rsp+0x1a0]`).
pub const HOOK_VA_2801: usize = 0x14008A466;
pub const ORIGINAL_2801: &[u8] =
    &[0x48, 0x8D, 0x84, 0x24, 0xA0, 0x01, 0x00, 0x00];
/// The instruction after the displaced `lea` (the mark hook site).
pub const RESUME_VA_2801: usize = 0x14008A46E;
/// Chat epilogue of the 2801 chat-submit function (`je/jne` target).
pub const EPILOGUE_VA_2801: usize = 0x14008A808;
/// 2801 max-health routine: `(client) -> i32` (same `sub rsp,0x128` frame
/// as 2301 0x1400E93F0).
pub const MAX_HEALTH_VA_2801: usize = 0x1401084A0;
/// 2801 local chat printer.
pub const PRINTER_VA_2801: usize = 0x1403C5F60;
/// 2801 current/max health field `.heal` writes (offsets.md 0x19F48 ->
/// 0x1BCAC, 9 supports; `mov eax,[rsi+0x1bcac]` at 0x1403aabc6).
pub const HEALTH_OFFSET_2801: usize = 0x1BCAC;
/// 2801 god flag byte: the `god-mode` stub's
/// (`god_mode.damage::FLAG_VA_2801`, `text_padding + 0x380 + 0x19B`).
pub const FLAG_VA_2801: usize = crate::mods::god_mode::FLAG_VA_2801;

/// Byte offset of `JmpContext::rcx`.
pub const CTX_RCX: u64 = 0x18;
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
/// (`PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT` = `0x28`, `rbx`).  0 = fail closed.
#[no_mangle]
pub static PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT: AtomicU64 = AtomicU64::new(0);

/// Saved register `slot` of a `JmpContext`, by its byte offset.  An
/// unknown/unwritten slot is `None`: fail closed.
///
/// # Safety
/// `ctx` must be null or point at a live `JmpContext`.
unsafe fn register_at(ctx: *const JmpContext, slot: u64) -> Option<u64> {
    if ctx.is_null() {
        return None;
    }
    Some(match slot {
        CTX_RCX => (*ctx).rcx,
        CTX_RBX => (*ctx).rbx,
        CTX_RSI => (*ctx).rsi,
        CTX_RDI => (*ctx).rdi,
        CTX_R9 => (*ctx).r9,
        CTX_R15 => (*ctx).r15,
        _ => return None,
    })
}

pub const MSG_ON: &[u8] = b"\xc2\xa7aGod mode enabled.";
pub const MSG_OFF: &[u8] = b"\xc2\xa7cGod mode disabled.";
pub const MSG_HEAL: &[u8] = b"\xc2\xa7aHealed.";

/// What the stub does with one chat line.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Empty line: jump to the dispatcher call site.
    Empty,
    /// Ordinary chat: continue at the next hook.
    Pass,
    /// `.godmode`/`.god`: flip the flag, print the new state, epilogue.
    Toggle,
    /// `.heal`: set health to max, print, epilogue.
    Heal,
}

/// Parse one chat line exactly like the stub.
///
/// Commands are case-insensitive through `| 0x20` on every compared byte, may
/// be followed by spaces, tabs or more words, and must match exactly (a
/// longer word such as `.godmodex` is not a command).
pub fn decide(line: &[u8]) -> Decision {
    if line.is_empty() {
        return Decision::Empty;
    }
    if line[0] != b'.' && line[0] != b'/' {
        return Decision::Pass;
    }
    let len = line.len();
    // `.godmode`: len >= 8, [1..5] == "godm", [4..8] == "mode".
    if len >= 8
        && fold_eq(&line[1..5], b"godm")
        && fold_eq(&line[4..8], b"mode")
        && (len == 8 || line[8] == b' ' || line[8] == b'\t')
    {
        return Decision::Toggle;
    }
    // `.god`: len >= 4, [1..3] == "go", [3] == 'd'.
    if len >= 4
        && fold_eq(&line[1..3], b"go")
        && line[3] | 0x20 == b'd'
        && (len == 4 || line[4] == b' ' || line[4] == b'\t')
    {
        return Decision::Toggle;
    }
    // `.heal`: len >= 5, [1..5] == "heal".
    if len >= 5
        && fold_eq(&line[1..5], b"heal")
        && (len == 5 || line[5] == b' ' || line[5] == b'\t')
    {
        return Decision::Heal;
    }
    Decision::Pass
}

/// `or 0x20` on every byte, the stub's case fold, compared to `want`.
fn fold_eq(bytes: &[u8], want: &[u8]) -> bool {
    bytes.len() == want.len()
        && bytes.iter().zip(want).all(|(&byte, &expected)| byte | 0x20 == expected)
}

/// The flag value after a toggle.
pub fn toggled(flag: u8) -> u8 {
    flag ^ 1
}

/// The game calls the chat half makes, behind one boundary: the handler runs
/// them for real, the differential seam records them.
pub trait Effects {
    /// The client's max-health routine.
    ///
    /// # Safety
    /// `client` is the mapped client struct.
    unsafe fn max_health(&mut self, client: *mut u8) -> i32;
    /// The local chat printer.
    ///
    /// # Safety
    /// `client` is the mapped client struct.
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]);
}

/// The continuation the stub takes after [`apply`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// Empty line: jump to the dispatcher call site.
    Empty,
    /// Ordinary chat: continue at the next hook.
    Pass,
    /// A command ran: jump to the chat epilogue.
    Consumed,
}

/// The stub's effectful half: parse, then run the command through `effects`.
///
/// # Safety
/// `client` must point to the mapped client struct, `flag` to the god flag
/// byte and `effects` must accept the client pointer.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], flag: *mut u8,
                                effects: &mut E) -> Action {
    apply_at(client, line, flag, HEALTH_OFFSET, effects)
}

/// [`apply`] with the build's health field offset (the client struct moved
/// between builds; the command logic is identical).
///
/// # Safety
/// As for [`apply`]; `health_offset + 4` bytes at `client` must be writable.
pub unsafe fn apply_at<E: Effects>(client: *mut u8, line: &[u8], flag: *mut u8,
                                   health_offset: usize, effects: &mut E) -> Action {
    match decide(line) {
        Decision::Empty => Action::Empty,
        Decision::Pass => Action::Pass,
        Decision::Toggle => {
            let new = toggled(*flag);
            *flag = new;
            effects.print(client, if new != 0 { MSG_ON } else { MSG_OFF });
            Action::Consumed
        }
        Decision::Heal => {
            let max = effects.max_health(client);
            core::ptr::write_unaligned(
                (client as usize + health_offset) as *mut i32, max);
            effects.print(client, MSG_HEAL);
            Action::Consumed
        }
    }
}

/// Observable result of one seam run, mirrored field by field by the assembly
/// oracle in `_re/native_checks/god_mode_chat.py`.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct Outcome {
    /// 0 = empty line, 1 = pass, 2 = toggle (flag on), 3 = toggle (flag off),
    /// 4 = heal.
    pub path: u32,
    /// Flag byte after the run.
    pub flag: u8,
    /// Health field after the run.
    pub health: i32,
    /// Client passed to the max-health routine (0 when not called).
    pub max_health_client: u64,
    /// Printed message index: 0 none, 1 on, 2 off, 3 heal.
    pub print: u32,
    /// Client and length passed to the printer.
    pub print_client: u64,
    pub print_len: u64,
}

/// Differential seam for `_re/native_checks/god_mode_chat.py`: the same
/// decision and effects as the handler, with the game functions replaced by
/// recorded values.
///
/// Returns `out.path`.
///
/// # Safety
/// `line` must point to `len` readable bytes, `client` to a mapped client
/// struct, `flag` to one writable byte and `out` to a writable [`Outcome`].
unsafe fn seam(
    line: *const u8,
    len: usize,
    client: *const u8,
    flag: *mut u8,
    max_health: i32,
    out: *mut Outcome,
    health_offset: usize,
) -> u32 {
    if out.is_null() || flag.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = Outcome::default();
    if line.is_null() || client.is_null() {
        out.flag = *flag;
        return 0;
    }
    let text = core::slice::from_raw_parts(line, len);
    let client = client as usize;
    let health_ptr = (client + health_offset) as *mut i32;
    {
        let mut recorder = Recorder { out, max_health };
        match apply_at(client as *mut u8, text, flag, health_offset, &mut recorder) {
            Action::Empty => out.path = 0,
            Action::Pass => out.path = 1,
            Action::Consumed => {
                out.path = if out.print == 3 {
                    4
                } else if out.print == 1 {
                    2
                } else {
                    3
                };
            }
        }
    }
    out.flag = *flag;
    out.health = health_ptr.read_unaligned();
    out.path
}

#[no_mangle]
pub unsafe extern "C" fn pebble_test_god_mode_chat(
    line: *const u8,
    len: usize,
    client: *const u8,
    flag: *mut u8,
    max_health: i32,
    out: *mut Outcome,
) -> u32 {
    seam(line, len, client, flag, max_health, out, HEALTH_OFFSET)
}

/// 2103 seam: the same run against the 2103 health offset.
///
/// # Safety
/// As for [`pebble_test_god_mode_chat`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_god_mode_chat_2103(
    line: *const u8,
    len: usize,
    client: *const u8,
    flag: *mut u8,
    max_health: i32,
    out: *mut Outcome,
) -> u32 {
        seam(line, len, client, flag, max_health, out, HEALTH_OFFSET_2103)
    }

    /// 2301 seam: the same run against the 2301 health offset.
    ///
    /// # Safety
    /// As for [`pebble_test_god_mode_chat`].
    #[no_mangle]
    pub unsafe extern "C" fn pebble_test_god_mode_chat_2301(
        line: *const u8,
        len: usize,
        client: *const u8,
        flag: *mut u8,
        max_health: i32,
        out: *mut Outcome,
    ) -> u32 {
        seam(line, len, client, flag, max_health, out, HEALTH_OFFSET_2301)
    }

    /// 2801 seam: the same run against the 2801 health offset.
    ///
    /// # Safety
    /// As for [`pebble_test_god_mode_chat`].
    #[no_mangle]
    pub unsafe extern "C" fn pebble_test_god_mode_chat_2801(
        line: *const u8,
        len: usize,
        client: *const u8,
        flag: *mut u8,
        max_health: i32,
        out: *mut Outcome,
    ) -> u32 {
        seam(line, len, client, flag, max_health, out, HEALTH_OFFSET_2801)
    }

/// [`Effects`] that records every call into an [`Outcome`].
struct Recorder<'a> {
    out: &'a mut Outcome,
    max_health: i32,
}

impl Effects for Recorder<'_> {
    unsafe fn max_health(&mut self, client: *mut u8) -> i32 {
        self.out.max_health_client = client as u64;
        self.max_health
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        self.out.print = if text == MSG_ON {
            1
        } else if text == MSG_OFF {
            2
        } else {
            3
        };
        self.out.print_client = client as u64;
        self.out.print_len = text.len() as u64;
    }
}

/// The real game calls behind [`Effects`] for one build's addresses.
struct GameEffects {
    max_health_va: usize,
    printer_va: usize,
}

impl GameEffects {
    const fn new(max_health_va: usize, printer_va: usize) -> Self {
        GameEffects { max_health_va, printer_va }
    }
}

impl Effects for GameEffects {
    unsafe fn max_health(&mut self, client: *mut u8) -> i32 {
        let call: MaxHealthFn = core::mem::transmute(game::va(self.max_health_va));
        call(client)
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(self.printer_va));
        call(client, text.as_ptr(), text.len())
    }
}

/// Max-health routine signature: `(client) -> health`.
pub type MaxHealthFn = unsafe extern "C" fn(*mut u8) -> i32;
/// Chat printer signature: `(client, text, len)`.
pub type PrintFn = unsafe extern "C" fn(*mut u8, *const u8, usize);

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_CHAT: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_GOD_MODE_CHAT: AtomicU64 = AtomicU64::new(0);

/// Reads the client pointer at `[hook_rsp + 0x70]`.
///
/// # Safety
/// `hook_rsp` is the hook site's stack pointer.
unsafe fn client_at(hook_rsp: u64) -> *mut u8 {
    core::ptr::read_unaligned((hook_rsp as usize + CLIENT_STACK_OFFSET) as *const usize)
        as *mut u8
}

/// Store a live target in the skip slot when the module is mapped.
fn select_in(slot: &AtomicU64, target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        slot.store(target, Ordering::Relaxed);
    }
}

fn select(target_va: usize) {
    select_in(&PEBBLE_SKIP_GOD_MODE_CHAT, target_va);
}

/// Mid-function handler at `0x14003FB6D`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_chat(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let line: &[u8] = if state.rdi == 0 {
        &[]
    } else if state.r15 == 0 {
        // Fail closed: an unreadable line continues like ordinary chat.
        select(RESUME_VA);
        return ACTION_SKIP;
    } else {
        core::slice::from_raw_parts(state.r15 as *const u8, state.rdi as usize)
    };
    let target = match decide(line) {
        Decision::Empty => EMPTY_TARGET_VA,
        Decision::Pass => RESUME_VA,
        _ => {
            let client = client_at(state.rsp);
            let flag = game::va(FLAG_VA);
            if client.is_null() || flag.is_null() {
                RESUME_VA
            } else {
                match apply(client, line, flag,
                            &mut GameEffects::new(MAX_HEALTH_VA, PRINTER_VA)) {
                    Action::Consumed => EPILOGUE_VA,
                    _ => RESUME_VA,
                }
            }
        }
    };
    select(target);
    ACTION_SKIP
}

/// 2103 continuation sled slot (the displaced `lea` is replayed).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_CHAT_2103: AtomicU64 = AtomicU64::new(0);
/// 2103 skip target slot (the chat epilogue on a consumed command).
#[no_mangle]
pub static PEBBLE_SKIP_GOD_MODE_CHAT_2103: AtomicU64 = AtomicU64::new(0);

/// 2103 mid-function handler at [`HOOK_VA_2103`].
///
/// Ordinary chat and the empty line continue (the sled replays the displaced
/// `lea rax,[rsp+0x190]`); a consumed `.godmode`/`.god`/`.heal` skips to the
/// chat epilogue.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_chat_2103(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    // At the 2103 site the chat text is rsi and its length rdi (the 1602
    // site had the text in r15).
    let line: &[u8] = if state.rdi == 0 {
        &[]
    } else if state.rsi == 0 {
        return ACTION_CONTINUE; // fail closed: unreadable line
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    if !matches!(decide(line), Decision::Toggle | Decision::Heal) {
        return ACTION_CONTINUE;
    }
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_STACK_OFFSET_2103) as *const usize) as *mut u8;
    let flag = game::va(FLAG_VA_2103);
    if client.is_null() || flag.is_null() {
        return ACTION_CONTINUE;
    }
    match apply_at(client, line, flag, HEALTH_OFFSET_2103,
                   &mut GameEffects::new(MAX_HEALTH_VA_2103, PRINTER_VA_2103)) {
        Action::Consumed => {
            select_in(&PEBBLE_SKIP_GOD_MODE_CHAT_2103, EPILOGUE_VA_2103);
            ACTION_SKIP
        }
        _ => ACTION_CONTINUE,
    }
}

/// 2301 continuation sled slot (the displaced `lea` is replayed).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_CHAT_2301: AtomicU64 = AtomicU64::new(0);
/// 2301 skip target slot (the chat epilogue on a consumed command).
#[no_mangle]
pub static PEBBLE_SKIP_GOD_MODE_CHAT_2301: AtomicU64 = AtomicU64::new(0);

/// 2301 mid-function handler at [`HOOK_VA_2301`].
///
/// Ordinary chat and the empty line continue (the sled replays the displaced
/// `lea rax,[rsp+0x190]`); a consumed `.godmode`/`.god`/`.heal` skips to the
/// chat epilogue.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_chat_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    // At the 2301 site the chat text is rsi and its length rdi (as on 2103).
    let line: &[u8] = if state.rdi == 0 {
        &[]
    } else if state.rsi == 0 {
        return ACTION_CONTINUE; // fail closed: unreadable line
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    if !matches!(decide(line), Decision::Toggle | Decision::Heal) {
        return ACTION_CONTINUE;
    }
    let client = core::ptr::read_unaligned(
        (state.rsp as usize + CLIENT_STACK_OFFSET_2301) as *const usize) as *mut u8;
    let flag = game::va(FLAG_VA_2301);
    if client.is_null() || flag.is_null() {
        return ACTION_CONTINUE;
    }
    match apply_at(client, line, flag, HEALTH_OFFSET_2301,
                   &mut GameEffects::new(MAX_HEALTH_VA_2301, PRINTER_VA_2301)) {
        Action::Consumed => {
            select_in(&PEBBLE_SKIP_GOD_MODE_CHAT_2301, EPILOGUE_VA_2301);
            ACTION_SKIP
        }
        _ => ACTION_CONTINUE,
    }
}

/// 2801 continuation sled slot (the displaced `lea` is replayed).
#[no_mangle]
pub static PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801: AtomicU64 = AtomicU64::new(0);
/// 2801 skip target slot (the chat epilogue on a consumed command).
#[no_mangle]
pub static PEBBLE_SKIP_GOD_MODE_CHAT_2801: AtomicU64 = AtomicU64::new(0);

/// 2801 mid-function handler at [`HOOK_VA_2801`].
///
/// Ordinary chat and the empty line continue (the sled replays the displaced
/// `lea rax,[rsp+0x1a0]`); a consumed `.godmode`/`.god`/`.heal` skips to the
/// chat epilogue.  The client is read from the register named by
/// [`PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT`] (rbx on 2801; 2301 used `[rsp+0x70]`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_god_mode_chat_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    // At the 2801 site the chat text is rsi and its length rdi (as on 2103/2301).
    let line: &[u8] = if state.rdi == 0 {
        &[]
    } else if state.rsi == 0 {
        return ACTION_CONTINUE; // fail closed: unreadable line
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    if !matches!(decide(line), Decision::Toggle | Decision::Heal) {
        return ACTION_CONTINUE;
    }
    let slot = PEBBLE_GOD_MODE_CHAT_CLIENT_SLOT.load(Ordering::Relaxed);
    let client = match register_at(ctx, slot) {
        Some(pointer) if pointer != 0 => pointer as *mut u8,
        _ => return ACTION_CONTINUE, // unwritten slot / null client: fail closed
    };
    let flag = game::va(FLAG_VA_2801);
    if flag.is_null() {
        return ACTION_CONTINUE;
    }
    match apply_at(client, line, flag, HEALTH_OFFSET_2801,
                   &mut GameEffects::new(MAX_HEALTH_VA_2801, PRINTER_VA_2801)) {
        Action::Consumed => {
            select_in(&PEBBLE_SKIP_GOD_MODE_CHAT_2801, EPILOGUE_VA_2801);
            ACTION_SKIP
        }
        _ => ACTION_CONTINUE,
    }
}

extern "C" {
    fn pebble_tramp_god_mode_chat();
    fn pebble_tramp_god_mode_chat_2103();
    fn pebble_tramp_god_mode_chat_2301();
    fn pebble_tramp_god_mode_chat_2801();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_CHAT: unsafe extern "C" fn() = pebble_tramp_god_mode_chat;

crate::pebble_jmp_trampoline!(
    pebble_tramp_god_mode_chat,
    pebble_handler_god_mode_chat,
    PEBBLE_ORIGINAL_GOD_MODE_CHAT,
    PEBBLE_SKIP_GOD_MODE_CHAT
);

/// 2103 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_CHAT_2103: unsafe extern "C" fn() =
    pebble_tramp_god_mode_chat_2103;

crate::pebble_jmp_trampoline!(
    pebble_tramp_god_mode_chat_2103,
    pebble_handler_god_mode_chat_2103,
    PEBBLE_ORIGINAL_GOD_MODE_CHAT_2103,
    PEBBLE_SKIP_GOD_MODE_CHAT_2103
);

/// 2301 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_CHAT_2301: unsafe extern "C" fn() =
    pebble_tramp_god_mode_chat_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_god_mode_chat_2301,
    pebble_handler_god_mode_chat_2301,
    PEBBLE_ORIGINAL_GOD_MODE_CHAT_2301,
    PEBBLE_SKIP_GOD_MODE_CHAT_2301
);

/// 2801 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_GOD_MODE_CHAT_2801: unsafe extern "C" fn() =
    pebble_tramp_god_mode_chat_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_god_mode_chat_2801,
    pebble_handler_god_mode_chat_2801,
    PEBBLE_ORIGINAL_GOD_MODE_CHAT_2801,
    PEBBLE_SKIP_GOD_MODE_CHAT_2801
);

/// Registry entry: only `chat-hook` is superseded.  The `stub` patch must stay
/// applied - it writes the flag byte `0x142B8EAAB` both this handler and
/// `god_mode.damage` read, and the launcher only makes that page writable
/// because of it.
pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Jmp { resume: RESUME_VA, skip: RESUME_VA },
        trampoline_export: "PEBBLE_TRAMP_GOD_MODE_CHAT",
        exclude_patches: &[("god-mode", "chat-hook")],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn godmode_and_god_match_with_trailing_words() {
        for line in [&b".godmode"[..], b"/godmode", b"/GODMODE", b".GODMODE",
                     b".godmode   ", b".godmode now", b".god", b"/GOD", b".god   ",
                     b"./god"] {
            if line == b"./god" {
                continue; // line[1] is '/', not a command prefix
            }
            assert_eq!(decide(line), Decision::Toggle, "{line:?}");
        }
    }

    #[test]
    fn godmode_is_checked_before_god() {
        // `.godmode` must not be taken as `.god` + trailing 'm'.
        assert_eq!(decide(b".godmode"), Decision::Toggle);
        assert_eq!(decide(b".godmodex"), Decision::Pass);
        assert_eq!(decide(b".godmod"), Decision::Pass);
    }

    #[test]
    fn heal_matches_with_trailing_words() {
        for line in [&b".heal"[..], b"/heal", b".HEAL", b".heal now"] {
            assert_eq!(decide(line), Decision::Heal, "{line:?}");
        }
        assert_eq!(decide(b".healx"), Decision::Pass);
    }

    #[test]
    fn other_chat_passes_and_empty_lines_are_distinct() {
        for line in [&b"hello"[..], b".godfoo", b".tp 1 2 3", b"x", b".", b"/"] {
            assert_eq!(decide(line), Decision::Pass, "{line:?}");
        }
        assert_eq!(decide(b""), Decision::Empty);
    }

    #[test]
    fn toggle_flips_the_low_bit() {
        assert_eq!(toggled(0), 1);
        assert_eq!(toggled(1), 0);
        assert_eq!(toggled(0xFE), 0xFF);
    }

    #[test]
    fn seam_heals() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".heal";
        let path = unsafe {
            pebble_test_god_mode_chat(line.as_ptr(), line.len(), client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 4);
        assert_eq!(out.max_health_client, client.as_ptr() as u64);
        assert_eq!(out.health, 28);
        assert_eq!(out.print, 3);
        assert_eq!(out.print_len, MSG_HEAL.len() as u64);
        assert_eq!(out.flag, 0);
    }

    #[test]
    fn seam_toggles_the_flag() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".god";
        let path = unsafe {
            pebble_test_god_mode_chat(line.as_ptr(), line.len(), client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 2);
        assert_eq!(out.flag, 1);
        assert_eq!(out.print, 1);
        assert_eq!(out.print_len, MSG_ON.len() as u64);
        assert_eq!(out.max_health_client, 0);
        // Second run toggles back off.
        let path = unsafe {
            pebble_test_god_mode_chat(line.as_ptr(), line.len(), client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 3);
        assert_eq!(out.flag, 0);
        assert_eq!(out.print, 2);
        assert_eq!(out.print_len, MSG_OFF.len() as u64);
    }

    #[test]
    fn seam_records_pass_and_empty() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let path = unsafe {
            pebble_test_god_mode_chat(b"hello".as_ptr(), 5, client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 1);
        assert_eq!(out.print, 0);
        let path = unsafe {
            pebble_test_god_mode_chat(b"".as_ptr(), 0, client.as_mut_ptr(),
                                      &mut flag, 28, &mut out)
        };
        assert_eq!(path, 0);
        assert_eq!(out.print, 0);
    }

    #[test]
    fn seam_fails_closed_on_null_pointers() {
        let mut client = vec![0u8; HEALTH_OFFSET + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        assert_eq!(unsafe {
            pebble_test_god_mode_chat(core::ptr::null(), 0, client.as_mut_ptr(),
                                      &mut flag, 0, &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_god_mode_chat(b".god".as_ptr(), 4, core::ptr::null(),
                                      &mut flag, 0, &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_god_mode_chat(b".god".as_ptr(), 4, client.as_mut_ptr(),
                                      core::ptr::null_mut(), 0, &mut out)
        }, 0);
    }

    #[test]
    fn documented_addresses_are_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x3FB6D);
        assert_eq!(rva(EMPTY_TARGET_VA), 0x3FB7C);
        assert_eq!(rva(RESUME_VA), 0x3FB72);
        assert_eq!(rva(EPILOGUE_VA), 0x46DB7);
        assert_eq!(rva(MAX_HEALTH_VA), 0xCF400);
        assert_eq!(rva(PRINTER_VA), 0x2C37B0);
        // The flag is the Python stub's tail byte and the pilot's FLAG_VA.
        assert_eq!(FLAG_VA, crate::mods::god_mode::FLAG_VA);
    }

    #[test]
    fn documented_2103_addresses_match_the_python_stub() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2103), 0x78A46);
        assert_eq!(rva(RESUME_VA_2103), 0x78A4E);
        assert_eq!(rva(EPILOGUE_VA_2103), 0x78DE8);
        assert_eq!(rva(MAX_HEALTH_VA_2103), 0xE94F0);
        assert_eq!(rva(PRINTER_VA_2103), 0x32BDB0);
        assert_eq!(IMAGE_BASE + 0x78A46, HOOK_VA_2103);
        assert_eq!(RESUME_VA_2103 - HOOK_VA_2103, ORIGINAL_2103.len());
        assert_eq!(FLAG_VA_2103, 0x143463B10 + 0x19B);
    }

    #[test]
    fn seam_2103_heals_at_the_2103_health_offset() {
        let mut client = vec![0u8; HEALTH_OFFSET_2103 + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".heal";
        let path = unsafe {
            pebble_test_god_mode_chat_2103(line.as_ptr(), line.len(),
                                           client.as_mut_ptr(), &mut flag, 28,
                                           &mut out)
        };
        assert_eq!(path, 4);
        assert_eq!(out.print, 3);
        assert_eq!(out.health, 28);
        assert_eq!(
            u32::from_le_bytes(client[HEALTH_OFFSET_2103..HEALTH_OFFSET_2103 + 4]
                                   .try_into().unwrap()),
            28);
    }

    #[test]
    fn documented_2301_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2301), 0x78FC6);
        assert_eq!(rva(RESUME_VA_2301), 0x78FCE);
        assert_eq!(rva(EPILOGUE_VA_2301), 0x79368);
        assert_eq!(rva(MAX_HEALTH_VA_2301), 0xE93F0);
        assert_eq!(rva(PRINTER_VA_2301), 0x32B0A0);
        assert_eq!(IMAGE_BASE + 0x78FC6, HOOK_VA_2301);
        assert_eq!(RESUME_VA_2301 - HOOK_VA_2301, ORIGINAL_2301.len());
        // The flag is the 2301 stub's tail byte; the stub moved to
        // `text_padding` on 2026-12-23 (it was 0x142E68755).
        assert_eq!(FLAG_VA_2301, 0x142626CD0 + 0x19B);
        assert_eq!(FLAG_VA_2301, crate::mods::god_mode::FLAG_VA_2301);
        assert_eq!(HEALTH_OFFSET_2301, 0x19F48);
    }

    #[test]
    fn seam_2301_toggles_the_flag_and_heals_at_the_2301_health_offset() {
        let mut client = vec![0u8; HEALTH_OFFSET_2301 + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".god";
        let path = unsafe {
            pebble_test_god_mode_chat_2301(line.as_ptr(), line.len(),
                                           client.as_mut_ptr(), &mut flag, 28,
                                           &mut out)
        };
        assert_eq!((path, flag, out.print), (2, 1, 1));
        let line = b".heal";
        let path = unsafe {
            pebble_test_god_mode_chat_2301(line.as_ptr(), line.len(),
                                           client.as_mut_ptr(), &mut flag, 28,
                                           &mut out)
        };
        assert_eq!(path, 4);
        assert_eq!(out.print, 3);
        assert_eq!(
            u32::from_le_bytes(client[HEALTH_OFFSET_2301..HEALTH_OFFSET_2301 + 4]
                                   .try_into().unwrap()),
            28);
        let line = b"hello";
        let path = unsafe {
            pebble_test_god_mode_chat_2301(line.as_ptr(), line.len(),
                                           client.as_mut_ptr(), &mut flag, 28,
                                           &mut out)
        };
        assert_eq!(path, 1);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2801), 0x8A466);
        assert_eq!(rva(RESUME_VA_2801), 0x8A46E);
        assert_eq!(rva(EPILOGUE_VA_2801), 0x8A808);
        assert_eq!(rva(MAX_HEALTH_VA_2801), 0x1084A0);
        assert_eq!(rva(PRINTER_VA_2801), 0x3C5F60);
        assert_eq!(IMAGE_BASE + 0x8A466, HOOK_VA_2801);
        assert_eq!(RESUME_VA_2801 - HOOK_VA_2801, ORIGINAL_2801.len());
        assert_eq!(HEALTH_OFFSET_2801, 0x1BCAC);
        assert_eq!(FLAG_VA_2801, 0x142DCD850 + 0x19B);
        assert_eq!(FLAG_VA_2801, crate::mods::god_mode::FLAG_VA_2801);
        // The 2801 hook displaces `lea rax,[rsp+0x1a0]`, not 2301's `+0x190`.
        assert_ne!(ORIGINAL_2801, ORIGINAL_2301);
    }

    #[test]
    fn seam_2801_toggles_the_flag_and_heals_at_the_2801_health_offset() {
        let mut client = vec![0u8; HEALTH_OFFSET_2801 + 4];
        let mut flag = 0u8;
        let mut out = Outcome::default();
        let line = b".god";
        let path = unsafe {
            pebble_test_god_mode_chat_2801(line.as_ptr(), line.len(),
                                            client.as_mut_ptr(), &mut flag, 28,
                                            &mut out)
        };
        assert_eq!((path, flag, out.print), (2, 1, 1));
        let line = b".heal";
        let path = unsafe {
            pebble_test_god_mode_chat_2801(line.as_ptr(), line.len(),
                                            client.as_mut_ptr(), &mut flag, 28,
                                            &mut out)
        };
        assert_eq!(path, 4);
        assert_eq!(out.print, 3);
        assert_eq!(
            u32::from_le_bytes(client[HEALTH_OFFSET_2801..HEALTH_OFFSET_2801 + 4]
                                   .try_into().unwrap()),
            28);
        let line = b"hello";
        let path = unsafe {
            pebble_test_god_mode_chat_2801(line.as_ptr(), line.len(),
                                            client.as_mut_ptr(), &mut flag, 28,
                                            &mut out)
        };
        assert_eq!(path, 1);
    }

    #[test]
    fn the_2801_client_register_slot_names_rbx() {
        // JmpContext layout (context.rs): rbx is at byte offset 0x28.
        assert_eq!(CTX_RBX, 0x28);
        assert_eq!(core::mem::offset_of!(JmpContext, rbx), 0x28);
        let mut ctx: JmpContext = unsafe { core::mem::zeroed() };
        ctx.rbx = 0x1234_5678;
        ctx.rcx = 0x1111_1111;
        assert_eq!(unsafe { register_at(&ctx, CTX_RBX) }, Some(0x1234_5678));
        assert_eq!(unsafe { register_at(&ctx, CTX_RCX) }, Some(0x1111_1111));
        assert_eq!(unsafe { register_at(&ctx, 0) }, None, "unwritten slot fails closed");
        assert_eq!(unsafe { register_at(&ctx, 0x70) }, None, "unknown slot fails closed");
        assert_eq!(unsafe { register_at(core::ptr::null(), CTX_RBX) }, None);
    }

    #[test]
    fn registry_describes_the_chat_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Jmp { resume: RESUME_VA, skip: RESUME_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_GOD_MODE_CHAT");
        assert_eq!(hooks[0].exclude_patches, &[("god-mode", "chat-hook")]);
    }
}
