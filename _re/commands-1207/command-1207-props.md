# `/props` - Pebble slash command, build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The repo-root `Pebble.exe` is the older 2026121206 build; every
address below is the installed 1207 image (`file offset / VA`, VA with image base `0x140000000`;
`.text` maps `VA = file + 0x140000C00`, `.rdata` maps `VA = file + 0x14002400`).

Method: read-only static analysis. PE section table, `.pdata` function boundaries (45,958
runtime-function entries), `objdump -d -M intel` on the exact ranges cited, and byte scans for
string immediates and struct displacements. No Binary Ninja analysis was started, no client or
server was attached to, and no binary, save, asset or tracked file was modified.

## Executive summary

`/props` is a real top-level client slash command in 1207: the 5-byte token is compared at
VA `0x14006a1da`-`0x14006a1ec` inside the slash-command dispatcher `sub_1400685e0`, and the match
calls the dedicated handler `sub_1402e2b60` at `0x14006e3a6` (the handler's only caller). The
only documented syntax is the usage literal `§cUsage: /props furnace|fuel|cook|flint|take|oldfurnace
x y z ...` (file `0x1f464d1` / VA `0x141f488d1`, 66 bytes), but the handler accepts a much larger
first-token set (`list dump jars fuel cook take mine film place clear photo tools status frames
bottles paintings furnace flint oldfurnace fuelall cookall takeall`) and coordinates are required only
for the furnace/prop family (argc >= 4, parsed as floats with `~` = player position). No
privilege/owner (`+0x3790`), Magic Mirror (`+0x3bc0`), realm-key (`+0x3bc8`), gamemode (`+0xe67c`,
only formatted into a debug line) or `+0xee16` gate exists anywhere in the handler or in the
`/props` dispatch arm. The sole client-side routing condition sits outside the command: the
dispatcher is called from `sub_140035c30` only when `[rsp+0x80] == 0` and `client+0xee16 == 0`
(`0x14003b6f9`-`0x14003b713`); those two flags' meaning is unproven (`+0xee16` is a UI-state byte
written at `0x1401d82dc` next to the literal `inv_place`). Effects are staged as protocol entries in
the client map at `+0x88a0` and as world-object updates in the map at `+0x88f0`, plus chat
feedback; the exact per-subcommand semantics and the tag-to-JSON-message mapping are UNKNOWN.

## 1. Existence and dispatch

- Top-level compare, `/props` arm (file `0x695da`, VA `0x14006a1da`), bytes
  `b8 70 72 6f 70 41 33 06 41 0f b6 4e 04 83 f1 73 09 c1 0f 84 a7 41 00 00`:
  `mov eax,0x706f7270; xor eax,[r14]; movzx ecx,byte [r14+4]; xor ecx,0x73; or ecx,eax; je 0x14006e399`.
  `r14` = `args[0].ptr`, so the compare is `"prop"` + `'s'`, exactly 5 characters (the 5-byte
  length group of the dispatcher).
- Arm at VA `0x14006e399`, bytes `48 8b 4c 24 38 4c 89 fa 4c 8b 44 24 40 e8 b5 47 27 00 e9 b1 e3 ff ff`:
  `mov rcx,[rsp+0x38]; mov rdx,r15; mov r8,[rsp+0x40]; call 0x1402e2b60; jmp 0x14006c761`.
  There is no conditional or gate between the token match and the call.
- Function boundaries from `.pdata`: dispatcher `0x1400685e0`-`0x140073d0d`; `/props` handler
  `0x1402e2b60`-`0x1402e8bdc`.
- An exhaustive `E8 rel32` scan of `.text` finds exactly one caller of `0x1402e2b60`:
  file `0x6d7a6` (VA `0x14006e3a6`), i.e. the `/props` arm itself.
- `/props` is not in the built-in help table (78 entries) - the table has no props row
  (`command-inventory-1207.md:42`: "Descriptor table file `0x1f370b0` / VA `0x141f394b0`, 156 rows of `(ptr,len)` = 78 entries. Rows alternate syntax, description.").
- `/props` is not in the two multiplayer command-name arrays
  (`command-inventory-1207.md:135-138`: "Array A ... `/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`" / "Array B ... `/visit/tp/gamemode/op/deop/kick/ban/unban/time/weather`").
