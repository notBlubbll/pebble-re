//! v-trigger: the `/v` vanish-trigger bridge, ported from the assembly stub of
//! `v_bridge_1207` (`mods/mitm/commands/v_bridge_1207.py`).
//!
//! The Python mod hooks the chat submit path at `0x14006CF7C` - the 15 bytes
//! `cmp dword [r12+0x8328], -1; je 0x14006E238` - and jumps into a stub in the
//! PE header slack.  The stub
//!
//! * jumps to `0x14006E238` while the connection state `[r12+0x8328]` is -1
//!   (offline),
//! * jumps to `0x14006CF8B` (the connected dispatcher) unless the line is
//!   exactly `/v` or `/V` (`rdx == 2`, `word [rax] | 0x2000 == 0x762F`),
//! * and otherwise writes the reserved ping nonce message at `[rsp+0x80]`,
//!   sends it through `client+0x41F0` and jumps to `0x14006ECD5` (done).
//!
//! The hook site is **mid-function** and the stub has three exits, so it uses
//! the mid-function entry ([`Entry::Jmp`]): the handler selects the
//! continuation, and `[rsp+0x80]` (the message buffer) is reachable through
//! [`JmpContext::rsp`].
//!
//! The displaced `cmp ...; je` contains a relative branch, so the continuation
//! sled must never run: every path returns `ACTION_SKIP` with the exact target
//! written into the skip slot.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_SKIP};

pub const MOD_NAME: &str = "v-trigger";
pub const HOOK_ID: &str = "v_trigger.vanish";

/// `cmp dword [r12+0x8328], -1; je 0x14006E238` - the displaced 15 bytes.
pub const HOOK_VA: usize = 0x14006CF7C;
pub const ORIGINAL: &[u8] = &[
    0x41, 0x83, 0xBC, 0x24, 0x28, 0x83, 0x00, 0x00, 0xFF, // cmp dword [r12+0x8328], -1
    0x0F, 0x84, 0xAD, 0x12, 0x00, 0x00,                 // je 0x14006E238
];
/// Where the connected dispatcher continues (right after the `je`).
pub const RESUME_VA: usize = 0x14006CF8B;
/// Target of the original `je`: the offline path.
pub const OFFLINE_VA: usize = 0x14006E238;
/// Where the sent-message path ends.
pub const DONE_VA: usize = 0x14006ECD5;

/// Connection send: `(client+0x41F0, &message)`.
pub const SEND_VA: usize = 0x1406BF720;
/// Connection object offset (`r12` is the client).
pub const CONNECTION_OFFSET: usize = 0x41F0;
/// Connection state dword compared with -1.
pub const STATE_OFFSET: usize = 0x8328;
/// The message is built at `[rsp+0x80]` on the hook site's stack.
pub const MESSAGE_STACK_OFFSET: usize = 0x80;

/// First qword of the message.
pub const PING_VARIANT: u64 = 0x48;
/// Second qword: the reserved vanish nonce (`"HSINAVBP"`).
pub const TRIGGER_NONCE: u64 = 0x504256414E495348;
/// Connection state meaning "offline".
pub const OFFLINE_STATE: i32 = -1;

/// What the stub does with one chat line.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Offline: jump to the offline path.
    Offline,
    /// Not the `/v` token: continue in the connected dispatcher.
    Connected,
    /// Send the vanish nonce and finish.
    Send,
}

/// Decide for one line exactly like the stub: the state dword first, then an
/// exact two-byte `/v` (case-insensitive) token.
pub fn decide(state: i32, line: &[u8]) -> Decision {
    if state == OFFLINE_STATE {
        return Decision::Offline;
    }
    if line.len() != 2 {
        return Decision::Connected;
    }
    let word = u16::from_le_bytes([line[0], line[1]]) | 0x2000;
    if word != 0x762F {
        return Decision::Connected;
    }
    Decision::Send
}

/// The game calls the stub makes, behind one boundary.
pub trait Effects {
    /// Connection send: `(client+0x41F0, &[variant, nonce])`.
    ///
    /// # Safety
    /// The pointers are valid for the running client.
    unsafe fn send(&mut self, connection: *mut u8, message: *const u64);
}

/// The continuation the stub takes after [`apply`].
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// Jump to the offline path.
    Offline,
    /// Continue in the connected dispatcher.
    Connected,
    /// Send and finish.
    Done,
}

