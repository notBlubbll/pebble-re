# `/home` in Pebble 2026121207 - verification report

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`, re-verified with
`Get-FileHash` for this report). The repo-root `Pebble.exe` is the older 2026121206 build and has different
addresses (e.g. the mirror message is at `0x141f2f3ff` there), so every binary address below is for 1207 only.

Method: read-only static verification. No fresh Binary Ninja analysis was started and no `bn` server was running
on 8099. Existing dumps/docs/findings were reused and the 1207 PE was inspected read-only with `pefile` +
`capstone` (VA-to-file-offset mapping, byte-pattern string search, targeted disassembly of the exact 1207
instructions). Nothing was run against the client, no binary/save/asset was modified, and no player data,
credentials or captures were read or reproduced.

Notation: `Pebble.exe(1207):0xVA` is a virtual address in the 1207 image (image base `0x140000000`), and the
verbatim quote next to it is the exact instruction text produced from those bytes.

## Executive summary

- `/home` exists in 1207. The chat-command parser compares the first five bytes against `/home`
  (`0x1400694d3`-`0x1400694e3`) and jumps to the single arm at `0x140069d61`.
- The gate is exactly two OR-ed checks: the current realm discriminant at `client+0x3bc8` equals `1`, **or**
  the inventory counter for item id `0x1f4` (500, `magic_mirror`) is non-zero. On failure the client prints
  `§cYou can't use /home here unless you have a magic mirror.` and returns without joining.
- **Correction to the earlier report:** discriminant `1` is **Hall**, not Home (`0 = Home, 1 = Hall,
  2 = Dimension`). The arm therefore means "already in the Hall, no mirror needed"; from anywhere else a
  magic mirror is required. This is high confidence, not a formal proof (see §3.1).
- The "capability byte" `client+0x3bc0` (the `PBFRTV` mirror flag used by `/tpa` and `/visit`) is **not read
  anywhere in the `/home` arm**. It only affects `/tpa`, `/visit`, their help line, and unrelated subsystems.
- On success the handler clones the saved home-owner string and requests a realm switch to
  `RealmKey{discriminant 0 = Home}` through the shared join routine `sub_14029be80`; it is a realm join, not a
  position teleport. If the requested key equals the current one the join is a no-op.
- The two message addresses in the task are file offsets, not VAs. `0x1f4157a` is exactly the start of
  `Magic Mirror: /home`; `0x1f41484` is **13 bytes into** the mirror message (at "use /home here..."), not its
  start. The canonical address is file offset `0x1f41477` / VA `0x141f43877`.

## 1. Verification matrix of the existing research

| Claim (source) | 1207 status | Evidence |
|---|---|---|
| `/home` arm at `0x140069d61`, gate = realm check OR item `0x1f4` (`home-command-1207.md`) | **KEPT** | exact instructions at `0x140069d61` (§3) |
| Mirror message at VA `0x141f43877` (`home-command-1207.md:44`) | **KEPT** | string search: file offset `0x1f41477`, VA `0x141f43877` |
| `0x3bc8 == 1` means "current realm is Home" (`home-command-1207.md:74-75`) | **CORRECTED -> 1 = Hall** | §3.1; 1207 Realm tag blob `homehalldimension`; `/home` joins discriminant 0 |
| `0x1f4 = magic_mirror` inferred (`home-command-1207.md:93-94`) | **UPGRADED to statically corroborated** | 1207 item record `0x1410b474a`, §3.2 |
| `+0x3bc0` sole writer `0x1402acc66` (`mirror-bypass-1207.md`) | **KEPT** | `0x1402acc66  c6 80 c0 3b 00 00 01  mov byte ptr [rax + 0x3bc0], 1` |
| `welcome.mirror` does not set `+0x3bc0` | **not re-tested here**; no `/home` read of `+0x3bc0` found | §3.3 |
| Failure path `goto label_140069a1b` (`home-command-1207.md:47`) | **minor correction**: `je 0x14006c48e`, then `jmp 0x140069a16` | §3.4 |
| `0x1f41484` / VA `0x141f43884` for the mirror message (`command-inventory-1207.md:221`) | **CORRECTED**: 13 bytes into the string | §4 |

## 2. Existence and syntax

- Command name: the 1207 command-list literal contains `/home`:
  `0x142218309` -> `"/help/leaderboard/friends/home/list/realm/msg/r/tpa/tpaccept/mute/unmute/clearchat"`.
