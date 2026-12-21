# Entities / mob tables - build 2103 re-derivation

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21.

Target: `Pebble.exe (build 2103 install)`,
SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
54,910,976 bytes, image base `0x140000000`, PE timestamp 2026-12-21 09:28:37 UTC.
Baseline: build 2001 (`25bc1854...`, 54,460,928 bytes), docs
`docs/builds/2001/entities.md`.

Method: the 2001 tables were decoded as exact `(u64 ptr, u64 len)` record runs,
then each full sequence (43 / 9 / 159 / 12 strings, in order) was searched for as
a consecutive record run in 2103 - a match therefore proves every entry is
unchanged and gives the new table VA. Code facts come from capstone
disassembly at the 2001 anchor and its 2103 counterpart located by
instruction-shape LCS matching (`.pdata` bounds, mnemonic + operand kinds, all
registers/immediates erased). All VAs are preferred-base VAs
(`RVA = VA - 0x140000000`).

2103 `.rdata` is `VA 0x1426df000 / file 0x26dd800`, so
`VA = file_offset + 0x140001800` (`RVA = file + 0x1800`).

---

## 1. 2001 -> 2103 diff

### Mob kinds / names / variants
- **Mob-kind enum unchanged**: still 27 kinds `0..26` with the *same names in the
  same order* (`0 sneak_bomb ... 26 paintling`), plus the kind-8 `sneak_chest`
  special case. No kind was added, removed or renamed.
- The name getter **moved**: 2001 `0x140A481F0` -> 2103 **`0x140B2F3F0`**.
- The 27-entry jump table **moved**: 2001 `0x1426F095C` -> 2103 **`0x142761E2C`**.
- The `cloud_jelly` override kept: `byte [record+0x34D] != 0` -> `cloud_jelly`
  (len `0xB`).
- `mawkin` override kept: `qword [record+0x108] != 0 -> "mawkin"` (len 6).
- `sneak_chest` special case kept: `kind == 8 && dword [record+0xC8] != 0`.

Evidence: 2103 getter `0x140B2F3F0` (reached from `sub_140b2e670`, the
compiler merged it into the preceding function - it has no own `.pdata` entry):

```text
0x140b2f3f0  mov edx, 0xb
0x140b2f3f5  cmp byte ptr [rcx + 0x34d], 0
0x140b2f3fc  je 0x140b2f406
0x140b2f3fe  lea rax, [rip + 0x1c450ab]          ; 0x1427744B0 "cloud_jelly"
0x140b2f405  ret
0x140b2f406  cmp qword ptr [rcx + 0x108], 0
0x140b2f40e  je 0x140b2f41d
0x140b2f410  lea rax, [rip + 0x1c44611]          ; 0x142773A28 "mawkin"
0x140b2f417  mov edx, 6
0x140b2f41c  ret
0x140b2f41d  movzx eax, byte ptr [rcx + 0x356]
0x140b2f424  cmp eax, 8
0x140b2f427  jne 0x140b2f43a
0x140b2f429  cmp dword ptr [rcx + 0xc8], 0
0x140b2f430  je 0x140b2f43a
0x140b2f432  lea rax, [rip + 0x1c445e0]          ; 0x142773A19 "sneak_chest"
0x140b2f439  ret
0x140b2f43a  mov ecx, eax
0x140b2f43c  lea r8, [rip + 0x1c329e9]           ; jump table 0x142761E2C
0x140b2f443  movsxd rcx, dword ptr [r8 + rcx*4]
0x140b2f447  add rcx, r8
0x140b2f44a  jmp rcx
```

Every arm of the 2103 jump table was decoded and yields the same kind -> name
mapping as 2001 (arms with `lea rax; ret` inherit the hoisted `edx = 0xb`, which is
correct for both `sneak_stone` and `water_jelly`).

### Death causes
- **Unchanged**: 43 entries, same names, same order (`dwarf` still index 3).
  Table moved from `0x1427029C8` to **`0x142786F28`**.

