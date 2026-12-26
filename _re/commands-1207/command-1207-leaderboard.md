# /leaderboard in Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The `Pebble.exe` in the repo root is the older 2026121206 build
(`_re/FINDINGS.md:3-7`: "The findings and addresses below refer to the **previous** executable ...
Do not apply old addresses to the current binary without revalidation.").

Method: read-only static analysis of the 1207 image only - raw byte/string inspection,
PE section/`.pdata` parsing, `objdump` disassembly of targeted ranges, and a mechanical
scan of every RIP-relative `lea`/`call` in `.text` for references to the leaderboard
strings and tables. No Binary Ninja session was started (none was running), no client or
service was attached or restarted, and no binary, save, asset or tracked file was modified.
Addresses are `file offset / VA` for the 1207 image (`.rdata`: file = VA - 0x140002400;
`.text`: file = VA - 0x140000C00).

## Executive summary

- `/leaderboard [worth|kills|bounty] [week|all]` exists in 1207 as help-table entry 74
  (row 148) and as entry 1 of the 13-name multiplayer command table A. The local chat
  dispatcher matches the 12-byte literal `/leaderboard` inline and opens **menu id 20**
  (`0x14`) through `0x1401C2440`; the arm performs **no** privilege, gamemode, realm or
  magic-mirror check.
- The `/commands` help block prints the `/leaderboard` line **unconditionally**, in the same
  paragraph where the `/visit` line *is* gated on `client+0x3bc0` and the `Owner:` line on
  `client+0x3790`. The adjacency of the `/home` mirror error to that paragraph is pool
  layout only - it is **not** a mirror gate on `/leaderboard` (correcting a naive reading of
  `friend-system-1207.md:135`).
- The multiplayer command table A (13 names incl. `/leaderboard`) is copied unconditionally
  by the allow-list builder `0x14118CFC0`; only `/visit`, `/tp`, `/gamemode`, `/op`,
  `/deop` are appended conditionally.
- The leaderboard menu (function `0x1402CA020`-`0x1402CBA7B`) renders tabs **Weekly** /
  **All time**, metric labels **Coins on hand**, **Gained this season**, **Heads taken**,
  **Biggest bounty on their head**, **Dimensions discovered**, a **Worlds found** button,
  a `Season ... ends in ... day` line, and the states `Asking the server...`,
  `This server keeps no leaderboard yet`, `No scores yet`, `(you).`.
- Wire schema in 1207 is unchanged from `auction-leaderboard-schema.md` §Leaderboard:
  `ServerMessage::Leaderboard { rows }`, `LeaderboardRow { id, name, online, standing, look }`,
  `Standing { worth, worlds }` - re-verified here at 1207 addresses.
- The `ClientMessage::leaderboard` serde tag string exists, but **no** qword pointer or
  RIP-relative `lea` to it exists in the whole image: static evidence that this client never
  serializes that request. How the menu obtains rows is **UNKNOWN**.
- The `lb` short alias does **not** open the leaderboard menu: it dispatches with selector 0
  into `0x14013E7F0`, the same parser `ah` reaches with selector 1. Its command family is
  **UNKNOWN**.

## 1. Existence and syntax

### 1.1 Built-in help table, entry 74 (authoritative local syntax)

Help descriptor table at file `0x1F370B0` / VA `0x141F394B0` (78 pairs of `(ptr,len)`).
Entry 74 = rows 148/149:

```
table@0x1f370b0 row 148: ptr=0x141F3937D len=44 text='/leaderboard [worth|kills|bounty] [week|all]'
table@0x1f370b0 row 149: ptr=0x141F393A9 len=55 text='the richest, the most heads taken, the biggest bounties'
```

The second client flavour's byte-identical copy of strings+table (per
`command-inventory-1207.md:19-21`) resolves the same entry:

