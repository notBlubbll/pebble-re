# `/new` command family - installed build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`,
re-hashed in this session). The `Pebble.exe` in the repo root is the older 2026121206 build;
every address below is for the installed 1207 image (image base `0x140000000`).

Method: read-only static analysis - string/offset inspection of the installed image plus a
linear `objdump -d` listing of it (written to a temp file, never to the repo). No client was
attached to or restarted; no binary, save, asset or tracked file was modified. Addresses are
`VA` (or `file offset / VA` for `.rdata` literals). Color markers are stored as UTF-8
`C2 A7` ("§") followed by the letter, so `§c...` is `c2 a7 63 ...`.

## Executive summary

All seven `/new` forms documented by the built-in help exist in 2026121207 and are
dispatched from the chat command handler: the `/new` token is matched in the dispatcher at
`0x14006a58e`/`0x14006a598` and branches to `0x14006dbd5 call 0x140078a80`, the `/new`
handler. That handler lowercases its first argument and switches on its length (3-9):
`dim`/`dimension` -> dimension handler `0x140076fe0`; `dungeon`/`village` -> test-scenario
handler `0x140076700`; `boss` -> Stone Knights arena code; `loot` -> the shared `/loot`
handler `0x1411cf6a0`; `world` (or no argument) -> world regeneration `0x140213d20`.
A separate routing predicate `0x1411e3780` classifies `/new` forms; in the dispatcher at
`0x1400693e6` a "false" classification branches to `0x140069478`, which appends
"§cThat command is unavailable in the connected test realm. /test returns you to your
previous realm." Only `/new dungeon`, `/new village` and `/new loot` classify "true".
No direct read of the owner/test byte `client+0x3790` or the mirror byte `client+0x3bc0`
occurs anywhere in the `/new` handler region; the dungeon/village path instead checks
`client+0xee10 == 1`, `client+0xe6e2 == 0` (dead flag), `[client+0x3768] == -1`,
`[client+0x2780] == 2` and a test-realm-idle predicate `0x1411b0390` twice.
Dimension, boss, world and loot paths carry no privilege/mirror/gamemode check in the
handler itself; deeper callees were not audited.

## 1. Existence and exact syntax strings

### 1.1 Help table (entries 1-7)

The built-in help table lists the forms. Existing inventory (same build):

> `.opencode-findings/command-inventory-1207.md:47` - ` 1 /new [world]                                          - regenerate the current world from the same seed and start with a fresh inventory`
> `.opencode-findings/command-inventory-1207.md:48` - ` 2 /new dimension [seed]                                 - enter a dimension, with an optional numeric seed`
> `.opencode-findings/command-inventory-1207.md:49` - ` 3 /new dimension pack <id> [seed]                       - enter a dimension dealt that dimension-pack entry`
> `.opencode-findings/command-inventory-1207.md:50` - ` 4 /new dungeon [seed]                                   - generate a dungeon test world at Home`
> `.opencode-findings/command-inventory-1207.md:51` - ` 5 /new village [seed]                                   - generate a village test world at Home`
> `.opencode-findings/command-inventory-1207.md:52` - ` 6 /new boss stone_knights [seed]                        - enter a fresh Stone Knights practice arena`
> `.opencode-findings/command-inventory-1207.md:53` - ` 7 /new loot <table> <tier>                              - place a loot chest ahead of you`

The same forms appear in the project docs:

> `docs/WORLD.md:203` - `Commands (from the embedded help text):`
> `docs/WORLD.md:205` - ``- `/new dimension [seed]` — `enter a dimension, with an optional numeric seed``
> `docs/WORLD.md:210` - ``- `/new dungeon [seed]`, `/new village [seed]`, `/new boss stone_knights [seed]`,``
> `docs/WORLD.md:211` - ``  `/new loot <table> <tier>``

Exact help-blob offsets in the 1207 image (the second copy at `0x215...` is the duplicate
client flavour noted in the inventory):

