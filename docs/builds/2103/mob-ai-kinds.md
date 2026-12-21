# Mob AI in the 2103 client - per-kind extraction

> Derived from the 2103 exe (SHA-256 `3781888a...`). Companion: `mob-ai-potling.md`
> (full potling state machine) and `mob-ai-potling.json`.
> This pass covers the per-kind AI; the shared steering framework, the snowfolk
> NPC actor and the `mob_frame` steering fields are covered by a parallel pass
> and are only referenced here.

The mobs are simulated **client-side**: the client that owns the realm's mob
simulation computes the AI and the server relays its `mob_frame` (the wire code
lives in `src/multiplayer/mobs_wire.rs`). Everything below is
therefore the authority a server-side simulator would have to reproduce.

## 1. The update pipeline

| role | 2103 VA | size | evidence |
|---|---|---:|---|
| mob update driver | `0x140B732D0` | `0x8B0` | `src/dimmobs/traits.rs:65`; iterates the `0x360` mob records, distance-culls, compacts dead ones |
| per-mob update (AI + animation) | `0x140B91810` | `0xA460` | `src/mawkin.rs:251..517`, `src/monsters.rs:2661`, `src/world.rs:366` |
| shared dimmob AI | `0x140AD1C10` | `0xB940` | `src/dimmobs/crawl.rs:642,668`, `src/dimmobs/lurker.rs:359`; called from `0x140B9818B` as `0x140AD4CB0` |
| per-kind pose dispatcher | `0x140B615F0` | `0xCD40` | `src/blocks.rs`, `src/dimmobs/crawl.rs`, `src/dimmobs/fish.rs`, `src/monsters.rs` |
| per-kind pose fns | see section 4 | | `src/dimmobs/*.rs` panic lines |
| mob damage core | `0x140B99C50` | `0x119F` | `docs/builds/2103/entities.md` |
| melee sweep / hit | `0x140B5F660` | `0xFE0` | `src/monster_share.rs:551`, `src/monsters.rs:2018`; calls the damage core |
| mob spawner | `0x140B8D950` | `0xB8C` | `docs/builds/2103/mob-spawn.md` |

Driver (`0x140B732D0`), decompiled excerpt
(`.opencode-findings/2103/mob-ai-kinds/` does not carry it; Tarnish dump
`sub_140b732d0`):

```c
*(undef4 *)(param_1 + 0x2d4) = 1;              // container: simulate this realm
*(undef4 *)(param_1 + 0x248) = 0xffffffff;     // no forced mob
...
if (fVar24*fVar24 + fVar25*fVar25 + fVar21*fVar21 <= param_4*param_4)  // in range
    ... sub_140b91810(param_1, param_2, param_3, iVar14, param_6);     // per-mob tick
...
*(f32 *)(iVar14 + 0x340) = fVar21;              // audio attenuation (see RNG below)
...
sub_140b6e330(param_2, iVar17, uVar13);         // post pass
```

Dead mobs are recognised by `+0x353 != 0` and are compacted out of the
container (`sub_1426443d0` memmove by `0x360`, free via `sub_140618ca0`).

## 2. Mob record state fields (0x360 record)

The `0x360` record layout is in `docs/builds/2103/entities.md` for the identity
fields. This pass adds the AI/animation fields, all *inferred* from how they are
read and written (the offsets themselves are exact):

| offset | written by | read by | inferred meaning |
|---|---|---|---|
| `+0x1C4` | AI (`0x140B9A...`) | AI | current target entity id |
| `+0x1D0/1D4/1D8` | AI | pose | position x/y/z |
| `+0x1E0/1E8/1EC/1F0` | AI | pose | model bob offsets |
| `+0x1F4` | AI (`atan2f`) | pose | facing angle |
| `+0x200` | driver tick | pose, AI | hurt/flash timer (decays, clamped at 0) |
| `+0x204` | AI | pose, AI | stun / action-lock timer |
| `+0x208` | AI | AI | state timer (reset on state change) |
| `+0x20C` | AI | pose, AI | action timer (set to `0.24f`/`0.34f` on an attack) |
| `+0x210` | AI | pose | age in seconds (`+= dt`) |
| `+0x214` | AI | pose | yaw |
| `+0x218` | AI | pose | squash/scale input |
| `+0x220` | AI | pose | squash amount (init `-1.0f`) |
| `+0x224` | AI | pose | pitch (radians) |
| `+0x328`, `+0x348` | AI | AI | extra timers |
| `+0x334` | spawn/AI | pose | per-mob random phase |
| `+0x340` | driver | audio | audio gain |
| `+0x351` | per-kind arm | AI | one-shot latch |
| `+0x353` | damage/death | driver | dead flag (compacted when set) |
| `+0x355` | AI | AI, pose | **dimmob state** (0..0x12), not a static type |
| `+0x356` | spawn | everywhere | mob kind |

