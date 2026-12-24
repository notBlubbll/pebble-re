# Pebble world size, coordinate limits and wrap/repetition (build 2026121207)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`.

Method: read-only static analysis of the 1207 image with Binary Ninja headless (HLIL + linear
disassembly), `capstone`/`pefile` for targeted immediate scans, plus the repo's own extracted
tables and captures. No client, account, world, save or service was touched; no debugger was
attached. Addresses are VAs (`0x140xxxxxx`); the image base is `0x140000000`.
The 1207 binary differs from the repo-root `Pebble.exe` (older 2026121206 build), so every
address below is for 1207 only.

## Executive summary

Pebble worlds are finite, chunked and (when a per-world flag is set) **toroidal**: the client
stores a world period `S` in chunks at `World+0xc74` (mirrored at `Client+0x9564`), and the
terrain mesher explicitly wraps coordinates with
`pos = origin + round((pos - origin) / (S*16)) * (S*16)` when `World+0xc8f` is 1, so after
`S*16` blocks in X or Z you are back at the same place. The world.bin.gz save format stores
`S` in a `PBW1` header and the loader rejects anything outside `1..=256`, giving a hard
4096 x 4096 block cap for saved worlds (256 x 256 chunks); the client's own world builders
found statically pass 8, 10, 12, 24, 78 or 156 chunks. The "streamed" layout path uses
`S = 156` (2496 x 2496 blocks) and explicitly sets the wrap flag, while the `/tp` command
clamps X/Z to `[0.5, S*16-0.5]` and Y to `[1, 250]`. The repetition at the world edge is
intentional: several embedded terrain presets are described as seamless across world edges
or "wrapped" with matched seams. Vertical extent is only partly proven: Y is clamped to 250
by `/tp` and is a u16 on the wire; no vertical wrap exists in the horizontal wrap block, but
the total build height was not established.

## 1. World period is a per-world i32 (chunks), and the client reads it at +0x9564

The world object is 0x1480 bytes and the client copies its first 0xc98 bytes into
`Client+0x88f0`:

- `sub_14027db2c` HLIL: `memcpy(arg1 + 0x88f0, &var_3df0, 0xc98)` (also
  `*(arg1 + 0x956c) = 0` and `*(arg1 + 0x9574) = 0` right after).
- Therefore `Client+0x9564` = `World+(0x9564-0x88f0)` = **`World+0xc74`**, and
  `Client+0x957f` = **`World+0xc8f`**.
- The World constructor `sub_1407d22e0` HLIL contains the assignment
  `*(arg1 + 0xc74) = arg2` (size taken from its second argument, an i32).

The same field is the horizontal period, not the vertical height: in `sub_140004aca`
(terrain meshing) it is shifted by 4 to convert chunks to blocks and used as the modulus.

## 2. Hard numeric cap: the save format allows 1..=256 chunks per axis (4096 blocks)

`world.bin.gz` is written by `sub_1412c2ac0` and read by `sub_1412c15e0`.

Writer (verbatim disassembly):

```
0x1412c2c0b  mov dword [rax+rdx], 0x31574250      ; "PBW1"
0x1412c2c1b  mov ebx, dword [rdi+0xc74]           ; world size S
0x1412c2c33  mov dword [rax+rdx], ebx             ; write S into the header
```

Loader (verbatim disassembly):

```
0x1412c1aea  cmp dword [rcx], 0x31574250          ; magic "PBW1"
0x1412c1af6  mov esi, dword [rcx+0x4]             ; S from header
0x1412c1af9  lea eax, [rsi-0x1]
0x1412c1afc  cmp eax, 0xff
0x1412c1b01  ja 0x1412c2025                       ; reject
0x1412c1b14  mov edx, esi
0x1412c1b16  call 0x1407d22e0                     ; construct World with size S
```

`(S-1) <= 0xff` is exactly `1 <= S <= 256` chunks, i.e. `16..4096` blocks per horizontal
axis. The rejection target prints an error path; the magic check failure jumps to the same
place (`0x1412c1af0 jne 0x1412c2025`).

Static constructor call sites found by scanning for the size field show the client's own
generators stay well below the cap: 8 (`0x140b743f4 mov edx, 0x8`), 10
(`0x140be9cb4 mov edx, 0xa`), 12 (`0x140bffa84 mov edx, 0xc`), 24
(`0x141289165 mov edx, 0x18`), 78 (`0x141288db9 mov edx, 0x4e`) and 156
(`0x141288efd mov r8d, 0x9c`). The constructor itself does not validate; the 256 cap is
enforced only by the save loader.

## 3. The "streamed" layout uses S = 156 chunks and turns wrapping ON

