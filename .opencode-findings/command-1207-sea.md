# `/sea` - build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is 1207.

Method: read-only static analysis. Function bounds from `.pdata`, targeted `objdump -d`
windows around the xrefs, one numpy pass over `.text` to locate RIP-relative references
to the message blob, plus the existing docs/findings. No client attached or restarted,
no file modified. Addresses are VAs (image base `0x140000000`); `.text` file offset =
VA - 0x140000c00, `.rdata` file offset = VA - 0x140002400.

## Executive summary

`/sea` exists in 1207 as help entry 48 and as a purely local command. The name is matched
by the dispatcher, which calls the handler `0x140079960-0x1400799EE0` (`.pdata`). The
handler reads exactly one argument, accepts only `crab`, `fish`, `jelly`, `school` and the
hidden alias `jellyfish` (all case-sensitive byte compares; lengths 4, 5, 6 and 9 only),
computes a point about 3.5 blocks in front of the player, and calls the shared sea-life
spawner `0x140c28110`. That spawner checks the target block: fish/jelly/school require a
water-like block (`state == 0x343f`, or `id = state>>6` in `0xC2..0xC6`, or `id == 0x35`),
the crab instead requires air at the point and a solid block directly below. On success
entities are appended to entity-manager vectors and chat prints `§7Summoned <name>.`;
on failure it prints `§cThat needs water.` (or `§cNo ground there for a crab.` for the
crab). No privilege, gamemode, realm, mirror or owner gate exists inside the arm or the
handler; a full outer session-gate audit was not done (UNKNOWN). Exact entity type IDs
and the named block IDs behind the numeric water predicate remain UNKNOWN.

## 1. Existence and call path

- Help table entry 48 - `command-inventory-1207.md:94`:
  ```
   48 /sea <crab|jelly|school|fish>                         - put sea life in front of you (fish and jellyfish need water)
  ```
  (the help descriptor table is at file `0x1f370b0` / VA `0x141f394b0`, per
  `command-inventory-1207.md:42-43`).
- `docs/COMMANDS.md:149` still lists `/sea` among the commands pending investigation:
  ```
  `/dungeon`, `/fossil`, `/sea`, `/grow`, `/chests`, `/frog`, `/snowman`, `/trader`,
  ```
- Handler `0x140079960-0x140079ee0`, from `.pdata`:
  `FUNC 0x140079960 0x140079ee0 unwind 0x254ba98`.
- The only direct caller (one E8-rel32 pass over `.text`; no 8-byte function pointer and
  no `.reloc` DIR64 entry for `0x140079960` exists) is the dispatcher arm
  `Pebble.exe:0x14006ca0e`:
  ```
   14006ca0b:	48 89 f1             	mov    %rsi,%rcx
   14006ca0e:	e8 4d cf 00 00       	call   0x140079960
   14006ca13:	e9 49 fd ff ff       	jmp    0x14006c761
  ```
  `rcx = rsi` is the client pointer; `rdx` (args slice pointer) and `r8` (argc) are left
  as the dispatcher parser set them. The arm itself contains no test or gate.
- Usage literal `0x141f37d1a`, length `0x27`, referenced at `Pebble.exe:0x140079a28`:
  ```
   140079a25:	48 8d 15 ee e2 eb 01 	lea    0x1ebe2ee(%rip),%rdx        # 0x141f37d1a
   140079a2c:	41 b8 27 00 00 00    	mov    $0x27,%r8d
  ```
  Bytes at `0x141f37d1a`: `b'\xc2\xa7cUsage: /sea <crab|jelly|school|fish>'`
  (`§c` is stored as `C2 A7 63`).

## 2. Syntax and vocabulary

Entry (`Pebble.exe:0x1400799c0`): `r8 = argc`, `rdx = &[&str]`, `rcx = client`.

```
 1400799c0:	4d 85 c0             	test   %r8,%r8
 1400799c3:	74 60                	je     0x140079a25        ; no args -> usage
 1400799c5:	48 8b 32             	mov    (%rdx),%rsi        ; arg0 ptr
 1400799c8:	48 8b 5a 08          	mov    0x8(%rdx),%rbx      ; arg0 len
 1400799d6:	48 8d 43 fc          	lea    -0x4(%rbx),%rax
 1400799da:	48 83 f8 05          	cmp    $0x5,%rax
 1400799de:	77 45                	ja     0x140079a25        ; len outside 4..9 -> usage
 1400799e0:	48 8d 15 91 23 ea 01 	lea    0x1ea2391(%rip),%rdx        # 0x141f1bd78
 1400799e7:	48 63 04 82          	movslq (%rdx,%rax,4),%rax
 1400799ee:	ff e0                	jmp    *%rax
```

