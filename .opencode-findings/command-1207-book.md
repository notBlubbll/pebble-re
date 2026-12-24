# `/book` (and the shared `/tossbook` arm) - Pebble 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
All binary addresses below are VAs in that 1207 image (image base `0x140000000`); file offsets are
given where a literal was located. Method: read-only static analysis with capstone/pefile over
small targeted regions plus the existing findings/docs; no client was attached or restarted and no
Binary Ninja project was rebuilt. Disassembly lines quoted below are capstone output for the exact
bytes at that address.

## Executive summary

- `/book` exists (help table entry 66) and is dispatched locally by a 4-byte prefix compare
  `cmp dword ptr [r14], 0x6b6f6f62` ("book") at `Pebble.exe:0x14006a7e8`, jumping to the shared arm
  at `0x14006e0b5`. `/tossbook` is matched by a full 8-byte compare at `Pebble.exe:0x14006a9d4` and
  jumps to the **same** arm.
- Syntax from the help table: `/book [title | text]`. The argument spans are stitched by
  `0x140df5120`, then split at the **first `|` byte (0x7c)** by `0x140001490` (a `split_once`
  helper), each half is trimmed by `0x140002dd0`, and if there is no `|` both halves are the whole
  input. Title = part before `|`, text = part after (inference from the help syntax and split
  order).
- The handler builds a signed book as `written_book`, item id **0x142** (322): the stack is
  `mov qword ptr [rsp + 0x2a0], 0x10142` and the toss path validates
  `movzx eax, word ptr [rdx + 0x10]` / `cmp eax, 0x142`.
- The book's `Art` is registered in a client-side art store at `client+0xe910` by `0x140ce3b60`
  (entry stride 0xa0, returns an index in `eax`); the stack carries that index at `+8`.
- `/book` then inserts the stack into the inventory vector at `client+0x6d50` with `0x14107b930`
  (the same insert helper used by `/give`); an unplaceable remainder is dropped on the ground via
  `0x1401cd440`. `/tossbook` instead branches at `0x14006e336`-`0x14006e349` to `0x1401d90f0`,
  which spawns the book on the ground and marks a book record at `client+0xd8c0`.
- No privilege, gamemode, realm, mirror or connection gate is read in the arm. No network send and
  no chat/sound feedback were found in the arm. Local in both single-player and multiplayer; what
  the server does with the changed inventory is UNKNOWN.

## 1. Existence and dispatch

Help entry 66 (from `.opencode-findings/command-inventory-1207.md:112`):

> 66 /book [title | text]                                 - give yourself a signed book

The syntax literal itself is in the help string run at file `0x1f36e2e` / VA `0x141f3922e`
(40-byte read: `/book [title | text]give yourself a sign`); entry 67 follows at file `0x1f36e5e` /
VA `0x141f3925e` (`tossbook [title | text]throw a signed bo`).

Dispatch chain (main chain starts at `Pebble.exe:0x14006a694`):

- `/book` prefix compare and branch:

  ```
  Pebble.exe:0x14006a7e8 cmp dword ptr [r14], 0x6b6f6f62
  Pebble.exe:0x14006a7ef je 0x14006e0b5
  ```

  Only the first four bytes are compared here, so the arm itself re-checks the full name (section 8).
- `/tossbook` full-name compare and branch to the same arm:

  ```
  Pebble.exe:0x14006a9d4 movabs rax, 0x6b6f6f6273736f74
  Pebble.exe:0x14006a9de cmp qword ptr [r14], rax
  Pebble.exe:0x14006a9e1 je 0x14006e0b5
  ```

  `0x6b6f6f6273736f74` is little-endian `tossbook`.
- `r14` is the command-name pointer (the whole chain compares dwords at `[r14]`); the arm's
  argument inputs are `r15` (span array) and `[rsp+0x40]` (span count), passed as
  `mov rdx, r15` / `mov r8, qword ptr [rsp + 0x40]` at `Pebble.exe:0x14006e0cd`.

## 2. Syntax and how title/text are split

Order of operations in the arm (`0x14006e0b5` onward):

1. `Pebble.exe:0x14006e0d5 call 0x140df5120` - lays the argument spans out into one owned string at
   `[rsp+0x80..0x98]` (`0x140df5120` walks `(ptr,len)` pairs: `mov r13, qword ptr [rdx + 8]`,
   `mov rbp, qword ptr [r12]`, and copies them with `0x141e7ed60`). The exact separator bytes
   inserted between spans were **not** established - UNKNOWN.
