//! glyph-probe: a read-only recording of the client's text layout (build 2301).
//!
//! A diagnostic, not a patch: three [`Entry::Call`] hooks on the game's glyph
//! pipeline write what the game does into one ring buffer that another
//! process reads through the `PEBBLE_GLYPH_PROBE_*` exports.  Nothing in the
//! game changes: every handler either makes the game's own call with the
//! game's own arguments or hands the call straight back.
//!
//! * `glyph_probe.gradient` - the gradient printer's per-character metrics
//!   call (`0x140c8d89f`, `call 0x140c874b0` inside `0x140c8cda0`).  The
//!   printer draws every character on its own and advances the pen by the
//!   record's `+0x18`; the handler makes that call itself and records the
//!   answer.
//! * `glyph_probe.drawer` - the string drawer's own metrics call
//!   (`0x140d2c310` inside `0x140d2bf10`): the plain-text path, the same
//!   record tagged differently.
//! * `glyph_probe.quad` - the glyph quad push (`0x140d2c4d0`, `call
//!   0x140d35950` inside the drawer): records the quad's pixel rectangle
//!   (`rdx` points at four `f32`: x0, y0, x1, y1) and the atlas page (`r9`),
//!   then jumps to the game's function with the stack intact.
//!
//! The metrics record is `{ atlas_x: u32 +0, atlas_y: u32 +4, w: u32 +8,
//! h: u32 +0xc, bearing: (f32, f32) +0x10, advance: f32 +0x18 }` (the cache
//! entry copied at `0x140c8756c`, written at `0x140c881a5`).  The handler
//! also stores the UI context's `+0x460` (the pen scale and minimum outline
//! width), `+0x470` (the drawer's slot-0 scale) and `+0x4d8` (pen units per
//! pixel), read relative to the font object (`ui + 0x48`).
//!
//! Every event carries one global sequence number, so a reader lines the
//! metrics of a character up with the quads drawn for it and measures the
//! gap between two glyphs in pixels.  The ring is free-running (16384
//! entries, about two frames of UI text); the reader polls it.

use core::cell::UnsafeCell;
use core::sync::atomic::{AtomicU32, AtomicU64, Ordering};

use crate::context::Context;
use crate::game;
use crate::{Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

pub const MOD_NAME: &str = "glyph_probe";

// -- the game (build 2301) ------------------------------------------------- //

/// The glyph-metrics function: `fn(out: *mut Record, font: *const Font,
/// slot: u8, cp: u32) -> *mut Record`.
pub const METRICS_FN_VA: usize = 0x140C874B0;
/// The glyph quad push: `fn(ui, &rect, &uv, page, &colour)`.
pub const QUAD_FN_VA: usize = 0x140D35950;

pub const GRADIENT_HOOK_ID: &str = "glyph_probe.gradient";
/// `call 0x140c874b0` - the gradient printer's measure (`0x140c8d89f`).
pub const GRADIENT_HOOK_VA: usize = 0x140C8D89F;
pub const GRADIENT_ORIGINAL: &[u8] = &[0xE8, 0x0C, 0x9C, 0xFF, 0xFF];

pub const DRAWER_HOOK_ID: &str = "glyph_probe.drawer";
/// `call 0x140c874b0` - the drawer's measure (`0x140d2c310`).
pub const DRAWER_HOOK_VA: usize = 0x140D2C310;
pub const DRAWER_ORIGINAL: &[u8] = &[0xE8, 0x9B, 0xB1, 0xF5, 0xFF];

pub const QUAD_HOOK_ID: &str = "glyph_probe.quad";
/// `call 0x140d35950` - the drawer's quad push (`0x140d2c4d0`).
pub const QUAD_HOOK_VA: usize = 0x140D2C4D0;
pub const QUAD_ORIGINAL: &[u8] = &[0xE8, 0x7B, 0x94, 0x00, 0x00];

/// Offsets inside the metrics record.
pub const REC_W: usize = 0x08;
pub const REC_H: usize = 0x0C;
pub const REC_BEARING_X: usize = 0x10;
pub const REC_BEARING_Y: usize = 0x14;
pub const REC_ADVANCE: usize = 0x18;
/// The font object inside the UI context (`lea rdx,[rsi+0x48]`).
pub const UI_FONT: usize = 0x48;
/// UI-context floats read next to the font object.
pub const UI_460: usize = 0x460;
pub const UI_470: usize = 0x470;
pub const UI_4D8: usize = 0x4D8;

// -- the ring -------------------------------------------------------------- //

/// Events: 16384 x 32 bytes, about two frames of UI text.
pub const RING_ENTRIES: usize = 16384;
pub const RING_VERSION: u32 = 1;

pub const TAG_GRADIENT: u32 = 1;
pub const TAG_DRAWER: u32 = 2;
pub const TAG_QUAD: u32 = 3;

/// One recorded event, 32 bytes.  `seq` is written last and is the only
/// validity mark; a reader accepts an entry when [`entry_is_live`] holds.
///
/// The kind sits in the top byte of `a` ([`TAG_GRADIENT`], [`TAG_DRAWER`] or
/// [`TAG_QUAD`]; code points and atlas pages stay below 2^24).  Metrics: `a`
/// = code point, `b` = advance bits, `c` = `w | h << 16`, `d` = bearing-x
/// bits, `e` = bearing-y bits, `f` = the font slot.  Quad: `a` = atlas page,
/// `b..e` = x0, y0, x1, y1 bits, `f` = 0.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ProbeEntry {
    pub seq: u64,
    pub a: u32,
    pub b: u32,
    pub c: u32,
    pub d: u32,
    pub e: u32,
    pub f: u32,
}