- The earlier inventory already proved the command exists and gave the string offset
  (`command-inventory-1207.md:158`: "| `/props` | `§cUsage: /props furnace|fuel|cook|flint|take|oldfurnace x y z` | `0x1f464db` / VA `0x141f488db` |").
  Note the offset there (`0x1f464db`) is the `p` of `props`; the literal starts at `0x1f464d1`
  (the `§c` marker), see section 2.
- No user documentation mentions the command. The docs only mention the `props.json` save
  sidecar (`docs/SAVES.md:295`: "| `props.json` | JSON | props |";
  `docs/WORLD.md:102`: "with `edits.json`, `props.json`, `carts.json`, `boats.json` alongside. Blocks are stored").

## 2. Syntax forms

### 2.1 The usage literal

- File `0x1f464d1` / VA `0x141f488d1`, length `0x42` (66), bytes
  `c2 a7 63 55 73 61 67 65 3a 20 2f 70 72 6f 70 73 20 66 75 72 6e 61 63 65 7c 66 75 65 6c 7c 63 6f 6f 6b 7c 66 6c 69 6e 74 7c 74 61 6b 65 7c 6f 6c 64 66 75 72 6e 61 63 65 20 78 20 79 20 7a 20 2e 2e 2e`
  = `§cUsage: /props furnace|fuel|cook|flint|take|oldfurnace x y z ...`.
- Printed at VA `0x1402e406c` (`48 8d 15 5e 48 c6 01` = `lea rdx,[0x141f488d1]`,
  `41 b8 42 00 00 00` = `mov r8d,0x42`, then `e9 82 85 f3 ff` = `jmp 0x14021c670`, the chat
  message printer used by e.g. `/gamemode` feedback).
- Reached from `0x1402e3fd4` (`je 0x1402e406c`, argc == 1), `0x1402e4011` (argc == 2),
  `0x1402e404d` (`72 1d` = `jb 0x1402e406c`, argc < 4) and `0x1402e4066` (any coordinate parse
  failure, `test r13b,1; je 0x1402e70b3`). So the documented forms require
  `sub x y z` (four tokens).

### 2.2 First-token dispatch (length jump table)

Handler prologue `0x1402e2be7`: `49 8d 47 fc` `lea rax,[r15-4]`, `48 83 f8 05` `cmp rax,5`,
`0f 87 c8 13 00 00` `ja 0x1402e3fbd`; then `lea rcx,[0x141f2ef30]` / indirect `jmp rax`.
Jump-table bytes at file `0x1f2cb30`:
`d5 3c 3b fe e7 4a 3b fe 80 3d 3b fe 4a 4e 3b fe 8d 50 3b fe 6e 50 3b fe`
(relative int32 entries, target = table VA + entry), decoded:

| token length | arm VA | first-token compares in that arm |
|---|---|---|
| 4 | `0x1402e2c05` | `list`, `dump`, `jars`, `fuel`, `cook`, `take`, `mine`, `film` |
| 5 | `0x1402e3a17` | `place`, `clear`, `photo`, `tools` |
| 6 | `0x1402e2cb0` | `status`, `frames` |
| 7 | `0x1402e3d7a` | `bottles` |
| 8 | `0x1402e3fbd` | (matcher directly) |
| 9 | `0x1402e3f9e` | `paintings` |

Each arm falls through to `0x1402e3fbd` when its compares miss. Example bytes for `fuel`
(VA `0x1402e2c2c`): `41 81 3e 66 75 65 6c` = `cmp dword [r14],0x6c657566`.

### 2.3 Second matcher (`sub_14002d330`)

Called from `0x1402e3fc3` (`e8 68 93 d4 ff`). It switches on `len-4` (`48 83 c2 fc`,
`48 83 fa 06`, `ja default`) through a table at `0x141f19938` (bytes
`16 3a 11 fe 97 3a 11 fe a9 3a 11 fe 3e 3a 11 fe a9 3a 11 fe a9 3a 11 fe ac 3a 11 fe`):

- len 4 (`0x14002d34e`): `fuel` (`81 39 66 75 65 6c`), `cook`, `take`, `mine`.
- len 5 (`0x14002d3cf`): `flint`.
- len 7 (`0x14002d376`): `furnace`, `fuelall`, `cookall`, `takeall`.
- len 10 (`0x14002d3e4`): `oldfurnace` (`48 b8 6f 6c 64 66 75 72 6e 61` ... `xor rcx,0x6563`).
- other lengths return false.