`+0x355` is a runtime state variable, not a static "variant": the AI writes it
(`*(rsi + 0x355) = 0`, `= 2`, ...) and the pose functions switch on it. It is the
closest thing the client has to a per-mob AI state enum.

## 3. The 27-kind dispatch tables

The per-kind logic is not 27 separate functions. It is a handful of jump tables
inside the two big update functions, indexed by kind (and by `+0x355` state).
All are relative `int32` offset tables (`movsxd rX, [table + idx*4]; add rX,
table; jmp rX`). Full decode: `.opencode-findings/2103/mob-ai-kinds/dispatch_tables.txt`.

| table | VA | index | entries | where used |
|---|---|---:|---:|---|
| pose group | `0x142764EF8` | kind | 27 | `0x140B61879` in `0x140B615F0` |
| pose arm | `0x142764F64` | kind | 27 | `0x140B61E33` |
| dimmob pose | `0x142764FD0` | kind-15 | 12 | `0x140B61E91` |
| AI arm | `0x142767BAC` | kind | 27 | `0x140B9817B` in `0x140B91810` |
| AI dimmob sub-arm | `0x142767B7C` | kind-15 | 12 | `0x140B94C39` |
| AI event arm | `0x142767E5C` | kind | 27 | `0x140B9A8DF` |
| state arm | `0x142767C18` | `+0x355` | 19 | `0x140B926FC` |

## 4. The 27 kinds

`kind -> name` is from the name getter `0x140B2F3F0` (jump table
`0x142761E2C`, `docs/builds/2103/entities.md`). "AI arm" is
`0x142767BAC[kind]` inside `0x140B91810`; "pose" is
`0x142764EF8[kind]` and, for kinds 15..26, `0x142764FD0[kind-15]` inside
`0x140B615F0`.

| id | name | AI arm | pose group | dimmob pose | behaviour (evidence) |
|---:|---|---|---|---|---|
| 0 | sneak_bomb | `0x140B99845` | `0x140B61A40` | - | sneak family (shared pose group with 1-3, 8) |
| 1 | sneak_stone | `0x140B99862` | `0x140B61A40` | - | AI has a `kind == 1` special case (`0x140B963B8`); spawner `case 1` |
| 2 | sneak_redshell | `0x140B996EB` | `0x140B61A40` | - | shell projectile |
| 3 | sneak_greenshell | `0x140B996EB` | `0x140B61A40` | - | shell projectile |
| 4 | jelly | `0x140B98F19` | `0x140B6DE29` | - | jelly family (shared arm 4-7) |
| 5 | fire_jelly | `0x140B98F19` | `0x140B6DE29` | - | jelly family |
| 6 | water_jelly | `0x140B98F19` | `0x140B6DE29` | - | jelly family |
| 7 | gold_jelly | `0x140B98F19` | `0x140B6DE29` | - | AI has a `kind == 7` special case (`0x140B9A250`) |
| 8 | sneak_chest | `0x140B998EA` | `0x140B61A40` | - | mimic chest; spawner `case 8` |
| 9 | ghost | `0x140B9988C` | `0x140B61968` | - | floats |
| 10 | lava_monster | `0x140B99828` | `0x140B61968` | - | shares ghost pose group |
| 11 | skull | `0x140B998CB` | `0x140B6DE29` | - | "skull winds up at age ..." string |
| 12 | fire_bat | `0x140B996C9` | `0x140B6DE29` | - | flying |
| 13 | potted_bitebloom | `0x140B998A6` | `0x140B61974` | - | rooted plant |
| 14 | bitebloom | `0x140B9980B` | `0x140B61974` | - | rooted plant |
| 15 | potling | `0x140B9818B` | `0x140B61986` | `0x140B63252` -> `0x141603DD0` | see `mob-ai-potling.md` |
| 16 | angler | `0x140B9818B` | `0x140B61986` | `0x140B61EA1` | fish: `angler_swish/gape/bite/snap/idle/alert` |
| 17 | angler_pup | `0x140B9818B` | `0x140B61986` | `0x140B61EA1` | fish: `angler_pup_idle/peep/squeal` |
| 18 | flying_fish | `0x140B9818B` | `0x140B61986` | `0x140B61EA1` | fish: `flyfish_leap/flutter/nip/plop/flop` |
| 19 | peeper | `0x140B94FDE` | `0x140B61986` | `0x140B63206` | `peeper_step/rise/watch/lash/idle/alert/death` |
| 20 | bounder | `0x140B94FDE` | `0x140B61986` | `0x140B63206` | `bounder_spring/land/idle/alert/death` |
| 21 | thornback | `0x140B94C64` | `0x140B61986` | `0x140B62FD7` | `thornback_gather/prick/slam/land/step/bite/alert/idle/death` |
| 22 | lurker | `0x140B95460` | `0x140B61986` | `0x140B64743` -> `0x1416017A0` | `lurker_moan/vanish/step/scream/grab/drag/breath/stab` |
| 23 | spiderling | `0x140B94C64` | `0x140B61986` | `0x140B62FD7` | `spider_leap/idle/alert/step/death/bite` |
| 24 | gazer | `0x140B956F8` | `0x140B61986` | `0x140B64781` -> `0x141600100` | `gazer_gather/launch/splat/idle/alert/death` |
| 25 | bat | `0x140B996C9` | `0x140B6DE29` | `0x140B6D010` (no-op) | flying, no dedicated pose |
| 26 | paintling | `0x140B9818B` | `0x140B61986` | `0x140B63252` -> `0x141603DD0` | shares the potling pose/state machine |

