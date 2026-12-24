# `This item can't be created in a live world.` / `Live creative inventory is unavailable right now.` — Pebble 2026121207

Static analysis: pefile + Capstone 5.0.7 only (no Binary Ninja, no patching, no writes to the binary).
Target: `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`, 40,893,440 bytes,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (matches the requested `8ADE0046DB...`).

## Executive summary

- **Both messages are client-side.** They are two string literals inside `Pebble.exe`, referenced by a single
  client function `0x1402f3010-0x1402f33ea` (bounds from `.pdata`). Neither string is sent by a server, and no
  capture contains either text. They are local UI feedback ("toast") paths.
- **`This item can't be created in a live world.`** is the *default* arm of a 206-entry item jump table
  (`0x141f2f214`) plus the out-of-range arm (`id-1 > 0xcd`). Only **26** item ids reach the working "give" arm;
  **180** ids and every id outside `1..206` show this message.
- **`Live creative inventory is unavailable right now.`** is shown when a chain of ~14 local state checks fails
  (one of them is `[state+0x5ec8] == 1`). It is emitted before anything is sent to the server.
- **The server is a separate authority.** A sanitized capture shows the client sending
  `{"type":"creative_stack","item":3,"count":64}` and the official server answering 238 ms later with its own
  different text: `{"type":"error","message":"That stack is unavailable in live creative mode."}`.
- The feature is **new in 2026121207**: the `Pebble.exe` checked into this repo (described in `_re/FINDINGS.md` as
  build 2026121206) contains neither message nor the `creative_stack` tag.

## Binary/string evidence

Both literals occur exactly once, adjacent in one `.rdata` literal pool (file offsets `0x1f42c9d` and `0x1f42cc8`
→ VAs `0x141f4509d` and `0x141f450c8`), surrounded by command/UI feedback strings:

> `Couldn't request that stack. Try again.This item can't be created in a live world.Live creative inventory is unavailable right now.Use /tp <player> or /tp home.`

Nearby in the same pool: `Finish the current action before teleporting.`,
`Use /gamemode <survival|creative|spectator> (or 0, 1, 2).`,
`Leave the private test realm with /test first.` (`Pebble.exe:0x141f45076`).

All direct RIP-relative references found by a full `.text` scan (7,274,145 instructions):

