//! instant_pickup: put a broken block's drop straight into the local
//! inventory instead of reporting it to the server (build 2301; build 2801
//! in the "Build 2801" section at the end of this header).
//!
//! When the player breaks a block, the client creates a local ground-item
//! entry (`sub_1402ce8b0`, `+0x1e8 == 1`) and waits for `blocks_changed` to
//! confirm the edit.  Only after confirmation (the edit journal at
//! `client+0xb510+0x178` no longer holds the cell) does the per-frame
//! ground-item update `sub_1401aea00` build a `mine_ground_item`
//! (`ClientMessage` tag `0x94`) and send it at `0x1401b0812`; the drop then
//! pops out, the player takes it, and the server answers `ground_taken`.
//!
//! ## The hook
//!
//! [`HOOK_VA`] `0x1401b0808` is the instruction right before that send:
//!
//! ```text
//! 1401b07ea  mov  r8d, 0x150
//! 1401b07f0  lea  rbx, [rsp + 0x160]      ; the 0x150-byte message copy
//! 1401b07f8  mov  rcx, rbx
//! 1401b07fb  lea  rdx, [rsp + 0x380]
//! 1401b0803  call 0x1426253a0            ; memcpy (message -> rbx)
//! 1401b0808  lea  rcx, [rsi + 0x53d0]    ; <- the hook (7 bytes)
//! 1401b080f  mov  rdx, rbx
//! 1401b0812  call 0x14079e380            ; queue the ClientMessage
//! 1401b0817  test al, al
//! 1401b0819  je   0x1401b0a54
//! ```
//!
//! The displaced instruction is `lea rcx, [rsi + 0x53d0]`
//! (`48 8d 8e d0 53 00 00`, 7 bytes, position independent).  `rsi` is the
//! client, `rbx` is the message, and `r14` holds the current ground-item index:
//! the loop at `0x1401af67e` loads `r14 = [r12]`, records `r12 += 8` and never
//! writes `r14` again up to the hook (it is callee-saved across the calls in
//! between).  The entry is `*(u64*)(client+0x18930) + r14 * 0x408`, with the
//! count at `*(u64*)(client+0x18938)`.
//!
//! ## What the handler does
//!
//! 1. Any tag other than `0x94` (the same site also sends `0x95` and `0x8d`),
//!    or the mod switched off: `ACTION_CONTINUE`, the continuation sled replays
//!    the displaced `lea`.
//! 2. Otherwise copy the 32-byte `ItemStack` at `message+0x60` into a local
//!    buffer (the add routines mutate the stack they receive) and call the
//!    game's own pickup wrapper `sub_1402ee0f0(out, client, &copy)` (the
//!    function the `ground_taken` handler calls: inventory add + `"coin"`
//!    sound + HUD note).  Leftover count is `u16` at `out+0x16`.
//! 3. Leftover 0 (everything added): mark the local ground-item entry
//!    (`entry[0x3fe] = 1`, the flag every ground-item loop tests as "skip"),
//!    set `rax = 1` and `ACTION_SKIP` to `0x1401b0817` (`test al, al`): the
//!    send is skipped and the game's post-send bookkeeping runs.
//! 4. Leftover equal to the original count (inventory full): nothing is
//!    marked; `ACTION_CONTINUE` sends the message as the game would.
//! 5. Partial add: the leftover count is written back into the message copy
//!    at `message+0x76`, then `ACTION_CONTINUE` reports only the remainder
//!    (no duplicate).
//!
//! The entry marking is best-effort and bound-checked (`index < count`,
//! non-null base, checked multiply); a failed mark is counted and never
//! writes out of bounds.
//!
//! ## UNVERIFIED
//!
//! * Whether a marked local entry (`+0x3fe = 1`) is still rendered by the
//!   renderer (the update loops skip it; the live check settles this).
//! * The exact server-correction branch of `blocks_changed`
//!   (`sub_141775760` / `sub_141777f00`): the hook only fires on tag `0x94`,
//!   which is built only after the gate has cleared (server-confirmed break).
//!
//! ## Build 2801
//!
//! The per-frame ground-item update is `0x140205450..0x140207c66`
//! (`src/multiplayer/ground_items.rs`), the twin of 2301 `sub_1401aea00`
//! (`0x1401aea00..0x1401b0d59`).  The hook site is [`HOOK_VA_2801`]
//! `0x1402075d2`: `lea rcx, [rsi + 0x1010]` (7 bytes,
//! `48 8d 8e 10 10 00 00`), followed by `mov rdx, rdi` (resume
//! [`RESUME_VA_2801`] `0x1402075d9`), `call 0x141514a50` (the queue call,
//! [`QUEUE_CALL_VA_2801`] `0x1402075dc`) and `test al, al; je 0x140207952`
//! (skip [`SKIP_VA_2801`] `0x140206240`, the next-candidate check).
//!
//! Registers: the client is `rsi` and the ground-item index is `r14`, as on
//! 2301, but the message pointer is in **`rdi`** on 2801 (2301: `rbx`; the
//! `lea rdi, [rsp+0x180]` at `0x1402075ba` is the message copy and
//! `0x1402075d9` is `mov rdx, rdi`).  The manifest `slots` key
//! `PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER` selects the register:
//! [`MESSAGE_REGISTER_RBX`] = 0 (the default, and what the 2301 manifest
//! leaves unwritten) or [`MESSAGE_REGISTER_RDI`] = 1 (the 2801 manifest), so
//! one compiled DLL serves both builds.
//!
//! The `mine_ground_item` `ClientMessage` tag is **`0xB3`** on 2801
//! ([`TAG_MINE_GROUND_ITEM_2801`]).  The 2801 ClientMessage serializers
//! (`0x141ed9980` jump table `0x14372fc1c`, and `0x141ee2ae0` jump table
//! `0x14372ff74`, both indexed by `tag - 3`) map: `0xac` ->
//! `"drop_ground_item"`, `0xb3` -> `"mine_ground_item"`, `0xb4` -> the new
//! `"harvest_ground_item"`, `0xb5` -> `"throw_ground_item"`.  (2301: `0x8d`
//! `drop_ground_item`, `0x94` `mine_ground_item`, `0x95` `throw_ground_item` -
//! the 2801 enum gained 31 variants before `mine_ground_item` and the new
//! `harvest_ground_item` right after it.)  In the 2801 ground-item update the
//! pending local entry (`entry+0x7b4 == 1`, the 2301 `+0x1e8`) sends tag
//! `0xb3` on the ordinary mine path and `0xb4` on the new harvest split
//! (`entry[0x620] == 1 && (client+0x170e) & 1 != 0 && [rsp+0x1a8] == 0
//! && [rsp+0x190] == 0`, block `0x1402072b4..0x1402073b2`). Both are
//! block-break drops: live 2801 clients send `0xb4` for ordinary breaks (a
//! grass block at 19:27:17 and a pumpkin at 19:27:21 on 2026-12-31, dev log
//! `server-20261231-144012-068.log`), so the 2801 site handles BOTH tags
//! (`SiteConfig.harvest_tag` = `Some(TAG_HARVEST_GROUND_ITEM_2801)`). The
//! two arms put the 32-byte `ItemStack` at the same `message+0x60`, share the
//! send site and the entry skip flag (`+0xb8a`), so the handler treats them
//! identically. On 2301 there is no harvest split (`harvest_tag: None`).
//!
//! Client layout on 2801: ground-item vector pointer `+0x19bd0`, length
//! `+0x19bd8`, entry stride `0xb90`, skip flag `+0xb8a` (pending `+0xb89`,
//! old send flag `+0xb7c`), entity id `+0x750`; outgoing channel `+0x1010`
//! (`lea rcx, [rsi + 0x1010]`).  The `ClientMessage` layout is unchanged from
//! 2301 (`ItemStack` at `+0x60`, count at `+0x76`, cell at `+0xa0`, state at
//! `+0xac`; confirmed in the `0xb3` serializer arm `0x141edc702`: realm at
//! `+0x08`, item at `+0x28`, cell at `+0xa0`, state at `+0xac`).  The pickup
//! wrapper is [`PICKUP_FN_VA_2801`] `0x14037caf0`, the same 0x8f1-byte
//! function as 2301 `sub_1402ee0f0` (same relative string offsets for
//! `"place_clothfire_lightfire_settle"` and `"popmirror_note"`, plus
//! `"coin"` at `0x14370f760`).

use core::sync::atomic::{AtomicU32, AtomicU64, Ordering};

use crate::context::JmpContext;
use crate::game;
use crate::{Entry, Hook, ACTION_CONTINUE, ACTION_SKIP};

pub const MOD_NAME: &str = "instant_pickup";

// -- the hook site -------------------------------------------------------- //

pub const HOOK_ID: &str = "instant_pickup.mine_ground_item";
/// `lea rcx, [rsi + 0x53d0]` in `sub_1401aea00` (per-frame ground-item update).
pub const HOOK_VA: usize = 0x1401B0808;
/// The displaced instruction bytes, verified in the 2301 executable.
pub const ORIGINAL: &[u8] = &[0x48, 0x8D, 0x8E, 0xD0, 0x53, 0x00, 0x00];
/// `mov rdx, rbx` - first instruction after the displaced `lea`.
pub const RESUME_VA: usize = 0x1401B080F;
/// `test al, al` - reached with `rax = 1` to skip the send and take the
/// success branch of the post-send bookkeeping.
pub const SKIP_VA: usize = 0x1401B0817;
/// `call 0x14079e380` - the generic ClientMessage queue call that is skipped.
pub const QUEUE_CALL_VA: usize = 0x1401B0812;
/// `sub_1402ee0f0`: the game's own pickup wrapper (inventory add + sound + HUD).
pub const PICKUP_FN_VA: usize = 0x1402EE0F0;

// -- build 2801 constants ------------------------------------------------- //
//
// The 2801 per-frame ground-item update is `0x140205450..0x140207c66`.  The
// send is `lea rcx,[rsi+0x1010]; mov rdx,rdi; call 0x141514a50; test al,al;
// je 0x140207952` at `0x1402075d2`; the message pointer is in `rdi` (2301:
// `rbx`), the client in `rsi` and the ground-item index in `r14`.  The
// `mine_ground_item` tag is `0xb3` (the serializer's tag table), see the
// module docs.

/// `lea rcx, [rsi + 0x1010]` in `sub_140205450` (the 2801 ground-item update).
pub const HOOK_VA_2801: usize = 0x1402075D2;
/// The displaced instruction bytes, verified in the 2801 executable.
pub const ORIGINAL_2801: &[u8] = &[0x48, 0x8D, 0x8E, 0x10, 0x10, 0x00, 0x00];
/// `mov rdx, rdi` - first instruction after the displaced `lea`.
pub const RESUME_VA_2801: usize = 0x1402075D9;
/// Resume the sorted candidate loop after repairing indices and charging its budget.
pub const SKIP_VA_2801: usize = 0x140206240;
const DROP_ENTRY_2801: usize = 0x140774050;
const DROP_MESSAGE_2801: usize = 0x14141CBA0;
/// `call 0x141514a50` - the generic ClientMessage queue call that is skipped.
pub const QUEUE_CALL_VA_2801: usize = 0x1402075DC;
/// `0x14037caf0`: the 2801 pickup wrapper (twin of 2301 `sub_1402ee0f0`).
pub const PICKUP_FN_VA_2801: usize = 0x14037CAF0;