impl ProbeEntry {
    const EMPTY: ProbeEntry = ProbeEntry { seq: 0, a: 0, b: 0, c: 0, d: 0, e: 0, f: 0 };

    /// The kind of a recorded event.
    #[inline]
    pub const fn tag(&self) -> u32 {
        self.a >> 24
    }
}

struct Ring(UnsafeCell<[ProbeEntry; RING_ENTRIES]>);
unsafe impl Sync for Ring {}
static RING: Ring = Ring(UnsafeCell::new([ProbeEntry::EMPTY; RING_ENTRIES]));

/// Total events ever pushed; the ring index is `head & (RING_ENTRIES - 1)`.
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_HEAD: AtomicU64 = AtomicU64::new(0);
/// A raw pointer that may sit in a `static` (the ring is only ever read
/// through it).
#[repr(C)]
pub struct Ptr(pub *const ProbeEntry);
unsafe impl Sync for Ptr {}

/// The address of the first entry of the ring (exported for a live reader:
/// the `u64` at the export).
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_RING: Ptr = Ptr(core::ptr::addr_of!(RING) as *const ProbeEntry);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_ENTRIES: AtomicU64 = AtomicU64::new(RING_ENTRIES as u64);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_VERSION: AtomicU64 = AtomicU64::new(RING_VERSION as u64);

// -- what the last metrics call saw (readable from another process) -------- //

/// Calls through `glyph_probe.gradient` / `.drawer` / `.quad`.
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_GRADIENT_CALLS: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_DRAWER_CALLS: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_QUAD_CALLS: AtomicU64 = AtomicU64::new(0);
/// The last gradient-path metrics: the font pointer and the UI floats.
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_GRADIENT_FONT: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_GRADIENT_460: AtomicU32 = AtomicU32::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_GRADIENT_470: AtomicU32 = AtomicU32::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_GRADIENT_4D8: AtomicU32 = AtomicU32::new(0);
/// The last drawer-path metrics: the same four values.
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_DRAWER_FONT: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_DRAWER_460: AtomicU32 = AtomicU32::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_DRAWER_470: AtomicU32 = AtomicU32::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_DRAWER_4D8: AtomicU32 = AtomicU32::new(0);

// -- the pinned addresses, exported for the native check ------------------- //

#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_METRICS_VA_2301: AtomicU64 = AtomicU64::new(METRICS_FN_VA as u64);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_QUAD_VA_2301: AtomicU64 = AtomicU64::new(QUAD_FN_VA as u64);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_GRADIENT_HOOK_VA_2301: AtomicU64 = AtomicU64::new(GRADIENT_HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_DRAWER_HOOK_VA_2301: AtomicU64 = AtomicU64::new(DRAWER_HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_QUAD_HOOK_VA_2301: AtomicU64 = AtomicU64::new(QUAD_HOOK_VA as u64);

