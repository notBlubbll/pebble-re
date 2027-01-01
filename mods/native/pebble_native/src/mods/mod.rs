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

pub mod back_command;
pub mod desktop_sync;
pub mod god_mode;
pub mod god_mode_chat;
pub mod glyph_probe;
pub mod hub_portal;
pub mod instant_pickup;
pub mod intro_skip;
pub mod session_resume;
pub mod look;
pub mod lookup_guard;
pub mod profile_save;
pub mod slash_prefix;
pub mod sprint;
pub mod styled_chat;
pub mod summon;
pub mod tp_command;
pub mod v_trigger;

/// Append every pebble-re-owned native mod's hooks to `hooks`.
pub fn registry(hooks: &mut Vec<crate::Hook>) {
    hooks.extend(back_command::registry());
    hooks.extend(desktop_sync::registry());
    hooks.extend(god_mode::registry());
    hooks.extend(god_mode_chat::registry());
    hooks.extend(glyph_probe::registry());
    hooks.extend(hub_portal::registry());
    hooks.extend(instant_pickup::registry());
    hooks.extend(intro_skip::registry());
    hooks.extend(look::registry());
    hooks.extend(lookup_guard::registry());
    hooks.extend(profile_save::registry());
    hooks.extend(slash_prefix::registry());
    hooks.extend(sprint::registry());
    hooks.extend(styled_chat::registry());
    hooks.extend(summon::registry());
    hooks.extend(tp_command::registry());
    hooks.extend(v_trigger::registry());
}
