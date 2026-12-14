# `/realm` in Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is for the 1207 image.

Method: read-only static analysis. PE parsing (`pefile`) and capstone 5.0.7 disassembly of the exact
1207 binary; no Binary Ninja analysis was started, no bn server was queried, and no client, server,
save, account or tracked file was touched. Section mapping used for conversions: `.text` RVA
`0x1000` / raw `0x400`, `.rdata` RVA `0x1f19000` / raw `0x1f16c00`. Addresses are written as
`VA (file offset)`; the binary is stripped, so names are the ones already used by earlier findings
(`sub_14029be80` = realm-join routine, etc.).

## Executive summary

- `/realm` exists in 1207 and is a **top-level client command**: it is in the multiplayer command
  array A (`/help/leaderboard/friends/home/list/realm/msg/...` at `0x1422182f0`), it appears in the
  multiplayer help line as `/realm [name]` (`0x141f438df`), and the chat dispatcher compares the
  literal `/realm` twice (`0x140069e3d`, `0x14006a041`) and jumps to one handler at `0x14006b530`.
- **Syntax: `/realm [name]`** (the help text is the only documented form; everything after the
  command word is re-joined into one name string, so the name may contain spaces).
- **No subcommands were found.** The handler does not match a second word against a keyword list;
  the single argument is a free-form realm/dimension name.
- **Behaviour (three paths):**
  1. no name (or an empty name) -> prints the status line `Current realm | <kind> · Public dimensions | <names>` (`0x1400dc490`);
  2. name found in the client's realm-name collections -> joins a **dimension** realm with that name as key (`0x1400dc1b0` -> `0x14029be80`, key discriminant `2`);
  3. name not found -> sends a server request carrying the name (message tag `0x77`, request counter `client+0x5778`) if the server capability byte `client+0x577c` is set; otherwise prints the status line (`0x1400dbeb0`).
- **Gates:** the `/realm` arm itself checks **no** operator privilege, gamemode or magic-mirror flag.
  The gates it does touch are: server capability `client+0x577c` (only writer: the `PBDLKU.4`
  server message arm at `0x1402a8d18`), the realm-change lock bytes `client+0x3791`/`0x3793`
  (checked in the join routine, `0x14029be8a`/`0x14029be97`; `0x3791` is set by `/test` at
  `0x14014c97f`), pending-action slots `0x3c80`/`0x3ca0`/`0x3cc0`, action state `0x16a8`, and
  `0xee10`.
- **What a realm is:** the server-side world instance a player is in, identified by a
  `RealmKey { kind, key }`: `kind` is Home (`0`), Hall (`1`) or Dimension (`2`, e.g. `book-<hex>`
  or the `.creative-test:` key), and switching is a `join` request. Evidence: the 1207 serde
  metadata (`Realm kind home hall dimension`), the client's current-key field at `client+0x3bc8`,
  and the realm-kind label switch that prints Home / Hall / Creative Test.

## 1. Existence and dispatch

### 1.1 Multiplayer command array A

Array A is a static `&[&str]` at VA `0x1422182f0` (file `0x2215ef0`), followed by a
`(ptr, len)` descriptor table at `0x142218348`:

```
0x1422182f0: 2f 68 65 6c 70 2f 6c 65 61 64 65 72 62 6f 61 72   /help/leaderboar
0x142218300: 64 2f 66 72 69 65 6e 64 73 2f 68 6f 6d 65 2f 6c   d/friends/home/l
0x142218310: 69 73 74 2f 72 65 61 6c 6d 2f 6d 73 67 2f 72 2f   ist/realm/msg/r/
```
i.e. `/help /leaderboard /friends /home /list /realm /msg /r /tpa /tpaccept /mute /unmute /clearchat`
(`.opencode-findings/command-inventory-1207.md:136` lists the same string).

### 1.2 Multiplayer help line

The only syntax text for the command is in the multiplayer help blob at `0x141f438c0`:

```
0x141f438d0: 72 69 65 6e 64 73 20 c2 b7 20 2f 6c 69 73 74 2f   riends .. /list/
0x141f438e0: 72 65 61 6c 6d 20 5b 6e 61 6d 65 5d 20 c2 b7 20   realm [name] ..
```
`0xC2 0xB7` is the UTF-8 middle dot; the entries are `... · /friends · /list/realm [name] · /tpa <player> · ...`
(the `/list` and `/realm [name]` entries are concatenated without a separator in this blob).
`/realm` is **not** in the 78-entry local help table (`command-inventory-1207.md:40-124`).

