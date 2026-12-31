//! tp-command: `.tp x y z` / `/tp x y z` (with `~` relative coordinates) and
//! the player-name form `.tp <name>`, ported from the assembly stubs of
//! `tp_bridge_1207` (coordinate form) and `tp_player_1207` (player form).
//!
//! The Python mod hooks the connected chat-submit path at `0x14003FB60`
//! (`cmp dword [rax+0x8328],-1; je 0x140041696`, 13 bytes) and jumps into the
//! player stub, which matches `.tp <one token>` and otherwise falls back to the
//! untouched coordinate stub:
//!
//! * offline (`[client+0x8328] == -1`) -> `0x140041696`;
//! * not `.tp`/`/tp` + separator, shorter than 5 bytes, or a token count that
//!   is neither one nor three -> continue at `0x14003FB6D` with the
//!   dispatcher's registers untouched (`rax = client`, `r15 = text`,
//!   `rdi = length` - the 1602 crash lesson: the old stub clobbered `rax`);
//! * three tokens -> the client's own coordinate-teleport routine
//!   `0x14006F1C0(client, &slices, 3)` (`~`/`^` forms and bounds are the
//!   routine's job) and the chat epilogue;
//! * one token -> roster lookup (`client+0xAC00`, records of `0x50` bytes),
//!   exact name or unique case-insensitive prefix, then the remote render
//!   entry (`client+0x1180`/`+0x1188`, id at `+0x58`/`+0x60`, pose at
//!   `entry-0x10`) is checked against the roster id before the position snap
//!   (`client+0x14550/+0x1455C/+0x14568`, +0.5 y) and a reply is printed.
//!
//! The hook site is **mid-function** and the displaced `je` is a relative
//! branch, so the continuation sled can never run: every path returns
//! [`ACTION_SKIP`] with its exact target written into the skip slot
//! ([`Entry::Jmp`]).  Alignment note: `rsp % 16` at the site is whatever the
//! chat function's frame has; the mid-function glue aligns dynamically.
//!
//! Build 1602 only: the 2001 player form is "not available on this build" and
//! the 2001 coordinate stub has its own addresses, so the manifest entry
//! declares `"builds": ["1602"]` and the 2001 Python patches stay.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_SKIP};

pub const MOD_NAME: &str = "tp-command";
pub const HOOK_ID: &str = "tp_command.chat";

/// `cmp dword [rax+0x8328],-1; je 0x140041696` - the 13 bytes displaced.
pub const HOOK_VA: usize = 0x14003FB60;
pub const ORIGINAL: &[u8] = &[0x83, 0xB8, 0x28, 0x83, 0x00, 0x00, 0xFF,
                             0x0F, 0x84, 0x29, 0x1B, 0x00, 0x00];
/// Where the connected path continues (after the displaced instructions).
pub const CONNECTED_VA: usize = 0x14003FB6D;
/// The offline chat path the displaced `je` selects.
pub const OFFLINE_VA: usize = 0x140041696;
/// Chat epilogue the command paths jump to.
pub const EPILOGUE_VA: usize = 0x140046DB7;
/// The client's coordinate-teleport routine: `(client, &slices, count)`.
pub const TELEPORT_VA: usize = 0x14006F1C0;
/// Local chat printer: `(client, text, len)`.
pub const PRINTER_VA: usize = 0x1402C37B0;

/// Connection-state dword compared by the displaced instructions.
pub const CONNECTED_OFFSET: usize = 0x8328;
/// The client pointer lives at `[rsp+0x70]` at the hook site.
pub const CLIENT_STACK_OFFSET: usize = 0x70;

// Online roster (records of ROSTER_STRIDE bytes).
pub const ROSTER_PTR: usize = 0xAC00;
pub const ROSTER_COUNT: usize = 0xAC08;
pub const ROSTER_STRIDE: usize = 0x50;
pub const ROSTER_NAME: usize = 0x40;
pub const ROSTER_NAME_LEN: usize = 0x48;
pub const ROSTER_ID: usize = 0x20;
pub const ROSTER_ID_PTR: usize = 0x28;

// Remote-player render entry.
pub const REMOTE_PTR: usize = 0x1180;
pub const REMOTE_COUNT: usize = 0x1188;
pub const ENTRY_ID_PTR: usize = 0x58;
pub const ENTRY_ID_LEN: usize = 0x60;
/// The entry's pose starts 0x10 bytes before the entry pointer.
pub const ENTRY_POSE_BACK: usize = 0x10;

// Local player pose fields (the shared `position_snap_1207` writer).
pub const POSITION: usize = 0x14550;
pub const PREVIOUS: usize = 0x1455C;
pub const VELOCITY: usize = 0x14568;

/// Longest roster id the entry id may match (`cmp r9, 0x40; ja`).
pub const MAX_ID: usize = 0x40;

// Build 2103: the chat chain moved and the player-name form is server-side
// (`manifest/tp_command-2103.json` overrides the base manifest).
//
// The hook is the post-return site `0x140078982` (`test rdx,rdx; je epilogue`),
// where `rax` = text, `rdx` = length and `rbx` = client.  There is no local
// roster/remote-pose store with 2103 evidence: a one-token `.tp <name>` is
// classified and handed back to the dispatcher (the 2103 player stub restores
// rax/rdx and jumps to the fall-through), exactly like 2001.

/// 2103 hook site.
pub const HOOK_VA_2103: usize = 0x140078982;
/// `test rdx,rdx; je 0x140078DE8` - the displaced bytes.
pub const ORIGINAL_2103: &[u8] =
    &[0x48, 0x85, 0xD2, 0x0F, 0x84, 0x5D, 0x04, 0x00, 0x00];
/// Where a non-command line continues (`mov rsi,rax; mov rdi,rdx`).
pub const RESUME_VA_2103: usize = 0x14007898B;
/// Chat epilogue of the 2103 chat-submit function.
pub const EPILOGUE_VA_2103: usize = 0x140078DE8;
/// 2103 coordinate-teleport routine.
pub const TELEPORT_VA_2103: usize = 0x14007B640;
/// 2103 local chat printer (the player form is server-side and never prints).
pub const PRINTER_VA_2103: usize = 0x14032BDB0;

// Build 2301: the same post-return site, moved by +0x580.

