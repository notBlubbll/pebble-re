# `/chests` - build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Read-only static analysis only: no client attached or restarted, no binary/save/asset/tracked file
modified. Addresses are VA (image base `0x140000000`); file offset = VA - `0x140002400` for the
`.rdata`/string region.

**Executive summary.** `/chests` exists (help entry 50) and is a real local dispatcher command:
the length-6 compare at `0x14006ab9c` ("ches"+"ts") jumps to the arm `0x14006d523`, which calls
handler `0x140054460`. With no arguments it prints the current list; with exactly two arguments
`<shape> <on|off>` it validates the shape (`2x1`, `2x2`, `3x2` only - `3x1` is rejected even though
the help table advertises it), removes matching entries from the `chest_sizes` setting, appends the
shape again for "on", saves settings and prints the resulting list. The setting is a `Vec<String>`
stored in the client settings object at `settings+0x48` (`app+0xd780`), serialized to
`settings.json` as key `chest_sizes`. There is **no** privilege, gamemode, realm or mirror gate and
no network send in the handler - it is purely client-local.

## 1. Existence and syntax

Help table entry 50 (`.opencode-findings/command-inventory-1207.md:96`):

```
50 /chests [2x1|3x1|2x2|3x2 on|off]                      - which shapes chests set together join into
```

The runtime strings tell the real grammar:

| role | VA | len | exact text |
|---|---|---|---|
| usage (wrong arg count) | `0x141f35829` | `0x26` (38) | `§cUsage: /chests [2x1|2x2|3x2 on|off]` |
| invalid shape | `0x141f357b1` | `0x45` (69) | `§cChests can join into 2x1, 2x2 or 3x2 (the tall ones are two deep).` |
| feedback format | `0x141f357fd` | - | `§7Chests join into: §f{} (and stand alone).` |
| list separator | `0x141f3176d` | 2 | `, ` (immediately followed by the source path `src/chests.rs`) |

`§` = the project convention for the non-ASCII colour marker byte plus the letter (2 bytes).

Raw bytes at `0x141f357fd` read: `..7Chests join into: .. (and stand alon` - i.e. `§7Chests join
into: §f` ... ` (and stand alone).` with one `{}` slot.

## 2. Dispatch chain

1. Length-6 bucket entry `0x14006aaf0` (length jump table; see
   `.opencode-findings/command-1207-pickup.md` §2 for the table mechanism).
2. Name compare at `0x14006ab9c`:
   ```
   14006ab9c: b8 63 68 65 73     mov  eax,0x73656863   ; "ches"
   14006aba1: 41 33 06           xor  eax,[r14]
   14006aba4: 41 0f b7 4e 04     movzx ecx,word [r14+4]
   14006aba9: 81 f1 74 73 00 00  xor  ecx,0x7374      ; "ts"
   14006abaf: 09 c1              or   ecx,eax
   14006abb1: 0f 84 6c 29 00 00  je   0x14006d523
   ```
3. Arm `0x14006d523`:
   ```
   14006d523: 48 89 f1     mov rcx,rsi
   14006d526: e8 35 6f fe ff call 0x140054460
   14006d52b: e9 31 f2 ff ff jmp 0x14006c761
   ```
   `rsi` = client/app pointer, `rdx` = argument array, `r8` = argument count (same convention as
   other arms). No gate between the compare and the call.

Handler range: `0x140054460` up to `ret` at `0x140054b4c` (cleanup/panic landing pads follow to
`0x140054bec`).

## 3. Argument grammar and validation (handler `0x140054460`)

Argument count (`r8`):

```
140054486: 4d 85 c0        test r8,r8
140054489: 0f 84 f8 04 00 00 je  0x140054987        ; 0 args -> print current list
14005448f: 49 83 f8 02     cmp  r8,0x2
140054493: 75 1c           jne  0x1400544b1        ; anything else -> usage
```

So exactly 0 or 2 arguments are accepted. `/chests 2x1` or `/chests off` (1 arg) prints the usage
line. Arguments are 16-byte `&str` pairs: arg0 at `[args]`/`[args+8]`, arg1 at
`[args+0x10]`/`[args+0x18]` (read at `0x14005490d`).

Arg0 (shape) is copied to the heap and ASCII-lowercased (`0x1400544e9`-`0x1400546a5`; the
`lea r8d,[rdx-0x41]; cmp r8b,0x1a; shl r8b,5; or r8b,dl` idiom at `0x140054644` is to-lowercase).

The lowercased text is then parsed around the first `x` (`0x14006...` in-handler: search
`0x1400546f0: 80 3c 10 78 cmp BYTE PTR [rax+rdx],0x78`, digit parsing `0x140054783`-`0x1400548bd`).
Let `dl` = number before `x`, `al` = number after `x`. Validation:

```
1400548bd: 80 fa 01        cmp dl,0x1
1400548c0: 75 33           jne 0x1400548f5
1400548c2: 3c 01           cmp al,0x1
1400548c4: 75 2f           jne 0x1400548f5
1400548c6: (invalid-shape message)
1400548f5: 8d 4a ff        lea ecx,[rdx-0x1]
1400548f8: 80 f9 01        cmp cl,0x1
1400548fb: 77 04           ja  0x140054901
1400548fd: 3c 01           cmp al,0x1
1400548ff: 74 0c           je  0x14005490d
140054901: 80 e2 fe        and dl,0xfe
140054904: 80 fa 02        cmp dl,0x2
140054907: 75 bd           jne 0x1400548c6
140054909: 3c 02           cmp al,0x2
14005490b: 75 b9           jne 0x1400548c6
```

Resulting accepted set: **(2,1), (2,2), (3,2)**. `(1,1)`, `(1,2)`, `(3,1)` and everything else are
rejected. This matches the usage and error strings (`2x1|2x2|3x2`) and contradicts help entry 50's
`3x1`, which is stale in this build.

Invalid shape (`0x1400548c6`):

```
1400548c6: 48 8d 15 e4 0e ee 01 lea rdx,[rip+0x1ee0ee4]  # 0x141f357b1
1400548cd: 41 b8 45 00 00 00    mov r8d,0x45
1400548d3: 48 89 f1           mov rcx,rsi
1400548d6: e8 95 7d 1c 00     call 0x14021c670       ; chat print
```

Usage path (`0x1400544b1`): `lea rdx,[rip+0x1ee1371] # 0x141f35829`, `mov r8d,0x26`, tail-jump
`0x14021c670`.

## 4. `on` / `off` parsing

`0x14005490d`-`0x140054935`:

```
140054915: 48 83 f9 02     cmp  rcx,2           ; rcx = arg1 len
140054919: 73 0a           jae  0x140054925
14005491b: 48 85 c9        test rcx,rcx
14005491e: 75 0c           jne  0x14005492c      ; len 1
140054920: 40 b5 01        mov  bpl,1          ; empty -> "on"-like
140054925: 66 81 38 6f 66  cmp  word [rax],0x666f ; "of"
14005492a: 74 09           je   0x140054935      ; "of..." -> ebp = 0
14005492c: 80 38 6e        cmp  byte [rax],0x6e ; 'n'
14005492f: 40 0f 95 c5     setne bpl           ; not 'n' -> 1
140054935: 31 ed           xor  ebp,ebp
```

So `off` (or any token beginning `of`) and any token beginning with `n` select the "off" path;
every other token (including `on`, and also garbage such as `yes`) selects the "on" path. The
second token is not otherwise validated.

## 5. Effect and storage

`0x140054937`-`0x14005498…`:

```
140054937: 4c 8d b6 80 d7 00 00 lea r14,[rsi+0xd780]  ; chest_sizes Vec<String>
140054946: e8 45 ed 2f 00     call 0x140353690      ; retain-style filter (see below)
14005494b: 4c 8d be 38 d7 00 00 lea r15,[rsi+0xd738]  ; settings object
140054952: 40 84 ed           test bpl,bpl
140054955: 74 17              je   0x14005496e
   ; "on":
14005495f: e8 8c 22 28 00     call 0x1402d6bf0      ; Vec::push(shape)
140054967: e8 44 e4 c7 00     call 0x140cd2db0      ; save settings
   ; "off":
140054971: e8 3a e4 c7 00     call 0x140cd2db0      ; save settings
```

- `0x140353690` is a `Vec::retain`-style filter: it walks the 24-byte elements, lowercases each
  element before comparing, frees the discarded ones and writes the new length at
  `0x140353b8a: 4c 89 66 10  mov [rsi+0x10],r12`. Called unconditionally, so both `on` and `off`
  first remove every matching shape; `on` then appends the (lowercased) shape at the end, `off`
  leaves it removed. Exact comparison predicate: high confidence "case-insensitive equality",
  not proven byte-for-byte.
- `0x1402d6bf0` is `Vec::push` for 24-byte elements (capacity check at `0x1402d6c01`, element copy
  at `0x1402d6c1f`, `inc rbx; mov [rdi+0x10],rbx` at `0x1402d6c26`).
- `0x140cd2db0` is the settings save function (same one used by `/mute`, see
  `.opencode-findings/command-1207-mute.md` §4.5).

**Field offset proof** - the settings serializer:

```
140cd33cf: 4c 8d 4b 48        lea  r9,[rbx+0x48]
140cd33d3: 48 8d 15 69 0f 2e 01 lea rdx,[rip+0x12e0f69] # 0x141fb4343  "chest_sizes"
140cd33df: 41 b8 0b 00 00 00  mov  r8d,0xb
140cd33e5: e8 a6 7d 56 00     call 0x14123b190     ; Vec<String> serializer
```

