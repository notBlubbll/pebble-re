# `src/loadbar.rs` - startup loading bar

The startup loading bar is a small module (10 labelled functions, 5 panic
sites in the 1602 map) but it is the source of a startup crash that matters
when testing clientside mods.

## Known panic

- `src/loadbar.rs:246:33` - `RefCell already mutably borrowed`. The location is
  static `0x142507e80` in the 1602 client. Any mod that forces this path during
  startup panics the client before the main menu.

Related notes:

- [`../../mods/clientside/PATCHES.md`](../../mods/clientside/PATCHES.md) -
  clientside patch details; the startup panic is described in the patch notes.
- [`entities/ENTITIES.md`](entities/ENTITIES.md) - one launch with the
  summon mod applied panicked at `src/loadbar.rs:246`.
- [`../server/LOCAL_SERVER.md`](../server/LOCAL_SERVER.md) - the local server
  skips the call when the option is disabled.
- [`../tooling/OFFSETS.md`](../tooling/OFFSETS.md) - the `.rdata` zero run that
  surrounds the loadbar code (the Hub snowman mod in znw documents the
  startup-panic lesson for `0x14262E5F3`).
- [`../tooling/RUST_SOURCE_MAP.md`](../tooling/RUST_SOURCE_MAP.md) - how the
  `src/loadbar.rs:246:33` Location was mapped to a function.

Decompiled output, when generated: `_re/decompiled/rust/src/loadbar.rs.c` (not
checked in; regenerate per [`UPDATING.md`](../tooling/UPDATING.md)).
