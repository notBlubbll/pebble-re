//! 2801 saved-account branch. The client has already loaded the account
//! (0x1400e54a8) and RBP points to its name. Jump directly to the name
//! clone at 0x1400e660a; the client supplies its own session and calls
//! 0x1404c55d0. Leave subsequent visits and failed logins interactive.
use crate::{JmpContext, ACTION_CONTINUE, ACTION_SKIP};
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};

#[no_mangle]
pub static PEBBLE_ORIGINAL_SESSION_RESUME: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_SESSION_RESUME: AtomicU64 = AtomicU64::new(0);
static USED: AtomicBool = AtomicBool::new(false);
static OPENED: AtomicBool = AtomicBool::new(false);
static SELECTED: AtomicBool = AtomicBool::new(false);

#[no_mangle]
pub static PEBBLE_ORIGINAL_SESSION_SERVER: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_SESSION_SERVER: AtomicU64 = AtomicU64::new(0);

// After the single local server's row is prepared, enter Select's
// cleanup and account load (0x14151e160). RSI is client+0x3f10.
#[no_mangle]
pub extern "C" fn pebble_handler_session_server(_: *mut JmpContext, _: *mut u8) -> u32 {
    if OPENED.load(Ordering::Relaxed) && !SELECTED.swap(true, Ordering::Relaxed) {
        ACTION_SKIP
    } else {
        ACTION_CONTINUE
    }
}
extern "C" {
    fn pebble_tramp_session_server();
}
#[no_mangle]
pub static PEBBLE_TRAMP_SESSION_SERVER: unsafe extern "C" fn() = pebble_tramp_session_server;
crate::pebble_jmp_trampoline!(
    pebble_tramp_session_server,
    pebble_handler_session_server,
    PEBBLE_ORIGINAL_SESSION_SERVER,
    PEBBLE_SKIP_SESSION_SERVER
);

#[no_mangle]
pub static PEBBLE_ORIGINAL_SESSION_TITLE: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_SESSION_TITLE: AtomicU64 = AtomicU64::new(0);

/// # Safety
/// Title frame epilogue, RSI still points to the client. Both title
/// tables (0x142f95c90 and 0x142f95d08) map Play to action 2.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_session_title(ctx: *mut JmpContext, _: *mut u8) -> u32 {
    if OPENED.load(Ordering::Relaxed) || std::env::var_os("PEBBLE_RESUME_NAME").is_none()
        || OPENED.swap(true, Ordering::Relaxed)
    {
        return ACTION_CONTINUE;
    }
    (*ctx).rdx = 2;
    ACTION_SKIP
}

extern "C" {
    fn pebble_tramp_session_title();
}
#[no_mangle]
pub static PEBBLE_TRAMP_SESSION_TITLE: unsafe extern "C" fn() = pebble_tramp_session_title;
crate::pebble_jmp_trampoline!(
    pebble_tramp_session_title,
    pebble_handler_session_title,
    PEBBLE_ORIGINAL_SESSION_TITLE,
    PEBBLE_SKIP_SESSION_TITLE
);

fn take(used: &AtomicBool, actual: &[u8], expected: &[u8]) -> bool {
    !expected.is_empty() && actual == expected && !used.swap(true, Ordering::Relaxed)
}

/// # Safety
/// Only invoked at the pinned 2801 Play-as branch with a live account.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_session_resume(ctx: *mut JmpContext, _: *mut u8) -> u32 {
    if USED.load(Ordering::Relaxed) || (*ctx).rdi & 1 == 0 {
        return ACTION_CONTINUE;
    }
    let Ok(name) = std::env::var("PEBBLE_RESUME_NAME") else {
        return ACTION_CONTINUE;
    };
    let field = (*ctx).rbp as *const usize;
    if field.is_null() || name.is_empty() || *field.add(2) != name.len() {
        return ACTION_CONTINUE;
    }
    let actual = std::slice::from_raw_parts(*field.add(1) as *const u8, name.len());
    if take(&USED, actual, name.as_bytes()) {
        ACTION_SKIP
    } else {
        ACTION_CONTINUE
    }
}

extern "C" {
    fn pebble_tramp_session_resume();
}
#[no_mangle]
pub static PEBBLE_TRAMP_SESSION_RESUME: unsafe extern "C" fn() = pebble_tramp_session_resume;
crate::pebble_jmp_trampoline!(
    pebble_tramp_session_resume,
    pebble_handler_session_resume,
    PEBBLE_ORIGINAL_SESSION_RESUME,
    PEBBLE_SKIP_SESSION_RESUME
);

#[test]
fn session_resume_matches_once() {
    let used = AtomicBool::new(false);
    assert!(!take(&used, b"other", b"test"));
    assert!(!take(&used, b"", b""));
    assert!(take(&used, b"test", b"test"));
    assert!(!take(&used, b"test", b"test"));
}