/// `ClientMessage` tag of `mine_ground_item` on 2801 (the serializer
/// `0x141ed9980` maps tag `0xb3` to `"mine_ground_item"`).
pub const TAG_MINE_GROUND_ITEM_2801: u64 = 0xB3;
/// `ClientMessage` tag of the new 2801 `harvest_ground_item` (passes through).
pub const TAG_HARVEST_GROUND_ITEM_2801: u64 = 0xB4;
/// `ClientMessage` tag of `throw_ground_item` on 2801 (2301 `0x95`).
pub const TAG_THROW_GROUND_ITEM_2801: u64 = 0xB5;
/// `ClientMessage` tag of `drop_ground_item` on 2801 (2301 `0x8d`).
pub const TAG_DROP_GROUND_ITEM_2801: u64 = 0xAC;

/// Outgoing channel in the 2801 client: `client + 0x1010` (the displaced `lea`).
pub const CLIENT_CHANNEL_OFFSET_2801: usize = 0x1010;
/// Ground-item vector data pointer in the 2801 client (`u64`).
pub const GROUND_ITEMS_PTR_2801: usize = 0x19BD0;
/// Ground-item vector length in the 2801 client (`u64`).
pub const GROUND_ITEMS_LEN_2801: usize = 0x19BD8;
/// Stride of one 2801 ground-item entry (`0xb90` bytes).
pub const GROUND_ENTRY_STRIDE_2801: usize = 0xB90;
/// "Skip this local entry" flag (`u8`) of a 2801 ground-item entry.
pub const GROUND_ENTRY_SKIP_2801: usize = 0xB8A;
/// Pending local-mine flag (`u8`) of a 2801 ground-item entry (2301 `+0x3fd`).
pub const GROUND_ENTRY_PENDING_2801: usize = 0xB89;
/// Old "already sent" flag (`u8`) of a 2801 ground-item entry (2301 `+0x3f0`).
pub const GROUND_ENTRY_OLD_SEND_2801: usize = 0xB7C;
/// Entity id of a 2801 ground-item entry (`u64`), read for live diagnostics
/// and written back by the post-send bookkeeping (2301 `+0x168`).
pub const GROUND_ENTRY_ENTITY_ID_2801: usize = 0x750;

/// The build-specific constants of one `instant_pickup` hook site.
#[derive(Clone, Copy)]
pub struct SiteConfig {
    /// `ClientMessage` tag of `mine_ground_item`.
    pub tag: u64,
    /// Second handled block-break drop tag (2801 `harvest_ground_item`);
    /// `None` on builds without the harvest split (2301).
    pub harvest_tag: Option<u64>,
    /// Outgoing channel offset in the client.
    pub channel_offset: usize,
    /// Ground-item vector data pointer offset.
    pub ground_items_ptr: usize,
    /// Ground-item vector length offset.
    pub ground_items_len: usize,
    /// Element stride of the ground-item vector.
    pub entry_stride: usize,
    /// "Skip this local entry" flag offset inside an entry.
    pub entry_skip: usize,
    /// Entity id offset inside an entry.
    pub entry_entity_id: usize,
}

/// Build 2301 site constants (the defaults of the base manifest).
pub const SITE_2301: SiteConfig = SiteConfig {
    tag: TAG_MINE_GROUND_ITEM,
    harvest_tag: None,
    channel_offset: CLIENT_CHANNEL_OFFSET,
    ground_items_ptr: GROUND_ITEMS_PTR,
    ground_items_len: GROUND_ITEMS_LEN,
    entry_stride: GROUND_ENTRY_STRIDE,
    entry_skip: GROUND_ENTRY_SKIP,
    entry_entity_id: GROUND_ENTRY_ENTITY_ID,
};

/// Build 2801 site constants (the `instant_pickup-2801.json` manifest).
pub const SITE_2801: SiteConfig = SiteConfig {
    tag: TAG_MINE_GROUND_ITEM_2801,
    harvest_tag: Some(TAG_HARVEST_GROUND_ITEM_2801),
    channel_offset: CLIENT_CHANNEL_OFFSET_2801,
    ground_items_ptr: GROUND_ITEMS_PTR_2801,
    ground_items_len: GROUND_ITEMS_LEN_2801,
    entry_stride: GROUND_ENTRY_STRIDE_2801,
    entry_skip: GROUND_ENTRY_SKIP_2801,
    entry_entity_id: GROUND_ENTRY_ENTITY_ID_2801,
};

// -- message and client layout ------------------------------------------- //

/// `ClientMessage` tag of `mine_ground_item`.
pub const TAG_MINE_GROUND_ITEM: u64 = 0x94;
/// Message tag at `rbx + 0x00` (`u64`).
pub const MSG_TAG_OFFSET: usize = 0x00;
/// `ItemStack` (32 bytes) inside the message at `rbx + 0x60`.
pub const MSG_STACK_OFFSET: usize = 0x60;
/// Item id (`u16`) inside the `ItemStack`.
pub const STACK_ITEM_ID_OFFSET: usize = 0x14;
/// Count (`u16`) inside the `ItemStack`.
pub const STACK_COUNT_OFFSET: usize = 0x16;
/// `cell: [i32; 3]` at `rbx + 0xa0`.
pub const MSG_CELL_OFFSET: usize = 0xA0;
/// `state: u16` at `rbx + 0xac`.
pub const MSG_STATE_OFFSET: usize = 0xAC;
/// Outgoing channel in the client: `client + 0x53d0` (the displaced `lea`).
pub const CLIENT_CHANNEL_OFFSET: usize = 0x53D0;

/// Ground-item vector data pointer in the client (`u64`).
pub const GROUND_ITEMS_PTR: usize = 0x18930;
/// Ground-item vector length in the client (`u64`).
pub const GROUND_ITEMS_LEN: usize = 0x18938;
/// Stride of one ground-item entry (`0x408` bytes).
pub const GROUND_ENTRY_STRIDE: usize = 0x408;
/// "Skip this local entry" flag (`u8`), tested by every ground-item loop.
pub const GROUND_ENTRY_SKIP: usize = 0x3FE;
/// Entity id of the entry (`u64`), read for live diagnostics.
pub const GROUND_ENTRY_ENTITY_ID: usize = 0x168;

/// Stack size of an `ItemStack`.
pub const STACK_SIZE: usize = 32;

// -- the add routine (game code) ----------------------------------------- //

/// `sub_1402ee0f0(out: *mut u8, client: *mut u8, stack: *mut u8) -> *mut u8`.
/// It plays the pickup sound and updates the HUD; the leftover stack is
/// written to `out` (leftover count at `out + 0x16`).
type PickupFn = unsafe extern "system" fn(*mut u8, *mut u8, *mut u8) -> *mut u8;

unsafe extern "system" fn game_pickup(
    out: *mut u8,
    client: *mut u8,
    stack: *mut u8,
) -> *mut u8 {
    game_pickup_at(PICKUP_FN_VA, out, client, stack)
}

/// The 2801 pickup wrapper (`0x14037caf0`).
unsafe extern "system" fn game_pickup_2801(
    out: *mut u8,
    client: *mut u8,
    stack: *mut u8,
) -> *mut u8 {
    game_pickup_at(PICKUP_FN_VA_2801, out, client, stack)
}

/// Call the game's pickup wrapper at `va`; null when the module base is
/// missing (tests).
unsafe fn game_pickup_at(
    va: usize,
    out: *mut u8,
    client: *mut u8,
    stack: *mut u8,
) -> *mut u8 {
    let base = game::module_base();
    if base == 0 {
        return core::ptr::null_mut();
    }
    let address = base + game::rva(va);
    let pickup: PickupFn = core::mem::transmute(address);
    pickup(out, client, stack)
}

// -- slots, switches and counters ---------------------------------------- //

/// Continuation sled slot (manifest `original_export`), filled by the launcher.
#[no_mangle]
pub static PEBBLE_ORIGINAL_INSTANT_PICKUP_2301: AtomicU64 = AtomicU64::new(0);
/// Skip target slot (manifest `skip_export`), filled by the launcher with the
/// live address of [`SKIP_VA`].
#[no_mangle]
pub static PEBBLE_SKIP_INSTANT_PICKUP_2301: AtomicU64 = AtomicU64::new(0);
/// Continuation sled slot for 2801 (manifest `original_export`), filled by the launcher.
#[no_mangle]
pub static PEBBLE_ORIGINAL_INSTANT_PICKUP_2801: AtomicU64 = AtomicU64::new(0);
/// Skip target slot for 2801 (manifest `skip_export`), filled by the launcher with the
/// live address of [`SKIP_VA_2801`].
#[no_mangle]
pub static PEBBLE_SKIP_INSTANT_PICKUP_2801: AtomicU64 = AtomicU64::new(0);

/// Manifest `slots` key: the register that holds the `ClientMessage` pointer at
/// the hook site.  [`MESSAGE_REGISTER_RBX`] (0, the default and the 2301
/// register) or [`MESSAGE_REGISTER_RDI`] (1, the 2801 register).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER: AtomicU64 = AtomicU64::new(0);

/// 0: the message pointer is in `rbx` (build 2301).
pub const MESSAGE_REGISTER_RBX: u64 = 0;
/// 1: the message pointer is in `rdi` (build 2801).
pub const MESSAGE_REGISTER_RDI: u64 = 1;

/// Run-time switch `instant_pickup.enabled`: 1 (the default) lets the hook add
/// the drop; 0 passes every message through as the game would.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_ENABLED: AtomicU64 = AtomicU64::new(1);

/// How often the hook ran.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_HITS: AtomicU64 = AtomicU64::new(0);
/// Passed through: the message tag was not `0x94`.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_OTHER_TAG: AtomicU64 = AtomicU64::new(0);
/// Passed through: the mod was switched off (`instant_pickup.enabled = 0`).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_DISABLED: AtomicU64 = AtomicU64::new(0);
/// Passed through: the inventory was full (leftover == original count).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_FULL: AtomicU64 = AtomicU64::new(0);
/// Passed through after writing the leftover count back: partial add.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_PARTIAL: AtomicU64 = AtomicU64::new(0);
/// Drops added completely (the send was skipped).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_ADDED: AtomicU64 = AtomicU64::new(0);
/// Local ground-item entries marked as skipped (`entry[0x3fe] = 1`).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_MARKED: AtomicU64 = AtomicU64::new(0);
/// Entry marking failed (out of bounds, null vector/base or overflow).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_MARK_FAILED: AtomicU64 = AtomicU64::new(0);
/// The pickup wrapper returned null (module base missing): passed through.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED: AtomicU64 = AtomicU64::new(0);
/// Item id of the last `mine_ground_item` the hook inspected.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_LAST_ITEM: AtomicU64 = AtomicU64::new(0);
/// Original count of the last `mine_ground_item` the hook inspected.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_LAST_COUNT: AtomicU64 = AtomicU64::new(0);
/// Leftover count the pickup wrapper reported for the last add.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_LAST_LEFTOVER: AtomicU64 = AtomicU64::new(0);
/// Message tag of the last message the hook inspected.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_LAST_TAG: AtomicU64 = AtomicU64::new(0);
/// Ground-item index (`r14`) of the last message the hook inspected.
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_DBG_LAST_INDEX: AtomicU64 = AtomicU64::new(0);

