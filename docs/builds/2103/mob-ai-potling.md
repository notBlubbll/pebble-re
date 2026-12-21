# Potling (kind 15) - full client AI/pose extraction

> Derived from the 2103 exe (SHA-256 `3781888a...`). Overview of all kinds:
> `mob-ai-kinds.md`. Machine summary: `mob-ai-potling.json`. Raw excerpts:
> `.opencode-findings/2103/mob-ai-kinds/`.

The potling is mob kind **15** (`0x0F`). `paintling` (kind 26, `0x1A`) runs the
same pose function, so everything here also applies to it where noted.

## 1. Identity and dispatch chain

| step | table / target | evidence |
|---|---|---|
| name | `potling` | name getter `0x140B2F3F0`, jump table `0x142761E2C` |
| AI arm | `0x142767BAC[15]` -> `0x140B9818B` | `mobupdate_140b91810.hlil.c`, table at `0x140B9817B` |
| dimmob AI sub-arm | `0x142767B7C[0]` -> `0x140B95308` | `0x140B94C39` |
| shared dimmob AI | `0x140AD4CB0` (inside `0x140AD1C10`) | called from `0x140B981A9` |
| event arm | `0x142767E5C[15]` -> `0x140B9A8EF` | `0x140B9A8DF` |
| pose group | `0x142764EF8[15]` -> `0x140B61986` | `0x140B61879` |
| pose arm | `0x142764F64[15]` -> `0x140B61E43` | `0x140B61E33` |
| dimmob pose | `0x142764FD0[0]` -> `0x140B63252` -> `0x141603DD0` | `0x140B61E91`, call at `0x140B63294` |
| spawn init | mob spawner `0x140B8D950`, kind 15 branch | `spawner_140b8d950.c:94-146` |

The potling's own per-kind AI arm (`0x140B95308`,
`mobupdate_140b91810.hlil.c` disassembly `0x140B95308..0x140B9538B`) is a one-shot
effect emitter, not behaviour:

```text
0x140B95308  cmp byte ptr [rsi + 0x351], 0
0x140B9530F  jne 0x140b9196a                  ; already emitted
0x140B95315  mov byte ptr [rsi + 0x351], 1
0x140B9531C  movss xmm8, dword ptr [rsi + 0x1d8]
0x140B95325  mov rcx, rsi
0x140B95328  call 0x140b2f2a0                ; mob centre offset
...
0x140B95370  mov dword ptr [rax + rcx], 0x18  ; effect descriptor type 0x18
0x140B95377  movlps qword ptr [rax + rcx + 4], xmm6   ; x,y
0x140B9537C  movss dword ptr [rax + rcx + 0xc], xmm7  ; z
0x140B95382  mov byte ptr [rax + rcx + 0x10], bl     ; [rsi+0x359]
```

So the potling has **no bespoke movement/attack AI of its own** in the client;
all of it is the shared dimmob AI (`0x140AD1C10`) plus the shared per-mob update
(`0x140B91810`), parameterised by the record state.

## 2. Record fields the potling reads

Exact offsets; meanings inferred from use.

| offset | read in | meaning |
|---|---|---|
| `+0x200` | pose `:91`, `:101` | pose-flag timer feeding `bVar9` (for the potling `bVar9` stays true) |
| `+0x204` | pose `:85` | stun/lock timer (pose is skipped while > 0) |
| `+0x210` | pose `:118` | age in seconds (`+= dt`) |
| `+0x214` | pose `:130` | yaw (`* 5pi/8` for the arm swing) |
| `+0x218` | pose `:122`, `:124`, `:127` | scale input gated by state `5` / `1` |
| `+0x220` | pose `:101`, `:106` | squash amount |
| `+0x224` | pose `:272` | pitch (radians -> degrees) |
| `+0x30C` | pose `:97`, `:407` | unfold/charge amount, clamped `0..1` |
| `+0x334` | pose `:133` | per-mob random phase |
| `+0x338` | pose `:477` | id -> paintling size class |
| `+0x355` | pose `:115` | dimmob state (checked for `1, 5, 14, 15, 17`) |
| `+0x356` | pose `:86` | kind (`0x1A` = paintling branch) |
| `+0x359` | AI arm | byte copied into the effect descriptor |

