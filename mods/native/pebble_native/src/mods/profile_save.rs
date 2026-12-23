//! profile-save: make the 2103 client upload its own profile with
//! `save_progress`, because the stock 2103 client never does.
//!
//! ## Why
//!
//! The 2103 client has the `save_progress` arm in its `ClientMessage`
//! serializer (dispatch `0x141211dd0`, jump table `0x142e25030`, arm
//! `0x14121560f`, table index 63 = tag 66) and the local checkpoint path
//! serializes the whole progress JSON (`0x14133a210`, called from the tick's
//! save worker `0x14024d8d4`), but a live 45-minute session never put a
//! `save_progress` frame on the wire (see `.opencode-findings/2103/
//! profile-save.md`). The uploader slot `client+0x69f0` is an `Option` that the
//! save path only uses when it is `Some` (`0x14024d9eb`); the stock client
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
//! * [`SEND_HOOK_2103`] sits on the `send` import thunk. Every whole frame is
//!   inspected: the first `pose_motion` frame identifies the game socket, and
//!   the pending save is written on that socket, one page per frame, at most
//!   once per [`COOLDOWN_MS`], and immediately when a `leaving` frame is about
//!   to go out. The frames go out through the real `send` pointer from the
//!   IAT, on the same thread that was already writing the socket, so the byte
//!   stream is never interleaved with another writer.
//!
//! The page bytes are the client's serializer output, so what the server
//! stores is exactly the profile an older build would have uploaded (modulo
//! the gzip encoder: stored blocks instead of the client's compressor, which
//! decompresses to the identical JSON).

use core::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

use crate::game;
use crate::{Entry, Hook, JmpContext, ACTION_CONTINUE};

pub const MOD_NAME: &str = "profile-save";

pub const CAPTURE_HOOK_ID: &str = "profile_save.capture";
pub const SEND_HOOK_ID: &str = "profile_save.send";

// ------------------------------------------------------------------------- //
// 2103 constants
// ------------------------------------------------------------------------- //

/// `mov rbx, qword [rsp+0xbe0]` right after `call 0x14133a210` (the progress
/// JSON serializer) in the checkpoint path.
pub const CAPTURE_HOOK_2103: usize = 0x14024D8D9;
pub const CAPTURE_ORIGINAL_2103: &[u8] =
    &[0x48, 0x8B, 0x9C, 0x24, 0xE0, 0x0B, 0x00, 0x00];
pub const CAPTURE_RESUME_2103: usize = 0x14024D8E1;

/// Stack offset of the serialized progress `String` (cap, ptr, len).
pub const PROGRESS_STRING_OFFSET_2103: usize = 0xBE0;
pub const PROGRESS_PTR_OFFSET_2103: usize = 0xBE8;
pub const PROGRESS_LEN_OFFSET_2103: usize = 0xBF0;

/// `send` import thunk: `jmp qword ptr [rip+0xdf25a2]`.
pub const SEND_HOOK_2103: usize = 0x142643958;
pub const SEND_ORIGINAL_2103: &[u8] = &[0xFF, 0x25, 0xA2, 0x25, 0xDF, 0x00];
pub const SEND_RESUME_2103: usize = 0x14264395E;
/// IAT slot holding the resolved `ws2_32!send`.
pub const SEND_IAT_2103: usize = 0x143435F00;

/// `ClientMessage::PoseMotion` discriminant (dispatch table index 93 = tag 96).
pub const POSE_MOTION_TAG_2103: u64 = 96;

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
/// Minimum time between two uploads of different saves.
pub const COOLDOWN_MS: u64 = 60_000;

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

/// All `save_progress` frames for one progress JSON, or `None` when it is too
/// large to fit the page budget.
pub fn frames_for_progress(json: &[u8]) -> Option<Vec<Vec<u8>>> {
    if json.is_empty() || json.len() > MAX_JSON {
        return None;
    }
    let encoded = base64_encode(&gzip_stored(json));
    let total = (encoded.len() + PAGE_CHARS - 1) / PAGE_CHARS;
    if total == 0 || total > MAX_PAGES {
        return None;
    }
    let mut frames = Vec::with_capacity(total);
    for index in 0..total {
        let start = index * PAGE_CHARS;
        let end = (start + PAGE_CHARS).min(encoded.len());
        frames.push(frame(index, total, &encoded[start..end]));
    }
    Some(frames)
}

