# Spawning a mob client-side on build 2103

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21. The 2001
> baseline is `docs/builds/2001/mob-spawn.md`; the 1602 baseline is
> `summon-1602` (`mods/clientside/src/summon_1602.py`).

This is the recipe `summon-1602` uses, re-derived for 2103: put one creature into
the client's own mob simulation, then send the reserved `SYNC` ping so the server
makes this client the realm's mob-sim authority and relays the new mob in the
next `mob_frame`.

## 1. The local mob spawner

| | 1602 | 2001 | 2103 |
|---|---|---|---|
| spawner | `0x140CD6670` | `0x140ABBF00` | **`0x140B8D950`** |
| container (arg 1) | `client+0x400` | `client+0x4C0` | **`client+0x4C0`** |
| registry (arg 2) | `client+0x29C0` | `client+0xFBF0` | **`client+0xF820`** |
| position (arg 4) | `&pos` on the stack | `&pos` on the stack | `&pos` on the stack |
| mob record size | `0x320` | `0x360` | **`0x360`** |
| kind byte in the record | `+0x318` | `+0x356` | **`+0x356`** |

Signature (System V / Win64 integer registers):

```text
spawn(container: *mut MobContainer, registry: *mut Registry,
      kind: u32, pos: *const [f32; 3])
        rcx                     rdx                 r8d        r9
```

The container is a `Vec` at `container+0x10` (`cap`), `+0x18` (`ptr`),
`+0x20` (`len`), i.e. `client+0x4D0/0x4D8/0x4E0`, plus a hash seed at
`container+0x2C0`. The record is built on the spawner's stack frame and
appended.

**Evidence.** The call site `0x14013D801` reads

```text
0x14013d801  lea rcx, [rsi + 0x4c0]       ; container
0x14013d83a  lea r9, [rsp + 0x40]         ; &pos
0x14013d83f  lea rdx, [rsi + 0xf820]      ; registry
0x14013d846  mov r8b, 8                  ; kind
0x14013d849  call 0x140b8d950
0x14013d84e  mov rdx, [rsi + 0x4e0]      ; Vec len
0x14013d855  cmp rax, rdx
0x14013d866  mov rdi, [rsi + 0x4d8]      ; Vec ptr
0x14013d86d  imul r14, rax, 0x360
0x14013d891  mov ebx, [rdi + r14 + 0x338] ; id
```

and the spawner's prologue is byte-identical to the 2001 one:

```text
0x140b8d950  push r15 ... push rbx
0x140b8d958  sub rsp, 0x758
0x140b8d98d  imul eax, dword ptr [rcx + 0x2c0], 0x9e3779b1
0x140b8d997  xor eax, 0x965a172b
```

(2001 `0x140abbf00` has the same six pushes, `sub rsp, 0x758`, and the same
hash at `0x140abbf3d`/`0x140abbf47`.)

`kind` is the 0..26 monster enum; the names are unchanged from 2001
(`docs/builds/2103/entities.md` section 2). The player position is
`client+0x19D3C` (x/y/z `f32`; 2001 `+0x19D9C`).

## 2. The SYNC ping

After the spawn, send one `Ping` message:

```text
send(connection, &message)               0x1407A1AF0
       rcx                    rdx

message: [u64 discriminant, u64 nonce]
           0x69 (Ping)        0x53594E43 ("SYNC")
```

- The sender moved `0x140FC7220` -> **`0x1407A1AF0`** (instruction-shape LCS
  `1.000`, same `0x1BC` size). Its arm lists are identical, including the
  discriminant `0x69` (the switch is on `discriminant - 3`, so the table lists
  `0x69`).
- `connection = client+0x6A48` (2001 `client+0x6B08`, -0xC0; inferred from the
  region shift and a 24-vs-24 `lea` site count, not quoted at a call site).
- The nonce `0x53594E43` is the server-side constant (`_re/server.py`
  `SUMMON_SYNC_NONCE`): the local server treats it as "make the sender the mob
  authority" (`promote_sim_authority`, then answers `pong`).

## 3. The critter spawner (the 2001/2103 equivalent of the 1602 critter push)

The critter collection was never located for 2001. This pass found it in
**both** 2001 and 2103 by following the manager-state reads the 1602 push uses
(`+0x44B` state byte, `+0x44C` next id) inside the `src/crumble.rs` region and
then matching instruction shapes.