/// 2301 hook site.
pub const HOOK_VA_2301: usize = 0x140078F02;
/// `test rdx,rdx; je 0x140079368` - the displaced bytes.
pub const ORIGINAL_2301: &[u8] =
    &[0x48, 0x85, 0xD2, 0x0F, 0x84, 0x5D, 0x04, 0x00, 0x00];
/// Continuation of the non-empty line (`mov rsi,rax`).
pub const RESUME_VA_2301: usize = 0x140078F0B;
/// Chat epilogue of the 2301 chat-submit function.
pub const EPILOGUE_VA_2301: usize = 0x140079368;
/// 2301 coordinate-teleport routine.
pub const TELEPORT_VA_2301: usize = 0x14007BBC0;
/// 2301 local chat printer.
pub const PRINTER_VA_2301: usize = 0x14032B0A0;

// Build 2801: the chat-submit function is 0x14008A310 (2301 0x140078E70 +
// 0x114A0); `manifest/tp_command-2801.json` overrides the base manifest for
// that build.
//
// On 2801 the chat function holds the client in `rbx` (`mov rbx,rcx` at
// 0x14008A384) and never writes `[rsp+0x70]` before the hooks.  The 2801
// handler reads the client from the `JmpContext` register named by the
// launcher-written `PEBBLE_TP_COMMAND_CLIENT_SLOT` slot (0x28 = rbx in the
// 2801 manifest).  The 2301 handler and manifest are unchanged.

/// 2801 hook site (`test rdx,rdx; je 0x14008A808`).
pub const HOOK_VA_2801: usize = 0x14008A3A2;
/// `test rdx,rdx; je 0x14008A808` - the displaced bytes.
pub const ORIGINAL_2801: &[u8] =
    &[0x48, 0x85, 0xD2, 0x0F, 0x84, 0x5D, 0x04, 0x00, 0x00];
/// Continuation of the non-empty line (`mov rsi,rax`).
pub const RESUME_VA_2801: usize = 0x14008A3AB;
/// Chat epilogue of the 2801 chat-submit function.
pub const EPILOGUE_VA_2801: usize = 0x14008A808;
/// 2801 coordinate-teleport routine (2301 0x14007BBC0).
pub const TELEPORT_VA_2801: usize = 0x14008D080;
/// 2801 local chat printer.
pub const PRINTER_VA_2801: usize = 0x1403C5F60;
/// `JmpContext` byte offset of the client register at the 2801 hook site
/// (`rbx` = 0x28), written from the manifest `slots` key
/// `PEBBLE_TP_COMMAND_CLIENT_SLOT`.
pub const CLIENT_SLOT_2801: u64 = 0x28;

pub const MSG_TELEPORTED: &[u8] = b"\xc2\xa7aTeleported to ";
pub const MSG_NOT_HERE: &[u8] = b" is not in this world.";
pub const MSG_NO_PLAYER: &[u8] = b"\xc2\xa7cNo player named ";
pub const SUFFIX: &[u8] = b".";

/// Scratch size for a reply. The assembly stub uses a 64-byte buffer in its
/// data cave and would overwrite the neighbouring messages for a longer name;
/// the native port truncates instead (no test case comes near it).
pub const REPLY_MAX: usize = 128;

/// One whitespace-delimited token, as an offset into the chat line.
#[derive(Clone, Copy, PartialEq, Eq, Debug, Default)]
pub struct Token {
    pub start: usize,
    pub len: usize,
}

/// A recognized `.tp` form.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Parsed {
    /// Exactly one token: the player-name form.
    One(Token),
    /// Exactly three tokens: the coordinate form.
    Three([Token; 3]),
}

fn is_space(byte: u8) -> bool {
    byte == b' ' || byte == b'\t'
}

/// Parse `.tp`/`/tp` exactly like the two stubs.
///
/// The prefix is case-folded with `| 0x20` on `t`/`p` only, the separator must
/// be a space or a tab, and the token count must be exactly one (nothing but
/// whitespace after it) or exactly three (nothing but whitespace after the
/// third).
pub fn parse(line: &[u8]) -> Option<Parsed> {
    parse_inner(line, true)
}

/// The 2103 coordinate form: the 2001/2103 stub scans exactly three tokens
/// and calls the teleport routine without checking what follows them, so a
/// fourth token is ignored (unlike the 1602 stub, see [`parse`]).
pub fn parse_three_2103(line: &[u8]) -> Option<[Token; 3]> {
    match parse_inner(line, false) {
        Some(Parsed::Three(tokens)) => Some(tokens),
        _ => None,
    }
}

/// Shared scanner: with `require_end` the line must end after the token count
/// (1602); without it the scan stops at the third token (2001/2103).
fn parse_inner(line: &[u8], require_end: bool) -> Option<Parsed> {
    if line.len() < 5 {
        return None;
    }
    if line[0] != b'.' && line[0] != b'/' {
        return None;
    }
    if line[1] | 0x20 != b't' || line[2] | 0x20 != b'p' || !is_space(line[3]) {
        return None;
    }
    let mut pos = 3;
    let mut tokens = [Token::default(); 3];
    let mut count = 0;
    loop {
        while pos < line.len() && is_space(line[pos]) {
            pos += 1;
        }
        if pos >= line.len() {
            break;
        }
        let start = pos;
        while pos < line.len() && !is_space(line[pos]) {
            pos += 1;
        }
        tokens[count] = Token { start, len: pos - start };
        count += 1;
        if count == 3 {
            break;
        }
    }
    if count == 3 {
        if !require_end {
            return Some(Parsed::Three(tokens));
        }
        while pos < line.len() && is_space(line[pos]) {
            pos += 1;
        }
        if pos < line.len() {
            return None;
        }
        return Some(Parsed::Three(tokens));
    }
    if count == 1 && pos >= line.len() {
        return Some(Parsed::One(tokens[0]));
    }
    None
}

/// Read a pointer-sized field of the client.
///
/// # Safety
/// `base + offset` must be readable.
unsafe fn field(base: usize, offset: usize) -> usize {
    core::ptr::read_unaligned((base + offset) as *const usize)
}

