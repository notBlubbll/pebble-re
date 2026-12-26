# Creative Home: who spawns creatures, and the smallest "no creatures" change (2301)

Target exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`
(SHA-256 `ec7ed143…a119d9`, image base `0x140000000`), read via the warm Binary Ninja server
`127.0.0.1:8097`, `.pdata` function bounds, and capstone (detail=False) scans of the same exe.
Server: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server` (read only).
Prior pass: `.opencode-findings/quiet-test-realm/client-clock-weather-mobs-2301.md` (read first;
its "mob spawn predicate not determined" gap is closed below).

Tags: **OBSERVED** = bytes/disasm/decompile in the 2301 exe or a cited source line;
**INFERRED** = deduced; **unverified:** = named gap.

---

## 0. Summary

1. **Both sides spawn creatures.**
   - **Client (natural):** the 60 Hz simulation tick `0x14032fcf0` calls the critter
     update/spawn function `0x1403001c0` once per tick at `0x14035cd52`. That function is the
     **only reader of `Dim.mobs` (`client+0x2b59`) in the whole exe** (`0x14030060e`), turns
     it into a crowd multiplier, and spawns critters (pigs/skeletons/goblins/goblin_mages/
     horses/deer, kinds 3..8) through the critter spawner `0x140ab6bc0`. It runs in the
     Creative Home (Test realm) too: nothing in its spawn paths requires a recipe or the
     server's authority.
   - **Server (markers):** Hub potling cycle `0x01 0x11`, kill `0x01 0x12` and **spawn one
     potling `0x01 0x16 S<id><x><y><z>`**. On a Hub -> Home/dimension join the server carries
     one Hub potling into the destination realm (`DeliverPotling`, `GameServer.Potlings.cs`),
     and the Creative Home is a `dimension` realm (`flat-<id>`), so the 0x16 marker is
     broadcast there and the 2301 `hub_potlings` mod spawns a kind-15 potling through the mob
     spawner `0x140aeb110`. That is the "A Potling hopped through your Portal!" case.
2. **The client's built-in Superflat/Test realm spawns creatures by itself.** The Test-realm
   load `0x1403bb850` clears the critter collection (three calls to `0x14001d4c0` at
   `0x1403c16c3`, `0x1403c8c23`, `0x1403c95b8`) and applies the 12-chunk flat world
   `0x1417aa3a0` (whose critter/spawn vectors are zeroed); it does not add any critters
   itself, so everything that appears afterwards comes from the per-tick critter spawner
   `0x1403001c0` (and any server 0x16 marker). **Hub potlings can follow a player into the
   Creative Home** (server carry; destination `flat-<id>` is `Kind == "dimension"`).
3. **Smallest change:** a 5-byte `Entry::Call` hook at `0x14035CD52` (the tick's call to
   `0x1403001c0`, original bytes `e8 69 34 fa ff`) in the existing `superflat_plain` native
   mod: call `0x1403001c0(client)` and then zero the critter Vec length
   (`u64 [client+0x18938]`) and the mob Vec length (`u64 [client+0x4e0]`), only while the
   existing quiet Test-realm signature holds (`Dim.day == 0 && Dim.hour == 1000`). Plus a
   one-line server rule to stop carrying a Hub potling into the Creative Home.

---

## 1. Client: the natural spawn logic

### 1.1 The 60 Hz tick calls the critter function every tick

`0x14032fcf0` (`0x40838` bytes, `.pdata` `0x14032fcf0..0x140370528`) is the fixed-step
simulation tick. Its call to the critter function:

```
0x14035cd4d  mov     rcx, qword ptr [rsp + 0x48]     ; client
0x14035cd52  call    0x1403001c0                      ; critter update/spawn
0x14035cd57  mov     rcx, qword ptr [rsp + 0x48]
```

- Exact original bytes at the hook site (pefile read of 2301): **`e8 69 34 fa ff`**
  (5 bytes, `call 0x1403001c0`, rel32 = `0xfffa3469`), resume VA **`0x14035CD57`**.
  `rcx` at the site = **client**.
- Guard: the call is reached only when `byte [client+0x52dc] == 0`. The tick at
  `0x14035cd35` compares `[r9+0x52dc]` and at `0x14036fd57`..`0x14036ff00` loops back to
  `0x14035cd43`; with `0x52dc == 0` execution falls through `0x14035cd4b jne 0x14035cd57`
  into the call. (`0x52dc` is never written with a disp32 in the exe — only 8 `cmp byte
  [reg+0x52dc],0` sites — so it is set through a pointer/other field; **unverified:** its
  writer.)