/// Address exports (`instant_pickup.addresses@2301`).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_HOOK_VA_2301: AtomicU64 = AtomicU64::new(HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_RESUME_VA_2301: AtomicU64 = AtomicU64::new(RESUME_VA as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_SKIP_VA_2301: AtomicU64 = AtomicU64::new(SKIP_VA as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_PICKUP_FN_VA_2301: AtomicU64 =
    AtomicU64::new(PICKUP_FN_VA as u64);

/// Address exports (`instant_pickup.addresses@2801`).
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_HOOK_VA_2801: AtomicU64 = AtomicU64::new(HOOK_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_RESUME_VA_2801: AtomicU64 = AtomicU64::new(RESUME_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_SKIP_VA_2801: AtomicU64 = AtomicU64::new(SKIP_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_PICKUP_FN_VA_2801: AtomicU64 =
    AtomicU64::new(PICKUP_FN_VA_2801 as u64);
#[no_mangle]
pub static PEBBLE_INSTANT_PICKUP_TAG_2801: AtomicU64 =
    AtomicU64::new(TAG_MINE_GROUND_ITEM_2801);

// -- raw memory helpers --------------------------------------------------- //

#[inline]
unsafe fn read_u8(pointer: *const u8) -> u8 {
    core::ptr::read_unaligned(pointer)
}

#[inline]
unsafe fn read_u16(pointer: *const u8) -> u16 {
    core::ptr::read_unaligned(pointer.cast::<u16>())
}

#[inline]
unsafe fn read_u64(pointer: *const u8) -> u64 {
    core::ptr::read_unaligned(pointer.cast::<u64>())
}

#[inline]
unsafe fn write_u8(pointer: *mut u8, value: u8) {
    core::ptr::write_unaligned(pointer, value);
}

#[inline]
unsafe fn write_u16(pointer: *mut u8, value: u16) {
    core::ptr::write_unaligned(pointer.cast::<u16>(), value);
}

// -- pure rules ----------------------------------------------------------- //

/// What to do with a message at the hook site.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Policy {
    /// Not `mine_ground_item`: let the game send it.
    OtherTag,
    /// `instant_pickup.enabled = 0`: let the game send it.
    Disabled,
    /// Add the stack locally.
    Add,
}

/// Whether the hook handles this message (`mine_ground_item` tag of 2301 and
/// enabled).
pub const fn policy_for(tag: u64, enabled: bool) -> Policy {
    policy_for_tag(tag, TAG_MINE_GROUND_ITEM, enabled)
}

/// Whether the hook handles this message for a build whose `mine_ground_item`
/// tag is `mine_tag` (2301 `0x94`, 2801 `0xb3`) and with no harvest tag.
pub const fn policy_for_tag(tag: u64, mine_tag: u64, enabled: bool) -> Policy {
    policy_for_tags(tag, mine_tag, None, enabled)
}

/// Whether the hook handles this message for a build whose block-break drops are
/// `mine_tag` (2301 `0x94`, 2801 `0xb3`) and optionally `harvest_tag` (2801
/// `0xb4`, the new `harvest_ground_item` split).
pub const fn policy_for_tags(
    tag: u64,
    mine_tag: u64,
    harvest_tag: Option<u64>,
    enabled: bool,
) -> Policy {
    let is_drop = tag == mine_tag || match harvest_tag {
        Some(other) => tag == other,
        None => false,
    };
    if !is_drop {
        Policy::OtherTag
    } else if !enabled {
        Policy::Disabled
    } else {
        Policy::Add
    }
}

/// Result of the local inventory add.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum AddResult {
    /// Leftover is 0: the whole stack went in; skip the send.
    Added,
    /// Leftover is smaller than the original count: report the remainder.
    Partial,
    /// Leftover is at least the original count: nothing went in; send as is.
    Full,
}

/// Classify `leftover` (from `out+0x16`) against the `original_count` read
/// from the message before the add.
pub const fn classify(original_count: u16, leftover: u16) -> AddResult {
    if leftover == 0 {
        AddResult::Added
    } else if leftover >= original_count {
        AddResult::Full
    } else {
        AddResult::Partial
    }
}

/// Mark entry `index` of the client's ground-item vector with the skip flag
/// (`entry[0x3fe] = 1`).  Best effort: returns false (and writes nothing)
/// when the index is out of bounds, the base is null or the arithmetic
/// overflows.
///
/// # Safety
/// `client` must be null or point to the running client struct.
pub unsafe fn mark_entry(client: *mut u8, index: u64) -> bool {
    mark_entry_in(client, index, &SITE_2301)
}

/// Mark entry `index` of the client's ground-item vector with `site`'s skip
/// flag (`entry[site.entry_skip] = 1`).  Best effort as [`mark_entry`].
///
/// # Safety
/// `client` must be null or point to the running client struct.
pub unsafe fn mark_entry_in(client: *mut u8, index: u64, site: &SiteConfig) -> bool {
    if client.is_null() {
        return false;
    }
    let count = read_u64(client.add(site.ground_items_len));
    if index >= count {
        return false;
    }
    let base = read_u64(client.add(site.ground_items_ptr));
    if base == 0 {
        return false;
    }
    let offset = match (index as usize).checked_mul(site.entry_stride) {
        Some(offset) => offset,
        None => return false,
    };
    let address = match (base as usize).checked_add(offset) {
        Some(address) => address,
        None => return false,
    };
    let entry = address as *mut u8;
    write_u8(entry.add(site.entry_skip), 1);
    true
}

// -- handler --------------------------------------------------------------- //

/// Mid-function handler for `instant_pickup.mine_ground_item`.
///
/// `ctx` holds the hook-site registers: `rsi` = client, `rbx` = the 0x150-byte
/// `ClientMessage` copy, `r14` = the current ground-item index.  Returns
/// `ACTION_CONTINUE` (replay `lea rcx, [rsi+0x53d0]` and send) or
/// `ACTION_SKIP` (with `rax = 1`, jump to `0x1401b0817`: skip the send).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_instant_pickup_2301(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    run_hook(ctx, game_pickup, &SITE_2301)
}

/// Mid-function handler for the 2801 `instant_pickup.mine_ground_item`.
///
/// `ctx` holds the hook-site registers: `rsi` = client, `rdi` = the 0x150-byte
/// `ClientMessage` copy (selected by `PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER`),
/// `r14` = the current ground-item index.  Returns `ACTION_CONTINUE` (replay
/// `lea rcx, [rsi+0x1010]` and send) or `ACTION_SKIP` (with `rax = 1`, jump to
/// `0x140206240`: skip the send and its pending-server bookkeeping).
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_instant_pickup_2801(
    ctx: *mut JmpContext,
    _client: *mut u8,
) -> u32 {
    let base = game::module_base();
    if base == 0 || ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let action = finish_2801(
        &mut *ctx, game_pickup_2801,
        core::mem::transmute(base + game::rva(DROP_ENTRY_2801)),
        core::mem::transmute(base + game::rva(DROP_MESSAGE_2801)),
    );
    if action == ACTION_SKIP {
        advance_candidates(&mut *ctx);
    }
    action
}

// 0x140206174 stores the end of the sorted index array. At 0x140206262
// r12 advances past the current entry. Only the unvisited suffix is live.
unsafe fn advance_candidates(ctx: &mut JmpContext) {
    let frame = ctx.rsp as *mut u8;
    let end = read_u64(frame.add(0xa0));
    let budget = frame.add(0x98).cast::<u64>();
    let left = budget.read_unaligned().saturating_sub(1);
    budget.write_unaligned(left);
    if left == 0 {
        ctx.r12 = end;
        return;
    }
    let mut cursor = ctx.r12;
    while cursor < end {
        let slot = cursor as *mut u64;
        let index = slot.read_unaligned();
        if index > ctx.r14 {
            slot.write_unaligned(index - 1);
        }
        cursor += 8;
    }
}

type DropFn = unsafe extern "system" fn(*mut u8);

unsafe fn finish_2801(ctx: &mut JmpContext, add: PickupFn, drop_entry: DropFn, drop_msg: DropFn) -> u32 {
    let client = ctx.rsi as *mut u8;
    let msg = ctx.rdi as *mut u8;
    if client.is_null() || msg.is_null()
        || PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.load(Ordering::Relaxed) != MESSAGE_REGISTER_RDI
    {
        return ACTION_CONTINUE;
    }
    if !matches!(read_u64(msg), TAG_MINE_GROUND_ITEM_2801 | TAG_HARVEST_GROUND_ITEM_2801) {
        return run_hook(ctx, add, &SITE_2801);
    }
    let len = client.add(GROUND_ITEMS_LEN_2801).cast::<usize>();
    let count = len.read_unaligned();
    let index = ctx.r14 as usize;
    let data = read_u64(client.add(GROUND_ITEMS_PTR_2801)) as *mut u8;
    if index >= count || data.is_null() || count > isize::MAX as usize / GROUND_ENTRY_STRIDE_2801 {
        return ACTION_CONTINUE;
    }
    let entry = data.add(index * GROUND_ENTRY_STRIDE_2801);
    // Only the unsent local entry selected at 0x14020628b is ours.
    if read_u64(entry.add(GROUND_ENTRY_ENTITY_ID_2801)) != 0 {
        return ACTION_CONTINUE;
    }
    let count_field = msg.add(MSG_STACK_OFFSET + STACK_COUNT_OFFSET);
    let before = read_u16(count_field);
    let action = run_hook(ctx, add, &SITE_2801);
    if action == ACTION_SKIP {
        // The queue normally consumes the message (discard at 0x141514b48).
        // Mirror Vec::retain at 0x14073256a/0x140732690. The inventory add
        // does not mutate the ground vector. The moved tail owns its contents.
        drop_msg(msg);
        drop_entry(entry);
        core::ptr::copy(entry.add(GROUND_ENTRY_STRIDE_2801), entry,
                        (count - index - 1) * GROUND_ENTRY_STRIDE_2801);
        len.write_unaligned(count - 1);
    } else if read_u16(count_field) != before {
        // A partial add rewrites the outgoing copy. Match its local stack.
        write_u16(entry.add(0x506), read_u16(count_field));
    }
    action
}

