//! Shared x86-64 trampoline used by every native hook.
//!
//! The launcher writes a 5-byte `call` at the hook site that reaches a thunk
//! (`jmp [handler]`) and therefore enters the trampoline with the hook's resume
//! address as the top stack item - exactly as if the game had called the
//! trampoline directly. The trampoline:
//!
//! 1. saves every volatile register (rax, rcx, rdx, r8-r11, xmm0-5),
//! 2. calls the Rust handler with `(Context*, rsi)` (rsi = client in the
//!    template hook; it is callee-saved so the handler preserves it),
//! 3. restores every register,
//! 4. `ret`s to the resume address (action 0) or jumps to the original
//!    function (action 1) with the stack unchanged, so the original returns to
//!    the resume address itself.
//!
//! Frame layout and alignment: entry `rsp % 16 == 8`, `sub rsp, 0xD8` makes it
//! 16-aligned for the `movaps` spills and leaves `rsp % 16 == 0` before the
//! handler `call` (correct Win64 call alignment).
//!
//! The same glue is correct for both supported entry shapes, because both are
//! entered with `rsp % 16 == 8`:
//!
//! * [`Entry::Call`](crate::Entry) - the hook site is a `call`; the caller's
//!   return address is on the stack.
//! * [`Entry::Function`](crate::Entry) - the hook site is a function entry,
//!   reached by the game's `call`; the launcher writes a `jmp` and does NOT
//!   push a fake return address, so `ACTION_RETURN` `ret`s to the real caller
//!   and `ACTION_CALL_ORIGINAL` jumps to a launcher-built continuation sled.
//!
//! Never push a fake return address before this glue: that turns the entry
//! alignment into `rsp % 16 == 0`, the `movaps` spills fault, and the abort
//! path would return to the fake address (the retired `hub_potlings.immune`
//! design).
//!
//! A mid-function site ([`Entry::Jmp`](crate::Entry)) has unknown entry parity,
//! so it uses a different glue: [`pebble_jmp_trampoline!`] aligns dynamically
//! and saves/restores the complete register state.

/// Emit one trampoline.
///
/// Arguments are plain identifiers:
/// * `$tramp` - asm label, e.g. `pebble_tramp_chat_notice_immune`
/// * `$handler` - `#[no_mangle] extern "C" fn(*mut Context, *mut u8) -> u32`
/// * `$slot` - `#[no_mangle] static AtomicU64` holding the original address
///
/// The mod file pairs it with an exported function-pointer static so the
/// launcher can read the trampoline address from the injected module:
///
/// ```ignore
/// extern "C" { fn pebble_tramp_chat_notice_immune(); }
/// #[no_mangle]
/// pub static PEBBLE_TRAMP_CHAT_NOTICE_IMMUNE: unsafe extern "C" fn() =
///     pebble_tramp_chat_notice_immune;
/// crate::pebble_trampoline!(pebble_tramp_chat_notice_immune,
///                           pebble_handler_chat_notice_immune,
///                           PEBBLE_ORIGINAL_CHAT_NOTICE_IMMUNE);
/// ```
#[macro_export]
macro_rules! pebble_trampoline {
    ($tramp:ident, $handler:ident, $slot:ident) => {
        core::arch::global_asm!(concat!(
            ".intel_syntax noprefix\n",
            ".text\n",
            ".p2align 4\n",
            stringify!($tramp), ":\n",
            "sub rsp, 0xD8\n",
            "mov qword ptr [rsp+0x20], rcx\n",
            "mov qword ptr [rsp+0x28], rdx\n",
            "mov qword ptr [rsp+0x30], r8\n",
            "mov qword ptr [rsp+0x38], r9\n",
            "mov qword ptr [rsp+0x40], r10\n",
            "mov qword ptr [rsp+0x48], r11\n",
            "mov qword ptr [rsp+0x50], rax\n",
            "movaps [rsp+0x60], xmm0\n",
            "movaps [rsp+0x70], xmm1\n",
            "movaps [rsp+0x80], xmm2\n",
            "movaps [rsp+0x90], xmm3\n",
            "movaps [rsp+0xa0], xmm4\n",
            "movaps [rsp+0xb0], xmm5\n",
            "lea rcx, [rsp+0x20]\n",
            "mov rdx, rsi\n",
            "call ", stringify!($handler), "\n",
            "mov dword ptr [rsp+0x58], eax\n",
            "mov rcx, [rsp+0x20]\n",
            "mov rdx, [rsp+0x28]\n",
            "mov r8, [rsp+0x30]\n",
            "mov r9, [rsp+0x38]\n",
            "mov r10, [rsp+0x40]\n",
            "mov r11, [rsp+0x48]\n",
            "mov rax, [rsp+0x50]\n",
            "movaps xmm0, [rsp+0x60]\n",
            "movaps xmm1, [rsp+0x70]\n",
            "movaps xmm2, [rsp+0x80]\n",
            "movaps xmm3, [rsp+0x90]\n",
            "movaps xmm4, [rsp+0xa0]\n",
            "movaps xmm5, [rsp+0xb0]\n",
            "cmp dword ptr [rsp+0x58], 0\n",
            "jne 1f\n",
            "add rsp, 0xD8\n",
            "ret\n",
            "1:\n",
            "add rsp, 0xD8\n",
            "jmp qword ptr [rip + ", stringify!($slot), "]\n",
        ));
    };
}

