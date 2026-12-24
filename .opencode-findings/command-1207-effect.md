# /effect - Pebble 2026121207

Target (read only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Address convention: VA = file offset + `0x140002400` (image base `0x140000000`). All evidence below is
read-only Capstone disassembly of that image; no client, save or asset was touched.

## Executive summary

`/effect` exists as help entry 39 (0-based; rows 78/79 of the help &str tables) and is dispatched from the
length-6 token chain in the main command dispatcher: the compare `mov eax,0x65666665` / `xor [r14]` /
`movzx ecx,word [r14+4]` / `xor ecx,0x7463` at VA `0x14006aca4` jumps to `0x1400701b1`, which calls the
handler `0x140063cf0` (range `0x140063cf0-0x1400643de`). The handler accepts `clear` plus seven potion
names - `poison`, `healing`, `regeneration`, `swiftness`, `leaping`, `night_vision`, `strength` - with an
optional `[seconds]` parsed as **f32** (Rust float parser), defaulted from a 72-byte-stride table and
clamped to a minimum of `1.0`. `poison` and the five timed potions are stored in a Vec at `client+0xe2b8`
(cap) / `+0xe2c0` (ptr) / `+0xe2c8` (len) as 8-byte entries `{u8 kind, f32 seconds}`; `healing` is an
instant +8 HP capped at max health and is never stored. `clear` only sets the length to 0 and prints
`§7Effects cleared.`. The command is purely local: no network send exists in the dispatch arm or in the
handler. No privilege, gamemode, realm or mirror gate is consulted anywhere in that path.

## 1. Existence and help entry

Help command index 39 (0-based) = table rows 78/79, 16-byte `&str` rows (`{ptr,len}`):

- Name `"/effect <potion|clear> [seconds]"` at VA `0x141f38a15` (file `0x1f36615`), referenced from row 78
  (`0x141f39990`, file `0x1f37590`).
- Description `"take a potion's effect (e.g. /effect night_vision)"` at VA `0x141f38a35`
  (file `0x1f36635`), referenced from row 79 (`0x141f399a0`, file `0x1f375a0`).
- A second help table (base file `0x21565f0`) duplicates both rows at file `0x2156ad0`/`0x2156ae0`
  (name VA `0x142157f45`, desc VA `0x142157f65`).

The caller's help anchors are therefore correct, but "entry 39" means command index 39, i.e. rows 78 and
79, not row 39.

The usage literal (printed on bad input) starts at VA `0x141f35fca` (file `0x1f33bca`), length `0x67`
(103):

```
§cUsage: /effect <healing|regeneration|swiftness|leaping|night_vision|strength|poison|clear> [seconds]
```

The caller's anchor `0x141f35fd4` points 10 bytes into that string (at `/effect`), not at its start.
The same usage text is already recorded in the repo:

- docs/ITEMS.md:891
  > `Usage: /effect <healing|regeneration|swiftness|leaping|night_vision|strength|poison|clear> [seconds]`

## 2. Dispatch path (compare -> handler, proven with Capstone)

The only `"effe"` 4-byte immediate in the whole image is at `0x14006aca5` (a full-binary search for
`65 66 66 65` finds exactly three sites: `0x14006aca5`, `0x1406192f6`, `0x1406193db`).

In the main dispatcher (function `0x1400685e0`):

```
14006ac89: b869676e69            mov eax, 0x696e6769        ; "igni" + ...
14006ac8e: 413306                xor eax, dword ptr [r14]
14006ac91: 410fb74e04            movzx ecx, word ptr [r14 + 4]
14006ac96: 81f174650000          xor ecx, 0x6574           ; ... "te"  -> "ignite"
14006ac9c: 09c1                  or ecx, eax
14006ac9e: 0f8406430000          je 0x14006efaa
14006aca4: b865666665            mov eax, 0x65666665        ; "effe"
14006aca9: 413306                xor eax, dword ptr [r14]
14006acac: 410fb74e04            movzx ecx, word ptr [r14 + 4]
14006acb1: 81f163740000          xor ecx, 0x7463           ; "ct"   -> "effect"
14006acb7: 09c1                  or ecx, eax
14006acb9: 0f84f2540000          je 0x1400701b1
```

At the jump target:

```
1400701b1: 488b4c2438            mov rcx, qword ptr [rsp + 0x38]   ; client
1400701b6: 4c89fa                mov rdx, r15                     ; args slice
1400701b9: 4c8b442440            mov r8, qword ptr [rsp + 0x40]    ; argc
1400701be: e82d3bffff            call 0x140063cf0                 ; /effect handler
1400701c3: e999c5ffff            jmp 0x14006c761
```

**Corrections to the caller's anchors:** the split compare is at `0x14006aca4`, not `0x14006c4a4` -
`0x14006c4a4` is the second byte of the `jmp` immediate at `0x14006c4a3`
(`e9 6e d5 ff ff` = `jmp 0x140069a16`). Following the real `je` lands on `0x1400701b1`, which calls the
`/effect` handler `0x140063cf0`; it does **not** lead to `0x1400654f0` (the fireflies handler). The
compare -> handler link is therefore proven, and the fireflies lead is disproven.

## 3. Handler syntax and accepted names

Handler prologue `0x140063cf0`: `41 57 41 56 41 55 41 54 56 57 55 53 48 81 ec f8 00 00 00`
(push r15/r14/r13/r12/rsi/rdi/rbp/rbx; `sub rsp,0xf8`). Arguments: `rcx` = client (`rdi`), `rdx` = args
slice (`rbx`), `r8` = argc (`r14`). Each argument is an 8-byte `&str` pair: `[rbx]`=ptr, `[rbx+8]`=len,
`[rbx+0x10]`=ptr, `[rbx+0x18]`=len.

1. **No arguments** - `0x140063d0e: 4d85c0 test r8,r8` / `0x140063d11: 7456 je 0x140063d69` prints the
   103-byte usage (`r8d=0x67` at `0x140063d70`, string at `0x141f35fca`).
2. **First argument is copied into an owned heap String** by `0x141e59b20` (`alloc`+copy at
   `0x140063d25`); the resulting ptr/len are `rsi`/`r15`. The exact transform (plain copy vs.
   lowercasing) is **UNKNOWN**, so case sensitivity is **UNKNOWN**.
3. **`clear`** - exact 5-byte match:
   `0x140063d34: 4983ff05 cmp r15,5` / `0x140063d38: 755f jne 0x140063d99`, then
   `0x140063d3a: b8636c6561 mov eax,0x61656c63` ("clea") / `xor [rsi]` / `movzx ecx,byte [rsi+4]` /
   `xor ecx,0x72` ("r"). On match:
   `0x140063d4c: 48c787c8e2000000000000 mov qword ptr [rdi+0xe2c8],0` and a print of length `0x13`
   from `0x141f36358` = `§7Effects cleared.`. Extra arguments are ignored (`/effect clear 10` clears).
4. **Short names (len <= 6)** - `0x140063d99: 4983ff06 cmp r15,6` / `0x140063d9d: 0f87c1000000 ja 0x140063e64`.
   For len <= 6 the handler does `memcmp(arg, "poison", arg_len)` against VA `0x141f36031`
   (`0x140063da3: 488d158722ed01 lea rdx,[rip+0x1ed2287]`) with `r8 = r15`, requiring len >= 2
   (`0x140063dba: 4983ff02 cmp r15,2` / `0x140063dbe: 0f93c1 setae cl`). On match it stores kind 6
   (see section 5).
5. **Longer names** - a chain of `str::split` iterators over the concatenated literals, splitting on the
   7-byte pattern `"potion_"` at `0x141f3178c` (`[rsp+0x20]=7`), taking the second piece and comparing it
   with the argument:
   - `potion_healing` (`0x141f36037`, len 14) -> special heal branch `0x1400641a7`
   - `potion_regeneration` (`0x141f3606c`, len 19) -> kind 1 (`0x140064238: 41bf01000000 mov r15d,1`)
   - `potion_swiftness` (`0x141f360ac`, len 16) -> kind 2 (`0x140064246: 41bf02000000 mov r15d,2`)
   - `potion_leaping` (`0x141f360dd`, len 14) -> kind 3 (`0x140064254: 41bf03000000 mov r15d,3`)
   - `potion_night_vision` (`0x141f36114`, len 19) -> kind 4 (`0x140064262: 41bf04000000 mov r15d,4`)
   - `potion_strength` (`0x141f3614c`, len 15, stripped with `strip_prefix`-like `0x140defa80`) ->
     kind 5 (`0x140064192: 41bf05000000 mov r15d,5`)
   - anything else -> usage print (`0x14006422b` -> `0x14021c670`).

Accepted spellings: `clear`, `poison`, `healing`, `regeneration`, `swiftness`, `leaping`,
`night_vision`, `strength` (the seven potions plus clear listed in the usage string). `healing` is
matched after `poison`, and the order `swiftness` before `strength` matters (see next paragraph).

**Prefix quirk (static evidence):** the comparisons are `memcmp(arg, name, arg_len)` (IAT slot
`0x1426dba40` = `api-ms-win-crt-private-l1-1-0.dll!memcmp`) after only a `remaining_len >= arg_len`
check, so any prefix of a name is accepted, e.g. `/effect po` -> poison, `/effect hea` -> healing,
`/effect s` -> swiftness (swiftness is tested before strength). Exact-name input is the documented
behaviour; runtime confirmation of prefix input is **UNKNOWN**.

## 4. Duration and effect state

- `[seconds]` is parsed from the second argument (`[rbx+0x10]`/`[rbx+0x18]`) by `0x141e73530`
  (`0x140064276: e8b5f2e000 call`). That function handles a leading `+`/`-`, then `"inf"`/`"infinity"`/
  `"nan"` (`0x141e735a9: 48b8dfdfdfdfdfdfdfdf movabs rax,0xdfdfdfdfdfdfdfdf` masking against
  `0x5954494e49464e49` = "INFINITY"), i.e. the Rust **f32** parser. The result is extracted with
  `0x140064292: 48c1e820 shr rax,0x20` / `0x140064296: 660f6ef0 movd xmm6,eax` - the upper 32 bits of
  `Result<f32,_>` are moved bit-exact into `xmm6`, so decimals (e.g. `2.5`) are accepted.
- On a parse error (`0x14006427b: a801 test al,1` / `je 0x140064292`) the default is used silently.
- Clamp: `0x14006429a: f30f5f35d273eb01 maxss xmm6, dword ptr [rip+0x1eb73d2]` where `0x141f1b674` holds
  `1.0f` (`00 00 80 3f`). There is **no upper clamp**.
- Defaults come from a 72-byte-stride table at `0x141f36180`, float at entry+`0x40`
  (`0x140064283: 488d0df61eed01 lea rcx,[rip+0x1ed1ef6]` / `0x14006428a: 660f6e74c140 movd xmm6,dword ptr [rcx+rax*8+0x40]`
  with `rax = 9*r15`): entry 0 healing `0.0`, 1 regeneration `30.0`, 2 swiftness `90.0`,
  3 leaping `90.0`, 4 night_vision `120.0`, 5 strength `90.0`. Poison uses a separate literal default
  `8.0f` (`0x140063dc9: f30f1035a778eb01 movss xmm6,[rip+0x1eb78a7]`, VA `0x141f1b678` = `00 00 00 41`).
- **State**: `client+0xe2b8` = Vec capacity, `client+0xe2c0` = Vec data pointer, `client+0xe2c8` = Vec
  length (`0x140063df8: 488b87c0e20000 mov rax,[rdi+0xe2c0]` / `0x140063dff: 488b9fc8e20000 mov rbx,[rdi+0xe2c8]`).
  Entries are 8 bytes: `{u8 kind, f32 seconds}` at `+4`.
- **Apply**: linear search for an entry with the same kind
  (`0x140063e20: 803c0806 cmp byte ptr [rax+rcx],6` for poison; `0x1400642c0: 44383c08 cmp byte ptr [rax+rcx],r15b`
  for the others). If found, the duration is overwritten (`0x1400642fd: f30f11740804 movss [rax+rcx+4],xmm6`);
  otherwise it grows the Vec when full (`0x140063e3f: e85c358a00 call 0x1409073a0`, cap check at
  `0x140063e33: 488d8fb8e20000 lea rcx,[rdi+0xe2b8]`) and pushes
  (`0x140063e4b: c604d806 mov byte ptr [rax+rbx*8],6` + `0x140063e4f: f30f1174d804 movss [rax+rbx*8+4],xmm6` +
  `0x140063e58: 48899fc8e20000 mov [rdi+0xe2c8],rbx`). Re-applying the same potion **replaces** the
  remaining time (no stacking/add).
- `clear` stores `0` into the length only; the heap buffer and the stale entries are retained.
- The consumer that ticks the durations down is **UNKNOWN**. A .text sweep for the field displacements
  finds many accesses (e.g. push-like code at `0x1400e3679`/`0x1400e36a6`, len stores at `0x1401fe0d5`,
  `0x140213fec`, `0x140259ebe`), but the base register of those functions was not proven to be the
  client, so none is claimed as the effect tick.

## 5. Kind values and the poison fast path

The match blocks write these kind bytes (proven by which block writes which value): 1 regeneration,
2 swiftness, 3 leaping, 4 night_vision, 5 strength, 6 poison. Kind 0 is used only for the healing
visual (never stored). Poison is the only name handled by the short-name fast path:
`0x140063e4b: c604d806 mov byte ptr [rax+rbx*8],6`.

## 6. Healing special case (instant, not stored)

Reached when the argument equals the `healing` piece (`0x140063ef3: 0f84ae020000 je 0x1400641a7`):

```
1400641a7: 8b9f7ce60000          mov ebx, dword ptr [rdi + 0xe67c]   ; current health
1400641ad: 488d97a86e0000        lea rdx, [rdi + 0x6ea8]
1400641b9: e8229f1701            call 0x1411de0e0
1400641c2: 488d97506d0000        lea rdx, [rdi + 0x6d50]            ; Inventory
1400641d5: e8762d2201            call 0x141286f50
1400641e1: 83fd10                cmp ebp, 0x10
1400641ec: 8b8fe4ed0000          mov ecx, dword ptr [rdi + 0xede4]  ; bonus health
1400641f4: 83c014                add eax, 0x14                       ; + 20
1400641ff: 0f4dc8                cmovge ecx, eax
140064202: 83c308                add ebx, 8                         ; heal 8
140064207: 0f4dd9                cmovge ebx, ecx                    ; cap at max
14006420a: 899f7ce60000          mov dword ptr [rdi + 0xe67c], ebx
```

So max health is `max(2, 20 + bonus_health + min(stat+equipment, 16))` and health becomes
`min(health+8, max)`. This matches the independently derived `/heal` formula:

- docs/COMMANDS.md:45
  > health `client+0xe67c` = `max(2, 20+bonus_health+min(equipment,16))`, prints `§aHealed.`

The roles of `client+0x6ea8` and `client+0x8660` (stat + equipment) are inferred from that agreement;
the two helper calls themselves were not decompiled. The `[seconds]` value is parsed on this path too
(`0x140063dd7`-`0x140063df0`) but **discarded** - the healing branch never reads `xmm6`.

## 7. Routing and gates

- **Local only.** The dispatch arm contains no compare other than the token match, and `0x140063cf0`
  calls only: `0x141e59b20` (string build), `0x141e7ed58`/memcmp, `0x141e73530` (f32 parse),
  `0x1409073a0` (Vec grow), `0x14021c670` (chat printer), `0x1411de0e0`, `0x141286f50` (healing stats),
  `0x140defa80` (strip-prefix-like), `0x141e68e30` (split), `0x140ec8650` (iterator next),
  `0x141e5d5e0` (format), `0x1413541b0` (dealloc), plus `0x14091ea80` (visual effect spawner).
  There is **no** call to the protocol sender `0x1411a1a70`, so nothing is sent to a server.
  Server-side reconciliation/replication is **UNKNOWN**.
- **No privilege/gamemode/realm/mirror gate** was found in the arm or the handler. The handler reads
  only `client+0xe2b8/0xe2c0/0xe2c8` (effect Vec), `+0xe67c` (health), `+0xede4` (bonus health),
  `+0x6d50` (Inventory), `+0x6ea8`, `+0x8660`, `+0xe628..0xe630` (position) and `+0xee24` (a bool passed
  to the visual spawner). It never touches `+0x3790`, `+0x3bc8`, `+0x3bc0`, `+0x5ec8`, `+0x6211`,
  `+0x3b38` or `+0x3b...`.
- The only upstream gates are the general chat-input ones shared by every command:

  - _re/commands-1207/command-1207-clear.md:136
    > Upstream conditions that do apply: the input must be non-empty and start with `/`

  (`0x14003b794`, `0x14003b79a`), plus the `client+0xee16` latch tested at `0x14003b70c` whose meaning
  is unproven. Whether any outer dispatcher branch gates this length-6 chain was not exhaustively
  traced - **UNKNOWN**, but nothing command-specific gates `/effect`.

## 8. Observable effects and feedback

- `clear`: chat line `§7Effects cleared.` (VA `0x141f36358`, len `0x13`) and the effect Vec length
  becomes 0.
- poison: chat literal `§7Poison takes hold.` (VA `0x141f36343`, len `0x15`:
  `0x140064224: 488d151821ed01 lea rdx,[rip+0x1ed2118]` / `0x14006421e: 41b815000000 mov r8d,0x15`).
- timed potions: a formatted line built from the template at `0x141f36330`
  (`03 c2 a7 37 c0 0c " takes hold."`) and the table's display name (entry `+0x10`, e.g.
  `Potion of Regeneration`), printed through `0x14021c670`
  (`0x14006438d: ... call 0x14021c670`). The exact rendered string is **INFERRED** (only the poison
  variant exists as a plain literal).
