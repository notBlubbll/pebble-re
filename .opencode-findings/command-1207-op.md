# `/op` and `/deop` - Pebble 1207 static documentation

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-computed with `Get-FileHash` in this session and matching the task hash).

Method: read-only static analysis of the installed 1207 image. No client or service was
attached to or restarted; no binary, save, asset or tracked file was modified. Code was
disassembled with capstone anchored at known instruction boundaries (jump/call targets),
`.rdata` strings and tables were read at file offsets, and PE section mapping was used for
VA/file conversions: `.text` VA = file offset + `0x140000c00`, `.rdata` VA = file offset +
`0x140002400`. Where a reference could not be proven, it is marked UNKNOWN.

## Executive summary

`/op` and `/deop` exist in 1207: both are entries of the multiplayer/chat command-name
array B (`/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`) and both appear in the
"Operator:" help block. They are operator-only. The client matches them locally in the
main command dispatcher (`/op` at `0x140068c2b`, `/deop` at `0x140068cb4`) only when the
operator flag `client+0x5ec8` is non-zero; that flag is written from the server's
`operator` message (`0x1402aa59a`). A matched command is turned into a queued record
(tag `0x49`, an owned String, and a bool that is true for `/op` and false for `/deop`) and
handed to `0x1411a1a70`, which applies further session, private-test-realm and permission
checks before queueing it at `client+0x32f0` (`0x1411a1b8e`). The visible results of an
operator change come back from the server as `operator` / `operator_changed` messages and
are rendered as `<name> is now an operator` / `<name> is no longer an operator`. The exact
wire message that carries the `/op` request, the accepted argument syntax, and the official
server's authorization rules are UNKNOWN (details in the last section).

## 1. Existence and syntax

### 1.1 Only two literal occurrences of `/op` in the image

A full-image ASCII scan finds `/op` only in the help-line blob and in the multiplayer
command-name run (all other hits are substrings of paths such as `optifine`/`opus`).

- `Pebble.exe@VA 0x142218418` (file `0x2216018`), array B string run:
  `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`
  - `/op` is at `VA 0x14221842a`, `/deop` at `VA 0x14221842d`.
- `Pebble.exe@VA 0x141f44f35` (file `0x1f42b35`), Operator help line (separator bytes are
  non-ASCII markers, shown as `§`):
  `Operator: /tp <player|home> § /gamemode <0|1|2> (2: spectator, unseen) § /op § /deop`

The same Operator line is already recorded in
`.opencode-findings/command-inventory-1207.md:214`:
`- \`Operator: /tp <player|home> · /gamemode <0|1|2> (2: spectator, unseen) · /op · /deop\``

### 1.2 Syntax

- The help line shows the bare forms `/op` and `/deop` (no arguments).
- The dispatcher does build a record containing an owned String for both commands
  (`0x140069234-0x140069291`), and when a parsed count is not exactly 1 it prints a
  usage template instead (`0x140069227 cmp rax, 1` / `0x14006922b jne 0x140069abc`).
  The template at `Pebble.exe@VA 0x141f437bf` (file `0x1f413bf`) is
  bytes `04 55 73 65 20 c0 0a 20 3c 70 6c 61 79 65 72 3e 2e` = `Use <marker><marker> <player>.`
  (non-ASCII style markers; the command token is substituted from `[rsp+0x358]`).
- `rax` is the token count returned by the whitespace tokenizer `0x1403cade0`
  (it repeatedly calls the splitter `0x1404364a0` and pushes `&str` tokens).
  Whether the token list includes the command itself is not established, so whether
  `/op <player>` is accepted or rejected is UNKNOWN. The String field of the queued
  record is copied from parsed token `[0]` (`0x140069234 mov rbp, [rax]` /
  `0x14006923f mov r12, [rax + 8]`), which is `/op` itself if the command is token 0.
- The comparisons are on exact lowercase bytes (`0x140068c2b movzx ecx, word ptr [rdi]`
  `xor ecx, 0x6f2f` = `/o`, `0x140068c38 xor edx, 0x70` = `p`). A lowercase pass over the
  chat input exists at `0x14018c6a0-0x14018c711` in the input handler, but it is not
  proven that it runs before this dispatcher; case sensitivity is therefore UNKNOWN
  (lowercase is the only proven form).

## 2. Local-vs-multiplayer routing

`/op` and `/deop` are not anonymous chat text: they are matched by the in-client command
dispatcher. The dispatcher is the same function that implements the built-in commands
(`0x14006a694` chain), and the operator block lives at `0x140068b9a-0x140068d20`.