/// The game calls the tp chain makes, behind one boundary: the handler runs
/// them for real, the differential seam records them.
pub trait Effects {
    /// The coordinate-teleport routine: `(client, &slices, count)`.
    ///
    /// # Safety
    /// `client` is the mapped client struct and the tokens index `line`.
    unsafe fn teleport(&mut self, client: *mut u8, line: &[u8], tokens: &[Token]);
    /// The local chat printer: `(client, text, len)`.
    ///
    /// # Safety
    /// `client` is the mapped client struct.
    unsafe fn print(&mut self, client: *mut u8, text: &[u8]);
}

/// The continuation the chain takes after [`apply`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// Not handled: continue at [`CONNECTED_VA`].
    Pass,
    /// Offline: continue at [`OFFLINE_VA`].
    Offline,
    /// The line was handled: jump to [`EPILOGUE_VA`].
    Consumed,
}

/// Build a reply into `buffer` and print it: `prefix + name + suffix`.
///
/// # Safety
/// `buffer` is a local array and `effects` accepts the client.
unsafe fn reply<E: Effects>(client: *mut u8, prefix: &[u8], name: &[u8],
                           suffix: &[u8], effects: &mut E) {
    let mut buffer = [0u8; REPLY_MAX];
    let mut len = 0;
    for part in [prefix, name, suffix] {
        let room = REPLY_MAX - len;
        let take = part.len().min(room);
        buffer[len..len + take].copy_from_slice(&part[..take]);
        len += take;
    }
    effects.print(client, &buffer[..len]);
}

/// Write `value` into the position, previous-position and velocity fields,
/// adding 0.5 to y - the shared `position_snap_1207` writer.
///
/// # Safety
/// `client` must be the mapped client struct and `source` 12 readable bytes.
pub unsafe fn snap(client: *mut u8, source: *const f32) {
    let base = client as usize;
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
    let velocity = (base + VELOCITY) as *mut u8;
    core::ptr::write_bytes(velocity, 0, 12);
}

/// The player-name form. Returns nothing; prints one reply.
///
/// # Safety
/// `client` is the mapped client struct, `line` the chat line and `token`
/// indexes it.
unsafe fn player_form<E: Effects>(client: *mut u8, line: &[u8], token: Token,
                                  effects: &mut E) {
    let base = client as usize;
    let typed = &line[token.start..token.start + token.len];
    let roster = field(base, ROSTER_PTR);
    let count = field(base, ROSTER_COUNT);
    let mut matches = 0usize;
    let mut matched = 0usize;
    if roster != 0 {
        for index in 0..count {
            let record = roster + index * ROSTER_STRIDE;
            let name_len = field(record, ROSTER_NAME_LEN);
            if name_len < typed.len() {
                continue;
            }
            let name = field(record, ROSTER_NAME);
            if name == 0 {
                continue;
            }
            let same = typed.iter().enumerate().all(|(index, &byte)| {
                let roster_byte = core::ptr::read_unaligned((name + index) as *const u8);
                roster_byte | 0x20 == byte | 0x20
            });
            if same {
                matches += 1;
                matched = record;
            }
        }
    }
    if matches != 1 {
        reply(client, MSG_NO_PLAYER, typed, SUFFIX, effects);
        return;
    }
    let name_ptr = field(matched, ROSTER_NAME);
    let name_len = field(matched, ROSTER_NAME_LEN);
    let id_len = field(matched, ROSTER_ID);
    let id_ptr = field(matched, ROSTER_ID_PTR);
    let canonical: &[u8] = if name_ptr == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(name_ptr as *const u8, name_len)
    };
    if id_len == 0 || id_len > MAX_ID {
        reply(client, b"", canonical, MSG_NOT_HERE, effects);
        return;
    }
    if field(base, REMOTE_COUNT) != 1 {
        reply(client, b"", canonical, MSG_NOT_HERE, effects);
        return;
    }
    let entry = field(base, REMOTE_PTR);
    if entry == 0 || id_ptr == 0 {
        reply(client, b"", canonical, MSG_NOT_HERE, effects);
        return;
    }
    let mut entry_id_ptr = field(entry, ENTRY_ID_PTR);
    let entry_id_len = field(entry, ENTRY_ID_LEN);
    if entry_id_len != id_len {
        // The stub compares the entry's first id field with the roster length
        // (a {ptr,len} vs {cap,ptr,len} layout probe) and adopts it when equal.
        if entry_id_ptr != id_len {
            reply(client, b"", canonical, MSG_NOT_HERE, effects);
            return;
        }
        entry_id_ptr = entry_id_len;
    }
    if entry_id_ptr == 0 {
        reply(client, b"", canonical, MSG_NOT_HERE, effects);
        return;
    }
    for index in 0..id_len {
        let left = core::ptr::read_unaligned((entry_id_ptr + index) as *const u8);
        let right = core::ptr::read_unaligned((id_ptr + index) as *const u8);
        if left != right {
            reply(client, b"", canonical, MSG_NOT_HERE, effects);
            return;
        }
    }
    snap(client, (entry - ENTRY_POSE_BACK) as *const f32);
    reply(client, MSG_TELEPORTED, canonical, SUFFIX, effects);
}

/// The stub's effectful half: offline check, parse, then run the form.
///
/// # Safety
/// `client` must point to the mapped client struct (or be null), `line` is
/// the chat line and `effects` must accept the client pointer.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], effects: &mut E) -> Action {
    if client.is_null() {
        return Action::Pass;
    }
    let parsed = parse(line);
    // The player-name stub runs before the coordinate stub and never checks
    // the connection state: `.tp <name>` works offline too.
    if let Some(Parsed::One(token)) = parsed {
        player_form(client, line, token, effects);
        return Action::Consumed;
    }
    let state = core::ptr::read_unaligned(
        (client as usize + CONNECTED_OFFSET) as *const i32);
    if state == -1 {
        return Action::Offline;
    }
    match parsed {
        Some(Parsed::Three(tokens)) => {
            effects.teleport(client, line, &tokens);
            Action::Consumed
        }
        _ => Action::Pass,
    }
}

/// The continuation of the 2103 chain after [`apply_2103`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action2103 {
    /// Not handled (including the one-token player form): continue at
    /// [`RESUME_VA_2103`].
    Pass,
    /// Empty line: the displaced `je` goes to [`EPILOGUE_VA_2103`].
    Empty,
    /// The line was handled: jump to [`EPILOGUE_VA_2103`].
    Consumed,
}

