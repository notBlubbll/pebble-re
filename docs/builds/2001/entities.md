# Entities / mob tables - build 2001 re-derivation

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Target: `Pebble.exe (build 2001 install)`,
SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
54,460,928 bytes, image base `0x140000000`.
Baseline: build 1602 (`ddda72d4...`, image base `0x140000000`), docs
`docs/src/entities/ENTITIES.md` and `docs/mods/MOD_COMMANDS.md` §6.

Method: PE section mapping + exact `(u64 ptr, u64 len)` table decoding. Every table
below was first re-decoded from 1602 and reproduced the documented list exactly
(same decoder, same result), then located in 2001 by anchoring on a rare name and
verifying the full pointer run. Code facts come from Capstone disassembly of
function ranges taken from the 2001 Rust source map, the 1602 source map, and
byte-pattern scans. All VAs are preferred-base VAs (`RVA = VA - 0x140000000`).

---

## 1. 1602 -> 2001 diff

### Mob kinds / names / variants
- **Mob-kind enum unchanged**: still 27 kinds `0..26` with the *same names in the
  same order* (`0 sneak_bomb ... 26 paintling`), plus the kind-8 `sneak_chest`
  special case. No kind was added, removed or renamed.
- The name getter **moved**: 1602 `0x140C79D10` -> 2001 `0x140A481F0`.
- The 27-entry jump table **moved**: 1602 `0x14258EDDC` -> 2001 `0x1426F095C`.
- **New name override**: 2001 returns `cloud_jelly` (len `0xB`) when
  `byte [record+0x34D] != 0`. It is a per-record override, *not* a new kind
  (it is not in the 27-entry jump table). The string `cloud_jelly` does not exist
  in 1602 (0 occurrences) but is at `0x142707594` in 2001.
- `mawkin` override kept: `qword [record+0x108] != 0 -> "mawkin"` (1602: `+0xE8`).

### Death causes
- **Unchanged**: 43 entries, same names, same order (`dwarf` still index 3).
  Table moved from `0x14255FCD0` to `0x1427029C8`.

### Model keys
- **Count unchanged at 159**, but index 89 changed:
  `golem_boss_awake` (1602) -> `stone_knight` (2001).
  Evidence (decoded table entries):
  - 1602 `model_keys[89] = ptr 0x1425A6DAB, len 16 -> "golem_boss_awake"`
  - 2001 `model_keys[89] = ptr 0x14273AB5D, len 12 -> "stone_knight"`
  The string `golem_boss_awake` is **gone from the 2001 image** (0 occurrences);
  `stone_knight` is new (0 occurrences in 1602). Neighbours 88 `golem_boss`
  and 90 `golem_boss_red` are unchanged.

### Mob rules
- **Unchanged**: 9 fields, same names and order
  (`only hostile_pigs pose winged quiet_arrival solitary reverse_walkers sunlit_hoppers big_jelly`).
  Table moved from `0x142532C70` to `0x142E59468`.

### Multiplayer command table
- **13 -> 12 entries**: `/realm` was removed. 2001 entries, in order:
  `/help /leaderboard /friends /home /list /msg /r /tpa /tpaccept /mute /unmute /clearchat`.
  (The string `/realm` still occurs elsewhere in 2001, e.g. `0x1426B2317`, it is
  just no longer in this table.)

### Entity source modules (from the 2001 Rust source map diff)
- Added: `src/multiplayer/mobs_wire.rs`, `src/multiplayer/creature_leads.rs`,
  `src/multiplayer/angling.rs`, `src/multiplayer/horse_ride.rs`,
  `src/multiplayer/hub_props_wire.rs`, `src/multiplayer/online_hub_props.rs`,
  `src/pixel_actors.rs`, `src/bloom.rs`, `src/sky_garden.rs` (the last few are not
  strictly entity code).
- Removed: `src/dims/liminal.rs`, `src/shellboat/hull.rs` (not entity tables).
- **No new `src/dimmobs/*` module**: the dimension-mob set is unchanged.

---

## 2. Complete 2001 tables

### Mob kinds 0..26 (getter `0x140A481F0`, jump table `0x1426F095C`)
Identical to 1602:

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

