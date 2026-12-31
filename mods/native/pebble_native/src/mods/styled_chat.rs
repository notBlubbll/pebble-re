//! styled-chat-format: the chat-entry formatter half, ported from the 544-byte
//! assembly stub (`mods/clientside/src/styled_chat_1207.py`, `STUB` +
//! `_STUB_EXTRA`).
//!
//! The Python mod hooks `0x14031E4A6` (`lea rdx,[r12+1]`, mid-function) with a
//! `jmp` into its `.rdata` stub.  The stub runs right after the styled-chat
//! handler (`sub_14031e290`) copied a 0xB8-byte chat entry onto the chat Vec
//! and rewrites that entry in place:
//!
//! * it finds the `\u{20}\u{c2}\u{bb}\u{20}` (" \u{bb} ") separator in the entry's
//!   text String, so the part before it is the from-name,
//! * a `\u{e000}<2..6>` sentinel on the from-name selects a gradient palette
//!   (`entry+0x39 = digit`),
//! * it allocates the new from-name (`\u{a7}eName` for gold/plain styles,
//!   plain `Name` for the gradient styles) and the new text
//!   (`Name\u{a7}8>> \u{a7}fText`) with the client's allocator
//!   (`0x141777B10`), frees the two old Strings (`0x141777B20`) and stores the
//!   new ones in the entry,
//! * an empty gradient text line keeps the gradient from-name only: the name is
//!   copied into both Strings and `entry+0x3a = 0xff` skips the channel icon.
//!
//! # Hook shape
//!
//! This port hooks the **`call` site** that the Python stub runs after:
//! `0x14031E4A1  call 0x1422a29e0` (the 0xB8-byte entry copy,
//! `memcpy(vec_slot, &stack_entry, 0xB8)`).  That is a real `call`
//! ([`Entry::Call`]), so the trampoline is entered with `rsp % 16 == 8` and
//! `ACTION_RETURN` returns to `0x14031E4A6`, exactly where the Python hook's
//! resume is.  At the call site `rcx` is the destination entry, `rdx` the
//! source stack entry and `r8` the length; the handler performs the copy itself
//! and then applies the same rewrite to the destination.  The entry pointer is
//! therefore taken from `rcx` instead of being recomputed from
//! `[client+0x13850] + len*0xB8` (the stub's `r14`/`r12` are callee-saved and
//! invisible to the trampoline) - the same address, since the handler was just
//! about to write it.
//!
//! The other two styled-chat hooks (gradient style `0x1407F28EB`, gradient
//! colour `0x1404C0C78`) are mid-function `jmp` sites that need the hook site's
//! own `rsp`/callee-saved registers or a handler-chosen continuation; they stay
//! in Python until the mid-function trampoline exists (see
//! `docs/tooling/NATIVE_MODS.md`).
//!
//! # Ownership
//!
//! The stub takes ownership of the entry's Strings: it frees the old buffers
//! and stores buffers it allocated with the client allocator.  The Rust port
//! does the same through [`game::GameFns`] (`ALLOC`/`DEALLOC`), so no Rust
//! `String`/`Vec` ever owns game memory - only raw `{cap, ptr, len}` triples are
//! written, exactly like the assembly.

use core::sync::atomic::AtomicU64;

use crate::game;
use crate::{Context, Entry, Hook, ACTION_RETURN};

pub const MOD_NAME: &str = "styled-chat-format";
pub const HOOK_ID: &str = "styled_chat_format.format";

/// The `call` that copies the 0xB8-byte chat entry into the Vec slot.  The
/// Python stub runs right after it (`0x14031E4A6`).
pub const HOOK_VA: usize = 0x14031E4A1;
/// `call 0x1422a29e0` (rel32 from `0x14031E4A6`).
pub const ORIGINAL: &[u8] = &[0xE8, 0x3A, 0x45, 0xF8, 0x01];
/// Return address of the hooked call; the trampoline's `ACTION_RETURN` lands
/// exactly where the Python hook resumes.
pub const RESUME_VA: usize = 0x14031E4A6;

/// Size of one chat entry.
pub const ENTRY_SIZE: usize = 0xB8;

// Build 2103: the same entry-copy call, moved; `manifest/styled_chat_format-2103.json`
// overrides the base manifest for that build.

