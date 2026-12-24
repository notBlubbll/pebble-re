# `/spawnpoint` (+ `/setspawn` alias) - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is for the
installed 1207 image (image base `0x140000000`). Addresses are **file offset / VA**.

Method: read-only static analysis with `_re/peoff.py` (PE section/VA helpers) + capstone
from system Python, plus the existing research under `.opencode-findings/` and `docs/`.
No Binary Ninja analysis was started, no client or service was attached to or restarted,
no binary, save, asset or tracked file was modified. Only this findings file was written.

## Executive summary

`/spawnpoint` is a real, purely local command in 1207: help-table entry 61
(`/spawnpoint` - `respawn where you stand`) and a 10-byte exact name compare at VA
`0x14006A36F` that falls straight into the handler at `0x14006A391`. The handler copies
the player's current position floats (`client+0xE628..0xE630`) into a 12-byte spawn-point
field at `client+0xEADC`/`0xEAE0`/`0xEAE4`, then prints one local chat line
`§7Spawn point set to <x> <y> <z>.` through the chat printer `0x14021C670`. There is no
privilege, gamemode, mirror, realm or argument gate inside the arm; the only routing gate
is the dispatcher's session branch at `0x14006880A` (`[client+0x39C8] == -1` -> local
chain), so in a joined multiplayer realm the client has no `/spawnpoint` arm at all.
`/setspawn` is **proven to be an alias**, not just spelling evidence: its 8-byte compare
at `0x14006AA4A` jumps to the same handler `0x14006A391`. The code that *reads* the spawn
point on death/respawn, and whether the field is persisted, were not traced (UNKNOWN).

## 1. Existence and exact strings

### 1.1 Help-table entry 61

Help table at file `0x1F370B0` / VA `0x141F394B0`, 78 `(syntax, description)` rows of
16+16 bytes (`command-inventory-1207.md:107`):

> `61 /spawnpoint                                          - respawn where you stand`

Row 61 is at file `0x1F37850`:

```
0x1F37850  75 91 f3 41 01 00 00 00 0b 00 00 00 00 00 00 00
0x1F37860  80 91 f3 41 01 00 00 00 17 00 00 00 00 00 00 00
```

i.e. syntax pointer `0x141F39175` / length `0x0B` = 11 (`/spawnpoint`) and description
pointer `0x141F39180` / length `0x17` = 23 (`respawn where you stand`). The duplicated
help copy (second client flavour) at file `0x2156D90` holds `0x1421586A5` / 11 and
`0x1421586B0` / 23 - same two strings.

### 1.2 Dispatcher name compare

The dispatcher is `0x1400685E0-0x140073D0D`. The `/spawnpoint` arm:

```
0x14006a36f  movabs rax, 0x696f706e77617073     ; "spawnpoi"  (file 0x6976F)
0x14006a379  xor rax, qword ptr [r14]
0x14006a37c  movzx ecx, word ptr [r14 + 8]
0x14006a381  xor rcx, 0x746e                    ; "nt"
0x14006a388  or rcx, rax
0x14006a38b  jne 0x14006b039                    ; no match -> unknown-command path
```

Raw bytes at file `0x6976F`:

```
48 b8 73 70 61 77 6e 70 6f 69 49 33 06 41 0f b7
```

This is an exact 10-byte match (`spawnpoi` + `nt`); it sits in the same 10-byte token
chain as `/worldrules`, `/newdungeon` and `/keepbricks`
(`command-1207-worldrules.md:77-79`):