- Parser (`Pebble.exe(1207):0x1400694d3`):

  ```
  0x1400694d3  b82f686f6d              mov eax, 0x6d6f682f        ; "/hom"
  0x1400694d8  3307                    xor eax, dword ptr [rdi]
  0x1400694da  0fb64f04                movzx ecx, byte ptr [rdi + 4]
  0x1400694de  83f165                  xor ecx, 0x65              ; 'e'
  0x1400694e1  09c1                    or ecx, eax
  0x1400694e3  0f8478080000            je 0x140069d61
  ```

  So the syntax is the bare token `/home` (5 bytes). The arm itself parses no arguments - it reads no part of
  the remaining text - so extra text after `/home` is not interpreted by this handler. Exact behaviour of
  trailing arguments was not tested at runtime: **UNKNOWN** (would need a client run).
- Help text: `Magic Mirror: /home` is printed as a 19-byte (`0x13`) help line at `0x140069960`-`0x140069967`:
  `0x140069960  488d1513a0ed01  lea rdx, [rip + 0x1eda013]` -> VA `0x141f4397a`; `0x140069967  41b813000000  mov r8d, 0x13`.
  Unlike the adjacent `/visit` help line, this line is not gated by `+0x3bc0` (see §3.3).

## 3. Gates and branch addresses

### 3.1 Realm check: `client+0x3bc8`

`Pebble.exe(1207):0x140069d61`:

```
0x140069d61  83bec83b000001          cmp dword ptr [rsi + 0x3bc8], 1
0x140069d68  741d                    je 0x140069d87
0x140069d6a  488d8e506d0000          lea rcx, [rsi + 0x6d50]
0x140069d71  66baf401                mov dx, 0x1f4
0x140069d75  e8962f0101              call 0x14107cd10
0x140069d7a  85c0                    test eax, eax
0x140069d7c  488b742438              mov rsi, qword ptr [rsp + 0x38]
0x140069d81  0f8407270000            je 0x14006c48e
0x140069d87  4889f1                  mov rcx, rsi
0x140069d8a  e8f17e2500              call 0x1402c1c80
0x140069d8f  e947290000              jmp 0x14006c6db
```

- `+0x3bc8` is the current `Option<RealmKey>` discriminant, not a server boolean: the shared join routine reads
  the same field and compares it with the requested key:
  `0x14029bed9  488b81c83b0000  mov rax, qword ptr [rcx + 0x3bc8]` /
  `0x14029bee0  4883f8ff  cmp rax, -1` (None) /
  `0x14029bee6  83f802  cmp eax, 2` (Dimension) /
  `0x14029beeb  4883b9e03b00000e  cmp qword ptr [rcx + 0x3be0], 0xe` (key length).
- Discriminant order: the 1207 Realm tag blob at `0x14220ff91` is
  `"homehalldimensioninternally tagged enum RealmHallPlayerHead"` (serde declaration order -> `0 = home,
  1 = hall, 2 = dimension`). Dimension = 2 is independently proven inside `sub_14029be80`, whose keyed
  `.creative-test:` branch is guarded by `cmp esi, 2`; the two 8-byte constants it compares are
  `.creative` (`0x142218e08`) and `ve-test:` (`0x142218e0f`). The `/home` action requests discriminant 0 (§5).
  Therefore `1 = Hall`. This matches the correction already recorded in `home-realm-calculation.md:112-116`:
  quoted from that file: "read `client+0x3bc8 == 1` in the /home arm as \"current realm is Home\". The three facts above / (tag order, dimension = 2, `/home` joins 0) indicate 1 = Hall and 0 = Home; the `/home` arm then / means \"already in the Hall, no mirror needed\"."
  Confidence: high, not a formal proof (the serde tag order is metadata order, not a printed discriminant).
- Behaviour: realm == 1 (Hall) -> join immediately (no mirror). Otherwise the item check decides.

### 3.2 Item check: inventory count for `0x1f4`

- Call site: `0x140069d6a`-`0x140069d75` above: `rcx = client+0x6d50` (inventory), `dx = 0x1f4`, target
  `sub_14107cd10` (inventory item counter, verified in the earlier research).
- `0x1f4` = 500 = `magic_mirror` is corroborated at the item-record level in the 1207 binary:
  `0x1410b474a  48baf401010000000100  movabs rdx, 0x10000000101f4` and
  `0x1410b4754  4889540828  mov qword ptr [rax + rcx + 0x28], rdx`,
  in the record that stores display name `Magic Mirror` (`0x1410b4730 lea rdx, [rip + 0x11504b8]` ->
  `0x142204bef`) next to the name `magic_mirror` (`0x142204be3 "magic_mirrorMagic Mirror"`).
  This is the same address pair documented for the older build; the bytes match in 1207.
- Documented corroboration, quoted from `docs/ITEMS.md:399-400`:
  "One number has independent corroboration: **`0x1f4` (500) = / `magic_mirror`**, with high confidence from static analysis, not an in-game test."
  and `docs/ITEMS.md:411-413`:
  "The low word is `0x1f4`. The `/home` command separately tests an inventory count / for `0x1f4` (`sub_14107cd10(inventory, 0x1f4)` at the arm reached from / `0x140069d61`) and its message names a magic mirror."
  Table row `docs/ITEMS.md:562`: "| 500 (0x1f4) | `magic_mirror` | Magic Mirror | not established | `0x1410b4754` |".