## 3. Pose state machine (`0x141603DD0`, `src/dimmobs/potling.rs`)

Line numbers refer to `.opencode-findings/2103/mob-ai-kinds/potling_pose_141603dd0.c`.

Inputs: `param_3` = mob record, `param_4` = a `[f32]` look/target vector,
`param_5` = orientation, `param_6` = `dt` (60ths of a second), `param_8` = world.
`param_2` is a model-instance context: `+0x18` = part array, `+0x20` = part count,
`+0x28` = part stride `0x40`.

The function splits into three behaviours:

```
if +0x204 > 0:                      return          // stunned (:85)
kind   = +0x356
state  = +0x355
unfold = max(+0x30C, 0)                              // (:97)
if kind != paintling and +0x200 == 0 and kind == 0 and +0x220 > 0:
    s = min(+0x220/3, 1)
    q = (3 - +0x220) * ((1-s)*14*(1-s) + 2)
    bVar9 = frac(q) < 0.45                           // hurt pose flag (:101-109)
if unfold >= 1.0:                                   // (:110)
    pose_animation(..., &desc_142EDC168, bVar9)     // "potling_yelp"
    return
time = dt/60 + +0x210                               // (:118)
swing  = sin(time*31)                                // (:132)
wave   = sin(time*2.3 + +0x334)                      // (:133)
...
```

### 3a. Fold/unfold + walk branch (default)

The model parts are addressed by name and written in this order (names are
compared as packed little-endian dwords):

| part | name bytes | lines |
|---|---|---|
| `leg_l` | `0x5F67656C` / `l` | 148-165 |
| `leg_r` | `0x5F67656C` / `r` | 170-187 |
| `arm_l` | `0x5F6D7261` / `l` | 195-211 |
| `arm_r` | `0x5F6D7261` / `r` | 216-232 |
| `body` | `0x79646F62` | 237-261 |
| `head` | `0x64616568` | 267-299 |

Selected expressions (verbatim, `:line`):

```c
// s1 = +0x218 when state == 1, else 0        (:127-129)
// s5 = +0x218 when state == 5, else 0
// rest = 1 - s1 - s5                          (:139)
// walkWave = sin(time*31)                     (:132)
// wave     = sin(time*2.3 + +0x334)           (:133)
// armAngle = (+0x214) * 5pi/8                 (:130)
// leg_l  (:153, :159)
x = (s1*26.0 + s5*62.0) * sinYaw + unfold*-70.0;
z = unfold*2.2;
// leg_r  (:175)  mirrored:  unfold*-70.0 - (...) * sinYaw
// arm swing (:188)
sw = sin(2*armAngle) * 16.0 * s5;
// arm_l (:200, :205)
x = s1*-6.0 + (rest*-12.0 - (s5*168.0 + sw)) + unfold*20.0;
z = sin(2*armAngle)*4.0 + rest*-38.0 + sinYaw*-30.0*s1 + unfold*-40.0;
// body (:242, :247, :254)
x = s5*-24.0 + wave*3.0*rest;
z = f154 * (s1*13.0 + s5*7.0) + walkWave;
y = (s1*0.5 + s5*1.3) * abs(cos(2*armAngle)) + unfold*-2.4;
// head (:272-293)
pitch = clamp(+0x224 * 57.29578, -65.0, 65.0);        // radians -> degrees
y = sin(armAngle*0.25) * s5*22.0 + pitch;
x = rest*wave*5.0 + s5*14.0 + unfold*30.0;
z = unfold*-3.0;
``` The four part transforms are then blended with weight
`0.05` and submitted through `sub_140AC9AC0` (`:470`, `:550`) with the hurt flag
packed as `(u32)bVar9 << 0x16`.