/// The 2103 chain: the player stub only classifies `.tp <name>` (it is the
/// server's), while three coordinate tokens call the client's teleport routine.
///
/// # Safety
/// `client` must point to the mapped 2103 client struct (or be null) and
/// `effects` must accept the client pointer.
pub unsafe fn apply_2103<E: Effects>(client: *mut u8, line: &[u8],
                                    effects: &mut E) -> Action2103 {
    if line.is_empty() {
        return Action2103::Empty;
    }
    if client.is_null() {
        return Action2103::Pass;
    }
    match parse_three_2103(line) {
        Some(tokens) => {
            effects.teleport(client, line, &tokens);
            Action2103::Consumed
        }
        // Everything else (one token included) falls through to the
        // dispatcher; the player form is the server's.
        None => Action2103::Pass,
    }
}

/// Observable result of one seam run, mirrored field by field by the assembly
/// oracle in `_re/native_checks/tp_command.py`.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Outcome {
    /// 0 = pass, 1 = offline, 2 = teleport, 3 = a reply was printed.
    pub path: u32,
    /// Client passed to the teleport routine (0 when not called).
    pub teleport_client: u64,
    /// Token count passed to the teleport routine.
    pub argc: u32,
    /// Token lengths.
    pub token_len: [u32; 3],
    /// Token bytes, concatenated.
    pub token_data: [u8; 96],
    /// Printed reply.
    pub msg: [u8; REPLY_MAX],
    pub msg_len: u32,
}

impl Outcome {
    pub const fn zero() -> Self {
        Outcome { path: 0, teleport_client: 0, argc: 0, token_len: [0; 3],
                  token_data: [0; 96], msg: [0; REPLY_MAX], msg_len: 0 }
    }
}

/// Differential seam for `_re/native_checks/tp_command.py`: the same [`apply`]
/// the handler runs, with the game calls recorded into `out`.
///
/// Returns `out.path`.
///
/// # Safety
/// `line` must point to `len` readable bytes, `client` to a mapped client
/// struct and `out` to a writable [`Outcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_tp_command(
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
    let action = {
        let mut recorder = Recorder { out };
        apply(client as *mut u8, text, &mut recorder)
    };
    out.path = match action {
        Action::Pass => 0,
        Action::Offline => 1,
        Action::Consumed => {
            if out.msg_len > 0 {
                3
            } else {
                2
            }
        }
    };
    out.path
}

/// 2103 seam: the same decision against the 2103 chain.
///
/// Returns 0 = pass, 1 = empty line, 2 = teleport, 3 = reply.
///
/// # Safety
/// As for [`pebble_test_tp_command`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_tp_command_2103(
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
    let action = {
        let mut recorder = Recorder { out };
        apply_2103(client as *mut u8, text, &mut recorder)
    };
    out.path = match action {
        Action2103::Pass => 0,
        Action2103::Empty => 1,
        Action2103::Consumed => if out.msg_len > 0 { 3 } else { 2 },
    };
    out.path
}

/// 2301 seam: the same decision against the 2301 chain (the chain logic is
/// shared; only the hook site and the game calls differ).
///
/// Returns 0 = pass, 1 = empty line, 2 = teleport, 3 = reply.
///
/// # Safety
/// As for [`pebble_test_tp_command`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_tp_command_2301(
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
    let action = {
        let mut recorder = Recorder { out };
        apply_2103(client as *mut u8, text, &mut recorder)
    };
    out.path = match action {
        Action2103::Pass => 0,
        Action2103::Empty => 1,
        Action2103::Consumed => if out.msg_len > 0 { 3 } else { 2 },
    };
    out.path
}

/// 2801 seam: the same decision against the 2801 chain.
///
/// Returns 0 = pass, 1 = empty line, 2 = teleport, 3 = reply.
///
/// # Safety
/// As for [`pebble_test_tp_command`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_tp_command_2801(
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
    let action = {
        let mut recorder = Recorder { out };
        apply_2103(client as *mut u8, text, &mut recorder)
    };
    out.path = match action {
        Action2103::Pass => 0,
        Action2103::Empty => 1,
        Action2103::Consumed => if out.msg_len > 0 { 3 } else { 2 },
    };
    out.path
}

/// [`Effects`] that records every call into an [`Outcome`].
struct Recorder<'a> {
    out: &'a mut Outcome,
}

impl Effects for Recorder<'_> {
    unsafe fn teleport(&mut self, client: *mut u8, line: &[u8], tokens: &[Token]) {
        self.out.teleport_client = client as u64;
        self.out.argc = tokens.len() as u32;
        let mut at = 0;
        for (index, token) in tokens.iter().enumerate() {
            self.out.token_len[index] = token.len as u32;
            for &byte in &line[token.start..token.start + token.len] {
                if at < self.out.token_data.len() {
                    self.out.token_data[at] = byte;
                    at += 1;
                }
            }
        }
    }

    unsafe fn print(&mut self, _client: *mut u8, text: &[u8]) {
        let take = text.len().min(self.out.msg.len());
        self.out.msg[..take].copy_from_slice(&text[..take]);
        self.out.msg_len = take as u32;
    }
}

/// The real game calls behind [`Effects`].
struct GameEffects;

impl Effects for GameEffects {
    unsafe fn teleport(&mut self, client: *mut u8, line: &[u8], tokens: &[Token]) {
        let call: TeleportFn = core::mem::transmute(game::va(TELEPORT_VA));
        let mut slices = [Slice { ptr: core::ptr::null(), len: 0 }; 3];
        for (slice, token) in slices.iter_mut().zip(tokens) {
            *slice = Slice { ptr: line.as_ptr().add(token.start), len: token.len };
        }
        call(client, slices.as_ptr(), tokens.len() as u32);
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA));
        call(client, text.as_ptr(), text.len())
    }
}

/// One `{ptr, len}` slice the teleport routine parses.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Slice {
    pub ptr: *const u8,
    pub len: usize,
}

/// Coordinate-teleport signature: `(client, &slices, count)`.
pub type TeleportFn = unsafe extern "C" fn(*mut u8, *const Slice, u32);
/// Chat printer signature: `(client, text, len)`.
pub type PrintFn = unsafe extern "C" fn(*mut u8, *const u8, usize);

