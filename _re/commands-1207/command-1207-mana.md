# `/mana [n]` command verification - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 recomputed in this pass:
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (matches the brief).
Method: read-only static analysis of that exact image (PE section mapping via `_re/peoff.py`,
Capstone 5.0.7 disassembly of targeted VA ranges, imm32/byte-pattern scans, string reads).
No Binary Ninja analysis was started (no `bn` server was running - `http://127.0.0.1:8099` refused
the connection), nothing was attached to or restarted, and no file, save or tracked file was
modified. All VAs below are for the 1207 image; the repo-root `Pebble.exe` is the older 1206 build.

## Executive summary

- **`/mana` exists.** It is built-in help entry 36 (`/mana [n]` - "set your mana (2 = one star); no
  number fills it"), and the chat dispatcher has exactly one command-word arm for it:
  `0x14006a77b cmp dword ptr [r14], 0x616e616d` ("mana") -> `je 0x1400700c8`.
- **Syntax:** `/mana` optionally followed by one numeric word. The value is parsed as an integer
  (`0x1400282f0`), truncated to 32 bits (`0x14002850b mov edx, r8d`) and clamped into
  `[0, max_mana]` (`0x140348910`). No number, a non-numeric word, or no second word **fills the
  mana to its maximum**; a negative number gives **0**; an over-large number gives **max**.
- **Effect:** the handler writes `client+0xe680` (current mana) and prints a toast
  `§bMana §3{current} / §1{max}.` It does not touch anything else persistent.
- **Units:** 2 mana units = 1 star. The HUD divides the mana bar length by 2
  (`0x140050d8a shr ebx, 1`) and the UI pluralisation strings are "half a mana star",
  "1 mana star", "N mana stars".
- **Max mana** at the /mana site = `stat(client+0x6ea8)[+0x14] + client[0xede8] + 10`.
- **Routing:** `/mana` is a **purely local command**. Its arm lives in the local command chain
  selected by the word-length table at `0x141F1BA3C`; it is *not* in the realm/server command table
  at `0x141F1BA10`, and it is not in the 23-name multiplayer command arrays. The handler makes no
  network send call.
- **Gates:** none inside the handler or the dispatch arm - no privilege, gamemode, realm, mirror or
  operator check. The only limit is the numeric clamp to max mana. Session-level dispatch branches
  (realm key `client+0x39c8`, connection flag `client+0xee10`, owner/test-realm checks) decide
  *whether the local chain runs at all*; see section 5.
- **Unknowns:** exact meaning of the stat at `client+0x6ea8` (`+0x14`); what `client+0xede8` is fed
  from (it is capped at 10 and is one of several bonus-stat fields); whether a mana change
  persists to PlayerSave or syncs to a server; and whether a normal connected realm ever reaches the
  local chain for `/mana` (static control flow says no - see 5.3).

## 1. Existence and syntax (verified)

### 1.1 Help entry

The help table at VA `0x141f394b0` (file `0x1f370b0`, 78 `(ptr,len)` pairs) has entry 36 at row
`0x141f39930` (file `0x1f37530`). Read back from the binary:

- syntax VA `0x141f38940` (file `0x1f36540`, len 9): `/mana [n]`
- description VA `0x141f38949` (file `0x1f36549`, len 48): `set your mana (2 = one star); no number fills it`

This matches the pre-existing inventory, `.opencode-findings/command-inventory-1207.md:82`:

> `36 /mana [n]                                            - set your mana (2 = one star); no number fills it`

Neighbouring entries read from the same table: entry 35 `/bonus [hearts] [stars]`, entry 37
`/pickup <heart|star> [n]` (`0x141f38979 b'/pickup <heart|star> [n]'`).

### 1.2 Dispatch arm

The chat dispatcher function starts at `0x1400685e0`. For input that reaches the local-command
dispatch, the first word is normalised and indexed **by its length** through a relative jump table
at `0x141F1BA3C`:

```
0x140069fe2  mov      r13, qword ptr [rsp + 0x408]
0x140069fea  lea      rax, [r13 - 1]
0x140069fee  cmp      rax, 0xb
0x140069ff2  ja       0x14006b039
0x14006a000  mov      r14, qword ptr [rsp + 0x400]
0x14006a008  lea      rcx, [rip + 0x1eb1a2d]      ; table base 0x141F1BA3C
0x14006a00f  movsxd   rax, dword ptr [rcx + rax*4]
0x14006a013  add      rax, rcx
0x14006a016  jmp      rax
```

Table entry for len 4 (`index 3`) is `0x14006a694`, which begins the 4-letter command chain
(`cmp dword ptr [r14], 0x706c6568` = "help" at `0x14006a694`). Inside that chain:

```
0x14006a76e  cmp      dword ptr [r14], 0x6c616568   ; "heal"
0x14006a775  je       0x14006fe97
0x14006a77b  cmp      dword ptr [r14], 0x616e616d   ; "mana"
0x14006a782  je       0x1400700c8
```

Exact bytes at `0x14006a77b`:

> `41 81 3e 6d 61 6e 61 0f 84 40 59 00 00` = `cmp dword ptr [r14], 0x616e616d` + `je 0x1400700c8`

Because the chain is only entered for 4-byte first words, the dword compare is an exact match on
`mana`; longer words such as `manax` are routed by their own length entry and never reach this arm.
A `'/man'` (with slash) immediate does not exist anywhere in `.text` (byte scan for `2f 6d 61 6e`
returned 0 hits), i.e. this after-slash compare is the only command-word match for mana.
`/mana` is case-insensitive in the realm path because the input is ASCII-lowercased there (inlined
fold loop `0x140068a40-0x140068a73`); in the table2 path the first word is passed through a
string-normalising function `0x141e59b20` whose exact transform was not proven (the same SIMD
lowercase idiom appears in it - lowercase is strongly indicated, not proven).

The pre-existing inventory already located the immediate: `.opencode-findings/command-inventory-1207.md:181`

> `heal, mana, frog, bugs, skel, bomb, fire, burn, look, book, anim(s), fill, shop,`

## 2. Handler `0x1400700c8` (verified - full body)

```
0x1400700c8  mov      rax, qword ptr [rsp + 0x38]        ; rax = client state
0x1400700cd  lea      rdx, [rax + 0x6ea8]                ; player-stat sub-object
0x1400700d4  lea      rcx, [rsp + 0x80]                  ; out struct (0x38 bytes)
0x1400700dc  call     0x1411de0e0                       ; fill stats out-struct
0x1400700e1  mov      eax, dword ptr [rsp + 0x94]        ; out+0x14 = mana stat
0x1400700e8  mov      rcx, qword ptr [rsp + 0x38]
0x1400700ed  mov      ecx, dword ptr [rcx + 0xede8]      ; mana capacity bonus
0x1400700f3  lea      ebx, [rax + rcx]
0x1400700f6  add      ebx, 0xa                          ; ebx = max mana
0x1400700f9  mov      dword ptr [rsp + 0x290], ebx
0x140070100  mov      ecx, ebx
0x140070102  cmp      qword ptr [rsp + 0x40], 0          ; any argument words?
0x140070108  je       0x140070123
0x14007010a  mov      rax, qword ptr [rsp + 0x50]        ; parsed word array
0x14007010f  mov      rcx, qword ptr [rax + 0x10]        ; word 1 ptr
0x140070113  mov      rdx, qword ptr [rax + 0x18]        ; word 1 len
0x140070117  call     0x1400282f0                       ; integer parse
0x14007011c  mov      ecx, edx
0x14007011e  test     al, 1
0x140070120  cmove    ecx, ebx                          ; parse failed -> use max
0x140070123  mov      edx, ebx
0x140070125  call     0x140348910                       ; clamp(ecx, ebx)
0x14007012a  mov      rdx, qword ptr [rsp + 0x38]
0x14007012f  lea      rcx, [rdx + 0xe680]
0x140070136  mov      dword ptr [rdx + 0xe680], eax      ; <-- the only persistent write
0x14007013c  mov      qword ptr [rsp + 0x80], rcx        ; fmt arg 1 = &client[0xe680]
0x140070144  lea      rax, [rip + 0x1e086e5]            ; Display formatter fn
0x14007014b  mov      qword ptr [rsp + 0x88], rax
0x140070153  lea      rcx, [rsp + 0x290]
0x14007015b  mov      qword ptr [rsp + 0x90], rcx        ; fmt arg 2 = &max
0x140070163  mov      qword ptr [rsp + 0x98], rax
0x14007016b  lea      rdx, [rip + 0x1ec7256]            ; template 0x141F373C8
0x140070172  lea      rcx, [rsp + 0x1c0]
0x14007017a  lea      r8, [rsp + 0x80]
0x140070182  call     0x141e5d5e0                       ; format
0x140070187  mov      rbx, qword ptr [rsp + 0x1c0]
0x14007018f  mov      r14, qword ptr [rsp + 0x1c8]
0x140070197  mov      r8, qword ptr [rsp + 0x1d0]
0x14007019f  mov      rcx, qword ptr [rsp + 0x38]
0x1400701a4  mov      rdx, r14
0x1400701a7  call     0x14021c670                       ; toast
0x1400701ac  jmp      0x14006b08f                       ; common arm exit
```

The five call targets and their roles:

- `0x1411de0e0` - fills a 0x38-byte stat struct from `client+0x6ea8` (the `+0x14` dword is the mana
  term). Its exact stat meaning is **UNKNOWN**.
- `0x1400282f0` - signed decimal integer parser. Its return convention is explicit at its tail:
  ```
  0x1400284ff  mov      eax, r8d
  0x140028502  not      eax
  0x140028504  and      eax, 1        ; al = 1 on success
  0x140028507  shr      r8, 0x20
  0x14002850b  mov      edx, r8d      ; parsed value, truncated to 32 bits
  0x14002850e  ret
  ```
- `0x140348910` - clamp helper:
  ```
  0x140348914  test     edx, edx
  0x140348916  js       0x140348929      ; negative target -> panic path
  0x140348918  cmp      ecx, edx
  0x14034891a  cmovb    edx, ecx         ; edx = min(ecx, edx) unsigned
  0x14034891d  xor      eax, eax
  0x14034891f  test     ecx, ecx
  0x140348921  cmovns   eax, edx         ; ecx < 0 -> result 0
  ```
  Called as `clamp(requested, max)` because `edx = ebx (max)` and `ecx = requested` at
  `0x140070123-0x140070125`.
- `0x141e5d5e0` - formats the toast text (template below).
- `0x14021c670` - the standard chat toast used by every command arm.

### 2.1 Behaviour matrix (from the code above)

| input | result stored in `client+0xe680` |
|---|---|
| `/mana` (no second word) | max mana (fill) |
| `/mana 7` | 7 (or max if max < 7) |
| `/mana 0` | 0 |
| `/mana -3` | 0 (`ecx < 0` -> `eax = 0`) |
| `/mana abc` | max mana (parse fails -> `cmove ecx, ebx`) |
| `/mana 4294967297` | 1 (i64 parsed, low 32 bits kept by `mov edx, r8d`) - static inference |
| `/mana 5 6` | 5 (only word 1 is read at `0x14007010f-0x140070113`; extra words ignored) - static inference |

No error message exists for bad input: a scan of all printable strings containing `mana` found no
`Usage: /mana` or error literal; the only `/mana` text in the image is the help entry.

## 3. On-screen text and units

Toast template at `0x141F373C8` (raw bytes
`08 c2 a7 62 4d 61 6e 61 20 c0 03 20 2f 20 c0 01 2e 00`):

> `§bMana §3{current} / §1{max}.`

(the `0xC2 0xA7` bytes are the `§` marker; `0x08`, `0xC0 0x03`, `0xC0 0x01` are the colour/style
bytes that the project writes as `§b`, `§3`, `§1`). The two Display arguments are
`&client[0xe680]` and `&max` (`0x14007013c-0x140070163`).

Two mana units per star is proven independently in the HUD and the UI strings:

- HUD function referencing `ui/hud_mana` (`0x141F353E0`, xrefs `0x140050df1`, `0x140050e3a`):
  ```
  0x140050d57  mov      ecx, dword ptr [r12 + 0xede8]
  0x140050d65  lea      ebx, [rdx + rcx + 0xb]
  0x140050d7c  mov      ebp, dword ptr [r12 + 0xe680]
  0x140050d8a  shr      ebx, 1                 ; star slots = (max + 1) / 2
  ```
- UI pluralisation table at file offset `0x22038d0`: `half a mana star`, `1 mana star`,
  ` mana stars`, `.5 mana stars`.

`client+0xe680` is current mana, corroborated by the star-pickup routine (`0x1400c98c0` region):

```
0x1400c9929  mov      eax, dword ptr [rdi + 0xede8]
0x1400c992f  cmp      eax, 9
0x1400c9932  jle      0x1400c9a1d
...
0x1400c9a1d  cmp      eax, 8
0x1400c9a20  mov      ecx, 8
0x1400c9a25  cmovl    ecx, eax
0x1400c9a28  add      ecx, 2
0x1400c9a2b  mov      dword ptr [rdi + 0xede8], ecx   ; capacity bonus +2, capped at 10
0x1400c9a31  mov      ebx, dword ptr [rdi + 0xe680]
...
0x1400c9a57  add      eax, 0xa
0x1400c9a5a  add      ebx, 2
0x1400c9a5d  cmp      ebx, eax
0x1400c9a5f  cmovge   ebx, eax
0x1400c9a62  mov      dword ptr [rdi + 0xe680], ebx
```

and by a spell/ability cost path that subtracts 2 per cast (`0x1401d40b4 add edx, -2`;
`0x1401d40b7 mov dword ptr [rcx + 0xe680], edx`).

## 4. Gates

### 4.1 Inside the /mana path: none

The full handler body (section 2) accesses only `client+0x6ea8`, `client+0xede8` and
`client+0xe680`. It reads no privilege byte (`0x3790`, `0x3791`, `0x3793`), no gamemode, no mirror
capability (`0x3bc0`) or mirror item (`0x1f4`), no realm key and no connection flag. Between the
table jump and the arm compare there are only dword compares - no conditional gate guards
`/mana` specifically. The value is clamped (`0x140348910`), never rejected.

### 4.2 Session-level branches in front of the local chain

These decide whether the local chain (and therefore `/mana`) runs, but they are not
`/mana`-specific:

- `0x14006880a cmp dword ptr [rsi + 0x39c8], -1` -> `0x140068811 je 0x140069e7e`: when the realm/
  session key field is `-1` (None), input goes directly to the word parser (`0x140069f46`,
  `0x140069fad`) and then the table2 chain. The same `-1` idiom is used for realm keys all over
  `.text` (273 disp32 hits; e.g. `0x140032197 cmp r14, -1`). Which key `0x39c8` is exactly is
  **UNKNOWN**.
- `0x140068f34 cmp byte ptr [rax + 0xee10], 0` / `0x140068f3b je 0x14006943a`: connection flag
  (`0xee10` is described as the connection check in
  `.opencode-findings/command-1207-test.md:35` - "This arm is dispatched **before** the generic
  command path's `0xee10`/connection checks at `0x140068f2f`").
- `0x140068f49 call 0x1411b0390` / `0x140068f50 je 0x14006943a`: in a connected session this
  helper returns true only in the owner/test-realm state - it checks
  `0x1411b0399 cmp byte ptr [rcx + 0x3110], 1` (rcx = `client+0x680`, so this is the owner byte
  `client+0x3790`), plus `0x3791 == 0`, `0x3793 == 0` and several realm-id fields `== -1`.
- In the connected branch, `0x1400693dd-0x1400693e6` calls the server-command permission helper
  `0x1411e3780`; `0x1400693eb test al, al` / `0x1400693f2 je 0x140069478` prints
  `That command is unavailable in the connected test realm. /test returns you to your previous realm.`
  (`0x141F439E3`). `0x1411e3780` starts `0x1411e3780 mov al, 1` and its default path is
  `0x1411e3ae3 ret` - unmatched commands such as `/mana` keep `al = 1`, i.e. they are not blocked
  there.

## 5. Local vs multiplayer routing

### 5.1 Two command tables (verified)

- `0x141F1BA10` (used at `0x14006944d`, the path taken at `0x14006943a`): realm/server-style
  command names matched with the slash (`/help`, `/home`, `/list`, `/mute`, `/tp`, `/op`, `/gm`,
  `/friend`, `/unmute`, ... - 5-letter chain at `0x1400694bd`:
  `0x1400694bd mov eax, 0x6c65682f` ("/hel")). **No `/mana` entry.**
- `0x141F1BA3C` (used at `0x14006a008`, the path reached from `0x140069e7e` and after the
  connected-branch checks): command words without the slash (`help`, `time`, `give`, `loot`,
  `mana`, ...). **`/mana` lives here.**

### 5.2 No multiplayer routing (verified)

- The 23-name multiplayer command arrays do not contain `mana` (inventory section 2:
  `.opencode-findings/command-inventory-1207.md:136-142`, union `help, leaderboard, friends, home,
  list, realm, msg, r, tpa, tpaccept, mute, unmute, clearchat, visit, tp, gamemode, op, deop, kick,
  ban, unban, time, weather`).
- The /mana handler contains no call to the network send function `0x1411a1a70` (direct-call scan:
  the dispatcher's send sites are `0x140069803`, `0x140069baa`, `0x140069c4d`, `0x140069d08`,
  `0x14006b526`, `0x140070498` - none is in the /mana arm `0x1400700c8-0x1400701ac`).
- There is exactly one `/mana` command-word compare in the image (`0x14006a77b`); no server-side
  copy exists in the client.

### 5.3 Which sessions reach it (static control flow; runtime UNKNOWN)

- Not in a realm (`client+0x39c8 == -1`, branch `0x140068811`): parser -> table2 -> `/mana` arm.
- Connected owner test realm (`0x1411b0390` true, `0x140068f50`): permission helper ->
  parser `0x140069fad` -> table2 -> `/mana` arm.
- Realm present and the `0x1411b0390` checks fail (normal realm, or realm not connected):
  `0x14006943a` -> table1, which has no `/mana` entry, so the input falls to the unknown-command
  path `0x140069a01`. Whether that is what a real user sees is **UNKNOWN** without running the
  client; it is the static control flow.

## 6. Related findings (adjacent, verified)

- `/pickup` accepts `mana` as a synonym for `star`. In the pickup arm (reached at `0x14006ca4f`
  for a 4-letter kind) the code checks `star` and then `mana`:
  ```
  0x14006dfb4  cmp      dword ptr [rax], 0x72617473   ; "star"
  0x14006dfba  je       0x14006dfc8
  0x14006dfbc  cmp      dword ptr [rax], 0x616e616d   ; "mana"
  0x14006dfc2  jne      0x14006c2c8
  ```
  with the usage string at `0x141F373DA`: `§cUsage: /pickup <heart|star> [n]\n§7Extra: ...`.
- `/crystal <heart|mana>` (help entry 34) and `/bonus [hearts] [stars]` (entry 35) are the other
  mana-related commands; their handlers were not analysed here.
- The `mana` imm32 occurrences at `0x1410ba0d3`, `0x14095b5a5`, `0x140a05baa`, `0x1411db549`,
  `0x141226ecf` are in item/effect-name matching code (near `_of_mana`, `mana_regen` strings), not
  command dispatch.
- One imm32 occurrence at `0x14006d731`/`0x14006d733` (`cmp dword ptr [rax], 0x616e616d`) was
  found in the dispatcher but its instruction alignment and owning command could not be
  established - **UNKNOWN** (possibly another subcommand word match).

## 7. Remaining unknowns

1. Meaning of `stat(client+0x6ea8)[+0x14]` - the first term of max mana. Resolve by decompiling
   `0x1411de0e0` with proper types (Binary Ninja) or by watching the value with different equipment.
2. Source/meaning of `client+0xede8` (capacity bonus, capped at 10) and `client+0xede4`
   (capped at 20). Resolve by tracing their writers (`0x1400c9a2b`, `0x14006de95-0x14006de9c`,
   `0x1400c9a09`, `0x140200e1c`, ...) and reading the save schema (`bonus_health`/`bonus_mana` in
   `PlayerSave`, `.opencode-findings/character-data.md:83`).
3. Whether a mana change is saved (PlayerSave has `health mana ...`, and
   `.opencode-findings/character-data.md:83` lists `healthmanaflying...`) or synced to a server.
   Resolve with a disposable session + save inspection (not done here).
4. Whether `/mana` is reachable in a normal connected realm - static flow says the realm path uses
   table1 without `/mana` (section 5.3), but this was not tested at runtime.
5. Exact identity of `client+0x39c8` and the meaning of the `0x1411b0390` state checks.
6. `/mana 5 6` multi-word behaviour is inferred from the argument layout, not tested.

## 8. Prior research status

| prior claim | status |
|---|---|
| `/mana [n]` is help entry 36 with that description (`.opencode-findings/command-inventory-1207.md:82`) | **confirmed** (table row `0x141f39930`, strings `0x141f38940`/`0x141f38949`) |
| `mana` is one of the dispatcher immediates (`.opencode-findings/command-inventory-1207.md:181`) | **confirmed** at `0x14006a77b`, and it is the only `/mana` command compare in `.text` |
| `/mana` was "not yet launched" for per-command research (`.opencode-findings/command-dispatch-1207.md:84`) | **now covered** by this report |
| second immediate chain (`seed, pork, jump, coin, gold, book, mana, star, ...`) might be a sub-command or item-name match (`.opencode-findings/command-inventory-1207.md:207`) | **item/effect-name matching**, not command dispatch (manas there are compared against `[rsi]`/`[rcx]`/`[rdx]` name buffers near item-name strings) |

No player data, credentials or private captures were read for this report.
