//! lookup_guard: the table lookup must not fault on a null key identity (2801).
//!
//! The client's table-lookup routine `0x1407FEAA0..0x1407FED03` searches a
//! keyed table and stores a 24-byte result in the `rcx` struct.  On build 2801
//! it faulted when the Hall loaded at sign-in (0xc0000005 at `0x1407FEAFF`,
//! then 0xc000041d).  The real disassembly of the routine:
//!
//! ```text
//! 1407feaa0  push r15; push r14; push r13; push r12   ; <- the hook (8 bytes)
//! 1407feaa8  push rsi; push rdi; push rbp; push rbx   ; resume
//! 1407feaac  sub rsp, 0x68
//! 1407feab0  movaps [rsp+0x50], xmm6
//! 1407feab5  mov rsi, rcx                             ; the result struct
//! 1407feab8  mov r12, [rdx]                           ; table begin
//! 1407feabb  mov r15, [rdx+8]                         ; table end
//! 1407feabf  cmp r12, r15
//! 1407feac2  je  0x1407fec97                          ; empty table: not-found
//! 1407feac8  mov r13, [rdx+0x10]                      ; the key object
//! 1407feacc  add r12, 0x38
//! 1407fead0  jmp 0x1407feaee
//! 1407feae0  cmp r12, r15
//! 1407feae3  lea r12, [r12+0x38]
//! 1407feae8  je  0x1407fec97
//! 1407feaee  cmp byte [r12-6], 1
//! 1407feaf4  jne 0x1407feae0
//! 1407feaf6  mov rax, [r13]                           ; the key object's first qword
//! 1407feafa  mov rcx, [r12-0x38]
//! 1407feaff  cmp rcx, [rax]                           ; 0xc0000005: rax = 0
//! ...
//! 1407fec97  mov qword ptr [rsi], 0                   ; not-found: [rcx]=0, [rcx+8]=4, [rcx+0x10]=0
//! 1407fec9e  mov qword ptr [rsi+8], 4
//! 1407feca6  mov qword ptr [rsi+0x10], 0
//! 1407fecae  mov rax, rsi                             ; the stock early return leaves rax = rcx
//! ```
//!
//! The crash dump registers at the fault (rax=0, rcx=1, rdx=0x25931d0110,
//! r13=0x25931cebd0, r14=0, r15=0) show `[rdx+0x10]` was NOT null while
//! `[[rdx+0x10]]` was 0: a null key object pointer would have faulted one
//! instruction earlier at `0x1407feaf6` (`mov rax, [r13]`).
//!
//! This is a **function entry** hook: the game reaches `0x1407FEAA0` with
//! `call`, so `rsp % 16 == 8`, the shared trampoline's `0xD8` frame is
//! correctly aligned, `ACTION_RETURN` returns to the real caller and
//! `ACTION_CALL_ORIGINAL` jumps to the launcher-built continuation sled (the
//! original eight bytes followed by `jmp 0x1407FEAA8`).  See `Entry::Function`
//! in `lib.rs`.
//!
//! The handler at the entry decides from `rdx` (the table struct: `[rdx]`
//! table begin, `[rdx+8]` table end, `[rdx+0x10]` the key object) and `rcx`
//! (the 24-byte result struct):
//!
//! * null table, null key object pointer, or a non-empty table whose key
//!   object's first qword is 0: do NOT run the original.  Write the routine's
//!   own not-found result (`[rcx]=0`, `[rcx+8]=4`, `[rcx+0x10]=0`, the three
//!   qword stores at `0x1407fec97..0x1407fecad`), set `rax = rcx` (what the
//!   stock early return leaves at `0x1407fecae`: `mov rax, rsi`) and return
//!   `ACTION_RETURN`.  This is the identity guard.
//! * anything else - including an empty table (`[rdx] == [rdx+8]`), which the
//!   stock routine answers with not-found at `0x1407fec97` before it reads the
//!   key object, so it cannot fault: return `ACTION_CALL_ORIGINAL` and leave
//!   every register alone; the continuation sled replays the four pushes and
//!   resumes at `0x1407FEAA8`.
//!
//! No framework extension was needed: the shared trampoline
//! (`src/trampoline.rs`) restores `rax` from `Context::rax` before `ret` when
//! the handler returns `ACTION_RETURN`, so the early return is just
//! `(*ctx).rax = (*ctx).rcx; ACTION_RETURN` (see
//! `tests/contract/example_mod.rs` and `docs/tooling/NATIVE_MODS.md` sections
//! 3.8 and 7).
//!
//! Counters, readable from outside the process:
//! `PEBBLE_LOOKUP_GUARD_DBG_NULL` (guard aborts: the original was not run) and
//! `PEBBLE_LOOKUP_GUARD_DBG_PASSED` (calls passed through to the original).
//! The launcher writes the continuation sled into
//! `PEBBLE_ORIGINAL_LOOKUP_GUARD_2801` (the manifest's `original_export`).
//! Build 2801 only.

