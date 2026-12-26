# `/seed` - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build; every
address below is for the installed 1207 image.

Method: read-only static analysis with `peoff.py` (PE section/VA helpers) + `capstone` 5.0.7
from system Python, plus the existing research under `.opencode-findings/` and `docs/`.
No Binary Ninja server was listening on the project's usual port (8099), so no BN session was
used and no fresh BN analysis was started. No client or service was attached to or restarted;
no binary, save, asset or tracked file was modified. Scratch scripts live under
`%LOCALAPPDATA%\Temp\opencode\` and are not committed.

Addresses are given as **file offset / VA** for the 1207 image (image base `0x140000000`).
Quoted instruction lines are verbatim capstone output; quoted hex is verbatim bytes.

## Executive summary

- `/seed` exists in 1207 as a real dispatched command: help-table entry 16
  (`/seed` - `show the current world's seed`) and a name-comparison arm at
  `0x14006A86A` (`cmp dword ptr [r14], 0x64656573` = `"seed"`).
- The arm is only in the **local command chain**: the dispatcher branches on
  `[client+0x39C8] == -1` at `0x14006880A` and the `/seed` arm is reached through the
  length-indexed matcher used on that branch. The multiplayer command path has no
  `"seed"` comparison at all (exhaustive scan of the 46 KB dispatcher found exactly one).
- No privilege, gamemode or magic-mirror gate exists on the arm. The only client fields it
  reads are `+0x7FE0`, `+0x8028`, `+0x8100` and `+0xE948`, and those checks select **which
  numeric seed value is displayed**, not whether the command runs.
- Observable effect: exactly one local chat line, format literal
  `0c c2 a7 37 53 65 65 64 3a 20 c2 a7 66 c0 00` = `"§7Seed: §f<arg0>"`, printed through
  the chat printer `0x14021C670`. No network send and no persistent state write was found.
- Displayed number: `qword [client+0x8100]` (normal path and `[+0x8028] == -1` path), or
  `qword [client+0xE948]` when `[client+0x7FE0] == -1`.
- The separate `seed` immediate chain at file `0x10B947A` / VA `0x1410BA07A` is **not** tied
  to `/seed`: it is a general name matcher called on the token after `"item"`
  (`0x1400652AE`), and its `seed` arm sets id `0x127` = 295, the catalog id of `wheat_seeds`.

## 1. Existence and exact strings

### 1.1 Help-table entry 16

The built-in help table is the 78-entry `(syntax, description)` array at file `0x1F370B0`
/ VA `0x141F394B0` (`command-inventory-1207.md:17-21`, `:42-44`). Entry 16 is at file
`0x1F372B0`, which holds the two `&str` descriptors:

```
0x1F372B0  ad 84 f3 41 01 00 00 00 05 00 00 00 00 00 00 00
0x1F372C0  b2 84 f3 41 01 00 00 00 1d 00 00 00 00 00 00 00
```

i.e. syntax pointer `0x141F384AD` / length 5 (`"/seed"`) and description pointer
`0x141F384B2` / length `0x1D` = 29 (`"show the current world's seed"`).
The inventory records the same row (`command-inventory-1207.md:62`):

> `16 /seed                                                - show the current world's seed`

The same strings+table are duplicated at file `0x21565F0` / VA `0x1421589F0`
(`command-inventory-1207.md:19-21`).

### 1.2 Dispatcher name comparison

The chat-command dispatcher is `0x1400685E0-0x140073D0D` (`.pdata` range), entered from
the chat-send path (`command-1207-gamemode.md:140-141`):

> `0x14003b7a3 mov rcx, qword ptr [rsp + 0x68]`
> `0x14003b7ae e82dce0200 call 0x1400685e0`

A full scan of that function's disassembly for the bytes `73 65 65 64` finds exactly one
`"seed"` comparison:

```
0x14006a86a  cmp dword ptr [r14], 0x64656573     ; "seed"
0x14006a871  mov rsi, qword ptr [rsp + 0x38]
0x14006a876  jne 0x14006b039
```

