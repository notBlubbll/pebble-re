# `/r` (reply) slash command — Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes). SHA256 re-checked in this session with `Get-FileHash`:
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` — matches the
task target. The repo-root `Pebble.exe` is the older 2026121206 build and was not used.

Method: read-only static analysis (pefile + capstone + mingw `objdump -d` on the installed
1207 image). No Binary Ninja analysis was started (no bn server was listening on
8099/8098/8097), no client or service was attached to or restarted, and no binary, save,
asset or tracked file was modified. Addresses are image-base VAs (`0x140000000` base);
`.text` file offset = VA − `0x140000c00`; `.rdata` file offset = VA − `0x140002400`.

## Executive summary

`/r` exists in 2026121207. It is one of the 13 command names in the static multiplayer
command array A (descriptor index 7: pointer `0x14221831d`, length 2) and it is
dispatched by the client-side chat command parser: the 2-byte compare
`cmpw $0x722f,(%rdi)` at `0x140069468` matches `"/r"` and jumps to the reply handler at
`0x14006b370`. A separate 6-byte compare `"/rep" + "ly"` at `0x14006a05a` jumps to the
**same** handler, so `/reply` is an alias of `/r` at the handler level. The handler is
gated on the per-process capability byte `client+0x6211` (set by the `PBDMSG` v4 server
event according to existing research): when the gate is 0 it prints
`Private messages are unavailable on this server.` and does not send. When the gate is
set it resolves the last private-message peer from `client+0x5e98`, builds the message and
submits it through `0x1411a1a70` with the same internal tag `0x2f` that `/msg` uses. The
documented syntax is `/r <message>` (string `"Use /r <message> to answer "` at
`0x141f4382b`). All server-side delivery and the wire name of tag `0x2f` remain UNKNOWN.

## 1. Existence and registration

- Multiplayer/chat command array A, names blob `0x1422182f0`:
  `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`.
  Existing inventory: `command-inventory-1207.md:136`:
  > `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`

  Array A descriptor table starts at `0x142218348` (13 × 16-byte `(ptr,len)` pairs). Entry 7
  at `0x1422183b8` is `1d 83 21 42 01 00 00 00 02 00 00 00 00 00 00 00`
  → pointer `0x14221831d`, length 2, i.e. the slice `"/r"` (bytes `2f 72` at `0x14221831d`).
- Array A is consumed in code: `0x14118cffb  lea rdx,[rip+0x108b346]  # 0x142218348`
  `0x14118d002  mov r8d,0xd0` (208 bytes = 13 descriptors) followed by
  `0x14118d00b  call 0x141e7ed60` (copy), then
  `0x14118d036  lea rax,[rip+0x108b3db]  # 0x142218418` /
  `0x14118d044  movq $0x6,0xd8(%rbx)`. The structure being filled is not identified
  (UNKNOWN; it looks like a command registry/UI list, not the dispatcher itself).
- The built-in help table (78 entries, `command-inventory-1207.md:40-44`) contains no
  `/r` or `/reply` entry, so `/r` is undocumented in the in-client help list; its only
  user-visible text is the runtime usage string in section 5.

## 2. Syntax

- `/r <message>` is stated verbatim by the client string at `0x141f4382b`
  (file `0x1f4142b`): `\x1bUse /r <message> to answer \xc0\x01.` The `\xc0\x01` bytes are a
  format placeholder; the format argument at `0x14006c2e2` loads display function
  `0x140352370`, so the peer name is substituted there and the final text is
  `Use /r <message> to answer <player>.`
- `/reply <message>` is the same command: the parser compares six bytes at
  `0x14006a05a-0x14006a06b` (`"/rep"` xor `dword [rdi]`, `"ly"` xor `word [rdi+4]`).
- Related spellings in the same dispatcher: `/msg` (`0x14006951b cmpl $0x67736d2f,(%rdi)`)
  and `/message` (`0x140069618 movabs $0x6567617373656d2f`, `0x140069622 cmp %rax,(%rdi)`)
  both jump to `0x14006962b`. `/msg` is the command named in array A; `/message` is a
  longer alias.

## 3. Dispatch chain and `/reply` alias evidence

Command parsing happens in the large chat-input function `0x1400685e0` (existing
research gives its range as `0x1400685e0`-`0x140073d0d`,
`chat-portrait-trigger-1207.md:106-107`).

`/r` route (2-byte token, rbx = token length = 2):