Special branches in 2001 (entry `0x140A481F0`):
- `byte [rec+0x34D] != 0` -> `cloud_jelly` (len 11) - **new**
- `qword [rec+0x108] != 0` -> `mawkin` (len 6)
- `kind == 8 && dword [rec+0xC8] != 0` -> `sneak_chest` (len 11)

Generic kinds 15..24 and 26 use the length array at `0x142711570`
(`[7,6,10,11,6,7,9,6,10,5,6,9]`) and the pointer array at `0x142711580`
(potling angler angler_pup flying_fish peeper bounder thornback lurker
spiderling gazer lurker paintling).

### Death causes (43, `0x1427029C8`)
Unchanged from 1602:

```text
pig skeleton red_skeleton dwarf goblin goblin_mage boomkeg bumper spikeback shellback
jelly fire_jelly water_jelly mimic ghost lava_monster skull fire_bat pot_snapper
snapper angler flying_fish peeper bounder thornback spiderling lurker gazer
stone_guardian projectile fall void fire lava drowning poison cactus spikes
lightning explosion water_curse bat unknown
```

### Model keys
Count **159** at `0x14273AD60`; only `[89]` differs: `stone_knight` replaces
`golem_boss_awake`. All other 158 names are identical to the 1602 list in
`ENTITIES.md`.

### Mob rules (9, `0x142E59468`)

```text
only hostile_pigs pose winged quiet_arrival solitary reverse_walkers sunlit_hoppers big_jelly
```

### Multiplayer command table (12, `0x14276E3F0`)

```text
/help /leaderboard /friends /home /list /msg /r /tpa /tpaccept /mute /unmute /clearchat
```

### 2001 table VAs (preferred base 0x140000000)

| table | 2001 VA | RVA |
|---|---|---|
| mob-kind getter entry | `0x140A481F0` | `0xA481F0` |
| mob-kind jump table | `0x1426F095C` | `0x26F095C` |
| mob-kind generic lengths | `0x142711570` | `0x2711570` |
| mob-kind generic pointers | `0x142711580` | `0x2711580` |
| death_cause | `0x1427029C8` | `0x27029C8` |
| model_keys | `0x14273AD60` | `0x273AD60` |
| mob_rules | `0x142E59468` | `0x2E59468` |
| multiplayer | `0x14276E3F0` | `0x276E3F0` |
| mob spawner | `0x140ABBF00` | `0xABBF00` |
| mob damage core | `0x140AC82F0` | `0xAC82F0` |

Cross-checks: the jump table is the code's own `lea r8,[rip+...]` target
(`0x140A4823C` + `0x1CA8719` = `0x1426F095C`); the same for 1602
(`0x140C79D4B` + `0x191508A` = `0x14258EDDC`).

---

## 3. Client struct offsets and functions used by our mods