- `0x1403001c0` (`0x1403001c0..0x140305fc0`, 24064 bytes, prologue
  `41 57 41 56 41 55 41 54 56 57 55 53 48 81 ec f8 …` = `push r15..rbx; sub rsp,0xbf8`)
  has exactly one caller (BN xrefs: `0x14035cd52` only, 34 duplicate hits).

### 1.2 `Dim.mobs` is read only here, and it is a crowd multiplier, not an off switch

Whole-`.text` capstone scan (9,061,952 instructions) for `0x2b59]`: **one hit**:

```
0x14030060e  movzx   eax, byte ptr [rsi + 0x2b59]      ; Dim.mobs (0..2)
0x140300615  movsd   xmm0, qword ptr [rel 0x1426d4480] ; {1.0f, 0.5f}
0x140300626  cmp     al, 0x2
0x140300628  mov     ecx, 0x2
0x14030062d  cmovb   ecx, eax
0x140300630  mov     dword [rsp+0x2c8], 0x3fc00000    ; 1.5f
0x14030063e  movss   xmm0, dword [rsp+rax*4+0x2c0]    ; table [1.0, 0.5, 1.5]
...
0x1403006cc  movss   dword ptr [rsi + 0x7b8], xmm0     ; crowd multiplier stored
```

The table at `0x1426d4480` is `00 00 80 3f | 00 00 00 3f | 00 00 c0 3f` = `1.0f, 0.5f, 1.5f`
(pefile read). So `Dim.mobs = 0` means crowd **1.0** — there is no "zero" index; a data write
cannot disable spawning (confirms the earlier pass's reading).

### 1.3 The critter spawner `0x140ab6bc0` (2301 twin of 2103 `0x140B57440`)

`0x140ab6bc0..0x140ab7a6c` (3756 bytes). Signature `spawn(manager, kind: u8, pos: *const [f32;3])`
in `rcx, dl, r8` — same as 2103 (`docs/builds/2103/mob-spawn.md` §3):

```
0x140ab6c2b  mov     r11d, edx                 ; kind
0x140ab6c31  mov     edi, dword ptr [rcx+0x44c]; next id (sequential counter)
0x140ab6c3a  mov     dword ptr [rcx+0x44c], eax
0x140ab6c40  lea     eax, [r11-0x3]            ; kinds 3..8 -> 6-entry table
0x140ab6c50  lea     rcx, [rel 0x142760b1c]
0x140ab6c57  movzx   ebp, byte ptr [rax+rcx]
0x140ab6d56  movzx   eax, byte ptr [rsi+0x44b] ; manager state byte
...
0x140ab74e7  shl     rcx, 0xa                  ; idx*0x408
0x140ab74eb  lea     rcx, [rcx+rax*8]
0x140ab7837  mov     dword ptr [r9+rcx+0x308], edi   ; record id = counter
0x140ab78ae  mov     dword ptr [r9+rcx+0x340], ebp   ; table value (10/20/8/12/20/10) or 1
```

- The 6-entry table at `0x142760b1c` is `[10, 20, 8, 12, 20, 10]` (pefile).
- Critter kinds 3..8 are named by the literal at `0x142e889c9`:
  `pigskeletongoblingoblin_magehorsedeer` → **3 pig, 4 skeleton, 5 goblin, 6 goblin_mage,
  7 horse, 8 deer** (matches the 1602 critter kinds, `docs/builds/2103/mob-spawn.md:159`).
- The manager is `client+0x18910` (2301; 2103 `0x186E8`, `docs/tooling/OFFSETS.md:479`);
  its Vec is at manager+0x18/+0x20/+0x28 = **`client+0x18928` cap, `client+0x18930` ptr,
  `client+0x18938` len** (`0x140ab74e0 mov r9,[rsi+0x20]`; `0x1403043a7 mov rax,[rsi+0x18938]`,
  `0x1403043c7 mov rcx,[rsi+0x18930]`). Records are 0x408 bytes.
- The record's kind byte that the spawner's own callers test is at `+0x3fe`:
  `0x1403043f5 cmp byte ptr [rcx+0xf2], 4` with `rcx = [rsi+0x18930]+0x30c+i*0x408`.

### 1.4 What `0x1403001c0` spawns (the "natural" spawn)

Three critter spawn calls sit in the main body of `0x1403001c0` (not gated by a recipe):

```
; kind 4 (skeleton), up to 4 within radius, once per 12-byte request in [client+0x500..]
0x1403043a7  mov     rax, qword ptr [rsi + 0x18938]   ; critter count
0x1403043f5  cmp     byte ptr [rcx + 0xf2], 4         ; count kind-4 critters
0x14030443d  ucomiss xmm7, xmm2                       ; inside radius?
0x140304450  cmp     rdx, 4
0x140304454  jae     0x140304375
0x14030445a  lea     rcx, [rsi + 0x18910]
0x140304461  mov     dl, 4
0x140304466  call    0x140ab6bc0
```

```
; kind 5 or 6 (goblin / goblin_mage), r14 < 3
0x140304bcb  movss   xmm0, dword ptr [rel 0x1426d456c]  ; 0.2f
0x140304bd7  seta    al
0x140304bdd  sete    dl
0x140304be0  and     dl, al
0x140304be2  add     dl, 5                              ; kind = 5 or 6
0x140304c03  lea     rcx, [rsi + 0x18910]
0x140304c0d  call    0x140ab6bc0
```

Second half of the same function, gated at `0x140304da0` (this is the part the earlier pass
could not pin):

```
0x140304da0  mov     bpl, 1
0x140304da3  cmp     byte ptr [rsi+0x18d50], 0
0x140304dba  jne     0x140304ddd                  ; [0x18d50]!=0 -> bpl=1
0x140304dbc  xor     ebp, ebp
0x140304dbe  cmp     qword ptr [rsi+0x29e0], -1    ; no Dim -> bpl=0
0x140304dc8  cmp     qword ptr [rsi+0x2a40], -1    ; recipe None -> bpl=0
0x140304dd2  cmp     byte ptr [rsi+0x2ac9], 2
0x140304dd9  setne   bpl
0x140304ddd  cmp     byte ptr [rsi+0x5e8e], 2
0x140304de4  sete    al
0x140304de7  and     al, byte ptr [rsi+0x5658]
0x140304ded  movsd   xmm0, qword ptr [rsi+0x5e58]
0x140304df5  subsd   xmm0, qword ptr [rsi+0x5660]
0x140304dfd  movsd   xmm1, qword ptr [rel 0x1426d4570]   ; 6.0
0x140304e09  seta    r15b                               ; 6.0 < (5e58-5660)
```

`0x1426d4570` decodes to the double `6.0` (pefile). `[client+0x5658]/[client+0x5660]` are
written by the mob_frame apply path (`0x1404c8c52 mov qword [rsi+0x5658], 1; 0x1404c8c5d
movsd [rsi+0x5660], xmm6`): the "a mob_frame arrived, timestamp" latch. `[client+0x18d50]`
is written by `0x14031d7ad mov byte [rsi+0x18d50], r15b` (src/world.rs, dimension recipe
computation). For the Test realm `Dim.recipe == -1` (prior pass), so **bpl = 0**; with no
server `mob_frame` in the Creative Home `[0x5658] = 0` too, so **r15b = 0**. The recipe-gated
spawn loop at `0x140304e5e` is therefore skipped there, but the critter spawn calls at
`0x140304466` and `0x140304c0d` are in the earlier, ungated body — they run.

The function also calls the dimension-ore spawner `0x140772b60` at `0x140304ee8`
(`lea rcx,[rsi+0x18b18]; lea rdx,[rsi+0x3a80]; lea r8,[rsi+0x29e0]; call 0x140772b60`) when
Dim exists and `bpl|r15b|[0x19fb0] == 0` — that one spawns dimension ores (its table at
`0x14270d948` is `iron, gold, copper, tin, manganese, zinc, silver, platinum, ignatius,
shadow_iron, …`, pefile decode), not creatures.

### 1.5 Where else critters come from (world list / worldgen)

- `0x1403122a0` (called from the world load `0x14011d1b0` at `0x14012268f`, from
  `0x1402ed1ed`, and from `0x140314300` at `0x1403152a8`) walks a 12-byte-record list and
  spawns critters: `0x14031235e mov dl, 3 … 0x14031236c call 0x140ab6bc0` (**pig, kind 3**),
  `case 0xfdc3ddb8 → dl=5`, `case 0xfdc3dde6 → dl=6` (HLIL of `0x1403122a0`).
- `0x140313530` + `0x1403122a0` are the "apply a World snapshot" pair used by
  `0x140314300`; the Test realm load `0x1403bb850` calls `0x140314300` twice with the names
  `"Test"` (`0x1426eb708`, len 4) at `0x1403bd96e` and `"Pebble"` (`0x1426f6a43`, len 6) at
  `0x1403be5f0`.
- The Test realm's world is built by `0x141509f60` → `0x1417aa3a0` (called from the
  test-realm generator `0x14160e6e0` at `0x14160e761`), and `0x1417aa3a0` zeroes every
  world vector after `flat_world(&var, 12)`:

  ```
  *(arg1 + 0x1878) = 0 ... *(arg1 + 0x1920) = 0      ; 8 empty vectors
  *(arg1 + 0x1930) = 4; *(arg1 + 0x1938) = 0
  ```
  (HLIL of `0x1417aa3a0`, `flat_world` = `0x1407fbeb0`, 12 chunks). So the flat Test world
  carries **no** critter/spawn list; nothing is restored from it in the Creative Home.