2. `Pebble.exe:0x14006e105 mov r9d, 0x7c` then `Pebble.exe:0x14006e10b call 0x140001490`.
   `0x140001490` is `split_once(sep)` on the laid-out string: it scans for the byte in `bpl`
   (`Pebble.exe:0x1400014d0 cmp byte ptr [rax + rdx], bpl` / `je 0x1400014ee`) and writes either
   four qwords `(before_ptr, before_len, after_ptr, after_len)` or a zero first qword when the
   separator is absent:

   ```
   Pebble.exe:0x140001509 mov qword ptr [rdi], rbx
   Pebble.exe:0x14000150c mov qword ptr [rdi + 8], rdx
   Pebble.exe:0x140001510 mov qword ptr [rdi + 0x10], rax
   ```

   `0x7c` is the ASCII `|`, matching the help syntax `[title | text]`.
3. `Pebble.exe:0x14006e150 call 0x140002dd0` - trims both halves (it calls the char-iterating
   helper `0x140deefd0` on each part: `Pebble.exe:0x140002df5 call 0x140deefd0` and
   `Pebble.exe:0x140002e06 call 0x140deefd0`). If no `|` was present it duplicates the laid-out
   string into both output slots:

   ```
   Pebble.exe:0x140002e1c movups xmm0, xmmword ptr [r8]
   Pebble.exe:0x140002e25 movups xmmword ptr [rsi + 0x10], xmm1
   Pebble.exe:0x140002e29 movups xmmword ptr [rsi], xmm0
   ```

   So with no separator, title and text are both the whole input.
4. The two trimmed strings are then consumed when building the book (section 3): first pair
   `[rsp+0x290]`/`[rsp+0x298]`, second pair `[rsp+0x2a0]`/`[rsp+0x2a8]`
   (`Pebble.exe:0x14006e155 mov rax, qword ptr [rsp + 0x290]`,
   `Pebble.exe:0x14006e17a mov rbx, qword ptr [rsp + 0x2a8]`).

Title = before-`|`, text = after-`|` is the natural reading of the help syntax `[title | text]` and
of the split order, but which `Art` field receives which half is **UNKNOWN** (the Art field offsets
were not recovered; see section 9). No `Usage: /book` error literal exists in the image (exact
literal search: zero hits), consistent with both arguments being optional.

## 3. Handler walk-through (shared arm `0x14006e0b5`)

```
Pebble.exe:0x14006e0b5 mov qword ptr [rsp + 0x20], 1
Pebble.exe:0x14006e0d5 call 0x140df5120        ; lay out argument spans
Pebble.exe:0x14006e10b call 0x140001490        ; split_once('|')
Pebble.exe:0x14006e150 call 0x140002dd0        ; trim halves / duplicate if no '|'
Pebble.exe:0x14006e192 call 0x140cc96b0        ; initialise Art (0x98-byte struct, 256-byte page buffer)
Pebble.exe:0x14006e1a1 call 0x1403463d0        ; alloc(0x18)
Pebble.exe:0x14006e2d4 lea rdi, [rax + 0xe910] ; art store on the client
Pebble.exe:0x14006e2ff call 0x140ce3b60        ; register Art -> index in eax
Pebble.exe:0x14006e304 mov dword ptr [rsp + 0x298], eax
Pebble.exe:0x14006e32a mov qword ptr [rsp + 0x2a0], 0x10142  ; written_book id 0x142
```

`0x140cc96b0` allocates a 0x100-byte page buffer (`mov dword ptr [rsi + 0x68], 0`; fields
`[rsi+0x92]=3`, `[rsi+0x93]=1`, `[rsi+0x94]=1` from `dl=3`, `r8b=1`, `r9b=1`) and fills it with
`'?'` (`mov dl, 0x3f` / `call 0x141e7eca0`). `0x140ce3b60` scans a bitmap of 0xa0-byte entries
(`Pebble.exe:0x140ce3bb0 pmovmskb r9d, xmm0`; `lea r9, [r11 + r11*4]` / `shl r9, 5` = index*0xa0)
and returns a free entry index.

## 4. What item is created and where it goes

- Item: `written_book`, id **0x142** (322). The stack's id word is set by
  `Pebble.exe:0x14006e32a mov qword ptr [rsp + 0x2a0], 0x10142` (low word 0x142, next byte 0x01),
  and the toss helper reads it back as `Pebble.exe:0x1401d90fd movzx eax, word ptr [rdx + 0x10]` /
  `Pebble.exe:0x1401d9104 cmp eax, 0x142`. `docs/ITEMS.md:515` independently maps that id:
  > | 322 (0x142) | `written_book` | Written Book | not established | `0x1410b1512` |