unsafe fn run_hook(ctx: *mut JmpContext, add: PickupFn, site: &SiteConfig) -> u32 {
    if ctx.is_null() {
        return ACTION_CONTINUE;
    }
    let _ = PEBBLE_INSTANT_PICKUP_DBG_HITS.fetch_add(1, Ordering::Relaxed);
    // `addr_of_mut!`: no reference is ever formed to a raw-pointer deref.
    let state = ctx;
    let client = core::ptr::read(core::ptr::addr_of!((*state).rsi)) as *mut u8;
    // The message pointer register is per build: rbx (0) on 2301, rdi (1) on
    // 2801, chosen by the manifest `slots` entry.
    let message = if PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.load(Ordering::Relaxed)
        == MESSAGE_REGISTER_RDI
    {
        core::ptr::read(core::ptr::addr_of!((*state).rdi)) as *mut u8
    } else {
        core::ptr::read(core::ptr::addr_of!((*state).rbx)) as *mut u8
    };
    let index = core::ptr::read(core::ptr::addr_of!((*state).r14));
    if client.is_null() || message.is_null() {
        return ACTION_CONTINUE;
    }
    let tag = read_u64(message.add(MSG_TAG_OFFSET));
    PEBBLE_INSTANT_PICKUP_DBG_LAST_TAG.store(tag, Ordering::Relaxed);
    PEBBLE_INSTANT_PICKUP_DBG_LAST_INDEX.store(index, Ordering::Relaxed);
    let enabled = PEBBLE_INSTANT_PICKUP_ENABLED.load(Ordering::Relaxed) != 0;
    match policy_for_tags(tag, site.tag, site.harvest_tag, enabled) {
        Policy::OtherTag => {
            let _ = PEBBLE_INSTANT_PICKUP_DBG_OTHER_TAG.fetch_add(1, Ordering::Relaxed);
            return ACTION_CONTINUE;
        }
        Policy::Disabled => {
            let _ = PEBBLE_INSTANT_PICKUP_DBG_DISABLED.fetch_add(1, Ordering::Relaxed);
            return ACTION_CONTINUE;
        }
        Policy::Add => {}
    }

    // Copy the 32-byte ItemStack: the add routines mutate the stack they get.
    let mut stack = [0u8; STACK_SIZE];
    core::ptr::copy_nonoverlapping(
        message.add(MSG_STACK_OFFSET),
        stack.as_mut_ptr(),
        STACK_SIZE,
    );
    let item_id = read_u16(stack.as_ptr().add(STACK_ITEM_ID_OFFSET));
    let original_count = read_u16(stack.as_ptr().add(STACK_COUNT_OFFSET));

    if game::module_base() == 0 {
        let _ = PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED.fetch_add(1, Ordering::Relaxed);
        return ACTION_CONTINUE;
    }
    let mut out = [0u8; STACK_SIZE];
    // The pickup wrapper (`0x14037caf0` on 2801, `sub_1402ee0f0` on 2301)
    // returns whatever its last internal call left in rax - on 2801 a
    // successful add can return null after the dealloc of a temporary.  Every
    // game caller ignores the return value and reads the leftover stack from
    // `out` (item id at +0x14, leftover count at +0x16), written right after
    // the inventory add and before any early return.  So never treat a null
    // return as an add failure; the leftover count is the only result.
    let _returned = add(out.as_mut_ptr(), client, stack.as_mut_ptr());
    let leftover = read_u16(out.as_ptr().add(STACK_COUNT_OFFSET));

    PEBBLE_INSTANT_PICKUP_DBG_LAST_ITEM.store(item_id as u64, Ordering::Relaxed);
    PEBBLE_INSTANT_PICKUP_DBG_LAST_COUNT.store(original_count as u64, Ordering::Relaxed);
    PEBBLE_INSTANT_PICKUP_DBG_LAST_LEFTOVER.store(leftover as u64, Ordering::Relaxed);

    match classify(original_count, leftover) {
        AddResult::Full => {
            let _ = PEBBLE_INSTANT_PICKUP_DBG_FULL.fetch_add(1, Ordering::Relaxed);
            ACTION_CONTINUE
        }
        AddResult::Partial => {
            let _ = PEBBLE_INSTANT_PICKUP_DBG_PARTIAL.fetch_add(1, Ordering::Relaxed);
            // Report only the remainder so the drop in the world matches what
            // the player did not receive.
            write_u16(
                message.add(MSG_STACK_OFFSET + STACK_COUNT_OFFSET),
                leftover,
            );
            ACTION_CONTINUE
        }
        AddResult::Added => {
            let _ = PEBBLE_INSTANT_PICKUP_DBG_ADDED.fetch_add(1, Ordering::Relaxed);
            if mark_entry_in(client, index, site) {
                let _ = PEBBLE_INSTANT_PICKUP_DBG_MARKED.fetch_add(1, Ordering::Relaxed);
            } else {
                let _ = PEBBLE_INSTANT_PICKUP_DBG_MARK_FAILED.fetch_add(1, Ordering::Relaxed);
            }
            // The send's success value (`al = 1`); the skip target
            // 0x1401b0817 is `test al, al`, so the game's post-send
            // bookkeeping still runs.
            core::ptr::write(core::ptr::addr_of_mut!((*state).rax), 1);
            ACTION_SKIP
        }
    }
}

// -- trampoline ----------------------------------------------------------- //

extern "C" {
    fn pebble_tramp_instant_pickup_2301();
    fn pebble_tramp_instant_pickup_2801();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_INSTANT_PICKUP_2301: unsafe extern "C" fn() =
    pebble_tramp_instant_pickup_2301;

/// Export read by the launcher: holds the 2801 trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_INSTANT_PICKUP_2801: unsafe extern "C" fn() =
    pebble_tramp_instant_pickup_2801;

crate::pebble_jmp_trampoline!(
    pebble_tramp_instant_pickup_2301,
    pebble_handler_instant_pickup_2301,
    PEBBLE_ORIGINAL_INSTANT_PICKUP_2301,
    PEBBLE_SKIP_INSTANT_PICKUP_2301
);

crate::pebble_jmp_trampoline!(
    pebble_tramp_instant_pickup_2801,
    pebble_handler_instant_pickup_2801,
    PEBBLE_ORIGINAL_INSTANT_PICKUP_2801,
    PEBBLE_SKIP_INSTANT_PICKUP_2801
);

// -- registry -------------------------------------------------------------- //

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
        trampoline_export: "PEBBLE_TRAMP_INSTANT_PICKUP_2301",
        exclude_patches: &[],
    }]
}

// -- test seams ----------------------------------------------------------- //

/// The `rax` the seam starts with, to prove the pass-through paths leave it
/// alone and the pickup path sets it to 1.
pub const TEST_SEED_RAX: u64 = 0xDEAD_BEEF_CAFE_1234;
/// Largest synthetic ground-item vector the seam can build.
pub const MAX_TEST_ENTRIES: usize = 8;
/// Size of the synthetic client image (`GROUND_ITEMS_LEN + 8`).
const CLIENT_IMAGE_SIZE: usize = GROUND_ITEMS_LEN + 8;
/// Size of the synthetic message image.
const MESSAGE_IMAGE_SIZE: usize = 0x160;

/// Capacity of the fake inventory in the test seam (how many items it accepts).
static TEST_CAPACITY: AtomicU32 = AtomicU32::new(0);

/// What one seam run left behind (all `u64` so ctypes matches without padding).
#[repr(C)]
#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
pub struct PickupOutcome {
    /// 0 = ACTION_CONTINUE, 1 = ACTION_SKIP (not the raw action constant).
    pub action: u64,
    /// `ctx.rax` when the handler returned.
    pub rax: u64,
    /// `u16` at `message+0x60+0x16` after the run.
    pub message_count: u64,
    /// The skip flag of the entry at `index` (0 when out of bounds).
    pub marked: u64,
    /// How many entries have the skip flag after the run.
    pub marked_total: u64,
    pub hits: u64,
    pub other_tag: u64,
    pub disabled: u64,
    pub full: u64,
    pub partial: u64,
    pub added: u64,
    pub marked_entries: u64,
    pub mark_failed: u64,
    pub add_failed: u64,
    pub last_item: u64,
    pub last_count: u64,
    pub last_leftover: u64,
    pub last_tag: u64,
    pub last_index: u64,
}

/// The fake inventory: accepts `TEST_CAPACITY` items, writes the leftover
/// stack to `out`, and deliberately clobbers the stack it was given so a
/// handler that passed the message's own stack would show it.
unsafe extern "system" fn test_add(
    out: *mut u8,
    _client: *mut u8,
    stack: *mut u8,
) -> *mut u8 {
    if out.is_null() || stack.is_null() {
        return out;
    }
    let count = read_u16(stack.add(STACK_COUNT_OFFSET)) as u32;
    let added = count.min(TEST_CAPACITY.load(Ordering::SeqCst));
    let leftover = (count - added) as u16;
    core::ptr::copy_nonoverlapping(stack, out, STACK_SIZE);
    write_u16(out.add(STACK_COUNT_OFFSET), leftover);
    // Mutated input stack (the handler must have passed a copy).
    write_u16(stack.add(STACK_COUNT_OFFSET), 0);
    out
}

/// Reset every instant_pickup counter and the run-time switch.
#[no_mangle]
pub extern "C" fn pebble_test_instant_pickup_reset() {
    PEBBLE_INSTANT_PICKUP_ENABLED.store(1, Ordering::SeqCst);
    TEST_CAPACITY.store(0, Ordering::SeqCst);
    for counter in [
        &PEBBLE_INSTANT_PICKUP_DBG_HITS,
        &PEBBLE_INSTANT_PICKUP_DBG_OTHER_TAG,
        &PEBBLE_INSTANT_PICKUP_DBG_DISABLED,
        &PEBBLE_INSTANT_PICKUP_DBG_FULL,
        &PEBBLE_INSTANT_PICKUP_DBG_PARTIAL,
        &PEBBLE_INSTANT_PICKUP_DBG_ADDED,
        &PEBBLE_INSTANT_PICKUP_DBG_MARKED,
        &PEBBLE_INSTANT_PICKUP_DBG_MARK_FAILED,
        &PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED,
        &PEBBLE_INSTANT_PICKUP_DBG_LAST_ITEM,
        &PEBBLE_INSTANT_PICKUP_DBG_LAST_COUNT,
        &PEBBLE_INSTANT_PICKUP_DBG_LAST_LEFTOVER,
        &PEBBLE_INSTANT_PICKUP_DBG_LAST_TAG,
        &PEBBLE_INSTANT_PICKUP_DBG_LAST_INDEX,
    ] {
        counter.store(0, Ordering::SeqCst);
    }
}