/// The game's function each `ACTION_CALL_ORIGINAL` jumps to.
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_ORIGINAL_GRADIENT: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_ORIGINAL_DRAWER: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_GLYPH_PROBE_ORIGINAL_QUAD: AtomicU64 = AtomicU64::new(0);

// -- recording ------------------------------------------------------------- //

/// Append one event; `seq` goes last so a reader can tell a complete entry
/// from one being written (x86-64 stores are not reordered with stores).
#[inline]
fn push(tag: u32, a: u32, b: u32, c: u32, d: u32, e: u32, f: u32) {
    let index = PEBBLE_GLYPH_PROBE_HEAD.fetch_add(1, Ordering::Relaxed);
    let entry = unsafe { core::ptr::addr_of_mut!((*RING.0.get())[index as usize & (RING_ENTRIES - 1)]) };
    unsafe {
        core::ptr::addr_of_mut!((*entry).a).write((tag << 24) | (a & 0x00FF_FFFF));
        core::ptr::addr_of_mut!((*entry).b).write(b);
        core::ptr::addr_of_mut!((*entry).c).write(c);
        core::ptr::addr_of_mut!((*entry).d).write(d);
        core::ptr::addr_of_mut!((*entry).e).write(e);
        core::ptr::addr_of_mut!((*entry).f).write(f);
        core::ptr::addr_of_mut!((*entry).seq).write(index.wrapping_add(1));
    }
}

/// `w` and `h` of a metrics record in one field: both are small bitmap
/// sizes (the atlas is 1024 px, `0x142dc2728 = 1/1024`).
#[inline]
pub const fn pack_size(w: u32, h: u32) -> u32 {
    (w & 0xFFFF) | (h << 16)
}

/// Copy the record the metrics function wrote into the ring.
///
/// # Safety
/// `out` must point at the 0x20-byte record the game just wrote; `font` may
/// be null (then the UI floats are not read).
pub unsafe fn record_metrics(kind: u32, slot: u32, cp: u32, out: *const u8, font: *const u8) {
    let read_u32 = |offset: usize| (out.add(offset) as *const u32).read_unaligned();
    push(kind, cp, read_u32(REC_ADVANCE),
         pack_size(read_u32(REC_W), read_u32(REC_H)),
         read_u32(REC_BEARING_X), read_u32(REC_BEARING_Y), slot);
    let font_address = font as usize;
    if font_address < 0x1_0000 {
        return;
    }
    let ui = font_address - UI_FONT;
    let f460 = ((ui + UI_460) as *const u32).read_unaligned();
    let f470 = ((ui + UI_470) as *const u32).read_unaligned();
    let f4d8 = ((ui + UI_4D8) as *const u32).read_unaligned();
    match kind {
        TAG_GRADIENT => {
            PEBBLE_GLYPH_PROBE_GRADIENT_FONT.store(font_address as u64, Ordering::Relaxed);
            PEBBLE_GLYPH_PROBE_GRADIENT_460.store(f460, Ordering::Relaxed);
            PEBBLE_GLYPH_PROBE_GRADIENT_470.store(f470, Ordering::Relaxed);
            PEBBLE_GLYPH_PROBE_GRADIENT_4D8.store(f4d8, Ordering::Relaxed);
        }
        TAG_DRAWER => {
            PEBBLE_GLYPH_PROBE_DRAWER_FONT.store(font_address as u64, Ordering::Relaxed);
            PEBBLE_GLYPH_PROBE_DRAWER_460.store(f460, Ordering::Relaxed);
            PEBBLE_GLYPH_PROBE_DRAWER_470.store(f470, Ordering::Relaxed);
            PEBBLE_GLYPH_PROBE_DRAWER_4D8.store(f4d8, Ordering::Relaxed);
        }
        _ => {}
    }
}

type MetricsFn = unsafe extern "C" fn(out: *mut u8, font: *const u8, slot: u8, cp: u32) -> *mut u8;

