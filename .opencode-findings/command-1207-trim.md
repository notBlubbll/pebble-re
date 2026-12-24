# `/trim` - Pebble 2026121207 (deep dive)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe` (SHA256 `8ADE0046…D535610`).
Read-only static analysis (capstone/pefile over the file, small targeted reads). No client attached, no file
written except this report. VA = image-base VA (`0x140000000`); `.text` file offset = VA − `0x140000c00`,
`.rdata` = VA − `0x140002400`. Companion report: `.opencode-findings\command-1207-wear-trim.md` (read first,
not duplicated; corrections at §11).

## Executive summary

`/trim` is a purely local client command (help entry 24, handler `sub_14007f590`, single call site from the
dispatcher stub `0x14006e3f4`). Argument 1 is lowercased, then mapped to a trim source: `0` (`off`/`none`/`clear`),
`1` (`world`/`mystical`/`world_trim`/`mystical_trim`), `2` (`bound`/`bound_trim`), or a validated gear-effect id
encoded as `0x80000000 | (world_hash<<10) | effect_id`. Argument 2 selects slots (default `all`): `hand`, `armor`,
`shield`, `ring`, `cape` (ring **and** cape), `back`, `accessory`. The handler rewrites the `trim` field of matching
equipment stacks gated only by the item class byte (`[item_record+0x20]`, mask `0x9598`) and a per-source
acceptance helper `sub_140ea9cd0`; it then plays a local sound and prints a local chat line. No privilege,
gamemode, realm, mirror or operator check exists anywhere in the function.

## 1. Identity and dispatch

- Help entry 24, VA `0x141f3863d` (read at `0x141f38614`):
  `'/wear <item>put on armor, a ring or a bag/trim <effect-id|world|bound|none> [slot]set a trim on hand, armor, s'`
- Dispatcher compare, file `0x69b13`: `41 81 3e 74 72 69 6d 0f 84 d4 3c 00 00` = `cmp dword [r14],'trim'; je 0x14006e3f4`.
- Stub (no gate, only argument shuffling):
  `0x14006e3f4 mov rcx,[rsp+0x38]` / `0x14006e3f9 mov rdx,r15` / `0x14006e3fc mov r8,[rsp+0x40]` / `0x14006e401 call 0x14007f590`.
- Not in the 23-name multiplayer arrays (`command-inventory-1207.md:135-142`), so it never reaches the chat layer.

## 2. Syntax and feedback strings (VA `0x141f3a113`, file `0x1f37d13`)

Verbatim dump (argument placeholders are a single non-ASCII marker byte, shown as `<>`):

```
§cUsage: /trim <effect-id|world|bound|none> [hand|armor|shield|ring|cape|all]
§cUnknown trim '<id>'.
§7Nothing to change (tools, weapons, shields and armor take trims).
trim_on   trim_off   thing   " things"
§7Put the §b<trim>§7 into <count>.
§7Took the trim out of <count>.
```

- Usage (len `0x4e` = 78) printed at `0x14007f620` (`mov r8d, 0x4e`) when argc == 0, and at `0x14007fb98` when no
  slot selector parsed.
- `Nothing to change` (len `0x44`) printed at `0x14007fef0` when the changed-slot counter is 0.
- `Unknown trim` printed at `0x14007f7e6`/`0x14007f820` when the effect-id validator rejects the name.

## 3. Trim-source parsing (arg 1)

Arg 1 is lowercased first: `0x14007f5d3 call 0x141e59b20`. That helper is `str::to_lowercase` (ASCII SIMD fast
path + scalar fold `lea r11d,[r10-0x41]; cmp r11b,0x1a; ... or r11b,r10b` at `0x141e59c3a-0x141e59c4a`), so the
source word is case-insensitive.

Length gate `0x14007f5e5`: `add rax,-3; cmp rax,0xa; ja 0x14007f723` → lengths 3..13 go through the jump table:

```
0x14007f5f3 lea rcx,[rip+0x1e9c856]     ; -> 0x141F1BE50
0x14007f5fa movsxd rax,[rcx+rax*4]
0x14007f5fe add rax,rcx
0x14007f601 jmp rax
```

Jump table at VA `0x141F1BE50` (file `0x1f19a50`, 11 int32, first bytes `b3 37 16 fe 60 38 16 fe`):