| instruction | target |
|---|---|
| `0x1402f32cf lea rdx, [rip + 0x1c51df2]` | `0x141f450c8` (Live creative inventory is unavailable right now.) |
| `0x1402f32f3 lea rdx, [rip + 0x1c51dce]` | `0x141f450c8` (same string, second arm) |
| `0x1402f330e lea rdx, [rip + 0x1c51d88]` | `0x141f4509d` (This item can't be created in a live world.) |

No 8-byte `(ptr,len)` pairs pointing at these strings exist in any section; the references are direct `lea`s in
that one function.

## The function `0x1402f3010-0x1402f33ea`

Signature (SysV): `rcx` = 16-byte result out-pointer, `rdx` = client state, `r8` = item-stack struct
(`u16 id` at `+0x10`, `u16 count` at `+0x12`), `r9b` = "consume from creative inventory" flag.
The function returns a 16-byte value; `byte [result+0x18] = 0xff` marks an error
(`0x1402f3308 c64618ff mov byte ptr [rsi + 0x18], 0xff`).

### Early silent returns (no message)

Before the gate it checks `[state+0x39c8] != -1`, a connection-object predicate (`0x1411b0390`), and an item-id
validity predicate (`0x141349dc0`); failures jump straight to the copy-and-return epilogue at `0x1402f337e`.

### State gate → `Live creative inventory is unavailable right now.`

If any of the following fails, control goes to `0x1402f32a0`, which shows the message (with duplicate-toast
suppression against the recent-notification vector at `[state+0xddd8]/[state+0xdde0]`, entry stride `0xb8`,
comparing a stored 49-byte string and a float timer) and returns error `0xff`:

| # | check |
|---|---|
| 1 | `[state+0x5ec8] == 1` |
| 2 | `[state+0xee11] != 0` |
| 3 | `[state+0xee12] == 0` |
| 4 | `[state+0x5c50] == 0` |
| 5 | `[state+0x3cc0] == -1` (low dword) |
| 6 | `[state+0x3c80] == -1` |
| 7 | `[state+0x3ca0] == -1` |
| 8 | `[state+0x3791] == 0` |
| 9 | `[state+0x3793] == 0` |
| 10 | `0x1411a5d10(state+0x680) == false` |
| 11 | `[state+0x3bc8] != -1` |
| 12 | `[state+0x3c7c] == 1` |
| 13 | `[state+0x275b] != 0` |
| 14 | `[state+0x5ecb] != 0` |

The exact meaning of each field is **not verified**. For `0x5ec8` we can say it is a byte set from a parsed network
field (`0x1402aa59a mov byte ptr [rcx + 0x5ec8], al`), consumed by chat-command code (`/day`, `/night` require
`== 1`; `/time`, `/weather` require `!= 0`; `/ban` requires `== 1` and `[+0x5eca] != 0`), and cleared together with
`0x5ec9..0x5ecb` on teardown (`0x14032772d mov dword ptr [rsi + 0x5ec8], 0`). That is consistent with a
mode/permission byte (e.g. creative mode or realm permission), but it is an inference, not proven.

### Item table → `This item can't be created in a live world.`

After the gate:

```
0x1402f312b  movzx eax, bp
0x1402f312e  dec eax
0x1402f3130  cmp eax, 0xcd
0x1402f3135  ja 0x1402f330e              ; out of range -> message
0x1402f313b  lea rcx, [rip + 0x1c3c0d2] ; table 0x141f2f214
0x1402f3142  movsxd rax, dword ptr [rcx + rax*4]
0x1402f3146  add rax, rcx
0x1402f3149  jmp rax
```

Dumping the 206 int32 relative offsets at `0x141f2f214`:

- **26 ids → `0x1402f314b`** (the working arm that consumes/validates the creative-inventory entry and sends the message):
  `[1,2,3,4,5,6,7,8,10,35,36,41,42,45,50,55,56,57,89,91,96,105,106,107,108,206]`
- **180 ids → `0x1402f330e`** (the message arm), i.e. every other id in `1..206`.
- id `0` and ids `> 206` also go to `0x1402f330e` (the `ja` above).
- `0x1402f330e` immediately issues the toast and returns error; nothing is sent to the server on that path
  (`0x1402f330e lea rdx, ... ; 0x1402f3315 mov r8d, 0x2b ; jmp 0x1402f33ad` → `call 0x140204f00`).

### Wire action and payload

In the working arm (`0x1402f314b` …), when `r9b == 0` it builds a 12-byte message at `[rsp+0x50]` and sends it on the
connection object at `state+0x680`:

```
0x1402f3359  66896c2458        mov word ptr [rsp + 0x58], bp      ; u16 item
0x1402f335e  66448964245a      mov word ptr [rsp + 0x5a], r12w    ; u16 count
0x1402f3364  48c74424504c000000 mov qword ptr [rsp + 0x50], 0x4c ; variant tag 76
0x1402f3375  e8f6e6ea00        call 0x1411a1a70                  ; send
```

This is the `creative_stack` client message (`0x4c` = 76 is the internal enum discriminant; the wire form is JSON
`{"type":"creative_stack","item":<u16>,"count":<u16>}`). The tag string `creative_stack` exists at file offset
`0x220d71a` in 2026121207 only. When `r9b != 0`, the arm first walks the vector at `state+0x6d50` (16-byte entries),
matches the requested stack, subtracts the count and writes the remainder back (`0x1402f334c sub r12w, ...;
0x1402f3352 mov word ptr [rbx + 0x12], r12w`).

### Callers (UI context)

Exactly two call sites (`call 0x1402f3010`):

- `0x1401b3f6c`, inside the huge inventory-screen function `0x1401a5030-0x1401c199c`, whose literals include
  `inv_hover`, `inv_stash`, `inv_sort`, `inv_craft`, `inv_place`, `Backpack or quiver`,
  `HelmetChestplateLeggingsBootsRing or trinket`. Here `r9b` comes from a UI flag (`[rsp+0x1e0]`).
- `0x1401d0764`, inside `0x1401cff30-0x1401d12e3` (slot/stack list handling; it iterates slots with stride `0x20`),
  with `r9d = 0`.

So this is the inventory/creative-slot "give me this stack" path, triggered from the inventory UI.

## Captured wire behaviour (sanitized)

From `_re/captures/session-20261213-050019.jsonl`, in a normal multiplayer session (creative mode had been set via
`set_game_mode`/`game_mode`):

```
2026-12-13T10:17:28.373 C>S {"type": "creative_stack", "item": 3, "count": 64}
2026-12-13T10:17:28.611 S>C {"type": "error", "message": "That stack is unavailable in live creative mode."}
```

Notable:

- `item: 3` is in the client's 26-id whitelist, so the client sent the request.
- The server rejected it anyway, with a **different** message. The server message is not in either binary
  (`That stack is unavailable in live creative mode.` absent from both `Pebble.exe` files), i.e. it is server-authored.
- No capture contains `This item can't be created in a live world.` or `Live creative inventory is unavailable right now.`
  (full-text scan of all decoded frames) — they are local-only.
- Across the captures the relevant wire types are `set_game_mode` (C>S, 16), `game_mode` (S>C, 89),
  `open_live_chest`/`shut_live_chest` (15 each) and one `creative_stack` (C>S). The repository protocol catalog
  (`PROTOCOL.md`) does not list `creative_stack` because it was derived from the older binary.

## Determination (client gate vs server response)

- **Both exact messages: client-side gate.** They are produced by local code from local state / a static item table;
  no request is sent on either path. The server never sends these strings.
- **The authority for actually granting the stack is the server.** The client can send `creative_stack`, and the
  official server independently validates and can reject (capture above). So a user can see the client message
  before any server round-trip, or the server's own error afterwards.
- **Game mode:** creative mode is the only mode consistent with the gate; captures show `game_mode: creative`
  preceding creative-stack use. `survival`/`spectator` would fail the creative-like gate (exact flag semantics
  unverified). Mode changes travel as `set_game_mode` (C>S) / `game_mode` (S>C).
- **Which items:** only the 26 palette ids listed above are creatable by the client in a live world; all other ids
  (including everything above 206) get the "can't be created" message.

## Legitimate local/proxy compatibility

- The 26-id whitelist is a **static jump table in the client**; a server or proxy cannot extend it via protocol
  messages. A legitimate local server can only accept the same 26 ids (or the client will refuse before sending).
- The "Live creative inventory is unavailable" gate is local state. The project's proxy already injects operator
  and game-mode messages and can rewrite `joined.editable` (`PROTOCOL.md`, "Real-server proxy" section); such
  injection can satisfy some gate inputs, but the remaining client UI state (open containers at `0x3cc0/0x3c80/0x3ca0`,
  flags at `0x3791/0x3793`, etc.) is not controllable by the wire protocol in any documented way.
- The local emulator `_re/server.py` does **not** implement `creative_stack` (no occurrence in the file), so a
  request against it is not handled. A compatible server must add a `creative_stack` handler (item u16, count u16)
  that grants the stack into the player's inventory, and should only advertise creative mode when it intends to
  honour such requests.
- The private test realm is identified by a realm-key prefix `.creative-test:` (client compares the joined realm key
  at `0x140068cfe` and bypasses operator permission checks when it matches: `0x140068ce8 cmp qword ptr [rcx + 0x39e0], 0xf`
  … `0x140068d16 je 0x14006934a`). This is the intended "private test realm" escape hatch; whether it also bypasses
  the 26-id table is **unverified**.

## Uncertainties

- `unverified:` exact semantics of the gate fields (`0x5ec8`, `0x5ecb`, `0xee11`, `0xee12`, `0x3cc0`, `0x3c80`,
  `0x3ca0`, `0x3791`, `0x3793`, `0x3bc8`, `0x3c7c`, `0x275b`). Only `0x5ec8 == 1` being required is certain.
- `unverified:` names of the 206 palette item ids; only the numeric ids are recovered.
- `unverified:` which specific gate condition the user hit for `Live creative inventory is unavailable right now.`
  (any one of the 14 failing produces it).
- `unverified:` whether the private test realm bypasses the item whitelist; the `.creative-test:` check was found in
  the command-permission path, not in `0x1402f3010`.
- `unverified:` whether the 26-id table changed between builds; the whole feature is absent from the repo's older
  `Pebble.exe`, per `_re/FINDINGS.md:5-7` described as build 2026121206.

No credentials or player data are included; capture identities were redacted during analysis.