/// Run the real hook decision against a synthetic client/message frame.
///
/// `tag` is the `ClientMessage` tag, `enabled` the `instant_pickup.enabled`
/// switch, `item_id`/`count` the `ItemStack` fields, `capacity` how many
/// items the fake inventory accepts, `index` the current ground-item index
/// (`r14`) and `entries` the synthetic vector length.  Writes the outcome to
/// `out` and returns the action constant (2 = continue, 3 = skip).
///
/// # Safety
/// `out` must be null or point to a writable [`PickupOutcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_instant_pickup_run(
    tag: u64,
    enabled: u32,
    item_id: u32,
    count: u32,
    capacity: u32,
    index: u64,
    entries: u32,
    out: *mut PickupOutcome,
) -> u32 {
    if out.is_null() {
        return ACTION_CONTINUE;
    }
    let out = &mut *out;
    *out = PickupOutcome::default();
    let previous_enabled = PEBBLE_INSTANT_PICKUP_ENABLED.load(Ordering::SeqCst);
    let previous_register = PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.load(Ordering::SeqCst);
    pebble_test_instant_pickup_reset();
    PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(MESSAGE_REGISTER_RBX, Ordering::SeqCst);
    PEBBLE_INSTANT_PICKUP_ENABLED.store(if enabled != 0 { 1 } else { 0 }, Ordering::SeqCst);
    TEST_CAPACITY.store(capacity, Ordering::SeqCst);

    static mut CLIENT: [u8; CLIENT_IMAGE_SIZE] = [0; CLIENT_IMAGE_SIZE];
    static mut MESSAGE: [u8; MESSAGE_IMAGE_SIZE] = [0; MESSAGE_IMAGE_SIZE];
    static mut ENTRIES: [u8; GROUND_ENTRY_STRIDE * MAX_TEST_ENTRIES] =
        [0; GROUND_ENTRY_STRIDE * MAX_TEST_ENTRIES];

    let client = core::ptr::addr_of_mut!(CLIENT) as *mut u8;
    let message = core::ptr::addr_of_mut!(MESSAGE) as *mut u8;
    let entries_buffer = core::ptr::addr_of_mut!(ENTRIES) as *mut u8;
    core::ptr::write_bytes(client, 0, CLIENT_IMAGE_SIZE);
    core::ptr::write_bytes(message, 0, MESSAGE_IMAGE_SIZE);
    core::ptr::write_bytes(
        entries_buffer,
        0,
        GROUND_ENTRY_STRIDE * MAX_TEST_ENTRIES,
    );

    let entries = if entries as usize > MAX_TEST_ENTRIES {
        MAX_TEST_ENTRIES
    } else {
        entries as usize
    };
    core::ptr::write_unaligned(
        client.add(GROUND_ITEMS_PTR).cast::<u64>(),
        entries_buffer as u64,
    );
    core::ptr::write_unaligned(
        client.add(GROUND_ITEMS_LEN).cast::<u64>(),
        entries as u64,
    );
    for entry in 0..MAX_TEST_ENTRIES {
        let at = entries_buffer.add(entry * GROUND_ENTRY_STRIDE);
        core::ptr::write_unaligned(at.add(GROUND_ENTRY_ENTITY_ID).cast::<u64>(),
                                    0x1000 + entry as u64);
    }

    core::ptr::write_unaligned(message.cast::<u64>(), tag);
    let stack = message.add(MSG_STACK_OFFSET);
    core::ptr::write_unaligned(stack.add(STACK_ITEM_ID_OFFSET).cast::<u16>(),
                                item_id as u16);
    core::ptr::write_unaligned(stack.add(STACK_COUNT_OFFSET).cast::<u16>(),
                                count as u16);
    let cell = message.add(MSG_CELL_OFFSET);
    core::ptr::write_unaligned(cell.cast::<i32>(), 11);
    core::ptr::write_unaligned(cell.add(4).cast::<i32>(), 64);
    core::ptr::write_unaligned(cell.add(8).cast::<i32>(), 13);
    core::ptr::write_unaligned(message.add(MSG_STATE_OFFSET).cast::<u16>(), 7);

    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = TEST_SEED_RAX;
    ctx.rbp = client as u64;
    ctx.rbx = message as u64;
    ctx.rsi = client as u64;
    ctx.r14 = index;

    let action = run_hook(&mut ctx, test_add, &SITE_2301);
    let mut marked_total = 0u64;
    for entry in 0..entries {
        let flag = read_u8(entries_buffer.add(entry * GROUND_ENTRY_STRIDE + GROUND_ENTRY_SKIP));
        if flag != 0 {
            marked_total += 1;
        }
    }
    let marked = if (index as usize) < entries {
        read_u8(entries_buffer.add(index as usize * GROUND_ENTRY_STRIDE + GROUND_ENTRY_SKIP))
            as u64
    } else {
        0
    };

    out.action = if action == ACTION_SKIP { 1 } else { 0 };
    out.rax = ctx.rax;
    out.message_count = read_u16(stack.add(STACK_COUNT_OFFSET)) as u64;
    out.marked = marked;
    out.marked_total = marked_total;
    out.hits = PEBBLE_INSTANT_PICKUP_DBG_HITS.load(Ordering::SeqCst);
    out.other_tag = PEBBLE_INSTANT_PICKUP_DBG_OTHER_TAG.load(Ordering::SeqCst);
    out.disabled = PEBBLE_INSTANT_PICKUP_DBG_DISABLED.load(Ordering::SeqCst);
    out.full = PEBBLE_INSTANT_PICKUP_DBG_FULL.load(Ordering::SeqCst);
    out.partial = PEBBLE_INSTANT_PICKUP_DBG_PARTIAL.load(Ordering::SeqCst);
    out.added = PEBBLE_INSTANT_PICKUP_DBG_ADDED.load(Ordering::SeqCst);
    out.marked_entries = PEBBLE_INSTANT_PICKUP_DBG_MARKED.load(Ordering::SeqCst);
    out.mark_failed = PEBBLE_INSTANT_PICKUP_DBG_MARK_FAILED.load(Ordering::SeqCst);
    out.add_failed = PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED.load(Ordering::SeqCst);
    out.last_item = PEBBLE_INSTANT_PICKUP_DBG_LAST_ITEM.load(Ordering::SeqCst);
    out.last_count = PEBBLE_INSTANT_PICKUP_DBG_LAST_COUNT.load(Ordering::SeqCst);
    out.last_leftover = PEBBLE_INSTANT_PICKUP_DBG_LAST_LEFTOVER.load(Ordering::SeqCst);
    out.last_tag = PEBBLE_INSTANT_PICKUP_DBG_LAST_TAG.load(Ordering::SeqCst);
    out.last_index = PEBBLE_INSTANT_PICKUP_DBG_LAST_INDEX.load(Ordering::SeqCst);
    // Leave the run-time switch as the test found it.
    PEBBLE_INSTANT_PICKUP_ENABLED.store(previous_enabled, Ordering::SeqCst);
    PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(previous_register, Ordering::SeqCst);
    action
}

/// Size of the synthetic 2801 client image (`GROUND_ITEMS_LEN_2801 + 8`).
const CLIENT_IMAGE_SIZE_2801: usize = GROUND_ITEMS_LEN_2801 + 8;

