//! profile-save: make the 2103 client upload its own profile with
//! `save_progress`, because the stock 2103 client never does.
//!
//! ## Why
//!
//! The 2103 client has the `save_progress` arm in its `ClientMessage`
//! serializer (dispatch `0x141211DD0`, jump table `0x142E25030`, arm
//! `0x14121560F`, table index 63 = tag 66) and the local checkpoint path
//! serializes the whole progress JSON (`0x14133A210`, called from the tick's
//! save worker `0x14024D8D4`), but a live 45-minute session never put a
//! `save_progress` frame on the wire (see `.opencode-findings/2103/
//! profile-save.md`). The uploader slot `client+0x69F0` is an `Option` that the
//! save path only uses when it is `Some` (`0x14024D9EB`); the stock client
//! leaves it `None` for this flow, so the profile only reaches the local edit
//! journal.
//!
//! ## What this mod does
//!
//! * [`CAPTURE_HOOK_2103`] sits on the instruction right after the progress
//!   serializer call in the checkpoint path (`mov rbx, [rsp+0xbe0]`). The
//!   serializer's `String` is at `[rsp+0xbe0]` = cap (or `-1` for an error),
//!   `[rsp+0xbe8]` = ptr, `[rsp+0xbf0]` = len. The handler copies the JSON (the
//!   client's own bytes) into a static, gzips it with stored deflate blocks,
//!   base64-encodes it and splits it into 7500-character pages - exactly the
//!   page shape the older builds sent (`{"type":"save_progress","index",
//!   "total","data"}`).
//! * [`SEND_HOOK_2103`] is the `ClientMessage` serializer entry itself
//!   (`0x141211DD0`), a function entry whose displaced prologue is three
//!   `push`es - position independent. Every outgoing message of every
//!   transport passes through it. When the message is a `pose_motion`
//!   (tag 96) and a save is pending, the handler serializes one save page
//!   through the client's own dispatch (a nested call with the same writer)
//!   and returns to the caller instead of the pose. Half of the pose frames
//!   are left alone, so poses keep flowing at the rate the server keeps
//!   anyway.
//!
//! The page bytes are the client's serializer output, so what the server
//! stores is exactly the profile an older build would have uploaded (modulo
//! the gzip encoder: stored blocks instead of the client's compressor, which
//! decompresses to the identical JSON).
//!
//! ## Builds
//!
//! The 2103 constants are the base table and the 2103 hooks below are
//! unchanged. Build 2301 and build 2801 carry their own constant sets
//! (`*_2301`, `*_2801`), handlers and trampoline exports, selected by
//! `manifest/profile_save-2301.json` / `profile_save-2801.json`:
//!
//! * `capture`: the instruction right after the progress serializer call in
//!   the save worker (2103 `0x14024D8D9` -> 2301 `0x14024C297` -> 2801
//!   `0x140327C84`); the progress `String` moved from `[rsp+0xbe0]` to
//!   `[rsp+0xa20]` (2301) and `[rsp+0x8e0]` (2801).
//! * `send`: the `ClientMessage` JSON serializer entry (2103 `0x141211DD0` ->
//!   2301 `0x14152AD30` -> 2801 `0x141ED9980`), with the build's call-site
//!   allow-list (`ALLOWED_RETURNS_*`) and message tags (`POSE_MOTION_TAG_*`,
//!   `SAVE_PROGRESS_TAG_*`). The skip target is that build's epilogue `ret`.
//! * `probe.guard`: the `Option` compare before the serializer block: 2301
//!   still reads `[rsp+0x890]`; on 2801 the Option is already in `rdi`
//!   (`cmp rdi, -1`), so the 2801 guard handler reads `JmpContext::rdi`.
//! * the seven function-entry probes: the same Rust functions in each build,
//!   located through their callers (`progress_serializer` callers for the two
//!   workers, the `Pending` serializer callers for the journal writers). The
//!   probe handlers and trampoline exports are build independent (they only
//!   count and continue); the per-build VAs live in the manifest override.

use core::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

