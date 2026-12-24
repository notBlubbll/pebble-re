# `/tossbook` - installed build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build and is used below only for one
cross-build comparison. Addresses are VAs (image base `0x140000000`) unless written as
file offsets. Read-only static analysis: no client attached, nothing modified.

## Executive summary

`/tossbook [title | text]` is a real local command (help entry 67) that builds a **signed
written book** (`item 0x142`) exactly like `/book` and then **throws it as a ground item
entity** instead of putting it in the inventory. The whole arm
(`0x14006e0b5`-`0x14006e2cf`) has **no privilege, gamemode, realm, mirror or owner gate**;
the only realm-related logic is inside the spawn point helper `0x1401938d0`. The argument
words are joined, split at the **first `|`** (`0x140001490`): the part before `|` becomes the
title, the part after becomes the single page text; with no `|` the title is empty and the
whole text becomes the page. Both parts are normalised (`0x140deefd0`, UTF-8 walk, consistent
with trim). The book is registered in the client `HashMap` at `client+0xe910` and its id is
stored in the item stack data. The toss branch is `0x14006ef74` -> `0x1401d90f0`, which spawns
a ground item via `0x1401cd440(client, &stack, 1)` (facing/look vector) and then places the
new `0x2b0`-stride entity record at a point computed from the player position and view angles.
No chat feedback is emitted. **Notable 1207 anomaly:** the argument joiner uses a 1-byte
separator at `0x141f366c0` whose value is **`0xc9`** in 1207 (invalid UTF-8 lead byte), while
the same arm in the 1206 build uses `0x20` (space) - see section 2.

## 1. Existence and dispatch

- Help table entry 67 (syntax + description, embedded run at VA `0x141f3925e` / file
  `0x1f36e5e`; duplicate copy at VA `0x14215878e`):
  > `tossbook [title | text]throw a signed book where you are facing`
- Dispatcher qword compare in the main command chain (`0x14006a694`):
  > `0x14006a9d4  movabs rax, 0x6b6f6f6273736f74`   ("tossbook")
  > `0x14006a9de  cmp qword ptr [r14], rax`
  > `0x14006a9e1  je 0x14006e0b5`
  `r14` is the command-word pointer and `r13` its length (both are re-used in the arm).
- Arm: `0x14006e0b5` - `0x14006e2cf` (shared with `/book`), tossed branch
  `0x14006ef74`-`0x14006ef86`, book-give branch `0x14006e34f`-`0x14006e394`.
- `/tossbook` is **not** one of the 23 names in the two multiplayer command-name arrays
  (`.opencode-findings/command-inventory-1207.md` section 2).

## 2. Syntax and title/text splitting

The arm first joins the argument words (`r15` = argument array pointer, `[rsp+0x40]` = count):

> `0x14006e0b5  mov qword ptr [rsp + 0x20], 1`      ; separator length = 1
> `0x14006e0be  lea r9, [rip + 0x1ec55fb]`           ; -> 0x141f366c0
> `0x14006e0d5  call 0x140df5120`                     ; slice join (same helper as /say, /summon)

`0x140df5120` is the slice-join documented in `.opencode-findings/command-1207-say.md:94`
(separator pointer in `r9`, separator length as the stack argument). In 1207 the separator
byte at `0x141f366c0` is **`0xc9`**; that address is the second `&str` entry
`{ptr 0x141f345c9, len 8}` of the `/summon` name table at `0x141f366b0` (first 8 bytes at
`0x141f345c9` are `skeleton`). Cross-check against the older build: the same arm at
`0x14006d67b` does `lea r9, [rip + 0x1eb1ce5]` -> `0x141f1f370`, where the byte is **`0x20`**
(space). So the intended separator is a space, and 1207 joins multi-word arguments with a
`0xc9` byte instead. Consequence is UNKNOWN (the joined bytes are only split and copied, no
UTF-8 validation happens in this path), but any multi-word title/text would contain `0xc9`
between words in 1207.

The joined string is then split at the **first `|`** (`0x7c`):