- The seed worldgen worker (`0x14171ebc0`, src/main.rs, spawned by `0x1417e6ab0` via
  `0x1425bfd00`) spawns pigs/horses/deer through the same critter spawner
  (`0x1417203f2 dl=7`, `0x141720459 dl=3`, `0x1417204b9 dl=3`, `0x141720513 dl=8`,
  `0x141725ff0 dl=3`, `0x141726238 dl=2`, `0x14172ab7c dl=4`) and through the pigs.rs
  spawner `0x140afc390` (`dl=3`, `0x140afc3bb`). That is the seeded "natural pigs" path of
  ordinary generated worlds; **unverified:** whether the Creative Home route also runs this
  worker (the flat test world is built synchronously by `0x141509f60`, no call to
  `0x14171d6c0`/`0x14171ebc0` was found in `0x1403bb850`, `0x141509f60`, or the test-realm
  generator `0x14160e6e0`).

### 1.6 Live evidence that the client's critters are the Home's "creatures"

The dev server log of the running client (`znw_pb-server/runtime/logs/server-20261226-013908-264.log`,
`living_mobs` every ~1 s from `{"kind":"home","owner":"a4baae40d69a21f45fbd2ae9262bc2c9"}`):

```
01:39:20.890 C>S 300: {"type":"living_mobs","realm":{"kind":"home","owner":"a4baae40d69a21f45fbd2ae9262bc2c9"},"lives":[{"id":712,"kind":0,"kit":0,"p":[1397.8043,65.0,1346.0093],"dungeon":false},{"id":713,"kind":0,"kit":0,"p":[1281.5721,65.0,1366.5538]},...
```