| syntax | file offset | VA |
|---|---|---|
| `/new [world]` | `0x1f35d16` | `0x141f38116` |
| `/new dimension [seed]` | `0x1f35d72` | `0x141f38172` |
| `/new dimension pack <id> [seed]` | `0x1f35db7` | `0x141f381b7` |
| `/new dungeon [seed]` | `0x1f35e07` | `0x141f38207` |
| `/new village [seed]` | `0x1f35e3f` | `0x141f3823f` |
| `/new boss stone_knights [seed]` | `0x1f35e77` | `0x141f38277` |
| `/new loot <table> <tier>` | `0x1f35ebf` | `0x141f382bf` |

### 1.2 Type lists and usage strings

The detailed type lists live in the usage-string blob:

> `Pebble.exe (1207) FA 0x1f37afd / VA 0x141f39efd` - `/new dungeon <type> [seed]`
> `Pebble.exe (1207) FA 0x1f37b17 / VA 0x141f39f17` - `keep|tower|hill|cave|small|catacombs`
> `Pebble.exe (1207) FA 0x1f37b58 / VA 0x141f39f58` - `/new village <type> [seed]`
> `Pebble.exe (1207) FA 0x1f37b72 / VA 0x141f39f72` - `plain|frog|snow|ruin`

Other `/new` messages proven in the image (lengths are the `r8` values loaded next to each
`lea`; the leading length byte of a Rust format template is shown where it exists):

| text | file offset | VA | referenced from |
|---|---|---|---|
| `§cUse /new <world|dimension|dungeon|village|boss|loot>.` | `0x1f357b2` | `0x141f37bb2` | `0x140078b1c` (len `0x38`) |
| `§cUse /new dimension [numeric seed].` | `0x1f3565d` | `0x141f37a5d` | `0x1400770bf` (len `0x25`) |
| `§7{name}, seed {seed}` (`c0 07`, `c0 00` placeholders) | `0x1f3564e` | `0x141f37a4e` | `0x140077612` |
| `§cNo pack dimension {id}. Try: {list}` | `0x1f355dc` | `0x141f379dc` | `0x140077411`, `0x1400771d3` |
| `could not roll a dimension: {err}` | `0x1f355fd` | `0x141f37` | `0x1400771e7` |
| `§cCouldn't roll a new dimension. Try /new again.` | `0x1f3561d` | `0x141f37a1d` | `0x1400771e7` (len `0x31`) |
| `§cUse /new dungeon [numeric seed] or /new village [numeric seed].` | `0x1f35599` | `0x141f37999` | `0x1400767e3` (len `0x42`) |
| `§7Stone Knights arena ready.` | `0x1f35248` | `0x141f37648` | `0x1400790c9` (len `0x1d`) |
| `§cUse /new boss stone_knights [numeric seed].` | `0x1f35265` | `0x141f37665` | `0x140078eca` (len `0x2e`) |
| `§7Regenerated {world} with a fresh inventory.` | `0x1f3fe78` | `0x141f42278` | `0x140213eef` |
| `§cThat command is unavailable in the connected test realm. /test returns you to your previous realm.` | `0x1f415e3` | `0x141f439e3` | `0x140069478` (len `0x62`) |
| `A test scenario is already generating.` | `0x1f3d2b1` | `0x141f3f6b1` | `0x14007687d` (len `0x26`) |

## 2. Dispatch and routing

### 2.1 Dispatcher match

The chat command dispatcher (range `0x1400685e0`-`0x140073d0d`, per
`.opencode-findings/command-1207-loot.md:283`) matches the token `new` without the slash:

> `Pebble.exe (1207) VA 0x14006a58a` - `movzwl (%r14),%eax`
> `Pebble.exe (1207) VA 0x14006a58e` - `xor $0x656e,%eax` (`"ne"`)
> `Pebble.exe (1207) VA 0x14006a598` - `xor $0x77,%ecx` (`"w"`)
> `Pebble.exe (1207) VA 0x14006a59e` - `je 0x14006dbd2`
> `Pebble.exe (1207) VA 0x14006dbd2` - `mov %rsi,%rcx` / `0x14006dbd5 call 0x140078a80`

The same call is documented in the loot findings:

> `.opencode-findings/command-1207-loot.md:145` - ``**`/new loot <table> <tier>`:** the `/new` token (`0x14006a58e` `xor eax, 0x656e` / ``

### 2.2 `/new` handler `0x140078a80`

Function `0x140078a80`-`0x140079272` (next function starts `0x140079280`). Arguments:
`rcx` = client, `rdx` = argument slice (`&str` = 16 bytes each), `r8` = argument count.
Behaviour:

- `0x140078aa4 mov %r8,%r12` - argument count kept in `r12`.
- `0x140078aac mov 0x8(%rdx),%r15` - length of the first argument.
- `0x140078b6a`-`0x140078cca` - first argument copied through an ASCII lowercase loop
  (`movzbl (%rbx,%rax,1),%r8d` ... `or %r8b,%r9b`), so subcommands are case-insensitive.
- `0x140078cce lea -0x3(%r15),%rax` / `cmp $0x6,%rax` / `ja 0x140078b1c` then
  `0x140078cdf movslq (%r8,%rax,4),%rax` / `jmp *%rax` - jump table on first-argument
  length 3..9 (table at RVA `0x141f1bd10`). Unknown length/word -> usage `0x140078b1c`
  (`§cUse /new <world|dimension|dungeon|village|boss|loot>.`).

Subcommand compares:

| token | compare site | result |
|---|---|---|
| `dim` | `0x140078ce8 movzwl (%rsi),%eax` / `xor $0x6964` / `xor $0x6d` | `0x140078dcd` -> `call 0x140076fe0` |
| `world` | `0x140078d08 mov $0x6c726f77,%edx` / `xor (%rsi),%edx` / `xor $0x64` | requires `r12 == 1` (`0x140078d20`); `0x140078d2c mov $5,%edi`; `0x140078acb call 0x140213d20` |
| `boss` / `loot` | `0x140078d3e cmpl $0x73736f62,(%rsi)` / `0x140078d4a cmpl $0x746f6f6c,(%rsi)` | boss -> `0x140078de4`; loot -> `0x140078d56 ... 0x140078d65 call 0x1411cf6a0` |
| `dungeon` / `village` | `0x140078d6f mov $0x676e7564,%eax` / `xor $0x6e6f6567` ... `0x140078d89 mov $0x6c6c6976,%eax` | dungeon -> `r9d=5` (`0x140078e92`); village -> `r9d=4` (`0x140078da3`); both -> `0x140078e98 ... call 0x140076700` |
| `dimension` | `0x140078dae movabs $0x6f69736e656d6964` / `xor $0x6e` | `0x140078dcd` -> `call 0x140076fe0` |

`/new` with no argument never reaches the handler in the dispatcher path: the routing
predicate below classifies it "false" (see 2.3). In the handler the no-argument case would
take `rdi = -1` -> `0x140078acb`.

### 2.3 Routing predicate `0x1411e3780`

A leaf predicate `(cmd:&str, arg0:&[u8]) -> bool` used by the chat routing code. It compares
`/new` at `0x1411e37f1`:

> `Pebble.exe (1207) VA 0x1411e37f1` - `cmpl $0x77656e2f,(%rcx)`
> `Pebble.exe (1207) VA 0x1411e37fd` - `test %r8,%r8` / `je 0x1411e3c4a` (false)
> `Pebble.exe (1207) VA 0x1411e3806` - `cmp $0x7,%r9` / `je 0x1411e3ae4`
> `Pebble.exe (1207) VA 0x1411e3810` - `cmp $0x4,%r9` / `jne 0x1411e3c4a`
> `Pebble.exe (1207) VA 0x1411e3848` - `cmp $0x6f,%dl` ("oo") ... `0x1411e3880 cmp $0x74,%dl` ("t") / `0x1411e3889 jmp 0x1411e3ae3`

Per-form result (exact-string checks; `0x1411e3c4a` = `xor %eax,%eax; ret` = false):

| form | result | evidence |
|---|---|---|
| bare `/new` | false | `0x1411e37fd je 0x1411e3c4a` |
| `/new loot ...` | true | token len 4 + "loot" (`0x1411e381a`-`0x1411e3889`) |
| `/new dungeon` | true | len 7, `0x1411e3ae4` ... `jmp 0x1411e3ae3` |
| `/new village` | true | len 7, `0x1411e3ae4` ... `0x1411e3c46 sete %al` |
| `/new world`, `/new dim`, `/new dimension`, `/new boss`, any other | false | fall through to `0x1411e3c4a` |

Call site and consequence:

> `Pebble.exe (1207) VA 0x1400693e6` - `call 0x1411e3780`
> `Pebble.exe (1207) VA 0x1400693eb` - `test %al,%al`
> `Pebble.exe (1207) VA 0x1400693f2` - `je 0x140069478`
> `Pebble.exe (1207) VA 0x140069478` - `lea 0x1eda564(%rip),%rdx  # 0x141f439e3` / `mov $0x62,%r8d` / `call 0x14021c670`

So on this path a "false" classification appends the test-realm rejection message
(quoted in §1.2) and returns; a "true" classification enters the local dispatch chain.
The dispatcher branch itself contains no realm check - whether this path is only reachable
inside the test realm is UNKNOWN (see §7), although the message text names the test realm.

The same predicate is also called from a token scanner at `0x140d8d710` that returns the
first `/new`-like token:

> `Pebble.exe (1207) VA 0x140d8d739` - `call 0x1411e3780`
> `Pebble.exe (1207) VA 0x140d8d75e` - `cmpl $0x77656e2f,(%rdi)`
> `Pebble.exe (1207) VA 0x140d8d766` - `mov $0x4,%ebx`

Local interception of slash commands is consistent with the chat research:

> `docs/CHAT_RESEARCH.md:20` - `expose private intent and is not a privacy-preserving solution. The tested`
> `docs/CHAT_RESEARCH.md:21` - `client intercepted slash commands locally; server-side `/global`, `/world``
> `docs/CHAT_RESEARCH.md:22` - `and `/friends` are not established workarounds for that client.`

## 3. Forms in detail

### 3.1 `/new [world]` (aliases `/newworld`, `/regen`)

- Parse: no argument (`0x140078ac4 mov $0xffffffffffffffff,%rdi`) or `world`
  (`0x140078d2c mov $5,%edi`, exactly one argument required by `0x140078d20 cmp $1,%r12`)
  both converge on `0x140078acb mov %rdi,%r15` / `0x140078ace call 0x140213d20`.
- Implementation `0x140213d20`:
  - `0x140213d31 cmpq $0xffffffffffffffff,0x7fe0(%rcx)` / `je 0x140213f44` - if a world
    record exists, rebuild in place: calls `0x14034c730`, `0x14020ec20`, resets player
    position/spawn fields `0xe620`-`0xe6e0`, `0x140974a20`, resets `client+0x7810`
    (`0x140016d00`, `0x141e7ed60`), `0x140205480`, `0x140213fd0`, then formats
    `0x141f42278` (`§7Regenerated {world} with a fresh inventory.`) and appends it via
    `0x14021c670`.
  - else `0x140213f44`: `mov 0xe6ec(%rsi),%r9d` / `mov 0x8e48(%rsi)` ... /
    `0x140213f75 call 0x1402084b0` - starts world generation with the current world's
    seed/kind parameters.
- The help text states the observable effect: regenerate from the same seed with a fresh
  inventory (`0x141f38116` blob).
- Aliases: help entries 62/63 (`/newworld`, `/regen`); dispatcher literal `newworld` at
  `FA 0x69e64`, `/regen` chunk at `FA 0x696e8`.

### 3.2 `/new dimension [seed]` (also `/new dim`, `/new dimension seed <n>`)

- Implementation `0x140076fe0` (rcx = client, rdx = args, r8 = count).
- `0x140076ffa cmp $1,%r8` / `0x140077000 cmpq $4,0x8(%rdi)` /
  `0x14007700a cmpl $0x6b636170,(%rax)` - if the first argument is `pack`, jump to the
  pack path `0x14007726e` (§3.3).
- Seed parsing: `0x140077081 cmpq $4,0x8(%rdi)` / `0x14007708b cmpl $0x64656573,(%rax)`
  accepts the keyword `seed` before the number; `0x140077097`-`0x140077269` parses an
  optional `+`/`-` and decimal digits; on failure -> `0x1400770bf` prints
  `§cUse /new dimension [numeric seed].`.
- No argument: `0x1400770f8` generates a random 8-byte key (`call 0x14198e7e4`), masks/ors
  it (`0x14007711f movabs $0xffffffffff,%rbx`, `0x140077129 movabs $0xb3e62f0000000000,%r14`)
  and retries while it collides with an existing dimension key
  (`0x140077149 mov 0x7390(%rsi)`, `0x140077159 mov 0x7388(%rsi)`, `imul $0x160`, compare
  at entry `+0x120`).
- Creation/entry: `0x140077554` - stores the key, `0x14007757d call 0x141337bf0`, optional
  `0x140077594 call 0x140b7fe70`, copies a `0x160`-byte dimension record
  (`0x1400775b2 call 0x141e7ed60`), `0x1400775bf call 0x141e5de00`,
  `0x1400775cc call 0x140178190`, then formats `0x141f37a4e` (`§7{name}, seed {seed}`).

### 3.3 `/new dimension pack <id> [seed]`

- `0x14007726e lea 0x10(%rdi),%rax` - pack id is the next argument; the remaining count is
  reduced by two (`0x14007730d add $0xfffffffffffffffe,%rbx`).
- `0x140077282 call 0x140b77840` (load pack), `0x14007729a call 0x140e8a100` (look up
  entry by id). Failure formats `§cNo pack dimension {id}. Try: {list}` (`0x141f379db`,
  see also `0x140077411` and `0x1400771d3`).
- Success feeds the same dimension creation path as 3.2. The embedded pack JSON is at
  `0x211d458` with 8 entries (`statue-garden`, `liminal-statues`, `tiny-islands`,
  `floating-tree-grid`, `bare-woods`, `grey-city`, `sky-stilts`, `violet-isles`), per
  `docs/WORLD.md:213-223`.

### 3.4 `/new dungeon [seed]`

- Dispatch: `0x140078d83 je 0x140078e92` (`r9d=5`) -> `0x140078e98` -> `call 0x140076700`.
- Implementation `0x140076700` (rcx = client, rdx = args, r8 = count, r9d = type 5):
  - `0x140076725 mov %r9d,%edi` - type code saved.
  - Gates (in-test-realm branch): `0x14007673b call 0x1411b0390`;
    `0x140076744 cmpb $0x1,0xee10(%rsi)`; `0x140076751 call 0x1411b0390` again;
    `0x140076761 cmpb $0x0,0xe6e2(%rsi)`; `0x14007676e cmpl $0xffffffff,0x3768(%rsi)`;
    `0x14007677b mov 0x2780(%rsi),%rax` / `cmp $0x2,%eax`.
  - Failure text: `0x1400767e3 lea ...# 0x141f37999` (usage) or
    `0x14007687d lea ...# 0x141f3f6b1` (`A test scenario is already generating.`).
  - Generation: `0x140076846 movl $0x9,0x20(%rsp)` / `0x14007684e mov %rsi,%rcx` /
    `0x140076851 mov %edi,%r8d` / `0x140076854 call 0x1402084b0` with `rdx` = parsed seed
    or a random seed from `client+0xea20` (`0x14007682c`-`0x140076843`).
  - When the test realm check `0x1411b0390` is false, `0x1400767b0` still parses the seed
    and reaches the same `0x140076846` call.
  - The type list is printed from `0x141f39f17` (`0x140076d34 cmove %rcx,%rdx` with
    `cmp $0x5,%edi` at `0x140076d20`); where `keep|tower|hill|cave|small|catacombs` is
    actually parsed is UNKNOWN (§7).

### 3.5 `/new village [seed]`

Identical to 3.4 with `r9d = 4` (`0x140078da3`), type list `plain|frog|snow|ruin`
(`0x141f39f72`, selected at `0x140076d38`-`0x140076d46` when `edi != 5`).

### 3.6 `/new boss stone_knights [seed]`

- `0x140078de4 dec %r12`; no remaining tokens -> usage (`0x140078eb1` -> `0x140078eca`).
- `0x140078ded mov 0x10(%rdx),%rax` / `0x140078df1 mov 0x18(%rdx),%r8` /
  `0x140078e00 call 0x140423b50` - lowercases the type token (helper returns
  `(len, ptr, len)` at `0x48(%rsp)`; see `0x140423ce7 mov %rsi,(%rcx)`).
- Type compare `0x140078e4f` (one arg) and `0x140078f18` (two args):
  `cmp $0x5` / `cmp $0x7` / `cmp $0xd` then `movabs $0x6e6b5f656e6f7473` (`"stone_kn"`) and
  `lea 0x32(%rax),%r8` where `rax = 0x73746867696e6b2d` (`"-knights"`; `0x2d+0x32=0x5f` =
  `_`). Both `stone_knights` and `stone-knights` are accepted (second variant
  `0x73746867696e6b2d` vs `0x73746867696e6b2d` at `0x140078e77`-`0x140078e8b`).
- Seed: `0x140079115`-`0x1400791f0` parses argument 3 as an optional signed decimal
  (`r13` = args slice, `0x20/0x28(%r13)`).
- Arena setup `0x140078f9a`: RNG from `client+0xea20`
  (`0x140078fa4 add 0xea20(%rcx),%r9`), `0x140079001 call 0x140a6d990`,
  `0x140079010 call 0x141e5de00`, `0x14007901d call 0x140178190`,
  `0x140079079 call 0x14077b5e0` (`client+0x7478`), `0x1400790b9 call 0x140273130`,
  `0x1400790be movl $0x0,0xe650(%r14)`, then appends `§7Stone Knights arena ready.`
  at `0x1400790c9`.

### 3.7 `/new loot <table> <tier>`

Fully covered by existing research; the `/loot` token is stripped and the remaining
arguments are forwarded to the same handler:

> `.opencode-findings/command-1207-loot.md:150` - ``> `Pebble.exe (1207) VA 0x140078d4a` - `cmp dword ptr [rsi], 0x746f6f6c` (`"loot"`)``
> `.opencode-findings/command-1207-loot.md:152` - `So `/new loot X Y` is literally `/loot X Y`: the `loot` token is removed and the remaining argument slice/count are forwarded to the same handler.`

## 4. Gates

| gate | applies to | evidence | status |
|---|---|---|---|
| privilege / owner `client+0x3790` | none of the `/new` forms | no `0x3790(` access in `0x140072e00`-`0x140079400` | verified absent in that range |
| mirror `client+0x3bc0` | none | no `0x3bc0(` access in the same range | verified absent |
| test-realm routing | bare `/new`, `/new world`, `/new dimension`, `/new boss` classify false at `0x1411e3780`; dispatcher appends the test-realm message | `0x140069478` -> `0x141f439e3` | behavior verified; realm precondition UNKNOWN |
| test realm idle | `/new dungeon`, `/new village` | `0x14007673b` and `0x140076751` `call 0x1411b0390` (checks `0x3110==1`, `0x55d0==0`, `0x3640/0x3600/0x3620==-1`, `0x3111==0`, `0x3113==0`, realm string `.creative-test:` at `0x1411b049d`) | verified predicate, semantics inferred |
| state byte `client+0xee10 == 1` | dungeon/village | `0x140076744 cmpb $0x1,0xee10(%rsi)` | verified check; meaning UNKNOWN |
| dead flag `client+0xe6e2 == 0` | dungeon/village | `0x140076761 cmpb $0x0,0xe6e2(%rsi)` | verified; `0xe6e2` is the death flag per `.opencode-findings/pvp-protocol-1207.md:118` (`early-out only on death flag `[this+0xe6e2] != 0` or hurt cooldown`) |
| `[client+0x3768] == -1` | dungeon/village | `0x14007676e` | verified check; field meaning UNKNOWN |
| `[client+0x2780] == 2` (u64) | dungeon/village | `0x14007677b` | verified check; field meaning UNKNOWN |
| current world exists `client+0x7fe0 != -1` | `/new world` local rebuild path | `0x140213d31` | verified; else generation request |
| gamemode | none found | no gamemode check in the handler | UNKNOWN for deeper callees |

## 5. Observable effects

| form | effect |
|---|---|
| `/new`, `/new world` | regenerates the current world in place and prints `§7Regenerated {world} with a fresh inventory.`; if no world record, requests generation through `0x1402084b0` |
| `/new dimension [seed]` | creates/enters a dimension record (`0x141337bf0`, `0x140178190`), prints `§7{name}, seed {seed}`; random unique key when no seed |
| `/new dimension pack <id> [seed]` | same, with the dimension template from the built-in pack entry; `§cNo pack dimension {id}. Try: {list}` on unknown id |
| `/new dungeon [seed]` | starts a dungeon test scenario at Home through `0x1402084b0` (type code 5) |
| `/new village [seed]` | starts a village test scenario at Home (type code 4) |
| `/new boss stone_knights [seed]` | builds and enters a Stone Knights arena, prints `§7Stone Knights arena ready.` |
| `/new loot <table> <tier>` | places a stocked loot chest ahead (shared `/loot` handler; see `command-1207-loot.md`) |

## 6. Unknowns

| claim | status | what would resolve it |
|---|---|---|
| Semantics of `client+0x2780`, `+0x3768`, `+0xee10` | UNKNOWN | decompile their writers (`0x14014c8ee`, `0x14032fbdd`, `0x140076cd5`, `0x140076f30`) or runtime watch |
| Whether the `0x140069478` rejection is only reachable in the test realm | UNKNOWN | trace the caller of the dispatcher and the realm state at `0x1400693e6` |
| Meaning of predicate `0x1411e3780` true/false | PARTIAL - documented per-form outcomes; the routing consequence is proven only at `0x1400693e6` | name the caller functions `0x1403c9cf9`, `0x1403c9ee2`, `0x140d8d739` |
| Where `keep|tower|hill|cave|small|catacombs` / `plain|frog|snow|ruin` are parsed | UNKNOWN - not present as immediates in `0x140076700`-`0x140077a40` | inspect `0x1402084b0` and the world generator `0x14077b5e0` |
| Whether dimension creation sends a server message | UNKNOWN | inspect `0x141337bf0` / `0x140178190` for network queue writes |
| Pack id list shown in `Try:` | UNKNOWN (the 8 built-in ids are documented in `docs/WORLD.md:219-220`) | run the failure path or inspect the list formatter at `0x140077395`-`0x14007742d` |
| Deeper gates inside `0x1402084b0`, `0x14077b5e0`, `0x140273130`, `0x141337bf0` | UNKNOWN | decompile those functions |

## 7. Address index

| VA | role |
|---|---|
| `0x14006a58e` / `0x14006a59e` | dispatcher match of `new` / branch |
| `0x14006dbd5` | `call 0x140078a80` |
| `0x140078a80`-`0x140079272` | `/new` handler |
| `0x140078acb` / `0x140213d20` | world path / implementation |
| `0x140078dcd` / `0x140076fe0` | dimension path / implementation |
| `0x140078e98` / `0x140076700` | dungeon/village path / implementation |
| `0x140078de4`-`0x140079115` | boss parsing and arena |
| `0x140078d65` / `0x1411cf6a0` | loot forward / shared `/loot` handler |
| `0x1411e3780` | routing predicate |
| `0x1400693e6` / `0x140069478` | predicate call site / test-realm message append |
| `0x140d8d710` | `/new` token scanner |
| `0x1411b0390` | test-realm idle predicate |
| `0x1402084b0` | world/test-scenario generation entry used by `/new world`, `/new dungeon`, `/new village` |

Existing related research: `.opencode-findings/command-inventory-1207.md`,
`.opencode-findings/command-1207-loot.md`, `docs/WORLD.md:203-240`,
`docs/CHAT_RESEARCH.md:16-21`.