Jump table `0x141f1bd78` (6 entries, `len-4` index):
`4 -> 0x1400799f0`, `5 -> 0x140079a97`, `6 -> 0x140079a0c`,
`7 -> 0x140079a25` (usage), `8 -> 0x140079a25` (usage), `9 -> 0x140079ca3`.

| name | check | evidence |
|---|---|---|
| `crab` | `cmpl $0x62617263,(%rsi)` | `Pebble.exe:0x1400799f3` `1400799f3: 81 3e 63 72 61 62 cmpl $0x62617263,(%rsi)` |
| `fish` | `cmpl $0x68736966,(%rsi)` | `Pebble.exe:0x1400799ff` `1400799ff: 81 3e 66 69 73 68 cmpl $0x68736966,(%rsi)` |
| `jelly` | xor of `jell` + `y` | `Pebble.exe:0x140079a97` `140079a97: b8 6a 65 6c 6c mov $0x6c6c656a,%eax` / `140079a9c: 33 06 xor (%rsi),%eax` / `140079aa2: 83 f2 79 xor $0x79,%edx` |
| `school` | xor of `scho` + `ol` | `Pebble.exe:0x140079a0c` `140079a0c: b8 73 63 68 6f mov $0x6f686373,%eax` / `140079a11: 33 06 xor (%rsi),%eax` / `140079a17: 81 f2 6f 6c 00 00 xor $0x6c6f,%edx` |
| `jellyfish` | 9 bytes, hidden | `Pebble.exe:0x140079ca3` `140079ca3: 48 b8 6a 65 6c 6c 79 movabs $0x736966796c6c656a,%rax` / `140079cad: 48 33 06 xor (%rsi),%rax` / `140079cb4: 48 83 f2 68 xor $0x68,%rdx` |

- Full vocabulary: `crab`, `fish`, `jelly`, `school`, `jellyfish`. `jellyfish` is not in
  the help text or usage string, so it is a hidden alias (it behaves like `jelly`).
- Matching is case-sensitive (raw byte compares). The dispatcher's `/sea` name match was
  not disassembled, so case-insensitivity of the command word itself is UNKNOWN.
- Only `arg0` is read; extra arguments are ignored (no second `rdx+0x10` read).

## 3. Local vs multiplayer routing

Local-only. `/sea` is absent from both static multiplayer command arrays -
`command-inventory-1207.md:135-138`:
```
- Array A, file `0x2215ef0` / VA `0x1422182f0`:
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
- Array B, file `0x2216018` / VA `0x142218418`:
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
```
The single caller is the local dispatcher arm `0x14006ca0b-0x14006ca13` (section 1), and
the handler performs only local work: `0x141e7eb80` (sincos), `0x140c28110` (spawner),
`0x141e5d5e0` (format), `0x14021c670` (local chat printer - the same printer `/say`
uses, per `docs/COMMANDS.md:45`) and `0x1413541b0` (free). No protocol/tag send call
appears in `0x140079960-0x140079ee0` or in `0x140c28110`.

## 4. Gates

No privilege, gamemode, realm, mirror or owner gate was found in the arm or the handler:

- the arm (`0x14006ca0b`) is only `mov %rsi,%rcx; call; jmp`;
- the handler never reads the known gate bytes `client+0x3790` (owner), `client+0x3bc0`
  (mirror), `client+0x3bc8` (realm), `client+0x5ec8` (operator) - its only client reads
  are position/pose fields `0xe628..0xe668` and the flag `0xe6dd` (section 5);
- the only conditionals are vocabulary/validity branches: `0x1400799c0` (argc), `0x1400799da`
  (length), the jump table `0x1400799ee`, the crab tests `0x140079bab` / `0x140079c5f` /
  `0x140079c64` / `0x140079e2e`, and the spawner's block tests (section 6).

Outer dispatcher/session gating (e.g. the shared prelude around `0x140068f34` used by
`/heal`, per `docs/COMMANDS.md:50`) was not audited for this arm; whether a session/realm
gate outside the arm can block `/sea` is UNKNOWN.

## 5. Spawn point and entities