/// The 2103 entry-copy call (the Python hook is at `0x14038EB0B`).
pub const HOOK_VA_2103: usize = 0x14038EB06;
/// `call 0x1426443D0` (the 0xB8-byte entry copy).
pub const ORIGINAL_2103: &[u8] = &[0xE8, 0xC5, 0x58, 0x2B, 0x02];
/// The Python hook's resume, right after the call.
pub const RESUME_VA_2103: usize = 0x14038EB0B;
/// 2103 client allocator entry.
pub const ALLOC_2103: usize = 0x141AE7E30;
/// 2103 client deallocator entry.
pub const DEALLOC_2103: usize = 0x141AE7E40;

// Build 2301: the same entry-copy call, moved; `manifest/styled_chat_format-2301.json`
// overrides the base manifest for that build.

/// The 2301 entry-copy call (the Python hook is at `0x14038DD4B`).
pub const HOOK_VA_2301: usize = 0x14038DD46;
/// `call 0x1426253A0` (the 0xB8-byte entry copy).
pub const ORIGINAL_2301: &[u8] = &[0xE8, 0x55, 0x76, 0x29, 0x02];
/// The Python hook's resume, right after the call.
pub const RESUME_VA_2301: usize = 0x14038DD4B;
/// 2301 client allocator entry.
pub const ALLOC_2301: usize = 0x141AE8C60;
/// 2301 client deallocator entry.
pub const DEALLOC_2301: usize = 0x141AE8C70;
/// 2301 client reallocator entry (not used by this handler; documented and
/// exported so the address check can prove the three thunks are distinct).
pub const REALLOC_2301: usize = 0x141AE8C80;

// Build 2801: the same entry-copy call, moved; `manifest/styled_chat_format-2801.json`
// overrides the base manifest for that build.

/// The 2801 entry-copy call (the Python hook is at `0x1404344CB`).
pub const HOOK_VA_2801: usize = 0x1404344C6;
/// `call 0x142DCBF20` (the 0xB8-byte entry copy).
pub const ORIGINAL_2801: &[u8] = &[0xE8, 0x55, 0x7A, 0x99, 0x02];
/// The Python hook's resume, right after the call.
pub const RESUME_VA_2801: usize = 0x1404344CB;
/// 2801 client allocator entry.
pub const ALLOC_2801: usize = 0x14228F830;
/// 2801 client deallocator entry.
pub const DEALLOC_2801: usize = 0x14228F840;
/// 2801 client reallocator entry (not used by this handler; documented and
/// exported so the address check can prove the three thunks are distinct).
pub const REALLOC_2801: usize = 0x14228F850;

// Chat entry fields (Rust `String` = `Vec<u8>`: {cap, ptr, len}).
pub const TEXT_CAP: usize = 0x00;
pub const TEXT_PTR: usize = 0x08;
pub const TEXT_LEN: usize = 0x10;
pub const NAME_CAP: usize = 0x18;
pub const NAME_PTR: usize = 0x20;
pub const NAME_LEN: usize = 0x28;
/// Set to 1 after the rewrite (the renderer's "styled" flag).
pub const STYLED_FLAG: usize = 0x38;
/// Style / gradient palette id, read by the gradient hooks.
pub const STYLE: usize = 0x39;
/// `0xff` on the empty-text gradient line: skip the channel icon.
pub const ICON_SKIP: usize = 0x3A;

/// UTF-8 bytes of " » " - the from-name / text separator.
const SEPARATOR: [u8; 4] = [0x20, 0xC2, 0xBB, 0x20];
/// UTF-8 bytes of "\u{e000}" - the gradient palette sentinel prefix.
const SENTINEL: [u8; 3] = [0xEE, 0x80, 0x80];
/// UTF-8 bytes of "§e" - the yellow from-name prefix.
const PREFIX_YELLOW: [u8; 3] = [0xC2, 0xA7, 0x65];
/// UTF-8 bytes of "§8>> §f" - the separator between name and text.
const PREFIX_TEXT: [u8; 9] = [0xC2, 0xA7, 0x38, 0x3E, 0x3E, 0x20, 0xC2, 0xA7, 0x66];

/// What [`apply`] did to the entry.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Outcome {
    /// No separator, short text, or an allocation failed: the entry was left
    /// exactly as the stub leaves it (untouched).
    Untouched,
    /// Both Strings were replaced.
    Rewritten,
}

#[inline]
unsafe fn read_u64(base: *const u8, offset: usize) -> u64 {
    core::ptr::read_unaligned(base.add(offset).cast::<u64>())
}