```
second help table row 148 @0x2156F30: ptr=0x1421588B7 len=44 text='/leaderboard [worth|kills|bounty] [week|all]'
second help table row 149 @0x2156F40: ptr=0x1421588E3 len=55 text='the richest, the most heads taken, the biggest bounties'
```

Cross-reference: `command-inventory-1207.md:120`
`74 /leaderboard [worth|kills|bounty] [week|all]          - the richest, the most heads taken, the biggest bounties`.

No separate usage string (`Usage: /leaderboard ...`) exists: the only occurrences of the
word `leaderboard` in the image are at file `0x1F36F7E`, `0x1F414B3` (help block),
`0x1F41A8D` (menu), `0x1F45D63` (menu labels), `0x21564B8` (second flavour help copy),
`0x220D5B5` (serde tag run) and `0x2215EF6` (table A run).

### 1.2 Multiplayer command table A

Table A descriptor at file `0x2215F48` / VA `0x142218348`, 13 entries of `(ptr,len)`:

```
A[1] @0x2215F58: ptr=0x1422182F5 len=12 text='/leaderboard'
```

(Entry 0 is `/help` at `0x1422182F0` len 5; entry 2 `/friends`.) This matches
`command-inventory-1207.md:136`
`` `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat` ``.

## 2. Local vs multiplayer routing

### 2.1 Local dispatch arm (opens the leaderboard menu)

Chat dispatcher function `0x1400685E0` (bounds from `.pdata`:
`begin RVA 0x685E0` ... `end RVA 0x73D0D`; same function as in `home-command-1207.md:33`
"Chat dispatcher function, `Pebble.exe+0x1400685e0`"). The `/leaderboard` literal is
compared inline:

```
   1400699e5:	movabs $0x6272656461656c2f,%rax
   1400699ef:	xor    (%rdi),%rax
   1400699f2:	mov    0x8(%rdi),%ecx
   1400699f5:	xor    $0x6472616f,%rcx
   1400699fc:	or     %rax,%rcx
   1400699ff:	je     0x140069a4b
```

`0x6272656461656c2f` = bytes `/leaderb`, `0x6472616f` = `oard` - the full 12-byte name.
The arm:

```
   140069a4b:	movl   $0x14,0x80(%rsp)          ; menu id 20
   140069a56:	lea    0x80(%rsp),%rdx
   140069a5e:	mov    %rsi,%rcx                ; client
   140069a61:	mov    $0x1,%r8b
   140069a64:	call   0x1401c2440            ; open menu
```

Compare the neighbouring `/auctions` arm, which passes an extra byte:

```
   140069a6e:	movb   $0x1,0x84(%rsp)
   140069a76:	movl   $0x11,0x80(%rsp)          ; menu id 17
```

So `/leaderboard` opens menu id `0x14` with `r8b = 1`; `/auctions` opens id `0x11` with an
additional flag byte.

### 2.2 Multiplayer allow-list

Function `0x14118CFC0` builds a `Vec<&str>` of chat command names. It copies all 13 table A
entries unconditionally, then appends more by capability:

```
   14118cfed:	movq   $0xd,0x28(%rsp)
   14118cffb:	lea    0x108b346(%rip),%rdx        # 0x142218348
   14118d002:	mov    $0xd0,%r8d                    ; 13 * 16 bytes
   14118d00b:	call   0x141e7ed60
   ...
   14118d01e:	cmpb   $0x0,0x3540(%rdi)
   14118d025:	je     0x14118d05d
   ...
   14118d05d:	cmpb   $0x0,0x5848(%rdi)
```

- `client+0x3540 != 0` appends `/visit` (`0x142218418`, len 6).
- `client+0x5848 != 0` appends `/tp`, `/gamemode`, `/op`, `/deop`
  (`0x14221841e` len 3, `0x142218421` len 9, `0x14221842a` len 3, `0x14221842d` len 5).
- `/leaderboard` needs **no** flag: it is in the always-copied 13.

## 3. Gates

