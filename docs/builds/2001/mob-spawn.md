# Spawning a mob client-side on build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21. The 1602
> baseline is `summon-1602` (`mods/clientside/src/summon_1602.py`,
> `docs/mods/MOD_COMMANDS.md`).

This is the recipe `summon-1602` uses on 2001: put one creature into the
client's own mob simulation, then send the reserved `SYNC` ping so the server
makes this client the realm's mob-sim authority and relays the new mob in the
next `mob_frame`. Future mob features (potlings, snowman, new creatures) can
call the same spawner.

## 1. The local mob spawner

| | 1602 | 2001 |
|---|---|---|
| spawner | `0x140CD6670` | **`0x140ABBF00`** |
| container (arg 1) | `client+0x400` | **`client+0x4C0`** |
| registry (arg 2) | `client+0x29C0` | **`client+0xFBF0`** |
| position (arg 4) | `&pos` on the stack | `&pos` on the stack |
| mob record size | `0x320` | **`0x360`** |
| kind byte in the record | `+0x318` | **`+0x356`** |

Signature (System V / Win64 integer registers):

```text
spawn(container: *mut MobContainer, registry: *mut Registry,
      kind: u32, pos: *const [f32; 3])
        rcx                     rdx                 r8d        r9
```

The container is a `Vec` at `container+0x10` (`cap`), `+0x18` (`ptr`),
`+0x20` (`len`), i.e. `client+0x4D0/0x4D8/0x4E0`, plus a hash seed at
`container+0x2C0`. The record is built on the spawner's stack frame and
appended (the spawner does the `imul ..., 0x360` and the capacity grow).

**Evidence.** The call site `0x14013D3C3` reads

```text
0x14013d3c3  lea rcx, [rbx + 0x4c0]
0x14013d3ca  lea rdx, [rbx + 0xfbf0]
0x14013d3d1  mov r8d, edi
0x14013d3d4  mov r9, r14
0x14013d3d7  call 0x140abbf00
0x14013d3dc  mov rdx, [rbx + 0x4e0]      ; Vec len
0x14013d3e3  cmp rax, rdx
0x14013d3ec  mov rcx, [rbx + 0x4d8]      ; Vec ptr
```

and the spawner's prologue hashes `[arg1+0x2C0]` and appends the 0x360-byte
record through `arg1+0x10/0x18/0x20`. It is the same prologue/hash/append shape
as 1602 `0x140CD6670` (`docs/builds/2001/entities.md`).

`kind` is the 0..26 monster enum; the names are unchanged from 1602
(`docs/builds/2001/entities.md` section 2). The player position is
`client+0x19D9C` (x/y/z `f32`; same anchor as `back-command`).

## 2. The SYNC ping

After the spawn, send one `Ping` message:

```text
send(connection, &message)               0x140FC7220
       rcx                    rdx

message: [u64 discriminant, u64 nonce]
          0x69 (Ping)        0x53594E43 ("SYNC")
```

- `connection = client+0x6B08` (the 2001 connection handle; 1602
  `client+0x41F0`).
- The `Ping` discriminant is **`0x69`**: the 2001 `ClientMessage` arm list has
  `102:ping` and `discriminant = arm + 3`
  (`docs/builds/2001/protocol-formats-saves.md` section 3); the sender's two
  specially-cased discriminants moved from `0x3C/0x56` (1602) to `0x4F/0x69`
  (`0x140FC726E`/`0x140FC7274`), the same +0x13 shift.
- The nonce is the server-side constant (`_re/server.py`
  `SUMMON_SYNC_NONCE = 0x53594E43`): the local server treats it as "make the
  sender the mob authority" (`promote_sim_authority`, then answers `pong`).

## 3. Registering the chat command

The 2001 chain owns a pre-dispatch local-command table
(`docs/builds/2001/commands-anchors.md`, `slash_prefix_1207.LOCAL_ROWS`):
a 20-byte row `len, reserved, 10-byte prefix, u64 handler`, scanned from both
the chat hook and the plain T-chat send site. A mod claims its rows in its own
`BUILDS["2001"]` table as `LOCAL_ROWS = ((index, prefix, handler_va), ...)`;
`build_pbmod.local_rows()` writes the rows.

`summon-1602` claims row 5 for `summon` and row 6 for `s` (the scan compares
`text+1`, so `.s`, `/s`, `.summon` and `/summon` all match). The handler runs
with `rsi = text, rdi = length, rbx = client` and must:

- restore `rsi/rdi` and jump to the miss router `0x1431DD7E4` when the token is
  not a mob, so `.s item ...` still reaches the proxy's item mirror;
- on a match spawn, ping, then jump to the shared router `0x1433C5BD4` (which
  returns to the chat epilogue or the send-site cleanup).

The table lives in `rdata_padding` (`0x142E0AAB0`, 7 rows = `0x8C`), the scan
in `.pdata` (`0x1431DD710`); both are runtime-verified zero runs
(`mods/clientside/src/caves.py`).

## 4. What is not located yet

The **critter collection** (1602 `0x140C9DED0`, manager `client+0x778`, 0x3B8
records, kinds 3..8 = pig/skeleton/goblin/mage/horse/deer) has no identified
2001 spawner or manager offset, so `summon-1602` rejects the `| 0x80` table
entries on 2001 (they fall through to the miss router). Everything needed for
that port is the same kind of evidence as above: the spawner entry, its manager
argument (a client offset) and the record stride. The 1602 counterpart is the
starting point:

```text
0x140c9ded0  push ...; sub rsp, 0x218
0x140c9df3b  mov r11d, edx                 ; kind
0x140c9df3e  mov rsi, rcx                  ; manager
0x140c9df41  mov edi, [rcx + 0x44c]        ; next id
0x140c9df74  movzx eax, byte [rsi + 0x44b] ; manager state byte
```