`fuel/cook/take/mine` are already caught by the len-4 arm, so the matcher mostly decides
`furnace`, `fuelall`, `cookall`, `takeall`, `flint`, `oldfurnace`.

### 2.4 Coordinates

For every token the matcher accepts, the handler parses three coordinates as floats through
`0x141e73530` (`f3 0f 10 0c 24` style call sites at `0x1402e3fe2`, `0x1402e401b`, `0x1402e4057`):
- arg index 1 -> x (`mov rcx,[rdi+0x10]; mov rdx,[rdi+0x18]`, `0x1402e3fda`),
- arg index 2 -> y (`0x1402e4013`),
- arg index 3 -> z (`0x1402e404f`).
Each coordinate accepts `~` as "use the player's current coordinate": e.g. at `0x1402e7637`
the code compares the first byte with `0x7e` (`cmp BYTE PTR [rax],0x7e`) and substitutes
`[rsp+0x260..0x268]` (player position). Extra tokens beyond `x y z` are ignored by the
furnace arm but are consumed by others, e.g. `fuel` requires a 4th value
(`0x1402e7f21`: `cmp rbx,5; jb 0x1402e52f1`) and reads arg 4 as a float.

### 2.5 Second-stage dispatch (`0x1402e70b3`)

After a successful parse the token is matched again (`0x1402e70e2` `cmp r15,7`; `jne 0x1402e7564`):

| token | target | address of compare |
|---|---|---|
| `furnace` | `0x1402e759a` | `0x1402e70ec`-`0x1402e70ff` |
| `cookall` | `0x1402e808a` | `0x1402e7105`-`0x1402e7118` |
| `takeall` | `0x1402e81da` | `0x1402e711e`-`0x1402e7131` |
| any other len-7 | `0x1402e7f9d` | `0x1402e7131` |
| len 4 (`cook`/`take`/`mine`) | `0x1402e7f76` -> `0x1402e808a` / `0x1402e81da` / `0x1402e87f3` | `0x1402e7564`-`0x1402e7568` |
| len 10 `oldfurnace` | `0x1402e759a` | `0x1402e756e`-`0x1402e7594` |
| other (`fuel`, `fuelall`, `flint`) | `0x1402e7f9d` | `0x1402e756e` / `0x1402e7572` |

### 2.6 Fallback forms

- `/props` with no arguments (`0x1402e2bd7`: `test r8,r8; je 0x1402e40ee`) and any first token
  that matches nothing (`0x1402e40ee`) enter the same fallback. It reads integer coordinates
  from args 1-3 with helper `0x14002d410` (missing arg returns the `r9d` default:
  `0xde`, `0x40`, `0xe4`) and then stages a compound prop entry set against the world map
  (tags `0x1010f`, `0x10112`, `0x10110`, `0x10143`, `0x10119`, `0x1011a`, `0x1011b`,
  `0x1011c`, `0x10124`). The user-visible purpose of this fallback is UNKNOWN.
- The token `film` (len-4 arm, `0x1402e2c60`-`0x1402e2c67`) is followed by a held-item check
  (`client+0x6d58`/`0x6d60`/`0x70b8`, block id word `0x15a` at `0x1402e2c94`) - not a
  coordinate form.

## 3. Local-vs-multiplayer routing

- The slash dispatcher `sub_1400685e0` is called from exactly one real call site, VA
  `0x14003b7ae` (`e8 2d ce 02 00`) inside the huge UI function `sub_140035c30`
  (`0x140035c30`-`0x14004674e`), right after `cmp BYTE PTR [rbx],0x2f` (`0x14003b79a`).
- That call is guarded, VA `0x14003b6f9`:
  `80 bc 24 80 00 00 00 00` `cmp BYTE PTR [rsp+0x80],0x0`
  `0f 85 82 00 00 00` `jne 0x14003b789`
  `48 8b 44 24 68` `mov rax,[rsp+0x68]`
  `80 b8 16 ee 00 00 00` `cmp BYTE PTR [rax+0xee16],0x0`
  `75 74` `jne 0x14003b789`
  Only when both bytes are 0 does execution reach the dispatcher at `0x14003b7ae`;
  otherwise it jumps to `0x140045a11`.
