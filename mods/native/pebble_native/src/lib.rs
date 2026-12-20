//! pebble_native: compiled Rust native mods for the 2026121602 Pebble client.
//!
//! A native mod replaces one hand-assembled x86 stub of a Python memory mod
//! with compiled Rust. The launcher (`mods/clientside/src/launcher.py`,
//! `--native-mods`) injects this DLL into the suspended game process, writes a
//! 5-byte `call` to a per-hook thunk that jumps to one of the exported
//! trampolines, and omits the matching assembly patches for that launch.
//!
//! Layout: one file per mod in [`mods`], each exposing `registry()`.
//! [`registry`] at the bottom of this file is the single aggregation point.
#![allow(bad_asm_style)]

pub mod context;
pub mod game;
pub mod mods;
pub mod trampoline;

pub use context::Context;

/// Return from the trampoline without calling the original; the handler's
/// `Context::rax` is the value the hooked caller observes.
pub const ACTION_RETURN: u32 = 0;
/// Restore every saved register and jump to the original function with the
/// hook site's stack intact (the original returns to the resume address).
pub const ACTION_CALL_ORIGINAL: u32 = 1;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Entry {
    /// The hook site is a 5-byte `call`; the trampoline was entered with the
    /// resume address already on the stack.
    Call,
    /// The hook site is a 5-byte `jmp`; the trampoline pushes `resume` as a
    /// fake return address before saving registers.
    Jmp { resume: usize },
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

pub fn registry() -> Vec<Hook> {
    let mut hooks = Vec::new();
    hooks.extend(mods::chat_notice::registry());
    hooks.extend(mods::hub_preview::registry());
    // PORTS: append each ported mod's registry() here (one line per mod).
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
