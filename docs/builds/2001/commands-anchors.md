# Command-family 2001 anchors (slash-prefix / tp / back)

Target: 2001 `Pebble.exe`, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
54,460,928 bytes, image base 0x140000000. 1602 baseline `ddda72d4...`.

This is the anchor sheet the command-family port (slash-prefix, tp-command,
back-command) was built from. The full per-patch drift table is in
[`drift.md`](drift.md); general patch/hook anchors are in [`offsets.md`](offsets.md).

## Anchors (2001 VA + evidence)

| name | 1602 | 2001 | evidence |
|---|---:|---:|---|
| dispatcher entry | 0x14006CF30 | 0x1403F6350 | string cluster `Magic Mirror: /home`, `Owner: /test switches be`, `.creative-test:` referenced from one function 0x1403F6350..0x1403F9615; unique prologue pattern (offsets.md) |
| chat-submit function | 0x14003B990 (chain part) | 0x140079310..0x14007B9D2 | only caller of dispatcher 0x1400793BA; calls trimmer 0x1417E3320 then dispatcher |
| trimmer | 0x14071B1A0 | 0x1417E3320 | called with (text,len) at 0x14007938D; UTF-8 whitespace trim loop `shr r11b,1; test r11b,1` |
| teleport routine | 0x14006F1C0 | 0x14007C050 | aligned 123 insns (offsets.md); same prologue + `^` parser (`cmp bpl,0x5e` at 0x14007C0B8). Open disagreement: the analysis pack proposes 0x14007A310 (medium), but .pdata puts that address inside the chat-submit function 0x140079310..0x14007B9D2, while 0x14007C050 starts its own function 0x14007C050..0x14007C944 - the tp stub calls 0x14007C050. |
| chat epilogue/cleanup | 0x140046DB7 | 0x140079808 | shared return block of 0x140079310 (restores xmm6-15, `add rsp,0x5e8`, pops) |
| chat send path | 0x14003FB7C | 0x140079466 | builds message from stored slice [rsp+0x190]/[rsp+0x198], calls 0x1403243D0 |
| T-chat command/chat split | no split (chain is the chat path) | 0x14004D9AC | `cmp byte [r14],'/' ; jne chat` in the 0x14004A320 function; see "T-chat input routing" below |
| printer | 0x1402C37B0 | 0x1403243D0 | unique pattern (offsets.md) |
| mode apply | 0x14031E5D0 | 0x140387750 | function fingerprint + caller count (offsets.md) |
| damage/death | 0x1402A2BD0 | 0x140300760 | aligned 31 insns (offsets.md); `cmp byte [rcx+0x1460c]` -> `cmp byte [rsi+0x19e58]` |
| per-tick site (speed block) | 0x1402D92A9 | 0x14033B86D | offsets.md speed.stat_hook; 0x1402D92B9 (tick hook) -> next 7-byte instr 0x14033B87F `mov rcx,[r15+0xd6e0]` |
| /clearchat literal | 0x1425119E8 | 0x1426ADE31 (first copy) | 17 copies of `/clearchat` exist; any readable copy works for the dispatcher call |

## Chain layout in 2001

`0x140079310` (client in rbx; text/len in rsi/rdi after trim; args to the call are rcx=client, rdx=text, r8=len):

```
0x140079384  mov rbx, rcx          ; client
0x140079387  mov rcx, rdx          ; text
0x14007938A  mov rdx, r8           ; len
0x14007938D  call 0x1417E3320      <-- slash-prefix main hook (5 bytes e8 8e 9f 76 01)
0x140079392  mov [rsp+0x190], rax
0x14007939A  mov [rsp+0x198], rdx
0x1400793A2  test rdx, rdx         <-- tp-command hook (9 bytes 48 85 d2 0f 84 5d 04 00 00)
0x1400793A5  je 0x140079808
0x1400793AB  mov rsi, rax          <-- WorldEdit router hook (6 bytes 48 89 c6 48 89 d7)
0x1400793AE  mov rdi, rdx
0x1400793B1  mov rcx, rbx
0x1400793B4  mov rdx, rax
0x1400793B7  mov r8, rdi
0x1400793BA  call 0x1403F6350      ; dispatcher (only caller)
0x1400793BF  test al, al          <-- back-command hook (8 bytes 84 c0 0f 85 41 04 00 00)
0x1400793C1  jne 0x140079808
0x1400793C7  cmp byte [rsi], '/'   ; '/' test is AFTER the dispatcher call in 2001
```