> `So only the exact 9-byte command `worldrules` reaches the handler at`
> `file 0x6abb1 / VA 0x14006b7b1 (neighbouring arms are `/regen` just before and`
> `/newdungeon`, `/keepbricks`, `/spawnpoint` just after).`

## 2. Syntax

- `/spawnpoint` - no arguments (help syntax has no placeholder, section 1.1).
- The handler never reads the argument list: `0x14006A391`-`0x14006A4CF` only touches
  client fields and stack buffers, so extra arguments after the token are ignored (no
  argument-count check and no `Usage:` literal exist for this command).
- Case-sensitive byte compare; the dispatcher does no case folding
  (`command-1207-seed.md:89-92`):

  > `The command token is compared byte-exactly against lowercase immediates; the local chain`
  > `does no case folding (the UTF-8 normaliser called at entry, `0x140DEEFD0`, only validates`
  > `continuation bytes - it does not lowercase).`

## 3. Dispatch and routing (local vs multiplayer)

Session branch in the dispatcher (`0x14006880A`, file `0x67C0A`):

```
0x14006880a  cmp dword ptr [rsi + 0x39c8], -1
0x140068811  je 0x140069e7e                     ; no joined realm -> local chain
0x140068817  lea r12, [rsi + 0x39c8]            ; joined realm -> multiplayer path
```

`rsi` is the client; `[client+0x39C8]` is the realm/session identity with `-1` = none
(same interpretation as `command-1207-seed.md:96-109`):

> `0x14006880a  cmp dword ptr [rsi + 0x39c8], -1`
> `0x140068811  je 0x140069e7e`
> `0x140068817  lea r12, [rsi + 0x39c8]`

- `== -1` -> local chain at `0x140069E7E`; the `/spawnpoint` compare
  (`0x14006A36F`) is inside that chain (address > `0x140069E7E`, same matcher as
  `/worldrules`).
- `!= -1` -> multiplayer path `0x140068817`. A bounded scan of the whole dispatcher
  function (`0x1400685E0-0x140073D0D`, file range `0x679E0`-`0x7310D`) for the bytes
  `73 70 61 77 6e 70 6f 69` finds exactly **one** hit, file `0x69771`, the local arm
  above. There is no `/spawnpoint` compare in the multiplayer path.
- `/spawnpoint` is also absent from the two static multiplayer command arrays
  (`command-inventory-1207.md:135-138`):

  > `- Array A, file `0x2215ef0` / VA `0x1422182f0`:
  >   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat``
  > `- Array B, file `0x2216018` / VA `0x142218418`:
  >   `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather``

- In a joined realm an unmatched token reaches the generic multiplayer fallback at
  `0x140069A01` (file `0x68E01`), which prints
  `That command is unavailable in this session.` (`0x141F43762`, 44 bytes)
  (`command-1207-mute.md:86`):

  > `0x14006957b: jne 0x140069a01              ; no command matched -> "That command is unavailable in this session."`

  Whether the raw text is additionally forwarded to the server is UNKNOWN.

## 4. Gates (privilege / gamemode / realm / mirror / other)

| gate | code address | test | effect |
|---|---|---|---|
| privilege / operator | - | none: no read of `client+0x5EC8`, `+0x5ECA` or `+0x3790` in `0x14006A391`-`0x14006A4CF` | - |
| gamemode / spectator | - | none: no `+0x3788`, `+0xEE11` or mode byte read | - |
| realm / session | `0x14006880A` (file `0x67C0A`) | `cmp dword ptr [rsi+0x39c8], -1` / `je 0x140069e7e` | routes to the local chain only when no realm is joined; the arm itself reads no realm field |
| mirror | - | none: no `client+0x3BC0` or inventory `0x1f4` test | - |
| other | `0x14006A36F` | exact 10-byte token `spawnpoint` | no argument validation |

The only client fields the handler reads or writes are `0xE628`, `0xE62C`, `0xE630`
(position) and `0xEADC`, `0xEAE4` (spawn point) - see section 5.

## 5. Where the spawn point is stored

Handler `0x14006A391` (file `0x69791`):

```
0x14006a391  mov eax, dword ptr [rsi + 0xe630]     ; z
0x14006a397  mov dword ptr [rsi + 0xeae4], eax
0x14006a39d  mov rax, qword ptr [rsi + 0xe628]     ; x, y
0x14006a3a4  mov qword ptr [rsi + 0xeadc], rax
```

So the spawn point is 12 bytes at `client+0xEADC`: `x` f32 at `+0xEADC`, `y` f32 at
`+0xEAE0`, `z` f32 at `+0xEAE4`. The source is the live player position
`client+0xE628..0xE630` - the same fields `/back` teleports by writing
(`command-1207-kill.md:214-216`):

> `140070219:     	movlps	%xmm7, 0xe628(%rax)`
> `140070220:     	movss	%xmm6, 0xe630(%rax)`

Corroboration that `0xEADC`/`0xEAE4` are the world spawn point: when `/newdungeon`
regenerates the world it overwrites them from the new world record
(`command-1207-newdungeon.md:174`):

> `- `0x14020863c`/`0x14020864a`: resets player position fields `0xeadc`/`0xeae4`.`

The instructions at VA `0x14020863C`/`0x14020864A`:

```
0x14020863c  mov qword ptr [rsi + 0xeadc], rax
0x140208643  mov eax, dword ptr [rsp + 0x11e0]
0x14020864a  mov dword ptr [rsi + 0xeae4], eax
```

Whether the spawn point is persisted to a save or sent to a server is UNKNOWN (no
save/network call exists in the `/spawnpoint` arm itself).

## 6. Observable effects

1. Writes the 12-byte spawn point (section 5).
2. Prints exactly one local chat line via `0x14021C670` (`0x14006A4CA`); no sound, no
   inventory change, no network send (`0x1411A1A70` is not called in the arm).

The coordinates are converted for display with a saturating `f32 -> i32` cast: three
calls to the import thunk `0x141E7EE30` (unresolved at load time; exact rounding function
UNKNOWN) followed by `cvttss2si` plus clamp/NaN handling against the constant
`0x4EFFFFFF` at `0x141F1B810` (= `2147483520.0`, the f32 bound used by Rust's saturating
cast):

```
0x14006a3e2  cvttss2si eax, xmm8
0x14006a3e7  movss xmm1, dword ptr [rip + 0x1eb1421]
0x14006a3ef  ucomiss xmm8, xmm1
0x14006a3f3  mov ecx, 0x7fffffff
0x14006a3f8  cmova eax, ecx
```

## 7. Feedback message

Format literal at VA `0x141F36B98` / file `0x1F34798` (referenced by
`0x14006A490 lea rdx, [rip + 0x1ecc701]`):

```
16 c2 a7 37 53 70 61 77 6e 20 70 6f 69 6e 74 20 73 65 74 20 74 6f 20 c0 01 20 c0 01 20 c0 01 2e
```

Decoded: `§7Spawn point set to <x> <y> <z>.` (`0x16` = 22 = length of the literal prefix
`§7Spawn point set to `; `c0 01` = argument placeholders; the neighbouring literal at
`0x141F36B89` is `§7Seed: §f`, as noted in `command-1207-seed.md:196`).

The three arguments are pointers to the floored x/y/z ints on the stack
(`[rsp+0x290]`, `[rsp+0x294]`, `[rsp+0x298]`) with the formatter function `0x141E7A830`,
formatted by `0x141E5D5E0` into `[rsp+0x1C0]` and printed at `0x14006A4CA`:

```
0x14006a4a7  call 0x141e5d5e0
0x14006a4ca  call 0x14021c670
```

## 8. `/setspawn` - proven alias

The inventory listed `/setspawn` only as a dispatcher literal
(`command-inventory-1207.md:203`):

> `/setspawn` (`0x69e4c`), `/newworld` (`0x69e64`), plus fragments

It is **not** merely a spelling: the 8-byte compare at `0x14006AA4A` branches to the same
handler as `/spawnpoint`:

```
0x14006aa4a  movabs rax, 0x6e77617073746573     ; "setspawn"  (file 0x69E4A)
0x14006aa54  cmp qword ptr [r14], rax
0x14006aa57  mov rsi, qword ptr [rsp + 0x38]
0x14006aa5c  je 0x14006a391                     ; same handler as /spawnpoint
```

Raw bytes at file `0x69E4A`:

```
48 b8 73 65 74 73 70 61 77 6e 49 39 06 48 8b 74
```

It sits in the 8-byte token chain next to `rareloot`, `auctions` and `newworld`, and is
not listed in the 78-entry help table (hidden alias). The inventory's `spawn` fragment at
file `0x69E4F` is the substring `spawn` inside `setspawn`; there is no standalone
`/spawn` command (`command-inventory-1207.md:258`).

## 9. UNKNOWNs

- **Respawn consumer**: which code reads `client+0xEADC..0xEAE7` when the player respawns
  after death (the `/kill` report has the same gap: `command-1207-kill.md:230-231`). The
  field is written here and by world regeneration, but no reader was traced in this pass.
- **Persistence**: whether the spawn point survives save/load or is synchronised with a
  server - no evidence found either way.
- **Rounding**: the exact function behind the `0x141E7EE30` thunk (floor/round) is
  unresolved; only the saturating i32 cast is proven.
- **Multiplayer**: what the server does with `/spawnpoint` (client has no arm); whether
  the text is forwarded or only the fallback toast is shown.
- **`/setspawn` user-facing behaviour**: identical handler is proven, but whether the
  alias is intended/public is not documented in the help table.