/// Shared body of the two metrics handlers: make the game's call, record
/// its answer, answer the hooked site with the game's return value.
///
/// # Safety
/// `ctx` must point at the trampoline's [`Context`] for a hooked `call` of
/// [`METRICS_FN_VA`] with `rcx` = record, `rdx` = font, `r8` = slot,
/// `r9` = code point.
unsafe fn metrics(ctx: *mut Context, kind: u32, slot_static: &AtomicU64, calls: &AtomicU64) -> u32 {
    let base = game::module_base();
    if base == 0 {
        return ACTION_RETURN;
    }
    let address = (base + game::rva(METRICS_FN_VA)) as u64;
    slot_static.store(address, Ordering::Relaxed);
    let out = (*ctx).rcx as *mut u8;
    let font = (*ctx).rdx as *const u8;
    let slot = ((*ctx).r8 & 0xFF) as u8;
    let cp = (*ctx).r9 as u32;
    let metrics_fn: MetricsFn = core::mem::transmute(address as usize);
    let returned = metrics_fn(out, font, slot, cp);
    let _ = calls.fetch_add(1, Ordering::Relaxed);
    record_metrics(kind, slot as u32, cp, out, font);
    (*ctx).rax = returned as u64;
    ACTION_RETURN
}

// -- handlers -------------------------------------------------------------- //

/// Trampoline handler for `glyph_probe.gradient`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_glyph_probe_gradient(ctx: *mut Context, _rsi: *mut u8) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    metrics(ctx, TAG_GRADIENT, &PEBBLE_GLYPH_PROBE_ORIGINAL_GRADIENT, &PEBBLE_GLYPH_PROBE_GRADIENT_CALLS)
}

/// Trampoline handler for `glyph_probe.drawer`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_glyph_probe_drawer(ctx: *mut Context, _rsi: *mut u8) -> u32 {
    if ctx.is_null() {
        return ACTION_RETURN;
    }
    metrics(ctx, TAG_DRAWER, &PEBBLE_GLYPH_PROBE_ORIGINAL_DRAWER, &PEBBLE_GLYPH_PROBE_DRAWER_CALLS)
}

/// Trampoline handler for `glyph_probe.quad`: records the rectangle and
/// hands the call to the game untouched.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_glyph_probe_quad(ctx: *mut Context, _rsi: *mut u8) -> u32 {
    let base = game::module_base();
    if base == 0 {
        return ACTION_RETURN;
    }
    PEBBLE_GLYPH_PROBE_ORIGINAL_QUAD.store((base + game::rva(QUAD_FN_VA)) as u64, Ordering::Relaxed);
    let _ = PEBBLE_GLYPH_PROBE_QUAD_CALLS.fetch_add(1, Ordering::Relaxed);
    let rect = (*ctx).rdx as *const u32;
    if rect as usize >= 0x1_0000 {
        let x0 = rect.read_unaligned();
        let y0 = rect.add(1).read_unaligned();
        let x1 = rect.add(2).read_unaligned();
        let y1 = rect.add(3).read_unaligned();
        push(TAG_QUAD, (*ctx).r9 as u32, x0, y0, x1, y1, 0);
    }
    ACTION_CALL_ORIGINAL
}

