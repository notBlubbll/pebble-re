# `/dim` command family — Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session and matching the task). The repo-root `Pebble.exe` is the older
2026121206 build; all addresses below are for the installed 1207 image.

Method: read-only static analysis (no client attached, nothing executed). Section map from
the PE headers, ASCII string/descriptor scan with Python, and capstone disassembly of the
exact functions. No fresh Binary Ninja analysis was started; the existing BN server had no
active binary session for disassembly, so only raw file disassembly was used. `file:line`
citations in this report are file offsets (FO) and image VAs (VA); VA = FO + section delta
(`.text` +0x140000c00, `.rdata` +0x140002400).

## Executive summary

- `/dim` exists in 2026121207 as a **client-side chat command** with four help entries
  (table entries 10-13): `/dim random`, `/dim seed <number>`, `/dim home`, `/dim hall`.
  The usage line additionally documents `legacy words` and `hub`.
- The whole family is implemented in one handler at **VA 0x1400781f0**, dispatched from the
  main chat dispatcher `sub_140067560` at **0x14006a508-0x14006a51c → 0x14006c19a**.
- `/dim random` and `/dim seed <number>` both tail into **0x140076fe0** – the same
  "enter dimension" routine used by `/new dimension` – which builds a `Dim` record, registers
  it, inserts it into the realm directory and then joins it.
- `/dim home`, `/dim hall` and `/dim hub` go straight to **0x140273130**
  (`join realm by name`): `home` is sent as the magic name `@back` (resolved to the stored
  Home realm key), `hub` is rewritten to `hall` inside that function.
- **No privilege (client+0x3790), mirror (client+0x3bc0/0x3bc8 or item 0x1f4), gamemode or
  realm-kind gate exists on the `/dim` path.** The only gates are argument parsing and, for
  home/hall/hub, whether the name exists in the client's realm directory; an unknown name
  prints `§cThat world is not written anywhere.`
- `/dim home` with no stored Home key is a silent no-op (no chat message).

## 1. Existence and exact syntax strings

### 1.1 Built-in help table (entries 10-13)

The help table is the static 78-entry `(syntax, description)` descriptor table at
FO `0x1f370b0` / VA `0x141f394b0` (documented in `.opencode-findings/command-inventory-1207.md`).
Entry 10's syntax row is at FO `0x1f371f0` (VA `0x141f395f0`) and holds the pointer
`0x141f383a4`; entries 11-13 sit at `0x1f37210`, `0x1f37230`, `0x1f37250` with pointers
`0x141f383c7`, `0x141f38401`, `0x141f38415`.

From `.opencode-findings/command-inventory-1207.md:56-59`:

```
10 /dim random                                           - alias for /new dimension
11 /dim seed <number>                                    - open the dimension for this numeric seed
12 /dim home                                             - return Home
13 /dim hall                                             - visit the Hallway and its discovered worlds
```

Exact concatenated bytes in 1207 (FO 0x1f35fa4, VA 0x141f383a4):
`/dim random` `alias for /new dimension` `/dim seed <number>` `open the dimension for this
numeric seed` `/dim home` `return Home` `/dim hall` `visit the Hallway and its discovered
worlds`. The same strings are duplicated in a second client flavour at FO 0x21554d4
(VA 0x1421578d4).

### 1.2 Usage / error literals

All in `.rdata`, verified by direct byte read:

| VA | byte length passed to the printer | exact text (after the `§c` color marker) |
|---|---|---|
| `0x141f37b3d` (FO 0x1f3573d) | `0x48` (72) | `Usage: /dim <random | seed number | legacy words | hub | hall | home>` |
| `0x141f37b85` (FO 0x1f35785) | `0x29` (41) | `Use /dim random or /dim seed <number>.` |
| `0x141f37a5d` (FO 0x1f3565d) | – | `Use /new dimension [numeric seed].` |

The raw bytes at `0x141f37b3d` start `\xc2\xa7cUsage: /dim <random | seed number | legacy
words | hub | hall | home>\xc2\xa7cUse /` – i.e. the color marker is `§c` (C2 A7 63) and the
length argument excludes it.

A related format literal `\xc0\x07: /dim \xc0\x00` sits at VA `0x141f31817` next to
`src/commands.rs` (FO 0x1f2f417): `: /dim ` – a placeholder-bearing log/format string from
`src/commands.rs`, not a user-facing message.

### 1.3 Note on docs/WORLD.md offsets

