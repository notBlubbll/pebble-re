# Rust modules - decompiled pseudocode

Per-source-file HLIL for the first-party Rust modules of the 1602 client, built
from the panic-site source map.

> The output tree is regenerated for each client build and is **not checked
> in** (the 1602 generation was removed when build 2001 landed). The counts
> below describe the 1602 generation; see
> [`UPDATING.md`](UPDATING.md) for the regeneration steps.

## What was produced

| artifact | contents |
|---|---|
| `_re/rust_module_map.json` | function VA -> `{file, lines, basis, va_end, size}`; `basis` is `panic` (proven by a referenced `Location` static) or `address` (inferred from a contiguous run of same-file functions) |
| `_re/rust_module_map.py` | generator for the map (reuses `rust_panic_map.py` for `.pdata` and path classification) |
| `_re/decompiled/rust/src/<module path>.rs.c` | one pseudocode file per source file, mirroring the real source tree: header, then every function in address order with a banner (`sub_<va>`, size, panic lines, basis, callers/callees) and its Binary Ninja HLIL; third-party/build-script files go under `vendor/` |
| `_re/decompiled/rust/INDEX.md` | per-module counts, address range, output size, decompile failures, Oxidizer comparison notes; links are relative to this file |
| `_re/decompiled/rust/.cache/` | raw per-function HLIL (gitignored) so a crash/resume never redoes work |
| `_re/rust_decompile_modules.py` | dumper/assembler (`plan`, `check`, `dump`, `index`, `oxidizer` subcommands) |
| `_re/test_rust_module_map.py` | run grouping, inferred attribution, and an integration test on the pinned client |

Coverage: **6 665 labelled -> 7 709 of 49 595** `.pdata` functions (+1 044
inferred by address), across **250 first-party modules**; 2 588 functions were
decompiled to **68.5 MB** of pseudocode, with **64 functions BN does not define**
(recorded per module in `INDEX.md`; they are `.pdata` starts BN merged into a
neighbouring function - Oxidizer can be pointed at those addresses).

The docs table counts a function in *every* file whose panic sites it references
(inlining); the module map assigns each function to a single primary file, so
per-file numbers there (e.g. `src/world.rs` 478) are larger than the module
files here (716 total for world.rs, 319 panic-labelled + 397 inferred).

## Regenerating one module

```powershell
# 1. BN session on the pinned client (skip if one already listens on the port)
& "$env:LOCALAPPDATA\Programs\Vector35\BinaryNinja\plugins\python\python.exe" _re\bn_server.py `
    C:\Users\User\AppData\Local\Temp\opencode\Pebble-2026121602\Pebble\Pebble.exe --port 8101

# 2. rebuild the attribution (fast) and dump/assemble one module
python _re\rust_module_map.py
python _re\rust_decompile_modules.py dump --modules src/world.rs --port 8101