```
0x140069404  75 34                    jne 0x14006943a          ; token does not start with '/'
0x14006943a  48 8d 43 fe              lea rax,[rbx-2]
0x14006943e  48 83 f8 0a              cmp rax,0xa
0x140069447  0f 87 b4 05 00 00        ja  0x140069a01
0x14006944d  48 8d 0d bc 25 eb 01     lea rcx,[rip+0x1eb25bc]   ; table 0x141f1ba10
0x140069454  48 63 04 81              movslq (%rcx,%rax,4),%rax
0x140069458  48 01 c8                 add %rcx,%rax
0x14006945b  ff e0                    jmp *%rax                 ; entry 0 -> 0x14006945d
0x14006945d  66 81 3f 2f 3f           cmpw $0x3f2f,(%rdi)        ; "/?"
0x140069462  0f 84 08 04 00 00        je  0x140069870
0x140069468  66 81 3f 2f 72           cmpw $0x722f,(%rdi)        ; "/r"
0x14006946d  0f 85 8e 05 00 00        jne 0x140069a01
0x140069473  e9 f8 1e 00 00           jmp 0x14006b370
```

This is the only `cmpw ... 0x722f` byte pattern in `.text` (raw scan of the 1207 image).

`/reply` route (6-byte token):

```
0x14006a041  b8 2f 72 65 61           mov $0x6165722f,%eax       ; "/rea"
0x14006a046  33 07                    xor (%rdi),%eax
0x14006a048  0f b7 4f 04              movzwl 0x4(%rdi),%ecx
0x14006a04c  81 f1 6c 6d 00 00        xor $0x6d6c,%ecx           ; "lm"
0x14006a052  09 c1                    or %ecx,%eax
0x14006a054  0f 84 d6 14 00 00        je  0x14006b530           ; /realm handler
0x14006a05a  b8 2f 72 65 70           mov $0x7065722f,%eax       ; "/rep"
0x14006a05f  33 07                    xor (%rdi),%eax
0x14006a061  0f b7 4f 04              movzwl 0x4(%rdi),%ecx
0x14006a065  81 f1 6c 79 00 00        xor $0x796c,%ecx           ; "ly"
0x14006a06b  09 c1                    or %ecx,%eax
0x14006a06d  0f 84 fd 12 00 00        je  0x14006b370           ; reply handler
```

The command inventory already records the literal: `command-inventory-1207.md:200`:
> `/realm` (`0x6923e`), `/reply` (`0x6945b`), `/visit` (`0x69474`),

**Alias conclusion:** both `/r` (`0x140069473 jmp 0x14006b370`) and `/reply`
(`0x14006a06d je 0x14006b370`) reach the identical handler address `0x14006b370`, so
`/reply` is an alias of `/r` (same handler, different parser literals). A second
`/reply` recognition site exists in a different function at `0x1411e39d5`
(`mov edx,0x7065722f ... xor $0x796c`; on match it jumps to `0x1411e3c4a`, which is
`xor eax,eax; ret`). That predicate's role is UNKNOWN; resolving it would need the
function's callers.

Reachability note (honest caveat): the 2-byte table at `0x14006944d` is entered from
three edges — `0x140069404` (only when the token's first byte is **not** `'/'`, which can
never satisfy the `"/r"` compare), and `0x140068f3b` / `0x140068f50` (taken when
`[client+0xee10] == 0` or `0x1411b0390(client+0x1a0)` returns false). The `/r` match is
therefore only possible through the `0x68f3b`/`0x68f50` edges. The meaning of
`client+0xee10` and of the `0x1411b0390` check is UNKNOWN; a runtime test (typing `/r`)
or resolving those two checks would close this.

## 4. Gates (branch addresses)

Inside the reply handler `0x14006b370`:

1. **Private-message capability latch, `client+0x6211`:**
   ```
   0x14006b441  80 be 11 62 00 00 00     cmpb $0x0,0x6211(%rsi)
   0x14006b448  0f 84 20 02 00 00        je  0x14006b66e
   ```
   `0x14006b66e` loads `0x141f437d1` with length `0x30` and calls the chat printer
   `0x14021c670`: `Private messages are unavailable on this server.`
   Existing research on the latch: `chat-portrait-trigger-1207.md:103`:
   > `| 0x1402acbcd | [app+0x6211]=1 | PBDMSG v4 |`

   and `chat-portrait-trigger-1207.md:106-107`:
   > `0x6211` is read only in the direct-message command handler (`0x14006962b`, `0x14006b441`,
   > inside `0x1400685e0`-`0x140073d0d`), which supports "latch = server has demonstrated this
   > message family".

   The same latch gates `/message`:
   ```
   0x14006962b  80 be 11 62 00 00 00     cmpb $0x0,0x6211(%rsi)
   0x140069632  0f 84 4d 21 00 00        je  0x14006b785
   ```
   `0x14006b785` prints the same 48-byte message (`0x141f437d1`, `r8d = 0x30`).
   The write side (`0x1402acbcd` sets it to 1 for the `PBDMSG` v4 record) is from the
   existing research, not re-verified in this task.
2. **Last-DM-peer field, `client+0x5e98`:**
   ```
   0x14006b44e  48 83 be 98 5e 00 00 ff  cmp qword [rsi+0x5e98],-1
   0x14006b456  0f 84 bd 0c 00 00        je  0x14006c119
   0x14006b45c  48 8d 96 98 5e 00 00     lea rdx,[rsi+0x5e98]
   0x14006b46b  e8 90 29 df 01           call 0x141e5de00
   ```
   `0x14006c119` loads `0x141f43801` with length `0x2a` and prints
   `No one has sent you a private message yet.` The data structure at `client+0x5e98`
   (and what `0x141e5de00` does with it) is UNKNOWN.
