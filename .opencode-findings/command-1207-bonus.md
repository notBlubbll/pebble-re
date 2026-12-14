# `/bonus` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
The repo-root `Pebble.exe` is the older 2026121206 build and was not used.
Method: read-only static analysis - byte scans of the image, targeted Capstone disassembly
(linear sweep anchored at real function starts), `.pdata` function boundaries and the help
descriptor tables. No Binary Ninja analysis was started; no client/service was attached or
restarted; no binary, save, asset or tracked file was modified.

## Addressing note

`VA = 0x140000000 + RVA`. File offset is not RVA: `.text` has RVA `0x1000` at raw `0x400`
(file offset `+0xc00` = RVA), `.rdata` has RVA `0x1f19000` at raw `0x1f16c00`
(file offset `+0x2400` = RVA). Every `Pebble.exe:0x...` address below is a **file offset**;
the matching VA is given where it matters.

## Executive summary

`/bonus` exists in the 2026121207 client as built-in help entry 35 in both help-table copies
and as one command arm in the local chat dispatcher (`0x1400685e0`-`0x140073d0d`, `.pdata`
RVA `0x685e0`-`0x73d0d`). Its handler (`VA 0x14006cdf4`, file `0x6c1f4`) parses up to two
optional signed integers, doubles each, clamps hearts to `0..20` and stars to `0..10` in
stored HP/mana units, writes `client+0xede4` (bonus health) and `client+0xede8` (bonus
mana), caps current health/mana down to the recomputed maxima, and prints
`Extra: <n> hearts, <m> mana stars.` (stored values halved). With no (or unparsable)
numbers it only prints the current values.

No privilege, gamemode, mirror, operator, owner or realm-key test exists in the arm or in
the handler. The only routing condition is an earlier realm/session branch
(`Pebble.exe:0x6880a` `cmp dword ptr [rsi + 0x39c8], -1` / `je 0x140069e7e`): the `/bonus`
arm sits in the `[client+0x39c8] == -1` (no joined realm) side of the dispatcher, and a raw
scan of every rel32/rel8 branch target in the image found no other entry to it. The command
is purely local: the handler calls only local helpers and the local chat-print
`0x14021c670`; it builds no `ClientMessage`. Whether a server implements a `/bonus` command
for joined realms is UNKNOWN (client-side static analysis only).

## 1. Existence

### 1.1 Help table entry 35 (both copies)

The help UI is driven by a table of 78 `(syntax, description)` `&str` pairs, 16 bytes per
descriptor. Copy 1 table is at `Pebble.exe:0x1f370b0` (VA `0x141f394b0`); entry 35 syntax row
(file `0x1f37510`, VA `0x141f39910`) reads:

```
0x1f37510  e0 88 f3 41 01 00 00 00 17 00 00 00 00 00 00 00
0x1f37520  f7 88 f3 41 01 00 00 00 49 00 00 00 00 00 00 00
```

i.e. syntax `&str` = (VA `0x141f388e0`, len `0x17`) and description = (VA `0x141f388f7`,
len `0x49`). Reading the bytes at `Pebble.exe:0x1f364e0`:

> `/bonus [hearts] [stars]set the extra hearts and mana stars crystals give (no numbers: show them)`

so syntax = `/bonus [hearts] [stars]`, description = `set the extra hearts and mana stars crystals give (no numbers: show them)`.

The identical entry exists in the second table copy (`Pebble.exe:0x21565f0`, strings at
`Pebble.exe:0x2155a10`); its row at `Pebble.exe:0x2156a50` is:

```
0x2156a50  10 7e 15 42 01 00 00 00 17 00 00 00 00 00 00 00
0x2156a60  27 7e 15 42 01 00 00 00 49 00 00 00 00 00 00 00
```

(syntax VA `0x142157e10`, description VA `0x142157e27`). This matches
`.opencode-findings/command-inventory-1207.md:81`:

> `35 /bonus [hearts] [stars]                              - set the extra hearts and mana stars crystals give (no numbers: show them)`

