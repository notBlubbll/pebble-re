# Friend system in Pebble build 2026121207

Target: installed client
`C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes; SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
as already recorded in `.opencode-findings/home-command-1207.md:4` - not recomputed in this pass).

Method: read-only static analysis of that exact binary with Binary Ninja 5.3 headless
(the `bn` plugin), plus a `pefile` + raw-byte/serde-metadata scan. No binary, save,
account, server state or capture was modified. All VAs below belong to the 1207
binary, not to the 2026121206 `Pebble.exe` in the repo root. Private captures were
not quoted.

## Executive summary

- The 1207 protocol enum is a **single `ServerMessage` enum**. The binary contains
  **no `ClientMessage` type name at all** (raw scan: 0 occurrences), and every serde
  metadata string says `ServerMessage::...`. The same enum therefore carries tags
  the client sends (`friend_invite`, `teleport_request`) and tags it receives
  (`friend_added`, `friend_removed`, `teleported`).
- Tags are listed in one 132-entry `(ptr,len)` table at VA `0x142211400`; the matcher
  `sub_14112f6e0` maps tag text to the discriminant (table index). Friend-related
  discriminants: `friends` `0x39`, `friends_page` `0x3a`, `direct_chat` `0x48`,
  `friend_invite` `0x4a`, `friend_added` `0x4b`, `friend_removed` `0x4c`,
  `teleport_request` `0x4d`, `teleported` `0x4e`.
- Serialized shapes recovered from serde metadata: `Friends` 1 field,
  `FriendsPage` 2 fields, `DirectChat` 3 fields, `FriendInvite` 1, `FriendAdded` 1,
  `FriendRemoved` 1, `TeleportRequest` 1, `Teleported` 1.
- Field names recovered exactly: `FriendsPage {players, first}`,
  `DirectChat {from, to, text}`, `Welcome {version, player, reconnect, home_seed,
  home_terrain, mirror}`. `Teleported`'s field literal `target` sits directly before
  its metadata (strong inference). `Friends` carries `players` (local server does
  this and the client accepts it) but its FIELDS array was not recovered.
- `friend_accept`, `teleport_accept` and a 13-byte `friend_remove` slice exist as
  merged literal text (`0x14220fa42`, `0x14220fa6c`, inside `0x142211222`) but
  **nothing in the binary references them** - no pointer, no immediate. They are
  unreferenced literals in the 1207 client; whether the client ever sends them is
  **unverified**.
- `welcome.mirror` is parsed into the Welcome message struct at offset `+1`. It is
  **not** directly stored into `[app+0x3bc0]`: the only writer of that byte in
  `.text` is the internal event consumer for the packed marker
  `0x5042465254560004` (`PBFRTV` + u16 4) at `0x1402acc66`. Whether receiving
  `welcome.mirror:true` enqueues `PBFRTV.4` is **unverified** (the producer of the
  marker is assembled at runtime and was not located).
- `/tpa`'s queue helper checks `[app+0x3bc0] != 0` **or** inventory item `0x1f4`
  (Magic Mirror). This is the same OR gate as previously reported.

## 1. Tag table, enum identity and discriminants

The table at `0x142211400` is an array of 16-byte `(ptr:u64, len:u64)` string
slices, one per enum variant, starting with `welcome`. The matcher ends with the
generic fallback bound to that exact table and length:

```
sub_14073f170(arg2, arg3, &data_142211400, 0x84)
```

`0x84` = 132 entries. Entry addresses (index = `(addr-0x142211400)/16`):

| index | tag | table address |
|---|---|---|
| 0 | `welcome` | `0x142211400` |
| 0x38 | `roster` | `0x142211780` |
| 0x39 | `friends` | `0x142211790` |
| 0x3a | `friends_page` | `0x1422117a0` |
| 0x3f | `styled_chat` | `0x1422117f0` |
| 0x48 | `direct_chat` | `0x142211880` |
| 0x4a | `friend_invite` | `0x1422118a0` |
| 0x4b | `friend_added` | `0x1422118b0` |
| 0x4c | `friend_removed` | `0x1422118c0` |
| 0x4d | `teleport_request` | `0x1422118d0` |
| 0x4e | `teleported` | `0x1422118e0` |
| 0x4f | `poses` | `0x1422118f0` |

The matcher `sub_14112f6e0` compares the tag text inline and returns the index in
`arg1[1]`. Verbatim (HLIL):

```
if (((0x657469766e695f64 ^ *(arg2 + 8)) | (0x695f646e65697266 ^ *arg2)) == 0)
arg1[1] = 0x4a
...
if (((0x6465766f6d65725f ^ *(arg2 + 6)) | (0x725f646e65697266 ^ *arg2)) == 0)
arg1[1] = 0x4c
```

(`0x695f646e65697266` = `friend_i`, `0x657469766e695f64` = `nvite...`; the second
is `friend_r` / `emoved`.) The same case block maps `teleport_request -> 0x4d` and
`teleported -> 0x4e`.

Raw-string scan: `ClientMessage` appears **0 times** in the file; `ServerMessage`
appears 260 times. So there is one wire enum type name in this build.

## 2. Serialized shapes (serde metadata)

Metadata strings are in the rodata pool (NUL-terminated, followed by `expecting`
slice tables). Exact quotes:

- `0x141f64c18  struct variant ServerMessage::Friends with 1 element`
- `0x141f64c65  struct variant ServerMessage::FriendsPage with 2 elements`
- `0x141f65400  struct variant ServerMessage::FriendRemoved with 1 element`
- `0x141f65450  struct variant ServerMessage::TeleportRequest with 1 element`
- `0x141f654a6  struct variant ServerMessage::Teleported with 1 element`
- `0x141f657a8  struct variant ServerMessage::DirectChat with 3 elements`
- `0x141f65840  struct variant ServerMessage::FriendInvite with 1 element`
- `0x141f65890  struct variant ServerMessage::FriendAdded with 1 element`

Field arrays (`FIELDS` statics, entries are `(ptr,len)` slices):

- Welcome at `0x142211e50` (6): `version, player, reconnect, home_seed, home_terrain, mirror`
  - e.g. `0x142211e50 -> 0x14220f691 len 7  version`, `0x142211ea0 -> 0x142211e45 len 6  mirror`.
- FriendsPage at `0x1422123b8` (2): `players, first`
  - `0x1422123b8 -> 0x142212398 len 7  players`, `0x1422123c8 -> 0x1422123b0 len 5  first`.
- DirectChat at `0x142212858` (3): `from, to, text`
  - `0x142212858 -> 0x142212428 len 4  from`, `0x142212868 -> 0x142212620 len 2  to`,
    `0x142212878 -> 0x14220f976 len 4  text`.
- Teleported: the literal `target` is placed immediately before
  `struct variant ServerMessage::Teleported with 1 element` (rodata
  `0x141f654a0` region) - **inferred** field name `target`.
- FriendInvite / FriendAdded / FriendRemoved / TeleportRequest: 1 field each, but
  the field literals and FIELDS arrays were **not recovered**. Their metadata
  regions are adjacent to other metadata, not to field literals, and no
  `expecting` slice for them is referenced by code (see §4).

`Friends`' single field is `players` in practice: the local emulator sends
`{"type":"friends","players":[]}` (`_re/server.py:681`) and 1207 clients connect to
it. That is runtime corroboration, not a recovered FIELDS array.

## 3. Friend UI semantics (client strings)

The client's social UI literals (merged pool) establish the intended flow:

- `0x141f3c8d4`: `friends yet. Add someone by name.Wants to be your friendAcceptDeclineCancelRemoveSure?\x08You and À\x11 are friends now.`
- `0x141f43d77`: `Friend requests\tFriends (À\x04 of À\x08 online)`
- `0x141f43e04`: `FriendFriendMuteUnmuteYou`
- `0x141f438ab`: `mirror./leaderboard · /auction · /friends · /list/realm [name] · /tpa <player> · /tpaccept/visit <friend> opens their Home even when they're offline./msg <...`
- `/tpa` offline text (blob `0x141f3c2e8` at `+0x100`):
  `That friend is offline. Use /visit <friend> to enter their Home.`

