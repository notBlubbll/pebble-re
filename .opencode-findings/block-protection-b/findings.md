# Block protection part B — which client checks gate the mining frames, and the smallest arena hook (build 2301)

Binary: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` (image base `0x140000000`, 54,808,064 bytes)
SHA-256: `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`
Working dir: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`
All addresses below are VAs (image base included). No game was started; everything is static + read-only log evidence.

## Executive summary

1. **`block_damage` = ClientMessage id `0xb2` (178), sender `sub_14047d410`.** It reads `0xb720` (editable) at `0x14047d542` — but that compare only gates an extra `sub_1403fef20` call; the frame is sent whether `0xb720` is 0 or 1. It reads `0xb510` (kind). It does **not** read `0x7d0`/`0xfb`/`0x355c` or `0xfdbc`/`0xfdbd`.
2. **`block_motion` = ClientMessage id `0xb3` (179), sender `sub_14047d640`.** It reads `0xb510`, `0x10f11`, `0xb728`, `0xb768`, `0x1a542`, `0x52e0`, `0x52c4`. It does **not** read `0xb720`, the block-target fields, or `0xfdbc`/`0xfdbd`.
3. **"Mine" motion** is `r8 = 0`; the only caller passing 0 is `sub_14032c3b0` at `0x14032ea66`/`0x14032ea69`.
4. **`sub_14032c3b0`** (the per-tick block-hit producer, called at `0x14038b96e` from the shot update) gates the `block_damage` accumulation on `kind != 1 && editable != 0` (`0x14032e55e..0x14032e56e`). In our Hall (`kind == 1`) the jump `0x14032e56e -> 0x14032e9ce` is taken, so **no `block_damage` is ever produced in the Hall**; `block_motion Mine` at `0x14032ea69` lies after that gate and still fires.
5. **The `L_140382b17` stores are the MOB-target writes, not block-target writes**: `client[0x7d0]=1` (mob target flag), `client[0x7d8]=mob index` (client[0xfb] == 0x7d8), `client[0xbc0]=0`. The mob loop at `L_140382951` walks the mob Vec `client+0x4d8/0x4e0` (stride `0x360`), and the picker `sub_14010aab0` is a player picker over `client+0x10038/0x10040` (stride `0x410`).
6. **The picker's player answer does not depend on `client[0x7d0]`/`[0x7d8]`(`0xfb`)/`[0xbc0]`/`[0x355c]`/`[0x3558]`.** Neither `sub_140257790` (scan setup) nor `sub_14010aab0` (picker) reads any of them; they read the ray and the scan lists. The block-target fields are written earlier in the path: `client[0x3540..0x3557]` position, `client[0x3558]` distance, `client[0x355c]` block id (`0x1403827cd`/`0x1403827d6`), and `client[0xbc0]`/`[0xbc8]` (`0x14038291e`/`0x140382925`).
7. **The post-picker acceptance still compares the player target's distance with block distances on the stack** (`0x140382d25..0x140382d5e`: `[rsp+0x570]`, `[rsp+0x540]`, `[rsp+0x678]`, `[rsp+0x660]`), so a nearer block can drop the player target. Those stack locals are computed before `L_140382b17`; skipping the `L_140382b17` stores does not change them.
8. **Skipping the `L_140382b17` stores is safe** if you jump to `0x140382b97` (the stock no-target arm): it re-loads `rsi = client`, stores `[rsp+0x588] = client+0x7d0`, sets `client[0x7d0]=0`, and falls into `0x140382bb6`. But it does **not** stop block mining, because those stores are the mob target.
9. **Recommended single hook to stop the mining frames while keeping the player target**: `0x14038b931` (`0f 84 00 08 00 00`, `je 0x14038c137`) — take the jump inside the arena box. It skips the `call 0x14032c3b0` at `0x14038b96e` (the only producer of `block_motion` motion `Mine`), and the code only reaches `0x14038b931` when the picker returned `-1` and no block-interactable/mob target is active, so it cannot affect a player target. `block_damage` is already impossible for Hall kind 1.

---

## 0. Identity checks

Command and verbatim output:

```
$py -c "import pefile,hashlib; p=pefile.PE(r'$exe'); print(hex(p.OPTIONAL_HEADER.ImageBase), len(open(r'$exe','rb').read())); print(hashlib.sha256(open(r'$exe','rb').read()).hexdigest())"
0x140000000 54808064
ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9
```

Strings (pefile section scan for the ASCII bytes):

```
$py -c "... find b'block_damage' / b'block_motion' / b'edit_blocks' ..."
block_damage 0x2e5187e 0x142e5307e
block_motion 0x2e4b890 0x142e4d090
block_motion 0x2e51890 0x142e53090
block_motion 0x2e539e1 0x142e551e1
block_motions_in_flight 0x2e539e1 0x142e551e1
edit_blocks 0x142e52758
```

The three strings sit in the ClientMessage serde name blob at `0x142e52520` (which also holds
`the enum variant ClientMessage::PublishPainting cannot be serialized` etc.). The 190-entry
(ptr,len) table at `0x142e55248` is the ServerMessage name table (entry 0 `protection_locks`,
entry 181 `block_damage`, 182 `block_motion`, 183 `block_motions_in_flight`); entries 181/182
reuse the same string addresses.

Xrefs to the tag strings (`python -m _re.xrefs_rip <exe> <va>`):

```
== 0x142e5307e  (2 references)
  rip  0x14152d671  lea rdx, [rip + 0x1925a06]                       in 0x14152ad30
  ptr64 0x142e55d98  (.rdata)
== 0x142e53090  (2 references)
  rip  0x14152d385  lea rdx, [rip + 0x1925d04]                       in 0x14152ad30
  ptr64 0x142e55da8  (.rdata)
== 0x142e52758  (1 reference)
  rip  0x14152d41b  lea rdx, [rip + 0x1925336]                       in 0x14152ad30
```

The ClientMessage serializer is the jump-table function `0x14152ad30`
(`_re/decompiled/zword/2301/clientmsg_serializer_14152ad30.c`: `__jump_indirect(((uint64_t)g_142e4c6a8[...] ^ 0x80000000) + 0xc2e4c6a8);`),
with the table `_re/decompiled/zword/2301/clientmsg_disc_table.json`. The matching entries and
tag writes:

| ClientMessage id | disc table entry | serializer arm | tag write |
|---|---|---|---|
| 28 (`0x1c`) | `[25, 28, "0x14152d3f8"]` | `0x14152d3f8` | `0x14152d41b lea rdx,[rip+0x1925336]` = `0x142e52758` "edit_blocks", `r8d=0xb` |
| 178 (`0xb2`) | `[175, 178, "0x14152d64e"]` | `0x14152d64e` | `0x14152d671 lea rdx,[rip+0x1925a06]` = `0x142e5307e` "block_damage", `r8d=0xc` |
| 179 (`0xb3`) | `[176, 179, "0x14152d35e"]` | `0x14152d35e` | `0x14152d385 lea rdx,[rip+0x1925d04]` = `0x142e53090` "block_motion", `r8d=0xc` |

Generated table of the whole ClientMessage enum: `_re/decompiled/zword/2301/clientmsg_ids.json`
(script: capstone disassemble each arm, resolve the `lea rdx,[rip+...]` before the `call 0x141569540` tag writer and read `r8d` bytes).

Serializer fields (for matching the sender payloads):

- `block_damage` (arm `0x14152d64e`): `0x14152d686 call 0x141569540` tag, then field `"at"` (2 chars), field `"state"` (5 chars) from `word [rsi+0x18]`, field `"amount"` (6 chars) from `[rsi+0x14]`.
- `block_motion` (arm `0x14152d35e`): tag, then `"at"` from `[rsi+8]` (3 x i32), `"state"` from `word [rsi+0x3a]`, motion enum at `[rsi+0x34]` (`0x14152d3dd call 0x1415661e0` with `rbx = rsi+0x34`), then another field.
- `edit_blocks` (arm `0x14152d3f8`): tag `"edit_blocks"` + Vec at `[rsi+0x30]` (ptr), `[rsi+0x38]` (len).

---

## 1. Q1 — the `block_damage` client frame

### 1.1 Answer in one block

- **Sender/builder: `sub_14047d410`** (VA `0x14047d410..0x14047d634`), called with `rcx = client`; it builds `{id: 0xb2, at: 3 x i32, state: u16, amount: f32}` and calls the generic sender `sub_14079e380(client+0x53d0, &msg)`.
- Direct callers (Zword `callers 0x14047d410`): `0x14032c3b0` (`call` sites `0x14032e76e`, `0x14032f879`) and `0x1403ce880` (`call` site `0x1403d15b2`).
- **`0xb720` editable: YES, read at `0x14047d542`, but it does NOT stop the send** — it only decides whether the extra `sub_1403fef20` call at `0x14047d5ce` is made.
- **`0xb510` kind: YES**, read at `0x14047d52b`, `0x14047d539`, `0x14047d54b` (see table).
- **`0x7d0` / `0xfb` (`0x7d8`) / `0x355c` / `0x3558`: NOT read.**
- **`0xfdbc` / `0xfdbd`: NOT read.**
- **The real kill switches are only `client[0x10eb0] == 1` and `client[0x10ec4] > 0`** at the top of `sub_14047d410` (`0x14047d457`, `0x14047d463`).

### 1.2 Full gate table of `sub_14047d410`

Raw disassembly saved with bytes: `_re/decompiled/zword/2301/block_damage_sender_14047d410.disasm.txt`
(Zword pseudocode: `_re/decompiled/zword/2301/block_damage_sender_14047d410.c`).
Every `[base+disp]` operand from a capstone scan of the function (`rcx`/`rsi` = client):