`r14` is the first-token bytes. No other `"seed"` compare exists in the dispatcher, so this
is the only top-level `/seed` arm.

## 2. Syntax

- `/seed` - no arguments (`/seed` help syntax has no placeholder, section 1.1).
- The arm never reads the argument list: it only inspects `[r14]` (the command token) and
  client fields, so extra arguments are ignored by the arm (no argument-count check or
  usage string exists for `/seed`).
- The leading slash is required by the local chain: `0x140069E83 cmp byte ptr [rax], 0x2f`
  (`'/'`), and the token is taken after it (`0x140069F46 lea rdx, [rcx + 1]`).
- The command token is compared byte-exactly against lowercase immediates; the local chain
  does no case folding (the UTF-8 normaliser called at entry, `0x140DEEFD0`, only validates
  continuation bytes - it does not lowercase). `/SEED` is therefore not expected to match;
  not runtime-tested.

## 3. Dispatch and routing (local vs multiplayer)

Dispatcher entry: `0x1400685E0`. The session branch is at `0x14006880A`:

```
0x14006880a  cmp dword ptr [rsi + 0x39c8], -1
0x140068811  je 0x140069e7e
0x140068817  lea r12, [rsi + 0x39c8]
```

`rsi` is the client pointer. `[client+0x39C8]` is a `u32` realm/world identity with `-1` as
"none" (`command-1207-friends.md:254`; `command-1207-clearchat.md:176-177`). The meaning of
the branch (terminology from `command-1207-worldkind.md:58-61`):

- `== -1` -> local command chain at `0x140069E7E`.
- otherwise -> multiplayer command path at `0x140068817`.

`/seed` is in the **local chain**: the `0x140069E7E` path splits the first token and
length-indexes it (`0x140069FEA lea rax, [r13 - 1]` / `0x140069FF2 ja 0x14006B039` /
`0x14006A008 lea rcx, [rip + 0x1eb1a2d]` -> jump table `0x141F1BA3C`). For a 4-byte token
the table index 3 lands at `0x14006A694` (`command-1207-help.md:112-127`:

> `[3] -> 0x14006a694`

), whose chain of 4-char compares contains `"seed"` at `0x14006A86A`.

Consequences:

- In a local session (`[client+0x39C8] == -1`) `/seed` is intercepted and answered by the
  client itself (section 4).
- In a multiplayer session (`[client+0x39C8] != -1`) the dispatcher has no `/seed` match.
  What the user sees there is **UNKNOWN**: candidates are the multiplayer fallback toast
  `That command is unavailable in this session.` (printed at `0x140069A01`, length `0x2C`)
  or forwarding of the raw text to the server. The local server emulator does not implement
  a `/seed` chat command (`_re/server.py` has no such handler), and no server binary is
  available. A runtime test in a multiplayer session would resolve it.

## 4. Gates (privilege / gamemode / realm / mirror / other)

| gate | result |
|---|---|
| privilege / operator | **none** - no `[client+0x5EC8]`, `[client+0x5ECA]` or `[client+0x3790]` read in `0x14006A86A`-`0x14006A92A` |
| gamemode / spectator | **none** - no gamemode byte, no `[client+0x3788]` or `[client+0xEE11]` read |
| realm / session | **routing only**: `0x14006880A`/`0x140068811` (local chain only when `[+0x39C8] == -1`); inside the arm `0x14006A87C`/`0x14006A884` and `0x14006A88F`/`0x14006A897` select the seed source (below) |
| mirror | **none** - no `[client+0x3BC0]` read; the complete `+0x3BC0` read table (`mirror-bypass-1207.md:125-134`) contains no `/seed` address |
| other | leading `/` and exact first token `"seed"` (section 2); no argument validation |

The arm and its source-selection branches:

```
0x14006a86a  cmp dword ptr [r14], 0x64656573     ; "seed"
0x14006a871  mov rsi, qword ptr [rsp + 0x38]     ; client
0x14006a876  jne 0x14006b039                     ; no match -> unknown-command print
0x14006a87c  cmp qword ptr [rsi + 0x7fe0], -1
0x14006a884  je 0x1400730d2                      ; Home key absent -> use [0xe948]
0x14006a88a  mov rax, qword ptr [rsp + 0x38]
0x14006a88f  cmp qword ptr [rax + 0x8028], -1
0x14006a897  je 0x1400730d9                      ; second option absent -> [0x8100] via 0x140348020
0x14006a89d  mov rax, qword ptr [rsp + 0x38]
0x14006a8a2  mov rcx, qword ptr [rax + 0x8100]
0x14006a8a9  lea rdx, [rsp + 0x290]
0x14006a8b1  mov r8d, 0x14
0x14006a8b7  call 0x141e68a30                     ; u64 -> decimal text into 20-byte buffer
```

and the two selection targets:

```
0x1400730d2  mov eax, 0xe948
0x1400730d7  jmp 0x1400730de
0x1400730d9  mov eax, 0x8100
0x1400730de  mov rcx, qword ptr [rsp + 0x38]
0x1400730e3  mov rdx, qword ptr [rcx + rax]      ; qword seed value
0x1400730e7  lea rcx, [rsp + 0x1c0]
0x1400730ef  call 0x140348020                     ; decimal formatter (signed branch inside)
```

Field identities (from existing research, not re-proven here):

- `client+0x7FE0` is `Option<HomeKey>` (`command-1207-dim.md:244`:
  > `0x140078809  cmp qword ptr [rdi + 0x7fe0], -1   ; Option<HomeKey> is None?`
  ).
- `client+0x8028` is the "second key/option" of the realm/dimension block
  (`command-1207-loot.md:183`), meaning UNKNOWN.
- `client+0x8100` and `client+0xE948` are the numeric state words also hashed for trim
  effects (`command-1207-wear-trim.md:179-180`:
  > where `hash32` hashes a client state word (`[r13+0x8100]`, or `[r13+0xe948]` when
  > `[r13+0x7fe0] == -1`). On failure: `§cUnknown trim '<id>'.`
  ).

## 5. Observable effects

1. **One local chat line.** The literal at file `0x1F34789` / VA `0x141F36B89`, referenced by
   `0x140073113 lea rdx, [rip + 0x1ec3a6f]`, is:

   ```
   0c c2 a7 37 53 65 65 64 3a 20 c2 a7 66 c0 00
   ```

   The first byte `0x0C` = 12 is the length of `"§7Seed: §f"` (`c2 a7 37` = `§7`,
   `53 65 65 64 3a 20` = `Seed: `, `c2 a7 66` = `§f`), and `c0 00` is the placeholder for
   argument 0 in the project's compact chat-message encoding. (The neighbouring literal
   starts with `16` = 22 for `"§7Spawn point set to "`, which confirms the length-prefix
   reading.)