| len | target | source word(s) | stored `r12d` |
|---|---|---|---|
| 3 | `0x14007f603` | `off` (`xor eax,0x666f` / `xor ecx,0x66`) | 0 |
| 4 | `0x14007f6b0` | `none` (`cmp dword [rbx],0x656e6f6e`) | 0 |
| 5 | `0x14007f648` | `clear` (`mov eax,0x61656c63` … `xor ecx,0x72`) | 0 |
| 5 | `0x14007f65a` | `world` (`mov eax,0x6c726f77` … `xor ecx,0x64`) | 1 |
| 5 | `0x14007f670` | `bound` (`mov eax,0x6e756f62` … `xor ecx,0x64`) | 2 |
| 6, 7, 9, 11, 12 | `0x14007f723` | effect-id path | `0x8000_0000\|…` |
| 8 | `0x14007f6ce` | `mystical` (`movabs rax,0x6d75696c6563796d; cmp qword [rbx],rax`) | 1 |
| 10 | `0x14007f6e2` | `world_trim` (`movabs rax,0x72745f646c726f77` … `xor rdx,0x6d69`) | 1 |
| 10 | `0x14007f706` | `bound_trim` (`add rax,0x202ffeb` → `bound_tr`, same `im` tail) | 2 |
| 13 | `0x14007f68b` | `mystical_trim` (`movabs rcx,0x6d6972745f6d7569` = `ium_trim` at `[rbx+5]`) | 1 |

So the full source vocabulary is `off|none|clear` → 0, `world|mystical|world_trim|mystical_trim` → 1,
`bound|bound_trim` → 2, any other name → gear-effect id. `world_trim`/`bound_trim`/`mystical_trim` are aliases
(they shadow the item names `world_trim` id 598, `docs/ITEMS.md:616`).

## 4. Effect-id path and encoding

```
0x14007f729 call 0x141286360            ; -> (bool al, u16 dx)
0x14007f736 lea rax,[r13+0x8100]
0x14007f73d lea rcx,[r13+0xe948]
0x14007f744 cmp qword [r13+0x7fe0],-1
0x14007f74c cmove rax,rcx
0x14007f750 movabs rcx,0xc0a039254cf54322   ; splitmix-style mix of the world seed
…
0x14007f7a3 shl ecx,0xa
0x14007f7a6 movzx r12d,dx
0x14007f7aa or r12d,ecx
0x14007f7ad or r12d,0x80000000
```

Stored value = `0x80000000 | ((hash32 & 0x3FFFFF) << 10) | effect_id(u16)`, where `hash32` is a splitmix64-style
mix (constants `0x9e3779b97f4a7c15`, `0xbf58476d1ce4e5b9`, `0x94d049bb133111eb`) of the 8-byte world seed at
`client+0x8100` (or `client+0xe948` when `[client+0x7fe0] == -1`). The same effect id in another world therefore
yields a different stored value (world-bound trims). `sub_1412883e0` masks the id back out with `0x3ff`.

`sub_141286360` (validator): trims input (`call 0x140deefd0`), then walks 60 records:

```
0x14128637e lea r11,[rip+0xfa70d3]      ; table 0x14222D458
0x1412863b0 add r13,0xc
0x1412863b4 cmp r13,0x2d0               ; 60 * 12
0x1412863c1 movzx esi,word [r13+r11]    ; gear id
0x1412863e9 imul rax,rax,0x38           ; runtime record stride
0x1412863ed add rax,[rip+0xbfd0f4]      ; runtime array base
0x1412863f4 mov r15,[rax+8] / mov rbp,[rax+0x10]   ; id string
```

It strips a `gear-effect-` prefix (`movabs rdx,0x6666652d72616567` / `xor rdx,0x2d746365`) and accepts the full
id, the stripped id, or the record's second name field `[rec+0x20]/[rec+0x28]` (case-insensitive compare via
`0x141208b80`). Returns the u16 gear id.

## 5. Trim registry table (`0x14222D458`, file `0x222B058`)

60 records of **12 bytes** `{u16 gear_id, u16 0, u32 trim_class, f32 param}` (not a flat u16 array). First records
(raw read): `idx=1 b=0 c=0x00000000 d=0.0` / `idx=2 c=0x00000100` / `idx=3 c=0x00000200` / `idx=4 c=0x00000300` /
`idx=26 c=0x00000001` / `idx=31 c=0x00000002`. Gear ids (sorted, so usable as a binary-search set by
`0x1412883e0` and `0x140ea9cd0`):

`1,2,3,4,26,31,42,152,153,154,156,160,168,276,301,326,351,352,353,354,357,371,381,382,401,402,423,431,432,447,448,451,452,461,469,474,481,483,484,486,487,531,532,547,551,611,612,616,621,631,632,641,642,643,651,655,661,662,676,691`

The runtime record array (`[rip+0xbfd0f4]`, count `[rip+0xbfd109]`, stride `0x38`, name at `+0x20/+0x28`) is
populated at runtime; the pointer slot at VA `0x1422234e8` holds `a1 5e 0a ff a1 5e 0a ff…` (not a valid pointer)
in the file image, consistent with runtime population.