These are UI labels; they do **not** prove which JSON field carries the friend
identity.

## 4. What the client actually references

- `friend_accept` at `0x14220fa42`: **no** qword pointer to it anywhere in the
  file, and no `friend_c` immediate in `.text` (a field-name/tag comparison would
  embed `friend_c`). Unreferenced literal.
- `teleport_accept` at `0x14220fa6c`: **no** qword pointer anywhere. Unreferenced.
- `friend_remove` as a 13-byte slice: no `(ptr,len)` pair exists. The only related
  table entry is `(0x142211222, 14) = friend_removed` at `0x1422118c0`. A client
  wanting to send `friend_remove` would need its own 13-byte slice; none exists.
- `friend_invite` `(0x14220fa35,13)` is referenced only by the enum table entry at
  `0x1422118a0`, i.e. the client can both send and receive that variant.
- `teleport_request` `(0x14220fa5c,16)` is referenced only at `0x1422118d0`.

Consequence: in 1207 the client-side "accept friend" / "accept teleport" wire tags
are not statically visible. They may be dead variants, handled by the website, or
sent under a different tag - **unknown**. Do not assume `friend_accept` works.

## 5. Chat: direct and friends-only

- `channel_chat` (client): `text`, mandatory `global`, optional `look`, optional
  `friends` (only when true). Prior verified disassembly: `0x141127de1`
  `movzx ebx, byte ptr [rsi + 0x29]` (friends flag) and `0x141127eb6`
  `lea rdx, [rel 0x14220f288]` (`"friends"`), documented in
  `.opencode-findings/chat-channels-deep-dive.md:87-102`.