# 3. refresh the index, optionally append Oxidizer output for 3 functions
python _re\rust_decompile_modules.py index
python _re\rust_decompile_modules.py oxidizer --modules src/world.rs --count 3
```

`python` must be a 3.14 interpreter with `pefile` (the machine's
`C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe`). A module
file is only written once all of its functions are fetched; rerunning the same
command resumes from the cache.

Output paths mirror the real source tree, so a module's file is its source path
plus `.c` (`src/dims/cache.rs` -> `_re/decompiled/rust/src/dims/cache.rs.c`);
non-first-party paths (cargo registry, rustc, build-script `OUT_DIR`) go under
`_re/decompiled/rust/vendor/`. `plan` prints the old flat name -> new path for
every dumped module and `check` verifies the tree against
`_re/rust_module_map.json` without needing Binary Ninja:

```powershell
python _re\rust_decompile_modules.py plan
python _re\rust_decompile_modules.py check
```

## What the modules appear to be responsible for

| module | appears responsible for |
|---|---|
| `src/world.rs` | world/chunk state: chunk grid at `+0x1724` (size) / `+0x1738`, layout selection `sub_14171f190`, block/entity draw lists |
| `src/terrain.rs` | terrain generation: the 141 KB chunk fill `sub_140e1fc80`, noise/surface passes, height+block placement |
| `src/world/streamed.rs` | streamed (on-demand) world loading and chunk residency |
| `src/dims.rs`, `src/dims/streaming.rs` | dimension registry and per-dimension streaming |
| `src/dims/forms.rs` | dimension forms (string `forms::isles` - the `sky` form) |
| `src/dimension_pack.rs` | parses the built-in dimension pack JSON (see lead (c)) |
| `src/inventory.rs` | inventory/equipment state, its (de)serialisation cluster `0x14168a4d0..0x14168e520` |
| `src/blocks.rs` | block definitions/registry, per-block properties |
| `src/mesher.rs` (+ `mesher/leaf_canopy.rs`) | chunk/block meshing, foliage canopy meshing |
| `src/models.rs` | block/item model data |
| `src/game.rs` | game loop and frame orchestration |
| `src/dungeon/*` | dungeon generation (`generator.rs` 27 KB entry, `layout.rs`, `build.rs`), play loop, drawing, map view |
| `src/material_catalog.rs` | material catalog (names, colours, per-material data) |
| `src/assets.rs` | asset loading/decoding |
| `src/gear_roll.rs`, `gearcard.rs`, `wands.rs`, `invscreen.rs` | gear rolls, gear cards, wands, inventory screen |
| `src/ui.rs`, `gamedraw.rs`, `render/mod.rs`, `art.rs`, `infopanel.rs` | UI, drawing and rendering |
| `src/monsters.rs`, `goblins.rs`, `folk.rs`, `villages.rs`, `player_villages.rs`, `snowfolk.rs` | mobs, NPC folk, villages |
| `src/multiplayer/voice.rs` | multiplayer voice chat |
| `src/portalgame.rs`, `portalwand/pencil.rs`, `shellboat.rs` | portal mini-game, portal wand, shell boat |
| `src/chunk_stream.rs` | chunk streaming helpers |
| `src/loadbar.rs` | loading bar |
| `src/furnace.rs`, `cauldron.rs`, `mineshaft.rs`, `plants.rs` | furnace, cauldron, mineshaft and plant logic |

The complete per-module table (all 250 files) is `_re/decompiled/rust/INDEX.md`;
each module links to its file relative to that index (`src/dims/cache.rs.c`).

## Leads (not conclusions)

### (a) `home_size` -> `Client+0x14df9`

- The byte at `Client+0x14df9` is read in `sub_1402afc70` (`src/items.rs`,
  panic lines 1111-1115) and passed as the third argument to the selector at
  `0x14171f4e0` (cold part of `sub_14171f190`, `src/world.rs`):
  `char rbx_4 = *(arg1 + 0x14df9) ... sub_14171f4e0(&var_18e0, arg5, rbx_4)`.
  The same byte is compared against a snapshot (`rbx_4 == var_4960.b`) to skip
  recomputing the layout, so it is a *current* size/state value, not a constant.
- Adjacent bytes are inventory mode flags checked throughout `src/inventory.rs`:
  `Client+0x14df5` (12 reads) and `+0x14df6` (4 reads). If `home_size` is stored
  as a small field in that cluster, `+0x14df8/+0x14df9` is where to look.
- `0x140a48014` lies in `sub_140a47250`, which panic attribution assigns to
  **serde `de.rs`** - the `home_size` parse is a monomorphised
  `Deserialize` instantiation, so its panic labels cannot name the owning game
  struct. `0x140643960` lies in `sub_1406436e0`, which is **unattributed**
  (no panic sites inside a first-party run). That is exactly why the link
  remains unproven from labels alone.

### (b) third world-size placement site `0x1411ae010`

- `0x1411ae010` is inside `sub_1411a91d0` (0x1411a91d0-0x1411ae64b),
  called from `sub_140f5b000` (`src/world.rs:339,390`) as
  `sub_1411ae010(&var_1928, var_19a0, var_2080, var_2078)` right after
  `sub_140f31370` and before `sub_140f57ff0` - it works on the same chunk/region
  state.
- In its HLIL the size check is the block-coordinate clamp
  `if (r14_13 s< (r11_9 << 4) - 3)` / `if (r12_11 s< (r11_9 << 4) - 3)` with
  `r11_9 = *(rbp + 0x1724)`: i.e. `coord < S*16 - 3` for a 3-wide feature, where
  `S` is the same world-size field used by the layout selector `sub_14171f190`.
  This is the placement/bounds pass for structures near the world edge.

### (c) chunk-terrain generator dispatch

- `src/dimension_pack.rs` (`sub_140b68580`) parses an embedded JSON pack where
  every dimension has `"kind": "overworld" | "void" | "sky"`, plus per-dimension
  toggles already seen in the data: `"structures": false`,
  `"trees": { "leaves": false }`, `"place": [{ "thing": "island" | "tree" |
  "structure" | "pillar" | "statue", "layout": "scatter" | "grid", ... }]`.
  A flat generator would be a new `kind` (or a `place`-driven generator) here.
- `src/dims/forms.rs` materialises the `sky` form (`forms::isles` string), so
  the form dispatch lives there; the `overworld` kind is materialised by the
  terrain generator in `src/terrain.rs` (entry candidates: `sub_140e1fc80`,
  141 KB, and `sub_140e15bc0`, 28 KB, address-inferred).
- No `flat`/`superflat` generator string exists in the binary (`/strings` hits
  are ore descriptions and gear text), so a flat world is not a shipped data
  value - it would have to be injected through the pack schema or a new kind.

### (d) inventory/equipment replacement paths

- The inventory/equipment implementation is the cluster
  `0x14168a4d0..0x14168e520` in `src/inventory.rs` (labelled at line 726 plus a
  long tail of address-inferred functions, most with ~10 callees - the shape of
  per-field (de)serialisers and accessors).
- `sub_141684ea0` (`src/inventory.rs:1194-1223`, 4.3 KB, 9 callees) is the
  densest labelled function in that range - the load-from-progress path
  candidate.
- The state is reached through pointers (`arg1 + 0x14df5`, `arg1 + 0xb964`,
  `arg1 + 0x14df6` in this module), i.e. it lives in the Client allocation;
  no separate "replace inventory" entry point was identified beyond these
  writes. Treating the Client as the single owner is the simplest way to swap
  inventory contents at runtime.
