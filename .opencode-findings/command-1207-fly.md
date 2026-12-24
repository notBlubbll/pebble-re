# `/fly` in Pebble 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build and was not used for addresses.

Method: read-only static analysis with `pefile` + `capstone` over small targeted regions of
the installed image (plus `.pdata` function bounds and the existing inventory). No Binary
Ninja analysis was started, no client or service was attached/restarted, and nothing was
written except this file. Addresses are VA (image base `0x140000000`); `.rdata` strings also
give the file offset. Quoted bytes/instructions are verbatim from the 1207 image.

## Executive summary

- `/fly` exists as help-table entry 64 (0-based): syntax `/fly`, description
  `toggle flying (creative)`.
- It is dispatched by a 3-byte name match (`"fl"` + `'y'`) at `0x14006a5a4`-`0x14006a5b8`
  inside the chat-command dispatcher `0x1400685e0`-`0x140073d0d`; the handler is
  `0x14006e3b0`.
- The only gate is `[client+0xee11] != 0` (`0x14006e3b3`); otherwise the client prints
  `§cYou can only fly in creative.` (`0x141f36b24`). There is no operator, realm, mirror or
  spectator check in the handler.
- The code does **not** test an exact `mode == creative` value. `[client+0xee11]` is a
  creative/spectator abilities flag: it is set to 0 for survival and 1 for **both** creative
  and spectator (`0x140268ce0` mapping, `0x140074013` spectator branch, server-mode apply
  `0x1402aa728`). The help/gate text says "creative", but the predicate is "not survival".
- It toggles the local flying byte `[client+0xe6e1]` (`0x14006e3c3`-`0x14006e3cf`) and prints
  `§7Flying.` or `§7Landed.`. Nothing is sent to a server: the handler is purely local.

## 1. Existence and exact syntax

Help-table entry 64 (the inventory records it at `.opencode-findings/command-inventory-1207.md:110`:

> `64 /fly                                                 - toggle flying (creative)`):

- syntax `/fly` at `Pebble.exe(1207):0x1f36dba` / VA `0x141f391ba`, 4 bytes:
  > `/fly`
- description at `Pebble.exe(1207):0x1f36dbe` / VA `0x141f391be`, 24 bytes:
  > `toggle flying (creative)`

The duplicated help table has the same strings at file `0x21562ea` / VA `0x1421586ea`
(`/fly`) and `0x21562ee` (description).

No usage string, argument form or feedback literal for `/fly` exists anywhere else in
`.rdata` - a full search for the bytes `/fly` returns exactly these two help-table copies.
`/fly` is also **not** in either static multiplayer command-name array (array A
`0x1422182f0`, array B `0x142218418`, per `.opencode-findings/command-inventory-1207.md:135-142`).

The prior inventory's open question is exactly this task
(`.opencode-findings/command-inventory-1207.md:250-251`):

> `- `/fly`: help description is `toggle flying (creative)` (entry 64), i.e. the`
> `  text ties it to creative mode; the code check is unverified.`

and `docs/COMMANDS.md:57`:

> `| `/fly` | help entry 64 | only the help text ties it to creative mode ("toggle flying (creative)"); the code check is unverified |`

## 2. Dispatch and routing

Dispatcher function bounds (from `.pdata`): `0x1400685e0`-`0x140073d0d`. The command name
is matched in the long `if/else` chain on the token in `r14`:

> `0x14006a5a4 movzx eax, word ptr [r14]`
> `0x14006a5a8 xor eax, 0x6c66`
> `0x14006a5ad movzx ecx, byte ptr [r14 + 2]`
> `0x14006a5b2 xor ecx, 0x79`
> `0x14006a5b5 or cx, ax`
> `0x14006a5b8 je 0x14006e3b0`

`0x6c66` little-endian is `'f','l'` and `0x79` is `'y'`, i.e. `/fly`. The same chain matches
`/day` (`0x6164` + `'y'`), `/pig`, `/dim`, `/top`, `/sea`, `/new` and others; the compare only
inspects the first three bytes of the token.

**Local vs multiplayer routing.** The handler ends in the local chat-print path and never
touches a connection or sends a message:

> `0x14006e3ef jmp 0x14006c2c8`
> `0x14006c2c8 mov rcx, rsi`
> `0x14006c2cb call 0x14021c670`
> `0x14006c2d0 jmp 0x14006c761`

`0x14021c670` is the local chat/toast display routine (also used by `/gamemode` feedback).
There is no variant tag, no `send` call and no connection object in the handler. Combined
with the absence of `/fly` from the multiplayer arrays and from `.rdata`, `/fly` is a
client-local command in both local and multiplayer sessions; the server never sees it.
No separate forwarded form exists.

## 3. Gates and branch addresses

The complete gate in the handler:

> `0x14006e3b0 mov rax, rsi`
> `0x14006e3b3 cmp byte ptr [rsi + 0xee11], 0`
> `0x14006e3ba je 0x14006e99a`

Failure path:

> `0x14006e99a mov r8d, 0x20`
> `0x14006e9a0 lea rdx, [rip + 0x1ec817d]`
> `0x14006e9a7 mov rsi, rax`
> `0x14006e9aa jmp 0x14006c2c8`

The literal at `0x141f36b24` (file `0x1f34724`, 32 bytes) is:

> `§cYou can only fly in creative.`

(stored as `c2 a7 63` + `You can only fly in creative.`).

No other gate is present: the handler does not read the operator bytes
`[client+0x5ec8]`/`[+0x5eca]`, the realm key, the mirror item/capability, or the spectator
byte `[+0xee12]`. No privilege, realm or mirror branch exists in this path.

### What `[client+0xee11]` actually is

The mode-apply function `0x140268ce0` maps a mode-ish input onto two adjacent bytes:

> `0x140268d0d test dl, dl`
> `0x140268d0f mov eax, 1`
> `0x140268d14 cmove eax, ecx`
> `0x140268d17 movzx ebp, byte ptr [rsi + 0xee12]`
> `0x140268d1e mov byte ptr [rsi + 0xee11], al`
> `0x140268d24 mov byte ptr [rsi + 0xee12], cl`
> `0x140268d2a test cl, cl`
> `0x140268d2c je 0x140268d3e`
> `0x140268d2e mov byte ptr [rsi + 0xe6e1], 1`
> ...
> `0x140268d46 mov byte ptr [rsi + 0xe6e1], 0`

Its caller in the network-message path `0x1402aa728` derives the arguments from a received
mode byte:

> `0x1402aa728 movzx ebx, byte ptr [rsp + 0x48f1]`
> `0x1402aa730 cmp bl, 2`
> `0x1402aa738 sete byte ptr [rcx + 0x5ec9]`
> `0x1402aa73f sete r8b`
> `0x1402aa743 test bl, bl`
> `0x1402aa745 setne dl`
> `0x1402aa748 call 0x140268ce0`

So mode `0` (survival) gives `dl=0, r8b=0` -> `[+0xee11]=0`, `[+0xee12]=0`; modes `1`
(creative) and `2` (spectator) give `dl=1` -> `[+0xee11]=1`; mode `2` also sets
`[+0xee12]=1`. The spectator branch of the local gamemode function
(`0x140073d10`-`0x1400740d4`) confirms this:

> `0x140074013 mov word ptr [rsi + 0xee11], 0x101`
> `0x14007401c mov byte ptr [rsi + 0xe6e1], 1`

and the local mode message selects between `Creative` (`0x141f37611`) and `Survival`
(`0x141f37619`) using that byte:

> `0x140073dca mov eax, 8`
> `0x140073dcf lea rcx, [rip + 0x1ec383b]`
> `0x140073dc2 test bl, bl`
> `0x140073dc4 jne 0x140073e67`

**Answer to the specific question:** the code does not require creative mode as such. It
requires `[client+0xee11] != 0`, a flag that is 1 in creative **and** spectator and 0 in
survival. The "You can only fly in creative." message is broader than the predicate (a
spectator passes the gate). Whether the flag can be set by any other server "abilities"
message is UNKNOWN (see section 6).

## 4. State toggled and observable effects

> `0x14006e3c3 movzx eax, byte ptr [rax + 0xe6e1]`
> `0x14006e3ca mov ecx, eax`
> `0x14006e3cc xor cl, 1`
> `0x14006e3cf mov byte ptr [rsi + 0xe6e1], cl`