| # | address | bytes | instruction | client offset | branch / effect |
|---|---|---|---|---|---|
| 1 | `0x14047d42a` | `f20f10b1b40e0100` | `movsd xmm6, qword ptr [rcx + 0x10eb4]` | `0x10eb4` | payload `at[0..1]` |
| 2 | `0x14047d432` | `8b81b00e0100` | `mov eax, dword ptr [rcx + 0x10eb0]` | `0x10eb0` | pending flag; zeroed at `0x14047d44d` |
| 3 | `0x14047d438` | `8bb9bc0e0100` | `mov edi, dword ptr [rcx + 0x10ebc]` | `0x10ebc` | payload `at[2]` |
| 4 | `0x14047d43e` | `0fb799c00e0100` | `movzx ebx, word ptr [rcx + 0x10ec0]` | `0x10ec0` | payload `state` |
| 5 | `0x14047d445` | `f30f10b9c40e0100` | `movss xmm7, dword ptr [rcx + 0x10ec4]` | `0x10ec4` | payload `amount` |
| 6 | `0x14047d44d` | `c781b00e010000000000` | `mov dword ptr [rcx + 0x10eb0], 0` | `0x10eb0` write | clears the pending flag |
| 7 | `0x14047d457` | `83f801` / `0f85a5010000` | `cmp eax, 1` ; `jne 0x14047d605` | — | **KILL**: `client[0x10eb0] != 1` returns without sending |
| 8 | `0x14047d463` | `0f2ef8` / `0f8699010000` | `ucomiss xmm7, xmm0` (0.0) ; `jbe 0x14047d605` | — | **KILL**: `amount <= 0` returns |
| 9 | `0x14047d46c` | `f30f1081b4a00100` | `movss xmm0, dword ptr [rcx + 0x1a0b4]` | `0x1a0b4` | clock/time base |
| 10 | `0x14047d474`/`0x14047d47c` | `f30f5805941d2602` / `f30f11810c0f0100` | `addss xmm0,[0x1426df210]` ; `movss [rcx+0x10f0c], xmm0` | `0x10f0c` write | `client[0x10f0c] = client[0x1a0b4] + 0.2` (`0x1426df210 = 0.2f`) |
| 11 | `0x14047d486` | `80b9100f010001` / `0f850e010000` | `cmp byte ptr [rcx + 0x10f10], 1` ; `jne 0x14047d5a1` | `0x10f10` | skip edit-signature selection (`dl` stays 0); still sends |
| 12 | `0x14047d493` | `80b940a5010000` / `0f8401010000` | `cmp byte ptr [rcx + 0x1a540], 0` ; `je 0x14047d5a1` | `0x1a540` | skip edit-signature selection; still sends |
| 13 | `0x14047d4a2` | `80b9e008010000` / `0f85f2000000` | `cmp byte ptr [rcx + 0x108e0], 0` ; `jne 0x14047d5a1` | `0x108e0` | skip edit-signature selection; still sends |
| 14 | `0x14047d4af` | `488b8168b70000` / `83f8ff` / `0f85e2000000` | `mov rax,[rcx+0xb768]` ; `cmp eax,-1` ; `jne 0x14047d5a1` | `0xb768` | skip edit-signature selection; still sends |
| 15 | `0x14047d4bf` | `488b8128b70000` / `83f8ff` / `0f85d2000000` | `mov rax,[rcx+0xb728]` ; `cmp eax,-1` ; `jne 0x14047d5a1` | `0xb728` | same |
| 16 | `0x14047d4cf` | `488b8148b70000` / `83f8ff` / `0f85c2000000` | `mov rax,[rcx+0xb748]` ; `cmp eax,-1` ; `jne 0x14047d5a1` | `0xb748` | same |
| 17 | `0x14047d4df` | `80b941af000000` / `0f85b5000000` | `cmp byte [rcx+0xaf41], 0` ; `jne 0x14047d5a1` | `0xaf41` | same |
| 18 | `0x14047d4ec` | `80b943af000000` / `0f85a8000000` | `cmp byte [rcx+0xaf43], 0` ; `jne 0x14047d5a1` | `0xaf43` | same |
| 19 | `0x14047d4f9` | `80b99dfb000001` / `7537` | `cmp byte [rcx+0xfb9d], 1` ; `jne 0x14047d539` | `0xfb9d` | chooses how the realm id is validated |
| 20 | `0x14047d502` | `83b958b20000ff` / `0f8490000000` | `cmp dword [rcx+0xb258], -1` ; `je 0x14047d59f` | `0xb258` | realm id |
| 21 | `0x14047d519` | `e8a23d1b01` / `84c0` / `0f84f8000000` | `call 0x1416312c0(rcx+0xb258)` ; `test al,al` ; `je 0x14047d620` | `0xb258` | realm-id check; `0x14047d620` rejoins send path (`0x14047d623 lea rsi,[rcx+0x53d0]`, `0x14047d5d3`) |
| 22 | `0x14047d52b` | `488b8610b50000` / `83f8ff` / `750b` / `eb68` | `mov rax,[rsi+0xb510]` ; `cmp eax,-1` ; `jne 0x14047d542` ; `jmp 0x14047d5a1` | `0xb510` | kind |
| 23 | `0x14047d539` | `83b910b50000ff` / `745d` | `cmp dword [rcx+0xb510], -1` ; `je 0x14047d59f` | `0xb510` | kind |
| 24 | **`0x14047d542`** | **`80b920b7000001` / `7554`** | **`cmp byte ptr [rcx + 0xb720], 1` ; `jne 0x14047d59f`** | **`0xb720`** | **editable: `!=1` -> `dl=0` -> `0x14047d59f` -> `0x14047d5a1` -> `0x14047d5d3` -> SEND** |
| 25 | `0x14047d54b` | `488b8110b50000` / `4883f8ff` / `7447` / `83f801` / `7442` | `mov rax,[rcx+0xb510]` ; `cmp rax,-1 je 0x14047d5a1` ; `cmp eax,1 je 0x14047d5a1` | `0xb510` | kind |
| 26 | `0x14047d55f`/`0x14047d561` | `b201` / `83f802` / `753b` | `mov dl,1` ; `cmp eax,2` ; `jne 0x14047d5a1` | `0xb510` | only kind 2 can set `dl=1` |
| 27 | `0x14047d566` | `4883b928b500000f` / `7231` | `cmp qword [rcx+0xb528], 0xf` ; `jb 0x14047d5a1` | `0xb528` | kind-2 signature length |
| 28 | `0x14047d570` | `488b8120b50000` | `mov rax, qword ptr [rcx + 0xb520]` | `0xb520` | kind-2 signature bytes vs `0x142e5ed40`/`0x142e5ed47` (`0x14047d577..0x14047d58c`) |
| 29 | `0x14047d59f` | `31d2` | `xor edx, edx` | — | editable!=1 path |
| 30 | `0x14047d5a1` | `488db1d0530000` / `84d2` / `7427` | `lea rsi,[rcx+0x53d0]` ; `test dl,dl` ; `je 0x14047d5d3` | — | always reaches `0x14047d5d3` (send) when `dl==0` |
| 31 | `0x14047d5ac` | `488b8190d30000` / `83f8ff` / `751b` | `mov rax,[rcx+0xd390]` ; `cmp eax,-1` ; `jne 0x14047d5d3` | `0xd390` | only when `dl==1` |
| 32 | `0x14047d5b8` | `488b8180fa0000` / `83f8ff` / `750f` | `mov rax,[rcx+0xfa80]` ; `cmp eax,-1` ; `jne 0x14047d5d3` | `0xfa80` | only when `dl==1` |
| 33 | `0x14047d5c4` | `4883b93856000000` / `7505` | `cmp qword [rcx+0x5638], 0` ; `jne 0x14047d5d3` | `0x5638` | only when `dl==1` |
| 34 | `0x14047d5ce` | `e84d19f8ff` | `call 0x1403fef20` | — | only when `dl==1+editable+kind2+signature`; `fn_1403fef20.c` sends ids `0x5e`/`0x5f`/`0x60`/`0xb0`, NOT block_damage |
| 35 | `0x14047d5d3` | `f30f5d3d391c2602` | `minss xmm7, dword ptr [rip + 0x2261c39]` | — | amount capped at `0x1426df214 = 1.0f` |
| 36 | `0x14047d5db..0x14047d5f7` | `0f13742428`, `897c2430`, `66895c2438`, `f30f117c2434`, `48c7442420b2000000` | build local message at `rsp+0x20` | — | `[rsp+0x20]=0xb2`; `[rsp+0x28]=xmm6` (0x10eb4); `[rsp+0x30]=edi` (0x10ebc); `[rsp+0x34]=xmm7` (amount); `[rsp+0x38]=bx` (0x10ec0 state) |
| 37 | `0x14047d5f8..0x14047d600` | `488d542420` ; `4889f1` ; `e87b0d3200` | `lea rdx,[rsp+0x20]` ; `mov rcx,rsi` ; `call 0x14079e380` | — | **SEND** |
| 38 | `0x14047d605` | epilogue `ret` | — | — | early-return target of rows 7 and 8 |

**Concrete reading of the editable check**: with `client[0xb720] == 0` (our Hub) execution is
`0x14047d542 cmp byte [rcx+0xb720],1` -> `0x14047d549 jne 0x14047d59f` -> `0x14047d59f xor edx,edx`
-> `0x14047d5a1 lea rsi,[rcx+0x53d0]` -> `0x14047d5a8 test dl,dl` -> `0x14047d5aa je 0x14047d5d3`
-> builds `0xb2` and calls `0x14079e380`. `client[0xb720] == 1` with `kind == 1` (Hall) also
ends at `0x14047d5a1` with `dl == 0` (`0x14047d55d je 0x14047d5a1`) -> sends.
So this sender **cannot** be stopped by forcing "not editable".

### 1.3 The producer gate that actually stops `block_damage` in a Hall

`sub_14047d410` only sends when `client[0x10eb0] == 1`. The only writer of 1 to `0x10eb0` in the
whole image is:

```
$py -c "... find b'\xb0\x0e\x01\x00\x01\x00\x00\x00' ..."
mov dword [reg+0x10eb0],1 0x14032e773 0041c785b00e010001000000488b
```

i.e. `0x14032e773 41c785b00e010001000000  mov dword ptr [r13 + 0x10eb0], 1` in `sub_14032c3b0`
(also `0x14047d44d` zeroes it). The code leading there in `sub_14032c3b0`
(`_re/decompiled/zword/2301/fn_14032c3b0.c:1861-1874, 2357-2371`) is:

```
000000014032e512  4180bd9dfb000001         cmp      byte ptr [r13 + 0xfb9d], 1
000000014032e51a  7531                     jne      0x14032e54d
...
000000014032e54d  498b8d10b50000           mov      rcx, qword ptr [r13 + 0xb510]
000000014032e554  4883f9ff                 cmp      rcx, -1
000000014032e558  0f8470040000             je       0x14032e9ce
000000014032e55e  4883f901                 cmp      rcx, 1
000000014032e562  0f95c0                   setne    al
000000014032e565  41228520b70000           and      al, byte ptr [r13 + 0xb720]
000000014032e56c  3c01                     cmp      al, 1
000000014032e56e  0f855a040000             jne      0x14032e9ce
```

