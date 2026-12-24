# Creative item creation, middle mouse, and server-reachable switches — Pebble 2026121207

Target: installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Method: read-only static analysis (Binary Ninja 5.3 HLIL/disassembly via the headless server, pefile,
capstone full-`.text` scans). No binary, code, save or running state was modified; no credentials are included.
Addresses are VAs in this 1207 binary. Related prior findings: `.opencode-findings/live-creative-1207.md`,
`.opencode-findings/owner-identity-gates.md`.

## Executive summary

- **The live-creative item whitelist exists exactly once**: the 206-entry jump table `0x141f2f214` inside
  `0x1402f3010` (26 item ids reach the give arm, 180 do not). The table has no reference outside that function,
  and both client messages are referenced only there. Any route that asks for a live creative stack through
  this code shares the same whitelist; there is no second copy to diverge.
- **Only two call sites** for `0x1402f3010`: `0x1401b3f6c` inside the inventory-screen function
  `0x1401a5030-0x1401c199c`, and `0x1401d0764` inside `0x1401cff30-0x1401d12e3` (hotbar / block-interaction
  path). Both pass through the same gate and the same table.
- **Middle mouse could not be isolated.** No middle-button-specific string (`Middle`, `MMB`, `Mouse 3`) or
  handler was found (the only `Middle` strings are ore names such as `0x14200d7bd`). The input byte
  `[input+0xbd]` that guards the second give path is set from a *targeted block id* comparison
  (`block_id == 0xce` at `0x14078bb22-0x14078bb28`, `0x1407a6f1a-0x1407a6f2d`), not from a mouse button.
  `unverified:` which code path (if any) handles a middle click, so whether it reaches `0x1402f3010` is open.
- **The private test realm does not bypass the whitelist.** `/test` sets `0x3791 = 1` (`0x14014c97f`), and the
  creative gate requires `0x3791 == 0` (`0x1402f30ca`) and `0x3793 == 0` (`0x1402f30d7`). The test realm is
  therefore *excluded* from the live creative give, not exempted from it.
- **Offline/no-connection short-circuits before the whitelist.** `0x1402f3010` returns silently when
  `[state+0x39c8] == -1` (`0x1402f3029-0x1402f3030`) or when the connection object at `state+0x680` fails
  `0x1411b0390` / `0x1411a5d10`. No toast and no packet are produced on those paths.
- **Server-reachable switches** are the game-mode byte `0x5ec8` (must be 1 = creative), the operator flag
  `0x5ecb` (set by the internal `PBOPER.6` marker), the realm/container state bytes, and the joined realm
  identity. The server **cannot** change the 26-id table: no protocol field is read by the table lookup.

## 1. The single whitelist site (verified)

Function `0x1402f3010-0x1402f33ea` (`.pdata` bounds). Gate (verbatim HLIL, shortened by `...`):

```
if (*(arg2 + 0x5ec8) == 1 && *(arg2 + 0xee11) != 0 && *(arg2 + 0xee12) == 0 && *(arg2 + 0x5c50) == 0 && (*(arg2 + 0x3cc0)).d == 0xffffffff && (*(arg2 + 0x3c80)).d == 0xffffffff && (*(arg2 + 0x3ca0)).d == 0xffffffff && *(arg2 + 0x3791) == 0 && *(arg2 + 0x3793) == 0)
...
if (*(arg2 + 0x5ec8) != 1 || ... || *(arg2 + 0x3c7c) != 1 || *(arg2 + 0x275b) == 0 || *(arg2 + 0x5ecb) == 0)
```

Early silent return (no message), disassembly:

```
0x1402f3029  cmp dword [rdx+0x39c8], 0xffffffff
0x1402f3030  je 0x1402f337e
0x1402f3046  call 0x1411b0390          ; on state+0x680
0x1402f304d  jne 0x1402f337e
0x1402f3059  call 0x141349dc0          ; item-id validity
```

Whitelist arm:

```
0x1402f312b  movzx eax, bp
0x1402f312e  dec eax
0x1402f3130  cmp eax, 0xcd
0x1402f3135  ja 0x1402f330e            ; -> "This item can't be created in a live world."
0x1402f313b  lea rcx, [rel 0x141f2f214]
```

- `0x141f2f214` is referenced only from `0x1402f313b/3142/3146/3149` (Binary Ninja xrefs).
- The 26 allowed ids (`rax_9 = id-1`): `1,2,3,4,5,6,7,8,10,35,36,41,42,45,50,55,56,57,89,91,96,105,106,107,108,206`.
- Messages: `This item can't be created in a live world.` at `0x141f4509d` is referenced only from
  `0x1402f330e`; `Live creative inventory is unavailable right now.` at `0x141f450c8` only from
  `0x1402f32cf` and `0x1402f32f3`.

## 2. Call sites and the middle-mouse question

### 2.1 Inventory/palette call site `0x1401b3f6c`

Inside `0x1401a5030-0x1401c199c`. It builds a stack `{id at +0x10, count at +0x12}` and calls the give function:

```
0x1401b3e97  movzx edx, word [rsp+0x27c]     ; stack id
0x1401b3ea2  cmp eax, 0x255
0x1401b3ea7  jne 0x1401b3f0e
...
0x1401b3f5e  mov rdx, qword [rsp+0x70]
0x1401b3f63  movzx r9d, byte [rsp+0x1e0]    ; consume flag
0x1401b3f6c  call 0x1402f3010
```

### 2.2 Hotbar/block-interaction call site `0x1401d0764`

Inside `0x1401cff30-0x1401d12e3` (contains a cursor raycast at `0x1402df2b0`, hotbar matching against the
`0x76` item ids, and a direct hotbar write on success). Call:

```
0x1401d0761  xor r9d, r9d
0x1401d0764  call 0x1402f3010
```

It is reached from `0x140266a1f` only when an input-state byte is non-zero:

```
0x140266a09  mov rax, qword [rsp+0x288]
0x140266a11  cmp byte [rax+0xbd], 0
0x140266a18  je 0x140266a24
0x140266a1f  call 0x1401cff30
```

The only non-zero writers of `[input+0xbd]` found are `sete` from a block-id comparison:

```
0x14078bb1f  shr ecx, 6
0x14078bb22  cmp ecx, 0xce
0x14078bb28  sete byte [rsi+0xbd]
```

and `0x1407a6f1a-0x1407a6f2d` likewise (`r14d >> 6 == 0xce`). So `+0xbd` is a "targeted block is id 0xce"
flag, not a mouse-button field.

### 2.3 Middle mouse

`unverified:` no middle-button binding or handler was located. String searches for `Middle`, `MMB`,
`Mouse 3`, `MouseButton` yield only unrelated data (ore names, winit internals). In the inventory tooltip
key-hint table the hint paired with `Quick Move` is the literal `Shift` (`0x142214598`), not a middle-mouse
label. Consequently:

- If middle click is routed into `0x1402f3010` (either call site), it is subject to the identical 26-id
  whitelist and gate.
- If middle click grants items by directly editing an inventory without calling `0x1402f3010`, it would not
  consult the whitelist. No such middle-click grant path was identified in this pass, but none is excluded
  either. This remains the main unknown of this report.

## 3. Gate fields, writers, and server reachability

| field | gate requires | writer(s) found | interpretation / reachability |
|---|---|---|---|
| `0x5ec8` | `== 1` | `0x1402aa59a mov byte [rcx+0x5ec8], al`; cleared `0x14032772d` | game mode byte (1 = creative). Set when the client consumes a server mode message (payload byte at `[rsp+0x48f1]`, dispatcher `0x1402aa54b`). Also used by chat commands: `/day`,`/night` require 1; `/time`,`/weather` require !=0 (`0x140068e7f`, `0x140068eb2`). **Server-reachable (game_mode).** |
| `0x5ecb` | `!= 0` | `0x1402acbf4 mov byte [rax+0x5ecb], 0x1` | operator flag. The handler is entered from marker `0x50424f5045520006` = `PBOPER` + u16 6 (`0x1402a9905-0x1402a9912`). **Likely server-reachable via the `operator` message (inferred from the marker name; producer not located).** |
| `0x5eca` | not in gate | `0x1402acb9f mov byte [rax+0x5eca], 0x1` | set by marker `0x50424d4f44450004` = `PBMODE` + 4 (`0x1402a9d7e-0x1402a9d8b`); used with `0x5ec8` for `/ban`-style commands (`0x140068ba6`). |
| `0x3791` | `== 0` | set 1 by `/test` `0x14014c97f`; cleared `0x140294dfa`, `0x14014c770` | private test realm flag. **Client-command reachable (`/test`); the gate excludes it.** |
| `0x3793` | `== 0` | set 1 `0x1402a27b2` (realm-join handling); cleared `0x140294e04` | test/join state; exact meaning `unverified`. `/test` itself refuses to start when it is 1 (`0x14014c860`). |
| `0xee11` | `!= 0` | `0x140268d1e`, `0x140074013` (`word 0x101` on the "spectator" string match), `0x1402ad9fb` (word 0), `0x14006eb85` | "in world"/mode state; exact meaning `unverified`. Spectator sets `0xee11=1,0xee12=1`, which fails the gate. |
| `0xee12` | `== 0` | `0x140268d24`, `0x140074013` | second mode byte; `unverified`. |
| `0x5c50` | `== 0` | set 1 `0x14003b9f4` right after a successful send (`0x14003b9db call 0x1411a1a70`); cleared `0x140038fa7`, `0x14003bb7f`, `0x14003f759`, `0x1402a4fb6` | pending-action flag (inferred from the "Finish the current action..." messages). |
| `0x3cc0` | `== -1` | reset `0x14012d536`, `0x1402b2878` | open container/UI id (chest/furnace family); `unverified` exact owner. While any is open, the give is refused. |
| `0x3c80` | `== -1` | reset `0x1400e560b`, `0x1402ac60c` | same family. |
| `0x3ca0` | `== -1` | reset `0x14028e75d`, `0x1402ac647`, `0x1402b72ed` | same family. |
| `0x3bc8` | `!= -1` | no direct write in `.text` scan | joined realm key/discriminant; must be in a realm. |
| `0x3c7c` | `== 1` | `0x1402900a0`, `0x140298fca mov byte [r13+0x3c7c], sil` | realm-entry/permission-like byte; exact source `unverified` (initialised together with `0x3c40..0x3c7e` during realm setup). |
| `0x275b` | `!= 0` | `0x14032885c mov byte [rdi+0x275b], 1` | world-ready-like flag; `unverified`. |
| `0x680` | connection object | created elsewhere | `0x1411b0390` / `0x1411a5d10` must pass (network connection usable). |

