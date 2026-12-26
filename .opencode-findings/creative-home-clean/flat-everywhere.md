# Creative Home flat EVERYWHERE (build 2301) - why it is flat only in a patch, and the minimal change plan

Static research only (no game launched). Target client: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`
(SHA-256 `ec7ed143...a119d9`), all addresses are image-base VAs (`0x140...`), read through Binary Ninja at
`127.0.0.1:8097` + `_re.xrefs_rip` + small pefile/capstone scans. Server: znw main checkout
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server` (HEAD 78d6213).

## Executive summary

1. **Both server routes leave the world beyond a finite flat patch to the client's normal noise generator.**
   The client has no flat terrain generator reachable from a realm record (documented in
   `docs/builds/2301/terrain-generator.md:30-31`); the only flat builder is the client's own `flat_world`
   (`0x1407fbeb0`) used by the private Test world and previews, and it is **finite** (a World of `size` chunks
   per side, `size` = 12 in the chunk-result wrapper `0x1417aa3a0`, or record-computed in the dims preview
   builder `0x1417be8c0`). Everywhere else the client streams chunks through the **normal generator**
   (`0x141203d10` dims generator for a dimension/Dim record; `0x1412258c0` legacy generator for a legacy seed
   world) and writes ordinary hills/trees.
2. **Dev runs `creativeHomeSuperflat=true`** (`profiles/dev.json:111`). The `/creative` join is answered with the
   client's **private Test realm**: realm key `.creative-test:00000000000000000000003026121811`, **`seed: 0`**,
   `terrain: 8` (`GameServer.Social.cs:390-408`). `seed: 0` does **not** carry the client-flat marker
   (`0xFFFF_0000_0000_0000`), so even the existing `flat_world` mod (if loaded) would not flatten it; and the
   mod is opt-in, not default-loaded. The flat ground is the client's finite Test-realm `flat_world` world; beyond
   it the client's normal generator runs -> hills/trees.
3. **`creativeHomeFlat="client"` on the `flat-<owner>` dimension does not work either, for a second reason:**
   the client generates a dimension with the **dims generator `0x141203d10`** (-> Overworld builder `0x1417b7430`),
   and the `flat_world` mod's hooks are on the **legacy** generator (`0x1412258c0` / `0x14110c370`) which the dims
   generator never calls (xref-verified). So the marked seed is ignored: the whole dimension stays natural terrain.
4. **Minimal change (dev stays on the Test realm, client mod only + enable the mod):** add a dims-generator hook to
   `mods/flat_world/native` - entry hook at `0x141203d10` (read the Dim key at `desc+0x20`/`desc+0x28` or the seed
   at `desc+0x140`), jmp hook at `0x1412080ed` (`lea rcx,[rsi+0x1868]`, right after the generator copies its World
   to the 0x1988 result) that flattens that World with the existing `flatten_world` helper - and make the mod
   default (`"default": true` in its manifest, or `--native-mods flat_world`). The stack should be the
   `flat_world` stack (bedrock y=0, stone y=1..63, air) so the seam with the client's initial flat ground is
   invisible. No server change is required for that (the Test realm key is a compile-time client constant).
   Alternative (server-owned `flat-<owner>` dimension, grass top): `dev.json` `"creativeHomeSuperflat": false` +
   `"creativeHomeFlat": "client"` and the same dims hook keyed on the seed marker at `desc+0x140`, with the mod's
   stack changed to the server template's ground level (grass y=63).

---

## 1. Server: the two routes and what the wire carries

### 1.1 Options

`znw_pb-server/src/ZnwPbServer.Core/Config.cs:113-118`
```
// Creative Home terrain source: "stream" (default) streams the cells-file
// template as block_snapshot_cells; "client" sends no template and marks the
// joined seed (bit 63) so the clientside flat_world native mod generates the
// same flat layers locally. ...
public string CreativeHomeFlat { get; set; } = "stream";
```
`Config.cs:193-195`
```
// Route the Creative Home through the client's private Superflat realm key
// (the same world the client's /test uses) instead of the streamed 128x128 slab.
public bool CreativeHomeSuperflat { get; set; } = false;
```
`profiles/dev.json:111`
```
  "creativeHomeSuperflat": true
```
(dev.json sets no `creativeHomeFlat` -> default `"stream"`; `homeSize` is `"streamed"`, dev.json:103.)

### 1.2 `/creative` enters the dimension `flat-<id>`