### 5.1 Where

`Pebble.exe:0x140079afb-0x140079c59` builds a point from the player position, view
angles and a 3.5-block forward distance, normalizing the direction first:

```
 140079be3:	f3 0f 51 da          	sqrtss %xmm2,%xmm3
 140079be7:	f3 0f 10 15 61 21 ea 	movss  0x1ea2161(%rip),%xmm2        # 0x141f1bd50
 140079bef:	f3 0f 5e d3          	divss  %xmm3,%xmm2
```
```
 140079c33:	44 0f 59 0d 25 21 ea 	mulps  0x1ea2125(%rip),%xmm9        # 0x141f1bd60
 140079c3f:	f3 0f 59 05 29 21 ea 	mulss  0x1ea2129(%rip),%xmm0        # 0x141f1bd70
```
```
 140079c54:	0f 13 7c 24 28       	movlps %xmm7,0x28(%rsp)
 140079c59:	f3 0f 11 74 24 30    	movss  %xmm6,0x30(%rsp)
```

Constants (read from `.rdata`): `0x141f1bd30 = 1.8f` (eye height), `0x141f1bd40` =
sign mask, `0x141f1bd50 = 1.0f`, `0x141f1bd60 = 3.5f` (both lanes),
`0x141f1bd70 = 3.5f`. When the client flag `[client+0xe6dd]` is non-zero the vertical
term is adjusted by `1.8f - [client+0xe664]` (`Pebble.exe:0x140079ad7-0x140079aec`);
the flag's meaning is not established (likely a pose such as sneaking).

Crab only: the handler first scans downward for ground and replaces the y coordinate
(`Pebble.exe:0x140079d45-0x140079da2`):

```
 140079d45:	41 bf 81 00 00 00    	mov    $0x81,%r15d        ; start at y=129
 140079d69:	41 8d 47 fe          	lea    -0x2(%r15),%eax    ; test y-2
 140079d80:	e8 eb 83 75 00       	call   0x1407d2170        ; block at pos
 140079d91:	80 78 36 00          	cmpb   $0x0,0x36(%rax)    ; solid?
```
It stops at the first solid block and spawns at `y = r15` as a float:
`140079d9f: 0f 57 c0 xorps %xmm0,%xmm0` / `140079da2: f3 41 0f 2a c7 cvtsi2ss %r15d,%xmm0`.

### 5.2 What

The handler then calls the shared sea-life spawner `0x140c28110` (`/sea` call sites
`0x140079c91`, `0x140079ce4`, `0x140079dca`). Its vocabulary dispatch mirrors the
handler's (`Pebble.exe:0x140c28143-0x140c2816d`, jump table `0x141fadc78`:
`4 -> 0x140c2816f`, `5 -> 0x140c28439`, `6 -> 0x140c282d6`, `7/8 -> 0x140c287ae` (return
false), `9 -> 0x140c28501`):

```
 140c2816f:	41 81 38 66 69 73 68 	cmpl   $0x68736966,(%r8)   ; fish
 140c28176:	0f 84 fc 04 00 00    	je     0x140c28678
 140c2817e:	41 81 38 63 72 61 62 	cmpl   $0x62617263,(%r8)   ; crab
 140c28185:	0f 85 23 06 00 00    	jne    0x140c287ae
```
`jellyfish` (len 9) enters at `0x140c28501`: `48 b9 6a 65 6c 6c 79 66 69 73` is
`movabs $0x736966796c6c656a,%rcx` ("jellyfis"), followed by `49 33 08` (`xor (%r8),%rcx`),
`41 0f b6 50 08` / `83 f2 68` (compare the last byte with `h`), then the same code as
`jelly` at `0x140c28522`.

Per-name behaviour (observed statically):

| name | block requirement | RNG / count | insertion |
|---|---|---|---|
| `fish` | water (`0x140c28708..0x140c2871b`, then `0x140c287eb` allows id `0x35`) | `mov $0x5,%edx; mul` then `inc %rdx` -> count 1..5 (`0x140c28750`, `0x140c28793`) | `0x140c28800` |
| `school` | water (`0x140c284df..0x140c284f6`) | RNG % 6, `add $0xa,%rdx` -> count 10..15 (`0x140c2841f`) | `0x140c28800` (flag `r9b=0`) |
| `jelly` | water (`0x140c284df..0x140c284f6`) | variant `(rand32*3)>>32` -> 0..2 (`0x140c2862b-0x140c2862f`) | one `0x4f0`-byte record via `0x140ce65b0` (`0x140c2863b`, `0x140c28651`) |
| `jellyfish` | water (`0x140c285ae..0x140c285c6`) | same as `jelly` | same as `jelly` |
| `crab` | air at point + solid directly below (`0x140c28220..0x140c28267`) | none | one `0x94`-byte record via `0x140cdceb0` (`0x140c28297`), appended at `0x140c282af` |