### 1.3 Dispatcher literals

Two identical 6-byte comparisons exist in the chat dispatcher (`Pebble.exe+0x1400685e0`,
`home-command-1207.md:33`). First at `0x140069e3d` (file `0x6923d`):

```
0x140069e3d: mov eax, 0x6165722f        ; b8 2f 72 65 61
0x140069e42: xor eax, dword ptr [rdi]   ; 33 07
0x140069e44: movzx ecx, word ptr [rdi + 4]
0x140069e48: xor ecx, 0x6d6c           ; "lm"
0x140069e4e: or ecx, eax
0x140069e55: je 0x14006a041
```
Second at `0x14006a041` (file `0x69441`), identical bytes, ending:

```
0x14006a054: je 0x14006b530            ; 0f 84 d6 14 00 00
```

So both compares test exactly `/realm` (dword `/rea` + word `lm`) and the second one branches to
the handler at `0x14006b530`. The same second chain then tests `/reply` (`0x14006a05a`, target
`0x14006b370`) and `/visit` (`0x14006a073`, target `0x14006a08c`), i.e. it is a top-level command
match chain. Why the compiler emitted the same compare twice is **UNKNOWN**; both paths end at the
same handler.

## 2. Syntax

`/realm [name]` per the help blob (§1.2). The handler consumes the argument text as follows:

- `0x14006b578-0x14006b588`: tokenizes the argument text (`call 0x1403cade0`, which splits the line
  and collects `Vec<&str>` tokens; it allocates a 0x40-byte initial buffer).
- `0x14006b5a6`: `lea r9, [rip + 0x1ec8113]`; `0x14006b5b8`: `call 0x140df5120` - a string-join
  helper that sums the token lengths, allocates once and copies the parts
  (`0x140df51a4: add rsi, r12` / `0x140df51e3: call 0x1413541e0` / `0x140df5246: call 0x141e7ed60`).
  The joined result is the `String` at `[rsp+0x80]` (`cap [rsp+0x80]`, `ptr [rsp+0x88]`,
  `len [rsp+0x90]`).

So the name is the remainder of the line after `/realm`, joined together - one free-form string,
not a keyword. `/realm` with no argument leaves `len = 0`.

## 3. Subcommands

None found. The arm contains exactly one name-resolution step and never compares a second token
against literals; all literal compares in the region are the top-level command chain of §1.3
(`/realm`, `/reply`, `/visit`, `/day`, `/night`, ...). The only "sub-word" logic is the free-form
name lookup of §4.

## 4. Handler and name resolution

### 4.1 The arm at `0x14006b530`

```
0x14006b60a: call 0x1400dc1b0          ; resolve name -> Option<String>
0x14006b60f: cmp qword ptr [rsp + 0x290], -1
0x14006b618: je 0x14006bf67           ; None -> fallback
0x14006b640: mov qword ptr [rsp + 0x80], 2   ; RealmKey kind = 2 (dimension)
0x14006b657: call 0x14029be80         ; realm-join routine
```
The key passed to the join routine is `{kind: 2, String}` (disc at `[rsp+0x80]`, String cap/pt/len at
`[rsp+0x88]`/`[rsp+0x90]`/`[rsp+0x98]`) - the same 32-byte `RealmKey` layout the join routine reads
at `0x14029be87: mov rsi, qword ptr [rdx]` and `0x14029beaa: mov r8, qword ptr [rdx + 0x18]`.

### 4.2 Resolver `0x1400dc1b0` (returns `Option<String>`)

It searches two collections of the client and clones the matching name (unique match only):

1. `client+0x5700` (Vec, count at `+0x5708`, 0x18-byte `String` elements; compare at
   `0x1400dc221: call 0x140003120`, a case-insensitive compare).
2. `client+0x5718` (Vec, count at `+0x5720`, 0x60-byte elements with the name `String` at `+0x20`:
   `0x1400dc33b: mov rax, qword ptr [r14 + 0x20]`, compare `0x1400dc3d2: call 0x1410f62a0`).

If the name appears in collection 2 as well, the result is discarded and `None` is returned
(`0x1400dc455: mov qword ptr [rsi], 0xffffffffffffffff`). Collection 2's element type and purpose
are **UNKNOWN**; collection 1 is the list printed as "Public dimensions" (see §4.4).

