# `/chime` - Pebble build 2026121207

**Target:** `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build and was not used for evidence here.

**Method:** read-only static analysis of the installed 1207 image: PE section mapping with
`pefile`/manual headers, targeted `capstone` disassembly, `.pdata` function bounds, exact
byte/string inspection in `.rdata`, and rip-relative displacement scans with numpy. No Binary
Ninja analysis was started, no client/service was attached or restarted, nothing was modified.
Addresses are VAs in the 1207 image (image base `0x140000000`); `.text` maps as
`VA = file_offset + 0x140000C00`, `.rdata` as `VA = file_offset + 0x140002400`.

**Status labels:** **PROVEN** = read directly from 1207 bytes/instructions; **INFERRED** = follows
from proven pieces but one edge is not traced; **UNKNOWN** = not established.

## Executive summary

`/chime` exists in 2026121207 as help entry 58: `/chime [wind w]` - "hang a wind chime in front of
you; wind: hold the chimes' wind at w (0..2), none: the weather's". The command is dispatched only
in the local-world branch of the chat dispatcher (`client+0x39c8 == -1`) and is handled, together
with `/bugs`, `/fishfx` and `/glassfx`, by one shared ambient-FX handler
`0x140051950-0x140052a7f` (`.pdata` bounds). Two code paths exist: `/chime wind w` writes a global
chime-wind override (`client+0x7958` = flag byte, `client+0x795c` = f32) and prints
`§7The chimes' wind: <w> (none: the weather's).`; `/chime [n]` spawns a wind chime at the player's
position plus `n` times the view direction (default constant `1.5f`), via
`0x14077dc50(world, &pos, &params)`, and prints `§7A wind chime at <x> <y> <z>.`. A later client
update block computes the effective chime wind: override if the flag is set, otherwise a formula
over the weather blend fields `client+0x78bc/0x78c0` (`0.35*a + 0.6*b + 0.3`), clamps it to
`[0, 2]`, and stores it in the global `0x1426d91d0`, which the wind-chime update code reads. No
privilege, owner, gamemode or Magic-Mirror gate was found on the dispatch block or the handler.
The chime's actual audio output could not be proven statically; the `chimes` audio module exists
(`src/chimes.rs` path string) but the exact sound behaviour is UNKNOWN.

## 1. Existence and exact syntax

### 1.1 Help-table entry 58 (PROVEN)

The built-in help table is the 78-entry `(syntax, description)` `&str` array at file
`0x1f370b0` / VA `0x141f394b0`. The inventory records entry 58 verbatim:

> `.opencode-findings/command-inventory-1207.md:104`
> `58 /chime [wind w]                                       - hang a wind chime in front of you; wind: hold the chimes' wind at w (0..2), none: the weather's`

The same strings exist in the duplicated help copy (second client flavour) at file `0x2156135`
/ VA `0x142158535`; targeted read:

> `Pebble.exe:0x2156135` (VA `0x142158535`): `chime [wind w]hang a wind chime in front of you; wind: hold the chimes' wind at `

### 1.2 Dispatch (PROVEN)

The command word (without `/`) is matched by exact length through a relative jump table
(`0x141f1ba3c`, 12 entries):

> `Pebble.exe:0x140069fea (VA)`: `498d45ff  lea rax, [r13 - 1]`
> `Pebble.exe:0x140069fee (VA)`: `4883f80b  cmp rax, 0xb`
> `Pebble.exe:0x140069ff2 (VA)`: `0f8741100000  ja 0x14006b039`
> `Pebble.exe:0x14006a016 (VA)`: `ffe0  jmp rax`

Table entry for length 5 (index 4) is `0xfe14e6cc`, i.e. `0x141f1ba3c + 0xfe14e6cc = 0x14006a108`
(computed from the 1207 bytes). Inside that length-5 chain:

> `Pebble.exe:0x14006a20a (VA)`: `b86368696d  mov eax, 0x6d696863`   (`"chim"`)
> `Pebble.exe:0x14006a20f (VA)`: `413306  xor eax, dword ptr [r14]`
> `Pebble.exe:0x14006a217 (VA)`: `83f165  xor ecx, 0x65`   (`"e"`)
> `Pebble.exe:0x14006a221 (VA)`: `0f849a330000  je 0x14006d5c1`

