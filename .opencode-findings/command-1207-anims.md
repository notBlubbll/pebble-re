# `/anims` - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.
The repo-root `Pebble.exe` is the older 2026121206 build; every address below is for the installed 1207 image.

Method: read-only static analysis with capstone 5.0.7 over small targeted windows of the installed image
(plus the existing findings/docs). No Binary Ninja analysis was started, no client was attached to or
restarted, no binary/save/asset/tracked file was modified. Addresses are `file offset / VA`;
`.text` maps `VA = file + 0x14000C00`, `.rdata` maps `VA = file + 0x140002400`.

## Executive summary

- `/anims` **exists**: help entry 41, `/anims [reload|on|off]` - "player animations from a pack in
  assets/packs/local". Two dispatch spellings reach the **same arm** at `0x6f280 / 0x14006FE80`:
  the 5-byte token `anims` and the 4-byte token `anim`.
- The handler `0x80600 / 0x140081200` implements **only `reload`**. Any other first argument
  (including `on` and `off`) prints `Usage: /anims [reload]`.
- `reload` re-reads the local animation packs from disk into a temporary 0x100-byte value, drops the old
  pack at `client+0x84c0`, copies the new one in, zeroes the float field `client+0xee08` (a per-frame
  animation-time accumulator), then prints the pack summary.
- **Purely local**: no network send anywhere in the arm or handler, no privilege (`0x5ec8`),
  gamemode, realm or mirror gate. Path A (no realm key) reaches it ungated; Path B passes the generic
  `client+0xee10` / `0x1411b0390` gates and the deny-list `0x1411e3780`, which does not special-case it.
- The `on|off` forms advertised by the help table and by `assets/packs/README.md` are **not implemented in
  this build's chat handler**. The settings UI path is UNKNOWN.

## 1. Existence and syntax

Help-table entry (`.opencode-findings/command-inventory-1207.md:87`):
`41 /anims [reload|on|off]                                - player animations from a pack in assets/packs/local`

The exact table strings in the installed image:

```
file 0x1f366bd / VA 0x141F38ABD   "/anims [reload|on|off]"
file 0x1f366d3 / VA 0x141F38AD3   "player animations from a pack in assets/packs/local"
```

The only usage literal in code is shorter (22 bytes, `0x16`):

```
file 0x1f37ec0 / VA 0x141F3A2C0   "Usage: /anims [reload]"
```

`assets/packs/README.md:24-25` claims both forms exist:
`3. **Settings > Pack Animations** turns it on and off, and so does` / `` `/anims on|off` in chat. `/anims reload` reads the folder again. ``
The code in this build does not match that for the chat command (section 3).

## 2. Dispatch evidence

Both compares jump to the same arm `0x6f280 / 0x14006FE80`.

5-byte arm (length table `0x141f1ba3c`, `len 5 -> 0x14006a108`; see `_re/commands-1207/command-1207-heal.md:40`):

```
0x6966f  b8 61 6e 69 6d          mov eax, 0x6d696e61        ; "anim"
0x69674  41 31 06                xor dword ptr [r14], eax
0x69677  41 0f b6 4e 04          movzx ecx, byte ptr [r14 + 4]
0x6967c  83 f1 73                xor ecx, 0x73              ; 's'
0x6967f  09 c1                   or ecx, eax
0x69681  0f 84 f9 55 00 00       je 0x6f280
```
(file `0x6966f`-`0x69681`, VA `0x14006A26F`-`0x14006A281`)

4-byte general chain (starts `0x69a94`, `len 4 -> 0x14006a694`):

```
0x69bf5  41 81 3e 61 6e 69 6d    cmp dword ptr [r14], 0x6d696e61
0x69bfc  0f 84 7e 56 00 00       je 0x6f280
```
(file `0x69bf5` / `0x69bfc`, VA `0x14006A7F5` / `0x14006A7FC`)

The `anim` immediate is recorded here **only as spelling evidence**: the length table guarantees a
4-byte first token, so `/anim` statically routes to the same arm as `/anims`; whether it is accepted at
runtime is not verified.

Arm:

```
0x6f280  48 8b 4c 24 38          mov rcx, qword ptr [rsp + 0x38]     ; client
0x6f285  4c 89 fa                mov rdx, r15                       ; args ptr
0x6f288  4c 8b 44 24 40          mov r8, qword ptr [rsp + 0x40]      ; argc
0x6f28d  e8 6e 13 01 00          call 0x80600
0x6f292  e9 ca c8 ff ff          jmp 0x6bb61
```
(file `0x6f280`-`0x6f292`, VA `0x14006FE80`-`0x14006FE92`; the call is VA `0x14006FE8D`)

There is no comparison or state check between the jump target and the call.

## 3. Handler `0x80600 / 0x140081200`

Signature by use: `rcx = client`, `rdx = &args[0]` (each arg is a `(ptr,len)` `&str`), `r8 = argc`.

