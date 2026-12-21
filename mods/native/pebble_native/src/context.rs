//! Register context shared by every trampoline and Rust handler.
//!
//! The trampoline frame (see [`crate::pebble_trampoline`]) is laid out as:
//!
//! ```text
//! [rsp+0x00]  shadow space for the handler call
//! [rsp+0x20]  Context::rcx
//! [rsp+0x28]  Context::rdx
//! [rsp+0x30]  Context::r8
//! [rsp+0x38]  Context::r9
//! [rsp+0x40]  Context::r10
//! [rsp+0x48]  Context::r11
//! [rsp+0x50]  Context::rax
//! [rsp+0x58]  handler action (dword, not part of Context)
//! [rsp+0x60]  Context::xmm[0..6]
//! [rsp+0xC0]  padding
//! [rsp+0xD8]  return address to the hook resume address
//! ```
//!
//! `Context` starts at `rsp+0x20`, so `size_of::<Context>() == 0xA0`.
//! `rsi`/`rdi`/`rbx`/`rbp`/`r12`-`r15` are not saved here: the Win64 ABI makes
//! them callee-saved, so the Rust handler preserves them for free.

/// The volatile general-purpose registers and xmm0-5 at the hook site.
///
/// The handler may read them and (for argument-rewriting hooks) write them
/// back: the trampoline restores every field before it returns.
#[repr(C)]
pub struct Context {
    pub rcx: u64,
    pub rdx: u64,
    pub r8: u64,
    pub r9: u64,
    pub r10: u64,
    pub r11: u64,
    pub rax: u64,
    /// Keeps `xmm` at frame offset 0x40 (the action dword lives at 0x38).
    pub _reserved: u64,
    pub xmm: [Xmm; 6],
}

#[repr(C, align(16))]
#[derive(Clone, Copy)]
pub struct Xmm(pub [u8; 16]);

/// The complete register state at a **mid-function** hook site, for the
/// [`Entry::Jmp`](crate::Entry) entry kind (`pebble_jmp_trampoline!`).
///
/// A mid-function site is entered by a `jmp` (the launcher writes a 5-byte
/// `jmp rel32` over the displaced instructions), so no return address is
/// pushed and `rsp % 16` is whatever the function's frame has - 0 or 8.  The
/// trampoline therefore saves *everything* a continuation could observe and
/// aligns its own frame dynamically:
///
/// ```text
/// [ctx+0x00]  rsp    the hook site's rsp (restored last)
/// [ctx+0x08]  flags  pushfq/popfq
/// [ctx+0x10]  rax    ... one slot per general-purpose register ...
/// [ctx+0x80]  r15
/// [ctx+0x90]  xmm[0..16]
/// [ctx+0x190] end
/// ```
///
/// Nonvolatile registers and `xmm6-15` are saved and restored too, so a
/// handler's (or a buggy handler's) clobbering can never reach the game: the
/// restored state is exactly the hook-site state.  A handler may read every
/// field and write the volatile ones to change what the resumed code sees.
#[repr(C, align(16))]
pub struct JmpContext {
    /// `rsp` at the hook site; the trampoline restores it last.
    pub rsp: u64,
    /// `rflags` at the hook site (`pushfq`).
    pub flags: u64,
    pub rax: u64,
    pub rcx: u64,
    pub rdx: u64,
    pub rbx: u64,
    pub rbp: u64,
    pub rsi: u64,
    pub rdi: u64,
    pub r8: u64,
    pub r9: u64,
    pub r10: u64,
    pub r11: u64,
    pub r12: u64,
    pub r13: u64,
    pub r14: u64,
    pub r15: u64,
    /// `xmm0-15` (`movaps`, 16-byte aligned by the frame's dynamic alignment).
    pub xmm: [Xmm; 16],
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn context_layout_matches_trampoline_frame() {
        assert_eq!(core::mem::size_of::<Xmm>(), 16);
        assert_eq!(core::mem::size_of::<Context>(), 0xA0);
        assert_eq!(core::mem::align_of::<Context>(), 16);
        assert_eq!(core::mem::offset_of!(Context, rcx), 0x00);
        assert_eq!(core::mem::offset_of!(Context, rdx), 0x08);
        assert_eq!(core::mem::offset_of!(Context, r8), 0x10);
        assert_eq!(core::mem::offset_of!(Context, r9), 0x18);
        assert_eq!(core::mem::offset_of!(Context, r10), 0x20);
        assert_eq!(core::mem::offset_of!(Context, r11), 0x28);
        assert_eq!(core::mem::offset_of!(Context, rax), 0x30);
        assert_eq!(core::mem::offset_of!(Context, xmm), 0x40);
    }

    #[test]
    fn jmp_context_layout_matches_jmp_trampoline_frame() {
        assert_eq!(core::mem::size_of::<JmpContext>(), 0x190);
        assert_eq!(core::mem::align_of::<JmpContext>(), 16);
        assert_eq!(core::mem::offset_of!(JmpContext, rsp), 0x00);
        assert_eq!(core::mem::offset_of!(JmpContext, flags), 0x08);
        assert_eq!(core::mem::offset_of!(JmpContext, rax), 0x10);
        assert_eq!(core::mem::offset_of!(JmpContext, rcx), 0x18);
        assert_eq!(core::mem::offset_of!(JmpContext, rdx), 0x20);
        assert_eq!(core::mem::offset_of!(JmpContext, rbx), 0x28);
        assert_eq!(core::mem::offset_of!(JmpContext, rbp), 0x30);
        assert_eq!(core::mem::offset_of!(JmpContext, rsi), 0x38);
        assert_eq!(core::mem::offset_of!(JmpContext, rdi), 0x40);
        assert_eq!(core::mem::offset_of!(JmpContext, r8), 0x48);
        assert_eq!(core::mem::offset_of!(JmpContext, r9), 0x50);
        assert_eq!(core::mem::offset_of!(JmpContext, r10), 0x58);
        assert_eq!(core::mem::offset_of!(JmpContext, r11), 0x60);
        assert_eq!(core::mem::offset_of!(JmpContext, r12), 0x68);
        assert_eq!(core::mem::offset_of!(JmpContext, r13), 0x70);
        assert_eq!(core::mem::offset_of!(JmpContext, r14), 0x78);
        assert_eq!(core::mem::offset_of!(JmpContext, r15), 0x80);
        assert_eq!(core::mem::offset_of!(JmpContext, xmm), 0x90);
    }
}
