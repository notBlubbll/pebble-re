# `/loot` - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`.

Method: read-only static analysis of the 1207 image - PE section mapping, capstone
disassembly of `.text`, `.pdata` function boundaries and byte/ASCII inspection of
`.rdata`. `FA` = file offset, `VA` = image-base virtual address (image base
`0x140000000`). No Binary Ninja analysis was started, no client or server was
attached or restarted, and no binary, save, asset or tracked file was modified.

## Executive summary

`/loot` exists in 2026121207 as a **client-side developer/creative command**: help-table
entry 8 is `/loot <family> [tier] [quantity]` ("place a stocked loot chest with an
optional named or numbered tier"). The top-level dispatcher matches the token `loot`
(`0x14006a6cd`) and calls one handler, `0x1411cf6a0`; `/new loot ...` calls the *same*
handler from the `/new` handler (`0x140078d65`), while `/rareloot` goes to a separate
handler `0x1400d07b0`. The handler parses 0-3 arguments: a family (`overworld`, `dungeon`,
`village`, `hell`, `sky`, plus the aliases `world`, `hellworld`, `skyland`, `skyworld`),
an optional tier (named `bad|mid|good|better|best|rare`, numbered 1-6, village only
`mid|good|rare`/1-3) and an optional quantity mode (`normal`, `stacks`/`stacked`,
`single`/`one`). If no tier is given, one is rolled from a weighted distribution. It then
searches 2-5 blocks ahead of the player for an open floor, places a loot-chest block
(state depends on tier), fills it from the loot-table registry and prints
`§7Spawned <family> <tier> loot (<mode>)`. The only failure message is
`§cThere is no open floor in front of you for a chest.` and invalid arguments print a
three-line usage block. The handler contains **no privilege, gamemode, magic-mirror or
operator gate**; the realm/dimension fields it reads (`client+0x7fe0`, `+0x8028`,
`+0x80b7`, `+0x8135`, `+0x8e48`) only select the default family used when the argument is
a bare tier. Dispatch is local in all cases - the `/loot` branch performs no server send
and the command is absent from the 23-name multiplayer command arrays.

## 1. Existence and exact syntax

Built-in help table entry 8 (0-based) is the command's public syntax:

> `.opencode-findings/command-inventory-1207.md:54`
> ` 8 /loot <family> [tier] [quantity]                      - place a stocked loot chest with an optional named or numbered tier`

The same pair is present in the 1207 image as adjacent `.rdata` literals (help string
blob, second copy `FA 0x21553f4`+):

> `Pebble.exe (1207) FA 0x1f35f26` (window) - `rena/new loot <table> <tier>place a loot chest ahead of you/loot <family> [tier] [quantity]place a stocked loot chest with an optional named or numbered tier/create <wand|ring|trim|cape>`

The command's own usage/feedback strings are a contiguous block in `.rdata`
(`FA 0x2217578`-`0x2217691`, referenced from handler code, §4):

> `Pebble.exe (1207) FA 0x22175ca / VA 0x1422199ca` - `§cUse /loot <family> [tier] [normal|stacks|single].`

> `Pebble.exe (1207) FA 0x22175fe / VA 0x142219a01` - `§7Families: overworld, dungeon, village, hell, sky.`

> `Pebble.exe (1207) FA 0x2217632 / VA 0x142219a35` - `§7Village tiers 1–3: mid, good, rare. Other tiers 1–6: bad, mid, good, better, best, rare.`

(`§` is stored as UTF-8 `c2 a7`; the en-dashes as `e2 80 93`.)

Repo documentation repeats the in-game usage string:

> `docs/ITEMS.md:1097` - `- Loot tiers: `/loot <family> [tier] [normal|stacks|single]``
> `docs/ITEMS.md:1098` - `  (`:87465`) and `6: bad, mid, good, better, best, rare.``

## 2. Argument grammar

The handler splits the argument string with `0x14040abd0` (`0x1411cf730`) and switches on
the number of tokens (`0x1411cf742`: `cmp r12, 3` / `0x1411cf746 ja 0x1411d0050`):

- 0 tokens -> usage block (`0x1411cf75c` -> `0x1411cfb1b`, prints the three strings above).
- 1 token -> `0x1411cfe43`: the token may be `family`, `family<tier>` separated by `_` or
  `-` (the scan at `0x1411cfe64` compares `cmp eax, 0x5f` / `0x1411cfe69 cmp eax, 0x2d`),
  or a bare tier/table word. If the token has no separator it is first tried as a tier
  under the realm-default family (`0x1411cff0d`: `mov r8d, ebx`), else as a family with a
  random tier.
- 2 tokens -> `0x1411cfd64`: family then tier, quantity mode forced to `normal`
  (`0x1411cff21 xor r13d, r13d`).
- 3 tokens -> `0x1411cfd9d`: family, tier, quantity mode.
- >3 tokens -> usage.

### 2.1 Families (parser `0x141188510`, `(ptr,len)`)

Length is validated first (`0x141188512 add rdx, -3` / `0x141188516 cmp rdx, 6`), then a
length-indexed match compares the words below. Return value: family index, `0xff` = invalid.

| word(s) | index | code evidence |
|---|---|---|
| `overworld`, `world` | 0 | `0x14118855d` (`+0x5f91107` -> `overworl` + `d`), `0x141188547` (`world`) |
| `dungeon` | 1 | `0x1411885a3` (`0x6e6f6567` ^ `[rcx+3]`) |
| `village` | 2 | `0x1411885b6` (`0x6567616c` ^ `[rcx+3]`) |
| `hell`, `hellworld` | 3 | `0x141188595` (`cmp dword ptr [rcx], 0x6c6c6568`), `0x14118855d` (`hellworl` + `d`) |
| `sky`, `skyland`, `skyworld` | 4 | `0x141188530` (`0x79` ^ `[rcx+2]`), `0x1411885c9` (`skyl`+`land`), `0x1411885dc` (`cmp qword ptr [rcx], 0x646c726f77796b73`) |

The help/usage text lists the canonical five: `overworld, dungeon, village, hell, sky`.
(`world`/`hellworld`/`skyland`/`skyworld` are aliases read from the compares; the switch
table itself is discussed in §7.)

### 2.2 Tiers (parser `0x1411951e0`, `(ptr,len,family)`)

Returns a tier index 0-5 or `0xff`. Named words:

| word | index | code evidence |
|---|---|---|
| `bad` | 0 | `0x14119521e` (`0x6162` ^ `[rcx]`, `0x64` ^ `[rcx+2]`) |
| `mid` | 1 | `0x141195239` (`0x696d` ^ `[rcx]`) |
| `good` | 2 | `0x141195258 cmp dword ptr [rcx], 0x646f6f67` |
| `better` | 3 | `0x141195280` (`0x74746562` ^ `[rcx]`, `0x7265` ^ `[rcx+4]`) |
| `best` | 4 | `0x141195264 cmp dword ptr [rcx], 0x74736562` |
| `rare` | 5 | `0x141195270 cmp dword ptr [rcx], 0x65726172` |

Note the enum order: **3 = `better`, 4 = `best`** (not the display order).

Numeric tiers are 1-based over that list, with an optional leading `+` (`0x1411952a2
cmp al, 0x2b`): 1->bad, 2->mid, 3->good, 4->better, 5->best, 6->rare. For village
(`family == 2`, checked at `0x14119532e` / `0x1411953fb`) the number is 1-based over the
village list instead: 1->mid, 2->good, 3->rare. Village named tiers are restricted to
mid/good/rare by the bit mask `0x5ffff0201ff` (`0x141195408 movabs r9, 0x5ffff0201ff`),
whose bytes are `ff 01 02 ff ff 05` - indices 1, 2 and 5 pass, 0/3/4 return `0xff`.

### 2.3 Quantity modes (3-token form only)

| word | mode | code evidence |
|---|---|---|
| `normal` | 0 | `0x1411cfdf4` (`0x6d726f6e`, `0x6c61`) |
| `stacks`, `stacked` | 1 | `0x1411cfe0d` (`0x63617473`, `0x736b`), `0x1411d0086` (`0x63617473`, `0x64656b63`) |
| `single`, `one` | 2 | `0x1411cfe26` (`0x676e6973`, `0x656c`), `0x1411d00a1` (`0x6e6f`, `0x65`) |

Any other word/length -> usage (`0x1411cfdda`-`0x1411cfe38`, `0x1411d0050`). The mode is
packed into the low byte of the value later passed to loot generation (§5) - its exact
effect on chest contents is UNKNOWN.

## 3. Dispatch and routing

The chat dispatcher is `0x1400685e0`-`0x140073d0d` (one function per `.pdata`). It
tokenises the typed line and compares command words as immediates.

**Top-level `/loot`:**

> `Pebble.exe (1207) VA 0x14006a6cd` - `cmp dword ptr [r14], 0x746f6f6c` (`"loot"`)
> `Pebble.exe (1207) VA 0x14006a6d4` - `je 0x14006ca18`
> `Pebble.exe (1207) VA 0x14006ca18` - `mov rcx, rsi` / `0x14006ca1b mov r8, qword ptr [rsp + 0x40]` / `0x14006ca20 call 0x1411cf6a0` / `0x14006ca25 jmp 0x14006c761`

No server send, capability test or realm test occurs on this branch: it calls the local
handler and jumps to the common command-return tail. The handler is called from exactly
two places in `.text`: `0x14006ca20` (top-level) and `0x140078d65` (`/new`, below).

**`/new loot <table> <tier>`:** the `/new` token (`0x14006a58e` `xor eax, 0x656e` /
`0x14006a598` `xor ecx, 0x77`) branches at `0x14006a59e je 0x14006dbd2` to
`0x14006dbd5 call 0x140078a80` (the `/new` handler). Inside it:

> `Pebble.exe (1207) VA 0x140078d4a` - `cmp dword ptr [rsi], 0x746f6f6c` (`"loot"`)
> `Pebble.exe (1207) VA 0x140078d56` - `dec r12` / `0x140078d59 add rdx, 0x10` / `0x140078d5d mov edi, 4` / `0x140078d62 mov r8, r12` / `0x140078d65 call 0x1411cf6a0`

So `/new loot X Y` is literally `/loot X Y`: the `loot` token is removed and the remaining argument slice/count are forwarded to the same handler. It is an alias namespace, not a separate implementation; it cannot reach the 3-token quantity mode unless extra tokens follow (`/new loot family tier mode` would pass 3).

**`/rareloot`:** separate handler.

> `Pebble.exe (1207) VA 0x14006aa24` - `movabs rax, 0x746f6f6c65726172` (`"rareloot"`)
> `Pebble.exe (1207) VA 0x14006aa31` - `je 0x14006f0af`
> `Pebble.exe (1207) VA 0x14006f0b7` - `mov r8, qword ptr [rsp + 0x40]` / `0x14006f0bc call 0x1400d07b0`

A 4-character alias also exists: `0x14006a81c cmp dword ptr [r14], 0x65726172` (`"rare"`) -> `0x14006a823 je 0x14006f0af`. `/rareloot` has its own usage text (`FA 0x1f38ed8§cUsage: /rareloot sword|gold|chest|shop|goldchest ...`) and is unrelated to `/loot`'s handler.

**Local vs multiplayer.** All three commands are handled by the local dispatcher. The
`/loot` handler writes the world directly (block edit `0x1407d5c70`, §5) rather than
sending a chat/command message, and `loot` is not among the client's 23 multiplayer
command names (`.opencode-findings/command-inventory-1207.md:140-142`). The repo's chat
research says the same for the tested client:

> `docs/CHAT_RESEARCH.md:19-21` - `The same executable and protocol version connected to the local server but sent untagged `chat` instead. Untagged messages do not encode the selected audience, so the local server rejects them by default. A test-only global fallback can expose private intent and is not a privacy-preserving solution. The tested client intercepted slash commands locally; server-side `/global`, `/world` and `/friends` are not established workarounds for that client.`

Whether the resulting block edit is forwarded/accepted in a server realm is UNKNOWN
(§7).

## 4. Gates and branch addresses

The complete handler disassembly (`0x1411cf6a0`-`0x1411d0207`) contains **no** check of
operator/owner state (`client+0x3790`), magic-mirror item `0x1f4`, mirror flag
(`client+0x3bc0`), RealmKey discriminant (`client+0x3bc8`), gamemode or privilege. The
only client fields read are the realm/dimension block used to pick a default family:

| address | instruction | meaning |
|---|---|---|
| `0x1411cf6cf` | `cmp qword ptr [rcx + 0x7fe0], -1` / `0x1411cf6d7 je 0x1411cf71d` | realm key present? if not -> fallback family |
| `0x1411cf6d9` | `cmp qword ptr [rsi + 0x8028], -1` | second key/option present? |
| `0x1411cf6e1` | `movzx eax, byte ptr [rsi + 0x80b7]` | candidate family byte |
| `0x1411cf6f0` | `movzx eax, byte ptr [rsi + 0x8135]` | kind enum: 0 -> family 4 (`sky`), 1 -> family 3 (`hell`), >1 -> `0xff` |
| `0x1411cf712` | `cmp cl, 0xff` / `cmovne ebx, ecx` | `[0x80b7]` overrides the kind mapping |
| `0x1411cf718` | `cmp bl, 0xff` / `jne 0x1411cf724` | if unresolved: `0x1411cf71d movzx ebx, byte ptr [rsi + 0x8e48]` |

This value is only used as the default family when a 1-token argument is tried as a
tier first (`0x1411cff0d`). It never blocks the command. Field identities are UNKNOWN
(§7); `client+0x8e48` is written by the realm/dimension deserializer at
`0x140277837 mov byte ptr [rsi + 0x8e48], dl` and `0x14027c596 mov byte ptr [rsi + 0x8e48], al`.

Remaining gates, all argument/placement related:

- token count: `0x1411cf742 cmp r12, 3` / `0x1411cf746 ja 0x1411d0050` -> usage.
- family invalid: `0x1411cfd71 cmp al, 0xff` / `0x1411cfd73 je 0x1411d0050` (2-token), `0x1411cfdaa`/`0x1411cfdac` (3-token), `0x1411cfee9`/`0x1411cfee9` -> `0x1411d0047` (1-token).
- tier invalid: `0x1411cfd8b`/`0x1411cfd8d je 0x1411d0050`, `0x1411cfdc4`/`0x1411cfdc6`, `0x1411cff04`/`0x1411cff06 jne`, `0x1411cff1b`/`0x1411cff1d je 0x1411cff8b` (1-token falls back to family parse).
- mode invalid: `0x1411cfdee jne 0x1411d0050`, `0x1411cfe20`, `0x1411cfe38 jne 0x1411d0050`.
- open floor: four candidate attempts, `0x1411cf905`, `0x1411cf921`, `0x1411cf93d`, `0x1411cf959` (`call 0x141174a40` with `r8d` = 2, 3, 4, 5); if all fail `0x1411cf95e cmp byte ptr [rsp + 0x38], 0` / `0x1411cf963 je 0x1411cff71`.

## 5. Observable effects

1. **Position search.** The handler reads the player position `client+0xe628/e62c/e630`
   and facing `client+0xe64c` (`0x1411cf786`-`0x1411cf7b5`), then tries to place the chest
   2, 3, 4 and 5 blocks ahead (`0x141174a40` at `0x1411cf905`/`0x1411cf921`/`0x1411cf93d`/
   `0x1411cf959`). On failure it prints

   > `Pebble.exe (1207) FA 0x2217578 / VA 0x142219978` - `§cThere is no open floor in front of you for a chest.`

   (54 bytes, printed at `0x1411cff71`-`0x1411cff81` with `r8d = 0x36`).
2. **Chest block.** The block state is `base | orientation`, where the orientation byte
   comes from a direction-indexed table (`0x14221e33e`) and the base is tier-dependent
   (`0x1411cf9f5`-`0x1411cfa12`): tier 5 (`rare`) -> `0x8cc`, tier 4 (`best`) -> `0x3fc0`,
   any other -> `0x8c0`.
3. **Contents.** `ebx = 0x141079960(client+0x6d50, 27)` (`0x1411cf9e5`-`0x1411cfa20`);
   the loot-table registry at `client+0x6fc8` is probed for key `ebx` (`0x1411cfadb`-
   `0x1411cfae9`: `cmp ebx, dword ptr [r10 - 0x20]`); on a hit the associated `&str`
   table name and the packed `family<<8|tier<<16|mode` value (`0x1411cf9bf`-`0x1411cf9ca`:
   `mov r14d, ebx` / `shl r14d, 8` / `movzx r12d, r13b` / `or r14d, r12d`) go to
   `0x141198590` (`0x1411cfbbc`). If the registry is empty the fill is skipped
   (`0x1411cfa65 cmp qword ptr [rsi + 0x6fc0], 0` / `je 0x1411cfbc7`).
4. **World write.** `0x1407d5c70(client+0x88f0, &pos, blockstate, 1)` (`0x1411cfbc7`),
   `0x14077f460(client+0x9340, &pos, ebx)` (`0x1411cfbe3`), `0x140783b70(client+0x6fd8, ebx)`
   (`0x1411cfbf7`) - set block, chest data and registry entry (roles inferred from
   arguments; the functions' interiors were only spot-checked).
5. **Chat feedback.** A formatted line is built from the template at
   `FA 0x22175ae` and printed by `0x14021c670` (`0x1411cfcc8`-`0x1411cfcf3`):

   > `Pebble.exe (1207) FA 0x22175ae` (bytes) - `0b` `§7Spawned` `20 c0 01 20 c0 07 20` `loot (` `c0 01` `)` `00`

   i.e. `§7Spawned <family> <tier> loot (<mode>)` with custom placeholder markers
   `c0 01` / `c0 07` (mapping of marker to argument UNKNOWN; the three format args are
   family, tier and mode, built at `0x1411cfc05`-`0x1411cfc85`).

**Random tier when none is given** (`0x1411cffa0`-`0x1411d01a3`): a hash-based value is
drawn from the state at `client+0xea20` (`0x1411cffbb mov r10, qword ptr [r11]`, multiply
mix, rejection loop at `0x1411cfff0`-`0x1411d0008`), then compared against 32-bit
thresholds. Hand-decoded weights (percent of the 2^32 range):

| family | tier 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| overworld/hell/sky (0,3,4) | 26% | 34% | 23% | 12% | 4% | 1% |
| dungeon (1) | 9% | 33% | 30% | 19% | 7% | 2% |
| village (2) | - | 67% | 30% | - | - | 3% |

Thresholds used: `0x170a3d71` (9%), `0x428f5c29` (26%), `0x6b851eb9` (42%),
`0x9999999a` (60%), `0xb851eb86` (72%), `0xd47ae148` (83%), `0xe8f5c290` (91%),
`0xf3333334` (95%), `0xfae147af` (98%), `0xfd70a3d8` (99%); village `0xab851eb9` (67%)
and `0xf851eb86` (97%). The exact mapping was decoded by hand and should be treated as
high-confidence, not proven.

**Tab completion.** A sibling function `0x1411ceed0`-`0x1411cf617` (called from the
dispatcher for `/loot` completion) suggests the five families
(`0x1411cef29 lea rcx, [rip + 0x1048f28]` -> `overworldvillagehellsky...` plus the
separate `dungeon` literal), the numeric tier range 0..6 (`0x1411cf2d2`-`0x1411cf2f6`)
and the three modes (`0x1411cf584`-`0x1411cf5b4`: `normal`, `stacks`, `single`).

## 6. Relation to `/new loot` and `/rareloot` (routing only)

- `/loot` -> dispatcher `0x14006a6cd` -> `call 0x1411cf6a0` (`0x14006ca20`).
- `/new loot` -> `/new` handler `0x140078a80` -> `cmp "loot"` at `0x140078d4a` ->
  `call 0x1411cf6a0` at `0x140078d65` with the `loot` token stripped. Same implementation.
- `/rareloot` (and `/rare`) -> dispatcher `0x14006aa24`/`0x14006a81c` ->
  `call 0x1400d07b0` (`0x14006f0bc`). Separate implementation and usage text.

## 7. Unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| Meaning of `client+0x7fe0`, `+0x8028`, `+0x80b7`, `+0x8135`, `+0x8e48` | UNKNOWN - observed only as realm/dimension state (keys/sentinels, kind enum byte, fallback family byte) | decompile writers/readers in `0x140276300`/`0x140273130` realm loaders, or a runtime watch of these bytes across realm joins |
| `/loot` switch table | UNKNOWN anomaly: the live table at `VA 0x14220c810` holds offsets to unrelated mid-function code (`0x14113db12` etc.), while an unreferenced table at `VA 0x14220e410` holds exactly the four in-function case offsets (`0x1411cf75c`, `0x1411cfe43`, `0x1411cfd64`, `0x1411cfd9d`) | a Binary Ninja/LLVM-aware look at the function's jump-table relocations; the case semantics in §2 are read from the in-function blocks and are unaffected |
| Chest contents algorithm (`0x141198590`, `0x141079960`, `0x1402747f0`) | UNKNOWN beyond call arguments | decompile those three functions |
| Mode effect (`normal` vs `stacks` vs `single`) on contents | UNKNOWN | same |
| Whether the block edit is accepted in a server realm | UNVERIFIED | trace whether `0x1407d5c70` enqueues an `edit_blocks` request in a connected session |
| Exact tier display names | UNKNOWN - only the words in the usage text are proven | locate the tier name table used at `0x1411cfc...` |
| Placeholder `c0 01`/`c0 07` to argument mapping | UNKNOWN | decode the formatter `0x141e5d5e0` |

## 8. Address index

| VA | Role |
|---|---|
| `0x1400685e0`-`0x140073d0d` | chat command dispatcher |
| `0x14006a6cd` / `0x14006a6d4` / `0x14006ca20` | `loot` match / branch / handler call |
| `0x140078a80` | `/new` handler (`0x140078d4a` loot sub-match, `0x140078d65` call) |
| `0x1400d07b0` | `/rareloot` handler (`0x14006f0bc` call) |
| `0x1411ceed0`-`0x1411cf617` | `/loot` tab-completion/parse helper |
| `0x1411cf6a0`-`0x1411d0207` | `/loot` handler (shared with `/new loot`) |
| `0x141188510` | family parser |
| `0x1411951e0` | tier parser |
| `0x1407d5c70` | world block write used by the handler |