/// Run the 2801 hook decision against a synthetic client/message frame.
///
/// Same contract as [`pebble_test_instant_pickup_run`], with the 2801 site
/// constants and the 2801 register layout: the message pointer is in `rdi`
/// (the `PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER` slot is set to
/// [`MESSAGE_REGISTER_RDI`] for the run, and `rbx` carries a decoy so a
/// handler reading the 2301 register would fail the check).
///
/// # Safety
/// `out` must be null or point to a writable [`PickupOutcome`].
#[no_mangle]
pub unsafe extern "C" fn pebble_test_instant_pickup_run_2801(
    tag: u64,
    enabled: u32,
    item_id: u32,
    count: u32,
    capacity: u32,
    index: u64,
    entries: u32,
    out: *mut PickupOutcome,
) -> u32 {
    if out.is_null() {
        return ACTION_CONTINUE;
    }
    let out = &mut *out;
    *out = PickupOutcome::default();
    let previous_enabled = PEBBLE_INSTANT_PICKUP_ENABLED.load(Ordering::SeqCst);
    let previous_register = PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.load(Ordering::SeqCst);
    pebble_test_instant_pickup_reset();
    PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(MESSAGE_REGISTER_RDI, Ordering::SeqCst);
    PEBBLE_INSTANT_PICKUP_ENABLED.store(if enabled != 0 { 1 } else { 0 }, Ordering::SeqCst);
    TEST_CAPACITY.store(capacity, Ordering::SeqCst);

    static mut CLIENT_2801: [u8; CLIENT_IMAGE_SIZE_2801] = [0; CLIENT_IMAGE_SIZE_2801];
    static mut MESSAGE_2801: [u8; MESSAGE_IMAGE_SIZE] = [0; MESSAGE_IMAGE_SIZE];
    static mut ENTRIES_2801: [u8; GROUND_ENTRY_STRIDE_2801 * MAX_TEST_ENTRIES] =
        [0; GROUND_ENTRY_STRIDE_2801 * MAX_TEST_ENTRIES];

    let client = core::ptr::addr_of_mut!(CLIENT_2801) as *mut u8;
    let message = core::ptr::addr_of_mut!(MESSAGE_2801) as *mut u8;
    let entries_buffer = core::ptr::addr_of_mut!(ENTRIES_2801) as *mut u8;
    core::ptr::write_bytes(client, 0, CLIENT_IMAGE_SIZE_2801);
    core::ptr::write_bytes(message, 0, MESSAGE_IMAGE_SIZE);
    core::ptr::write_bytes(
        entries_buffer,
        0,
        GROUND_ENTRY_STRIDE_2801 * MAX_TEST_ENTRIES,
    );

    let entries = if entries as usize > MAX_TEST_ENTRIES {
        MAX_TEST_ENTRIES
    } else {
        entries as usize
    };
    core::ptr::write_unaligned(
        client.add(GROUND_ITEMS_PTR_2801).cast::<u64>(),
        entries_buffer as u64,
    );
    core::ptr::write_unaligned(
        client.add(GROUND_ITEMS_LEN_2801).cast::<u64>(),
        entries as u64,
    );
    for entry in 0..MAX_TEST_ENTRIES {
        let at = entries_buffer.add(entry * GROUND_ENTRY_STRIDE_2801);
        core::ptr::write_unaligned(at.add(GROUND_ENTRY_ENTITY_ID_2801).cast::<u64>(),
                                    0x1000 + entry as u64);
    }

    core::ptr::write_unaligned(message.cast::<u64>(), tag);
    let stack = message.add(MSG_STACK_OFFSET);
    core::ptr::write_unaligned(stack.add(STACK_ITEM_ID_OFFSET).cast::<u16>(),
                                item_id as u16);
    core::ptr::write_unaligned(stack.add(STACK_COUNT_OFFSET).cast::<u16>(),
                                count as u16);
    let cell = message.add(MSG_CELL_OFFSET);
    core::ptr::write_unaligned(cell.cast::<i32>(), 11);
    core::ptr::write_unaligned(cell.add(4).cast::<i32>(), 64);
    core::ptr::write_unaligned(cell.add(8).cast::<i32>(), 13);
    core::ptr::write_unaligned(message.add(MSG_STATE_OFFSET).cast::<u16>(), 7);

    let mut ctx: JmpContext = core::mem::zeroed();
    ctx.rax = TEST_SEED_RAX;
    ctx.rbp = client as u64;
    ctx.rbx = client as u64; // decoy: on 2801 the message is in rdi
    ctx.rdi = message as u64;
    ctx.rsi = client as u64;
    ctx.r14 = index;

    let action = run_hook(&mut ctx, test_add, &SITE_2801);
    let mut marked_total = 0u64;
    for entry in 0..entries {
        let flag = read_u8(
            entries_buffer.add(entry * GROUND_ENTRY_STRIDE_2801 + GROUND_ENTRY_SKIP_2801),
        );
        if flag != 0 {
            marked_total += 1;
        }
    }
    let marked = if (index as usize) < entries {
        read_u8(
            entries_buffer.add(
                index as usize * GROUND_ENTRY_STRIDE_2801 + GROUND_ENTRY_SKIP_2801,
            ),
        ) as u64
    } else {
        0
    };

    out.action = if action == ACTION_SKIP { 1 } else { 0 };
    out.rax = ctx.rax;
    out.message_count = read_u16(stack.add(STACK_COUNT_OFFSET)) as u64;
    out.marked = marked;
    out.marked_total = marked_total;
    out.hits = PEBBLE_INSTANT_PICKUP_DBG_HITS.load(Ordering::SeqCst);
    out.other_tag = PEBBLE_INSTANT_PICKUP_DBG_OTHER_TAG.load(Ordering::SeqCst);
    out.disabled = PEBBLE_INSTANT_PICKUP_DBG_DISABLED.load(Ordering::SeqCst);
    out.full = PEBBLE_INSTANT_PICKUP_DBG_FULL.load(Ordering::SeqCst);
    out.partial = PEBBLE_INSTANT_PICKUP_DBG_PARTIAL.load(Ordering::SeqCst);
    out.added = PEBBLE_INSTANT_PICKUP_DBG_ADDED.load(Ordering::SeqCst);
    out.marked_entries = PEBBLE_INSTANT_PICKUP_DBG_MARKED.load(Ordering::SeqCst);
    out.mark_failed = PEBBLE_INSTANT_PICKUP_DBG_MARK_FAILED.load(Ordering::SeqCst);
    out.add_failed = PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED.load(Ordering::SeqCst);
    out.last_item = PEBBLE_INSTANT_PICKUP_DBG_LAST_ITEM.load(Ordering::SeqCst);
    out.last_count = PEBBLE_INSTANT_PICKUP_DBG_LAST_COUNT.load(Ordering::SeqCst);
    out.last_leftover = PEBBLE_INSTANT_PICKUP_DBG_LAST_LEFTOVER.load(Ordering::SeqCst);
    out.last_tag = PEBBLE_INSTANT_PICKUP_DBG_LAST_TAG.load(Ordering::SeqCst);
    out.last_index = PEBBLE_INSTANT_PICKUP_DBG_LAST_INDEX.load(Ordering::SeqCst);
    // Leave the run-time switch and the register slot as the test found them.
    PEBBLE_INSTANT_PICKUP_ENABLED.store(previous_enabled, Ordering::SeqCst);
    PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(previous_register, Ordering::SeqCst);
    action
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::game::{rva, IMAGE_BASE};

    static TEST_LOCK: std::sync::Mutex<()> = std::sync::Mutex::new(());

    #[test]
    fn documented_addresses() {
        assert_eq!(rva(HOOK_VA), 0x1B0808);
        assert_eq!(rva(RESUME_VA), 0x1B080F);
        assert_eq!(rva(SKIP_VA), 0x1B0817);
        assert_eq!(rva(PICKUP_FN_VA), 0x2EE0F0);
        assert_eq!(IMAGE_BASE + 0x1B0808, HOOK_VA);
        assert_eq!(HOOK_VA + ORIGINAL.len(), RESUME_VA);
        assert_eq!(ORIGINAL, &[0x48, 0x8D, 0x8E, 0xD0, 0x53, 0x00, 0x00]);
        assert_eq!(CLIENT_CHANNEL_OFFSET, 0x53D0);
        assert_eq!(TAG_MINE_GROUND_ITEM, 0x94);
        assert_eq!((MSG_STACK_OFFSET, STACK_ITEM_ID_OFFSET, STACK_COUNT_OFFSET),
                   (0x60, 0x14, 0x16));
        assert_eq!((MSG_CELL_OFFSET, MSG_STATE_OFFSET), (0xA0, 0xAC));
        assert_eq!((GROUND_ITEMS_PTR, GROUND_ITEMS_LEN), (0x18930, 0x18938));
        assert_eq!((GROUND_ENTRY_STRIDE, GROUND_ENTRY_SKIP), (0x408, 0x3FE));
    }

    #[test]
    fn the_default_switch_is_on() {
        let _guard = TEST_LOCK.lock().unwrap();
        pebble_test_instant_pickup_reset();
        assert_eq!(PEBBLE_INSTANT_PICKUP_ENABLED.load(Ordering::SeqCst), 1);
    }

    #[test]
    fn policy_only_adds_the_mine_ground_item_tag_while_enabled() {
        assert_eq!(policy_for(0x94, true), Policy::Add);
        assert_eq!(policy_for(0x94, false), Policy::Disabled);
        assert_eq!(policy_for(0x95, true), Policy::OtherTag);
        assert_eq!(policy_for(0x8D, true), Policy::OtherTag);
        assert_eq!(policy_for(0, true), Policy::OtherTag);
        assert_eq!(policy_for(0x94, false), Policy::Disabled);
    }

    #[test]
    fn classify_handles_added_full_and_partial() {
        assert_eq!(classify(1, 0), AddResult::Added);
        assert_eq!(classify(64, 0), AddResult::Added);
        assert_eq!(classify(1, 1), AddResult::Full);
        assert_eq!(classify(64, 64), AddResult::Full);
        assert_eq!(classify(64, 65), AddResult::Full);
        assert_eq!(classify(64, 63), AddResult::Partial);
        assert_eq!(classify(2, 1), AddResult::Partial);
        // A zero-count stack with zero leftover counts as added (nothing left).
        assert_eq!(classify(0, 0), AddResult::Added);
    }

    #[test]
    fn mark_entry_is_bound_checked() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut client = [0u8; GROUND_ITEMS_LEN + 8];
        let mut entries = [0u8; GROUND_ENTRY_STRIDE * 3];
        let client_ptr = client.as_mut_ptr();
        let entries_ptr = entries.as_mut_ptr();
        unsafe {
            // Count 3, base set: entries 0..3 can be marked, 3+ cannot.
            core::ptr::write_unaligned(client_ptr.add(GROUND_ITEMS_PTR).cast::<u64>(),
                                       entries_ptr as u64);
            core::ptr::write_unaligned(client_ptr.add(GROUND_ITEMS_LEN).cast::<u64>(), 3);
            assert!(mark_entry(client_ptr, 0));
            assert!(mark_entry(client_ptr, 2));
            assert_eq!(entries[0 * GROUND_ENTRY_STRIDE + GROUND_ENTRY_SKIP], 1);
            assert_eq!(entries[1 * GROUND_ENTRY_STRIDE + GROUND_ENTRY_SKIP], 0);
            assert_eq!(entries[2 * GROUND_ENTRY_STRIDE + GROUND_ENTRY_SKIP], 1);
            assert!(!mark_entry(client_ptr, 3), "index == count");
            assert!(!mark_entry(client_ptr, u64::MAX), "huge index");
            assert_eq!(entries[0], 0, "entry[0] itself is untouched");
            // Null base.
            core::ptr::write_unaligned(client_ptr.add(GROUND_ITEMS_PTR).cast::<u64>(), 0);
            assert!(!mark_entry(client_ptr, 0));
            // Null client.
            assert!(!mark_entry(core::ptr::null_mut(), 0));
        }
    }

    #[test]
    fn full_add_skips_the_send_and_marks_the_entry() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe {
            let action = pebble_test_instant_pickup_run(
                0x94, 1, 3, 1, 10, 2, 5, &mut out,
            );
            assert_eq!(action, ACTION_SKIP);
        }
        assert_eq!(out.action, 1);
        assert_eq!(out.rax, 1);
        // The fake add clobbered its input stack; the message stack must be
        // untouched (that proves the handler passed a copy).
        assert_eq!(out.message_count, 1);
        assert_eq!(out.marked, 1);
        assert_eq!(out.marked_total, 1);
        assert_eq!(out.hits, 1);
        assert_eq!(out.added, 1);
        assert_eq!(out.marked_entries, 1);
        assert_eq!(out.mark_failed, 0);
        assert_eq!(out.last_item, 3);
        assert_eq!(out.last_count, 1);
        assert_eq!(out.last_leftover, 0);
        assert_eq!(out.last_index, 2);
    }

    #[test]
    fn full_add_marks_entry_zero_too() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe { pebble_test_instant_pickup_run(0x94, 1, 9, 2, 2, 0, 1, &mut out) };
        assert_eq!(out.action, 1);
        assert_eq!(out.marked, 1);
        assert_eq!(out.marked_total, 1);
        assert_eq!(out.rax, 1);
    }

    #[test]
    fn a_full_inventory_sends_the_message_unchanged() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe { pebble_test_instant_pickup_run(0x94, 1, 3, 5, 0, 0, 4, &mut out) };
        assert_eq!(out.action, 0, "continue");
        assert_eq!(out.rax, TEST_SEED_RAX, "rax left alone");
        assert_eq!(out.message_count, 5, "message count unchanged");
        assert_eq!(out.marked, 0);
        assert_eq!(out.marked_total, 0);
        assert_eq!(out.full, 1);
        assert_eq!(out.added, 0);
        assert_eq!(out.partial, 0);
        assert_eq!(out.last_leftover, 5);
    }

    #[test]
    fn a_partial_add_reports_only_the_leftover() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe { pebble_test_instant_pickup_run(0x94, 1, 3, 5, 2, 1, 4, &mut out) };
        assert_eq!(out.action, 0, "continue");
        assert_eq!(out.rax, TEST_SEED_RAX);
        assert_eq!(out.message_count, 3, "leftover written into the message copy");
        assert_eq!(out.marked, 0);
        assert_eq!(out.marked_total, 0);
        assert_eq!(out.partial, 1);
        assert_eq!(out.full, 0);
        assert_eq!(out.added, 0);
        assert_eq!(out.last_leftover, 3);
    }

    #[test]
    fn other_tags_and_the_disabled_switch_pass_through() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe { pebble_test_instant_pickup_run(0x95, 1, 3, 5, 10, 0, 4, &mut out) };
        assert_eq!(out.action, 0);
        assert_eq!(out.rax, TEST_SEED_RAX);
        assert_eq!(out.message_count, 5);
        assert_eq!(out.other_tag, 1);
        assert_eq!(out.added, 0);
        assert_eq!(out.marked_total, 0);
        unsafe { pebble_test_instant_pickup_run(0x8D, 1, 3, 5, 10, 0, 4, &mut out) };
        assert_eq!(out.other_tag, 1);
        assert_eq!(out.added, 0);

        unsafe { pebble_test_instant_pickup_run(0x94, 0, 3, 5, 10, 0, 4, &mut out) };
        assert_eq!(out.action, 0);
        assert_eq!(out.rax, TEST_SEED_RAX);
        assert_eq!(out.message_count, 5);
        assert_eq!(out.disabled, 1);
        assert_eq!(out.added, 0);
        assert_eq!(out.marked_total, 0);
    }

    #[test]
    fn out_of_bounds_entry_mark_fails_softly_and_still_skips_the_send() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        // Index == count (4): cannot mark, but the item was added, so the
        // send is still skipped.
        unsafe { pebble_test_instant_pickup_run(0x94, 1, 3, 1, 10, 4, 4, &mut out) };
        assert_eq!(out.action, 1);
        assert_eq!(out.rax, 1);
        assert_eq!(out.marked, 0);
        assert_eq!(out.marked_total, 0);
        assert_eq!(out.added, 1);
        assert_eq!(out.marked_entries, 0);
        assert_eq!(out.mark_failed, 1);
    }

    #[test]
    fn registry_describes_the_jmp_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].original, ORIGINAL);
        assert_eq!(hooks[0].entry, Entry::Jmp { resume: RESUME_VA, skip: SKIP_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_INSTANT_PICKUP_2301");
        assert!(hooks[0].exclude_patches.is_empty());
    }

    #[test]
    fn documented_2801_addresses() {
        assert_eq!(rva(HOOK_VA_2801), 0x2075D2);
        assert_eq!(rva(RESUME_VA_2801), 0x2075D9);
        assert_eq!(rva(SKIP_VA_2801), 0x206240);
        assert_eq!(rva(QUEUE_CALL_VA_2801), 0x2075DC);
        assert_eq!(rva(PICKUP_FN_VA_2801), 0x37CAF0);
        assert_eq!(IMAGE_BASE + 0x2075D2, HOOK_VA_2801);
        assert_eq!(HOOK_VA_2801 + ORIGINAL_2801.len(), RESUME_VA_2801);
        assert_eq!(ORIGINAL_2801,
                   &[0x48, 0x8D, 0x8E, 0x10, 0x10, 0x00, 0x00]);
        // `mov rdx, rdi` then `call 0x141514a50`.
        assert_eq!(RESUME_VA_2801 + 3, QUEUE_CALL_VA_2801);
        // The tags come from the 2801 ClientMessage serializer.
        assert_eq!(TAG_MINE_GROUND_ITEM_2801, 0xB3);
        assert_eq!(TAG_HARVEST_GROUND_ITEM_2801, 0xB4);
        assert_eq!(TAG_THROW_GROUND_ITEM_2801, 0xB5);
        assert_eq!(TAG_DROP_GROUND_ITEM_2801, 0xAC);
        assert_ne!(TAG_MINE_GROUND_ITEM_2801, TAG_HARVEST_GROUND_ITEM_2801);
        // The 2801 message layout is the 2301 one.
        assert_eq!((MSG_TAG_OFFSET, MSG_STACK_OFFSET, STACK_COUNT_OFFSET),
                   (0x00, 0x60, 0x16));
        assert_eq!((MSG_CELL_OFFSET, MSG_STATE_OFFSET), (0xA0, 0xAC));
        assert_eq!(CLIENT_CHANNEL_OFFSET_2801, 0x1010);
        assert_eq!((GROUND_ITEMS_PTR_2801, GROUND_ITEMS_LEN_2801),
                   (0x19BD0, 0x19BD8));
        assert_eq!((GROUND_ENTRY_STRIDE_2801, GROUND_ENTRY_SKIP_2801),
                   (0xB90, 0xB8A));
        assert_eq!((GROUND_ENTRY_PENDING_2801, GROUND_ENTRY_OLD_SEND_2801),
                   (0xB89, 0xB7C));
        assert_eq!(GROUND_ENTRY_ENTITY_ID_2801, 0x750);
    }

    #[test]
    fn policy_for_tag_only_adds_the_builds_mine_tag() {
        assert_eq!(policy_for_tag(0xB3, TAG_MINE_GROUND_ITEM_2801, true), Policy::Add);
        assert_eq!(policy_for_tag(0xB3, TAG_MINE_GROUND_ITEM_2801, false), Policy::Disabled);
        assert_eq!(policy_for_tag(0xB4, TAG_MINE_GROUND_ITEM_2801, true), Policy::OtherTag);
        assert_eq!(policy_for_tag(0xB5, TAG_MINE_GROUND_ITEM_2801, true), Policy::OtherTag);
        assert_eq!(policy_for_tag(0xAC, TAG_MINE_GROUND_ITEM_2801, true), Policy::OtherTag);
        assert_eq!(policy_for_tag(0x94, TAG_MINE_GROUND_ITEM_2801, true), Policy::OtherTag);
    }

    #[test]
    fn policy_for_tags_adds_mine_and_harvest_on_2801() {
        let harvest = Some(TAG_HARVEST_GROUND_ITEM_2801);
        assert_eq!(policy_for_tags(0xB3, TAG_MINE_GROUND_ITEM_2801, harvest, true), Policy::Add);
        assert_eq!(policy_for_tags(0xB4, TAG_MINE_GROUND_ITEM_2801, harvest, true), Policy::Add);
        assert_eq!(policy_for_tags(0xB3, TAG_MINE_GROUND_ITEM_2801, harvest, false), Policy::Disabled);
        assert_eq!(policy_for_tags(0xB4, TAG_MINE_GROUND_ITEM_2801, harvest, false), Policy::Disabled);
        assert_eq!(policy_for_tags(0xB5, TAG_MINE_GROUND_ITEM_2801, harvest, true), Policy::OtherTag);
        assert_eq!(policy_for_tags(0xAC, TAG_MINE_GROUND_ITEM_2801, harvest, true), Policy::OtherTag);
        assert_eq!(policy_for_tags(0x94, TAG_MINE_GROUND_ITEM_2801, harvest, true), Policy::OtherTag);
        // 2301 has no harvest split: 0xB4 is an ordinary other tag.
        assert_eq!(policy_for_tags(0xB4, TAG_MINE_GROUND_ITEM, None, true), Policy::OtherTag);
        assert_eq!(policy_for_tags(0xB3, TAG_MINE_GROUND_ITEM_2801, None, true), Policy::Add);
    }

    #[test]
    fn mark_entry_in_is_bound_checked_2801() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut client = [0u8; CLIENT_IMAGE_SIZE_2801];
        let mut entries = [0u8; GROUND_ENTRY_STRIDE_2801 * 3];
        let client_ptr = client.as_mut_ptr();
        let entries_ptr = entries.as_mut_ptr();
        unsafe {
            core::ptr::write_unaligned(
                client_ptr.add(GROUND_ITEMS_PTR_2801).cast::<u64>(),
                entries_ptr as u64,
            );
            core::ptr::write_unaligned(
                client_ptr.add(GROUND_ITEMS_LEN_2801).cast::<u64>(),
                3,
            );
            assert!(mark_entry_in(client_ptr, 0, &SITE_2801));
            assert!(mark_entry_in(client_ptr, 2, &SITE_2801));
            assert_eq!(entries[0 * GROUND_ENTRY_STRIDE_2801 + GROUND_ENTRY_SKIP_2801], 1);
            assert_eq!(entries[1 * GROUND_ENTRY_STRIDE_2801 + GROUND_ENTRY_SKIP_2801], 0);
            assert_eq!(entries[2 * GROUND_ENTRY_STRIDE_2801 + GROUND_ENTRY_SKIP_2801], 1);
            assert!(!mark_entry_in(client_ptr, 3, &SITE_2801), "index == count");
            assert!(!mark_entry_in(client_ptr, u64::MAX, &SITE_2801), "huge index");
            assert_eq!(entries[0], 0, "entry[0] itself is untouched");
            core::ptr::write_unaligned(
                client_ptr.add(GROUND_ITEMS_PTR_2801).cast::<u64>(),
                0,
            );
            assert!(!mark_entry_in(client_ptr, 0, &SITE_2801));
            assert!(!mark_entry_in(core::ptr::null_mut(), 0, &SITE_2801));
        }
    }

    #[test]
    fn the_2801_seam_reads_rdi_and_marks_the_2801_entry() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe {
            let action = pebble_test_instant_pickup_run_2801(
                0xB3, 1, 3, 1, 10, 2, 5, &mut out,
            );
            assert_eq!(action, ACTION_SKIP);
        }
        assert_eq!(out.action, 1);
        assert_eq!(out.rax, 1);
        assert_eq!(out.message_count, 1);
        assert_eq!(out.marked, 1);
        assert_eq!(out.marked_total, 1);
        assert_eq!(out.hits, 1);
        assert_eq!(out.added, 1);
        assert_eq!(out.marked_entries, 1);
        assert_eq!(out.mark_failed, 0);
        assert_eq!(out.last_tag, 0xB3);
        assert_eq!(out.last_item, 3);
        assert_eq!(out.last_count, 1);
        assert_eq!(out.last_leftover, 0);
        assert_eq!(out.last_index, 2);
        // The slot is left at its default after the seam.
        assert_eq!(PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.load(Ordering::SeqCst),
                   MESSAGE_REGISTER_RBX);
    }

    #[test]
    fn the_2801_seam_adds_harvest_tags_like_mine() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe {
            let action = pebble_test_instant_pickup_run_2801(
                0xB4, 1, 3, 1, 10, 2, 5, &mut out,
            );
            assert_eq!(action, ACTION_SKIP);
        }
        assert_eq!(out.action, 1);
        assert_eq!(out.rax, 1);
        assert_eq!(out.message_count, 1);
        assert_eq!(out.marked, 1);
        assert_eq!(out.marked_total, 1);
        assert_eq!(out.added, 1);
        assert_eq!(out.other_tag, 0);
        assert_eq!(out.disabled, 0);
        assert_eq!(out.last_tag, 0xB4);
        assert_eq!(out.last_item, 3);
        assert_eq!(out.last_count, 1);
        assert_eq!(out.last_leftover, 0);
        assert_eq!(out.last_index, 2);

        unsafe { pebble_test_instant_pickup_run_2801(0xB4, 0, 3, 5, 10, 0, 4, &mut out) };
        assert_eq!(out.action, 0);
        assert_eq!(out.disabled, 1);
        assert_eq!(out.added, 0);

        unsafe { pebble_test_instant_pickup_run_2801(0xB4, 1, 3, 5, 0, 0, 4, &mut out) };
        assert_eq!(out.action, 0, "continue");
        assert_eq!(out.full, 1);
        assert_eq!(out.marked_total, 0);

        unsafe { pebble_test_instant_pickup_run_2801(0xB4, 1, 3, 5, 2, 1, 4, &mut out) };
        assert_eq!(out.action, 0, "continue");
        assert_eq!(out.partial, 1);
        assert_eq!(out.message_count, 3, "leftover written into the message copy");
        assert_eq!(out.marked_total, 0);
    }

    #[test]
    fn the_2801_seam_passes_other_tags_through() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        for tag in [0xB5u64, 0xAC, 0x94] {
            unsafe {
                pebble_test_instant_pickup_run_2801(tag, 1, 3, 5, 10, 0, 4, &mut out);
            }
            assert_eq!(out.action, 0, "tag {tag:#x}");
            assert_eq!(out.rax, TEST_SEED_RAX, "tag {tag:#x}");
            assert_eq!(out.message_count, 5, "tag {tag:#x}");
            assert_eq!(out.other_tag, 1, "tag {tag:#x}");
            assert_eq!(out.added, 0, "tag {tag:#x}");
            assert_eq!(out.marked_total, 0, "tag {tag:#x}");
        }
        unsafe { pebble_test_instant_pickup_run_2801(0xB3, 0, 3, 5, 10, 0, 4, &mut out) };
        assert_eq!(out.action, 0);
        assert_eq!(out.disabled, 1);
        assert_eq!(out.added, 0);
    }

    #[test]
    fn the_2801_seam_handles_full_and_partial_inventories() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        unsafe { pebble_test_instant_pickup_run_2801(0xB3, 1, 3, 5, 0, 0, 4, &mut out) };
        assert_eq!(out.action, 0, "continue");
        assert_eq!(out.rax, TEST_SEED_RAX);
        assert_eq!(out.message_count, 5);
        assert_eq!(out.full, 1);
        assert_eq!(out.marked_total, 0);

        unsafe { pebble_test_instant_pickup_run_2801(0xB3, 1, 3, 5, 2, 1, 4, &mut out) };
        assert_eq!(out.action, 0, "continue");
        assert_eq!(out.rax, TEST_SEED_RAX);
        assert_eq!(out.message_count, 3, "leftover written into the message copy");
        assert_eq!(out.partial, 1);
        assert_eq!(out.marked_total, 0);

        // Out-of-bounds mark: added, send skipped, mark fails softly.
        unsafe { pebble_test_instant_pickup_run_2801(0xB3, 1, 3, 1, 10, 4, 4, &mut out) };
        assert_eq!(out.action, 1);
        assert_eq!(out.marked, 0);
        assert_eq!(out.marked_entries, 0);
        assert_eq!(out.mark_failed, 1);
    }

    /// A pickup wrapper that adds the whole stack but returns null (the 2801
    /// wrapper does after its temporary dealloc): the leftover in `out` is
    /// what decides, so the item still counts as added and the send is skipped.
    unsafe extern "system" fn test_add_null(
        out: *mut u8,
        _client: *mut u8,
        stack: *mut u8,
    ) -> *mut u8 {
        if out.is_null() || stack.is_null() {
            return core::ptr::null_mut();
        }
        core::ptr::copy_nonoverlapping(stack, out, STACK_SIZE);
        write_u16(out.add(STACK_COUNT_OFFSET), 0);
        core::ptr::null_mut()
    }

    #[test]
    fn a_null_return_from_the_wrapper_still_uses_the_leftover() {
        let _guard = TEST_LOCK.lock().unwrap();
        static mut CLIENT_NULL: [u8; CLIENT_IMAGE_SIZE_2801] = [0; CLIENT_IMAGE_SIZE_2801];
        static mut MESSAGE_NULL: [u8; MESSAGE_IMAGE_SIZE] = [0; MESSAGE_IMAGE_SIZE];
        let client = core::ptr::addr_of_mut!(CLIENT_NULL) as *mut u8;
        let message = core::ptr::addr_of_mut!(MESSAGE_NULL) as *mut u8;
        pebble_test_instant_pickup_reset();
        PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(MESSAGE_REGISTER_RDI, Ordering::SeqCst);
        unsafe {
            core::ptr::write_bytes(client, 0, CLIENT_IMAGE_SIZE_2801);
            core::ptr::write_bytes(message, 0, MESSAGE_IMAGE_SIZE);
            core::ptr::write_unaligned(message.cast::<u64>(), 0xB4);
            core::ptr::write_unaligned(
                message.add(MSG_STACK_OFFSET + STACK_ITEM_ID_OFFSET).cast::<u16>(), 3);
            core::ptr::write_unaligned(
                message.add(MSG_STACK_OFFSET + STACK_COUNT_OFFSET).cast::<u16>(), 1);
        }
        let mut ctx: JmpContext = unsafe { core::mem::zeroed() };
        ctx.rax = TEST_SEED_RAX;
        ctx.rbx = client as u64;
        ctx.rdi = message as u64;
        ctx.rsi = client as u64;
        let action = unsafe { run_hook(&mut ctx, test_add_null, &SITE_2801) };
        assert_eq!(action, ACTION_SKIP);
        assert_eq!(ctx.rax, 1);
        assert_eq!(PEBBLE_INSTANT_PICKUP_DBG_ADDED.load(Ordering::SeqCst), 1);
        assert_eq!(PEBBLE_INSTANT_PICKUP_DBG_ADD_FAILED.load(Ordering::SeqCst), 0);
        assert_eq!(PEBBLE_INSTANT_PICKUP_DBG_LAST_TAG.load(Ordering::SeqCst), 0xB4);
        assert_eq!(unsafe {
            read_u16(message.add(MSG_STACK_OFFSET + STACK_COUNT_OFFSET))
        }, 1, "the message copy is untouched");
        PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(MESSAGE_REGISTER_RBX, Ordering::SeqCst);
    }

    #[test]
    fn batch_2801_preserves_sorted_candidates_and_budget() {
        let mut frame = [0u64; 22];
        let mut indices = [2u64, 4, 0, 3, 1];
        let mut ctx: JmpContext = unsafe { core::mem::zeroed() };
        ctx.rsp = frame.as_mut_ptr() as u64;
        ctx.r12 = indices.as_mut_ptr() as u64 + 8;
        ctx.r14 = 2;
        frame[0xa0 / 8] = ctx.r12 + 32;
        frame[0x98 / 8] = 3;
        unsafe { advance_candidates(&mut ctx) };
        assert_eq!(indices, [2, 3, 0, 2, 1]);
        assert_eq!(frame[0x98 / 8], 2);
        ctx.r12 += 8;
        ctx.r14 = 3;
        unsafe { advance_candidates(&mut ctx) };
        assert_eq!(indices, [2, 3, 0, 2, 1]);
        ctx.r12 += 8;
        ctx.r14 = 0;
        unsafe { advance_candidates(&mut ctx) };
        assert_eq!(ctx.r12, frame[0xa0 / 8]);
        assert_eq!(frame[0x98 / 8], 0);
    }

    #[test]
    fn pickup_2801_retires_only_consumed_entries() {
        let _guard = TEST_LOCK.lock().unwrap();
        static DROPS: AtomicU32 = AtomicU32::new(0);
        unsafe extern "system" fn drop_entry(_: *mut u8) {
            DROPS.fetch_add(1, Ordering::Relaxed);
        }
        unsafe extern "system" fn drop_msg(_: *mut u8) {
            DROPS.fetch_add(10, Ordering::Relaxed);
        }
        pebble_test_instant_pickup_reset();
        PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(MESSAGE_REGISTER_RDI, Ordering::SeqCst);
        for (tag, index, capacity, removed) in [
            (0xb3u64, 0usize, 5, true), (0xb4, 1, 5, true), (0xb4, 2, 5, true),
            (0xb3, 1, 2, false), (0xb4, 1, 0, false), (0xb5, 1, 5, false),
            (0xb3, 3, 5, false),
        ] {
            const N: usize = GROUND_ENTRY_STRIDE_2801;
            let mut rows = [[0u8; N]; 3];
            let mut client = vec![0u8; CLIENT_IMAGE_SIZE_2801];
            let mut msg = [0u8; MESSAGE_IMAGE_SIZE];
            msg[..8].copy_from_slice(&tag.to_le_bytes());
            msg[MSG_STACK_OFFSET + STACK_COUNT_OFFSET] = 5;
            for (i, row) in rows.iter_mut().enumerate() {
                row[0] = i as u8 + 1;
                row[0x506] = 5;
            }
            let mut ctx: JmpContext = unsafe { core::mem::zeroed() };
            ctx.rsi = client.as_mut_ptr() as u64;
            ctx.rdi = msg.as_mut_ptr() as u64;
            ctx.r14 = index as u64;
            TEST_CAPACITY.store(capacity, Ordering::SeqCst);
            DROPS.store(0, Ordering::Relaxed);
            unsafe {
                let base = client.as_mut_ptr();
                base.add(GROUND_ITEMS_PTR_2801).cast::<usize>().write_unaligned(rows.as_mut_ptr() as usize);
                let len = base.add(GROUND_ITEMS_LEN_2801).cast::<usize>();
                len.write_unaligned(3);
                let action = finish_2801(&mut ctx, test_add, drop_entry, drop_msg);
                assert_eq!(action == ACTION_SKIP, removed);
                let mut ids = vec![1, 2, 3];
                if removed { ids.remove(index); }
                assert_eq!(len.read_unaligned(), ids.len());
                assert_eq!(DROPS.load(Ordering::Relaxed), if removed { 11 } else { 0 });
                for (id, row) in ids.iter().zip(&rows) {
                    assert_eq!(*id, row[0]);
                    assert_eq!(row[GROUND_ENTRY_SKIP_2801], 0);
                    assert_eq!(row[0x506], if capacity == 2 && *id == 2 { 3 } else { 5 });
                }
            }
        }
        PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.store(MESSAGE_REGISTER_RBX, Ordering::SeqCst);
    }

    #[test]
    fn the_2301_seam_does_not_read_rdi() {
        let _guard = TEST_LOCK.lock().unwrap();
        let mut out = PickupOutcome::default();
        // The 2301 seam leaves rdi = 0: a 2301 handler reading rdi would
        // take the null-message pass-through.
        unsafe { pebble_test_instant_pickup_run(0x94, 1, 3, 1, 10, 2, 5, &mut out) };
        assert_eq!(out.action, 1);
        assert_eq!(out.added, 1);
        assert_eq!(PEBBLE_INSTANT_PICKUP_MESSAGE_REGISTER.load(Ordering::SeqCst),
                   MESSAGE_REGISTER_RBX);
    }
}