So `/chime` (length 5) jumps to `0x14006d5c1`. That block forwards the client, the command word and
the argument slice to the handler:

> `Pebble.exe:0x14006d5c1 (VA)`: `488b442440  mov rax, qword ptr [rsp + 0x40]`
> `Pebble.exe:0x14006d5cb (VA)`: `4889f1  mov rcx, rsi`
> `Pebble.exe:0x14006d5ce (VA)`: `4c89f2  mov rdx, r14`
> `Pebble.exe:0x14006d5d7 (VA)`: `e87443feff  call 0x140051950`

### 1.3 Shared ambient-FX handler `0x140051950` (PROVEN)

`.pdata` bounds: `0x140051950-0x140052a7f`. The handler re-matches the command word. Its first
dispatch uses the command length `r8` (4..7) through table `0x141f1ab58`:

> `Pebble.exe:0x1400519dd (VA)`: `4983c0fc  add r8, -4`
> `Pebble.exe:0x1400519e1 (VA)`: `4983f803  cmp r8, 3`
> `Pebble.exe:0x1400519e5 (VA)`: `7616  jbe 0x1400519fd`
> `Pebble.exe:0x140051a0b (VA)`: `41ffe0  jmp r8`

Decoded table `0x141f1ab58` (4 relative i32 entries): length 4 -> `0x140051a0e` (`bugs`), length
5 -> `0x140051b24` (`chime`), length 6 -> `0x140051a44` (`fishfx`), length 7 -> `0x140051aa3`
(`glassfx`). The chime block is:

> `Pebble.exe:0x140051b24 (VA)`: `b86368696d  mov eax, 0x6d696863`
> `Pebble.exe:0x140051b2b (VA)`: `0fb65204  movzx edx, byte ptr [rdx + 4]`
> `Pebble.exe:0x140051b2f (VA)`: `83f265  xor edx, 0x65`
> `Pebble.exe:0x140051b34 (VA)`: `0f8438020000  je 0x140051d72`

## 2. Local vs multiplayer routing (PROVEN branch, INFERRED meaning)

The dispatcher `0x1400685e0-0x140073d0d` first branches on a per-client handle:

> `.opencode-findings/command-1207-fire-waterfx.md:80-81`
> `- `Pebble.exe:0x14006880a (VA)`: `83bec8390000ff  cmp dword ptr [rsi + 0x39c8], -1``
> `- `Pebble.exe:0x140068811 (VA)`: `0f8467160000    je 0x140069e7e``

The je target `0x140069e7e` precedes the length table (`0x140069fea`) and the chime chain
(`0x14006a108`), so `/chime` is reachable only when `client+0x39c8 == -1`. The other branch
(`!= -1`) matches only the 23 multiplayer command names and sends unmatched names to
`That command is unavailable in this session.` (`0x141f43762`):

> `.opencode-findings/command-1207-fire-waterfx.md:87`
> `Pebble.exe:0x1f41362 = b'That command is unavailable in this session.\x07Muted: …'` (VA `0x141f43762`), and

`/chime` is not in either multiplayer name array:

> `.opencode-findings/command-inventory-1207.md:138`
> `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather` (array B; array A at line 136 has no chime either)

The exact meaning of `client+0x39c8` is an inference from its `-1` comparisons and the
multiplayer-only content of the other branch - the type is not named in the binary.

## 3. Gates

| gate | result | evidence |
|---|---|---|
| realm / connection | **YES**: only in the `client+0x39c8 == -1` branch | `0x14006880a cmp dword ptr [rsi + 0x39c8], -1` / `0x140068811 je 0x140069e7e` (quoted above) |
| privilege / owner (`client+0x3790`) | none found | no `0x3790` memory operand anywhere in the dispatch block `0x14006a20a-0x14006a221` or in the full handler `0x140051950-0x140052a7f` (read end to end) |
| gamemode / spectator (`client+0x5ec8`, `0x3878`) | none found | same: no `0x5ec8`/`0x3878` read in the handler or the chime dispatch block |
| mirror (`client+0x3bc0`, item `0x1f4`) | none found | no `0x3bc0` read in the handler; the dispatcher's mirror check belongs to `/visit` (`0x14006a08c cmp byte ptr [rsi + 0x3bc0], 0` per `command-1207-fire-waterfx.md:178`) |
| syntax / length | command length must be 5 (jump table `0x141f1ba3c` entry 4); the handler's own length table `0x141f1ab58` maps 5 to the chime block | `0x14006a016 jmp rax`, `0x140051a0b jmp r8` |
| argument count | `wind` form needs a first arg of exactly length 4 equal to `wind`; the value is parsed only when argc >= 2 | `0x140051d7c cmp rdi, 4` / `0x1400523d6 cmp r10, 2` / `0x1400523da jb 0x140052742` |