use core::sync::atomic::{AtomicU64, Ordering};

use crate::{Context, Entry, Hook, ACTION_CALL_ORIGINAL, ACTION_RETURN};

pub const MOD_NAME: &str = "lookup_guard";
pub const HOOK_ID: &str = "lookup_guard.null_identity";

/// Entry of the table-lookup routine (function entry).
pub const HOOK_VA: usize = 0x1407FEAA0;
/// `push r15; push r14; push r13; push r12` - the prologue prefix the hook displaces.
pub const ORIGINAL: &[u8] = &[0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54];
/// First instruction after the displaced prologue.
pub const RESUME_VA: usize = 0x1407FEAA8;
/// The key object pointer inside the table struct (`mov r13, [rdx+0x10]`).
pub const KEY_OFFSET: usize = 0x10;
/// The table end inside the table struct (`mov r15, [rdx+8]`); the begin is at 0.
pub const TABLE_END_OFFSET: usize = 0x08;
/// The routine's own not-found result: `[rcx] = 0, [rcx+8] = 4, [rcx+0x10] = 0`
/// (the three qword stores at `0x1407fec97..0x1407fecad`).
pub const NOT_FOUND: [u64; 3] = [0, 4, 0];
/// A non-zero `Context::rax` seed for the test seam, so "rax untouched" is
/// distinguishable from "rax = rcx".
pub const TEST_SEED_RAX: u64 = 0xDEAD_BEEF_CAFE_1234;

/// Guard aborts: the routine was not run and the not-found result was written.
#[no_mangle]
pub static PEBBLE_LOOKUP_GUARD_DBG_NULL: AtomicU64 = AtomicU64::new(0);
/// Calls left alone: the original routine runs.
#[no_mangle]
pub static PEBBLE_LOOKUP_GUARD_DBG_PASSED: AtomicU64 = AtomicU64::new(0);

/// Continuation sled slot (manifest `original_export`), written by the launcher.
/// Zero until the launcher installs the sled.
#[no_mangle]
pub static PEBBLE_ORIGINAL_LOOKUP_GUARD_2801: AtomicU64 = AtomicU64::new(0);

/// The 2801 addresses and offsets, for `_re/native_checks/lookup_guard.py`.
#[no_mangle]
pub static PEBBLE_LOOKUP_GUARD_HOOK_VA_2801: AtomicU64 = AtomicU64::new(HOOK_VA as u64);
#[no_mangle]
pub static PEBBLE_LOOKUP_GUARD_RESUME_VA_2801: AtomicU64 = AtomicU64::new(RESUME_VA as u64);
#[no_mangle]
pub static PEBBLE_LOOKUP_GUARD_KEY_OFFSET_2801: AtomicU64 = AtomicU64::new(KEY_OFFSET as u64);

/// The decision of the guard for one call.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Decision {
    /// Do not run the original: write the routine's not-found result and return.
    NotFound,
    /// Run the original through the continuation sled.
    Pass,
}

/// Read the table struct and decide whether the routine can safely run.
///
/// Rule, in order:
/// 1. a null table has no key identity: not found;
/// 2. a null key object pointer: not found;
/// 3. an empty table (begin == end) passes: the stock routine returns
///    not-found at `0x1407fec97` before it ever reads the key object;
/// 4. a key object whose first qword (the identity the faulting `cmp rcx, [rax]`
///    at `0x1407feaff` would read) is 0: not found;
/// 5. otherwise pass.
///
/// # Safety
/// `table` must be null or point to at least `KEY_OFFSET + 8` readable bytes;
/// when the table is non-empty, the key object pointer it holds must point to
/// at least 8 readable bytes (the caller of the stock routine would read them).
pub unsafe fn decide(table: *const u8) -> Decision {
    if table.is_null() {
        return Decision::NotFound;
    }
    let key = core::ptr::read_unaligned(table.add(KEY_OFFSET).cast::<u64>());
    if key == 0 {
        return Decision::NotFound;
    }
    let begin = core::ptr::read_unaligned(table.cast::<u64>());
    let end = core::ptr::read_unaligned(table.add(TABLE_END_OFFSET).cast::<u64>());
    if begin == end {
        return Decision::Pass;
    }
    let identity = core::ptr::read_unaligned(key as *const u64);
    if identity == 0 {
        Decision::NotFound
    } else {
        Decision::Pass
    }
}