`0x140c28800` (`0x140c28800-0x140c29007`) is the fish/school inserter. It scatters
candidates around the target point with RNG offsets, rejects every candidate whose block
is not water (`0x140c28bb1-0x140c28bd1`, same predicate), and appends entity records to
the entity-manager vectors:

```
 140c28dfe:	48 6b cf 68          	imul   $0x68,%rdi,%rcx
 140c28e02:	c6 44 08 04 02       	movb   $0x2,0x4(%rax,%rcx,1)
 140c28e8c:	48 89 7e 28          	mov    %rdi,0x28(%rsi)
```
```
 140c28f5c:	48 c1 e1 05          	shl    $0x5,%rcx
 140c28f75:	c7 44 08 10 00 00 80 	movl   $0x40800000,0x10(%rax,%rcx,1)
 140c28f97:	48 89 7e 40          	mov    %rdi,0x40(%rsi)
```
Jelly record: `140c28651: 48 69 cf f0 04 00 00 imul $0x4f0,%rdi,%rcx` /
`140c28658: 48 03 4e 08 add 0x8(%rsi),%rcx` / `140c2866f: 48 89 7e 10 mov %rdi,0x10(%rsi)`.
Crab record: `140c282af: 48 69 cf 94 00 00 00 imul $0x94,%rdi,%rcx` /
`140c282b6: 48 03 4e 50 add 0x50(%rsi),%rcx` / `140c282cd: 48 89 7e 58 mov %rdi,0x58(%rsi)`.

The spawner is shared with ambient sea life, not `/sea`-specific: E8 callers of
`0x140c28800` are `0x140c26338`, `0x140c27097`, `0x140c287a7`; `0x140ce65b0` is also
called from `0x140c26f5a`; `0x140cdceb0` from `0x140c27ec8`; `0x140c28110` also from
`0x140062d26` (another command-side caller, not identified here).

Entity type identity: the `0x68`-byte records carry type byte `2` at `+4`
(`0x140c28e02`), the jelly records are `0x4f0` bytes, the crab records `0x94` bytes.
Model-key hints in `docs/ENTITIES.md:70-72`:
```
 red_metal_block genie_chest campfire minecart bone_cage jellyfish_blue
 jellyfish_orange jellyfish_green fish_tiny_silver fish_tiny_coral fish_big_olive
 fish_big_blue fish_bone crab cape lantern mushroom workbench anvil snow_layer
```
The jelly variant range 0..2 matches the three `jellyfish_*` model keys and the fish
count range 1..5 matches five fish model keys, but no numeric entity ID was resolved -
that mapping is an inference, UNKNOWN.

## 6. Water requirement check

Exact predicate, applied to the integer block coordinate of the spawn point (and to each
scattered fish candidate). Example at `Pebble.exe:0x140c28705-0x140c2871b`:

```
 140c28705:	0f b7 c0             	movzwl %ax,%eax
 140c28708:	3d 3f 34 00 00       	cmp    $0x343f,%eax
 140c2870d:	74 12                	je     0x140c28721
 140c2870f:	c1 e8 06             	shr    $0x6,%eax
 140c28712:	8d 88 3e ff ff ff    	lea    -0xc2(%rax),%ecx
 140c28718:	83 f9 05             	cmp    $0x5,%ecx
 140c2871b:	0f 83 ca 00 00 00    	jae    0x140c287eb
```
and `Pebble.exe:0x140c287eb-0x140c287ee`:
```
 140c287eb:	83 f8 35             	cmp    $0x35,%eax
 140c287ee:	0f 84 2d ff ff ff    	je     0x140c28721
```
So the block state (u16, `id = state >> 6`) passes when
`state == 0x343f` OR `id in 0xC2..0xC6` OR `id == 0x35`.
For the jelly/jellyfish branch the same test appears at `0x140c284df-0x140c284f6` and
`0x140c284ea-0x140c284f6`; for the school branch at `0x140c2837f-0x140c28392`.
The named block identities behind `0x35`, `0xC2..0xC6` and `0x343f` (id `0xD0`, variant
`0x3F`) are UNKNOWN - the numeric predicate above is the proven fact. The failure message
ties it to water (section 7).

