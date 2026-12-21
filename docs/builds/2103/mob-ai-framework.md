# Build 2103 - mob / NPC AI framework

> Derived from the 2103 exe (`Pebble.exe`, SHA-256 `3781888a...`, 54,910,976
> bytes, image base `0x140000000`), 2026-12-21. Static analysis only: no 2103
> client was launched for this note. All VAs are preferred-base VAs
> (`RVA = VA - 0x140000000`).
>
> Methods: Binary Ninja 5.3 HLIL and Ghidra 12.2 decompilation of named
> functions, direct decoding of the jump tables out of the image bytes, and
> targeted capstone disassembly of bounded ranges. Every table below was
> decoded twice (once from the section bytes, once from the code that uses it)
> where possible. Claims that are not directly observed are marked **inferred**.

Mob AI and NPC ("folk"/actor) AI are two separate systems in this client:

| | mobs | NPC actors ("folk", snowfolk) |
|---|---|---|
| container | `client+0x4C0` (`Vec`: cap/ptr/len at `+0x10/+0x18/+0x20`) | actor `Vec` at `client+0x18868` (`+0/+8/+0x10`); snowfolk shop `Vec` at `client+0x16460` |
| record | `0x360` bytes | `0x2F0` bytes |
| identity | kind `+0x356`, variant `+0x355`, id `+0x338` | kind `+0x2E2`, id `+0x2D8` |
| AI | per-mob `sub_140B91810`, kind jump table | per-actor `sub_140799E00`, state machine `+0x2EC` |
| driven by | the realm's simulation authority (a client), relayed by the server | each client locally (Hub relay drops `folk`) |

---

## 1. The update loop (question 1)

### 1.1 Call chain

| step | function | evidence |
|---|---|---|
| main game tick | `sub_140330A00` (`0x409A0`, `src/game.rs`, `src/world.rs`, `src/snowfolk.rs:740,745`) | `.pdata` listing `funcs_2103.txt`; it calls the look-at selector at `0x1403392FD` and the actor teleport helper at `0x1403397C7` |
| actor manager per frame | `sub_140B524A0` (`0x4490`, `src/entities.rs:1762...`) | calls `sub_140797900` at `0x140B528FE` (direct `E8` call xref) |
| actor vector pass | `sub_140797900` (`0x1960`, `src/snowfolk.rs:884-902`) | loops the actor `Vec`, copies each record, calls `sub_140799E00` at `0x140798303` |
| per-actor AI | `sub_140799E00` (`0x5710`, `src/snowfolk.rs:1102,1121`) | reads kind `+0x2E2`, walk `+0x2DC`, state `+0x2EC`, position `+0x1EC/+0x1F4`, yaw `+0x210/+0x214` |
| mob pose/render pass | `sub_140B615F0` (`0xCD40`, `src/monsters.rs`, `src/dimmobs/*`) | starts `mov rdx,[rsi+0x18]; mov rax,[rsi+0x20]; imul rax,rax,0x360` - iterates the `0x360` mob records of `client+0x4C0` |
| per-mob AI | `sub_140B91810` (`0xA460`, `src/mawkin.rs`, `src/monsters.rs`) | dispatches on kind `+0x356` through table `0x142767BAC` |
| mob update driver | `sub_140B732D0` (`0x8B0`, `src/dimmobs/traits.rs:65`) | iterates the `0x360` mob records, distance-culls and compacts dead ones; calls `sub_140B91810` at `0x140B7357E` (see also [`mob-ai-kinds.md`](mob-ai-kinds.md)) |
| other mob AI callers | `sub_140B7B3B0` (`0x9840`, `src/monster_share.rs`, `src/monsters.rs`, `src/dimmobs/traits.rs`) | 3 direct calls: `0x140B7BFE3`, `0x140B7C475`, `0x140B7C617` |

`sub_140330A00` is the single biggest function in the image (`0x409A0`) and carries
panic locations for most gameplay modules, so it is the frame tick that calls
both the mob and the actor subsystems.

### 1.2 Dispatch by kind

The mob AI entry `sub_140B91810` loads the kind byte and jumps through a 27-entry
table of 32-bit table-relative offsets:

```text
0x140b918..  movzx ... byte ptr [rsi + 0x356]     ; kind
0x140b918..  lea r8, [rip + ...]                  ; 0x142767BAC
0x140b918..  movsxd rcx, dword ptr [r8 + rcx*4]
0x140b918..  add rcx, r8
0x140b918..  jmp rcx
```

The table was decoded directly from the image (`.opencode-findings/2103/mob-ai/decode_table.py`)
and matches the independently-read HLIL. Full table in section 5.

The actor system dispatches differently: `sub_140799E00` is one large state
machine on `+0x2EC` with kind-specific branches (`+0x2E2` compared against
0, 1..5, 6, 7), not a jump table. The state machine is extracted in
[`mob-ai-snowfolk.md`](mob-ai-snowfolk.md).

### 1.3 Time source

- The mob update reads its delta time from the context: `zmm6 = (*arg3)[0xd]`
  (qword index `0xd`, i.e. context offset `0x68`) and uses it as `dt` for timers,
  velocity and yaw. The exact clock struct field is **inferred** from that read.
- The actor update receives `dt` as an argument (`arg12`, used as `zmm12`) and
  also uses the constant `DAT_1427271A4 = 0.0166667` (= 1/60) as the
  one-minus factor for per-frame smoothing (`fVar119 = 1.0 - param_5`).
  `DAT_1427271A0 = 1.0`, `DAT_1427271A8 = pi`, `DAT_1427271AC = 2*pi`.
- Practical consequence: the simulation is a fixed-ish 60 Hz step, but several
  blends are written as `lerp(old, new, dt)`, so they are frame-rate dependent
  rather than exactly deterministic across frame rates.

### 1.4 RNG

The AI uses a wyrand-style PRNG: 64-bit state, the multipliers/adders
`0x2D358DCCAA6C78A5` and `0x8BB84B93962EACC9`, output
`(hi ^ lo) >> 1` scaled by `2^-64`. The build depends on `fastrand 2.5.0`
(source map crate list), whose algorithm is wyrand, so the crate attribution is
**inferred-high**; the constants themselves are directly observed, e.g.

```c
// sub_140799E00 (actor AI)
rcx_75 -= -0x2d358dccaa6c78a5;
rdx_95:rax_133 = mulu.dp.q(rcx_75 ^ 0x8bb84b93962eacc9, rcx_75);
zmm6[0] = float.s((rdx_95 ^ rax_133) u>> 1) * 1.08420217e-19f;
```

- The state is shared per context, not per entity: `context+0x78` in the actor
  manager (`sub_140797900`, `sub_140799E00`) and in the mob/pose code.
- The dimmob visual update seeds the state with `0x5eed` when uninitialised
  (`sub_140AD1C10`): `if (*arg1 != 1) { *r12 = 1; rdi = 0x5eed; }`.
- Determinism: given the same initial state and the same call order the AI is
  deterministic. It is **not** reproducible per mob in isolation, because every
  entity draws from the same stream in Vec order.

---

## 2. Look-at-player (question 3)

**Verdict: the client already does it, and it is part of the local actor AI, not
a server field.** A server-side simulator needs nothing for it; each client
computes it from its own player position.

Evidence:

- `sub_1407902F0` (`0x120`, `src/snowfolk.rs:729`) is the selector, called from
  the main tick at `0x1403392FD`. It reads the actor position
  `+0x1EC/+0x1F4` and a player position argument, checks `+0x2E5` (alive flag)
  and `+0x2EC != 5` (not speaking), computes the distance, and on success:

  ```c
  uStack_60 = CONCAT44(uStack_60._4_4_,3);
  FUN_14079f510(param_1, param_2, &uStack_60);
  *(undefined4 *)(lVar4 + 0x1a4) = 1;       // look-at active
  *(undefined8 *)(lVar4 + 0x1a8) = uStack_50;// target x/y
  *(ulonglong *)(lVar4 + 0x1b0) = ...;      // target z + actor z
  *(ulonglong *)(lVar4 + 0x1b8) = ...;
  *(undefined4 *)(lVar4 + 0x1c0) = param_5; // look timer
  *(undefined4 *)(lVar4 + 0x1c4) = 0;
  ```