- `styled_chat` (server, 6 fields): `from, text, global, look, style, friends`.
- `direct_chat` (3 fields): `from, to, text`.
- Selector semantics (prior verified): `global = A & !B`, `friends = B`, where
  `B = [app+0xd7f9] = chat_friends`; the cycle is World -> Friends -> Global.
  Friends-only therefore sends `channel_chat {text, global:false, friends:true}`.
- Local emulator behavior today: friends-only `channel_chat` is rejected with an
  `error` packet and no friendship routing exists (`_re/server.py:523-533`);
  `friends` is sent empty after welcome (`:681`) and a client `friends_page`
  request is answered with `{"type":"friends_page","players":[],"first":true}`
  (`:772-773`).

`friends_page {players, first}` is the paged friend list; `first` is a bool
(likely "this is the first page"). `friends {players}` is the presence/list push
after welcome. No dedicated `friend_online` message exists in the 132-tag table;
online state must ride these player lists (or `roster`/`poses`/`outfits`/
`name_styles`/`join_leave`). Exact player-record schema is **unknown**.

## 6. `welcome.mirror` versus client offset `0x3bc0`

### 6.1 Where mirror is parsed

The Welcome field matcher `sub_141136040` maps field names to indices, including:

```
if (rcx_3 == 0x6d)
if (arg2[1] != 0x69 || ... )   ; 'mirror'
*rax = 0x500
```

The Welcome visitor `sub_1406333b0` handles case 5 (mirror), parses a bool, and
stores it in the message struct:

```
var_2dc_1 = var_2d8:1.b
...
arg1[1] = rdx_17
```

So `Welcome.mirror` is message-struct byte `+1`. It is a bool.

### 6.2 Only writer of `[app+0x3bc0]`

A byte-pattern scan of `.text` for displacement `0x3bc0` yields 14 raw hits; after
instruction alignment, exactly one is a **write**:

```
0x1402acc61  mov     rax, qword [rsp+0x70]
0x1402acc66  mov     byte [rax+0x3bc0], 0x1
```

It is reached from the packed internal marker `0x5042465254560004`
(`PBFRTV` + u16 4):

```
0x1402a8da1  mov     rcx, 0x5042465254560004
0x1402a8dab  cmp     rax, rcx
0x1402a8dae  je      0x1402acc61
```

The same dispatch sets `[rax+0x3790] = 1` for `PBTEST.4` (`0x5042544553540004`,
`0x1402a9ccb -> 0x1402acc44`), matching the existing owner-gate finding. Both
8-byte marker values occur exactly once in the file (the `mov` immediate), so the
producer is assembled at runtime; it was **not located**.

