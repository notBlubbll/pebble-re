# Command-family 2103 anchors (slash-prefix / tp / back / summon / god / hub-speed)

Target: 2103 `Pebble.exe`, SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`,
54,910,976 bytes, image base `0x140000000`, `SizeOfImage 0x3464000`, PE timestamp
2026-12-21 09:28:37 UTC.  Baseline 2001: `25bc1854...` (see
[`commands-anchors.md`](../2001/commands-anchors.md)); per-patch drift is in the
generated report `.opencode-findings/2103/drift.md`.

This sheet is the anchor set the 2103 command-chain port was built from.  Every VA
below was re-derived on the 2103 exe (drift candidate + disassembly/decompilation
proof), never copied from 2001.

## Anchors (2103 VA + evidence)

| name | 2001 | 2103 | evidence |
|---|---:|---:|---|
| chat-submit function | 0x140079310 | **0x1400788F0** | identical prologue (`push r15..rbx; sub rsp,0x5e8; movaps/movdqa xmm6-15`); whole function shifted -0xA20; .pdata size 0x26C2 -> 0x26D7 |
| chat-submit main hook (call trim) | 0x14007938D | **0x14007896D** | drift `moved` (unique normalized match ±16); bytes `e8 de 3e 46 01` = `call 0x1414DC850` |
| trimmer | 0x1417E3320 | **0x1414DC850** | the displaced call target above; function fingerprint `56 57 55 ...` |
| chat resume contract | 0x140079392 | **0x140078972** | `mov [rsp+0x190], rax; mov [rsp+0x198], rdx` |
| tp-command hook | 0x1400793A2 | **0x140078982** | drift `moved`; bytes `48 85 d2 0f 84 5d 04 00 00` |
| WorldEdit router hook | 0x1400793AB | **0x14007898B** | drift `moved`; bytes `48 89 c6 48 89 d7` |
| hub-speed dispatcher call | 0x1400793BA | **0x14007899A** | drift `moved`; `e8 11 77 38 00` = `call 0x1404000B0` |
| back-command hook | 0x1400793BF | **0x14007899F** | drift `moved`; bytes `84 c0 0f 85 41 04 00 00` |
| chat display path | 0x140079466 | **0x140078A46** | drift (god-mode chat hook) `moved`; `lea rax, [rsp+0x190]` |
| decline mark hook | 0x14007946E | **0x140078A4E** | drift `moved`; bytes `48 89 84 24 c0 03 00 00` |
| mark resume | 0x140079476 | **0x140078A56** | fall-through after the displaced store |
| chat epilogue | 0x140079808 | **0x140078DE8** | shared return block (`movaps xmm6-15; add rsp,0x5e8; pops`) |
| printer (chat append) | 0x1403243D0 | **0x14032BDB0** | the call at 0x140078A97 on the display path |
| chat formatter | 0x1425BF3F0 | **0x142622C60** | the call at 0x140078A7C (message struct build) |
| mode apply | 0x140387750 | **0x14038EC40** | 0x395-byte function, 196/196 instruction alignment with 2001; 20/20 shared `src/dungeon_view.rs` panic locations (function span 0x14037EFB0..0x14038EFE4) |
| stock dispatcher entry | 0x1403F6350 | **0x1404000B0** | drift `moved` (k-mer 9/10); prologue `41 57 41 56 41 55` |
| T-chat `/` test | 0x14004D9AC | **0x14004CE90** | drift `moved`; bytes `41 80 3e 2f 0f 85 d7 04 00 00` |
| T-chat command block | 0x14004D9B6 | **0x14004CE9A** | `mov rcx,rdi; mov rdx,r14; mov r8,r15` |
| T-chat chain call | 0x14004D9BF | **0x14004CEA3** | drift `moved`; `e8 48 ba 02 00` = `call 0x1400788F0` |
| T-chat plain-chat target | 0x14004DE90 | **0x14004D371** | the `jne` target of the `/` test (`mov rcx,r14; mov rdx,r15; call trim`) |
| T-chat cleanup | 0x14004FF78 | **0x14004F45F** | the `jmp` target after the chain call |
| plain send site | 0x14004FBB5 | **0x14004F083** | same shape: `cmp byte [rdi+0xc969],0; je ...; lea rcx,[rdi+0x186b2]; call 0x1400FBCD0; movzx ecx,[rdi+0x186c4]`; kept for the key set, not installed |
| send resume | 0x14004FBBC | **0x14004F08A** | |
| per-tick site (speed block) | 0x14033B87F | **0x1403434EF** | `mov rcx,[r15+0xd6f0]; mov rdx,[r15+0xd320]; cmp rcx,rdx; jae` after `movss [r15+0x19dd8]/[r15+0x19ddc]`; the 2103 twin of the 2001 speed/tick block |
| per-tick resume | 0x14033B886 | **0x1403434F6** | next instruction |
| `/clearchat` literal | 0x1426ADE31 | **0x142710E39** | literal search (second copy at 0x14272E90A) |

## Chain layout in 2103

`0x1400788F0` (client in rbx; text/len in rsi/rdi after trim; the T-chat call passes
rcx=client, rdx=text, r8=len):

```
0x140078964  mov rbx, rcx          ; client
0x140078967  mov rcx, rdx          ; text
0x14007896A  mov rdx, r8           ; len
0x14007896D  call 0x1414DC850      <-- slash-prefix main hook (5 bytes e8 de 3e 46 01)
0x140078972  mov [rsp+0x190], rax
0x14007897A  mov [rsp+0x198], rdx
0x140078982  test rdx, rdx         <-- tp-command hook (9 bytes)
0x140078985  je 0x140078DE8
0x14007898B  mov rsi, rax          <-- WorldEdit router hook (6 bytes)
0x14007898E  mov rdi, rdx
0x140078991  mov rcx, rbx
0x140078994  mov rdx, rax
0x140078997  mov r8, rdi
0x14007899A  call 0x1404000B0      ; dispatcher (only caller)
0x14007899F  test al, al          <-- back-command hook (8 bytes)
0x1400789A1  jne 0x140078DE8
0x1400789A7  cmp byte [rsi], '/'
```

The resume contract is unchanged: `0x140078972` treats **rax = text pointer,
rdx = length**.  Every 2103 stub that resumes there restores both from rsi/rdi.

### T-chat input routing

The plain T-chat send path is inside `0x14004A810..0x140054D34`
(`src/artscreen.rs:890` region):

```
0x14004CE90  cmp byte [r14], '/'  ; 10 bytes, hook
0x14004CE94  jne 0x14004D371      ; plain chat
0x14004CE9A  mov rcx, rdi
0x14004CE9D  mov rdx, r14
0x14004CEA0  mov r8, r15
0x14004CEA3  call 0x1400788F0
0x14004CEA8  jmp 0x14004F45F
```

The routing stub (`mov al,[r14]; and al,0xfe; cmp al,0x2e; jne chat; jmp command`)
widens the test to `.` as well.

## Cave allocation (who owns what)

All caves are `runtime-verified` zero in the 2103 cave map
([`caves.md`](caves.md)).  File-backed zero extents were re-measured on the
pristine exe; a stub that needs a zero `original` must stay inside the
file-backed part (a middle section's mapped tail is zero at runtime but not in
the file, so `pbmod`/`memory_patch` original checks fail there).

| family | VA | file-zero | owner / slots |
|---|---:|---:|---|
| `xdata_padding` | 0x143432868 | 0x198 | slash-prefix: main stub +0x00 (0x7E), shared handler router +0x80 (0x1A), T-chat route stub +0x9A (0x12), helper piece +0xB0 |
| `text_padding` | 0x142645970 | 0x90 | slash-prefix: helper piece +0x00..0x6B (hub-online-list-style shares this cave) |
| `data_padding` | 0x1426DE940 | 0xC0 | slash-prefix: helper piece +0x00..0xBF |
| `rdata_padding` | 0x142EC53AC | 0x130 | slash-prefix: local-command table +0x00 (0x70), helper data +0x70 (0x70), helper piece +0xE0 (0x50) |
| `pdata_padding` | 0x143246C40 | 0xF0 | slash-prefix: local scan +0x00 (0x74), send replay +0x7A, send stub +0x90, miss router +0xC0 (6), helper piece +0xC6 |
| `reloc_tail` | 0x143463A00 | mapped | tp +0x000, god +0x110, slash clear +0x300, WE router +0x398, trampoline +0x427, decline mark +0x460, decline call +0x498, decline slots +0x4D0/+0x4D8/+0x4E0, helper piece +0x4E8..0x600 |
| `idata_padding` | 0x143439318 | 0xE8 | slash-prefix: spawn stub +0x00 (0x60), gold jump +0x60 (5), helper piece +0xC0 (0x23) |
| `rsrc_padding` | 0x143449580 | 0x80 | slash-prefix: WorldEdit stub +0x00 (0x5F), helper piece +0x5F (0x20) |
| `tls_padding` | 0x14343A010 | 0x1F0 | hub-speed shares it; slash-prefix: slot client +0x19A, site +0x1A2, cont +0x1A8, dispatch-decline stub +0x1C0 (0x13) |

### The helper move

The 2103 `.reloc` mapped tail is 0x600 (2001: 0x800).  After tp +0, god +0x110,
clear +0x300, router +0x398, trampoline +0x427, the decline stubs and the
helper's first piece, only ~0x118 is left there, and no single remaining cave
holds the whole helper (0x3B0 logical bytes).  The helper is therefore assembled
as **one logical instruction stream** and placed across several zero caves:

| piece | VA | bytes |
|---|---:|---:|
| 1 | 0x143463EE8 (.reloc tail) | 0x117 |
| 2 | 0x143432918 (.xdata) | 0xD9 |
| 3 | 0x1426DE940 (.data padding) | 0xBF |
| 4 | 0x142EC548C (.rdata padding) | 0x50 |
| 5 | 0x1434393D8 (.idata) | 0x23 |
| 6 | 0x143246D06 (.pdata) | 0x26 |
| 7 | 0x1434495DF (.rsrc) | 0x20 |
| 8 | 0x142645970 (.text padding) | 0x6B |
| data | 0x142EC541C (.rdata padding) | 0x70 |

Each non-final piece ends with a 5-byte `jmp rel32` bridge (0x23 bytes total);
`HELPER_SIZE = 0x443`.  All internal references are rel32 and are recomputed
against the physical addresses by `_Asm.place`; nothing embeds an absolute
image pointer.  Split points are instruction starts that no `jcc rel8` crosses.
The helper entry is piece 1; the tick entry is 0x142EC54D0.

## Local-command table (row API)

Unchanged from 2001, but the table now lives at `0x142EC53AC` (`.rdata` padding,
7 rows x 16 bytes):

```
+0   u8   prefix length (0 = unused row)
+1   u8   reserved
+2   ..   prefix, case-insensitive, WITHOUT the leading '.'/'/'
+12  i32  handler address relative to this row's runtime address
```

`slash.make_local_row(index, prefix, handler, table_address=...)` builds a row;
`build_pbmod.local_rows(bridge, target)` resolves the slash-prefix table **for the
target build** and emits `local-row-<prefix>` patches.  Row indices are the 2001
ones (`LOCAL_ROWS = godmode 0, god 1, heal 2, back 3, kill 4, summon 5, s 6`) so
god-mode/back/summon keep their claims; the handler must be row-relative (ASLR).

## Client fields (2103) used by the family

| field | 2001 | 2103 | evidence |
|---|---:|---:|---|
| position | 0x19D9C | 0x19D3C | mode_apply + chain instruction alignment |
| previous position | 0x19DA8 | 0x19D48 | same |
| velocity | 0x19DB4 | 0x19D54 | same |
| yaw | 0x19DC0 | 0x19D60 | chain alignment (`movss [rbx+...]`) |
| pitch | 0x19DC4 | 0x19D64 | chain alignment (`mov dword [rbx+...],0`) |
| spawn point | 0x19EA4 | 0x19E44 | chain alignment |
| spawn z | 0x19EAC | 0x19E4C | chain alignment |
| respawn point | 0x19CAC | 0x19C4C | adjacent-pair pattern `f2 0f 10 8a .. f3 0f 10 82 (..+8)` |
| respawn z | 0x19CB4 | 0x19C54 | same |
| realm discriminant | 0x6DC0 | 0x6D00 | `83 bf .. .. .. .. ff; 0f 84; 48 8d 8f <same>` in the T-chat function (2001 twin at 0x14004AC69) |
| coins | 0xD6E8 | 0xD6F8 | `8b be ..; c7 86 <same> 00..` reset pattern (2001 twin 0x1403185C7) |
| fly capability | 0x1A3E9 | 0x1A389 | mode_apply alignment (and capability 2 0x1A3EA -> 0x1A38A) |
| fly toggle | 0x19E57 | 0x19DF7 | mode_apply + chain alignment |

The struct is not shifted by one delta: `0x6DC0 -> 0x6D00` (-0xC0), the `0x19Dxx`
block -0x60, `0xD6E8 -> 0xD6F8` (+0x10).

## Unported / not installed

- `TELEPORT` (2001 0x14007C050): not used by slash-prefix's own stubs; tp-command
  owns it.
- The extra player-state zeroing in the 2001 spawn stub (`client+0x19DE8`,
  `0x193B8`, `0x19B68/78/88/98`, `0x19D94`, `0x19E44`, `0x19E4C`) is **not**
  ported: those offsets have no 2103 evidence beyond the proved block, so the
  stub resets only position/previous/velocity.  Documented, not guessed.
- The plain send-site stub (`SEND_HOOK` -> `SEND_STUB`) is built and tested but
  not installed by `build_pbmod`, exactly as on 2001.

## Notes for the other 2103 mod owners

- `tp-command`: `.reloc` tail +0x000 is unchanged; your chat hook is
  0x140078982 (tp stub entry), dispatcher call 0x14007899A.
- `god-mode`: `.reloc` tail +0x110 is unchanged; chat hook 0x140078A46, mark
  hook 0x140078A4E; rows 0/1/2 are yours.  Printer is 0x14032BDB0.
- `back-command`: rows 3/4; chat hook 0x14007899F; epilogue 0x140078DE8.
- `summon-1602`: rows 5/6; `.rdata_summon_table` is 0x142EC5788.
- `hub-speed`: the tick/speed block is 0x1403434DD (`movss [r15+0x19dd8]`),
  stat hook +0x12 -> 0x1403434EF, resume 0x1403434F6; the replayed instruction is
  `mov rcx,[r15+0xd6f0]`.  `.tls` slots +0x19A.. are taken by slash-prefix.
- `styled-chat-format` / `chat-notice`: printer 0x14032BDB0; the formatter on the
  display path is 0x142622C60.
- `creative-unlocker`: dispatcher 0x1404000B0.
- `hub-online-list-style`: `.text` padding is shared - slash-prefix takes
  +0x00..0x6B.