- The addendum's in-world observation (`/tpa` works with a real Magic Mirror) is additional behavioural
  corroboration. Still no in-game registry test: the numeric id space is statically established, not
  runtime-verified.

### 3.3 Capability byte `client+0x3bc0` - NOT part of `/home`

- Sole writer in 1207 (re-verified): `0x1402acc66  c680c03b000001  mov byte ptr [rax + 0x3bc0], 1`, in the
  server-message arm reached from `0x1402a8dae  0f84ad3e0000  je 0x1402acc61` after comparing against
  `0x5042465254560004` (`PBFRTV` + u16 version 4).
- Readers found in the `/home` neighbourhood: none. `0x1400698e5  80b9c03b000000  cmp byte ptr [rcx + 0x3bc0], 0`
  gates only the `/visit` help line at `0x141f4390a` (`/visit <friend> opens their Home even when they're offline.`);
  the `Magic Mirror: /home` line at `0x140069960` is printed regardless.
- Other `+0x3bc0` readers are `/tpa` (`0x1400dff0d`, `0x1400df82b`, `0x1400df954`), `/visit`
  (`0x14006a08c`, `0x1400e00bf`) and unrelated subsystems (`0x1402c5460`, `0x1402c83ea`, `0x141cfac72`).
- Consequence: sending `PBFRTV` or setting `welcome.mirror` does **not** unlock `/home`. Only a Hall realm
  or a `magic_mirror` stack does.

### 3.4 Failure path and message

`Pebble.exe(1207):0x14006c48e`:

```
0x14006c48e  488d15e273ed01          lea rdx, [rip + 0x1ed73e2]   ; -> 0x141f43877
0x14006c495  41b83b000000            mov r8d, 0x3b               ; 59 bytes
0x14006c49b  4889f1                  mov rcx, rsi
0x14006c49e  e8cd011b00              call 0x14021c670            ; chat output
0x14006c4a3  e96ed5ffff              jmp 0x140069a16
```