/// Continuation sled slot (launcher-written, manifest `original_export`).
/// Never used at runtime: the displaced `je` cannot be replayed, so every
/// path is [`ACTION_SKIP`].
#[no_mangle]
pub static PEBBLE_ORIGINAL_TP_COMMAND: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_TP_COMMAND: AtomicU64 = AtomicU64::new(0);

/// Store a live target in the skip slot.
fn select(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_TP_COMMAND.store(target, Ordering::Relaxed);
    }
}

/// Mid-function handler at `0x14003FB60`.
///
/// `rax = client`, `r15 = text`, `rdi = length` at the hook site; the handler
/// never writes a context field, so the fall-through path sees the dispatcher's
/// registers exactly as the hook left them.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_tp_command(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let client = state.rax as *mut u8;
    let line: &[u8] = if state.rdi == 0 || state.r15 == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.r15 as *const u8, state.rdi as usize)
    };
    let target = match apply(client, line, &mut GameEffects) {
        Action::Pass => CONNECTED_VA,
        Action::Offline => OFFLINE_VA,
        Action::Consumed => EPILOGUE_VA,
    };
    select(target);
    ACTION_SKIP
}

// --------------------------------------------------------------------------- //
// build 2103
// --------------------------------------------------------------------------- //

/// The real 2103 game calls behind [`Effects`].
struct GameEffects2103;

impl Effects for GameEffects2103 {
    unsafe fn teleport(&mut self, client: *mut u8, line: &[u8], tokens: &[Token]) {
        let call: TeleportFn = core::mem::transmute(game::va(TELEPORT_VA_2103));
        let mut slices = [Slice { ptr: core::ptr::null(), len: 0 }; 3];
        for (slice, token) in slices.iter_mut().zip(tokens) {
            *slice = Slice { ptr: line.as_ptr().add(token.start), len: token.len };
        }
        call(client, slices.as_ptr(), tokens.len() as u32);
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA_2103));
        call(client, text.as_ptr(), text.len())
    }
}

/// 2103 continuation sled slot (unused: the displaced `je` is never replayed).
#[no_mangle]
pub static PEBBLE_ORIGINAL_TP_COMMAND_2103: AtomicU64 = AtomicU64::new(0);
/// 2103 skip target slot (launcher default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_TP_COMMAND_2103: AtomicU64 = AtomicU64::new(0);

fn select_2103(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_TP_COMMAND_2103.store(target, Ordering::Relaxed);
    }
}

/// 2103 mid-function handler at [`HOOK_VA_2103`] (`rax` = text, `rdx` = length,
/// `rbx` = client).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_tp_command_2103(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let client = state.rbx as *mut u8;
    let line: &[u8] = if state.rdx == 0 || state.rax == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rax as *const u8, state.rdx as usize)
    };
    let target = match apply_2103(client, line, &mut GameEffects2103) {
        Action2103::Pass => RESUME_VA_2103,
        Action2103::Empty | Action2103::Consumed => EPILOGUE_VA_2103,
    };
    select_2103(target);
    ACTION_SKIP
}

extern "C" {
    fn pebble_tramp_tp_command();
    fn pebble_tramp_tp_command_2103();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_TP_COMMAND: unsafe extern "C" fn() = pebble_tramp_tp_command;

crate::pebble_jmp_trampoline!(
    pebble_tramp_tp_command,
    pebble_handler_tp_command,
    PEBBLE_ORIGINAL_TP_COMMAND,
    PEBBLE_SKIP_TP_COMMAND
);

/// 2103 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_TP_COMMAND_2103: unsafe extern "C" fn() =
    pebble_tramp_tp_command_2103;

crate::pebble_jmp_trampoline!(
    pebble_tramp_tp_command_2103,
    pebble_handler_tp_command_2103,
    PEBBLE_ORIGINAL_TP_COMMAND_2103,
    PEBBLE_SKIP_TP_COMMAND_2103
);

// --------------------------------------------------------------------------- //
// build 2301
// --------------------------------------------------------------------------- //

/// The real 2301 game calls behind [`Effects`].
struct GameEffects2301;

impl Effects for GameEffects2301 {
    unsafe fn teleport(&mut self, client: *mut u8, line: &[u8], tokens: &[Token]) {
        let call: TeleportFn = core::mem::transmute(game::va(TELEPORT_VA_2301));
        let mut slices = [Slice { ptr: core::ptr::null(), len: 0 }; 3];
        for (slice, token) in slices.iter_mut().zip(tokens) {
            *slice = Slice { ptr: line.as_ptr().add(token.start), len: token.len };
        }
        call(client, slices.as_ptr(), tokens.len() as u32);
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA_2301));
        call(client, text.as_ptr(), text.len())
    }
}

/// 2301 continuation sled slot (unused: the displaced `je` is never replayed).
#[no_mangle]
pub static PEBBLE_ORIGINAL_TP_COMMAND_2301: AtomicU64 = AtomicU64::new(0);
/// 2301 skip target slot (launcher default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_TP_COMMAND_2301: AtomicU64 = AtomicU64::new(0);

fn select_2301(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_TP_COMMAND_2301.store(target, Ordering::Relaxed);
    }
}

/// 2301 mid-function handler at [`HOOK_VA_2301`] (`rax` = text, `rdx` = length,
/// `rbx` = client).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_tp_command_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let client = state.rbx as *mut u8;
    let line: &[u8] = if state.rdx == 0 || state.rax == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rax as *const u8, state.rdx as usize)
    };
    let target = match apply_2103(client, line, &mut GameEffects2301) {
        Action2103::Pass => RESUME_VA_2301,
        Action2103::Empty | Action2103::Consumed => EPILOGUE_VA_2301,
    };
    select_2301(target);
    ACTION_SKIP
}

extern "C" {
    fn pebble_tramp_tp_command_2301();
}

/// 2301 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_TP_COMMAND_2301: unsafe extern "C" fn() =
    pebble_tramp_tp_command_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_tp_command_2301,
    pebble_handler_tp_command_2301,
    PEBBLE_ORIGINAL_TP_COMMAND_2301,
    PEBBLE_SKIP_TP_COMMAND_2301
);

// --------------------------------------------------------------------------- //
// build 2801
// --------------------------------------------------------------------------- //

