# Portal preview -> Hub: 2001 research status

Feature: a portal whose destination is the Hub (`{"kind":"hall"}`) should show **our**
Hub in its preview (the view through the portal surface) instead of the client's
baked Hall template.

Build: `2026122001`, `Pebble.exe` 54,460,928 bytes, image base `0x140000000`,
SHA-256 `25bc1854…1816`.

This document records what is **verified** on 2001, what is carried over from the
1602 investigations (`.opencode-findings/hub-preview-aperture.md`,
`.opencode-findings/hub-preview-gpu-trace.md`), and the exact blocker. Nothing below
changed the aperture on 2001, so no patch is shipped.

## 1. Verified 2001 addresses

Relocations are confirmed against the shared 2001 Binary Ninja database
(`rust_source_map_2001.json`, panic-`Location` labels) and, where noted, against
Ghidra 12.2 headless decompilation of the 2001 program.

| what | 1602 | 2001 |
|---|---|---|
| S=8 Hall preview world build | `0x1410D7F40` | `0x140832FF0` (`src/dims/discovered.rs:327`) |
| startup Hall world build | `0x14118BF30` | `0x140DD6900` (`src/dims.rs:1633`) |
| portal preview function | `0x140196E40..0x140199C64` | `0x1401E00E0..0x1401E1F44` (`.pdata`; the source map labels a panic site at `0x1401E10E0` as `src/multiplayer/portal_preview.rs:196`) |
| section-column accessor (`World::…`) | `0x1400F1180` | **`0x140119030`** (verified by decompilation: reads the world size at `world+0x1814` and a presence byte array at `world+0x1328` indexed `z*size + x`) |
| `src/multiplayer/realms.rs` functions | - | `0x1403A8E40` (:1021), `0x1403AD550` (:155 `quick_cross.rs`), `0x1403B0560` (:1419), `0x1407E3F90` (:682), `0x1407E6C10` (:834), `0x14178FDC0` (:53) |
| `src/multiplayer/online_portals.rs` | - | `0x140420BC0` (:436), `0x1417C40F0` (:894) |
| `src/portalgame/hall_home.rs` | - | `0x140455BE0` (:306) |

World layout: `World` grew by `0xF0`; the size field is `+0x1814` in 2001
(`+0x1724` in 1602), which the decompiled column accessor confirms.

### 1.1 Preview function internals (2001)

`FUN_1401E00E0` (`0x1401E00E0..0x1401E1F44`) calls the section-column accessor
`0x140119030` four times:

| call site | 1602 role (hook id) |
|---|---|
| `0x1401E0982` | preview budget / column count (`hub_preview.section_count`) |
| `0x1401E0D13` | column check before the drawn-block lookup (`hub_preview.section_draw`) |
| `0x1401E161D` | fog distance, near probe (`hub_preview.section_fog_near`) |
| `0x1401E16DC` | fog distance, far probe (`hub_preview.section_fog_far`) |

After the second column check (`0x1401E0D13`) the function stores the section
position and calls `0x140C460C0` and `0x140CB02B0`; after the first check
(`0x1401E0982`) it calls `0x1419739E0` with `rdx = &section_pos`. The 1602 section
record accessor (`0x1417009F0`) has no single 2001 counterpart - the 2001 preview
splits the lookup across several helpers, so the `hub_preview.section_block` hook
cannot be ported by address alone.

The five 1602 hook sites do not exist as such in 2001, which is why
`mods/hub_preview/native/manifest-2001.json` is `[]`.

### 1.2 Client message dispatch (why a "gate" byte patch was not found)

- The client message tags are one merged `.rdata` run at `0x142E56420`;
  `peek_realm` is at `0x142E56623` (run offset 515).
- The run is referenced by the message dispatcher `FUN_1419328A0`
  (`0x1419328A0..0x14193A079`, a 30 KB match over every `ClientMessage`
  variant). `peek_realm` itself is loaded at `0x14193377B`.
- `FUN_1419328A0` is a jump-table dispatcher: `index = 0xa3` for discriminants
  0..2, else `discriminant - 3`, through the table at `0x142E4C664`.