`znw_pb-server/src/ZnwPbServer.Core/Server/GameServer.Creative.cs:25-26`
```
var creativeHome = RealmRef.Dimension(CreativeHomeKey(state.Id));
player["last_realm"] = creativeHome.RealmKey();
```
`GameServer.World.cs:59-69`
```
public const string CreativeHomePrefix = "flat-";
...
public static string CreativeHomeKey(string ident) => CreativeHomePrefix + ident;
```
`GameServer.World.cs:137-142` (the directory/record entry)
```
public JsonObject CreativeHomeInfo(string owner, ClientSession? viewer = null) => Json.Obj(
    ("key", CreativeHomeKey(owner)),
    ("title", CreativeHomeTitle(owner, viewer)),
    ("seed", JsonValue.Create(CreativeHomeWireSeed(owner, _profile.CreativeHomeFlat))),
    ("terrain", LegacyTerrain),
    ("custom", CreativeHomeCustom(_profile.CreativeHomeFlat)));
```
`GameServer.World.cs:118-128` (custom kind is ALWAYS `overworld` now, both modes)
```
public static JsonObject CreativeHomeCustom(string? flat = "stream") => new()
{
    // Always the default Overworld dimension kind: normal grass colour/sky;
    // "client" flat needs its terrain generator to run (then flattened by the
    // mod), "stream" overlays the 128x128 template on it.
    ["kind"] = "overworld",
```

### 1.3 The marker and the wire seed

`GameServer.World.cs:80-95`
```
// Marker bit for the clientside flat generator (native mod `flat_world`):
// the high bit of the joined seed. The client's terrain RNG masks the seed
// to 48 bits (seed & 0xffffffffffff), so an unmodded client generates the
// same base terrain with or without the bit.
public const ulong CreativeHomeFlatSeedBit = 1UL << 63;
...
public const ulong CreativeHomeFlatSeedMarker = 0xFFFF_0000_0000_0000UL;
```
`GameServer.World.cs:107-113`
```
public static ulong CreativeHomeWireSeed(string ident, string? flat)
{
    var plain = CreativeHomeSeed(ident) & ~CreativeHomeFlatSeedMarker;
    return string.Equals(flat, "client", StringComparison.OrdinalIgnoreCase)
        ? plain | CreativeHomeFlatSeedMarker
        : plain;
}
```
`GameServer.World.cs:44`: `public const int LegacyTerrain = 8;`

### 1.4 The join frame (non-superflat) and the superflat override

`GameServer.Social.cs:380-389`
```
else
{
    joined = Json.Obj(
        ("type", "joined"), ("realm", realm.ToJson()),
        ("seed", world.Seed.HasValue ? JsonValue.Create(world.Seed.Value) : null),
        ("terrain", WireTerrain(world.Terrain ?? ConfiguredTerrain, state)),
        ("revision", world.Revision),
        ("editable", !realm.IsHubDimension));
}
if (_profile.HomeSize.Length > 0) joined["home_size"] = _profile.HomeSize;
```
`GameServer.Social.cs:390-408` (superflat: the realm key is replaced, the seed is forced to 0, the marker is lost)
```
var superflatHome = nowCreative && _profile.CreativeHomeSuperflat;
if (superflatHome)
{
    ...
    state.InTestRealm = true;
    var testWorld = GetOrCreateWorld(RealmRef.Dimension(TestRealmPlayerKey(state.Id!)));
    joined["realm"] = Json.Obj(("kind", "dimension"), ("key", TestRealmClientKey));
    joined["seed"] = 0;
    joined["terrain"] = LegacyTerrain;
    joined["revision"] = testWorld.Revision;
    joined["editable"] = true;
}
```
`GameServer.Features.cs:1435-1440`
```
public const string TestRealmClientKey = ".creative-test:00000000000000000000003026121811";

public static string TestRealmPlayerKey(string id) => ".creative-test:" + id;

public static bool IsTestRealmKey(string? key) =>
    key is not null && key.StartsWith(".creative-test:", StringComparison.Ordinal);
```
Notes:
- The superflat branch runs for **any** Creative Home join while the option is on, independent of `creativeHomeFlat`;
  it overwrites `realm` and `seed` (`joined["seed"] = 0`), so `creativeHomeFlat="client"` cannot combine with
  `creativeHomeSuperflat=true` on the join.
- The snapshot for the Test realm is served from `TestRealmPlayerKey(state.Id)` (`GameServer.World.cs:1016-1021`),
  whose `BaseCells` are empty -> one empty `block_snapshot_cells` chunk
  (`GameServer.World.cs:951-953` `if (cells.Count == 0) return new List<byte[]> { Array.Empty<byte>() };`).
- In `"client"` mode the Creative Home base cells are empty and the cells file is not loaded:
  `GameServer.World.cs:983-984` `if (realm.Kind == "dimension" && IsCreativeHomeKey(realm.Key)) return CreativeHomeFlatClient ? Array.Empty<BlockCell>() : _creativeHome.Cells;`
  and `GameServer.cs:455-458` `_creativeHome = !string.Equals(profile.CreativeHomeFlat, "client", ...) && ... ? HubMap.Load(...) : HubMap.Empty;`

---

## 2. Client (2301): generator dispatch, the flat builder, and the mod's hooks

### 2.1 Two generators, chosen by the world-source descriptor tag