### The resume contract

`0x140079392` is the resume point of every hook in this chain, and the code
there treats **`rax` as the text pointer and `rdx` as its length** (they are
stored to `[rsp+0x190]`/`[rsp+0x198]` and later re-loaded for the dispatcher
call and the `/` test). Any stub that resumes there must leave
`rax = text, rdx = len`; in particular it must restore them after loading
`eax` for a comparison. The slash-prefix helper's own resume exit does this
(`mov rax, rsi; mov rdx, rdi`), and the trampoline and the clear-stub
fall-through reuse that exit.

## Local-command table (the pre-dispatch choke point)

The dispatcher treats dot commands as commands of its own: on 1602 it
forwards `.godmode`, `.heal`, `.back`, `.kill`, `.speed`, ... to the server as
`channel_chat` and returns `true` ("handled").  On 2001 it returns `true` for
a dot line **without forwarding anything** (see "The dispatcher claims dot
lines" below), so a local handler placed after the call (back-command at
`0x1400793BF`) or on the plain-chat path (god-mode at `0x140079466`) never
sees them.  Every locally handled command must be claimed **before**
`0x1400793BA`.

`slash-prefix` owns one shared choke point in its first hook
(`0x14007938D`): after the trim it scans a fixed 7-row table and jumps to the
row's handler on a match.  The scan is at `0x1431DD710` (`.pdata` padding,
marked executable) and the table at `0x142E0AAB0` (`.rdata` padding, 16-byte
rows - it moved out of the `.pdata` cave when summon claimed two more rows):

```
+0   u8   prefix length (0 = unused row)
+1   u8   reserved
+2   ..   prefix, case-insensitive, WITHOUT the leading '.'/'/'
+12  i32  handler address relative to this row's runtime address
```

The handler is deliberately row-relative (the scan does `movsxd r8, [r10+12];
add r8, r10; jmp r8`): patch data is written verbatim and is **not** relocated
by the loader, so an absolute preferred-base pointer crashes under ASLR.

The scan compares `text+1`, so `.god` and `/god` are the same command, and
requires the next byte to be end-of-text, a space or a tab.  Rows are claimed
by the mod that owns the handler through its own `BUILDS["2001"]` table
(`LOCAL_ROWS`); slash-prefix never patches the table itself, so row claims are
independent of mod order:

| row | prefix | owner | handler |
|---:|---|---|---|
| 0 | `godmode` | god-mode | its chat stub |
| 1 | `god` | god-mode | its chat stub |
| 2 | `heal` | god-mode | its chat stub |
| 3 | `back` | back-command | its stub after the dispatcher-result replay |
| 4 | `kill` | back-command | same |
| 5 | `summon` | summon-1602 | its 2001 spawn/ping handler |
| 6 | `s` | summon-1602 | same |

After a miss the scan falls through to the rest of the main stub unchanged:
`/`-commands still reach the helper, `//` still reaches the WorldEdit router,
`.hub` still reaches the trampoline and everything else still reaches the
dispatcher exactly once.

### T-chat input routing (2026-12-21)

The plain T-chat send path of 2001 is the big function
`0x14004A320..0x140054846` (its `.pdata` entry).  The command/chat split
happens on the first byte of the line at `0x14004D9A3`, before the line is
trimmed or copied:

```
0x14004D9A3  test r15, r15                 ; r15 = text length, r14 = text
0x14004D9A6  je   0x14004DE90              ; empty -> chat
0x14004D9AC  cmp  byte [r14], 0x2f         ; '/'
0x14004D9B0  jne  0x14004DE90              ; not '/' -> chat
0x14004D9B6  mov  rcx, rdi                 ; rdi = client
0x14004D9B9  mov  rdx, r14
0x14004D9BC  mov  r8, r15
0x14004D9BF  call 0x140079310              ; the command chain above
0x14004D9C4  jmp  0x14004FF78              ; cleanup
```

`0x14004DE90` trims the line, builds the message struct and reaches the send
branch at `0x14004FBB5`/`0x14004FBBC` (text `[rbx+0x38]`/`[rbx+0x40]`, the
branch `chat-channels` patches).  That is why dot commands typed in the box
used to arrive at the server as `channel_chat` and never touched the chain:
the only test on the way to the chain was `cmp byte [r14], '/'`.