- healing: same "takes hold" style message with the healing display name (table entry 0), plus the
  health write described above.
- Visual effect: `0x140064336: e845a78b00 call 0x14091ea80` with `r8d = kind`, `rdx = &position`
  (`client+0xe628`), `r9b = ([client+0xee24] == 0)`. That function runs `0x14091ea80-0x14091f054`,
  clamps the kind to 0..5 (`0x14091eb25: 3c05 cmp al,5` / `0x14091eb2c: 0f42c8 cmovb ecx,eax`),
  calls only `0x140908d00` and `0x141e7eb80` (a sin/cos float helper) and performs no network send:
  it is a local particle/visual spawner. Poison **skips** this call
  (`0x140063e5f: e9ba030000 jmp 0x14006421e`).
- No sound helper is called by the handler.

## 9. Other `effect` matchers (not command dispatch)

The two other `"effe"` sites are in a different parser around `0x1406192f5` and `0x1406193d8`:

```
1406192f5: b965666665            mov ecx, 0x65666665
1406192fa: 31c8                  xor eax, ecx
1406192fc: 0fb74a04              movzx ecx, word ptr [rdx + 4]
140619300: 81f163740000          xor ecx, 0x7463
140619306: 09c1                  or ecx, eax
140619308: 0f85f8000000          jne 0x140619406
14061930e: b003                  mov al, 3
```

