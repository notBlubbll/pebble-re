//! sprint: double-tap forward to run faster (build 2301).
//!
//! "If the user presses W twice (hook into movement, not a key watcher), apply
//! a speed boost of +50 % (eg 100 = 150, 200 = 250) to the player."
//!
//! Both examples add exactly 50 on the game's 100 scale, so that is the rule
//! ([`MODE_ADD`], the default) for the displayed Speed stat: a sprint adds half
//! the game's own, unmodified speed on top of whatever the tick would have
//! stored - 100 -> 150 in an ordinary world, 200 -> 250 in the Hall, where
//! `hub_speed` doubles the speed. "+50 % of the stored speed" (200 -> 300 in
//! the Hall) is [`MODE_TIMES`], a run-time switch.
//!
//! ## The stat hook: `sprint.speed`
//!
//! Every world tick (`0x14032fcf0`, `src/world.rs`) computes the local player's
//! movement speed and stores it, right before the three stores the `hub_speed` /
//! `hub_night_vision` / `slash_prefix` hooks already use:
//!
//! ```text
//! 140342803  mov  rcx, r15            ; the client
//! 140342806  mov  dl, 1
//! 140342808  call 0x14031c0c0         ; fn(client, true) -> (speed, second)
//! 14034280d  movss [r15+0x19f90], xmm0    ; speed[0]  <- hub_speed.stat
//! 140342816  movss [r15+0x19f94], xmm1    ; speed[1]  <- hub_night_vision
//! ```
//!
//! `sprint.speed` is an [`Entry::Call`] hook on that `call`: the handler makes
//! the game's own call (`fn(client, true)`, reached through `game::va`
//! arithmetic, so ASLR is handled), multiplies the speed by the sprint factor
//! while the player is sprinting, writes the result into the saved `xmm0` (and
//! the second float, unchanged, into `xmm1`) and answers the call
//! (`ACTION_RETURN`). The factor is chosen so that the *stored* speed is what
//! the rule says: `hub_speed` stores `speed x F` (`F` = 2 in the Hall, else
//! 1), this hook answers `speed x (1 + 0.5 / F)`, and the tick stores
//! `speed x F + 0.5 x speed`. [`hub_factor`] repeats `hub_speed`'s rule.
//!
//! `[client+0x19f90]` is read only by the stats UI (`0x1402750f4`,
//! `0x14027217d`), so this hook alone changes only the displayed Speed stat.
//! The real movement is scaled by the two hooks below.
//!
//! ## The movement hooks: `sprint.walk` and `sprint.fly`
//!
//! Both scale the speed constant, never the stored velocity and never the
//! jump-power field `client+0x19f94` (post-scaling velocity feeds back into
//! the next tick's damping and diverges; jump power is only vertical).
//!
//! * **`sprint.walk`** at `0x140078301`, in the walking function `0x140076a90`
//!   (called once per tick from `0x14034cee5`, client in **`rsi`**):
//!
//!   ```text
//!   1400782f8  test r12b, dil
//!   1400782fb  je   0x140078399
//!   140078301  movss xmm0, dword ptr [rip + 0x264a69f]  ; 0x1426c29a8 = 4.4
//!   140078309  mulss xmm7, xmm0
//!   14007830d  mulss xmm6, xmm0
//!   ```
//!
//!   The handler writes `xmm0 = 4.4 x factor` on a sprint tick (the constant
//!   is read from the executable at `0x1426c29a8`) and resumes at
//!   `0x140078309`; the later `1.0` / `1.35` block bonus still multiplies on
//!   top.
//!
//! * **`sprint.fly`** at `0x1403489cc`, in the fly branch of the world tick
//!   (client in **`rdi`**):
//!
//!   ```text
//!   1403489cc  movss xmm1, dword ptr [rip + 0x238cbfc]  ; 0x1426d55d0 = 1/60
//!   1403489d4  movshdup xmm3, xmm2
//!   1403489d8  mulss xmm2, xmm1
//!   ...
//!   1403489e4  mulss xmm3, xmm1
//!   ...
//!   1403489f8  mulss xmm0, xmm1
//!   ```
//!
//!   The handler writes `xmm1 = dt x factor` on a sprint tick (the constant is
//!   read from `0x1426d55d0`) and resumes at `0x1403489d4`, scaling the whole
//!   fly displacement (x, y and z) without touching velocity.
//!
//! Both loads are RIP-relative. `native_mods.check_displaced` refuses to replay
//! a RIP-relative instruction from a continuation sled, so both hooks use the
//! [`Entry::Call`] shape: the launcher writes a 5-byte `call` over the first
//! five bytes of the 8-byte instruction and pads the remaining three with
//! `nop`s. The handler always rewrites the target xmm register and returns
//! `ACTION_RETURN`; the trampoline's `ret` returns to `hook_va + 5`, the three
//! padding `nop`s execute, and execution reaches `resume_va = hook_va + 8`
//! without ever replaying the RIP-relative load. `rsp % 16 == 0` at both sites
//! (`0x140076a90`: 8 pushes + `sub rsp, 0x188`; `0x14032fcf0`: 8 pushes +
//! `sub rsp, 0x1bc8`), so the call trampoline's fixed frame is 16-byte aligned.
//!
//! ## Double tap
//!
//! [`observe_forward`] is the whole rule, fed with the game's own "forward is
//! held" state (the `f32` at `client + 0x3370`, > 0.0 - never the keyboard):
//! two press *starts* within [`DOUBLE_TAP_MS`] start a sprint, holding forward
//! keeps it, the release ends it. A single press never sprints. The clock is
//! `GetTickCount64`, as in `profile_save`. Every hook observes the same state
//! machine (one source of truth in this module); the speed hook runs once per
//! fixed tick, so releases are seen even when the player is not moving.
//!
//! ## Switches (run-time, exported)
//!
//! * `PEBBLE_SPRINT_ENABLED` (default 1): 0 passes both the stat and the
//!   movement through unchanged.
//! * `PEBBLE_SPRINT_MODE` (default [`MODE_ADD`]): the stat hook's rule.
//! * `PEBBLE_SPRINT_MOVE_FACTOR` (f32 bits, default 1.5): the movement
//!   multiplier on a sprint tick (walk 4.4 -> 6.6, fly dt 1/60 -> 1/40).
//!   Non-finite or negative values fall back to 1.5; 1.0 means no boost.
//! * `PEBBLE_SPRINT_FLY` (default 1): 0 leaves the fly dt stock while walking
//!   still sprints.
//!
//! The handler pins the first client it serves: the sprint state is the local
//! player's, and no other client (a preview tick, say) observes it.

use core::sync::atomic::{AtomicU32, AtomicU64, AtomicU8, Ordering};

