# Build 2103 - snowfolk (Hub snowman) AI, full extraction

> Derived from the 2103 exe (`Pebble.exe`, SHA-256 `3781888a...`), 2026-12-21.
> Static analysis only. All VAs are preferred-base VAs.
>
> Primary evidence: Binary Ninja HLIL of `sub_140799E00` (`0x5710` bytes,
> `src/snowfolk.rs:1102,1121`, the per-actor AI), Ghidra decompilation of the
> actor manager `sub_140797900` (`src/snowfolk.rs:884-902`), the constructor
> `sub_140798900` (`src/snowfolk.rs:811`), the look-at selector
> `sub_1407902F0` (`src/snowfolk.rs:729`), the speech/dialogue routine
> `sub_140790410` (`src/snowfolk.rs:852`) and the teleport helper
> `sub_140247DB0` (`src/snowfolk.rs:745`). Machine-readable version:
> [`mob-ai-snowfolk.json`](mob-ai-snowfolk.json).

The snowman is an **NPC actor** (a `0x2F0`-byte record in the actor `Vec` at
`client+0x18868`), not a mob. In the Hub it is spawned by the znw
`hub_snowman` mod as kind 0 with the walk flag set. "Snowfolk" in the source
also names the separate `0x90`-byte shopkeeper records in the `Vec` at
`client+0x16460`; the walking snowman is an actor.

---

## 1. Function map

| VA | size | source | role |
|---|---:|---|---|
| `0x140330A00` | `0x409A0` | `src/snowfolk.rs:740,745`, `src/game.rs`, `src/world.rs` | main game tick; calls look-at `0x1407902F0` at `0x1403392FD` and teleport `0x140247DB0` at `0x1403397C7` |
| `0x140B524A0` | `0x4490` | `src/entities.rs:1762...` | entity/actor manager; calls `0x140797900` at `0x140B528FE` |
| `0x140797900` | `0x1960` | `src/snowfolk.rs:884-902` | per-frame actor pass: iterate actor `Vec`, call the AI per record, write it back, collect dead positions |
| `0x140799E00` | `0x5710` | `src/snowfolk.rs:1102,1121` | per-actor AI + physics + animation state machine |
| `0x140798900` | `0xFE0` | `src/snowfolk.rs:811` | actor constructor (append to actor `Vec`); the 2103 listing also shows an inlined copy inside `0x140797900` |
| `0x1407998F0` | `0x510` | `src/snowfolk.rs:699-701` | bulk loader: read a `0x38`-byte saved table, build actors, set ids and home |
| `0x1407902F0` | `0x120` | `src/snowfolk.rs:729` | look-at-player selector |
| `0x140790410` | `0x1D0` | `src/snowfolk.rs:852` | speech setup: store the line, set state 5 and timers |
| `0x140247DB0` | `0xE0` | `src/snowfolk.rs:745` | teleport / place actor: position, yaw, clear motion state |
| `0x1407905E0` | `0x6E50` | `src/models.rs:609` + `src/snowfolk.rs:1584...` | actor model/pose builder; body yaw smoothing, per-kind animation parts |
| `0x140797430` | - | `src/snowfolk.rs:778` | right-click actor speech (inside the merged `0x1407915E0` region); the `hub_snowman` mod nops it |

Per-frame pass (`sub_140797900`, snowfolk.rs:884):

```c
for each actor index i:
    memcpy(auStack_378, actors_ptr + i*0x2F0, 0x2F0);
    FUN_140799E00(param_1, auStack_378, ctx, ctx, player, dyn_list, dyn_len,
                  points, point_count, param_5, param_6);
    memcpy(actors_ptr + i*0x2F0, auStack_378, 0x2F0);   // write back
// then: for dead actors with walk==1, kind 1..5, +0x2E9==2 -> push +0x218 home into a list
```

---

## 2. Actor record layout (`0x2F0` bytes)