- `sub_140799E00` consumes it: at HLIL line 3327 `if (*(rsi_1 + 0x1a4) != 1) goto ...`
  and at lines 3925-3935 it sets/clears the flag and blends the model yaw using
  `+0x1A8` and the `+0x1C4` timer against `0.44` seconds. Body yaw itself is
  `+0x210` (current) / `+0x214` (target), smoothed in `sub_1407905E0`
  (`fmodf((*(float *)(lVar53 + 0x210) - fStack_414) + pi, 2*pi)`).

- For **mobs** no equivalent look-at field was found in the 2103 pass: the mob
  pose dispatch is purely kind-based (`jump_table_142764F64[kind]`), and the
  mob AI works on position `+0x1D0/+0x1D4/+0x1D8`. Whether a mob's model head
  turns to the player is **open** (not established either way).

Consequence for a server-steered snowman: do not simulate facing toward the
player on the server. Let the client do it, or set a yaw if the wire carries
one.

---

## 3. Locomotion layer (question 4)

### 3.1 Actor (NPC) physics

Fields in the `0x2F0` record (all observed in `sub_140799E00` and
`sub_140247DB0`):

| offset | meaning | evidence |
|---|---|---|
| `+0x1EC` (x, y as two f32), `+0x1F4` (z f32) | physics position | integration `+0x1EC = 0.5*(dx_old + dx_new)`, `+0x1F4 = 0.5*(dz_old + dz_new)` (HLIL 3638-3647); teleport helper `sub_140247DB0` writes both |
| `+0x1F8`, `+0x200` | secondary position copy | `sub_140247DB0` writes the same value; `sub_140799E00` refreshes them at entry |
| `+0x204`, `+0x20C` | horizontal velocity x / z | zeroed by `sub_140247DB0`; decremented/integrated in the update |
| `+0x208` | vertical velocity / step impulse | clamped to `[-40*dt, 3.2]`, set to `1.1` or `12.9` on a step (HLIL 3594-3628) |
| `+0x210`, `+0x214` | body yaw current / target | `sub_140247DB0` sets both from its yaw argument; smoothed in `sub_1407905E0` |
| `+0x42` (`+0x210`? see note) | desired heading written from `atan2` | HLIL 1266-1267, 1748 |

Collision/ground work is delegated to `sub_1415CC6E0` (sweep/contact),
`sub_140D7CE80`, `sub_140D7D2B0`, `sub_140BEF640` (step/slide resolution) and
`sub_141A6C520` (targeted collision query with the world). A falling actor dies
when its y drops below -20:

```c
arg5 = rsi_1[0x3e].d;               // vertical position
if (not(-20f <= arg5)) *(rsi_1 + 0x2e7) = 1;   // dead
```

### 3.2 Mob physics

The mob record keeps position at `+0x1D0/+0x1D4/+0x1D8`; the previous frame's
position is copied to `+0x1DC` (x) and `+0x1E4` (z) at the top of
`sub_140B91810`. The same `sub_140ACFE60`/`sub_14076B410` world lookups are used
for chunk/ground queries. Mobs have their own gravity/step handling inside
`sub_140B91810` (e.g. `+0x208` clamped like the actor vertical speed).

### 3.3 Walkable cells in OUR Hub

`znw_pb-server/worlds/hub/hall_cells.txt` is the base64 `<HHBH` snapshot
(x u16, z u16, y u8, state u16), 675,629 cells, bounds x/z 0..127, y 48..127.
Decoded here directly:

- The `y = 65` layer is exactly 128x128 = 16,384 cells.
- State histogram at `y = 65`:
  `0: 11611` (air), `64: 4450`, `5056: 103`, `256: 88`, `192: 75`,
  `5184: 29`, `6528: 12`, `448: 7`, `3392: 7`, `13600: 2`.
- Block-state decode (`docs/builds/2103/blocks.md`):
  `data = state & 0x3f`, `block_id = state >> 6`. So state 64 = block id 1,
  data 0 - the actual deck/plank floor; state 0 = air.