### 4.3 Fallback `0x14006bf67`

```
0x14006bf67: test rdi, rdi            ; rdi = name length
0x14006bf6a: je 0x14006bf82
0x14006bf75: call 0x1400dbeb0         ; send lookup request with the name
0x14006bf7a: test al, al
0x14006bf7c: jne 0x14006c6c5         ; request queued -> done
0x14006bf82: call 0x1400dc490         ; otherwise print current realm status
```

`0x1400dbeb0` gates the request:

```
0x1400dbec4: cmp r8, 0x40
0x1400dbec8: ja 0x1400dc003          ; name longer than 64 bytes -> refuse
0x1400dbed1: cmp byte ptr [rcx + 0x577c], 0
0x1400dbed8: je 0x1400dc003          ; server capability not set -> refuse
0x1400dbee4: mov r13d, dword ptr [rdi + 0x5778]
0x1400dbef6: mov dword ptr [rdi + 0x5778], r13d   ; bump request counter
0x1400dbf77: mov qword ptr [rsp + 0x20], 0x77   ; message tag
0x1400dbf88: call 0x1411a1a70        ; queue on the connection (client+0x680)
```

The queued message is `{tag 0x77, Vec<String> = [name], request: u32}`. The same `0x77` message
with the same request counter is sent in chunks of at most 0x40 names by the `PBDLKU.4` handler
(`0x1400ddcaa: mov qword ptr [rsp + 0x48], 0x77` / `0x1400ddcb9: call 0x1411a1a70`), which is
consistent with the documented client message
`lookup_dimensions {"request":1,"names":["book-…", …]}` (`docs/WORLD.md:199`). **Inferred, not
proven**: the JSON name behind tag `0x77` is not recovered from the binary.

### 4.4 Status printer `0x1400dc490`

It formats the string at `0x141f3c132`:

```
0x141f3c132: 10 "Current realm | " c0 18 " · Public dimensions | " c0 00
```
(the bytes `0x10`/`0x18` are the byte lengths 16 and 24, `0xc0` is a color marker).
Kind selection at `0x1400dc4d6`:

```
0x1400dc4d6: mov rax, qword ptr [rsi + 0x3bc8]
0x1400dc4dd: inc rax
0x1400dc4e0: lea rcx, [rip + 0x1e42e79]
0x1400dc4e7: movsxd rax, dword ptr [rcx + rax*4]
0x1400dc4eb: add rax, rcx
0x1400dc4ee: jmp rax
```
Jump-table targets (index = `client+0x3bc8` + 1): idx 0 -> `0x1400dc4f0` "Connecting"
(`mov eax, 0xa`); idx 1 -> `0x1400dc54e` "Home" (`mov eax, 4`, string `0x141f3c116`);
idx 2 -> `0x1400dc4fe` "Hall" (`mov eax, 4`, string `0x141f3c11a`); idx 3 -> `0x1400dc50c`,
which prints "Creative Test" when the key begins `.creative-test:` (`0x1400dc520` xor with
`.creative-test:`), else the dimension case. If any pending slot `0x3cc0`, `0x3c80` or `0x3ca0`
is non-`-1`, it prints "Loading" instead (`0x1400dc49d: cmp dword ptr [rcx + 0x3cc0], -1`).
Then it formats the `client+0x5700` list (`0x1400dc564: mov rdx, qword ptr [rsi + 0x5700]` /
`0x1400dc56b: mov r8, qword ptr [rsi + 0x5708]`) with separator ", ".

## 5. Gates (branch addresses)

