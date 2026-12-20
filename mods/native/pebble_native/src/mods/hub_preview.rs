//! hub-preview: make a Hall portal preview show OUR Hub instead of the
//! client's baked-in Hall template.
//!
//! ## Why
//!
//! A portal whose destination is `{"kind":"hall"}` is previewed from the
//! client's own Hall world: the preview never asks the server for cells
//! (`peek_realm` is not sent for Hall-kind destinations), so the official Hall
//! base template is drawn.  Our Hub is the *server-provided* Hall base
//! snapshot (675,629 cells, `_re/state/hall_cells_hub_terraform_fit.txt`), and
//! it is an overlay ON TOP of that template - which is why joining `.hub`
//! shows our map but peeking at it from a Home portal shows the template.
//!
//! ## How
//!
//! The preview is built by `src/multiplayer/portal_preview.rs`
//! (`sub_140196e40` in the 1602 build, range `0x140196E40..0x140199C64`).
//! It works on 16x16x16 **sections**, not individual blocks: for every section
//! it wants to draw it calls the world's section accessors
//!
//! * `sub_1400f1180(world, x_chunk, z_chunk)` - is a section column loaded,
//! * `sub_1417009f0(world, &section_pos)` - the 32-byte section record.
//!
//! A section record is `{u8 kind, u16 state @2, u16 *blocks @8}`: `kind == 0`
//! means the whole section is the uniform `state`, otherwise `blocks` points
//! at 4096 `u16` block states indexed `(x&15) | ((z&15) << 4) | ((y&15) << 8)`.
//! The world itself stores sections as `(z_chunk * 8 + x_chunk) * 8 + y_chunk`.
//!
//! This mod hooks the five world reads in the preview function (call-site
//! hooks, so nothing else in the client ever sees the override) and answers
//! them from OUR Hub's cells, embedded in the DLL by
//! `_re/export_hub_preview_cells.py` (RLE runs of sorted cell keys, 115 KB).
//! The real Hall is untouched: `/hall` is reached through the explicit
//! command, its world build never runs the preview function, and these hooks
//! only replace the five calls inside it.
//!
//! Covered region: every section with `y_chunk >= 3` (our cells start at
//! `y = 48`) in the 8x8 horizontal chunk grid; anything outside falls back to
//! the client's template via `ACTION_CALL_ORIGINAL`.

use core::sync::atomic::{AtomicU64, AtomicU8, Ordering};

