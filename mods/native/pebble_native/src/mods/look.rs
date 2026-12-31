//! look: a client-side debug command that aims the local camera.
//!
//! `.look <yaw_deg> [pitch_deg]` writes the player's yaw/pitch directly, and
//! `.look at <x> <y> <z>` computes them from the player position toward a
//! world target (eye height +1.6).  Both reply `Looking <yaw>, <pitch>.`
//! (radians, the unit the client stores).
//!
//! ## Where it hooks
//!
//! The slash-prefix local-command table (`docs/builds/2103/commands-anchors.md`,
//! "Local-command table (row API)") is the natural place for a local dot
//! command, but on 2103 all seven rows are taken (godmode/god/heal/back/kill/
//! summon/s) and the 0x130-byte `.rdata` cave is exactly full: 7 rows (0x70) +
//! the helper data block (0x70) + a helper code piece (0x50).  Extending the
//! table to row 7 would need the scan's row-count immediate patched *and* the
//! helper data moved - both owned by `slash-prefix`, not by this mod - so
//! `.look` hooks the scan's **miss exit** instead: the 5-byte `jmp` to the miss
//! router at the end of the local scan.  A line no row claimed arrives there
//! with `rsi` = text, `rdi` = length and the client stored in the scan's client
//! slot, which is exactly the row-handler contract minus the row itself.
//!
//! The displaced instruction is a `jmp rel32`, which the launcher's
//! continuation sled relocates: a non-`.look` line is replayed to the miss
//! router unchanged.  A `.look` line writes the camera fields, prints the
//! reply and skips to the chat epilogue (main chat chain) or the send
//! cleanup (plain-chat send site).

use core::sync::atomic::{AtomicU64, Ordering};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "look";
pub const HOOK_ID: &str = "look.command";

// --------------------------------------------------------------------------- //
// Build 2103 constants
// --------------------------------------------------------------------------- //

/// The local scan's miss `jmp` (`e9 60 00 00 00` -> 0x143246D00) in the 2103
/// `.pdata` cave.  Computed from `slash_prefix_1207._LOCAL_SCAN_2103`
/// (0x143246C40 + 0x5B).
pub const HOOK_VA_2103: usize = 0x1432_46C9B;
/// The displaced `jmp rel32` to the miss router.
pub const ORIGINAL_2103: &[u8] = &[0xE9, 0x60, 0x00, 0x00, 0x00];
/// Address after the displaced jmp.
pub const RESUME_VA_2103: usize = 0x1432_46CA0;
/// Default skip target: the 2103 chat-submit epilogue.
pub const EPILOGUE_VA_2103: usize = 0x1400_78DE8;
/// Cleanup of a handled line at the plain-chat send site.
pub const SEND_CLEANUP_VA_2103: usize = 0x1400_4FF78;
/// `client+0x19D60`/`+0x19D64`: yaw / pitch (f32 radians).
pub const YAW_OFFSET_2103: usize = 0x19D60;
pub const PITCH_OFFSET_2103: usize = 0x19D64;
/// `client+0x19D3C`: player position (three f32).
pub const POSITION_OFFSET_2103: usize = 0x19D3C;
/// Camera eye height above the player position.
pub const EYE_HEIGHT: f32 = 1.6;
/// The local scan's client slot (the stub stores `rsi`'s text owner here).
pub const SLOT_CLIENT_2103: usize = 0x14343A1AA;
/// The scan site byte: 0 = main chat chain, 1 = plain-chat send.
pub const SLOT_SITE_2103: usize = 0x14343A1B2;
/// 2103 local chat printer `(client, text_ptr, len)`.
pub const PRINTER_VA_2103: usize = 0x1403_2BDB0;

/// Continuation sled slot (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_LOOK_2103: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (manifest `skip_export`): the handler selects the exit.
#[no_mangle]
pub static PEBBLE_SKIP_LOOK_2103: AtomicU64 = AtomicU64::new(0);

// --------------------------------------------------------------------------- //
// Build 2301 constants
// --------------------------------------------------------------------------- //