`docs/WORLD.md:208-209` says:

```
- `/dim <random | seed number | legacy words | hub | hall | home>`
  (`offset 0x1f1bbf3`), `Use /dim random or /dim seed <number>.`
```

That cited offset is stale: in 1207, FO 0x1f1bbf3 is inside a run of float constants
(`...\x00\x00\xa0A\x00\x00\xc0\xc1...`), and the actual usage string is at FO 0x1f3573d
(VA 0x141f37b3d). In the 1206 repo-root build `Usage: /dim` is at FO 0x1f21fd0 – also not
0x1f1bbf3. Treat the doc's numeric offsets as unreliable and use the VAs in this report.

`docs/WORLD.md:237-238` likewise says: "The Hallway is the social hub: the help text says
`visit the Hallway and its discovered worlds` (`offset 0x1f1c49e`)" – in 1207 that text is at
FO 0x1f36028 (VA 0x141f38428).

## 2. Dispatch and routing

### 2.1 Command match in the chat dispatcher

`/dim` is matched by the main chat-command dispatcher `sub_140067560`
(`0x140067560-0x14006f3xx`). The command token is compared case-insensitively (the
dispatcher lowercases the input first) as the 3 bytes `dim` (the leading `/` was already
stripped). Disassembly at 0x14006a508:

```
0x14006a508  movzx eax, word ptr [r14]
0x14006a50c  xor eax, 0x6964        ; "di"
0x14006a511  movzx ecx, byte ptr [r14 + 2]
0x14006a516  xor ecx, 0x6d          ; "m"
0x14006a519  or cx, ax
0x14006a51c  je 0x14006c19a
```

and the arm itself:

```
0x14006c19a  mov rcx, rsi
0x14006c19d  call 0x1400781f0
```

`rdx` (pointer to the remaining `&str` arguments) and `r8` (argument count) are already set by
the dispatcher's tokenizer when the handler is called; the handler reads them at entry
(`0x1400781f0 push r15 ... 0x140078206 test r8, r8`, `0x14007821f mov rax, qword ptr [rdx + 8]`).

A second, earlier classifier at `0x1411e3780` also recognises the literal `/dim` as a known
command (returns 0 = known):

```
0x1411e37cd  cmp dword ptr [rcx], 0x6d69642f   ; "/dim"
0x1411e37d3  je 0x1411e3c4a                    ; -> xor eax,eax; retn
```

### 2.2 Local vs multiplayer

- `/dim` is **not** in the two static multiplayer command-name arrays (23 names:
  `help leaderboard friends home list realm msg r tpa tpaccept mute unmute clearchat visit tp
  gamemode op deop kick ban unban time weather`), see `.opencode-findings/command-inventory-1207.md:135-142`.
- It is executed locally in the client dispatcher: the handler calls client functions
  directly (`0x140076fe0`, `0x140273130`) instead of forwarding the line to the server.
- Realm changes themselves are server-visible: `0x140273130` is the shared realm-travel
  routine (it tears down the current world, consults the realm directory at client+0x7380 /
  client+0x7478, loads/enters the new world, and is wrapped in `PEBBLE_TRAVEL` profiling at
  `0x14027357f` → `"PEBBLE_TRAVEL"`). The exact point where a `join` message is sent on the
  wire was not isolated here – see Unknowns.

## 3. Form-by-form behaviour

Handler `0x1400781f0` receives `rcx = client`, `rdx = &args[0]` (16-byte `&str` slices),
`r8 = argc`.

### 3.1 `/dim random`

Path (`0x140078263-0x1400782a6`):

```
0x140078263  mov rax, qword ptr [rdx + 8]   ; argc==1, arg0.len
0x140078267  cmp rax, 6
0x140078270  mov ecx, 0x646e6172            ; "rand"
0x140078275  xor ecx, dword ptr [rax]
0x140078277  movzx r9d, word ptr [rax + 4]
0x14007827c  xor r9d, 0x6d6f                ; "om"
0x140078286  jne 0x1400782c2
0x140078288  mov edx, 8
0x1400782a6  jmp 0x140076fe0                ; tail call, r8d = 0
```

Effect: identical to `/new dimension` with no seed. `/new dimension` reaches the same call
site in the `/new` handler: `0x140078dd7 call 0x140076fe0` with `r8 = r12` (remaining args; 0
when no seed was typed). Inside `0x140076fe0` (`rbx = r8 = 0` → random branch at `0x1400770f8`):

