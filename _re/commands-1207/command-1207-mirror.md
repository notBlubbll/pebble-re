# `/mirror` slash command - Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The `Pebble.exe` in the repo root is the older 2026121206 build;
every address below is for the installed 1207 image (image base `0x140000000`).

Method: read-only static analysis with the project's own Python tooling (pefile + capstone +
numpy, inline scripts only). I located the usage literal, every rip-relative reference to it,
the command-name compare that dispatches `/mirror`, its single call site, and the handler
`0x1402dfa60` (function range from `.pdata`: `0x1402dfa60`-`0x1402dfda9`), then disassembled
the handler and the shared mirror-view update code around `0x14025ab48`. No Binary Ninja
session was started (none was running), no client was attached to or restarted, and no binary,
save, asset or tracked file was modified.

## Executive summary

`/mirror` is a real but **hidden client-side dev command** in 1207: it is not in the 78-entry
help table and not in either of the two multiplayer command-name arrays, but it has its own
usage literal (`§cUsage: /mirror hold | /mirror bed [x y z]` at VA `0x141f448d0`), a direct
name compare in the local command dispatcher (`0x14006ab7c` -> `je 0x14006ce49`), and an entry
in a command-name-to-enum classifier (`0x141136322`, enum value 5). The dispatcher arm calls
exactly one handler, `0x1402dfa60`, and then returns to the dispatcher cleanup path; nothing in
the arm or handler sends a network message. The handler has **no privilege, gamemode, realm or
mirror-capability gate at all**: `/mirror hold` overwrites the currently selected hotbar slot
with a Magic Mirror stack (item `0x1f4`, count 1) and arms the mirror-view state
(`client+0xedd8 = 1`, timer `client+0xedcc = 0`); `/mirror bed [x y z]` parses trailing floats
and writes block states `0x1d80` and `0x1d84` (block id `0x76`, data 0 and 4) at `(x,y,z)` and
`(x,y,z+1)`, writes state `0x180` (block id 6) under both when that cell is "empty" by a block
property byte, then calls `0x14025a410`, which itself removes `0x1d80`-family blocks at those
cells and spawns an effect - the net visible result therefore needs a runtime check. The
`/mirror` path never reads the `welcome.mirror`/`PBFRTV` capability byte `client+0x3bc0`
documented in `mirror-bypass-1207.md`; the only `+0x3bc0` readers in the dispatcher are
`/visit` and the `/visit` help text.

## 1. Existence and identity

| Evidence | Where (1207) |
|---|---|
| Usage literal `§cUsage: /mirror hold \| /mirror bed [x y z]` (44 bytes incl. `§` marker) | VA `0x141f448d0` (file `0x1f424d0`); printed by `0x1402dfb07` with `r8d = 0x2c` |
| Source-file literal `src/mirror.rs` (13 bytes) + panic location descriptor | VA `0x141f448fc`; descriptor `(ptr=0x141f448fc, len=13)` at file `0x1f42510`; used by the panic path `0x1402dfd6e` |
| Command-name compare in the local dispatcher | `0x14006ab7c`-`0x14006ab98` (`"mirr"` + `"or"`), branch `je 0x14006ce49` |
| Handler | `0x1402dfa60` (called only from `0x14006ce4c`) |
| Command-name -> enum classifier | `0x141136322`-`0x14113633e`, sets enum byte 5 (`mov byte ptr [rax + 1], 5`) |
| Help table entry | **absent** from the 78 entries |
| Multiplayer command arrays | **absent** from both arrays |

The help table is a static 78-entry list:

> `.opencode-findings/command-inventory-1207.md:17`
> ```
> - The built-in help UI is driven by a static table of **78 `(syntax, description)`
>   pairs**: table at file `0x1f370b0` / VA `0x141f394b0`, strings at file `0x1f35cd3` /
> ```

`/mirror` is not one of those 78 entries (the table is enumerated in that file, §1).

The two multiplayer arrays:

> `.opencode-findings/command-inventory-1207.md:136`
> ```
>   `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`
> ```
> `.opencode-findings/command-inventory-1207.md:138`
> ```
>   `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
> ```

Neither contains `mirror`, so `/mirror` is not a server-forwarded command name.

The existing inventory already recorded `/mirror` from its usage string; note that the literal
actually starts 10 bytes earlier than cited there because the entry cites the offset of the
`mirror hold` text rather than the start of the `§c`-prefixed literal:

> `.opencode-findings/command-inventory-1207.md:157`
> ```
> | `/mirror` | `§cUsage: /mirror hold | /mirror bed [x y z]` | `0x1f424da` / VA `0x141f448da` |
> ```

Verified bytes at VA `0x141f448d0`: `c2 a7 63 55 73 61 67 65 3a 20 2f 6d 69 72 72 6f 72 20 ...`
(`§` is the two-byte UTF-8 `c2 a7`, then `cUsage: /mirror ...`); `0x141f448da` is inside the
literal at `mirror hold`.

## 2. Syntax forms and argument handling

The name must be exactly `mirror` (lowercase, 6 bytes) - the compare is a dword + word XOR at
`0x14006ab7c`. The handler `0x1402dfa60(client, args_ptr, args_len)` then switches on the
**first argument only**:

```
0x1402dfa85: 4d85c0               test    r8, r8
0x1402dfa88: 747d                 je      0x1402dfb07        ; no args -> usage
0x1402dfa8a: 488b02               mov     rax, qword ptr [rdx]      ; arg[0].ptr
0x1402dfa8d: 488b4a08             mov     rcx, qword ptr [rdx + 8]  ; arg[0].len
0x1402dfa91: 4883f903             cmp     rcx, 3
0x1402dfa95: 745b                 je      0x1402dfaf2        ; "bed"
0x1402dfa97: 4883f904             cmp     rcx, 4
0x1402dfa9b: 756a                 jne     0x1402dfb07        ; usage
0x1402dfa9d: 8138686f6c64         cmp     dword ptr [rax], 0x646c6f68  ; "hold"
0x1402dfaa3: 7562                 jne     0x1402dfb07        ; usage
```

and for the 3-byte form:

```
0x1402dfaf2: 0fb708               movzx   ecx, word ptr [rax]
0x1402dfaf5: 81f162650000         xor     ecx, 0x6562        ; "be"
0x1402dfafb: 0fb64002             movzx   eax, byte ptr [rax + 2]
0x1402dfaff: 83f064               xor     eax, 0x64          ; "d"
0x1402dfb02: 6609c8               or      ax, cx
0x1402dfb05: 7437                 je      0x1402dfb3e
```

Forms and behaviour:

| Input | Result |
|---|---|
| `/mirror` (no args) | usage message `§cUsage: /mirror hold \| /mirror bed [x y z]` |
| `/mirror hold` | hold branch (`0x1402dfa9d`-`0x1402dfaed`); extra args after `hold` are ignored |
| `/mirror bed` | bed branch (`0x1402dfb3e`); no coordinates -> player position |
| `/mirror bed x y z` | bed branch; exactly 3 parseable floats -> explicit coordinates |
| `/mirror bed` with 1, 2, 4+ numbers | any other count -> falls back to player position (`cmp qword ptr [rsp + 0x58], 3` at `0x1402dfb56`) |
| `/mirror bed abc` | non-numeric args are dropped by the parser; empty list -> player position |
| `/mirror HOLD` / `/mirror Bed` | no match (case-sensitive) -> usage |
| `/mirror anything-else` | usage |

Coordinate parsing (`0x1403e9dd0`): it iterates the `&str` arguments after the subcommand and
calls the float parser `0x141e73530` on each, collecting every successful parse into a
`Vec<f32>` (initial capacity 4 at `0x1403e9e29`, growth via `0x1408b2ce0`), skipping failures
(`test r13b, 1; je 0x1403e9ec9`). The handler then reads exactly three `f32`s from that vector
(`movss xmm0, [rax]`, `[rax+4]`, `[rax+8]` at `0x1402dfb63`-`0x1402dfb9e`).

Conversion to block coordinates:

- Explicit coordinates: `cvttss2si` truncation toward zero, with NaN -> 0 and out-of-range ->
  `0x7fffffff` clamps (`0x1402dfb6c`-`0x1402dfba3`, `0x1402dfc0e`-`0x1402dfc26`).
- Default (player) coordinates: `floorf(client+0xe628)`, `floorf(client+0xe62c)`,
  `floorf(client+0xe630)` (`0x1402dfba5`-`0x1402dfbde`; `0x141e7ee30` is the import thunk for
  `floorf` from `api-ms-win-crt-math-l1-1-0.dll`). Negative coordinates therefore differ
  between the explicit and default forms.

## 3. Dispatch path and local-vs-multiplayer routing

- The dispatcher is the giant match function `0x1400685e0`-`0x140073d0d` (`.pdata` range, size
  `0xb72d`). It is called from the main input/chat path at `0x14003b7ae`, guarded only by
  "text non-empty and first byte is `/`":

  ```
  0x14003b791: 4885ff               test    rdi, rdi
  0x14003b794: 740d                 je      0x14003e75f
  0x14003b79a: 803b2f               cmp     byte ptr [rbx], 0x2f
  0x14003b79d: 0f         jne     0x14003e16f
  0x14003b7a3: 488b6c2468           mov     rcx, qword ptr [rsp + 0x68]
  0x14003b7a8: 4889da               mov     rdx, rbx
  0x14003b7ab: 4989f8               mov     r8, rdi
  0x14003b7ae: e8 2dcefdff          call    0x1400685e0
  ```

  (The non-`/` path at `0x14003e16f` is the ordinary chat send, so slash commands never reach
  the server directly - the dispatcher decides what happens.)
- The `/mirror` compare is part of the 6-byte bucket of that match; it is reached by
  fall-through (no branch targets `0x14006ab7c`), and the taken branch goes straight to the
  arm:

  ```
  0x14006ab7c: b86d697272           mov     eax, 0x7272696d
  0x14006ab81: 413306               xor     eax, dword ptr [r14]
  0x14006ab84: 410fb74e04           movzx   ecx, word ptr [r14 + 4]
  0x14006ab89: 81f16f720000         xor     ecx, 0x726f
  0x14006ab8f: 09c1                 or      ecx, eax
  0x14006ab91: 4c8b442440           mov     r8, qword ptr [rsp + 0x40]
  0x14006ab96: 0f84ad220000         je      0x14006ce49
  ```

  ```
  0x14006ce49: 4889f1               mov     rcx, rsi
  0x14006ce4c: e80f2c2700           call    0x1402dfa60
  0x14006ce51: e90bf9ffff           jmp     0x14006c761
  ```

  `0x14006c761` is the dispatcher's cleanup/return path (it frees the temporary buffers and
  returns), so the arm ends the command - there is no follow-up send.
- The same dispatcher also processes genuine server commands, e.g. the `/tpa` handler
  `0x1400df810` is called from `0x140069549` inside it; that handler is the one that queues a
  teleport request and sends it (see `mirror-bypass-1207.md` §1). So "handled by this
  dispatcher" does not by itself mean "local only" - but `/mirror`'s handler makes no network
  call: its complete call-target set is
  `0x14021c670` (chat print), `0x1402df2b0` (block state get), `0x1403471a0` (state -> block
  def), `0x1403e9dd0` (float-list parser), `0x1407d5c70` (world set-block),
  `0x1413541b0` (dealloc), `0x141e69f6e` (panic), `0x141e7e7d0` (panic/abort),
  `0x141e7ee30` (floorf), `0x14025a410` (mirror-block effect).
- `/mirror` is not in the 23-name server arrays (§1), so it is a purely client-side command.
  Whether the world edits made by `/mirror bed` are later reconciled/rolled back by a
  multiplayer server is **UNKNOWN** (the edits go through the generic `0x1407d5c70`, whose
  internals were not fully traced).

## 4. Gates

| Gate | Present in the `/mirror` path? | Addresses / evidence |
|---|---|---|
| Privilege / operator / owner | **No** | The arm `0x14006ce49` is only `mov rcx, rsi; call 0x1402dfa60`; the handler never reads any permission field, and the compare `0x14006ab7c` jumps directly to it. |
| Gamemode (survival/creative/spectator) | **No** | No gamemode field is read in `0x1402dfa60`-`0x1402dfda9`; no "live world"/creative message is emitted. |
| Realm / multiplayer / test realm | **No** | No realm/test flag is read in the handler; the arm has no realm branch. |
| Mirror capability `client+0x3bc0` (`welcome.mirror` / `PBFRTV`) | **No** | None of the 14 `+0x3bc0` encodings in `mirror-bypass-1207.md` §2 lies in `0x1402dfa60`-`0x1402dfda9`; in the dispatcher only `0x1400698e5` (help text) and `0x14006a08c` (`/visit`) read it. |
| Other: argument-form gates | Yes | `0x1402dfa85` (`r8 == 0` -> usage), `0x1402dfa91`/`0x1402dfa97` (arg length must be 3 or 4), `0x1402dfa9d`/`0x1402dfaf2`-`0x1402dfb05` (must be `hold` or `bed`), `0x1402dfb56` (exactly 3 floats for explicit coords). |
| Other: slot bounds check | Yes | `0x1402dfaac`-`0x1402dfab6`: `cmp rcx, rdx; jae 0x1402dfd6e`; the failure path panics with the `src/mirror.rs` location. |

The panic path if the selected slot index is out of range:

```
0x1402dfd6e: 4c8d05 9b4bc601        lea     r8, [rip + 0x1c64b9b]   ; -> 0x141f44910 (src/mirror.rs descriptor)
0x1402dfd75: e8f4a10800            call    0x141e69f6e
0x1402dfd7a: 0f0b                  ud2
```

The cross-referenced capability byte is documented as follows:

> `.opencode-findings/mirror-bypass-1207.md:22`
> ```
> - Polarity of the gate: `+0x3bc0 == 0` means "no mirror capability" and the client
>   then requires inventory item `0x1f4` (`magic_mirror`). `+0x3bc0 != 0` bypasses
>   the item check and also enables the offline-friends list search and `/visit`.
> ```
> `.opencode-findings/mirror-bypass-1207.md:125`
> ```
> | `0x1400698e5` | `cmp byte [rcx+0x3bc0], 0` | read (help text) |
> | `0x14006a08c` | `cmp byte [rsi+0x3bc0], 0` | read (`/visit` command) |
> ```

## 5. Observable effects

### 5.1 `/mirror hold`

It writes an item stack into the slot at index `client+0x70b8` of the vector
`(ptr client+0x6d58, length client+0x6d60)`, element stride `0x20`:

```
0x1402dfaa5: 488b8eb8700000       mov     rcx, qword ptr [rsi + 0x70b8]
0x1402dfaac: 488b96606d0000       mov     rdx, qword ptr [rsi + 0x6d60]
0x1402dfab3: 4839d1               cmp     rcx, rdx
0x1402dfab6: 0f83b2020000         jae     0x1402dfd6e
0x1402dfabc: 488b86586d0000       mov     rax, qword ptr [rsi + 0x6d58]
0x1402dfac3: 48c1e105             shl     rcx, 5
0x1402dfac7: 0f57c0               xorps   xmm0, xmm0
0x1402dfaca: 0f110408             movups  xmmword ptr [rax + rcx], xmm0
0x1402dface: 48c7440810f4010100   mov     qword ptr [rax + rcx + 0x10], 0x101f4
0x1402dfad7: c644081800           mov     byte ptr [rax + rcx + 0x18], 0
0x1402dfadc: c786cced000000000000 mov     dword ptr [rsi + 0xedcc], 0
0x1402dfae6: c686d8ed000001       mov     byte ptr [rsi + 0xedd8], 1
```

- The stack is `{id = 0x1f4, count = 1}` (`0x101f4` = count 1 in the high word, id `0x1f4` in
  the low word), with the first `0x10` bytes and byte `+0x18` cleared. `0x1f4` is the
  Magic Mirror item:

  > `docs/ITEMS.md:564`
  > ```
  > | 500 (0x1f4) | `magic_mirror` | Magic Mirror | not established | `0x1410b4754` |
  > ```

  > `docs/ITEMS.md:400`
  > ```
  > One number has independent corroboration: **`0x1f4` (500) =
  > `magic_mirror`**, with high confidence from static analysis, not an in-game test.
  > ```
- The previous contents of that slot are overwritten (no save/restore was found).
- `client+0xedcc` (an f32 timer) is reset to 0 and `client+0xedd8` (a state byte) is set to 1.
- The slot-index/length interpretation is corroborated by the mirror-view update, which does
  the same bounds check and then tests the same slot for a mirror:

  ```
  0x14025ab84: 488b8db8700000       mov     rcx, qword ptr [rbp + 0x70b8]
  0x14025ab8b: 488b95606d0000       mov     rdx, qword ptr [rbp + 0x6d60]
  0x14025ab92: 4839d1               cmp     rcx, rdx
  0x14025ab95: 0f8344c40000         jae     0x140266fdf
  0x14025ab9b: 488b95586d0000       mov     rdx, qword ptr [rbp + 0x6d58]
  0x14025aba2: 48c1e105             shl     rcx, 5
  0x14025aba6: 66817c0a10f401       cmp     word ptr [rdx + rcx + 0x10], 0x1f4
  0x14025abba: 0f85f1000000         jne     0x14025acb1
  0x14025abc3: 66837a1200           cmp     word ptr [rdx + 0x12], 0
  0x14025abc8: 0f84e3000000         je      0x14025acb1
  ```

  So the slot must contain the mirror with non-zero count for the mirror view to engage.
- Mirror-view state machine (inferred from the update code): the timer is decremented by the
  frame delta and clamped at 0 (`0x14025ab48`-`0x14025ab5b`), state 1 is promoted to 2
  (`0x14025ab6c`-`0x14025ab77`), and state is cleared to 0 when the slot no longer holds a
  mirror (`0x14025acb1`-`0x14025acbb`). Another code path seeds the timer with
  `0.6f` (`0x14025de61: mov dword ptr [rbp + 0xedcc], 0x3f19999a`). The exact meaning of
  the state values (0/1/2) and of the timer is **UNKNOWN** beyond this; they drive the
  first-person mirror/portal view logic that follows at `0x14025ac01`+.

### 5.2 `/mirror bed [x y z]`

After computing `(x, y, z)` (§2):

1. For `z` and `z+1` at `y-1`: if the block definition's property byte `+0x36` is 0, set
   block state `0x180` there (`0x1402dfc36`-`0x1402dfcda`, two iterations of the loop with
   `mov r8w, 0x180` at `0x1402dfc82` and `0x1402dfcd2`, calls to `0x1407d5c70`).
2. Set block state `0x1d80` at `(x,y,z)` and `0x1d84` at `(x,y,z+1)`:

   ```
   0x1402dfce4: 488d54243c           lea     rdx, [rsp + 0x3c]
   0x1402dfcec: 6641b8801d           mov     r8w, 0x1d80
   0x1402dfcf1: 41b101               mov     r9b, 1
   0x1402dfcf4: e8775f4f00           call    0x1407d5c70
   0x1402dfd13: 6641b8841d           mov     r8w, 0x1d84
   0x1402dfd18: 41b101               mov     r9b, 1
   0x1402dfd1b: e8505f4f00           call    0x1407d5c70
   ```

3. Call `0x14025a410(client, &(x,y,z))` (`0x1402dfd28`).

Block-state encoding: `state = (block_id << 6) | data`, proven by the state -> block-def
routine:

```
0x1403471bb: 4183e13f             and     r9d, 0x3f        ; data
0x1403471bf: 41c1ea06             shr     r10d, 6          ; block id
```

So `0x1d80` = id `0x76` (118) data 0, `0x1d84` = id `0x76` data 4, and `0x180` = id 6 data 0.
`0x14025a410` itself masks with `and eax, 0xffc0; cmp eax, 0x1d80`, i.e. it recognizes any
data variant of id `0x76`:

```
0x14025a53b: 25c0ff0000           and     eax, 0xffc0
0x14025a540: 3d801d0000           cmp     eax, 0x1d80
0x14025a545: 0f85         jne     0x14025a580
```

When it matches, it sets the block to air (`xor r8d, r8d` at `0x14025a552` and `0x14025a5b9`),
calls `0x141143030` and `0x14098c610` (with `client+0x9300` / `client+0x92e0` collections), and
finally spawns effect id `0x26` at the position via `0x14020dbe0`
(`mov byte ptr [rsp + 0x20], 0x26` at `0x14025a629`).

**Consequence (UNKNOWN at runtime):** because `0x14025a410` runs immediately after the
placements and removes the very `0x1d80`-family states just written, the command looks like
"place, then immediately clear + effect" unless `0x1407d5c70` defers block writes or fails in
some conditions. The static reading is unambiguous about the order of calls; the net in-game
result is not. A runtime observation (single-player, watch the two cells) would resolve it.

Block names for ids `0x76` and `6` are **UNKNOWN** - the block-def table is a huge match on id
(`0x1403471a0`+) without a name map that was reachable read-only here. Resolving them needs
the block registry/name table (e.g. via a Binary Ninja session or the game's asset data).

### 5.3 Other effects

- `/mirror` with no or bad args prints the usage line through the chat-print function
  `0x14021c670` (`0x1402dfb07`-`0x1402dfb39`, `r8d = 0x2c`).
- No sound, message or item is produced by `hold` beyond the slot write; `bed` produces the
  block writes and the `0x26` effect described above.

## 6. Relationship to the mirror capability byte (`welcome.mirror` / `PBFRTV`)

`/mirror` is independent of `client+0x3bc0`:

- The handler never touches `+0x3bc0`; the dispatcher arm never touches it.
- The `welcome.mirror` field is the sixth `Welcome` field:

  > `docs/WORLD.md:14`
  > ```
  > | `welcome` | `home_seed`, `home_terrain` (plus `mirror`) | `_re/captures/handshake.log:7` |
  > ```

- Per `mirror-bypass-1207.md`, `welcome.mirror` is not wired to `+0x3bc0` at all; the only
  writer of `+0x3bc0` is the `PBFRTV` server-message arm (`0x1402acc66`), and the byte gates
  `/tpa`, friends-list search and `/visit`.
- Indirect connection only: `/mirror hold` writes item `0x1f4` into a slot, and the
  alternative (non-`PBFRTV`) path for `/tpa` and `/home` is exactly "inventory contains item
  `0x1f4`" (`mirror-bypass-1207.md` §1, `docs/ITEMS.md:412`-`415`). So `/mirror hold` can
  satisfy the item-based mirror requirement locally without setting `+0x3bc0`.

## 7. Unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| Block names for id `0x76` (`0x1d80`/`0x1d84`) and id 6 (`0x180`) | UNKNOWN | block registry/name table lookup or in-game inspection |
| Net in-game result of `/mirror bed` (placement survives or is removed by `0x14025a410`) | UNKNOWN | runtime test in a single-player world; or full trace of `0x1407d5c70` (immediate vs deferred write) |
| Meaning of `client+0xedd8` states (0/1/2) and `client+0xedcc` timer | inferred from update code only | dynamic observation / full mirror-view trace |
| Whether `0x70b8` is the selected hotbar slot | inference (same stride/bounds pattern as item access) | trace of hotbar-selection writer |
| Whether `/mirror bed` edits reach or are rejected by a multiplayer server | UNKNOWN | trace of `0x1407d5c70` network paths or a multiplayer test |
| Property byte `+0x36` in the block def (used to decide whether to write `0x180`) | UNKNOWN | block-def struct documentation |
| Whether the `0x26` effect and the two collection calls are visual-only | inferred | trace of `0x14020dbe0`, `0x141143030`, `0x14098c610` |

No player data, credentials, saves or private captures were read; no client or service was
touched.