```
0x8060f  4d 85 c0                test r8, r8
0x80612  0f 84 c2 00 00 00       je 0x806da          ; no args -> status
...
0x80627  e8 f4 88 de 01          call 0x1e58f20      ; trim first arg
0x8063b  48 83 7c 24 30 06       cmp qword ptr [rsp + 0x30], 6
0x80641  75 1a                   jne 0x8065d
0x80648  8b 43 08                ... (rbx = arg ptr)
0x80648  b8 72 65 6c 6f          mov eax, 0x6f6c6572        ; "relo"
0x8064d  31 03                   xor dword ptr [rbx], eax
0x8064f  0f b7 4b 04             movzx ecx, word ptr [rbx + 4]
0x80653  81 f1 61 64             xor ecx, 0x6461            ; "ad"
0x80659  09 c1                   or ecx, eax
0x8065b  74 31                   je 0x8068e
```

- Only the **first** argument is examined; extra arguments are ignored.
- The accepted word is exactly the 6 bytes `reload` (case-sensitive, after trimming).

Reload branch:

```
0x8068e  48 8d 4c 24 38          lea rcx, [rsp + 0x38]
0x80693  e8 f8 8f fd ff          call 0x939690        ; load packs from disk -> out value
0x80698  49 8d b6 c0 84 00 00    lea r14, [rsi + 0x84c0]
0x8069f  4c 89 f1                mov rcx, r14
0x806a2  e8 09 cb fe ff          call 0x50b0          ; drop old pack
0x806a7  48 8d 54 24 38          lea rdx, [rsp + 0x38]
0x806ac  41 b8 00 01 00 00       mov r8d, 0x100
0x806b2  4c 89 f1                mov rcx, r14
0x806b5  e8 a6 da df 01          call 0x1e7e160       ; copy 0x100 bytes
0x806ba  c7 86 08 ee 00 00 00 00 00 00  mov dword ptr [rsi + 0xee08], 0
```
(file `0x8068e`-`0x806ba`, VA `0x14008128E`-`0x1400812BA`)

Otherwise:

```
0x8065d  48 8d 15 5c 90 eb 01    lea rdx, [rip + 0x1eb905c]   ; -> 0x1f37ec0 "Usage: /anims [reload]"
0x80664  41 b8 16 00 00 00       mov r8d, 0x16
0x8066a  48 89 f1                mov rcx, rsi
0x8066d  e8 fe b3 19 01          call 0x21ba70               ; local chat printer (VA 0x14021C670)
```
(file `0x8065d`-`0x8066d`, VA `0x14008125D`-`0x14008126D`)

Status branch (reached with no args, and after a successful reload):

```
0x806da  48 83 be c0 84 00 00 ff  cmp qword ptr [rsi + 0x84c0], -1
0x806e2  74 52                   je 0x80736
...
0x80714  48 8d 15 e8 8f eb 01    lea rdx, [rip + 0x1eb8fe8]   ; -> 0x1f37f03 format
0x80725  e8 b6 c2 dd 01          call 0x1e5c9e0               ; format
0x80787  e8 e4 b2 19 01          call 0x21ba70               ; print
...
0x80736  e8 a5 2e db 00          call 0x13535e0
0x8073b  b9 2d 00 00 00          mov ecx, 0x2d
0x80740  ba 01 00 00 00          mov edx, 1
0x80745  e8 56 2e db 00          call 0x13535a0               ; alloc 45 bytes
```
(file `0x806da`-`0x80787`, VA `0x1400812DA`-`0x140081387`)

The two Display arguments are `client+0x84c0` (the pack value) and `client+0x8540` (rendered as the
line count). The exact pack struct layout is UNKNOWN.

## 4. Local vs multiplayer routing and gates

- `/anims` is **not** in the two multiplayer command arrays A/B
  (`.opencode-findings/command-inventory-1207.md:136-142`) and not in the `client+0x5ec8`
  interception list. There is no network send in the arm or handler: every call is local
  (`0x939690` loader, `0x50b0` drop, `0x1e7e160` copy, `0x21ba70` chat printer, allocator).
- **Path A - no realm key** (`[client+0x39c8] == -1`) goes straight to the general chain with no gate
  (`_re/commands-1207/command-1207-heal.md:63-88`: `0x14006880a cmp dword ptr [rsi + 0x39c8], -1` /
  `0x140068811 je 0x140069e7e`).
- **Path B - realm key present**: the generic gates documented for `/heal` apply
  (`_re/commands-1207/command-1207-heal.md:104-116`):
  `0x140068f34 cmp byte ptr [rax + 0xee10], 0` / `je 0x14006943a`, then `call 0x1411b0390` at
  `0x140068f49`, then the deny-list `call 0x1411e3780` at `0x1400693e6`. The deny-list allows by
  default and only special-cases `/dim`, `/tpa`, `/msg`, `/new` on the len-4 arm
  (`_re/commands-1207/command-1207-heal.md:129-142`). No `/anim` compare exists in `.text`: the only
  `/anim`-bearing bytes are the help string (`0x1f366bd`) and the usage string (`0x1f37ec0`), so
  `/anims` is not special-cased and falls through to the allow default.