`rbx` here is the settings object (`0x140cd3386: lea r9,[rbx+0xc2]` = `voice_muted`,
`0x140cd33ac: lea r9,[rbx+0x30]` = `muted`). Since the settings base is `app+0xd738`
(`0x140cd2db0` caller passes `rsi+0xd738`), `chest_sizes` is the `Vec<String>` at
`settings+0x48` = `app+0xd780`.

**Persistence:** `%APPDATA%\Pebble\settings.json` (config dir; `docs/SAVES.md:71-77`:

> `## 3. settings.json`
> `Plain JSON, pretty-printed with two-space indent and CRLF line endings, written whole`

and the key row `docs/SAVES.md:118`:

> `| chest_sizes | array of strings | ["3x2","2x2","2x1"] | which chest shapes join; values are the /chests shapes 2x1|3x1|2x2|3x2 |`)

## 6. Feedback / print path

`0x140054987` onward: settings at `rsi+0xd738`, list read into `[rsp+0x78..]`, elements joined with
`, ` (`0x141f3176d`, formatting call `0x140df4c60` at `0x1400549e4`), then

```
140054aab: 48 8d 15 4b 0d ee 01 lea rdx,[rip+0x1ee0d4b] # 0x141f357fd
140054abc: e8 1f 8b e0 01     call 0x141e5d5e0      ; format "§7Chests join into: §f{} (and stand alone)."
140054af0: e8 7b 7b 1c 00     call 0x14021c670      ; chat print
```

Empty list: `0x140054a54`-`0x140054a95` allocates 7 bytes and writes `noth` (`0x140054a78:
c7 00 6e 6f 74 68`) + `hing` (`0x140054a71: c7 40 03 68 69 6e 67`), i.e. the word `nothing`, then
the same format/print.

Observable messages:
- `/chests` -> `§7Chests join into: §f<shape, shape, ...> (and stand alone).`
- `/chests` with empty list -> `§7Chests join into: §fnothing (and stand alone).`
- wrong arg count -> `§cUsage: /chests [2x1|2x2|3x2 on|off]`
- bad shape -> `§cChests can join into 2x1, 2x2 or 3x2 (the tall ones are two deep).`
- success messages for changing the setting: none besides the resulting list print.

## 7. Gates

None. The handler contains no privilege/owner check (`client+0x3790`), no mirror check
(`client+0x3bc0` / item `0x1f4`), no gamemode/spectator check and no realm check; the only
branches are argc (`0x140054486`, `0x14005448f`), the shape parser (`0x1400548bd`-`0x14005490b`) and
the on/off test (`0x140054952`). It is not listed in the operator-gated help lines
(`.opencode-findings/command-inventory-1207.md` §5).

## 8. Local vs multiplayer routing

Client-local. The handler only mutates the local settings object and prints through the local
chat-print function `0x14021c670`; there is no serialization/network send call between
`0x140054460` and `0x140054b4c`. `/chests` is also not among the multiplayer command names
(`.opencode-findings/command-inventory-1207.md` §2, arrays A/B). In a realm the local setting is
still changed - whether it influences server-side chest containers was not established (UNKNOWN).

## 9. Observable effects and quirks

- Prints the current list; changes `settings.chest_sizes`; saves settings.
- Duplicate handling: retain-then-push means an existing entry is removed and re-appended on
  `on` (the shape moves to the end, duplicates collapse).
- Shapes are stored exactly as typed (lowercased), not canonicalised: `/chests 02x1 on` passes
  the numeric validation and stores `02x1`, which then does not match a stored `2x1`.
- Any second token not starting with `n` and not starting with `of` behaves like `on`.
- The help table advertises `3x1`; the validator rejects it.
- Block registry string run contains `chest_2x1`, `chest_2x2`, `chest_3x2` (and plain `chest`) but
  no `chest_3x1`; the module path `src/chests.rs` sits right after the `, ` separator literal.
  The actual join/placement code that consumes `settings+0x48` was not decompiled here.

## 10. UNKNOWNs

1. Which code reads `settings+0x48` (`chest_sizes`) to actually join chest blocks, and what
   exactly it does with each shape (block ids `chest_2x1`/`chest_2x2`/`chest_3x2` are the likely
   outputs; `src/chests.rs` is the likely module).
2. Whether the setting affects only visuals/local placement or also the server-side chest
   container (the realm owns chest state; `shared_chests.rs` appears in a network error string).
3. True built-in default. `["3x2","2x2","2x1"]` is the live value in the user profile
   (`_re/settings.backup.json:48-52`, `docs/SAVES.md:118`); `docs/SAVES.md:81-82` states defaults
   are not recovered from the binary. The static string trio `3x22x22x1` exists in `.rdata`
   (next to `ErrorEmptyDisconnectedCrispPlayer`) but its association with the default is inferred,
   not proven.
4. Whether the settings save writes to disk immediately (the save function `0x140cd2db0` was
   identified by prior research; the file write itself was not observed here).
5. Exact case-folding/comparison semantics of the retain filter `0x140353690`.
6. Runtime behaviour in multiplayer realms was not tested (static evidence only).