### 3.1 No client-side gate on the command arm

The arm at `0x1400699E5`-`0x140069A69` contains only the literal compare, the menu-id store
and the call. No read of `client+0x3790` (owner/test), `client+0x3bc0` (mirror capability),
`client+0x3bc8` (realm key), gamemode, or any connection flag occurs in it.

### 3.2 The `/commands` help block - what is and is not gated

Reached when the input is `/commands` (`0x14006980d`: `movabs $0x646e616d6d6f632f` = `/command`,
`xor $0x73` = `s`). It prints:

```
   140069870:	lea    0x1eda03b(%rip),%rdx        # 0x141f438b2
   140069877:	mov    $0x2d,%r8d                    ; 45 bytes: "/leaderboard · /auction · /friends · /list"
   140069880:	call   0x14021c670
   ...
   1400698ac:	lea    0x1eda02c(%rip),%rdx        # 0x141f438df
   1400698b3:	mov    $0x2b,%r8d                    ; 43 bytes: " /realm [name] · /tpa <player> · /tpaccept"
   1400698b9:	call   0x14021c670
   ...
   1400698e5:	cmpb   $0x0,0x3bc0(%rcx)             ; mirror capability
   1400698ec:	je     0x140069927
   1400698ee:	lea    0x1eda015(%rip),%rdx        # 0x141f4390a
   1400698f5:	mov    $0x3b,%r8d                    ; 59 bytes: "/visit <friend> opens their Home even when they're offline."
   ...
   140069927:	lea    0x1eda017(%rip),%rdx        # 0x141f43945
   14006992e:	mov    $0x35,%r8d                    ; 53 bytes: "/msg <player> <message> · /r <message> · /clearchat"
   ...
   140069960:	lea    0x1eda013(%rip),%rdx        # 0x141f4397a
   140069967:	mov    $0x13,%r8d                    ; 19 bytes: "Magic Mirror: /home"
   ...
   140069999:	cmpb   $0x0,0x3790(%rcx)             ; owner/test flag
   1400699a0:	je     0x1400699db
   1400699a2:	lea    0x1ed9fe4(%rip),%rdx        # 0x141f4398d
   1400699a9:	mov    $0x56,%r8d                    ; 86 bytes: "Owner: /test switches between your private creative test world and your current realm."
```

Conclusion: `/leaderboard` appears in an **unconditional** help line
(`0x140069870`/`0x1400698AC`); only `/visit` (mirror, `0x3bc0`) and the `Owner:` line
(`0x3790`) are gated. `friend-system-1207.md:135` quotes the same pool run
(`mirror./leaderboard · /auction · /friends · /list/realm [name] · /tpa <player> · /tpaccept/visit <friend> opens their Home even when they're offline./msg <...`)
next to `You can't use /home here unless you have a magic mirror.`; that adjacency is
`.rdata` layout, not a shared condition - the `/home` error (59 bytes at `0x141F43877`) ends
exactly where the leaderboard line begins (`0x141F438B2`).

### 3.3 Server-side state gate in the menu

The menu draw function (`0x1402CA020`-`0x1402CBA7B`, bounds from `.pdata`) branches on a
client field `+0x5DC0`:

```
   1402ca533:	cmpq   $0xffffffffffffffff,0x5dc0(%rdi)
   1402ca53b:	je     0x1402ca650
   ...
   1402ca641:	lea    0x1c79830(%rip),%r8        # 0x141f43e78   ; "This server keeps no leaderboard yet" (0x24)
   ...
   1402ca6be:	lea    0x1c79839(%rip),%r8        # 0x141f43efe   ; "Asking the server..." (0x14)
```

and on the row count at `+0x5DD0`:

```
   1402ca559:	mov    0x5dd0(%rdi),%rbp
   1402ca568:	test   %rbp,%rbp
   1402ca56b:	je     0x1402ca741
   ...
   1402ca7b4:	lea    0x1c79736(%rip),%r8        # 0x141f43ef1   ; "No scores yet" (0xd)
```