- Art store: `client+0xe910`, written by `0x140ce3b60`; the returned index is stored at stack `+8`
  (`Pebble.exe:0x14006e304 mov dword ptr [rsp + 0x298], eax`). The toss helper looks that index up
  in the same store (`Pebble.exe:0x1401d911a cmp qword ptr [rsi + 0xe928], 0`;
  `Pebble.exe:0x1401d9136 call 0x141144800`; hash table fields `client+0xe910/+0xe928/+0xe930`).
- `/book` destination: the inventory vector at `client+0x6d50`:

  ```
  Pebble.exe:0x14006e354 lea rdx, [rax + 0x6d50]
  Pebble.exe:0x14006e36b call 0x14107b930
  ```

  `0x14107b930` is the same inventory find/insert helper used by `/give`
  (`.opencode-findings/command-1207-give.md:128`):
  > sub_14107b930(&var_f8, arg1 + 0x6d50, &result_1)
  and `command-1207-give.md:134`:
  > `arg1+0x6d50` is the same inventory vector used by `/home`'s mirror count and by the creative-stack path.
- Overflow: if the insert reports an unplaced remainder, it is dropped on the ground at the player:

  ```
  Pebble.exe:0x14006e370 cmp word ptr [rsp + 0x92], 0
  Pebble.exe:0x14006e379 je 0x14006ef86
  Pebble.exe:0x14006e38f call 0x1401cd440
  ```

  `0x1401cd440` is the ground-item spawn used for `/give` overflow
  (`.opencode-findings/command-1207-give.md:135-138`).

## 5. Local vs multiplayer routing