Layout builder `sub_141288d40` dispatches through the jump table at VA `0x1422216a4`
(`0x141288d90 lea rcx, [rel 0x1422216a4]` / `0x141288d97 movsxd rax, dword [rcx+rax*4]`).
Table entry 3 resolves to `0x141288ec7`, the streamed case (documented in
`_re/commands-1207/command-1207-worldkind.md` and `docs/ENGINE.md` as the
`PEBBLE_LAYOUT=streamed` layout mode).

In that case (verbatim HLIL):

```
case 0x141288ec7
sub_141284fe0(&var_4158, &var_33b8, 0x9c, 0x48, 0x48)
memcpy(arg1, &var_4158, 0xc98)
```

- `0x9c` = 156 chunks = 2496 blocks per axis; `0x48` = 72 is passed twice as an extra
  layout parameter (meaning not established).
- Inside `sub_141284fe0`: `0x141285023 mov edx, ebx` (ebx = r8d = 0x9c) /
  `0x141285025 call 0x1407d22e0` constructs the World with S = 156.
- Immediately after: `0x14128502a mov word [rsp+0xdce], 0x100`. The World base is
  `rsp+0x140` (`0x14128501b lea rcx, [rsp+0x140]`), and `0xdce-0x140 = 0xc8e`, so this
  writes byte `World+0xc8e = 0x00` and **`World+0xc8f = 0x01`** - the wrap flag is enabled
  for this world. `0x141288f2e mov r8d, 0xc98` then copies it into the client.

Confidence: high that the streamed *layout* path is 156 chunks and wrapped. Whether the
wire `joined.home_size` value `"streamed"` selects this same path is **not proven**
(section 7).

## 4. Wrapping is a real coordinate transform (torus), not visual noise

In `sub_140004aca` (terrain meshing), verbatim disassembly:

```
0x140004abd  cmp byte [rsi+0x957f], 0x1     ; World+0xc8f wrap flag
0x140004ac4  jne 0x140004b4c                ; no wrap: use position as-is
0x140004aca  mov eax, dword [rsi+0x9564]    ; S in chunks
0x140004ad0  shl eax, 0x4                   ; period = S*16 blocks
0x140004af3  subps xmm8, xmm15              ; pos - origin
0x140004b0c  divps xmm8, xmm12              ; / period
0x140004b14  call 0x141e7eea8               ; round
0x140004b2b  mulps xmm9, xmm12              ; * period
0x140004b48  addps xmm15, xmm9              ; origin + wrapped delta
```

So with the flag set, X/Z positions are folded modulo `S*16`; walking `S*16` blocks returns
to the same coordinate. The flag-off path (`0x140004b4c`) uses the position unchanged.
This block wraps the two horizontal components only - no Y wrap is present.

## 5. `/tp` coordinate clamps (the same period, plus a Y limit)

`sub_140077e20` parses and clamps teleport coordinates:

```
0x140077e75  mov eax, dword [rsi+0x9564]
0x140077e7b  shl eax, 0x4
0x140077e85  addss xmm7, dword ptr [rip + 0x1ea3e03]   ; -0.5
0x140077e8d  ucomiss xmm7, dword ptr [rip + 0x1ea3e00] ; 0.5
0x140077eb4  movss xmm1, dword ptr [rip + 0x1ea3ddc]   ; 1.0
0x140077ec2  movss xmm6, dword ptr [rip + 0x1ea3dd2]   ; 250.0
```

The constants live at VA `0x141f1bc90`: bytes
`00 00 00 bf 00 00 00 3f 00 00 80 3f 00 00 7a 43`
= `-0.5f, 0.5f, 1.0f, 250.0f`, with another `0.5f` at `0x141f1bc94`.

Result: X,Z are clamped to `[0.5, S*16 - 0.5]` and Y to `[1.0, 250.0]`. With S = 156 that is
`[0.5, 2495.5]`; with the save-format maximum S = 256 it is `[0.5, 4095.5]`. A `/tp` target
outside the world is silently clamped, not rejected. Note this also corrects an earlier
description of `+0x9564` as "world height" (`_re/commands-1207/command-1207-tp.md`): it is
the horizontal period in chunks, and the Y limit is a separate hardcoded 250.

## 6. Repetition is intentional at the world edge

The embedded terrain-preset table describes generators designed around a repeating world
edge (verbatim fragments from `_re/extracted/embedded_tables.jsonl`):

- line 1111 (`world-checkerboard-ground`): `..."repeats seamlessly across world edges"}`
- line 1296 (`world-wrapped-ridge-circuits`): `..."ridge endpoints matched"}`
- line 1297 (`world-wrapped-river-circuits`): `..."level mismatch at most 1"}`