| gate | where | evidence |
|---|---|---|
| operator privilege `client+0x3790` | **not checked** in the `/realm` arm | no reference to `0x3790` between `0x14006b530` and `0x14006b65c`; compare `/test` at `0x14014c860` (`0x14014c92x: cmp byte ptr [rsi + 0x3793]`) |
| gamemode | **not checked** in the arm | no gamemode field load in the arm; the join routine does not read it either |
| magic mirror `client+0x3bc0` / item `0x1f4` | **not checked** | the `/visit` neighbour checks it (`0x14006a08c: cmp byte ptr [rsi + 0x3bc0], 0` / `0x14006a093: je 0x140069a01`); `/realm` has no such check |
| server capability `client+0x577c` | lookup-send only | `0x1400dbed1: cmp byte ptr [rcx + 0x577c], 0` / `0x1400dbed8: je 0x1400dc003`; sole writer `0x1402a8d18: mov byte ptr [rcx + 0x577c], 1` in the `PBDLKU.4` arm (`0x1402a8d00: movabs rcx, 0x5042444c4b550004`) |
| name length <= 0x40 | lookup-send | `0x1400dbec4: cmp r8, 0x40` / `0x1400dbec8: ja 0x1400dc003` |
| realm lock `client+0x3791` | join routine | `0x14029be8a: cmp byte ptr [rcx + 0x3791], 0` / `0x14029be91: jne 0x14029bf42` -> returns 0 (no join). Writer: `/test` handler `0x14014c97f: mov byte ptr [rsi + 0x3791], 1`; cleared at `0x14014c77c: mov word ptr [rcx + 0x3791], 0` |
| realm lock `client+0x3793` | join routine | `0x14029be97: cmp byte ptr [rcx + 0x3793], 0` / `0x14029be9e: jne 0x14029bf42`; writer **UNKNOWN** (read in the same places as 0x3791) |
| current-vs-target realm | join routine | `0x14029bf66: cmp eax, -1` / `0x14029bf69: je 0x14029bfb2`; `0x14029bf6b: cmp eax, esi` / `0x14029bf6d: jne 0x14029bfb2`; equal keys -> no-op return (`0x14029bf42`) |
| target kind Hall | join routine | `0x14029bf42: cmp esi, 1` / `0x14029bf45: je 0x14029bf79` (returns 0) |
| pending slots | join routine | `0x14029bf16: cmp dword ptr [rcx + 0x3cc0], -1` / `jne 0x14029bf42`; `0x14029bf26: cmp r9d, -1` (`0x3c80`); `0x14029bf39: cmp dword ptr [rcx + 0x3ca0], -1` / `0x14029bf40: je 0x14029bf66` |
| action state `client+0x16a8` | join routine | `0x14029bf33: cmp r9d, 2` / `0x14029bf37: jne 0x14029bf42` |
| `client+0xee10` | join routine | `0x14029bfb9: cmp byte ptr [rcx + 0xee10], 0` / `0x14029bfc0: je 0x14029bfd5`; meaning **UNKNOWN** |

The join routine ends successfully at `0x14029c034: mov qword ptr [rsi], 2` (pending join state
`client+0x1070 = 2`) and `0x14029c03b: mov al, 1`. The actual `join` packet is sent later by the
client state machine; the arm itself only records the pending key.

`/realm` therefore has no privilege gate of its own; whether an outer dispatcher gate exists before
`0x140069e3d` was not fully traced (**UNKNOWN**, see §8).

## 6. Observable effects

1. **Status line** (chat): `Current realm | <Connecting|Home|Hall|Creative Test> · Public dimensions | <comma-joined names>`
   (`0x1400dc490`, format string `0x141f3c132`; "Loading" replaces the kind while a join is pending).
2. **Realm switch**: for a resolved name, `RealmKey {kind: 2, key: <name>}` is handed to
   `0x14029be80`, which stores it as the pending key at `client+0x3ca0` and sets
   `client+0x1070 = 2`; the client then sends `join` and reloads the world when the server answers
   `joined` (`PROTOCOL.md:55-64`: `the client answers with list_realms, get_progress, ... join:"`
   and `{"type":"join","realm":{"kind":"home","owner":"<player id>"}}`).
3. **Server lookup**: when the name is unknown locally and `client+0x577c` is set, a `0x77`
   message `{Vec<String> = [name], request}` is queued (`0x1400dbeb0`). What the server answers and
   whether the client then joins automatically is **UNKNOWN**.

No local file, save or setting is written by the arm itself.

## 7. What a "realm" is in this build (as far as the evidence proves)

- **Wire type.** `Realm` is an internally tagged enum, tag `kind`, variants `home`, `hall`,
  `dimension` - binary serde metadata `Realm kind home hall dimension` at `0x212af78`
  (`docs/WORLD.md:175-177`: "`Realm kind home hall dimension`" / "`internally tagged enum Realm`").
  Examples: `{"kind":"hall"}`, `{"kind":"home","owner":"<player id>"}`,
  `{"kind":"dimension","key":"book-0123456789abcdef"}` (`docs/WORLD.md:183-186`).