use crate::game;
use crate::{Context, Entry, Hook, JmpContext, ACTION_CALL_ORIGINAL, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "profile-save";

pub const CAPTURE_HOOK_ID: &str = "profile_save.capture";
pub const SEND_HOOK_ID: &str = "profile_save.send";

// ------------------------------------------------------------------------- //
// 2103 constants
// ------------------------------------------------------------------------- //

/// `mov rbx, qword [rsp+0xbe0]` right after `call 0x14133A210` (the progress
/// JSON serializer) in the checkpoint path.
pub const CAPTURE_HOOK_2103: usize = 0x14024D8D9;
pub const CAPTURE_ORIGINAL_2103: &[u8] =
    &[0x48, 0x8B, 0x9C, 0x24, 0xE0, 0x0B, 0x00, 0x00];
pub const CAPTURE_RESUME_2103: usize = 0x14024D8E1;

/// Stack offset of the serialized progress `String` (cap, ptr, len).
pub const PROGRESS_STRING_OFFSET_2103: usize = 0xBE0;
pub const PROGRESS_PTR_OFFSET_2103: usize = 0xBE8;
pub const PROGRESS_LEN_OFFSET_2103: usize = 0xBF0;

/// Entry of the `ClientMessage` JSON serializer (`mov rax,[rcx]; sub rax,3;
/// jmp [0x142E25030 + rax*4]`).
pub const SEND_HOOK_2103: usize = 0x141211DD0;
/// `push r15; push r14; push r12` - the displaced prologue (position
/// independent: no RIP-relative operand, no branch).
pub const SEND_ORIGINAL_2103: &[u8] = &[0x41, 0x57, 0x41, 0x56, 0x41, 0x54];
pub const SEND_RESUME_2103: usize = 0x141211DD6;
/// The epilogue's bare `retn` (`0x141216D2E` does `xor eax,eax; add rsp,0x40;
/// pop ...; retn`). `ACTION_SKIP` jumps here after a page was written: the
/// prologue was never replayed, so `rsp` already points at the caller's return
/// address and the `retn` returns exactly like the serializer would.
pub const SEND_SKIP_2103: usize = 0x141216D3E;

/// Return addresses of every `call 0x141211DD0` site in the image
/// (`_re.xrefs_rip`). The handler only reads the message pointer when the
/// return address is one of these.
///
/// | call | return | caller | evidence |
/// |---|---|---|---|
/// | `0x14002FC4E` | `0x14002FC53` | `0x14002FC00` | encoder wrapper; its caller `0x1401A70D0` reads a "creative-test:" realm token (private test connection) |
/// | `0x14003B086` | `0x14003B08B` | `0x14003AEE0` | builds `drop_ground_item` (tag 141, arm `0x141213FD2`) - a real game message encoder |
/// | `0x1411E0F6E` | `0x1411E0F73` | `0x1411E0F20` | generic encode-to-Vec helper, no direct caller (indirect/vtable) |
/// | `0x14120B417` | `0x14120B41C` | `0x14120B3C0` | voice encoder (`src/multiplayer/voice.rs` panic location) |
/// | `0x14120B5B7` | `0x14120B5BC` | `0x14120B560` | voice encoder (`src/multiplayer/voice.rs` panic location) |
/// | `0x14120B7D7` | `0x14120B7DC` | `0x14120B780` | one-shot connection sender; the crash dump shows it serializing the static `PBSTATS` ping (tag 105 at `0x142E5F000`) |
///
/// No site is statically proven to be the `pose_motion` writer: the pose
/// send is not a direct caller of the serializer (the client reaches the
/// socket through indirection), so the allow-list is the complete call-site set
/// and the `pose_motion` tag is the functional filter. The diagnostics tell a
/// live run which site hits it.
pub const ALLOWED_RETURNS_2103: &[usize] = &[
    0x14002FC53,
    0x14003B08B,
    0x1411E0F73,
    0x14120B41C,
    0x14120B5BC,
    0x14120B7DC,
];

/// `ClientMessage::PoseMotion` discriminant (dispatch table index 93 = tag 96).
pub const POSE_MOTION_TAG_2103: u64 = 96;
/// `ClientMessage::SaveProgress` discriminant (table index 63 = tag 66).
pub const SAVE_PROGRESS_TAG_2103: u64 = 66;

// ------------------------------------------------------------------------- //
// 2301 constants
// ------------------------------------------------------------------------- //
// Exe: C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe
// SHA-256 ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9.
//
// The save worker is 0x140249AF0..0x14024DD86 (it calls the progress serializer
// 0x14163A090 at 0x14024C292).  The ClientMessage serializer is 0x14152AD30..
// 0x14152FD02 (its jump table is 0x142E4C6A8, 0xa3 fallback).

/// `mov rbx, qword [rsp+0xa20]` right after `call 0x14163a090` at 0x14024c292.
pub const CAPTURE_HOOK_2301: usize = 0x14024C297;
pub const CAPTURE_ORIGINAL_2301: &[u8] =
    &[0x48, 0x8B, 0x9C, 0x24, 0x20, 0x0A, 0x00, 0x00];
pub const CAPTURE_RESUME_2301: usize = 0x14024C29F;

/// Stack offset of the serialized progress `String` on 2301.
pub const PROGRESS_STRING_OFFSET_2301: usize = 0xA20;
pub const PROGRESS_PTR_OFFSET_2301: usize = 0xA28;
pub const PROGRESS_LEN_OFFSET_2301: usize = 0xA30;

/// Entry of the 2301 `ClientMessage` JSON serializer.
pub const SEND_HOOK_2301: usize = 0x14152AD30;
/// `push r15; push r14; push r12` - the displaced prologue.
pub const SEND_ORIGINAL_2301: &[u8] = &[0x41, 0x57, 0x41, 0x56, 0x41, 0x54];
pub const SEND_RESUME_2301: usize = 0x14152AD36;
/// The epilogue's bare `ret` (0x14152FC65 does `xor eax,eax; add rsp,0x40;
/// pops; ...` and the `ret` is at 0x14152FC75).
pub const SEND_SKIP_2301: usize = 0x14152FC75;

/// Return addresses of every direct `call 0x14152AD30` site in the 2301 image
/// (`_re.xrefs_rip`): callers 0x14002FE70, 0x14003AF80, 0x1414FEB20,
/// 0x141524C30, 0x141524DD0, 0x141524FF0.
pub const ALLOWED_RETURNS_2301: &[usize] = &[
    0x14002FEC3,
    0x14003B12B,
    0x1414FEB73,
    0x141524C8C,
    0x141524E2C,
    0x14152504C,
];

/// `ClientMessage::PoseMotion` discriminant (dispatch table index 93 = tag 96;
/// table entry 93 -> arm 0x14152E37F next to the `pose_motion` literal at
/// 0x14152E3A2).
pub const POSE_MOTION_TAG_2301: u64 = 96;
/// `ClientMessage::SaveProgress` discriminant (table index 63 = tag 66; table
/// entry 63 -> arm 0x14152E504 next to the `save_progress` literal at
/// 0x14152E523).
pub const SAVE_PROGRESS_TAG_2301: u64 = 66;

/// `cmp qword [rsp+0x890], -1` in the save worker (0x14024BF64); the Option
/// is still a stack slot on 2301.
pub const GUARD_HOOK_2301: usize = 0x14024BF64;
pub const GUARD_ORIGINAL_2301: &[u8] =
    &[0x48, 0x83, 0xBC, 0x24, 0x90, 0x08, 0x00, 0x00, 0xFF];
pub const GUARD_RESUME_2301: usize = 0x14024BF6D;
pub const GUARD_OPTION_OFFSET_2301: usize = 0x890;
pub const GUARD_OPTION_IN_RDI_2301: bool = false;

/// Function-entry probe sites on 2301.
pub const PROBE_CHECKPOINT_WORKER_2301: usize = 0x140249AF0;
pub const PROBE_CONNECTION_WORKER_2301: usize = 0x14150AB60;
pub const PROBE_CHECKPOINT_2301: usize = 0x140248130;
pub const PROBE_JOURNAL_2301: usize = 0x141643010;
pub const PROBE_SAVE_WORKER_2301: usize = 0x140253E20;
pub const PROBE_JOURNAL_LIVE_2301: usize = 0x1416453F0;
pub const PROBE_JOURNAL_FILE_A_2301: usize = 0x14164A030;
pub const PROBE_JOURNAL_FILE_B_2301: usize = 0x141646180;

// ------------------------------------------------------------------------- //
// 2801 constants
// ------------------------------------------------------------------------- //
// Exe: C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
// SHA-256 bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2.
//
// The save worker is 0x1403256E0..0x140329975 (it calls the progress serializer
// 0x141FEB990 at 0x140327C7F).  The ClientMessage serializer is 0x141ED9980..
// 0x141EE2AE0 (its jump table is 0x14372FC1C, 0xc4 fallback).

/// `mov r14, qword [rsp+0x8e0]` right after `call 0x141feb990` at 0x140327c7f.
pub const CAPTURE_HOOK_2801: usize = 0x140327C84;
pub const CAPTURE_ORIGINAL_2801: &[u8] =
    &[0x4C, 0x8B, 0xB4, 0x24, 0xE0, 0x08, 0x00, 0x00];
pub const CAPTURE_RESUME_2801: usize = 0x140327C8C;

/// Stack offset of the serialized progress `String` on 2801.
pub const PROGRESS_STRING_OFFSET_2801: usize = 0x8E0;
pub const PROGRESS_PTR_OFFSET_2801: usize = 0x8E8;
pub const PROGRESS_LEN_OFFSET_2801: usize = 0x8F0;

/// Entry of the 2801 `ClientMessage` JSON serializer.
pub const SEND_HOOK_2801: usize = 0x141ED9980;
/// The full push save `push r15; r14; rsi; rdi; rbp; rbx` - the displaced
/// prologue (position independent; resume is the following `sub rsp, 0x48`).
/// The other 2801 function with the same variant-name list, `0x141EE2AE0`, is
/// only reached through `0x140B79ED0` (the 4-arm wrapper 0x141F04120), not the
/// game's message encoders, so it is not hooked.
pub const SEND_ORIGINAL_2801: &[u8] =
    &[0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53];
pub const SEND_RESUME_2801: usize = 0x141ED9988;
/// The epilogue's bare `ret` (`xor eax,eax; add rsp,0x48; pops; ret` at
/// 0x141EE2A98..0x141EE2AA6).
pub const SEND_SKIP_2801: usize = 0x141EE2AA6;

/// Return addresses of every direct `call 0x141ED9980` site in the 2801 image
/// (`_re.xrefs_rip`): callers 0x140039EA0, 0x140046550, 0x141ECF860,
/// 0x141ECFA80, 0x141F9A270.
pub const ALLOWED_RETURNS_2801: &[usize] = &[
    0x140039EF3,
    0x140046700,
    0x141ECF8BC,
    0x141ECFADC,
    0x141F9A388,
];

/// `ClientMessage::PoseMotion` discriminant (dispatch table index 119 = tag
/// 122; table entry 119 -> arm 0x141EDED95 next to the `pose_motion` literal
/// at 0x141EDEDC4).
pub const POSE_MOTION_TAG_2801: u64 = 122;
/// `ClientMessage::SaveProgress` discriminant (table index 81 = tag 84; table
/// entry 81 -> arm 0x141EDA446 next to the `save_progress` literal at
/// 0x141EDA475).
pub const SAVE_PROGRESS_TAG_2801: u64 = 84;

/// `cmp rdi, -1` in the save worker (0x140327BBD): on 2801 the journal result
/// `Option` is already in `rdi` (set to -1 at 0x1403278B0 or to `r13` at
/// 0x1403279A7), so there is no stack offset to read.
///
/// The compare alone is 4 bytes; a hook site is overwritten with a 5-byte
/// `jmp rel32`, so the displaced stream also covers the `je 0x140327C15`
/// (`74 52`) that follows it - the guard only counts and always continues,
/// so the sled replays both instructions exactly as the game wrote them.
pub const GUARD_HOOK_2801: usize = 0x140327BBD;
pub const GUARD_ORIGINAL_2801: &[u8] = &[0x48, 0x83, 0xFF, 0xFF, 0x74, 0x52];
pub const GUARD_RESUME_2801: usize = 0x140327BC3;
pub const GUARD_OPTION_OFFSET_2801: usize = 0;
pub const GUARD_OPTION_IN_RDI_2801: bool = true;

/// Function-entry probe sites on 2801.
pub const PROBE_CHECKPOINT_WORKER_2801: usize = 0x1403256E0;
pub const PROBE_CONNECTION_WORKER_2801: usize = 0x141EB1610;
pub const PROBE_CHECKPOINT_2801: usize = 0x1403228C0;
pub const PROBE_JOURNAL_2801: usize = 0x1420107C0;
pub const PROBE_SAVE_WORKER_2801: usize = 0x140330AF0;
pub const PROBE_JOURNAL_LIVE_2801: usize = 0x142012EC0;
pub const PROBE_JOURNAL_FILE_A_2801: usize = 0x142015B70;
pub const PROBE_JOURNAL_FILE_B_2801: usize = 0x142013BB0;

// ------------------------------------------------------------------------- //
// page format
// ------------------------------------------------------------------------- //

/// Base64 characters per page. The stock pages decode to 7,500 compressed
/// bytes; 7,500 characters per page keeps every frame far below the client's
/// 0x4000 frame cap and lets the server re-chunk on serve.
pub const PAGE_CHARS: usize = 7500;
/// The server accepts `total <= 1000` (both implementations).
pub const MAX_PAGES: usize = 1000;
/// Bound on the captured JSON: 4 MiB stores as <= ~750 pages.
pub const MAX_JSON: usize = 4 * 1024 * 1024;
/// Minimum time between the starts of two uploads.
pub const COOLDOWN_MS: u64 = 60_000;
/// One in `POSE_STRIDE` pose frames carries a save page; the rest still pose.
pub const POSE_STRIDE: u64 = 2;

const BASE64: &[u8; 64] =
    b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

/// CRC-32 (IEEE, reflected 0xEDB88320) nibble table.
const CRC_NIBBLE: [u32; 16] = [
    0x0000_0000, 0x1DB7_1064, 0x3B6E_20C8, 0x26D9_30AC, 0x76DC_4190, 0x6B6B_51F4,
    0x4DB2_6158, 0x5005_713C, 0xEDB8_8320, 0xF00F_9344, 0xD6D6_A3E8, 0xCB61_B38C,
    0x9B64_C2B0, 0x86D3_D2D4, 0xA00A_E278, 0xBDBD_F21C,
];

pub fn crc32(data: &[u8]) -> u32 {
    let mut crc = 0xFFFF_FFFFu32;
    for &byte in data {
        crc ^= byte as u32;
        crc = (crc >> 4) ^ CRC_NIBBLE[(crc & 0xF) as usize];
        crc = (crc >> 4) ^ CRC_NIBBLE[(crc & 0xF) as usize];
    }
    !crc
}

/// A complete gzip member with stored (uncompressed) deflate blocks.
///
/// Stored blocks are valid deflate, so every standard gunzip (the client and
/// both servers use flate2/zlib) decompresses this to exactly `data`.
pub fn gzip_stored(data: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(data.len() + data.len() / 65_535 * 5 + 32);
    // magic, CM=deflate, FLG=0, MTIME=0, XFL=0, OS=unknown.
    out.extend_from_slice(&[0x1F, 0x8B, 0x08, 0x00, 0, 0, 0, 0, 0x00, 0x03]);
    let mut chunks = data.chunks(65_535).peekable();
    if data.is_empty() {
        out.extend_from_slice(&[0x01, 0x00, 0x00, 0xFF, 0xFF]);
    }
    while let Some(chunk) = chunks.next() {
        let last = chunks.peek().is_none();
        out.push(if last { 0x01 } else { 0x00 });
        let len = chunk.len() as u16;
        out.extend_from_slice(&len.to_le_bytes());
        out.extend_from_slice(&(!len).to_le_bytes());
        out.extend_from_slice(chunk);
    }
    out.extend_from_slice(&crc32(data).to_le_bytes());
    out.extend_from_slice(&(data.len() as u32).to_le_bytes());
    out
}

pub fn base64_encode(data: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity((data.len() + 2) / 3 * 4);
    for chunk in data.chunks(3) {
        let b0 = chunk[0] as u32;
        let b1 = *chunk.get(1).unwrap_or(&0) as u32;
        let b2 = *chunk.get(2).unwrap_or(&0) as u32;
        let n = (b0 << 16) | (b1 << 8) | b2;
        out.push(BASE64[(n >> 18) as usize & 63]);
        out.push(BASE64[(n >> 12) as usize & 63]);
        out.push(if chunk.len() > 1 { BASE64[(n >> 6) as usize & 63] } else { b'=' });
        out.push(if chunk.len() > 2 { BASE64[n as usize & 63] } else { b'=' });
    }
    out
}

fn push_decimal(out: &mut Vec<u8>, mut value: usize) {
    if value == 0 {
        out.push(b'0');
        return;
    }
    let mut digits = [0u8; 20];
    let mut n = 0;
    while value > 0 {
        digits[n] = b'0' + (value % 10) as u8;
        value /= 10;
        n += 1;
    }
    while n > 0 {
        n -= 1;
        out.push(digits[n]);
    }
}

/// One length-prefixed `save_progress` frame for `page`.
pub fn frame(index: usize, total: usize, page: &[u8]) -> Vec<u8> {
    let mut json = Vec::with_capacity(page.len() + 96);
    json.extend_from_slice(b"{\"type\":\"save_progress\",\"index\":");
    push_decimal(&mut json, index);
    json.extend_from_slice(b",\"total\":");
    push_decimal(&mut json, total);
    json.extend_from_slice(b",\"data\":\"");
    json.extend_from_slice(page);
    json.extend_from_slice(b"\"}");
    let mut out = Vec::with_capacity(json.len() + 4);
    out.extend_from_slice(&(json.len() as u32).to_be_bytes());
    out.extend_from_slice(&json);
    out
}

/// The base64 pages of one progress JSON, or `None` when it is too large to
/// fit the page budget.
pub fn pages_for_progress(json: &[u8]) -> Option<Vec<Vec<u8>>> {
    if json.is_empty() || json.len() > MAX_JSON {
        return None;
    }
    let encoded = base64_encode(&gzip_stored(json));
    let total = (encoded.len() + PAGE_CHARS - 1) / PAGE_CHARS;
    if total == 0 || total > MAX_PAGES {
        return None;
    }
    let mut pages = Vec::with_capacity(total);
    for index in 0..total {
        let start = index * PAGE_CHARS;
        let end = (start + PAGE_CHARS).min(encoded.len());
        pages.push(encoded[start..end].to_vec());
    }
    Some(pages)
}

/// All `save_progress` frames for one progress JSON (test seam / wire shape).
pub fn frames_for_progress(json: &[u8]) -> Option<Vec<Vec<u8>>> {
    let pages = pages_for_progress(json)?;
    let total = pages.len();
    Some(pages.iter().enumerate()
        .map(|(index, page)| frame(index, total, page))
        .collect())
}

fn fnv1a(data: &[u8]) -> u64 {
    let mut hash = 0xCBF2_9CE4_8422_2325u64;
    for &byte in data {
        hash ^= byte as u64;
        hash = hash.wrapping_mul(0x100_0000_01B3);
    }
    hash
}

// ------------------------------------------------------------------------- //
// shared state (capture runs on the game thread, send on the network thread)
// ------------------------------------------------------------------------- //

struct Save {
    generation: u64,
    pages: Arc<Vec<Vec<u8>>>,
}

struct Upload {
    generation: u64,
    pages: Arc<Vec<Vec<u8>>>,
    next: usize,
}

#[derive(Default)]
struct State {
    pending: Option<Save>,
    upload: Option<Upload>,
}

static STATE: Mutex<State> = Mutex::new(State { pending: None, upload: None });
static GENERATION: AtomicU64 = AtomicU64::new(0);
static SENT_GENERATION: AtomicU64 = AtomicU64::new(0);
static LAST_SENT_MS: AtomicU64 = AtomicU64::new(0);
static LAST_HASH: AtomicU64 = AtomicU64::new(0);
static HAS_LAST_HASH: AtomicBool = AtomicBool::new(false);
static IN_HOOK: AtomicBool = AtomicBool::new(false);
static POSE_COUNTER: AtomicU64 = AtomicU64::new(0);

// ------------------------------------------------------------------------- //
// live diagnostics (read with cdb: `dq pebble_native!PEBBLE_PROFILE_SAVE_DBG_*`)
// ------------------------------------------------------------------------- //

/// Every capture-hook invocation.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_CAPTURE_CALLS: AtomicU64 = AtomicU64::new(0);
/// Captures that produced a pending save.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_CAPTURE_ACCEPTED: AtomicU64 = AtomicU64::new(0);
/// Captures rejected (Err sentinel, too large, unchanged hash or page budget).
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_CAPTURE_REJECTED: AtomicU64 = AtomicU64::new(0);
/// `cap` of the last captured String (`usize::MAX` is the serializer's Err).
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_CAPTURE_LAST_CAP: AtomicU64 = AtomicU64::new(0);
/// `len` of the last captured String.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_CAPTURE_LAST_LEN: AtomicU64 = AtomicU64::new(0);
/// Latest accepted save generation.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_GENERATION: AtomicU64 = AtomicU64::new(0);
/// Every send-hook invocation.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_SEND_CALLS: AtomicU64 = AtomicU64::new(0);
/// Send-hook calls whose return address is in the allow-list.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_SEND_ALLOWED: AtomicU64 = AtomicU64::new(0);
/// Send-hook calls whose message tag is `pose_motion`.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_SEND_TAG_HITS: AtomicU64 = AtomicU64::new(0);
/// `save_progress` pages actually written.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_PAGES_SENT: AtomicU64 = AtomicU64::new(0);
/// `rcx` (message pointer) of the last send-hook call.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_LAST_RCX: AtomicU64 = AtomicU64::new(0);
/// Return address of the last send-hook call.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_LAST_RET: AtomicU64 = AtomicU64::new(0);
/// Tag read from the last allow-listed message.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_LAST_TAG: AtomicU64 = AtomicU64::new(0);
/// Module base of the last send-hook call (add to a hook VA to get the live
/// address; subtract from [`PEBBLE_PROFILE_SAVE_DBG_LAST_RET`] for its RVA).
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_MODULE_BASE: AtomicU64 = AtomicU64::new(0);
/// Send-hook calls whose return address is NOT in the allow-list.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_DBG_SEND_NOT_ALLOWED: AtomicU64 = AtomicU64::new(0);

// ------------------------------------------------------------------------- //
// probes: one opt-in hook per candidate site, counting only
// ------------------------------------------------------------------------- //
//
// Static reasoning about which save path runs live was wrong twice, so these
// prove it from a live run instead.  Each is a function-entry hook on a
// position-independent prologue (`push r15; push r14; push r13; push r12;
// push rsi; push rdi`) returning ACTION_CALL_ORIGINAL: it changes nothing but
// an AtomicU64.  `"group": "profile_save.probe"` in the manifest lets one id
// select them all.

macro_rules! probe {
    ($counter:ident, $handler:ident, $tramp:ident, $tramp_export:ident, $original:ident) => {
        #[no_mangle]
        pub static $counter: AtomicU64 = AtomicU64::new(0);
        #[no_mangle]
        pub static $original: AtomicU64 = AtomicU64::new(0);
        #[no_mangle]
        pub unsafe extern "C" fn $handler(_ctx: *mut Context, _client: *mut u8) -> u32 {
            $counter.fetch_add(1, Ordering::Relaxed);
            ACTION_CALL_ORIGINAL
        }
        extern "C" {
            fn $tramp();
        }
        #[no_mangle]
        pub static $tramp_export: unsafe extern "C" fn() = $tramp;
        crate::pebble_trampoline!($tramp, $handler, $original);
    };
}

/// Prologue shared by every probed function: the complete callee-saved
/// register save (`push r15; r14; r13; r12; rsi; rdi; rbp; rbx`, 12 bytes).
/// It must be the *whole* save: the epilogue (`0x14024BB15` for
/// `0x14024B360`) pops all eight, so a shorter displaced prefix would leave
/// the stack 16 bytes short.
pub const PROBE_PUSHES_2103: &[u8] =
    &[0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x56, 0x57, 0x55, 0x53];

/// `0x141343B70` prologue: `push rsi; push rdi; push rbx; sub rsp, 0x80`
/// (10 bytes, position independent).
pub const JOURNAL_LIVE_PUSHES_2103: &[u8] =
    &[0x56, 0x57, 0x53, 0x48, 0x81, 0xEC, 0x80, 0x00, 0x00, 0x00];

/// Every 2301 and 2801 probed function starts with the same complete
/// register save as 2103 (`push r15; r14; r13; r12; rsi; rdi; rbp; rbx`).
pub const PROBE_PUSHES_2301: &[u8] = PROBE_PUSHES_2103;
pub const PROBE_PUSHES_2801: &[u8] = PROBE_PUSHES_2103;

/// Journal writer prologue on 2301 (`0x1416453F0`) and 2801 (`0x142012EC0`):
/// `push rsi; push rdi; push rbx; sub rsp, 0x80`.
pub const JOURNAL_LIVE_PUSHES_2301: &[u8] = JOURNAL_LIVE_PUSHES_2103;
pub const JOURNAL_LIVE_PUSHES_2801: &[u8] = JOURNAL_LIVE_PUSHES_2103;

// ------------------------------------------------------------------------- //
// per-build handler configuration
// ------------------------------------------------------------------------- //

#[derive(Clone, Copy)]
struct CaptureConfig {
    string: usize,
    ptr: usize,
    len: usize,
}

#[derive(Clone, Copy)]
struct SendConfig {
    hook: usize,
    allowed_returns: &'static [usize],
    pose_motion_tag: u64,
    save_progress_tag: u64,
}

#[derive(Clone, Copy)]
struct GuardConfig {
    option_in_rdi: bool,
    option_offset: usize,
}

const CAPTURE_CONFIG_2103: CaptureConfig = CaptureConfig {
    string: PROGRESS_STRING_OFFSET_2103,
    ptr: PROGRESS_PTR_OFFSET_2103,
    len: PROGRESS_LEN_OFFSET_2103,
};
const CAPTURE_CONFIG_2301: CaptureConfig = CaptureConfig {
    string: PROGRESS_STRING_OFFSET_2301,
    ptr: PROGRESS_PTR_OFFSET_2301,
    len: PROGRESS_LEN_OFFSET_2301,
};
const CAPTURE_CONFIG_2801: CaptureConfig = CaptureConfig {
    string: PROGRESS_STRING_OFFSET_2801,
    ptr: PROGRESS_PTR_OFFSET_2801,
    len: PROGRESS_LEN_OFFSET_2801,
};

const SEND_CONFIG_2103: SendConfig = SendConfig {
    hook: SEND_HOOK_2103,
    allowed_returns: ALLOWED_RETURNS_2103,
    pose_motion_tag: POSE_MOTION_TAG_2103,
    save_progress_tag: SAVE_PROGRESS_TAG_2103,
};
const SEND_CONFIG_2301: SendConfig = SendConfig {
    hook: SEND_HOOK_2301,
    allowed_returns: ALLOWED_RETURNS_2301,
    pose_motion_tag: POSE_MOTION_TAG_2301,
    save_progress_tag: SAVE_PROGRESS_TAG_2301,
};
const SEND_CONFIG_2801: SendConfig = SendConfig {
    hook: SEND_HOOK_2801,
    allowed_returns: ALLOWED_RETURNS_2801,
    pose_motion_tag: POSE_MOTION_TAG_2801,
    save_progress_tag: SAVE_PROGRESS_TAG_2801,
};

const GUARD_CONFIG_2103: GuardConfig = GuardConfig {
    option_in_rdi: false,
    option_offset: GUARD_OPTION_OFFSET_2103,
};
const GUARD_CONFIG_2301: GuardConfig = GuardConfig {
    option_in_rdi: GUARD_OPTION_IN_RDI_2301,
    option_offset: GUARD_OPTION_OFFSET_2301,
};
const GUARD_CONFIG_2801: GuardConfig = GuardConfig {
    option_in_rdi: GUARD_OPTION_IN_RDI_2801,
    option_offset: GUARD_OPTION_OFFSET_2801,
};

probe!(
    PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER,
    pebble_handler_profile_save_probe_checkpoint_worker,
    pebble_tramp_profile_save_probe_checkpoint_worker,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER
);
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_CONNECTION_WORKER,
    pebble_handler_profile_save_probe_connection_worker,
    pebble_tramp_profile_save_probe_connection_worker,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_CONNECTION_WORKER,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_CONNECTION_WORKER
);
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT,
    pebble_handler_profile_save_probe_checkpoint,
    pebble_tramp_profile_save_probe_checkpoint,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_CHECKPOINT,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_CHECKPOINT
);
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_JOURNAL,
    pebble_handler_profile_save_probe_journal,
    pebble_tramp_profile_save_probe_journal,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_JOURNAL
);
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_SAVE_WORKER,
    pebble_handler_profile_save_probe_save_worker,
    pebble_tramp_profile_save_probe_save_worker,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_SAVE_WORKER,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_SAVE_WORKER
);