Offsets verified in 2103 unless marked. All fields are relative to the record
base inside the actor `Vec`.

| offset | type | meaning | evidence |
|---:|---|---|---|
| `+0x00` | String (ptr/len/cap at +0/+8/+0x10) | current speech line / label | constructor init, destructor frees it; `sub_140790410` replaces it |
| `+0x18` | Vec (ptr/len/cap) of `0xC`-byte entries | point list attached to the actor | destructor frees `+0x18` with stride `0xC`; `sub_140797900` copies `0x10` bytes from `+0x98` per actor into a temp list |
| `+0x80` | Option/str (ptr at +0x80, len +0x88) | optional buffer | destructor `if (lVar43 != -1 && lVar43 != 0) free(+0x88)` |
| `+0x98` | 16 bytes | per-actor anchor (4 dwords) copied into the shared point list | `sub_140797900` lines 370-378 (`lVar44 + 0x98 + i*0x2F0`) |
| `+0x148` | u32 | wander target valid/node id | `sub_140799E00` HLIL 2379-2413 |
| `+0x14C`, `+0x154` | f32 pair, f32 | wander target position | HLIL 2387-2388, 2416 |
| `+0x16C` | u8 | "look finished" latch (set 1 at HLIL 3934) | HLIL 3934 |
| `+0x190` | u32 | live flag (1602/2001 layout; the 2103 read is at `+0x194` for the anchor) | mod docs; not re-read in the 2103 AI |
| `+0x194`, `+0x19C` | f32 x/y, f32 z | anchor position read by the villager proximity check | `sub_140799E00` HLIL 2316-2317 |
| `+0x1A4` | u32 | look-at active flag | `sub_1407902F0` writes 1; AI reads at HLIL 3327, clears at 3420/3932 |
| `+0x1A8`, `+0x1B0`, `+0x1B8` | f32 pairs | look target and actor/player position copies | `sub_1407902F0` lines 38-40 |
| `+0x1C0`, `+0x1C4` | f32 | look timer / elapsed | `sub_1407902F0`; AI blends over `0.44` s (HLIL 3335) |
| `+0x1DC` | f32 | wander retry timer | HLIL 2373-2411 |
| `+0x1EC`, `+0x1F4` | f32 x/y, f32 z | physics position | constructor `uStack_1dc`/`fStack_1d4`; teleport `sub_140247DB0`; AI integration HLIL 3645-3647 |
| `+0x1F8`, `+0x200` | f32 x/y, f32 z | previous position (render interpolation) | AI entry copies `+0x1EC/+0x1F4` into them (HLIL 22-23); `sub_1407905E0` draws `pos = +0x1EC*alpha + +0x1F8*(1-alpha)` (HLIL 89-92) |
| `+0x204`, `+0x20C` | f32 | horizontal velocity x / z | teleport helper zeroes them |
| `+0x208` | f32 | vertical velocity / step impulse | clamped `[-40*dt, 3.2]`, set `1.1`/`12.9` on step (HLIL 3594-3628) |
| `+0x210`, `+0x214` | f32 | body yaw current / yaw at frame start | AI entry stores `+0x214 = +0x210` (HLIL 24) before turning `+0x210`; the model builder uses the difference as the per-frame turn delta (HLIL 275-285) |
| `+0x218`, `+0x220` | f32 x/y, f32 z | home / spawn position | constructor (`uStack_1b0`/`fStack_1a8`); loader `sub_1407998F0` writes it |
| `+0x224` | f32 | action timer | set 99.0, 1.8, 0.7, 0 by state transitions |
| `+0x228` | f32 | destination timer / walk budget | set 1.1 in state 4 (`0x14079F181`), 8.0 on a new walk target (HLIL 1199) |
| `+0x230` | f32 | walk target x | written with `+0x234`/`+0x238` on a point accepted (HLIL 1195); read by state 1 (HLIL 1464) |
| `+0x234` | f32 | target ground height | HLIL 1196 |
| `+0x238` | f32 | walk target z | HLIL 1197; read by state 1 (HLIL 1465) |
| `+0x23C` | f32 | target z | HLIL 1948 |
| `+0x264` | f32 | blocked timer (40.0) | HLIL 835 |
| `+0x284` | f32 | animation blend | HLIL 3839-3845 |
| `+0x2D8` | u32 | unique actor id | constructor uniqueness loop over `[ptr + 0x2D8 + i*0x2F0]` |
| `+0x2DC` | u8 | walk flag | constructor `uStack_ec = param_2`; AI gates on it |
| `+0x2DD..+0x2E2` | 6 bytes | packed appearance; `+0x2E2` = kind | constructor `uStack_eb/e7/e5...`; `hub_snowman` forces `+0x2E2 = 0` |
| `+0x2DF` | u8 | appearance byte used in sound pitch | HLIL 193, 845, 1111, 272 |
| `+0x2E3` | u8 | interaction latch | HLIL 298-303, 384-426 |
| `+0x2E4` | u8 | arrived flag | HLIL 2368, 2437 |
| `+0x2E5` | u8 | alive / can-move flag | HLIL 1760, 2789-2991, 3287 |
| `+0x2E7` | u8 | dead flag | HLIL 326, 2370, 3872 |
| `+0x2E8` | u8 | hit flash / hurt | HLIL 829 |
| `+0x2E9` | u8 | pose/mode (initialised 2) | manager init `+0x2e9 = 2`; AI reads `== 2` |
| `+0x2EB` | u8 | one-shot flag | HLIL 176-177 |
| `+0x2EC` | u8 | **state** (0..7) | see section 3 |
| `+0x2ED` | u8 | hit counter | mod docs; hit path |
| `+0x2F0` | - | record size / stride | `imul ..., 0x2F0` |