/// The 2301 local scan stub (slash-prefix `pdata_padding` + 0x70).
pub const LOCAL_SCAN_VA_2301: usize = 0x1432_2C400;
/// Offset of the scan's miss `jmp` inside the scan (identical code to 2103).
pub const SCAN_MISS_OFFSET: usize = 0x5B;
/// The local scan's miss `jmp` in the 2301 `.pdata` cave, computed from
/// `slash_prefix_1207._LOCAL_SCAN_2301` (0x14322C400 + 0x5B; the scan code is
/// identical to 2103, only its placement moved).
pub const HOOK_VA_2301: usize = LOCAL_SCAN_VA_2301 + SCAN_MISS_OFFSET;
/// The displaced `jmp rel32` to the 2301 miss router (0x14322C474):
/// `e9 14 00 00 00`.
pub const ORIGINAL_2301: &[u8] = &[0xE9, 0x14, 0x00, 0x00, 0x00];
/// Address after the displaced jmp.
pub const RESUME_VA_2301: usize = HOOK_VA_2301 + 5;
/// Default skip target: the 2301 chat-submit epilogue.
pub const EPILOGUE_VA_2301: usize = 0x1400_79368;
/// Cleanup of a handled line at the plain-chat send site (the 2301 twin of
/// 0x14004FF78: identical block modulo its call rel32s).
pub const SEND_CLEANUP_VA_2301: usize = 0x1400_50318;
/// `client+0x19F18`/`+0x19F1C`: yaw / pitch (f32 radians).
pub const YAW_OFFSET_2301: usize = 0x19F18;
pub const PITCH_OFFSET_2301: usize = 0x19F1C;
/// `client+0x19EF4`: player position (three f32).
pub const POSITION_OFFSET_2301: usize = 0x19EF4;
/// The 2301 `.tls` padding base the scan's data slots live in
/// (`docs/builds/2301/caves.md`, `tls_padding`).
pub const TLS_PADDING_VA_2301: usize = 0x1434_21010;
/// `_H2301["SLOT_CLIENT"]` = tls + 0x1AA (the scan's client slot).
pub const SLOT_CLIENT_2301: usize = TLS_PADDING_VA_2301 + 0x1AA;
/// `_H2301["SLOT_SITE"]` = tls + 0x1B2 (0 = main chat chain, 1 = plain-chat send).
pub const SLOT_SITE_2301: usize = TLS_PADDING_VA_2301 + 0x1B2;
/// 2301 local chat printer `(client, text_ptr, len)`.
pub const PRINTER_VA_2301: usize = 0x1403_2B0A0;

/// Continuation sled slot (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_LOOK_2301: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (manifest `skip_export`): the handler selects the exit.
#[no_mangle]
pub static PEBBLE_SKIP_LOOK_2301: AtomicU64 = AtomicU64::new(0);