- No direct `call`/`jmp` to `0x1419328A0` exists in `.text` (the dispatch is
  indirect), so the caller chain that decides *whether* a peek is sent could not
  be followed statically. There is no small, self-contained "if kind == hall {
  skip }" block to patch that could be identified without a runtime trace.

### 1.3 Portal entity lookup (Hall branches)

Two small functions in the realms/portal area have explicit Hall branches:

- `FUN_1403A6F60` (`0x1403A6F60..0x1403A71B6`): at `0x1403A710E` it tests a realm
  kind string for length 4 and bytes `hall` (`cmp dword ptr [rax], 0x6c6c6168`),
  then reads the portal position (`0x140044D90`) and compares the player distance
  against the portal radius. This is an in-reach/entry test, not a preview gate.
- `FUN_1403A52C0` (`0x1403A52C0..0x1403A54B8`): resolves a portal entity by realm
  ref bytes or by the `@back` name; for a Hall-kind ref it takes a distinct
  zero-length-name branch.

Neither decides whether a Hall destination is peeked.

## 2. Aperture evidence (carried from 1602, still the operative conclusion)

On 1602, with the stand portal in view:

- the five preview-builder hook sites never executed, `sub_140199F30`
  (destination -> world) was never called, and no Hall-sized world was read
  through the section accessor;
- overriding the S=8 preview world (and writing 320 of its 512 section records at
  the build tail copy, **before** the world is meshed) did not change the aperture;
- a uniform-state fill of the startup Hall world changed the title screen but not
  the aperture;
- a Frida Vulkan trace found **no off-screen render target** for a portal preview,
  no image copies after startup, and every draw issuing from the main render loop
  (`src/cart_portal.rs`); descriptor-set updates were invisible to the hooks.

The S=8 world injection happening before meshing and still not changing the
aperture is the key fact: the aperture is **not** drawn from the S=8 preview
world's mesh. Candidates left are a cached/startup-baked representation (the ten
1024x1024 sampled textures created at startup are the main suspect) or a purely
shader-driven surface.

No 2001-specific evidence contradicts this; the 2001 renderer rewrite
(`tile_pages.rs`, `mist.rs`) changes block texturing and fog, not the portal
preview path, and the 2001 preview function still exists and still takes the same
world accessor shape.

## 3. Server side

`znw_pb-server` already answers a Hall peek from OUR Hub: `HandlePeekRealm` ->
`SendHubPeek` (`src/ZnwPbServer.Core/Server/GameServer.World.cs`) returns ONE
bounded page (64 cells within 32 blocks of the Hall spawn, `next:null`) so the
preview always terminates. The full Hub streams on join. The client only sends
that peek while inside the real Hall (verified 1602 behaviour: 2 Hall peeks out of
2470, both from probe accounts in `/hall` looking at the Hub portal) - from Home
or a dimension it never peeks a Hall destination.

## 4. Exact blocker

We cannot name the aperture's source on 2001, and we cannot locate the client
branch that suppresses `peek_realm` for a Hall destination, without a runtime
trace of a client that has the portal in view. The static evidence is exhausted:
the message dispatcher is indirect, the preview hooks are not on the aperture
path, and the world injection does not reach the drawn surface.

## 5. Next steps that would finish it

1. **Runtime trace on 2001** (needs the game slot): hook `FUN_1419328A0` and log
   the discriminant when `peek_realm` is serialised, with the return-address stack,
   while standing at a Home portal that leads to the Hub and again at the Hub
   portal inside `/hall`. The differing caller frames give the gate's address.
2. **Aperture source**: a real GPU capture (RenderDoc) with the aperture in view -
   pixel history -> sampled texture -> the pass that rendered it. 1602 could not
   install RenderDoc (no winget, ~1.1 GB free on C:). Alternatively hook
   `vkUpdateDescriptorSets` at the wgpu level rather than the loader.
3. **If the gate is found**: relax it client-side (per-build patch) so a Hall
   destination peeks like Home/dimension does; the server reply already carries
   OUR Hub cells, and `SendHubPeek` paging can be widened (bounded) so the preview
   has enough cells around the arrival point.