A server-side walkability predicate for the snowman prototype can therefore be:
a cell `(x, z)` is walkable iff `hall_cells[x, z, 65].state == 64` and the cells
at `y = 66` and `y = 67` are air (state 0). That yields the 4,450 deck cells.
The 10 other states at `y = 65` are props/decoration whose solidity is not yet
classified (**open**: they need the block registry's collision flags). The
server's own potling rule already keeps mobs at `y = 65 +/- 0.05`
(`znw_pb-server/docs/HUB_POTLINGS.md`), which is a good height tolerance for a
steered mob.

---

## 4. What a server-steered mob must emit (question 5)

### 4.1 The `mob_frame` JSON writer

The frame is a JSON object built by `sub_1415565C0` (the writer is
`FUN_14155B7A0` at `0x14155B7A0`, inside the `0x20AA0`-byte function). The key
pool sits at `0x142ED3835` and reads:

```text
tfullmobsshotslandednotestownfolkfolk_goneshopsnoises
```

The writer emits, in order (key length and destination field of the frame struct
taken from the calls):

| JSON key | len | frame struct offset | notes |
|---|---:|---:|---|
| `t` | 1 | `+0xD8` | integer (tick/time) |
| `full` | 4 | `+0xDC` | bool - replace the whole mob list |
| `mobs` | 4 | `+0x00` | array of mob records |
| `sent` | 4 | `+0x18` | optional, skipped when empty |
| `shots` | 5 | `+0x30` | optional |
| `landed` | 6 | `+0x48` | optional |
| `notes` | 5 | `+0x60` | optional |
| `town` | 4 | `+0xDD` | optional |
| `folk` | 4 | `+0x78` | optional NPC actor array |
| `folk_gone` | 9 | `+0x90` | optional ids of removed NPCs |
| `shops` | 5 | `+0xA8` | optional |
| `noises` | 6 | `+0xC0` | optional |

Each field is written only when its flag/vector is non-empty; the writer opens
with `{`, closes with `}` and uses the serde-style helpers
(`FUN_141296B50`, `FUN_141296140`, `FUN_14128E0E0`, `FUN_14127EAC0`,
`FUN_141277BB0`, `FUN_14127E7F0`, `FUN_14127B740`, `FUN_141277F90`,
`FUN_141277DA0`).

`mob-ai-kinds.md` listed the `mob_frame` serialiser as not yet located; this pass
finds it at `0x14155B7A0` (inside `sub_1415565C0`) and decodes the object keys
above.

The element schema of `mobs` / `folk` is **not fully decoded** in this pass
(open). The server-side summary of `living_mobs.lives` entries is
`{id, kind, kit, p, dungeon}` (`znw_pb-server/docs/HUB_POTLINGS.md`), and the
`0x360` mob record's static fields are known (kind `+0x356`, variant `+0x355`,
id `+0x338`, health `+0x1FC`, position `+0x1D0/+0x1D4/+0x1D8`).

### 4.2 What followers do with a frame

- `full` replaces the local mob set; without it a frame is a delta.
- `folk` creates/updates NPC actors and `folk_gone` removes them - both are
  first-class frame fields, so a server that can emit frames can drive NPCs
  (in realms where the relay does not strip them).
- The local server (`znw_pb-server/src/ZnwPbServer.Core/Server/GameServer.Features.cs`,
  `RelaySim`) relays `mob_frame` from the realm's simulation authority and, in
  OUR Hub, explicitly removes `folk`, `folk_gone`, `shops`, `mobs` and `full`
  before relaying. The C# comment explains why: Hub shopkeepers are fixed,
  client-placed NPCs and an authority handoff must not re-home them.

### 4.3 folk vs mob for the snowman prototype

- **The folk path is real and server-drivable in general**: `folk` and
  `folk_gone` are normal `mob_frame` fields. But in OUR Hub the relay strips
  them, so a Hub snowman driven through `folk` would not survive the relay.
- **No snowman mob kind exists**: the 27 mob kinds (section 5) contain no
  snowman/snowfolk; the closest ambient creature is `potling` (15), and
  `paintling` (26).
- Recommended prototype shapes, in order of least server change:
  1. **Non-Hub test realm + folk**: spawn a kind-0 actor through a `folk`
     frame (position, yaw, walk flag) and let the client's own actor AI run the
     wander. This exercises the real snowman AI and is relayed unchanged
     outside the Hub.
  2. **Hub + marker/potling pattern**: the established Hub mechanism is a
     server `error` marker that a clientside mod turns into a local spawn
     (`0x10` snowman, `0x11` potling cycle, `0x12` kill list, see
     `znw_pb-server/docs/HUB_POTLINGS.md`). A walking snowman can be spawned
     this way; the client AI then owns the motion.
  3. **True server-steered mob**: possible only with a mob kind (there is no
     snowman kind), or with new clientside code that applies server position
     updates to an actor.

