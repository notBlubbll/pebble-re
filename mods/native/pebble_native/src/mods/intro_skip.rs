//! intro_skip: no "way in" scene when a realm loads (2301).
//!
//! What the player sees as the portal loading scene after `/hub` - and after
//! every other realm change - is the client's new-world intro
//! (`src/newworld_intro.rs`), run by the player update `0x140377330` while
//! the intro's struct exists: the camera on the portal stand, the stand
//! lighting, the portal opening at 2.3 s (`portal_open`, `portal_form`), the
//! way through (`portal_through`). The client has its own way out. The Pause
//! key (key code `0x72`, the keybind table's default for "Pause") sets the
//! intro's skipped byte, and from then on every frame takes the short path:
//! the scene block is bypassed and `0x14016d910` (the intro's step, "straight
//! in once the world is there") runs with tag 2, which keeps the byte set.
//!
//! This hook is that key press, made automatically at the first frame the game
//! looks for it (0.35 s into the intro, before the portal opens):
//!
//! ```text
//! 14037a7c4  mov  rax, [rsp+0x80]        ; <- the hook (8 bytes, resume 0x14037a7cc)
//! 14037a7cc  mov  rax, [rax+0x10]        ; the pressed keys' length
//! 14037a7d0  test rax, rax
//! 14037a7d3  je   0x14037b29c            ; no key: on with the frame
//! 14037a7d9  mov  rcx, [rsp+0x80]
//! 14037a7e1  mov  rcx, [rcx+8]
//! 14037a7e5  xor  edx, edx
//! 14037a7e7  cmp  byte [rcx+rdx], 0x72   ; Pause
//! 14037a7eb  je   0x14037b217            ; log "skipped with Escape at Ns", flag = 1
//! 14037a7f1  inc  rdx
//! 14037a7f4  cmp  rax, rdx
//! 14037a7f7  jne  0x14037a7e7
//! 14037a7f9  jmp  0x14037b29c
//! ...
//! 14037b28f  mov  byte [rsp+0x3c92], 1   ; what the Pause branch leaves behind
//! 14037b297  mov  rsi, [rsp+0x40]        ; the game struct
//! 14037b29c  mov  rcx, [rsp+0x1fd0]      ; <- the skip target: the scene gate
//! 14037b2a4  cmp  rcx, -1
//! 14037b2a8  setne al                    ; a stand spot exists
//! 14037b2ab  test byte [rsp+0x3c92], al
//! 14037b2b2  je   0x14037b2f5            ; the scene
//! 14037b2b4  ...  memcpy; tag 2; call 0x14016d910   ; skipped: straight in
//! ```
//!
//! The handler writes `[rsp+0x3c92] = 1` (only where it is 0) and returns
//! `ACTION_SKIP` to `0x14037b29c`: the Pause branch without its log line.
//! `0x14037b29c` reads no register the block leaves (`rax`, `rcx`, `rdx`) -
//! the game reaches it from a `je` with `rax = 0`, from the `jmp` after the
//! loop, and from the Pause branch after a call - so the jump is safe.
//!
//! The intro state is a 0x1cd8-byte struct. Between frames it sits in the
//! game struct at `+0x14628`; on every call the player update takes it out
//! (the game struct's copy becomes -2), copies it onto its stack frame at
//! `[rsp+0x1fc0]` and runs the scene on that copy, which the step stores back.
//! So at the hook site the copy is the intro: its first qword (`[rsp+0x1fc0]`)
//! is the discriminant, -2 meaning none, and that - the game's own condition
//! for running the block - is what the handler checks. In it, the skipped
//! byte is `[rsp+0x3c92]` (`+0x1cd2` in the struct) and the stand spot
//! `[rsp+0x1fd0]`. The game state (`[rsp+0x40]` -> `+0x19fb8`) is not what
//! gates the scene: a first version keyed on state 14 and never fired (two
//! live runs, 754 frames passed, 0 skipped). It is only recorded now, as a
//! bit per value seen.
//!
//! Off switch: `PEBBLE_INTRO_SKIP` set to `0`, `off`, `false`, `no` or `never`
//! passes every frame through unchanged. Counters, readable from outside the
//! process: `PEBBLE_INTRO_SKIP_DBG_SKIPS` (intros skipped),
//! `PEBBLE_INTRO_SKIP_DBG_PASSED` (frames left alone) and
//! `PEBBLE_INTRO_SKIP_DBG_STATE_MASK` (bit n = game state n seen at the site).
//!
//! Not touched: the first 0.35 s of the intro (the game takes no Pause there),
//! the "Opening ..." panel that is not the scene, and a world without a stand
//! spot, where the game runs the scene whatever the byte says (its own "the
//! stand would not light" fallback then takes over at 2.3 s).