- ids 712, 713, 745, 2101, 2255, 2256 are **small sequential integers** and y is `65.0`
  (on the grass). The critter spawner hands out exactly such sequential ids
  (`[manager+0x44c]`, stored at record+0x308, §1.3), while real mobs carry hashed ids (the
  same log has `"id":11655489397,"kind":9` in the 21:51 log).
- `kind: 0` for those entries: the critter spawner writes `mov qword [r9+rcx+0x338], 0`
  (`0x140ab78a2`) and `mov qword [r9+rcx+0x354], rdx` with `rdx = [rsp+0xe0] = 0`
  (`0x140ab78be`, `0x140ab6cc3 mov qword [rsp+0xe0], 0`), so the `+0x356` byte a
  mob-shaped life record exposes is 0. **INFERRED** (high): the kind-0 y=65 lives are the
  client's critter collection, reported as kind 0; **unverified:** the exact field the
  living_mobs writer reads for critter entries.
- The same log's 21:51 file shows the potling carry into a Home:
  `23:17:10.002 potling 70000200 travelled from the Hub to test in home:a4baae40d69a21f45fbd2ae9262bc2c9`
  (that is the normal Home: `RealmRef.Home` → `"home:" + owner`, `Models.cs:96`; the Creative
  Home is `RealmRef.Dimension("flat-"+id)` → `"dimension:flat-<id>"`, `Models.cs:97`).

---

## 2. Server: what the server controls

### 2.1 The Creative Home IS the client's Test realm on dev