No other gate was found. The handler accesses the world at `[client+0x88a0]` without a visible
null check - behaviour with no world loaded is UNKNOWN.

## 4. What the command does

### 4.1 `/chime wind w` - hold the chimes' wind (PROVEN)

After the chime match at `0x140051b34`, the handler checks for the literal first argument `wind`:

> `Pebble.exe:0x140051d72 (VA)`: `4d85db  test r11, r11`
> `Pebble.exe:0x140051d7c (VA)`: `4883ff04  cmp rdi, 4`
> `Pebble.exe:0x140051d83 (VA)`: `41813b77696e64  cmp dword ptr [r11], 0x646e6977`   (`"wind"`)
> `Pebble.exe:0x140051d8a (VA)`: `0f8446060000  je 0x1400523d6`

At `0x1400523d6` the second argument is parsed with the shared f32 parser `0x141e73530`
(returns a packed `Option<f32>` in `rax`: bit 0 set = `None`, upper 32 bits = value - INFERRED from
the consumer code below):

> `Pebble.exe:0x1400523d6 (VA)`: `4983fa02  cmp r10, 2`
> `Pebble.exe:0x1400523da (VA)`: `0f8262030000  jb 0x140052742`
> `Pebble.exe:0x1400523ee (VA)`: `e83d11e201  call 0x141e73530`
> `Pebble.exe:0x1400523f8 (VA)`: `f7d2  not edx`
> `Pebble.exe:0x1400523fa (VA)`: `83e201  and edx, 1`
> `Pebble.exe:0x1400523fd (VA)`: `48c1e820  shr rax, 0x20`

Then:

> `Pebble.exe:0x14005274b (VA)`: `899158790000  mov dword ptr [rcx + 0x7958], edx`
> `Pebble.exe:0x140052751 (VA)`: `89815c790000  mov dword ptr [rcx + 0x795c], eax`

So `client+0x7958` becomes `1` when the value parsed and `0` when it did not (or when `w` was
omitted), and `client+0x795c` receives the f32 bits. The value is **not** range-checked here; the
`0..2` range is enforced later by the clamp in section 5. With `/chime wind` and no `w`, the code
jumps to `0x140052742` (`xor edx, edx`) and stores flag 0 plus a stale register value - harmless
because the flag is 0, but the stored value is not meaningful (UNKNOWN detail).

The message is formatted from the literal at VA `0x141f353eb` and printed:

> `Pebble.exe:0x140052768 (VA)`: `488d157c2cee01  lea rdx, [rip + 0x1ee2c7c]`   (-> `0x141f353eb`)
> `Pebble.exe:0x14005279d (VA)`: `e8ce9e1c00  call 0x14021c670`

The literal bytes (`0x141f353eb`, file `0x1f32feb`) are:

> `15 c2 a7 37` `The chimes' wind: ` `c0 17` ` (none: the weather's).` - i.e.
> `b"\x15\xc2\xa77The chimes' wind: \xc0\x17 (none: the weather's)."`

`0x14021c670` is the chat-line printer (it appends lines to the client chat queue; see
`command-1207-fire-waterfx.md:164-167`). This path then returns - it does **not** spawn a chime
(`0x1400527a2` -> cleanup -> `0x140051d14` return block).

### 4.2 `/chime [n]` - hang a chime (PROVEN code, semantics partly UNKNOWN)

If the first argument is absent or is not exactly `wind`, control reaches `0x140051d90`:

> `Pebble.exe:0x140051d90 (VA)`: `66440f6e1d878dec01  movd xmm11, dword ptr [rip + 0x1ec8d87]`   (-> `0x141f1ab20` = `1.5f`)
> `Pebble.exe:0x140051d99 (VA)`: `4d85d2  test r10, r10`
> `Pebble.exe:0x140051d9c (VA)`: `7422  je 0x140051dc0`
> `Pebble.exe:0x140051dab (VA)`: `e88017e201  call 0x141e73530`
> `Pebble.exe:0x140051db3 (VA)`: `a801  test al, 1`
> `Pebble.exe:0x140051db5 (VA)`: `7509  jne 0x140051dc0`
> `Pebble.exe:0x140051dbb (VA)`: `66440f6ed8  movd xmm11, eax`

The default constant at `0x141f1ab20` is `1.5f` (`00 00 c0 3f`); an optional numeric first
argument replaces it. `xmm11` is then used only in the position computation: the forward
direction components are multiplied by it and added to the player position
(`0x140051f2d mulss xmm13, xmm11` / `0x140051f32 addss xmm9, xmm13` / `0x140051f37 mulss
xmm8, xmm11` / `0x140051f41 mulss xmm1, xmm11` / `0x140051f46 addss xmm7, xmm1`).

Position base: the player position fields are `client+0xe628`, `+0xe62c`, `+0xe630` (the same
6-float position/velocity block that `/waterfx nudge` mutates):

> `.opencode-findings/command-1207-fire-waterfx.md:279-281`
> `- `nudge` mutates the player's position/velocity fields (`0x140062c64`:
>   `0f119e28e60000  movups xmmword ptr [rsi + 0xe628], xmm3`;
>   `0x140062c79`: `0f139638e60000  movlps qword ptr [rsi + 0xe638], xmm2`) - a dev-style`

The view angles come from `client+0xe64c`/`+0xe650` through the sin/cos calls `0x141e7eb80` /
`0x141e7edf0` (0x140051e8d, 0x140051eac, 0x140051f4e-0x140051f67). Exact axis mapping (which
field is yaw/pitch, and how y is chosen) is UNKNOWN.

The spawn itself:

> `Pebble.exe:0x14005207a (VA)`: `488db3a0880000  lea rsi, [rbx + 0x88a0]`   (world handle)
> `Pebble.exe:0x14005209b (VA)`: `4c8d442440  lea r8, [rsp + 0x40]`   (position: 3 ints at rsp+0x58/0x5c/0x60)
> `Pebble.exe:0x1400520a0 (VA)`: `4c8d8c2460010000  lea r9, [rsp + 0x160]`   (spawn params struct)
> `Pebble.exe:0x1400520ab (VA)`: `e8a0bb7200  call 0x14077dc50`
> `Pebble.exe:0x140052148 (VA)`: `488d93f0880000  lea rdx, [rbx + 0x88f0]`
> `Pebble.exe:0x140052152 (VA)`: `e8698c8b00  call 0x14090adc0`

The params struct at `rsp+0x160` is zero-initialised and filled with: `+0x00 = 0`,
`+0x08 = 8`, `+0x10 = 0`, `+0x18 = -1` (`0x140052019-0x140052045`), `+0x90 = 0`
(`0x140051ffc` region), `+0x94 =` a wrapped angle in radians (`0x140052071 movss dword ptr
[rsp + 0x1f4], xmm0`), and a byte `0xb` at `+0xac` with a zero word at `+0xad`
(`0x140051ffc mov byte ptr [rsp + 0x20c], 0xb` / `0x14005200f mov word ptr [rsp + 0x20d], 0`).
What `0xb` denotes, and what `0x14077dc50`/`0x14090adc0` do with it, is UNKNOWN; the chime
update code specifically looks up the model key `wind_chime` (section 6), which makes a wind
chime entity/spawned model the likely result (INFERRED).

Finally the message is built from `0x141f3541b` and printed:

> `Pebble.exe:0x140052193 (VA)`: `488d158132ee01  lea rdx, [rip + 0x1ee3281]`   (-> `0x141f3541b`)
> `Pebble.exe:0x1400521bc (VA)`: `e8afa41c00  call 0x14021c670`

Literal bytes at `0x141f3541b` (file `0x1f3301b`):

> `13 c2 a7 37` `A wind chime at ` `c0 01 20 c0 01 20 c0 01` `.` - i.e.
> `b'\x13\xc2\xa77A wind chime at \xc0\x01 \xc0\x01 \xc0\x01.'`

The three `\xc0\x01` markers are the x/y/z integer arguments (the coords are `cvttss2si`-converted
at `0x140051f6c-0x140051fb2`).