> `0x14006e105  mov r9d, 0x7c`
> `0x14006e10b  call 0x140001490`

`0x140001490` scans for the byte and writes an `Option<(&str,&str)>` to the output:
`[out]` = first pointer, `[out+8]` = first length, `[out+0x10]` = second pointer,
`[out+0x18]` = second length; no match writes `[out] = 0` (`0x14000151a`). The second part
runs to the end of the string, so any further `|` stay in the text.

Fallback when there is no `|`:

> `0x14006e110  mov qword ptr [rsp + 0x80], 1`   ; first &str: ptr 1 (Rust empty), len 0
> `0x14006e128  mov qword ptr [rsp + 0x90], rsi`  ; second &str: joined ptr
> `0x14006e150  call 0x140002dd0`                  ; Option::unwrap_or

`0x140002dd0` tests the split result (`0x140002de4  je 0x140002e1c`) and copies the fallback
when absent (`0x140002e1c  movups xmm0, xmmword ptr [r8]`). So:
- with `|`: title = text before the first `|`, text = text after it;
- without `|`: title = empty, text = the whole joined argument string.

Each part is normalised by `0x140deefd0` (UTF-8 char walk against a char-property table;
consistent with `str::trim`):
> `0x140002df5  call 0x140deefd0`
> `0x140002e06  call 0x140deefd0`

## 3. The signed book that is built

- `0x14006e192  call 0x140cc96b0` with `dl = 3`, `r8b = 1`, `r9b = 1`: initialises the
  0x98-byte book record at `[rsp+0x1c0]` - a 0x100-byte page buffer filled with `0x3f`
  (`'?'`, `0x140cc9700  mov dl, 0x3f` / `0x140cc9705  call 0x141e7eca0`) and fields
  `[rsi+0x92] = 3`, `[rsi+0x93] = 1` (signed), `[rsi+0x94] = 1` (player-signed):
  > `0x140cc9711  mov byte ptr [rsi + 0x92], bpl`
  > `0x140cc9718  mov byte ptr [rsi + 0x93], r14b`
  > `0x140cc971f  mov byte ptr [rsi + 0x94], bl`
- The text part is copied into a byte vector (one page): `0x140909a70` allocates
  `rbx` bytes, `0x141e7ed60` copies `[rsp+0x58]`/`rbx`, then `[rbp]`/`[rbp+8]`/`[rbp+0x10]`
  hold capacity/pointer/length and the vector is stored at book `+0x18`/`+0x20`/`+0x28`
  (`0x14006e217  mov qword ptr [rsp + 0x1d8], 1`).
- The title part is copied the same way and stored at book `+0x30`/`+0x38`/`+0x40`, with a
  completion flag at `+0x6e`:
  > `0x14006e2aa  call 0x1413541b0`        ; free old title buffer
  > `0x14006e2af  mov qword ptr [rsp + 0x1f0], rbx`
  > `0x14006e2c7  mov byte ptr [rsp + 0x22e], 1`
  (Art/Book field layout `what wh px pages signed player_signed title author ...` is in the
  binary metadata at `0x141f52e58`; the `+0x30` field being the title is inferred from that
  order, not proven.)
- Registration: `0x14006e2ff  call 0x140ce3b60` with `rcx = client+0xe910`, `rdx = &book`;
  the returned id is stored in the item stack data:
  > `0x14006e304  mov dword ptr [rsp + 0x298], eax`
- The item stack (0x20 bytes at `[rsp+0x290]`, layout id/count at `+0x10/+0x12`, data at
  `+8` per `command-1207-give.md:240`):
  > `0x14006e32a  mov qword ptr [rsp + 0x2a0], 0x10142`
  `0x10142` = count 1, item id `0x142` = 322 `written_book` (`docs/ITEMS.md:515`).

## 4. Local vs multiplayer routing

Local only. The arm and `0x1401d90f0` contain no `ServerMessage` serialization and no call
to the send helper `0x1411a1a70`; the toss path only touches the local entity/book state:

> `0x14006ef74  lea rdx, [rsp + 0x290]`
> `0x14006ef7c  mov rcx, qword ptr [rsp + 0x38]`   ; client
> `0x14006ef81  call 0x1401d90f0`

`/tossbook` is absent from both multiplayer command-name arrays. Whether the ground-item
helper `0x1401cd440` notifies the server is **UNKNOWN** (same open point as
`command-1207-give.md:273`).

## 5. Gates and branch addresses

No privilege (`0x5ec8`), gamemode, mirror (`0x3bc0`), owner (`0x3790`) or test-realm read
appears in the arm or in `0x1401d90f0`. Gates that do exist:

- Exact command-word check before choosing toss vs give:
  > `0x14006e336  cmp r13, 8`
  > `0x14006e33a  jne 0x14006e34f`          ; not exactly 8 chars -> give branch
  > `0x14006e33c  movabs rax, 0x6b6f6f6273736f74`
  > `0x14006e346  cmp qword ptr [r14], rax`
  > `0x14006e349  je 0x14006ef74`           ; toss branch
  Because the dispatcher qword compare matches an 8-byte prefix, a 9-char token such as
  `/tossbooks` reaches the arm but fails `r13 == 8` and takes the `/book` give branch
  (static inference; not runtime-tested).
- `0x1401d90f0` (toss helper):
  > `0x1401d9104  cmp eax, 0x142`                    ; only written_book
  > `0x1401d9112  test ebp, ebp` / `je 0x1401d92b1`  ; book id (stack+8) must be non-zero
  > `0x1401d911a  cmp qword ptr [rsi + 0xe928], 0` / `je 0x1401d92b1`  ; book HashMap non-empty
  > `0x1401d919c  cmp ebp, dword ptr [rcx + r11 - 0xa0]`               ; key lookup by book id
  > `0x1401d9284  cmp byte ptr [rcx - 0x2a], 0` / `je 0x1401d92b1`     ; book flag +0x6e must be set
  (`client+0xe928` is the `items` count of the hashbrown table whose mask is at `+0xe910`,
  ctrl at `+0xe918` and hasher at `+0xe930` - standard-layout inference; the checked byte
  is entry+0x76 = book+0x6e, the flag set by the arm at `0x14006e2c7`.)
- Spawn-point helper `0x1401938d0`:
  > `0x14019392c  cmp byte ptr [rdx + 0xdc92], 0` / `je 0x140193940`   ; non-zero -> invalid point
  > `0x140193943  cmp qword ptr [rdx + 0x7fe0], -1` / `je 0x140193974` ; no joined realm -> compute
  > `0x14019394d  cmp byte ptr [rdi + 0x8135], 3`                       ; world kind 3
  > `0x140193959  je 0x140193935` (via `test r8b, r8b`)                 ; r8b = 0 for /tossbook -> invalid
  > `0x14019396c  cmp dword ptr [rax], 0x6c6c6168`                      ; "hall" realm name
  In the toss path `r8b` is 0 (`0x1401d928a  xor r8d, r8d`), so in a joined realm whose
  `client+0x8135 == 3` the point is not computed (flag 0) and the entity is not re-positioned
  or marked. `client+0x8135` is the world-kind byte (world kind 3 is also the book/title
  realm in `command-1207-music.md:258`); `client+0xdc92` semantics are UNKNOWN.
- Outer dispatcher session split (shared by all commands, not specific to `/tossbook`):
  > `0x14006880a  cmp dword ptr [rsi + 0x39c8], -1`
  > `0x140068811  je 0x140069e7e`
  Whether `/tossbook` is reachable on both sides was not traced (UNKNOWN).

## 6. What is spawned and where

`0x1401d90f0` (after the map lookup):

> `0x1401d928d  lea rcx, [rsp + 0x20]`
> `0x1401d9292  mov rdx, rsi`
> `0x1401d9295  call 0x1401938d0`          ; point from player position + view angles
> `0x1401d929a  mov r14, qword ptr [rsi + 0xd8c8]`   ; entity count before
> `0x1401d92aa  call 0x1401cd440`          ; with r8b = 1 (toss)