/// Emit a **mid-function** (`Entry::Jmp`) trampoline.
///
/// Unlike [`pebble_trampoline!`], this glue cannot assume `rsp % 16 == 8`:
/// the launcher enters it with a `jmp`, and the hook site is an arbitrary
/// instruction boundary where the function's frame leaves `rsp % 16` at 0 or 8.
/// So the glue
///
/// 1. anchors on `push rbp; mov rbp, rsp` (saving `rbp` and remembering the
///    hook-site `rsp` as `rbp + 8`),
/// 2. `and rsp, -16` - for either parity the aligned base is 16-aligned - and
///    reserves `0x1B8` bytes: 8 bytes of scratch below the frame, the handler's
///    32-byte shadow space, and the `0x190`-byte [`JmpContext`],
/// 3. saves **every** general-purpose register, `rflags` and `xmm0-15` into the
///    context (so nonvolatile registers and `xmm6-15` are restored exactly,
///    never merely "preserved by the ABI"),
/// 4. calls the handler with `(JmpContext*, rsi)` on a 16-byte-aligned `rsp`
///    (the call pushes 8, so the handler sees the Win64 entry alignment 8),
/// 5. for `ACTION_SKIP` stashes the skip slot's target (for anything else the
///    continuation sled slot's), restores every register and the flags, then
///    restores `rsp` and jumps through the stash.
///
/// The stash lives in the 8 bytes below the hook-site `rsp` that the entry
/// `push rbp` wrote (and that nothing below `rsp` owns), so the final jump
/// needs no register: `jmp qword ptr [rsp - 8]` after `rsp` is restored.
///
/// Arguments are plain identifiers:
/// * `$tramp` - asm label, e.g. `pebble_tramp_probe`
/// * `$handler` - `#[no_mangle] extern "C" fn(*mut JmpContext, *mut u8) -> u32`
/// * `$sled_slot` - `#[no_mangle] static AtomicU64` holding the continuation
///   sled address (displaced instructions + `jmp resume`)
/// * `$skip_slot` - `#[no_mangle] static AtomicU64` holding the skip target
#[macro_export]
macro_rules! pebble_jmp_trampoline {
    ($tramp:ident, $handler:ident, $sled_slot:ident, $skip_slot:ident) => {
        core::arch::global_asm!(concat!(
            ".intel_syntax noprefix\n",
            ".text\n",
            ".p2align 4\n",
            stringify!($tramp), ":\n",
            // Anchor: rbp = hook-site rsp - 8 for either entry parity.
            "push rbp\n",
            "mov rbp, rsp\n",
            // Save rax and the flags BEFORE `and` (which rewrites the flags):
            // rax at [rbp-8], the flags popped into rax.
            "push rax\n",
            "pushfq\n",
            "pop rax\n",
            // Dynamic alignment: B = rsp & -16 is 16-aligned for rsp % 16 in {0, 8}.
            "and rsp, -16\n",
            // 0x1B8 = 8 scratch + 0x20 shadow + 0x190 JmpContext.
            "sub rsp, 0x1B8\n",
            "add rsp, 8\n",                       // rsp = E (16-aligned), scratch at [E-8, E)
            // --- save: flags are in rax, the original rax at [rbp-8] ---
            "mov qword ptr [rsp+0x28], rax\n",    // ctx+0x08 flags
            "mov rax, qword ptr [rbp-8]\n",
            "mov qword ptr [rsp+0x30], rax\n",    // ctx+0x10 rax
            "mov qword ptr [rsp+0x38], rcx\n",    // ctx+0x18
            "mov qword ptr [rsp+0x40], rdx\n",    // ctx+0x20
            "mov qword ptr [rsp+0x48], rbx\n",    // ctx+0x28
            "mov qword ptr [rsp+0x58], rsi\n",    // ctx+0x38
            "mov qword ptr [rsp+0x60], rdi\n",    // ctx+0x40
            "mov qword ptr [rsp+0x68], r8\n",     // ctx+0x48
            "mov qword ptr [rsp+0x70], r9\n",     // ctx+0x50
            "mov qword ptr [rsp+0x78], r10\n",    // ctx+0x58
            "mov qword ptr [rsp+0x80], r11\n",    // ctx+0x60
            "mov qword ptr [rsp+0x88], r12\n",    // ctx+0x68
            "mov qword ptr [rsp+0x90], r13\n",    // ctx+0x70
            "mov qword ptr [rsp+0x98], r14\n",    // ctx+0x78
            "mov qword ptr [rsp+0xA0], r15\n",    // ctx+0x80
            // rbp and rsp come from the anchor: [rbp] is the saved rbp, rbp+8
            // is the hook-site rsp.
            "mov rax, qword ptr [rbp]\n",
            "mov qword ptr [rsp+0x50], rax\n",    // ctx+0x30 rbp
            "lea rax, [rbp+8]\n",
            "mov qword ptr [rsp+0x20], rax\n",    // ctx+0x00 rsp
            "movaps [rsp+0xB0], xmm0\n",          // ctx+0x90 xmm0
            "movaps [rsp+0xC0], xmm1\n",
            "movaps [rsp+0xD0], xmm2\n",
            "movaps [rsp+0xE0], xmm3\n",
            "movaps [rsp+0xF0], xmm4\n",
            "movaps [rsp+0x100], xmm5\n",
            "movaps [rsp+0x110], xmm6\n",
            "movaps [rsp+0x120], xmm7\n",
            "movaps [rsp+0x130], xmm8\n",
            "movaps [rsp+0x140], xmm9\n",
            "movaps [rsp+0x150], xmm10\n",
            "movaps [rsp+0x160], xmm11\n",
            "movaps [rsp+0x170], xmm12\n",
            "movaps [rsp+0x180], xmm13\n",
            "movaps [rsp+0x190], xmm14\n",
            "movaps [rsp+0x1A0], xmm15\n",
            // --- call the handler: rsp = E is 16-aligned, shadow [E, E+0x20) ---
            "lea rcx, [rsp+0x20]\n",
            "mov rdx, rsi\n",
            "call ", stringify!($handler), "\n",
            // --- dispatch: ACTION_SKIP -> skip slot, anything else -> sled ---
            "cmp eax, 3\n",
            "jne 1f\n",
            "mov rax, qword ptr [rip + ", stringify!($skip_slot), "]\n",
            "jmp 2f\n",
            "1:\n",
            "mov rax, qword ptr [rip + ", stringify!($sled_slot), "]\n",
            "2:\n",
            "mov qword ptr [rbp], rax\n",         // stash the target in our pushed-rbp slot
            // --- restore everything, flags last but for rsp ---
            "mov rax, qword ptr [rsp+0x30]\n",
            "mov rcx, qword ptr [rsp+0x38]\n",
            "mov rdx, qword ptr [rsp+0x40]\n",
            "mov rbx, qword ptr [rsp+0x48]\n",
            "mov rsi, qword ptr [rsp+0x58]\n",
            "mov rdi, qword ptr [rsp+0x60]\n",
            "mov r8, qword ptr [rsp+0x68]\n",
            "mov r9, qword ptr [rsp+0x70]\n",
            "mov r10, qword ptr [rsp+0x78]\n",
            "mov r11, qword ptr [rsp+0x80]\n",
            "mov r12, qword ptr [rsp+0x88]\n",
            "mov r13, qword ptr [rsp+0x90]\n",
            "mov r14, qword ptr [rsp+0x98]\n",
            "mov r15, qword ptr [rsp+0xA0]\n",
            "mov rbp, qword ptr [rsp+0x50]\n",
            "movaps xmm0, [rsp+0xB0]\n",
            "movaps xmm1, [rsp+0xC0]\n",
            "movaps xmm2, [rsp+0xD0]\n",
            "movaps xmm3, [rsp+0xE0]\n",
            "movaps xmm4, [rsp+0xF0]\n",
            "movaps xmm5, [rsp+0x100]\n",
            "movaps xmm6, [rsp+0x110]\n",
            "movaps xmm7, [rsp+0x120]\n",
            "movaps xmm8, [rsp+0x130]\n",
            "movaps xmm9, [rsp+0x140]\n",
            "movaps xmm10, [rsp+0x150]\n",
            "movaps xmm11, [rsp+0x160]\n",
            "movaps xmm12, [rsp+0x170]\n",
            "movaps xmm13, [rsp+0x180]\n",
            "movaps xmm14, [rsp+0x190]\n",
            "movaps xmm15, [rsp+0x1A0]\n",
            "push qword ptr [rsp+0x28]\n",
            "popfq\n",
            "mov rsp, qword ptr [rsp+0x20]\n",
            "jmp qword ptr [rsp - 8]\n",
        ));
    };
}