// The live journal writer: 0x141343B70, called once at 0x14024D37F inside the
// hot worker; its result decides whether the profile serializer is skipped.
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_LIVE,
    pebble_handler_profile_save_probe_journal_live,
    pebble_tramp_profile_save_probe_journal_live,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL_LIVE,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_JOURNAL_LIVE
);

// The two functions that serialize the edit-journal `Pending` record
// (`0x141343C20` callers): one of them writes account-*.edits-*.json.
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_A,
    pebble_handler_profile_save_probe_journal_file_a,
    pebble_tramp_profile_save_probe_journal_file_a,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL_FILE_A,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_JOURNAL_FILE_A
);
probe!(
    PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_B,
    pebble_handler_profile_save_probe_journal_file_b,
    pebble_tramp_profile_save_probe_journal_file_b,
    PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL_FILE_B,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_JOURNAL_FILE_B
);

/// `cmp qword [rsp+0x520], -1` - the branch that decides whether the profile
/// serializer at `0x14024D8D4` runs (`[rsp+0x520]` holds the journal result as
/// an `Option`: `Some` when `0x141343B70` returned anything but -2).
pub const GUARD_HOOK_2103: usize = 0x14024D5A2;
pub const GUARD_ORIGINAL_2103: &[u8] =
    &[0x48, 0x83, 0xBC, 0x24, 0x20, 0x05, 0x00, 0x00, 0xFF];