extern "C" {
    fn pebble_tramp_glyph_probe_gradient();
    fn pebble_tramp_glyph_probe_drawer();
    fn pebble_tramp_glyph_probe_quad();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_GLYPH_PROBE_GRADIENT: unsafe extern "C" fn() = pebble_tramp_glyph_probe_gradient;
/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_GLYPH_PROBE_DRAWER: unsafe extern "C" fn() = pebble_tramp_glyph_probe_drawer;
/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_GLYPH_PROBE_QUAD: unsafe extern "C" fn() = pebble_tramp_glyph_probe_quad;

crate::pebble_trampoline!(
    pebble_tramp_glyph_probe_gradient,
    pebble_handler_glyph_probe_gradient,
    PEBBLE_GLYPH_PROBE_ORIGINAL_GRADIENT
);
crate::pebble_trampoline!(
    pebble_tramp_glyph_probe_drawer,
    pebble_handler_glyph_probe_drawer,
    PEBBLE_GLYPH_PROBE_ORIGINAL_DRAWER
);
crate::pebble_trampoline!(
    pebble_tramp_glyph_probe_quad,
    pebble_handler_glyph_probe_quad,
    PEBBLE_GLYPH_PROBE_ORIGINAL_QUAD
);

// -- test seams ------------------------------------------------------------ //

/// Start the sequence over (the ring keeps its old bytes; `seq` marks them).
#[no_mangle]
pub extern "C" fn pebble_test_glyph_probe_reset() {
    PEBBLE_GLYPH_PROBE_HEAD.store(0, Ordering::SeqCst);
}

/// Push a metrics event exactly as the handlers do, without the game.
#[no_mangle]
pub extern "C" fn pebble_test_glyph_probe_metrics(kind: u32, slot: u32, cp: u32, adv: u32,
                                                  w: u32, h: u32, bx: u32, by: u32) {
    push(kind, cp, adv, pack_size(w, h), bx, by, slot);
}

/// Push a quad event exactly as the handler does, without the game.
#[no_mangle]
pub extern "C" fn pebble_test_glyph_probe_quad(page: u32, x0: u32, y0: u32, x1: u32, y1: u32) {
    push(TAG_QUAD, page, x0, y0, x1, y1, 0);
}

/// Copy entry `index` of the ring to `out`; 1 when the entry is complete
/// and inside the live window (`seq != 0`, `(seq - 1) & mask == index`,
/// `head - RING_ENTRIES < seq <= head`), else 0.
///
/// # Safety
/// `out` must point at a writable [`ProbeEntry`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_glyph_probe_read(index: u64, out: *mut ProbeEntry) -> u32 {
    if out.is_null() || index >= RING_ENTRIES as u64 {
        return 0;
    }
    let entry = &(*RING.0.get())[index as usize];
    out.write(*entry);
    let head = PEBBLE_GLYPH_PROBE_HEAD.load(Ordering::SeqCst);
    u32::from(entry_is_live(entry.seq, index, head))
}

/// An entry is complete and live when `seq != 0`, `(seq - 1) & mask` is its
/// slot and `head - RING_ENTRIES < seq <= head` - the rule a reader in
/// another process applies, kept here as the one place it is written down.
#[inline]
pub const fn entry_is_live(seq: u64, index: u64, head: u64) -> bool {
    seq != 0
        && (seq - 1) & (RING_ENTRIES as u64 - 1) == index
        && seq <= head
        && seq + RING_ENTRIES as u64 > head
}

/// The ring geometry: `[entries, version, head]`.
#[no_mangle]
pub extern "C" fn pebble_test_glyph_probe_info(out: *mut u64) {
    if out.is_null() {
        return;
    }
    unsafe {
        out.write(RING_ENTRIES as u64);
        out.add(1).write(RING_VERSION as u64);
        out.add(2).write(PEBBLE_GLYPH_PROBE_HEAD.load(Ordering::SeqCst));
    }
}

/// The pinned addresses as the DLL holds them: `[metrics_fn, quad_fn,
/// gradient_hook, drawer_hook, quad_hook]`.
#[no_mangle]
pub extern "C" fn pebble_test_glyph_probe_addresses(out: *mut u64) {
    if out.is_null() {
        return;
    }
    let values = [PEBBLE_GLYPH_PROBE_METRICS_VA_2301.load(Ordering::Relaxed),
                  PEBBLE_GLYPH_PROBE_QUAD_VA_2301.load(Ordering::Relaxed),
                  PEBBLE_GLYPH_PROBE_GRADIENT_HOOK_VA_2301.load(Ordering::Relaxed),
                  PEBBLE_GLYPH_PROBE_DRAWER_HOOK_VA_2301.load(Ordering::Relaxed),
                  PEBBLE_GLYPH_PROBE_QUAD_HOOK_VA_2301.load(Ordering::Relaxed)];
    unsafe { core::ptr::copy_nonoverlapping(values.as_ptr(), out, values.len()) };
}

