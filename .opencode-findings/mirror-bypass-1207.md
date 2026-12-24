# Magic Mirror requirement vs `welcome.mirror` — Pebble build 2026121207

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The `Pebble.exe` in the repo root is the older 2026121206 build; every VA below is for
the installed 1207 client.

Method: read-only static analysis. Binary Ninja HLIL for `sub_1400dfee0`,
`sub_1400df810`, `sub_1406333b0` and `sub_1400e00b0`; capstone/PE-offset scans for
exact instruction bytes; an exhaustive `.text` scan for every instruction encoding a
`+0x3bc0` displacement. No binary, save, account or server state was modified.

## Executive summary

- `welcome.mirror` is deserialized as the sixth `Welcome` field (a bool) and stored
  into the Welcome message payload at **payload+1** (`0x140634a32`). **No static
  dataflow from that byte to client `+0x3bc0` was found.**
- Client `+0x3bc0` has exactly **one writer** in `.text`: `0x1402acc66`
  `mov byte ptr [rax + 0x3bc0], 1`, in the server-message arm for tag
  **`PBFRTV`** (`0x5042465254560004`), reached from the compare at `0x1402a8dae`.
- Polarity of the gate: `+0x3bc0 == 0` means "no mirror capability" and the client
  then requires inventory item `0x1f4` (`magic_mirror`). `+0x3bc0 != 0` bypasses
  the item check and also enables the offline-friends list search and `/visit`.
  The `PBFRTV` arm writes `1`, i.e. true = bypass allowed.
- Consequence: setting `welcome.mirror:true` alone does **not** disable the
  `/tpa` Magic Mirror requirement on this build. The flag that gates `/tpa` is
  driven by the `PBFRTV` server packet, whose JSON message name was not resolved.
- To disable the requirement without item injection: send the `PBFRTV` packet from
  the server, or patch the bypass branches listed in §6 (not applied here).

## 1. Exact `/tpa` gates

### 1.1 Queue helper `sub_1400dfee0`

The mirror gate is the first thing the helper does:

```
0x1400dff0b  80 b9 c0 3b 00 00 00   cmp byte ptr [rcx + 0x3bc0], 0
0x1400dff12  75 18                  jne 0x1400dff2c
0x1400dff14  48 8d 8f 50 6d 00 00   lea rcx, [rdi + 0x6d50]
0x1400dff1b  66 ba f4 01            mov dx, 0x1f4
0x1400dff1f  e8 ec cd f9 00         call 0x14107cd10        ; count item 0x1f4
0x1400dff24  85 c0                  test eax, eax
0x1400dff26  0f 84 e7 00 00 00      je 0x1400e0013          ; fail: return nullptr
0x1400dff2c  4c 8d b7 80 06 00 00   lea r14, [rdi + 0x680]
```

HLIL confirms the polarity:

```
if (*(arg1 + 0x3bc0) == 0)
    arg2.w = 0x1f4
    rax_1 = sub_14107cd10(arg1 + 0x6d50, arg2.w)
if (*(arg1 + 0x3bc0) != 0 || rax_1 != 0)
    ... queue the request ...
return nullptr
```

On success the helper serialises the request and sends it via
`0x1411a1a70(client+0x680, ...)` (`0x1400dffa0`) and pushes it onto the Vec at
`client+0x3ba8` (`0x1400dffcb` call `sub_140363f50`).

### 1.2 `/tpa` handler `sub_1400df810`

Same gate, repeated before target resolution:

```
0x1400df829  80 b9 c0 3b 00 00 00   cmp byte ptr [rcx + 0x3bc0], 0
0x1400df830  75 18                  jne 0x1400df84a
0x1400df832  48 8d 8e 50 6d 00 00   lea rcx, [rsi + 0x6d50]
0x1400df839  66 ba f4 01            mov dx, 0x1f4
0x1400df83d  e8 ce d4 f9 00         call 0x14107cd10
0x1400df842  85 c0                  test eax, eax
0x1400df844  0f 84 76 01 00 00      je 0x1400df9c0
```

The failure path prints the 53-byte string at `0x141f3c3a2`:

> `Teleport requests need a Magic Mirror on this server.`