- **Client type.** `RealmKey = {kind: u64, key: String}` (32 bytes, layout proven by the join routine:
  disc `[rdx]`, cap `[rdx+8]`, ptr `[rdx+0x10]`, len `[rdx+0x18]`), stored as
  `Option<RealmKey>` at `client+0x3bc8` with the key string at `client+0x3bd8`/`+0x3be0`
  (see also `home-command-1207.md:52-76`).
- **Kind labels in the binary:** `-1` (no key) = "Connecting", `0` = "Home", `1` = "Hall",
  `2` = dimension ("Creative Test" when the key starts `.creative-test:`), strings at
  `0x141f3c10c`-`0x141f3c131`. (Note: this refines `home-command-1207.md:74-76`, which read
  `1` as Home; the jump table at `0x1400dc4d6` maps `1` to the "Hall" string. Confidence: high from
  the table, not formally named by the vendor.)
- **Semantics.** A realm is one world instance under server authority: it has its own seed,
  terrain, block edits/revision and `editable` flag (`joined` fields, `docs/WORLD.md:10-34`), it is
  the unit realm references in many messages point at (blocks, ground items, hurt, portals), and
  chat routing is per realm (`PROTOCOL.md:202`: "non-global messages only to players in the
  sender's realm"). The client's Home/Hall/Dimension are the three realm kinds; a "realm" is not
  a server shard or an account - no evidence for that exists in this build.

`/realm <name>` is therefore "switch me to the dimension realm called `<name>`" (or ask the server
about that name), while `/realm` alone reports which realm you are in and which public dimensions
the client knows.

## 8. Unknowns / what would resolve them

| Claim | Status |
|---|---|
| `/realm` is top-level and dispatches to `0x14006b530` | **verified** (two literal compares, branch `0x14006a054` -> `0x14006b530`) |
| Syntax is `/realm [name]` | **verified as help text only** (`0x141f438df`); no usage-error string exists |
| No subcommands | **verified in the arm**; a subcommand hidden behind the resolver is not excluded |
| Resolved name joins a kind-2 (dimension) realm | **verified from the key built at `0x14006b640`** |
| `client+0x5700` = "Public dimensions" list | **verified** (same field printed and searched) |
| `client+0x5718` collection purpose | **UNKNOWN** (0x60-byte entries, name at +0x20); resolve by decompiling its writer |
| Tag `0x77` = `lookup_dimensions` | **inferred** from structure + `docs/WORLD.md:199`; not proven |
| `PBDLKU.4` JSON name and payload | **UNKNOWN**; constant `0x5042444c4b550004`, arm `0x1402a8d13`, name not in any recovered tag map |
| Server reaction to the lookup / auto-join | **UNKNOWN**; needs a runtime trace against a server |
| `client+0x3793` writer and meaning | **UNKNOWN**; scan finds reads only |
| `client+0xee10` meaning | **UNKNOWN**; join routine reads it |
| Outer dispatcher gate before `0x140069e3d` | **UNKNOWN**; would need full decompilation of `0x1400685e0` in BN |
| `/realm` in a purely local session | **UNKNOWN dynamically**; statically, no-arg and fallback paths work offline, the join/lookup paths need server data |

## 9. Evidence index

- `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe` (1207, hash above) -
  all code/data quotes in this report.
- `.opencode-findings/command-inventory-1207.md:136` - "`/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat`".
- `.opencode-findings/command-inventory-1207.md:200` - "`/realm` (`0x6923e`)" listed as an unverified dispatch literal.
- `.opencode-findings/home-command-1207.md:33` - "Chat dispatcher function, `Pebble.exe+0x1400685e0`."
- `.opencode-findings/home-command-1207.md:52-76` - `client+0x3bc8` realm key and the join routine.
- `docs/WORLD.md:175-177` - "`Realm kind home hall dimension`" / "`internally tagged enum Realm`".
- `docs/WORLD.md:199` - "| `lookup_dimensions` | client | `{\"request\":1,\"names\":[\"book-…\", …]}`".
- `PROTOCOL.md:58` - "`{\"type\":\"join\",\"realm\":{\"kind\":\"home\",\"owner\":\"<player id>\"}}`".
- `PROTOCOL.md:202` - "non-global messages only to players in the sender's realm".

No credentials, tokens, account files, captures or private player progress were read or
reproduced for this report.