- `/book` is a local help-table command and is **not** in either multiplayer command-name array
  (`.opencode-findings/command-inventory-1207.md:135-138`):
  > - Array A, file `0x2215ef0` / VA `0x1422182f0`:
  >   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
  > - Array B, file `0x2216018` / VA `0x142218418`:
  >   `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
- The dispatcher runs from the main-loop command queue, not from a network handler
  (`.opencode-findings/command-1207-give.md:152-158`):
  > - The dispatcher is called from the main-loop command queue - `Pebble.exe (1207)` inside
  >   `0x141183060-0x14118814a`:
  >   ```
  >   0x141183c10  mov  rcx, r15
  >   0x141183c13  call  0x1400685e0
  >   ```
- No network send appears in the arm: it calls only `0x140df5120`, `0x140001490`, `0x140002dd0`,
  `0x140cc96b0`, `0x1403463d0`, `0x140909a70`, `0x141e7ed60`, `0x140007e30`, `0x140ce3b60`,
  `0x14107b930`, `0x1401cd440` (and `0x1401d90f0` on the toss branch). The known send helper
  `0x1411a1a70` is not called (compare `.opencode-findings/command-1207-give.md:147-148`).
- Consequence: `/book` behaves identically in single-player and multiplayer from the client's point
  of view; the changed inventory reaches the server only through the normal progress sync, whose
  server-side validation is **UNKNOWN**.

## 6. Gates

**No gate of its own.** The arm reads only two client fields: `client+0xe910` (art store) and
`client+0x6d50` (inventory), quoted in sections 3-4. It does not read the gamemode/creative byte
`0x5ec8`, the test/owner bytes `0x3790/0x3791/0x3793`, the mirror capability `0x3bc0` or mirror item
`0x1f4`, the realm key `0x39d8/0x39e0`, the connection state `0x39c8`, or `0x3878` - the same field
list used for the `/give` gate audit (`.opencode-findings/command-1207-give.md:189-193`):

> - Full HLIL of `sub_14007b240` (section 3-4) contains no read of the gamemode/permission byte `0x5ec8`, the
>   test/owner bytes `0x3790/0x3791/0x3793`, the mirror flag `0x3bc0` or mirror item `0x1f4`, the realm key
>   `0x39d8/0x39e0`, the connection state `0x39c8`, or `0x3878`. It only reads `+0x6d50`, `+0x6c60`, `+0x6550`,
>   `+0x7fe0`, `+0x9130`.

The only branches in the arm are not permission gates:

| branch | address | meaning |
|---|---|---|
| `cmp r13, 8` / `jne 0x14006e34f` | `Pebble.exe:0x14006e336`-`0x14006e33a` | is the command name 8 bytes long? |
| `cmp qword ptr [r14], rax` / `je 0x14006ef74` | `Pebble.exe:0x14006e346`-`0x14006e349` | name == `tossbook` -> toss instead of insert |
| `cmp word ptr [rsp + 0x92], 0` / `je 0x14006ef86` | `Pebble.exe:0x14006e370`-`0x14006e379` | inventory overflow -> ground drop |

Coverage limit: the shared helpers were only partially audited; the `/give` audit of `0x14107b930`
covered its first 250 instructions without finding gate reads
(`.opencode-findings/command-1207-give.md:193-196`):

> The four main helpers show no reads of those fields in their first 250 instructions each (capstone scan for
> `0x5ec8 0x3790 0x3791 0x3bc0 0x39e0 0x3878`): `sub_14107b930` (inventory find/insert), `sub_1401cd440`
> (overflow drop), `sub_14013f2f0` (ring), `sub_1403caa90` (wand options). Partial coverage - not a proof for the
> rest of those functions, but no gate was found.

Deeper helper gating is therefore **UNKNOWN**, not proven absent.

## 7. Observable effects and feedback

- `/book`: one `written_book` stack (id 0x142) with a fresh Art entry is added to the player's
  inventory; if the inventory cannot hold it, the remainder is spawned as a ground item at the
  player. The Art store grows by one 0xa0-byte entry.
- `/tossbook`: the same Art/stack is built, then `0x1401d90f0` spawns it in the world:
  `Pebble.exe:0x14006ef74 lea rdx, [rsp + 0x290]` / `Pebble.exe:0x14006ef81 call 0x1401d90f0`;
  inside, the ground spawn is `Pebble.exe:0x1401d92aa call 0x1401cd440` with `r8b = 1`. For a
  written book (`Pebble.exe:0x1401d92cb cmp ebx, 0x142`) it also marks a record in the 0x2b0-stride
  array at `client+0xd8c0`:

  ```
  Pebble.exe:0x1401d92e3 imul rcx, r14, 0x2b0
  Pebble.exe:0x1401d92ea mov byte ptr [rax + rcx + 0x29c], 1
  Pebble.exe:0x1401d92fc mov ecx, dword ptr [rsp + 0x2c]
  Pebble.exe:0x1401d9300 mov dword ptr [rax + 0x1f4], ecx
  ```
- `/tossbook` is the sibling worker's command; it is recorded here only because the evidence shows
  it shares this arm.
- Feedback: no chat line is constructed in the arm and no sound-system call (`client+0x6550`) is
  made there. Whether a sound is triggered inside `0x1401cd440`/`0x14107b930` is **UNKNOWN**.
  Default literals `Untitled Book` exist at file `0x1fb3b20` / VA `0x141fb5f20` and file `0x220615a` /
  VA `0x14220855a`, but whether `/book` applies them when the title is empty is **UNKNOWN** (no
  reference to either VA appears in the disassembled arm).

## 8. Shared code with `/tossbook` (only where the evidence shows it)

- Both names jump to the same arm `0x14006e0b5` (`Pebble.exe:0x14006a7ef je 0x14006e0b5` and
  `Pebble.exe:0x14006a9e1 je 0x14006e0b5`).
- The arm re-checks the name before branching:

  ```
  Pebble.exe:0x14006e336 cmp r13, 8
  Pebble.exe:0x14006e33c movabs rax, 0x6b6f6f6273736f74
  Pebble.exe:0x14006e346 cmp qword ptr [r14], rax
  Pebble.exe:0x14006e349 je 0x14006ef74
  ```

  `r13` is the command-name length, so only an 8-byte name equal to `tossbook` takes the toss path.
- The toss helper `0x1401d90f0` is not book-only: it accepts `written_book` (0x142) **or**
  `player_head` (0x263, per `docs/ITEMS.md` id table):
  `Pebble.exe:0x1401d91d2 cmp ebx, 0x263` / `Pebble.exe:0x1401d91d8 jne 0x1401d92b1`.

## 9. UNKNOWNs

- Which `Art` field receives the title vs the text (field offsets not recovered); only the
  `split_once('|')` + trim + duplicate-if-absent behaviour is proven.
- Exact bytes/separators inserted between argument spans by `0x140df5120`.
- Whether empty title/text fall back to `Untitled Book` / `Unknown`, and the author value used by
  `/book` (the sign/initialise helper `0x140cc96b0` sets page geometry bytes, not an author string
  that was identified).
- Whether page text is paginated/wrapped beyond the single layout pass (the layout helper uses a
  float glyph-metric table at VA `0x141f936c0`, but the page split is not proven).
- Server-side acceptance of the locally changed inventory in multiplayer.
- Gate reads inside the deeper helpers (`0x140ce3b60`, `0x14107b930`, `0x1401cd440`,
  `0x1401d90f0`) beyond the audited ranges.
- Runtime behaviour: everything here is static; no in-game test was performed.