and the dispatch assignment `.opencode-findings/command-dispatch-1207.md:77`
(`| 50 | /bonus | ses_d8bfc88b1ffeYWKp8GzludiU5n | command-1207-bonus.md |`).

### 1.2 Dispatcher compare

The first token of the submitted command (after the leading `/` is stripped and the token is
lowercased) is dispatch-keyed by its length through a jump table at VA `0x141f1ba3c`
(file `0x1f1963c`); entry 5 (length 5) is `0x14006a108` (file `0x69508`). The `/bonus`
comparison is at `Pebble.exe:0x69580` (VA `0x14006a180`):

```
0x69580 mov eax, 0x756e6f62
0x69585 xor eax, dword ptr [r14]
0x69588 movzx ecx, byte ptr [r14 + 4]
0x6958d xor ecx, 0x73
0x69590 or ecx, eax
0x69592 je 0x14006cdf4
```

Raw bytes: `b8 62 6f 6e 75 41 33 06 41 0f b6 4e 04 83 f1 73 09 c1 0f 84 5c 2c 00 00`
(`'bonu'` + `'s'`). A raw scan of the whole image finds the `b8 62 6f 6e 75` immediate
(`mov eax,'bonu'`) exactly once, at `Pebble.exe:0x69580`, so there is no second `/bonus`
dispatch arm anywhere.

The lowercase step is a call to a `to_lowercase`-style routine at VA `0x141e59b20` with the
same ASCII fold idiom as the early `/clearchat` branch
(`Pebble.exe:0x1e5903a lea r11d, [r10 - 0x41]` / `cmp r11b, 0x1a` / `shl r11b, 5` /
`or r11b, r10b`), so matching is case-insensitive (`/BONUS` matches).

## 2. Syntax and argument handling

- Entry `Pebble.exe:0x6c1f4` (VA `0x14006cdf4`) parses token index 0, then token index 1,
  with `VA 0x140028e60` (file `0x28260`) - an `i32` parser over a `&[&str]`:

  ```
  0x28260 cmp r8, rdx
  0x28263 jae 0x140028fc9
  0x28269 shl r8, 4
  0x2826d mov rdx, qword ptr [rcx + r8 + 8]
  ```

  It accepts an optional `+`/`-`, returns `Option<i32>` encoded as `eax` bit 0 = Some and
  the value in `edx` (`0x28491 mov rdx, rax` / `0x28494 shr rdx, 0x20` / `0x28498 not eax` /
  `0x2849a and eax, 1`). Overflow and non-digits return `None`.
- Handler flow (`Pebble.exe:0x6c1f4`-`0x6c23c`):

  ```
  0x6c203 call 0x140028e60        ; token[0] -> Option<i32>
  0x6c208 test al, 1
  0x6c20a je 0x14006d709         ; no number -> display current values
  0x6c210 mov edi, edx           ; hearts
  ...
  0x6c221 call 0x140028e60        ; token[1] -> Option<i32>
  0x6c226 add edi, edi           ; hearts *= 2 (HP units)
  0x6c228 test al, 1
  0x6c22a jne 0x14006de6c       ; second number -> stars *= 2 at 0x6de6c
  0x6c230 mov edx, dword ptr [r14 + 0xede8]  ; else keep current bonus mana
  0x6c237 jmp 0x14006de6e
  ```

  Consequences: a non-numeric or overflowing token is treated as **absent** (no usage
  error exists - the only `/bonus` literal in the image is the help syntax); `/bonus` with
  no numbers shows the values; `/bonus <n>` sets hearts and keeps stars; stars can only be
  set by passing both numbers; extra tokens beyond the second are ignored (the handler only
  reads indices 0 and 1).
- Clamp (`Pebble.exe:0x6d270`-`0x6d28f`), signed, after the doubling:

  ```
  0x6d270 test edi, edi
  0x6d272 cmovle edi, eax        ; eax = 0
  0x6d275 cmp edi, 0x14
  0x6d278 mov r8d, 0x14
  0x6d27e cmovl r8d, edi         ; hearts = clamp(hearts,0,20)
  0x6d282 test edx, edx
  0x6d284 cmovg eax, edx
  0x6d287 cmp eax, 0xa
  0x6d28a mov edx, 0xa
  0x6d28f cmovl edx, eax         ; stars = clamp(stars,0,10)
  ```

  So the user-visible range is 0..10 hearts and 0..5 stars: stored values are HP
  (`2 HP = 1 heart`) and mana (`2 mana = 1 star`, cf. help entry 36
  `set your mana (2 = one star)`).