pub const GUARD_RESUME_2103: usize = 0x14024D5AB;
/// Stack offset of the `Option` the guard tests.
pub const GUARD_OPTION_OFFSET_2103: usize = 0x520;

/// Every arrival at the guard.
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_PROBE_GUARD_EVALS: AtomicU64 = AtomicU64::new(0);
/// Arrivals where `[rsp+0x520]` was `None` (-1).
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_PROBE_GUARD_NONE: AtomicU64 = AtomicU64::new(0);
/// Arrivals that actually fall through to the profile serializer
/// (`[rsp+0x520] == -1` and `r12b == 0`).
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_PROBE_GUARD_SERIALIZE: AtomicU64 = AtomicU64::new(0);

#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2103: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2103: AtomicU64 = AtomicU64::new(0);

/// The journal result `Option` the guard tests: on 2103/2301 a frame slot,
/// on 2801 the register `rdi`. `None` means the state cannot be read.
unsafe fn read_guard_option(state: &JmpContext, config: &GuardConfig) -> Option<u64> {
    if config.option_in_rdi {
        Some(state.rdi)
    } else if state.rsp == 0 {
        None
    } else {
        Some(*((state.rsp as usize + config.option_offset) as *const u64))
    }
}

unsafe fn guard_handler(ctx: *mut JmpContext, config: &GuardConfig) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    PEBBLE_PROFILE_SAVE_PROBE_GUARD_EVALS.fetch_add(1, Ordering::Relaxed);
    let Some(option) = read_guard_option(state, config) else {
        return ACTION_CONTINUE;
    };
    if option == u64::MAX {
        PEBBLE_PROFILE_SAVE_PROBE_GUARD_NONE.fetch_add(1, Ordering::Relaxed);
        if state.r12 & 0xFF == 0 {
            PEBBLE_PROFILE_SAVE_PROBE_GUARD_SERIALIZE.fetch_add(1, Ordering::Relaxed);
        }
    }
    ACTION_CONTINUE
}

#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_probe_guard(
    ctx: *mut JmpContext,
    _rsi: *mut u8,
) -> u32 {
    guard_handler(ctx, &GUARD_CONFIG_2103)
}

#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_probe_guard_2301(
    ctx: *mut JmpContext,
    _rsi: *mut u8,
) -> u32 {
    guard_handler(ctx, &GUARD_CONFIG_2301)
}

#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_probe_guard_2801(
    ctx: *mut JmpContext,
    _rsi: *mut u8,
) -> u32 {
    guard_handler(ctx, &GUARD_CONFIG_2801)
}

extern "C" {
    fn pebble_tramp_profile_save_probe_guard_2103();
    fn pebble_tramp_profile_save_probe_guard_2301();
    fn pebble_tramp_profile_save_probe_guard_2801();
}

/// Export read by the launcher: holds the guard probe trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2103: unsafe extern "C" fn() =
    pebble_tramp_profile_save_probe_guard_2103;
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2301: unsafe extern "C" fn() =
    pebble_tramp_profile_save_probe_guard_2301;
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2801: unsafe extern "C" fn() =
    pebble_tramp_profile_save_probe_guard_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_probe_guard_2103,
    pebble_handler_profile_save_probe_guard,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2103,
    PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2103
);
crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_probe_guard_2301,
    pebble_handler_profile_save_probe_guard_2301,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2301,
    PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2301
);
crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_probe_guard_2801,
    pebble_handler_profile_save_probe_guard_2801,
    PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2801,
    PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2801
);

#[link(name = "kernel32")]
extern "system" {
    fn GetTickCount64() -> u64;
}

fn now_ms() -> u64 {
    unsafe { GetTickCount64() }
}

/// Whether `ret` is one of `allowed`'s serializer call sites.
fn return_allowed_in(module_base: usize, ret: usize, allowed: &[usize]) -> bool {
    if module_base == 0 {
        return false;
    }
    let rva = ret.wrapping_sub(module_base);
    allowed.iter().any(|&va| va - game::IMAGE_BASE == rva)
}

/// Whether `ret` is one of the 2103 allow-listed serializer call sites.
fn return_allowed(module_base: usize, ret: usize) -> bool {
    return_allowed_in(module_base, ret, ALLOWED_RETURNS_2103)
}

/// Cheap pointer sanity for the message and writer pointers.
fn pointer_ok(ptr: u64) -> bool {
    ptr >= 0x10000 && ptr & 7 == 0
}

/// Copy one serialized progress JSON into the pending save.
fn capture(json: &[u8]) {
    PEBBLE_PROFILE_SAVE_DBG_CAPTURE_CALLS.fetch_add(1, Ordering::Relaxed);
    let hash = fnv1a(json);
    if HAS_LAST_HASH.load(Ordering::Relaxed) && LAST_HASH.load(Ordering::Relaxed) == hash {
        PEBBLE_PROFILE_SAVE_DBG_CAPTURE_REJECTED.fetch_add(1, Ordering::Relaxed);
        return;
    }
    let Some(pages) = pages_for_progress(json) else {
        PEBBLE_PROFILE_SAVE_DBG_CAPTURE_REJECTED.fetch_add(1, Ordering::Relaxed);
        return
    };
    let generation = GENERATION.fetch_add(1, Ordering::Relaxed) + 1;
    if let Ok(mut state) = STATE.lock() {
        state.pending = Some(Save { generation, pages: Arc::new(pages) });
    }
    LAST_HASH.store(hash, Ordering::Relaxed);
    HAS_LAST_HASH.store(true, Ordering::Relaxed);
    PEBBLE_PROFILE_SAVE_DBG_CAPTURE_ACCEPTED.fetch_add(1, Ordering::Relaxed);
    PEBBLE_PROFILE_SAVE_DBG_GENERATION.store(generation, Ordering::Relaxed);
}

/// Serialize one `save_progress` page with the client's own dispatch. The
/// message is a stack-built `ClientMessage::SaveProgress`:
/// `{tag u64, String {cap, ptr, len}, index u16, total u16}` - `cap` is 0 so a
/// drop would never free the page buffer.
unsafe fn serialize_page(
    writer: u64,
    page: &[u8],
    index: u16,
    total: u16,
    config: &SendConfig,
) -> bool {
    let mut scratch = [0u8; 0x30];
    let base = scratch.as_mut_ptr();
    (base as *mut u64).write(config.save_progress_tag);
    (base.add(0x08) as *mut usize).write(0);
    (base.add(0x10) as *mut usize).write(page.as_ptr() as usize);
    (base.add(0x18) as *mut usize).write(page.len());
    (base.add(0x20) as *mut u16).write(index);
    (base.add(0x22) as *mut u16).write(total);
    let dispatch: unsafe extern "C" fn(*const u8, u64) -> usize =
        core::mem::transmute(game::va(config.hook));
    dispatch(base, writer) == 0
}