### 3b. Yelp animation branch

When `unfold >= 1.0` the pose delegates to the animation helper
`sub_141605530` with the descriptor at `0x142EDC168` (`:111`). That descriptor
is a fixed struct beginning at `0x142EDC168`:

```text
142edc168  00 00 80 3f 00 00 80 3f 00 00 80 3f   f32 1.0, 1.0, 1.0
142edc174  "potling_yelp"                        name (len 11)
142edc180  c6 73 ed 42 01 00 00 00 53 00 00 00   f32 118.726?, u32 1, u32 83
142edc190  00 00 00 00 2e 00 00 00 3f 00 00 00   u32 0, u32 46, u32 63
```

(Field meaning inferred: scale, animation name, duration/loop/frame counts.)

### 3c. Paintling branch (kind 26)

For paintling (`:302`) the pose uses a different rest pose and, when state
`== 0x11`, blends an arm/leg wave by `sin((lookY*pi)/0.27)`:

```c
arm_l x = sin*24.0 + 126.0;  arm_l y = 13.0;  arm_l z = sin*0.8;   // (:315-318)
arm_r x = sin*-24.0 + 126.0; arm_r y = -13.0; arm_r z = sin*-0.8;  // (:346-349)
leg_r x = sin*-20.0 + 37.0;  leg_r z = sin*0.65 + 0.7;            // (:331-333)
leg_l x = sin*20.0 + 37.0;   leg_l z = sin*-0.65 + 0.7;           // (:362-364)
head x = 12.0;                                                    // (:380)
body z = cos(angle)*6.0;                                           // (:397)
```

The paintling's **size class** is picked from its id (`:473-485`):

```c
float size[3] = {0.62, 0.8, 1.05};
u = *(u8 *)((i64)size + ((id >> 3) & 3) - 0x24);   // bounds-checked index
if (2 < u) panic("src/dimmobs/potling.rs:38:5");
scale = size[u];
```

so `(id >> 3) & 3` in `0..2` selects small/medium/large (`3` would panic and is
never produced for a valid id).

Finally the yelp blend (`:551-567`) uses a smoothstep of `unfold` above `0.3`:

```c
u = clamp((unfold - 0.3) / 0.7, 0, 1);  u = u*u*(3 - 2*u);
s = sin(u*pi)*0.22 + 1.0;
blend = u * s;  inv = u / s;
sub_141605530(..., &{blend, inv, blend}, ...);
```

### 3d. Constant table

| constant | value | where | role |
|---|---:|---|---|
| `1.9634955` | `5pi/8` | `:130` | arm swing = yaw * 5pi/8 |
| `57.29578` | `180/pi` | `:272` | pitch radians -> degrees |
| `65.0` | | `:273-279` | head pitch clamp |
| `31.0`, `2.3` | | `:132-133` | walk / idle frequencies |
| `14.0`, `3.0`, `2.0`, `0.45` | | `:101-109` | squash curve and hurt threshold |
| `26.0`, `62.0`, `70.0`, `2.2` | | `:153-159` | leg offsets |
| `168.0`, `16.0`, `6.0`, `12.0`, `38.0`, `30.0`, `20.0`, `40.0` | | `:188-226` | arm offsets |
| `24.0`, `13.0`, `7.0`, `2.4` | | `:242-254` | body offsets |
| `22.0`, `5.0`, `14.0`, `30.0`, `3.0` | | `:282-293` | head offsets |
| `0.05` | | `:435`, `:446-467` | final blend weight |
| `0.984` | | `:435` | ease coefficient |
| `0.0625` | `1/16` | `:514-515` | pose scale |
| `0.27` | | `:305` | paintling wave period |
| `24.0`, `126.0`, `0.8`, `20.0`, `37.0`, `0.65`, `0.7` | | `:315-364` | paintling wave |
| `0.62`, `0.8`, `1.05` | | `:473-475` | paintling size classes |
| `0.3`, `0.7`, `0.22` | | `:551-565` | yelp blend |
| `pi` | `3.1415927` | `:305`, `:562` | |