- `client+0xee16` is a single byte: only writers in `.text` are
  `0x1401d82dc` `c6 86 16 ee 00 00 01` (`mov byte [rsi+0xee16],1`, in
  `sub_1401d7d70`) and `0x1400a6236` `c6 81 16 ee 00 00 00` (`mov byte [rcx+0xee16],0`).
  Readers: `0x14003b70c`, `0x14003f3cf` (`f6 80 16 ee 00 00 01` `test byte [rax+0xee16],1`),
  `0x14008a57d`, `0x1400a6229`. `sub_1401d7d70` also writes camera fields
  (`+0xe4b0`, `+0xe4bc`, `+0xe4c0`, `+0xe4d0`, `+0xe4d4`), clears `+0x6220`, and formats the
  literal `inv_place` (`0x141f35a88`, len 9) - i.e. it is a UI/inventory-placement state
  transition, not a network-state test. Exact meaning of the byte: UNKNOWN.
- No routing test for realm, mirror, owner or gamemode exists in the `/props` arm or in
  `sub_1402e2b60` (see section 4). Whatever realm the player is in, the same client-side
  handler runs and stages the same protocol entries into `client+0x88a0`
  (`0x14077dc50` insert calls, e.g. `0x1402e7ee4`) and the world-object store `client+0x88f0`
  (`0x14090adc0`, e.g. `0x1402e7f0c`). In singleplayer those messages are consumed locally;
  in multiplayer they go to the server. Whether the server accepts or rejects them is
  server-side and was NOT analysed: UNKNOWN.

## 4. Gates

Verified by direct byte scans of the whole handler and the whole dispatcher function:

| gate | in `/props` arm or handler | evidence |
|---|---|---|
| owner/test `client+0x3790` | **absent** | no `90 37 00 00` in `0x1402e2b60`-`0x1402e8bdc` or `0x1400685e0`-`0x140073d0d` except help text `0x14006999b` |
| mirror `client+0x3bc0` | **absent** | no `c0 3b 00 00` in the handler; dispatcher has only `0x1400698e7` (help) and `0x14006a08e` (`/visit`) |
| realm key `client+0x3bc8` | **absent** | dispatcher only `0x140069113`, `0x140069d63`; handler none |
| `client+0xee16` | **absent** | only outer routing, section 3 |
| gamemode `client+0xe67c` | **read once, not compared** | `0x1402e56b2` `49 8d 86 7c e6 00 00` `lea rax,[r14+0xe67c]`, the pointer is only passed as a formatting argument to `0x141e5d5e0` at `0x1402e576e` |
| operator / permission byte | **none found** | no other permission-like client field is read; `+0xee11` is read/written only by `/gamemode` (`0x140073d94`, `0x140074013`), not by `/props` |

The only conditions in the handler are argument validation:
- `0x1402e3fd0` `cmp rbx,1; je usage`, `0x1402e400d` `cmp rbx,2; je usage`,
  `0x1402e4049` `cmp rbx,4; jb usage`, `0x1402e4062` coordinate parse result.
- `0x1402e759a` `cmp rbx,4; je 0x1402e7d4d` (furnace with exactly x y z).
- `0x1402e7f21` `cmp rbx,5; jb 0x1402e52f1` (generic prop arm needs a 4th value).
- `0x1402e817a` prints `§cUnknown item` (`0x141f48860`, len 0x0f:
  `0f 54 c2 a7 63 55 6e 6b 6e 6f 77 6e 20 69 74 65 6d` region) when the prop lookup fails.

## 5. Observable effects

- Chat feedback: the usage line (section 2.1), `§cUnknown item` (`0x1402e818c` with
  `lea rdx,[0x141f48860]; mov r8d,0xf; call 0x14021c670`), and a debug line built from
  `0x141f44ab7` (`eye {} fwd {} hit {} target {} hp {}/{}` plus `splash_bigfx` labels) at
  `0x1402e575a`-`0x1402e5791`.
- Prop/world state: the handler resolves a prop at the given position in the world-object map
  (`client+0x88f0`) via `0x14011aaf0` (`0x1402e80ca`, `0x1402e81f9`) or `0x140745930`
  (`0x1402e88b0`), reads/writes the interaction state block `client+0xe628`-`client+0xe668`
  (e.g. `0x1402e5848`-`0x1402e5878`), and for `mine` writes floats at prop `+0xa0`, `+0xa4`,
  `+0xa8` (`0x1402e88c8`-`0x1402e88df`).
