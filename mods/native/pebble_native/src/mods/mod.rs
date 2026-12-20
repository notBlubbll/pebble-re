//! pebble-re-owned native mods: one file per mod, each exposing
//! `registry() -> Vec<crate::Hook>`.
//!
//! Server-owned native mods (Hub-specific hooks and anything that belongs to a
//! znw_pb-server mod) do NOT live here: they ship inside the mod itself at
//! `<znw_pb-server>/mods/<name>/native/` and `build.rs` compiles them in
//! through the extra-mod roots. See `docs/tooling/NATIVE_MODS.md`.
//!
//! Parallel port agents of pebble-re-owned mods: create `src/mods/<mod>.rs`,
//! add one `pub mod` line below and one `manifest/<mod>.json`; nothing else is
//! shared (`lib.rs` aggregates automatically).

/// Append every pebble-re-owned native mod's hooks to `hooks`.
///
/// Currently empty: every shipped native hook is server-owned and lives in
/// znw_pb-server. Add `hooks.extend(<mod>::registry());` lines here when a
/// pebble-re-owned mod exists.
pub fn registry(_hooks: &mut Vec<crate::Hook>) {}