use core::ptr;
use core::sync::atomic::{AtomicU64, AtomicU8, Ordering};
use std::sync::OnceLock;

use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "intro_skip";
pub const HOOK_ID: &str = "intro_skip.escape";

/// `mov rax, [rsp+0x80]` - the displaced 8 bytes: the head of the per-frame
/// Pause check.
pub const HOOK_VA: usize = 0x14037A7C4;
pub const ORIGINAL: &[u8] = &[0x48, 0x8B, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00];
/// Right after it: `mov rax, [rax+0x10]`.
pub const RESUME_VA: usize = 0x14037A7CC;
/// The scene gate the check falls into: `mov rcx, [rsp+0x1fd0]`.
pub const SKIP_VA: usize = 0x14037B29C;
/// The Pause branch's own store: `mov byte [rsp+0x3c92], 1`.
pub const PAUSE_STORE_VA: usize = 0x14037B28F;
/// The Pause key code the loop compares with (`cmp byte [rcx+rdx], 0x72`).
pub const PAUSE_KEY: u8 = 0x72;

/// The player update's stack frame (`rsp` at the hook site).
///
/// The game struct pointer the intro works on (`mov [rsp+0x40], r13` at the
/// function's head, `r13` = the entry `rcx`); diagnostic only.
pub const FRAME_GAME: usize = 0x40;
/// The intro struct's frame copy: its discriminant comes first.
pub const FRAME_INTRO: usize = 0x1FC0;
/// What the discriminant is when there is no intro (and what the game
/// struct's copy holds while the frame works on the taken one).
pub const INTRO_NONE: i64 = -2;
/// The skipped byte in that copy.
pub const FRAME_SKIPPED: usize = 0x3C92;
/// The stand spot (`Option`'s discriminant, -1 = none) in that copy.
pub const FRAME_STAND: usize = 0x1FD0;
/// The elapsed seconds of the intro in that copy.
pub const FRAME_ELAPSED: usize = 0x3C70;
/// The size of the copy, as the step stores it back.
pub const INTRO_SIZE: usize = 0x1CD8;

/// The skipped byte's offset in the intro struct itself (`+0x1cd2`, which
/// `0x14016d910` writes back as 1 whenever it runs with tag 2).
pub const INTRO_SKIPPED: usize = FRAME_SKIPPED - FRAME_INTRO;
/// The intro struct in the game struct (`Option<Intro>`: -1 none, -2 over).
pub const GAME_INTRO: usize = 0x14628;
/// The game state in the game struct (diagnostic).
pub const GAME_STATE: usize = 0x19FB8;

/// The off switch's name.
pub const SWITCH_ENV: &str = "PEBBLE_INTRO_SKIP";

// -- slots, switches and counters ---------------------------------------- //

/// Continuation sled slot (manifest `original_export`), filled by the launcher.
#[no_mangle]
pub static PEBBLE_ORIGINAL_INTRO_SKIP: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (manifest `skip_export`), filled by the launcher with the
/// live address of [`SKIP_VA`].
#[no_mangle]
pub static PEBBLE_SKIP_INTRO_SKIP: AtomicU64 = AtomicU64::new(0);