`docs/builds/2301/terrain-generator.md:49-52`
```
if (tag == -1) generate_chunk_legacy(&result, seed, terrain, cx, cz, flag, 0);   // 0x1412258c0
else            generate_chunk_dims(&result, &desc, cx, cz, ...);               // 0x141203d10
```
Disassembly of the chunk-probe wrapper `0x141731030` (2301):
```
0x141731071  cmp     qword [r14], 0xffffffffffffffff
0x141731075  je      0x14173109a
0x141731085  call    0x141203d10          ; dims generator (tag != -1)
...
0x14173109a  mov     rdx, qword [r14+0x8]   ; legacy: seed
0x14173109e  mov     r8d, dword [r14+0x10]  ; legacy: terrain
0x1417310a2  movzx   ecx, byte [r14+0x14]   ; legacy: flag
0x1417310bf  call    0x1412258c0          ; legacy generator (tag == -1)
```
and `0x1417310f9..0x14173110c` copies `0x1988` bytes of result. The big wrapper `0x14179bb00` has the same
dispatch (calls `0x141203d10` at `0x14179c6e0`, `0x1412258c0` at `0x14179c721`).
`_re.xrefs_rip` on the 2301 exe (call/jmp sites with their `.pdata` function):

| callee | call sites (2301) |
|---|---|
| `0x141203d10` (dims generator) | `0x141206898` (recursive), `0x141731085` (0x141731030), `0x14179c6e0` (0x14179bb00) |
| `0x1412258c0` (legacy streaming generator) | `0x14121d472` (0x14121d440), `0x14121dd5a` + `0x14121df76` (0x14121d4c0 worker), `0x141227b81` (recursive), `0x1417310bf` (0x141731030), `0x14179c721` (0x14179bb00) |
| `0x14110c370` (legacy whole-world generator) | `0x1410f882a`, `0x14110546f`, `0x14110b9c1`, `0x14110bae9`, `0x14110c2b9`, `0x1411c96e0`, `0x141935f06`, `0x1419361d2`, `0x141936758` |
| `0x141091360` (legacy terrain fill) | **only** `0x14110dde6` (inside `0x14110c370`) and `0x141225db5` (inside `0x1412258c0`) |
| `0x1417fbeb0` (flat_world) | `0x1407fd6ea` (inside `0x1407fd660`), `0x1417aa3bf` (inside `0x1417aa3a0`) |
| `0x1407fd660` (flat_world_with_features) | `0x1417be97e` (inside `0x1417be8c0`), `0x141936148` (inside `0x141935e80`) |

**`0x141203d10` never calls `0x1412258c0`, `0x14110c370` or `0x141091360`** (callee-set intersection = empty),
and neither does the Overworld dims builder `0x1417b7430` (63 callees, no hit).
At entry the dims generator reads the Dim record's seed and kind:
```
0x141203d4a  mov     rax, qword ptr [rdx + 0x140]   ; Dim.seed
0x141203d56  mov     qword ptr [rsp + 0x40], rdx     ; descriptor kept
0x141203f14  movzx   ecx, byte ptr [r14 + 0x175]     ; Dim.kind
```
It builds its own World with `0x14191cb00(out, (world_bytes+15)>>4 chunks)` at `0x141204290` and copies it into
the 0x1988 result at the end:
```
0x1412080cf  lea     rdx, [rsp+0x2a0]        ; the generator's World
0x1412080d7  mov     r8d, 0x1868
0x1412080dd  mov     rsi, qword [rsp+0x240]  ; out (0x1988 result)
0x1412080e8  call    0x1426253a0             ; memcpy(out, world, 0x1868)
0x1412080ed  lea     rcx, [rsi+0x1868]       ; (7 bytes: 48 8d 8e 68 18 00 00)
```
The Dim struct layout (`client+0x29e0`, from `0x140ceecd0`; `.opencode-findings/quiet-test-realm/client-clock-weather-mobs-2301.md:28-54`):
`+0x00` tag (`-1` = legacy seed world), `+0x18` key String (ptr `+0x20`, len `+0x28`), `+0x140` seed,
`+0x16c` terrain_version, `+0x175` kind.

### 2.2 The client's flat builder and the finite flat ground

`0x1407fbeb0` (`flat_world(out, size)`, `src/worldgen.rs:47`), HLIL of the 2301 function:
```
sub_14191cb00(&var_18c0, arg2)     ; World::new(out, size chunks)
...
if (arg2 s> 0)
  while (true) ... every (x,z) chunk column:
    *rbp_1 = 1 ... (slot 0: kind=1, blocks = template: y0 = 0x0240 bedrock, rest 0x0040 stone)
    *rbp_2 = 0x400000 ... (slot 1: uniform state 0x40 stone)
    ...
    *rdi_7 = 0 ... (slots 4..7: uniform air)
```
=> a World of `size x size` chunks, 128 blocks tall, bedrock y=0, stone y=1..63, air y=64..127 (same summary in
`docs/builds/2301/terrain-generator.md:243`: "bedrock y=0, stone y=1..63, air y=64..127").
`docs/builds/2301/terrain-generator-pipeline.md:500-510` gives the World layout: `size` @`+0x1844`,
sections ptr @`+0xac8`, len @`+0xad0`, slot `(z*size+x)*8+y` x 32 bytes; wrap @`+0x1860`.