> Note: the `hub_snowman` README lists position `+0x194`, yaw `+0x1A0`,
> live `+0x190`. Those are the 1602/2001 offsets. In 2103 the AI, the
> teleport helper and the manager all use `+0x1EC/+0x1F4` for the physics
> position, and the `+0x194` anchor is only *read*. The 2103 stubs of the mod
> still write the old offsets; this is worth verifying live before relying on
> the 2103 snowman spawn (**open**, no code changed here).

---

## 3. State machine (`+0x2EC`)

States are directly observed at the write sites listed. Meanings are the
behaviour around each site; where a state's full entry condition could not be
recovered it is marked inferred.

| state | meaning | set at (VA) | key fields |
|---:|---|---|---|
| 0 | idle / stand / "path finished" | `0x14079B34E`, `0x14079B40C`, `0x14079C817`, `0x14079DDA0`, `0x14079E67D`, `0x14079EA03` | `+0x224` action timer |
| 1 | walking to target | `0x14079B1DD`, `0x14079B522`, `0x14079E667`, `0x14079F495` | `+0x224 = 99.0` (`0x42C60000`) when a path starts |
| 2 | arrived / turning | `0x14079DD4A` | `+0x224 = 1.8` (`0x3FE66666`); desired yaw from `atan2` |
| 3 | blocked / pause | (write at HLIL 832, `r10_1 = 3`) | `+0x264 = 40.0`, speed `0.5`, `+0x224 = 1.6` |
| 4 | at destination (kind 0) | `0x14079F17A` | `+0x228 = 1.1` |
| 5 | speaking | `0x14079AFD4` | `+0x224 = 0`, speed `-0.1`, `+0x4D = -0.1`, `+0x3D = 0.48` |
| 6 | warped onto path node | `0x14079B2C3` | position snapped, yaw from `atan2`, `+0x48 = 0` |
| 7 | special / seated (kind 7) | `0x14079C64B` | entered when `[0x2B].d == 4`; `+0x224 = 0` |

Observed transitions (edge list; the left side is the condition read around the
write site):