There is no network send in this handler (no call to the multiplayer send helper `0x1411a1a70`;
the only calls are local world/render/chat functions).

## 5. How wind is applied (PROVEN)

The wind value is a **client-global chime wind**, not a per-entity field. A block in the big
client update function `0x14021f4d0-0x1402504a6` computes it:

> `Pebble.exe:0x140228fa0 (VA)`: `80be5879000000  cmp byte ptr [rsi + 0x7958], 0`
> `Pebble.exe:0x140228fa7 (VA)`: `0f8435010000  je 0x1402290e2`
> `Pebble.exe:0x140228fad (VA)`: `f30f10865c790000  movss xmm0, dword ptr [rsi + 0x795c]`
> `Pebble.exe:0x140228fb5 (VA)`: `e94b010000  jmp 0x140229105`

Fallback when no override is set (weather):

> `Pebble.exe:0x1402290e2 (VA)`: `f20f1086bc780000  movsd xmm0, qword ptr [rsi + 0x78bc]`
> `Pebble.exe:0x1402290ea (VA)`: `0f5905ffffcf01  mulps xmm0, xmmword ptr [rip + 0x1cfffff]`   (-> `0x141f290f0` = `0.35f, 0.6f`)
> `Pebble.exe:0x1402290f1 (VA)`: `f30f100de7fccf01  movss xmm1, dword ptr [rip + 0x1cffce7]`   (-> `0x141f28de0` = `0.3f`)
> `Pebble.exe:0x1402290f9 (VA)`: `f30f58c8  addss xmm1, xmm0`
> `Pebble.exe:0x1402290fd (VA)`: `f30f16c0  movshdup xmm0, xmm0`
> `Pebble.exe:0x140229101 (VA)`: `f30f58c1  addss xmm0, xmm1`

i.e. `weather_wind = 0.35*[0x78bc] + 0.6*[0x78c0] + 0.3`. `0x78bc/0x78c0` are the weather blend
fields that the `/weather now` path also writes:

> `.opencode-findings/command-1207-weather.md:28`
> `client+0x78e4 = kind, client+0x78e5 = subkind, and with now the blend fields 0x78bc/0x78c0/0x78c4/0x78d8/0x78e6/0x78ea/0x7850),`

Then the clamp `[0, 2]` and the global store:

> `Pebble.exe:0x140229105 (VA)`: `0f57c9  xorps xmm1, xmm1`
> `Pebble.exe:0x140229108 (VA)`: `f30f5fc8  maxss xmm1, xmm0`
> `Pebble.exe:0x14022910c (VA)`: `0f2e0dcdfecf01  ucomiss xmm1, dword ptr [rip + 0x1cffecd]`   (-> `0x141f28fe0` = `2.0f`)
> `Pebble.exe:0x140229117 (VA)`: `b900000040  mov ecx, 0x40000000`
> `Pebble.exe:0x14022911c (VA)`: `0f46c8  cmovbe ecx, eax`
> `Pebble.exe:0x140229122 (VA)`: `890da8004b02  mov dword ptr [rip + 0x24b00a8], ecx`   (-> global `0x1426d91d0`)

This is exactly the `(0..2)` range promised by the help text, and it explains why `/chime wind 5`
or `/chime wind -1` are clamped rather than rejected.

Two code sites read the global `0x1426d91d0`:

> `Pebble.exe:0x1412c89cd (VA)`: `f3440f5935fa074101  mulss xmm14, dword ptr [rip + 0x14107fa]`   (-> `0x1426d91d0`)
> `Pebble.exe:0x1412c9143 (VA)`: `f3440f101d84004101  movss xmm11, dword ptr [rip + 0x1410084]`   (-> `0x1426d91d0`)

They belong to the wind-chime update helpers `0x1412c86e0-0x1412c90a7` and
`0x1412c90c0-0x1412c92bc` (`.pdata`). The first function looks up the `wind_chime` model by name:

> `Pebble.exe:0x1412c87c4 (VA)`: `49b977696e645f636869  movabs r9, 0x6968635f646e6977`   (`"wind_chi"`)
> `Pebble.exe:0x1412c881d (VA)`: `4981f36d650000  xor r11, 0x656d`   (`"me"`)