fn fnv1a(data: &[u8]) -> u64 {
    let mut hash = 0xCBF2_9CE4_8422_2325u64;
    for &byte in data {
        hash ^= byte as u64;
        hash = hash.wrapping_mul(0x100_0000_01B3);
    }
    hash
}

fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    if needle.is_empty() || haystack.len() < needle.len() {
        return false;
    }
    haystack.windows(needle.len()).any(|window| window == needle)
}

// ------------------------------------------------------------------------- //
// shared state (capture runs on the game thread, send on the network thread)
// ------------------------------------------------------------------------- //

struct Save {
    generation: u64,
    frames: Vec<Vec<u8>>,
}

static SAVE: Mutex<Option<Arc<Save>>> = Mutex::new(None);
static GENERATION: AtomicU64 = AtomicU64::new(0);
static SENT_GENERATION: AtomicU64 = AtomicU64::new(0);
static LAST_SENT_MS: AtomicU64 = AtomicU64::new(0);
static GAME_SOCKET: AtomicU64 = AtomicU64::new(0);
static LAST_HASH: AtomicU64 = AtomicU64::new(0);
static HAS_LAST_HASH: AtomicBool = AtomicBool::new(false);

#[link(name = "kernel32")]
extern "system" {
    fn GetTickCount64() -> u64;
}

fn now_ms() -> u64 {
    unsafe { GetTickCount64() }
}

/// Copy one serialized progress JSON into the pending save.
fn capture(json: &[u8]) {
    let hash = fnv1a(json);
    if HAS_LAST_HASH.load(Ordering::Relaxed) && LAST_HASH.load(Ordering::Relaxed) == hash {
        return;
    }
    let Some(frames) = frames_for_progress(json) else { return };
    let generation = GENERATION.fetch_add(1, Ordering::Relaxed) + 1;
    if let Ok(mut slot) = SAVE.lock() {
        *slot = Some(Arc::new(Save { generation, frames }));
    }
    LAST_HASH.store(hash, Ordering::Relaxed);
    HAS_LAST_HASH.store(true, Ordering::Relaxed);
}

type SendFn = unsafe extern "system" fn(usize, *const u8, i32, i32) -> i32;

/// Write `data` on `socket` through the real `ws2_32!send`.
unsafe fn send_all(socket: usize, data: &[u8]) -> bool {
    let slot = game::va(SEND_IAT_2103) as *const usize;
    if slot.is_null() || *slot == 0 {
        return false;
    }
    let send: SendFn = core::mem::transmute(*slot);
    let mut rest = data;
    while !rest.is_empty() {
        let written = send(socket, rest.as_ptr(), rest.len() as i32, 0);
        if written <= 0 {
            return false;
        }
        rest = &rest[written as usize..];
    }
    true
}

/// Upload the pending save, if it is still the one we were asked for.
unsafe fn flush(socket: usize, generation: u64) {
    let save = match SAVE.lock() {
        Ok(slot) => match &*slot {
            Some(save) if save.generation == generation => Arc::clone(save),
            _ => return,
        },
        Err(_) => return,
    };
    for frame in &save.frames {
        if !send_all(socket, frame) {
            LAST_SENT_MS.store(now_ms(), Ordering::Relaxed);
            return;
        }
    }
    SENT_GENERATION.store(generation, Ordering::Relaxed);
    LAST_SENT_MS.store(now_ms(), Ordering::Relaxed);
}

// ------------------------------------------------------------------------- //
// handlers
// ------------------------------------------------------------------------- //

/// Capture hook: `mov rbx, qword [rsp+0xbe0]` after the progress serializer.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_capture(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    let rsp = state.rsp as usize;
    if rsp == 0 {
        return ACTION_CONTINUE;
    }
    let cap = *((rsp + PROGRESS_STRING_OFFSET_2103) as *const usize);
    let ptr = *((rsp + PROGRESS_PTR_OFFSET_2103) as *const usize);
    let len = *((rsp + PROGRESS_LEN_OFFSET_2103) as *const usize);
    // cap == usize::MAX is the serializer's Err sentinel.
    if cap != usize::MAX && ptr != 0 && len > 0 && len <= MAX_JSON {
        capture(core::slice::from_raw_parts(ptr as *const u8, len));
    }
    ACTION_CONTINUE
}