### Model keys
- **Unchanged**: 159 entries, same names and order, including index 89
  `stone_knight`. Table moved from `0x14273AD60` to **`0x142777810`**.

### Mob rules
- **Unchanged**: 9 fields, same names and order
  (`only hostile_pigs pose winged quiet_arrival solitary reverse_walkers sunlit_hoppers big_jelly`).
  Table moved from `0x142E59468` to **`0x142ED4168`**.

### Multiplayer command table
- **Unchanged**: 12 entries, same order
  (`/help /leaderboard /friends /home /list /msg /r /tpa /tpaccept /mute /unmute /clearchat`).
  Table moved from `0x14276E3F0` to **`0x14272E918`**.

### Entity source modules (2103 Rust source map, panic `Location` files only)
- Added: `src/fairy.rs`, `src/multiplayer/home_visit.rs`,
  `src/multiplayer/online_works.rs`, `src/multiplayer/portal_use.rs`,
  `src/render/vis.rs`, `src/shellboat/hull.rs`, `src/woods.rs`.
- Removed: `src/controller/prompts.rs`, `src/dim_particles.rs`, `src/dims/hub.rs`,
  `src/dims/lab/basins.rs`, `src/dims/world_rules.rs`, `src/dungeon/draw.rs`,
  `src/gear_plan.rs`, `src/multiplayer/shared_cauldrons.rs`, `src/sky_garden.rs`.
- A file with no panic site is invisible to this diff, so "added/removed" means
  "gained/lost its first Location record", not necessarily that the file is new.

---

## 2. Complete 2103 tables

### Mob kinds 0..26 (getter `0x140B2F3F0`, jump table `0x142761E2C`)
Identical to 2001:

```text
0 sneak_bomb
1 sneak_stone
2 sneak_redshell
3 sneak_greenshell
4 jelly
5 fire_jelly
6 water_jelly
7 gold_jelly
8 sneak sneak_chest
9 ghost
10 lava_monster
11 skull
12 fire_bat
13 potted_bitebloom
14 bitebloom
15 potling
16 angler
17 angler_pup
18 flying_fish
19 peeper
20 bounder
21 thornback
22 lurker
23 spiderling
24 gazer
25 bat
26 paintling
```

Special branches in 2103 (entry `0x140B2F3F0`, same as 2001):
- `byte [rec+0x34D] != 0` -> `cloud_jelly` (len 11)
- `qword [rec+0x108] != 0` -> `mawkin` (len 6)
- `kind == 8 && dword [rec+0xC8] != 0` -> `sneak_chest` (len 11)

Generic kinds 15..24 and 26 use the length array at `0x14277D8A0`
(`[7,6,10,11,6,7,9,6,10,5,6,9]`) and the pointer array at `0x14277D8B0`
(potling angler angler_pup flying_fish peeper bounder thornback lurker
spiderling gazer lurker paintling).

### Death causes (43, `0x142786F28`)
Unchanged from 2001:

```text
pig skeleton red_skeleton dwarf goblin goblin_mage boomkeg bumper spikeback shellback
jelly fire_jelly water_jelly mimic ghost lava_monster skull fire_bat pot_snapper
snapper angler flying_fish peeper bounder thornback spiderling lurker gazer
stone_guardian projectile fall void fire lava drowning poison cactus spikes
lightning explosion water_curse bat unknown
```

### Model keys
Count **159** at `0x142777810`, all names identical to the 2001 list.

### Mob rules (9, `0x142ED4168`)

```text
only hostile_pigs pose winged quiet_arrival solitary reverse_walkers sunlit_hoppers big_jelly
```

### Multiplayer command table (12, `0x14272E918`)

```text
/help /leaderboard /friends /home /list /msg /r /tpa /tpaccept /mute /unmute /clearchat
```

### 2103 table VAs (preferred base 0x140000000)

