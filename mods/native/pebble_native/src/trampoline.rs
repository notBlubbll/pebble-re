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
//! design).  [`Entry::Jmp`](crate::Entry) is that unsafe legacy shape.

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