use crate::context::Context;
use crate::game;
use crate::{Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

pub const MOD_NAME: &str = "hub-preview";

/// The portal preview function (`src/multiplayer/portal_preview.rs:121`).
pub const PREVIEW_START: usize = 0x140196E40;
pub const PREVIEW_END: usize = 0x140199C64;

/// `call 0x1400f1180` - counts loaded section columns (budget check).
pub const HOOK_SECTION_COUNT: usize = 0x1401976D2;
/// `call 0x1400f1180` - column check before the block lookup.
pub const HOOK_SECTION_DRAW: usize = 0x140197A73;
/// `call 0x1417009f0` - section record lookup for the drawn blocks.
pub const HOOK_SECTION_BLOCK: usize = 0x140197ACB;
/// `call 0x1400f1180` - fog distance, near probe.
pub const HOOK_SECTION_FOG_NEAR: usize = 0x14019834D;
/// `call 0x1400f1180` - fog distance, far probe.
pub const HOOK_SECTION_FOG_FAR: usize = 0x14019840C;

/// `sub_1400f1180`: `(world, x_chunk, z_chunk) -> u8` column presence.
pub const WORLD_COLUMN_RVA: usize = 0x00F1180;
/// `sub_1417009f0`: `(world, &section_pos) -> *const SectionRecord`.
pub const WORLD_SECTION_RVA: usize = 0x17009F0;

/// Horizontal size in 16-block chunks of the Hall world (128 blocks).
pub const HALL_CHUNKS: i32 = 8;
/// Sections in the Hall world (8 x 8 x 8).
pub const SECTIONS: usize = 512;
/// Blocks in one section.
pub const SECTION_CELLS: usize = 4096;
/// Our Hub cells start at y = 48, so sections below this fall back.
pub const COVERED_SECTION_Y: i32 = 3;

/// The client's 32-byte section record (see `World::block_state_at`).
#[repr(C)]
#[derive(Clone, Copy)]
pub struct SectionRecord {
    /// 0: uniform section, state at `state`. Non-zero: `blocks` is valid.
    pub kind: u8,
    pub _pad0: u8,
    pub state: u16,
    pub _pad1: u32,
    /// 4096 block states for non-uniform sections.
    pub blocks: *const u16,
    pub _pad2: [u64; 2],
}

impl SectionRecord {
    const EMPTY: SectionRecord = SectionRecord {
        kind: 0,
        _pad0: 0,
        state: 0,
        _pad1: 0,
        blocks: core::ptr::null(),
        _pad2: [0; 2],
    };
}

/// One presence byte per section column.
pub const COLUMNS_COUNT: usize = (HALL_CHUNKS * HALL_CHUNKS) as usize;

// 4 MiB of block states, zero-initialised (BSS), filled once from the blob.
static mut BLOCKS: [u16; SECTIONS * SECTION_CELLS] = [0; SECTIONS * SECTION_CELLS];
static mut RECORDS: [SectionRecord; SECTIONS] = [SectionRecord::EMPTY; SECTIONS];
static mut COLUMNS: [u8; COLUMNS_COUNT] = [0; COLUMNS_COUNT];

/// 0 = uninitialised, 1 = initialising, 2 = ready, 3 = failed.
static INIT: AtomicU8 = AtomicU8::new(0);

/// RLE table exported by `_re/export_hub_preview_cells.py`: magic `HUBP`,
/// `u16 version`, `u32 cell_count`, `u32 run_count`, then
/// `varint delta_key, varint run_length, u16 state` per run.
pub static TABLE: &[u8] = include_bytes!("hub_preview_cells.bin");

const TABLE_MAGIC: &[u8; 4] = b"HUBP";
const TABLE_HEADER: usize = 14;

fn read_varint(data: &[u8], offset: &mut usize) -> Option<u32> {
    let mut value = 0u32;
    let mut shift = 0;
    loop {
        let byte = *data.get(*offset)?;
        *offset += 1;
        value |= ((byte & 0x7F) as u32) << shift;
        if byte & 0x80 == 0 {
            return Some(value);
        }
        shift += 7;
        if shift > 35 {
            return None;
        }
    }
}

/// Section index in the world's storage: `(z_chunk * 8 + x_chunk) * 8 + y_chunk`.
#[inline]
pub fn section_index(x_chunk: i32, y_chunk: i32, z_chunk: i32) -> Option<usize> {
    if !(0..HALL_CHUNKS).contains(&x_chunk)
        || !(0..HALL_CHUNKS).contains(&y_chunk)
        || !(0..HALL_CHUNKS).contains(&z_chunk)
    {
        return None;
    }
    Some(((z_chunk * HALL_CHUNKS + x_chunk) * HALL_CHUNKS + y_chunk) as usize)
}

/// Column index used by `sub_1400f1180`: `z_chunk * 8 + x_chunk`.
#[inline]
pub fn column_index(x_chunk: i32, z_chunk: i32) -> Option<usize> {
    if !(0..HALL_CHUNKS).contains(&x_chunk) || !(0..HALL_CHUNKS).contains(&z_chunk) {
        return None;
    }
    Some((z_chunk * HALL_CHUNKS + x_chunk) as usize)
}

/// Block state slot inside a section: `(x&15) | ((z&15) << 4) | ((y&15) << 8)`.
#[inline]
pub fn section_slot(x: i32, y: i32, z: i32) -> usize {
    ((x & 15) | ((z & 15) << 4) | ((y & 15) << 8)) as usize
}

/// Fill [`BLOCKS`], [`RECORDS`] and [`COLUMNS`] from [`TABLE`]. Returns false
/// when the blob is malformed (nothing is trusted then).
fn build_tables() -> bool {
    let data = TABLE;
    let cells: u32;
    let runs: u32;
    {
        if data.len() < TABLE_HEADER || &data[..4] != TABLE_MAGIC {
            return false;
        }
        let version = u16::from_le_bytes([data[4], data[5]]);
        if version != 1 {
            return false;
        }
        cells = u32::from_le_bytes([data[6], data[7], data[8], data[9]]);
        runs = u32::from_le_bytes([data[10], data[11], data[12], data[13]]);
    }
    // SAFETY: single initialiser (INIT), no other thread reads these tables
    // before INIT == 2; the arrays are fixed-size statics.
    unsafe {
        let blocks = core::ptr::addr_of_mut!(BLOCKS).cast::<u16>();
        let records = core::ptr::addr_of_mut!(RECORDS).cast::<SectionRecord>();
        let columns = core::ptr::addr_of_mut!(COLUMNS).cast::<u8>();
        let mut offset = TABLE_HEADER;
        let mut key = 0u32;
        let mut decoded = 0u32;
        for _ in 0..runs {
            let Some(delta) = read_varint(data, &mut offset) else { return false };
            let Some(length) = read_varint(data, &mut offset) else { return false };
            if offset + 2 > data.len() || length == 0 {
                return false;
            }
            let state = u16::from_le_bytes([data[offset], data[offset + 1]]);
            offset += 2;
            key = match key.checked_add(delta) {
                Some(key) => key,
                None => return false,
            };
            for _ in 0..length {
                let x = (key & 0x7F) as i32;
                let y = ((key >> 7) & 0x7F) as i32;
                let z = ((key >> 14) & 0x7F) as i32;
                let Some(section) = section_index(x >> 4, y >> 4, z >> 4) else { return false };
                let Some(column) = column_index(x >> 4, z >> 4) else { return false };
                *blocks.add(section * SECTION_CELLS + section_slot(x, y, z)) = state;
                *columns.add(column) = 1;
                decoded += 1;
                key += 1;
            }
        }
        if decoded != cells {
            return false;
        }
        for section in 0..SECTIONS {
            let base = blocks.add(section * SECTION_CELLS);
            let mut any = false;
            for slot in 0..SECTION_CELLS {
                if *base.add(slot) != 0 {
                    any = true;
                    break;
                }
            }
            *records.add(section) = if any {
                SectionRecord { kind: 1, blocks: base as *const u16, ..SectionRecord::EMPTY }
            } else {
                SectionRecord::EMPTY
            };
        }
    }
    true
}

/// True when the embedded table is decoded and ready.
fn ensure_init() -> bool {
    match INIT.load(Ordering::Acquire) {
        2 => true,
        1 => {
            while INIT.load(Ordering::Acquire) == 1 {
                core::hint::spin_loop();
            }
            INIT.load(Ordering::Acquire) == 2
        }
        _ => {
            if INIT
                .compare_exchange(0, 1, Ordering::AcqRel, Ordering::Acquire)
                .is_ok()
            {
                let ready = build_tables();
                INIT.store(if ready { 2 } else { 3 }, Ordering::Release);
                ready
            } else {
                ensure_init()
            }
        }
    }
}

/// Decide the block-state record for one preview section lookup.
///
/// `Some(record)` means answer with it, `None` means call the original.
///
/// # Safety
/// `pos` must be null or point to three `i32` section coordinates.
pub unsafe fn decide_section_record(pos: *const i32) -> Option<*const SectionRecord> {
    if pos.is_null() || !ensure_init() {
        return None;
    }
    let x = core::ptr::read_unaligned(pos);
    let y = core::ptr::read_unaligned(pos.add(1));
    let z = core::ptr::read_unaligned(pos.add(2));
    if y < COVERED_SECTION_Y {
        return None;
    }
    let section = section_index(x, y, z)?;
    // SAFETY: RECORDS is fully initialised once ensure_init() returned true.
    Some(core::ptr::addr_of!(RECORDS[section]))
}

/// Decide a section-column presence answer (`sub_1400f1180`).
///
/// `Some(0/1)` means answer with it, `None` means call the original.
pub fn decide_column(x_chunk: i32, z_chunk: i32) -> Option<u8> {
    if !ensure_init() {
        return None;
    }
    let column = column_index(x_chunk, z_chunk)?;
    // SAFETY: COLUMNS is fully initialised once ensure_init() returned true.
    Some(unsafe { *core::ptr::addr_of!(COLUMNS[column]) })
}

/// Lazily resolve an original function address from its documented RVA.
fn resolve_original(slot: &AtomicU64, rva: usize) -> usize {
    let cached = slot.load(Ordering::Relaxed) as usize;
    if cached != 0 {
        return cached;
    }
    let base = game::module_base();
    if base == 0 {
        return 0;
    }
    let resolved = base + rva;
    slot.store(resolved as u64, Ordering::Relaxed);
    resolved
}

/// Shared body of the four `sub_1400f1180` call-site handlers.
///
/// # Safety
/// `ctx` must be null or the trampoline's register context.
unsafe fn column_handler(ctx: *mut Context, slot: &AtomicU64) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    let x = (*ctx).rdx as i32;
    let z = (*ctx).r8 as i32;
    if let Some(present) = decide_column(x, z) {
        (*ctx).rax = present as u64;
        return ACTION_RETURN;
    }
    if resolve_original(slot, WORLD_COLUMN_RVA) == 0 {
        (*ctx).rax = 0;
        return ACTION_RETURN;
    }
    ACTION_CALL_ORIGINAL
}