`profiles/dev.json:111` `"creativeHomeSuperflat": true`. On a join that resolves to the
Creative Home the server rewrites the joined frame to the client's Test-realm key:

`znw_pb-server/src/ZnwPbServer.Core/Server/GameServer.Social.cs:390-408`
```csharp
var superflatHome = nowCreative && _profile.CreativeHomeSuperflat;
...
state.InTestRealm = true;
var testWorld = GetOrCreateWorld(RealmRef.Dimension(TestRealmPlayerKey(state.Id!)));
joined["realm"] = Json.Obj(("kind", "dimension"), ("key", TestRealmClientKey));
joined["seed"] = 0;
joined["terrain"] = LegacyTerrain;
```
`GameServer.Features.cs:1435` `public const string TestRealmClientKey = ".creative-test:00000000000000000000003026121811";`

So the client enters its built-in flat Test realm (world builder `0x141509f60`/`0x1417aa3a0`)
while the server-side session realm stays `RealmRef.Dimension("flat-"+id)`.

### 2.2 `mob_roles` / `clock` in the Test realm: client is a plain follower

`GameServer.Handle.cs:288-291`:
```csharp
case "mob_roles":
    if (state.InTestRealm)
        // In the private Superflat realm the client is a plain follower.
        SendTestRealmFollowerFrames(state.Id!, state);
```
`GameServer.Features.cs:312-331`:
```csharp
private void SendTestRealmFollowerFrames(string ident, ClientSession? peer)
...
("type", "clock"), ("realm", realmJson),
("lead", false), ("clock", ClearDayClock(HeldClockTime(peer))), ("snap", true)
...
private static JsonObject TestRealmRolesFrame(string ident) =>
    Json.Obj(
        ("type", "mob_roles"),
        ("realm", Json.Obj(("kind", "dimension"), ("key", TestRealmClientKey))),
        ("authority", HubNoAuthority), ("peers", Json.StringArray(new[] { ident })));
```
and the comment at `GameServer.Features.cs:306-311`: "Make one session a plain follower of its
private Superflat realm: no mob authority (**it would spawn its own mobs**) and the server's
fixed clear-sky day clock". `mob_frame` relay requires `sim.Leader == state.Id`
(`Features.cs:680`), and with `authority == ""` no `mob_frame` is ever relayed back into the
Test realm — which is also why the client's own 6-second "no mob_frame" latch
(`[0x5658]`/`[0x5660]`, §1.4) never fires there.

### 2.3 The potling carry: Hub -> Creative Home

- Enqueue on any Hub -> non-Hub dimension/home join (`GameServer.Social.cs:318-321`):
```csharp
if (_profile.HubPotlings && state.Id is not null
    && previous is { IsHub: true } && !realm.IsHub
    && HubPotlings.IsDimensionWorld(realm))
    _pendingPotlingCarries.Enqueue((state.Id, realm));
```
`HubPotlings.IsDimensionWorld` = `realm is { Kind: "dimension" } or { Kind: "home" }`
(`Features/HubPotlings.cs:183-184`). The Creative Home's session realm is
`RealmRef.Dimension("flat-"+id)` (`Kind == "dimension"`) → the carry is enqueued.
- Drain (`GameServer.Features.cs:549-566`) → `PotlingCarriedWith` (`GameServer.Potlings.cs:153-162`)
  → `DeliverPotling` (`Potlings.cs:168-226`), which broadcasts the spawn marker to the
  destination realm:
```csharp
var marker = HubPotlings.SpawnMessage(mobId, pos[0] + 1.5, pos[1], pos[2]);
BroadcastRealm(destination, Json.Obj(("type", "error"), ("message", marker)));
CommandNotice(chosen, "A potling hopped through your Portal!");
_log.Write($"potling {mobId:x8} travelled from the Hub to {chosen.Name} in {destination.RealmKey()}");
```
- Marker format (`Features/HubPotlings.cs:172-173, 211-212`): `0x01 0x16 S<8 hex id><x><y><z>`
  in 1/64 block fixed point.
- The 2301 client mod `mods/hub_potlings/hub_potlings_1602.py` has a 2301 table with
  `SPAWN_SUPPORTED: True` and a spawn stub that tests `cmp byte [rsi+1], 0x16`
  (`hub_potlings_1602.py:288-297`, bytes `807e0116`), spawning a kind-15 mob through
  `0x140AEB110` (`SPAWN`, line 281) and writing the deterministic id at record `+0x338`
  (`MOB_ID`, line 276). So on 2301 the carried potling really appears.