so the block-damage accumulation (and `0x10eb0 = 1`) requires **`kind != 1` AND `editable != 0`**.
In our Hub (`0xb510 == 1`, `0xb720 == 0`) the branch at `0x14032e56e` jumps to `0x14032e9ce`,
which is the block-motion timer path; `client[0x10eb0]` stays 0 and `sub_14047d410` returns at
`0x14047d45a`.

The second call path, `0x1403ce880` at `0x1403d15b2`, is the per-tick flush:

```
00000001403d1587  488b442440               mov      rax, qword ptr [rsp + 0x40]
00000001403d158c  80b8100f010001           cmp      byte ptr [rax + 0x10f10], 1
00000001403d1593  0f8564010000             jne      0x1403d16fd
00000001403d1599  488b742440               mov      rsi, qword ptr [rsp + 0x40]
00000001403d159e  f30f1086b4a00100         movss    xmm0, dword ptr [rsi + 0x1a0b4]
00000001403d15a6  0f2e860c0f0100           ucomiss  xmm0, dword ptr [rsi + 0x10f0c]
00000001403d15ad  7210                     jb       0x1403d15bf
00000001403d15af  4889f1                   mov      rcx, rsi
00000001403d15b2  e859be0a00               call     0x14047d410
```

It still hits the `0x10eb0 != 1` early return.

### 1.4 Live log evidence

Both dev-server logs from the arena session were grepped:

```
$f="C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\runtime\logs\server-20261230-160313-138.log"
Select-String -Path $f -Pattern 'C>S.*block_damage.*"hall"|C>S.*block_motion.*"hall"' | Group-Object { if($_.Line -match 'block_damage'){'damage'}else{'motion'} }
motion: 29
(no "damage" group; 0 hall block_damage lines)
```

The only `block_damage` C>S lines in that log are from the Home realm around 23:22, e.g.:

```
23:22:08.720 C>S 75: {"type":"block_damage","at":[1214,78,1241],"state":256,"amount":0.12729092}
23:22:09.770 C>S 75: {"type":"block_damage","at":[1213,78,1241],"state":256,"amount":0.10878616}
```

The first arena `block_motion Mine` lines (00:09:09) are:

```
00:09:09.319 C>S 92: {"type":"block_motion","realm":{"kind":"hall"},"at":[14,64,112],"state":256,"motion":"Mine"}
00:09:09.540 C>S 92: {"type":"block_motion","realm":{"kind":"hall"},"at":[14,64,112],"state":256,"motion":"Mine"}
```

The next log `server-20261231-010016-627.log` has 23 `C>S block_motion` lines and 0 `C>S block_damage` lines.
This agrees with the static conclusion: **the arena mining frames actually observed in the Hall are
`block_motion` "Mine"; `block_damage` is suppressed by the Hall-kind gate in `0x14032c3b0`.**

---

## 2. Q2 — the `block_motion` frame with motion "Mine"

### 2.1 Answer in one block

- **Sender/builder: `sub_14047d640`** (VA `0x14047d640..0x14047d78b`), called with `rcx = client`, `rdx = {x:u32, y:u32, z:u32}` (block position), `r8 = motion` (u64: low dword at `[rsp+0x7c]`, high word at `[rsp+0x80]`).
- **`0xb720` editable: NOT read at all.**
- **`0xb510` kind: YES** at `0x14047d683` (`kind == -1` returns; `kind == 1` skips the realm-key copy at `0x14047d69d..0x14047d6b5`).
- **`0x7d0`/`0xfb`/`0xbc0`/`0x355c`/`0x3558`: NOT read. `0xfdbc`/`0xfdbd`: NOT read.**
- Gates that actually stop the frame: `client[0x10f11] != 1`, `client[0xb728] != -1`, `client[0xb768] != -1`, `client[0x1a542] != 0`, `client[0xb510] == -1`.

### 2.2 Gate table of `sub_14047d640`

Raw disassembly with bytes: `_re/decompiled/zword/2301/block_motion_sender_14047d640.disasm.txt`
(pseudocode `_re/decompiled/zword/2301/block_motion_sender_14047d640.c`):

| # | address | bytes | instruction | client offset | branch / effect |
|---|---|---|---|---|---|
| 1 | `0x14047d64f` | `80b9110f010001` / `0f8520010000` | `cmp byte [rcx+0x10f11], 1` ; `jne 0x14047d77c` | `0x10f11` | **KILL** (epilogue) |
| 2 | `0x14047d65c` | `83b928b70000ff` / `0f8513010000` | `cmp dword [rcx+0xb728], -1` ; `jne 0x14047d77c` | `0xb728` | **KILL** |
| 3 | `0x14047d669` | `83b968b70000ff` / `0f8506010000` | `cmp dword [rcx+0xb768], -1` ; `jne 0x14047d77c` | `0xb768` | **KILL** |
| 4 | `0x14047d676` | `80b942a5010000` / `0f85f9000000` | `cmp byte [rcx+0x1a542], 0` ; `jne 0x14047d77c` | `0x1a542` | **KILL** |
| 5 | `0x14047d683` | `4c8bb110b50000` / `4983feff` / `0f84e8000000` | `mov r14,[rcx+0xb510]` ; `cmp r14,-1` ; `je 0x14047d77c` | `0xb510` | **KILL** if `kind == -1` |
| 6 | `0x14047d697` | `4183fe01` / `7423` | `cmp r14d, 1` ; `je 0x14047d6c0` | `0xb510` | kind 1 (Hall) skips the realm-key copy |
| 7 | `0x14047d69d..0x14047d6b5` | `488d8118b50000` ; `e8966d1802` | `lea rax,[rcx+0xb518]` ; `call 0x142604450` | `0xb518` | only for kind != 1 |
| 8 | `0x14047d6c5`/`c7`/`ca` | `8b1a`, `8b6a04`, `8b7a08` | read `rdx[0]`, `rdx[4]`, `rdx[8]` | payload | block position x/y/z |
| 9 | `0x14047d6cd` | `80b9e052000001` / `7541` | `cmp byte [rcx+0x52e0], 1` ; `jne 0x14047d717` | `0x52e0` | world wrap enable |
| 10 | `0x14047d6d6` | `448b89c4520000` / `41c1e104` / `0f84a5000000` | `mov r9d,[rcx+0x52c4]` ; `shl r9d,4` ; `je 0x14047d78c` (panic) | `0x52c4` | world size (`size << 4`); wraps x and z |
| 11 | `0x14047d721` | `e88afcfbff` | `call 0x14043d3b0(client+0x3a80)` | `0x3a80` | block/state hash -> u16 at `[rsp+0x82]` |
| 12 | `0x14047d768` | `48c7442448b3000000` | `mov qword [rsp+0x48], 0xb3` | — | message id `block_motion` |
| 13 | `0x14047d776` | `e8050c3200` | `call 0x14079e380(rcx+0x53d0, rsp+0x48)` | — | **SEND** |
| 14 | `0x14047d77c` | epilogue `ret` | — | — | early return target |

### 2.3 Where motion "Mine" (0) is passed

Call-site scan of all 14 direct callers of `0x14047d640` (capstone, from `.pdata` function start):

```
call 14032ea69 in func 14032c3b0:
      14032ea5e lea rdx, [rsp + 0x78]
      14032ea63 mov rcx, r13
      14032ea66 xor r8d, r8d
```

That is the only caller passing `r8 = 0`. Other callers pass `r8d = 1` (`0x1401295a0`), `2` (`0x14032fcf0` x3, `0x1403001c0`), `4` (`0x14031b390`, `0x1403a2df0`), `5` (`0x140127880` x2, `0x1402ef230`), `7` (`0x1402d2420` x2), or a computed value (`0x14028a620`, `0x1402ee020`).
The BlockMotion variant-name blob at `0x142e52178` starts `BlockMotionMineCrumbleBouncePokeKnockRattleLid...`, i.e. `Mine = 0`.

The call at `0x14032ea69` is in the `L_14032e9ce` block that both kinds reach
(`0x14032e56e jne 0x14032e9ce` from the kind/editable gate, and the fall-through after
block-damage handling):

```
000000014032e9ce  4180bd069b0100ff         cmp      byte ptr [r13 + 0x19b06], 0xff
000000014032e9d6  0f84320f0000             je       0x14032f90e
000000014032e9dc  f3450f1185f89a0100       movss    dword ptr [r13 + 0x19af8], xmm8
000000014032e9e5  410fb66e1c               movzx    ebp, byte ptr [r14 + 0x1c]
000000014032e9ea  4188ad069b0100           mov      byte ptr [r13 + 0x19b06], bpl
000000014032e9f1  f3410f58b5fc9a0100       addss    xmm6, dword ptr [r13 + 0x19afc]
000000014032e9fa  f3410f11b5fc9a0100       movss    dword ptr [r13 + 0x19afc], xmm6
000000014032ea03  0f2e35066a3a02           ucomiss  xmm6, dword ptr [rip + 0x23a6a06]
000000014032ea0a  7327                     jae      0x14032ea33
...
000000014032ea33  f20f1005e5693a02         movsd    xmm0, qword ptr [rip + 0x23a69e5]
000000014032ea3b  f2410f1185fc9a0100       movsd    qword ptr [r13 + 0x19afc], xmm0
...
000000014032ea66  4531c0                   xor      r8d, r8d
000000014032ea69  e8d2eb1400               call     0x14047d640
```

`[rip+0x23a6a06]` = `0x1426d5410` = `0.22f`; `[rip+0x23a69e5]` = `0x1426d5420` = `0.0`.
So every 0.22 s of held mining on the same block a `block_motion` `"Mine"` frame is emitted, for kind 1 too.

---

## 3. Q3 — the shot update target path, the picker, and the stores in `L_140382b17`

### 3.1 Disassembly of `L_140382b17` .. `L_140382bb6`

Raw dump: `_re/decompiled/zword/2301/target_path_1403826a1_140382cc9.disasm.txt`.
Zword pseudocode: `_re/decompiled/zword/2301/caller_14037d1a0.c` lines 4411-4479.