**INFERRED (unproven) names** - if the runtime array preserves the embedded catalogue order (`_re/extracted/
embedded_tables.jsonl`, 1000 `gear-effect-*` entries at lines 1-1000), the 60 trims are:
`silk-touch, midas-touch, flame-touch, gravel-reader, ore-lantern, vein-terminus, ore-moth, bright-warning,
work-rhythm, hard-stop, glass-fracture, fine-temper, sparks-on-wear, fireball, curse-of-explosion,
curse-of-vanishing, fleet-stitch, lead-stitch, reverse-runner, sidewinder-hem, crouch-courier, high-step,
spring-stitch, lead-leap, spider-grip, sticky-stand, turf-mercy, frostwheel-armor, lava-rime, air-pouch,
rainmouth, heart-thread, hollow-stitch, slow-mend, clean-mend, shoal-s-bargain, falling-hem, moth-landing,
stone-shanks, shock-heel, deep-sand-catch, clean-vessel, amber-tongue, thunder-mute, dawn-lace,
dim-shoulder-lamp, bright-landing-spark, sparks-on-stride, rainbow-silhouette, boot-bell, muted-soles,
upside-down-silhouette, sideways-silhouette, tiny-silhouette, cinder-trail, slag-puffs, fracture-warning,
steady-new-plate, burrow-pace, frostwake-crucible`.

## 6. Display names

`.rdata` at `0x14218d75e` (file `0x218b35e`), verbatim: `World TrimBoundSoulboundHeart MendingMana MendingGold Mending`.
`/trim` feedback uses: `r12==1` → `0x14218d75e` len 10 (`World Trim`, `0x14007ffbc`), `r12==2` → `0x14218d768`
len 5 (`Bound`, `0x14007fedf`), `r12==0` → the count phrase, anything else → `0x1412883e0(r12d)`
(`0x14007ffcd`), which returns the runtime record's `[+0x20]/[+0x28]`. `Soulbound`, `Heart Mending`,
`Mana Mending`, `Gold Mending` are **not** referenced by `/trim` (which consumer uses them: UNKNOWN).

## 7. Slot selectors (arg 2)

No arg 2 → `all` is allocated (`0x14007f898 mov byte [rax+2],0x6c; mov word [rax],0x6c61`) and fed through the
same chain. Arg 2 is lowercased by `0x141e59b20` (`0x14007f8e2`). Accepted names and appended selector entries
(16 bytes each, class dword first):

| name | compare site | entries appended |
|---|---|---|
| `all` | `0x14007f926`, `0x14007f996`, `0x14007fa4e`, `0x14007fad4`, `0x14007fbcf` | hand, armor 0-3, shield, ring, cape |
| `hand` | `0x14007f918 cmp dword [rax],0x646e6168` | class 0, value `[client+0x70b8]` |
| `armor` | `0x14007f97e mov ecx,0x6f6d7261` | class 4, values 0,1,2,3 |
| `shield` | `0x14007fa34 mov ecx,0x65696873` | class 3 |
| `ring` | `0x14007faef cmp dword [rax],0x676e6972` | class 5 |
| `cape` | `0x14007faf7` (→5) and `0x14007fb56` (→2) | class 5 **and** class 2 |
| `back` | `0x14007fb4e cmp dword [rax],0x6b636162` | class 2 |
| `accessory` | `0x14007fab4 movabs rcx,0x726f737365636361` | class 5 |

An unknown selector appends nothing → usage (`0x14007fb93 test rbp,rbp; jne …; 0x14007fb98`). Default is `all`
(8 entries, order hand, armor0-3, shield, ring, cape).

## 8. Apply loop (`0x14007fbf2`-`0x14007fd33`)

- Inventory base `0x14007fc23 lea r15,[r13+0x6d50]`; slot lookup `0x14107c5e0` (`0x14007fc78`).
- Empty slot skipped: `0x14007fc85 test bx,bx; je` (count), `0x14007fc92 test si,si; je` (id).
- Item class gate: `0x14007fc97 call 0x1410ace70` (item record), then
  `movzx eax,byte [rax+0x20]; cmp eax,0xf; ja skip; mov ecx,0x9598; bt ecx,eax; jae skip`
  (`0x14007fc9e-0x14007fcaf`) → classes 3,4,7,8,10,12,15.
- Skip if already set: `0x14007fcb1 cmp dword [rsp+0x7c],r12d; je`.
- Acceptance helper: `0x14007fcb8 test r12d,r12d; je ok; mov ecx,r12d; mov edx,esi; call 0x140ea9cd0`
  (`0x14007fcbd-0x14007fcc2`) - note this runs for `world`/`bound` too, not only effect ids.
- Write: `0x14007fd2a call 0x14107c8a0` with the new stack (trim at offset `+0x0c`), counter `inc dword [rsp+0x54]`.