- One-per-world rule: `StoreLivingMobs` (`Features.cs:748-764`) stores the client's
  `living_mobs` and calls `HubPotlingKillMarker` → `HubPotlingLives.Note`
  (`HubPotlings.cs:112-144`) which remembers Hub potling ids and kills older ones with
  `0x01 0x12 k<id>`.

### 2.4 What the server does NOT do

- It never spawns critters/pigs in the Creative Home; `living_mobs` from the client is only
  stored and checked for the potling rule (`Features.cs:748-780`). `KillAllMobs` sends
  `\u0001\u0004killall` (`Features.cs:644`) which only clears the **mob** Vec length
  (`chat_notice_1602.py:168-171` `MOB_VEC_LEN_OFFSET 0x4E0`), not the critter collection.

---

## 3. Smallest change for "no creatures in the Creative Home"

### 3.1 Client hook (fixes the critters/pigs AND the potling at once)

**Where:** the call site `0x14035CD52` inside the 60 Hz tick `0x14032fcf0` — the call to the
critter update/spawn `0x1403001c0`. It runs once per tick, after the realm state is set,
and its return value is not used (`0x14035cd57 mov rcx,[rsp+0x48]`).

**Hook:** `Entry::Call`, `hook_va: 0x14035CD52`, `original: [0xE8, 0x69, 0x34, 0xFA, 0xFF]`
(5 bytes, read from the 2301 exe with pefile; target `0x1403001c0`), resume `0x14035CD57`,
`rcx` = client. No continuation sled is needed (`Entry::Call`).

**Handler (add to `znw_pb-server/mods/superflat_plain/native/mod.rs`; it already has
`is_quiet_test_realm`, `call_original_action` and the `game::module_base()` pattern):**

```rust
/// 0x14035CD52: `call 0x1403001c0` (critter update/spawn) in the 60 Hz tick.
pub const CRITTER_TICK_VA: usize = 0x14035CD52;
pub const CRITTER_TICK_ORIGINAL: &[u8] = &[0xE8, 0x69, 0x34, 0xFA, 0xFF];
pub const CRITTER_TICK_RESUME_VA: usize = 0x14035CD57;
pub const CRITTER_TICK_TARGET_VA: usize = 0x1403001C0; // call rel32 target
pub const CRITTER_VEC_LEN: usize = 0x18938; // critter manager (client+0x18910) + 0x28
pub const MOB_VEC_LEN: usize = 0x4E0;       // mob container (client+0x4c0) + 0x20

#[no_mangle]
pub unsafe extern "C" fn pebble_handler_superflat_plain_no_creatures(
    ctx: *mut Context, _client: *mut u8) -> u32 {
    if !ctx.is_null() {
        let client = (*ctx).rcx as *mut u8;
        if !client.is_null() {
            let base = game::module_base();
            if base != 0 {
                let f: unsafe extern "C" fn(*mut u8) =
                    core::mem::transmute(base + game::rva(CRITTER_TICK_TARGET_VA));
                f(client); // run the game's own critter/dimmob tick
                if is_quiet_test_realm(client) {
                    core::ptr::write_unaligned(client.add(CRITTER_VEC_LEN) as *mut u64, 0);
                    core::ptr::write_unaligned(client.add(MOB_VEC_LEN) as *mut u64, 0);
                }
            }
        }
    }
    ACTION_RETURN // the call's result is not read at 0x14035CD57
}
```
register it in `registry()` with `Entry::Call`, `trampoline_export:
"PEBBLE_TRAMP_SUPERFLAT_PLAIN_NO_CREATURES"` (same shape as `HOOK_QUIET`, `Entry::Call`).
- Why `ACTION_RETURN` is right: `lib.rs:38-40` "Return from the trampoline without calling
  the original; the handler's `Context::rax` is the value the hooked caller observes" and
  `trampoline.rs:12-14` "`ret`s to the resume address (action 0)".
- Why it must run after `0x1403001c0`: the critter spawns happen inside that function
  (`0x140304466`, `0x140304c0d`), so clearing at the tick entry (`quiet_tick`,
  `0x14032fcf0`) would be undone in the same tick. Here the tick runs first, then both Vec
  lengths are zeroed, so nothing is left for the renderer, the critter AI or `living_mobs`.