```
0000000140382b17  81bc2470050000ff000000   cmp      dword ptr [rsp + 0x570], 0xff
0000000140382b22  741b                     je       0x140382b3f
0000000140382b24  f30f1005844f3502         movss    xmm0, dword ptr [rip + 0x2354f84]   ; 0x1426d7ab0 = 0.05f
0000000140382b2c  f30f58842440050000       addss    xmm0, dword ptr [rsp + 0x540]
0000000140382b35  0f2e842400060000         ucomiss  xmm0, dword ptr [rsp + 0x600]
0000000140382b3d  7658                     jbe      0x140382b97
0000000140382b3f  80bc246006000000         cmp      byte ptr [rsp + 0x660], 0
0000000140382b47  7413                     je       0x140382b5c
0000000140382b49  f30f10842478060000       movss    xmm0, dword ptr [rsp + 0x678]
0000000140382b52  0f2e842400060000         ucomiss  xmm0, dword ptr [rsp + 0x600]
0000000140382b5a  763b                     jbe      0x140382b97
0000000140382b5c  488b8424f8050000         mov      rax, qword ptr [rsp + 0x5f8]
0000000140382b64  488b742450               mov      rsi, qword ptr [rsp + 0x50]
0000000140382b69  488d8ed0070000           lea      rcx, [rsi + 0x7d0]
0000000140382b70  48898c2488050000         mov      qword ptr [rsp + 0x588], rcx
0000000140382b78  48c786d007000001000000 mov      qword ptr [rsi + 0x7d0], 1
0000000140382b83  488986d8070000           mov      qword ptr [rsi + 0x7d8], rax
0000000140382b8a  48c786c00b000000000000 mov      qword ptr [rsi + 0xbc0], 0
0000000140382b95  eb1f                     jmp      0x140382bb6
0000000140382b97  488b742450               mov      rsi, qword ptr [rsp + 0x50]
0000000140382b9c  488d86d0070000           lea      rax, [rsi + 0x7d0]
0000000140382ba3  4889842488050000         mov      qword ptr [rsp + 0x588], rax
0000000140382bab  48c786d007000000000000 mov      qword ptr [rsi + 0x7d0], 0
0000000140382bb6  440f13b42410040000       movlps   qword ptr [rsp + 0x410], xmm14
```

### 3.2 What the stores really are

The loop just before this (`_re/decompiled/zword/2301/caller_14037d1a0.c:3873-3934`,
disassembly `0x140382951..0x140382b11`) iterates **mobs**:

- `client+0x4e0` count, `client+0x4d8` pointer, stride `0x360` (mob Vec; cited in
  `.opencode-findings/quiet-test-realm/client-clock-weather-mobs-2301.md:374,449` and
  `.opencode-findings/creative-home-clean/no-creatures.md:482`: "mob container / Vec | `client+0x4c0`; ptr `+0x4d8`, len `+0x4e0`"), calling `sub_140a8e540` and `sub_140a8c4c0` with `client+0x3a80` as the world.
- It keeps the nearest mob index in `rbp` and its distance in `xmm6`; stores
  `[rsp+0x600] = xmm6` (distance) and `[rsp+0x5f8] = rbp` (mob index) at
  `0x140382a83`..`0x140382a8c`:

```
0000000140382a83  f30f11b42400060000       movss    dword ptr [rsp + 0x600], xmm6
0000000140382a8c  4889ac24f8050000         mov      qword ptr [rsp + 0x5f8], rbp
0000000140382a9b  4889b424f0050000         mov      qword ptr [rsp + 0x5f0], rsi
```

- Then `L_140382b17` decides whether the mob is the nearest target:
  - `[rsp+0x570] == 0xff` or `[rsp+0x540] + 0.05f > mob distance` AND
    (`[rsp+0x660] == 0` or `[rsp+0x678] > mob distance`) -> take the mob target:
    `client[0x7d0] = 1`, `client[0x7d8] = mob index` (rax), `client[0xbc0] = 0`.
  - otherwise -> `client[0x7d0] = 0`.

So `client[0x7d8]` is the same field as `client[0xfb]` (`0xfb * 8 = 0x7d8`). Later code in the
same function confirms it is a mob index:

```
caller_14037d1a0.c:8800:    if (v1961 == 1 && v1964[0xfb] < v1964[0x9c]) {
caller_14037d1a0.c:8801:        if ((*(uint8_t*)(*(uint64_t*)(*(uint64_t*)(rsp - 0xa08) + 0x4d8) + v1964[0xfb] * 0x360 + 0x355) & 0x1e) == 0xe) {
```

(`v1964[0x9c]` = `client+0x4e0`, the mob count; `+0x4d8` the mob array; `+0x355` a mob field.)

The actual **block-look/block-target** fields are written earlier, in `0x1403826a1..0x140382951`:

```
0000000140382754  498d8940350000           lea      rcx, [r9 + 0x3540]          ; block record
000000014038275b  418b915c350000           mov      edx, dword ptr [r9 + 0x355c] ; previous block id
000000014038277f  f3410f109158350000       movss    xmm2, dword ptr [r9 + 0x3558] ; distance
00000001403827cd  f3410f119158350000       movss    dword ptr [r9 + 0x3558], xmm2
00000001403827d6  4589815c350000           mov      dword ptr [r9 + 0x355c], r8d
...
000000014038291e  488982c00b0000           mov      qword ptr [rdx + 0xbc0], rax  ; block hit flag (sub_140ab9ff0)
0000000140382925  48898ac80b0000           mov      qword ptr [rdx + 0xbc8], rcx  ; block hit record
```

(`0x1403826bf..0x14038287e` uses `sub_1400fbb50(client, ..., ray)` for the geometric look block; `0x14038288a..0x140382925` uses `sub_140ab9ff0(client+0x18910, ..., ray)` for the block-hit flag.)

### 3.3 Does the picker's PLAYER answer depend on those stores?

**No.** The picker `sub_14010aab0` is called at `0x140382cc9` with:

```
0000000140382c75  movlps   qword ptr [rsp + 0x180], xmm14
0000000140382c7e  movss    dword ptr [rsp + 0x188], xmm13
0000000140382c88  mov      eax, dword ptr [rsp + 0x88]
0000000140382c8f  mov      dword ptr [rsp + 0x418], eax
0000000140382c96  mov      rax, qword ptr [rsp + 0x80]
0000000140382c9e  mov      qword ptr [rsp + 0x410], rax
0000000140382cac  lea      rcx, [rsp + 0x1e0]     ; out
0000000140382cb4  lea      r8, [rsp + 0x410]      ; scan result
0000000140382cbc  lea      r9, [rsp + 0x180]      ; ray (xmm14,xmm13)
0000000140382cc4  mov      rdx, qword ptr [rsp + 0x50] ; client
0000000140382cc9  call     0x14010aab0
```

Every memory operand with a non-stack displacement in `sub_14010aab0` (capstone scan of
`0x14010aab0..0x14010ad1a`, pseudocode `_re/decompiled/zword/2301/target_picker_14010aab0.c`):

```
[rdx+0xfdbc] 0x14010aabe   [rdx+0xb258] x2   [rdx+0xaf44]   [rdx+0xaf38]
[rdx+0xb768]  [rdx+0xb728]  [rdx+0x1a542]  [rdx+0xb510] x2
[r15+0x19fb0]  [rdx+0x52e0]  [rdx+0x52c4]  [rdx+0x10038]  [rdx+0x10040]
```

None of `0x7d0`, `0x7d8`, `0xbc0`, `0x355c`, `0x3558` (or `0xb720`) is in that list. Its first
gates are (exact bytes):

```
000000014010aabe  80babcfd000001           cmp      byte ptr [rdx + 0xfdbc], 1
000000014010aac5  7574                     jne      0x14010ab3b      ; -> *rcx = -1
000000014010aac7  83ba58b20000ff           cmp      dword ptr [rdx + 0xb258], -1
000000014010aace  746b                     je       0x14010ab3b
000000014010aad0  80ba44af000001           cmp      byte ptr [rdx + 0xaf44], 1
000000014010aad7  750a                     jne      0x14010aae3
000000014010aad9  4883ba38af000000         cmp      qword ptr [rdx + 0xaf38], 0
000000014010aae1  7558                     jne      0x14010ab3b
000000014010aae3  83ba68b70000ff           cmp      dword ptr [rdx + 0xb768], -1
000000014010aaea  754f                     jne      0x14010ab3b
000000014010aaec  83ba28b70000ff           cmp      dword ptr [rdx + 0xb728], -1
000000014010aaf3  7546                     jne      0x14010ab3b
000000014010aaf5  80ba42a5010000           cmp      byte ptr [rdx + 0x1a542], 0
000000014010aafc  753d                     jne      0x14010ab3b
000000014010aafe  83ba10b50000ff           cmp      dword ptr [rdx + 0xb510], -1
000000014010ab05  7434                     je       0x14010ab3b
000000014010ab07  488db210b50000           lea      rsi, [rdx + 0xb510]
000000014010ab1d  e89e675201               call     0x1416312c0
000000014010ab25  84c0                     test     al, al
000000014010ab27  7512                     jne      0x14010ab3b
000000014010ab29  833e01                   cmp      dword ptr [rsi], 1       ; <- the other hook's Hall refusal (0x14010ab29)
000000014010ab2c  740d                     je       0x14010ab3b
000000014010ab31  4180bfb09f010000         cmp      byte ptr [r15 + 0x19fb0], 0
000000014010ab39  7416                     je       0x14010ab51
```

The scan setup `sub_140257790` (called at `0x140382bea`, pseudocode
`_re/decompiled/zword/2301/scan_setup_140257790.c`) reads the client offsets
`0x3c48, 0x3c50, 0x3c58, 0x3cf0, 0x3cf4, 0x3ef4, 0x3efc, 0x3f34` (capstone scan of
`0x140257790..0x140257f00`), then walks the record list at `client[0x3c48]` (stride `0x70`,
reading record fields `+0x28`, `+0x30`, `+0x6c`, `+0x70`), and its inputs are the ray at
`r9 = rsp+0x410` (`xmm14`/`xmm13`) and the point at `r8 = rsp+0x80`. It does not read
`0x7d0`/`0x7d8`/`0xbc0`/`0x355c`/`0x3558`/`0xb720`.
Its output is at `rsp+0x1e0`; the check right after the call is:

```
0000000140382bef  80bc24e001000000         cmp      byte ptr [rsp + 0x1e0], 0
0000000140382bf7  7411                     je       0x140382c26
0000000140382bf9  f30f108424f0010000       movss    xmm0, dword ptr [rsp + 0x1f0]
0000000140382c02  80be5c350000ff           cmp      byte ptr [rsi + 0x355c], 0xff
0000000140382c09  7411                     je       0x140382c37
0000000140382c0b  f30f108658350000         movss    xmm0, dword ptr [rsi + 0x3558]
0000000140382c16  f30f5805944e3502         addss    xmm0, dword ptr [rip + 0x2354e92]
0000000140382c1e  f30f2ec1                 ucomiss  xmm0, xmm1
0000000140382c24  7711                     ja       0x140382c37
0000000140382c26  b540                     mov      bpl, 1
0000000140382c29  48c78424d805000000000000 mov      qword ptr [rsp + 0x5d8], 0
0000000140382c35  eb3e                     jmp      0x140382c75
0000000140382c37  f30f118424ec050000       movss    dword ptr [rsp + 0x5ec], xmm0
0000000140382c40  488b8424e8010000         mov      rax, qword ptr [rsp + 0x1e8]
0000000140382c48  4889842490070000         mov      qword ptr [rsp + 0x790], rax
0000000140382c50  48c786c00b000000000000   mov      qword ptr [rsi + 0xbc0], 0
0000000140382c5b  48c786d007000000000000   mov      qword ptr [rsi + 0x7d0], 0
0000000140382c66  b801000000               mov      eax, 1
0000000140382c6b  48898424d8050000         mov      qword ptr [rsp + 0x5d8], rax
0000000140382c73  31ed                     xor      ebp, ebp
```

### 3.4 The post-picker block-distance rejection

After the picker returns, the result is accepted only if it is not farther than the block distances
computed before `L_140382b17` (pseudocode lines 3996-4061; disassembly `0x140382cce..0x140382d64`):

```
0000000140382ce2  48898424a8000000         mov      qword ptr [rsp + 0xa8], rax   ; picker answer
0000000140382cea  4883f8ff                 cmp      rax, -1
0000000140382cf7  0f8487000000             je       0x140382d84               ; picker none
0000000140382d0d  4c8bac24f0010000         mov      r13, qword ptr [rsp + 0x1f0]
0000000140382d15  f30f108c24f8010000       movss    xmm1, dword ptr [rsp + 0x1f8] ; picker distance
0000000140382d25  81bc2470050000ff000000   cmp      dword ptr [rsp + 0x570], 0xff
0000000140382d30  7416                     je       0x140382d48
0000000140382d32  f30f1005764d3502         movss    xmm0, dword ptr [rip + 0x2354d76]
0000000140382d3a  f30f58842440050000       addss    xmm0, dword ptr [rsp + 0x540]
0000000140382d43  0f2ec1                   ucomiss  xmm0, xmm1
0000000140382d46  761c                     jbe      0x140382d64
0000000140382d48  f30f10842478060000       movss    xmm0, dword ptr [rsp + 0x678]
0000000140382d51  0f2ec1                   ucomiss  xmm0, xmm1
0000000140382d54  0f96c0                   setbe    al
0000000140382d57  84842460060000           test     byte ptr [rsp + 0x660], al
0000000140382d5e  0f84080f0000             je       0x140383c6c
0000000140382d64  ...                               ; reject: free target, set [rsp+0xa8] = [rsp+0x5b0] = -1
```

So the player target is rejected when a block is nearer (`[rsp+0x660]` != 0 and
`[rsp+0x678] <= picker distance`, or `[rsp+0x570] != 0xff` and
`[rsp+0x540] + 0.05 <= picker distance`). These stack slots (`0x570`, `0x540`, `0x660`,
`0x678`, `0x600`, `0x5f0`, `0x5f8`) are filled in the block/mob look section
(`0x1403826a1..0x140382b11`), **not** by the stores in `L_140382b17`. Specifically the cached
block-look record is copied at `0x14037fab5..0x14037facf` (before the `0x1403826a1` target path):

```
000000014037fab5  f3410f108258350000       movss    xmm0, dword ptr [r10 + 0x3558]   ; client[0x3558]
000000014037fabe  f30f11842440050000       movss    dword ptr [rsp + 0x540], xmm0
000000014037fac7  410fb6825c350000         movzx    eax, byte ptr [r10 + 0x355c]    ; client[0x355c]
000000014037facf  89842470050000           mov      dword ptr [rsp + 0x570], eax
```

so `[rsp+0x540]` is `client[0x3558]` (previous block-look distance) and `[rsp+0x570]` is
`client[0x355c]` (previous block id). Zeroing/skipping the
`L_140382b17` stores therefore changes nothing about this distance test.

### 3.5 Literal answer: smallest hook that skips the `L_140382b17` stores

The stores and constant writes in `L_140382b17`:

| address | bytes | instruction |
|---|---|---|
| `0x140382b64` | `488b742450` | `mov rsi, qword ptr [rsp + 0x50]` (client) |
| `0x140382b69` | `488d8ed0070000` | `lea rcx, [rsi + 0x7d0]` |
| `0x140382b70` | `48898c2488050000` | `mov qword ptr [rsp + 0x588], rcx` (later code dereferences `[rsp+0x588]`) |
| **`0x140382b78`** | **`48c786d007000001000000`** | **`mov qword ptr [rsi + 0x7d0], 1`** |
| **`0x140382b83`** | **`488986d8070000`** | **`mov qword ptr [rsi + 0x7d8], rax`** |
| **`0x140382b8a`** | **`48c786c00b000000000000`** | **`mov qword ptr [rsi + 0xbc0], 0`** |
| `0x140382b95` | `eb1f` | `jmp 0x140382bb6` |

A hook that redirects `0x140382b17` (or `0x140382b5c`) to the stock no-target arm
`0x140382b97` inside the arena box will execute:

| address | bytes | instruction |
|---|---|---|
| `0x140382b97` | `488b742450` | `mov rsi, qword ptr [rsp + 0x50]` |
| `0x140382b9c` | `488d86d0070000` | `lea rax, [rsi + 0x7d0]` |
| `0x140382ba3` | `4889842488050000` | `mov qword ptr [rsp + 0x588], rax` |
| `0x140382bab` | `48c786d007000000000000` | `mov qword ptr [rsi + 0x7d0], 0` |
| `0x140382bb6` | `440f13b42410040000` | `movlps qword ptr [rsp + 0x410], xmm14` (rejoin) |

It is safe for the code that follows:
- `rsi` is reloaded from `[rsp+0x50]` (the client) by `0x140382b97`, and `[rsp+0x588]` is set
  to `client+0x7d0` by `0x140382ba3`; the later code reads `[rsp+0x588]`
  (`caller_14037d1a0.c:4689, 5024, 8529, 8612, 8631, 8787, 8826`).
- All other inputs to `0x140382bb6` are already on the stack or in XMM registers:
  `[rsp+0x570]`, `[rsp+0x540]`, `[rsp+0x600]`, `[rsp+0x660]`, `[rsp+0x678]`,
  `[rsp+0x5f0]`, `[rsp+0x5f8]`, `xmm14`, `xmm13`, `xmm7`, `xmm10`, `xmm9`. None of them is
  written by the `L_140382b17` stores.
- The `0x140382bb6` block calls `0x140257790` (`0x140382bea`) and then `0x14010aab0`
  (`0x140382cc9`) exactly as before, so the picker's player answer is kept.

The smallest hook that does this literally is e.g. `Jmp` at `0x140382b5c` (bytes
`488b8424f8050000`, 8 bytes) -> `0x140382b97` inside the Hall/arena box, original trampoline otherwise.
(`0x140382b17` is `81bc2470050000ff000000`, 11 bytes, and also works.)
**But this only drops the mob target** (and clears `0x7d0`); it does NOT drop the block target or
the mining frames, and it does not change the block-vs-player distance test at `0x140382d25`.

---

## 4. Q4 — `field_funcs <exe> b720 --uses 8` and the editable-byte readers on the mining/placing path

### 4.1 Raw helper output (all 51 functions)

