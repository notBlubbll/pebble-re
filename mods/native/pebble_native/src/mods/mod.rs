//! One file per ported mod. Each exposes `registry() -> Vec<Hook>`; add the
//! module here and its line in `crate::registry()` (end of `lib.rs`).
//!
//! Parallel port agents: create a new file, add one `pub mod` line here and
//! one `hooks.extend(...)` line in `lib.rs`. Nothing else is shared.

pub mod chat_notice;
pub mod hub_preview;
