# `/tp` in Pebble build 2026121207 (all forms)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address here is the 1207 image.
Method: read-only static analysis - capstone disassembly of the 1207 PE, exact byte dumps,
rip-relative `lea` scans and displacement scans. No binary, save, account, server or tracked
file was modified; no client was attached or restarted. Addresses are VAs; file offsets are
given where the task cited them (`VA = 0x140000000 + RVA`, and for `.rdata` `file = RVA - 0x2400`).

## Executive summary

`/tp` exists in 1207 in two independent roles that share one giant chat-dispatch function
(entry `0x1400685e0`, per `home-command-1207.md:33`):

1. **Local teleport** `/tp <x> <y> <z> [yaw pitch]` (help entry 25). The main command chain
   matches the 2-byte word `tp` at `0x14006aab1` and jumps to `0x14006bdd8`, which calls
   `sub_140077e20` - the same handler as `/teleport`. It parses absolute, `~` (here + offset)
   and `^` (facing-local) coordinates, clamps them to the world bounds, writes the player
   position directly and prints `§7Teleported to ...`. No privilege, gamemode, realm or
   mirror check was found in this path.
2. **Multiplayer/operator** `/tp <player|home>`. The connected-server dispatch is gated by
   server-delivered bytes `client+0x5ec8` (operator-ish) and `+0x5eca`, reaches a shared
   handler at `0x1400690b9`, requires exactly one argument and either joins your Home
   (`home`, via the same `0x1402c1c80` join used by `/home`, with **no** mirror check) or
   sends the target name to the server (message tag `0x4a`). There is no gamemode or mirror
   check in this path either; the only local gates are a block of "current action" state
   checks (`0x1400690b9`-`0x140069141`).

`/teleport` is an **alias**, not a separate command: the main chain compares the full
8-byte `teleport` at `0x14006a968` and jumps to the same `0x14006bdd8`; in the connected path
the len-9 token `/teleport` also falls through to the same `0x1400690b9` handler as `/tp`.

Address note: the task's `Use /tp <player> or /tp home.` address `0x1f42cfd` is a file
offset. The full string starts at VA `0x141f450f9` (file `0x1f42cf9`); VA `0x141f450fd`
(file `0x1f42cfd`) is 4 bytes in, at `/tp <player> or /tp home.` (the `Use ` prefix is before
it). The report cites the full string at `0x141f450f9`.

## 1. Existence and exact syntax strings (1207)

Built-in help table entry 25 (`command-inventory-1207.md:71`):

```
25 /tp <x> <y> <z>                                      - teleport (~ means here)
```

- Syntax string in the help-table blob: VA `0x141f3869b` -
  `"/tp <x> <y> <z>teleport (~ means here)/killstart over at your spawn/..."`;
  the byte-identical second table copy has it at `0x142157bcb`.
- Multiplayer command array B (VA `0x142218418`) contains `/tp` in the concatenated name
  blob: at `0x14221841e`, `"/tp/gamemode/op/deop/kick/ban/unban/time/weatherpebble-web-account..."`.
- Operator help (VA `0x141f44f35`, 0x57 = 87 bytes):
  `"Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop"`
  (`·` is UTF-8 `\xc2\xb7`). The continuation at `0x141f44f8c` (0x33 = 51 bytes) is
  `"/tp <player> opens their Home when they're offline."`.
- Local usage string printed by the handler (VA `0x141f37a9e`, 0x25 = 37 bytes):
  `"§cUsage: /tp <x> <y> <z> [yaw pitch]"` (the `§` is the two bytes `\xc2\xa7`).
  So the parser accepts optional yaw/pitch even though help entry 25 shows only x y z.

## 2. Local `/tp <x> <y> <z> [yaw pitch]`

Dispatch chain (main command matcher inside `0x1400685e0`):

```
0x14006aab1  cmp word ptr [r14], 0x7074        ; "tp"
0x14006aab7  je 0x14006bdd8
...
0x14006bdd8  mov rcx, rsi
0x14006bddb  call 0x140077e20
```

The neighbouring 2-letter aliases in the same chain are `/gm` (`0x14006aaa5
cmp word ptr [r14], 0x6d67`), `/fx` (`0x14006aabd cmp word ptr [r14], 0x7866`),
`/lb` (`0x14006aace cmp word ptr [r14], 0x626c`) and `/ah` (`0x14006aada ... 0x6861`).

`sub_140077e20` (handler):

- `0x140077e65  call 0x140077a40` - coordinate parser; result checked at
  `0x140077e6a  cmp dword ptr [rsp + 0x38], 1` / `0x140077e6f  jne 0x140078124`
  (failure -> usage message at `0x141f37a9e`, printed at `0x140078134` via tail `jmp 0x14021c670`).