- Protocol staging: message structs are inserted into the map at `client+0x88a0` with
  `0x14077dc50` and then applied with `0x14090adc0`. Observed entry tags include `0x30101`
  (`0x1402e7dd5` `48 c7 40 10 01 01 03 00`), `0x20113` (`0x1402e7e0c`), and the
  `0x1010f/0x10112/0x10110/0x10143/0x10119/0x1011a/0x1011b/0x1011c/0x10124` set from the
  fallback/compound path. The tag values are verified; their mapping to JSON message names is
  UNKNOWN. The protocol catalog has matching families:
  `PROTOCOL.md:454`: "get_furnaces edit_furnace record gave got finish get_bed_claims set_bed_claim site",
  `PROTOCOL.md:468`: "get_hung_pictures edit_hung_picture hung get_realm_props edit_realm_prop prop clear",
  `PROTOCOL.md:485`: "chest_slots furnaces furnace_changed furnace_edited chest_edited bed_claims",
  `PROTOCOL.md:494`: "hung_picture_rejected realm_props realm_prop_changed vehicles vehicle_news".

## 6. Unknowns

| unknown | would resolve it |
|---|---|
| Exact effect of each arm (`furnace`, `cook[all]`, `take[all]`, `mine`, `flint`, `fuel[all]`) and of the no-arg fallback | full HLIL of `sub_1402e2b60` (0x6080 bytes) or dynamic test in a disposable world |
| Meaning of tokens `film`, `place`, `clear`, `photo`, `tools`, `status`, `frames`, `bottles`, `paintings`, `list`, `dump`, `jars` | same |
| Numeric tag -> JSON message name (e.g. `0x30101`, `0x20113`, `0x1010f`) | cross-reference the serde tag table at `0x14212c098` (`PROTOCOL.md:441`) with the enum values |
| Semantics of `[rsp+0x80]` and `client+0xee16` | dynamic breakpoint on `0x14003b6f9`/`0x14003b713`, or HLIL of `sub_140035c30` |
| Server-side permission check for prop edits | server module analysis (not done) |
| Whether `/props` is a developer-only command (not in help) | no static flag found; would need runtime or server policy evidence |

## 7. Address index (1207)

| VA | what |
|---|---|
| `0x14006a1da` | top-level `props` token compare (`b8 70 72 6f 70 ... 0f 84 a7 41 00 00`) |
| `0x14006e399` | `/props` dispatch arm; `0x14006e3a6` call to handler |
| `0x1402e2b60` | `/props` handler `sub_1402e2b60` (`.pdata` 0x1402e2b60-0x1402e8bdc) |
| `0x1402e2be7` | first-token length jump table dispatch (`0x141f2ef30`) |
| `0x1402e3fbd` | matcher call site (`0x14002d330`) |
| `0x1402e3fd0` | x y z requirement / usage branch start |
| `0x1402e406c` | usage printer for `0x141f488d1` |
| `0x1402e40ee` | no-arg / unknown-token fallback |
| `0x1402e70b3` | second-stage dispatch after coordinate parse |
| `0x1402e759a` | furnace/oldfurnace arm |
| `0x1402e7f9d` | generic prop arm (`fuel`, `fuelall`, `flint`) |
| `0x1402e808a` | `cook` / `cookall` arm |
| `0x1402e81da` | `take` / `takeall` arm |
| `0x1402e87f3` | `mine` arm |
| `0x141f488d1` | usage literal (file 0x1f464d1, len 0x42) |
| `0x141f48860` | `§cUnknown item` (file 0x1f46460, len 0xf) |
| `0x141f2ef30` | first-token length jump table (file 0x1f2cb30) |
| `0x141f19938` | matcher length jump table (file 0x1f17538) |
| `0x14003b6f9`-`0x14003b713` | outer UI-state routing gate before local dispatch |
| `0x14003b7ae` | only real call of the slash dispatcher |
| `0x1401d82dc` | only writer of `client+0xee16` = 1 |
| `0x1400a6236` | writer of `client+0xee16` = 0 |