/// Pick the next page to send, if any, and serialize it. Returns true when a
/// page replaced the message.
unsafe fn upload_one_page(writer: u64, config: &SendConfig) -> bool {
    if POSE_COUNTER.fetch_add(1, Ordering::Relaxed) % POSE_STRIDE != 0 {
        return false;
    }
    let mut page = [0u8; PAGE_CHARS];
    let (len, index, total) = {
        let Ok(mut state) = STATE.lock() else { return false };
        if state.upload.is_none() {
            let now = now_ms();
            if now.wrapping_sub(LAST_SENT_MS.load(Ordering::Relaxed)) < COOLDOWN_MS {
                return false;
            }
            let Some(pending) = state.pending.take() else { return false };
            if pending.generation == SENT_GENERATION.load(Ordering::Relaxed) {
                return false;
            }
            state.upload = Some(Upload {
                generation: pending.generation,
                pages: pending.pages,
                next: 0,
            });
        }
        let upload = state.upload.as_mut().expect("upload was just installed");
        let total = upload.pages.len();
        if upload.next >= total {
            SENT_GENERATION.store(upload.generation, Ordering::Relaxed);
            LAST_SENT_MS.store(now_ms(), Ordering::Relaxed);
            state.upload = None;
            return false;
        }
        let index = upload.next;
        let src = &upload.pages[index];
        let len = src.len().min(PAGE_CHARS);
        page[..len].copy_from_slice(&src[..len]);
        upload.next += 1;
        if upload.next == total {
            SENT_GENERATION.store(upload.generation, Ordering::Relaxed);
            LAST_SENT_MS.store(now_ms(), Ordering::Relaxed);
            state.upload = None;
        }
        (len, index as u16, total as u16)
    };
    serialize_page(writer, &page[..len], index, total, config)
}

// ------------------------------------------------------------------------- //
// handlers
// ------------------------------------------------------------------------- //

unsafe fn capture_handler(ctx: *mut JmpContext, config: &CaptureConfig) -> u32 {
    if ctx.is_null() {
        return crate::ACTION_CONTINUE;
    }
    let state = &*ctx;
    let rsp = state.rsp as usize;
    if rsp == 0 {
        return crate::ACTION_CONTINUE;
    }
    let cap = *((rsp + config.string) as *const usize);
    let ptr = *((rsp + config.ptr) as *const usize);
    let len = *((rsp + config.len) as *const usize);
    PEBBLE_PROFILE_SAVE_DBG_CAPTURE_LAST_CAP.store(cap as u64, Ordering::Relaxed);
    PEBBLE_PROFILE_SAVE_DBG_CAPTURE_LAST_LEN.store(len as u64, Ordering::Relaxed);
    // cap == usize::MAX is the serializer's Err sentinel.
    if cap != usize::MAX && ptr != 0 && len > 0 && len <= MAX_JSON {
        capture(core::slice::from_raw_parts(ptr as *const u8, len));
    } else {
        PEBBLE_PROFILE_SAVE_DBG_CAPTURE_REJECTED.fetch_add(1, Ordering::Relaxed);
    }
    crate::ACTION_CONTINUE
}

/// Capture hook: `mov rbx, qword [rsp+0xbe0]` after the progress serializer.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_capture(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    capture_handler(ctx, &CAPTURE_CONFIG_2103)
}

/// 2301 capture hook: `mov rbx, qword [rsp+0xa20]`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_capture_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    capture_handler(ctx, &CAPTURE_CONFIG_2301)
}

/// 2801 capture hook: `mov r14, qword [rsp+0x8e0]`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_capture_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    capture_handler(ctx, &CAPTURE_CONFIG_2801)
}

unsafe fn send_handler(ctx: *mut JmpContext, config: &SendConfig) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &mut *ctx;
    PEBBLE_PROFILE_SAVE_DBG_SEND_CALLS.fetch_add(1, Ordering::Relaxed);
    PEBBLE_PROFILE_SAVE_DBG_LAST_RCX.store(state.rcx, Ordering::Relaxed);
    let base = game::module_base();
    if base == 0 || state.rsp == 0 {
        return ACTION_CONTINUE;
    }
    PEBBLE_PROFILE_SAVE_DBG_MODULE_BASE.store(base as u64, Ordering::Relaxed);
    let ret = *((state.rsp as usize) as *const usize);
    PEBBLE_PROFILE_SAVE_DBG_LAST_RET.store(ret as u64, Ordering::Relaxed);
    if !return_allowed_in(base, ret, config.allowed_returns) {
        PEBBLE_PROFILE_SAVE_DBG_SEND_NOT_ALLOWED.fetch_add(1, Ordering::Relaxed);
        return ACTION_CONTINUE;
    }
    PEBBLE_PROFILE_SAVE_DBG_SEND_ALLOWED.fetch_add(1, Ordering::Relaxed);
    let message = state.rcx;
    let writer = state.rdx;
    // Cheap pointer sanity: page zero is never a ClientMessage or a writer.
    if !pointer_ok(message) || !pointer_ok(writer) {
        return ACTION_CONTINUE;
    }
    let tag = core::ptr::read_unaligned(message as *const u64);
    PEBBLE_PROFILE_SAVE_DBG_LAST_TAG.store(tag, Ordering::Relaxed);
    if tag != config.pose_motion_tag {
        return ACTION_CONTINUE;
    }
    PEBBLE_PROFILE_SAVE_DBG_SEND_TAG_HITS.fetch_add(1, Ordering::Relaxed);
    if IN_HOOK.swap(true, Ordering::SeqCst) {
        // A nested serialization (our own page): let it run normally.
        return ACTION_CONTINUE;
    }
    let sent = upload_one_page(writer, config);
    IN_HOOK.store(false, Ordering::SeqCst);
    if sent {
        PEBBLE_PROFILE_SAVE_DBG_PAGES_SENT.fetch_add(1, Ordering::Relaxed);
        // The caller expects the serializer's success value.
        state.rax = 0;
        ACTION_SKIP
    } else {
        ACTION_CONTINUE
    }
}

/// Send hook: entry of the `ClientMessage` serializer (`Entry::Jmp`). The
/// jmp trampoline passes the full register state: `rcx` is the message
/// pointer, `rdx` the serde writer, and `[rsp]` the caller's return address
/// (this is a function entry reached by `call`).
///
/// Safety rule: the message pointer is only read when the return address is
/// one of [`ALLOWED_RETURNS_2103`] (the complete set of call sites of the
/// serializer, see the constant) and both pointers pass a cheap sanity check.
/// When a page is written, `ACTION_SKIP` jumps to the epilogue's `retn`, so the
/// original message is replaced, not serialized twice.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_send(
    ctx: *mut JmpContext,
    _rsi: *mut u8,
) -> u32 {
    send_handler(ctx, &SEND_CONFIG_2103)
}

/// 2301 send hook: entry of the 2301 `ClientMessage` serializer
/// (`0x14152AD30`, allow-list [`ALLOWED_RETURNS_2301`], pose tag 96, save tag
/// 66, skip target the epilogue ret at `0x14152FC75`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_send_2301(
    ctx: *mut JmpContext,
    _rsi: *mut u8,
) -> u32 {
    send_handler(ctx, &SEND_CONFIG_2301)
}

/// 2801 send hook: entry of the 2801 `ClientMessage` serializer
/// (`0x141ED9980`, allow-list [`ALLOWED_RETURNS_2801`], pose tag 122, save tag
/// 84, skip target the epilogue ret at `0x141EE2AA6`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_send_2801(
    ctx: *mut JmpContext,
    _rsi: *mut u8,
) -> u32 {
    send_handler(ctx, &SEND_CONFIG_2801)
}

// ------------------------------------------------------------------------- //
// trampolines
// ------------------------------------------------------------------------- //

#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2103: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2103: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2103: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_SEND_2103: AtomicU64 = AtomicU64::new(0);

extern "C" {
    fn pebble_tramp_profile_save_capture_2103();
    fn pebble_tramp_profile_save_send_2103();
}

/// Export read by the launcher: holds the capture trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2103: unsafe extern "C" fn() =
    pebble_tramp_profile_save_capture_2103;
/// Export read by the launcher: holds the send trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_SEND_2103: unsafe extern "C" fn() =
    pebble_tramp_profile_save_send_2103;

crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_capture_2103,
    pebble_handler_profile_save_capture,
    PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2103,
    PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2103
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_send_2103,
    pebble_handler_profile_save_send,
    PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2103,
    PEBBLE_SKIP_PROFILE_SAVE_SEND_2103
);

// --- build 2301 trampolines --------------------------------------------- //

#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2301: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_SEND_2301: AtomicU64 = AtomicU64::new(0);

extern "C" {
    fn pebble_tramp_profile_save_capture_2301();
    fn pebble_tramp_profile_save_send_2301();
}

#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2301: unsafe extern "C" fn() =
    pebble_tramp_profile_save_capture_2301;
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_SEND_2301: unsafe extern "C" fn() =
    pebble_tramp_profile_save_send_2301;

crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_capture_2301,
    pebble_handler_profile_save_capture_2301,
    PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2301,
    PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2301
);
crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_send_2301,
    pebble_handler_profile_save_send_2301,
    PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2301,
    PEBBLE_SKIP_PROFILE_SAVE_SEND_2301
);

// --- build 2801 trampolines --------------------------------------------- //

#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_PROBE_GUARD_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2801: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_SKIP_PROFILE_SAVE_SEND_2801: AtomicU64 = AtomicU64::new(0);

extern "C" {
    fn pebble_tramp_profile_save_capture_2801();
    fn pebble_tramp_profile_save_send_2801();
}

#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2801: unsafe extern "C" fn() =
    pebble_tramp_profile_save_capture_2801;
#[no_mangle]
pub static PEBBLE_TRAMP_PROFILE_SAVE_SEND_2801: unsafe extern "C" fn() =
    pebble_tramp_profile_save_send_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_capture_2801,
    pebble_handler_profile_save_capture_2801,
    PEBBLE_ORIGINAL_PROFILE_SAVE_CAPTURE_2801,
    PEBBLE_SKIP_PROFILE_SAVE_CAPTURE_2801
);
crate::pebble_jmp_trampoline!(
    pebble_tramp_profile_save_send_2801,
    pebble_handler_profile_save_send_2801,
    PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2801,
    PEBBLE_SKIP_PROFILE_SAVE_SEND_2801
);

