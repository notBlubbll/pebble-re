# `/testsave` in Pebble build 2026121207 - what the binary actually proves

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(re-hashed in this pass; matches the requested hash). Repo-root `Pebble.exe` is the older 2026121206
build and was not used. Method: read-only static analysis - whole-file byte-pattern scans,
PE section mapping (`.rdata` file offset = RVA - 0x2400), `.pdata` function-range lookup, and
disassembly of targeted ranges with GNU objdump / llvm-objdump and Capstone. No Binary Ninja
analysis was started, no client or service was attached to, and no file, save, binary or tracked
file was modified.

## Executive summary

The 66-byte byte run `/testsave the private test realm and return to your previous realm` exists at
file offset `0x1f37a70` / VA `0x141f39e70`, but it is **not one string literal**: the code references it
as two adjacent literals, `"/test"` (5 bytes, at `0x141f39e70`) and
`"save the private test realm and return to your previous realm"` (0x3d = 61 bytes, at `0x141f39e75`).
A whole-binary search finds no standalone `/testsave` token: the substring `testsave` occurs exactly
once, inside this run. There is no `/testsave` command-name comparison in the client dispatcher (the
`/test` arm requires exactly 5 input bytes), no handler, and no owner-byte (`client+0x3790`) gate tied
to a `/testsave` command. The two literals are used by the `/help` renderer, which prints them as the
entry `/test - save the private test realm and return to your previous realm` and only shows that entry
when the client is in the connected test realm (`.creative-test:` realm key) and `client+0x3790 == 1`.
A third reference to the `"/test"` prefix in an unrelated save/permissions helper is consistent with
ordinary Rust string-literal sharing. A distinct `/testsave` command is therefore **not proven and not
implemented client-side in this build**; whether the official server understands a `/testsave` chat
line is **UNKNOWN** from the client binary (the client would answer `Unknown command` locally).

## 1. The literal and how it decomposes (PROVEN)

Raw bytes at file `0x1f37a70` (VA `0x141f39e70`), quoted verbatim:

```
/testsave the private test realm and return to your previous realm\0
```

- The run is 0x42 = 66 bytes, NUL-terminated at file `0x1f37ab2`.
- `0x141f39e70`, length 5 = `"/test"`; `0x141f39e75`, length 0x3d = 
  `"save the private test realm and return to your previous realm"` (5 + 0x3d = 0x42).

Disassembly proof that the code uses the two slices separately (FUN_14007d9c0):

```
14007da8d: 48 8d 05 dc c3 eb 01  lea    rax,[rip+0x1ebc3dc]        # 0x141f39e70
14007da94: 48 89 47 20           mov    QWORD PTR [rdi+0x20],rax
14007da98: 48 c7 47 28 05 00 00  mov    QWORD PTR [rdi+0x28],0x5
14007daa0: 48 8d 05 ce c3 eb 01  lea    rax,[rip+0x1ebc3ce]        # 0x141f39e75
14007daa7: 48 89 47 30           mov    QWORD PTR [rdi+0x30],rax
14007daab: 48 c7 47 38 3d 00 00  mov    QWORD PTR [rdi+0x38],0x3d
```

References to the address, whole-binary scans:

| form | result |
|---|---|
| 8-byte little-endian VA `0x141f39e70` / `0x141f39e75` | **0 hits** |
| 4-byte RVA `0x1f39e70` / `0x1f39e75` | **0 hits** |
| RIP-relative disp32 resolving to `0x141f39e70` | 3 hits: `0x14007da0c`, `0x14007da8d` (FUN_14007d9c0), `0x14018ca54` (FUN_14018c420) |

The two literals sit inside a `.rdata` pool of interleaved `(ptr,len)` descriptors and string data
(for example the descriptor at file `0x1f37a60` is `(0x141f3949e, 0x11)`, and `0x141f3949e` is the
string `your friends list`), so adjacency of independent literals is the normal layout here.
This corrects the premise of the task brief: the byte run is real, but the binary never treats it as
one `/testsave` string. The earlier inventory recorded only the byte run:
`.opencode-findings/command-inventory-1207.md:164` - "| `/testsave` | "the private test realm and return to your previous realm" | `0x1f37a70` / VA `0x141f39e70` |".

## 2. No `/testsave` command token exists in the client (PROVEN by literal searches)

`.text` (VA range `0x140001000`-`0x141e802f0`) byte searches:

| pattern | hits in `.text` |
|---|---|
| `testsave` | **0** |
| `tsav` / `tsa` | **0** |
| `/test` (including `/tes`) | 1: `0x6831a` (the `/test` command comparison below) |
| `save` | 1: file `0x112ecec` (unrelated data, not a command compare) |

Whole file: `testsave` occurs once, at file `0x1f37a71` (inside the run in section 1).

The `/test` arm of the chat dispatcher (FUN_1400685e0) is an exact length-5 match, so a 9-character
`/testsave` cannot reach it:

```
140068f13: 48 83 fb 05           cmp    rbx,0x5
140068f19: b8 2f 74 65 73        mov    eax,0x7365742f        ; "/tes"
140068f1e: 33 07                 xor    eax,DWORD PTR [rdi]
140068f20: 0f b6 4f 04           movzx  ecx,BYTE PTR [rdi+0x4]
140068f24: 83 f1 74              xor    ecx,0x74              ; 't'
140068f27: 09 c1                 or     ecx,eax
140068f29: 0f 84 da 00 00 00     je     0x140069009
...
140069009: 48 8b 4c 24 38        mov    rcx,QWORD PTR [rsp+0x38]
14006900e: e8 4d 38 0e 00        call   0x14014c860
```

This matches the existing `/test` report: `.opencode-findings/command-1207-test.md:33` -
"- The token must be exactly `/test` (5 bytes, `0x7365742f` = `/tes`, `0x74` = `t`). A longer input
does not take this arm."

Unmatched commands fall through to the dispatcher fallback at `0x14006b039`, which formats the
template at `0x141f3753d` and toasts it:

```
14006b039: ...  lea    rdx,[rip+0x1ecc4e6]   # 0x141f3753d
...
14006b067: e8 74 25 df 01     call   0x141e5d5e0
...
14006b08a: e8 e1 15 1b 00     call   0x14021c670
```

`0x141f3753d` reads `\xa7cUnknown command: /{}\xa7... Try /help.` (rendered: `Unknown command: /… Try /help.`).
So a typed `/testsave` produces an unknown-command toast unless some other layer intercepts it first;
no such layer was found.

## 3. Where the two literals are actually used: the `/help` renderer (PROVEN)

The `/help` arm of the dispatcher calls FUN_14007d9c0:

```
14006a694: 41 81 3e 68 65 6c 70  cmp    DWORD PTR [r14],0x706c6568   ; "help"
14006a69b: 0f 84 f7 03 00 00     je     0x14006aa98
...
14006aa98: 48 89 f1              mov    rcx,rsi
14006aa9b: e8 20 2f 01 00        call   0x14007d9c0
```

FUN_14007d9c0 builds a `Vec` of 0x20-byte `(name: &str, description: &str)` entries and prints each
with the template `0x141f39fdf` whose raw bytes are `03 c2 a7 65 c0 06 c2 a7 37 20 2d 20 c0`,
i.e. `"§e<name>§7 - <description>"`. Besides the `/test` entry it inserts
`("/painting","get a random signed painting to hang")`, `("/new dungeon <type> [seed]", ...)`,
`("/new village <type> [seed]", ...)`, and prints the page header `0x141f39fae`
(`Commands … /help <page or command>`), the footer `0x141f39f86`
(`§cUse /help with a page from 1 to …`), and `0x141f39fed`
(`§cNo help entry for /…. Try /help for the list.`).

The visible line for the `/testsave` byte run is therefore:

```
/test - save the private test realm and return to your previous realm
```

-not `/testsave …`. The description matches the `/test` leave path (which saves and restores the
previous realm): `.opencode-findings/command-1207-test.md:239` - "- **Local (verified):** `/test`
builds a client-local test scenario and restores the previous server realm on leave (`Local test
scenario. /test returns to your previous server realm.`, `0x141f3f7a8`)."

The entry is inserted **only** when a predicate on `client+0x680` returns true
(`14007da3c: cmp BYTE PTR [rsp+0x37],0x0` / `14007da41: je 0x14007dc40` skips the insertions).

## 4. Gates with branch addresses

### 4.1 The predicate gating the help entry reads the owner byte `client+0x3790` (PROVEN)

`FUN_14007d9c0` calls `0x1411b0390` with `rcx = client + 0x680`:

```
14007d9f0: 48 81 c1 80 06 00 00  add    rcx,0x680
14007d9f7: e8 94 29 13 01        call   0x1411b0390
14007d9fc: 88 44 24 37           mov    BYTE PTR [rsp+0x37],al
```

The predicate's first check is `[rcx+0x3110] == 1`; with `rcx = client+0x680` that is exactly
`client+0x3790`:

```
1411b0399: 80 b9 10 31 00 00 01  cmp    BYTE PTR [rcx+0x3110],0x1
1411b03a0: 0f 85 41 01 00 00     jne    0x1411b04e7
```

Other state it requires (same base, so add 0x680): `client+0x3791 == 0`
(`1411b03da: cmp BYTE PTR [rcx+0x3111],0x0`), `client+0x3793 == 0`
(`1411b03e7: cmp BYTE PTR [rcx+0x3113],0x0`), `client+0x3bc8 != -1`
(`1411b0404: mov r14,[rbx+0x3548]`), `client+0x275b == 1`
(`1411b0425: cmp BYTE PTR [rax+0x20db],0x1`), `client+0x3cc0/0x3c80/0x3ca0 == -1`
(`1411b0432`, plus the earlier checks at `1411b03b3`/`1411b03c0`/`1411b03cd`). It then requires the
current realm key at `client+0x39d8/0x39e0` to be exactly the 15-byte prefix `.creative-test:` plus
the stored key at `client+0x39f0/0x39f8`:

```
1411b049d: 48 b8 2e 63 72 65 61 74 69 76  movabs rax,0x766974616572632e   ; ".creativ"
1411b04a7: 48 33 07                 xor    rax,QWORD PTR [rdi]
1411b04aa: 48 b9 76 65 2d 74 65 73 74 3a  movabs rcx,0x3a747365742d6576 ; "ve-test:"
1411b04b4: 48 33 4f 07              xor    rcx,QWORD PTR [rdi+0x7]
1411b04b8: 48 09 c1                 or     rcx,rax
1411b04bb: 75 2a                    jne    0x1411b04e7
```

So the `"/testsave …"`-shaped help line is shown only when `client+0x3790 == 1` **and** the client is
in the connected test realm (`.creative-test:`), among other flags. The owner byte itself is the
same one already documented: `.opencode-findings/owner-identity-gates.md:31-33` -
"| `0x140069999` | `cmp byte [rcx+0x3790], 0` | help text: prints `Owner: ...` line |
| `0x14014c86c` | `cmp byte [rcx+0x3790], 0` | `/test` gate |
| `0x1402acc49` | `mov byte [rax+0x3790], 1` | only writer |".
Note the +0x680-adjusted access at `0x1411b0399` is an additional, indirect read of the same byte
that a raw `0x3790` displacement scan does not see.

### 4.2 `/test` handler gates (PROVEN; these are `/test`, not `/testsave`)

```
14014c86c: 80 b9 90 37 00 00 00  cmp    BYTE PTR [rcx+0x3790],0x0
14014c873: 74 16                 je     0x14014c88b
14014c875: 48 83 be 88 37 00 00  cmp    QWORD PTR [rsi+0x3788],0x0
14014c87d: 74 1e                 je     0x14014c89d
14014c87f: c6 86 94 37 00 00 01  mov    BYTE PTR [rsi+0x3794],0x1
14014c886: e9 41 01 00 00        jmp    0x14014c9cc
```

- `0x14014c873` -> `0x14014c88b` prints `The private test realm is only available to the server
  owner.` (`0x141f3f6d7`, len 0x3d).
- `[client+0x3788] != 0` -> sets `0x3794 = 1` (leave request), consumed in the tick at
  `0x1402b06b9`/`0x1402b06ca` (see `.opencode-findings/command-1207-test.md:51`).
- enter path `0x14014c89d`: 12 preconditions, then `0x14014c97f` sets `0x3791 = 1` and prints
  `Saving before switching realms…`.

The existing table entry states the same: `.opencode-findings/owner-identity-gates.md:108` -
"| `/test` private test realm | `client+0x3790 != 0` | **verified** client condition; whether it
means "server owner" is **inferred** from the message text |".

## 5. Third reference: FUN_14018c420 (role UNKNOWN, no `/testsave` semantics)

`0x14018ca54` loads `"/test"` (5 bytes) only - never `0x141f39e75` - into a format-argument record
together with `"/painting"` (9 bytes):

```
14018ca54: 48 8d 15 15 d4 da 01  lea    rdx,[rip+0x1dad415]        # 0x141f39e70
14018ca5b: 48 89 54 24 48        mov    QWORD PTR [rsp+0x48],rdx
14018ca60: 48 c7 44 24 50 05 00  mov    QWORD PTR [rsp+0x50],0x5
14018ca69: 48 8d 15 60 d4 da 01  lea    rdx,[rip+0x1dad460]        # 0x141f39ed0
14018ca70: 48 89 54 24 58        mov    QWORD PTR [rsp+0x58],rdx
14018ca75: 48 c7 44 24 60 09 00  mov    QWORD PTR [rsp+0x60],0x9
```