/// Address check exports (read by `look.address@2301`): the cave-derived
/// constants this handler uses, so the check can compare them with
/// `slash_prefix_1207._H2301`.
#[no_mangle]
pub static PEBBLE_LOOK_HOOK_2301: AtomicU64 = AtomicU64::new(HOOK_VA_2301 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_SLOT_CLIENT_2301: AtomicU64 =
    AtomicU64::new(SLOT_CLIENT_2301 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_SLOT_SITE_2301: AtomicU64 =
    AtomicU64::new(SLOT_SITE_2301 as u64);

// --------------------------------------------------------------------------- //
// Build 2801 constants
// --------------------------------------------------------------------------- //
//
// Same cave layout as 2301 inside the 2801 cave map (`caves.py`):
// pdata_padding 0x143acd960, local scan at +0x70, miss router at +0xE4;
// tls_padding 0x143d0d010, local slots at +0x1aa (client) / +0x1b2 (site).
// The chat-submit function is 0x14008a310 and its epilogue 0x14008a808
// (2301: 0x140079368 + 0x114a0, same `movaps xmm6-15` block with the frame
// grown by 0xb0).  The printer is 0x1403c5f60 (exact 2301 twin of
// 0x14032b0a0).  The send cleanup is the 2801 twin of the block at 2301
// 0x140050317 (`lea rcx, [rsp+0x260]; mov r9d, 0x10; mov edx, ebp; call
// ...`), i.e. 0x140060380 in the artscreen function 0x140056be0..0x1400655c8;
// the 2301 constant 0x140050318 points one byte into that `lea` - see
// docs/builds/2801/native-hooks-native-a.md.

/// The 2801 `pdata_padding` cave base (`caves.py`).
pub const PDATA_PADDING_VA_2801: usize = 0x143A_CD960;
/// The 2801 local scan stub (`pdata_padding` + 0x70).
pub const LOCAL_SCAN_VA_2801: usize = PDATA_PADDING_VA_2801 + 0x70;
/// The local scan's miss `jmp` in the 2801 `.pdata` cave
/// (`LOCAL_SCAN_VA_2801 + 0x5B` = 0x143acda2b).
pub const HOOK_VA_2801: usize = LOCAL_SCAN_VA_2801 + SCAN_MISS_OFFSET;
/// The displaced `jmp rel32` to the 2801 miss router (`pdata_padding` +
/// 0xE4 = 0x143acda44): `e9 14 00 00 00`.
pub const ORIGINAL_2801: &[u8] = &[0xE9, 0x14, 0x00, 0x00, 0x00];
/// Address after the displaced jmp.
pub const RESUME_VA_2801: usize = HOOK_VA_2801 + 5;
/// Default skip target: the 2801 chat-submit epilogue (2301 0x140079368 +
/// 0x114a0).
pub const EPILOGUE_VA_2801: usize = 0x1400_8A808;
/// Cleanup of a handled line at the plain-chat send site: the 2801 twin of
/// the 2301 block at 0x140050317.
pub const SEND_CLEANUP_VA_2801: usize = 0x1400_60380;
/// `client+0x1BC74`/`+0x1BC78`: yaw / pitch (f32 radians).
pub const YAW_OFFSET_2801: usize = 0x1BC74;
pub const PITCH_OFFSET_2801: usize = 0x1BC78;
/// `client+0x1BC50`: player position (three f32).
pub const POSITION_OFFSET_2801: usize = 0x1BC50;
/// The 2801 `.tls` padding base the scan's data slots live in
/// (`docs/builds/2801/caves.md`, `tls_padding`).
pub const TLS_PADDING_VA_2801: usize = 0x143D_0D010;
/// The scan's client slot (`tls + 0x1AA`).
pub const SLOT_CLIENT_2801: usize = TLS_PADDING_VA_2801 + 0x1AA;
/// 0 = main chat chain, 1 = plain-chat send (`tls + 0x1B2`).
pub const SLOT_SITE_2801: usize = TLS_PADDING_VA_2801 + 0x1B2;
/// 2801 local chat printer `(client, text_ptr, len)`.
pub const PRINTER_VA_2801: usize = 0x1403_C5F60;

/// Continuation sled slot (manifest `original_export`).
#[no_mangle]
pub static PEBBLE_ORIGINAL_LOOK_2801: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (manifest `skip_export`): the handler selects the exit.
#[no_mangle]
pub static PEBBLE_SKIP_LOOK_2801: AtomicU64 = AtomicU64::new(0);

/// Address check exports (read by `look.address@2801`): the cave-derived
/// constants this handler uses and its skip/print targets.
#[no_mangle]
pub static PEBBLE_LOOK_HOOK_2801: AtomicU64 = AtomicU64::new(HOOK_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_SLOT_CLIENT_2801: AtomicU64 =
    AtomicU64::new(SLOT_CLIENT_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_SLOT_SITE_2801: AtomicU64 =
    AtomicU64::new(SLOT_SITE_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_EPILOGUE_2801: AtomicU64 = AtomicU64::new(EPILOGUE_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_SEND_CLEANUP_2801: AtomicU64 =
    AtomicU64::new(SEND_CLEANUP_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_PRINTER_2801: AtomicU64 = AtomicU64::new(PRINTER_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_YAW_2801: AtomicU64 = AtomicU64::new(YAW_OFFSET_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_PITCH_2801: AtomicU64 = AtomicU64::new(PITCH_OFFSET_2801 as u64);
#[no_mangle]
pub static PEBBLE_LOOK_POSITION_2801: AtomicU64 =
    AtomicU64::new(POSITION_OFFSET_2801 as u64);

/// The client fields one build's `.look` reads and writes.
#[derive(Clone, Copy)]
pub struct LookLayout {
    pub yaw: usize,
    pub pitch: usize,
    pub position: usize,
}

pub const LOOK_LAYOUT_2103: LookLayout = LookLayout {
    yaw: YAW_OFFSET_2103,
    pitch: PITCH_OFFSET_2103,
    position: POSITION_OFFSET_2103,
};

pub const LOOK_LAYOUT_2301: LookLayout = LookLayout {
    yaw: YAW_OFFSET_2301,
    pitch: PITCH_OFFSET_2301,
    position: POSITION_OFFSET_2301,
};

pub const LOOK_LAYOUT_2801: LookLayout = LookLayout {
    yaw: YAW_OFFSET_2801,
    pitch: PITCH_OFFSET_2801,
    position: POSITION_OFFSET_2801,
};

// --------------------------------------------------------------------------- //
// The decision (pure, unit-testable without the game)
// --------------------------------------------------------------------------- //

/// Longest reply this command produces.
pub const REPLY_CAP: usize = 64;

/// A reply text in a fixed buffer (the handler runs on the game thread and
/// must not allocate).
#[derive(Clone, Copy, PartialEq, Debug)]
pub struct Reply {
    pub bytes: [u8; REPLY_CAP],
    pub len: usize,
}

impl Reply {
    pub fn empty() -> Self {
        Reply { bytes: [0; REPLY_CAP], len: 0 }
    }

    pub fn as_bytes(&self) -> &[u8] {
        &self.bytes[..self.len]
    }

    fn set(&mut self, text: &str) {
        let raw = text.as_bytes();
        let len = raw.len().min(REPLY_CAP);
        self.bytes[..len].copy_from_slice(&raw[..len]);
        self.len = len;
    }
}

impl core::fmt::Write for Reply {
    fn write_str(&mut self, text: &str) -> core::fmt::Result {
        let raw = text.as_bytes();
        if self.len + raw.len() > REPLY_CAP {
            return Err(core::fmt::Error);
        }
        self.bytes[self.len..self.len + raw.len()].copy_from_slice(raw);
        self.len += raw.len();
        Ok(())
    }
}

/// What the handler must do for one line.
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Action {
    /// Not a `.look` command: replay the miss jmp.
    Continue,
    /// A `.look` command: the camera fields were written when `written` is
    /// true, and the reply was printed; skip to the chat exit.
    Handled { reply: Reply, written: bool },
}

/// The `.look` prefix, case-insensitive, followed by end/space/tab.
/// Returns the argument text.
fn look_args(line: &[u8]) -> Option<&str> {
    if line.len() < 5 || (line[0] != b'.' && line[0] != b'/') {
        return None;
    }
    if !line[1..5].eq_ignore_ascii_case(b"look") {
        return None;
    }
    if line.len() == 5 {
        return Some("");
    }
    if line[5] != b' ' && line[5] != b'\t' {
        return None;
    }
    core::str::from_utf8(&line[6..]).ok()
}

/// Write the camera angles (f32 radians) at the documented offsets.
///
/// # Safety
/// `client` must be null or point to at least `PITCH_OFFSET_2103 + 4` bytes.
unsafe fn write_look(client: *mut u8, yaw: f32, pitch: f32) {
    write_look_with(client, yaw, pitch, &LOOK_LAYOUT_2103)
}

/// [`write_look`] with one build's field offsets.
///
/// # Safety
/// `client` must be null or point to at least `layout.pitch + 4` bytes.
unsafe fn write_look_with(client: *mut u8, yaw: f32, pitch: f32,
                          layout: &LookLayout) {
    core::ptr::write_unaligned(client.add(layout.yaw).cast::<f32>(), yaw);
    core::ptr::write_unaligned(client.add(layout.pitch).cast::<f32>(), pitch);
}

/// Aim from the player position (eye height +1.6) at a world point.
///
/// The client convention (measured: `docs/server/PROXY.md`, and the local
/// server's view ray `GameServer.World.cs`): forward =
/// `(-sin yaw, sin pitch, -cos yaw)` scaled by `cos pitch`, so
/// `yaw = atan2(-dx, -dz)` and positive pitch looks up.
///
/// # Safety
/// `client` must point to the position fields.
unsafe fn angles_toward(client: *const u8, target: [f32; 3]) -> (f32, f32) {
    angles_toward_with(client, target, &LOOK_LAYOUT_2103)
}

/// [`angles_toward`] with one build's position offset.
///
/// # Safety
/// `client` must point to the position fields.
unsafe fn angles_toward_with(client: *const u8, target: [f32; 3],
                            layout: &LookLayout) -> (f32, f32) {
    let base = client.add(layout.position).cast::<f32>();
    let px = core::ptr::read_unaligned(base);
    let py = core::ptr::read_unaligned(base.add(1));
    let pz = core::ptr::read_unaligned(base.add(2));
    let dx = target[0] - px;
    let dy = target[1] - (py + EYE_HEIGHT);
    let dz = target[2] - pz;
    let horizontal = (dx * dx + dz * dz).sqrt();
    ((-dx).atan2(-dz), dy.atan2(horizontal))
}

fn usage(reply: &mut Reply) {
    use core::fmt::Write;
    reply.set("");
    let _ = write!(reply, "Usage: .look <yaw> [pitch] | .look at <x> <y> <z>");
}

fn parsed(tokens: &[&str], index: usize) -> Option<f32> {
    tokens.get(index).and_then(|token| token.parse::<f32>().ok())
}

/// The one decision both the handler and the differential seam run.
///
/// # Safety
/// `client` must be null or point to the running client struct.
pub unsafe fn decide(client: *mut u8, line: &[u8]) -> Action {
    decide_with(client, line, &LOOK_LAYOUT_2103)
}

/// [`decide`] with one build's field offsets.
///
/// # Safety
/// `client` must be null or point to the running client struct.
pub unsafe fn decide_with(client: *mut u8, line: &[u8],
                          layout: &LookLayout) -> Action {
    let Some(args) = look_args(line) else {
        return Action::Continue;
    };
    let mut reply = Reply::empty();
    if client.is_null() {
        return Action::Continue;
    }
    let mut collected = [""; 5];
    let mut count = 0;
    for token in args.split_ascii_whitespace() {
        if count == collected.len() {
            usage(&mut reply);
            return Action::Handled { reply, written: false };
        }
        collected[count] = token;
        count += 1;
    }
    finish_with(client, &collected[..count], reply, layout)
}

/// Parse the collected tokens and act.
///
/// # Safety
/// As for [`decide`].
unsafe fn finish(client: *mut u8, tokens: &[&str], reply: Reply) -> Action {
    finish_with(client, tokens, reply, &LOOK_LAYOUT_2103)
}

/// [`finish`] with one build's field offsets.
///
/// # Safety
/// As for [`decide_with`].
unsafe fn finish_with(client: *mut u8, tokens: &[&str], mut reply: Reply,
                      layout: &LookLayout) -> Action {
    use core::fmt::Write;
    let (yaw, pitch) = match tokens.first().map(|token| token.to_ascii_lowercase()) {
        Some(first) if first == "at" => {
            let (Some(x), Some(y), Some(z)) =
                (parsed(tokens, 1), parsed(tokens, 2), parsed(tokens, 3))
            else {
                usage(&mut reply);
                return Action::Handled { reply, written: false };
            };
            if tokens.len() != 4 {
                usage(&mut reply);
                return Action::Handled { reply, written: false };
            }
            angles_toward_with(client, [x, y, z], layout)
        }
        Some(first) => {
            let Ok(yaw_deg) = first.parse::<f32>() else {
                usage(&mut reply);
                return Action::Handled { reply, written: false };
            };
            let pitch_deg = match tokens.get(1) {
                Some(token) => match token.parse::<f32>() {
                    Ok(value) => value,
                    Err(_) => {
                        usage(&mut reply);
                        return Action::Handled { reply, written: false };
                    }
                },
                None => 0.0,
            };
            if tokens.len() > 2 {
                usage(&mut reply);
                return Action::Handled { reply, written: false };
            }
            (yaw_deg.to_radians(), pitch_deg.to_radians())
        }
        None => {
            usage(&mut reply);
            return Action::Handled { reply, written: false };
        }
    };
    write_look_with(client, yaw, pitch, layout);
    reply.set("");
    let _ = write!(reply, "Looking {:.3}, {:.3}.", yaw, pitch);
    Action::Handled { reply, written: true }
}

// --------------------------------------------------------------------------- //
// Handler
// --------------------------------------------------------------------------- //

type PrintFn = unsafe extern "C" fn(client: *mut u8, text: *const u8, len: usize);

unsafe fn print(client: *mut u8, text: &[u8]) {
    let printer = game::va(PRINTER_VA_2103);
    if printer.is_null() {
        return;
    }
    let call: PrintFn = core::mem::transmute(printer);
    call(client, text.as_ptr(), text.len());
}

/// Mid-function handler at [`HOOK_VA_2103`] (the local scan's miss exit).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_look_2103(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    let slot = game::va(SLOT_CLIENT_2103) as *const u64;
    if slot.is_null() {
        return ACTION_CONTINUE;
    }
    let client = core::ptr::read_unaligned(slot) as *mut u8;
    if client.is_null() {
        return ACTION_CONTINUE;
    }
    let line: &[u8] = if state.rsi == 0 || state.rdi == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    match decide(client, line) {
        Action::Continue => ACTION_CONTINUE,
        Action::Handled { reply, written } => {
            if written {
                print(client, reply.as_bytes());
            } else {
                print(client, reply.as_bytes());
            }
            let site = game::va(SLOT_SITE_2103) as *const u8;
            let target = if !site.is_null() && core::ptr::read_unaligned(site) != 0 {
                SEND_CLEANUP_VA_2103
            } else {
                EPILOGUE_VA_2103
            };
            let live = game::va(target) as u64;
            if live != 0 {
                PEBBLE_SKIP_LOOK_2103.store(live, Ordering::Relaxed);
            }
            ACTION_SKIP
        }
    }
}

unsafe fn print_2301(client: *mut u8, text: &[u8]) {
    let printer = game::va(PRINTER_VA_2301);
    if printer.is_null() {
        return;
    }
    let call: PrintFn = core::mem::transmute(printer);
    call(client, text.as_ptr(), text.len());
}

/// Mid-function handler at [`HOOK_VA_2301`] (the local scan's miss exit).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_look_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    let slot = game::va(SLOT_CLIENT_2301) as *const u64;
    if slot.is_null() {
        return ACTION_CONTINUE;
    }
    let client = core::ptr::read_unaligned(slot) as *mut u8;
    if client.is_null() {
        return ACTION_CONTINUE;
    }
    let line: &[u8] = if state.rsi == 0 || state.rdi == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    match decide_with(client, line, &LOOK_LAYOUT_2301) {
        Action::Continue => ACTION_CONTINUE,
        Action::Handled { reply, .. } => {
            print_2301(client, reply.as_bytes());
            let site = game::va(SLOT_SITE_2301) as *const u8;
            let target = if !site.is_null() && core::ptr::read_unaligned(site) != 0 {
                SEND_CLEANUP_VA_2301
            } else {
                EPILOGUE_VA_2301
            };
            let live = game::va(target) as u64;
            if live != 0 {
                PEBBLE_SKIP_LOOK_2301.store(live, Ordering::Relaxed);
            }
            ACTION_SKIP
        }
    }
}

unsafe fn print_2801(client: *mut u8, text: &[u8]) {
    let printer = game::va(PRINTER_VA_2801);
    if printer.is_null() {
        return;
    }
    let call: PrintFn = core::mem::transmute(printer);
    call(client, text.as_ptr(), text.len());
}

/// Mid-function handler at [`HOOK_VA_2801`] (the local scan's miss exit).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_look_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    let slot = game::va(SLOT_CLIENT_2801) as *const u64;
    if slot.is_null() {
        return ACTION_CONTINUE;
    }
    let client = core::ptr::read_unaligned(slot) as *mut u8;
    if client.is_null() {
        return ACTION_CONTINUE;
    }
    let line: &[u8] = if state.rsi == 0 || state.rdi == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(state.rsi as *const u8, state.rdi as usize)
    };
    match decide_with(client, line, &LOOK_LAYOUT_2801) {
        Action::Continue => ACTION_CONTINUE,
        Action::Handled { reply, .. } => {
            print_2801(client, reply.as_bytes());
            let site = game::va(SLOT_SITE_2801) as *const u8;
            let target = if !site.is_null() && core::ptr::read_unaligned(site) != 0 {
                SEND_CLEANUP_VA_2801
            } else {
                EPILOGUE_VA_2801
            };
            let live = game::va(target) as u64;
            if live != 0 {
                PEBBLE_SKIP_LOOK_2801.store(live, Ordering::Relaxed);
            }
            ACTION_SKIP
        }
    }
}

// --------------------------------------------------------------------------- //
// Differential seam
// --------------------------------------------------------------------------- //

/// Result of one seam run (read by `_re/native_checks/look.py`).
#[repr(C)]
#[derive(Clone, Copy)]
pub struct LookOutcome {
    /// 0 = continue (line replayed), 1 = handled (skip exit).
    pub action: u32,
    /// 1 when the camera fields were written.
    pub written: u32,
    pub yaw: f32,
    pub pitch: f32,
    pub reply_len: u32,
    pub reply: [u8; REPLY_CAP],
}

impl Default for LookOutcome {
    fn default() -> Self {
        LookOutcome {
            action: 0,
            written: 0,
            yaw: f32::NAN,
            pitch: f32::NAN,
            reply_len: 0,
            reply: [0; REPLY_CAP],
        }
    }
}

/// Differential seam: run [`decide`] against a caller-provided client buffer
/// and report the written fields and reply.  No printer, no trampoline.
///
/// # Safety
/// `client` must be null or point to at least `PITCH_OFFSET_2103 + 4` bytes;
/// `text` must point to `len` readable bytes; `out` to a writable outcome.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_look(
    client: *mut u8,
    text: *const u8,
    len: usize,
    out: *mut LookOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = LookOutcome::default();
    let line: &[u8] = if text.is_null() || len == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(text, len)
    };
    let action = decide(client, line);
    match action {
        Action::Continue => {
            out.action = 0;
        }
        Action::Handled { reply, written } => {
            out.action = 1;
            out.written = u32::from(written);
            out.reply_len = {
            let raw = reply.as_bytes();
            out.reply[..raw.len()].copy_from_slice(raw);
            raw.len() as u32
            };
        }
    }
    if !client.is_null() {
        out.yaw = core::ptr::read_unaligned(client.add(YAW_OFFSET_2103).cast::<f32>());
        out.pitch = core::ptr::read_unaligned(client.add(PITCH_OFFSET_2103).cast::<f32>());
    }
    1
}

/// 2301 seam: the same decision against the 2301 client layout.
///
/// # Safety
/// `client` must be null or point to at least `PITCH_OFFSET_2301 + 4` bytes;
/// `text` must point to `len` readable bytes; `out` to a writable outcome.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_look_2301(
    client: *mut u8,
    text: *const u8,
    len: usize,
    out: *mut LookOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = LookOutcome::default();
    let line: &[u8] = if text.is_null() || len == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(text, len)
    };
    match decide_with(client, line, &LOOK_LAYOUT_2301) {
        Action::Continue => out.action = 0,
        Action::Handled { reply, written } => {
            out.action = 1;
            out.written = u32::from(written);
            let raw = reply.as_bytes();
            out.reply[..raw.len()].copy_from_slice(raw);
            out.reply_len = raw.len() as u32;
        }
    }
    if !client.is_null() {
        out.yaw = core::ptr::read_unaligned(client.add(YAW_OFFSET_2301).cast::<f32>());
        out.pitch = core::ptr::read_unaligned(client.add(PITCH_OFFSET_2301).cast::<f32>());
    }
    1
}

/// 2801 seam: the same decision against the 2801 client layout.
///
/// # Safety
/// `client` must be null or point to at least `PITCH_OFFSET_2801 + 4` bytes;
/// `text` must point to `len` readable bytes; `out` to a writable outcome.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_look_2801(
    client: *mut u8,
    text: *const u8,
    len: usize,
    out: *mut LookOutcome,
) -> u32 {
    if out.is_null() {
        return 0;
    }
    let out = &mut *out;
    *out = LookOutcome::default();
    let line: &[u8] = if text.is_null() || len == 0 {
        &[]
    } else {
        core::slice::from_raw_parts(text, len)
    };
    match decide_with(client, line, &LOOK_LAYOUT_2801) {
        Action::Continue => out.action = 0,
        Action::Handled { reply, written } => {
            out.action = 1;
            out.written = u32::from(written);
            let raw = reply.as_bytes();
            out.reply[..raw.len()].copy_from_slice(raw);
            out.reply_len = raw.len() as u32;
        }
    }
    if !client.is_null() {
        out.yaw = core::ptr::read_unaligned(client.add(YAW_OFFSET_2801).cast::<f32>());
        out.pitch = core::ptr::read_unaligned(client.add(PITCH_OFFSET_2801).cast::<f32>());
    }
    1
}