It maps the words `damage`/`range`/`effect` to enum values and returns 3 for `effect`; its owner
command is **UNKNOWN**. The caller's second-copy addresses `0x14061aaf6`/`0x14061abdb` do not contain
the `"effe"` immediate and could not be confirmed. The `.rdata` `ui/effect_*` icon names are a separate
UI asset list; their mapping to the kind bytes is **UNKNOWN**.

## 10. UNKNOWNs

- Case sensitivity of the potion argument (transform in `0x141e59b20` not identified).
- Whether prefix input (`/effect po`) is actually reachable at runtime (static `memcmp` evidence says
  yes; not executed).
- The function that ticks durations down and what each kind does to gameplay (speed/jump/night vision/
  strength/poison effects).
- Meaning of `client+0xee24` (bool passed to the visual spawner) and of the outer `client+0xee16`
  input latch.
- Server-side reconciliation or replication of effects (nothing is sent by the client command).
- Whether active effects are saved/loaded (the many `0xe2b8` accesses in .text suggest a widely used
  struct, but ownership is unproven).
- The exact rendered text for non-poison potions (template-based, inferred).
- Owner of the second `effect` matcher at `0x1406192f5`/`0x1406193d8`.

## 11. Key addresses

| what | file offset | VA |
|---|---|---|
| `/effect` token compare | `0x6a8a4` | `0x14006aca4` |
| je target -> handler call | - | `0x1400701b1` |
| handler (entry..ret) | `0x618f0` | `0x140063cf0`-`0x1400643de` |
| `clear` match | `0x6153a` | `0x140063d3a` |
| `[client+0xe2c8]=0` | `0x6154c` | `0x140063d4c` |
| `poison` literal compare | `0x615a3` | `0x140063da3` |
| poison kind-6 store | `0x6164b` | `0x140063e4b` |
| f32 seconds parse call | `0x61a76` | `0x140064276` |
| min clamp `1.0f` | `0x1f1974` | `0x141f1b674` |
| poison default `8.0f` | `0x1f1978` | `0x141f1b678` |
| duration table (72-byte stride) | `0x1f3380` | `0x141f36180` |
| effect Vec (cap/ptr/len) | - | `client+0xe2b8`/`+0xe2c0`/`+0xe2c8` |
| visual spawner | `0x91c80` | `0x14091ea80` |
| usage string (len 0x67) | `0x1f33bca` | `0x141f35fca` |
| `§7Effects cleared.` | `0x1f35f58` | `0x141f36358` |
| `§7Poison takes hold.` | `0x1f35f43` | `0x141f36343` |
| help name row 78 | `0x1f37590` | `0x141f39990` |
| help desc row 79 | `0x1f375a0` | `0x141f399a0` |
| help name string | `0x1f36615` | `0x141f38a15` |
| help desc string | `0x1f36635` | `0x141f38a35` |
| second help table base | `0x21565f0` | - |