No instruction in `0x1402f3010` reads `0x3790` (the owner/`/test` flag) or any string/username/GUID; the only
owner-related input to this function is indirectly through `0x3791`/`0x3793`.

## 4. Test realm and offline behaviour

### 4.1 Test realm: excluded, not exempt

`/test` (`0x14014c860-0x14014ca1c`, HLIL) first checks the owner byte, then a long precondition list, then
sets the test flag:

```
if (*(arg1 + 0x3790) == 0)
  ... "The private test realm is only available to the server owner."
...
if (*(arg1 + 0xee10) != 1 || ... || *(arg1 + 0x3791) != 0 || *(arg1 + 0x3793) != 0 || *(arg1 + 0x275b) == 0 || ...)
  ... "Finish the current action before using /test."
*(arg1 + 0x3791) = 1
```

Because the creative gate at `0x1402f30ca` requires `0x3791 == 0`, entering the private test realm makes the
live creative give fail its gate (the client then shows
`Live creative inventory is unavailable right now.` if it reaches `0x1402f32a0`). The test realm has its own
local creative editing; it is not a way to extend the live whitelist. `docs/WORLD.md:351` also lists test
realms as server-owned state.

### 4.2 Offline / no connection: silent inert return

See section 1: `[state+0x39c8] == -1` or a failed connection predicate returns at `0x1402f337e` before the gate
and before the item table. No message, no packet. `unverified:` whether an offline world runs an integrated
server and therefore has `0x39c8 != -1`; if it does, the same gate/whitelist applies; if not, this give path is
inert offline and offline creative must use another path (not located here).

## 5. Server-only options (what a server can actually do)

Within the "no client binary modification" constraint:

1. **Set creative mode**: send the `game_mode` message with the creative value so `0x5ec8 == 1`. This is the
   only writer of `0x5ec8` besides teardown. A capture already shows `game_mode: creative` preceding
   creative-stack use.
2. **Grant operator**: if the `operator` server message is the producer of the `PBOPER.6` marker
   (`0x1402a9912 -> 0x1402acbef`), it satisfies `0x5ecb != 0`. `unverified:` producer link; the marker name
   and handler are verified.
3. **Keep the session in a joined realm**: `0x3bc8 != -1`, `0x3c7c == 1`, `0x275b != 0`. The `joined`/
   `welcome` realm fields feed these; exact field mapping `unverified`.
4. **Avoid the test realm**: do not drive the client into the `/test` state (`0x3791`, `0x3793` must stay 0).
5. **Do not leave containers open** when the give happens (`0x3cc0`, `0x3c80`, `0x3ca0` must be -1).
6. **Implement `creative_stack` server-side** (`{"type":"creative_stack","item":<u16>,"count":<u16>}`, client
   tag discriminant `0x4c`, send at `0x1411a1a70` from `0x1402f3375`) and decide whether to grant. The
   official server can reject: a capture shows
   `{"type":"error","message":"That stack is unavailable in live creative mode."}` (server-authored text, not
   present in the binary). The local emulator `_re/server.py` does not implement this message.
7. **Cannot extend the whitelist**: the 26-id jump table is static code; no JSON field, header, or message is
   read by the table dispatch. Only ids 1..8,10,35,36,41,42,45,50,55,56,57,89,91,96,105,106,107,108,206 can
   even be requested in a live world.

## 6. Explicit unknowns

- `unverified:` middle mouse binding/path; whether it reaches `0x1402f3010` at all.
- `unverified:` exact meaning of `0x39c8`, `0xee11`, `0xee12`, `0x5c50`, `0x3c7c`, `0x275b`, `0x3793`.
- `unverified:` that the `operator` message produces `PBOPER.6`, and that `test_realm_changing` produces
  `PBTEST.4` (the latter is carried over from `owner-identity-gates.md`).
- `unverified:` whether the 26-id table or gate changed between builds (the whole feature is absent from the
  older 2026121206 `Pebble.exe` in this repo, per `live-creative-1207.md`).
- `unverified:` whether the official server grants any `creative_stack` at all; only one rejection was captured.