#[inline]
unsafe fn read_u32(base: *const u8, offset: usize) -> u32 {
    core::ptr::read_unaligned(base.add(offset).cast::<u32>())
}

#[inline]
unsafe fn write_u64(base: *mut u8, offset: usize, value: u64) {
    core::ptr::write_unaligned(base.add(offset).cast::<u64>(), value)
}

/// Copy `len` bytes (the stub's byte loops; `copy_nonoverlapping` is the same
/// for the non-overlapping buffers it uses).
#[inline]
unsafe fn copy_bytes(src: *const u8, dst: *mut u8, len: usize) {
    if len != 0 {
        core::ptr::copy_nonoverlapping(src, dst, len);
    }
}

/// Store one rewritten String and free the old buffer, the stub's cleanup
/// (`cap > 0` is a signed compare in the stub).
unsafe fn replace_string(entry: *mut u8, cap_offset: usize, ptr_offset: usize,
                         len_offset: usize, new_ptr: *mut u8, new_len: usize,
                         dealloc: game::DeallocFn) {
    let old_cap = read_u64(entry, cap_offset) as usize;
    if (old_cap as i64) > 0 {
        let old_ptr = read_u64(entry, ptr_offset) as usize;
        dealloc(old_ptr as *mut u8, old_cap, 1);
    }
    write_u64(entry, cap_offset, new_len as u64);
    write_u64(entry, ptr_offset, new_ptr as u64);
    write_u64(entry, len_offset, new_len as u64);
}

/// The stub's rewrite of one chat entry, 1:1 with `STUB` + `_STUB_EXTRA`.
///
/// # Safety
/// `entry` must point to a valid 0xB8-byte chat entry whose text String points
/// to readable memory; `alloc`/`dealloc` must be the client's Rust allocator
/// (or doubles with the same contract).
pub unsafe fn apply(entry: *mut u8, alloc: game::AllocFn,
                    dealloc: game::DeallocFn) -> Outcome {
    if entry.is_null() {
        return Outcome::Untouched;
    }
    let text_ptr = read_u64(entry, TEXT_PTR) as *const u8;
    let text_len = read_u32(entry, TEXT_LEN);
    if text_ptr.is_null() || text_len < 4 {
        return Outcome::Untouched;
    }
    // Find " » " from index 0 up to len-4 (the stub compares ecx > r9d).
    let limit = text_len - 4;
    let mut index = 0u32;
    loop {
        if index > limit {
            return Outcome::Untouched;
        }
        let at = text_ptr.add(index as usize);
        if core::ptr::read(at) == SEPARATOR[0]
            && core::ptr::read(at.add(1)) == SEPARATOR[1]
            && core::ptr::read(at.add(2)) == SEPARATOR[2]
            && core::ptr::read(at.add(3)) == SEPARATOR[3]
        {
            break;
        }
        index += 1;
    }
    let mut name_ptr = text_ptr;
    let mut name_len = index as usize;
    let text_body = text_ptr.add(index as usize + SEPARATOR.len());
    let text_body_len = (limit - index) as usize;

    // The gradient sentinel: "\u{e000}<2..6>" -> palette id in entry+0x39.
    if name_len >= 4 {
        let s = core::ptr::read(name_ptr);
        let s1 = core::ptr::read(name_ptr.add(1));
        let s2 = core::ptr::read(name_ptr.add(2));
        let digit = core::ptr::read(name_ptr.add(3));
        if [s, s1, s2] == SENTINEL && (0x32..=0x36).contains(&digit) {
            name_ptr = name_ptr.add(4);
            name_len -= 4;
            *entry.add(STYLE) = digit - 0x30;
        }
    }

    let style = *entry.add(STYLE);
    let prefix_len = if style >= 2 {
        if text_body_len == 0 {
            return empty_text(entry, name_ptr, name_len, alloc, dealloc);
        }
        0
    } else {
        PREFIX_YELLOW.len()
    };

    // Allocate the new from-name: [prefix] + name.
    let name_final_len = match name_len.checked_add(prefix_len) {
        Some(len) => len,
        None => return Outcome::Untouched,
    };
    let name_buf = alloc(name_final_len, 1);
    if name_buf.is_null() {
        return Outcome::Untouched;
    }
    let mut out = name_buf;
    if prefix_len != 0 {
        copy_bytes(PREFIX_YELLOW.as_ptr(), out, PREFIX_YELLOW.len());
        out = out.add(PREFIX_YELLOW.len());
    }
    copy_bytes(name_ptr, out, name_len);

    // Allocate the new text: from-name + "§8>> §f" + text.
    let text_alloc_len = match name_final_len.checked_add(text_body_len) {
        Some(len) => match len.checked_add(PREFIX_TEXT.len()) {
            Some(len) => len,
            None => return Outcome::Untouched,
        },
        None => return Outcome::Untouched,
    };
    let text_buf = alloc(text_alloc_len, 1);
    if text_buf.is_null() {
        return Outcome::Untouched;
    }
    let mut out = text_buf;
    copy_bytes(name_buf, out, name_final_len);
    out = out.add(name_final_len);
    copy_bytes(PREFIX_TEXT.as_ptr(), out, PREFIX_TEXT.len());
    out = out.add(PREFIX_TEXT.len());
    copy_bytes(text_body, out, text_body_len);

    replace_string(entry, NAME_CAP, NAME_PTR, NAME_LEN, name_buf, name_final_len, dealloc);
    replace_string(entry, TEXT_CAP, TEXT_PTR, TEXT_LEN, text_buf, text_alloc_len, dealloc);
    *entry.add(STYLED_FLAG) = 1;
    Outcome::Rewritten
}