```
0x140077111  call 0x14198e7e4               ; fill 8 random bytes
0x14007711f  movabs rbx, 0xffffffffff
0x140077129  movabs r14, 0xb3e62f0000000000
0x140077146  or rax, r14                    ; key = (rand & 0xffffffffff) | 0xb3e62f0000000000
0x140077170  cmp qword ptr [rcx + r8 + 0x120], rax   ; collision with a saved dimension?
```

The high bits `0xb3e62f0000000000` are fixed and the low 40 bits are random; the loop rerolls
(`0x14007718b-0x1400771a7`) until the key does not collide with an entry of the saved-dimension
list at client+0x7388/+0x7390 (entry stride 0x160, compared at +0x120).

Then `0x140077554` builds the 0x160-byte `Dim` record, prints the dimension feedback
(`0x14007764c call 0x14021c670`, format at `0x141f37a4e` = `§7, seed <n>`), registers the
dimension (`0x1400776bc call 0x14020a080`), inserts it into the realm directory
(`0x14007772d call 0x14077b5e0` with `client+0x7478`) and finally joins it:

```
0x140077689  call 0x141e7ed58    ; memcmp: same dimension already exists?
0x140077690  je 0x14007779c      ; yes -> join it without re-inserting
0x140077776  call 0x140273130    ; join realm by name
```

### 3.2 `/dim seed <number>`

Path (`0x140078215-0x140078259`):

```
0x140078215  cmp r8, 2
0x14007821f  mov rax, qword ptr [rdx + 8]   ; arg0.len
0x140078223  cmp rax, 4
0x140078230  cmp dword ptr [rax], 0x64656573  ; "seed"
0x140078236  jne 0x1400787c7
0x14007823c  movups xmm0, xmmword ptr [rdx + 0x10]  ; arg1 = the number string
0x140078250  mov r8d, 1
0x140078259  call 0x140076fe0               ; rdx = &arg1
```

Inside `0x140076fe0` (`rbx = 1`) the number is parsed at `0x140077097-0x14007735c`:
`+` is stripped (`0x14007720a sete r9b`), a bare `+`/`-` is rejected
(`0x1400770b1 cmp eax, 0x2b`, `0x1400770b6 cmp eax, 0x2d`), digits are accumulated with
overflow checks (`0x140077327 mul r9` / `jo 0x1400770bf`, and the 18+-digit path at
`0x140077316`). Any failure prints:

```
0x1400770bf  lea rdx, [rip + 0x1ec0997]   ; 0x141f37a5d "§cUse /new dimension [numeric seed]."
```

Negative seeds are rejected (the `-` is not stripped, so it fails the digit check). On
success the seed goes to `0x140077554` (`0x140077554 mov qword ptr [rsp + 0xd0], rax`) and the
same build/register/insert/join sequence as 3.1 runs.

Invalid arities fall through to the usage text:
- `/dim seed` or `/dim seed a b` → `0x1400787c7 cmp dword ptr [rax], 0x64656573` then
  `0x1400787d3 lea rdx, [rip + 0x1ebf3ab]` / `0x1400787da mov r8d, 0x29` → prints
  `Use /dim random or /dim seed <number>.`
- `/dim random x` (argc 2, arg0 `random`) → `0x1400782c2-0x1400782d4` → same message.
- bare `/dim` (argc 0) → concatenation of zero args yields an empty string, length 0, and
  `0x1400782fe test rbx, rbx` / `0x140078301 je 0x1400787aa` prints the full usage line
  (`0x1400787b1 mov r8d, 0x48`).

### 3.3 `/dim home`

`home` is handled by the word path (`0x140078313-0x140078319`):

```
0x140078313  cmp dword ptr [rsi], 0x656d6f68   ; "home"
0x140078319  je 0x140078809
```

At `0x140078809` the handler formats the stored Home realm key and touches the realm
directory:

```
0x140078809  cmp qword ptr [rdi + 0x7fe0], -1   ; Option<HomeKey> is None?
0x140078813  lea rdx, [rdi + 0x7fe0]
0x140078822  call 0x141e5de00                    ; format key (or empty string if None)
0x14007886d  lea rcx, [rdi + 0x7498]
0x14007887c  call 0x141142830                    ; hash the key string
0x14007889b  call 0x140983170                    ; directory lookup at client+0x7478 (result dropped)
```

It then always issues the join with the magic name `@back` (5 bytes, string `0x141f31a8e`):