/// Byte offset of `JmpContext::rax`.
pub const CTX_RAX: u64 = 0x10;
/// Byte offset of `JmpContext::rbx`.
pub const CTX_RBX: u64 = 0x28;
/// Byte offset of `JmpContext::rsi`.
pub const CTX_RSI: u64 = 0x38;
/// Byte offset of `JmpContext::rdi`: the 2801 site's line length is `rdx`,
/// the 2801 local-command table (slash-prefix) enters with `rsi`/`rdi`.
pub const CTX_RDI: u64 = 0x40;
/// Byte offset of `JmpContext::r15`.
pub const CTX_R15: u64 = 0x80;

/// `JmpContext` byte offset of the client register at the 2801 hook site,
/// written by the launcher from the manifest `slots`
/// (`PEBBLE_TP_COMMAND_CLIENT_SLOT` = `0x28`, `rbx`).  0 = fail closed.
#[no_mangle]
pub static PEBBLE_TP_COMMAND_CLIENT_SLOT: AtomicU64 = AtomicU64::new(0);

/// Saved register `slot` of a `JmpContext`, by its byte offset.  An
/// unknown/unwritten slot is `None`: fail closed (no command runs).
///
/// # Safety
/// `ctx` must be null or point at a live `JmpContext`.
unsafe fn register_at(ctx: *const JmpContext, slot: u64) -> Option<u64> {
    if ctx.is_null() {
        return None;
    }
    Some(match slot {
        CTX_RAX => (*ctx).rax,
        CTX_RBX => (*ctx).rbx,
        CTX_RSI => (*ctx).rsi,
        CTX_RDI => (*ctx).rdi,
        CTX_R15 => (*ctx).r15,
        _ => return None,
    })
}

/// The real 2801 game calls behind [`Effects`].
struct GameEffects2801;

impl Effects for GameEffects2801 {
    unsafe fn teleport(&mut self, client: *mut u8, line: &[u8], tokens: &[Token]) {
        let call: TeleportFn = core::mem::transmute(game::va(TELEPORT_VA_2801));
        let mut slices = [Slice { ptr: core::ptr::null(), len: 0 }; 3];
        for (slice, token) in slices.iter_mut().zip(tokens) {
            *slice = Slice { ptr: line.as_ptr().add(token.start), len: token.len };
        }
        call(client, slices.as_ptr(), tokens.len() as u32);
    }

    unsafe fn print(&mut self, client: *mut u8, text: &[u8]) {
        let call: PrintFn = core::mem::transmute(game::va(PRINTER_VA_2801));
        call(client, text.as_ptr(), text.len())
    }
}

/// 2801 continuation sled slot (unused: the displaced `je` is never replayed).
#[no_mangle]
pub static PEBBLE_ORIGINAL_TP_COMMAND_2801: AtomicU64 = AtomicU64::new(0);
/// 2801 skip target slot (launcher default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_TP_COMMAND_2801: AtomicU64 = AtomicU64::new(0);

fn select_2801(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_TP_COMMAND_2801.store(target, Ordering::Relaxed);
    }
}

/// 2801 mid-function handler at [`HOOK_VA_2801`] (`rax` = text, `rdx` =
/// length, client in the register named by
/// [`PEBBLE_TP_COMMAND_CLIENT_SLOT`], `rbx` on 2801).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_tp_command_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let line: &[u8] = if state.rdx == 0 || state.rax == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rax as *const u8, state.rdx as usize)
    };
    let slot = PEBBLE_TP_COMMAND_CLIENT_SLOT.load(Ordering::Relaxed);
    let client = match register_at(ctx, slot) {
        Some(pointer) => pointer as *mut u8,
        None => core::ptr::null_mut(),   // unwritten slot: no command runs
    };
    let target = match apply_2103(client, line, &mut GameEffects2801) {
        Action2103::Pass => RESUME_VA_2801,
        Action2103::Empty | Action2103::Consumed => EPILOGUE_VA_2801,
    };
    select_2801(target);
    ACTION_SKIP
}

extern "C" {
    fn pebble_tramp_tp_command_2801();
}

/// 2801 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_TP_COMMAND_2801: unsafe extern "C" fn() =
    pebble_tramp_tp_command_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_tp_command_2801,
    pebble_handler_tp_command_2801,
    PEBBLE_ORIGINAL_TP_COMMAND_2801,
    PEBBLE_SKIP_TP_COMMAND_2801
);