The animation-name strings are data in `.rdata` at `0x142773D00..0x142773FC8`
(e.g. `potling_idle` `0x142773F8C`, `gazer_launch` `0x142773F75`,
`peeper_lash` `0x142773D12`, `lurker_grab` `0x142775A00`); they are the
strongest per-kind behaviour evidence short of a runtime trace.

### Per-kind notes

- **potling (15) / paintling (26)** - the only kinds with a fully extracted
  per-kind pose function (`0x141603DD0`, `src/dimmobs/potling.rs`), shared by
  both. The potling per-kind AI arm (`0x140B95308`) only emits a one-shot effect
  descriptor (type `0x18`) at the mob centre plus an offset; the actual AI is
  the shared dimmob AI. Full write-up: `mob-ai-potling.md`.
- **lurker (22)** - per-kind pose `0x1416017A0` (`src/dimmobs/lurker.rs:423..477`).
  The AI has a dedicated special case everywhere it checks
  `kind == 0x16 && state == 0x12` (e.g. `mobupdate_140b91810.hlil.c:3286`,
  `:3301`), i.e. the lurker's ambush state is special-cased in the shared AI.
- **gazer (24)** - per-kind pose `0x141600100` (`src/dimmobs/gazer.rs:289..346`).
  It reads `+0x210` (age), `+0x204`, `+0x1D4`, `+0x1E8`, `+0x1E0`, `+0x1EC`,
  `+0x1F0`, `+0x2C0`, `+0x224`, `+0x23C`, `+0x238`, `+0x334`, `+0x308`,
  `+0x30C`, `+0x32C`, `+0x340`, `+0x200`, `+0x220`, `+0x356` and converts
  radians to degrees with `57.29578`, with animation frequencies `1.3`
  (`0x3FA66666`) and `0.6` (`0x3F19999A`) and a `1.5 * 0.0625` scale.
- **kin** - `0x1415FD870` (`src/dimmobs/kin.rs:481..589`) is a shared skeleton
  helper; the potling pose calls it (`0x140B63248`) before `0x141603DD0`.
- **fish group (16-18)** - one shared pose arm `0x140B61EA1`; behaviours from the
  animation names (leap/flutter/nip for the flying fish, gape/bite/snap for the
  angler).
- **peeper/bounder (19-20)** share pose `0x140B63206`; **thornback/spiderling
  (21,23)** share `0x140B62FD7`.