---

## 5. The 27 mob kinds (question 6)

A parallel pass extracted the per-kind mob AI in depth: [`mob-ai-kinds.md`](mob-ai-kinds.md)
(and `mob-ai-potling.md` for kind 15). This section keeps only the dispatch map
that the framework questions need.

Names from the kind getter `0x140B2F3F0` (jump table `0x142761E2C`,
`docs/builds/2103/entities.md`); AI arm from table `0x142767BAC`; dimmob
sub-arm from table `0x142767B7C` (index = kind - 15).

| id | kind | AI arm | dimmob sub-arm | behaviour (short) |
|---:|---|---:|---:|---|
| 0 | sneak_bomb | `0x140B99845` | - | bomb-family AI |
| 1 | sneak_stone | `0x140B99862` | - | thrown stone |
| 2 | sneak_redshell | `0x140B996EB` | - | shell projectile (shared with 3) |
| 3 | sneak_greenshell | `0x140B996EB` | - | shell projectile |
| 4 | jelly | `0x140B98F19` | - | jelly family (shared 4-7) |
| 5 | fire_jelly | `0x140B98F19` | - | jelly family |
| 6 | water_jelly | `0x140B98F19` | - | jelly family |
| 7 | gold_jelly | `0x140B98F19` | - | jelly family |
| 8 | sneak_chest | `0x140B998EA` | - | chest mimic (`+0xC8`) |
| 9 | ghost | `0x140B9988C` | - | ghost |
| 10 | lava_monster | `0x140B99828` | - | lava monster |
| 11 | skull | `0x140B998CB` | - | skull |
| 12 | fire_bat | `0x140B996C9` | - | bat family (shared with 25) |
| 13 | potted_bitebloom | `0x140B998A6` | - | potted plant enemy |
| 14 | bitebloom | `0x140B9980B` | - | plant enemy |
| 15 | potling | `0x140B9818B` | `0x140B95308` | small pot creature (deep extraction next) |
| 16 | angler | `0x140B9818B` | `0x140B94C49` | angler fish (shared 16-18) |
| 17 | angler_pup | `0x140B9818B` | `0x140B94C49` | angler |
| 18 | flying_fish | `0x140B9818B` | `0x140B94C49` | flying fish |
| 19 | peeper | `0x140B9818B` | `0x140B94FDE` | peeper (shared with 20) |
| 20 | bounder | `0x140B9818B` | `0x140B94FDE` | bounder |
| 21 | thornback | `0x140B9818B` | `0x140B94C64` | thornback (shared with 23) |
| 22 | lurker | `0x140B9818B` | `0x140B95460` | lurker |
| 23 | spiderling | `0x140B9818B` | `0x140B94C64` | spiderling |
| 24 | gazer | `0x140B9818B` | `0x140B956F8` | gazer |
| 25 | bat | `0x140B996C9` | `0x140B95DC5` | bat |
| 26 | paintling | `0x140B9818B` | `0x140B95308` | paint creature |

The `0x140B9818B` arm is the shared dimmob entry that then re-dispatches on
`kind - 15` through `0x142767B7C`; kinds 15-24 and 26 all use it. Behaviour
strings above are names only - deep per-kind extraction is a separate task
(potling = kind 15 first).

Other per-kind tables in the same function, for later passes:

| table | entries | index |
|---|---:|---|
| `0x142764EF8` pose group | 27 | kind |
| `0x142764F64` pose arm | 27 | kind |
| `0x142764FD0` dimmob pose | 12 | kind - 15 |
| `0x142767E5C` AI event arm | 27 | kind |
| `0x142767C18` species/state arm | 19 | mob `+0x355` |

---

## 6. Open items

- Element schemas of the `mobs` and `folk` arrays in `mob_frame` (only the
  object-level keys are decoded here).
- Mob yaw/head-turn and whether mobs look at players at all.
- Solidity of the non-deck block states on the Hub `y = 65` layer.
- Exact clock struct field feeding `dt` (`(*arg3)[0xd]`).
- Per-kind behaviour bodies (a separate deep-extraction task).
