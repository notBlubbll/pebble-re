# /music - Pebble 2026121207

Target (read-only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
Repo cwd: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`. VAs are 1207 image-base VAs
(`0x140000000`). Binary citation convention: `Pebble.exe @ VA 0x... (file 0x...)` followed by the
verbatim objdump instruction lines - a binary has no line numbers, so the quoted instruction bytes
are the snippet proof (same role as a file:line quote for text sources).

## Executive summary

`/music` exists in the 1207 build as help entry 59 and as a real top-level command: it is matched in
the general slash-command dispatcher (function `0x1400685e0`) inside the length-5 match chain at
`0x14006a1b5`, which jumps to handler `0x14006dbc0`; that handler tail-calls the command body
`0x1400819b0`. The body parses exactly four subcommands - `play [where]`, `stop`, `zone [z]`,
`rescan` - and any other subcommand falls through to the no-argument status display. There is **no
privilege, gamemode, realm or mirror gate** on the whole path; the only conditions are token parsing
and (for `play`) a non-empty track collection. `/music` is **purely local**: it is absent from both
static multiplayer command arrays and the body performs no network I/O. It reads the current track
state (`client+0x6670` handle, `+0x6678` track name, `+0x6690` where), writes a pending "where"
String (`+0x6748/+0x6750/+0x6758`), a pending-change flag (`+0x6820`), a PRNG state (`+0x6808`) and a
random float (`+0x6814`) on stop, and writes the zone override byte (`+0x6cd9`) for `zone`.
Feedback is printed through the local chat printer `0x14021c670` using the custom
length-prefixed template format (`0x141e5d5e0` / filler `0x141e69580`).

## 1. Existence and syntax

Built-in help entry 59 (0-based index 59, the 60th row pair) in the 78-entry static help table.
The inventory records it verbatim:

> `.opencode-findings/command-inventory-1207.md:105`
> `59 /music [play [where]|stop|rescan|zone z]              - music: what is on; play one now; stop; look for new files; zone boss|silence|dungeon|none`

So the documented grammar is:

- `/music` - show what is on
- `/music play [where]` - play one now, optionally from a named category
- `/music stop` - stop
- `/music rescan` - look for new files
- `/music zone z` - set a music zone, `z` in `boss|silence|dungeon|none`

No separate `Usage: /music ...` literal was found; the invalid-`where` feedback in section 7 is the
only in-binary guidance beyond the help row. The command is also still listed as pending work in the
repo snapshot: `docs/COMMANDS.md:150` - "`/fireflies`, `/bugs`, `/glassfx`, `/chime`, `/music`,
`/birds`, `/spawnpoint`,".

## 2. Dispatch path (branch addresses)

1. **Length-5 chain -> music match.** The dispatcher lowercases the first token and selects a match
   chain by its length; length 5 enters the chain at `0x14006a108` (the same chain the `/clear`
   report documents: `.opencode-findings/command-1207-clear.md:68-71` gives the jump-table entry and
   chain base). The `music` match is:

   ```
   Pebble.exe @ VA 0x14006a1b5 (file 0x695b5):
     14006a1b5: b8 6d 75 73 69        mov    $0x6973756d,%eax        ; "musi"
     14006a1ba: 41 33 06              xor    (%r14),%eax
     14006a1bd: 41 0f b6 4e 04        movzbl 0x4(%r14),%ecx
     14006a1c2: 83 f1 63              xor    $0x63,%ecx              ; 'c'
     14006a1c5: 09 c1                 or     %eax,%ecx
     14006a1c7: 0f 84 f3 39 00 00     je     0x14006dbc0
   ```

2. **Handler stub.** `0x14006dbc0` passes the client (`rsi`), the still-live token vector (`rdx`) and
   the argument count (`[rsp+0x40]`) to the command body, then rejoins the common epilogue:

   ```
   Pebble.exe @ VA 0x14006dbc0 (file 0x6cfc0):
     14006dbc0: 48 89 f1                mov    %rsi,%rcx
     14006dbc3: 4c 8b 44 24 40          mov    0x40(%rsp),%r8
     14006dbc8: e8 e3 3d 01 00          call   0x1400819b0
     14006dbcd: e9 8f eb ff ff          jmp    0x14006c761
   ```

3. **Command body `0x1400819b0`** (file `0x80db0`). A token is a `&str` pair `(ptr at +0, len at +8)`;
   `r8` is the number of argument tokens after `music`.

## 3. Subcommand grammar (every form)

Entry:

```
Pebble.exe @ VA 0x1400819d3:
  1400819d3: 4d 85 c0                test   %r8,%r8
  1400819d6: 0f 84 f7 00 00 00       je     0x140081ad3          ; no args -> status
  1400819dc: 48 8b 02                mov    (%rdx),%rax          ; token0 ptr
  1400819df: 48 8b 4a 08             mov    0x8(%rdx),%rcx        ; token0 len
  1400819e3: 48 83 f9 04             cmp    $0x4,%rcx
  1400819e7: 0f 84 c2 00 00 00       je     0x140081aaf          ; len 4: play/stop/zone
  1400819ed: 48 83 f9 06             cmp    $0x6,%rcx
  1400819f1: 0f 85 dc 00 00 00       jne    0x140081ad3          ; other -> status
```

Length-4 comparison block:

```
Pebble.exe @ VA 0x140081aaf:
  140081aaf: 81 38 70 6c 61 79       cmpl   $0x79616c70,(%rax)   ; "play"
  140081ab5: 0f 84 90 01 00 00       je     0x140081c4b
  140081abb: 81 38 73 74 6f 70       cmpl   $0x706f7473,(%rax)   ; "stop"
  140081ac1: 0f 84 a0 01 00 00       je     0x140081c67
  140081ac7: 81 38 7a 6f 6e 65       cmpl   $0x656e6f7a,(%rax)   ; "zone"
  140081acd: 0f 84 72 02 00 00       je     0x140081d45
```

Length-6 comparison (`rescan`):

```
Pebble.exe @ VA 0x1400819f7:
  1400819f7: b9 72 65 73 63          mov    $0x63736572,%ecx     ; "resc"
  1400819fc: 33 08                   xor    (%rax),%ecx
  1400819fe: 0f b7 40 04             movzwl 0x4(%rax),%eax
  140081a02: 35 61 6e 00 00          xor    $0x6e61,%eax         ; "an"
  140081a07: 09 c8                   or     %ecx,%eax
  140081a09: 0f 85 c4 00 00 00       jne    0x140081ad3
```

Resulting forms and behaviours:

| form | branch | behaviour |
|---|---|---|
| `/music` | `0x140081ad3` | status display (section 7) |
| `/music play` | `0x140081c4b` | choose default where, validate, queue |
| `/music play <where>` | `0x140081c4b` -> `0x140081f8c` | use token1 as where, validate, queue |
| `/music stop` | `0x140081c67` | free pending where, set flag, advance RNG, print |
| `/music rescan` | `0x140081a0f` | rescan music folder, print count + path |
| `/music zone` | `0x140081d45`, `r8==1` -> `0x140081d6f` | display current zone |
| `/music zone <z>` | `0x140081d45`, parse via `0x141188800` | set/clear override, print |
| `/music <anything else>` | fallthrough `0x140081ad3` | silently shows status (no "unknown subcommand" error) |

Extra tokens are ignored: only token1 is ever read (`0x140081f8c`-`0x140081f9f`); `stop`, `rescan`
and `zone` never read past token1. Sub-argument matching is an exact byte comparison against
lowercase literals, so it is case-sensitive unless the tokenizer already lowercases all tokens
(the dispatcher only provably lowercases the command name; see
`.opencode-findings/command-1207-clear.md:62-66` - "It strips the leading `/` ... splits the rest
into tokens ... lowercases the first token into a `String`"). Uppercase sub-arguments are UNKNOWN.

## 4. Zone vocabulary

`/music zone <z>` parses token1 with `0x141188800(ptr,len)`:

```
Pebble.exe @ VA 0x140081d4b:
  140081d4b: 48 8b 4a 10             mov    0x10(%rdx),%rcx      ; token1 ptr
  140081d4f: 48 8b 52 18             mov    0x18(%rdx),%rdx      ; token1 len
  140081d53: e8 a8 6a 10 01          call   0x141188800
```

Parser `0x141188800` (file `0x1187c00`): returns `0xff` for any length outside 3..8, otherwise a
length-dispatched comparison (jump table `0x14220b548`; entries: len3->`0x14118881c`,
len4->`0x14118885a`, len5->`0x14118887f` (the bare `ret`, i.e. invalid), len6->`0x14118887f`,
len7->`0x141188834`, len8->`0x141188880`).

```
Pebble.exe @ VA 0x14118885a (len 4):
  14118885a: 81 39 6e 6f 6e 65       cmpl   $0x656e6f6e,(%rcx)   ; "none"
  141188860: 74 36                   je     0x141188898         ; xor eax,eax; ret -> 0
  141188862: 81 39 62 6f 73 73       cmpl   $0x73736f62,(%rcx)   ; "boss"
  141188868: 74 31                   je     0x14118889b         ; mov $2,%al; ret
  14118886a: 81 39 66 61 73 74       cmpl   $0x74736166,(%rcx)   ; "fast"
  141188870: 74 2c                   je     0x14118889e         ; mov $3,%al; ret
  141188872: 81 39 68 75 73 68       cmpl   $0x68737568,(%rcx)   ; "hush"
  141188878: 0f 95 c0                setne  %al
  14118887b: f6 d8                   neg    %al
  14118887d: 0c 04                   or     $0x4,%al             ; equal -> 4, else 0xff

Pebble.exe @ VA 0x141188834 (len 7):
  141188834: b8 64 75 6e 67          mov    $0x676e7564,%eax    ; "dung"
  14118883b: ba 67 65 6f 6e          mov    $0x6e6f6567,%edx    ; "geon"
  141188845: 74 4e                   je     0x141188895         ; mov $1,%al; ret
  141188847: b8 73 69 6c 65          mov    $0x656c6973,%eax    ; "sile"
  14118884e: ba 65 6e 63 65          mov    $0x65636e65,%edx    ; "nce"
  141188858: eb 1e                   jmp    0x141188878         ; equal -> 4

Pebble.exe @ VA 0x141188880 (len 8):
  141188880: 48 b8 62 6f 73 73 66 61 73 74   movabs $0x7473616673736f62,%rax  ; "bossfast"
  14118888a: 48 39 01                cmp    %rax,(%rcx)
  14118888d: 0f 95 c0                setne  %al
  141188890: f6 d8                   neg    %al
  141188892: 0c 03                   or     $0x3,%al             ; equal -> 3
```

Proven input -> value mapping:

| input | value |
|---|---|
| `none`, `off` | 0 |
| `dungeon` | 1 |
| `boss` | 2 |
| `fast`, `bossfast` | 3 |
| `silence`, `hush` | 4 |
| anything else (incl. every 5- and 6-char word) | `0xff` |

Handler semantics for the parsed value (all in `0x140081d45`-`0x140081ec3`):

- value `0` (`none`/`off`): writes `0xff` to `[client+0x6cd9]` (clears the override), then prints the
  effective zone.
- value `0xff` (invalid): writes nothing, prints the current zone (no error message).
- value `1..4`: writes it to `[client+0x6cd9]`, then prints it.

The printed name comes from the zone enum's `Display` at `0x14034a800`, which indexes a name table:

```
Pebble.exe @ VA 0x14034a800:
  14034a800: 0f b6 09                movzbl (%rcx),%ecx
  14034a806: 48 8d 15 1b 09 c0 01    lea    0x1c0091b(%rip),%rdx   # 0x141f4b128
  14034a80d: 44 0f b6 04 11          movzbl (%rcx,%rdx,1),%r8d
  14034a812: 4c 8d 0d 17 09 c0 01    lea    0x1c00917(%rip),%r9    # 0x141f4b130
  14034a819: 49 63 14 89             movslq (%r9,%rcx,4),%rdx
  14034a81d: 4c 01 ca                add    %r9,%rdx
```

Resolved name table (`0x141f4b128` lengths, `0x141f4b130` offsets): index 0 `None`, 1 `Dungeon`,
2 `Boss`, 3 `BossFast`, 4 `Silence`; adjacent entries continue with other theme names
(`Human`, `Goblin`, `Sky`, `Hell`, `Void`, `Storm`, `Frog`, `Plain`, `Analogous`, ...), i.e. this is a
shared music-theme enum, of which `/music zone` can only set 0..4. So `/music zone boss` prints
`§7Music zone: Boss.`.

Display source value: `eax = [client+0x6cd9]`; if `[client+0x6ccc]` (f32) is `> 0`, then when the
override is `0xff` the value `[client+0x6cd8]` (the dimension-derived zone) is shown instead
(`0x140081d6f`-`0x140081d90`). If `[0x6cd9] == 0xff` and `[0x6ccc] <= 0`, `Display` is called with
`0xff`, which indexes past the name table - an unchecked edge case (UNKNOWN whether reachable).

## 5. `play [where]` vocabulary

After choosing the where token, `0x140081f8c` validates it against a length jump table
(`0x141f1bf1c`, lengths 3..9) and inline byte compares. Proven accepted names:

| name | compare site |
|---|---|
| `any` | `0x140081fc2` (`xor $0x6e61` + `xor $0x79`) |
| `day` | `0x140081fda` (`xor $0x6164` + `xor $0x79`) |
| `night` | `0x140081ff7` (`$0x6867696e` + `$0x74`) |
| `title` | `0x14008200d` (`$0x6c746974` + `$0x65`) |
| `dimension` | `0x140082020` (`movabs $0x6f69736e656d6964` + `$0x6e`) |
| `cave`, `deep`, `boss` | `0x140082043` (`cmpl $0x65766163` / `$0x70656564` / `$0x73736f62`) |
| `portal` | `0x140082068` (`$0x74726f70` + `$0x6c61`) |
| `morning` | `0x14008207b` (`$0x6e726f6d` + `$0x676e696e` at +3) |
| `village` | `0x140082092` (`$0x6c6c6976` + `$0x6567616c` at +3) |
| `dungeon` | `0x1400820a9` (`$0x676e7564` + `$0x6e6f6567` at +3) |

Example:

```
Pebble.exe @ VA 0x140082043:
  140082043: 81 3b 63 61 76 65       cmpl   $0x65766163,(%rbx)   ; "cave"
  140082049: 0f 84 10 01 00 00       je     0x14008215f
  14008204f: 81 3b 64 65 65 70       cmpl   $0x70656564,(%rbx)   ; "deep"
  140082055: 0f 84 04 01 00 00       je     0x14008215f
  14008205b: 81 3b 62 6f 73 73       cmpl   $0x73736f62,(%rbx)   ; "boss"
  140082061: 75 5d                   jne    0x1400820c0
```

Default where for bare `/music play`:

- if `[client+0x88d0]` (a `&str` ptr, len at `+0x88d8`) is non-null, use that string
  (`0x140081c4b`-`0x140081c62`);
- else if `[client+0x7fe0] != -1`: `title` when `[client+0x8135] == 3`, otherwise `dimension`
  (`0x140081de0`-`0x140081e10`);
- else if `[client+0xe95c] (f32) > const 0x141f1bef0`: time-of-day choice between `day`,
  `morning`, `night` from the `[client+0xe950]` (f64) computation (`0x140081e51`-`0x140081f86`);
- else `cave` when `[client+0xe62c] < const 0x141f1bf18`, otherwise `deep`
  (`0x140081e26`-`0x140081e4c`).

## 6. Local vs multiplayer routing

- `/music` is **not** in either static multiplayer command array (`0x1422182f0` /
  `0x142218418`, inventory section 2), and the body `0x1400819b0` calls no network code. Its callees
  are only: the music-folder helpers `0x1411ae5e0` (rescan) and `0x1411aaae0` (path -> String), the
  template formatter `0x141e5d5e0`/`0x141e69580`, the local chat printer `0x14021c670`, the zone
  parser `0x141188800`, the where-list joiner `0x140df5120`, allocator/free
  `0x1413541a0`/`0x1413541b0`/`0x1413541e0`, `memcpy` `0x141e7ed60`, and float math helpers.
- Unmatched commands are answered locally (default target prints `Unknown command`), so `/music`
  is intercepted client-side and never sent to a server. Server-side effects: none.

## 7. Gates

**None.** The music match at `0x14006a1b5` jumps straight to `0x14006dbc0` -> `0x1400819b0` with no
condition between the compare and the handler. `0x1400819b0` reads no privilege/owner byte
(`client+0x3790`), no mirror/realm capability (`client+0x3bc0`/`0x3bc8`) and no gamemode field. The
only conditional gates are:

- argument parsing (`r8 == 0` -> status; token length 4/6 -> subcommand match);
- `play` requires the track collection at `[client+0x67c8]`/`[client+0x67e0]` to be non-empty
  (total length sum non-zero, `0x14008215f`-`0x1400821df`), else it prints the "No music yet"
  message and queues nothing;
- the where string must be in the vocabulary of section 5.

Upstream input conditions are the generic ones (non-empty message starting with `/`).

## 8. State read / written (client-relative offsets)

| offset | use in this command | R/W |
|---|---|---|
| `+0x65f8` | music folder path (String/PathBuf), used by status and rescan | read |
| `+0x6670` | current track handle/id, `-1` = none | read |
| `+0x6678` | current track name `&str` (16-byte ptr/len) | read |
| `+0x6690` | current where/zone `&str` (16-byte ptr/len) | read |
| `+0x6748` | pending where: tag/len (`-1` = none) | read/written |
| `+0x6750` | pending where: heap pointer | read/freed/written |
| `+0x6758` | pending where: capacity | written |
| `+0x67c8` | track collection data pointer | read |
| `+0x67e0` | track collection length | read |
| `+0x6808` | u64 PRNG state | read/written (stop) |
| `+0x6814` | f32 random value | written (stop) |
| `+0x6820` | u8 pending-change flag | written (stop: 1; play: 1 only if a track is playing) |
| `+0x6cd9` | u8 zone override (`0xff` = none/auto) | read/written (zone) |
| `+0x6cd8` | zone id used for display when `+0x6ccc > 0` | read |
| `+0x6ccc` | f32 zone weight/volume (role INFERRED) | read |
| `+0x88d0`/`+0x88d8` | default where `&str` ptr/len for bare `play` | read |
| `+0x7fe0` | qword dimension id, `-1` = none | read |
| `+0x8135` | u8 world kind, compared with 3 | read |
| `+0xe95c`, `+0xe950`, `+0xe62c` | f32/f64 context values for the default where (time/weather roles INFERRED) | read |

Stop writes and RNG:

```
Pebble.exe @ VA 0x140081c67:
  140081c67: 48 8b 96 48 67 00 00    mov    0x6748(%rsi),%rdx
  140081c6e: 48 83 fa ff             cmp    $0xffffffffffffffff,%rdx
  140081c72: 74 17                   je     0x140081c8b
  140081c74: 48 85 d2                test   %rdx,%rdx
  140081c77: 74 12                   je     0x140081c8b
  140081c79: 48 8b 8e 50 67 00 00    mov    0x6750(%rsi),%rcx
  140081c80: 41 b8 01 00 00 00       mov    $0x1,%r8d
  140081c86: e8 25 25 2d 01          call   0x1413541b0          ; free
  140081c8b: 48 c7 86 48 67 00 00 ff ff ff ff  movq $0xffffffffffffffff,0x6748(%rsi)
  140081c96: c6 86 20 68 00 00 01    movb   $0x1,0x6820(%rsi)
```

```
Pebble.exe @ VA 0x140081ca4:
  140081ca4: 49 b8 a5 78 6c aa cc 8d 35 2d  movabs $0x2d358dccaa6c78a5,%r8
  140081cae: 49 b9 c9 ac 2e 96 93 4b b8 8b  movabs $0x8bb84b93962eacc9,%r9
  ...
  140081cfb: 48 89 8e 08 68 00 00       mov    %rcx,0x6808(%rsi)
  140081d0a: f3 0f 11 96 14 68 00 00    movss  %xmm2,0x6814(%rsi)
```

Play queue writes:

```
Pebble.exe @ VA 0x14008226c:
  14008226c: 48 89 be 48 67 00 00    mov    %rdi,0x6748(%rsi)
  140082273: 4c 89 b6 50 67 00 00    mov    %r14,0x6750(%rsi)
  14008227a: 48 89 be 58 67 00 00    mov    %rdi,0x6758(%rsi)
  140082281: 48 83 be 70 66 00 00 ff cmpq   $0xffffffffffffffff,0x6670(%rsi)
  140082289: 74 07                   je     0x140082292
  14008228b: c6 86 20 68 00 00 01    movb   $0x1,0x6820(%rsi)
```

The actual audio start/stop is not performed here: the command only updates pending state; the
music player that consumes `+0x6820`/`+0x6748` was not traced (UNKNOWN, INFERRED). The persisted
`music-history.txt` is written by the player, not by this command:

> `docs/SAVES.md:267`: `| music-history.txt | persisted, appended as tracks play |`
> `docs/SAVES.md:212-213`: "The adjacent literal `music-history.txt` sits at `0x21343ca` next to `music: can't play {}: {}`."
> `_re/decompiled/sub_140b4a500__140b4a500.c:36`: `sub_140dfb6f0(&var_100, var_110, i_3, ", music-history.txt", 2)`

## 9. Feedback messages (exact)

The formatter `0x141e5d5e0` (filler `0x141e69580`) consumes a custom template: repeated
`[length byte][literal bytes]`, where a literal length `0xc0 <n>` is an escaped length `n`, and
`0xc0` alone inserts the next argument. `0x00` ends the template. Proof from the filler:

```
Pebble.exe @ VA 0x141e695df:
  141e695df: 4d 8d 77 01             lea    0x1(%r15),%r14
  141e69614: 41 81 fc c0 00 00 00    cmp    $0xc0,%r12d
  ...
  141e696d2: 48 8b 0c 06             mov    (%rsi,%rax,1),%rcx
  141e696da: ff 54 06 08             call   *0x8(%rsi,%rax,1)
```

Decoded messages (strings are `§7` = bytes `c2 a7 37`; `§c` = `c2 a7 63`; `<arg>` = 0xc0 placeholder):

| path | template VA | visible text |
|---|---|---|
| status, playing | `0x141f3a41c` | `Playing: <track> (<where>).` |
| status, nothing playing | `0x141f3a42f` | `§7Nothing playing. tracks: <music folder>` (arg0 is the 16-byte literal `Nothing playing.` at `0x141f3a40c`) |
| `play`, queued | `0x141f3a5da` | `§7Music for: <where>.` |
| `play`, no tracks | `0x141f3a591` (len `0x49`) | `§7No music yet. Add tracks to the music folder inside your Pebble saves.` |
| `play`, bad where | `0x141f3a578` | `§cWhere? One of: any <joined where names>` |
| `stop` | `0x141f3a49f` (len `0x11`) | `§7Music stopped.` |
| `rescan` | `0x141f3a440` | `§7<count> tracks: <music folder>` |
| `zone` | `0x141f3a48b` | `§7Music zone: <Name>.` |

Raw template bytes (hex/ASCII) at `0x141f3a41c`-`0x141f3a5e1` were read directly from the file, e.g.
`0x141f3a49f`: `c2 a7 37 4d 75 73 69 63 20 73 74 6f 70 70 65 64 2e` = `§7Music stopped.`
(17 bytes, matching `mov $0x11,%r8d` at `0x140081d19`), and `0x141f3a5da`:
`0e c2 a7 37 4d 75 73 69 63 20 66 6f 72 3a 20 c0 01 2e 00` =
`§7Music for: ` + arg + `.`.

## 10. UNKNOWNs

- Meaning/owner of `client+0x6cd8` (zone id) and `+0x6ccc` (f32 weight/volume): only their use in the
  zone display is proven; field names are INFERRED.
- Whether the `0xff` zone override can reach `Display` with no dimension zone (`[0x6ccc] <= 0`) and
  what the unchecked table read then does.
- Consumer of `+0x6820` and `+0x6748`: whether the audio actually stops/starts immediately, and the
  track-selection algorithm for a where.
- Meaning of `+0x88d0`/`+0x88d8` (default where `&str`), `+0x7fe0`, `+0x8135`, and the floats
  `+0xe95c`/`+0xe950`/`+0xe62c`; their roles in the default-where choice are inferred from the
  comparisons, not from field names.
- Identity of the PRNG at `+0x6808` and the consumer of the float at `+0x6814`.
- Case sensitivity of sub-arguments and zone/where names (depends on whether the tokenizer
  lowercases every token; only the command name is provably lowercased).
- Whether the second client flavour's copied help table also contains entry 59 (the copy exists at
  `0x1421589f0` per the inventory; entry 59 there was not checked).