```text
0 -> 1   a target node was accepted (new path / point selected)
0 -> 4   kind == 0 and distance to selected point < 0.6   (0x14079F171)
0 -> 5   player very close (speech "Don't even think about it.")  (0x14079AFD4)
0 -> 7   [0x2B].d == 4 (special actor)                    (0x14079C64B)
1 -> 2   reached the end of the path                      (0x14079DD4A)
1 -> 6   path node needs a warp (position snapped)        (0x14079B2C3)
1 -> 3   blocked (stuck detection)                        (HLIL 832)
2 -> 0   turn finished                                    (0x14079DDA0)
2 -> 1   resume walking                                   (0x14079E667)
3 -> 0   blocked timer expired                            (0x14079EA03)
4 -> 0   destination timer expired                        (0x14079C817)
5 -> 0   speech timer expired                             (0x14079B34E / 0x14079B40C)
6 -> 0   warp done                                        (0x14079B34E)
7 -> 0   special finished                                 (0x14079C817)
```

The state byte is also read by the model builder (`+0x2EC == 5` = speaking pose,
`!= 7`) and by the look-at code.

---

## 4. Wander AI (pseudocode)

Two wander mechanisms are visible:

### 4.1 Shared point list (the one kind 0 uses)

`sub_140797900` builds `arg8/arg9` before calling the AI:
`arg8` = array of 3-float points, `arg9` = count, derived from every actor's
`+0x98..+0xA4` 16-byte anchor through `FUN_140659310`. The anchor is
`{u32 flags, f32 x, f32 y, f32 z}`: bit 0 of `flags` enables it, and the
converter copies `+4..+0xC` as the point. **It skips the anchor of the actor
being processed** (`param_2[3]` is `&index`; the loop's `*piVar2 != iVar6`
test), so the list is the OTHER actors' anchors: a lone snowman can never be
steered through its own anchor (this is why the server-steered snowman drives
the walk target fields instead). The AI picks from it:

```text
// sub_140799E00, HLIL 1845-2062 (state 0 / idle)
if (points_count == 0) return
pick = rng_index(points_count)                 // rng state context+0x78
p = points[pick]                              // {x, y, z}
d = distance(actor.pos (+0x1EC/+0x1F4), p)
if (2.5 < d < 16.0) {
    dir = normalize(p - actor.pos) * 1.6
    cell = (floor(p.x), floor(p.z))
    ground = world_cell_height(cell)           // sub_141A4CA50
    if (abs((ground + 1) - actor.z) <= 1.1) {
        actor.target = p                     // +0x234/+0x238/+0x23C
        actor.state = 1
        actor.timer = 8.0                     // +0x228
    }
}
if (d < 0.6) {
    if (actor.kind == 0) { actor.state = 4; actor.timer = 1.1 }   // 0x14079F171
    else                { actor.state = 0; actor.timer = rng*4 + 2 } // 2..6 s
}
```

The snowman's walk animation runs for every walk-enabled actor:
`phase += (kind in 1..5 ? 10.5 : 7.5) * dt` (`data_142727C50`), and when the
phase wraps a `"snow_hop"` sound is queued with volume `rng*0.25 + 0.9`.

### 4.2 Villager social wander (kinds 1..5 only)

`sub_140799E00` HLIL 2370, gated exactly by

```asm
0x14079BC67  cmp byte ptr [rsi + 0x2dc], 1     ; walk
0x14079BC74  movzx edx, byte ptr [rsi + 0x2e2]  ; kind
0x14079BC7B  dec dl
0x14079BC7D  cmp dl, 4                          ; kind 1..5
```