Two callers of `flat_world`:
- `0x1417aa3a0` (302 B): HLIL `sub_1407fbeb0(&var_1878, 0xc)` -> a **12-chunk** World wrapped in the 0x1988
  chunk-result layout (`docs/builds/2301/terrain-generator.md:245`). Called from exactly one site:
  `0x141509f60` at `0x141509f81`, and only when `byte [rcx+0x1c] != 0`:
  ```
  0x141509f72  cmp     byte ptr [rcx+0x1c], 0
  0x141509f76  je      0x141509fe1        ; flag 0 -> full preview generator 0x141935e80
  0x141509f81  call    0x1417aa3a0
  ```
  (in the 0x1e8-state preview future `0x14160e6e0` the flag byte is the high byte of a String length, so this
  branch is effectively dormant for the normal path - `.opencode-findings/2301/terrain-generator-pipeline.md:694-698`.)
- `0x1407fd660` (`flat_world_with_features`, calls `0x1407fbeb0` at `0x1407fd6ea`), called from `0x1417be8c0` at
  `0x1417be97e` (the dims preview builder, `0x140d79ea0` `src/dims.rs:2771` -> `0x1417be8c0`) and from
  `0x141935e80`. `0x1417be8c0` computes the size from the record:
  ```
  0x1417be945  mov     eax, dword ptr [rsp + 0x98]
  0x1417be94c  mov     ecx, dword ptr [rsp + 0x9c]
  0x1417be953  mov     edx, eax
  0x1417be955  shl     edx, 0x4
  0x1417be958  add     edx, eax            ; 17*a
  0x1417be95a  lea     eax, [rcx+rcx*2]
  0x1417be95d  lea     eax, [rcx+rax*4]    ; 13*... (45*b)
  0x1417be960  cmp     edx, eax
  0x1417be962  cmovle  edx, eax
  0x1417be965  lea     eax, [rdx+0x2f]
  0x1417be968  add     edx, 0x3e
  0x1417be96d  cmovns  edx, eax
  0x1417be970  sar     edx, 0x4            ; size_chunks = (max(17a,45b)+0x2f)>>4
  0x1417be97e  call    0x1407fd660
  ```
  i.e. **finite, size derived from the record** (not hard-coded 12). The superflat_plain mod states the Test
  realm's flat ground is the 12-chunk `0x1417aa3a0` result (`mods/superflat_plain/README.md:13-14`), and that the
  dims preview builder `0x1417be8c0` produces the same flat world for previews (`README.md:27-32`). Whichever
  builder the live Test realm uses, the flat ground is a **finite World of `size` chunks per side** and the
  World is not wrapped (`flat_world` / `World::new` leave `+0x1860` at 0).

### 2.3 The `flat_world` native mod (znw `mods/flat_world/native`) - what it actually hooks

`mods/flat_world/native/manifest-2301.json` (three hooks):
| id | VA | where |
|---|---|---|
| `flat_world.seed_stream` | `0x1412258C0` | entry of the **legacy** per-chunk streaming generator (records `rdx` seed) |
| `flat_world.flatten_full` | `0x14110DDEB` | after the `0x141091360` call in the **legacy** whole-world generator `0x14110c370` |
| `flat_world.flatten_stream` | `0x1412289BC` | before the result copy in the **legacy** streaming generator `0x1412258c0` |

`mods/flat_world/native/mod.rs:162-164`
```
pub fn seed_is_flat(seed: u64) -> bool {
    (seed & FLAT_SEED_MARKER) == FLAT_SEED_MARKER
}
```
(`FLAT_SEED_MARKER = 0xFFFF_0000_0000_0000`, mod.rs:118.) Handlers: `0x1412258c0` entry stores the seed
(mod.rs:544-559), `0x14110ddeb` reads the seed at `rsp+0x210` (mod.rs:571) and flattens the World at `rsp+0x3e8`
(mod.rs:575-581), `0x1412289bc` flattens the temp World at `rsp+0x2208` if the thread-local seed is flat
(mod.rs:596-608). `flatten_world` (mod.rs:272-298) works on any 2301 World (reads size at `+0x1844`, sections at
`+0xac8`/`+0xad0`, loops `size*size*8` slots) and writes the mod's stack:
`mods/flat_world/native/mod.rs:138-146`
```
pub const LAYERS: &[(i32, u16)] = &[
    (58, 9), // bedrock
    (59, 1), // stone
    (60, 1),
    (61, 1),
    (62, 3), // dirt
    (63, 3),
    (64, 4), // grass
];
```
The hooks are **opt-in**: `mods/flat_world/native/mod.rs:56-57` "All three hooks are opt-in (no `"default": true`):
enable them with `--native-mods flat_world` (the manifest `group`) until the live proof." (superflat_plain's
manifest.json, by contrast, has `"default": true` on all four hooks.)
Note the ground level mismatch: the current server template is `CreativeHomeLayers = { (57,1),(58,1),(59,1),
(60,1),(61,3),(62,3),(63,4) }` (`GameServer.World.cs:66-67`, grass y=63), while the mod's LAYERS put grass at y=64
(and a bedrock layer the server template no longer has); the mod README still says "identical to the streamed
template" (`mods/flat_world/README.md:21`).
Also, `flatten_full` sits right after the fill and **before** the whole-world feature passes
(`.opencode-findings/2301/flat-world-strategy.md:423-426`), so it is not a complete flatten even on the legacy path.