There is a second `cmp byte [r14], 0x2f` at `0x14004C3E5`, but it belongs to a
different path: direct-branch reachability from `0x14004C3DC` never reaches
the send site `0x14004FBB5`, while reachability from `0x14004D9A3` reaches
both the send site and the chain entry `0x140079310`.  Two more `/` tests
(`0x14004BA5F`, `0x140051283`) are not reachable from the T-chat path at all.

`slash-prefix` patches the 10-byte test at `0x14004D9AC`
(`41 80 3e 2f 0f 85 da 04 00 00`) to a jump into a stub at `0x1433C5BEE`
(`.xdata`, after the shared handler router):

```
mov al, [r14]      ; 41 8a 06
and al, 0xfe       ; 24 fe      '/' = 0x2f, '.' = 0x2e
cmp al, 0x2e       ; 3c 2e
jne 0x14004DE90    ; 0f 85 ...  chat
jmp 0x14004D9B6    ; e9 ...     the stock command block
```

Both branches are the stock code: command lines still call the chain and then
the cleanup, every other line still takes the plain-chat path.  A leading `.`
is therefore treated exactly like a leading `/` by the chain's own prefix
matching (`.foo` and `/foo` are the same command; `//foo` is unchanged).

### The dispatcher claims dot lines (2026-12-21, traced live)

Routing dot lines into the chain is not enough.  The chain calls the stock
dispatcher `0x1403F6350` at `0x1400793BA`; on 2001 it returns **1** for a dot
line, so the chain jumps to its epilogue (`0x1400793C1 jne 0x140079808`) and
the chat send is never reached.  A Frida trace of the live client for `.zzz`
and `.hub` shows

```
route_hook -> command_block -> chain_entry -> dispatcher
           -> dispatcher_ret 0x1 -> epilogue -> cleanup
```

`0x1400793C7` and `0x140079466` are never executed.  The dispatcher's real
handlers are all compared as `'/'-prefixed tokens` (`/day`, `/time`, `/tp`,
`/home`, ...), so a dot line can never match one; the `1` comes from the
`0x1403F6454 -> 0x1403F6598` path (the slash parser is called, nothing
matches, and the function returns "command-like" without doing anything).
The display path at `0x140079466` is local only: it formats `"\t<Player> "`
and calls the chat-append `0x1403243D0` (the chat Vec `client+0x19200`),
never the network send.

`slash-prefix` adds three pieces:

1. **Dispatcher entry hook** `0x1403F6350` (6 bytes `41 57 41 56 41 55` ->
   `e9 .. 90`) to a stub at `0x1433CD1D0` (`.tls` padding):
   `cmp byte [rdx], '.' ; jne real ; xor eax,eax ; ret`; otherwise the three
   pushes are replayed and it jumps to `0x1403F6356`.  Dot lines now take the
   stock "dispatcher declined" path.
2. **Call hook** `0x14004D9BF` (`e8 4c b9 02 00` -> `e9 ..`): the stub saves
   the client (`rdi`), clears the marker, calls the chain, then either
   forwards the line or runs the cleanup `0x14004FF78`.
3. **Mark hook** `0x14007946E` (8 bytes `48 89 84 24 c0 03 00 00` -> `e9 ..`):
   when the local display path is reached with a line starting with `.`, it
   sets the marker and saves the length from `[rsp+0x198]` (the WorldEdit
   `//x` shift changes the length; `r14` still holds the text pointer).  The
   stub replays the displaced store and resumes at `0x140079476`.

The forwarding stub reloads `r14`/`r15` (text/length) and `rdi` (client) and
jumps to `0x14004DE90`, the stock plain-chat send.  Lines a local handler
consumed never reach the display path, so they still end at the epilogue with
no frame.

Live matrix (2026-12-21, throwaway 2001 client, local parity server on
127.0.0.1:28502, mods memory-patched, ASLR base `0x7ff7d4e20000`):