- Parser `sub_140077a40` supports three forms per axis:
  - absolute number (default path, `0x140077c72  call 0x141e73530`),
  - `~` relative: `0x140077c49  cmp r14b, 0x7e`, base value loaded from the current position
    (`0x140077c30  movd xmm0, dword ptr [rdi + 0xe628]`), remainder parsed and added
    (`0x140077c8d  addss xmm6, xmm0`); bare `~` adds 0 = "here",
  - `^` local/facing coordinates: `0x140077a9b  cmp r14b, 0x5e`, with the yaw sin/cos at
    `0x140077b9a  call 0x141e7eb80`.
- Clamping: `0x140077e75  mov eax, dword ptr [rsi + 0x9564]` (`shl eax, 4` = world height in
  blocks) then `maxss`/`minss` against constants at `0x1ea3e03`, `0x1ea3e00`, `0x1ea3df1`,
  `0x1ea3ddc`, `0x1ea3dd2` (`0x140077ea7`-`0x140077ed8`).
- Effect - direct writes into client state:
  `0x140077efa  movss dword ptr [rsi + 0xe628], xmm8` (x),
  `0x140077f03  movss dword ptr [rsi + 0xe62c], xmm6` (y),
  `0x140077f0b  movss dword ptr [rsi + 0xe630], xmm7` (z),
  `0x140077f13..0x140077f24` the previous-position copies `+0xe634/+0xe638/+0xe63c`,
  `0x140077f2c  mov qword ptr [rsi + 0xe640], 0` and `0x140077f37  mov dword ptr [rsi + 0xe648], 0`
  (velocity reset), plus `[rsi+0x60]`/`[rsi+0x78]` zeroed.
- Optional yaw/pitch: `0x140077fd7  cmp rbx, 3` / `0x140077fdb  jbe 0x140078053`; args 4 and 5
  are parsed (`0x140077fe5`, `0x140077ffb`) and stored at
  `0x140078023  movss dword ptr [rsi + 0xe64c], xmm0` (yaw, degrees->radians) and
  `0x14007804b  movss dword ptr [rsi + 0xe650], xmm1` (pitch, clamped).
- Feedback: format string at `0x141f37a82` (`0x1c` bytes,
  `"\x11\xc2\xa77Teleported to \xc0\x01 \xc0\x01 \xc0\x01."`, i.e. `§7Teleported to` plus three
  argument placeholders), formatted at `0x1400780c3  call 0x141e5d5e0` and printed at
  `0x1400780d8  call 0x14021c670`.

No branch in `sub_140077e20` reads a privilege, gamemode, realm or mirror field - it is a
client-side position write.

## 3. Multiplayer / operator `/tp <player|home>`

### 3.1 Routing

- Operator help is printed by `sub_1402f2f00` only when `client+0x5ec8 != 0`:
  `0x1402f2f05  cmp byte ptr [rcx + 0x5ec8], 0` / `0x1402f2f0c  je 0x1402f3000`;
  then `0x1402f2f15  lea rdx, [rip + 0x1c52019]` (-> `0x141f44f35`) and
  `0x1402f2f49  lea rdx, [rip + 0x1c5203c]` (-> `0x141f44f8c`). The `/time|/weather` line at
  `0x1402f2f89` is separately gated by `0x1402f2f80  cmp byte ptr [rsi + 0x5eca], 0` /
  `0x1402f2f87  je 0x1402f2fc0`.
- `client+0x5ec8` is server-delivered: its only direct writer is
  `0x1402aa59a  mov byte ptr [rcx + 0x5ec8], al`, in the message arm entered by
  `0x1402aa52b  movabs rcx, 0x5042505453480004` (tag `PBPTSH` v4) /
  `0x1402aa535  cmp rax, rcx`; the value comes from payload byte `[rsp+0x48f1]`
  (`0x1402aa58d  movzx eax, byte ptr [rsp + 0x48f1]`). `client+0x5eca` is set by
  `0x1402acb9f  mov byte ptr [rax + 0x5eca], 1` in another message arm.
  The JSON message names for `PBPTSH`/`0x5eca` are **UNKNOWN**.
- The connected command dispatch reads them at
  `0x140068b9a  movzx ecx, byte ptr [rdx + 0x5ec8]` /
  `0x140068ba1  cmp cl, 1` / `0x140068ba4  jne 0x140068bed` /
  `0x140068ba6  cmp byte ptr [rdx + 0x5eca], 0` / `0x140068bad  je 0x140068bed`, then a
  length jump table (`0x140068baf  lea rcx, [rbx - 3]`, `0x140068bbd  lea rdx, [rip + 0x1eb2e1c]`).