## 11. Key addresses

| what | VA | file offset |
|---|---|---|
| help entry 59 (inventory) | - | table `0x1f370b0` |
| `music` match in len-5 chain | `0x14006a1b5` | `0x695b5` |
| handler stub | `0x14006dbc0` | `0x6cfc0` |
| command body `/music` | `0x1400819b0` | `0x80db0` |
| subcommand len/compare block | `0x1400819e3` / `0x140081aaf` | - |
| `rescan` body | `0x140081a0f` | - |
| status display | `0x140081ad3` | - |
| `play` branch | `0x140081c4b` | - |
| `stop` branch | `0x140081c67` | - |
| `zone` branch | `0x140081d45` | - |
| zone parser | `0x141188800` | `0x1187c00` |
| zone enum Display | `0x14034a800` | `0x349c00` |
| zone name tables | `0x141f4b128` / `0x141f4b130` | `0x1f48d28` |
| where-length jump table | `0x141f1bf1c` | `0x1f19b1c` |
| where invalid message | `0x141f3a578` | `0x1f38078` |
| template formatter / filler | `0x141e5d5e0` / `0x141e69580` | - |
| chat printer | `0x14021c670` | - |
| music-folder rescan helper | `0x1411ae5e0` | - |
| music-folder display helper | `0x1411aaae0` | - |
| `free` / `alloc` | `0x1413541b0` / `0x1413541a0` | - |