These are preset descriptions, not proof that every preset wraps, but together with the
modulo code they show the repetition is a designed property of the world (a torus), not
renderer noise. Ordinary procedural noise can of course also be periodic; the coordinate
wrap is separate and is the thing that makes the world repeat after `S*16` blocks.

## 7. `HomeSize` enum (legacy / wide / streamed)

The serde metadata table at `0x1422107b8` holds pointers to `legacy`, `wide`, `streamed`.
The deserializer at `0x141134140` matches the string and writes the discriminant as a
2-byte value:

```
0x14113417b  lea r8, [rel 0x1422107b8]
0x141134182  mov r9d, 0x3
0x141134158  mov word [rax], 0x200      ; "streamed" -> discriminant 2
```

Order in the table gives `legacy = 0`, `wide = 1`, `streamed = 2` (the 2 is proven for
streamed; 0/1 follow from table order, high confidence). `home_size` is a field of
`RealmPeekPage` (`docs/WORLD.md:286`:

> `RealmPeekPage` exposes `home_size`, `revision`, `unchanged`, `edits` among its 7 fields

) and was observed on the wire in `joined` frames, always as `"home_size":"streamed"`
(e.g. `_re/captures/session-20261213-004531.log:9846` contains
`..."editable":true,"home_size":"streamed"}`). **No numeric mapping from HomeSize to S was
found**; do not assume `streamed` == 156 without runtime verification.

## 8. Vertical extent

- Proven: `/tp` clamps Y to `[1.0, 250.0]` (section 5); the mesher's wrap block has no Y
  component; block cells on the wire encode Y as a u16 (`docs/PROTOCOL.md` describes the
  `<HHBH` x,z,y,state layout: `Captured ordinary snapshot cells match the seven-byte
  little-endian layout <HHBH>: x, z, y, state.`).
- Evidence that a per-dimension `height` exists but its value is unknown:
  `docs/SAVES.md:358` lists `height` among recovered save field names
  (`... seed, terrain, revision, height, store ...`).
- **Hypothesis (not proven):** total world height is 256 blocks. Supporting hints: the Y
  command clamp is 250, and the chunk save loader allocates 0x2000-byte arrays per chunk
  cell (8192 bytes = 65536 one-bit entries, i.e. a 16x16x256 chunk). A 72 passed to the
  streamed layout (section 3) could alternatively be 72 vertical chunks (1152 blocks), so
  this is genuinely unresolved. Runtime testing (build to the ceiling, read the limit) is
  what would settle it.

## 9. Proven vs hypothesis vs unverified

| Claim | Status | Evidence |
|---|---|---|
| World period S stored at World+0xc74 / Client+0x9564, in chunks | **proven** | ctor `*(arg1+0xc74)=arg2`; `0x140077e75` + `shl 4` |
| X/Z wrap modulo S*16 when World+0xc8f = 1 | **proven (static)** | `0x140004abd`..`0x140004b48` |
| Streamed layout S = 156 and wrap flag = 1 | **proven (static)** | `0x141288ec7` case; `0x14128502a mov word [rsp+0xdce],0x100` |
| Saved worlds limited to 1..=256 chunks (4096 blocks) | **proven (static)** | `0x1412c1af9`..`0x1412c1b01` |
| `/tp` X/Z clamp to S*16, Y clamp to 250 | **proven (static)** | `0x140077e75`..`0x140077ed8` |
| World-edge seam designs in terrain presets | **proven table text** | `embedded_tables.jsonl:1111,1296,1297` |
| HomeSize = legacy/wide/streamed with disc 0/1/2 | **proven** (2 exact; 0/1 order) | `0x1422107b8`, `0x141134158` |
| HomeSize -> numeric S mapping | **unverified** | not found statically |
| Vertical build height | **unverified** (Y clamp 250 proven) | section 8 |
| Wrap flag for worlds loaded from world.bin.gz | **unverified** - the flag is not in the PBW1 header (writer reads only +0xc74) | section 2 |

## 10. Practical answer

- A world is a square of `S x S` chunks, `16*S` blocks on a side, with coordinates
  `0..16S-1`. The save format caps `S` at 256, i.e. **4096 x 4096 blocks**; the streamed
  layout observed in code uses   `S = 156`, i.e. **2496 x 2496 blocks**.
- Worlds **do loop**: with the wrap flag set, X and Z are folded modulo `S*16` (the period
  in blocks), so terrain, entities and block edits repeat after that distance. The
  terrain presets include seam-aware "wrapped" variants because of this. Y does not wrap.
- These are static limits of build 2026121207; no live-client test was run.
