# `/damage` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build - every address below is for the installed 2026121207 image.

Method: read-only static analysis - `pefile` section mapping, Capstone 5.0.7 disassembly of targeted
VA ranges, relative jump-table resolution, string reads, plus the existing decompiled dumps under
`_re/decompiled/` and prior findings. No Binary Ninja analysis was started, no bn server was running,
nothing was attached to or restarted, and no file, save, asset or tracked file was modified.
Addresses are `file offset / VA`; the `.text` mapping is `VA = file + 0xC00 + 0x140000000`,
`.rdata` is `VA = file + 0x2400 + 0x140000000`.

## Executive summary

- `/damage` **exists** in 2026121207: help-table entry 38 (`/damage <amount>` -
  `take a blow from the front (a raised sword blocks half)`), and a real dispatcher arm at
  `0x14006AB46`-`0x14006AB5B` that matches the 6-byte command name `damage` and jumps to the
  handler at `0x14006C4BD`.
- **Syntax:** `/damage <amount>`. The amount is a signed decimal integer parsed by `0x1400282F0`;
  when the argument is missing or unparseable the amount silently defaults to **2**; the value is
  clamped to **1..40** (`0x14006C4DB`-`0x14006C4EE`).
- **Effect:** the handler builds a hit origin ~2 units in front of the player from the player
  position (`client+0xE628` x/y, `+0xE630` z) and view angles (`+0xE64C`, `+0xE650`), then calls the
  local damage function `sub_1401FE480(client, amount, &hit, "hurt", 4, 0x29)` (`0x14006C5C4`).
  That function subtracts the (armour-reduced) amount from health at `client+0xE67C`
  (`0x140200588`), sets a 0.5 s hurt cooldown at `+0xE684` (`0x14020058F`) and runs death handling
  when health reaches 0.
- **Gates:** the arm itself reads no privilege/owner byte, no gamemode, no realm key, no mirror
  byte and no test-realm state. `sub_1401FE480`'s only early-outs are `damage <= 0`, already dead,
  and hurt cooldown (`0x1401FE4D9`, `0x1401FE4E4`, `0x1401FE4F1`-`0x1401FE500`). The outer
  dispatcher gates (session flag `client+0xEE10` + connection predicate `0x1411B0390`, classifier
  `0x1411E3780`) apply exactly as for the sibling local commands.
- **Local vs multiplayer:** `/damage` is not one of the 23 names in the two static multiplayer
  command arrays; the arm performs no network send and only touches local client state. It is a
  purely local command like `/pickup`, which is matched in the same 6-char name bucket.
- **"A raised sword blocks half" is NOT confirmed.** No `0.5` float multiplier of damage exists
  anywhere in `sub_1401FE480`; the only halving is the integer `(damage >> 1) + 1` passed to an
  inventory/item routine at `0x1401FE806`-`0x1401FE80C` on a shield-block path that plays the
  `shield_block` effect (`0x1401FEB6D`). That is consistent with block **durability** cost, not
  damage reduction. Whether the block path skips the health subtraction is **UNKNOWN**.

## 1. Existence and help entry