```
b720  60 uses in 51 functions
  1402f2af0..1402fc7b7       3
        1402f3c9b  84 ef 62 00 00 80 be 20 b7 00 00 01 0f 85 e2
        1402fab3e  84 01 03 00 00 80 be 20 b7 00 00 01 0f 85 f4
        1402faeb5  00 00 ff 74 19 80 be 20 b7 00 00 00 74 10 48
  1401718b0..140171b45       2
        140171ac0  84 8a fe ff ff 80 be 20 b7 00 00 00 75 12 e9
        140171ace  e9 7c fe ff ff 80 be 20 b7 00 00 01 0f 85 6f
  14028a620..1402a151f       2
        140296605  48 8b 44 24 70 80 b8 20 b7 00 00 00 0f 85 30
        14029d04a  8b 44 24 70 0f b6 b8 20 b7 00 00 40 80 f7 01
  1402a29a0..1402a2bf3       2
        1402a2a97  84 10 01 00 00 80 b9 20 b7 00 00 00 0f 84 03
        1402a2b98  13 4c 89 f1 41 80 be 20 b7 00 00 01 89 da 0f
  1403ce880..1403fef17       2
        1403dfddd  44 24 40 44 0f b6 a8 20 b7 00 00 41 80 f5 01
        1403e670e  0f b6 4c 24 70 88 88 20 b7 00 00 89 a8 18 b7
  14042d6b0..14042daae       2
        14042d822  84 f0 01 00 00 80 be 20 b7 00 00 01 0f 84 c8
        14042da9a  84 78 ff ff ff 80 be 20 b7 00 00 01 0f 84 87
  14048ee00..14048f588       2
        14048ef66  84 af 04 00 00 80 be 20 b7 00 00 01 0f 85 a2
        14048f47c  84 b2 fe ff ff 80 be 20 b7 00 00 00 0f 84 a5
  14048fae0..1404901c9       2
        14048fbd1  84 88 04 00 00 80 be 20 b7 00 00 01 0f 85 7b
        1404900b3  84 c4 fe ff ff 80 be 20 b7 00 00 00 0f 84 b7
  140043060..1400434e1       1
        140043214  84 e3 fe ff ff 80 bf 20 b7 00 00 01 0f 85 d6
  14006ac20..14006bbb7       1
        14006b0d2  84 c5 fb ff ff 80 be 20 b7 00 00 00 0f 84 b8
  14006bbc0..14006cfd4       1
        14006bee9  84 b4 01 00 00 80 be 20 b7 00 00 00 0f 85 9a
  14006f680..14006f7fd       1
        14006f7e4  00 00 ff 74 0d 80 be 20 b7 00 00 01 0f 84 de
  1400eb9c0..1400ec016       1
        1400ebe4a  83 fb ff 74 6e 80 be 20 b7 00 00 00 74 65 48
  1400ee970..1400ef0a5       1
        1400eedfb  84 a7 00 00 00 80 be 20 b7 00 00 00 0f 84 9a
  1400f0f90..1400f1598       1
        1400f130f  83 ff ff 74 74 80 be 20 b7 00 00 00 74 6b 48
  1400f90e0..1400fba2b       1
        1400f9ab7  84 41 08 00 00 80 bb 20 b7 00 00 01 0f 84 dd
  1401027d0..140102941       1
        140102867  00 00 ff 74 c0 80 b9 20 b7 00 00 01 75 b7 48
  14015b0d0..14015c547       1
        14015c03a  84 16 ff ff ff 80 b8 20 b7 00 00 00 0f 84 09
  140192630..140193990       1
        1401938ef  84 1f f0 ff ff 80 bf 20 b7 00 00 01 0f 85 12
  1401bf2e0..1401bfa75       1
        1401bf5c3  84 bd 00 00 00 80 be 20 b7 00 00 00 0f 84 b0
  140225c00..140227485       1
        140226d88  83 f8 ff 74 60 80 bf 20 b7 00 00 01 75 57 48
  140228ea0..14022a11d       1
        1402291ae  5c 06 00 00 41 80 bd 20 b7 00 00 01 0f 85 4e
  1402469a0..140246f52       1
        140246f22  85 b8 fd ff ff 80 be 20 b7 00 00 00 0f 85 14
  140246f60..1402475a8       1
        140247575  84 50 ff ff ff 80 be 20 b7 00 00 01 0f 84 5b
  1402cac20..1402cdc9e       1
        1402cc470  84 69 03 00 00 80 be 20 b7 00 00 00 0f 84 5c
  1402d2700..1402eb2d5       1
        1402d5aea  00 00 ff 74 0d 80 be 20 b7 00 00 00 0f 85 25
  14030f390..140311b56       1
        1403112f4  85 b8 00 00 00 80 bf 20 b7 00 00 00 0f 84 ab
  140318930..1403199ff       1
        140319955  84 3f f8 ff ff 80 be 20 b7 00 00 01 0f 84 67
  14032c3b0..14032fce4       1
        14032e564  01 0f 95 c0 41 22 85 20 b7 00 00 3c 01 0f 85
  14032fcf0..140370528       1
        140351952  48 8b 44 24 48 80 b8 20 b7 00 00 01 0f 84 a9
  14037d1a0..14038d230       1
        140382689  00 00 ff 74 0d 80 ba 20 b7 00 00 00 0f 85 96
  1403addd0..1403ae42f       1
        1403adec9  84 2a 05 00 00 80 bf 20 b7 00 00 00 0f 84 1d
  1403b3710..1403b662e       1
        1403b54aa  b6 00 00 44 0f b6 a6 20 b7 00 00 48 8d 8c 24
  1403b9eb0..1403b9f95       1
        1403b9eeb  84 a2 00 00 00 80 b9 20 b7 00 00 00 0f 84 95
  1403ba270..1403ba574       1
        1403ba302  84 51 02 00 00 80 b9 20 b7 00 00 00 0f 84 44
  1403baa40..1403babed       1
        1403baa73  84 6d 01 00 00 80 b9 20 b7 00 00 00 0f 84 60
  1403bb0f0..1403bb842       1
        1403bb165  84 b1 06 00 00 80 be 20 b7 00 00 00 0f 84 a4
  14042dab0..14042dc54       1
        14042dc40  00 00 ff 74 89 80 be 20 b7 00 00 01 0f 84 92
  140448580..14044ed08       1
        14044e6a7  91 f7 ff ff 41 80 be 20 b7 00 00 01 0f 84 6e
  14045b550..14045b9ce       1
        14045b96b  00 00 ff 74 0d 80 be 20 b7 00 00 00 0f 85 f3
  14046a2b0..14046a6b9       1
        14046a608  84 a0 00 00 00 80 be 20 b7 00 00 00 0f 84 93
  14046c390..14046c54c       1
        14046c450  80b9 20 b7 00 00 01 75
  14046c6f0..14046cb45       1
        14046c817  00 00 ff 74 2e 80 ba 20 b7 00 00 01 75 25 80
  140474690..140475105       1
        140474a7b  83 fd ff 74 bd 80 be 20 b7 00 00 01 75 b4 49
  140475180..140475eba       1
        140475931  84 61 01 00 00 80 be 20 b7 00 00 01 0f 85 54
  1404765d0..1404768ca       1
        14047668a  84 e3 00 00 00 80 b9 20 b7 00 00 01 0f 85 d6
  14047d410..14047d634       1
        14047d540  00 00 ff 74 5d 80 b9 20 b7 00 00 01 75 54 48
  1404892e0..140489637       1
        1404893b0  00 00 ff 74 a8 80 ba 20 b7 00 00 01 75 9f 4c
  14048bae0..14048c166       1
        14048bbdb  84 5e 04 00 00 80 bf 20 b7 00 00 01 0f 85 51
  14048f940..14048fa0a  ...
```

(Note: the helper's byte window starts a few bytes before the matched displacement, so the address column
is not always the instruction address. I re-scanned with capstone from every `.pdata` function start to get
exact instruction addresses and bytes; the full 61-site list is in
`C:\Users\User\AppData\Local\Temp\opencode\blockprot\b720_sites.txt`. In that accurate scan:
51 functions, 61 memory accesses; `0x14007da20` is NOT a b720 reader despite the helper's row —
its bytes are `cmp qword [rdi+0x7d0],0` at `0x1400a87aa`/`0x1400a9e1a`, verified by hex dump.)

### 4.2 Sender graph (Zword `callers`, all verified)

```
0x14047d410 (block_damage sender)
  <- 0x14032c3b0 (call at 0x14032e76e, 0x14032f879)
       <- 0x14037d1a0 (call at 0x14038b96e)
            <- 0x1402d2700 (call at 0x1402d7d25)
                 <- 0x140377330 (main reader/update loop)
  <- 0x1403ce880 (call at 0x1403d15b2)
       <- 0x140377330 (call at 0x1403778e8)

0x14047d640 (block_motion sender) <- 14 direct callers:
  0x140127880, 0x1401295a0, 0x14028a620, 0x1402a6dc0, 0x1402d2420, 0x1402ee020,
  0x1402ef230, 0x1403001c0, 0x140311ee0, 0x140312010, 0x14031b390, 0x14032c3b0,
  0x14032fcf0, 0x1403a2df0
  Upward: 0x14032c3b0 <- 0x14037d1a0 <- 0x1402d2700; 0x14032fcf0 <- 0x1402d2700;
           0x14028a620 <- 0x140281e10 <- 0x140049bb0 <- 0x14007da20;
           0x14032fcf0 also calls 0x1401295a0, 0x1402d2420, 0x1403001c0, 0x140312010

0x140156690 (edit_blocks sender, ClientMessage id 0x1c=28)
  <- 0x1402be410 (call at 0x1402c2031)
       <- 0x140318930 (call at 0x140318dab)
            <- 0x14037c6f0 (call at 0x14037c93f)
                 <- 0x14038efb0 (call at 0x14039091e)
                      <- 0x14037d1a0 (call at 0x1403874b1 and 0x14038c611)
       <- 0x14032fcf0 (call at 0x14035a461, 0x140362d23)
       <- (further callers: 0x140144830, 0x140202820, 0x1402c4cb0, 0x1402ce680,
           0x1403001c0, 0x14030a9a0, 0x14031fab0, 0x140396330, 0x14042ebd0)
  <- 0x1403ce880 (call at 0x1403efbea)
```

### 4.3 Exact b720 sites in that graph, with bytes and branch targets

All from the capstone re-scan (disassemble each `.pdata` function, check memory operands
`[base+disp]` with `disp == 0xb720`; stack/rip bases excluded):

**(1) `0x14037d1a0` — shot update (the scan gate; already hooked)**
```
14038268b  80ba20b7000000           cmp      byte ptr [rdx + 0xb720], 0
140382692  0f8596feffff             jne      0x14038252e
```
- `editable != 0` -> `0x14038252e` (editable path, rejoins the target path at `0x1403826a1`).
  `editable == 0` -> falls to `0x140382698`/`0x14038269b` (the `je 0x14038259c` that
  `hub_arena_pvp.scan` hooks). This is the only b720 read in `0x14037d1a0`.

**(2) `0x14032c3b0` — block hit/mine tick (called at `0x14038b96e`)**
```
14032e55e  4883f901                 cmp      rcx, 1
14032e562  0f95c0                   setne    al
14032e565  41228520b70000           and      al, byte ptr [r13 + 0xb720]
14032e56c  3c01                     cmp      al, 1
14032e56e  0f855a040000             jne      0x14032e9ce
```
- `rcx = client[0xb510]` (loaded at `0x14032e54d` / `0x14032e536`).
- Requires `kind != 1 && editable != 0` to continue into the `block_damage` accumulation
  (`0x14032e574..0x14032f8xx`, calls `0x14047d410` at `0x14032e76e` / `0x14032f879`).
- Otherwise `jne 0x14032e9ce`, the `block_motion` timer path (`0x14032ea69` call with motion 0).
  In our Hall this branch is already taken; forcing "not editable" here changes nothing.

**(3) `0x14047d410` — `block_damage` sender**
```
14047d542  80b920b7000001           cmp      byte ptr [rcx + 0xb720], 1
14047d549  7554                     jne      0x14047d59f
```
- `editable != 1` -> `0x14047d59f` (`xor edx,edx`) -> `0x14047d5a1` -> `0x14047d5d3` send.
- `editable == 1` with kind 1 -> `0x14047d55d je 0x14047d5a1` -> send.
- Only gates `sub_1403fef20` for kind 2 + signature; **never stops the send**.