/// Intros skipped (the byte raised).
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_DBG_SKIPS: AtomicU64 = AtomicU64::new(0);
/// Frames the hook left alone (no intro, or switched off).
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_DBG_PASSED: AtomicU64 = AtomicU64::new(0);
/// Diagnostic: bit n set once game state n was seen at the site (a missing
/// game pointer, never so in the game, costs bit 63).
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_DBG_STATE_MASK: AtomicU64 = AtomicU64::new(0);

// The addresses and offsets above, for `_re/native_checks/intro_skip.py`.
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_HOOK_VA: AtomicU64 = AtomicU64::new(HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_RESUME_VA: AtomicU64 = AtomicU64::new(RESUME_VA as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_SKIP_VA: AtomicU64 = AtomicU64::new(SKIP_VA as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_PAUSE_STORE_VA: AtomicU64 = AtomicU64::new(PAUSE_STORE_VA as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_FRAME_GAME: AtomicU64 = AtomicU64::new(FRAME_GAME as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_FRAME_INTRO: AtomicU64 = AtomicU64::new(FRAME_INTRO as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_FRAME_SKIPPED: AtomicU64 = AtomicU64::new(FRAME_SKIPPED as u64);
#[no_mangle]
pub static PEBBLE_INTRO_SKIP_INTRO_SIZE: AtomicU64 = AtomicU64::new(INTRO_SIZE as u64);

/// 0 = the environment decides (once), 1 = on, 2 = off; the test seam only.
static SWITCH_OVERRIDE: AtomicU8 = AtomicU8::new(0);

/// What a value of [`SWITCH_ENV`] means: only `0`, `off`, `false`, `no` and
/// `never` (any case) switch the hook off; unset and anything else leave it on.
pub fn switch_from_value(value: Option<&str>) -> bool {
    match value {
        None => true,
        Some(text) => !matches!(
            text.trim().to_ascii_lowercase().as_str(),
            "0" | "off" | "false" | "no" | "never"
        ),
    }
}

fn environment_switch() -> bool {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    *ENABLED.get_or_init(|| switch_from_value(std::env::var(SWITCH_ENV).ok().as_deref()))
}

/// Whether the hook is on.
pub fn enabled() -> bool {
    match SWITCH_OVERRIDE.load(Ordering::Relaxed) {
        1 => true,
        2 => false,
        _ => environment_switch(),
    }
}

/// What the hook does with one frame.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Action {
    /// No intro, or switched off: run the game's own check.
    PassThrough,
    /// An intro and on: raise the skipped byte where it is 0 and jump to the
    /// scene gate.
    Skip,
}

/// The decision for one frame of the player update: `intro` is the frame
/// copy's discriminant ([`INTRO_NONE`] when there is no intro).
pub const fn decide(intro: i64, on: bool) -> Action {
    if on && intro != INTRO_NONE {
        Action::Skip
    } else {
        Action::PassThrough
    }
}

/// Run the hook on the player update's stack frame: [`decide`] on the intro
/// copy, then the skipped byte. Returns the trampoline action.
///
/// # Safety
/// `frame` must be the player update's `rsp` at the hook site (or null): at
/// least [`FRAME_SKIPPED`] + 1 readable and writable bytes; when the pointer
/// at [`FRAME_GAME`] is not 0 or -1 it must be a readable game struct through
/// [`GAME_STATE`] + 4.
pub unsafe fn apply(frame: *mut u8) -> u32 {
    if decide_frame(frame) == Action::PassThrough {
        PEBBLE_INTRO_SKIP_DBG_PASSED.fetch_add(1, Ordering::Relaxed);
        return ACTION_CONTINUE;
    }
    let skipped = frame.add(FRAME_SKIPPED);
    if ptr::read_unaligned(skipped) == 0 {
        ptr::write_unaligned(skipped, 1);
        PEBBLE_INTRO_SKIP_DBG_SKIPS.fetch_add(1, Ordering::Relaxed);
    }
    ACTION_SKIP
}

/// [`decide`] for the frame the player update runs on, plus the diagnostic
/// that notes the game state seen. A missing frame (never so in the game)
/// passes through; a missing game pointer only costs the diagnostic's bit 63.
///
/// # Safety
/// `frame` null or at least [`FRAME_SKIPPED`] + 1 readable bytes, with a
/// readable game struct (or 0 or -1) at [`FRAME_GAME`].
unsafe fn decide_frame(frame: *mut u8) -> Action {
    if frame.is_null() {
        return Action::PassThrough;
    }
    let game = ptr::read_unaligned(frame.add(FRAME_GAME) as *const u64);
    let bit = if game == 0 || game == u64::MAX {
        1u64 << 63
    } else {
        1u64 << (ptr::read_unaligned((game as usize + GAME_STATE) as *const u32) & 63)
    };
    PEBBLE_INTRO_SKIP_DBG_STATE_MASK.fetch_or(bit, Ordering::Relaxed);
    decide(ptr::read_unaligned(frame.add(FRAME_INTRO) as *const i64), enabled())
}

/// Mid-function handler at `0x14037a7c4`: the frame is the hook site's `rsp`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_intro_skip(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    apply((*ctx).rsp as *mut u8)
}

extern "C" {
    fn pebble_tramp_intro_skip();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_INTRO_SKIP: unsafe extern "C" fn() = pebble_tramp_intro_skip;

crate::pebble_jmp_trampoline!(
    pebble_tramp_intro_skip,
    pebble_handler_intro_skip,
    PEBBLE_ORIGINAL_INTRO_SKIP,
    PEBBLE_SKIP_INTRO_SKIP
);

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Jmp {
            resume: RESUME_VA,
            skip: SKIP_VA,
        },
        trampoline_export: "PEBBLE_TRAMP_INTRO_SKIP",
        exclude_patches: &[],
    }]
}

// -- test seams ----------------------------------------------------------- //

/// Test seam for `_re/native_checks/intro_skip.py`: [`apply`] on a synthetic
/// frame with the switch forced (`enabled` 1 = on, anything else = off; the
/// environment's say is restored after). Returns the trampoline action and
/// leaves the frame's skipped byte and the counters as the handler would.
///
/// # Safety
/// `frame` null or at least [`FRAME_SKIPPED`] + 1 writable bytes with the
/// game pointer (or 0 or -1) at [`FRAME_GAME`] and the intro discriminant at
/// [`FRAME_INTRO`]; a game pointer must be readable through [`GAME_STATE`] + 4.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_intro_skip(frame: *mut u8, enabled: u32) -> u32 {
    SWITCH_OVERRIDE.store(if enabled != 0 { 1 } else { 2 }, Ordering::SeqCst);
    let action = apply(frame);
    SWITCH_OVERRIDE.store(0, Ordering::SeqCst);
    action
}

/// The counters, as `(skips, passed, state_mask)` written to `out` (three
/// `u64`); a nonzero `reset` clears them first. Returns 1, or 0 without `out`.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_intro_skip_counters(reset: u64, out: *mut u64) -> u32 {
    if reset != 0 {
        PEBBLE_INTRO_SKIP_DBG_SKIPS.store(0, Ordering::SeqCst);
        PEBBLE_INTRO_SKIP_DBG_PASSED.store(0, Ordering::SeqCst);
        PEBBLE_INTRO_SKIP_DBG_STATE_MASK.store(0, Ordering::SeqCst);
    }
    if out.is_null() {
        return 0;
    }
    ptr::write_unaligned(out, PEBBLE_INTRO_SKIP_DBG_SKIPS.load(Ordering::SeqCst));
    ptr::write_unaligned(out.add(1), PEBBLE_INTRO_SKIP_DBG_PASSED.load(Ordering::SeqCst));
    ptr::write_unaligned(
        out.add(2),
        PEBBLE_INTRO_SKIP_DBG_STATE_MASK.load(Ordering::SeqCst),
    );
    1
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A player-update frame with the game pointer and the intro
    /// discriminant in place: `(frame, game)`.
    fn frame_with(game: *mut u8, intro: i64) -> Vec<u8> {
        let mut frame = vec![0u8; FRAME_SKIPPED + 8];
        unsafe {
            ptr::write_unaligned(frame.as_mut_ptr().add(FRAME_GAME) as *mut u64, game as u64);
            ptr::write_unaligned(frame.as_mut_ptr().add(FRAME_INTRO) as *mut i64, intro);
        }
        frame
    }

    fn game_in_state(state: u32) -> Vec<u8> {
        let mut game = vec![0u8; GAME_STATE + 8];
        game[GAME_STATE..GAME_STATE + 4].copy_from_slice(&state.to_le_bytes());
        game
    }

    fn skipped(frame: &[u8]) -> u8 {
        frame[FRAME_SKIPPED]
    }

    #[test]
    fn documented_addresses_match_the_displaced_bytes() {
        use crate::game::IMAGE_BASE;
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x37A7C4);
        assert_eq!(RESUME_VA, IMAGE_BASE + 0x37A7CC);
        assert_eq!(SKIP_VA, IMAGE_BASE + 0x37B29C);
        assert_eq!(PAUSE_STORE_VA, IMAGE_BASE + 0x37B28F);
        // `mov rax, [rsp+0x80]`: REX.W, opcode 8B, ModRM 84 (SIB + disp32),
        // SIB 24 (base rsp), disp32 0x80 - rsp-relative, no branch: the
        // continuation sled may replay it.
        assert_eq!(ORIGINAL, &[0x48, 0x8B, 0x84, 0x24, 0x80, 0x00, 0x00, 0x00]);
        assert!(ORIGINAL.len() >= 5, "the jmp needs 5 bytes");
        assert_eq!(RESUME_VA, HOOK_VA + ORIGINAL.len());
        // The skip target is after the whole check: the gate the check falls into.
        assert!(SKIP_VA > PAUSE_STORE_VA && PAUSE_STORE_VA > RESUME_VA);
        // The frame offsets are the struct's: the copy starts at FRAME_INTRO.
        assert_eq!(INTRO_SKIPPED, 0x1CD2);
        assert_eq!(FRAME_STAND - FRAME_INTRO, 0x10);
        assert!(FRAME_SKIPPED + 1 <= FRAME_INTRO + INTRO_SIZE);
        assert!(FRAME_GAME < FRAME_INTRO);
        // The store the Pause branch makes addresses the byte the handler does.
        assert_eq!(PAUSE_KEY, 0x72);
    }

    /// The counters are the process's: the tests that zero or read them take
    /// this lock, so one test's reset never lands inside another's run.
    static COUNTERS: std::sync::Mutex<()> = std::sync::Mutex::new(());

    fn lock_counters() -> std::sync::MutexGuard<'static, ()> {
        COUNTERS.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    #[test]
    fn the_switch_is_on_unless_the_value_says_off() {
        assert!(switch_from_value(None));
        for off in ["0", "off", "OFF", " false ", "No", "never", "FALSE"] {
            assert!(!switch_from_value(Some(off)), "{off:?}");
        }
        for on in ["", "1", "on", "all", "yes", "hub"] {
            assert!(switch_from_value(Some(on)), "{on:?}");
        }
    }

    #[test]
    fn an_intro_is_skipped_while_on_and_nothing_else_is() {
        assert_eq!(decide(0, true), Action::Skip);
        for intro in [-1i64, 1, 2, 7, 8, i64::MAX] {
            assert_eq!(decide(intro, true), Action::Skip, "{intro}");
        }
        assert_eq!(decide(INTRO_NONE, true), Action::PassThrough);
        assert_eq!(decide(0, false), Action::PassThrough);
        assert_eq!(decide(INTRO_NONE, false), Action::PassThrough);
    }

    #[test]
    fn the_seam_raises_the_byte_once_and_jumps_to_the_gate() {
        let _guard = lock_counters();
        unsafe {
            let mut counters = [0u64; 3];
            // The counters are the process's: start this test from zero.
            pebble_test_intro_skip_counters(1, counters.as_mut_ptr());
            let mut game = game_in_state(9);
            let mut frame = frame_with(game.as_mut_ptr(), 7);
            frame[FRAME_STAND..FRAME_STAND + 8].copy_from_slice(&0u64.to_le_bytes());
            assert_eq!(skipped(&frame), 0);
            assert_eq!(pebble_test_intro_skip(frame.as_mut_ptr(), 1), ACTION_SKIP);
            assert_eq!(skipped(&frame), 1);
            // Already skipped (the game stored 1 back): still to the gate, the
            // byte and the counter left alone.
            assert_eq!(pebble_test_intro_skip(frame.as_mut_ptr(), 1), ACTION_SKIP);
            assert_eq!(skipped(&frame), 1);
            pebble_test_intro_skip_counters(0, counters.as_mut_ptr());
            assert_eq!(counters[0], 1, "one intro counted as skipped");
            assert_eq!(counters[1], 0);
            assert_eq!(counters[2], 1 << 9, "the diagnostic saw game state 9 and nothing else");
            // Switched off: the game's own check runs and nothing is written.
            frame[FRAME_SKIPPED] = 0;
            assert_eq!(pebble_test_intro_skip(frame.as_mut_ptr(), 0), ACTION_CONTINUE);
            assert_eq!(skipped(&frame), 0);
            pebble_test_intro_skip_counters(0, counters.as_mut_ptr());
            assert_eq!(counters[0], 1);
            assert_eq!(counters[1], 1);
        }
    }

    #[test]
    fn no_intro_passes_through_untouched_whatever_the_game_state() {
        let _guard = lock_counters();
        unsafe {
            for state in [0u32, 2, 5, 9, 13, 14, 15, 63, 64, u32::MAX] {
                let mut game = game_in_state(state);
                let mut frame = frame_with(game.as_mut_ptr(), INTRO_NONE);
                frame[FRAME_SKIPPED] = 0xA5;
                assert_eq!(pebble_test_intro_skip(frame.as_mut_ptr(), 1), ACTION_CONTINUE, "{state}");
                assert_eq!(skipped(&frame), 0xA5, "{state}");
            }
        }
    }

    #[test]
    fn a_missing_frame_is_passed_through_and_a_missing_game_pointer_only_costs_the_diagnostic() {
        let _guard = lock_counters();
        unsafe {
            let mut counters = [0u64; 3];
            pebble_test_intro_skip_counters(1, counters.as_mut_ptr());
            assert_eq!(pebble_test_intro_skip(ptr::null_mut(), 1), ACTION_CONTINUE);
            // No game pointer: the intro copy still decides.
            let mut frame = frame_with(ptr::null_mut(), 0);
            assert_eq!(pebble_test_intro_skip(frame.as_mut_ptr(), 1), ACTION_SKIP);
            assert_eq!(skipped(&frame), 1);
            let mut frame = frame_with(u64::MAX as *mut u8, INTRO_NONE);
            assert_eq!(pebble_test_intro_skip(frame.as_mut_ptr(), 1), ACTION_CONTINUE);
            pebble_test_intro_skip_counters(0, counters.as_mut_ptr());
            assert_eq!(counters, [1, 2, 1 << 63], "one skip, two passes, only the diagnostic's bit for a missing game pointer");
            // A null context is the game's own check.
            assert_eq!(pebble_handler_intro_skip(ptr::null_mut(), ptr::null_mut()), ACTION_CONTINUE);
            // The counters seam answers 1 with an output and 0 without.
            assert_eq!(pebble_test_intro_skip_counters(0, ptr::null_mut()), 0);
            let mut counters = [1u64, 2, 4];
            assert_eq!(pebble_test_intro_skip_counters(1, counters.as_mut_ptr()), 1);
            assert_eq!(counters, [0, 0, 0]);
        }
    }

    #[test]
    fn registry_describes_the_jmp_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].entry, Entry::Jmp { resume: RESUME_VA, skip: SKIP_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_INTRO_SKIP");
        assert!(hooks[0].exclude_patches.is_empty());
    }
}