pub fn registry() -> Vec<Hook> {
    vec![
        Hook {
            id: GRADIENT_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: GRADIENT_HOOK_VA,
            original: GRADIENT_ORIGINAL,
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_GLYPH_PROBE_GRADIENT",
            exclude_patches: &[],
        },
        Hook {
            id: DRAWER_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: DRAWER_HOOK_VA,
            original: DRAWER_ORIGINAL,
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_GLYPH_PROBE_DRAWER",
            exclude_patches: &[],
        },
        Hook {
            id: QUAD_HOOK_ID,
            mod_name: MOD_NAME,
            hook_va: QUAD_HOOK_VA,
            original: QUAD_ORIGINAL,
            entry: Entry::Call,
            trampoline_export: "PEBBLE_TRAMP_GLYPH_PROBE_QUAD",
            exclude_patches: &[],
        },
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn entry_is_32_bytes_and_the_ring_is_one_power_of_two() {
        assert_eq!(core::mem::size_of::<ProbeEntry>(), 32);
        assert!(RING_ENTRIES.is_power_of_two());
        assert_eq!(core::mem::size_of::<[ProbeEntry; RING_ENTRIES]>(), RING_ENTRIES * 32);
    }

    #[test]
    fn size_packs_the_bitmap_width_and_height() {
        assert_eq!(pack_size(4, 9), 0x9_0004);
        assert_eq!(pack_size(4, 9) & 0xFFFF, 4);
        assert_eq!(pack_size(4, 9) >> 16, 9);
        assert_eq!(pack_size(0x10005, 0), 5, "the width is cut to 16 bits");
    }

    #[test]
    fn recorded_events_keep_their_order_across_the_wrap() {
        static LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());
        let _guard = LOCK.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        pebble_test_glyph_probe_reset();
        pebble_test_glyph_probe_metrics(TAG_GRADIENT, 0, 0x3A, 1, 2, 3, 4, 5);
        pebble_test_glyph_probe_quad(0xFFFE, 6, 7, 8, 9);
        let mut info = [0u64; 3];
        pebble_test_glyph_probe_info(info.as_mut_ptr());
        assert_eq!(info, [RING_ENTRIES as u64, RING_VERSION as u64, 2]);
        let mut first = ProbeEntry::EMPTY;
        let mut second = ProbeEntry::EMPTY;
        let mut beyond = ProbeEntry::EMPTY;
        assert_eq!(unsafe { pebble_test_glyph_probe_read(0, &mut first) }, 1);
        assert_eq!(unsafe { pebble_test_glyph_probe_read(1, &mut second) }, 1);
        assert_eq!(unsafe { pebble_test_glyph_probe_read(2, &mut beyond) }, 0);
        assert_eq!(first, ProbeEntry { seq: 1, a: 0x0100_003A, b: 1, c: 0x3_0002, d: 4, e: 5, f: 0 });
        assert_eq!(second, ProbeEntry { seq: 2, a: 0x0300_FFFE, b: 6, c: 7, d: 8, e: 9, f: 0 });
        assert_eq!(first.tag(), TAG_GRADIENT);
        assert_eq!(second.tag(), TAG_QUAD);
        assert_eq!(second.a & 0x00FF_FFFF, 0xFFFE, "the page");
    }

    #[test]
    fn a_wrapped_entry_expires_by_its_sequence_number() {
        static LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());
        let _guard = LOCK.lock().unwrap_or_else(|poisoned| poisoned.into_inner());
        assert!(entry_is_live(1, 0, 1));
        assert!(!entry_is_live(0, 0, 1), "never written");
        assert!(!entry_is_live(2, 0, 2), "another slot's entry");
        assert!(!entry_is_live(1, 0, RING_ENTRIES as u64 + 1), "overwritten");
        assert!(entry_is_live(2, 1, RING_ENTRIES as u64 + 1), "the oldest live one");
        assert!(entry_is_live(RING_ENTRIES as u64 + 1, 0, RING_ENTRIES as u64 + 1), "the newest");
        assert!(!entry_is_live(RING_ENTRIES as u64 + 2, 1, RING_ENTRIES as u64 + 1), "not yet written");
    }

    #[test]
    fn registry_pins_the_three_calls() {
        let hooks = registry();
        let ids: Vec<&str> = hooks.iter().map(|hook| hook.id).collect();
        assert_eq!(ids, [GRADIENT_HOOK_ID, DRAWER_HOOK_ID, QUAD_HOOK_ID]);
        for hook in &hooks {
            assert_eq!(hook.original.len(), 5);
            assert_eq!(hook.original[0], 0xE8, "{} is not a call", hook.id);
            assert!(matches!(hook.entry, Entry::Call));
        }
    }
}