The function is called twice from the huge FUN_140035c30 (`0x140038928`, `0x140043749`) with
`rdx = client`, reads client state at `+0x79b0…+0x7a50`, and calls `0x1411b0390` on `client+0x680` at
entry (`14018c44d: lea rcx,[rdx+0x680]` / `14018c459: call 0x1411b0390`). The surrounding code
allocates/frees 0x18-byte entries and hands results to `0x140d9ec00` (a map/collection helper), so it
is some save/permission/serialization helper. Its exact role, and why the format record uses
`"/test"` and `"/painting"` as pieces, are **UNKNOWN**; the important proven point is that it uses
only the shared `"/test"` literal, not the `/testsave` text.

## 6. Observable effects

- Typing `/testsave …` in chat: the dispatcher has no match, so the fallback at `0x14006b039` prints
  `Unknown command: /… Try /help.` (PROVEN for the client; the only caveat is a hypothetical
  interception layer, none found).
- In the connected test realm with `client+0x3790 == 1`, `/help` lists
  `/test - save the private test realm and return to your previous realm` (PROVEN; the entry is
  inserted only under the predicate of section 4.1).
- The `/test` leave path (set `0x3794=1` -> tick -> `0x14014e7a0` teardown, restore previous realm)
  is the real "save and return" behaviour described by that text, but it belongs to `/test`
  (`.opencode-findings/command-1207-test.md:239`). No separate `/testsave` behaviour was found.
- No client-side `/testsave` handler, gate, message, or state field was found.

## 7. Routing (local vs multiplayer)

| aspect | status |
|---|---|
| `/testsave` as a client command | **not found** (no token, no handler, no gate) |
| `/test` command | dispatched locally (exact 5-byte match) and handled locally by `sub_14014c860`; existing report says the realm switch is local |
| connected test realm (`.creative-test:`) | server-provided realm key; the help entry is shown there and command restrictions apply (`0x14006b039`-region logic in `.opencode-findings/command-1207-test.md:216-235`) |
| server-side `/testsave` chat command | **UNKNOWN** - the client would toast `Unknown command` before any send; whether some server plugin implements it cannot be seen in the client |

Related wire tags are present (verified strings `switch_test_realm` at file `0x220d548`,
`test_realm_changing` at `0x220ed35`, `test_realm_rejected` at `0x220ed48`), and test realms are
server state per `docs/WORLD.md:354` - "| `editable` flag, test realms, mirror | server |
`_re/captures/handshake.log:60`; `mirror` in `welcome`; `switch_test_realm` /
`test_realm_changing` messages (`PROTOCOL.md:99`, `:130`) |".

## 8. Proven vs inferred vs unknown

| claim | status |
|---|---|
| the 66-byte run exists at `0x1f37a70` / VA `0x141f39e70` | **PROVEN** (bytes quoted in section 1) |
| it is one `/testsave` literal | **REFUTED** - code uses `"/test"` (5) + `"save …"` (0x3d) |
| a `/testsave` command token exists in the client | **not found** - zero literal matches; `/test` arm is length-5 exact |
| the text is the `/test` help entry, shown only in the connected test realm | **PROVEN** (help renderer + `.creative-test:` predicate) |
| the owner byte `client+0x3790` gates that help entry | **PROVEN** via `0x1411b0399` with base `client+0x680` |
| `0x3790` means "server owner" | **INFERRED** from the UI message only (unchanged) |
| the entry describes the `/test` leave path (save + restore) | **INFERRED** (behaviour matches `0x3794` -> teardown -> restore) |
| a server understands `/testsave` | **UNKNOWN** |
| role of FUN_14018c420 | **UNKNOWN** |

## 9. What would resolve the remaining unknowns

1. In a disposable local session, type `/testsave` and observe: if the toast is
   `Unknown command`, the client has no such command; if a realm switch happens, an interception
   exists somewhere not found statically.
2. Capture an official-server session entering/leaving the connected test realm to see whether
   `switch_test_realm`/`test_realm_changing` are involved and whether the server reacts to a
   `/testsave` chat line at all.
3. Identify FUN_14018c420 (e.g. by tracing what `0x140d9ec00` inserts into the `client+0x79b0`
   collection) to explain its `"/test"`/`"/painting"` format record - not needed for the
   `/testsave` question, since it never reads the 61-byte tail.