/// The empty-text gradient line: both Strings become the from-name and the
/// channel icon is skipped (`_STUB_EXTRA` tail).
unsafe fn empty_text(entry: *mut u8, name_ptr: *const u8, name_len: usize,
                    alloc: game::AllocFn, dealloc: game::DeallocFn) -> Outcome {
    let name_buf = alloc(name_len, 1);
    if name_buf.is_null() {
        return Outcome::Untouched;
    }
    copy_bytes(name_ptr, name_buf, name_len);
    let text_buf = alloc(name_len, 1);
    if text_buf.is_null() {
        return Outcome::Untouched;
    }
    copy_bytes(name_buf, text_buf, name_len);
    *entry.add(ICON_SKIP) = 0xFF;

    replace_string(entry, NAME_CAP, NAME_PTR, NAME_LEN, name_buf, name_len, dealloc);
    replace_string(entry, TEXT_CAP, TEXT_PTR, TEXT_LEN, text_buf, name_len, dealloc);
    *entry.add(STYLED_FLAG) = 1;
    Outcome::Rewritten
}

/// Trampoline handler: `rcx` = destination entry, `rdx` = source entry,
/// `r8` = length at the hooked `call`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_styled_chat_format(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    let entry = (*ctx).rcx as *mut u8;
    let source = (*ctx).rdx as *const u8;
    let len = (*ctx).r8 as usize;
    if entry.is_null() || source.is_null() || len == 0 || len > ENTRY_SIZE {
        // Fail closed: the call site always copies exactly one entry.
        return ACTION_RETURN;
    }
    // The displaced `call 0x1422a29e0` (the entry copy).
    core::ptr::copy_nonoverlapping(source, entry, len);
    if let Some(fns) = game::GameFns::current() {
        let _ = apply(entry, fns.alloc, fns.dealloc);
    }
    ACTION_RETURN
}

/// 2103 handler: performs the displaced entry copy and rewrites it with the
/// 2103 allocator.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_styled_chat_format_2103(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    let entry = (*ctx).rcx as *mut u8;
    let source = (*ctx).rdx as *const u8;
    let len = (*ctx).r8 as usize;
    if entry.is_null() || source.is_null() || len == 0 || len > ENTRY_SIZE {
        return ACTION_RETURN;
    }
    core::ptr::copy_nonoverlapping(source, entry, len);
    if game::module_base() == 0 {
        return ACTION_RETURN;
    }
    let alloc: game::AllocFn = core::mem::transmute(game::va(ALLOC_2103));
    let dealloc: game::DeallocFn = core::mem::transmute(game::va(DEALLOC_2103));
    let _ = apply(entry, alloc, dealloc);
    ACTION_RETURN
}

/// 2301 handler: performs the displaced entry copy and rewrites it with the
/// 2301 allocator.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_styled_chat_format_2301(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    let entry = (*ctx).rcx as *mut u8;
    let source = (*ctx).rdx as *const u8;
    let len = (*ctx).r8 as usize;
    if entry.is_null() || source.is_null() || len == 0 || len > ENTRY_SIZE {
        return ACTION_RETURN;
    }
    core::ptr::copy_nonoverlapping(source, entry, len);
    if game::module_base() == 0 {
        return ACTION_RETURN;
    }
    let alloc: game::AllocFn = core::mem::transmute(game::va(ALLOC_2301));
    let dealloc: game::DeallocFn = core::mem::transmute(game::va(DEALLOC_2301));
    let _ = apply(entry, alloc, dealloc);
    ACTION_RETURN
}