- `0x1401938d0` reads the player position `client+0xe628..+0xe63c` and view angles
  `client+0xe658..+0xe668` and returns `{flag=1 at [rsp+0x20], 12-byte point at
  [rsp+0x24] (x,y) and [rsp+0x2c] (z)}`.
- `0x1401cd440(client, &stack, 1)` is the ground-item/give helper already documented in
  `command-1207-give.md:135` and `command-1207-create.md:244`: it appends a 0x70-byte record
  to the vector at `client+0xc7f0`, computes a position around the player and adjusts the
  newest entity in the 0x2b0-stride vector at `client+0xd8c0`. With `r8b = 1` (toss) it takes
  the facing path:
  > `0x1401cd6e3  test bl, bl`
  > `0x1401cd6e5  je 0x1401cd765`                  ; r8b = 0 -> fixed offset
  > `0x1401cd6f4  movq xmm10, qword ptr [rsi + 0x87a0]`  ; look vector
  > `0x1401cd704  lea rcx, [rsi + 0x88f0]`               ; aimed block
- If a new entity appeared and the point is valid and the item is `0x142`, the new record is
  marked and moved to the point:
  > `0x1401d92d3  cmp r14, qword ptr [rsi + 0xd8c8]` / `jae 0x1401d9312`
  > `0x1401d92ea  mov byte ptr [rax + rcx + 0x29c], 1`
  > `0x1401d9300  mov dword ptr [rax + 0x1f4], ecx`   ; point z
  > `0x1401d930b  mov qword ptr [rax + 0x1ec], rcx`   ; point x,y
  (`[rax+rcx]` = base of the 0x2b0-stride entity array `client+0xd8c0` + index*0x2b0;
  the `+0x1ec` fields are 12 consecutive bytes, so reading them as the entity position is
  an inference - field semantics UNKNOWN.)

## 7. Observable effects and feedback

- A written-book ground item entity appears in front of the player (facing direction);
  nothing is added to the inventory.
- The book record is inserted into the `HashMap` at `client+0xe910` and its id travels in
  the item stack data field.
- **No chat feedback and no usage message** exists on this path: the arm's only
  post-spawn code is the deallocation of the temporary title buffer
  (`0x14006ef92`-`0x14006efa5`), and no string-scan of `.rdata` found a `/book`/`/tossbook`
  usage or confirmation literal (only `Untitled Book` at `0x141fb5f20` and the `Art`/`Book`
  metadata names). Default title is `Untitled Book`; author fallback `Unknown`
  (`.opencode-findings/book-generation-names.md:45`).

## 8. Shared code with `/book` (evidence only)

`/book` and `/tossbook` are one arm. The same book is built, then:

> `0x14006e354  lea rdx, [rax + 0x6d50]`    ; inventory
> `0x14006e36b  call 0x14107b930`            ; /book: insert into inventory
> `0x14006e370  cmp word ptr [rsp + 0x92], 0`
> `0x14006e379  je 0x14006ef86`
> `0x14006e38f  call 0x1401cd440`            ; /book: drop the overflow (r8 = 0)

vs the toss branch `0x14006ef74` -> `0x1401d90f0`. The only difference in inputs is the
command-word length/contents check at `0x14006e336`.

## 9. UNKNOWN / unverified

- Runtime effect of the 1207 `0xc9` separator (intended space per the 1206 build); whether
  the book UI renders the byte or rejects the title.
- Whether the 12 bytes at entity `+0x1ec` are the entity position or another vector; the
  meaning of `+0x29c = 1`.
- Semantics of `client+0xdc92`, `client+0x39c8`, `client+0x7ff0`, and why kind-3 realms
  reject the point for this caller.
- Whether the server is notified of the dropped book (via `0x1401cd440`).
- Whether the thrown book can be picked up / opened, and whether `/tossbooks` really behaves
  as `/book` at runtime.
- Whether the `+0x30` field of the book record is the title (inferred from the Art field
  order only).
