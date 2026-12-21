# Client internals: Rust source -> docs

The 1602 client embeds Rust panic `Location` strings (`src/<module>.rs:line`),
so the binary itself tells us the real module paths. This table is the index
for notes about the client. Counts are labelled functions / panic sites from
[`_re/rust_source_map.json`](../../_re/rust_source_map.json) (314 first-party
files, 6665 labelled functions, 12246 Location statics). Exact panic lines are
the `src_<module>_rs_<line>` names in that JSON; decompiled output, when
generated, goes to `_re/decompiled/rust/src/<module>.rs.c` (the dump mirrors
the real source tree; it is not checked in and is regenerated per build - see
[`../tooling/UPDATING.md`](../tooling/UPDATING.md) - with
[`../tooling/RUST_SOURCE_MAP.md`](../tooling/RUST_SOURCE_MAP.md) for the method and
[`../tooling/RUST_MODULES.md`](../tooling/RUST_MODULES.md) for the per-module HLIL dumps).

| Rust source (1602) | funcs | panic sites | Our docs | Pseudocode target (regenerate) |
|---|---:|---:|---|---|
| `src/world.rs` | 478 | 85 | [`world/WORLD.md`](world/WORLD.md), [`world/WORLD_SIZE.md`](world/WORLD_SIZE.md) | `_re/decompiled/rust/src/world.rs.c` |
| `src/world/streamed.rs` | 44 | 61 | [`world/WORLD.md`](world/WORLD.md) | `_re/decompiled/rust/src/world/streamed.rs.c` |
| `src/dims.rs` | 29 | 44 | [`world/WORLD.md`](world/WORLD.md), [`dims/BOOK_GENERATION.md`](dims/BOOK_GENERATION.md) | `_re/decompiled/rust/src/dims.rs.c` |
| `src/dims/streaming.rs` | 29 | 31 | [`world/WORLD.md`](world/WORLD.md) | `_re/decompiled/rust/src/dims/streaming.rs.c` |
| `src/terrain.rs` | 48 | 75 | - | `_re/decompiled/rust/src/terrain.rs.c` |
| `src/terrain/streaming.rs` | 3 | 9 | [`world/WORLD_SIZE.md`](world/WORLD_SIZE.md) | `_re/decompiled/rust/src/terrain/streaming.rs.c` |
| `src/inventory.rs` | 78 | 22 | [`save/SAVES.md`](save/SAVES.md), [`../server/CREATIVE_HOME.md`](../server/CREATIVE_HOME.md) | `_re/decompiled/rust/src/inventory.rs.c` |
| `src/blocks.rs` | 65 | 19 | [`blocks/BLOCKS.md`](blocks/BLOCKS.md) | `_re/decompiled/rust/src/blocks.rs.c` |
| `src/mesher.rs` | 46 | 61 | - | `_re/decompiled/rust/src/mesher.rs.c` |
| `src/assets.rs` | 54 | 44 | [`ENGINE.md`](ENGINE.md), [`game/DISTRIBUTION.md`](game/DISTRIBUTION.md) | `_re/decompiled/rust/src/assets.rs.c` |
| `src/models.rs` | 38 | 92 | [`models/CHARACTER.md`](models/CHARACTER.md), [`entities/ENTITIES.md`](entities/ENTITIES.md) | `_re/decompiled/rust/src/models.rs.c` |
| `src/game.rs` | 28 | 84 | [`game/DISTRIBUTION.md`](game/DISTRIBUTION.md), [`game/UPDATE_ARCHIVE.md`](game/UPDATE_ARCHIVE.md) | `_re/decompiled/rust/src/game.rs.c` |
| `src/dungeon/mod.rs` | 40 | 73 | - | `_re/decompiled/rust/src/dungeon/mod.rs.c` |
| `src/items.rs` | 21 | 15 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src/items.rs.c` |
| `src/entities.rs` | 20 | 46 | [`entities/ENTITIES.md`](entities/ENTITIES.md) | `_re/decompiled/rust/src/entities.rs.c` |
| `src/monsters.rs` | 21 | 64 | [`entities/ENTITIES.md`](entities/ENTITIES.md) | `_re/decompiled/rust/src/monsters.rs.c` |
| `src/snowfolk.rs` | 20 | 62 | [`entities/ENTITIES.md`](entities/ENTITIES.md), [`dialogue/snowman.md`](dialogue/snowman.md) | `_re/decompiled/rust/src/snowfolk.rs.c` |
| `src/goblins.rs` | 20 | 36 | [`dialogue/goblin-trader.md`](dialogue/goblin-trader.md) | `_re/decompiled/rust/src/goblins.rs.c` |
| `src/folk.rs` | 9 | 26 | [`dialogue/`](dialogue/) | `_re/decompiled/rust/src/folk.rs.c` |
| `src/greeter.rs` | 4 | 19 | [`dialogue/greeter-cat.md`](dialogue/greeter-cat.md) | `_re/decompiled/rust/src/greeter.rs.c` |
| `src/villages.rs` | 19 | 150 | [`dialogue/villager.md`](dialogue/villager.md), [`world/WORLD.md`](world/WORLD.md) | `_re/decompiled/rust/src/villages.rs.c` |
| `src/player_villages.rs` | 16 | 5 | [`../server/CREATIVE_HOME.md`](../server/CREATIVE_HOME.md) | `_re/decompiled/rust/src/player_villages.rs.c` |
| `src/save.rs` | 4 | 8 | [`save/SAVES.md`](save/SAVES.md) | `_re/decompiled/rust/src/save.rs.c` |
| `src/character.rs` | 4 | 24 | [`models/CHARACTER.md`](models/CHARACTER.md) | `_re/decompiled/rust/src/character.rs.c` |
| `src/render/mod.rs` | 27 | 66 | [`render/RENDERER.md`](render/RENDERER.md), [`render/BACKENDS.md`](render/BACKENDS.md), [`render/NO_GPU.md`](render/NO_GPU.md) | `_re/decompiled/rust/src/render/mod.rs.c` |
| `src/multiplayer/wire.rs` | 3 | 5 | [`../protocol/PROTOCOL.md`](../protocol/PROTOCOL.md) | `_re/decompiled/rust/src/multiplayer/wire.rs.c` |
| `src/loadbar.rs` | 10 | 5 | [`loadbar.md`](loadbar.md) | `_re/decompiled/rust/src/loadbar.rs.c` |
| `src/commands.rs` | 1 | 1 | [`../mods/COMMANDS.md`](../mods/COMMANDS.md) | `_re/decompiled/rust/src/commands.rs.c` |
| `src/chests.rs` | 1 | 1 | [`../server/CHESTS.md`](../server/CHESTS.md) | `_re/decompiled/rust/src/chests.rs.c` |
| `src/chat_style.rs` | 2 | 3 | [`../mods/CHAT_RESEARCH.md`](../mods/CHAT_RESEARCH.md) | `_re/decompiled/rust/src/chat_style.rs.c` |
| `src/furnace.rs` | 12 | 44 | - | `_re/decompiled/rust/src/furnace.rs.c` |
| `src/wands.rs` | 16 | 23 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src/wands.rs.c` |
| `src/gear_roll.rs` | 20 | 23 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src/gear_roll.rs.c` |
| `src/material_catalog.rs` | 29 | 26 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src/material_catalog.rs.c` |
| `src/ui.rs` / `src/hud.rs` / `src/infopanel.rs` / `src/invscreen.rs` | 20/14/14/14 | 17/13/17/35 | [`../mods/COMMANDS.md`](../mods/COMMANDS.md) | `_re/decompiled/rust/src/ui.rs.c` ... |

- A dash means no dedicated notes yet; the count columns still tell you how
  much of the module is reachable through panic labels.
- `docs/src/<path>/` mirrors `src/<path>.rs`: `docs/src/world/` is about
  `src/world.rs` and its children, `docs/src/render/` about `src/render/`.
- Cross-cutting notes ([`ENGINE.md`](ENGINE.md)) and the startup path
  ([`loadbar.md`](loadbar.md)) sit at this folder's root.
- Each affected doc now carries a short **Build 2001** section with the
  headline deltas; the full per-feature findings for that build are consolidated
  under [`docs/builds/2001/`](../builds/2001/README.md). The 1602 content below
  remains the current description.