// ------------------------------------------------------------------------- //
// per-build constant exports (read by _re/native_checks/profile_save.py)
// ------------------------------------------------------------------------- //

macro_rules! export_const {
    ($name:ident, $value:expr) => {
        #[no_mangle]
        pub static $name: AtomicU64 = AtomicU64::new($value as u64);
    };
}

export_const!(PEBBLE_PROFILE_SAVE_CAPTURE_2301, CAPTURE_HOOK_2301);
export_const!(PEBBLE_PROFILE_SAVE_CAPTURE_RESUME_2301, CAPTURE_RESUME_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROGRESS_STRING_OFFSET_2301, PROGRESS_STRING_OFFSET_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROGRESS_PTR_OFFSET_2301, PROGRESS_PTR_OFFSET_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROGRESS_LEN_OFFSET_2301, PROGRESS_LEN_OFFSET_2301);
export_const!(PEBBLE_PROFILE_SAVE_SEND_2301, SEND_HOOK_2301);
export_const!(PEBBLE_PROFILE_SAVE_SEND_RESUME_2301, SEND_RESUME_2301);
export_const!(PEBBLE_PROFILE_SAVE_SEND_SKIP_2301, SEND_SKIP_2301);
export_const!(PEBBLE_PROFILE_SAVE_POSE_MOTION_TAG_2301, POSE_MOTION_TAG_2301);
export_const!(PEBBLE_PROFILE_SAVE_SAVE_PROGRESS_TAG_2301, SAVE_PROGRESS_TAG_2301);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_2301, GUARD_HOOK_2301);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_RESUME_2301, GUARD_RESUME_2301);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_OPTION_OFFSET_2301, GUARD_OPTION_OFFSET_2301);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_OPTION_IN_RDI_2301, GUARD_OPTION_IN_RDI_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER_2301, PROBE_CHECKPOINT_WORKER_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_CONNECTION_WORKER_2301, PROBE_CONNECTION_WORKER_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_2301, PROBE_CHECKPOINT_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_2301, PROBE_JOURNAL_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_SAVE_WORKER_2301, PROBE_SAVE_WORKER_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_LIVE_2301, PROBE_JOURNAL_LIVE_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_A_2301, PROBE_JOURNAL_FILE_A_2301);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_B_2301, PROBE_JOURNAL_FILE_B_2301);
export_const!(PEBBLE_PROFILE_SAVE_ALLOWED_RETURN_COUNT_2301, ALLOWED_RETURNS_2301.len());
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_ALLOWED_RETURNS_2301: [AtomicU64; 6] = [
    AtomicU64::new(ALLOWED_RETURNS_2301[0] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2301[1] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2301[2] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2301[3] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2301[4] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2301[5] as u64),
];

export_const!(PEBBLE_PROFILE_SAVE_CAPTURE_2801, CAPTURE_HOOK_2801);
export_const!(PEBBLE_PROFILE_SAVE_CAPTURE_RESUME_2801, CAPTURE_RESUME_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROGRESS_STRING_OFFSET_2801, PROGRESS_STRING_OFFSET_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROGRESS_PTR_OFFSET_2801, PROGRESS_PTR_OFFSET_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROGRESS_LEN_OFFSET_2801, PROGRESS_LEN_OFFSET_2801);
export_const!(PEBBLE_PROFILE_SAVE_SEND_2801, SEND_HOOK_2801);
export_const!(PEBBLE_PROFILE_SAVE_SEND_RESUME_2801, SEND_RESUME_2801);
export_const!(PEBBLE_PROFILE_SAVE_SEND_SKIP_2801, SEND_SKIP_2801);
export_const!(PEBBLE_PROFILE_SAVE_POSE_MOTION_TAG_2801, POSE_MOTION_TAG_2801);
export_const!(PEBBLE_PROFILE_SAVE_SAVE_PROGRESS_TAG_2801, SAVE_PROGRESS_TAG_2801);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_2801, GUARD_HOOK_2801);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_RESUME_2801, GUARD_RESUME_2801);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_OPTION_OFFSET_2801, GUARD_OPTION_OFFSET_2801);
export_const!(PEBBLE_PROFILE_SAVE_GUARD_OPTION_IN_RDI_2801, GUARD_OPTION_IN_RDI_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER_2801, PROBE_CHECKPOINT_WORKER_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_CONNECTION_WORKER_2801, PROBE_CONNECTION_WORKER_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_CHECKPOINT_2801, PROBE_CHECKPOINT_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_2801, PROBE_JOURNAL_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_SAVE_WORKER_2801, PROBE_SAVE_WORKER_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_LIVE_2801, PROBE_JOURNAL_LIVE_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_A_2801, PROBE_JOURNAL_FILE_A_2801);
export_const!(PEBBLE_PROFILE_SAVE_PROBE_JOURNAL_FILE_B_2801, PROBE_JOURNAL_FILE_B_2801);
export_const!(PEBBLE_PROFILE_SAVE_ALLOWED_RETURN_COUNT_2801, ALLOWED_RETURNS_2801.len());
#[no_mangle]
pub static PEBBLE_PROFILE_SAVE_ALLOWED_RETURNS_2801: [AtomicU64; 5] = [
    AtomicU64::new(ALLOWED_RETURNS_2801[0] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2801[1] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2801[2] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2801[3] as u64),
    AtomicU64::new(ALLOWED_RETURNS_2801[4] as u64),
];

/// One counting-only probe hook: function entry, caller-provided prefix.
fn probe_hook(
    id: &'static str,
    hook_va: usize,
    trampoline_export: &'static str,
    original: &'static [u8],
) -> Hook {
    Hook {
        id,
        mod_name: MOD_NAME,
        hook_va,
        original,
        entry: Entry::Function {
            resume: hook_va + original.len(),
        },
        trampoline_export,
        exclude_patches: &[],
    }
}

pub fn registry() -> Vec<Hook> {
    vec![
        Hook {
            id: CAPTURE_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: CAPTURE_HOOK_2103,
            original: CAPTURE_ORIGINAL_2103,
            entry: Entry::Jmp {
                resume: CAPTURE_RESUME_2103,
                skip: CAPTURE_RESUME_2103,
            },
            trampoline_export: "PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2103",
            exclude_patches: &[],
        },
        Hook {
            id: SEND_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: SEND_HOOK_2103,
            original: SEND_ORIGINAL_2103,
            entry: Entry::Jmp {
                resume: SEND_RESUME_2103,
                skip: SEND_SKIP_2103,
            },
            trampoline_export: "PEBBLE_TRAMP_PROFILE_SAVE_SEND_2103",
            exclude_patches: &[],
        },
        probe_hook(
            "profile_save.probe.checkpoint_worker",
            0x14024B360,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_CHECKPOINT_WORKER",
            PROBE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.connection_worker",
            0x1411EFB10,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_CONNECTION_WORKER",
            PROBE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.checkpoint",
            0x1402499A0,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_CHECKPOINT",
            PROBE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.journal",
            0x141341780,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL",
            PROBE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.save_worker",
            0x140255360,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_SAVE_WORKER",
            PROBE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.journal_live",
            0x141343B70,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL_LIVE",
            JOURNAL_LIVE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.journal_file_a",
            0x141346A80,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL_FILE_A",
            PROBE_PUSHES_2103,
        ),
        probe_hook(
            "profile_save.probe.journal_file_b",
            0x141344880,
            "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_JOURNAL_FILE_B",
            PROBE_PUSHES_2103,
        ),
        Hook {
            id: "profile_save.probe.guard",
            mod_name: MOD_NAME,
            hook_va: GUARD_HOOK_2103,
            original: GUARD_ORIGINAL_2103,
            entry: Entry::Jmp {
                resume: GUARD_RESUME_2103,
                skip: GUARD_RESUME_2103,
            },
            trampoline_export: "PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2103",
            exclude_patches: &[],
        },
    ]
}

// ------------------------------------------------------------------------- //
// test seam (used by _re/native_checks/profile_save.py)
// ------------------------------------------------------------------------- //

