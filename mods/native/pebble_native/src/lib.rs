//! pebble_native: compiled Rust native mods for the 2026121602 Pebble client.
//!
//! A native mod replaces one hand-assembled x86 stub of a Python memory mod
//! with compiled Rust. The launcher (`mods/clientside/src/launcher.py`,
//! `--native-mods`) injects this DLL into the suspended game process, writes a
//! 5-byte `call` to a per-hook thunk that jumps to one of the exported
//! trampolines, and omits the matching assembly patches for that launch.
//!
//! Two kinds of native mods are compiled into the DLL:
//!
//! * pebble-re-owned: `src/mods/<mod>.rs` + `manifest/<mod>.json` here;
//! * znw-owned: `<znw_pb-server>/mods/<mod>/native/{mod.rs,manifest.json}`,
//!   discovered at build time by `build.rs` from the same extra-mod roots the
//!   Python-mod loader uses (`PEBBLE_EXTRA_MODS`, sibling checkout, submodule)
//!   and compiled in through the generated `extra_native_mods.rs`.
//!
//! Both kinds use only the public API documented in
//! `docs/tooling/NATIVE_MODS.md` ("native mod contract"): [`Context`],
//! [`game::GameFns`], the [`pebble_trampoline!`] macro, [`ACTION_RETURN`],
//! [`ACTION_CALL_ORIGINAL`], [`Hook`] and [`Entry`].
#![allow(bad_asm_style)]

pub mod context;
pub mod game;
pub mod mods;
/// A one-shot pose snap any mod can request; the `/hub` tick site performs it.
pub mod position_snap;
/// Test seam for the mid-function trampoline (registers no hook).
pub mod probe;
pub mod trampoline;

/// Extra native mods discovered by `build.rs` (znw-owned or from any other
/// extra-mod root). Empty when no root contains a `native/mod.rs`.
mod extra_native_mods {
    include!(concat!(env!("OUT_DIR"), "/extra_native_mods.rs"));
}

pub use context::{Context, JmpContext};

/// Return from the trampoline without calling the original; the handler's
/// `Context::rax` is the value the hooked caller observes.
pub const ACTION_RETURN: u32 = 0;
/// Restore every saved register and jump to the original function with the
/// hook site's stack intact (the original returns to the resume address).
pub const ACTION_CALL_ORIGINAL: u32 = 1;

/// Mid-function entry (`Entry::Jmp`): replay the displaced instructions and
/// continue at the resume address (the continuation sled).
pub const ACTION_CONTINUE: u32 = 2;
/// Mid-function entry (`Entry::Jmp`): do NOT replay the displaced
/// instructions; jump to the hook's skip target instead (the function's
/// epilogue, or any address the handler selected in the skip slot).
pub const ACTION_SKIP: u32 = 3;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Entry {
    /// The hook site is a 5-byte `call`; the trampoline was entered with the
    /// resume address already on the stack.
    Call,
    /// The hook site is an arbitrary instruction boundary **inside** a
    /// function, hooked with a 5-byte `jmp` over `Hook::original` (the
    /// displaced instructions, padded with `nop`s).
    ///
    /// The site is entered by a `jmp`, so no return address is pushed and
    /// `rsp % 16` is 0 or 8 depending on the function's frame: the
    /// `pebble_jmp_trampoline!` glue aligns its own frame dynamically, saves
    /// the full register state ([`JmpContext`]) and restores it exactly.
    /// `resume` is the address after the displaced instructions and `skip`
    /// the image-base VA the `ACTION_SKIP` path jumps to (normally the
    /// function's epilogue).
    Jmp { resume: usize, skip: usize },
    /// The hook site is a **function entry**, hooked with a 5-byte `jmp` over
    /// the prologue prefix in `Hook::original` (padded with `nop`s).
    ///
    /// A function entry is reached by a `call`, so `rsp % 16 == 8` - exactly
    /// the alignment the shared trampoline expects; it does NOT push a fake
    /// return address.  `ACTION_RETURN` therefore `ret`s to the real caller
    /// (the "abort" path: set `Context::rax` to the function's no-op result),
    /// and `ACTION_CALL_ORIGINAL` jumps to a continuation sled the launcher
    /// builds from `original` + `resume` (replay the displaced prologue, then
    /// continue at `resume`).
    Function { resume: usize },
}

/// One native hook: everything the launcher and the docs need.
pub struct Hook {
    /// Stable id used on the launcher command line (`--native-mods`).
    pub id: &'static str,
    /// Python mod that owns the hook's assembly patches.
    pub mod_name: &'static str,
    /// Image-base VA of the patched instruction (verified against `original`).
    pub hook_va: usize,
    /// The bytes expected at `hook_va` before patching (the original
    /// `call`/`jmp` the assembly mod replaces); the launcher verifies them
    /// against the live image.
    pub original: &'static [u8],
    pub entry: Entry,
    /// Exported `static` holding the trampoline address; the launcher reads
    /// the pointer from the injected module.
    pub trampoline_export: &'static str,
    /// `(mod, patch)` byte patches omitted while this hook is active.
    pub exclude_patches: &'static [(&'static str, &'static str)],
}

/// Every native hook in the DLL: pebble-re-owned first, then extra mods.
pub fn registry() -> Vec<Hook> {
    let mut hooks = Vec::new();
    mods::registry(&mut hooks);
    extra_native_mods::registry(&mut hooks);
    hooks
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_registered_hook_is_described_in_the_manifest() {
        let manifest = include_str!("../manifest.json");
        for hook in registry() {
            assert!(manifest.contains(hook.id), "{} missing from manifest.json", hook.id);
            assert!(manifest.contains(hook.trampoline_export),
                    "{} missing from manifest.json", hook.trampoline_export);
            assert!(!hook.original.is_empty());
            for (mod_name, patch) in hook.exclude_patches {
                assert!(manifest.contains(mod_name) && manifest.contains(patch),
                        "{mod_name}/{patch} missing from manifest.json");
            }
        }
    }

    #[test]
    fn hook_ids_are_unique() {
        let hooks = registry();
        for (index, hook) in hooks.iter().enumerate() {
            assert!(!hooks[..index].iter().any(|other| other.id == hook.id));
        }
    }
}