/// The stub's effectful half: decide, then send the vanish nonce.
///
/// # Safety
/// `client` must point to the mapped client struct and `effects` must accept
/// the connection pointer derived from it.
pub unsafe fn apply<E: Effects>(client: *mut u8, line: &[u8], effects: &mut E)
    -> Action
{
    let state = core::ptr::read_unaligned(
        (client as usize + STATE_OFFSET) as *const i32);
    match decide(state, line) {
        Decision::Offline => Action::Offline,
        Decision::Connected => Action::Connected,
        Decision::Send => {
            let message = [PING_VARIANT, TRIGGER_NONCE];
            effects.send((client as usize + CONNECTION_OFFSET) as *mut u8,
                         message.as_ptr());
            Action::Done
        }
    }
}

/// Observable result of one seam run, mirrored field by field by the assembly
/// oracle in `_re/native_checks/v_trigger.py`.
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq)]
pub struct Outcome {
    /// 0 = offline, 1 = connected, 2 = sent.
    pub path: u32,
    /// The two message qwords written before the send.
    pub message: [u64; 2],
    /// Connection pointer passed to the send, relative to the client.
    pub connection: u64,
}

/// Differential seam for `_re/native_checks/v_trigger.py`: the same decision
/// as the handler, with the send recorded instead of executed.
///
/// Returns `out.path`.
///
/// # Safety
/// `line` must point to `len` readable bytes, `client` to a mapped client
/// struct and `out` to a writable [`Outcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_v_trigger(
    client: *const u8,
    len: u64,
    line: *const u8,
    out: *mut Outcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = Outcome::default();
    if client.is_null() || (line.is_null() && len != 0) {
        return 0;
    }
    let text = if len == 0 {
        &[][..]
    } else {
        core::slice::from_raw_parts(line, len as usize)
    };
    {
        let mut recorder = Recorder { out, client: client as u64 };
        match apply(client as *mut u8, text, &mut recorder) {
            Action::Offline => out.path = 0,
            Action::Connected => out.path = 1,
            Action::Done => out.path = 2,
        }
    }
    out.path
}

/// [`Effects`] that records every call into an [`Outcome`].
struct Recorder<'a> {
    out: &'a mut Outcome,
    /// Base the recorded connection pointer is reported relative to.
    client: u64,
}

impl Effects for Recorder<'_> {
    unsafe fn send(&mut self, connection: *mut u8, message: *const u64) {
        self.out.message = [*message, *message.add(1)];
        self.out.connection = connection as u64 - self.client;
    }
}

/// Connection send signature: `(connection, &message)`.
pub type SendFn = unsafe extern "C" fn(*mut u8, *const u64);

/// The real game call behind [`Effects`].
struct GameEffects;

impl Effects for GameEffects {
    unsafe fn send(&mut self, connection: *mut u8, message: *const u64) {
        let call: SendFn = core::mem::transmute(game::va(SEND_VA));
        call(connection, message)
    }
}

/// Continuation sled slot (launcher-written, manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_V_TRIGGER: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (launcher-written default, handler-selected per path).
#[no_mangle]
pub static PEBBLE_SKIP_V_TRIGGER: AtomicU64 = AtomicU64::new(0);

/// Store a live target in the skip slot when the module is mapped.
fn select(target_va: usize) {
    let target = game::va(target_va) as u64;
    if target != 0 {
        PEBBLE_SKIP_V_TRIGGER.store(target, Ordering::Relaxed);
    }
}

/// Mid-function handler at `0x14006CF7C`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_v_trigger(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_SKIP;
    }
    let state = &*ctx;
    let client = state.r12 as *mut u8;
    if client.is_null() {
        select(RESUME_VA);
        return ACTION_SKIP;
    }
    // A null text pointer with a nonzero length would fault in the stub; treat
    // it as an empty line (the decision never reads it unless len == 2).
    let line: &[u8] = if state.rdx == 0 || state.rax == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rax as *const u8, state.rdx as usize)
    };
    let target = match apply(client, line, &mut GameEffects) {
        Action::Offline => OFFLINE_VA,
        Action::Connected => RESUME_VA,
        Action::Done => DONE_VA,
    };
    select(target);
    ACTION_SKIP
}

