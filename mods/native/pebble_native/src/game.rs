//! Access to the running game: module base, VA helpers and the game functions
//! the native mods may call.
//!
//! Everything is ASLR-safe: the only fixed numbers are image-base VAs from the
//! 2026121602 build (`0x140000000`-relative). At runtime the module base comes
//! from `GetModuleHandleW(NULL)` and every address is `base + (va - IMAGE_BASE)`.
//!
//! [`GameFns`] is the test seam: production code uses [`GameFns::current`],
//! tests construct it with doubles so no game process is needed.

use core::ffi::c_void;

/// Preferred image base of the 1602 build; only used to convert documented
/// VAs to RVAs. Never used as a live address.
pub const IMAGE_BASE: usize = 0x1_4000_0000;

#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(name: *const u16) -> *mut c_void;
}

/// Base address of the main executable (ASLR-selected), or 0.
pub fn module_base() -> usize {
    unsafe { GetModuleHandleW(core::ptr::null()) as usize }
}

/// Convert a documented image-base VA to an RVA (offset from the module base).
#[inline]
pub const fn rva(va: usize) -> usize {
    va - IMAGE_BASE
}

/// Live pointer for a documented image-base VA, or null when the base is 0.
pub fn va(va: usize) -> *mut u8 {
    let base = module_base();
    if base == 0 {
        core::ptr::null_mut()
    } else {
        (base + rva(va)) as *mut u8
    }
}

/// Rust allocator entry (`alloc::alloc`) used by the client.
pub const ALLOC: usize = 0x141777B10;
/// Rust allocator entry (`alloc::dealloc`) used by the client.
pub const DEALLOC: usize = 0x141777B20;
/// Local chat printer: `(client, text_ptr, text_len)`.
pub const CHAT_PRINTER: usize = 0x1402C37B0;

pub type AllocFn = unsafe extern "C" fn(size: usize, align: usize) -> *mut u8;
pub type DeallocFn = unsafe extern "C" fn(ptr: *mut u8, size: usize, align: usize);
pub type ChatPrinterFn = unsafe extern "C" fn(client: *mut u8, text: *const u8, len: usize);

/// Function table of the running game. Production code calls
/// [`GameFns::current`]; tests build it from doubles.
#[derive(Clone, Copy)]
pub struct GameFns {
    pub module_base: usize,
    pub alloc: AllocFn,
    pub dealloc: DeallocFn,
    pub chat_printer: ChatPrinterFn,
}

impl GameFns {
    /// Build the table for an ASLR module base (`base` must be non-zero).
    ///
    /// # Safety
    /// The caller guarantees the module at `base` is the exact 1602 build, so
    /// the documented VAs contain the expected functions.
    pub unsafe fn from_module_base(base: usize) -> Self {
        assert!(base != 0, "game module base is zero");
        GameFns {
            module_base: base,
            alloc: core::mem::transmute(base + rva(ALLOC)),
            dealloc: core::mem::transmute(base + rva(DEALLOC)),
            chat_printer: core::mem::transmute(base + rva(CHAT_PRINTER)),
        }
    }

    /// Table for the running game, if its module is loaded.
    pub fn current() -> Option<Self> {
        let base = module_base();
        if base == 0 {
            None
        } else {
            Some(unsafe { Self::from_module_base(base) })
        }
    }

    /// Live pointer for a documented image-base VA.
    #[inline]
    pub fn ptr(&self, va: usize) -> *mut u8 {
        (self.module_base + rva(va)) as *mut u8
    }
}

// Game `String`/`Vec` layouts (Rust std, x86-64): a Vec is
// {cap, ptr, len} at +0x00/+0x08/+0x10; a String is a Vec<u8>. Some client
// structs embed only the tail {ptr, len} or {cap, ptr, len}; always check the
// offsets against the decompiled field use before trusting them.
pub const VEC_CAP: usize = 0x00;
pub const VEC_PTR: usize = 0x08;
pub const VEC_LEN: usize = 0x10;

#[cfg(test)]
mod tests {
    use super::*;

    unsafe extern "C" fn fake_alloc(size: usize, align: usize) -> *mut u8 {
        assert_eq!(align, 8);
        std::alloc::alloc(std::alloc::Layout::from_size_align(size, align).unwrap())
    }

    unsafe extern "C" fn fake_dealloc(ptr: *mut u8, size: usize, align: usize) {
        std::alloc::dealloc(ptr, std::alloc::Layout::from_size_align(size, align).unwrap())
    }

    unsafe extern "C" fn fake_printer(_client: *mut u8, _text: *const u8, _len: usize) {}

    #[test]
    fn game_fns_accept_test_doubles() {
        let fns = GameFns { module_base: IMAGE_BASE, alloc: fake_alloc,
                            dealloc: fake_dealloc, chat_printer: fake_printer };
        let p = unsafe { (fns.alloc)(16, 8) };
        assert!(!p.is_null());
        unsafe { (fns.dealloc)(p, 16, 8) };
        assert_eq!(fns.ptr(IMAGE_BASE + 0x10) as usize, IMAGE_BASE + 0x10);
    }

    #[test]
    fn rva_is_relative_to_the_documented_image_base() {
        assert_eq!(rva(0x14031B44E), 0x31B44E);
        assert_eq!(rva(0x141777B20), 0x1777B20);
    }
}