**(4) `0x14032fcf0` — world tick helper (called from `0x1402d2700` at `0x1402d77c6`)**
```
140351946  83be10b50000ff           cmp      dword ptr [rsi + 0xb510], -1
14035194d  7412                     je       0x140351961
14035194f  488b442448               mov      rax, qword ptr [rsp + 0x48]
140351954  80b820b7000001           cmp      byte ptr [rax + 0xb720], 1
14035195b  0f84a9f6ffff             je       0x14035100a
140351961  488b7c2448               mov      rdi, qword ptr [rsp + 0x48]
```
- `editable == 1` -> `0x14035100a` loops over the array at `client+0x1a20` (count
  `client+0x1a30`, stride `0xe8`) and rejoins at `0x140351961` (`0x14035105a je 0x140351961`).
- `editable == 0` -> straight to `0x140351961`. This is a side-effect loop, not a send gate;
  the function's later calls to `0x1402be410` (`0x14035a461`, `0x140362d23`) and to
  `0x14047d640` (`0x14034ed38`, `0x14034efbe`, `0x14034fb89`) are not gated by this branch.

**(5) `0x1402d2700` — main game tick (calls `0x14037d1a0` at `0x1402d7d25`)**
```
1402d5ae3  83be10b50000ff           cmp      dword ptr [rsi + 0xb510], -1
1402d5aea  740d                     je       0x1402d5af9
1402d5aec  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
1402d5af3  0f8525feffff             jne      0x1402d591e
1402d5af9  4c8bbc2480020000         mov      r15, qword ptr [rsp + 0x280]
```
- `editable != 0` -> `0x1402d591e` (skips freeing a scratch Vec at `[rsp+0x5c8]`/`[rsp+0x5c0]`);
  `editable == 0` -> frees it (`0x141ae8c70` at `0x1402d5b1f`) then continues at `0x1402d5b24`.
- Not a send gate; pseudocode `w1a55b_1402d2700.c:8364-8372`:
  `L_1402d5aec: if (v736[0xb720] != 0) goto L_1402d591e; ... sub_141ae8c70(...); goto L_1402d5b24;`.

**(6) `0x1403ce880` — message dispatcher / ClientMessage sender (called from `0x140377330`)**
```
1403dfddd  440fb6a820b70000         movzx    r13d, byte ptr [rax + 0xb720]
1403dfde5  4180f501                 xor      r13b, 1
1403dfde9  4584ed                   test     r13b, r13b
1403dfdec  0f85e3020000             jne      0x1403e00d5
...
1403e5727  4138842420b70000         cmp      byte ptr [r12 + 0xb720], al
1403e572f  7561                     jne      0x1403e5792
...
1403e6710  888820b70000             mov      byte ptr [rax + 0xb720], cl
```
- The first reads `client[0xb720]`, XORs 1 and branches (`editable == 1` -> `0x1403e00d5`);
  the second compares `client[0xb720]` with the server's `joined.editable` byte; the write at
  `0x1403e6710` stores the server's editable value into `client[0xb720]` (the only write of
  `0xb720` in the image). This is join/change bookkeeping, not a mining gate.
- `0x1403ce880` also calls `0x140156690` at `0x1403efbea` (edit_blocks builder), but that call
  is governed by the message being handled, not by the b720 read above.

**(7) `0x14028a620` — block interaction helper (calls `0x14047d640` at `0x14029c9ea`)**
```
1402965f9  83b810b50000ff           cmp      dword ptr [rax + 0xb510], -1
140296600  7412                     je       0x140296614
140296602  488b442470               mov      rax, qword ptr [rsp + 0x70]
140296607  80b820b7000000           cmp      byte ptr [rax + 0xb720], 0
14029660e  0f8530f7ffff             jne      0x140295d44
...
14029d04b  0fb6b820b70000           movzx    edi, byte ptr [rax + 0xb720]
14029d052  4080f701                 xor      dil, 1
...
14029cfdc  4084ff                   test     dil, dil
14029cfdf  0f85d086ffff             jne      0x1402956b5
14029cfe5  e900efffff               jmp      0x14029beea
```
- `editable != 0` -> `0x140295d44` at the first site;
  `editable == 1` -> `edi = 0` (xor 1) -> `0x14029cfdc` not taken -> `0x14029beea`; `editable == 0` -> `0x1402956b5`.
- Reached from `0x14007da20 -> 0x140049bb0 -> 0x140281e10`; its `0x14047d640` call passes a composite
  value (`0x14029c9ba lea rsi,[rcx+rax]; 0x14029c9be add rsi,6`), i.e. **not motion 0 "Mine"**.
  Not the mining path from the shot update.

**(8) `0x140318930` — block-edit helper (`0x140318930 -> 0x1402be410 -> 0x140156690`)**
```
14031994a  83be10b50000ff           cmp      dword ptr [rsi + 0xb510], -1
140319951  0f843ff8ffff             je       0x140319196
140319957  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
14031995e  0f8467f0ffff             je       0x1403189cb
140319964  e92df8ffff               jmp      0x140319196
```
- `kind != -1 && editable == 1` -> back into the body at `0x1403189cb`;
  `editable == 0` -> returns at `0x140319196`.
- The body can still be entered directly at `0x1403189cb` if `client[0xb258] == -1`
  (`0x1403189a7`/`0x1403189ae: je 0x1403189cb`) or if `client[0xaf44] == 1 && client[0xaf38] != 0`
  (`0x1403189b0..0x1403189c5`). In a normal Hall realm `0xb258 != -1`, so `editable == 0` blocks this path.
- Its call to `0x1402be410` is at `0x140318dab`; `0x1402be410` calls the edit_blocks sender
  `0x140156690` at `0x1402c2031`; `0x140156690` itself checks only
  `cmp dword ptr [rcx+0xf610],1` (`0x1401566a2`) and `cmp qword ptr [rcx+0x5280],0` (`0x1401566af`),
  not `0xb720`.

### 4.4 Bottom line for Q4

- Forcing **"not editable"** in these functions cannot stop the observed **`block_motion` "Mine"**
  frames: the sender `0x14047d640` and the `Mine` call at `0x14032ea69` do not read `0xb720` at all,
  and the one b720 gate on the mining tick (`0x14032e565`) is already false in a Hall (`kind == 1`
  makes `setne al` 0 regardless of editable).
- Forcing "not editable" cannot stop the `block_damage` sender either (`0x14047d542` only gates
  `sub_1403fef20`), but `block_damage` is already not produced in a Hall because of the same
  `kind != 1` term at `0x14032e55e`.
- For `edit_blocks`, the `0x140318930` site (`0x140319957`) is the one that cares about editable
  (returns at `0x140319196` when editable == 0); `0x140156690` has no editable check.
  `0x14032fcf0` and `0x1402d2700` b720 reads are side-effect/cleanup gates, not send gates.

---

## 5. Recommendation

**Hook `0x14038b931` in the shot update (one site), not the `L_140382b17` stores and not "not editable".**

- Site: `0x14038b92a 80b95c350000ff` (`cmp byte ptr [rcx + 0x355c], 0xff`),
  `0x14038b931 0f8400080000` (`je 0x14038c137`). Hook the 6-byte `je`.
- At that point `rcx` = client (`0x14038b925: mov rcx, qword ptr [rsp + 0x50]`).
- Rule: Hall (`client[0xb510] == 1`) and feet inside the arena box -> take the jump
  (`ACTION_SKIP` of the fall-through), else run the stock `je`.
- Effect: the taken target `0x14038c137` is the stock "no block under crosshair" cleanup
  (`client[0x19b06] = 0xff`, and `sub_140376e80` with the old block if it was not 0xff; identical to
  `0x14038b975`), and it bypasses `0x14038b96e call 0x14032c3b0` — the only producer of
  `block_motion` motion `Mine` (`0x14032ea66 xor r8d,r8d; 0x14032ea69 call 0x14047d640`).
- Why it cannot affect the player target:
  - `0x14038b905: cmp qword ptr [rsp + 0xa8], -1; 0x14038b90e: jne 0x14038b975` — when the picker
    returned a target, execution already leaves before `0x14038b931`.
  - The picker runs earlier at `0x140382cc9` and receives only the scan result and ray; it never
    reads `0x355c`/`0x7d0`/`0x7d8`/`0xbc0`.
  - `0x14038b931` is only reached when the picker returned `-1`, `client[0xbc0] == 0`, and
    `([rsp+0x5d8] | client[0x7d0]) == 0`.
- `block_damage` needs no additional hook in our Hall: the only setter of `client[0x10eb0] = 1` is
  `0x14032e773`, behind `0x14032e56e jne 0x14032e9ce` (`kind != 1 && editable != 0`), which a Hall
  (`kind == 1`) never passes.
- If you want a network-level belt-and-braces filter instead, hook `0x14047d640` (block_motion
  sender) and return early when `r8 == 0` (motion "Mine") and the block position is inside the arena;
  but that drops only the frame, not the local mining state.
- Do **not** use the `L_140382b17` store hook as the block-protection: it only clears the mob-target
  fields (`client[0x7d0]`/`[0x7d8]`) and leaves the post-picker block-distance test
  (`0x140382d25..0x140382d5e`) and the mining tick untouched.

**Server-side only is not sufficient for the UI/frames**: the client still sends the `block_motion`
"Mine" frames in the Hall (29 + 23 in the two logs); the server already ignores/rejects edits
(`The Hub is read-only here; use /edit.` at `00:19:38.918`), but the mining frames and client
crack animation continue unless the client hook above is installed.

---

## 6. Files produced under `_re/decompiled/zword/2301/`

- `block_damage_sender_14047d410.disasm.txt` — full disassembly with bytes of `0x14047d410..0x14047d634`.
- `block_motion_sender_14047d640.disasm.txt` — full disassembly with bytes of `0x14047d640..0x14047d790`.
- `target_path_1403826a1_140382cc9.disasm.txt` — disassembly with bytes of the shot-update target path.
- `scan_setup_140257790.c` — Zword `decompile 0x140257790 --text`.
- `fn_140318930.c` — Zword `decompile 0x140318930 --text`.
- `fn_1403fef20.c` — Zword `decompile 0x1403fef20 --text`.
- `fn_14028a620.c` — Zword `decompile 0x14028a620 --text`.
- `pick_14067cad0.c`, `pick_14075b260.c`, `pick_14075ace0.c` — Zword decompiles of the picker helpers.
- `clientmsg_ids.json` — ClientMessage id -> tag name table resolved from the serializer arms.
- Existing files used: `block_damage_sender_14047d410.c`, `block_motion_sender_14047d640.c`,
  `target_picker_14010aab0.c`, `caller_14037d1a0.c`, `fn_14032c3b0.c`, `fn_1402be410.txt`,
  `fn_14038efb0.txt`, `w1a55b_1402d2700.c`.