| | 1602 | 2001 | 2103 |
|---|---|---|---|
| spawner | `0x140C9DED0` | **`0x140A889A0`** | **`0x140B57440`** |
| manager (arg 1) | `client+0x778` | **`client+0x18AB8`** | **`client+0x186E8`** |
| frame | `sub rsp, 0x218` | `sub rsp, 0x208` | `sub rsp, 0x208` |
| Vec in the manager | `+0x18/+0x20/+0x28` | `+0x18/+0x20/+0x28` | `+0x18/+0x20/+0x28` |
| state byte / next id | `+0x44B/+0x44C` | `+0x44B/+0x44C` | `+0x44B/+0x44C` |
| record size | `0x3B8` | **`0x408`** | **`0x408`** |

Signature: `spawn(manager, kind: u8, pos: *const [f32;3])` in `rcx, dl, r8`.

**Evidence (2001 `0x140A889A0`, disassembly).** This is the same shape as the
1602 push quoted in `docs/builds/2001/mob-spawn.md`:

```text
0x140a88a0b  mov r11d, edx               ; kind
0x140a88a0e  mov rsi, rcx                ; manager
0x140a88a11  mov edi, [rcx + 0x44c]      ; next id
0x140a88a17  lea eax, [rdi + 1]
0x140a88a1a  mov [rcx + 0x44c], eax
0x140a88a20  lea eax, [r11 - 3]          ; kinds 3..8
0x140a88a29  cmp al, 5
0x140a88b36  movzx eax, byte [rsi + 0x44b] ; manager state byte
...
0x140a8921a  mov rax, [rsi + 0x28]        ; Vec len
0x140a8921e  cmp rax, [rsi + 0x18]        ; Vec cap
0x140a892c7  shl rcx, 0xa
0x140a892cb  lea rcx, [rcx + rax*8]       ; index * 0x408
```

**Evidence (2103 `0x140B57440`, disassembly).** Same function, `0xEAC` bytes,
shape LCS `1.000`, identical size:

```text
0x140b574ab  mov r11d, edx
0x140b574ae  mov rsi, rcx
0x140b574b1  mov edi, [rcx + 0x44c]
0x140b574ba  mov [rcx + 0x44c], eax
0x140b574c0  lea eax, [r11 - 3]
0x140b575d6  movzx eax, byte [rsi + 0x44b]
0x140b57cba  mov rax, [rsi + 0x28]
0x140b57cbe  cmp rax, [rsi + 0x18]
0x140b57d67  shl rcx, 0xa
0x140b57d6b  lea rcx, [rcx + rax*8]       ; index * 0x408
```

**Manager offset evidence.** At 50 call sites in 2001 the manager is
`lea rcx, [rsi + 0x18ab8]` (e.g. `0x140324eb0`). In 2103 the same call is

```text
0x14013d50e  lea rcx, [rsi + 0x186e8]
0x14013d515  mov dl, 4
0x14013d517  mov r8, rbp
0x14013d51a  call 0x140b57440
0x14013d51f  mov rdx, [rsi + 0x18710]      ; manager+0x28 Vec len
0x14013d52f  mov rcx, [rsi + 0x18708]      ; manager+0x20 Vec ptr
0x14013d539  shl rdx, 0xa
0x14013d53d  lea rdx, [rdx + rax*8]        ; index * 0x408
0x14013d541  mov byte [rcx + rdx + 0x2fd], 2
```

so the manager `client+0x186E8` has its `Vec` at `+0x18/+0x20/+0x28`
(`client+0x18700/0x18708/0x18710`), and the record field at `+0x2FD` is written
by the caller. Kinds 3..8 are the 1602 critters (pig, skeleton, goblin, mage,
horse, deer) and the caller above spawns kind 4 and kind 6.

The record is `0x408` bytes in both 2001 and 2103 (`idx << 10` + `idx * 8`), not
the 1602 `0x3B8`.

## 4. Registering the chat command

The 2103 local-command table is owned by the `slash-prefix` port
(`docs/builds/2103/caves.md`, `mods/clientside/src/slash_prefix_1207.py`). A mod
claims its rows in its own `BUILDS["2103"]` table as
`LOCAL_ROWS = ((index, prefix, handler_va), ...)`; `build_pbmod.local_rows()`
writes the rows. The handler runs with `rsi = text, rdi = length, rbx = client`
and must restore `rsi/rdi` and jump to the miss router when the token is not a
mob, then on a match spawn, ping, and jump to the shared router.

## 5. What is still open

- The connection handle `client+0x6A48` is inferred (-0xC0 region shift), not
  quoted at a sender call site.
- The critter record's full field layout beyond `+0x18/+0x20/+0x28/+0x2FD/+0x3C8`
  was not re-derived.
- `summon-1602` has no `BUILDS["2103"]` table yet; the numbers above are what
  such a table needs.