use crate::context::Context;
use crate::game;
use crate::{Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

pub const MOD_NAME: &str = "sprint";

// -- the speed call ------------------------------------------------------- //

pub const SPEED_HOOK_ID: &str = "sprint.speed";
/// `call 0x14031c0c0` in the world tick, right before the speed store.
pub const SPEED_HOOK_VA: usize = 0x140342808;
pub const SPEED_ORIGINAL: &[u8] = &[0xE8, 0xB3, 0x98, 0xFD, 0xFF];
/// The speed store that follows (`movss [r15+0x19f90], xmm0`).
pub const SPEED_RESUME_VA: usize = 0x14034280D;
/// The game's movement-speed function: `fn(client, true) -> (speed, second)`.
pub const SPEED_FN_VA: usize = 0x14031C0C0;
/// `speed[0]` in the client struct, where the tick stores the first result.
pub const SPEED_STAT_OFFSET: usize = 0x19F90;

// -- the walk target-speed load ------------------------------------------- //

pub const WALK_HOOK_ID: &str = "sprint.walk";
/// `movss xmm0, dword ptr [rip + 0x264a69f]` in `0x140076a90` (client in `rsi`).
pub const WALK_HOOK_VA: usize = 0x140078301;
pub const WALK_ORIGINAL: &[u8] = &[0xF3, 0x0F, 0x10, 0x05, 0x9F, 0xA6, 0x64, 0x02];
/// The instruction after the displaced load (`mulss xmm7, xmm0`).
pub const WALK_RESUME_VA: usize = 0x140078309;
/// The constant the load reads: `0x140078309 + 0x0264a69f` (f32 4.4).
pub const WALK_CONST_VA: usize = 0x1426C29A8;
/// The walking target speed (`0x1426c29a8`, bits `0x408ccccd`).
pub const WALK_SPEED: f32 = 4.4;
/// The xmm register the displaced instruction loads.
pub const WALK_XMM: usize = 0;

// -- the fly dt load ------------------------------------------------------ //

pub const FLY_HOOK_ID: &str = "sprint.fly";
/// `movss xmm1, dword ptr [rip + 0x238cbfc]` in the tick (client in `rdi`).
pub const FLY_HOOK_VA: usize = 0x1403489CC;
pub const FLY_ORIGINAL: &[u8] = &[0xF3, 0x0F, 0x10, 0x0D, 0xFC, 0xCB, 0x38, 0x02];
/// The instruction after the displaced load (`movshdup xmm3, xmm2`).
pub const FLY_RESUME_VA: usize = 0x1403489D4;
/// The constant the load reads: `0x1403489d4 + 0x0238cbfc` (f32 1/60).
pub const FLY_CONST_VA: usize = 0x1426D55D0;
/// The per-step fly `dt` (`0x1426d55d0`, bits `0x3c888889`).
pub const FLY_DT: f32 = 0.016666668;
/// The xmm register the displaced instruction loads.
pub const FLY_XMM: usize = 1;

/// `client + FORWARD_OFFSET`: f32 forward axis (> 0.0 = forward held).
pub const FORWARD_OFFSET: usize = 0x3370;

// -- build 2801 constants -------------------------------------------------- //
//
// 2801 (`2026122801`): the world tick is `0x1403d5970..0x140413049` (frame
// `mov eax, 0x2f48; call __chkstk; sub rsp, rax`, so `rsp % 16 == 0` at the
// hooks), the walking function `0x140087f30..0x140089c6f` (same prologue as
// 2301: 8 pushes + `sub rsp, 0x188`) and the speed function `0x1403c0040`.
// The client struct grew: forward 0x10250, realm 0x40D0, speed stat 0x1bcf4.
// At the fly site the client is in `rax` on 2801 (2301: `rdi`); the fly
// handler does not use its client argument (it uses the pinned client), so
// the trampoline's `rdx = rsi` is irrelevant there.

/// `call 0x1403c0040` in the world tick, right before the speed store.
pub const SPEED_HOOK_VA_2801: usize = 0x1403E6286;
pub const SPEED_ORIGINAL_2801: &[u8] = &[0xE8, 0xB5, 0x9D, 0xFD, 0xFF];
/// The speed store that follows (`movss [r15+0x1bcf4], xmm0`).
pub const SPEED_RESUME_VA_2801: usize = 0x1403E628B;
/// The game's movement-speed function: `fn(client, true) -> (speed, second)`.
pub const SPEED_FN_VA_2801: usize = 0x1403C0040;
/// `speed[0]` in the client struct, where the tick stores the first result.
pub const SPEED_STAT_OFFSET_2801: usize = 0x1BCF4;

/// `movss xmm0, dword ptr [rip + 0x2de257b]` in `0x140087f30` (client in `rsi`).
pub const WALK_HOOK_VA_2801: usize = 0x1400897A5;
pub const WALK_ORIGINAL_2801: &[u8] =
    &[0xF3, 0x0F, 0x10, 0x05, 0x7B, 0x25, 0xDE, 0x02];
/// The instruction after the displaced load (`mulss xmm7, xmm0`).
pub const WALK_RESUME_VA_2801: usize = 0x1400897AD;
/// The constant the load reads: `0x1400897ad + 0x02de257b` (f32 4.4).
pub const WALK_CONST_VA_2801: usize = 0x142E6BD28;

/// `movss xmm1, dword ptr [rip + 0x2a99b1b]` in the tick (client in `rax`).
pub const FLY_HOOK_VA_2801: usize = 0x1403E852D;
pub const FLY_ORIGINAL_2801: &[u8] =
    &[0xF3, 0x0F, 0x10, 0x0D, 0x1B, 0x9B, 0xA9, 0x02];
/// The instruction after the displaced load (`movshdup xmm3, xmm2`).
pub const FLY_RESUME_VA_2801: usize = 0x1403E8535;
/// The constant the load reads: `0x1403e8535 + 0x02a99b1b` (f32 1/60).
pub const FLY_CONST_VA_2801: usize = 0x142E82050;

/// `client + FORWARD_OFFSET_2801`: f32 forward axis (> 0.0 = forward held).
pub const FORWARD_OFFSET_2801: usize = 0x10250;
/// Realm discriminant in the client on 2801 (`hub_speed`'s Hall check).
pub const REALM_OFFSET_2801: usize = 0x40D0;

/// The game's speed function. It is Rust ABI code compiled by the same rustc
/// this crate pins (1.100.1): `(client, true)` arrives in `(rcx, dl)` and the
/// pair comes back in `(xmm0, xmm1)`, exactly as the call site expects.
type SpeedFn = unsafe fn(*mut u8, bool) -> (f32, f32);

// -- the rule ------------------------------------------------------------- //

/// Milliseconds between the starts of two forward presses that make a double
/// tap (the usual 300 ms of the mechanic this copies).
pub const DOUBLE_TAP_MS: u64 = 300;
/// `PEBBLE_SPRINT_MODE`: "+50" on the 100 scale - "100 = 150, 200 = 250".
/// Half the game's own speed is added on top of the stored speed.
pub const MODE_ADD: u64 = 0;
/// `PEBBLE_SPRINT_MODE`: +50 % of the stored speed - "100 = 150, 200 = 300".
pub const MODE_TIMES: u64 = 1;
/// How much of the game's own speed a sprint adds in [`MODE_ADD`] (half).
pub const SPRINT_ADD: f32 = 0.5;
/// The multiplier of [`MODE_TIMES`]: +50 %. Also the default movement factor.
pub const SPRINT_FACTOR: f32 = 1.5;

/// The Hall realm discriminant, as `hub_speed` reads it (`HALL_REALM` there).
pub const HALL_REALM: u32 = 1;
/// What `hub_speed` multiplies the speed by in the Hall (`FACTOR_HALL` there).
pub const HALL_FACTOR: f32 = 2.0;

/// What another tick's store multiplies the speed by: `hub_speed`'s rule.
pub const fn hub_factor(realm: u32) -> f32 {
    if realm == HALL_REALM { HALL_FACTOR } else { 1.0 }
}

/// The factor this stat hook answers with on a sprint tick. With `hub_speed`'s
/// store on top, [`MODE_ADD`] stores `speed x F + SPRINT_ADD x speed` and
/// [`MODE_TIMES`] `speed x F x SPRINT_FACTOR`.
pub fn sprint_factor(mode: u64, realm: u32) -> f32 {
    match mode {
        MODE_ADD => 1.0 + SPRINT_ADD / hub_factor(realm),
        _ => SPRINT_FACTOR,
    }
}

/// The movement value written on a walk tick: `base x factor` when sprinting
/// and enabled, the original constant otherwise. The bool is whether the hook
/// took the sprint path.
pub const fn walk_speed(base: f32, active: bool, enabled: bool, factor: f32) -> (f32, bool) {
    if active && enabled {
        (base * factor, true)
    } else {
        (base, false)
    }
}

/// The movement value written on a fly tick: the fly switch must also be on.
pub const fn fly_dt(base: f32, active: bool, enabled: bool, fly: bool,
                    factor: f32) -> (f32, bool) {
    if active && enabled && fly {
        (base * factor, true)
    } else {
        (base, false)
    }
}

/// A move factor is usable when it is finite and not negative; anything else
/// falls back to the 1.5 default instead of poisoning the player's position.
pub fn sanitize_move_factor(value: f32) -> f32 {
    if value.is_finite() && value >= 0.0 {
        value
    } else {
        SPRINT_FACTOR
    }
}

/// The current `PEBBLE_SPRINT_MOVE_FACTOR` (f32 bits), sanitized.
pub fn move_factor() -> f32 {
    sanitize_move_factor(f32::from_bits(
        PEBBLE_SPRINT_MOVE_FACTOR.load(Ordering::Relaxed)))
}

// -- per-build slots ------------------------------------------------------ //

/// Offset in the client of the local player's forward input (`f32`,
/// `> 0.0` = forward held). Written by the launcher from the manifest
/// (`slots`); 0 - the default - means "not pinned for this build", and then
/// nothing is ever observed and no sprint can start.
#[no_mangle]
pub static PEBBLE_SPRINT_FORWARD_OFFSET: AtomicU64 = AtomicU64::new(0);

/// The realm discriminant in the client (`u32`), read exactly as `hub_speed`
/// reads it to pick its Hall factor. 0 = not pinned: never the Hall.
#[no_mangle]
pub static PEBBLE_SPRINT_REALM_OFFSET: AtomicU64 = AtomicU64::new(0);

/// [`MODE_ADD`] (0, the default) or [`MODE_TIMES`] (1); a run-time switch, so
/// a live session can compare both.
#[no_mangle]
pub static PEBBLE_SPRINT_MODE: AtomicU64 = AtomicU64::new(MODE_ADD);

/// 1 (the default) lets the sprint start; 0 passes the stat and the movement
/// through unchanged. A run-time switch, so a live session can compare both.
#[no_mangle]
pub static PEBBLE_SPRINT_ENABLED: AtomicU64 = AtomicU64::new(1);

/// The movement multiplier on a sprint tick, as f32 bits (default 1.5).
/// Walk: 4.4 -> 6.6. Fly: 1/60 -> 1/40.
#[no_mangle]
pub static PEBBLE_SPRINT_MOVE_FACTOR: AtomicU32 =
    AtomicU32::new(SPRINT_FACTOR.to_bits());

/// 1 (the default) lets a sprint scale the fly dt; 0 leaves flying stock
/// while walking still sprints.
#[no_mangle]
pub static PEBBLE_SPRINT_FLY: AtomicU64 = AtomicU64::new(1);

// -- state (the game thread only; Relaxed is enough) ---------------------- //

static FORWARD_HELD: AtomicU8 = AtomicU8::new(0);
/// [`NO_PRESS`] until the first press, then the millisecond the latest press
/// started.
static PRESS_STARTED_MS: AtomicU64 = AtomicU64::new(NO_PRESS);
static SPRINTING: AtomicU8 = AtomicU8::new(0);
/// The client this DLL serves: the first one the hook answered (0 until
/// then). Exported so a live reader can look at the client's stored speed.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_CLIENT: AtomicU64 = AtomicU64::new(0);

/// "No press has started yet".
pub const NO_PRESS: u64 = u64::MAX;

// -- counters, readable from another process ------------------------------ //

/// How often the speed hook ran (one per tick of the pinned client).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_CALLS: AtomicU64 = AtomicU64::new(0);
/// Forward presses seen (rising edges).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_PRESSES: AtomicU64 = AtomicU64::new(0);
/// Sprints started.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_STARTS: AtomicU64 = AtomicU64::new(0);
/// Speed-hook ticks the stat speed was scaled.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_SPRINT_TICKS: AtomicU64 = AtomicU64::new(0);
/// The last forward state (0 / 1).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_FORWARD: AtomicU64 = AtomicU64::new(0);
/// Ticks the sprint state was active (speed hook, regardless of `enabled`).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_ACTIVE_TICKS: AtomicU64 = AtomicU64::new(0);
/// Walk hook calls for the pinned client.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_WALK_CALLS: AtomicU64 = AtomicU64::new(0);
/// Walk hook calls that took the sprint path (the 4.4 constant was scaled).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_WALK_TAKEN: AtomicU64 = AtomicU64::new(0);
/// Walk hook calls that passed the game's constant through unchanged.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_WALK_PASSED: AtomicU64 = AtomicU64::new(0);
/// Fly hook calls for the pinned client.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_FLY_CALLS: AtomicU64 = AtomicU64::new(0);
/// Fly hook calls that took the sprint path (the dt constant was scaled).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_FLY_TAKEN: AtomicU64 = AtomicU64::new(0);
/// Fly hook calls that passed the game's dt through unchanged.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_FLY_PASSED: AtomicU64 = AtomicU64::new(0);
/// The last unscaled speed (f32 bits), as the game computed it.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_BASE_SPEED: AtomicU32 = AtomicU32::new(0);
/// The last speed this hook answered with (f32 bits), before `hub_speed`.
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_LAST_SPEED: AtomicU32 = AtomicU32::new(0);
/// The last second float of the speed function (f32 bits).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_SECOND: AtomicU32 = AtomicU32::new(0);
/// The last sprint factor (f32 bits; 1.0 while not sprinting).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_FACTOR: AtomicU32 = AtomicU32::new(1.0f32.to_bits());
/// The last value written to `xmm0` by the walk hook (f32 bits).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_WALK_LAST: AtomicU32 = AtomicU32::new(0);
/// The last value written to `xmm1` by the fly hook (f32 bits).
#[no_mangle]
pub static PEBBLE_SPRINT_DBG_FLY_LAST: AtomicU32 = AtomicU32::new(0);

// -- address exports (`sprint.addresses@2301`) ----------------------------- //

/// The hooked `call`, as an image-base VA.
#[no_mangle]
pub static PEBBLE_SPRINT_HOOK_VA_2301: AtomicU64 = AtomicU64::new(SPEED_HOOK_VA as u64);
/// The game's speed function it calls, as an image-base VA.
#[no_mangle]
pub static PEBBLE_SPRINT_SPEED_FN_VA_2301: AtomicU64 = AtomicU64::new(SPEED_FN_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_HOOK_VA_2301: AtomicU64 = AtomicU64::new(WALK_HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_RESUME_VA_2301: AtomicU64 =
    AtomicU64::new(WALK_RESUME_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_CONST_VA_2301: AtomicU64 =
    AtomicU64::new(WALK_CONST_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_CONST_VALUE_2301: AtomicU32 =
    AtomicU32::new(WALK_SPEED.to_bits());
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_REGISTER_2301: AtomicU64 = AtomicU64::new(WALK_XMM as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_HOOK_VA_2301: AtomicU64 = AtomicU64::new(FLY_HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_RESUME_VA_2301: AtomicU64 =
    AtomicU64::new(FLY_RESUME_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_CONST_VA_2301: AtomicU64 =
    AtomicU64::new(FLY_CONST_VA as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_CONST_VALUE_2301: AtomicU32 =
    AtomicU32::new(FLY_DT.to_bits());
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_REGISTER_2301: AtomicU64 = AtomicU64::new(FLY_XMM as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FORWARD_OFFSET_2301: AtomicU64 =
    AtomicU64::new(FORWARD_OFFSET as u64);

// -- address exports (`sprint.addresses@2801`) ----------------------------- //

/// The hooked `call`, as an image-base VA.
#[no_mangle]
pub static PEBBLE_SPRINT_HOOK_VA_2801: AtomicU64 = AtomicU64::new(SPEED_HOOK_VA_2801 as u64);
/// The game's speed function it calls, as an image-base VA.
#[no_mangle]
pub static PEBBLE_SPRINT_SPEED_FN_VA_2801: AtomicU64 =
    AtomicU64::new(SPEED_FN_VA_2801 as u64);
/// The speed stat the tick stores the result in (`client + 0x1bcf4`).
#[no_mangle]
pub static PEBBLE_SPRINT_SPEED_STAT_OFFSET_2801: AtomicU64 =
    AtomicU64::new(SPEED_STAT_OFFSET_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_HOOK_VA_2801: AtomicU64 =
    AtomicU64::new(WALK_HOOK_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_RESUME_VA_2801: AtomicU64 =
    AtomicU64::new(WALK_RESUME_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_CONST_VA_2801: AtomicU64 =
    AtomicU64::new(WALK_CONST_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_CONST_VALUE_2801: AtomicU32 =
    AtomicU32::new(WALK_SPEED.to_bits());
#[no_mangle]
pub static PEBBLE_SPRINT_WALK_REGISTER_2801: AtomicU64 = AtomicU64::new(WALK_XMM as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_HOOK_VA_2801: AtomicU64 =
    AtomicU64::new(FLY_HOOK_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_RESUME_VA_2801: AtomicU64 =
    AtomicU64::new(FLY_RESUME_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_CONST_VA_2801: AtomicU64 =
    AtomicU64::new(FLY_CONST_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_CONST_VALUE_2801: AtomicU32 =
    AtomicU32::new(FLY_DT.to_bits());
#[no_mangle]
pub static PEBBLE_SPRINT_FLY_REGISTER_2801: AtomicU64 = AtomicU64::new(FLY_XMM as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_FORWARD_OFFSET_2801: AtomicU64 =
    AtomicU64::new(FORWARD_OFFSET_2801 as u64);
#[no_mangle]
pub static PEBBLE_SPRINT_REALM_OFFSET_2801: AtomicU64 =
    AtomicU64::new(REALM_OFFSET_2801 as u64);

// -- the clock ------------------------------------------------------------ //

#[link(name = "kernel32")]
extern "system" {
    fn GetTickCount64() -> u64;
}

fn now_ms() -> u64 {
    unsafe { GetTickCount64() }
}

// -- the rule ------------------------------------------------------------- //

/// One observation of the forward state at `now_ms`; returns whether the
/// player is sprinting after it.
///
/// A press start within [`DOUBLE_TAP_MS`] of the previous press start begins
/// a sprint; holding forward keeps it; the release ends it.
pub fn observe_forward(forward: bool, now_ms: u64) -> bool {
    let was_held = FORWARD_HELD.swap(forward as u8, Ordering::Relaxed) != 0;
    PEBBLE_SPRINT_DBG_FORWARD.store(forward as u64, Ordering::Relaxed);
    if forward == was_held {
        return SPRINTING.load(Ordering::Relaxed) != 0;
    }
    if !forward {
        SPRINTING.store(0, Ordering::Relaxed);
        return false;
    }
    let _ = PEBBLE_SPRINT_DBG_PRESSES.fetch_add(1, Ordering::Relaxed);
    let started = PRESS_STARTED_MS.load(Ordering::Relaxed);
    PRESS_STARTED_MS.store(now_ms, Ordering::Relaxed);
    let again = started != NO_PRESS && now_ms.saturating_sub(started) < DOUBLE_TAP_MS;
    if again {
        let _ = PEBBLE_SPRINT_DBG_STARTS.fetch_add(1, Ordering::Relaxed);
    }
    SPRINTING.store(again as u8, Ordering::Relaxed);
    again
}

/// What the speed hook answers with: the speed times `factor` on a sprint
/// tick, the game's own values otherwise. The second float is never changed:
/// it is not known to be a speed.
pub const fn scale(speed: f32, second: f32, sprinting: bool, factor: f32) -> (f32, f32) {
    if !sprinting {
        return (speed, second);
    }
    (speed * factor, second)
}

/// The game's own "forward is held" for `client`: the f32 at
/// `client + PEBBLE_SPRINT_FORWARD_OFFSET` is > 0.0. False while the offset is
/// not pinned for this build, so nothing can be observed too early.
///
/// # Safety
/// `client` must be null or point to the running client struct.
pub unsafe fn forward_held(client: *const u8) -> bool {
    let offset = PEBBLE_SPRINT_FORWARD_OFFSET.load(Ordering::Relaxed) as usize;
    if offset == 0 || client.is_null() {
        return false;
    }
    core::ptr::read_unaligned(client.add(offset).cast::<f32>()) > 0.0
}

/// The realm discriminant of `client`, or `u32::MAX` (never the Hall) while
/// `PEBBLE_SPRINT_REALM_OFFSET` is not pinned.
///
/// # Safety
/// `client` must be null or point to the running client struct.
pub unsafe fn realm_of(client: *const u8) -> u32 {
    let offset = PEBBLE_SPRINT_REALM_OFFSET.load(Ordering::Relaxed) as usize;
    if offset == 0 || client.is_null() {
        return u32::MAX;
    }
    core::ptr::read_unaligned(client.add(offset).cast::<u32>())
}

/// Whether `client` is the one this DLL serves (the first one it answered).
fn pinned(client: *const u8) -> bool {
    if client.is_null() {
        return false;
    }
    let address = client as u64;
    match PEBBLE_SPRINT_DBG_CLIENT.compare_exchange(0, address, Ordering::Relaxed,
                                                    Ordering::Relaxed) {
        Ok(_) => true,
        Err(current) => current == address,
    }
}

/// One observation from a hook: advance the shared state machine with the
/// game's own forward input.
unsafe fn observe(client: *const u8) -> bool {
    observe_forward(forward_held(client), now_ms())
}

/// Read the original constant at `va` from the loaded executable, falling
/// back to the documented value when the module is not there (tests).
unsafe fn original_constant(va: usize, fallback: f32) -> f32 {
    let base = game::module_base();
    if base == 0 {
        return fallback;
    }
    let value = core::ptr::read_unaligned((base + game::rva(va)) as *const f32);
    if value.is_finite() && value > 0.0 {
        value
    } else {
        fallback
    }
}

/// Write `value` into the saved xmm register (low 32 bits, upper bits zero,
/// as `movss xmm, m32` does).
///
/// # Safety
/// `ctx` must point to a valid [`Context`] and `register` be < 6.
unsafe fn write_xmm(ctx: *mut Context, register: usize, value: f32) {
    if register >= (*ctx).xmm.len() {
        return;
    }
    let slot = core::ptr::addr_of_mut!((*ctx).xmm[register]) as *mut u8;
    let mut bytes = [0u8; 16];
    bytes[..4].copy_from_slice(&value.to_bits().to_le_bytes());
    core::ptr::copy_nonoverlapping(bytes.as_ptr(), slot, bytes.len());
}

// -- continuation slots --------------------------------------------------- //

/// The trampoline's `ACTION_CALL_ORIGINAL` target: the game's speed function.
/// A `call` hook has no slot the launcher fills, so the handler stores the
/// address every time it runs, before anything can jump through the slot.
#[no_mangle]
pub static PEBBLE_SPRINT_ORIGINAL_SPEED_FN: AtomicU64 = AtomicU64::new(0);

/// Required by `pebble_trampoline!` for `sprint.walk`. The handler always
/// writes `xmm0` itself and returns `ACTION_RETURN`, so this slot is never
/// jumped through.
#[no_mangle]
pub static PEBBLE_SPRINT_ORIGINAL_WALK: AtomicU64 = AtomicU64::new(0);

/// Required by `pebble_trampoline!` for `sprint.fly`. The handler always
/// writes `xmm1` itself and returns `ACTION_RETURN`, so this slot is never
/// jumped through.
#[no_mangle]
pub static PEBBLE_SPRINT_ORIGINAL_FLY: AtomicU64 = AtomicU64::new(0);

/// Hand a call back to the game: the original function answers it.
fn fail_closed(speed_fn_va: usize) -> u32 {
    let base = game::module_base();
    if base == 0 {
        // Never on Windows: answer with what the context already holds
        // rather than jump through an empty slot.
        return ACTION_RETURN;
    }
    PEBBLE_SPRINT_ORIGINAL_SPEED_FN
        .store((base + game::rva(speed_fn_va)) as u64, Ordering::Relaxed);
    ACTION_CALL_ORIGINAL
}

// -- handlers -------------------------------------------------------------- //

/// Trampoline handler for `sprint.speed`: makes the game's speed call for the
/// client in `rcx`, applies the sprint and answers it in `xmm0`/`xmm1`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_sprint_speed(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    speed_handler(ctx, SPEED_FN_VA)
}

/// The shared body of `sprint.speed` for one build's speed function VA.
///
/// # Safety
/// As for the exported handlers.
unsafe fn speed_handler(ctx: *mut Context, speed_fn_va: usize) -> u32 {
    if ctx.is_null() {
        return fail_closed(speed_fn_va);
    }
    let base = game::module_base();
    if base == 0 {
        return ACTION_RETURN;
    }
    let address = base + game::rva(speed_fn_va);
    // Every fail-closed exit of any later tick jumps through this slot.
    PEBBLE_SPRINT_ORIGINAL_SPEED_FN.store(address as u64, Ordering::Relaxed);
    let client = (*ctx).rcx as *mut u8;
    if client.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    let speed_fn: SpeedFn = core::mem::transmute(address);
    let (speed, second) = speed_fn(client, true);
    if !pinned(client) {
        return write_pair(ctx, speed, second);
    }
    let _ = PEBBLE_SPRINT_DBG_CALLS.fetch_add(1, Ordering::Relaxed);
    PEBBLE_SPRINT_DBG_BASE_SPEED.store(speed.to_bits(), Ordering::Relaxed);
    PEBBLE_SPRINT_DBG_SECOND.store(second.to_bits(), Ordering::Relaxed);
    let active = observe(client);
    if active {
        let _ = PEBBLE_SPRINT_DBG_ACTIVE_TICKS.fetch_add(1, Ordering::Relaxed);
    }
    let enabled = PEBBLE_SPRINT_ENABLED.load(Ordering::Relaxed) != 0;
    let sprinting = enabled && active;
    let factor = if sprinting {
        sprint_factor(PEBBLE_SPRINT_MODE.load(Ordering::Relaxed), realm_of(client))
    } else {
        1.0
    };
    PEBBLE_SPRINT_DBG_FACTOR.store(factor.to_bits(), Ordering::Relaxed);
    let (speed, second) = scale(speed, second, sprinting, factor);
    if sprinting {
        let _ = PEBBLE_SPRINT_DBG_SPRINT_TICKS.fetch_add(1, Ordering::Relaxed);
    }
    write_pair(ctx, speed, second)
}

/// Trampoline handler for 2801 `sprint.speed` (speed function `0x1403c0040`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_sprint_speed_2801(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    speed_handler(ctx, SPEED_FN_VA_2801)
}

/// Answer the hooked call with `(speed, second)` in `xmm0`/`xmm1`.
///
/// # Safety
/// `ctx` must point to a valid [`Context`].
unsafe fn write_pair(ctx: *mut Context, speed: f32, second: f32) -> u32 {
    // `addr_of_mut!`: no reference is ever formed to the raw-pointer deref.
    let xmm0 = core::ptr::addr_of_mut!((*ctx).xmm[0].0) as *mut u8;
    let xmm1 = core::ptr::addr_of_mut!((*ctx).xmm[1].0) as *mut u8;
    core::ptr::copy_nonoverlapping(speed.to_bits().to_le_bytes().as_ptr(), xmm0, 4);
    core::ptr::copy_nonoverlapping(second.to_bits().to_le_bytes().as_ptr(), xmm1, 4);
    PEBBLE_SPRINT_DBG_LAST_SPEED.store(speed.to_bits(), Ordering::Relaxed);
    ACTION_RETURN
}

/// Handler for `sprint.walk` at `0x140078301`: writes `4.4 x factor` into
/// `xmm0` on a sprint tick, the original `4.4` otherwise, and returns to the
/// launcher's padding (`hook_va + 5`) so the code resumes at `0x140078309`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_sprint_walk(
    ctx: *mut Context,
    client: *mut u8,
) -> u32 {
    walk_handler(ctx, client, WALK_CONST_VA)
}

/// The shared body of `sprint.walk` for one build's 4.4 constant VA.
///
/// # Safety
/// As for the exported handlers.
unsafe fn walk_handler(ctx: *mut Context, client: *mut u8, const_va: usize) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    let base = original_constant(const_va, WALK_SPEED);
    let mut value = base;
    if !client.is_null() && pinned(client) {
        let active = observe(client);
        let _ = PEBBLE_SPRINT_DBG_WALK_CALLS.fetch_add(1, Ordering::Relaxed);
        let enabled = PEBBLE_SPRINT_ENABLED.load(Ordering::Relaxed) != 0;
        let (scaled, taken) = walk_speed(base, active, enabled, move_factor());
        PEBBLE_SPRINT_DBG_WALK_LAST.store(scaled.to_bits(), Ordering::Relaxed);
        if taken {
            let _ = PEBBLE_SPRINT_DBG_WALK_TAKEN.fetch_add(1, Ordering::Relaxed);
        } else {
            let _ = PEBBLE_SPRINT_DBG_WALK_PASSED.fetch_add(1, Ordering::Relaxed);
        }
        value = scaled;
    }
    write_xmm(ctx, WALK_XMM, value);
    ACTION_RETURN
}

/// Trampoline handler for 2801 `sprint.walk` (4.4 at `0x142e6bd28`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_sprint_walk_2801(
    ctx: *mut Context,
    client: *mut u8,
) -> u32 {
    walk_handler(ctx, client, WALK_CONST_VA_2801)
}

/// Handler for `sprint.fly` at `0x1403489cc`: writes `dt x factor` into
/// `xmm1` on a sprint tick (the client is in `rdi` at the hook site; the
/// pinned client is the same local client, since the call trampoline does not
/// save `rdi`), the original `dt` otherwise, and returns to the launcher's
/// padding so the code resumes at `0x1403489d4`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_sprint_fly(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    fly_handler(ctx, FLY_CONST_VA)
}

/// The shared body of `sprint.fly` for one build's dt constant VA.
///
/// # Safety
/// As for the exported handlers.
unsafe fn fly_handler(ctx: *mut Context, const_va: usize) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    let base = original_constant(const_va, FLY_DT);
    let mut value = base;
    let client = PEBBLE_SPRINT_DBG_CLIENT.load(Ordering::Relaxed) as *mut u8;
    if !client.is_null() && pinned(client) {
        let active = observe(client);
        let _ = PEBBLE_SPRINT_DBG_FLY_CALLS.fetch_add(1, Ordering::Relaxed);
        let enabled = PEBBLE_SPRINT_ENABLED.load(Ordering::Relaxed) != 0;
        let fly = PEBBLE_SPRINT_FLY.load(Ordering::Relaxed) != 0;
        let (scaled, taken) = fly_dt(base, active, enabled, fly, move_factor());
        PEBBLE_SPRINT_DBG_FLY_LAST.store(scaled.to_bits(), Ordering::Relaxed);
        if taken {
            let _ = PEBBLE_SPRINT_DBG_FLY_TAKEN.fetch_add(1, Ordering::Relaxed);
        } else {
            let _ = PEBBLE_SPRINT_DBG_FLY_PASSED.fetch_add(1, Ordering::Relaxed);
        }
        value = scaled;
    }
    write_xmm(ctx, FLY_XMM, value);
    ACTION_RETURN
}

/// Trampoline handler for 2801 `sprint.fly` (dt at `0x142e82050`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_sprint_fly_2801(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    fly_handler(ctx, FLY_CONST_VA_2801)
}

extern "C" {
    fn pebble_tramp_sprint_speed();
    fn pebble_tramp_sprint_walk();
    fn pebble_tramp_sprint_fly();
    fn pebble_tramp_sprint_speed_2801();
    fn pebble_tramp_sprint_walk_2801();
    fn pebble_tramp_sprint_fly_2801();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SPRINT_SPEED: unsafe extern "C" fn() = pebble_tramp_sprint_speed;
/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SPRINT_WALK: unsafe extern "C" fn() = pebble_tramp_sprint_walk;
/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SPRINT_FLY: unsafe extern "C" fn() = pebble_tramp_sprint_fly;
/// Export read by the launcher: holds the 2801 trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SPRINT_SPEED_2801: unsafe extern "C" fn() =
    pebble_tramp_sprint_speed_2801;
/// Export read by the launcher: holds the 2801 trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SPRINT_WALK_2801: unsafe extern "C" fn() =
    pebble_tramp_sprint_walk_2801;
/// Export read by the launcher: holds the 2801 trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_SPRINT_FLY_2801: unsafe extern "C" fn() =
    pebble_tramp_sprint_fly_2801;

crate::pebble_trampoline!(
    pebble_tramp_sprint_speed,
    pebble_handler_sprint_speed,
    PEBBLE_SPRINT_ORIGINAL_SPEED_FN
);

crate::pebble_trampoline!(
    pebble_tramp_sprint_walk,
    pebble_handler_sprint_walk,
    PEBBLE_SPRINT_ORIGINAL_WALK
);

crate::pebble_trampoline!(
    pebble_tramp_sprint_fly,
    pebble_handler_sprint_fly,
    PEBBLE_SPRINT_ORIGINAL_FLY
);

crate::pebble_trampoline!(
    pebble_tramp_sprint_speed_2801,
    pebble_handler_sprint_speed_2801,
    PEBBLE_SPRINT_ORIGINAL_SPEED_FN
);

crate::pebble_trampoline!(
    pebble_tramp_sprint_walk_2801,
    pebble_handler_sprint_walk_2801,
    PEBBLE_SPRINT_ORIGINAL_WALK
);

crate::pebble_trampoline!(
    pebble_tramp_sprint_fly_2801,
    pebble_handler_sprint_fly_2801,
    PEBBLE_SPRINT_ORIGINAL_FLY
);

// -- test seams ----------------------------------------------------------- //

/// Number of counters `pebble_test_sprint_counters` writes.
pub const SPRINT_COUNTER_COUNT: usize = 12;

/// Reset the sprint state, the switches and the counters before a case.
#[no_mangle]
pub extern "C" fn pebble_test_sprint_reset() {
    FORWARD_HELD.store(0, Ordering::SeqCst);
    PRESS_STARTED_MS.store(NO_PRESS, Ordering::SeqCst);
    SPRINTING.store(0, Ordering::SeqCst);
    PEBBLE_SPRINT_DBG_CLIENT.store(0, Ordering::SeqCst);
    PEBBLE_SPRINT_MODE.store(MODE_ADD, Ordering::SeqCst);
    PEBBLE_SPRINT_ENABLED.store(1, Ordering::SeqCst);
    PEBBLE_SPRINT_MOVE_FACTOR.store(SPRINT_FACTOR.to_bits(), Ordering::SeqCst);
    PEBBLE_SPRINT_FLY.store(1, Ordering::SeqCst);
    PEBBLE_SPRINT_DBG_FACTOR.store(1.0f32.to_bits(), Ordering::SeqCst);
    PEBBLE_SPRINT_DBG_WALK_LAST.store(0, Ordering::SeqCst);
    PEBBLE_SPRINT_DBG_FLY_LAST.store(0, Ordering::SeqCst);
    for counter in [&PEBBLE_SPRINT_DBG_CALLS, &PEBBLE_SPRINT_DBG_PRESSES,
                    &PEBBLE_SPRINT_DBG_STARTS, &PEBBLE_SPRINT_DBG_SPRINT_TICKS,
                    &PEBBLE_SPRINT_DBG_FORWARD, &PEBBLE_SPRINT_DBG_ACTIVE_TICKS,
                    &PEBBLE_SPRINT_DBG_WALK_CALLS, &PEBBLE_SPRINT_DBG_WALK_TAKEN,
                    &PEBBLE_SPRINT_DBG_WALK_PASSED, &PEBBLE_SPRINT_DBG_FLY_CALLS,
                    &PEBBLE_SPRINT_DBG_FLY_TAKEN, &PEBBLE_SPRINT_DBG_FLY_PASSED] {
        counter.store(0, Ordering::SeqCst);
    }
}

/// One observation, as the handler makes it; returns 1 when sprinting now.
#[no_mangle]
pub extern "C" fn pebble_test_sprint_observe(forward: u32, now_ms: u64) -> u32 {
    observe_forward(forward != 0, now_ms) as u32
}

/// The sprint factor of `mode` (0 = add, 1 = times) in `realm` (f32 bits).
#[no_mangle]
pub extern "C" fn pebble_test_sprint_factor(mode: u64, realm: u32) -> u32 {
    sprint_factor(mode, realm).to_bits()
}

/// What `hub_speed` multiplies by in `realm` (f32 bits).
#[no_mangle]
pub extern "C" fn pebble_test_sprint_hub_factor(realm: u32) -> u32 {
    hub_factor(realm).to_bits()
}

/// The scaling the speed handler applies: `out[0]`/`out[1]` receive the two
/// floats.
///
/// # Safety
/// `out` must be null or point to two writable `u32`s.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_sprint_scale(speed: u32, second: u32,
                                                  sprinting: u32, factor: u32,
                                                  out: *mut u32) {
    if out.is_null() {
        return;
    }
    let (speed, second) = scale(f32::from_bits(speed), f32::from_bits(second),
                                sprinting != 0, f32::from_bits(factor));
    core::ptr::write_unaligned(out, speed.to_bits());
    core::ptr::write_unaligned(out.add(1), second.to_bits());
}

/// Set the movement factor switch (f32 bits) from a check.
#[no_mangle]
pub extern "C" fn pebble_test_sprint_set_move_factor(bits: u32) {
    PEBBLE_SPRINT_MOVE_FACTOR.store(bits, Ordering::SeqCst);
}

/// Set the fly switch from a check.
#[no_mangle]
pub extern "C" fn pebble_test_sprint_set_fly(value: u32) {
    PEBBLE_SPRINT_FLY.store(value as u64, Ordering::SeqCst);
}

/// Set the enabled switch from a check.
#[no_mangle]
pub extern "C" fn pebble_test_sprint_set_enabled(value: u32) {
    PEBBLE_SPRINT_ENABLED.store(value as u64, Ordering::SeqCst);
}

/// The movement decision of a handler (`kind` 0 = walk, 1 = fly) with the
/// current switches, updating the same counters as the handlers.
#[no_mangle]
pub extern "C" fn pebble_test_sprint_move(kind: u32, value: u32, sprinting: u32) -> u32 {
    let base = f32::from_bits(value);
    let active = sprinting != 0;
    let enabled = PEBBLE_SPRINT_ENABLED.load(Ordering::SeqCst) != 0;
    let factor = move_factor();
    if kind == 0 {
        let (out, taken) = walk_speed(base, active, enabled, factor);
        let _ = PEBBLE_SPRINT_DBG_WALK_CALLS.fetch_add(1, Ordering::SeqCst);
        if taken {
            let _ = PEBBLE_SPRINT_DBG_WALK_TAKEN.fetch_add(1, Ordering::SeqCst);
        } else {
            let _ = PEBBLE_SPRINT_DBG_WALK_PASSED.fetch_add(1, Ordering::SeqCst);
        }
        PEBBLE_SPRINT_DBG_WALK_LAST.store(out.to_bits(), Ordering::SeqCst);
        out.to_bits()
    } else {
        let fly = PEBBLE_SPRINT_FLY.load(Ordering::SeqCst) != 0;
        let (out, taken) = fly_dt(base, active, enabled, fly, factor);
        let _ = PEBBLE_SPRINT_DBG_FLY_CALLS.fetch_add(1, Ordering::SeqCst);
        if taken {
            let _ = PEBBLE_SPRINT_DBG_FLY_TAKEN.fetch_add(1, Ordering::SeqCst);
        } else {
            let _ = PEBBLE_SPRINT_DBG_FLY_PASSED.fetch_add(1, Ordering::SeqCst);
        }
        PEBBLE_SPRINT_DBG_FLY_LAST.store(out.to_bits(), Ordering::SeqCst);
        out.to_bits()
    }
}

/// The counters, in the order `calls, presses, starts, sprint_ticks, forward,
/// active_ticks, walk_calls, walk_taken, walk_passed, fly_calls, fly_taken,
/// fly_passed`.
///
/// # Safety
/// `out` must be null or point to [`SPRINT_COUNTER_COUNT`] writable `u64`s.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_sprint_counters(out: *mut u64) {
    if out.is_null() {
        return;
    }
    let values = [PEBBLE_SPRINT_DBG_CALLS.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_PRESSES.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_STARTS.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_SPRINT_TICKS.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_FORWARD.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_ACTIVE_TICKS.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_WALK_CALLS.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_WALK_TAKEN.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_WALK_PASSED.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_FLY_CALLS.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_FLY_TAKEN.load(Ordering::SeqCst),
                  PEBBLE_SPRINT_DBG_FLY_PASSED.load(Ordering::SeqCst)];
    core::ptr::copy_nonoverlapping(values.as_ptr(), out, values.len());
}

/// Read the game's forward state for `client` as the handler does, with
/// `offset` as the pinned offset.
///
/// # Safety
/// `client` must be null or point to `offset + 4` readable bytes.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_sprint_forward(client: *const u8, offset: u64) -> u32 {
    PEBBLE_SPRINT_FORWARD_OFFSET.store(offset, Ordering::SeqCst);
    forward_held(client) as u32
}

/// Read the realm discriminant of `client` as the handler does, with
/// `offset` as the pinned offset.
///
/// # Safety
/// `client` must be null or point to `offset + 4` readable bytes.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_sprint_realm(client: *const u8, offset: u64) -> u32 {
    PEBBLE_SPRINT_REALM_OFFSET.store(offset, Ordering::SeqCst);
    realm_of(client)
}

pub fn registry() -> Vec<Hook> {
    vec![
        Hook {
            id: SPEED_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: SPEED_HOOK_VA,
            original: SPEED_ORIGINAL,
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_SPRINT_SPEED",
            exclude_patches: &[],
        },
        Hook {
            id: WALK_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: WALK_HOOK_VA,
            original: WALK_ORIGINAL,
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_SPRINT_WALK",
            exclude_patches: &[],
        },
        Hook {
            id: FLY_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: FLY_HOOK_VA,
            original: FLY_ORIGINAL,
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_SPRINT_FLY",
            exclude_patches: &[],
        },
    ]
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::game::{rva, IMAGE_BASE};

    static TEST_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

    fn observe(forward: bool, now_ms: u64) -> bool {
        pebble_test_sprint_observe(forward as u32, now_ms) != 0
    }

    fn f32_of(bits: u32) -> f32 {
        f32::from_bits(bits)
    }

    #[test]
    fn write_xmm_writes_the_low_float_and_zeroes_the_rest() {
        use crate::context::Xmm;
        let mut ctx = Context {
            rcx: 0, rdx: 0, r8: 0, r9: 0, r10: 0, r11: 0, rax: 0, _reserved: 0,
            xmm: [Xmm([0xAA; 16]); 6],
        };
        unsafe {
            write_xmm(&mut ctx, WALK_XMM, 4.4f32 * 1.5);
            write_xmm(&mut ctx, FLY_XMM, FLY_DT);
        }
        let mut bytes = [0u8; 4];
        bytes.copy_from_slice(&ctx.xmm[WALK_XMM].0[..4]);
        assert_eq!(f32::from_le_bytes(bytes), 4.4f32 * 1.5);
        assert_eq!(&ctx.xmm[WALK_XMM].0[4..], &[0u8; 12]);
        bytes.copy_from_slice(&ctx.xmm[FLY_XMM].0[..4]);
        assert_eq!(f32::from_le_bytes(bytes), FLY_DT);
        assert_eq!(&ctx.xmm[FLY_XMM].0[4..], &[0u8; 12]);
        // Out of range is ignored.
        unsafe { write_xmm(&mut ctx, 6, 1.0); }
        assert_eq!(ctx.xmm[0].0[0], (4.4f32 * 1.5).to_le_bytes()[0]);
    }

    fn counters() -> [u64; SPRINT_COUNTER_COUNT] {
        let mut out = [0u64; SPRINT_COUNTER_COUNT];
        unsafe { pebble_test_sprint_counters(out.as_mut_ptr()) };
        out
    }

    #[test]
    fn documented_addresses() {
        assert_eq!(rva(SPEED_HOOK_VA), 0x342808);
        assert_eq!(rva(SPEED_FN_VA), 0x31C0C0);
        assert_eq!(SPEED_HOOK_VA + SPEED_ORIGINAL.len(), SPEED_RESUME_VA);
        assert_eq!(SPEED_ORIGINAL.len(), 5);
        // The displaced instruction is the call of the speed function.
        assert_eq!(SPEED_ORIGINAL[0], 0xE8);
        let rel = i32::from_le_bytes([SPEED_ORIGINAL[1], SPEED_ORIGINAL[2],
                                      SPEED_ORIGINAL[3], SPEED_ORIGINAL[4]]);
        assert_eq!((SPEED_RESUME_VA as i64 + rel as i64) as usize, SPEED_FN_VA);
        // The store the tick performs with the result.
        assert_eq!(SPEED_STAT_OFFSET, 0x19F90);
        assert_eq!(IMAGE_BASE + 0x31C0C0, SPEED_FN_VA);
        assert_eq!(DOUBLE_TAP_MS, 300);
        // hub_speed's rule, repeated: the Hall realm and its factor.
        assert_eq!((HALL_REALM, HALL_FACTOR), (1, 2.0));
        assert_eq!((MODE_ADD, MODE_TIMES), (0, 1));
        // The forward input lives at client+0x3370, as an f32.
        assert_eq!(FORWARD_OFFSET, 0x3370);
    }

    #[test]
    fn the_movement_sites_and_constants_are_pinned() {
        assert_eq!(WALK_HOOK_VA, 0x140078301);
        assert_eq!(FLY_HOOK_VA, 0x1403489CC);
        assert_eq!(WALK_HOOK_VA + WALK_ORIGINAL.len(), WALK_RESUME_VA);
        assert_eq!(FLY_HOOK_VA + FLY_ORIGINAL.len(), FLY_RESUME_VA);
        assert_eq!(WALK_ORIGINAL.len(), 8);
        assert_eq!(FLY_ORIGINAL.len(), 8);
        // Both are RIP-relative movss loads (F3 0F 10 /r, mod=00, rm=101).
        for (original, site, constant, xmm) in [
            (WALK_ORIGINAL, WALK_HOOK_VA, WALK_CONST_VA, WALK_XMM),
            (FLY_ORIGINAL, FLY_HOOK_VA, FLY_CONST_VA, FLY_XMM),
        ] {
            assert_eq!(&original[..3], &[0xF3, 0x0F, 0x10]);
            assert_eq!(original[3] & 0xC7, 0x05, "rip-relative");
            let register = ((original[3] >> 3) & 7) as usize;
            assert_eq!(register, xmm);
            let disp = i32::from_le_bytes(original[4..8].try_into().unwrap());
            let target = (site as i64 + 8 + disp as i64) as usize;
            assert_eq!(target, constant);
        }
        assert_eq!(WALK_XMM, 0);
        assert_eq!(FLY_XMM, 1);
        assert_eq!(WALK_SPEED.to_bits(), 0x408C_CCCD);
        assert_eq!(FLY_DT.to_bits(), 0x3C88_8889);
        assert_eq!(rva(WALK_CONST_VA), 0x26C29A8);
        assert_eq!(rva(FLY_CONST_VA), 0x26D55D0);
    }

    #[test]
    fn documented_2801_addresses() {
        assert_eq!(rva(SPEED_HOOK_VA_2801), 0x3E6286);
        assert_eq!(rva(SPEED_FN_VA_2801), 0x3C0040);
        assert_eq!(SPEED_HOOK_VA_2801 + SPEED_ORIGINAL_2801.len(), SPEED_RESUME_VA_2801);
        assert_eq!(SPEED_ORIGINAL_2801.len(), 5);
        assert_eq!(SPEED_ORIGINAL_2801[0], 0xE8);
        let rel = i32::from_le_bytes([SPEED_ORIGINAL_2801[1], SPEED_ORIGINAL_2801[2],
                                      SPEED_ORIGINAL_2801[3], SPEED_ORIGINAL_2801[4]]);
        assert_eq!((SPEED_RESUME_VA_2801 as i64 + rel as i64) as usize, SPEED_FN_VA_2801);
        assert_eq!(SPEED_STAT_OFFSET_2801, 0x1BCF4);
        assert_eq!(IMAGE_BASE + 0x3C0040, SPEED_FN_VA_2801);
        assert_eq!(FORWARD_OFFSET_2801, 0x10250);
        assert_eq!(REALM_OFFSET_2801, 0x40D0);
    }

    #[test]
    fn the_2801_movement_sites_and_constants_are_pinned() {
        assert_eq!(WALK_HOOK_VA_2801, 0x1400897A5);
        assert_eq!(FLY_HOOK_VA_2801, 0x1403E852D);
        assert_eq!(WALK_HOOK_VA_2801 + WALK_ORIGINAL_2801.len(), WALK_RESUME_VA_2801);
        assert_eq!(FLY_HOOK_VA_2801 + FLY_ORIGINAL_2801.len(), FLY_RESUME_VA_2801);
        assert_eq!(WALK_ORIGINAL_2801.len(), 8);
        assert_eq!(FLY_ORIGINAL_2801.len(), 8);
        // Both are RIP-relative movss loads (F3 0F 10 /r, mod=00, rm=101).
        for (original, site, constant, xmm) in [
            (WALK_ORIGINAL_2801, WALK_HOOK_VA_2801, WALK_CONST_VA_2801, WALK_XMM),
            (FLY_ORIGINAL_2801, FLY_HOOK_VA_2801, FLY_CONST_VA_2801, FLY_XMM),
        ] {
            assert_eq!(&original[..3], &[0xF3, 0x0F, 0x10]);
            assert_eq!(original[3] & 0xC7, 0x05, "rip-relative");
            let register = ((original[3] >> 3) & 7) as usize;
            assert_eq!(register, xmm);
            let disp = i32::from_le_bytes(original[4..8].try_into().unwrap());
            let target = (site as i64 + 8 + disp as i64) as usize;
            assert_eq!(target, constant);
        }
        assert_eq!(rva(WALK_CONST_VA_2801), 0x2E6BD28);
        assert_eq!(rva(FLY_CONST_VA_2801), 0x2E82050);
    }

    #[test]
    fn the_default_switches_are_add_enabled_and_nothing_pinned() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert_eq!(PEBBLE_SPRINT_MODE.load(Ordering::SeqCst), MODE_ADD);
        assert_eq!(PEBBLE_SPRINT_ENABLED.load(Ordering::SeqCst), 1);
        assert_eq!(PEBBLE_SPRINT_MOVE_FACTOR.load(Ordering::SeqCst), 1.5f32.to_bits());
        assert_eq!(PEBBLE_SPRINT_FLY.load(Ordering::SeqCst), 1);
        assert_eq!(PEBBLE_SPRINT_FORWARD_OFFSET.load(Ordering::SeqCst), 0);
        assert_eq!(PEBBLE_SPRINT_REALM_OFFSET.load(Ordering::SeqCst), 0);
        assert_eq!(move_factor(), 1.5);
    }

    #[test]
    fn two_presses_within_the_window_sprint_and_holding_keeps_it() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert!(!observe(false, 1_000));          // idle
        assert!(!observe(true, 1_000));           // first press
        assert!(!observe(true, 1_040));           // still held
        assert!(!observe(false, 1_090));          // released
        assert!(observe(true, 1_250));            // second press, 250 ms later
        assert!(observe(true, 1_300));            // held: the sprint stays
        assert!(observe(true, 9_999));            // ... as long as forward is
        let counters = counters();
        assert_eq!(counters[1], 2, "two presses");
        assert_eq!(counters[2], 1, "one sprint started");
        assert_eq!(counters[4], 1, "forward held");
    }

    #[test]
    fn a_single_press_never_sprints() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert!(!observe(true, 0));
        for tick in (50..4_000).step_by(50) {
            assert!(!observe(true, tick), "held at {tick} ms");
        }
    }

    #[test]
    fn the_window_runs_between_press_starts_and_is_exclusive() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert!(!observe(true, 10_000));          // first press
        assert!(!observe(false, 10_100));
        assert!(observe(true, 10_299));           // 299 ms after it: double tap
        assert!(!observe(false, 10_400));
        assert!(!observe(true, 10_699));          // 300 ms after the last press: no
        assert!(!observe(false, 10_750));
        assert!(observe(true, 10_998));           // 299 ms after 10_699: yes
    }

    #[test]
    fn release_ends_the_sprint() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert!(!observe(true, 0));               // first press
        assert!(!observe(false, 50));             // a short tap
        assert!(observe(true, 200));              // second press: sprint
        assert!(!observe(false, 700));            // released: over
        assert!(!observe(true, 900));             // 700 ms after the last press: no
        assert!(!observe(false, 950));
        assert!(observe(true, 1_150));            // 250 ms after 900: sprint again
        assert!(observe(true, 60_000));           // held: still sprinting
        assert!(!observe(false, 60_100));         // released
        assert!(!observe(true, 60_200));          // 100 ms later, but a lifetime
        assert!(!observe(true, 60_300));          //   after the press: no
    }

    #[test]
    fn a_long_hold_is_not_a_double_tap() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert!(!observe(true, 0));
        for tick in (100..10_000).step_by(100) {
            assert!(!observe(true, tick));
        }
        assert!(!observe(false, 10_100));
        // 10 ms after the release, 10 seconds after the press started.
        assert!(!observe(true, 10_110));
    }

    #[test]
    fn the_users_examples_are_the_rule() {
        // "100 = 150, 200 = 250": the game computes a speed of 100; the tick
        // stores `speed x hub x factor`, and the sprint must add half of 100.
        let mut out = [0u32; 2];
        for (realm, expected) in [(0u32, 150.0f32), (2, 150.0), (HALL_REALM, 250.0)] {
            let hub = f32_of(pebble_test_sprint_hub_factor(realm));
            let factor = f32_of(pebble_test_sprint_factor(MODE_ADD, realm));
            unsafe {
                pebble_test_sprint_scale(100.0f32.to_bits(), 7.0f32.to_bits(), 1,
                                         factor.to_bits(), out.as_mut_ptr());
            }
            assert_eq!(f32_of(out[0]) * hub, expected, "realm {realm}");
            // The second float is left alone.
            assert_eq!(f32_of(out[1]), 7.0);
        }
        // "+50 % of the stored speed" instead: 200 -> 300 in the Hall.
        let times = f32_of(pebble_test_sprint_factor(MODE_TIMES, HALL_REALM));
        assert_eq!(times, 1.5);
        assert_eq!(100.0 * times * 2.0, 300.0);
        assert_eq!(100.0 * times, 150.0);
    }

    #[test]
    fn sprint_factor_adds_half_the_own_speed_under_the_hub_store() {
        let hall = f32_of(pebble_test_sprint_factor(MODE_ADD, HALL_REALM));
        assert_eq!(hall, 1.25);                       // x2 stored -> +0.5
        for realm in [0u32, 2, 3, u32::MAX] {         // u32::MAX: nothing pinned
            assert_eq!(f32_of(pebble_test_sprint_factor(MODE_ADD, realm)), 1.5, "realm {realm}");
        }
        // Any other mode value is the plain multiplier.
        for mode in [MODE_TIMES, 2, u64::MAX] {
            assert_eq!(f32_of(pebble_test_sprint_factor(mode, HALL_REALM)), 1.5, "mode {mode}");
        }
        assert_eq!(hub_factor(HALL_REALM), 2.0);
        assert_eq!(hub_factor(0), 1.0);
    }

    #[test]
    fn scale_changes_the_speed_only_on_a_sprint_tick() {
        let mut out = [0u32; 2];
        unsafe {
            // Not sprinting: the factor is not even looked at.
            pebble_test_sprint_scale(4.317f32.to_bits(), 2.5f32.to_bits(), 0, 9.0f32.to_bits(),
                                     out.as_mut_ptr());
            assert_eq!(f32_of(out[0]), 4.317);
            assert_eq!(f32_of(out[1]), 2.5);
            pebble_test_sprint_scale(4.317f32.to_bits(), 2.5f32.to_bits(), 1, 1.25f32.to_bits(),
                                     out.as_mut_ptr());
            assert_eq!(f32_of(out[0]), 4.317 * 1.25);
            assert_eq!(f32_of(out[1]), 2.5, "the second float is passed through");
            // A null output is ignored.
            pebble_test_sprint_scale(1.0f32.to_bits(), 0, 1, 0, core::ptr::null_mut());
        }
        assert_eq!(scale(0.0, 0.0, false, 1.5), (0.0, 0.0));
    }

    #[test]
    fn walk_scales_the_4_4_target_speed_by_the_move_factor() {
        let (value, taken) = walk_speed(WALK_SPEED, true, true, SPRINT_FACTOR);
        assert!(taken);
        assert_eq!(value.to_bits(), (4.4f32 * 1.5f32).to_bits());
        assert!((value - 6.6).abs() < 1e-6);
        // Not active or disabled: the game's 4.4, unchanged.
        assert_eq!(walk_speed(WALK_SPEED, false, true, 1.5), (WALK_SPEED, false));
        assert_eq!(walk_speed(WALK_SPEED, true, false, 1.5), (WALK_SPEED, false));
        // A custom factor, including 1.0 (still the taken path, same value)
        // and 0.0.
        assert_eq!(walk_speed(WALK_SPEED, true, true, 2.0), (8.8, true));
        assert_eq!(walk_speed(WALK_SPEED, true, true, 1.0), (WALK_SPEED, true));
        assert_eq!(walk_speed(WALK_SPEED, true, true, 0.0), (0.0, true));
    }

    #[test]
    fn fly_scales_dt_only_when_both_switches_are_on() {
        let (value, taken) = fly_dt(FLY_DT, true, true, true, SPRINT_FACTOR);
        assert!(taken);
        assert_eq!(value.to_bits(), (0.016666668f32 * 1.5f32).to_bits());
        assert!((value - 0.025).abs() < 1e-6);
        assert_eq!(fly_dt(FLY_DT, false, true, true, 1.5), (FLY_DT, false));
        assert_eq!(fly_dt(FLY_DT, true, false, true, 1.5), (FLY_DT, false));
        assert_eq!(fly_dt(FLY_DT, true, true, false, 1.5), (FLY_DT, false));
        assert_eq!(fly_dt(FLY_DT, true, true, true, 2.0).0, FLY_DT * 2.0);
    }

    #[test]
    fn move_factor_defaults_to_1_5_and_rejects_nonsense() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        assert_eq!(move_factor(), 1.5);
        assert_eq!(sanitize_move_factor(2.0), 2.0);
        assert_eq!(sanitize_move_factor(1.0), 1.0);
        assert_eq!(sanitize_move_factor(0.0), 0.0);
        assert_eq!(sanitize_move_factor(f32::NAN), 1.5);
        assert_eq!(sanitize_move_factor(f32::INFINITY), 1.5);
        assert_eq!(sanitize_move_factor(-1.0), 1.5);
        pebble_test_sprint_set_move_factor(2.0f32.to_bits());
        assert_eq!(move_factor(), 2.0);
        pebble_test_sprint_set_move_factor(f32::NAN.to_bits());
        assert_eq!(move_factor(), 1.5);
        pebble_test_sprint_reset();
    }

    #[test]
    fn the_move_seam_follows_the_switches_and_counts() {
        let _guard = TEST_LOCK.lock().unwrap();
        // Default (reset): walk 4.4 -> 6.6 taken, fly dt -> dt*1.5 taken.
        pebble_test_sprint_reset();
        assert_eq!(f32_of(pebble_test_sprint_move(0, 4.4f32.to_bits(), 1)), 4.4f32 * 1.5f32);
        assert_eq!(f32_of(pebble_test_sprint_move(1, FLY_DT.to_bits(), 1)),
                   FLY_DT * 1.5);
        let c = counters();
        assert_eq!((c[6], c[7], c[8]), (1, 1, 0));
        assert_eq!((c[9], c[10], c[11]), (1, 1, 0));
        // Not sprinting: both passed through.
        pebble_test_sprint_reset();
        assert_eq!(f32_of(pebble_test_sprint_move(0, 4.4f32.to_bits(), 0)), 4.4);
        assert_eq!(f32_of(pebble_test_sprint_move(1, FLY_DT.to_bits(), 0)), FLY_DT);
        let c = counters();
        assert_eq!((c[6], c[7], c[8]), (1, 0, 1));
        assert_eq!((c[9], c[10], c[11]), (1, 0, 1));
        // Fly switch off: fly passes, walk still takes.
        pebble_test_sprint_reset();
        pebble_test_sprint_set_fly(0);
        assert_eq!(f32_of(pebble_test_sprint_move(1, FLY_DT.to_bits(), 1)), FLY_DT);
        assert_eq!(f32_of(pebble_test_sprint_move(0, 4.4f32.to_bits(), 1)), 4.4f32 * 1.5f32);
        let c = counters();
        assert_eq!((c[6], c[7], c[8]), (1, 1, 0));
        assert_eq!((c[9], c[10], c[11]), (1, 0, 1));
        // Enabled off: both pass through.
        pebble_test_sprint_reset();
        pebble_test_sprint_set_enabled(0);
        assert_eq!(f32_of(pebble_test_sprint_move(0, 4.4f32.to_bits(), 1)), 4.4);
        assert_eq!(f32_of(pebble_test_sprint_move(1, FLY_DT.to_bits(), 1)), FLY_DT);
        let c = counters();
        assert_eq!((c[7], c[8], c[10], c[11]), (0, 1, 0, 1));
        pebble_test_sprint_reset();
    }

    #[test]
    fn forward_is_a_positive_f32_at_the_pinned_offset() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_sprint_reset();
        let mut client = [0u8; 32];
        client[12..16].copy_from_slice(&1u32.to_le_bytes());   // the Hall
        let pointer = client.as_ptr();
        unsafe {
            assert_eq!(pebble_test_sprint_forward(pointer, 0), 0, "no offset: not held");
            assert_eq!(pebble_test_sprint_forward(pointer, 8), 0, "0.0: not forward");
        }
        client[8..12].copy_from_slice(&(-1.0f32).to_le_bytes());
        unsafe {
            assert_eq!(pebble_test_sprint_forward(pointer, 8), 0, "negative: not forward");
        }
        client[8..12].copy_from_slice(&1.0f32.to_le_bytes());
        unsafe {
            assert_eq!(pebble_test_sprint_forward(pointer, 8), 1, "1.0: forward held");
            assert_eq!(pebble_test_sprint_forward(core::ptr::null(), 8), 0, "no client");
        }
        client[8..12].copy_from_slice(&f32::NAN.to_le_bytes());
        unsafe {
            assert_eq!(pebble_test_sprint_forward(pointer, 8), 0, "NaN: not forward");
        }
        client[8..12].copy_from_slice(&0.001f32.to_le_bytes());
        unsafe {
            assert_eq!(pebble_test_sprint_forward(pointer, 8), 1, "any positive value");
        }
        unsafe {
            assert_eq!(pebble_test_sprint_realm(pointer, 0), u32::MAX, "no offset: never the Hall");
            assert_eq!(pebble_test_sprint_realm(pointer, 12), HALL_REALM);
            assert_eq!(pebble_test_sprint_realm(pointer, 16), 0);
            assert_eq!(pebble_test_sprint_realm(core::ptr::null(), 12), u32::MAX, "no client");
            // Left as found: not pinned.
            PEBBLE_SPRINT_FORWARD_OFFSET.store(0, Ordering::SeqCst);
            PEBBLE_SPRINT_REALM_OFFSET.store(0, Ordering::SeqCst);
        }
    }

    #[test]
    fn registry_describes_the_three_hooks() {
        let hooks = registry();
        assert_eq!(hooks.len(), 3);
        assert_eq!(hooks[0].id, SPEED_HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, SPEED_HOOK_VA);
        assert_eq!(hooks[0].original, SPEED_ORIGINAL);
        assert_eq!(hooks[0].entry, Entry::Call);
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_SPRINT_SPEED");
        assert!(hooks[0].exclude_patches.is_empty());
        assert_eq!(hooks[1].id, WALK_HOOK_ID);
        assert_eq!(hooks[1].hook_va, WALK_HOOK_VA);
        assert_eq!(hooks[1].original, WALK_ORIGINAL);
        assert_eq!(hooks[1].entry, Entry::Call);
        assert_eq!(hooks[1].trampoline_export, "PEBBLE_TRAMP_SPRINT_WALK");
        assert_eq!(hooks[2].id, FLY_HOOK_ID);
        assert_eq!(hooks[2].hook_va, FLY_HOOK_VA);
        assert_eq!(hooks[2].original, FLY_ORIGINAL);
        assert_eq!(hooks[2].entry, Entry::Call);
        assert_eq!(hooks[2].trampoline_export, "PEBBLE_TRAMP_SPRINT_FLY");
    }
}