and multiplies its oscillation amplitude by the global wind (`0x1412c89cd` above). The exact
visual/audio split of these two functions is UNKNOWN.

## 6. Observable effects

- **Chat feedback (PROVEN).** `§7The chimes' wind: <w> (none: the weather's).` (`0x141f353eb`) for
  the `wind` form, and `§7A wind chime at <x> <y> <z>.` (`0x141f3541b`) after a spawn. Both go
  through `0x14021c670`.
- **World object (PROVEN call, INFERRED identity).** `0x14077dc50` is called with the world
  handle, the computed position and a 0xB0-byte params struct; `0x14090adc0` is called
  afterwards. The params contain a byte `0xb` at `+0xac` and a wrapped angle at `+0x94`
  (semantics UNKNOWN). The wind-chime update code looks up the model key `wind_chime`, which is
  an entity model key (`docs/ENTITIES.md:79`):
  > `docs/ENTITIES.md:79`: `large_grave cross_grave broken_grave wreath wind_chime lantern_off`
- **Wind override state (PROVEN).** `client+0x7958` (flag byte) / `client+0x795c` (f32) are
  written only by `/chime wind` (byte-pattern scan of `.text` finds exactly one writer pair,
  `0x14005274b`/`0x140052751`, and two readers, `0x140228fa0`/`0x1402290d5`).
- **Audio: UNKNOWN.** The audio module list includes `chimes`:
  > `docs/ENGINE.md:55`: `- **Audio** — audio (9, :54), music, chimes, sounddemo, hearing,`

  and the binary contains the module path `src/chimes.rs` next to the strings
  `wind_chime` and `chime_` (file `0x222d43d` region, VA `0x1422d83d` region:
  `wind_chimesrc/chimes.rs` ... `chime_`). The `wind_chime` model registration also appears in
  an older-build dump:
  > `_re/decompiled/sub_1401fe480__1402007ca.c:884`
  > `sub_1411c1e60(r15_1 + 0x6550, "wind_chimeNewestFavourites firstA to Zdrop_splash", 0xa, 0x3e3851ec, 0.75f, 0, 0)`

  Whether the placed chime emits sound, which sound, and how wind modulates it could not be
  established statically - UNKNOWN.
- The `wind_chime` item (id 499) is related data but is not what `/chime` gives or places:
  > `docs/ITEMS.md:563`: `| 499 (0x1f3) | wind_chime | Wind Chime | not established | 0x1410b4674 |`

## 7. Unknowns

- **UNKNOWN:** the exact meaning of the numeric form `/chime <n>`. The code uses `n` (default
  `1.5f`) to scale the forward direction when computing the spawn position; the help text only
  documents `wind w`, so whether `n` is a distance or an undocumented wind argument is not proven.
- **UNKNOWN:** what the spawned object is at the type level and what params byte `0xb` at
  `+0xac` means; `0x14077dc50` / `0x14090adc0` were not decompiled.
- **UNKNOWN:** audio behaviour of wind chimes and how `0x1426d91d0` splits between animation and
  sound.
- **UNKNOWN:** initial value of `client+0x7958` before any `/chime wind` (the field is only
  written by this command in the scanned code, so it is presumably zero-initialised, but that was
  not proven).
- **UNKNOWN:** behaviour when no world is loaded - `[client+0x88a0]` is used without a null check.
- **UNKNOWN:** exact axis mapping of the player position/rotation fields used for placement.
- **UNKNOWN:** whether the server has any `/chime` handling (this is a client-only analysis; the
  command is local and sends nothing).
- **UNKNOWN:** why the same handler serves `/bugs`, `/fishfx` and `/glassfx` - it is a shared
  ambient-FX handler, but the grouping rationale is not established.

## 8. Reused sources

- `.opencode-findings/command-inventory-1207.md` (entry 58, multiplayer arrays, help-table addresses)
- `.opencode-findings/command-1207-fire-waterfx.md` (dispatcher branch `0x39c8`, chat printer, position fields)
- `.opencode-findings/command-1207-weather.md` (weather blend fields `0x78bc/0x78c0/0x78c4`)
- `docs/COMMANDS.md:150`, `docs/ENTITIES.md:79`, `docs/ITEMS.md:563`, `docs/ENGINE.md:55`
- `_re/decompiled/sub_1401fe480__1402007ca.c:884` (older-build model registration)