- **bat (25)** has no dedicated pose arm (`0x142764FD0[10]` -> `0x140B6D010`,
  the common tail) and shares the fire_bat AI arm (`0x140B996C9`).
- **kinds 0-14** - the AI arms are the ones in the table above; this pass did
  not decode their bodies.

## 5. Determinism and RNG

Two independent deterministic PRNGs drive the mobs; no entropy source was seen.

1. **Spawn RNG** (mob spawner `0x140B8D950`, state at `container+0x2C0`,
   decompiled `spawner_140b8d950.c:75-78`):

   ```c
   uVar5 = *(i32 *)(param_1 + 0x2c0) * -0x61c8864f ^ 0x965a172b;
   uVar5 = (uVar5 >> 0xf ^ uVar5) * 0x2c1b3c6d;
   uVar5 = uVar5 >> 0xc ^ uVar5;
   *(u32 *)(param_1 + 0x2c0) = uVar5;
   ```

   `-0x61c8864f` is `0x9E3779B1` (golden-ratio odd constant), so this is a
   PCG/xorshift-multiply stream seeded from the container. It feeds
   `sub_140b2e870(record, kind, pos, seed)` and the random spawn positions.

2. **Dimmob AI RNG** (`0x140AD1C10`, HLIL
   `dimmobupdate_140ad1c10.hlil.c:17-58`): a 64-bit wyhash-style mix

   ```c
   rdx:rax = mulu.dp.q(seed ^ 0x8bb84b93962eacc9, seed);
   f = float(hi ^ lo >> 1) * 2^-63;        // uniform [0,1)
   seed -= 0xD2CA72335593875B;             // -0x2d358dccaa6c78a5
   ```

   seeded from `arg1[2]` (`0x5eed` on the first call), and turned into a random
   heading `* 2pi` and radius `[8, 28)` per mob. Deterministic per mob and tick.

3. **Audio variation** (`0x140B732D0`): `id * 0x9e3779b9 ^ 0xab6e0862`, xorshift
   15, `* 0x2c1b3c6d`, xorshift 12, `% 0x24 / 100 + 0.85` - a deterministic
   per-mob gain multiplier, not AI.

## 6. Tick / delta time

The per-mob update receives one `dt` (in 60ths of a second). In the potling pose
it is accumulated as `dt/60 + +0x210` (`potling_pose_141603dd0.c:118`), and the
timers `+0x200`, `+0x20C`, `+0x328`, `+0x348` are decremented by the same value
(HLIL `mobupdate_140b91810.hlil.c` near the top: `max(x - dt, 0)`). So the mob
simulation is a fixed **60 Hz tick**; `dt` is one tick unless the client
accumulates a different step.

## 7. Render vs AI - what a server-side simulator must compute

**AI-owned state** (must be simulated): position `+0x1D0`, yaw `+0x214`, pitch
`+0x224`, state `+0x355`, target `+0x1C4`, timers `+0x200/+0x204/+0x208/+0x20C/
+0x328/+0x348`, action progress `+0x30C`, squash `+0x220`, scale `+0x218`,
random phase `+0x334`, dead flag `+0x353`.

**Purely client-rendered** (followers derive, server never needs it): every
model-part transform in the pose functions, the animation-name selection
(`potling_idle/fold/yelp/step/unfold`, ...), the particle/effect descriptors
(type `0x18` etc.) emitted by the per-kind arms, and the audio gain `+0x340`.
The pose functions are pure readers of the record (they write only local stack
and call the pose submit `sub_140AC9AC0` / animation helper `sub_141605530`), so
they can be dropped from a simulator.

## 8. Open items

- The bodies of `0x140B91810` and `0x140AD1C10` are not fully decoded: both are
  decompiler-hostile (Tarnish and Ghidra failed on `0x140B91810`; only Binary
  Ninja produced HLIL, and parts of it are mangled). A per-state walk of
  `+0x355` through the HLIL is the next step.
- Only `+0x355` states `1, 5, 14, 15, 17` are visibly special in the potling
  pose; the full state enum (0..18) is not named.
- The `kind == 0x16 && state == 0x12` lurker special case is the only
  kind-specific branch decoded by name so far.
- `src/multiplayer/mobs_wire.rs` (the `mob_frame` serialiser) is not yet
  located; its field list would give the exact state the server must carry.