/// 2801 handler: performs the displaced entry copy and rewrites it with the
/// 2801 allocator.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_styled_chat_format_2801(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    let entry = (*ctx).rcx as *mut u8;
    let source = (*ctx).rdx as *const u8;
    let len = (*ctx).r8 as usize;
    if entry.is_null() || source.is_null() || len == 0 || len > ENTRY_SIZE {
        return ACTION_RETURN;
    }
    core::ptr::copy_nonoverlapping(source, entry, len);
    if game::module_base() == 0 {
        return ACTION_RETURN;
    }
    let alloc: game::AllocFn = core::mem::transmute(game::va(ALLOC_2801));
    let dealloc: game::DeallocFn = core::mem::transmute(game::va(DEALLOC_2801));
    let _ = apply(entry, alloc, dealloc);
    ACTION_RETURN
}

extern "C" {
    fn pebble_tramp_styled_chat_format();
    fn pebble_tramp_styled_chat_format_2103();
    fn pebble_tramp_styled_chat_format_2301();
    fn pebble_tramp_styled_chat_format_2801();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_STYLED_CHAT_FORMAT: unsafe extern "C" fn() =
    pebble_tramp_styled_chat_format;

/// The trampoline's continuation slot.  This hook always answers the call
/// (`ACTION_RETURN`), so the slot is never read; it exists because the shared
/// trampoline glue takes one.
#[no_mangle]
pub static PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT: AtomicU64 = AtomicU64::new(0);

crate::pebble_trampoline!(
    pebble_tramp_styled_chat_format,
    pebble_handler_styled_chat_format,
    PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT
);

/// 2103 continuation slot: this hook always answers the call, so it is never
/// read; it exists because the shared trampoline glue takes one.
#[no_mangle]
pub static PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT_2103: AtomicU64 = AtomicU64::new(0);

/// 2103 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_STYLED_CHAT_FORMAT_2103: unsafe extern "C" fn() =
    pebble_tramp_styled_chat_format_2103;

crate::pebble_trampoline!(
    pebble_tramp_styled_chat_format_2103,
    pebble_handler_styled_chat_format_2103,
    PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT_2103
);

/// 2301 continuation slot: this hook always answers the call, so it is never
/// read; it exists because the shared trampoline glue takes one.
#[no_mangle]
pub static PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT_2301: AtomicU64 = AtomicU64::new(0);

/// 2301 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_STYLED_CHAT_FORMAT_2301: unsafe extern "C" fn() =
    pebble_tramp_styled_chat_format_2301;

/// Address check exports (`styled_chat_format.addresses@2301`): the allocator
/// triple this build's handler and stub use.
#[no_mangle]
pub static PEBBLE_STYLED_ALLOC_VA_2301: AtomicU64 = AtomicU64::new(ALLOC_2301 as u64);
#[no_mangle]
pub static PEBBLE_STYLED_DEALLOC_VA_2301: AtomicU64 = AtomicU64::new(DEALLOC_2301 as u64);
#[no_mangle]
pub static PEBBLE_STYLED_REALLOC_VA_2301: AtomicU64 = AtomicU64::new(REALLOC_2301 as u64);

crate::pebble_trampoline!(
    pebble_tramp_styled_chat_format_2301,
    pebble_handler_styled_chat_format_2301,
    PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT_2301
);

/// 2801 continuation slot: this hook always answers the call, so it is never
/// read; it exists because the shared trampoline glue takes one.
#[no_mangle]
pub static PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT_2801: AtomicU64 = AtomicU64::new(0);

/// 2801 trampoline export read by the launcher.
#[no_mangle]
pub static PEBBLE_TRAMP_STYLED_CHAT_FORMAT_2801: unsafe extern "C" fn() =
    pebble_tramp_styled_chat_format_2801;

/// Address check exports (`styled_chat_format.addresses@2801`): the allocator
/// triple this build's handler and stub use.
#[no_mangle]
pub static PEBBLE_STYLED_ALLOC_VA_2801: AtomicU64 = AtomicU64::new(ALLOC_2801 as u64);
#[no_mangle]
pub static PEBBLE_STYLED_DEALLOC_VA_2801: AtomicU64 = AtomicU64::new(DEALLOC_2801 as u64);
#[no_mangle]
pub static PEBBLE_STYLED_REALLOC_VA_2801: AtomicU64 = AtomicU64::new(REALLOC_2801 as u64);

crate::pebble_trampoline!(
    pebble_tramp_styled_chat_format_2801,
    pebble_handler_styled_chat_format_2801,
    PEBBLE_ORIGINAL_STYLED_CHAT_FORMAT_2801
);

/// Test seam for `_re/native_check.py`: [`apply`] on a caller-supplied entry
/// with caller-supplied allocator doubles.
///
/// Returns 1 when the entry was rewritten, 0 otherwise.
///
/// # Safety
/// As for [`apply`]; `alloc`/`dealloc` must both be valid or both be `None`.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_styled_chat_format(
    entry: *mut u8,
    alloc: Option<game::AllocFn>,
    dealloc: Option<game::DeallocFn>,
) -> u32 {
    match (alloc, dealloc) {
        (Some(alloc), Some(dealloc)) => match apply(entry, alloc, dealloc) {
            Outcome::Untouched => 0,
            Outcome::Rewritten => 1,
        },
        _ => 0,
    }
}

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Call,
        trampoline_export: "PEBBLE_TRAMP_STYLED_CHAT_FORMAT",
        exclude_patches: &[
            ("styled-chat-format", "stub"),
            ("styled-chat-format", "stub-extra"),
            ("styled-chat-format", "hook"),
        ],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::RefCell;

    // A recording bump allocator over a fixed 64 KiB arena.
    #[derive(Default)]
    struct Arena {
        cursor: usize,
        buffer: Vec<u8>,
        allocs: Vec<usize>,
        deallocs: Vec<usize>,
    }

    thread_local! {
        static ARENA: RefCell<Arena> = RefCell::new(Arena {
            cursor: 0,
            buffer: vec![0u8; 0x10000],
            allocs: Vec::new(),
            deallocs: Vec::new(),
        });
    }

    unsafe extern "C" fn test_alloc(size: usize, align: usize) -> *mut u8 {
        assert_eq!(align, 1);
        ARENA.with(|arena| {
            let mut arena = arena.borrow_mut();
            let start = (arena.cursor + 15) & !15;
            assert!(start + size.max(1) <= arena.buffer.len());
            arena.cursor = start + size;
            arena.allocs.push(size);
            arena.buffer.as_mut_ptr().add(start)
        })
    }

    unsafe extern "C" fn test_dealloc(_ptr: *mut u8, size: usize, align: usize) {
        assert_eq!(align, 1);
        ARENA.with(|arena| arena.borrow_mut().deallocs.push(size));
    }

    fn arena_reset() {
        ARENA.with(|arena| {
            let mut arena = arena.borrow_mut();
            arena.cursor = 0;
            arena.allocs.clear();
            arena.deallocs.clear();
        });
    }

    fn arena_allocs() -> Vec<usize> {
        ARENA.with(|arena| arena.borrow().allocs.clone())
    }

    fn arena_deallocs() -> Vec<usize> {
        ARENA.with(|arena| arena.borrow().deallocs.clone())
    }

    struct ChatEntry {
        bytes: [u8; ENTRY_SIZE],
        text: Vec<u8>,
        name: Vec<u8>,
    }

    impl ChatEntry {
        fn new(line: &str, style: u8) -> Self {
            let text = line.as_bytes().to_vec();
            let name = b"oldname".to_vec();
            let mut bytes = [0u8; ENTRY_SIZE];
            let text_ptr = text.as_ptr() as u64;
            let name_ptr = name.as_ptr() as u64;
            bytes[TEXT_CAP..TEXT_CAP + 8].copy_from_slice(&(text.len() as u64).to_le_bytes());
            bytes[TEXT_PTR..TEXT_PTR + 8].copy_from_slice(&text_ptr.to_le_bytes());
            bytes[TEXT_LEN..TEXT_LEN + 8].copy_from_slice(&(text.len() as u64).to_le_bytes());
            bytes[NAME_CAP..NAME_CAP + 8].copy_from_slice(&(name.len() as u64).to_le_bytes());
            bytes[NAME_PTR..NAME_PTR + 8].copy_from_slice(&name_ptr.to_le_bytes());
            bytes[NAME_LEN..NAME_LEN + 8].copy_from_slice(&(name.len() as u64).to_le_bytes());
            bytes[STYLED_FLAG] = 0;
            bytes[STYLE] = style;
            ChatEntry { bytes, text, name }
        }

        fn read_string(&self, cap: usize) -> Vec<u8> {
            let cap_v = u64::from_le_bytes(self.bytes[cap..cap + 8].try_into().unwrap()) as usize;
            let ptr = u64::from_le_bytes(self.bytes[cap + 8..cap + 16].try_into().unwrap()) as usize;
            let len = u64::from_le_bytes(self.bytes[cap + 16..cap + 24].try_into().unwrap()) as usize;
            assert_eq!(cap_v, len);
            unsafe { std::slice::from_raw_parts(ptr as *const u8, len).to_vec() }
        }
    }

    fn run(line: &str, style: u8) -> (Vec<u8>, Vec<u8>, [u8; 3], Vec<usize>) {
        arena_reset();
        let mut entry = ChatEntry::new(line, style);
        let outcome = unsafe { apply(entry.bytes.as_mut_ptr(), test_alloc, test_dealloc) };
        assert_eq!(outcome, Outcome::Rewritten);
        let name = entry.read_string(NAME_CAP);
        let text = entry.read_string(TEXT_CAP);
        let selector = [entry.bytes[STYLED_FLAG], entry.bytes[STYLE], entry.bytes[ICON_SKIP]];
        (name, text, selector, arena_allocs())
    }

    #[test]
    fn gold_and_plain_prefix_the_yellow_name() {
        for style in [1u8, 0] {
            let (name, text, selector, allocs) = run("WireGuest \u{bb} hello from remote", style);
            assert_eq!(name, "\u{a7}eWireGuest".as_bytes(), "style {style}");
            assert_eq!(text, "\u{a7}eWireGuest\u{a7}8>> \u{a7}fhello from remote".as_bytes());
            assert_eq!(selector, [1, style, 0]);
            assert_eq!(allocs, [name.len(), text.len()]);
        }
    }

    #[test]
    fn pebble_style_keeps_the_from_name_plain_for_the_gradient() {
        let (name, text, selector, allocs) = run("CHEATS \u{bb} unknown cheat command: .s", 2);
        assert_eq!(name, b"CHEATS");
        assert_eq!(text, b"CHEATS\xc2\xa78>> \xc2\xa7funknown cheat command: .s");
        assert_eq!(selector, [1, 2, 0]);
        assert_eq!(allocs, [name.len(), text.len()]);
    }

    #[test]
    fn pebble_short_name_allocates_exactly() {
        let (name, text, selector, allocs) = run("A \u{bb} x", 2);
        assert_eq!(name, b"A");
        assert_eq!(text, b"A\xc2\xa78>> \xc2\xa7fx");
        assert_eq!(selector, [1, 2, 0]);
        assert_eq!(allocs, [1, text.len()]);
    }

    #[test]
    fn pebble_empty_text_is_a_clean_gradient_line() {
        let (name, text, selector, allocs) = run("Enjoy your time here :) \u{bb} ", 2);
        assert_eq!(name, b"Enjoy your time here :)");
        assert_eq!(text, b"Enjoy your time here :)");
        assert_eq!(selector, [1, 2, 0xFF]);
        assert_eq!(allocs, [name.len(), name.len()]);
    }

    #[test]
    fn sentinel_selects_the_palette_and_is_stripped() {
        let (name, text, selector, allocs) = run("\u{e000}3BlueGuest \u{bb} hello", 2);
        assert_eq!(name, b"BlueGuest");
        assert_eq!(text, b"BlueGuest\xc2\xa78>> \xc2\xa7fhello");
        assert_eq!(selector, [1, 3, 0]);
        assert_eq!(allocs, [name.len(), text.len()]);
    }

    #[test]
    fn sentinel_empty_text_keeps_the_palette_and_clean_line() {
        let (name, text, selector, _) = run("\u{e000}4Enjoy your time here :) \u{bb} ", 2);
        assert_eq!(name, b"Enjoy your time here :)");
        assert_eq!(text, b"Enjoy your time here :)");
        assert_eq!(selector, [1, 4, 0xFF]);
    }

    #[test]
    fn sentinel_outside_the_palette_range_is_kept() {
        let (name, _, selector, _) = run("\u{e000}7X \u{bb} y", 2);
        assert_eq!(name, "\u{e000}7X".as_bytes());
        assert_eq!(selector, [1, 2, 0]);
    }

    #[test]
    fn plain_line_without_the_separator_is_untouched() {
        arena_reset();
        let mut entry = ChatEntry::new("no separator here", 0);
        let before = entry.bytes;
        let outcome = unsafe { apply(entry.bytes.as_mut_ptr(), test_alloc, test_dealloc) };
        assert_eq!(outcome, Outcome::Untouched);
        assert_eq!(entry.bytes, before);
        assert!(arena_allocs().is_empty());
    }

    #[test]
    fn short_and_empty_lines_are_untouched() {
        for line in ["", "abc", "\u{c2}\u{bb}"] {
            arena_reset();
            let mut entry = ChatEntry::new(line, 0);
            let outcome = unsafe { apply(entry.bytes.as_mut_ptr(), test_alloc, test_dealloc) };
            assert_eq!(outcome, Outcome::Untouched, "{line:?}");
        }
    }

    #[test]
    fn empty_name_still_gets_the_prefixes() {
        let (name, text, selector, _) = run(" \u{bb} hello", 0);
        assert_eq!(name, "\u{a7}e".as_bytes());
        assert_eq!(text, "\u{a7}e\u{a7}8>> \u{a7}fhello".as_bytes());
        assert_eq!(selector, [1, 0, 0]);
    }

    #[test]
    fn long_strings_rewrite_fully() {
        let line = format!("LongName{} \u{bb} {}", "X".repeat(200), "y".repeat(600));
        let (name, text, selector, allocs) = run(&line, 1);
        assert_eq!(name, format!("\u{a7}eLongName{}", "X".repeat(200)).as_bytes());
        assert_eq!(text, format!("\u{a7}eLongName{}\u{a7}8>> \u{a7}f{}",
                                 "X".repeat(200), "y".repeat(600)).as_bytes());
        assert_eq!(selector, [1, 1, 0]);
        assert_eq!(allocs, [name.len(), text.len()]);
    }

    #[test]
    fn the_separator_is_the_first_occurrence() {
        let (name, text, _, _) = run("A \u{bb} B \u{bb} C", 0);
        assert_eq!(name, "\u{a7}eA".as_bytes());
        assert_eq!(text, "\u{a7}eA\u{a7}8>> \u{a7}fB \u{bb} C".as_bytes());
    }

    #[test]
    fn documented_2301_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2301), 0x38DD46);
        assert_eq!(rva(RESUME_VA_2301), 0x38DD4B);
        assert_eq!(IMAGE_BASE + 0x38DD46, HOOK_VA_2301);
        assert_eq!(HOOK_VA_2301 + ORIGINAL_2301.len(), RESUME_VA_2301);
        assert_eq!(ALLOC_2301, 0x141AE8C60);
        assert_eq!(DEALLOC_2301, 0x141AE8C70);
    }

    #[test]
    fn documented_2103_addresses_match_the_python_stub() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2103), 0x38EB06);
        assert_eq!(rva(RESUME_VA_2103), 0x38EB0B);
        assert_eq!(IMAGE_BASE + 0x38EB06, HOOK_VA_2103);
        assert_eq!(HOOK_VA_2103 + ORIGINAL_2103.len(), RESUME_VA_2103);
        assert_eq!(ALLOC_2103, 0x141AE7E30);
        assert_eq!(DEALLOC_2103, 0x141AE7E40);
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA_2801), 0x4344C6);
        assert_eq!(rva(RESUME_VA_2801), 0x4344CB);
        assert_eq!(IMAGE_BASE + 0x4344C6, HOOK_VA_2801);
        assert_eq!(HOOK_VA_2801 + ORIGINAL_2801.len(), RESUME_VA_2801);
        assert_eq!(ALLOC_2801, 0x14228F830);
        assert_eq!(DEALLOC_2801, 0x14228F840);
        assert_eq!(REALLOC_2801, 0x14228F850);
    }

    #[test]
    fn registry_describes_the_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].original, ORIGINAL);
        assert_eq!(hooks[0].entry, Entry::Call);
        assert_eq!(hooks[0].exclude_patches,
                   &[("styled-chat-format", "stub"),
                     ("styled-chat-format", "stub-extra"),
                     ("styled-chat-format", "hook")]);
    }
}