// --------------------------------------------------------------------------- //
// Registration
// --------------------------------------------------------------------------- //

extern "C" {
    fn pebble_tramp_look_2103();
    fn pebble_tramp_look_2301();
    fn pebble_tramp_look_2801();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_LOOK_2103: unsafe extern "C" fn() = pebble_tramp_look_2103;

crate::pebble_jmp_trampoline!(
    pebble_tramp_look_2103,
    pebble_handler_look_2103,
    PEBBLE_ORIGINAL_LOOK_2103,
    PEBBLE_SKIP_LOOK_2103
);

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_LOOK_2301: unsafe extern "C" fn() = pebble_tramp_look_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_look_2301,
    pebble_handler_look_2301,
    PEBBLE_ORIGINAL_LOOK_2301,
    PEBBLE_SKIP_LOOK_2301
);

/// Export read by the launcher: holds the 2801 trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_LOOK_2801: unsafe extern "C" fn() = pebble_tramp_look_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_look_2801,
    pebble_handler_look_2801,
    PEBBLE_ORIGINAL_LOOK_2801,
    PEBBLE_SKIP_LOOK_2801
);

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA_2103,
        original: ORIGINAL_2103,
        entry: Entry::Jmp { resume: RESUME_VA_2103, skip: EPILOGUE_VA_2103 },
        trampoline_export: "PEBBLE_TRAMP_LOOK_2103",
        exclude_patches: &[],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    const CLIENT_SIZE: usize = PITCH_OFFSET_2103 + 4;

    fn client_at(position: [f32; 3]) -> Vec<u8> {
        let mut client = vec![0u8; CLIENT_SIZE];
        for (index, value) in position.iter().enumerate() {
            client[POSITION_OFFSET_2103 + index * 4..POSITION_OFFSET_2103 + index * 4 + 4]
                .copy_from_slice(&value.to_le_bytes());
        }
        client
    }

    fn yaw_of(client: &[u8]) -> f32 {
        f32::from_le_bytes(client[YAW_OFFSET_2103..YAW_OFFSET_2103 + 4].try_into().unwrap())
    }

    fn pitch_of(client: &[u8]) -> f32 {
        f32::from_le_bytes(
            client[PITCH_OFFSET_2103..PITCH_OFFSET_2103 + 4].try_into().unwrap())
    }

    fn reply_text(action: Action) -> String {
        match action {
            Action::Continue => String::new(),
            Action::Handled { reply, .. } => {
                String::from_utf8(reply.as_bytes().to_vec()).unwrap()
            }
        }
    }

    #[test]
    fn plain_lines_continue() {
        let mut client = client_at([0.0; 3]);
        for line in [&b"hello"[..], b".god", b".lookx 1", b"look 1", b""] {
            assert_eq!(unsafe { decide(client.as_mut_ptr(), line) },
                       Action::Continue, "{:?}", String::from_utf8_lossy(line));
        }
        assert_eq!(yaw_of(&client), 0.0);
        assert_eq!(pitch_of(&client), 0.0);
    }

    #[test]
    fn look_sets_yaw_and_pitch_in_radians() {
        let mut client = client_at([0.0; 3]);
        let action = unsafe { decide(client.as_mut_ptr(), b".look 90") };
        assert!((yaw_of(&client) - core::f32::consts::FRAC_PI_2).abs() < 1e-6);
        assert_eq!(pitch_of(&client), 0.0);
        assert_eq!(reply_text(action), "Looking 1.571, 0.000.");
        let action = unsafe { decide(client.as_mut_ptr(), b"/LOOK 0 -45") };
        assert_eq!(yaw_of(&client), 0.0);
        assert!((pitch_of(&client) + core::f32::consts::FRAC_PI_4).abs() < 1e-6);
        assert_eq!(reply_text(action), "Looking 0.000, -0.785.");
        match action {
            Action::Handled { written, .. } => assert!(written),
            Action::Continue => panic!("not handled"),
        }
    }

    #[test]
    fn look_at_uses_the_player_position_and_eye_height() {
        // Standing at (100, 65, 100), target straight -X at the eye height.
        let mut client = client_at([100.0, 65.0, 100.0]);
        let action = unsafe { decide(client.as_mut_ptr(), b".look at 98 66.6 100") };
        assert!((yaw_of(&client) - core::f32::consts::FRAC_PI_2).abs() < 1e-6,
                "yaw {}", yaw_of(&client));
        assert!(pitch_of(&client).abs() < 1e-6, "pitch {}", pitch_of(&client));
        assert_eq!(reply_text(action), "Looking 1.571, 0.000.");
        // Higher and slightly +X: pitch up, yaw toward -pi/2 (forward -X).
        let action = unsafe { decide(client.as_mut_ptr(), b".look at 100.5 70 100") };
        assert!(pitch_of(&client) > 0.0);
        assert!(yaw_of(&client) < 0.0);
        assert!(reply_text(action).starts_with("Looking "));
    }

    #[test]
    fn yaw_convention_matches_the_measured_forward_vector() {
        // forward = (-sin yaw, -cos yaw): +X target is yaw -pi/2, +Z is pi.
        let mut client = client_at([0.0, 64.0, 0.0]);
        unsafe { decide(client.as_mut_ptr(), b".look at 1 65.6 0") };
        assert!((yaw_of(&client) + core::f32::consts::FRAC_PI_2).abs() < 1e-6,
                "yaw {}", yaw_of(&client));
        unsafe { decide(client.as_mut_ptr(), b".look at 0 65.6 1") };
        assert!((yaw_of(&client).abs() - core::f32::consts::PI).abs() < 1e-6,
                "yaw {}", yaw_of(&client));
    }

    #[test]
    fn invalid_arguments_reply_usage_without_writing() {
        for line in [&b".look"[..], b".look at", b".look at 1 2", b".look x",
                     b".look 1 2 3", b".look at 1 2 3 4"] {
            let mut client = client_at([1.0, 2.0, 3.0]);
            let action = unsafe { decide(client.as_mut_ptr(), line) };
            match action {
                Action::Handled { written, reply } => {
                    assert!(!written);
                    assert!(String::from_utf8_lossy(reply.as_bytes()).starts_with("Usage:"));
                }
                Action::Continue => panic!("{:?} not handled", String::from_utf8_lossy(line)),
            }
            assert_eq!(yaw_of(&client), 0.0);
        }
    }

    #[test]
    fn null_client_continues() {
        assert_eq!(unsafe { decide(core::ptr::null_mut(), b".look 90") },
                   Action::Continue);
    }

    #[test]
    fn seam_reports_the_written_fields() {
        let mut client = client_at([10.0, 20.0, 30.0]);
        let mut out = LookOutcome::default();
        let ok = unsafe { pebble_test_look(client.as_mut_ptr(), b".look 45 10".as_ptr(),
                                           11, &mut out) };
        assert_eq!(ok, 1);
        assert_eq!(out.action, 1);
        assert_eq!(out.written, 1);
        assert!((out.yaw - 45.0f32.to_radians()).abs() < 1e-6);
        assert!((out.pitch - 10.0f32.to_radians()).abs() < 1e-6);
        let reply = String::from_utf8(out.reply[..out.reply_len as usize].to_vec()).unwrap();
        assert_eq!(reply, "Looking 0.785, 0.175.");
    }

    #[test]
    fn documented_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2301), 0x322C45B);
        assert_eq!(HOOK_VA_2301, IMAGE_BASE + 0x322C45B);
        assert_eq!(RESUME_VA_2301, HOOK_VA_2301 + ORIGINAL_2301.len());
        // The displaced jmp really targets the 2301 miss router 0x14322C474.
        let target_2301 = HOOK_VA_2301 + 5
            + i32::from_le_bytes(ORIGINAL_2301[1..5].try_into().unwrap()) as usize;
        assert_eq!(target_2301, 0x14322C474);
        assert_eq!(rva(EPILOGUE_VA_2301), 0x79368);
        assert_eq!(rva(SEND_CLEANUP_VA_2301), 0x50318);
        assert_eq!(rva(PRINTER_VA_2301), 0x32B0A0);
        assert_eq!(rva(SLOT_CLIENT_2301), 0x34211BA);
        assert_eq!(rva(SLOT_SITE_2301), 0x34211C2);
        assert_eq!(rva(HOOK_VA_2103), 0x3246C9B);
        assert_eq!(HOOK_VA_2103, IMAGE_BASE + 0x3246C9B);
        assert_eq!(RESUME_VA_2103, HOOK_VA_2103 + ORIGINAL_2103.len());
        // The displaced jmp really targets the miss router 0x143246D00.
        let target = HOOK_VA_2103 + 5
            + i32::from_le_bytes(ORIGINAL_2103[1..5].try_into().unwrap()) as usize;
        assert_eq!(target, 0x143246D00);
        assert_eq!(rva(EPILOGUE_VA_2103), 0x78DE8);
        assert_eq!(rva(SEND_CLEANUP_VA_2103), 0x4FF78);
        assert_eq!(rva(PRINTER_VA_2103), 0x32BDB0);
        assert_eq!(rva(SLOT_CLIENT_2103), 0x343A1AA);
        assert_eq!(rva(SLOT_SITE_2103), 0x343A1B2);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(PDATA_PADDING_VA_2801, 0x143ACD960);
        assert_eq!(LOCAL_SCAN_VA_2801, 0x143ACD9D0);
        assert_eq!(HOOK_VA_2801, 0x143ACDA2B);
        assert_eq!(HOOK_VA_2801, IMAGE_BASE + 0x3ACDA2B);
        assert_eq!(RESUME_VA_2801, HOOK_VA_2801 + ORIGINAL_2801.len());
        // The displaced jmp really targets the 2801 miss router 0x143acda44.
        let target_2801 = HOOK_VA_2801 + 5
            + i32::from_le_bytes(ORIGINAL_2801[1..5].try_into().unwrap()) as usize;
        assert_eq!(target_2801, PDATA_PADDING_VA_2801 + 0xE4);
        assert_eq!(rva(EPILOGUE_VA_2801), 0x8A808);
        assert_eq!(rva(SEND_CLEANUP_VA_2801), 0x60380);
        assert_eq!(rva(PRINTER_VA_2801), 0x3C5F60);
        assert_eq!(rva(SLOT_CLIENT_2801), 0x3D0D1BA);
        assert_eq!(rva(SLOT_SITE_2801), 0x3D0D1C2);
        assert_eq!(IMAGE_BASE + 0x3D0D1BA, SLOT_CLIENT_2801);
        assert_eq!(LOOK_LAYOUT_2801.yaw, 0x1BC74);
        assert_eq!(LOOK_LAYOUT_2801.pitch, 0x1BC78);
        assert_eq!(LOOK_LAYOUT_2801.position, 0x1BC50);
    }

    #[test]
    fn the_2801_seam_uses_the_2801_layout() {
        let mut client = vec![0u8; PITCH_OFFSET_2801 + 4];
        let position = [1.0f32, 2.0, 3.0];
        for (index, value) in position.iter().enumerate() {
            let at = POSITION_OFFSET_2801 + index * 4;
            client[at..at + 4].copy_from_slice(&value.to_le_bytes());
        }
        let mut out = LookOutcome::default();
        let line = b".look 90";
        let ok = unsafe {
            pebble_test_look_2801(client.as_mut_ptr(), line.as_ptr(), line.len(), &mut out)
        };
        assert_eq!(ok, 1);
        assert_eq!(out.action, 1);
        assert_eq!(out.written, 1);
        assert!((out.yaw - core::f32::consts::FRAC_PI_2).abs() < 1e-6);
        assert_eq!(out.pitch, 0.0);
    }

    #[test]
    fn registry_describes_the_command_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].hook_va, HOOK_VA_2103);
        assert_eq!(hooks[0].original, ORIGINAL_2103);
        assert_eq!(hooks[0].entry,
                   Entry::Jmp { resume: RESUME_VA_2103, skip: EPILOGUE_VA_2103 });
        assert!(hooks[0].exclude_patches.is_empty());
    }
}