extern "C" {
    fn pebble_tramp_v_trigger();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_V_TRIGGER: unsafe extern "C" fn() = pebble_tramp_v_trigger;

crate::pebble_jmp_trampoline!(
    pebble_tramp_v_trigger,
    pebble_handler_v_trigger,
    PEBBLE_ORIGINAL_V_TRIGGER,
    PEBBLE_SKIP_V_TRIGGER
);

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Jmp { resume: RESUME_VA, skip: RESUME_VA },
        trampoline_export: "PEBBLE_TRAMP_V_TRIGGER",
        exclude_patches: &[("v-trigger", "hook"), ("v-trigger", "stub")],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn offline_state_wins_over_every_line() {
        for line in [&b"/v"[..], b"/V", b"hello", b""] {
            assert_eq!(decide(-1, line), Decision::Offline, "{line:?}");
        }
        assert_eq!(decide(0, b""), Decision::Connected);
    }

    #[test]
    fn only_the_two_byte_slash_v_token_matches() {
        for line in [&b"/v"[..], b"/V"] {
            assert_eq!(decide(0, line), Decision::Send, "{line:?}");
        }
        for line in [&b"/vv"[..], b"/v ", b"v", b"/", b"/w", b"v/", b"/vvv", b""] {
            assert_eq!(decide(0, line), Decision::Connected, "{line:?}");
        }
        // The fold is on the high byte only (`or ecx, 0x2000`): '/' must be
        // exact, 'v' and 'V' both match.
        assert_eq!(decide(0, &[0x2F, 0x76]), Decision::Send);
        assert_eq!(decide(0, &[0x2F, 0x56]), Decision::Send);
        assert_eq!(decide(0, &[0x0F, 0x76]), Decision::Connected);
        assert_eq!(decide(0, &[0x2F, 0x36]), Decision::Connected);
    }

    #[test]
    fn non_offline_states_all_behave_alike() {
        for state in [0i32, 1, 2, 0x101, i32::MIN] {
            assert_eq!(decide(state, b"/v"), Decision::Send, "{state}");
            assert_eq!(decide(state, b"x"), Decision::Connected, "{state}");
        }
    }

    #[test]
    fn seam_records_the_send() {
        let client = vec![0u8; STATE_OFFSET + 4];
        let mut out = Outcome::default();
        let path = unsafe {
            pebble_test_v_trigger(client.as_ptr(), 2, b"/v".as_ptr(), &mut out)
        };
        assert_eq!(path, 2);
        assert_eq!(out.message, [PING_VARIANT, TRIGGER_NONCE]);
        assert_eq!(out.connection, CONNECTION_OFFSET as u64);
    }

    #[test]
    fn seam_records_offline_and_connected() {
        let mut client = vec![0u8; STATE_OFFSET + 4];
        client[STATE_OFFSET..STATE_OFFSET + 4].copy_from_slice(&(-1i32).to_le_bytes());
        let mut out = Outcome::default();
        assert_eq!(unsafe {
            pebble_test_v_trigger(client.as_ptr(), 2, b"/v".as_ptr(), &mut out)
        }, 0);
        assert_eq!(out.message, [0, 0]);
        client[STATE_OFFSET..STATE_OFFSET + 4].copy_from_slice(&0i32.to_le_bytes());
        assert_eq!(unsafe {
            pebble_test_v_trigger(client.as_ptr(), 2, b"/x".as_ptr(), &mut out)
        }, 1);
        assert_eq!(out.connection, 0);
    }

    #[test]
    fn seam_fails_closed_on_null_pointers() {
        let client = vec![0u8; STATE_OFFSET + 4];
        let mut out = Outcome::default();
        assert_eq!(unsafe {
            pebble_test_v_trigger(core::ptr::null(), 2, b"/v".as_ptr(), &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_v_trigger(client.as_ptr(), 2, core::ptr::null(), &mut out)
        }, 0);
        assert_eq!(unsafe {
            pebble_test_v_trigger(client.as_ptr(), 2, b"/v".as_ptr(),
                                  core::ptr::null_mut())
        }, 0);
    }

    #[test]
    fn documented_addresses_match_the_displaced_bytes() {
        use crate::game::IMAGE_BASE;
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x6CF7C);
        // 9-byte cmp + 6-byte je.
        assert_eq!(ORIGINAL.len(), 15);
        assert_eq!(RESUME_VA, HOOK_VA + 15);
        assert_eq!(u32::from_le_bytes(ORIGINAL[4..8].try_into().unwrap()),
                   STATE_OFFSET as u32);
        // The je displacement: HOOK_VA + 9 + 6 + rel32 == OFFLINE_VA.
        let rel = i32::from_le_bytes(ORIGINAL[11..15].try_into().unwrap());
        assert_eq!((HOOK_VA + 15) as i64 + i64::from(rel), OFFLINE_VA as i64);
    }

    #[test]
    fn registry_describes_the_vanish_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Jmp { resume: RESUME_VA, skip: RESUME_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_V_TRIGGER");
        assert_eq!(hooks[0].exclude_patches,
                   &[("v-trigger", "hook"), ("v-trigger", "stub")]);
    }
}