2. **Formatted and printed.** `0x1400730F4`-`0x14007312A` builds the format arguments and
   calls the message formatter `0x141E5D5E0`; the resulting text is printed at
   `0x14007314F`:

   ```
   0x140073147  mov rcx, qword ptr [rsp + 0x38]   ; client
   0x14007314c  mov rdx, r14
   0x14007314f  call 0x14021c670                   ; local chat print
   ```

   `0x14021C670` is the chat printer used by the other command handlers
   (`command-1207-r.md:205`: "Error paths print the chat lines in section 5 through
   `0x14021c670`."; `command-1207-visit.md:100`).
3. **Displayed value.**
   - `[client+0x7FE0] == -1` -> `qword [client+0xE948]` (formatter `0x140348020`).
   - `[client+0x7FE0] != -1` and `[client+0x8028] == -1` -> `qword [client+0x8100]`
     (formatter `0x140348020`).
   - both present -> `qword [client+0x8100]` (unsigned decimal via `0x141E68A30`, an
     integer-to-decimal routine visible as division by 10000 and a digit table,
     then `0x140909A70`).
   `0x140348020` contains a sign test (`test r14, r14` / `js`) and allocates 20 bytes for a
   negative value vs 19 otherwise, i.e. it renders an i64-style signed decimal; the exact
   Rust types of the fields are not established.
4. **No other effect** was found in the arm: no write to client state, no sound call, and no
   network send (`0x1411A1A70` is not called; the only calls in the arm are
   `0x141E68A30`, `0x140909A70`, `0x141E7ED60`, `0x140348020`, `0x141E5D5E0`, `0x14021C670`).

## 6. The separate `seed` immediate chain at file `0x10B947A` - NOT `/seed`

The inventory left it unclassified (`command-inventory-1207.md:206-208`):

> A separate immediate chain at file `0x10b947a` / VA `0x1410ba07a`
> (`seed, pork, jump, coin, gold, book, mana, star, bomb, cart, sign`) is likely a
> sub-command or item-name match, not top-level commands - unclassified.

It cannot be tied to `/seed`; the evidence points to an item-name matcher:

```
0x1410ba07a  cmp dword ptr [r14], 0x64656573     ; "seed"
0x1410ba081  je 0x1410ba696
...
0x1410ba696  mov r15w, 0x127                      ; 295
0x1410ba69b  jmp 0x1410ba86a                      ; shared return tail
```

- The containing function `0x1410B9680-0x1410BA92B` is a general string -> `u16` id
  resolver with 14 call sites (`call` scan to `0x1410B9680`), not a chat dispatcher.
- One caller is `0x1400651D0-0x140067963`, which first checks the token `"item"`
  (`0x140065240 cmp cl, 0x69` ... `0x140065297 cmp cl, 0x6d`) and then calls the resolver
  with the next token:

  ```
  0x1400652a6  mov rcx, qword ptr [rdi + 0x10]
  0x1400652aa  mov rdx, qword ptr [rdi + 0x18]
  0x1400652ae  call 0x1410b9680
  0x1400652bb  mov ebp, edx
  ```

  The id is later passed to an item placement routine (`0x1400657c4 mov rcx, rbp` /
  `0x1400657c7 call 0x140f1b990`).
- `0x127` = 295 is exactly the item-catalog id of `wheat_seeds` (`docs/ITEMS.md:494`):
  > `| 295 (0x127) | `wheat_seeds` | Wheat Seeds | not established | `0x1410afdcd` |`

  The shared tail at `0x1410BA86A` can still override `r15d` from `ecx`
  (`0x1410ba86c cmovne r15d, ecx`), so the final id for every input spelling is not
  fully traced; the item interpretation rests on the call context and the id match, and
  is an inference, not a runtime-proven fact.
- The `/seed` dispatcher arm (`0x14006A86A`) never calls `0x1410B9680`, so the two code
  paths are disjoint.

## 7. Unknowns and what would resolve them

| unknown | status | what would resolve it |
|---|---|---|
| exact meanings of `client+0x7FE0`, `+0x8028`, `+0x8100`, `+0xE948` | `0x7FE0` = `Option<HomeKey>` (prior finding); others UNKNOWN realm/dimension state | decompile the realm/dimension loaders (`0x140273130` region) and trace the writers of `+0x8100`/`+0xE948` |
| whether `/seed` works in a multiplayer session | UNKNOWN - no `/seed` match in the multiplayer chain; toast vs server forwarding not proven | runtime test in a multiplayer session, or a full CFG trace of the multiplayer fallthrough |
| whether `welcome.mirror` / a mirrored Home changes the seed source | UNKNOWN - the arm reads no `+0x3BC0`; no dataflow from `mirror` to `+0x8100`/`+0xE948` was traced | trace the writers of `+0x8100`/`+0xE948` across a mirrored and a non-mirrored join |
| signedness / Rust types of the displayed values | UNKNOWN - one formatter is unsigned (u64 division), the other has an i64 sign branch | decompile `0x141E68A30` and `0x140348020` argument structs |
| final returned id of the `0x10B947A` chain's `seed` arm | partially traced (`0x127`, tail can override) | decompile the tail `0x1410BA86A` and the id consumer `0x140F1B990` |
| whether `/SEED` matches | not runtime-tested; exact lowercase compare, no folding seen | runtime test |