```text
if (walk == 1 && kind in 1..5 && [0xA0] != 4 && pose (+0x2E9) == 2 && !dead) {
    actor.retry (+0x1DC) -= dt
    if (actor.retry <= 0) {
        if (actor.target (+0x148) == 0) {
            ok = find_destination(&out, world, actor.pos, rng)   // sub_1407F4230
            actor.target = out                                  // +0x148
            actor.target_pos = dest                             // +0x14C/+0x154
            actor.retry = (ok ? 10.0 : rng*9 + 5)                // 5..14 s
        } else {
            actor.retry = 10.0
        }
    }
    if (target != 0) {
        desired_yaw (+0x42) = atan2(target - pos)
        if (distance(pos, target) < 1.35) actor.arrived (+0x2E4) = 1
    }
}
```

This social branch is also where villagers within 10 units of the player speak
(`100.0 <= dist^2` check at HLIL 348) and where the "Don't even think about
it." line is produced when the player is too close.

### 4.3 Movement / steering

State 1 follows a path through `sub_140E4A840` (`HLIL 1232`), whose result code
selects a `jump_table_142727D70` arm:

- warp to a node: position snapped to the node (`+0x1EC/+0x1F4`), `+0x42` yaw
  from `atan2`, state 6 (HLIL 1257-1267);
- path failed / finished: state 0, timer reset (HLIL 1277-1307);
- continue: state 1 with a 99 s budget (HLIL 1244-1246).

Horizontal motion is resolved against the world by `sub_1415CC6E0`,
`sub_140D7CE80`, `sub_140D7D2B0` and `sub_140BEF640`; the results are averaged
into the position each frame:

```c
*(rsi_1 + 0x1ec) = 0.5f * (old_x + new_x);
rsi_1[0x3e].d   = new_y;
*(rsi_1 + 0x1f4) = 0.5f * (old_z + new_z);
```

Vertical: `+0x208` is clamped to `[-40*dt, 3.2]`; a step up sets it to `1.1` or
`12.9`; an actor whose y falls below `-20` is marked dead (`+0x2E7 = 1`).

The per-kind scalar at `data_142727AA0` is `1.55` for kind 0 and `1.7`
otherwise (`1.7, 1.55, 0.68, 0.8, ...`); it is passed as the fourth argument to
the step/slide resolvers. Its exact semantic (radius, height or speed) is
**inferred**, not proven.

Yaw: `+0x214` is the target, `+0x210` the current value, smoothed in
`sub_1407905E0` with `fmod(..., 2*pi)`; `+0x42` is the desired heading.

---

## 5. Look-at-player (inside the snowfolk AI)

```text
// selector sub_1407902F0 (snowfolk.rs:729), called from the main tick
if (actor.alive (+0x2E5) && actor.state (+0x2EC) != 5) {
    if (dist(actor.pos, player.pos) within range &&
        line_of_sight(actor.pos, player.pos)) {           // FUN_140776B60
        event = {3, actor.pos, player.pos};
        FUN_14079F510(actor_vec, index, &event);
        actor.look_active (+0x1A4) = 1;
        actor.look_target (+0x1A8..+0x1B8) = actor/player positions;
        actor.look_timer (+0x1C0) = t;
        actor.look_elapsed (+0x1C4) = 0;
    }
}
// applier sub_140799E00 (HLIL 3327, 3925-3935)
blend = clamp((elapsed + dt) / 0.44, 0, 1);
head/body yaw = lerp(target_yaw, look_yaw, smoothstep(blend));
if (look finished) { actor.look_active = 0; actor.[0x16C] = 1; }
```

**Verdict:** the client turns NPCs toward nearby players by itself. It is not a
server field; a server-side snowman simulator does not need to implement it
(and cannot override it through the documented frame fields).

---

## 6. Speech / right-click

- Automatic chatter (`sub_140797900`): nearby actors pick a line by kind and
  walk flag. Kind 0 uses the pool starting `"snow_hello..."`; kinds 1..5 use
  `"dwarf_talk..."`, `"cat_meow..."`, `"cat_chirp"`; kind 6/7 have their own.
  `sub_140790410` stores the line in the record (`+0x00` String), sets state 5,
  `+0x224 = 0`, `+0x268 = param_5 ^ key`, `+0x26C = 0`, `+0xD8 = 1`, copies the
  position to `+0xDC/+0xE4`, and sets a random `+0x13C` timer.