| typed | server log | memory |
|---|---|---|
| `.hub` (in Home) | `channel_chat ".hub"` -> `join hall` | pending `0x258` -> `0`, hub_flag 1 (the snap ran) |
| `.HUB` (in Hub) | nothing | hub_flag stays 1 |
| `.where` | `channel_chat ".where"` -> `You are in the Hub.` | |
| `.test` | `channel_chat ".test"` -> `sending test1..test15` + `test1..` lines | |
| `.tp 100 65 100` | nothing | local pose change |
| `.godmode` | nothing | god flag `0x1433F6AAA` 0 -> 1 |
| `//pos1` | `channel_chat ".pos1"` -> `Position 1 set to (100, -328, 100).` | |
| `hello` | exactly one `channel_chat "hello"` | |
| `.home` | `channel_chat ".home"` -> `join home` | |
| `hi` | exactly one `channel_chat "hi"` | |
| `/hub` | `channel_chat ".hub"` -> `join hall` | pose snapped to `(70.7053, 65.0, 64.4698)`, yaw `1.5707964` |





## Client fields (2001) used by the family

| field | 1602 | 2001 | evidence |
|---|---:|---:|---|
| position | 0x14550 | 0x19D9C | entities.md; teleport routine alignment |
| previous position | 0x1455C | 0x19DA8 | same alignment |
| velocity | 0x14568 | 0x19DB4 | same alignment |
| yaw | 0x14574 | 0x19DC0 | same alignment |
| pitch | 0x14578 | 0x19DC4 | same alignment |
| health | 0x145A4 | 0x19DF0 | offsets.md |
| hurt cooldown | 0x145AC | 0x19DF8 | mode_apply + damage alignments agree |
| dead | 0x1460C | 0x19E58 | damage alignment |
| fly toggle | 0x1460B | 0x19E57 | adjacent to dead; teleport writes it |
| spawn point | 0x1474C | 0x19EA4 | offsets.md |
| spawn z | 0x14754 | 0x19EAC | offsets.md |
| respawn point | 0x14404 | 0x19CAC | offsets.md |
| respawn z | 0x1440C | 0x19CB4 | offsets.md |
| realm discriminant | 0x8570 | 0x6DC0 | offsets.md (/home gate `cmp dword [rbx+0x6dc0],1`) |
| magic mirror cap | 0x8568 | 0x6DB8 | offsets.md |
| coins | 0x12F68 | 0xD6E8 | offsets.md |
| fly capability | 0x14DF5 | 0x1A3E9 | mode_apply alignment (offsets.md) |
| fly capability 2 | 0x14DF6 | 0x1A3EA | mode_apply alignment |
| connection state | 0x8328 | 0x6B08 | damage + mode_apply alignments agree |
| online roster ptr | 0xAC00 | 0xB730 | .tpa handler alignment (0x1400E6540 <-> 0x140104460) |
| online roster count | 0xAC08 | 0xB738 | same |
| roster record stride | 0x50 | 0x50 | 2001 .tpa handler loop `add rdi,0x50` |
| roster name ptr/len | +0x40/+0x48 | +0x40/+0x48 | same loop |
| roster id | +0x20/+0x28 | +0x20/+0x28 | `lea rdx,[rdi+0x20]` at 0x14010456C |

The same table with the field-shift summary lives in
[`docs/tooling/OFFSETS.md`](../../tooling/OFFSETS.md#build-2001-offsets).

## Not yet placed

- DeathOrigin record (1602 client+0x13E40, realm len +0x10, ptr +0x18) - no 2001 evidence yet.
- Current realm key (1602 client+0x1CC0/0x1CD8/0x1CE0) - candidate 0xEB50/0xEB68/0xEB70 from one alignment (12/17 votes), not trusted.
- Remote-player render entry (1602 client+0x1180 count +0x1188, id +0x58/+0x60, pose entry-0x10).
- spectator flag (1602 client+0xB551): 0xB550->0xB354, 0xB552->0xB357, 0xB553->0xB358 documented; 0xB551 lies between.

## Cave map corrections

- `.xdata` file-backed spare is 0xAC; the mapped page tail (0x1433C5C00..0x1433C6000) is only
  zero *at runtime*, its file bytes are .idata raw data. A stub longer than 0xAC is fine in
  memory mode but a `--copy` build would write over .idata raw data, so this port keeps the
  main stub <= 0xAC.
- `.idata` spawn+gold: `build_pbmod` requires `len(spawn)+len(gold) <= 0x104` and gold at
  `icave+len(spawn)`; the gold stub goes directly after the spawn stub (0x1433CC2FC+len)
  and must be a small jump/relocated piece. It cannot sit at `+0x104` as an earlier
  cave-map proposal said.