The flying byte `[client+0xe6e1]` is read by movement/update code; e.g. in the player update
at `0x140136290`:

> `0x1401362b8 cmp byte ptr [rcx + 0xee12], 0`
> `0x1401362bf jne 0x140136795`
> `0x1401362c5 cmp byte ptr [rsi + 0xe6e1], 0`
> `0x1401362cc jne 0x140136795`

i.e. both spectator and flying jump over the ground-movement block that follows
(`0x1401362d2` onward reads the position `[rsi+0xe628]`). Another read:
`0x1400bf792 movzx edi, byte ptr [rdi + 0xe6e1]`. The exact physics/collision consequences
of the branch are only structurally shown, not fully traced.

Other writers of the same byte exist (mode apply `0x140268d2e`/`0x140268d46`, spectator
branch `0x14007401c`, `0x14022e1d9` sets 1, `0x14018f560` clears it), so `/fly` is one of
several writers.

No persistence or network sync is performed by `/fly`: the handler only writes the local
byte and prints chat. The PlayerSave schema does contain a `flying` field
(`.opencode-findings/character-data.md:83`:

> `blocks_revhealthmanaflyingcreativetimespawnhome_layoutinventorybound_returnpersistent_dropscartshell_boatsmob_kitsfrogssnowmenfrog_roomssnowman_roomstraderslast_playedloopingspectatorartsbonus_healthbonus_manastruct PlayerSave with 37 elements`

), and `.rdata` contains the JSON/abilities key `abilities.flying` at `0x141f85bca` (file
`0x1f837ca`), but the mapping between those and `[client+0xe6e1]` is not proven.

HUD context: the `.rdata` mode-label pool at `0x141f34e82` (file `0x1f32a82`) contains:

> `creative (flying)`

next to `survival` and `Mode:`, consistent with flying being displayed as part of the
creative mode label; the exact HUD branch is UNKNOWN.

## 5. Feedback messages

- Gate failure: `§cYou can only fly in creative.` at `0x141f36b24` (file `0x1f34724`),
  32 bytes, referenced at `0x14006e9a0`.
- Toggle feedback, selected by the previous state (`al`):

> `0x14006e3d5 lea rcx, [rip + 0x1ec8768]`
> `0x14006e3dc lea rdx, [rip + 0x1ec876b]`
> `0x14006e3e3 test al, al`
> `0x14006e3e5 cmovne rdx, rcx`
> `0x14006e3e9 mov r8d, 0xa`
> `0x14006e3ef jmp 0x14006c2c8`

  - `0x141f36b44` (file `0x1f34744`), 10 bytes: `§7Landed.`
  - `0x141f36b4e` (file `0x1f3474e`), 10 bytes: `§7Flying.`

  If the old value was non-zero (was flying) the message is "Landed.", otherwise "Flying.".

## 6. UNKNOWNs

- **UNKNOWN: full meaning/name of `[client+0xee11]`.** Proven only as a 0/1 flag: 0 in
  survival, 1 in creative and spectator. No `mayfly`/`allow_flying` string exists in the
  image. Whether a server "abilities" message can set it outside those modes is unproven.
- **UNKNOWN: whether `[client+0xe6e1]` is persisted or network-synced.** The save schema has
  a `flying` field and `.rdata` has `abilities.flying`, but the mapping to this byte was not
  established.
- **UNKNOWN: exact movement effects.** Only the branch at `0x1401362c5` (skip ground
  movement when flying) and a read at `0x1400bf792` are cited; collision, gravity and speed
  specifics were not traced.
- **UNKNOWN: behaviour with trailing arguments.** The handler never reads an argument; the
  3-byte compare would also match a longer token such as `/flyx`, and whether the dispatcher
  rejects trailing text upstream was not established.
- **UNKNOWN: multiplayer interaction.** `/fly` sends nothing, but a later server
  game-mode/abilities message could overwrite `[client+0xe6e1]`; not proven either way.
- **UNKNOWN: exact message that carries the mode byte at `[rsp+0x48f1]`** in `0x1402aa728`
  (strongly indicated to be the game-mode update, not proven by tag name).
