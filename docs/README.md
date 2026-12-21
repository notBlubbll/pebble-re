# Documentation index

All long-form notes live under `docs/`. The repository root keeps only
[`README.md`](../README.md) (project overview) and [`AGENTS.md`](../AGENTS.md)
(working rules for agents).

The layout follows the game's real Rust module paths (recovered from the
binary's panic `Location` statics, see [`tooling/RUST_SOURCE_MAP.md`](tooling/RUST_SOURCE_MAP.md)),
not the order in which the notes happened to be written.

The **current client build is 2103** (`2026122103`; exe
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`, SHA-256
`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`). 2001
(`2026122001`) is the previous build, and 1602 (`2026121602`) the one before it,
kept as the base of the per-build tables.

## Layout

| Folder | What it documents | Client source it maps to |
|---|---|---|
| [`src/`](src/README.md) | client internals | `src/*.rs` (one folder per module path that has notes) |
| [`protocol/`](protocol/) | wire format and HTTP/website endpoints | `src/multiplayer/wire.rs`, serde tag tables |
| [`server/`](server/) | private/local servers, proxy, admin and website APIs | `_re/server.py`, `_re/proxy.py`, `_re/local_auth.py` |
| [`mods/`](mods/) | clientside/proxy/private-server mods and commands | `mods/`, `MOD_COMMANDS.md` |
| [`tooling/`](tooling/) | reverse-engineering method and address maps | `_re/*.py`, `Pebble.exe` |
| [`builds/`](builds/2103/README.md) | per-build consolidated findings; currently build 2103 | the same client modules, for one release |

```
docs/
  README.md                  this index
  src/                       client internals, by Rust module path
    README.md                Rust source file -> docs -> regenerated pseudocode (mirrored tree) -> panic sites
    ENGINE.md                engine stack, crate and module map
    loadbar.md               src/loadbar.rs startup panic notes
    world/                   src/world.rs, src/world/streamed.rs, src/dims*, src/terrain/streaming.rs
    blocks/                  src/blocks.rs
    items/                   src/items.rs
    entities/                src/entities.rs, src/monsters.rs, src/snowfolk.rs, ...
    models/                  src/models.rs
    save/                    src/save.rs
    render/                  src/render/*
    game/                    src/game.rs (updater, distribution, archive)
    dims/                    src/dims.rs (dimension naming, book data)
    dialogue/                NPC speech (src/folk.rs, greeter.rs, goblins.rs, snowfolk.rs, villages.rs)
  protocol/                  PROTOCOL.md, EXTERNAL_PROTOCOL_AUDIT.md, FORMATS.md
  server/                    LOCAL_SERVER.md, LOCAL_API.md, API.md, LOGIN.md, PROXY.md,
                             CHESTS.md, CREATIVE_HOME.md, DISCORD.md
  mods/                      MOD_COMMANDS.md, COMMANDS.md, CHAT_RESEARCH.md, MINECRAFT_LOOK.md
  tooling/                   OFFSETS.md, RETOOLS.md, RUST_SOURCE_MAP.md, RUST_MODULES.md,
                             NATIVE_MODS.md, CSHARP_LAUNCHER.md
  builds/                    per-build consolidated findings
    2103/                    README.md index; items, blocks, entities, dialogue,
                              world, protocol/formats/saves, render/engine,
                              loot, offsets, drift, vanilla-vs-server
    2001/                     the previous build's consolidated findings
```

`mods/clientside/*.md` stays under `mods/`: those files document the patch
sources that live next to them.

## Where do I put a new doc?

Classify by what the note is about, not by where it used to sit:

1. **A client Rust module** -> `docs/src/<module path>/` (for example a note
   about `src/dungeon/layout.rs` goes to `docs/src/dungeon/layout/`). Update
   [`src/README.md`](src/README.md) with the new row.
2. **Wire or HTTP protocol** -> `docs/protocol/`.
3. **A private/local server, proxy or control API** -> `docs/server/`.
4. **A clientside/proxy/server mod or command** -> `docs/mods/`.
5. **RE method, offsets or tooling** -> `docs/tooling/`.
6. **Findings about one specific build** -> `docs/builds/<build>/`, with an
   index entry in that folder's `README.md`, and a short "Build 2001" section
   in each affected module doc linking to it.

Keep the historical uppercase file names (`WORLD.md`, `PROTOCOL.md`, ...);
subfolders are lowercase module paths, matching Rust.

## Generated documents

Some docs are written by scripts and checked by tests. Regenerate into the new
paths:

```powershell
python _re/item_catalog.py --exe PATH --update docs/src/items/ITEMS.md
python _re/command_catalog.py --exe PATH --check --doc docs/mods/COMMANDS.md
python _re/entity_catalog.py --exe PATH --check --doc docs/src/entities/ENTITIES.md
```

`_re/rust_panic_map.py` regenerates `_re/rust_source_map.md` and
`_re/rust_source_map.json`; [`tooling/RUST_SOURCE_MAP.md`](tooling/RUST_SOURCE_MAP.md)
explains the method.

## Link check

```powershell
python _re/check_doc_links.py
```

validates relative Markdown links and `#anchors` across `docs/`, `mods/` and the
root `*.md` files. `_re/test_doc_links.py` runs the same check in the test suite.