```
0x140078911  mov r8d, 5
0x140078917  lea rdx, [rip + 0x1eb9170]   ; "@back"
0x140078929  call 0x140273130
```

Inside `0x140273130`, `@back` is resolved against the Home key stored at client+0x7fe0:

```
0x140273341  cmp qword ptr [rdi + 0x7490], 0   ; realm directory empty?
0x140273349  je 0x14027323d
```

If the directory holds the Home key the routine switches to that realm (the normal
"return Home" effect). If the Home key is absent the code continues with an empty name and
the later check `0x273513 cmp r14, qword [rsp+0x50]` (empty name vs. empty home string) leads
to the `0x140273ec1` path which clears `client+0xe0cc` and returns without any chat message –
a silent no-op.

### 3.4 `/dim hall` (Hallway and discovered worlds)

```
0x14007831f  cmp dword ptr [rsi], 0x6c6c6168   ; "hall"
0x140078325  jne 0x14007834a
0x140078327  mov r8d, 4
0x140078801  mov rdx, rsi
0x14007891e  mov byte ptr [rsp + 0x28], 0
0x140078923  mov rcx, rdi
0x140078926  xor r9d, r9d
0x140078929  call 0x140273130
```

Effect: `join_realm_by_name(client, "hall", 4, 0)`. Only the first 4 bytes are passed, so
`/dim hall extra` behaves like `/dim hall`. In `0x140273130` the name is looked up in the
realm directory (`0x1402732bc lea rdx, [rdi + 0x7380]` / `0x1402732d1 call 0x1412795c0`); if it
is not there:

```
0x140273e9d  lea rdx, [rip + 0x1cce2af]   ; 0x141f42153
0x140273eaa  mov r8d, 0x26
0x140273ead  call 0x14021c670
```

and the string at `0x141f42153` is `§cThat world is not written anywhere.` (followed by
`§7Regenerated this ... world with seed ...`). After printing, `0x140273eb2` clears
`client+0xe0cc` and returns. So the observable effect is: travel to the Hallway if the
realm is listed, otherwise one error line and nothing else.

"Discovered worlds": the help description (`visit the Hallway and its discovered worlds`) is
the Hallway's world-browser UI. `src/dims/discovered.rs` exists in the binary (source-path
string at FO 0x222a066 region) and contains a `: /tp ...` format literal:
`... facing \xc0\x06: /tp \xc0\x01 \xc0\x01 \xc0\x01\n\x00src/dims/discovered.rs` –
consistent with teleporting into discovered worlds from that UI. The exact UI flow was not
traced (see Unknowns).

### 3.5 `/dim hub` (alias of hall)

```
0x140078332  movzx eax, word ptr [rsi]
0x140078335  xor eax, 0x7568    ; "hu"
0x14007833a  movzx ecx, byte ptr [rsi + 2]
0x14007833e  xor ecx, 0x62      ; "b"
0x140078344  je 0x1400787fb
0x1400787fb  mov r8d, 3
```

Then the same `0x140273130` call. Inside it, `hub` is rewritten to the literal `hall`
(VA 0x141f310a0):

```
0x1402731c0  cmp rsi, 3
0x1402731ca  xor eax, 0x7568
0x1402731e0  lea rax, [rip + 0x1cbdeb9]   ; "hall"
0x1402731e7  cmove r14, rax
```

So `/dim hub` and `/dim hall` are the same action.

### 3.6 `/dim <legacy words>` (documented in the usage line, not in the help table)

Any other word string is processed as a "legacy" dimension description:

- First word `+haunted` / `-haunted` toggles a flag:
  `0x1400783b2 movabs rcx, 0x6465746e7561682b` (`+haunted`), `0x1400783c5 add rcx, 2`
  (`-haunted`), `0x1400783bc/0x1400783c9 cmp qword ptr [rsi], rcx`.
- The word text is fed to `0x1412ae5a0` (`0x1400783f0 call 0x1412ae5a0`) to derive the
  dimension identity.
- The name gets a `-haunted` or `-calm` suffix:
  `0x140078435 lea rax, [rip + 0x1ebf687]` (`-haunted` at 0x141f37ac3) /
  `0x14007843c lea rdx, [rip + 0x1ebf688]` (`-calm...` at 0x141f37acb) /
  `0x140078447 cmovne rdx, rax`.
- The derived name is looked up in the saved-dimension list (client+0x7388) and joined, or
  created and joined, exactly like 3.1.