### 8.1 `sub_140ea9cd0(trim, item_id)` - per-source item acceptance

```
0x140ea9cd6 lea eax,[rcx-3]; cmp eax,3; jae 0x140ea9d12
0x140ea9d08 cmp word [rax+0x2c],0 ; setne al          ; trims 3,4,5: item record +0x2c must be nonzero
0x140ea9d27 mov eax,0x8018                             ; bound (2)
0x140ea9d3e mov eax,0x9598                             ; world (1)
0x140ea9d56 and ecx,0x3ff                              ; effect trim (sign bit set)
0x140ea9de6 cmp cl,0xc                                 ; class-3 must be 0..12
0x140ea9df2 mov edx,0x12b3 ; bt edx,eax                ; class mask
0x140ea9e04 movzx edx,byte [rax+4]                     ; registry trim_class byte
```

- `1` (world): class mask `0x9598`. `2` (bound): class mask `0x8018` (classes 3,4,11,15).
- `3/4/5`: require item record u16 at `+0x2c` ≠ 0. `0` or ≥6: returns false.
- Effect trim: must be one of the 60 ids, item class 3..15, mask `0x12b3`, then the registry `trim_class` byte
  picks an extra mask (`0x1003` or `0x90`).
- `/trim` itself can only produce `0`, `1`, `2` or an effect value, so the 3/4/5 branch is unreachable from it.

## 9. Feedback and sound

```
0x14007fdfd test r12d,r12d
0x14007fe00 lea rax,[rip+0x1eba3bc]     ; trim_off (0x141f3a1c3)
0x14007fe07 lea rdx,[rip+0x1eba3ae]     ; trim_on  (0x141f3a1bc)
0x14007fe0e cmove rdx,rax
0x14007fe12 sete r8b / add r8,7         ; sound index 8 when clearing, 7 otherwise
0x14007fe6b call 0x1411c1e60            ; local sound player
```

Counter == 1 → literal `thing` (`0x14007fe9c mov dword [rax],0x6e696874; mov byte [rax+4],0x67`), else the
plural formatter `0x141e5d5e0` with template `0x141f3a1d0`. Then `r12==0` → `Took the trim out of <count>.`,
else `Put the §b<trim>§7 into <count>.` (`0x14007ff62` / `0x14007ffbc`). The placeholder is a count phrase
("thing" / "N things"), **not** a slot name.

## 10. Gates

- No privilege, gamemode, realm, mirror, operator or world-kind check: a capstone scan of the whole function
  body (`0x14007f590`-`0x1400801a0`) for immediates `0x3790`, `0x3791`, `0x3793`, `0x3bc0` finds **zero** hits.
  The only call targets are local helpers (`0x14021c670` chat, `0x1411c1e60` sound, `0x141286360`,
  `0x1412883e0`, `0x140ea9cd0`, `0x14107c5e0`, `0x14107c8a0`, `0x1410ace70`, `0x141e59b20`, `0x141e5d5e0`,
  allocator/format helpers). No socket or send call.
- Other gates: argc (usage), source name valid, slot selector recognised, item class mask, trim differs,
  `sub_140ea9cd0`. Whether the mutated inventory is later synced to a server: **UNKNOWN**.

## 11. Corrections to `command-1207-wear-trim.md`

1. Jump-table VA is `0x141F1BE50` (file `0x1f19a50`), not `0x141f6be50`.
2. The `mystical` (len 8) and `mystical_trim` (len 13) branch addresses are swapped there: len 8 → `0x14007f6ce`,
   len 13 → `0x14007f68b`.
3. The 60-entry registry is 12-byte records whose first u16 is the gear id, not a flat u16 array.
4. `/trim` feedback placeholders are count phrases (`thing` / `N things`), not slot names.
5. `world` and `bound` also pass through `sub_140ea9cd0`, with different class masks (`0x9598` vs `0x8018`).

## 12. UNKNOWNs

- Meaning of the item class byte `[item_record+0x20]` and of `+0x2c` (resolve via `0x1410ace70` and the item
  record initializer).
- Whether registry trim values 3..6 are `Soulbound`/`Heart Mending`/`Mana Mending`/`Gold Mending`, and who
  consumes those strings.
- Whether the runtime record array preserves the embedded catalogue order (the 60 names are inferred).
- Whether the world hash inside the trim value is compared at render/equip time (world-binding semantics).
- Command-name case sensitivity (`/TRIM`); args are lowercased, the `cmp dword [r14],'trim'` is on raw bytes.
- Server synchronisation of the changed inventory.
- `docs/WORLD.md` contains no trim material (case-insensitive grep); trim docs live at `docs/ITEMS.md:1189-1214`,
  `docs/COMMANDS.md:106`, `docs/CHARACTER.md:304`.