- Zeroing the lengths is the established pattern: `chat_notice` killall writes 0 to the mob
  Vec length (`chat_notice_1602.py:168-171` `MOB_VEC_LEN_OFFSET 0x4E0`); the critter Vec
  length is `client+0x18938` (`0x1403043a7`/`0x140304f4d`). Optional cleaner variant: call
  the critter manager's drop `0x14001d4c0` (RVA `0x1D4C0`) with `rcx = client + 0x18910`
  instead of zeroing `0x18938` (it is the function the Test-realm load calls at
  `0x1403c16c3`), so record sub-allocations are freed; **unverified:** whether a 0x408
  critter record owns heap sub-allocations (the spawner zeroes it in place).
- **Limited to the Creative Home only:** `is_quiet_test_realm` (`superflat_plain/native/mod.rs:346-348`:
  `f32_at(buf, DIM_DAY) == 0.0 && f32_at(buf, DIM_HOUR) == QUIET_HOUR (1000.0)`) is the
  signature written only by `quiet_test_realm` from the Test-realm arm hook at
  `0x1403bda61` (`superflat_plain/native/mod.rs:106-108, 288-303`). No other realm has
  `Dim.day == 0 && Dim.hour == 1000` (the Hall is `day 0, hour 0`), and leaving the realm
  loads a new `Dim` into `client+0x29e0`, so the hook is inert everywhere else. It also
  clears the potling the server's 0x16 marker put in the mob Vec (same tick).
- Cost: one tick call + two 8-byte stores per tick in the quiet realm. No game byte is
  patched besides the 5-byte call trampoline.

**Alternative (if a mod-level change is preferred over a new hook):** patch nothing and
reuse `superflat_plain.quiet_tick`'s `tick_override_with_state` to set
`*(u64*)(client+0x18938)=0` and `*(u64*)(client+0x4e0)=0` — but that runs at tick *entry*
before `0x1403001c0`, so the tick re-spawns within the same step and the creatures stay
visible; not sufficient alone.

### 3.2 Server rule (stops the Hub potling from following into the Creative Home)

Smallest: do not enqueue the carry for the Creative Home. In
`GameServer.Social.cs:318-321` add the Creative-Home exclusion:

```csharp
if (_profile.HubPotlings && state.Id is not null
    && previous is { IsHub: true } && !realm.IsHub
    && HubPotlings.IsDimensionWorld(realm)
    && !(realm.Kind == "dimension" && IsCreativeHomeKey(realm.Key)))
    _pendingPotlingCarries.Enqueue((state.Id, realm));
```
(or the same check inside `PotlingCarriedWith`, `GameServer.Potlings.cs:153-162`, which also
covers the `.potling <id> <portal>` crossing report in `PotlingCrossed`, `Potlings.cs:134-143`).
This is limited to the Creative Home because `IsCreativeHomeKey` = key starts with `flat-`
(`GameServer.World.cs:71-78`). It removes the "A Potling hopped through your Portal!" line
and the `potling … travelled from the Hub to …` log for the Creative Home only; the normal
Home keeps its carry. It does **not** remove the client's own critters — the client hook
§3.1 is the part that makes the Creative Home creature-free.

A server-only "no creatures" is impossible for the critters: `mob_roles`/`clock`/
`living_mobs` carry no per-realm "no ambient life" field; the only client-side switch found
is the save setting `ambient_life` (`docs/src/save/SAVES.md:136`, `docs/server/LOCAL_SERVER.md:191-194`),
which is per-save, not per-realm, and is not read by the dimension critter spawner
(no reference to the settings field in `0x1403001c0`).

---

## 4. Answers to the three questions