The exact words→seed derivation is UNKNOWN (see section 6).

## 4. Gates (privilege / gamemode / realm / mirror / other)

| Gate | Checked on the `/dim` path? | Evidence |
|---|---|---|
| Server-owner privilege (`client+0x3790`) | **No** | The full instruction list of 0x1400781f0 contains no read of +0x3790; compare `/test`: `if (*(arg1 + 0x3790) == 0)` in `sub_14014c860` (`.opencode-findings/home-command-1207.md:115-128`). |
| Magic mirror (`client+0x3bc0`, `client+0x3bc8`, item `0x1f4`) | **No** | No read of +0x3bc0/+0x3bc8 or item 0x1f4 in 0x1400781f0 or in the hall/home join path; compare `/home`: `0x140069d61 cmp dword [rsi+0x3bc8], 1` and `sub_14107cd10(&result_12[0x6d50], 0x1f4)` (`.opencode-findings/home-command-1207.md:33-47`). |
| Gamemode | **No** on the `/dim` path | No gamemode compare in 0x1400781f0; in 0x140273130 the only state read of that family is `0x140273b7b mov eax, dword ptr [rdi + 0xe6e8]` inside the `r14 == 0` (empty-name) branch reached only when the name/directory lookup degenerates. The meaning of client+0xe6e8 is not proven here – do not assume it is the gamemode. |
| Realm-kind | **Indirectly**: name must exist in the realm directory | `0x1402732bc-0x1402732df` lookup; failure → `§cThat world is not written anywhere.` at `0x140273e9d`. |
| Argument validity | **Yes** for `/dim seed` | Parse/overflow checks at `0x140077097-0x14007735c`, error message at `0x1400770bf`. |

No privilege, mirror or gamemode rejection message exists anywhere in the handler.

## 5. Observable effects

- `/dim random` / `/dim seed N` → creates (or reuses) a dimension, prints its info line
  (seed and the knob fields `pull day lands ores mix mobs beds haze` assembled at
  `0x140078525-0x14007875d`, format pieces at 0x141f37ac3 region: `-haunted`, `-calm, sea,
  poison air`, `§7: pull `, `, day `, `, lands `, `, ores `, `, mix `, `, mobs `, `, beds `,
  `, haze `), then travels into it (`0x140273130`).
- `/dim home` → travels to the stored Home realm; silent no-op if no Home key is known.
- `/dim hall` / `/dim hub` → travels to the Hallway; `§cThat world is not written anywhere.`
  if the realm is not in the directory.
- Bare `/dim`, `/dim seed`, `/dim seed a b`, `/dim random x` → usage/error text only.
- `/dim <words>` → creates/reuses a words-derived dimension and travels.

## 6. Unknowns (and what would resolve them)

1. **Wire-level join**: where exactly `0x140273130` sends the client `join` and whether the
   server can reject a `/dim` switch. Resolve by decompiling the branch at
   `0x2743e1-0x274519` and the callees `0x14016ec60` / `0x14034e750` / `0x140771480` with a
   full BN database, or capturing a local session with the emulator.
2. **Directory key format**: what string keys client+0x7380 and client+0x7478 use (realm key
   display vs. short names like `hall`). Resolve from the insert routine `0x14077b5e0` and a
   debugger watch on the map.
3. **Meaning of client+0xe6e8** (read at 0x140273b7b): unclassified state field, not proven
   to be gamemode.
4. **Legacy words → dimension**: the exact hash/seed derivation after
   `0x1400783f0 call 0x1412ae5a0` (name, key, seed, theme). Resolve by decompiling
   `0x1412ae5a0` and the `Dim` builder at `0x140077554`.
5. **`/dim home` fallback** when the Home key exists but is missing from the directory: the
   code falls into the empty-name travel path; its observable result was not executed or
   proven statically.
6. **`/dim pack`**: not a `/dim` form – the handler only calls `0x140076fe0` with argc 0 or 1,
   while the `pack` branch requires argc > 1 (`0x140076ffa cmp r8, 1` / `0x14007700a cmp
   dword ptr [rax], 0x6b636170`). `/dim pack` is consumed as a legacy word instead.
7. **`/dim hall` "discovered worlds" UI flow** (`src/dims/discovered.rs`): not traced beyond
   the module's presence and its `: /tp ` format string.
8. The high-bit tag `0xb3e62f0000000000` on random dimension keys: purpose unknown (possibly a
   key namespace marker).