## 7. Unverified / gaps

- `unverified: whether `0x14032fcf0 -> 0x1402be410 -> 0x140156690` can emit `edit_blocks` in a Hall with editable == 0`;
  the only Hall `edit_blocks` in the logs is at `00:19:38.914` (position `[17,65,108]`, state `15179`)
  — contemporaneous with the player's fall-death and grave creation, not with the 00:09-00:11
  mining session, so this path was not proven to be a mining edit path.
- `unverified: the exact role of `sub_14028a620` / `0x14007da20 -> 0x140049bb0 -> 0x140281e10`
  (it calls the `0x14047d640` sender with a composite r8 value, not motion 0); it is listed for
  completeness of b720 readers reachable upward from `0x14047d640`.
- `unverified: live behaviour of the `0x14038b931` hook` — no game was started in this research;
  the recommendation is static.

---

## 8. Appendix A - complete accurate 0x140000000+0xb720 access list

Command (capstone over every .pdata function that contains the bytes `20 b7 00`; keeps only
memory operands [base+disp] with base not in {rsp, rbp, rip} and disp == 0xb720):

```
$code | & $py - | Out-File -Encoding utf8 "$env:TEMP\opencode\blockprot\b720_sites.txt"
```

Output (61 accesses in 51 functions):

```
total 61
FUNC 140043060..1400434e1
   140043216  80bf20b7000001           cmp      byte ptr [rdi + 0xb720], 1
FUNC 14006ac20..14006bbb7
   14006b0d4  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 14006bbc0..14006cfd4
   14006beeb  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 14006f680..14006f7fd
   14006f7e6  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 1400eb9c0..1400ec016
   1400ebe4c  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1400ee970..1400ef0a5
   1400eedfd  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1400f0f90..1400f1598
   1400f1311  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1400f90e0..1400fba2b
   1400f9ab9  80bb20b7000001           cmp      byte ptr [rbx + 0xb720], 1
FUNC 1401027d0..140102941
   140102869  80b920b7000001           cmp      byte ptr [rcx + 0xb720], 1
FUNC 14015b0d0..14015c547
   14015c03c  80b820b7000000           cmp      byte ptr [rax + 0xb720], 0
FUNC 1401718b0..140171b45
   140171ac2  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
   140171ad0  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 140192630..140193990
   1401938f1  80bf20b7000001           cmp      byte ptr [rdi + 0xb720], 1
FUNC 1401bf2e0..1401bfa75
   1401bf5c5  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 140225c00..140227485
   140226d8a  80bf20b7000001           cmp      byte ptr [rdi + 0xb720], 1
FUNC 140228ea0..14022a11d
   1402291af  4180bd20b7000001         cmp      byte ptr [r13 + 0xb720], 1
FUNC 1402469a0..140246f52
   140246f24  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 140246f60..1402475a8
   140247577  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 14028a620..1402a151f
   140296607  80b820b7000000           cmp      byte ptr [rax + 0xb720], 0
   14029d04b  0fb6b820b70000           movzx    edi, byte ptr [rax + 0xb720]
FUNC 1402a29a0..1402a2bf3
   1402a2a99  80b920b7000000           cmp      byte ptr [rcx + 0xb720], 0
   1402a2b99  4180be20b7000001         cmp      byte ptr [r14 + 0xb720], 1
FUNC 1402cac20..1402cdc9e
   1402cc472  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1402d2700..1402eb2d5
   1402d5aec  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1402f2af0..1402fc7b7
   1402f3c9d  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
   1402fab40  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
   1402faeb7  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 14030f390..140311b56
   1403112f6  80bf20b7000000           cmp      byte ptr [rdi + 0xb720], 0
FUNC 140318930..1403199ff
   140319957  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 14032c3b0..14032fce4
   14032e565  41228520b70000           and      al, byte ptr [r13 + 0xb720]
FUNC 14032fcf0..140370528
   140351954  80b820b7000001           cmp      byte ptr [rax + 0xb720], 1
FUNC 14037d1a0..14038d230
   14038268b  80ba20b7000000           cmp      byte ptr [rdx + 0xb720], 0
FUNC 1403addd0..1403ae42f
   1403adecb  80bf20b7000000           cmp      byte ptr [rdi + 0xb720], 0
FUNC 1403b3710..1403b662e
   1403b54aa  440fb6a620b70000         movzx    r12d, byte ptr [rsi + 0xb720]
FUNC 1403b9eb0..1403b9f95
   1403b9eed  80b920b7000000           cmp      byte ptr [rcx + 0xb720], 0
FUNC 1403ba270..1403ba574
   1403ba304  80b920b7000000           cmp      byte ptr [rcx + 0xb720], 0
FUNC 1403baa40..1403babed
   1403baa75  80b920b7000000           cmp      byte ptr [rcx + 0xb720], 0
FUNC 1403bb0f0..1403bb842
   1403bb167  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1403ce880..1403fef17
   1403dfddd  440fb6a820b70000         movzx    r13d, byte ptr [rax + 0xb720]
   1403e5727  4138842420b70000         cmp      byte ptr [r12 + 0xb720], al
   1403e6710  888820b70000             mov      byte ptr [rax + 0xb720], cl
FUNC 14042d6b0..14042daae
   14042d824  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
   14042da9c  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 14042dab0..14042dc54
   14042dc42  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 140448580..14044ed08
   14044e6a8  4180be20b7000001         cmp      byte ptr [r14 + 0xb720], 1
FUNC 14045b550..14045b9ce
   14045b96d  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 14046a2b0..14046a6b9
   14046a60a  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 14046c390..14046c54c
   14046c460  80b920b7000001           cmp      byte ptr [rcx + 0xb720], 1
FUNC 14046c6f0..14046cb45
   14046c817  80ba20b7000001           cmp      byte ptr [rdx + 0xb720], 1
FUNC 140474690..140475105
   140474a7d  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 140475180..140475eba
   140475933  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
FUNC 1404765d0..1404768ca
   14047668c  80b920b7000001           cmp      byte ptr [rcx + 0xb720], 1
FUNC 14047d410..14047d634
   14047d542  80b920b7000001           cmp      byte ptr [rcx + 0xb720], 1
FUNC 1404892e0..140489637
   1404893b2  80ba20b7000001           cmp      byte ptr [rdx + 0xb720], 1
FUNC 14048bae0..14048c166
   14048bbdb  80bf20b7000001           cmp      byte ptr [rdi + 0xb720], 1
FUNC 14048ee00..14048f588
   14048ef68  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
   14048f47e  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 14048f940..14048fae0
   14048fa0c  80b920b7000001           cmp      byte ptr [rcx + 0xb720], 1
FUNC 14048fae0..1404901c9
   14048fbd3  80be20b7000001           cmp      byte ptr [rsi + 0xb720], 1
   1404900b5  80be20b7000000           cmp      byte ptr [rsi + 0xb720], 0
FUNC 1416a2620..1416a50dc
   1416a2768  488b9e20b70000           mov      rbx, qword ptr [rsi + 0xb720]

```

Note on the `_re.field_funcs` helper: its printed address/bytes window is offset from the matching
instruction (e.g. the row printed as `14007da20..1400cdbdb / 1400a87aa` actually shows
`48 83 bf d0 07 00 00 00` = `cmp qword [rdi+0x7d0], 0`, no `0xb720`); a capstone hex dump at
`0x1400a8790` confirmed there is no `20 b7 00 00` in that function. The capstone list above is
the authoritative one for Q4.
the authoritative one for Q4.

## 9. Appendix B - exact commands for the produced files

```
# Zword pseudocode (writes under _re/decompiled/zword/2301/)
$z = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe'
$exe = 'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe'
$st = "$env:TEMP\opencode\zword\2301"
& $z decompile $exe 0x140257790 --store $st --text > _re\decompiled\zword\2301\scan_setup_140257790.c
& $z decompile $exe 0x140318930 --store $st --text > _re\decompiled\zword\2301\fn_140318930.c
& $z decompile $exe 0x1403fef20 --store $st --text > _re\decompiled\zword\2301\fn_1403fef20.c
& $z decompile $exe 0x14028a620 --store $st --text > _re\decompiled\zword\2301\fn_14028a620.c
& $z callers $exe 0x14047d410 --store $st
& $z callers $exe 0x14047d640 --store $st
& $z callers $exe 0x140156690 --store $st
& $z callers $exe 0x14032c3b0 --store $st
& $z callers $exe 0x14032fcf0 --store $st
# (0x14032fcf0 is too big for Zword: "stored graph exceeds load limits: it has 43337 instructions in 6600 blocks, and at most 65536 instructions in 4096 blocks are read here")

# disassembly with bytes (capstone CS_MODE_64, image base 0x140000000)
python ...  # see files:
#   _re\decompiled\zword\2301\block_damage_sender_14047d410.disasm.txt  (0x14047d410, 0x224 bytes)
#   _re\decompiled\zword\2301\block_motion_sender_14047d640.disasm.txt (0x14047d640, 0x150 bytes)
#   _re\decompiled\zword\2301\target_path_1403826a1_140382cc9.disasm.txt (0x1403826a1, 0x628 bytes)

# helper scans
python -m _re.xrefs_rip <exe> 0x142e5307e 0x142e4d090 0x142e53090 0x142e551e1
python -m _re.xrefs_rip <exe> 0x142e52758
python -m _re.field_funcs <exe> b720 --uses 8
python -m _re.field_funcs <exe> 7d0 --uses 1
python -m _re.field_funcs <exe> bc0 --uses 1
python -m _re.field_funcs <exe> 355c --uses 1
python -m _re.field_funcs <exe> 3558 --uses 1
python -m _re.field_funcs <exe> fdbc --uses 1
python -m _re.field_funcs <exe> fdbd --uses 1
python _re\disx_window.py <exe> 0x140382b00 208
```