---

## 3. Q1 - `creativeHomeSuperflat=true` (what dev runs)

### 3.1 What the server sends for `/creative` (2301)

`GameServer.Social.cs:401-407` (quoted above): realm `{"kind":"dimension","key":".creative-test:00000000000000000000003026121811"}`,
`seed: 0`, `terrain: 8`, `revision: testWorld.Revision`, `editable: true`, plus `home_size: "streamed"` (dev.json:103).
Live dev proof (`test-realm/making-test-work.md:60-64`):
```
S>C 152: {"type":"joined","realm":{"kind":"dimension","key":".creative-test:00000000000000000000003026121811"},"seed":0,"terrain":8,"revision":0,"editable":true}
client `get_block_snapshot` for `.creative-test:...` -> empty `block_snapshot_cells` `complete:true`
```
**Does that joined seed carry the client-flat marker? No.** `seed` is literally `0`, and
`seed_is_flat(0)` is `(0 & 0xFFFF_0000_0000_0000) == 0xFFFF_0000_0000_0000` -> false. Even with
`creativeHomeFlat="client"` set, the superflat branch overwrites `joined["seed"] = 0` (Social.cs:404).

### 3.2 Which client code path builds that world

- The realm key is the client's compile-time private Test-world key: 47-char constant
  `.creative-test:00000000000000000000003026121811` at `0x142e5ed40`
  (`docs/builds/2301/terrain-generator.md:261-264`; `.opencode-findings/2301/terrain-generator-pipeline.md:709-771`).
  The debug overlay `0x140047400` prints `Biome: Superflat` iff
  `(client+0xaf44 == 1 && client+0xaf38 != 0)` or `(client+0xaf40 == 1 && realm id == the constant)`
  (pipeline.md:711-735).
- On a server `joined` whose realm is a dimension with key prefix `.creative-test:`, the tick `0x1403b6630`
  calls the realm load `0x1403bb850` (`test-realm/making-test-work.md:51-53`; call scan of `0x1403b6630`
  -> `0x1403bb850` at 1 site, `0x14173d420` at 1 site).
- `0x1403bb850` calls the automation-park setup `0x1401d3b50` at `0x1403bda61`
  (`mods/superflat_plain/native/mod.rs:5-14`), which `superflat_plain.park_setup_creative` replaces with
  `0x14038de80(client,1,0)` (creative/flying + camera) and an early return - no camp/rails/signs.
- The flat ground itself is the client's own `flat_world` output (2.2): either the dims preview builder
  `0x140d79ea0` -> `0x1417be8c0` -> `0x1407fd660` (which superflat_plain patches to `jmp 0x1407fbeb0` =
  plain `flat_world`, and whose Beginner-camp land it wipes at `0x1417bed3a`, `mods/superflat_plain/README.md:27-41`)
  or the 12-chunk wrapper `0x1417aa3a0`. In both cases the world is a finite World of `size` chunks per side,
  bedrock y=0, stone y=1..63, air y=64..127, not wrapped.
- Live evidence: 12-24 23:30 dev, the Test realm loaded, `Biome: Superflat`, flat ground, empty snapshot
  (`making-test-work.md:60-70`). (The "green flat grass" in that screenshot predates the superflat_plain
  plain-flat patch; after the patch the ground is `flat_world`'s stone top at y=63. `unverified:` whether the
  live ground is stone or grass after superflat_plain - not re-observed here.)

### 3.3 Is the world finite, and what is beyond it?