| table | 2001 VA | 2103 VA | RVA |
|---|---|---:|---:|
| mob-kind getter entry | `0x140A481F0` | `0x140B2F3F0` | `0xB2F3F0` |
| mob-kind jump table | `0x1426F095C` | `0x142761E2C` | `0x2761E2C` |
| mob-kind generic lengths | `0x142711570` | `0x14277D8A0` | `0x277D8A0` |
| mob-kind generic pointers | `0x142711580` | `0x14277D8B0` | `0x277D8B0` |
| death_cause | `0x1427029C8` | `0x142786F28` | `0x2786F28` |
| model_keys | `0x14273AD60` | `0x142777810` | `0x2777810` |
| mob_rules | `0x142E59468` | `0x142ED4168` | `0x2ED4168` |
| multiplayer | `0x14276E3F0` | `0x14272E918` | `0x272E918` |
| mob spawner | `0x140ABBF00` | `0x140B8D950` | `0xB8D950` |
| mob damage core | `0x140AC82F0` | `0x140B99C50` | `0xB99C50` |
| critter spawner | `0x140A889A0` | `0x140B57440` | `0xB57440` |

Cross-checks: the jump table is the code's own `lea r8,[rip+...]` target
(`0x140B2F43C` + `0x1C329E9` = `0x142761E2C`); the spawner was reached both from
the call site (section 3) and independently by instruction-shape LCS
(ratio `0.847` against the next candidate's `0.324`).

---

## 3. Client struct offsets and functions

| item | 2001 | 2103 | how verified |
|---|---|---|---|
| mob record size | `0x360` | **`0x360`** | `0x140B99C9D imul rsi, rdx, 0x360` in the damage core (2001 `0x140AC833D`); `0x14013D86D imul r14, rax, 0x360` at the spawn call site |
| kind byte | `+0x356` | **`+0x356`** | getter `0x140B2F41D movzx eax, byte ptr [rcx + 0x356]` |
| variant/type byte | `+0x355` | **`+0x355`** | damage core `0x140B99CA8 movzx r14d, byte ptr [rsi + 0x355]` |
| sneak-chest discriminant | `+0xC8` | **`+0xC8`** | getter `cmp dword ptr [rcx + 0xC8], 0` |
| cloud-jelly discriminant | `+0x34D` | **`+0x34D`** | getter `0x140B2F3F5 cmp byte ptr [rcx + 0x34d], 0` |
| mawkin pointer | `+0x108` | **`+0x108`** | getter `0x140B2F406`; damage core `0x140B99CBA mov rax, [rsi + 0x108]` |
| position x/y/z | `+0x1D0/+0x1D4/+0x1D8` | **`+0x1D0/+0x1D4/+0x1D8`** | `0x14013D899 mov eax, [rdi + r14 + 0x1d8]` after the spawn; damage core `0x140B99Cxx` aligned pairs |
| id (u32) | `+0x338` | **`+0x338`** | `0x14013D891 mov ebx, [rdi + r14 + 0x338]` |
| health | `+0x1FC` | **`+0x1FC`** | `0x140B9A2CA mov eax, [rsi + 0x1fc]` (2001 `0x140AC896A`, same +0x67A inside the function) |
| mob container (client) | `client+0x4C0` | **`client+0x4C0`** | `0x14013D801 lea rcx, [rsi + 0x4c0]`; Vec `+0x10/+0x18/+0x20` read as `[rsi+0x4d8]`/`[rsi+0x4e0]` right after the call |
| mob registry (arg 2) | `client+0xFBF0` | **`client+0xF820`** (-0x3D0) | `0x14013D83F lea rdx, [rsi + 0xf820]` |
| container hash seed | `container+0x2C0` | **`container+0x2C0`** | spawner prologue `0x140B8D98D imul eax, [rcx + 0x2c0], 0x9e3779b1` (identical to 2001 `0x140ABBF3D`) |
| critter manager (client) | `client+0x18AB8` | **`client+0x186E8`** (-0x3D0) | 2001 `lea rcx,[rsi+0x18ab8]` at 50 call sites; 2103 `0x14013D50E lea rcx, [rsi + 0x186e8]` |
| critter Vec (manager) | `+0x18/+0x20/+0x28` | **`+0x18/+0x20/+0x28`** | spawner `0x140B57CBA cmp rax,[rsi+0x18]` / `0x140B57D60 mov r9,[rsi+0x20]` / `0x140B5827C mov [rsi+0x28],rcx` |
| critter state byte / next id / counter | `+0x44B/+0x44C/+0x3C8` | **`+0x44B/+0x44C/+0x3C8`** | `0x140B575D6 movzx eax,[rsi+0x44b]`, `0x140B574B1 mov edi,[rcx+0x44c]`, `0x140B57665 mov r9,[rsi+0x3c8]` |
| critter record size | `0x408` | **`0x408`** | append `0x140B57D67 shl rcx, 0xa; lea rcx, [rcx + rax*8]` (2001 `0x140A892C7`) |
| NPC actor vector (cap/ptr/len) | `+0x18C38/+0x18C40/+0x18C48` | **`+0x18868/+0x18870/+0x18878`** (-0x3D0) | displacement site counts 37/69/73 in both images |
| actor record stride | `0x2F0` | **`0x2F0`** | `0x1407988E4 imul r8, [rdx+0x10], 0x2f0` (2001 `0x140A52334`); vector `[v+8]` ptr / `[v+0x10]` len unchanged |
| actor speech routine | `0x140A51E50` | **`0x140797430`** | shape LCS `0.990`, size x0.99 |
| roster vector (cap/ptr/len) | `+0xB728/+0xB730/+0xB738` | **`+0xB668/+0xB670/+0xB678`** (-0xC0) | `src/multiplayer/test_realm.rs:148` port: 2001 `[param_1+0xb728]` vs 2103 `[param_1+0xb668]` |
| roster record size | `0x50` | **`0x50`** | same function `... * 0x50, 8` argument to `sub_141ae7e40` (2001 `sub_141aa4430`) |
| snowfolk vector (cap/ptr/len) | `+0x16830/+0x16838/+0x16840` | **`+0x16460/+0x16468/+0x16470`** (-0x3D0) | `src/shopview.rs:254` port: 2001 `[param_1+0x16838]`/`[param_1+0x16840]` vs 2103 `[param_1+0x16468]`/`[param_1+0x16470]`; snowfolk record stride `0x90` in both |
| player position | `+0x19D9C` (x) | **`+0x19D3C`** (-0x60) | `0x1403FFE82 movups xmm6, [rcx + 0x19d40]`, `0x1403FFE89 movss xmm7, [rcx + 0x19d44]` (2001 `0x1403F6122` `[rcx+0x19da0]`, `0x1403F6129` `[rcx+0x19da4]`) |
| connection handle | `+0x6B08` | **`+0x6A48`** (-0xC0, inferred) | 24 `lea rcx,[reg+0x6b08]` sites in 2001 and 24 `lea rcx,[reg+0x6a48]` in 2103; no direct quote at a sender call |
| pose latch | `+0xC68A` | **`+0xC69A`** (+0x10) | `0x1403EA70B mov byte ptr [rax + 0xc69a], 1` (2001 `0x1403DF737 mov byte ptr [rax + 0xc68a], 1`) |
| DeathOrigin record | `+0x19648` | **`+0x195E8`** (-0x60) | all 8 fields present at -0x60: `0x195e8 0x195f0 0x195f4 0x195f8 0x19600 0x19604 0x19608 0x1960c` |

Notes:
- The deltas are **not uniform** across the client struct: `-0xC0` in the
  `0x5xxx-0xBxxx` region (`0x6020->0x5f60`, `0x5c48->0x5b88`, `0x5f68->0x5ea8`,
  `0xa7b5->0xa6f5`, `0xb728->0xb668`), `-0x60` in the `0x19xxx` region
  (`0x19D9C->0x19D3C`, `0x19648->0x195E8`), `-0x3D0` in the `0x18xxx` region
  (`0x18AB8->0x186E8`, `0x18C38->0x18868`, `0x16838->0x16468`,
  `0xFBF0->0xF820`), and `+0x10` for the pose latch. Do not apply a single delta.
- The mob record itself did **not** change: every checkable field (size, kind,
  variant, mawkin, sneak-chest, cloud-jelly, id, health, position) is identical
  in 2001 and 2103, and the damage core's instruction shapes are `1.000` LCS.

---

## 4. Relocation table (2001 -> 2103)

| function | 2001 VA | 2103 VA | size 2001 / 2103 | confidence | evidence |
|---|---|---:|---|---|---|
| mob-kind name getter | `0x140A481F0` | `0x140B2F3F0` | inlined / inlined | high | identical special branches + jump-table dispatch |
| mob-kind jump table | `0x1426F095C` | `0x142761E2C` | 27 dwords | high | `lea r8,[rip+0x1C329E9]` |
| mob spawner | `0x140ABBF00` | `0x140B8D950` | `0xC7D / 0xB8C` | high | call site + byte-identical prologue + LCS `0.847` |
| mob damage core | `0x140AC82F0` | `0x140B99C50` | `0x119F / 0x119F` | high | LCS `1.000`, identical prologue and field offsets |
| critter spawner | `0x140A889A0` | `0x140B57440` | `0xEAC / 0xEAC` | high | LCS `1.000`, same manager offsets, same append stride |
| message sender | `0x140FC7220` | `0x1407A1AF0` | `0x1BC / 0x1BC` | high | LCS `1.000`, identical arm switch lists |
| damage/death | `0x140300760` | `0x1403079B0` | `0x4051 / 0x4038` | high | LCS `0.997`, same DeathOrigin record -0x60 |
| actor speech | `0x140A51E50` | `0x140797430` | `0x4DC / 0x4CC` | high | LCS `0.990` |
| entities mega-function (pose dispatch) | `0x1403C6E40` | `0x1403CF4C0` | `0x2F0A4 / 0x30783` | medium | contains the PBMOTN v4 magic compare and the pose latch |
| PBMOTN v4 handler | `0x1403DF737` | `0x1403EA70B` | - | high | magic `0x50424d4f544e0004`, latch write |
| pose builder (small) | `0x1403F5EF0` | `0x1403FFC50` | `0x3A0 / 0x3A0` | high | same size, latch read at `0x1403FFE9D` |
| shopview/roster function | `0x1400F64E0` | `0x1400F6300` | `0x1226 / 0x12B6` | high | same source name, all fields at a constant delta |
| roster save/restore (`test_realm.rs:148`) | `0x1401A0130` | `0x1401A35B0` | `0x20AF / 0x20C9` | high | same source line, identical roster Vec swap |

---

## 5. Confidence and gaps

**High confidence**: the 27 mob kinds, 43 death causes, 159 model keys,
9 mob rules and 12 multiplayer commands are all unchanged, and their 2103 VAs
are exact; the mob record layout `0x360` with the field offsets above; the
critter manager `client+0x186E8` and its `0x408` record; the pose latch
`+0xC69A`; DeathOrigin `+0x195E8`; roster `+0xB668`; snowfolk vector `+0x16460`.

**Medium**: actor vector `+0x18868` (displacement-count match, not decompiled in
context); connection handle `+0x6A48` (24-vs-24 `lea` count, no call-site quote);
the `-0x3D0` snowfolk cap `+0x16460` (cap read is not in the decompiled text; the
ptr/len are direct).

**Unknown / not relocated**: the mob record destructor and the NPC actor
constructor. The realm discriminant is NOT unknown: it is `client+0x6D00`
(2001 `+0x6DC0`, `-0xC0`), settled from the same instruction blocks that carry
it - `cmp dword [rbx+0x6d00],1` in the `/home` mirror gate `0x140401D44`, the
damage function, and `cmp dword [r15+0x6D00],1` in the chat chain; the `+0x84B0`
candidate was only a region-shift guess from the 1602 value (`0x8570`) and is
not the realm field (see `docs/tooling/OFFSETS.md`). The 2103
Binary Ninja database was not available during this pass; every claim above is
from PE tables, exact table decoding and capstone disassembly.