- No privilege, gamemode, realm-name, mirror (`0x3bc0`) or test-owner (`0x3790`) check occurs in the
  arm (`0x6f280`) or handler (`0x80600`).
- Whether the `client+0xee10 == 0` branch (`0x14006943a`) permits `/anims` is **UNKNOWN** - that
  branch's own length tables were not decoded here.

## 5. What `reload` does to animation state

- `0x939690 / 0x14093A290` is the animation-pack loader: it reads the pack directory entries
  (0x38-byte records) and parses `.jem` part data. Its struct strings are
  `file 0x1f867a0`: `"Partpartidsubmodelsubmodelanimations"` (referenced at file `0x939876`).
  `assets/packs/README.md:22-28` documents the inputs: the pack goes in `assets/packs/local/`, the game
  looks for `player.jem` (or `player_slim.jem`) under `optifine/cem/` or `emf/cem/`, and only the
  motion is used. `$PEBBLE_PACK_DIR` redirects the folder (`assets/packs/README.md:14`).
- `0x50b0` drops the previous pack value; `0x1e7e160` copies 0x100 bytes into
  `client+0x84c0..0x85c0`.
- `client+0xee08` is a **float accumulator**, not a flag: the per-frame update does
  `addss xmm8, dword ptr [rdx + 0xee08]` / `movss dword ptr [rdx + 0xee08], xmm8`
  (file `0xbe8b5`/`0xbe8be`, VA `0x1400BF4B5`/`0x1400BF4BE`) next to an int counter at
  `client+0xee0c` (`inc ebx`, file `0xbe8cd`). `reload` writes `0` (0.0f) to `+0xee08` only;
  `+0xee0c` is not reset. The exact unit/semantics of the accumulator are UNKNOWN (probable
  animation clock in seconds).
- `on`/`off`: there is no branch for them - `mov eax, 0x6f6c6572` ("relo") is the only string compare
  in the handler, so they print the usage line. Whether a settings-menu toggle controls animations
  independently is UNKNOWN (no `Pack Animations`/`pack_animations` string exists in the binary).

## 6. Feedback messages

| message (verbatim) | file / VA | when |
|---|---|---|
| `Usage: /anims [reload]` | `0x1f37ec0` / `0x141F3A2C0` | first arg not exactly `reload` (incl. `on`, `off`); printed at `0x8066d` |
| `No animation pack found in assets/packs/local` | `0x1f37ed6` / `0x141F3A2D6` | `[client+0x84c0] == -1` after load/reload; 45-byte alloc path at `0x80736` |
| `\x13Player animations: \xc0\x02 (\xc0\x07 lines)` | `0x1f37f03` / `0x141F3A303` | pack present; formatted at `0x80725`, printed at `0x80787` |

All three go through the local chat printer `0x21ba70` (VA `0x14021C670`); none is a network message.

## 7. Observable effects

- After `reload`: the player animation set is replaced by whatever is currently found in the local pack
  folder, the animation clock `+0xee08` restarts at 0, and chat shows
  `Player animations: <pack> (<N> lines)` or the no-pack line. In-flight animations may therefore
  restart; not verified at runtime.
- `/anims on` and `/anims off` print the usage line and change nothing in this build.
- No world, inventory, server or save state is touched.

## 8. UNKNOWNs

- Exact type/layout of the 0x100-byte pack value at `client+0x84c0` and the meaning of `client+0x8540`.
- Unit and consumer of the `client+0xee08` float accumulator (probable animation clock).
- Whether `on|off` are handled anywhere else (settings UI) - no matching strings were found.
- Whether `/anim` (4-byte spelling) is accepted at runtime.
- Case sensitivity of `reload` beyond the exact byte compare (the dispatcher builds a lowercased copy,
  but the handler compares the trimmed original).
- Behaviour with several packs present in the folder (the loader iterates all entries; merge rules not
  traced).
- Whether the `client+0xee10 == 0` branch allows `/anims`.

## 9. References

- `.opencode-findings/command-inventory-1207.md:87` - help entry 41.
- `.opencode-findings/command-inventory-1207.md:136-142` - multiplayer arrays.
- `assets/packs/README.md:14,22-28` - pack folder, `$PEBBLE_PACK_DIR`, `player.jem` lookup, `/anims on|off|reload`.
- `_re/commands-1207/command-1207-heal.md:40,63-88,104-142` - length table, Path A/B gates, deny-list.
- `docs/COMMANDS.md:142` - `/anims` listed as not yet investigated before this report.