- `Pebble.exe@0x140068c2b` matches `/op`:
  `movzx ecx, word ptr [rdi]` / `xor ecx, 0x6f2f` / `movzx edx, byte ptr [rdi + 2]` /
  `xor edx, 0x70` / `or dx, cx` / `je 0x140068ccd`.
- `Pebble.exe@0x140068cb4` matches `/deop`:
  `mov ecx, 0x6f65642f` (`/deo`) / `xor ecx, dword ptr [rdi]` / `movzx edx, byte ptr [rdi + 4]` /
  `xor edx, 0x70` (`p`) / `or edx, ecx` / `jne 0x140068d83`; on match `0x140068cca xor r9d, r9d`
  (r9b = 0) and `0x140068ccd`.
- `/op` keeps `r9b = 1` (`0x140068c1f mov r9b, 1` before the `/tp`/`/op`/`/gm` checks).

After matching, both reach `0x140069227`:

- `0x140069227 cmp rax, 1` / `0x14006922b jne 0x140069abc` (usage path)
- `0x140069231 mov r15d, r9d` (true for `/op`, false for `/deop`)
- `0x140069260 call 0x140909a70` then a `memcpy` (`0x140069291 call 0x141e7ed60`) build the
  owned String.
- `0x140069296 test r15b, r15b` / `je 0x140069cd0` (deop: `xor eax, eax`) else
  `0x14006929f-0x1400692b4` re-checks `/op` and `sete al`.
- `0x140069cd2 mov qword ptr [rsp + 0x88], rsi` / `0x140069cda mov [rsp + 0x90], r13` /
  `0x140069ce2 mov [rsp + 0x98], r12` / `0x140069cea mov byte ptr [rsp + 0xa0], al` /
  `0x140069cf1 mov qword ptr [rsp + 0x80], 0x49` (record tag 0x49) /
  `0x140069d08 call 0x1411a1a70`.

So the request is a structured record, not a plain `/op` chat line, at least in the client
code path. The local emulator, by contrast, models `/op` as chat text (section 5).

## 3. Gates

### 3.1 Operator gate in the dispatcher

`Pebble.exe@0x140068b9a` (rdx = client state, `[rsp+0x38]`):

```
0x140068b9a  movzx ecx, byte ptr [rdx + 0x5ec8]
0x140068ba1  cmp cl, 1
0x140068ba4  jne 0x140068bed
0x140068ba6  cmp byte ptr [rdx + 0x5eca], 0
0x140068bad  je 0x140068bed
...
0x140068bed  test cl, cl
0x140068bef  je 0x140068d83
```

- With `client+0x5ec8 == 0` the operator block is skipped entirely (`je 0x140068d83`), so
  `/op` and `/deop` are not dispatched.
- With `client+0x5ec8 == 1` and `client+0x5eca != 0`, lengths 3-9 are first routed through
  a jump table (`0x140068bbd lea rdx, [rip + 0x1eb2e1c]`; table at VA `0x141f1b9e0`);
  index 0 (length 3) points back to `0x140068c0f`, so `/op` still reaches the same check.
- `/op` itself only checks `0x5ec8 != 0`; `0x5eca` is not required for `/op`.

### 3.2 Private creative test realm branch

After a match, `0x140068ccd` checks whether the current realm is the private creative
test realm:

```
0x140068ce3  mov rcx, qword ptr [rsp + 0x38]
0x140068ce8  cmp qword ptr [rcx + 0x39e0], 0xf
0x140068cf0  jb 0x140068d1c
0x140068cf7  mov rcx, qword ptr [rcx + 0x39d8]
0x140068cfe  mov rdx, qword ptr [rip + 0x21b0103]
...
0x140068d16  je 0x14006934a
```

The 15-byte pattern at VA `0x142218e08` is `.creative-test:` (verified bytes
`2e 63 72 65 61 74 69 76 65 2d 74 65 73 74 3a`). The realm key (`client+0x39d8`,
length `client+0x39e0`) is compared against it and a match diverts to `0x14006934a`
(a separate test-realm handling path; its behaviour was not traced). This is a
test-realm gate, not a realm-ownership gate.

### 3.3 Second gate inside `0x1411a1a70`

Called with `rcx` = client state and `rdx` = the tag-0x49 record:

```
0x1411a1a79  cmp dword ptr [rcx + 0x33c0], -1
0x1411a1a82  cmp byte ptr [rcx + 0x5b96], 0
...
0x1411a1a9f  cmp qword ptr [rcx + 0x3108], 0
0x1411a1ab9  cmp rax, 0x30
0x1411a1abf  cmp rax, 0x45
...
0x1411a1ad8  cmp byte ptr [rcx + 0x5849], 0
0x1411a1b0e  movabs rax, 0x766974616572632e   ; ".creativ"
0x1411a1b18  movabs r8, 0x3a747365742d6576    ; "ve-test:"
```