Help descriptor table at file `0x1F370B0` / VA `0x141F394B0`; entry 38 is row pair 76/77
(entry index == row pair index, `command-inventory-1207.md:42-43`: "Descriptor table file
`0x1f370b0` / VA `0x141f394b0`, 156 rows of `(ptr,len)` = 78 entries. Rows alternate syntax,
description."). Read from the 1207 image in this pass:

- row 76: `ptr 0x141F389CE len 16` -> `/damage <amount>`
- row 77: `ptr 0x141F389DE len 55` -> `take a blow from the front (a raised sword blocks half)`

The same inventory entry reads:

> `.opencode-findings/command-inventory-1207.md:84` - "38 /damage <amount>                                     - take a blow from the front (a raised sword blocks half)"

A byte-identical duplicate of the help strings exists in the second help-table copy: the syntax
string starts at file `0x2155AFE` (VA `0x142157EFE`) in the 1207 image
(`command-inventory-1207.md:19-21`: "An identical copy of strings+table exists at file `0x2155203`
and `0x21565f0` / VA `0x1421589f0`").

Note: the 6-byte string `damage` is also compared as a serde field name in the `Hit` deserializer
at `0x1406192BD` (context: `1406192bf  b964616d61  mov ecx, 0x616d6164` / `1406192ca  81f167650000  xor ecx, 0x6567`)
- that is protocol deserialization (`pvp-protocol-1207.md:97-99`: "Field names: `damage`, `from`, `ranged`, `effect`"),
not command dispatch. The only command-name match for `damage` in `.text` is the arm in section 2.

## 2. Dispatch in the chat-command dispatcher

Dispatcher function: `0x1400685E0`-`0x140073D0D` (PE `.pdata` function range; confirmed in this pass
by parsing the `.pdata` RUNTIME_FUNCTION for RVA `0x6AB46`, which reports `func RVA 0x685e0 0x73d0d`).
Sibling research uses the same range:

> `.opencode-findings/command-1207-pickup.md:67-70` - "The name is matched in the local dispatcher function `0x1400685E0`-`0x140073D0D` (PE `.pdata` function range). The dispatcher indexes a 12-entry relative jump table at `0x141F1BA3C` by command-name length (`0x14006A00F: movsxd rax, dword ptr [rcx + rax*4]`, `0x14006A016: jmp rax`); entry for length 6 is `0x14006AAF0`."

Verified in this pass: the command text is split into name + arguments at `0x140069FAA`
(`call 0x1403CADe0`, `mov r14, [rsp+0x400]` = name pointer, `mov r13, [rsp+0x408]` = name length), then:

```
140069fea  498d45ff           lea rax, [r13 - 1]
140069fee  4883f80b           cmp rax, 0xb
140069ff2  0f8741100000       ja 0x14006b039
140069ff8  4c8d45ff           lea r8, [rbp - 1]
140069ffc  488d5710           lea rdx, [rdi + 0x10]
14006a000  4c8bb42400040000   mov r14, qword ptr [rsp + 0x400]
14006a008  488d0d2d1aeb01     lea rcx, [rip + 0x1eb1a2d]
14006a00f  48630481           movsxd rax, dword ptr [rcx + rax*4]
14006a013  4801c8             add rax, rcx
14006a016  ffe0               jmp rax
```

Table at `0x141F1BA3C` (resolved in this pass): index 0 -> `0x14006A018`, index 1 (len 2) ->
`0x14006AAA5`, index 5 (len 6) -> `0x14006AAF0`, index 7 (len 8) -> `0x14006A92F`,
index 10 (len 11) -> `0x14006B010`. For the name `damage` (length 6) the bucket entry is
`0x14006AAF0`; inside that chain the arm is:

```
14006ab46  b864616d61         mov eax, 0x616d6164
14006ab4b  413306             xor eax, dword ptr [r14]
14006ab4e  410fb74e04         movzx ecx, word ptr [r14 + 4]
14006ab53  81f167650000       xor ecx, 0x6567
14006ab59  09c1               or ecx, eax
14006ab5b  0f845c190000       je 0x14006c4bd
```

`0x616D6164` = `dama`, `0x6567` = `ge`, so the compare is exactly the 6 bytes `damage` against the
name at `[r14]`. No explicit length compare is emitted at the site because the length bucket
already guarantees 6 (same observation as `command-1207-pickup.md:81-83`: "Note the compare checks
only the 6 bytes; no explicit length compare is emitted at this site (length bucket already
guarantees 6)."). The immediately following arm is `/pickup`:

```
14006ab61  b87069636b         mov eax, 0x6b636970
14006ab66  413306             xor eax, dword ptr [r14]
14006ab69  410fb74e04         movzx ecx, word ptr [r14 + 4]
14006ab6e  81f175700000       xor ecx, 0x7075
14006ab74  09c1               or ecx, eax
14006ab76  0f84ae1e0000       je 0x14006ca2a
```

## 3. Syntax and argument handling (arm at `0x14006C4BD`)

```
14006c4bd  bb02000000         mov ebx, 2
14006c4c2  48837c244000       cmp qword ptr [rsp + 0x40], 0
14006c4c8  7427               je 0x14006c4f1
14006c4ca  488b4f10           mov rcx, qword ptr [rdi + 0x10]
14006c4ce  488b5718           mov rdx, qword ptr [rdi + 0x18]
14006c4d2  e819befbff         call 0x1400282f0
14006c4d7  a801               test al, 1
14006c4d9  7416               je 0x14006c4f1
14006c4db  83fa02             cmp edx, 2
14006c4de  b801000000         mov eax, 1
14006c4e3  0f4dc2             cmovge eax, edx
14006c4e6  83f828             cmp eax, 0x28
14006c4e9  bb28000000         mov ebx, 0x28
14006c4ee  0f4cd8             cmovl ebx, eax
```

- `[rsp+0x40]` is the argument count (`command-1207-pickup.md:100`: "`[rsp + 0x40]` is the argument count (set from `r8` at `0x06A6BB: mov qword ptr [rsp + 0x40], r8`)").
- `[rdi+0x10]` / `[rdi+0x18]` are the first argument's pointer / length.
- `0x1400282F0` is a signed decimal integer parser: it accepts an optional `+`/`-` (`cmp eax, 0x2b`, `cmp eax, 0x2d`), 1-8 digits (`cmp rdx, 8; jae 0x140028491` overflow path), and returns `al = 1` on success with the value in `edx` (`test al, 1` at `0x14006C4D7`).
- Clamp: `max(parsed, 1)` then `min(..., 40)` - `cmp edx, 2 / cmovge eax, edx` yields 1 for 0/negative/1; `cmp eax, 0x28 / cmovl ebx, eax` caps at 40.
- Missing argument or parse failure leaves `ebx = 2`. No usage string is printed by this arm (unlike `/pickup`, which prints `§cUsage: /pickup ...` on no argument; `command-1207-pickup.md:94-97`).

So `/damage`, `/damage 5`, `/damage -3` (=1) and `/damage 999` (=40) are the observable syntax; extra words after the number make the parse fail and silently give 2.

## 4. Local-vs-multiplayer routing

`/damage` is not in the two static multiplayer command-name arrays (`0x1422182F0`,
`0x142218418`; `command-inventory-1207.md:135-142` lists the 23 names - `damage` is absent).
The arm does no network send: its only call is the local damage function (section 5).

The dispatcher's session routing before the name chain (all addresses verified in this pass):

```
140068f34  80b810ee000000     cmp byte ptr [rax + 0xee10], 0
140068f3b  0f84f9040000       je 0x14006943a
140068f41  488b8c24a0010000   mov rcx, qword ptr [rsp + 0x1a0]
140068f49  e842741401         call 0x1411b0390
140068f4e  84c0               test al, al
140068f50  0f84e4040000       je 0x14006943a
```

- If `client+0xEE10 == 0`, or the connection predicate `0x1411B0390` fails, control goes to the
  restricted chain at `0x14006943A` (full-token compares such as `/lb`, `/ah`, `/realm`, `/reply`,
  `/visit`, `/friend`, `/unmute`). Anything unmatched there prints at `0x140069A01`
  (`lea rdx, [rip+0x1ED9D5A]`, `r8d = 0x2C`): `That command is unavailable in this session.`
  `/damage` is not in that restricted chain, so in that state it is unavailable.
- Otherwise the connected path runs the classifier:

```
1400693e6  e895a31700         call 0x1411e3780
1400693eb  84c0               test al, al
1400693ed  488b742438         mov rsi, qword ptr [rsp + 0x38]
1400693f2  0f8480000000       je 0x140069478
```

`0x140069478` prints the 0x62-byte string at `0x141F439E3`,
`That command is unavailable in the connected test realm. /test returns you to your previous realm.`
(the exact session state that selects this branch is not fully decoded;
`command-1207-test.md:234`: "The exact allowlist and the state byte that selects this branch are **not fully decoded**.").

For a 7-byte token the classifier `0x1411E3780` (length jump table at `0x14220D1E0`, len-7 arm
`0x1411E3A44`) only special-cases `/reload`:

```
1411e3a44  b82f72656c         mov eax, 0x6c65722f
1411e3a49  3301               xor eax, dword ptr [rcx]
1411e3a4b  ba6c6f6164         mov edx, 0x64616f6c
1411e3a50  335103             xor edx, dword ptr [rcx + 3]
1411e3a53  09c2               or edx, eax
1411e3a55  0f95c0             setne al
1411e3a58  c3                 ret
```

`setne al` returns 1 for every len-7 token except `/reload`, so `/damage` passes the classifier and
continues to the common parser/dispatch at `0x140069F46` -> table `0x141F1BA3C` -> the arm of
section 2.

- `client+0xEE10` is a state byte written to 1 when entering a world/session
  (`14020b900  c68710ee000001  mov byte ptr [rdi + 0xee10], 1`,
  `1402924eb  41c68710ee000001  mov byte ptr [r15 + 0xee10], 1`) and to 0 on leave/reset
  (`1401fdb5d  c68610ee000000  mov byte ptr [rsi + 0xee10], 0`). Its exact semantics
  (in-world vs connected) are **UNKNOWN**; `/test` and `/tp` also require it to be `== 1`
  (`command-1207-test.md:66`: "| `0x14014c900` | `cmp byte ptr [rsi + 0xee10], 1` |").
- A separate operator chain gated on `client+0x5EC8 == 1 && client+0x5ECA != 0`
  (`0x140068B9A`-`0x140068BAD`) matches server commands `/tp`, `/op`, `/gm`, `/ban`, `/kick`,
  `/deop`, `/unban`, `/gamemode`, `/visit`; `/damage` is not in it
  (`command-1207-pickup.md:190-192`: "Further compares in the same block cover `/op`, `/gm`, `/ban`, `/kick`, `/deop`, `/unban`, `/gamemode`, `/visit`; anything not matched falls through to `0x140068D83`, which continues the local/other handling.").

Net: `/damage` runs locally in the dispatcher path; it is never forwarded as a server command
by this code. Whether an official server would accept or reject any client-side effect is
server policy and **UNKNOWN** - the client performs no permission check (section 5).

## 5. Gates

In the arm `0x14006C4BD`-`0x14006C5C9`: only `argc == 0` (default amount) and the integer parse -
no privilege/owner (`client+0x3790`), mirror (`+0x3BC0`), realm (`+0x3BC8`), gamemode, spectator or
test-realm read appears.

In the damage function `sub_1401FE480` (`0x1401FE480`-`0x1402007CA`) the only early-outs are:

```
1401fe4d9  85d2               test edx, edx
1401fe4db  0f8e63370000       jle 0x140201c44
1401fe4e1  4989cf             mov r15, rcx
1401fe4e4  80b9e2e6000000     cmp byte ptr [rcx + 0xe6e2], 0
1401fe4eb  0f8553370000       jne 0x140201c44
1401fe4f1  f3410f108784e60000 movss xmm0, dword ptr [r15 + 0xe684]
1401fe4fa  0f57c9             xorps xmm1, xmm1
1401fe4fd  0f2ec1             ucomiss xmm0, xmm1
1401fe500  0f873e370000       ja 0x140201c44
```

i.e. damage <= 0, already dead (`+0xE6E2`), hurt cooldown (`+0xE684`) > 0. No gamemode/privilege gate
before the health subtraction; the gamemode slots only select hurt-sound behaviour
(`pvp-protocol-1207.md:115-124`: "game-mode values are `u16` in the range `0x281..0x283` ... those checks select the hurt-sound path / pitch, they do **not** gate the health subtraction above.").

The decompiled dump confirms the same guards:

> `_re/decompiled/sub_1401fe480__1402007ca.c:19-20` - "if (arg2 s<= 0)\n    return"
> `_re/decompiled/sub_1401fe480__1402007ca.c:24` - "if (*(arg1 + 0xe6e2) != 0 || (*(r15_1 + 0xe684))[0] > 0f)\n    return"

## 6. Observable effects

### 6.1 Hit origin - "from the front"

```
14006c4f1  f30f10be30e60000   movss xmm7, dword ptr [rsi + 0xe630]
14006c4f9  f30f10864ce60000   movss xmm0, dword ptr [rsi + 0xe64c]
14006c501  660f6eb650e60000   movd xmm6, dword ptr [rsi + 0xe650]
...
14006c5a2  c644242829         mov byte ptr [rsp + 0x28], 0x29
14006c5a7  48c744242004000000 mov qword ptr [rsp + 0x20], 4
14006c5b0  4c8d0d9f52ec01     lea r9, [rip + 0x1ec529f]
14006c5b7  4c8d842480000000   lea r8, [rsp + 0x80]
14006c5bf  4889f1             mov rcx, rsi
14006c5c2  89da               mov edx, ebx
14006c5c4  e8b71e1900         call 0x1401fe480
```

`client+0xE628` (x,y) / `+0xE630` (z) are the player position and `+0xE64C` / `+0xE650` the view
angles (`command-1207-pickup.md:238-239`: "0x14006DFFE: movss      xmm0, dword ptr [r15 + 0xe64c]   ; view angle 1" /
"0x14006E007: movss      xmm6, dword ptr [r15 + 0xe650]   ; view angle 2"). Two `sin/cos` calls
(`0x141E7EB80`) produce a direction; the result written at `[rsp+0x84]` (x,y) and `[rsp+0x8C]` (z)
is `player position + 2 * direction` (`addps xmm8, xmm8; addps xmm8, xmm0` at
`0x14006C57D`-`0x14006C581` and `subss xmm7, xmm0` at `0x14006C564`). So the simulated blow
originates ~2 units in front of the player - matching the help text "take a blow from the front".

The stack struct at `[rsp+0x80]` is `{ dword 1; float x; float y; float z; }`
(`14006c597  c784248000000001000000  mov dword ptr [rsp + 0x80], 1`). The call is
`sub_1401FE480(client, amount, &struct, "hurt" (0x141F31856), 4, 0x29)` - `r9` points at the
4-byte string `hurt` (`0x141F31856`, read in this pass: `b'hurt\x00...'`), `[rsp+0x20] = 4` is its
length, `[rsp+0x28] = 0x29` is an additional scalar argument whose meaning is **UNKNOWN**.

### 6.2 Damage application

```
140200588  4129af7ce60000     sub dword ptr [r15 + 0xe67c], ebp
14020058f  41c78784e600000000003f mov dword ptr [r15 + 0xe684], 0x3f000000
```

- Health at `client+0xE67C` is reduced by the final `ebp`; the hurt cooldown is set to
  `0x3F000000` = 0.5 s.
- Before that, `ebp` can be reduced by armour: `_X_1 = (1f - min(armour*0.04, 0.8)) * damage * factor`
  (`_re/decompiled/sub_1401fe480__1402007ca.c:673`: "float _X_1 = (1f - __minss_xmmss_memss(float.s(zx.q(rax_57)) * 0.0399999991f, 0x3f4ccccd)) * float.s(rbp_1) * zmm0_9"),
  where `factor` comes from `sub_141286600` (`0x1401FF...`). The exact armour formula is outside
  this command's scope and only partially decoded.
- On health <= 0 the function clamps to 0 (`*(r15_1 + 0xe67c) = 0` in the dump at line 1225),
  sets the dead flag and builds the death screen. The prior PvP report summarises the same:

> `.opencode-findings/pvp-protocol-1207.md:115-117` - "Local damage application function `sub_1401fe480` (0x1401fe480):\n   - damage argument is `arg2`, subtracted from health at `[this+0xe67c]`\n     unconditionally (HLIL line `*(r15_1 + 0xe67c) -= rbp_1`)."

## 7. "A raised sword blocks half" - what the static evidence shows

This claim is **not confirmed**. In `sub_1401FE480`:

- There is no `0.5` float multiplier on damage. The only `0x3F000000` constant is the cooldown
  write (`0x14020058F`); grep of the dump for `0.5`/`3f000000` yields only lines 1071 and 1218
  (`*(r15_1 + 0xec1c) = __maxss ... 0x3f0ccccd`, a 0.55 clamp).
- The only halving of the damage value is integer:

```
1401fe7f1  4180bf11ee000000   cmp byte ptr [r15 + 0xee11], 0
1401fe7f9  0f85ac020000       jne 0x1401feaab
1401fe7ff  498d8f506d0000     lea rcx, [r15 + 0x6d50]
1401fe806  d1ed               shr ebp, 1
1401fe808  ffc5               inc ebp
1401fe80a  89ea               mov edx, ebp
1401fe80c  e8cf8ae700         call 0x1410772e0
```

`client+0x6D50` is the inventory vector (`command-1207-give.md:134`: "`arg1+0x6d50` is the same inventory vector used by `/home`'s mirror count and by the creative-stack path.").
`sub_1410772E0` reads an item id at `[inv+0x188]`, looks it up (`call 0x1410ACE70`), and reads
item fields such as `[def+0x2C]`, `[item+0x180]`, `[item+0x184]`, `[item+0x18A]` - an
item/durability routine. Passing `damage/2 + 1` is consistent with the block **costing half the
damage as durability**, but the routine's exact contract is **UNKNOWN**.

- The block effect path is real:

```
1401feb6d  488d15d1dbd301     lea rdx, [rip + 0x1d3dbd1]
1401feb74  41b80c000000       mov r8d, 0xc
1401feb7a  e8e132fc00         call 0x1411c1e60
1401feb7f  41c787a4ec00000000803f mov dword ptr [r15 + 0xeca4], 0x3f800000
```

`rdx` targets the string `shield_block` (file `0x1F3A345` / VA `0x141F3C745`, read in this pass),
`r8d = 0xC` is its length, `0x1411C1E60` is the sound/effect dispatcher on `client+0x6550`, and
`client+0xECA4` is set to 1.0 (block animation timer). The decompiled dump matches:

> `_re/decompiled/sub_1401fe480__1402007ca.c:516` - "zmm9_1, zmm10_1 = sub_1411c1e60(r15_1 + 0x6550, "shield_block", 0xc, zmm3, zmm0_3.d, 0, 0)"

Whether a successful block bypasses the health subtraction at `0x140200588` or merely plays the
effect and still applies the hit is **UNRESOLVED** - the HLIL has a `return` inside that path
(`sub_1401fe480__1402007ca.c:578`) before the subtraction label
(`sub_1401fe480__1402007ca.c:1069-1070`: "label_140200588:\n*(r15_1 + 0xe67c) -= rbp_1"), but the
address-level disassembly at `0x1401FEB7F` continues into knockback math, so the HLIL shape alone
is not conclusive. Dynamic testing (block with a sword, then `/damage N`, compare health delta) or a
full control-flow reconstruction of `sub_1401FE480` would resolve it.

## 8. Unknowns

| # | Unknown | What would resolve it |
|---|---|---|
| 1 | Does a raised sword actually halve/prevent the health loss? | Dynamic test: hold block, `/damage 10`, read `client+0xE67C` before/after; or full HLIL CFG of `sub_1401FE480`. |
| 2 | Contract of `sub_1410772E0` (durability? block eligibility?) | Decompile `0x1410772E0` and its callees. |
| 3 | Meaning of `client+0xEE10`, `+0xEE11`, `+0x5EC8/0x5ECA`, `+0x9804` | Per-field writer/reader recovery (writers for `0xEE10`: `0x14020B902`, `0x1402924EB`, `0x1401FDB5D`). |
| 4 | Hit-struct field `1` and stack arg `0x29` | Cross-reference other `sub_1401FE480` callers (`0x1402386C5` is another) and compare their arguments. |
- | 5 | Whether an official multiplayer server permits the local self-damage | Server-side policy; no server binary exists here. |
| 6 | Exact armour reduction formula applied to `ebp` | Decompile `0x1401FF...` region and `sub_141286600`. |

## 9. Cross-check with prior research

| prior claim | status in this pass |
|---|---|
| Help entry 38 `/damage <amount>` (`command-inventory-1207.md:84`) | **confirmed**, descriptor rows 76/77 read directly (syntax `0x141F389CE` len 16, description `0x141F389DE` len 55) |
| `/pickup` matched in the length-6 bucket of table `0x141F1BA3C` (`command-1207-pickup.md:67-78`) | **confirmed and extended**: `/damage` is in the same bucket, arm `0x14006AB46` immediately before `/pickup` `0x14006AB61` |
| `sub_1401FE480` subtracts `arg2` from `[this+0xe67c]` unconditionally, cooldown 0.5 (`pvp-protocol-1207.md:115-124`) | **confirmed at the address level**: `0x140200588` / `0x14020058F` |
| `/damage` "blocks half" (help text) | **UNCONFIRMED** - see section 7; no 0.5 damage multiplier found |

No player data, credentials or private captures were read for this report.
