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
}