/// Walk a buffer that holds zero or more length-prefixed frames, calling
/// `visit` with each complete payload. Returns `(saw_pose_motion, saw_leaving)`.
fn scan_frames(bytes: &[u8], mut visit: impl FnMut(&[u8])) -> (bool, bool) {
    let (mut pose, mut leaving) = (false, false);
    let mut pos = 0;
    while pos + 4 <= bytes.len() {
        let declared = u32::from_be_bytes([
            bytes[pos], bytes[pos + 1], bytes[pos + 2], bytes[pos + 3],
        ]) as usize;
        let start = pos + 4;
        let end = start + declared;
        if end > bytes.len() {
            break; // partial frame at the tail
        }
        let payload = &bytes[start..end];
        if payload.first() == Some(&b'{') {
            pose |= contains(payload, b"\"type\":\"pose_motion\"");
            leaving |= contains(payload, b"\"type\":\"leaving\"");
            visit(payload);
        }
        pos = end;
    }
    (pose, leaving)
}

/// Send hook: the `ws2_32!send` thunk (`socket, buf, len, flags`).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_profile_save_send(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let state = &*ctx;
    let socket = state.rcx as usize;
    let buf = state.rdx as *const u8;
    let len = state.r8 as usize;
    if buf.is_null() || len < 5 {
        return ACTION_CONTINUE;
    }
    let bytes = core::slice::from_raw_parts(buf, len);
    let (pose, leaving) = scan_frames(bytes, |_| {});
    if pose {
        GAME_SOCKET.store(socket as u64, Ordering::Relaxed);
    }
    if GAME_SOCKET.load(Ordering::Relaxed) != socket as u64 {
        return ACTION_CONTINUE;
    }
    let generation = GENERATION.load(Ordering::Relaxed);
    if generation == 0 || generation == SENT_GENERATION.load(Ordering::Relaxed) {
        return ACTION_CONTINUE;
    }
    let now = now_ms();
    if !leaving && now.wrapping_sub(LAST_SENT_MS.load(Ordering::Relaxed)) < COOLDOWN_MS {
        return ACTION_CONTINUE;
    }
    flush(socket, generation);
    ACTION_CONTINUE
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

  // The exported trampoline slots the launcher looks up (`trampoline_export` in the
  // manifest): each holds the address of the generated trampoline for its hook.
  extern "C" {
      fn pebble_tramp_profile_save_capture_2103();
      fn pebble_tramp_profile_save_send_2103();
  }

  #[no_mangle]
  pub static PEBBLE_TRAMP_PROFILE_SAVE_CAPTURE_2103: unsafe extern "C" fn() =
      pebble_tramp_profile_save_capture_2103;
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
                skip: SEND_RESUME_2103,
            },
            trampoline_export: "PEBBLE_TRAMP_PROFILE_SAVE_SEND_2103",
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
    fn empty_and_oversized_progress_are_rejected() {
        assert!(frames_for_progress(b"").is_none());
        assert!(frames_for_progress(&vec![0u8; MAX_JSON + 1]).is_none());
    }

    #[test]
    fn hash_is_stable_and_content_sensitive() {
        assert_eq!(fnv1a(b"abc"), fnv1a(b"abc"));
        assert_ne!(fnv1a(b"abc"), fnv1a(b"abd"));
    }

    #[test]
    fn contains_finds_the_wire_type_strings() {
        let frame = b"{\"type\":\"leaving\",\"why\":\"title\"}";
        assert!(contains(frame, b"\"type\":\"leaving\""));
        assert!(!contains(frame, b"\"type\":\"pose_motion\""));
    }

    #[test]
    fn scan_frames_walks_batched_frames_and_ignores_a_partial_tail() {
        let mut batch = Vec::new();
        batch.extend_from_slice(&frame(0, 1, b"AAAA"));
        batch.extend_from_slice(&frame(0, 1, b"BBBB"));
        let leaving = b"{\"type\":\"leaving\",\"why\":\"title\"}";
        batch.extend_from_slice(&(leaving.len() as u32).to_be_bytes());
        batch.extend_from_slice(leaving);
        // A partial frame tail must not be read as a frame.
        batch.extend_from_slice(&[0x00, 0x00, 0x10]);
        let (pose, saw_leaving) = scan_frames(&batch, |_| {});
        assert!(!pose);
        assert!(saw_leaving);
    }

    #[test]
    fn hook_constants_sit_where_the_manifests_say() {
        assert_eq!(CAPTURE_RESUME_2103, CAPTURE_HOOK_2103 + CAPTURE_ORIGINAL_2103.len());
        assert_eq!(SEND_RESUME_2103, SEND_HOOK_2103 + SEND_ORIGINAL_2103.len());
        assert_eq!(SEND_IAT_2103, SEND_HOOK_2103 + 6 + 0xDF_25A2);
    }
}