/// `call 0x1400f1180` at `HOOK_SECTION_COUNT`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_preview_section_count(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    column_handler(ctx, &PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_COUNT)
}

/// `call 0x1400f1180` at `HOOK_SECTION_DRAW`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_preview_section_draw(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    column_handler(ctx, &PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_DRAW)
}

/// `call 0x1400f1180` at `HOOK_SECTION_FOG_NEAR`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_preview_section_fog_near(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    column_handler(ctx, &PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_FOG_NEAR)
}

/// `call 0x1400f1180` at `HOOK_SECTION_FOG_FAR`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_preview_section_fog_far(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    column_handler(ctx, &PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_FOG_FAR)
}

/// `call 0x1417009f0` at `HOOK_SECTION_BLOCK`.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_hub_preview_section_block(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    if let Some(record) = decide_section_record((*ctx).rdx as *const i32) {
        (*ctx).rax = record as u64;
        return ACTION_RETURN;
    }
    if resolve_original(&PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_BLOCK, WORLD_SECTION_RVA) == 0 {
        (*ctx).rax = 0;
        return ACTION_RETURN;
    }
    ACTION_CALL_ORIGINAL
}

// Original-function slots, one per trampoline (each trampoline tail-jumps to
// its own slot).
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_COUNT: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_DRAW: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_BLOCK: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_FOG_NEAR: AtomicU64 = AtomicU64::new(0);
#[no_mangle]
pub static PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_FOG_FAR: AtomicU64 = AtomicU64::new(0);