The earlier report's `label_140069a1b` is not the branch target; the actual `je` target is `0x14006c48e`, and
the common tail is entered at `0x140069a16` (the same tail used after the "That command is unavailable in this
session." fallback at `0x140069a01`).

## 4. Messages and exact addresses (task-supplied addresses checked)

| Message | Task address | Verified 1207 address | Verdict |
|---|---|---|---|
| `§cYou can't use /home here unless you have a magic mirror.` | `0x1f41484` | file offset `0x1f41477`, VA `0x141f43877`, len `0x3b` (59) | **address is 13 bytes into the string**, not its start |
| `Magic Mirror: /home` | `0x1f4157a` | file offset `0x1f4157a`, VA `0x141f4397a`, len `0x13` (19) | **exact match as a file offset** |

- The first message's bytes start at file offset `0x1f41477`: `c2 a7 63` (`§c`) + `You can't use /home here
  unless you have a magic mirror.`. File offset `0x1f41484` = VA `0x141f43884` = the same string at "use /home
  here unless...". This stale citation is inherited from `command-inventory-1207.md:221`, quoted:
  "(`0x1f41484` / VA `0x141f43884`) and `Magic Mirror: /home` (`0x1f4157a`)." - the second address there is
  right, the first one should be `0x1f41477` / VA `0x141f43877`.
- Both task addresses are file offsets, not VAs (the VAs are +`0x140000000` only coincidentally for the second:
  `0x141f4397a`). The existing `home-command-1207.md:44` uses the correct VA: "`0x141f43877` is the string
  `§cYou can't use /home here unless you have a magic mirror.`".

## 5. Observable effects

- Success path: `sub_1402c1c80` (`0x1402c1c80`-`0x1402c1cc1`):
  `0x1402c1c85  83b9c8390000ff  cmp dword ptr [rcx + 0x39c8], -1` / `0x1402c1c8c  742e  je 0x1402c1cbc` (return if
  the saved home-owner option is None) / `0x1402c1c8e  488d91e8390000  lea rdx, [rcx + 0x39e8]` (clone source) /
  `0x1402c1ca0  e85bc1b901  call 0x141e5de00` (string clone) / `0x1402c1ca5  48c744242000000000  mov qword ptr [rsp + 0x20], 0`
  (RealmKey discriminant 0 = Home) / `0x1402c1cb6  e8c5a1fdff  call 0x14029be80` (join realm).
- Inside `sub_14029be80`: same-realm short-circuit compares the requested key with the current one
  (`0x14029bf83  4c3981e03b0000  cmp qword ptr [rcx + 0x3be0], r8` + memcmp `0x141e7ed58`); a requested Hall key
  returns early (`0x14029bf42  83fe01  cmp esi, 1` / `0x14029bf45  7432  je 0x14029bf79`). A real switch writes
  the new 32-byte key to `client+0x3ca0` (`0x14029c015  0f294e10  movaps xmmword ptr [rsi + 0x10], xmm1` with
  `rsi = rcx+0x3ca0`) and sets the state at `client+0x1070` to 2:
  `0x14029c034  48c70602000000  mov qword ptr [rsi], 2`, returning 1 (`0x14029c03b  b001  mov al, 1`).
- Net observable effect: the client switches its realm state to its Home (sends/queues the realm join through
  the normal session path) instead of teleporting. No mirror check happens inside the join routine.
- Failure effect: only the chat error line; no join call.

## 6. Routing: client vs server, local vs multiplayer

What is verified:

- The `/home` parser and handler are client-side, in the shared chat-command dispatcher `sub_1400685e0`.
  The coherent caller found by exact `call rel32` scan is the chat input path:
  `0x14003b79a  803b2f  cmp byte ptr [rbx], 0x2f` (text starts with `/`) /
  `0x14003b7ae  e82dce0200  call 0x1400685e0`.
- The handler does not send a chat message itself; it calls the realm-join routine directly. The join routine
  is the common realm-switch path used by all realm changes (local and network); no separate local-only
  `/home` handler was found. There is exactly one jump to `0x140069d61` in `.text`
  (`0x1400694e3  0f8478080000  je 0x140069d61`), so there is no second branch that routes `/home` elsewhere.
- The local emulator also implements `/home` server-side for chat it receives, quoted from
  `_re/server.py:1217-1218`:
  "elif cmd == \"home\": / join_realm(c, state, {\"kind\": \"home\", \"owner\": state[\"id\"]})".
  So a server-side route exists independently of the client one; the local server joins the same
  `{"kind":"home","owner":...}` key shape documented at `PROTOCOL.md:58`:
  "{\"type\":\"join\",\"realm\":{\"kind\":\"home\",\"owner\":\"<player id>\"}}".

Not proven (UNKNOWN):

- Whether the client also forwards the typed `/home` text to the server when it handles it locally. Static
  reading of the immediate caller path did not show a chat serialization, but the full caller was not traced.
  Resolve with a packet capture of a multiplayer session while typing `/home`.
- What `RealmKey` a local/singleplayer session has at `+0x3bc8` (if it is None or Home, `/home` would still
  require a mirror in singleplayer; if Hall, it would not). Resolve with a runtime test in a local world with
  and without a Magic Mirror.

## 7. Remaining unknowns

| Question | Status | What would resolve it |
|---|---|---|
| `0x1f4` really is `magic_mirror` at runtime | static record evidence + docs; no in-game test | spawn a Magic Mirror and check `/home` succeeds |
| Exact Realm enum discriminants (`0=Home,1=Hall,2=Dimension`) | high confidence (metadata order, dimension=2, `/home` joins 0) | runtime realm display / a debug print |
| `/home` with trailing arguments | handler ignores args; not tested | client run |
| Client forwards `/home` chat to server? | unknown | packet capture |
| Local-world `RealmKey` value | unknown | runtime test |
| `PBFRTV` JSON message name | unresolved (unchanged from `mirror-bypass-1207.md`) | map tag `0x5042465254560004` to the protocol name |
| `welcome.mirror` wiring | not re-tested; no `/home` read of `+0x3bc0` | runtime test with `mirror:true` |

## 8. Citation index

Binary (1207, SHA256 `8ADE0046...D535610`): `0x1400694d3`-`0x1400694e3` (parser), `0x140069d61`-`0x140069d8f`
(arm), `0x14006c48e`-`0x14006c4a3` (message), `0x140069960`-`0x140069967` (help), `0x1402c1c80`-`0x1402c1cc1`
(action), `0x14029be80`-`0x14029c03d` (join), `0x1402acc66` (capability write), `0x1402a8dae` (PBFRTV compare),
`0x1410b474a`/`0x1410b4754` (item id), `0x142204be3` (`magic_mirrorMagic Mirror`), `0x14220ff91` (Realm tag
blob), `0x142218309` (command list), `0x141f43877` (mirror message), `0x141f4397a` (Magic Mirror help).

Files: `docs/ITEMS.md:399-400`, `docs/ITEMS.md:411-413`, `docs/ITEMS.md:562`, `_re/server.py:1217-1218`,
`PROTOCOL.md:58`, `docs/WORLD.md:176`, `.opencode-findings/home-realm-calculation.md:112-116`,
`.opencode-findings/home-command-1207.md:44`, `.opencode-findings/home-command-1207.md:74-75`,
`.opencode-findings/command-inventory-1207.md:221`, `.opencode-findings/mirror-bypass-1207.md`.