**Finite flat patch, normal terrain beyond.** The flat ground is one `flat_world` World of `size` chunks per side
(12 chunks = 192x192 blocks for `0x1417aa3a0`; the dims builder's size is record-computed, formula above).
The World has no wrap (`+0x1860` not set by `flat_world`). As the player moves past that footprint the client
streams chunks around the player through the normal dispatch (`0x141731030` / `0x14179bb00`, section 2.1):

- For a dimension/Dim-record world (the Test realm is the client's built-in "Automation Park"/Mechanical Fair
  record - the park setup `0x1401d3b50` is the automation park, called from the Test-realm load and from the
  dims loader for that record, `mods/superflat_plain/native/mod.rs:8-10`), the descriptor tag is not `-1` ->
  **dims generator `0x141203d10`** runs for every streamed chunk, using the Dim seed at `desc+0x140` and kind
  at `desc+0x175`. That generator is pure noise (`docs/builds/2301/terrain-generator.md:30-31`: "No record and
  no terrain number makes flat terrain - both generators are noise-driven"), so the streamed chunks are ordinary
  hills/trees/features.
- `unverified:` the live Test realm descriptor's tag/seed were not read from a running client; if the client
  built the Test realm as a legacy seed world (tag `-1`) instead, `0x1412258c0` would run with the joined
  `seed: 0`, `terrain: 8` - also ordinary hills/trees. Either way the generator is not flat and not the marker.
- The `flat_world` mod does not help here: (a) its hooks are opt-in, not loaded by default; (b) even if loaded,
  the Test realm seed (`0`, or the record's own seed) does not carry `0xFFFF_0000_0000_0000`; (c) its hooks
  only cover the legacy generator, not `0x141203d10`.

**Why the player sees hills/trees beyond the patch:** the streamed chunks beyond the finite flat World come from
the client's normal dims (or legacy) generator, which is never flattened, because the realm is the Test world
whose flat builder only built the initial finite World.

---

## 4. Q2 - `creativeHomeFlat="client"` on the `flat-<owner>` dimension

### 4.1 What the mode does

- `CreativeHomeInfo` seed = `CreativeHomeWireSeed(owner, "client")` = `CreativeHomeSeed(owner) | 0xFFFF_0000_0000_0000`
  (World.cs:107-113, 137-142); the world row is created with that same seed and `LegacyTerrain` 8
  (`GameServer.World.cs:292-295`: `if (IsCreativeHomeKey(dimKey)) return (CreativeHomeWireSeed(CreativeHomeOwner(dimKey)!, _profile.CreativeHomeFlat), LegacyTerrain);`).
- `custom.kind` is `"overworld"` (World.cs:118-128), so the client builds a dimension record with the Overworld
  kind and runs its dims generator.
- No template cells: `BaseCells` returns empty (World.cs:983-984), the cells file is not loaded
  (GameServer.cs:455-458), `SendSnapshot` sends one empty `block_snapshot_cells` chunk (World.cs:951-953).
  Test pin: Program.cs:5611-5615 "flat: client mode streams an empty snapshot (no template cells)".
- `home_size`: `HomeSize` default `"streamed"` (Config.cs:120-121) is added to `joined` whenever non-empty
  (Social.cs:389); tests: Program.cs:5609-5610 "joined carries no custom (it is in the dimension directory)".
- The `.flat`/`.creative` directory entry carries the record (key, seed, terrain, custom) - Program.cs:5586-5591.

### 4.2 Does the client's normal generator run, and do the flat_world hooks flatten the whole world?

**The client's normal dims generator runs - and the flat_world hooks never fire for it.**
`flat-<owner>` is a `dimension` realm -> the client's world-source descriptor is the Dim record (tag != -1) ->
the dispatch at `0x141731030` takes the `0x141203d10` branch for every streamed chunk (2.1). `0x141203d10`'s
callees do not include `0x1412258c0` or `0x14110c370` (and the fill `0x141091360` is called only from those two
functions - xref table in 2.1), so the mod's three hooks (`0x1412258c0` entry, `0x14110ddeb` in `0x14110c370`,
`0x1412289bc` in `0x1412258c0`) are never executed for a dimension realm. The marked seed rides on the record
and the joined seed (`desc+0x140`) but no hook reads it.
Live corroboration (2026-12-24 11:31, `creativeHomeFlat=client`): the launcher injected all three hooks, the
joined frame was `{"realm":{"kind":"dimension","key":"flat-4ea0..."},"seed":12441162122536432710,"terrain":8,...}`
(bit 63 set), empty snapshot, and the screenshots showed "rolling dark hills, grey branching trees, flowers and
stone ruins/arches" - ordinary dims terrain (`.opencode-findings/2301/flat-world-strategy.md:527-536`), with no
flatten (the debug log was not enabled then; the run is H1 in that report, `flat-world-strategy.md:545-563`).
So today `creativeHomeFlat="client"` flattens **nothing** in the `flat-<owner>` dimension: neither the full
generation nor the streamed path is covered for a dimension realm. The mod's hooks only cover the **legacy**
generator (realm kind `home` / legacy seed worlds): `flatten_stream` after all feature passes (complete for
that path) and `flatten_full` right after the fill (before the whole-world features - a hole, see 2.3).

### 4.3 What the mode still needs, and compatibility with superflat

- Needs: the `flat_world` hooks enabled (they are opt-in, no `"default": true`), and - new - a dims-generator
  hook (the marked seed is already on the wire: `desc+0x140` = `CreativeHomeWireSeed` in the record, and the
  joined seed; entry `0x141203d10` reads `[rdx+0x140]`). Ground stack must be aligned: the mod's LAYERS
  (58..64 grass at 64) vs the server template (57..63 grass at 63, World.cs:66-67).
- Compatibility with `creativeHomeSuperflat=true`: **not combined** - superflat replaces the join with the Test
  realm key and forces `seed: 0` (Social.cs:390-408), so `creativeHomeFlat` only affects the directory/record
  and the world row; the join never reaches `flat-<owner>`. Use one or the other.

### 4.4 The third mode (`creativeHomeFlat="stream"`, the default) - also a finite patch

The server streams the 128x128 cells template (`CreativeHomeLayers`, World.cs:66-67) through
`block_snapshot_cells`; the client's base terrain is still the dims generator (custom.kind overworld, seed
without the marker, World.cs:118-128 and 107-113), so beyond 128x128 the same hills/trees appear
(`docs/server/CREATIVE_HOME.md` + `.opencode-findings/2301/flat-world-strategy.md:598-613`).

---

## 5. Q3 - minimal change plan so the WHOLE Creative Home is flat on dev (2301)

Root gap in one line: **the Creative Home is a dimension (dims generator `0x141203d10`) in every mode, and no
mod flattens the dims generator.** Fix that once, then pick the server route.

### Plan A (recommended for dev as it runs today: keep `creativeHomeSuperflat=true`) - client mod only

1. `znw_pb-server/mods/flat_world/native/mod.rs` + `manifest-2301.json`: add a dims-generator flatten:
   - **entry hook** `flat_world.dims_seed` at `0x141203D10` (original `41 57 41 56 41 55`, resume
     `0x141203D16`; `Entry::Function`): read `rdx` = descriptor, test either
     (a) the Test realm key: `ptr = [rdx+0x20]`, `len = [rdx+0x28]`, `len == 0x2f` and the 15 bytes at `ptr`
     equal `.creative-test:` (the constant at `0x142e5ed40`); or
     (b) the marker: `seed = [rdx+0x140]` with `seed_is_flat(seed)` (covers Plan B too).
     Store the flag in a thread-local (same pattern as `STREAM_SEED`, mod.rs:175-179).
   - **jmp hook** `flat_world.dims_flatten` at `0x1412080ED` (original `48 8d 8e 68 18 00 00`
     `lea rcx,[rsi+0x1868]`, resume `0x1412080F4`; rsp/rsi-relative, replayable through the continuation sled):
     right after `memcpy(out, world, 0x1868)` at `0x1412080e8`, `rsi` is the out 0x1988 result whose World
     starts at offset 0. When the thread-local flag is set, call the existing
     `flatten_world(rsi, game_alloc())` (mod.rs:272-298; it reads the World's own size at `+0x1844`, so it works
     for the dims generator's record-sized World). Then replay the displaced instruction.
     (Alternative site: `0x1412080CF` `lea rdx,[rsp+0x2a0]` = 48 8d 94 24 a0 02 00 00, flatten `rsp+0x2a0`
     before the copy. Same result.)
   - stack for Plan A: use the `flat_world` stack (bedrock y=0, stone y=1..63, air) so the flattened streamed
     chunks match the client's initial flat ground (0x1407fbeb0 / superflat_plain's plain builder) exactly - no
     step at the seam. (If grass is wanted, use Plan B, where the mod owns the whole stack.)
   - `flatten_world` currently writes the 58..64 stack via `flat_state_at` (mod.rs:138-158); parameterise it or
     add a second `flat_state_at_world(y)` for the flat_world stack.
2. Make the hooks load: add `"default": true` to the three existing hooks and the two new ones in
   `mods/flat_world/native/manifest.json` and `manifest-2301.json` (like superflat_plain's manifest), or start the
   dev client with `--native-mods flat_world` / `PEBBLE_NATIVE_MODS=flat_world`. Bump pebble-re's `mods/znw`
   gitlink (pebble-re `AGENTS.md`: the pin is still `bd0b8ce`, older than znw main 78d6213).
3. Server: **no change needed** for Plan A. The Test realm key is the compile-time constant
   `.creative-test:00000000000000000000003026121811` (Features.cs:1435) and the join already carries it
   (Social.cs:403). (Optional: also send the marker in the superflat join, `joined["seed"] =
   CreativeHomeWireSeed(state.Id!, "client")` instead of `0` at Social.cs:404, if the mod should use the marker
   instead of the key; `unverified:` whether the client's Test-realm descriptor seed at `desc+0x140` comes from
   the joined seed or from the client's built-in record, so the key match is the reliable trigger.)
4. Verify: `cargo test` in `mods/native/pebble_native` with `PEBBLE_EXTRA_MODS=<znw>/mods`; `python -m _re.native_check`
   for the new hook sites; `python -m mods.clientside.src.launcher --dry-run --build 2301 --native-mods flat_world`;
   one lab run with `PEBBLE_FLAT_WORLD_DEBUG` (expect the new dims hooks to fire for the Test realm with the
   flag set, and the chunks beyond the 12-chunk patch to be flat).

### Plan B (server-owned `flat-<owner>` dimension, grass top) - config + the same mod hook

1. `znw_pb-server/profiles/dev.json`: add `"creativeHomeFlat": "client"` and set `"creativeHomeSuperflat": false`.
   Then the join is `realm {"kind":"dimension","key":"flat-<id>"}`, `seed = CreativeHomeSeed(id) | 0xFFFF_0000_0000_0000`,
   `terrain 8`, empty snapshot, `home_size "streamed"`, `custom.kind "overworld"` (record).
2. Same dims hooks as Plan A, triggered by `seed_is_flat([rdx+0x140])` (the Dim record seed is the marked seed:
   World.cs:140, 294-295). Set the mod's LAYERS to the server template stack:
   `(57,1),(58,1),(59,1),(60,1),(61,3),(62,3),(63,4)` (grass y=63, feet y=64) - the current LAYERS (58..64) is one
   block higher and has a bedrock layer the template no longer has.
3. Enable the mod by default as in Plan A. Optionally change the `CreativeHomeFlat` default from `"stream"` to
   `"client"` in Config.cs:118 (updates the tests listed below).

Either plan makes the whole world flat: every streamed chunk of the Creative Home goes through the flattening
hook, and the initial flat ground is already flat.

---

## 6. Server tests in `tests/ZnwPbServer.Tests/Program.cs` that pin the current behaviour

Search hits for `CreativeHomeSuperflat`, `creativeHomeSuperflat`, `CreativeHomeFlat`, `.creative-test:`:

| line | what it pins | affected by |
|---|---|---|
| `1651` `profile.CreativeHomeSuperflat = false; // tests keep the streamed-slab Creative Home path` | the suite runs with superflat OFF | Plan B (already false); Plan A no change |
| `3253` `RunGroup("RunCreativeHomeFlatChecks", ...)` / `3254` `RunGroup("RunCreativeHomeSuperflatChecks", ...)` | both groups run | no change |
| `5515-5623` `RunCreativeHomeFlatChecks` | `5519` default is `"stream"`; `5520-5522` stream seed has bit 63 clear; `5523-5534` client seed carries the whole marker and differs only in the marker; `5530` new Home seeds never carry the marker; `5535-5538` custom kind `overworld` for both modes; `5539-5540` template stack `(57,1)..(63,4)`; `5541-5549` template avoids block id 9 / >= 304; `5588-5591` `.flat` announces the dimension with `custom.kind == overworld`; `5602-5610` joined key == flat-<id>, seed carries the whole marker, no `custom` on joined; `5611-5615` client mode streams an empty snapshot | changing the default (Config.cs:118) -> `5519`, `5520-5522`; changing the template stack -> `5539-5540`; Plan B keeps these valid |
| `5625-5783` `RunCreativeHomeSuperflatChecks` | `5641` sets superflat true; `5687-5688` joined realm key starts `.creative-test:`; `5689-5690` joined carries `home_size`; `5691-5692` editable; `5694-5699` snapshot revision == joined revision; `5712-5716` cold sign-in lands Hall; `5718-5724` notice contains "flat Creative Home"; `5750-5755` resumed session redirected into `.creative-test:`; `5756-5764` `.leave-creative` answers with the survival Home on the same connection + mode restored; `5767-5774` `.creative` again enters the Superflat realm + creative mode | Plan A/B keep it valid; if the superflat join's `seed` changes (Social.cs:404), add a check here (none pins `joined.seed` today); if the realm key changes (not proposed) -> `5687`, `5754`, `5770` |
| `6029-6034` | a foreign `.creative-test:` key is refused for edits | test-realm tests; unchanged |
| `6135` `profile2.CreativeHomeSuperflat = false;` | restart test runs with superflat off | unchanged |
| `3520-3521`, `3830`, `3927`, `4938`, `5431`, `5791` | `GameServer.CreativeHomeKey(id)` (`flat-<id>`) realm references in other creative/rejoin tests | unchanged |

Also update the stale comments/READMEs if the plan is taken:
- `Config.cs:113-117` comment still says "bit 63" (the marker is now the top 16 bits, `CreativeHomeFlatSeedMarker`);
- `mods/flat_world/README.md:21` "Flat stack (identical to the streamed template `CreativeHomeLayers`)" is not
  identical (template is grass y=63, mod LAYERS grass y=64);
- `GameServer.World.cs:120-122` comment "client flat needs its terrain generator to run (then flattened by the
  mod)" assumes a flatten that does not exist for the dims generator.

---

## 7. Unverified / open

- `unverified:` the live Test realm's world-source descriptor tag (`-1` legacy vs Dim record) and the seed at
  `desc+0x140` - not read from a running client; the flat ground coming from `flat_world` implies the Dim-record
  (dims) path, and the key constant at `0x142e5ed40` is a dimension key.
- `unverified:` the exact `size` (chunks) of the live Test realm flat World: 12 per `0x1417aa3a0`
  (`mods/superflat_plain/README.md:13-14`), record-computed in `0x1417be8c0` (`(max(17a,45b)+0x2f)>>4`); the
  record's `a`,`b` were not read.
- `unverified:` whether the Test realm's streamed chunks are flattened today by anything (the 12-24 screenshot
  is before superflat_plain; no debug log was captured); the code says no hook covers `0x141203d10`.
- `unverified:` whether changing the superflat join's `joined["seed"]` reaches `desc+0x140` (Plan A avoids this by
  matching the Test realm key).
- `unverified:` the exact byte at `desc+0x20`/`+0x28` for the Test realm key (offsets from the Dim serializer
  `0x140ceecd0` table in `client-clock-weather-mobs-2301.md:28-54`); the hook should sanity-check `len == 0x2f`.
- `unverified:` whether the dims generator's result World is always at offset 0 of the 0x1988 result in the
  caller's expectations (the copy at `0x1412080e8` writes it to `rsi = [rsp+0x240]`, the caller's out pointer;
  `0x1417310f9` then copies 0x1988 bytes - same layout as the legacy result).