- `/tp` (len 3) is recognised in this layer at `0x140068c12  xor ecx, 0x742f` /
  `0x140068c1c  xor edx, 0x70` -> `0x140068ccd` (no test realm) or, with the realm key
  check, `0x14006934a`. `/gm` is the adjacent alias (`0x140068c47  xor ecx, 0x672f`).
- Test-realm special case: `0x140068cd8  cmp rcx, -1` / `0x140068cde  cmp ecx, 2` /
  `0x140068ce8  cmp qword ptr [rcx + 0x39e0], 0xf` and the 15-byte key compare at
  `0x140068d05`-`0x140068d13` (`.creative-test:` prefix; same check documented in
  `home-command-1207.md:59-70`), then `0x140068d16  je 0x14006934a`.
- Layer B (`0x140068d1c`): `0x140068d1c  cmp rbx, 3` / `0x140068d20  je 0x14006907a`;
  there `0x14006907a` checks `/op` (`0x14006907d  xor ecx, 0x6f2f`) and `/gm`
  (`0x1400690a3  xor ecx, 0x672f`); `/tp` falls through to the shared handler at `0x1400690b9`.
  For len 9, `0x140068d41  jne 0x1400690b9` sends `/teleport` to the same handler
  (`/gamemode` is taken at `0x140068d65  jmp 0x1400692b9`).

### 3.2 Gates inside the shared handler

Exact checks (all must pass; any failure jumps to `0x1400691e7`, which prints
`Finish the current action before teleporting.` from `0x141f45116`, 0x2d = 45 bytes,
`0x1400691ee  mov r8d, 0x2d`):

```
0x1400690b9  cmp dword ptr [rsi + 0x3cc0], -1 ; 0x1400690c0 jne 0x1400691e7
0x1400690c6  mov rcx, [rsi + 0x3c80] ; 0x1400690d0 jne 0x1400691e7   (cmp ecx, -1)
0x1400690d6  mov rcx, [rsi + 0x3ca0] ; 0x1400690e0 jne 0x1400691e7
0x1400690e6  mov rcx, [rsi + 0x4cc8] ; 0x1400690f0 jne 0x1400691e7
0x1400690f6  cmp byte ptr [rsi + 0x3791], 0 ; 0x1400690fd jne 0x1400691e7
0x140069103  cmp byte ptr [rsi + 0x3793], 0 ; 0x14006910a jne 0x1400691e7
0x140069110  mov rcx, [rsi + 0x3bc8] ; 0x140069117 cmp ecx, -1 ; 0x14006911a je 0x1400691e7
0x140069120  cmp byte ptr [rsi + 0x275b], 0 ; 0x140069127 je 0x1400691e7
0x14006912d  cmp byte ptr [rsi + 0xee10], 1 ; 0x140069134 jne 0x1400691e7
0x14006913a  cmp byte ptr [rsi + 0xe6e2], 0 ; 0x140069141 jne 0x1400691e7
```

Then the argument count is checked: `0x140069147  cmp rax, 1` /
`0x14006914b  jne 0x140069b0e` -> prints `Use /tp <player> or /tp home.`
(`0x140069b0e  lea rdx, [rip + 0x1edb5e4]` -> `0x141f450f9`,
`0x140069b15  mov r8d, 0x1d`, `0x140069b1e  call 0x14021c670`).

What the individual state fields mean is **UNKNOWN**; they are ordinary player/UI state
fields with many readers and writers (e.g. writers `+0x3791` at `0x14014c97f` (inside the
`/test` handler region `0x14014c860`) and `0x140294dfc`; `+0x3793` at `0x1402a27b2` and
`0x140294e05`; `+0xee10` at `0x14020b900`/`0x1402924ec`; `+0xe6e2` at `0x1400e4ef9`/
`0x1402009e5`). `owner-identity-gates.md:99` already classifies `0x3791/0x3793` as
realm/action state rather than owner identity. I do not claim any of them is gamemode,
operator or realm; only the exact branches are proven.

### 3.3 `home` argument

Case-insensitive 4-letter compare (each letter ORed with 0x20):

```
0x140069160  cmp r12, 4          ; argument length
0x140069164  jne 0x140069b28
0x14006917d  cmp cl, 0x68        ; 'h'
0x140069199  cmp cl, 0x6f        ; 'o'
0x1400691b5  cmp cl, 0x6d        ; 'm'
0x1400691d1  cmp cl, 0x65        ; 'e'
0x1400691d4  jne 0x140069b28
0x1400691da  mov rcx, rsi
0x1400691dd  call 0x1402c1c80    ; join Home
0x1400691e2  jmp 0x14007049d
```