3. **Empty message text:**
   ```
   0x14006b48c  48 85 ff                 test %rdi,%rdi
   0x14006b48f  0f 84 40 0e 00 00        je  0x14006c2d5
   ```
   `0x14006c2d5` formats the `Use /r <message> to answer <peer>.` string and prints it.
4. For context, the `/visit` branch in the same `/realm`-`/reply` compare chain reads the
   mirror capability byte:
   `0x14006a08c 80 be c0 3b 00 00 00  cmpb $0x0,0x3bc0(%rsi)` (already researched in
   `mirror-bypass-1207.md:126`: `| 0x14006a08c | cmp byte [rsi+0x3bc0], 0 | read (/visit command) |`).

## 5. Messages it can emit

| text | VA / file offset | length | site |
|---|---|---|---|
| `Private messages are unavailable on this server.` | `0x141f437d1` / `0x1f413d1` | `0x30` (48) | `0x14006b66e` (from `/r`/`/reply` gate), `0x14006b785` (from `/message` gate) |
| `No one has sent you a private message yet.` | `0x141f43801` / `0x1f41401` | `0x2a` (42) | `0x14006c119` |
| `\x1bUse /r <message> to answer \xc0\x01.` | `0x141f4382b` / `0x1f4142b` | formatted | `0x14006c2d5` |
| `Use /msg <player> <message>.` | `0x141f4384b` / `0x1f4144b` | `0x1c` (28) | `0x14006c2a1` (from `/message` parse-failure path `0x140069648`) |
| `That command is unavailable in this session.` | `0x141f43762` / `0x1f41362` | `0x2c` (44) | default `0x140069a01` (`lea rdx,...; mov r8d,0x2c; call 0x14021c670`) |

The command inventory already grouped the first and last: `command-inventory-1207.md:237-239`:
> - `/msg`, `/r`: `Private messages are unavailable on this server.`
>   (`0x1f413d1`) and `That command is unavailable in this session.`
>   (`0x1f41359` region).

Note the exact start of `That command ...` is `0x1f41362`; `0x1f41359` is the start of the
preceding `"/msg "` fragment (`/msg \xc0\x01 \x00That command ...`).

## 6. Observable effects

- Happy path (latch set, peer known, message non-empty): the handler builds a payload and
  submits it:
  ```
  0x14006b50f  48 c7 84 24 80 00 00 00 2f 00 00 00  movq $0x2f,0x80(%rsp)
  0x14006b526  e8 45 65 13 01                        call 0x1411a1a70
  ```
  The same tag and submit call are used by `/msg` at `0x1400697e7`/`0x140069803`
  (`movq $0x2f,0x80(%rsp)`; `call 0x1411a1a70`), so `/r` sends the same kind of direct
  message as `/msg`, addressed to the last DM peer instead of a typed name. The payload is
  built with the chat style value `0xb4` (`0x14006b4b2 movq $0xb4,0x90(%rsp)`; same in
  `/msg` at `0x14006978c`).
- Error paths print the chat lines in section 5 through `0x14021c670`.
- No local echo of the sent message was found in the handler; whether the server echoes it
  back as `styled_chat` is server behaviour (UNKNOWN from the client image alone).

## 7. Unknowns

- **Wire name/encoding of internal tag `0x2f`** (the direct-message ClientMessage used by
  both `/msg` and `/r`). Resolve by tracing the serializer case for tag `0x2f` in the
  ClientMessage jump table at `0x142209e18` (index = tag − 3).
- **What `client+0x5e98` is** (last DM peer store?) and what `0x141e5de00` does.
  Resolve by tracing writers of `0x5e98` and the function's type usage.
- **Exact runtime reachability of the 2-byte `/r` arm**: depends on `client+0xee10` and
  `0x1411b0390(client+0x1a0)`. A live test (type `/r`) or decompiling those checks would
  settle it.
- **`/reply`'s second recognition site** at `0x1411e39d5` (predicate returning false at
  `0x1411e3c4a`): role unresolved.
- **Whether `[client+0x6211]` is exactly the `PBDMSG` v4 latch** is taken from existing
  research (`chat-portrait-trigger-1207.md:103,106`), not re-verified here.

## 8. Sources

- `.opencode-findings/command-inventory-1207.md` (sections 2, 4, 5)
- `.opencode-findings/chat-portrait-trigger-1207.md` (latch table, `0x6211` read sites)
- `.opencode-findings/mirror-bypass-1207.md` (`0x3bc0` read table)
- `docs/CHAT_RESEARCH.md` (chat capability context)
- Direct static analysis of the 1207 image in this session (pefile/capstone/objdump).