After the first roster search (`client+0x55a8` / `+0x55b0`) misses, the flag gates
the second collection (offline friends, `client+0x55c0` / `+0x55c8`):

```
0x1400df952  80 be c0 3b 00 00 00   cmp byte ptr [rsi + 0x3bc0], 0
0x1400df959  0f 84 5b 02 00 00      je 0x1400dfbba
```

- `0x3bc0 == 0` → skip the friends list and print the 43-byte string at
  `0x141f3c3d7`: `Use /tpa with the name of an online player.`
- `0x3bc0 != 0` and the name is in the friends list → print the 64-byte string at
  `0x141f3c402`: `That friend is offline. Use /visit <friend> to enter their Home.`
- `0x3bc0 != 0` and the name is in the online roster → queue the request
  (`sub_1400dfee0`).

## 2. The only writer of client `+0x3bc0`

The tag compare in the server-message dispatcher:

```
0x1402a8d8e  48 b9 03 00 56 54 52 46 42 50   movabs rcx, 0x5042465254560003  ; PBFRTV v3
0x1402a8d98  48 39 c8                     cmp rax, rcx
0x1402a8d9b  0f 8e 11 17 00 00            jle 0x1402aa4b2
0x1402a8da1  48 b9 04 00 56 54 52 46 42 50   movabs rcx, 0x5042465254560004  ; PBFRTV v4
0x1402a8dab  48 39 c8                     cmp rax, rcx
0x1402a8dae  0f 84 ad 3e 00 00            je 0x1402acc61
```

The arm:

```
0x1402acc61  48 8b 44 24 70         mov rax, [rsp + 0x70]        ; client state
0x1402acc66  c6 80 c0 3b 00 00 01   mov byte ptr [rax + 0x3bc0], 1
0x1402acc6d  e9 4c a3 ff ff         jmp 0x1402a6fbe             ; message-loop end
```

`0x5042465254560004` is the 6-byte mnemonic tag `PBFRTV` plus a u16 version `4`
(stored big-endian in the u64). The v3 form is `0x5042465254560003`.

Exhaustive `.text` scan for the 4-byte displacement `c0 3b 00 00` found 14
encodings. Classification:

| VA | instruction | kind |
|---|---|---|
| `0x1400698e5` | `cmp byte [rcx+0x3bc0], 0` | read (help text) |
| `0x14006a08c` | `cmp byte [rsi+0x3bc0], 0` | read (`/visit` command) |
| `0x1400df82b` | `cmp byte [rcx+0x3bc0], 0` | read (`/tpa`) |
| `0x1400df954` | `cmp byte [rsi+0x3bc0], 0` | read (`/tpa`) |
| `0x1400dff0d` | `cmp byte [rcx+0x3bc0], 0` | read (queue helper) |
| `0x1400e00bf` | `cmp byte [rcx+0x3bc0], 1` | read (`/visit` join) |
| `0x14029082b` | `mov qword [rsp+0x3bc0], rdi` | stack slot, not client |
| `0x14029126e` | `mov qword [rsp+0x3bc0], rdi` | stack slot, not client |
| `0x1402acc68` | `mov byte [rax+0x3bc0], 1` | **only write** |
| `0x1402c5460` | `movzx ebp, byte [rax+0x3bc0]` | read |
| `0x1402c83ea` | `cmp byte [rax+0x3bc0], 0` | read |
| `0x1409d55cc` | false positive (inside call encoding) | — |
| `0x140c0672b` | false positive (immediate) | — |
| `0x141cfac72` | `movups xmm0, [rdi+0x3bc0]` | read/copy out of client state |

No instruction writes `+0x3bc0` from the Welcome payload or from `welcome.mirror`.

## 3. What happens to `welcome.mirror`

The Welcome field-name blob is at `0x141f64e48`
(`versionplayerreconnecthome_seedhome_terrainmirror`), followed at `0x141f64e73` by
`mirrorstruct variant ServerMessage::Welcome with 6 elements`. The Welcome
deserializer is `0x1406333b0`.

`mirror` is the sixth field (map key case 5). The final payload stores are:

```
0x140634a2f  c6 06 00         mov byte ptr [rsi], 0        ; variant tag / payload tag
0x140634a32  88 46 01         mov byte ptr [rsi + 1], al   ; <-- welcome.mirror
0x140634a35  66 89 6e 02      mov word ptr [rsi + 2], bp   ; home_terrain
0x140634a39  89 56 04         mov dword ptr [rsi + 4], edx
0x140634a3c  4c 89 66 08      mov qword ptr [rsi + 8], r12 ; home_seed
```

So `welcome.mirror` is bit 0 of the byte at Welcome-payload `+1`. No consumer of
that payload byte writes client `+0x3bc0`; the only writer of `+0x3bc0` is the
`PBFRTV` arm in §2. Relationship: **none found**. `welcome.mirror` is not the
`/tpa` bypass flag on 1207.

## 4. Polarity summary

| `client+0x3bc0` | `/tpa` queue helper | friends-list search | `/visit` join |
|---|---|---|---|
| `0` | requires item `0x1f4` | skipped | rejected (`cmp ...,1` fails) |
| `!= 0` | bypasses item check | allowed | allowed only when exactly `1` |

`PBFRTV` writes `1`, so receiving it turns the bypass on (it is never cleared by any
instruction found in `.text`).

## 5. Other `+0x3bc0` consumers

- **`/visit` join** `sub_1400e00b0`:
  `0x1400e00bd 80 b9 c0 3b 00 00 01 cmp byte [rcx+0x3bc0], 1` /
  `0x1400e00c4 75 22 jne 0x1400e00e8` (return 0). When set, it builds a realm key
  and calls the realm-join routine `0x14029be80` at `0x1400e017e`.
- **`/visit` command** `0x14006a08c` `cmp byte [rsi+0x3bc0], 0` /
  `0x14006a093 je 0x140069a01`; when set it calls `0x140025e50` (`0x14006a0a1`).
- **Help text** `0x1400698e5` `cmp byte [rcx+0x3bc0], 0` / `0x1400698ec je`.
  When non-zero it prints the 59-byte help line at `0x141f4390a`:
  `/visit <friend> opens their Home even when they're offline.` The adjacent help
  text at `0x141f4397a` contains `Magic Mirror: /home`.
- `0x1402c5460` and `0x1402c83ea` read the byte in other subsystems (not traced
  here); `0x141cfac72` copies the `+0x3bc0` block out of the client state.

## 6. Patch points to disable the requirement (reported only, NOT applied)

Server-side (preferred, no client edit): make the server emit the `PBFRTV`
message (`0x5042465254560004`). `welcome.mirror` is not wired to the gate.

Client-side branch patches (would need restoring the original bytes to revert):

| VA | original bytes | effect of patch |
|---|---|---|
| `0x1400dff12` | `75 18` | `eb 18` → queue helper always skips item check |
| `0x1400dff26` | `0f 84 e7 00 00 00` | NOPs → item-check failure no longer returns |
| `0x1400df830` | `75 18` | `eb 18` → handler always skips item check |
| `0x1400df844` | `0f 84 76 01 00 00` | NOPs → handler no longer prints the mirror error |
| `0x1400df959` | `0f 84 5b 02 00 00` | NOPs → friends list searched even without the flag |
| `0x1400e00c4` | `75 22` | NOPs → `/visit` join no longer requires the flag |

This is a gate bypass, not item injection. The `PBFRTV` flag route (`0x1402acc66`)
is already the client's intended "true" state.

## 7. Uncertainty

| Claim | Status |
|---|---|
| `+0x3bc0` is the `/tpa` & `/visit` mirror-capability flag | verified from HLIL and branches |
| Sole writer is the `PBFRTV` arm at `0x1402acc66` | verified by exhaustive disp32 scan; indirect/bulk copy not formally excluded |
| `welcome.mirror` does not set `+0x3bc0` | no dataflow found; static negative, not a runtime test |
| JSON message name for tag `PBFRTV` | **unresolved**; tag constant and arm are exact |
| Real-client behaviour with `welcome.mirror:true` | unverified dynamically; static evidence says it does not bypass |

No credentials, tokens, account files or private player progress were read or
reproduced for this report.