- Stores (`Pebble.exe:0x6d292`-`0x6d2a3`):

  ```
  0x6d292 mov rcx, r14
  0x6d295 mov dword ptr [r14 + 0xede4], r8d
  0x6d29c mov dword ptr [r14 + 0xede8], edx
  ```

- Display path: when token[0] is absent, `Pebble.exe:0x6cb09 mov eax, dword ptr [rsi + 0xede8]`
  / `jmp 0x14006def8`. Both the "show" and the "set" paths converge on
  `Pebble.exe:0x6d2f8`:

  ```
  0x6d2f8 mov rdi, rsi
  0x6d2fb mov ecx, dword ptr [rsi + 0xede4]
  0x6d301 mov edx, ecx
  0x6d303 shr edx, 0x1f
  0x6d306 add edx, ecx
  0x6d308 sar edx, 1             ; hearts shown = bonus_health / 2
  0x6d30e mov ecx, eax
  0x6d310 shr ecx, 0x1f
  0x6d313 add ecx, eax
  0x6d315 sar ecx, 1             ; stars shown = bonus_mana / 2
  ```

  Format string `Pebble.exe:0x1f34ffc` (VA `0x141f373fc`, loaded at `0x6d352 lea rdx,
  [rip + 0x1ec94a3]`):

  ```
  0a c2 a7 37 45 78 74 72 61 3a 20 c0 09 20 68 65 61 72 74 73 2c 20 c0 0c 20 6d 61 6e 61 20 73 74 61 72 73 2e
  ```

  = `\n§7Extra: {0} hearts, {1} mana stars.` (`c2 a7 37` is the `§7` grey colour marker;
  `c0 09` / `c0 0c` are the dynamic-value markers). It is rendered by
  `0x6d369 call 0x141e5d5e0` and pushed to the local chat with
  `0x6d38c call 0x14021c670`.

## 3. Local vs multiplayer routing