`0x1402c1c80` is the join-home action that `/home` also calls (`0x140069d8a  call
0x1402c1c80`, `home-command-1207.md:47-50`), and per that report it performs no mirror
check. **Key result: `/tp home` does not run the `/home` gate** (`0x140069d61  cmp dword ptr
[rsi + 0x3bc8], 1` / item `0x1f4` check). No mirror, gamemode or realm check precedes the
call; the only local gates are the state block in §3.2.

### 3.4 `<player>` argument

```
0x140069b28  mov qword ptr [rsp + 0x20], 1
0x140069b45  call 0x140909a70              ; name normalisation/validation
0x140069b52  cmp byte ptr [rsp + 0x80], 0
0x140069b5a  jne 0x14006f647               ; error path
...
0x140069b93  mov qword ptr [rsp + 0x80], 0x4a   ; outgoing message tag 0x4a
0x140069baa  call 0x1411a1a70              ; send
0x140069baf  jmp 0x14007049d
```

The client sends the name to the server and does not itself resolve online/offline - the
operator help says `/tp <player> opens their Home when they're offline`, i.e. the server
decides. The JSON name of tag `0x4a` is **UNKNOWN** (it is a client->server message enum
value; the name blob at `0x14220fa5c` contains `set_operator`/`op_teleport` nearby, which is
suggestive but not proof of the index mapping). What `0x140909a70` validates exactly is
also **UNKNOWN**.

## 4. `/teleport` - alias or separate command?

**Alias.** Dispatch-chain evidence only:

- Local chain: `0x14006a968  mov rax, 0x74726f70656c6574` (`teleport`) /
  `0x14006a972  cmp qword ptr [r14], rax` / `0x14006a975  je 0x14006bdd8` - the same target
  as `/tp`. `0x14006bdd8  call 0x140077e20` is the shared local handler.
- Connected path: len-9 `/teleport` is compared at `0x140068c79  movabs rcx,
  0x726f70656c65742f` (admin layer) and `0x14006937c` (test-realm layer), and in layer B it
  falls through to `0x1400690b9` (`0x140068d41  jne 0x1400690b9`) - the same player/home
  handler as `/tp`.
- No separate `/teleport` handler function was found; both names reach the same two arms.

## 5. Observable effects

| form | effect | evidence |
|---|---|---|
| local `/tp x y z` | player position set to clamped x/y/z, previous position saved, velocity zeroed | writes at `0x140077efa`-`0x140077f37` |
| local `/tp ... yaw pitch` | camera yaw (radians) and clamped pitch stored | `0x140078023`, `0x14007804b` |
| local feedback | `§7Teleported to <x> <y> <z>.` | `0x141f37a82`, printed `0x1400780d8` |
| local bad args | `§cUsage: /tp <x> <y> <z> [yaw pitch]` | `0x141f37a9e`, printed `0x140078162` |
| `/tp home` (operator path) | join the player's Home realm (same action as `/home`, without its gate) | `0x1400691dd  call 0x1402c1c80` |
| `/tp <player>` | client->server message tag `0x4a` carrying the name | `0x140069b93`, `0x140069baa` |
| bad arg count | `Use /tp <player> or /tp home.` | `0x141f450f9`, `0x140069b0e` |
| pending action | `Finish the current action before teleporting.` | `0x141f45116`, `0x1400691e7` |

## 6. Unknowns

| Claim | Status | What would resolve it |
|---|---|---|
| `client+0x5ec8` = operator privilege, `+0x5eca` = realm admin | inferred from the help gating and dispatch only | map message tag `PBPTSH` (0x5042505453480004) and the `0x5eca` arm to JSON names |
| Non-operators are refused `/tp player` client-side | **UNKNOWN** - the handler at `0x1400690b9` reads no privilege byte; the 0x5ec8-gated dispatch might be the only entry | dynamic test with an operator=false server, or full CFG of `0x1400685e0` |
| Meaning of the state fields `0x3cc0/0x3c80/0x3ca0/0x4cc8/0x3791/0x3793/0x3bc8/0x275b/0xee10/0xe6e2` | **UNKNOWN** (realm key `0x3bc8` is known from `home-command-1207.md`) | per-field writer/type recovery |
| JSON name of client message tag `0x4a` | **UNKNOWN** | recover the client message enum/table mapping |
| `/tp home` server-side acceptance for non-operators | **UNKNOWN** | disposable local session test |
| Whether local `/tp` is reachable while connected to a server | **UNKNOWN** - both arms live in the same dispatcher function | CFG of `0x1400685e0` or runtime test |
| Exact `0x140909a70` validation of the player name | **UNKNOWN** | decompile that function |
