# /clear - Pebble 2026121207

Target (read-only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(as given; the same hash is recorded in `docs/ITEMS.md:20`). Repo cwd:
`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`. All VAs below are 1207 image-base VAs
(`0x140000000`) unless stated otherwise; file offsets are raw offsets in the installed image.

Method: read-only static analysis with Python (`pefile`, `capstone`), reusing
`.opencode-findings/command-inventory-1207.md`, `docs/ITEMS.md` and the existing decompiled dumps.
No binary, save, asset or tracked file was modified; no client was attached or restarted.

## Executive summary

`/clear` exists in the 1207 build as help entry 28 ("empty your inventory") and as a real
top-level command matched in the general slash-command dispatcher (function
`0x1400685e0`-`0x140073d0d`). The 5-character match group at `0x14006a108` compares the token
`clear` at `0x14006a138` and jumps to handler `0x14006c169`, which calls `0x14107cc80` on the
`Inventory` at `client+0x6d50` and prints `§7Inventory cleared.` (`0x141f37452`, length `0x15`).
The path has **no privilege, gamemode, realm or mirror gate**; the handler ignores any extra
arguments. It is a **purely local** command: it is not in either static multiplayer command
array and the path performs no network I/O - unmatched commands are answered locally with
"Unknown command". The clear routine zeroes the 32-byte-stride stack vector at `+8` (count at
`+0x10`), a `0x1a0`-byte slot region at `+0x98`, and a dword at `+0x370` (playing the
`purse_out` sound and folding that value into a saturating accumulator at `+0x358`).
Server-side reconciliation in multiplayer is UNKNOWN.

## 1. Existence and syntax

Built-in help entry 28, from the 78-entry static descriptor table (table file `0x1f370b0` /
VA `0x141f394b0`, 16-byte `(ptr,len)` rows, syntax at even rows):

- Row 56 (syntax), file `0x1f37430`: `01 87 f3 41 01 00 00 00 06 00 00 00 00 00 00 00`
  -> ptr `0x141f38701`, len 6; row 57 (description), file `0x1f37440`:
  `07 87 f3 41 01 00 00 00 14 00 00 00 00 00 00 00` -> ptr `0x141f38707`, len 20.
- String bytes, file `0x1f36301` / VA `0x141f38701`:
  `2f 63 6c 65 61 72 65 6d 70 74 79 20 79 6f 75 72 20 69 6e 76 65 6e 74 6f 72 79`
  = `/clearempty your inventory` (table-delimited; no NUL between the two strings).
  So the syntax is exactly `/clear` and the description is `empty your inventory`.
- The same entry exists in the second client flavour: table row at file `0x2156970`
  (`31 7c 15 42 01 00 00 00 06 ...` / `37 7c 15 42 ... 14 ...`) -> strings
  `0x142157c31` (`/clear`) and `0x142157c37` (`empty your inventory`), string bytes at
  file `0x2155831`.

The inventory summary lists the same entry: `.opencode-findings/command-inventory-1207.md:74`
`28 /clear                                               - empty your inventory`.

The help text defines no argument grammar, and the handler parses none (section 3).

## 2. Dispatch path

1. **Chat input -> dispatcher.** In the input-handling function
   `0x140035c30`-`0x14004674e`, a non-empty message whose first byte is `/` is handed to
   `0x1400685e0(client, ptr, len)` at `0x14003b7ae`:
   `0x14003b794: test rdi, rdi` / `je 0x14003e75f`; `0x14003b79a: cmp byte ptr [rbx], 0x2f` /
   `jne 0x14003e16f`; `0x14003b7ae: call 0x1400685e0`.
2. **Raw `/clearchat` fast path (contrast).** The dispatcher entry first checks a 10-byte raw
   input: `0x140068671: cmp rdx, 0xa` / `jne 0x140068803`, then per-byte lowercased compares for
   `/`,`c`,`l`,`e`,`a`,`r`,`c`,`h`,`a`,`t` (`0x14006869b`-`0x1400687ba`). On success it clears
   the chat log vector at `[client+0xddd8]`/`[client+0xdde0]`, sets `[client+0x7a68]=0`
   (`0x1400687bc`-`0x1400687f4`) and returns. `/clear` (6 raw bytes) never enters this path.
3. **General path.** It strips the leading `/` (at `0x140069f46`: `lea rdx,[rcx+1]`,
   `add rcx,rax`, `dec rax`), splits the rest into tokens (`0x1403cade0`, called at
   `0x140069fad`), lowercases the first token into a `String` (`0x141e59b20`, called at
   `0x140069fdd`; the ASCII-lowercase SIMD pass is `0x140068940`-`0x140068a7f`, writing the
   lowered bytes to `[rdi]`), then selects a match chain by first-token length:
   `0x140069fea: lea rax,[r13-1]` / `0x140069fee: cmp rax,0xb` / `0x140069ff2: ja 0x14006b039`,
   jump table at `0x141f1ba3c`. The table entry for length 5 (index 4) is `-0x1eb1934`
   -> `0x14006a108` (read directly from the file; lengths 1-12 resolve to
   `0x14006a018, 0x14006aaa5, 0x14006a4d4, 0x14006a694, 0x14006a108, 0x14006aaf0,
   0x14006adbc, 0x14006a92f, 0x14006b0ae, 0x14006a309, 0x14006b010, 0x14006a0d0`).
4. **The `clear` match.** File `0x69538` / VA `0x14006a138`:
   ```
   b8 63 6c 65 61   mov eax, 0x61656c63      ; "clea"
   41 33 06         xor eax, dword ptr [r14]
   41 0f b6 4e 04   movzx ecx, byte ptr [r14+4]
   83 f1 72         xor ecx, 0x72            ; 'r'
   09 c1            or ecx, eax
   0f 84 19 20 00 00 je 0x14006c169
   ```
   This is an exact 5-byte comparison (`clear`), in the length-5 chain that also matches
   `night`, `equip`, `spawn`, `smite`, `bonus`, `birds`, `music`, `props`, `frogs`, `chime`, ...
5. **Handler.** File `0x6b569` / VA `0x14006c169`:
   ```
   48 89 f7               mov rdi, rsi
   48 8d 8e 50 6d 00 00   lea rcx, [rsi + 0x6d50]   ; Inventory
   e8 08 0b 01 01         call 0x14107cc80
   41 b8 15 00 00 00      mov r8d, 0x15
   48 8d 15 cd b2 ec 01   lea rdx, [rip + 0x1ecb2cd] ; 0x141f37452
   48 89 fe               mov rsi, rdi
   e9 3b 01 00 00         jmp 0x14006c2c8
   ```
   `0x14006c2c8`: `mov rcx, rsi` / `call 0x14021c670` (common chat printer) / `jmp 0x14006c761`.
6. **Arguments ignored.** The handler never reads `r8` (the token count minus one), and its
   only conditional-free body means `/clear <anything>` executes the same code. Statically
   proven by the straight-line handler above; not dynamically tested.

## 3. Local vs multiplayer routing

- `/clear` is **not** in the two static multiplayer command arrays (inventory section 2).
  Array A, file `0x2215ef0` / VA `0x1422182f0`, contains at file `0x2215f39`:
  `...pa/tpaccept/mute/unmute/clearchat` (bytes
  `2f 74 70 61 2f 74 70 61 63 63 65 70 74 2f 6d 75 74 65 2f 75 6e 6d 75 74 65 2f 63 6c 65 61 72 63 68 61 74`);
  array B (`0x2216018` / `0x142218418`) has no `clear` at all. `clearchat` is present, `clear` is not.
- Unmatched commands are answered locally, not forwarded: the default target
  `0x14006b039` formats `§cUnknown command: /<cmd>. Try /help.` (string `0x141f3753d`,
  resolved text `\x15\xc2\xa7cUnknown command: /\xc0\x0c. Try /help.`) and prints it.
- The `/clear` path has no network call: the handler calls only `0x14107cc80` and the chat
  printer `0x14021c670`; the callee calls only the memset import `0x141e7eca0` and the sound
  helper `0x1411f36a0`.
- Conclusion: `/clear` is intercepted client-side and never sent to the server. Whether the
  authoritative server inventory later overrides the local clear in a multiplayer realm is
  **UNKNOWN** (static client analysis cannot decide it; would need server code or a networked
  session/capture).

## 4. Gates

No privilege, gamemode, realm or mirror gate exists on the `/clear` path
(`0x14006a138` -> `0x14006c169` -> `0x14107cc80`). The callee is `0x83` bytes of straight-line
code whose only conditionals are `test r8,r8` (empty stack vector) and `test rdi,rdi`
(zero purse).

Contrast, all in the same dispatcher function and on other commands:

- `/home` checks `dword [client+0x3bc8] == 1` and otherwise the magic-mirror item `0x1f4`:
  `0x140069d61: cmp dword ptr [rsi + 0x3bc8], 1` / `0x140069d68: je ...` /
  `0x140069d6a: lea rcx, [rsi + 0x6d50]` / `0x140069d71: mov dx, 0x1f4` /
  `0x140069d75: call 0x14107cd10`.
- `/visit` checks `0x14006a08c: cmp byte ptr [rsi + 0x3bc0], 0` / `je 0x140069a01`.
- `/test` prints `Leave the private test realm with /test first.` (`0x141f4517c`) from the same
  dispatcher area, but not on the `/clear` branch.

The operator help lines (file `0x1f42b35` onward) do not mention `/clear`, and help entry 28 is
in the common list.

Upstream conditions that do apply: the input must be non-empty and start with `/`
(`0x14003b794`, `0x14003b79a`). A byte at `client+0xee16` is tested at `0x14003b70c`
(`cmp byte ptr [rax + 0xee16], 0` / `jne 0x14003b789`) in the same input function; its meaning
and whether it lies on the `/clear` path are **UNKNOWN** - it is a transient latch (set at
`0x1401d82dc`, cleared at `0x1400a6236`), not a per-command permission check.

## 5. Observable effects

1. Chat feedback `§7Inventory cleared.` - bytes `c2 a7 37 49 6e 76 65 6e 74 6f 72 79 20 63 6c
   65 61 72 65 64 2e` at file `0x1f35052` / VA `0x141f37452`, printed with length `0x15` (21 =
   3-byte colour marker + 18 text bytes) through `0x14021c670`.
2. Inventory mutations in `0x14107cc80`-`0x14107cd03` (argument `rcx = client+0x6d50`):
   - `0x14107cc89: mov r8, qword ptr [rcx + 0x10]` / `0x14107cc92: shl r8, 5` /
     `0x14107cc96: mov rcx, qword ptr [rsi + 8]` / `0x14107cc9c: call memset` -
     zeroes `32 * [base+0x10]` bytes of 32-byte-stride stack entries starting at `[base+8]`.
     The count field at `+0x10` is **not** written (no store to it anywhere in the function),
     so the entries are zeroed in place rather than the length being reset.
   - `0x14107cca1: lea rcx, [rsi + 0x98]` / `0x14107cca8: mov r8d, 0x1a0` /
     `0x14107ccb0: call memset` - zeroes a `0x1a0`-byte (13 x 0x20) slot region at `+0x98`.
   - `0x14107ccb5: mov edi, dword ptr [rsi + 0x370]` / `0x14107ccbb: mov dword ptr [rsi +
     0x370], 0`; if non-zero: `0x14107cccf: lea rcx, [rip + 0x114f32d]` (= `purse_out`,
     `0x1421cc003`) / `mov edx, 9` / `xor r9d, r9d` / `call 0x1411f36a0` (sound helper);
     `0x14107cce3: add rdi, qword ptr [rsi + 0x358]` / `mov rax, -1` / `cmovae rax, rdi` /
     `mov qword ptr [rsi + 0x358], rax` - saturating add of the `+0x370` dword into the
     `+0x358` qword.
3. Struct context: `client+0x6d50` is the `Inventory` (also used for the magic-mirror count
   `0x14107cd10(inventory, 0x1f4)` at `0x140069d75`, and documented in `docs/ITEMS.md`).
   `docs/ITEMS.md:113-118` gives the 18 field names:
   `main backpack quiver armor ring shield cape lantern cart pouch coins production wallet sel containers next_id chests bottles`.
   `docs/ITEMS.md:361` notes `Inventory.main` entry is `{id,n,data}`; the item-value helper
   `0x14107cd10` walks `[base+8]` as a 32-byte-stride vector (bound `[base+0x10]`, capped at
   `0x24`) and compares the first word of each entry as an item id
   (`0x14107d179: cmp word ptr [rdx], 0x10a` with `rdx = [rsi+8] + i*0x20`), matching the
   documented `id`-first stack layout.

Field attribution at the cleared offsets is **INFERRED/UNKNOWN**, not proven:
the vector at `+8` is most plausibly `main`; `+0x370` is treated as a coin value by
`0x14107cd10` (`0x14107d13b: add edi, dword ptr [rsi + 0x370]`), so a coins/purse role is
inferred from that plus the `purse_out` sound; `+0x358`'s role is UNKNOWN.

## 6. Disambiguation - other 5-byte `clear` matches are subcommands

The literal `clear` is matched in many parsers. The ones identified:

- `0x140063d3a` (function `0x140063cf0`): `/effect clear` - sets `[client+0xe2c8]=0` and prints
  `§7Effects cleared.` (`0x141f3635b`); the fallback message there is
  `§cUsage: /effect <...|clear> [seconds]`.
- `0x140081584` (function `0x140081420`): `/birds clear` - clears `[client+0xd928]` and
  `[client+0xd940]`, prints from `0x141f3a376` (`§7The birds are gone.`); usage string
  `§cUsage: /birds [flock|blue|pecker|scare|calm|clear] [x y z]`.
- `0x140067b7f`: `/snowman clear` - clears `[client+0xda28]`/`[client+0xda30]` and prints
  `0x141f36a9b` (`§7The snowmen have shuffled off.`).
- Other 5-byte `clear` matches whose owner was not identified here: `0x140052288`,
  `0x140052406`, `0x1400525a4`, `0x14007aeac`, `0x14007593c`, `0x14007f648`, `0x140149319`,
  `0x1402e3a2f`, `0x14095b4a9`, `0x1410630aa`, `0x141140357`, `0x1411dc069`, `0x1412277f4`.
  Each is a separate match site in a separate function; none is the top-level `/clear`
  dispatch. (The `movabs rdx, 0x636e617261656c63` compares at `0x14054cd8a` and
  `0x14055853a` are the world-gen parameter key `clearance`, not a command.)

## 7. Unknowns and what would resolve them

- Exact `Inventory` field for each cleared offset (`+8`, `+0x98`, `+0x358`, `+0x370`).
  Resolve by tracing field accessors or the serde field-name code against the 18-field run.
- Whether a zeroed stack entry means "empty" and whether `+0x10` is length or capacity
  (Rust `Vec` layout ambiguity). Resolve by finding a push/grow site and an `id == 0` empty check.
- Multiplayer server reconciliation of a local `/clear`. Resolve with server code or a
  networked session test.
- Whether `/CLEAR` uppercase is accepted. The lowercase pass at `0x140068940`-`0x140068a7f`
  plus exact lowercase literals is strong static evidence, but it was not dynamically tested.
- Exact sound parameters of `purse_out` (`xmm2` = purse as double, `r9d = 0` at the call).
- Semantics of the `client+0xee16` latch on the input path.

## 8. Key addresses

| what | file offset | VA |
|---|---|---|
| help table (78 entries) | `0x1f370b0` | `0x141f394b0` |
| help row 56 (`/clear`) | `0x1f37430` | `0x141f39430` |
| `/clear` string (len 6) | `0x1f36301` | `0x141f38701` |
| `empty your inventory` (len 20) | `0x1f36307` | `0x141f38707` |
| second help row 56 | `0x2156970` | (flavour 2) |
| chat input call to dispatcher | - | `0x14003b7ae` |
| dispatcher function | - | `0x1400685e0`-`0x140073d0d` |
| length jump table | - | `0x141f1ba3c` |
| len-5 group entry | - | `0x14006a108` |
| `clear` match | `0x69538` | `0x14006a138`-`0x14006a14a` |
| handler | `0x6b569` | `0x14006c169` |
| chat printer | - | `0x14021c670` |
| clear routine | `0x107c080` | `0x14107cc80`-`0x14107cd03` |
| `Inventory cleared.` message | `0x1f35052` | `0x141f37452` |
| `purse_out` sound name | `0x1cc003` | `0x1421cc003` |
| memset import thunk | - | `0x141e7eca0` |
| sound helper | - | `0x1411f36a0` |
| item-value/mirror helper | - | `0x14107cd10`-`0x14107d502` |
| unknown-command default | - | `0x14006b039` |