- Right-click: the click handler calls the actor speech routine at
  `0x140797430` with the actor `Vec`, the actor index and an output event
  `Vec`. It reads `[rcx+8]` (ptr), `[rcx+0x10]` (len), walks `index * 0x2F0`
  and reads kind `+0x2E2`, panicking at `src/snowfolk.rs:778` on an
  out-of-range index. The znw `hub_snowman` mod nops this call for kind-0
  actors (silent snowman).

---

## 7. Randomised appearance

The constructor `sub_140798900` takes a packed `u64` appearance argument
(`param_2`). When its low byte is `2` (the value `hub_snowman` passes) it draws
many floats from the wyrand stream and packs a 6-byte appearance bitfield into
`+0x2DD..+0x2E2`; the kind byte `+0x2E2` is the last byte and is later forced to
0 by the mod. The per-model mapping of those bits (which bit selects hat, scarf,
face...) is **not extracted**; only the packing site (constructor lines
302-306) and the consumer of `+0x2DF` (sound pitch) are identified.

---

## 8. Constants (with their binary addresses)

| constant | value | address | use |
|---|---|---|---|
| PRNG addend | `0x2D358DCCAA6C78A5` | immediate | wyrand stream |
| PRNG xor key | `0x8BB84B93962EACC9` | immediate | wyrand stream |
| default PRNG seed | `0x5EED` | `sub_140AD1C10` | dimmob visual RNG init |
| RNG scale | `1.08420217e-19` (`2^-63`) | immediate | float from PRNG |
| frame dt reciprocal | `0.0166667` (1/60) | `0x1427271A4` | smoothing factor |
| pi | `3.14159274` | `0x1427271A8` | yaw wrap |
| 2*pi | `6.28318548` | `0x1427271AC` | yaw wrap |
| kind table (turn/step scalar) | `1.7, 1.55, 0.68, 0.8` | `0x142727AA0` | 4th arg of the movement resolvers |
| walk anim rate | `7.5` (kind 0), `10.5` (kinds 1..5) | `0x142727C50` | hop animation |
| warp offset | `0.72` (others), `0.9` (kind 0) | `0x142727A40` | position snap to path node |
| point accept window | `2.5 < d < 16.0` | immediates | 4.1 |
| point reach radius | `0.6` | immediate | 4.1 |
| point approach speed | `1.6` | immediate | 4.1 |
| max height diff to accept | `1.1` | immediate | 4.1 |
| retry timer | `rng*9 + 5` (5..14 s) | HLIL 2406-2407 | 4.2 |
| retry when target exists | `10.0` | `0x41000000` | 4.2 |
| arrived radius | `1.35` | immediate | 4.2 |
| player-near radius² | `100.0` (10 blocks) | HLIL 348 | 4.2 |
| look blend time | `0.44` s | HLIL 3335 | 5 |
| gravity/terminal | `-40*dt`, step `12.9`, min `-10`, max `3.2` | HLIL 3594-3628 | 4.3 |
| death depth | `y < -20` | HLIL 3871 | 4.3 |
| state-4 timer | `1.1` | `0x14079F181` | 3 |
| state-1 budget | `99.0` | `0x42C60000` | 3 |
| state-2 timer | `1.8` | `0x3FE66666` | 3 |
| blocked timer | `40.0` | HLIL 835 | 3 |
| speech speed | `-0.1` | `0xBDCCCCCD` | 3 |

---

## 9. Notes for a server-side re-implementation

- The actor AI is entirely client-local: the record lives in each client's
  actor `Vec`; the Hub relay drops `folk` frames. A server cannot move a Hub
  actor through `mob_frame` today.
- If the prototype is a mob (server-steered), it will not be a snowman: no
  mob kind is a snowman. The closest is potling (kind 15) / paintling (26).