/// Write the routine's own not-found result (`[rcx]=0`, `[rcx+8]=4`,
/// `[rcx+0x10]=0`; the three qword stores at `0x1407fec97..0x1407fecad`).
///
/// # Safety
/// `result` must point to at least 0x18 writable bytes.
pub unsafe fn write_not_found(result: *mut u8) {
    for (index, word) in NOT_FOUND.iter().enumerate() {
        core::ptr::write_unaligned(result.add(index * 8).cast::<u64>(), *word);
    }
}

/// Trampoline handler at `0x1407FEAA0`: `rcx` is the 24-byte result struct,
/// `rdx` is the table struct.
#[no_mangle]
pub unsafe extern "C" fn pebble_handler_lookup_guard(
    ctx: *mut Context,
    _client: *mut u8,
) -> u32 {
    if ctx.is_null() {
        return ACTION_CALL_ORIGINAL;
    }
    let result = (*ctx).rcx as *mut u8;
    let table = (*ctx).rdx as *const u8;
    if decide(table) == Decision::Pass {
        PEBBLE_LOOKUP_GUARD_DBG_PASSED.fetch_add(1, Ordering::Relaxed);
        return ACTION_CALL_ORIGINAL;
    }
    if !result.is_null() {
        write_not_found(result);
    }
    (*ctx).rax = (*ctx).rcx;
    PEBBLE_LOOKUP_GUARD_DBG_NULL.fetch_add(1, Ordering::Relaxed);
    ACTION_RETURN
}

extern "C" {
    fn pebble_tramp_lookup_guard();
}

/// Export read by the launcher: holds the trampoline address.
#[no_mangle]
pub static PEBBLE_TRAMP_LOOKUP_GUARD_2801: unsafe extern "C" fn() = pebble_tramp_lookup_guard;

crate::pebble_trampoline!(
    pebble_tramp_lookup_guard,
    pebble_handler_lookup_guard,
    PEBBLE_ORIGINAL_LOOKUP_GUARD_2801
);

/// Test seam for `_re/native_checks/lookup_guard.py`: the real handler on a
/// synthetic `Context` (result in `rcx`, table in `rdx`, `rax` seeded with
/// [`TEST_SEED_RAX`]), reporting the `rax` the handler left.
///
/// # Safety
/// `result` null or 0x18 writable bytes; `table` as for [`decide`]; `out_rax`
/// null or a writable `u64`.
#[no_mangle]
pub unsafe extern "C" fn pebble_test_lookup_guard(
    result: *mut u8,
    table: *const u8,
    out_rax: *mut u64,
) -> u32 {
    let mut ctx: Context = core::mem::zeroed();
    ctx.rcx = result as u64;
    ctx.rdx = table as u64;
    ctx.rax = TEST_SEED_RAX;
    let action = pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut());
    if !out_rax.is_null() {
        core::ptr::write_unaligned(out_rax, ctx.rax);
    }
    action
}