The exact semantics of `+0x5DC0 == -1` vs not is **UNKNOWN** (the strings show one branch is
the "asking" state and the other the "server keeps no leaderboard" state, but which is which
depends on the `Option` layout). What is proven: the menu's content depends on server-sent
data, not on a local privilege/mirror check.

## 4. Observable effects

### 4.1 Menu contents and labels

- Tabs (`Weekly` / `All time`): `0x1401394C9` loads `0x141F48172` len 6 (Weekly) and
  `0x14013952C` loads `0x141F48178` len 8 (All time):
  ```
   1401394c9:	lea    0x1e0eca2(%rip),%rdx        # 0x141f48172
   1401394d0:	mov    $0x6,%r8d
   ...
   1401394e4:	movb   $0x1,0x506(%rsi)            ; Weekly selected
   140139547:	movb   $0x0,0x506(%rsi)            ; All time selected
  ```
- Metric column selector `0x14013C1FB`-`0x14013C242`:
  ```
   14013c1fb:	lea    0x1e0bf8b(%rip),%rcx        # 0x141f4818d   "Gained this season"
   14013c202:	lea    0x1e0bf77(%rip),%r14        # 0x141f48180   "Coins on hand"
   14013c209:	test   %r13b,%r13b
   14013c20c:	cmovne %rcx,%r14
   14013c224:	lea    0x1e0bf7f(%rip),%r14        # 0x141f481aa   "Biggest bounty on their head"
   14013c233:	lea    0x1e0bf8c(%rip),%r14        # 0x141f481c6   "Dimensions discovered"
   14013c242:	lea    0x1e0bf56(%rip),%r14        # 0x141f4819f   "Heads taken"
  ```
- `Worlds found` is a 12-byte clickable in the menu:
  ```
   1402ca416:	lea    0x1c79a7f(%rip),%rdx        # 0x141f43e9c
   1402ca41d:	mov    $0xc,%r8d
   1402ca423:	mov    %rsi,%rcx
   1402ca426:	call   0x1411d5630
   1402ca42b:	test   %al,%al
   1402ca42d:	je     0x1402ca525
   1402ca433:	movb   $0x1,0x6201(%rdi)
  ```
- Season line: string `0x141F481DB` = `.Season ..  -  ends in .. day...`
  (dots are non-printable/format placeholders), referenced by a `lea` at `0x14013C2D0`.
- Your own row is marked by comparing a row field against `client+0x3BE0`:
  ```
   14029c616:	cmpq   $0xffffffffffffffff,0x5dc0(%rdi)
   14029c625:	mov    0x5dd0(%rdi),%rax
   14029c640:	mov    0x3be0(%rdi),%r14
   14029c65a:	cmp    %r14,-0x8(%rbx)
  ```
  The adjacent pool literal `(you).` (file `0x1F41AEB`) is the visible marker; its code
  reference was not recovered.

### 4.2 Row layout

Rows are walked with a 0x48 (72-byte) stride
(`0x14029C63C: lea (%rax,%rax,8),%r15` after `shl $0x3`, i.e. 9 qwords per row), consistent
with `LeaderboardRow` = `id`, `name`, `online`, `standing`, `look`.

## 5. Wire schema (re-verified in 1207)

Reusing `auction-leaderboard-schema.md:119-132` (which was produced on the 1206 build,
SHA256 `7749e10c...`), the same metadata strings are present in the 1207 image at new
addresses:

```
0x1F628D2: rowsstruct variant ServerMessage::Leaderboard with 1 element
0x1F60E51: nameonlinestandingstruct LeaderboardRow with 5 elements
0x1F61240: worthworldsstruct Standing with 2 elements
0x220D134: LeaderboardRowidonlinestandinglook
0x220DF90: Standingworthworlds
```