extern "C" {
    fn pebble_tramp_hub_preview_section_count();
    fn pebble_tramp_hub_preview_section_draw();
    fn pebble_tramp_hub_preview_section_block();
    fn pebble_tramp_hub_preview_section_fog_near();
    fn pebble_tramp_hub_preview_section_fog_far();
}

#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PREVIEW_SECTION_COUNT: unsafe extern "C" fn() =
    pebble_tramp_hub_preview_section_count;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PREVIEW_SECTION_DRAW: unsafe extern "C" fn() =
    pebble_tramp_hub_preview_section_draw;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PREVIEW_SECTION_BLOCK: unsafe extern "C" fn() =
    pebble_tramp_hub_preview_section_block;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PREVIEW_SECTION_FOG_NEAR: unsafe extern "C" fn() =
    pebble_tramp_hub_preview_section_fog_near;
#[no_mangle]
pub static PEBBLE_TRAMP_HUB_PREVIEW_SECTION_FOG_FAR: unsafe extern "C" fn() =
    pebble_tramp_hub_preview_section_fog_far;

crate::pebble_trampoline!(
    pebble_tramp_hub_preview_section_count,
    pebble_handler_hub_preview_section_count,
    PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_COUNT
);
crate::pebble_trampoline!(
    pebble_tramp_hub_preview_section_draw,
    pebble_handler_hub_preview_section_draw,
    PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_DRAW
);
crate::pebble_trampoline!(
    pebble_tramp_hub_preview_section_block,
    pebble_handler_hub_preview_section_block,
    PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_BLOCK
);
crate::pebble_trampoline!(
    pebble_tramp_hub_preview_section_fog_near,
    pebble_handler_hub_preview_section_fog_near,
    PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_FOG_NEAR
);
crate::pebble_trampoline!(
    pebble_tramp_hub_preview_section_fog_far,
    pebble_handler_hub_preview_section_fog_far,
    PEBBLE_ORIGINAL_HUB_PREVIEW_SECTION_FOG_FAR
);