pub fn registry() -> Vec<Hook> {
    vec![Hook {
        id: HOOK_ID,
        mod_name: MOD_NAME,
        hook_va: HOOK_VA,
        original: ORIGINAL,
        entry: Entry::Function { resume: RESUME_VA },
        trampoline_export: "PEBBLE_TRAMP_LOOKUP_GUARD_2801",
        exclude_patches: &[],
    }]
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The counters are the process's: the tests that read them take this
    /// lock, so one test's increment never lands inside another's run.
    static COUNTERS: std::sync::Mutex<()> = std::sync::Mutex::new(());

    fn lock_counters() -> std::sync::MutexGuard<'static, ()> {
        COUNTERS.lock().unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    fn result_words(result: &[u8]) -> [u64; 3] {
        let mut words = [0u64; 3];
        for (index, word) in words.iter_mut().enumerate() {
            let at = index * 8;
            *word = u64::from_le_bytes(result[at..at + 8].try_into().unwrap());
        }
        words
    }

    /// A 0x18-byte table struct with `(begin, end)` and the key pointer.
    fn table_with(key: *const u8, begin: u64, end: u64) -> Vec<u8> {
        let mut table = vec![0u8; KEY_OFFSET + 8];
        unsafe {
            core::ptr::write_unaligned(table.as_mut_ptr().cast::<u64>(), begin);
            core::ptr::write_unaligned(
                table.as_mut_ptr().add(TABLE_END_OFFSET).cast::<u64>(),
                end,
            );
            core::ptr::write_unaligned(
                table.as_mut_ptr().add(KEY_OFFSET).cast::<u64>(),
                key as usize as u64,
            );
        }
        table
    }

    fn context(result: *mut u8, table: *const u8) -> Context {
        let mut ctx: Context = unsafe { core::mem::zeroed() };
        ctx.rcx = result as u64;
        ctx.rdx = table as u64;
        ctx.rax = TEST_SEED_RAX;
        ctx
    }

    fn nonzero_key() -> [u8; 8] {
        let mut key = [0u8; 8];
        key.copy_from_slice(&0x1122_3344_5566_7788u64.to_le_bytes());
        key
    }

    #[test]
    fn documented_2801_addresses() {
        use crate::game::{rva, IMAGE_BASE};
        assert_eq!(rva(HOOK_VA), 0x7FEAA0);
        assert_eq!(rva(RESUME_VA), 0x7FEAA8);
        assert_eq!(HOOK_VA, IMAGE_BASE + 0x7FEAA0);
        assert_eq!(RESUME_VA - HOOK_VA, ORIGINAL.len());
        assert_eq!(ORIGINAL, &[0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54]);
        assert_eq!(KEY_OFFSET, 0x10);
        assert_eq!(TABLE_END_OFFSET, 0x08);
        assert_eq!(NOT_FOUND, [0, 4, 0]);
        // The exported constants are what the hooks read.
        assert_eq!(PEBBLE_LOOKUP_GUARD_HOOK_VA_2801.load(Ordering::Relaxed), HOOK_VA as u64);
        assert_eq!(PEBBLE_LOOKUP_GUARD_RESUME_VA_2801.load(Ordering::Relaxed), RESUME_VA as u64);
        assert_eq!(PEBBLE_LOOKUP_GUARD_KEY_OFFSET_2801.load(Ordering::Relaxed), KEY_OFFSET as u64);
    }

    #[test]
    fn registry_describes_the_2801_hook() {
        let hooks = registry();
        assert_eq!(hooks.len(), 1);
        assert_eq!(hooks[0].id, HOOK_ID);
        assert_eq!(hooks[0].mod_name, MOD_NAME);
        assert_eq!(hooks[0].hook_va, HOOK_VA);
        assert_eq!(hooks[0].original, ORIGINAL);
        assert_eq!(hooks[0].entry, Entry::Function { resume: RESUME_VA });
        assert_eq!(hooks[0].trampoline_export, "PEBBLE_TRAMP_LOOKUP_GUARD_2801");
        assert!(hooks[0].exclude_patches.is_empty());
    }

    #[test]
    fn null_table_aborts_with_not_found() {
        let _guard = lock_counters();
        unsafe {
            assert_eq!(decide(core::ptr::null()), Decision::NotFound);
            let mut result = [0xAAu8; 0x18];
            let mut ctx = context(result.as_mut_ptr(), core::ptr::null());
            let nulls = PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed);
            let passed = PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed);
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_RETURN
            );
            assert_eq!(result_words(&result), NOT_FOUND);
            assert_eq!(ctx.rax, ctx.rcx);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed), nulls + 1);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed), passed);
        }
    }

    #[test]
    fn null_key_object_pointer_aborts_with_not_found() {
        let _guard = lock_counters();
        unsafe {
            let table = table_with(core::ptr::null(), 0x140000000, 0x140000038);
            assert_eq!(decide(table.as_ptr()), Decision::NotFound);
            let mut result = [0xAAu8; 0x18];
            let mut ctx = context(result.as_mut_ptr(), table.as_ptr());
            let nulls = PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed);
            let passed = PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed);
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_RETURN
            );
            assert_eq!(result_words(&result), NOT_FOUND);
            assert_eq!(ctx.rax, ctx.rcx);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed), nulls + 1);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed), passed);
        }
    }

    #[test]
    fn null_key_object_first_qword_aborts_with_not_found() {
        let _guard = lock_counters();
        unsafe {
            let key = [0u8; 8];
            let table = table_with(key.as_ptr(), 0x140000000, 0x140000038);
            assert_eq!(decide(table.as_ptr()), Decision::NotFound);
            let mut result = [0xAAu8; 0x18];
            let mut ctx = context(result.as_mut_ptr(), table.as_ptr());
            let nulls = PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed);
            let passed = PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed);
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_RETURN
            );
            assert_eq!(result_words(&result), NOT_FOUND);
            assert_eq!(ctx.rax, ctx.rcx);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed), nulls + 1);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed), passed);
        }
    }

    #[test]
    fn non_null_key_passes_through_unchanged() {
        let _guard = lock_counters();
        unsafe {
            let key = nonzero_key();
            let table = table_with(key.as_ptr(), 0x140000000, 0x140000038);
            assert_eq!(decide(table.as_ptr()), Decision::Pass);
            let mut result = [0xAAu8; 0x18];
            let mut ctx = context(result.as_mut_ptr(), table.as_ptr());
            let nulls = PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed);
            let passed = PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed);
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_CALL_ORIGINAL
            );
            assert_eq!(result, [0xAAu8; 0x18], "the result must be untouched");
            assert_eq!(ctx.rax, TEST_SEED_RAX, "rax must be untouched");
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_PASSED.load(Ordering::Relaxed), passed + 1);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed), nulls);
        }
    }

    #[test]
    fn empty_table_passes_without_reading_the_key_word() {
        let _guard = lock_counters();
        unsafe {
            // A key object whose first qword is 0: reading it would abort.
            let key = [0u8; 8];
            let table = table_with(key.as_ptr(), 0, 0);
            assert_eq!(decide(table.as_ptr()), Decision::Pass);
            let mut result = [0xAAu8; 0x18];
            let mut ctx = context(result.as_mut_ptr(), table.as_ptr());
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_CALL_ORIGINAL
            );
            assert_eq!(result, [0xAAu8; 0x18]);
            assert_eq!(ctx.rax, TEST_SEED_RAX);
        }
    }

    #[test]
    fn empty_table_with_null_key_still_aborts_with_not_found() {
        let _guard = lock_counters();
        unsafe {
            let table = table_with(core::ptr::null(), 0, 0);
            assert_eq!(decide(table.as_ptr()), Decision::NotFound);
            let mut result = [0xAAu8; 0x18];
            let mut ctx = context(result.as_mut_ptr(), table.as_ptr());
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_RETURN
            );
            assert_eq!(result_words(&result), NOT_FOUND);
            assert_eq!(ctx.rax, ctx.rcx);
        }
    }

    #[test]
    fn null_context_passes_to_original() {
        assert_eq!(
            unsafe {
                pebble_handler_lookup_guard(core::ptr::null_mut(), core::ptr::null_mut())
            },
            ACTION_CALL_ORIGINAL
        );
    }

    #[test]
    fn null_result_pointer_does_not_fault() {
        let _guard = lock_counters();
        unsafe {
            let table = table_with(core::ptr::null(), 0x140000000, 0x140000038);
            let mut ctx = context(core::ptr::null_mut(), table.as_ptr());
            assert_eq!(ctx.rcx, 0);
            let nulls = PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed);
            assert_eq!(
                pebble_handler_lookup_guard(&mut ctx, core::ptr::null_mut()),
                ACTION_RETURN
            );
            assert_eq!(ctx.rax, ctx.rcx);
            assert_eq!(ctx.rax, 0);
            assert_eq!(PEBBLE_LOOKUP_GUARD_DBG_NULL.load(Ordering::Relaxed), nulls + 1);
        }
    }

    #[test]
    fn the_seam_runs_the_real_handler() {
        let _guard = lock_counters();
        unsafe {
            let mut result = [0xAAu8; 0x18];
            let mut out_rax = 0u64;
            let table = table_with(core::ptr::null(), 0x140000000, 0x140000038);
            assert_eq!(
                pebble_test_lookup_guard(result.as_mut_ptr(), table.as_ptr(), &mut out_rax),
                ACTION_RETURN
            );
            assert_eq!(out_rax, result.as_mut_ptr() as usize as u64);
            assert_eq!(result_words(&result), NOT_FOUND);

            let key = nonzero_key();
            let table = table_with(key.as_ptr(), 0x140000000, 0x140000038);
            let mut result = [0xAAu8; 0x18];
            assert_eq!(
                pebble_test_lookup_guard(result.as_mut_ptr(), table.as_ptr(), &mut out_rax),
                ACTION_CALL_ORIGINAL
            );
            assert_eq!(out_rax, TEST_SEED_RAX);
            assert_eq!(result, [0xAAu8; 0x18]);
        }
    }
}