The crab instead requires air at the point and ground below (`Pebble.exe:0x140c28220-0x140c28267`):
```
 140c28220:	66 85 c0             	test   %ax,%ax
 140c28223:	74 11                	je     0x140c28236
 140c28230:	0f 85 be 05 00 00    	jne    0x140c287f4        ; solid at point -> fail
 140c28256:	0f 84 98 05 00 00    	je     0x140c287f4        ; no block below -> fail
 140c28267:	0f 84 87 05 00 00    	je     0x140c287f4        ; below not solid -> fail
```

## 7. Feedback messages

All are printed through the local chat printer `0x14021c670`; the `§` colour byte is the
UTF-8 `C2 A7` sequence. The strings sit in one literal blob at `0x141f37d00+`:

| message | string VA | len | branch |
|---|---|---|---|
| `§cUsage: /sea <crab|jelly|school|fish>` | `0x141f37d1a` | `0x27` | `Pebble.exe:0x140079a25-0x140079a32` |
| `§cThat needs water.` | `0x141f37d41` | `0x14` | `Pebble.exe:0x140079e36-0x140079e46` |
| `§cNo ground there for a crab.` | `0x141f37d55` | `0x1e` | `Pebble.exe:0x140079eac-0x140079eb9` |
| `§7Summoned <name>.` (format) | `0x141f37d73` | - | `Pebble.exe:0x140079dd3-0x140079e0f` |

Verbatim bytes read from the image:
`b'\xc2\xa7cUsage: /sea <crab|jelly|school|fish>'`,
`b'\xc2\xa7cThat needs water.'`,
`b'\xc2\xa7cNo ground there for a crab.'`,
`b'\x0c\xc2\xa77Summoned \xc0\x01.\x00\n\xc2\xa77Filled \xc0\x08 blocks.\x00\x14\xc2\xa7cTo'`.

Failure-message selection (`Pebble.exe:0x140079e2e-0x140079e46`):
```
 140079e2e:	81 3e 63 72 61 62    	cmpl   $0x62617263,(%rsi)
 140079e34:	74 76                	je     0x140079eac
 140079e36:	48 8d 15 04 df eb 01 	lea    0x1ebdf04(%rip),%rdx        # 0x141f37d41
 140079e3d:	41 b8 14 00 00 00    	mov    $0x14,%r8d
 140079e46:	e8 25 28 1a 00       	call   0x14021c670
```
Success path (`Pebble.exe:0x140079de9-0x140079e0f`):
```
 140079de9:	48 8d 15 83 df eb 01 	lea    0x1ebdf83(%rip),%rdx        # 0x141f37d73
 140079dfa:	e8 e1 37 de 01       	call   0x141e5d5e0
 140079e0f:	e8 5c 28 1a 00       	call   0x14021c670
```
So the success text is `§7Summoned ` + the typed argument name + `.`.

## 8. Observable effects

- Inserts sea-life entity records into the local entity-manager vectors (sections 5.2):
  fish/school at vectors `+0x18` (stride `0x68`) and `+0x30` (stride `0x20`), jelly at
  `+0x8` (stride `0x4f0`), crab at `+0x48` (stride `0x94`).
- Fish/school/jelly candidates are only accepted where the water predicate passes;
  positions are RNG-scattered around the point in front of the player.
- Chat feedback as in section 7.
- No inventory change, no network send, no world-block edit (only block reads via
  `0x1407d2170` / `0x140ce60b0`).

## 9. UNKNOWNs

- Outer dispatcher/session gates for `/sea` (not audited); behaviour when no world is
  loaded.
- Named block IDs behind the water predicate (`0x35`, `0xC2..0xC6`, state `0x343f`).
- Numeric entity type IDs and the mapping of fish variants 0..4 / jelly variants 0..2 to
  model keys (inference only).
- Meaning of the `r9b` flag passed to `0x140c28800` (1 for fish/jelly, 0 for school; it
  selects different spread constants and is stored in the record at `+0x65`).
- Meaning of the client flag `[+0xe6dd]` used in the position math.
- Exact RNG distributions (only the count formulas above are proven).
- Whether spawned entities are visible/replicated in multiplayer.