All other aligned `0x3bc0` accesses are reads: `cmp byte [rcx+0x3bc0], 0`
(`0x1400698e7`, `0x14006a08e`, `0x1400df82b`, `0x1400df954`, `0x1400dff0d`),
`cmp byte [rcx+0x3bc0], 1` (`0x1400e00bf`), `movzx ebp, byte [rax+0x3bc0]`
(`0x1402c5460`), `cmp byte [rax+0x3bc0], 0` (`0x1402c83ea`), plus stack/spill
references and one `movups` read.

### 6.3 Consumers

- `/tpa` queue helper `sub_1400dfee0`:
  `if (*(arg1 + 0x3bc0) == 0) { arg2.w = 0x1f4; rax_1 = sub_14107cd10(arg1 + 0x6d50, arg2.w); }`
  then `if (*(arg1 + 0x3bc0) != 0 || rax_1 != 0) { ... queue teleport request ... }`.
- `sub_1400e00b0`: `if (*(arg1 + 0x3bc0) != 1) return 0`, otherwise it builds a
  realm key and calls the join-realm routine `sub_14029be80` - a teleport/visit
  action path.

### 6.4 Conclusion

- **Verified:** `welcome.mirror` is a bool in the Welcome struct at `+1`.
- **Verified:** the only direct writer of the app's `0x3bc0` byte is the
  `PBFRTV.4` event consumer.
- **Verified:** `/tpa` accepts `0x3bc0 != 0` OR a Magic Mirror (`0x1f4`) stack.
- **Not verified:** that `welcome.mirror` causes `PBFRTV.4` (or any other write to
  `0x3bc0`). No direct store from the Welcome path was found.
- **Caveat:** a wider struct copy could theoretically write the byte; none was
  observed. The local server's documented intent that `welcome.mirror:true`
  "allow[s] teleport requests without an inventory mirror" (`PROTOCOL.md:158-160`)
  is therefore an unverified operational assumption from this static analysis.

## 7. Local-server implications (no implementation changes made)

- Keep sending `{"type":"friends","players":[]}` after `welcome`; answer
  `friends_page` with `{"type":"friends_page","players":[],"first":true}`.
- `direct_chat` is `{from, to, text}`; `channel_chat` carries `text`, `global`,
  optional `look`, optional `friends`; `styled_chat` echoes `from`, `text`,
  `global`, `look`, `style`, `friends`.
- A friend request is `friend_invite` with one field (name unknown); the server
  response variant is `friend_added` with one field. `friend_removed` has one
  field. `teleport_request` has one field; the server answer `teleported` has
  `target`.
- Do not invent a `friend_accept` handler without testing: the literal is
  unreferenced in 1207. A real-client capture is required to learn the accept
  and remove flow.

## 8. Confidence table

| Claim | Status |
|---|---|
| One `ServerMessage` enum, no `ClientMessage` type | verified (0 string occurrences) |
| Tag table 0x142211400, 132 entries; friend tags at 0x4a-0x4e | verified (table + matcher) |
| FriendsPage fields players, first | verified (FIELDS + deserializer) |
| DirectChat fields from, to, text | verified (FIELDS + deserializer) |
| Welcome fields incl. mirror; mirror stored at struct +1 | verified |
| Teleported field `target` | inferred (adjacent literal) |
| FriendInvite/Added/Removed/TeleportRequest field name | unknown |
| friend_accept / teleport_accept sent by 1207 | unverified (unreferenced literals) |
| Only writer of 0x3bc0 is PBFRTV.4 | verified (.text alignment scan) |
| welcome.mirror feeds 0x3bc0 | unverified |
| `friends {players}` | runtime-corroborated, FIELDS not recovered |
| Online updates ride friends/friends_page/roster lists | inferred |

## 9. Unknowns and next steps

1. Field names/types of the 1-element friend variants: scan the per-variant
   visitor functions for their FIELDS statics (the 1207 binary's visitors are
   grouped by variant; `sub_140694150`/`0x140694801` is FriendsPage,
   `sub_14063a0e0`/`0x14063a91b` is DirectChat).
2. Whether `PBFRTV.4` is produced by `welcome.mirror` (or by using a Magic
   Mirror): needs a dynamic check or a producer trace.
3. Real-client friend request/accept/remove capture against the local server -
   the only reliable way to settle accept/remove tags and field names.
4. Player-record schema inside `players` lists.

No credentials, tokens, account files or private player data were read or
reproduced for this report.