## 4. Animation set (`src/dimmobs/potling.rs` model animations)

Found as data strings in `.rdata`:

| animation | VA |
|---|---|
| `potling_idle` | `0x142773F8C` |
| `potling_fold` | `0x142773F98` |
| `potling_yelp` | `0x142773FA4` (and `0x142EDC174` in the descriptor) |
| `potling_step` | `0x142773FB0` |
| `potling_unfold` | `0x142773FBC` |

These map naturally to the state machine: idle -> fold -> yelp -> step ->
unfold, driven by `+0x355` state and `+0x30C` unfold. (`paintling` has its own
model but shares the pose code.)

## 5. Spawn initialisation (mob spawner `0x140B8D950`)

For kind 15 (`spawner_140b8d950.c:94-146`):

```c
if (kind - 0xf < 10) {                       // kinds 15..24
  if (uStack_3e2 == 0xf) {                   // kind 15
    rx = rand(); ry = rand(); rz = rand();   // [0,1) from the spawn RNG
    block = sub_140ba8410(world, &{rx,ry,rz});
    if (block != 0 && *(char *)(sub_140bbc1c0(block) + 0x36) != 0) {
      ... position snapped to the block centre + 0.5
      uStack_3e3 = 0xe;                     // initial state 14
    }
  }
}
```

The spawn RNG is the deterministic container stream described in
`mob-ai-kinds.md` section 5. So a potling spawns on a valid block surface with
initial dimmob state `0x0E` and a position snapped to the block centre.

## 6. Portal-bank behaviour

The extracted client code has **no portal-specific potling AI**: the potling
runs the shared dimmob AI and the per-kind arm is only a one-shot effect. The
portal-bank policy is server-owned and implemented by our `hub_potlings` mod,
which documents the 2103 pins in `mods/znw/mods/hub_potlings/README.md`:

> "it scans the local mob vector for mob kind 15 (potling), removes only
> potlings whose y is not 65, keeps 10 per portal bank on the floor, caps the
> Hub at 20, spawns the shortfall through the game's real local mob spawner and
> renames every spawn to a deterministic id so all clients agree on which
> potling is which."

2103 pins from the same README: mob container `0x4C0`, Vec ptr `0x4D8`, len
`0x4E0`; marker table `0x142E3C5D8`; handler stub `0x143140038`.

## 7. Pseudocode (server-side potling)

```text
state (record +0x355)      : u8, 0..18
unfold (record +0x30C)     : f32, AI-driven, 0..1
hurt   (record +0x200)     : f32 timer
stun   (record +0x204)     : f32 timer
age    (record +0x210)     : f32 seconds

each 60 Hz tick (dt = 1/60 s):
    age += dt; hurt = max(hurt - dt, 0); stun = max(stun - dt, 0)
    if stun > 0: skip (no pose, no action)
    # shared dimmob AI decides target/heading/state/unfold
    # potling-specific: on first tick emit effect(type 0x18, pos = centre, byte +0x359)
    if unfold >= 1: play("potling_yelp")
    else:           procedural fold/walk pose (section 3a)
```

## 8. Confidence and gaps

**High**: the dispatch chain and every table address; the `0x360` record fields
listed; the pose function's constants and part names; the animation names and
their VAs; the spawn RNG and the potling spawn branch; the portal-bank policy
(as our own mod's spec).

**Inferred**: the meaning of each record field (from read/write context, not a
runtime trace); the `0x142EDC168` descriptor field layout; the mapping of
`+0x355` values to named states; the "initial state 14" reading of the spawner.

**Not extracted**: the full body of the shared dimmob AI (decompiler-hostile,
`0x140AD1C10`) and the numeric parameters of every other kind.