A stats struct field run at `0x1F51D40` corroborates the week/all split:
`ason_startkillsseason_killsstreakbountybest_bountyseason_best_bountybankbest_wor`
(i.e. `season_start`, `kills`, `season_kills`, `streak`, `bounty`, `best_bounty`,
`season_best_bounty`, `bank`, `best_worth`, `worlds_seen`, `season_worlds`).

## 6. The `ClientMessage::leaderboard` request is not serialized by this client (static)

The only `leaderboard` tag string is in the serde tag run at file `0x220D5B5`
(VA `0x14220FFB5`):

```
tdirect_chatplayerchannel_chatglobaldiedcauserespawnedrosterleaderboardabout_dimensionkeytraitsmilestonestage...
```

A whole-image scan found **no** qword `0x14220FFB5` and **no** RIP-relative `lea` targeting
it (the same scan that found the table A reference at `0x14118CFFB`). The local emulator's
leaderboard handler (`_re/server.py:1164-1169`) is local emulation, not binary evidence.
How the client asks for rows - raw chat forwarding, server push, or a different tag - is
**UNKNOWN**.

## 7. The `lb` alias is not the leaderboard menu

In the alias chain:

```
   14006aace:	cmpw   $0x626c,(%r14)          ; "lb"
   14006aad4:	je     0x14006c5d3
   14006aada:	cmpw   $0x6861,(%r14)          ; "ah"
   14006aae0:	jne    0x14006b039
   14006aae6:	mov    %rdx,%r15
   14006aae9:	mov    $0x1,%dl
   14006aaeb:	jmp    0x14006c5d8
   14006c5d3:	mov    %rdx,%r15
   14006c5d6:	xor    %edx,%edx
   14006c5d8:	mov    %rsi,%rcx
   14006c5db:	mov    %r15,%r8
   14006c5de:	mov    0x40(%rsp),%r9
   14006c5e3:	call   0x14013e7f0
```

`0x14013E7F0` is a subcommand parser (checks `dims` at `0x14013E891`, `sell` at
`0x14013E8B6`); an `objdump` pass over `0x14013E7F0`-`0x14013F400` found **no** call to the
menu-open function `0x1401C2440` and no menu id `0x14`. So `lb` reaches the same parser as
`ah` with selector 0 vs 1, but its meaning is **UNKNOWN** - `lb` = leaderboard is *not*
supported by this evidence.

## 8. Verified vs unknown

Verified (1207 addresses):
- Help entry 74 syntax and description, both table copies.
- Table A entry `/leaderboard`, index 1, copied unconditionally by `0x14118CFC0`.
- Local dispatcher arm `0x1400699E5` → menu id `0x14` via `0x1401C2440`, with no
  privilege/gamemode/realm/mirror check.
- Help block prints `/leaderboard` unconditionally; `/visit` gated on `0x3bc0`, Owner line
  on `0x3790`.
- Menu strings/states and tabs/columns with exact code references.
- Wire metadata `ServerMessage::Leaderboard {rows}`, `LeaderboardRow` (5 fields),
  `Standing {worth, worlds}`.

Unknown / unverified:
- Menu id 20 → `0x1402CA020` draw function mapping (not traced through the menu dispatch).
- How `ClientMessage::leaderboard` is sent (or whether it is dead); no serialization
  reference exists.
- Semantics of `client+0x5DC0` sentinel `-1` and of `client+0x506`/`+0x4F0` tab state.
- What `lb` abbreviates and which command family `0x14013E7F0` serves.
- Whether the menu is reachable offline and whether it ever shows local standings.
- Realm/mirror/privilege effects on the menu: none found, but not exhaustively excluded in
  the 6.7 KB draw function.

What would resolve them: a Binary Ninja HLIL decompile of `0x1402CA020`, `0x1401C2440`,
`0x14013E7F0` and the `ServerMessage::Leaderboard` deserializer arm, plus a runtime trace of
one leaderboard open against the local emulator.