/// Registry entry: the whole tp chain is superseded (hook, coordinate stub,
/// player stub and its data), because the native handler does all of it.
pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Jmp { resume: CONNECTED_VA, skip: CONNECTED_VA },
        trampoline_export: "PEBBLE_TRAMP_TP_COMMAND",
        exclude_patches: &[
            ("tp-command", "hook"),
            ("tp-command", "stub"),
            ("tp-command", "player-stub"),
            ("tp-command", "player-data"),
        ],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn coordinate_forms_parse_three_tokens() {
        let line = b".tp 1 2 3";
        let Parsed::Three(tokens) = parse(line).unwrap() else { panic!() };
        assert_eq!(tokens[0], Token { start: 4, len: 1 });
        assert_eq!(tokens[2], Token { start: 8, len: 1 });
        let line = b"/tp 10.5 ~ ~-2";
        let Parsed::Three(tokens) = parse(line).unwrap() else { panic!() };
        assert_eq!(&line[tokens[1].start..tokens[1].start + tokens[1].len], b"~");
        assert_eq!(&line[tokens[2].start..tokens[2].start + tokens[2].len], b"~-2");
        assert!(matches!(parse(b".TP  1\t2  3"), Some(Parsed::Three(_))));
        assert!(matches!(parse(b".tp 1 2 3   "), Some(Parsed::Three(_))));
    }

    #[test]
    fn player_form_is_one_token() {
        let line = b".tp alice";
        let Parsed::One(token) = parse(line).unwrap() else { panic!() };
        assert_eq!(&line[token.start..token.start + token.len], b"alice");
        assert!(matches!(parse(b".tp alice   "), Some(Parsed::One(_))));
    }

    #[test]
    fn wrong_token_counts_and_prefixes_pass() {
        for line in [&b""[..], b"hello", b".tp", b".tp ", b".tp 1 2",
                     b".tp 1 2 3 4", b".tpa 1 2 3", b"tp 1 2 3", b".tp1 2 3",
                     b".xp 1 2 3", b".tp alice bob", b".tp alice bob carol dave"] {
            assert_eq!(parse(line), None, "{line:?}");
        }
    }

    #[test]
    fn prefix_is_case_folded_and_separator_must_be_space_or_tab() {
        assert!(parse(b".TP 1 2 3").is_some());
        assert!(parse(b"/Tp 1 2 3").is_some());
        assert!(parse(b".tp\t1 2 3").is_some());
        assert_eq!(parse(b".tp,1 2 3"), None);
    }

    #[test]
    fn offline_state_short_circuits_the_coordinate_form_only() {
        let mut client = vec![0u8; ROSTER_COUNT + 8];
        client[CONNECTED_OFFSET..CONNECTED_OFFSET + 4]
            .copy_from_slice(&(-1i32).to_le_bytes());
        let mut recorder = NullEffects;
        assert_eq!(unsafe { apply(client.as_mut_ptr(), b".tp 1 2 3", &mut recorder) },
                   Action::Offline);
        assert_eq!(unsafe { apply(client.as_mut_ptr(), b"hello", &mut recorder) },
                   Action::Offline);
        // The player form runs before the coordinate stub and ignores it.
        assert_eq!(unsafe { apply(client.as_mut_ptr(), b".tp alice", &mut recorder) },
                   Action::Consumed);
        client[CONNECTED_OFFSET..CONNECTED_OFFSET + 4].copy_from_slice(&0i32.to_le_bytes());
        assert_eq!(unsafe { apply(client.as_mut_ptr(), b".tp 1 2 3", &mut recorder) },
                   Action::Consumed);
    }

    /// Effects that call nothing: the parse-only tests.
    struct NullEffects;

    impl Effects for NullEffects {
        unsafe fn teleport(&mut self, _client: *mut u8, _line: &[u8], _tokens: &[Token]) {}
        unsafe fn print(&mut self, _client: *mut u8, _text: &[u8]) {}
    }

    #[test]
    fn snap_writes_position_previous_and_zero_velocity() {
        let mut client = vec![0u8; VELOCITY + 12];
        let source = [10.0f32, 20.0, 30.0];
        unsafe { snap(client.as_mut_ptr(), source.as_ptr()) };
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
    fn seam_records_the_teleport() {
        let mut client = vec![0u8; CONNECTED_OFFSET + 4];
        let mut out = Outcome::zero();
        let line = b".tp 100 65 100";
        let path = unsafe {
            pebble_test_tp_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        };
        assert_eq!(path, 2);
        assert_eq!(out.argc, 3);
        assert_eq!(out.teleport_client, client.as_ptr() as u64);
        assert_eq!(out.token_len, [3, 2, 3]);
        assert_eq!(&out.token_data[..8], b"10065100");
    }

    #[test]
    fn seam_records_the_pass_and_the_offline_path() {
        let mut client = vec![0u8; CONNECTED_OFFSET + 4];
        let mut out = Outcome::zero();
        let line = b"hello";
        assert_eq!(unsafe {
            pebble_test_tp_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        }, 0);
        client[CONNECTED_OFFSET..CONNECTED_OFFSET + 4]
            .copy_from_slice(&(-1i32).to_le_bytes());
        assert_eq!(unsafe {
            pebble_test_tp_command(line.as_ptr(), line.len(), client.as_mut_ptr(), &mut out)
        }, 1);
    }

    #[test]
    fn seam_fails_closed_on_null_pointers() {
        let mut out = Outcome::zero();
        let mut client = vec![0u8; CONNECTED_OFFSET + 4];
        assert_eq!(unsafe {
            pebble_test_tp_command(core::ptr::null(), 0, client.as_mut_ptr(), &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_tp_command(b".tp 1 2 3".as_ptr(), 9, core::ptr::null(), &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_tp_command(b".tp 1 2 3".as_ptr(), 9, client.as_mut_ptr(),
                                   core::ptr::null_mut())
        }, 0);
    }

    #[test]
    fn documented_addresses_are_the_python_stubs() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x3FB60);
        assert_eq!(rva(CONNECTED_VA), 0x3FB6D);
        assert_eq!(rva(OFFLINE_VA), 0x41696);
        assert_eq!(rva(EPILOGUE_VA), 0x46DB7);
        assert_eq!(rva(TELEPORT_VA), 0x6F1C0);
        assert_eq!(rva(PRINTER_VA), 0x2C37B0);
        assert_eq!(ORIGINAL.len(), 13);
        assert_eq!(CONNECTED_VA - HOOK_VA, ORIGINAL.len());
    }

    #[test]
    fn documented_2301_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2301), 0x78F02);
        assert_eq!(rva(RESUME_VA_2301), 0x78F0B);
        assert_eq!(rva(EPILOGUE_VA_2301), 0x79368);
        assert_eq!(rva(TELEPORT_VA_2301), 0x7BBC0);
        assert_eq!(rva(PRINTER_VA_2301), 0x32B0A0);
        assert_eq!(IMAGE_BASE + 0x78F02, HOOK_VA_2301);
        assert_eq!(HOOK_VA_2301 + ORIGINAL_2301.len(), RESUME_VA_2301);
    }

    #[test]
    fn documented_2103_addresses_match_the_python_stub() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2103), 0x78982);
        assert_eq!(rva(RESUME_VA_2103), 0x7898B);
        assert_eq!(rva(EPILOGUE_VA_2103), 0x78DE8);
        assert_eq!(rva(TELEPORT_VA_2103), 0x7B640);
        assert_eq!(IMAGE_BASE + 0x78982, HOOK_VA_2103);
        assert_eq!(HOOK_VA_2103 + ORIGINAL_2103.len(), RESUME_VA_2103);
    }

    #[test]
    fn seam_2103_teleports_only_three_tokens() {
        let mut client = vec![0u8; CONNECTED_OFFSET + 4];
        let mut out = Outcome::zero();
        let line = b".tp 100 65 100";
        assert_eq!(unsafe {
            pebble_test_tp_command_2103(line.as_ptr(), line.len(),
                                        client.as_mut_ptr(), &mut out)
        }, 2);
        assert_eq!(out.argc, 3);
        assert_eq!(out.token_len, [3, 2, 3]);
        // A one-token form is the server's: fall through, no reply.
        let line = b".tp alice";
        assert_eq!(unsafe {
            pebble_test_tp_command_2103(line.as_ptr(), line.len(),
                                        client.as_mut_ptr(), &mut out)
        }, 0);
        assert_eq!(out.msg_len, 0);
        // The empty line is the displaced `je` path.
        assert_eq!(unsafe {
            pebble_test_tp_command_2103(b"".as_ptr(), 0, client.as_mut_ptr(),
                                        &mut out)
        }, 1);
        // Nothing else is handled.
        let line = b".tp 1 2";
        assert_eq!(unsafe {
            pebble_test_tp_command_2103(line.as_ptr(), line.len(),
                                        client.as_mut_ptr(), &mut out)
        }, 0);
        // The 2103 stub stops at the third token: a fourth is ignored.
        let line = b".tp 1 2 3 4";
        assert_eq!(unsafe {
            pebble_test_tp_command_2103(line.as_ptr(), line.len(),
                                        client.as_mut_ptr(), &mut out)
        }, 2);
        assert_eq!(out.token_len, [1, 1, 1]);
        assert_eq!(parse_three_2103(b".tp 1 2 3 4").map(|t| t[2]),
                   Some(Token { start: 8, len: 1 }));
        assert_eq!(parse(b".tp 1 2 3 4"), None);
    }

    #[test]
    fn registry_describes_the_tp_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Jmp { resume: CONNECTED_VA, skip: CONNECTED_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_TP_COMMAND");
        assert_eq!(hooks[0].exclude_patches,
                   &[("tp-command", "hook"), ("tp-command", "stub"),
                     ("tp-command", "player-stub"), ("tp-command", "player-data")]);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2801), 0x8A3A2);
        assert_eq!(rva(RESUME_VA_2801), 0x8A3AB);
        assert_eq!(rva(EPILOGUE_VA_2801), 0x8A808);
        assert_eq!(rva(TELEPORT_VA_2801), 0x8D080);
        assert_eq!(rva(PRINTER_VA_2801), 0x3C5F60);
        assert_eq!(IMAGE_BASE + 0x8A3A2, HOOK_VA_2801);
        assert_eq!(HOOK_VA_2801 + ORIGINAL_2801.len(), RESUME_VA_2801);
        assert_eq!(CLIENT_SLOT_2801, 0x28);
    }

    #[test]
    fn seam_2801_teleports_only_three_tokens() {
        let mut client = vec![0u8; CONNECTED_OFFSET + 4];
        let mut out = Outcome::zero();
        let line = b".tp 100 65 100";
        assert_eq!(unsafe {
            pebble_test_tp_command_2801(line.as_ptr(), line.len(),
                                         client.as_mut_ptr(), &mut out)
        }, 2);
        assert_eq!(out.argc, 3);
        assert_eq!(out.token_len, [3, 2, 3]);
        assert_eq!(out.teleport_client, client.as_ptr() as u64);
        // A one-token form is the server's: fall through, no reply.
        let line = b".tp alice";
        assert_eq!(unsafe {
            pebble_test_tp_command_2801(line.as_ptr(), line.len(),
                                         client.as_mut_ptr(), &mut out)
        }, 0);
        assert_eq!(out.msg_len, 0);
        // The empty line is the displaced `je` path.
        assert_eq!(unsafe {
            pebble_test_tp_command_2801(b"".as_ptr(), 0, client.as_mut_ptr(), &mut out)
        }, 1);
        // The 2801 stub stops at the third token: a fourth is ignored.
        let line = b".tp 1 2 3 4";
        assert_eq!(unsafe {
            pebble_test_tp_command_2801(line.as_ptr(), line.len(),
                                         client.as_mut_ptr(), &mut out)
        }, 2);
        assert_eq!(out.token_len, [1, 1, 1]);
    }

    #[test]
    fn the_2801_client_register_slot_names_rbx() {
        let mut ctx: JmpContext = unsafe { core::mem::zeroed() };
        ctx.rbx = 0x1234_5678;
        ctx.rax = 0x1111_1111;
        ctx.rsi = 0x2222_2222;
        assert_eq!(unsafe { register_at(&ctx, CTX_RBX) }, Some(0x1234_5678));
        assert_eq!(unsafe { register_at(&ctx, CTX_RAX) }, Some(0x1111_1111));
        assert_eq!(unsafe { register_at(&ctx, CTX_RSI) }, Some(0x2222_2222));
        assert_eq!(unsafe { register_at(&ctx, 0) }, None, "unwritten slot fails closed");
        assert_eq!(unsafe { register_at(&ctx, 0x70) }, None, "unknown slot fails closed");
        assert_eq!(unsafe { register_at(core::ptr::null(), CTX_RBX) }, None);
    }

    #[test]
    fn the_2801_manifest_carries_the_hook_and_slot() {
        let manifest = include_str!("../../manifest/tp_command-2801.json");
        assert!(manifest.contains("\"id\": \"tp_command.chat\""));
        assert!(manifest.contains("\"hook_va\": \"0x14008A3A2\""));
        assert!(manifest.contains("\"original\": \"4885d20f845d040000\""));
        assert!(manifest.contains("\"resume_va\": \"0x14008A3AB\""));
        assert!(manifest.contains("\"skip_va\": \"0x14008A808\""));
        assert!(manifest.contains("\"original_export\": \"PEBBLE_ORIGINAL_TP_COMMAND_2801\""));
        assert!(manifest.contains("\"skip_export\": \"PEBBLE_SKIP_TP_COMMAND_2801\""));
        assert!(manifest.contains("\"trampoline_export\": \"PEBBLE_TRAMP_TP_COMMAND_2801\""));
        assert!(manifest.contains("\"PEBBLE_TP_COMMAND_CLIENT_SLOT\": \"0x28\""));
        assert!(manifest.contains("\"builds\": [\"2801\"]"));
        assert!(manifest.contains("[\"tp-command\", \"hook\"]"));
        assert!(manifest.contains("[\"tp-command\", \"stub\"]"));
        assert!(manifest.contains("[\"tp-command\", \"player-stub\"]"));
        assert!(manifest.contains("[\"tp-command\", \"player-data\"]"));
    }
}
