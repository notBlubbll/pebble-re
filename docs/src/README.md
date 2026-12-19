# Client internals: Rust source -> docs

The 1602 client embeds Rust panic `Location` strings (`src/<module>.rs:line`),
so the binary itself tells us the real module paths. This table is the index
for notes about the client. Counts are labelled functions / panic sites from
[`_re/rust_source_map.json`](../../_re/rust_source_map.json) (314 first-party
files, 6665 labelled functions, 12246 Location statics). Exact panic lines are
the `src_<module>_rs_<line>` names in that JSON; decompiled output, when
generated, goes to `_re/decompiled/rust/src__<module>.c` (see
[`../tooling/RUST_SOURCE_MAP.md`](../tooling/RUST_SOURCE_MAP.md) for the method and
[`../tooling/RUST_MODULES.md`](../tooling/RUST_MODULES.md) for the per-module HLIL dumps).

| Rust source (1602) | funcs | panic sites | Our docs | Decompiled output |
|---|---:|---:|---|---|
| `src/world.rs` | 478 | 85 | [`world/WORLD.md`](world/WORLD.md), [`world/WORLD_SIZE.md`](world/WORLD_SIZE.md) | `_re/decompiled/rust/src__world.c` |
| `src/world/streamed.rs` | 44 | 61 | [`world/WORLD.md`](world/WORLD.md) | `_re/decompiled/rust/src__world__streamed.c` |
| `src/dims.rs` | 29 | 44 | [`world/WORLD.md`](world/WORLD.md), [`dims/BOOK_GENERATION.md`](dims/BOOK_GENERATION.md) | `_re/decompiled/rust/src__dims.c` |
| `src/dims/streaming.rs` | 29 | 31 | [`world/WORLD.md`](world/WORLD.md) | `_re/decompiled/rust/src__dims__streaming.c` |
| `src/terrain.rs` | 48 | 75 | - | `_re/decompiled/rust/src__terrain.c` |
| `src/terrain/streaming.rs` | 3 | 9 | [`world/WORLD_SIZE.md`](world/WORLD_SIZE.md) | `_re/decompiled/rust/src__terrain__streaming.c` |
| `src/inventory.rs` | 78 | 22 | [`save/SAVES.md`](save/SAVES.md), [`../server/CREATIVE_HOME.md`](../server/CREATIVE_HOME.md) | `_re/decompiled/rust/src__inventory.c` |
| `src/blocks.rs` | 65 | 19 | [`blocks/BLOCKS.md`](blocks/BLOCKS.md) | `_re/decompiled/rust/src__blocks.c` |
| `src/mesher.rs` | 46 | 61 | - | `_re/decompiled/rust/src__mesher.c` |
| `src/assets.rs` | 54 | 44 | [`ENGINE.md`](ENGINE.md), [`game/DISTRIBUTION.md`](game/DISTRIBUTION.md) | `_re/decompiled/rust/src__assets.c` |
| `src/models.rs` | 38 | 92 | [`models/CHARACTER.md`](models/CHARACTER.md), [`entities/ENTITIES.md`](entities/ENTITIES.md) | `_re/decompiled/rust/src__models.c` |
| `src/game.rs` | 28 | 84 | [`game/DISTRIBUTION.md`](game/DISTRIBUTION.md), [`game/UPDATE_ARCHIVE.md`](game/UPDATE_ARCHIVE.md) | `_re/decompiled/rust/src__game.c` |
| `src/dungeon/mod.rs` | 40 | 73 | - | `_re/decompiled/rust/src__dungeon__mod.c` |
| `src/items.rs` | 21 | 15 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src__items.c` |
| `src/entities.rs` | 20 | 46 | [`entities/ENTITIES.md`](entities/ENTITIES.md) | `_re/decompiled/rust/src__entities.c` |
| `src/monsters.rs` | 21 | 64 | [`entities/ENTITIES.md`](entities/ENTITIES.md) | `_re/decompiled/rust/src__monsters.c` |
| `src/snowfolk.rs` | 20 | 62 | [`entities/ENTITIES.md`](entities/ENTITIES.md), [`dialogue/snowman.md`](dialogue/snowman.md) | `_re/decompiled/rust/src__snowfolk.c` |
| `src/goblins.rs` | 20 | 36 | [`dialogue/goblin-trader.md`](dialogue/goblin-trader.md) | `_re/decompiled/rust/src__goblins.c` |
| `src/folk.rs` | 9 | 26 | [`dialogue/`](dialogue/) | `_re/decompiled/rust/src__folk.c` |
| `src/greeter.rs` | 4 | 19 | [`dialogue/greeter-cat.md`](dialogue/greeter-cat.md) | `_re/decompiled/rust/src__greeter.c` |
| `src/villages.rs` | 19 | 150 | [`dialogue/villager.md`](dialogue/villager.md), [`world/WORLD.md`](world/WORLD.md) | `_re/decompiled/rust/src__villages.c` |
| `src/player_villages.rs` | 16 | 5 | [`../server/CREATIVE_HOME.md`](../server/CREATIVE_HOME.md) | `_re/decompiled/rust/src__player_villages.c` |
| `src/save.rs` | 4 | 8 | [`save/SAVES.md`](save/SAVES.md) | `_re/decompiled/rust/src__save.c` |
| `src/character.rs` | 4 | 24 | [`models/CHARACTER.md`](models/CHARACTER.md) | `_re/decompiled/rust/src__character.c` |
| `src/render/mod.rs` | 27 | 66 | [`render/RENDERER.md`](render/RENDERER.md), [`render/BACKENDS.md`](render/BACKENDS.md), [`render/NO_GPU.md`](render/NO_GPU.md) | `_re/decompiled/rust/src__render__mod.c` |
| `src/multiplayer/wire.rs` | 3 | 5 | [`../protocol/PROTOCOL.md`](../protocol/PROTOCOL.md) | `_re/decompiled/rust/src__multiplayer__wire.c` |
| `src/loadbar.rs` | 10 | 5 | [`loadbar.md`](loadbar.md) | `_re/decompiled/rust/src__loadbar.c` |
| `src/commands.rs` | 1 | 1 | [`../mods/COMMANDS.md`](../mods/COMMANDS.md) | `_re/decompiled/rust/src__commands.c` |
| `src/chests.rs` | 1 | 1 | [`../server/CHESTS.md`](../server/CHESTS.md) | `_re/decompiled/rust/src__chests.c` |
| `src/chat_style.rs` | 2 | 3 | [`../mods/CHAT_RESEARCH.md`](../mods/CHAT_RESEARCH.md) | `_re/decompiled/rust/src__chat_style.c` |
| `src/furnace.rs` | 12 | 44 | - | `_re/decompiled/rust/src__furnace.c` |
| `src/wands.rs` | 16 | 23 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src__wands.c` |
| `src/gear_roll.rs` | 20 | 23 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src__gear_roll.c` |
| `src/material_catalog.rs` | 29 | 26 | [`items/ITEMS.md`](items/ITEMS.md) | `_re/decompiled/rust/src__material_catalog.c` |
| `src/ui.rs` / `src/hud.rs` / `src/infopanel.rs` / `src/invscreen.rs` | 20/14/14/14 | 17/13/17/35 | [`../mods/COMMANDS.md`](../mods/COMMANDS.md) | `_re/decompiled/rust/src__ui.c` ... |

- A dash means no dedicated notes yet; the count columns still tell you how
  much of the module is reachable through panic labels.
- `docs/src/<path>/` mirrors `src/<path>.rs`: `docs/src/world/` is about
  `src/world.rs` and its children, `docs/src/render/` about `src/render/`.
- Cross-cutting notes ([`ENGINE.md`](ENGINE.md)) and the startup path
  ([`loadbar.md`](loadbar.md)) sit at this folder's root.