| item | 1602 | 2001 | how verified |
|---|---|---|---|
| mob record size | `0x320` | **`0x360`** | `0x140AC833D imul rsi, rdx, 0x360` in the damage core; also `0x140A3F344 imul rax, r8, 0x360` in entity_share |
| kind byte | `+0x318` | **`+0x356`** | getter `0x140A4821D movzx eax, byte ptr [rcx + 0x356]`; damage core; spawner stack record (kind at `rsp+0x3A6` with record base `rsp+0x50` -> `+0x356`) |
| variant/type byte | `+0x317` | **`+0x355`** | damage-core aligned pair (`0x140AC8348 movzx r14d, byte ptr [rsi + 0x355]`) |
| sneak-chest discriminant | `+0xA8` | **`+0xC8`** | getter `cmp dword ptr [rcx + 0xC8], 0` |
| mawkin pointer | `+0xE8` | **`+0x108`** | getter; damage core; entity_share `0x140A3F34B mov rsi,[rcx+rax+0x108]` |
| position x/y/z | `+0x198/+0x19C/+0x1A0` | **`+0x1D0/+0x1D4/+0x1D8`** | entity_share `0x140A3F392 movsd xmm0,[rdi+0x1D0]` / `0x140A3F39A movss xmm2,[rdi+0x1D8]`; damage-core aligned pairs |
| id (u32) | `+0x2FC` | **`+0x338`** | damage-core aligned pair (`add eax, dword ptr [rsi+0x338]`) |
| health | `+0x1C4` | **`+0x1FC`** | damage-core aligned pair |
| hit byte | `+0x314` | `+0x352` (probable) | a byte field at `+0x352` is read in mob code (`0x140A48E3F`, `0x140A9124A`), but identity as the hit byte is **unverified** |
| mob container (client) | `client+0x400` | **unverified** | container-relative layout unchanged: `+0x10` cap / `+0x18` ptr / `+0x20` len used identically by the 2001 spawner and damage core; the client-relative base could not be re-pinned without BN |
| snowfolk vector (cap/ptr/len) | `+0x10A58/+0x10A60/+0x10A68` | **`+0x16830/+0x16838/+0x16840`** | same code block in `src_shopview_rs_254` (`0x1400F79BE cmp r14,[rsi+0x16830]`, `0x1400F79DB add rcx,[rsi+0x16838]`) |
| NPC actor vector (cap/ptr/len) | `+0x130F8/+0x13100/+0x13108` | **`+0x18C38/+0x18C40/+0x18C48`** | same function; `0x1400F7B8B imul rdx, rdx, 0x2F0` keeps the 0x2F0 actor stride |
| realm discriminant | `+0x8570` | **unknown / moved** | `0x8570` has 217 references in 1602 but **0 literal references in 2001** |
| mob spawner | `0x140CD6670` | **`0x140ABBF00`** | identical prologue/hash/vector-append shape; `sub rsp,0x758` (1602 `0x6C8`), client hash field `[rcx+0x2C0]` (1602 `[rcx+0x28C]`) |
| mob damage core | `0x140CE2110` | **`0x140AC82F0`** | identical prologue `push r15..rbx; sub rsp,0x418` (1602 `0x3d8`), `[rcx+0x18]`/`[rcx+0x20]` container, `imul rsi, rdx, 0x360` |
| mob record destructor | `0x140435750` | **unverified** | not located; the 1602 address is not in the source map |
| NPC actor constructor | `0x140B85350` | **unverified** | 1602 `src_snowfolk_rs_811` has no same-named 2001 function (line numbers shifted) |
| snowfolk record append | `0x1400DAD00` | in `0x1400F74E0`, append block ~`0x1400F79B7` | function identified by name + identical code sequence |
| player position | `+0x14550/+0x1455C/+0x14568` | **`+0x19D9C`** (x at least) | same paired function: `0x1400F7EBB movss xmm0,[rdi+0x19D9C]` (1602 `[rdi+0x14550]`) |

Notes:
- The record layout was **reordered, not uniformly shifted**: the deltas differ by
  field (`+0x20` for the mawkin pointer, `+0x38` for position/health,
  `+0x3C` for id, `+0x3E` for variant/kind). Do not apply a single delta to a
  1602 offset.
- Other field pairs seen in the damage core (1602 -> 2001):
  `+0x1CC -> +0x204`, `+0x260 -> +0x29C`, `+0x268 -> +0x2A4`,
  `+0x278 -> +0x2B4`, `+0x280 -> +0x2BC`, `+0x2F0 -> +0x32C`,
  `+0x304 -> +0x340`, `+0x1B0/+0x1B4/+0x1B8 -> +0x1E8/+0x1EC/+0x1F0`,
  `+0x208 -> +0x240`, `+0x1D4 -> +0x20C`, `+0x1E8 -> +0x220`, `+0x1EC -> +0x224`.

---

## 4. Confidence and gaps

**High confidence** (exact pointer tables, reproduced 1602 baseline, unique runs):
mob-kind list (27, unchanged), death causes (43, unchanged), mob rules (9,
unchanged), model keys (159, one rename), multiplayer (12, `/realm` removed),
and the 2001 VAs of all of them; the record size `0x360`, and the kind /
variant / mawkin / position / id / health offsets (multiple independent code
paths agree).

**Medium**: hit byte `+0x352`; the remaining damage-core field pairs.

**Unverified - need Binary Ninja on the 2001 build**:
- `client+0x400` mob container base (internal layout is confirmed unchanged).
- realm discriminant (the literal `+0x8570` is gone).
- mob record destructor address and NPC actor constructor address.
- Whether `summon-1602`'s existing patch sites/record offsets still resolve
  (they are 1602 offsets and must be re-based; the kind list itself is unchanged).

The shared BN pack (`the shared 2001 Binary Ninja pack (bn-2001)`) had no
`.bndb` at the time of writing, so no HLIL was consulted; every claim above is
from PE tables, exact table decoding and Capstone disassembly.