fn hook(
    id: &'static str,
    hook_va: usize,
    original: &'static [u8],
    trampoline_export: &'static str,
) -> Hook {
    Hook {
        id,
        mod_name: MOD_NAME,
        hook_va,
        original,
        entry: Entry::Call,
        trampoline_export,
        exclude_patches: &[],
    }
}

pub fn registry() -> Vec<Hook> {
    vec![
        hook(
            "hub_preview.section_count",
            HOOK_SECTION_COUNT,
            &[0xE8, 0xA9, 0x9A, 0xF5, 0xFF],
            "PEBBLE_TRAMP_HUB_PREVIEW_SECTION_COUNT",
        ),
        hook(
            "hub_preview.section_draw",
            HOOK_SECTION_DRAW,
            &[0xE8, 0x08, 0x97, 0xF5, 0xFF],
            "PEBBLE_TRAMP_HUB_PREVIEW_SECTION_DRAW",
        ),
        hook(
            "hub_preview.section_block",
            HOOK_SECTION_BLOCK,
            &[0xE8, 0x20, 0x8F, 0x56, 0x01],
            "PEBBLE_TRAMP_HUB_PREVIEW_SECTION_BLOCK",
        ),
        hook(
            "hub_preview.section_fog_near",
            HOOK_SECTION_FOG_NEAR,
            &[0xE8, 0x2E, 0x8E, 0xF5, 0xFF],
            "PEBBLE_TRAMP_HUB_PREVIEW_SECTION_FOG_NEAR",
        ),
        hook(
            "hub_preview.section_fog_far",
            HOOK_SECTION_FOG_FAR,
            &[0xE8, 0x6F, 0x8D, 0xF5, 0xFF],
            "PEBBLE_TRAMP_HUB_PREVIEW_SECTION_FOG_FAR",
        ),
    ]
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn section_index_matches_world_layout() {
        // (z_chunk * 8 + x_chunk) * 8 + y_chunk
        assert_eq!(section_index(0, 0, 0), Some(0));
        assert_eq!(section_index(1, 0, 0), Some(8));
        assert_eq!(section_index(0, 1, 0), Some(1));
        assert_eq!(section_index(0, 0, 1), Some(64));
        assert_eq!(section_index(7, 7, 7), Some(511));
        assert_eq!(section_index(8, 0, 0), None);
        assert_eq!(section_index(0, -1, 0), None);
    }

    #[test]
    fn column_and_slot_layouts() {
        assert_eq!(column_index(0, 0), Some(0));
        assert_eq!(column_index(2, 3), Some(26));
        assert_eq!(column_index(8, 0), None);
        assert_eq!(section_slot(0, 0, 0), 0);
        assert_eq!(section_slot(15, 0, 0), 15);
        assert_eq!(section_slot(0, 0, 1), 16);
        assert_eq!(section_slot(0, 1, 0), 256);
        assert_eq!(section_slot(3, 5, 7), 7 * 16 + 5 * 256 + 3);
    }

    #[test]
    fn embedded_table_decodes() {
        assert!(ensure_init(), "embedded hub preview table must decode");
        // Spot checks against the server's Hub cells file
        // (`_re/state/hall_cells_hub_terraform_fit.txt`): the bottom layer
        // y=48 is a full floor of state 192; (0, 49, 0) is state 256 and the
        // Hall spawn (70, 65, 64) is air.
        let record = unsafe { decide_section_record([0i32, 3, 0].as_ptr()) };
        let record = record.expect("covered section");
        let record = unsafe { &*record };
        assert_eq!(record.kind, 1);
        assert_eq!(unsafe { *record.blocks.add(section_slot(0, 48, 0)) }, 192);
        assert_eq!(unsafe { *record.blocks.add(section_slot(0, 49, 0)) }, 256);
        let spawn = unsafe { decide_section_record([70 >> 4, 65 >> 4, 64 >> 4].as_ptr()) };
        let spawn = unsafe { &*spawn.expect("covered spawn section") };
        assert_eq!(unsafe { *spawn.blocks.add(section_slot(70, 65, 64)) }, 0);
        assert_eq!(decide_column(0, 0), Some(1));
    }

    #[test]
    fn section_record_layout_matches_the_world() {
        assert_eq!(core::mem::size_of::<SectionRecord>(), 32);
        assert_eq!(core::mem::offset_of!(SectionRecord, state), 2);
        assert_eq!(core::mem::offset_of!(SectionRecord, blocks), 8);
    }

    #[test]
    fn below_our_cells_falls_back_to_the_template() {
        assert!(ensure_init());
        // y_chunk 0..2 is y < 48: outside OUR Hub's cells, template wins.
        for y in 0..COVERED_SECTION_Y {
            assert_eq!(unsafe { decide_section_record([4i32, y, 4].as_ptr()) }, None);
        }
    }

    #[test]
    fn out_of_range_and_null_positions_fall_back() {
        assert!(ensure_init());
        assert_eq!(unsafe { decide_section_record(core::ptr::null()) }, None);
        assert_eq!(unsafe { decide_section_record([8i32, 4, 0].as_ptr()) }, None);
        assert_eq!(unsafe { decide_section_record([0i32, 4, -1].as_ptr()) }, None);
        assert_eq!(decide_column(8, 0), None);
        assert_eq!(decide_column(0, -1), None);
    }

    #[test]
    fn every_hook_site_is_inside_the_preview_function() {
        // The /hall world build never runs this function, so the real Hall
        // keeps the official template.
        for hook in registry() {
            assert!(
                (PREVIEW_START..PREVIEW_END).contains(&hook.hook_va),
                "{} at {:#x} is outside the preview function",
                hook.id,
                hook.hook_va
            );
            assert_eq!(hook.entry, Entry::Call);
        }
    }

    #[test]
    fn varint_round_trip() {
        let cases = [0u32, 1, 0x7F, 0x80, 0x3FFF, 0x4000, u32::MAX];
        for value in cases {
            let mut encoded = std::vec::Vec::new();
            let mut rest = value;
            loop {
                let byte = (rest & 0x7F) as u8;
                rest >>= 7;
                if rest != 0 {
                    encoded.push(byte | 0x80);
                } else {
                    encoded.push(byte);
                    break;
                }
            }
            let mut offset = 0;
            assert_eq!(read_varint(&encoded, &mut offset), Some(value));
            assert_eq!(offset, encoded.len());
        }
        let mut offset = 0;
        assert_eq!(read_varint(&[0x80], &mut offset), None);
    }
}