/// Encode `json` into `save_progress` frames written to `out` (concatenated,
/// length-prefixed), returning the number of bytes written, or 0 when the
/// buffer is too small or the input is rejected. The Python check reassembles
/// and gunzips the frames, so it validates the real stream, not just lengths.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_profile_save_encode(
    json: *const u8,
    len: usize,
    out: *mut u8,
    out_cap: usize,
) -> usize {
    if json.is_null() || out.is_null() || len == 0 {
        return 0;
    }
    let frames = match frames_for_progress(core::slice::from_raw_parts(json, len)) {
        Some(frames) => frames,
        None => return 0,
    };
    let total: usize = frames.iter().map(Vec::len).sum();
    if total > out_cap {
        return 0;
    }
    let mut offset = 0;
    for frame in &frames {
        core::ptr::copy_nonoverlapping(frame.as_ptr(), out.add(offset), frame.len());
        offset += frame.len();
    }
    total
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn crc32_matches_the_standard_check_value() {
        assert_eq!(crc32(b"123456789"), 0xCBF4_3926);
        assert_eq!(crc32(b""), 0);
    }

    #[test]
    fn base64_matches_known_vectors() {
        assert_eq!(base64_encode(b""), b"");
        assert_eq!(base64_encode(b"f"), b"Zg==");
        assert_eq!(base64_encode(b"fo"), b"Zm8=");
        assert_eq!(base64_encode(b"foo"), b"Zm9v");
        assert_eq!(base64_encode(b"foob"), b"Zm9vYg==");
        assert_eq!(base64_encode(b"fooba"), b"Zm9vYmE=");
        assert_eq!(base64_encode(b"foobar"), b"Zm9vYmFy");
    }

    #[test]
    fn gzip_stored_has_a_valid_header_and_trailer() {
        let data = b"{\"a\":1}";
        let gz = gzip_stored(data);
        assert_eq!(&gz[..4], &[0x1F, 0x8B, 0x08, 0x00]);
        assert_eq!(&gz[gz.len() - 8..gz.len() - 4], &crc32(data).to_le_bytes());
        assert_eq!(&gz[gz.len() - 4..], &(data.len() as u32).to_le_bytes());
        // one final stored block: 0x01, LEN, ~LEN, data
        assert_eq!(gz[10], 0x01);
        assert_eq!(&gz[11..13], &(data.len() as u16).to_le_bytes());
        assert_eq!(&gz[13..15], &(!(data.len() as u16)).to_le_bytes());
        assert_eq!(&gz[15..15 + data.len()], data);
    }

    #[test]
    fn gzip_stored_splits_at_64k_boundaries() {
        let data = vec![7u8; 70_000];
        let gz = gzip_stored(&data);
        assert_eq!(gz[10], 0x00, "first block is not final");
        assert_eq!(&gz[11..13], &65_535u16.to_le_bytes());
        let second = 15 + 65_535;
        assert_eq!(gz[second], 0x01, "second block is final");
        assert_eq!(&gz[second + 1..second + 3],
                   &((70_000 - 65_535) as u16).to_le_bytes());
    }

    #[test]
    fn frames_split_pages_and_count_them() {
        let json = vec![b'x'; 30_000];
        let frames = frames_for_progress(&json).expect("fits");
        assert!(frames.len() > 1);
        for (index, frame) in frames.iter().enumerate() {
            let declared = u32::from_be_bytes([frame[0], frame[1], frame[2], frame[3]]);
            assert_eq!(declared as usize + 4, frame.len());
            let text = core::str::from_utf8(&frame[4..]).unwrap();
            assert!(text.contains(&format!("\"index\":{index}")));
            assert!(text.contains(&format!("\"total\":{}", frames.len())));
            assert!(frame.len() < 0x4000, "frame must fit the client cap");
        }
    }

    #[test]
    fn pages_are_7500_chars_except_the_last() {
        let json = vec![b'y'; 40_000];
        let pages = pages_for_progress(&json).expect("fits");
        assert!(pages.len() > 1);
        for page in &pages[..pages.len() - 1] {
            assert_eq!(page.len(), PAGE_CHARS);
        }
        assert!(!pages[pages.len() - 1].is_empty());
        assert!(pages[pages.len() - 1].len() <= PAGE_CHARS);
    }

    #[test]
    fn empty_and_oversized_progress_are_rejected() {
        assert!(pages_for_progress(b"").is_none());
        assert!(pages_for_progress(&vec![0u8; MAX_JSON + 1]).is_none());
    }

    #[test]
    fn hash_is_stable_and_content_sensitive() {
        assert_eq!(fnv1a(b"abc"), fnv1a(b"abc"));
        assert_ne!(fnv1a(b"abc"), fnv1a(b"abd"));
    }

    #[test]
    fn hook_constants_sit_where_the_manifests_say() {
        assert_eq!(CAPTURE_RESUME_2103, CAPTURE_HOOK_2103 + CAPTURE_ORIGINAL_2103.len());
        assert_eq!(SEND_RESUME_2103, SEND_HOOK_2103 + SEND_ORIGINAL_2103.len());
    }

    #[test]
    fn the_send_prologue_is_position_independent() {
        // push r15 / push r14 / push r12: no RIP-relative operand, no branch.
        assert_eq!(SEND_ORIGINAL_2103, &[0x41, 0x57, 0x41, 0x56, 0x41, 0x54]);
    }

    #[test]
    fn the_probe_prefix_is_the_whole_register_save() {
        // push r15, r12, r13, r12, rsi, rdi, rbp, rbx: the 0x14024B360
        // epilogue (0x14024BB15) pops all eight.
        assert_eq!(PROBE_PUSHES_2103,
                   &[0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54,
                     0x56, 0x57, 0x55, 0x53]);
        for hook in registry() {
            if hook.id.starts_with("profile_save.probe.") {
                match hook.entry {
                    Entry::Function { resume } => assert_eq!(
                        resume,
                        hook.hook_va + hook.original.len(),
                        "{}",
                        hook.id
                    ),
                    Entry::Jmp { resume, skip } => {
                        assert_eq!(resume, hook.hook_va + hook.original.len(), "{}", hook.id);
                        assert_eq!(skip, resume, "{}", hook.id);
                    }
                    Entry::Call => panic!("{} is a call entry", hook.id),
                }
            }
        }
    }

    #[test]
    fn the_allow_list_is_image_relative() {
        let base = 0x7FF6_0000_0000usize;
        for &va in ALLOWED_RETURNS_2103 {
            assert!(return_allowed(base, base + (va - game::IMAGE_BASE)), "{va:#x}");
            assert!(!return_allowed(base, base + (va - game::IMAGE_BASE) + 1), "{va:#x}");
        }
        assert!(!return_allowed(0, 0x14003B08B));
        // The probe site must be allowed (it passes the static PBSTATS ping,
        // tag 105, so the tag filter - not the allow-list - drops it).
        assert!(ALLOWED_RETURNS_2103.contains(&0x14120B7DC));
    }

    #[test]
    fn pointer_sanity_rejects_page_zero() {
        assert!(!pointer_ok(0));
        assert!(!pointer_ok(0x40));
        assert!(!pointer_ok(0x10001));
        assert!(pointer_ok(0x10000));
        assert!(pointer_ok(0x142E5F000));
    }

    #[test]
    fn the_skip_lands_on_the_bare_ret() {
        // 0x141216D2E is `xor eax,eax; add rsp,0x40; pops; retn`; skipping the
        // prologue means the stack already holds the return address, so the
        // skip target is the retn itself.
        assert_eq!(SEND_SKIP_2103, 0x141216D3E);
    }

    #[test]
    fn documented_2301_addresses() {
        assert_eq!(CAPTURE_HOOK_2301, 0x14024C297);
        assert_eq!(CAPTURE_RESUME_2301, CAPTURE_HOOK_2301 + CAPTURE_ORIGINAL_2301.len());
        assert_eq!(CAPTURE_RESUME_2301, 0x14024C29F);
        assert_eq!(PROGRESS_STRING_OFFSET_2301, 0xA20);
        assert_eq!(PROGRESS_PTR_OFFSET_2301, 0xA28);
        assert_eq!(PROGRESS_LEN_OFFSET_2301, 0xA30);
        assert_eq!(PROGRESS_PTR_OFFSET_2301, PROGRESS_STRING_OFFSET_2301 + 8);
        assert_eq!(PROGRESS_LEN_OFFSET_2301, PROGRESS_PTR_OFFSET_2301 + 8);

        assert_eq!(SEND_HOOK_2301, 0x14152AD30);
        assert_eq!(SEND_RESUME_2301, SEND_HOOK_2301 + SEND_ORIGINAL_2301.len());
        assert_eq!(SEND_RESUME_2301, 0x14152AD36);
        assert_eq!(SEND_ORIGINAL_2301, &[0x41, 0x57, 0x41, 0x56, 0x41, 0x54]);
        assert_eq!(SEND_SKIP_2301, 0x14152FC75);
        assert_eq!(POSE_MOTION_TAG_2301, 96);
        assert_eq!(SAVE_PROGRESS_TAG_2301, 66);
        assert_eq!(POSE_MOTION_TAG_2301 - 3, 93);
        assert_eq!(SAVE_PROGRESS_TAG_2301 - 3, 63);
        assert_eq!(ALLOWED_RETURNS_2301.len(), 6);
        assert_eq!(ALLOWED_RETURNS_2301[0], 0x14002FEC3);
        assert_eq!(ALLOWED_RETURNS_2301[5], 0x14152504C);

        assert_eq!(GUARD_HOOK_2301, 0x14024BF64);
        assert_eq!(GUARD_RESUME_2301, GUARD_HOOK_2301 + GUARD_ORIGINAL_2301.len());
        assert_eq!(GUARD_RESUME_2301, 0x14024BF6D);
        assert_eq!(GUARD_OPTION_OFFSET_2301, 0x890);
        assert!(!GUARD_OPTION_IN_RDI_2301);

        assert_eq!(PROBE_PUSHES_2301, PROBE_PUSHES_2103);
        assert_eq!(JOURNAL_LIVE_PUSHES_2301, JOURNAL_LIVE_PUSHES_2103);
        assert_eq!(PROBE_CHECKPOINT_WORKER_2301, 0x140249AF0);
        assert_eq!(PROBE_CONNECTION_WORKER_2301, 0x14150AB60);
        assert_eq!(PROBE_CHECKPOINT_2301, 0x140248130);
        assert_eq!(PROBE_JOURNAL_2301, 0x141643010);
        assert_eq!(PROBE_SAVE_WORKER_2301, 0x140253E20);
        assert_eq!(PROBE_JOURNAL_LIVE_2301, 0x1416453F0);
        assert_eq!(PROBE_JOURNAL_FILE_A_2301, 0x14164A030);
        assert_eq!(PROBE_JOURNAL_FILE_B_2301, 0x141646180);
        let probes_2301 = [
            PROBE_CHECKPOINT_WORKER_2301,
            PROBE_CONNECTION_WORKER_2301,
            PROBE_CHECKPOINT_2301,
            PROBE_JOURNAL_2301,
            PROBE_SAVE_WORKER_2301,
            PROBE_JOURNAL_LIVE_2301,
            PROBE_JOURNAL_FILE_A_2301,
            PROBE_JOURNAL_FILE_B_2301,
        ];
        for (index, &va) in probes_2301.iter().enumerate() {
            assert!(va >= game::IMAGE_BASE && va < 0x144000000, "{va:#x}");
            for &other in &probes_2301[index + 1..] {
                assert_ne!(va, other);
            }
        }
        for &va in ALLOWED_RETURNS_2301 {
            assert_eq!(va, 0x140000000 + (va - game::IMAGE_BASE));
        }
        let base = 0x7FF6_0000_0000usize;
        for &va in ALLOWED_RETURNS_2301 {
            assert!(return_allowed_in(base, base + (va - game::IMAGE_BASE),
                                       ALLOWED_RETURNS_2301), "{va:#x}");
            assert!(!return_allowed_in(base, base + (va - game::IMAGE_BASE) + 1,
                                        ALLOWED_RETURNS_2301), "{va:#x}");
        }
        assert_eq!(CAPTURE_CONFIG_2301.string, PROGRESS_STRING_OFFSET_2301);
        assert_eq!(SEND_CONFIG_2301.hook, SEND_HOOK_2301);
        assert_eq!(SEND_CONFIG_2301.allowed_returns, ALLOWED_RETURNS_2301);
        assert_eq!(SEND_CONFIG_2301.pose_motion_tag, POSE_MOTION_TAG_2301);
        assert_eq!(SEND_CONFIG_2301.save_progress_tag, SAVE_PROGRESS_TAG_2301);
        assert_eq!(GUARD_CONFIG_2301.option_offset, GUARD_OPTION_OFFSET_2301);
    }

    #[test]
    fn documented_2801_addresses() {
        assert_eq!(CAPTURE_HOOK_2801, 0x140327C84);
        assert_eq!(CAPTURE_RESUME_2801, CAPTURE_HOOK_2801 + CAPTURE_ORIGINAL_2801.len());
        assert_eq!(CAPTURE_RESUME_2801, 0x140327C8C);
        assert_eq!(CAPTURE_ORIGINAL_2801, &[0x4C, 0x8B, 0xB4, 0x24, 0xE0, 0x08, 0x00, 0x00]);
        assert_eq!(PROGRESS_STRING_OFFSET_2801, 0x8E0);
        assert_eq!(PROGRESS_PTR_OFFSET_2801, 0x8E8);
        assert_eq!(PROGRESS_LEN_OFFSET_2801, 0x8F0);
        assert_eq!(PROGRESS_PTR_OFFSET_2801, PROGRESS_STRING_OFFSET_2801 + 8);
        assert_eq!(PROGRESS_LEN_OFFSET_2801, PROGRESS_PTR_OFFSET_2801 + 8);

        assert_eq!(SEND_HOOK_2801, 0x141ED9980);
        assert_eq!(SEND_RESUME_2801, SEND_HOOK_2801 + SEND_ORIGINAL_2801.len());
        assert_eq!(SEND_RESUME_2801, 0x141ED9988);
        assert_eq!(SEND_ORIGINAL_2801,
                   &[0x41, 0x57, 0x41, 0x56, 0x56, 0x57, 0x55, 0x53]);
        assert_eq!(SEND_SKIP_2801, 0x141EE2AA6);
        assert_eq!(POSE_MOTION_TAG_2801, 122);
        assert_eq!(SAVE_PROGRESS_TAG_2801, 84);
        assert_eq!(POSE_MOTION_TAG_2801 - 3, 119);
        assert_eq!(SAVE_PROGRESS_TAG_2801 - 3, 81);
        assert_eq!(ALLOWED_RETURNS_2801.len(), 5);
        assert_eq!(ALLOWED_RETURNS_2801[0], 0x140039EF3);
        assert_eq!(ALLOWED_RETURNS_2801[4], 0x141F9A388);

        assert_eq!(GUARD_HOOK_2801, 0x140327BBD);
        assert_eq!(GUARD_RESUME_2801, GUARD_HOOK_2801 + GUARD_ORIGINAL_2801.len());
        assert_eq!(GUARD_RESUME_2801, 0x140327BC3);
        assert_eq!(GUARD_ORIGINAL_2801, &[0x48, 0x83, 0xFF, 0xFF, 0x74, 0x52]);
        assert_eq!(GUARD_OPTION_OFFSET_2801, 0);
        assert!(GUARD_OPTION_IN_RDI_2801);

        assert_eq!(PROBE_PUSHES_2801, PROBE_PUSHES_2103);
        assert_eq!(JOURNAL_LIVE_PUSHES_2801, JOURNAL_LIVE_PUSHES_2103);
        assert_eq!(PROBE_CHECKPOINT_WORKER_2801, 0x1403256E0);
        assert_eq!(PROBE_CONNECTION_WORKER_2801, 0x141EB1610);
        assert_eq!(PROBE_CHECKPOINT_2801, 0x1403228C0);
        assert_eq!(PROBE_JOURNAL_2801, 0x1420107C0);
        assert_eq!(PROBE_SAVE_WORKER_2801, 0x140330AF0);
        assert_eq!(PROBE_JOURNAL_LIVE_2801, 0x142012EC0);
        assert_eq!(PROBE_JOURNAL_FILE_A_2801, 0x142015B70);
        assert_eq!(PROBE_JOURNAL_FILE_B_2801, 0x142013BB0);
        let probes_2801 = [
            PROBE_CHECKPOINT_WORKER_2801,
            PROBE_CONNECTION_WORKER_2801,
            PROBE_CHECKPOINT_2801,
            PROBE_JOURNAL_2801,
            PROBE_SAVE_WORKER_2801,
            PROBE_JOURNAL_LIVE_2801,
            PROBE_JOURNAL_FILE_A_2801,
            PROBE_JOURNAL_FILE_B_2801,
        ];
        for (index, &va) in probes_2801.iter().enumerate() {
            assert!(va >= game::IMAGE_BASE && va < 0x144000000, "{va:#x}");
            for &other in &probes_2801[index + 1..] {
                assert_ne!(va, other);
            }
        }
        for &va in ALLOWED_RETURNS_2801 {
            assert_eq!(va, 0x140000000 + (va - game::IMAGE_BASE));
        }
        let base = 0x7FF6_0000_0000usize;
        for &va in ALLOWED_RETURNS_2801 {
            assert!(return_allowed_in(base, base + (va - game::IMAGE_BASE),
                                       ALLOWED_RETURNS_2801), "{va:#x}");
            assert!(!return_allowed_in(base, base + (va - game::IMAGE_BASE) + 1,
                                        ALLOWED_RETURNS_2801), "{va:#x}");
        }
        assert_eq!(CAPTURE_CONFIG_2801.string, PROGRESS_STRING_OFFSET_2801);
        assert_eq!(SEND_CONFIG_2801.hook, SEND_HOOK_2801);
        assert_eq!(SEND_CONFIG_2801.allowed_returns, ALLOWED_RETURNS_2801);
        assert_eq!(SEND_CONFIG_2801.pose_motion_tag, POSE_MOTION_TAG_2801);
        assert_eq!(SEND_CONFIG_2801.save_progress_tag, SAVE_PROGRESS_TAG_2801);
        assert!(GUARD_CONFIG_2801.option_in_rdi);
        assert_eq!(GUARD_CONFIG_2801.option_offset, GUARD_OPTION_OFFSET_2801);
    }

    #[test]
    fn the_2301_manifest_names_the_2301_constants() {
        let manifest = include_str!("../../manifest/profile_save-2301.json");
        assert!(manifest.contains("\"id\": \"profile_save.capture\""));
        assert!(manifest.contains("\"hook_va\": \"0x14024C297\""));
        assert!(manifest.contains("\"original\": \"488b9c24200a0000\""));
        assert!(manifest.contains("\"resume_va\": \"0x14024C29F\""));
        assert!(manifest.contains("\"id\": \"profile_save.send\""));
        assert!(manifest.contains("\"hook_va\": \"0x14152AD30\""));
        assert!(manifest.contains("\"original\": \"415741564154\""));
        assert!(manifest.contains("\"skip_va\": \"0x14152FC75\""));
        assert!(manifest.contains("\"original_export\": \"PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2301\""));
        assert!(manifest.contains("\"skip_export\": \"PEBBLE_SKIP_PROFILE_SAVE_SEND_2301\""));
        assert!(manifest.contains("\"trampoline_export\": \"PEBBLE_TRAMP_PROFILE_SAVE_SEND_2301\""));
        assert!(manifest.contains("\"id\": \"profile_save.probe.guard\""));
        assert!(manifest.contains("\"hook_va\": \"0x14024BF64\""));
        assert!(manifest.contains("\"original\": \"4883bc2490080000ff\""));
        assert!(manifest.contains("\"original_export\": \"PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2301\""));
        assert!(manifest.contains("\"trampoline_export\": \"PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2301\""));
        assert!(manifest.contains("\"builds\""));
        assert!(manifest.contains("\"2301\""));
    }

    #[test]
    fn the_2801_manifest_names_the_2801_constants() {
        let manifest = include_str!("../../manifest/profile_save-2801.json");
        assert!(manifest.contains("\"id\": \"profile_save.capture\""));
        assert!(manifest.contains("\"hook_va\": \"0x140327C84\""));
        assert!(manifest.contains("\"original\": \"4c8bb424e0080000\""));
        assert!(manifest.contains("\"resume_va\": \"0x140327C8C\""));
        assert!(manifest.contains("\"id\": \"profile_save.send\""));
        assert!(manifest.contains("\"hook_va\": \"0x141ED9980\""));
        assert!(manifest.contains("\"original\": \"4157415656575553\""));
        assert!(manifest.contains("\"skip_va\": \"0x141EE2AA6\""));
        assert!(manifest.contains("\"original_export\": \"PEBBLE_ORIGINAL_PROFILE_SAVE_SEND_2801\""));
        assert!(manifest.contains("\"skip_export\": \"PEBBLE_SKIP_PROFILE_SAVE_SEND_2801\""));
        assert!(manifest.contains("\"trampoline_export\": \"PEBBLE_TRAMP_PROFILE_SAVE_SEND_2801\""));
        assert!(manifest.contains("\"id\": \"profile_save.probe.guard\""));
        assert!(manifest.contains("\"hook_va\": \"0x140327BBD\""));
        assert!(manifest.contains("\"original\": \"4883ffff7452\""));
        assert!(manifest.contains("\"original_export\": \"PEBBLE_ORIGINAL_PROFILE_SAVE_PROBE_GUARD_2801\""));
        assert!(manifest.contains("\"trampoline_export\": \"PEBBLE_TRAMP_PROFILE_SAVE_PROBE_GUARD_2801\""));
        assert!(manifest.contains("\"builds\""));
        assert!(manifest.contains("\"2801\""));
    }

    #[test]
    fn guard_reads_the_builds_option_location() {
        let mut frame = vec![0u8; 0xC00];
        let rsp = frame.as_mut_ptr() as usize;
        unsafe {
            ((rsp + GUARD_OPTION_OFFSET_2103) as *mut u64).write(u64::MAX);
            ((rsp + GUARD_OPTION_OFFSET_2301) as *mut u64).write(u64::MAX);
        }
        let mut state: JmpContext = unsafe { core::mem::zeroed() };
        state.rsp = rsp as u64;
        state.rdi = 0x1234;
        state.r12 = 0;
        unsafe {
            assert_eq!(read_guard_option(&state, &GUARD_CONFIG_2103), Some(u64::MAX));
            assert_eq!(read_guard_option(&state, &GUARD_CONFIG_2301), Some(u64::MAX));
            assert_eq!(read_guard_option(&state, &GUARD_CONFIG_2801), Some(0x1234));
            state.rsp = 0;
            assert_eq!(read_guard_option(&state, &GUARD_CONFIG_2103), None);
            assert_eq!(read_guard_option(&state, &GUARD_CONFIG_2301), None);
            assert_eq!(read_guard_option(&state, &GUARD_CONFIG_2801), Some(0x1234));
        }
    }
}