- If the prototype is a folk actor in a non-Hub realm, the server only needs
  to send position/yaw/walk-flag updates; the client AI above does the rest.
- Walkability for the Hub deck: `y = 65`, `state == 64` (block id 1) - see
  [`mob-ai-framework.md`](mob-ai-framework.md) section 3.3.

## 10. Open items

- Full transition guards for states 3, 5, 6, 7 (write sites are known, entry
  conditions are partially recovered).
- Exact map of the appearance bitfield (`+0x2DD..+0x2E2`).
- Whether the 2103 `hub_snowman` stubs still write the right position/yaw
  offsets (they use the 1602 `+0x194/+0x1A0`; the 2103 AI uses `+0x1EC/+0x210`).
  Resolved: the steered handler now writes neither (section 11-12).
- Semantic of `data_142727AA0` (speed vs radius vs height).

## 11. Turning (body rotation)

The AI turns the body toward the desired heading; it never snaps:

- `sub_140799E00` HLIL 2856-2859 (the walk arm):
  `yaw (+0x210) += min(8*dt, 1) * wrap(desired - yaw)` - at most **8 rad/s**
  (458 deg/s, 0.133 rad per 60 fps frame): a 90 deg direction change takes
  about 0.196 s / 12 frames.
- HLIL 3118-3124 (the look-at/collision arm) uses **13 rad/s**.
- The desired heading while walking is the direction to the walk target
  (`+0x230/+0x238`): `arg6` from the `atan2` at HLIL 1694 / from the resolver
  output at HLIL 1553-1560.
- State 2 is the explicit turn state: entered with `+0x224 = 0`,
  `+0x228 = 1.8` (one 8-byte store `0x3fe6666600000000`, HLIL 1324), turns
  toward the *path point* `var_234/var_22c` (from `sub_140e18b90`, **not** the
  walk-target fields) and resumes state 1 at HLIL 1460-1462.
- `+0x214` is not a persistent yaw target: the AI overwrites it with the
  current yaw at entry (HLIL 24). The model builder then uses
  `(+0x210 - +0x214)` as the per-frame turn delta for the animation blend
  (HLIL 275-285), so a server that writes `+0x210/+0x214` fabricates deltas.

Consequence for server steering: write the walk target and state 1, never a
yaw. The AI turns at 8 rad/s while it walks.

## 12. Head and model inputs (why a steered snowman can lose its head)

- The drawn position is interpolated from `+0x1EC/+0x1F4` (current) and
  `+0x1F8/+0x200` (previous): HLIL 89-92. The interpolation assumes one frame
  of lag; a 10 Hz teleport that writes both pairs makes the motion stepped.
- The appearance bytes `+0x2DD..+0x2E1` select model variants (HLIL 2424-2428);
  `+0x2E2` is only read as the kind (`== 7`, `- 1 < 5`). Forcing kind 0 does not
  change a part variant.
- Look-at (`sub_1407902F0` + the blend at HLIL 3023-3159) reuses `+0x2E5` as an
  in-progress latch: during the 0.44 s blend the AI writes
  `+0x2E5 = (blend >= 1)` (HLIL 3125) while the selector requires
  `+0x2E5 != 0` to run (selector lines 13-16) - it oscillates while a player is
  in sight.
- The procedural parts take angles from `+0x174`, `+0x23C`, `+0x248`, `+0x258`,
  `+0x25C` and the yaw delta (HLIL 2510-2524, 275-285); a NaN or an extreme
  value in one of them collapses a part.
- The removed `M` handler wrote `+0x1EC/+0x1F4`, `+0x1F8/+0x200` and
  `+0x210/+0x214` ten times a second. The `W` handler writes none of them (only
  `+0x230/+0x234/+0x238`, `+0x224`, `+0x228`, `+0x2EC`).
- **Unverified:** which part disappears and at which field value - no in-game
  sampling was possible in this session (the dev server could not be
  restarted). The inference above is from the dataflow, not a reproduction.