- If `client+0x33c0 != -1` or `client+0x5b96 != 0`, the request is dropped into
  `0x1411a1a8b` -> `0x141118060` (a rejection/notice helper) and returns.
- If `client+0x3108 != 0`, only record tags 0x30 and 0x45 pass; tag 0x49 would be
  rejected. (Which session mode sets `0x3108` is UNKNOWN.)
- The `.creative-test:` realm string is compared again at `0x1411a1b0e-0x1411a1b39`.
- `client+0x5849` = `client+0x5ec9` is checked at `0x1411a1ad8`; when it is zero the
  code jumps to `0x1411a1b8e`.
- `0x1411a1b8e-0x1411a1bba` copies the 0x100-byte record into the `client+0x32f0`
  queue slot and calls `0x1408fdc00`.

### 3.4 Privilege state bytes and their writers

| field (client-relative) | evidence |
|---|---|
| `0x5ec8` operator flag | `Pebble.exe@0x1402aa59a mov byte ptr [rcx + 0x5ec8], al` in the server `operator` message handler; zeroed as a dword with `0x5ec9-0x5ecb` at `0x1411a353d` (`mov dword ptr [rsi + 0x5848], 0` relative to the `+0x680` subobject) |
| `0x5ec9` | `Pebble.exe@0x1402aa730 cmp bl, 2` / `0x1402aa738 sete byte ptr [rcx + 0x5ec9]` in the `operator_changed` handler; also cleared at `0x1402aa5f9` in the `operator` handler |
| `0x5eca` | `Pebble.exe@0x1402acb9e mov byte ptr [rax + 0x5eca], 1` next to the PBOPER handler |
| `0x5ecb` | `Pebble.exe@0x1402acbf3 mov byte ptr [rax + 0x5ecb], 1` (PBOPER marker handler), recorded in `.opencode-findings/creative-middle-click-server-options.md:135`: "`0x5ecb` | `!= 0` | `0x1402acbf4 mov byte [rax+0x5ecb], 0x1` | operator flag. The handler is entered from marker `0x50424f5045520006` = `PBOPER` + u16 6" |

The exact semantics of `0x5ec9`, `0x5eca` and `0x5ecb` (moderator/admin/test-grant?) are
only partially established. The help builder treats `0x5ec8 != 0` as "operator" and
`0x5eca == 1` (with `0x5ec8 == 1`) as "can kick/ban/unban".

### 3.5 Help-list gating

`Pebble.exe@0x14118cfc0` builds the available-command list used by the chat input
(called from `0x14018c5b4` and `0x14018caf8`; its result is compared against pending
entries at `0x14018c5d9-0x14018c5ea`):

```
0x14118d01e  cmp byte ptr [rdi + 0x3540], 0    ; client+0x3bc0 (mirror capability)
0x14118d05d  cmp byte ptr [rdi + 0x5848], 0    ; client+0x5ec8 (operator)
0x14118d064  je 0x14118d1bc
0x14118d0ac  lea rcx, [rip + 0x108b377]        ; "/op"
0x14118d0c1  lea rcx, [rip + 0x108b365]        ; "/deop"
0x14118d0df  cmp byte ptr [rdi + 0x5848], 1
0x14118d0ec  cmp byte ptr [rdi + 0x584a], 1    ; client+0x5eca
0x14118d162  cmp byte ptr [rdi + 0x31f8], 1    ; client+0x3878
```

`rdi` is the `+0x680` subobject of the client, so `0x5848` = client+`0x5ec8`,
`0x584a` = client+`0x5eca`, `0x3540` = client+`0x3bc0`, `0x31f8` = client+`0x3878`.
`/op` and `/deop` are appended only when `0x5ec8 != 0`; `/kick`, `/ban`, `/unban` need
`0x5ec8 == 1` and `0x5eca == 1`; `/time` and `/weather` need `0x3878 == 1`.

## 4. Observable effects

### 4.1 Client-side feedback for operator changes

The `operator_changed` handler (region `0x1402aa640-0x1402aa8a0`) selects the notice text:

- `Pebble.exe@0x141f451c7` (file `0x1f42dc7`): `is no longer an operator`
- `Pebble.exe@0x141f451df` (file `0x1f42ddf`): `is now an operator`
- `0x1402aa798 lea rax, [rip + 0x1c9aa28]` and `0x1402aa79f lea rcx, [rip + 0x1c9aa39]`
  then `0x1402aa7af mov edx, 0x12` (18 = length of `is now an operator`) /
  `0x1402aa7b4 cmovne rcx, rdx` select the message by the byte at `[rsp+0x48f1]`.
- Adjacent feedback literals in the same blob: `was kicked`, `is banned`,
  `is no longer banned` at `VA 0x141f451f8`, `0x141f45202`, `0x141f4520b`.

### 4.2 Server messages and protocol names

`docs/PROTOCOL.md:491` lists the server messages:
`watched_poses blast_wave pong error update_required operator operator_changed`

`docs/PROTOCOL.md:461-462` lists the client message names:
`enabled voice environment packet blast radius wearing cape ping nonce set_operator`
`op op_teleport set_game_mode mode moderate action seconds spy portal_stroke stroke`

The serde variant strings sit at `Pebble.exe@VA 0x14220faf0` (`set_operator`) and
`0x14220fafe` (`op_teleport`); the ServerMessage names are at `VA 0x142218...`
(`operator`, `operator_changed`). The `0x1f638e8` blob contains
`struct variant ServerMessage::Operator with 1 element` and
`struct variant ServerMessage::OperatorChanged with 2 elements`, i.e. `operator`
carries one field (the `op` bool) and `operator_changed` two fields.

### 4.3 What a user would see

- With operator status: `/op` and `/deop` appear in the Operator help block and are
  dispatched; the server's subsequent `operator`/`operator_changed` messages update
  `0x5ec8`/`0x5ec9` and print the "is now an operator" / "is no longer an operator"
  notices.
- Without operator status (`0x5ec8 == 0`): the operator block is skipped
  (`0x140068bef je 0x140068d83`); unmatched slash commands in a session reach the
  fallback `Pebble.exe@0x140069a01 lea rdx, [rip + 0x1ed9d5a]` -> VA `0x141f43759` =
  `That command is unavailable in this session.` (44 bytes, `mov r8d, 0x2c`).
  The exact fallthrough path from `/op` to that message was not followed end-to-end.

## 5. Local server emulator comparison (not official behaviour)

`_re/server.py:1213` handles `/op` as chat text server-side:

```
                    elif cmd == "op":
                        send(c, {"type": "operator", "op": is_admin(state)})
```

`_re/test_server_protocol.py:616` exercises it and asserts a non-admin stays
non-operator:

```
            other.send({"type": "chat", "text": "/op"})
            self.assertFalse(other.until("operator")["op"])
```

This shows the local emulator's model (chat `/op` -> server decides from `is_admin`), not
the official client's carrier. `docs/CHAT_RESEARCH.md:20` notes the caveat:
`The tested client intercepted slash commands locally; server-side` `/global`... `` are not established workarounds.

## 6. UNKNOWNs and what would resolve them

1. **Wire carrier of `/op`.** The queued record is `{tag: 0x49, String, bool}`. The serde
   field table shows `set_operator` immediately followed by its field `op` and then
   `op_teleport` (`docs/PROTOCOL.md:461-462`), which suggests `SetOperator` has only a
   bool field, not a String. Whether tag 0x49 is `SetOperator`, `moderate`, an internal
   command enum, or chat is UNKNOWN. Resolve by decompiling the ClientMessage
   serializer/enum or by a controlled local trace of `/op`.
2. **Argument syntax.** Is `/op <player>` accepted, and is bare `/op` valid? The record
   contains a String and the usage template is `Use <cmd> <player>.`, but the help line
   shows bare `/op` and the token index used for the String is not proven. Resolve with a
   decompilation of `0x1403cade0` (tokenizer) plus a controlled test against a server.
3. **Official server authorization.** The client only trusts the server-sent operator flag
   (`0x5ec8`). Whether the server additionally requires realm ownership, admin rights or
   a target player check is server-side and not observable statically from the client.
4. **Semantics of `0x5ec9`, `0x5eca`, `0x5ecb`.** Only partial mappings exist
   (`0x5ec9 = (action == 2)` from `operator_changed`, `0x5eca`/`0x5ecb` set by the PBOPER
   handler). Resolve by decompiling the PBOPER and OperatorChanged handlers.
5. **Case sensitivity** of `/op` input (exact lowercase bytes are compared).
6. **Single-player behaviour**: with `0x5ec8 == 0` the command falls through; whether the
   user sees the "unavailable in this session" message or something else is not traced.
7. **Behaviour of the test-realm path** at `0x14006934a`.