1. **Who spawns creatures:** both.
   - Client natural spawn: `0x1403001c0` (called by the 60 Hz tick `0x14032fcf0` at
     `0x14035cd52`) reads `Dim.mobs` at `0x14030060e` (crowd 1.0/0.5/1.5) and spawns
     critters through `0x140ab6bc0` (`0x140304466` kind 4, `0x140304c0d` kinds 5/6); the
     world-load path `0x140314300` → `0x140313530`/`0x1403122a0` spawns critters from a
     world list (`0x14031236c` kind 3 pig); the seed worldgen worker `0x14171ebc0` spawns
     pigs/horses/deer. Gating: `Dim.mobs` is only a multiplier; the tick call is gated by
     `[client+0x52dc] == 0`; the recipe-gated branch is `bpl` (`Dim` + recipe +
     `recipe[0x2ac9]!=2`) or the 6-second `mob_frame` latch `r15b` (`[0x5e8e]==2`,
     `[0x5658]`, `6.0 < [0x5e58]-[0x5660]`); no condition on `Dim.kind`/creative was found in
     `0x1403001c0`'s critter spawn calls.
   - Server: `mob_roles` (authority; empty in Hub and Test realm), `clock`, `mob_frame`
     relay, and the potling markers `0x01 0x11`/`0x12`/`0x16`; the `0x16` spawn is delivered
     to the Creative Home by the Hub->Home carry.
2. **Does the client's built-in Superflat/Test realm spawn creatures by itself?** Yes — the
   per-tick critter spawner runs there (the Test-realm load clears the critter manager and
   applies an empty flat world, so everything seen is spawned by `0x1403001c0`). **Can Hub
   potlings follow into the Creative Home?** Yes: the server carry enqueues for any
   Hub -> `Kind == "dimension"` join, and the Creative Home's session realm is
   `RealmRef.Dimension("flat-"+id)`; `DeliverPotling` broadcasts the 0x16 marker to it and
   the 2301 hub_potlings stub spawns the potling.
3. **Smallest change:** §3.1 (one `Entry::Call` hook at `0x14035CD52`, bytes
   `e8 69 34 fa ff`, zero `client+0x18938` and `client+0x4e0` after calling `0x1403001c0`,
   gated by `is_quiet_test_realm`) plus the one-line server exclusion of the Creative Home
   from the potling carry (§3.2). Both are limited to the Creative Home only.

---

## 5. Address / offset table (2301)

| role | value |
|---|---|
| 60 Hz sim tick | `0x14032fcf0` (`0x14032fcf0..0x140370528`) |
| tick -> critter update call site | `0x14035CD52` bytes `e8 69 34 fa ff` (resume `0x14035CD57`, rcx=client) |
| critter update/spawn | `0x1403001c0` (`0x1403001c0..0x140305fc0`) |
| Dim.mobs (only reader) | `client+0x2b59` read at `0x14030060e`; crowd table `0x1426d4480` = 1.0/0.5/1.5 |
| critter spawner | `0x140ab6bc0` (`0x140ab6bc0..0x140ab7a6c`), next id manager+0x44c, state manager+0x44b, stride 0x408 |
| critter manager / Vec | `client+0x18910`; cap `+0x18928`, ptr `+0x18930`, len `+0x18938` |
| critter kind table | `0x142760b1c` `[10,20,8,12,20,10]` for kinds 3..8; names `0x142e889c9` pig..deer |
| mob container / Vec | `client+0x4c0`; ptr `+0x4d8`, len `+0x4e0` (mob spawner `0x140aeb110`) |
| world critter list spawn | `0x1403122a0` (kind 3 at `0x14031236c`), caller `0x140314300` at `0x1403152a8` |
| Test realm world builder | `0x141509f60` -> `0x1417aa3a0` (`flat_world` `0x1407fbeb0`, 12 chunks, vectors zeroed) |
| Test realm load | `0x1403bb850`; critter clears `0x14001d4c0` at `0x1403c16c3`, `0x1403c8c23`, `0x1403c95b8`; `0x140314300` at `0x1403bd96e` ("Test") / `0x1403be5f0` ("Pebble") |
| quiet Test-realm hooks (existing) | `0x1403bda61` (`Entry::Call`), tick entry `0x14032fcf0`; signature day=0/hour=1000 |
| recipe gate fields | `Dim.recipe` `client+0x2a40`; `[client+0x18d50]`; `[client+0x2ac9]` |
| mob_frame latch | `[client+0x5658]`, `[client+0x5660]` (set `0x1404c8c52`/`0x1404c8c5d`), 6.0 s const `0x1426d4570` |
| potling carry (server) | `GameServer.Social.cs:318-321` enqueue; `Features.cs:549-566` drain; `Potlings.cs:168-226` deliver (0x16 marker) |
| Creative Home = Test realm (dev) | `profiles/dev.json:111`; `GameServer.Social.cs:390-408`; key `Features.cs:1435` |
| Test realm follower frames | `GameServer.Handle.cs:288-291`; `Features.cs:312-331` |
