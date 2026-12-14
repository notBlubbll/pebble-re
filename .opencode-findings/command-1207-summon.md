# /summon - Pebble 2026121207

Target (read-only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
- SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610` (re-hashed in this session with `Get-FileHash`), 40,893,440 bytes.
- Repo cwd `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` - the repo-root `Pebble.exe` is the OLDER 2026121206 build; every address here is for the installed 1207 image.
- Section mapping (1207): `.rdata` VA = file offset + `0x140002400`; `.text` VA = file offset + `0x140000c00` (image base `0x140000000`).

Method: read-only static analysis. PE parsing (`pefile 2024.8.26`) + linear disassembly (`capstone 5.0.7`) of the installed image. No Binary Ninja server was running in this session (`tools.bn.status` returned `{"session":null,"license":null,"ready":false}`), so no BN session was started or reused. The existing `_re/decompiled` dumps are from the 1206 repo binary and do **not** contain the `/summon` handler (grep for `summon` in `_re/decompiled` only hits a name-pool string in `sub_140b1da50__140b1da50.c:1273`), so the 1207 handler was disassembled directly. No binary, save, asset, tracked file, client or service was modified or attached to.

## Executive summary

`/summon` exists in 2026121207 as three built-in help entries (29, 30, 51) and one large local handler at `0x1400651d0` (ends before the next function at `0x140067970`). The client command dispatcher matches the word `summon` at `0x14006ab0b`-`0x14006ab20` and jumps **unconditionally** to the stub at `0x14006bde5` (`mov rcx,rsi; call 0x1400651d0`). The handler has **no privilege, gamemode, realm, mirror or owner gate**: a complete operand audit of `0x1400651d0`-`0x14006795c` shows only the world/mob vectors (`+0x95a0/0x95a8`, `+0xd8c0/0xd8c8`), the player position/rotation (`+0xe620`-`+0xe650`) and one client-state byte `+0xee11` used only by the `swallow` option. Mob names come from the 36-entry `(ptr,len)` table T1 at `0x141f366b0` (35 mobs + `item`), which is also the Tab-completion source; `item`, `frog`, `snowman`, `trader`, `goblin_trader` and six legacy mob spellings (`pig`, `mage`, `goblin`, `skeleton`, `goblin_mage`, `red_skeleton`) have separate string branches. All forms mutate local world/NPC state and print local chat confirmations; no network send is present in the handler, and `/summon` is absent from the two multiplayer command-name arrays.

## 1. Existence in 2026121207

The built-in help table (78 `(syntax, description)` pairs) at VA `0x141f394b0` (file `0x1f370b0`) contains the three entries. Rows were decoded directly from the table in this session:

- Entry 29 (rows 58/59): syntax `0x141f3871b` len 21 = `/summon <mob> [x y z]`; description `0x141f38730` len 81 = `spawn a mob: press Tab after it for the names (potling, angler, gazer, lurker...)`.
- Entry 30 (rows 60/61): syntax `0x141f38781` len 35 = `/summon item <item> [count] [x y z]`; description `0x141f387a4` len 26 = `drop an item on the ground`.
- Entry 51 (rows 102/103): syntax `0x141f38d93` len 38 = `/summon frog [x y z] [green|moss|pond]`; description `0x141f38db9` len 37 = `a frog villager (right-click to talk)`.

Matching inventory lines (same build): `.opencode-findings/command-inventory-1207.md:75` `29 /summon <mob> [x y z]                                 - spawn a mob: press Tab after it for the names (potling, angler, gazer, lurker...)`; `:76` `30 /summon item <item> [count] [x y z]                   - drop an item on the ground`; `:97` `51 /summon frog [x y z] [green|moss|pond]                - a frog villager (right-click to talk)`.

A byte-identical second copy of the help strings+table exists at VA `0x1421589f0` (inventory `command-inventory-1207.md:19-21`: "An identical copy of strings+table exists at file `0x2155203` and `0x21565f0` / VA `0x1421589f0`").

The handler itself is proven present by the dispatcher call (section 4) and by the T1/usage/message references inside it (sections 2-3).

## 2. Syntax strings (exact, 1207)

Runtime usage literals (the leading non-ASCII byte is the game's color marker; text shown after it using the project's `§x` convention):

- Mob usage at VA `0x141f368f1` (file `0x1f344f1`): `§cUsage: /summon <%> [x y z] [facing] [sword|shield|bow]`
  - Referenced at `0x140066925`: `488d15c5ffec01  lea rdx, [rip + 0x1ecffc5]` -> `0x141f368f1`, then `0x140066939 e8a26cdf01 call 0x141e5d5e0` (format).
  - The same literal region is what the no-args path builds: `0x1400668d7 488d15d2fdec01 lea rdx,[rip+0x1ecfdd2]` -> T1 table `0x141f366b0`, `0x1400668ea 41b823000000 mov r8d,0x23` (35 names), `0x1400668f0 e82be8d800 call 0x140df5120` (join with the `|` separator at `0x141f368f0`).
- Item usage at VA `0x141f36998` (file `0x1f34598`): `§cUsage: /summon item <item> [count] [x y z]`
  - `0x1400667e5 488d15ac01ed01 lea rdx,[rip+0x1ed01ac]` -> `0x141f36998`; `0x1400667ec 41b82d000000 mov r8d,0x2d` (45 bytes).
- Help-table strings (section 1) are the documented forms.

Full argument grammar recovered from the handler (case-insensitive; arguments are lower-cased in-place at `0x1400652d0`-region and again in the option loops):

```
/summon <mob> [x y z] [big|mid|huge] [hold=...] [with=...] [swallow] [cast] [facing] [sword|shield|bow]
/summon item <item> [count] [x y z]
/summon frog [x y z] [green|moss|pond]
/summon snowman [x y z]
/summon trader|<goblin_trader> [x y z]
```

Evidence for the option words (all in the mob branch, `0x140065895`-`0x140067149`):
- `small`/`big`/`mid`/`huge` size selection: length-3/4 checks at `0x140065a14` (`big` -> `eax=2` at `0x140065aca`), `0x140065a3f` (`mid` -> `eax=1` at `0x140065a82`), `0x140065989` (`huge` -> `eax=3` at `0x140066836`).
- `hold=`: `0x140065b69 b9686f6c64 mov ecx,0x646c6f68` ("hold"), then byte 4 `= 0x3d` at `0x140065b95`; clears the mob's held-item fields at `0x140065bec`-`0x140065c04`.
- `with=`: `0x140066064 b977697468 mov ecx,0x68746977` ("with"), byte 4 `= 0x3d` at `0x140066092`; calls `0x1402e2790` with the rest of the argument at `0x1400660a9`.
- `swallow`: `0x1400661a2 80fa77 cmp dl,0x77` after s,w,a,l,l,o; gate at `0x1400661ab` (section 5).
- `cast`: `0x140066329 48837f5804 cmp qword ptr [rdi+0x58],4` then c,a,s,t; applies record fields at `0x1400663d7`.
- `sword|shield|bow`: `0x140066f4b`-`0x140067149` (lengths 3/5/6; `0x140067040 bf73776f72 mov edi,0x726f7773` = "swor", `0x140067045 bb73686965 mov ebx,0x65696873` = "shie"), then `0x140f1b570` writes the held item at `0x140067015` / `0x140067144`.

## 3. Mob-name list (T1, statically recoverable)

T1 is a table of 36 `(ptr,len)` fat pointers at file `0x1f342b0` / VA `0x141f366b0`, with a byte-identical duplicate at file `0x22185c8` / VA `0x14221a9c8`. Read in this session: entry 0 `pig`, entry 25 `potling`, entry 34 `lurker`, entry 35 `item`. Full order (from `.opencode-findings/monsters-entities-1207.md:44-79`, which matches the table layout `36 x 16 = 0x240`, next pool at `0x1f344f0`):

```
 0 pig             1 skeleton        2 red_skeleton    3 goblin
 4 mage            5 trader          6 frog            7 snowman
 8 sneak           9 sneak_chest    10 sneak_stone    11 sneak_bomb
12 sneak_greenshell 13 sneak_redshell 14 jelly         15 fire_jelly
16 water_jelly    17 gold_jelly     18 ghost           19 lava_monster
20 skull          21 fire_bat       22 bat             23 pot_snapper
24 snapper        25 potling        26 angler          27 angler_pup
28 flying_fish    29 peeper         30 bounder         31 thornback
32 spiderling     33 gazer          34 lurker          35 item
```

Split evidence (`.opencode-findings/monsters-entities-1207.md:83-86`):
- `:83` "`0x23` = 35 names; `0x141f368f0` is a **1-byte `|` separator** ... so this call formats the 35 mob names joined by `|`. `item` (entry 35) is excluded and is handled by the separate `/summon item` path."
- `:84` "The tab-completion path at `0x1411e36ef` loads the duplicate table, then ... stores `len = 0x24` (36). So the completion list does include `item`." (This session confirms the reference: `0x1411e36f2 lea rdx,[rip+0x10372d2]` -> `0x14221a9c8`.)

Limit: T1 is the completion/usage list, not necessarily every accepted name. The actual parser `0x140ef8af0` is a much larger length-switched string matcher (`0x140ef8b1f lea rdx,[rip+0x12982ca]` -> jump table `0x1418d0df0`, names of length 3..16, e.g. it compares `sneak_redshell`, `rooted_snapper`, `ground_s...` with immediates). Its complete accepted-name set was **not** enumerated here - UNKNOWN (see section 8).

## 4. Dispatch and local-vs-multiplayer routing

Dispatcher function starts at `0x140067970` (prologue `4157 push r15` ... `4881ecf8000000 sub rsp,0xf8`), and the `/summon` name match is:

```
14006ab0b  b873756d6d            mov eax, 0x6d6d7573        ; "summ"
14006ab10  413306                xor eax, dword ptr [r14]
14006ab13  410fb74e04            movzx ecx, word ptr [r14 + 4]
14006ab18  81f16f6e0000          xor ecx, 0x6e6f            ; "on"
14006ab1e  09c1                  or ecx, eax
14006ab20  0f84bf120000          je 0x14006bde5
```

Stub (no intervening check):

```
14006bde5  4889f1                mov rcx, rsi               ; client
14006bde8  e8e393ffff            call 0x1400651d0           ; /summon handler
14006bded  e96f090000            jmp 0x14006c761
```

Routing evidence:
- `/summon` is **not** in the two static multiplayer command-name arrays (23 names) documented at `command-inventory-1207.md:135-142`: array A `0x2215ef0` = `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`, array B `0x2216018` = `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`.
- The handler only touches local world/NPC state ([client+0x95a0] mob vector, [client+0xda20]/[client+0xda90]/[client+0xd9b0] NPC vectors) and calls local chat formatting/printing (`0x14021c670`, `0x141e5d5e0`, `0x140df5120`). No server-connection object or `ServerMessage` serialization is referenced anywhere in `0x1400651d0`-`0x14006795c`.
- Conclusion: `/summon` is handled entirely client-side by the local dispatcher. Whether the dispatcher is invoked at all while connected to a multiplayer server is not proven here (UNKNOWN), but the command is never forwarded as a multiplayer command.

## 5. Gates and branch addresses

Complete audit of memory operands in the handler (all `[base + offset]` reads in `0x1400651d0`-`0x14006795c`): `[client+0x95a0]`, `[client+0x95a8]`, `[client+0xd8c0]`, `[client+0xd8c8]`, `[client+0xe620..0xe650]`, `[client+0xee11]`, plus mob/NPC record fields. There is **no** read of the known privilege/gamemode/realm/mirror/owner fields (`0xeca0`, `0x3790`, `0x3bc0`, `0x8cd8`, `0x5d78`, `0x60f1`, `0x36d8/0x36d9/0x36db`, `0x3b10`) anywhere in the handler (verified by operand search: zero matches).

| check | branch address | condition | effect |
|---|---|---|---|
| command name | `0x14006ab20` | `summon` matched | `je 0x14006bde5` - **unconditional**, no gate |
| arg count | `0x140065208`/`0x14006520b` | `r8 == 0` | `je 0x140065366` -> usage with T1 list (`0x1400668ce`) |
| item name present | `0x14006529c`/`0x1400652a0` | `r15 == 1` | `je 0x1400667e5` -> item usage |
| item resolves | `0x1400652b3`/`0x1400652b5` | `al & 1 == 0` from `0x1410b9680` | `je 0x1400667e5` -> item usage |
| mob name resolves | `0x14006531c`/`0x14006531e` | `al == 0xff` from `0x140ef8af0` | `je 0x140065372` -> special-name branches |
| `swallow` option | `0x1400661ab`-`0x1400661c0` | `[client+0xee11] == 1` | `je 0x1400661c5`; if not 1 -> `call 0x140f0a600` (swallow effect) |
| mob record state (size) | `0x140065afe`/`0x140065b01` | `([record+0x2d8] & 0x1c) == 4` | `jne 0x140065b5f` - scale only applied when the record has this state |
| mob record state (`hold=`) | `0x140065bcc`/`0x140065bce` | same bitfield | `jne 0x140065c0c` |
| mob record state (`with=`) | `0x140065f5b`/`0x140065f5e` | same bitfield | `jne 0x140065f67` |
| mob record state (`giant`) | `0x140066038`/`0x14006603b` | same bitfield | `jne 0x140066062` |
| mob vector bounds | `0x1400655d8`, `0x140065ae6`, `0x140065bb5`, ... | index `>=` len | `jae` panic stubs (e.g. `0x140067839`) - Rust slice checks, not gameplay gates |

The `swallow` gate is the only client-state branch in the handler:

```
1400661ab  4180be11ee000001      cmp byte ptr [r14 + 0xee11], 1
1400661b3  7410                  je 0x1400661c5
1400661c0  e83b44ea00            call 0x140f0a600
```

For contrast, gates that exist in the same dispatcher for **other** commands (not `/summon`): `/visit` requires the mirror byte `[client+0x3bc0] != 0` at `0x14006a08c` (`80bec03b000000 cmp byte ptr [rsi+0x3bc0],0` / `0f8468f9ffff je 0x140069a01`), and the help/operator output checks `[client+0x3790]` at `0x140069999` and `[client+0x3bc0]` at `0x1400698e5`.

## 6. Form details

### 6.1 `/summon <mob> [x y z] ...`

- First argument `item` (length 4) diverts to the item form: `0x14006521e 4983fd04 cmp r13,4` ... `0x140065297 80f96d cmp cl,0x6d` -> `0x14006529c`.
- Otherwise `0x140065317 e8d437e900 call 0x140ef8af0` parses the name; the returned kind index goes to `ebp` (`0x140065320 89c5 mov ebp,eax`).
- Position parse: `0x140065332 e809270100 call 0x140077a40` with `r9 = r15-1`, `r8 = rdi+0x10`; if absent, the in-front position from player pos/rot `[client+0xe628/0xe62c/0xe630/0xe64c/0xe650]` is used (`0x1400654b4`-`0x14006559a`).
- Spawn: `0x14006559d 498d8e88950000 lea rcx,[r14+0x9588]`, `0x1400655a4 498d96f0880000 lea rdx,[r14+0x88f0]`, `0x1400655c6 e87579f000 call 0x140f6cf40` (kind in `r8d = ebp`, position in `r9`). Returned index is bounds-checked against `[r14+0x95a8]` and multiplied by the record stride:

```
1400655d5  4839d0                  cmp rax, rdx
1400655d8  0f835b220000            jae 0x140067839
1400655de  4869c6e0020000          imul rax, rsi, 0x2e0
1400655e5  498baea0950000          mov rbp, qword ptr [r14 + 0x95a0]
```

- Special record set-up for `sneak` (`0x1400657d1`-`0x14006588b`: `[record+0x2d7]=1`, `[record+0x198]=0`, position fields) and `sneak_chest` (`0x140065608`-`0x140065746`).
- Confirmation: `0x140066f0d 488d158cf6ec01 lea rdx,[rip+0x1ecf68c]` -> `0x141f365a0` = `§7Summoned a %s (#%d).`, formatted at `0x140066f1e` and printed at `0x140066f33 e838571b00 call 0x14021c670`. (`#%d` is the live-vector index, not a type id - `.opencode-findings/monsters-entities-1207.md:456`.)

### 6.2 `/summon item <item> [count] [x y z]`

- `0x1400652a6 488b4f10 mov rcx,[rdi+0x10]` / `0x1400652aa 488b5718 mov rdx,[rdi+0x18]` then `0x1400652ae e8cd430501 call 0x1410b9680` resolves the item name (`al` = valid, `edx` = item id); id kept in `ebp` (`0x1400652bb 89d5`).
- Optional count is parsed as a decimal integer at `0x140067209`-`0x14006757b` (with overflow checks; bad input -> `0x14006758d`).
- Optional coordinates parsed at `0x1400675dc e85f040100 call 0x140077a40`; otherwise in-front position from player pos/rot (`0x14006760d`-`0x14006770a`).
- It then calls the same `0x140f6cf40` spawn at `0x1400655c6` with the item id and places a `§7Dropped %s x%d.` message-pool entry (`0x141f36984` region, referenced by `0x1400677d4 488d15acf1ec01 lea rdx,[rip+0x1ecf1ac]`). The exact item confirmation path is partly inferred: the literal's first byte is an encoded marker (`... 64 65 72 2e 0b c2 a7 37 44 72 6f 70 70 65 64 ...` = `der.` then `0x0b` then `§7Dropped `).

### 6.3 `/summon frog [x y z] [green|moss|pond]`

- `frog` is matched in the lookup-failure branch: `0x14006671c 4983fd04 cmp r13,4`; chars f,r,o,g at `0x140066739`-`0x140066790` (`80f966/80f972/80f96f/80f967`).
- Position parse `0x1400667b1 e88a120100 call 0x140077a40`, default in-front position at `0x140067384`-`0x14006739c`.
- Variant words in the remaining-arg loop (`0x14006743b`-`0x1400674d1`):
  - `green`: `0x140067486 8b01 mov eax,[rcx]` / `0x140067488 31f0 xor eax,esi` (esi=`0x65657267` "gree") / `0x14006748e 83f26e xor edx,0x6e` ('n') -> `0x140067495 40b501 mov bpl,1` / `0x140067498 4531ff xor r15d,r15d` (variant 0)
  - `moss`: `0x1400674a0 81396d6f7373 cmp dword ptr [rcx],0x73736f6d` -> `0x1400674c9 41b701 mov r15b,1`
  - `pond`: `0x1400674a8 8139706f6e64 cmp dword ptr [rcx],0x646e6f70` -> `0x1400674ce 41b702 mov r15b,2`
- Spawn (variant index passed as `r8d`): `0x1400673f2 488dbeb0d90000 lea rdi,[rsi+0xd9b0]`, `0x140067421 e8aab58700 call 0x1408e29d0` with `edx=0` (`0x1400673d3 31ed xor ebp,ebp`).
- Confirmation: `0x140067426 488d1500f5ec01 lea rdx,[rip+0x1ecf500]` -> `0x141f3692d` = `§7Summoned a Frog Villager.` (28 bytes, `0x14006742d 41b81c000000 mov r8d,0x1c`).

### 6.4 `/summon snowman [x y z]`

- `snowman` checked at `0x140065395`-`0x140065454` (len 7), position at `0x14006546f`, spawn at `0x1400674f9`-`0x140067562`: `0x140067538 488d9e20da0000 lea rbx,[rsi+0xda20]`, `0x140067562 e809348900 call 0x1408fa970`.
- Confirmation `0x141f36949` = `§7Summoned a Snowman Villager.` (`0x140067567 lea rdx,[rip+0x1ecf3db]`, `0x14006756e 41b81f000000 mov r8d,0x1f`).

### 6.5 `/summon trader` / `goblin_trader [x y z]`

- `trader` (len 6) at `0x14006660c`; `goblin_trader` (len 0xd) at `0x1400664b0`; both converge at `0x140066698`/`0x1400666bd`.
- Spawn: `0x14006734c 488dbe90da0000 lea rdi,[rsi+0xda90]`, `0x140067373 e888138800 call 0x1408e8700`.
- Confirmation `0x141f36968` = `§7Summoned a Goblin Trader.` (`0x140067378 lea rdx,[rip+0x1ecf5e9]`).

### 6.6 Legacy special mob names (jump table `0x141f1b6f0`, indexed by name length-3)

`0x14006688e 488d0d5b4eeb01 lea rcx,[rip+0x1eb4e5b]` -> table `0x141f1b6f0`, `0x140066895 48630481 movsxd rax,[rcx+rax*4]`, `0x14006689c ffe0 jmp rax`. Decoded in this session:

| len | target | name matched | kind set (`bpl`) |
|---|---|---|---|
| 3 | `0x14006689e` | `pig` | 3 |
| 4 | `0x140066a32` | `mage` | 6 |
| 5 | `0x1400668c9` | (none -> usage) | - |
| 6 | `0x1400669df` | `goblin` | 5 |
| 7 | `0x1400668c9` | (none -> usage) | - |
| 8 | `0x140066a48` | `skeleton` | 4 (`r14b=1`) |
| 9..10 | `0x1400668c9` | (none -> usage) | - |
| 11 | `0x140066a6b` | `goblin_mage` | 6 |
| 12 | `0x140066a08` | `red_skeleton` | 4 |

The kind -> display-name table used by this path is at `0x141f49818` (length bytes) / `0x141f4981c` (i32 offsets): index 0 -> `pig`, 1 -> `skeleton`, 2 -> `goblin`, 3 -> `mage` (e.g. `0x140066eb2 lea rcx,[rip+0x1ee295f]`, `0x140066ebd lea rdx,[rip+0x1ee2958]`, `0x140066ec4 48630482 movsxd rax,[rdx+rax*4]`).

## 7. Observable effects (static, not executed)

- Spawns one record into the client mob vector `[client+0x95a0]` (count `[client+0x95a8]`, stride `0x2e0`) via `0x140f6cf40`; prints `§7Summoned a %s (#%d).` in local chat.
- Item form spawns a ground item via the same call and reports a drop message; frog/trader/snowman spawn into NPC vectors `[client+0xd9b0]`, `[client+0xda90]`, `[client+0xda20]` (stride `0x230`, e.g. `0x140066c53 4969ffb0020000 imul rdi,r15,0x2b0` for the wider mob-kit vector at `+0xd8c0`) via `0x1408e29d0`, `0x1408e8700`, `0x1408fa970`.
- Options can modify the spawned record (scale at `[record+0x2b0]/[record+0x1f8]`, held item, pose byte `[record+0x2d9]`, variant `[record+0x2d7]`).
- Failure paths print usage text (T1 list joined by `|` for the mob form; the item usage literal for the item form) and do not spawn.

## 8. Unknowns and what would resolve them

- **Full accepted mob-name set**: T1 (36) is exact, but `0x140ef8af0` matches many more names by length. Resolve by enumerating every comparison immediate in `0x140ef8af0` (or a BN HLIL dump of it).
- **`facing` option**: part of the usage literal and the task brief, but no `faci` immediate exists in the handler; likely consumed by the position parser `0x140077a40`. Resolve by reversing `0x140077a40`.
- **Exact item confirmation text**: `§7Dropped %s x%d.` exists in the pool (`0x141f36984` region) and is referenced once, but the leading marker byte and the exact formatting arguments are not fully proven.
- **Behaviour while connected to a server**: the dispatcher branch is ungated, but whether the local dispatcher runs in multiplayer chat sessions is not proven. Resolve with a controlled runtime test or by tracing the chat send path's caller of `0x140067970`.
- **`[client+0xee11]` semantics**: only known as the `swallow`-option condition here (and it is read by another command branch at `0x140069c26`). Resolve by tracing its writers.
- **Runtime behaviour of every option** (scale values, held items, `cast`, `with=`) is inferred from writes, never executed.

## Sources

- `.opencode-findings/command-inventory-1207.md` (help entries, multiplayer arrays)
- `.opencode-findings/monsters-entities-1207.md` (T1/T2/T3 tables, summon handler notes)
- `.opencode-findings/command-dispatch-1207.md` (per-command dispatch plan)
- `docs/WORLD.md:99` `load: player, mobs dims.json shops.json menus.json` (per-dimension mob rosters at runtime)