- `/bonus` is **not** one of the 23 multiplayer command names in the two static `&str`
  arrays (`/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
  and `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`,
  `.opencode-findings/command-inventory-1207.md:135-142`).
- The chat submit function (`0x140035c30`-`0x14004674e`) hands every `/`-prefixed input to
  the dispatcher instead of sending it as chat (`0x14003b79a cmp byte ptr [rbx], 0x2f` /
  `0x14003b7ae call 0x1400685e0`), from both the in-realm and no-realm branches
  (`.opencode-findings/command-1207-clearchat.md:129-144`).
- Inside the dispatcher the first routing split is the realm/session key at
  `Pebble.exe:0x6880a` (VA `0x14006880a`):

  ```
  0x6880a cmp dword ptr [rsi + 0x39c8], -1
  0x68811 je 0x140069e7e
  ```

  `[client+0x39c8]` is the `u32` realm/world identity with `-1` = none
  (`.opencode-findings/command-1207-friends.md:254`: "`app+0x39c8` is a `u32` realm/world
  identity with `-1` as \"none\""; the `/ban` report calls it the connection check,
  `.opencode-findings/command-1207-ban.md:90`).
- The `je` target (`Pebble.exe:0x6927e`) is reached from exactly one branch (raw scan:
  source `0x67c11 je`). From there the message is stripped of its leading `/`
  (`Pebble.exe:0x69346 lea rdx, [rcx + 1]` / `0x6934a add rcx, rax` / `0x6934d dec rax`),
  split on whitespace (`0x693ad call 0x1403cade0`), lowercased and dispatched through the
  jump table (`Pebble.exe:0x69408 lea rcx, [rip + 0x1eb1a2d]` / `0x69416 jmp rax`).
  A raw scan of every rel32 and rel8 branch target in the image found no other entry into
  this token-dispatch block, into the jump-table load, or into the length-5 bucket, so the
  `/bonus` arm is only reachable on the `[client+0x39c8] == -1` side. On the joined-realm
  side the dispatcher follows its own chain (`/msg`, `/tp`, `/friends`, ... at
  `Pebble.exe:0x67d0f` onward) that does not contain the `/bonus` compare.
- The handler is entirely local: its calls are `0x140028e60` (argument parser),
  `0x1400c61d0` (max-health helper), `0x1411de0e0` (stats lookup), `0x141e5d5e0`
  (formatting) and `0x14021c670` (local chat print - the routine at `Pebble.exe:0x21ba70`
  splits the text into lines and appends chat entries around `[client+0xddd0]`). No
  `ClientMessage` is built or queued and the network send entry is not called.
- Other callers of the same dispatcher exist at `Pebble.exe:0x1183013`, `0x1184752` and
  `0x1184c11` (function RVA `0x1183060`-`0x118814a`, iterating a vector of string entries);
  their purpose is UNKNOWN.

## 4. Gates (privilege / gamemode / realm / mirror / other)

- **Privilege:** none. No operator bytes (`client+0x5848`/`+0x584a`), no owner/test byte
  (`client+0x3790`), no moderation checks appear in the arm (`0x69580`-`0x69592`) or in the
  handler (`0x6c1f4`-`0x6c23c`, `0x6cb09`-`0x6cb14`, `0x6d26c`-`0x6d391`).
- **Gamemode:** none. No creative/spectator check; the handler only touches the stat and
  bonus fields.
- **Mirror:** none. `client+0x3bc0`/`+0x3bc8` are not read on this path.
- **Realm:** not a deny gate in the arm, but a routing split: the realm/session branch at
  `Pebble.exe:0x6880a` sends `[client+0x39c8] == -1` into the chain that contains
  `/bonus`; joined realms take the other chain (section 3). No realm-key read exists inside
  the handler itself.
- **Other:** none found. The only conditions in the handler are the two optional-integer
  parses.

## 5. Observable effects

- **Sets the crystal bonus fields.** `client+0xede4` (bonus health, HP units, 0..20) and
  `client+0xede8` (bonus mana, 0..10) are overwritten (`Pebble.exe:0x6d295`,
  `Pebble.exe:0x6d29c`).
- **Current health is capped down to the new maximum** (`Pebble.exe:0x6d2a3`):

  ```
  0x6d2a3 mov esi, dword ptr [r14 + 0xe67c]   ; current health
  0x6d2aa call 0x1400c61d0
  0x6d2af cmp esi, eax
  0x6d2b1 cmovl eax, esi
  0x6d2b4 mov dword ptr [r14 + 0xe67c], eax
  ```

  Max health (`Pebble.exe:0xc55d0`, VA `0x1400c61d0`) is
  `20 + min(base, 16) + bonus_health` (the `cmp ecx, 3` / `cmovge` floor is dead given the
  `+0x14`):

  ```
  0xc560d mov eax, dword ptr [rsi + 0xede4]
  0xc5613 cmp edi, 0x10
  0xc5616 mov ecx, 0x10
  0xc561b cmovl ecx, edi
  0xc561e add ecx, eax
  0xc5620 add ecx, 0x14
  ```

- **Current mana is capped down** to `base + bonus_mana + 10` (`Pebble.exe:0x6d2bb`):

  ```
  0x6d2dd mov eax, dword ptr [r14 + 0xede8]
  0x6d2e4 add ecx, eax
  0x6d2e6 add ecx, 0xa
  0x6d2e9 cmp esi, ecx
  0x6d2eb cmovl ecx, esi
  0x6d2f1 mov dword ptr [r14 + 0xe680], ecx
  ```

  Neither cap refills anything - it only lowers current values if they exceed the new max.
- **Prints** `Extra: <bonus_health/2> hearts, <bonus_mana/2> mana stars.` to the local chat
  (`Pebble.exe:0x6d2f8`-`0x6d391`, format string `Pebble.exe:0x1f34ffc`).
- **Same fields are the crystal pickups' bonus.** Picking up a heart crystal does
  `if bonus_health < 0x14 { bonus_health += 2 }` and heals +2 HP up to max
  (`Pebble.exe:0xc8d97`):

  ```
  0xc8d97 mov eax, dword ptr [rdi + 0xede4]
  0xc8d9d cmp eax, 0x14
  0xc8da0 jge 0x1400c9a6a
  0xc8da6 add eax, 2
  0xc8da9 mov dword ptr [rdi + 0xede4], eax
  ```

  and a mana star does `bonus_mana = min(bonus_mana, 8) + 2` (cap 10) plus +2 mana
  (`Pebble.exe:0xc8e1d`: `0xc8e1d cmp eax, 8` / `0xc8e28 add ecx, 2` /
  `0xc8e2b mov dword ptr [rdi + 0xede8], ecx`). A second crystal-item handler at
  `Pebble.exe:0x2e12a2` reads the same fields with the same caps (`cmp eax, 0x14` at
  `0x2e12aa`, `cmp ecx, 0xa` at `0x2e12b9`, `add ecx, 2` at `0x2e12f8` for hearts and
  `0x2e13b7` for mana). So `/bonus` sets the accumulated crystal bonus directly; the help
  wording "extra hearts ... crystals give" describes that same accumulator.
- **Used when (re)spawning.** `Pebble.exe:0x1fd539` / `0x1fd57a` compute
  `mana = base + bonus_mana + 10` and `health = 20 + min(base,16) + bonus_health` for the
  current stat values, and a message built from `a bonus heart`, `a bonus mana star`,
  `a bonus heart and a mana star` and `Death took ...` (`Pebble.exe:0x1f3fc59`-`0x1f3fca0`)
  is emitted based on flags `[client+0xea64]`, `[client+0xea6c]`, `[client+0xea74]`.
  The exact meaning of that message is UNKNOWN (the same function does not write the bonus
  fields; no bonus decrement was found in it).
- **Persisted.** The progress payload carries top-level `bonus_health` and `bonus_mana`
  (`docs/SAVES.md:377`: "`wands`, `bound_returns`, `graves`, `health`, `mana`, `bonus_health`, `bonus_mana`,")
  and the `PlayerSave` struct has the same two fields
  (`.opencode-findings/character-data.md:83`). The offline save field-name matcher compares
  the literals at `Pebble.exe:0xa05116` (`48 b9 62 6f 6e 75 73 5f 6d 61` = `movabs rcx,'bonus_ma'`)
  and `Pebble.exe:0xa05140` (`48 b9 62 6f 6e 75 73 5f 68 65` = `movabs rcx,'bonus_he'`).
  The mapping `client+0xede4/+0xede8` -> these save fields is an identification by behaviour
  (crystal pickups, max-stat formulas, 20/10 caps, death/max-stat use); the exact copy path
  from the client struct to the JSON keys was not traced.

## 6. Unknowns

- **Server-side `/bonus`:** in a joined realm the client does not run this arm. Whether the
  server implements a `/bonus` command (and with what effect) is UNKNOWN; would need the
  server sources or a live server test (out of scope here).
- **Exact semantics of `[client+0x39c8]`** beyond the `-1` sentinel (realm id vs world id vs
  session id) - same open question as `.opencode-findings/command-1207-friends.md:307`.
- **Base stat sources:** `[client+0x6ea8]` stats struct field at `+0x94` (max-mana base) and
  the armour/trim contributions from `0x141286f50` - not decompiled here.
- **Death-message semantics** of the `a bonus heart ...` / `Death took ...` strings in
  `0x1401fe0c0` - whether the bonus is lost on death (no write to the fields was found in
  that function) or the message is only descriptive.
- **The three other dispatcher callers** (`0x1183013`, `0x1184752`, `0x1184c11` in RVA
  `0x1183060`-`0x118814a`) - purpose UNKNOWN (some UI/queue processing over a string vector).
- **Unit of the max-mana base** and whether `bonus_mana` is fully reflected in the mana bar
  UI - not verified.
