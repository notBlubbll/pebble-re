# `/test` command verification - Pebble build 2026121207

Target (READ ONLY): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`.
SHA256 recomputed in this pass: `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`, size 40,893,440 bytes - matches the requested hash.
Method: read-only static analysis of that exact binary - PE section mapping (`_re/peoff.py` logic), Capstone 5.0.7 disassembly of targeted VA ranges, RIP-relative `lea` scans and disp32 byte-pattern scans over `.text`, plus string reads. No Binary Ninja analysis was started, nothing was attached to, and no file, save or server state was modified. Prior findings files were re-read and are confirmed/corrected below. All VAs are for the 1207 build (the repo-root `Pebble.exe` is the older 2026121206 build).

## Executive summary

- `/test` **exists** as a client chat command. The chat dispatcher compares the exact 5-byte token `/test` and calls `sub_14014c860` (`0x14006900e`). The handler receives only the client-state pointer (`rcx`) - no argument string - so `/test` takes no arguments at the handler level.
- The handler's **first gate is the owner byte** `client+0x3790` (`0x14014c86c`). The only direct writer in `.text` remains `0x1402acc49 mov byte [rax+0x3790], 1`, reached from a comparison against the internal event marker `0x5042544553540004` (bytes `PBTEST` + u16 `4`). The marker-to-JSON-name mapping (`test_realm_changing`) is still **inferred, not proven**.
- The handler has **two behaviours after the owner gate**: if a realm-override/test object exists at `client+0x3788`, `/test` sets `0x3794 = 1` (leave request); otherwise it runs a 12-condition precondition list, sets `0x3791 = 1` and prints `Saving before switching realms…`. Failure of the preconditions prints `Finish the current action before using /test.`
- The realm switch is **local**: the leave path restores the previous realm object and prints `Local test scenario. /test returns to your previous server realm.` The enter path generates a local test scenario (`The test scenario could not be generated.` on failure). A separate **connected test realm** (server realm key prefix `.creative-test:`) exists and restricts other commands, but whether `/test` ever sends `switch_test_realm` is **UNKNOWN**.
- All three requested messages were found. Two offsets are confirmed exactly; the third is corrected: `Use /test to leave before entering a world portal` starts at file offset `0x1f40fe3` (VA `0x141f433e3`), not `0x1f40fe7` (which points 4 bytes into the string).

## 1. Existence and syntax (verified)

Chat dispatcher (function starting `0x1400685e0`). The `/test` arm is a length-5 exact match:

```
0x140068f13  cmp rbx, 5
0x140068f17  jne 0x140068f2f
0x140068f19  mov eax, 0x7365742f        ; "/tes"
0x140068f1e  xor eax, dword ptr [rdi]
0x140068f20  movzx ecx, byte ptr [rdi + 4]
0x140068f24  xor ecx, 0x74              ; 't'
0x140068f27  or ecx, eax
0x140068f29  je 0x140069009
...
0x140069009  mov rcx, qword ptr [rsp + 0x38]
0x14006900e  call 0x14014c860
```

- The token must be exactly `/test` (5 bytes, `0x7365742f` = `/tes`, `0x74` = `t`). A longer input does not take this arm.
- Only `rcx` (the state pointer) is passed to the handler; there is no argument pointer, so `/test` has no argument syntax.
- This arm is dispatched **before** the generic command path's `0xee10`/connection checks at `0x140068f2f`, so `/test` itself is not blocked by those checks (the handler performs its own state checks, section 2).

## 2. Handler control flow - `sub_14014c860` (verified)

### 2.1 Owner gate and leave/enter split

```
0x14014c86c  cmp byte ptr [rcx + 0x3790], 0
0x14014c873  je 0x14014c88b
0x14014c875  cmp qword ptr [rsi + 0x3788], 0
0x14014c87d  je 0x14014c89d
0x14014c87f  mov byte ptr [rsi + 0x3794], 1
0x14014c886  jmp 0x14014c9cc
```

- `0x14014c86c`: owner byte check. If `0x3790 == 0` -> `0x14014c88b` prints `The private test realm is only available to the server owner.` (`0x141f3f6d7`, length `0x3d`) and returns.
- If `0x3790 != 0` and `client+0x3788 != 0` (a test/realm override object exists) -> `/test` sets `0x3794 = 1` and returns. This is the **leave request** path.
- If `0x3790 != 0` and `0x3788 == 0` -> enter path (`0x14014c89d`).

### 2.2 Enter path setup

```
0x14014c8bc  mov qword ptr [r14], 0xffffffffffffffff   ; r14 = rsi+0x3768, realm key Option -> None
0x14014c8ee  mov qword ptr [rsi + 0x2780], 2
0x14014c8f9  mov byte ptr [rsi + 0x3795], 2
```

### 2.3 Enter preconditions (all branches to the failure toast at `0x14014c995`)

| address | check |
|---|---|
| `0x14014c900` | `cmp byte ptr [rsi + 0xee10], 1` |
| `0x14014c90d` | `cmp byte ptr [rsi + 0xe6e2], 0` |
| `0x14014c916` | `cmp dword ptr [rsi + 0x3bc8], -1` (must be joined realm) |
| `0x14014c91f` | `cmp byte ptr [rsi + 0x3791], 0` |
| `0x14014c928` | `cmp byte ptr [rsi + 0x3793], 0` |
| `0x14014c931` | `cmp byte ptr [rsi + 0x275b], 0` (must be non-zero) |
| `0x14014c93a` | `[rsi+0x3cc0]` low dword `== -1` |
| `0x14014c946` | `[rsi+0x3c80]` low dword `== -1` |
| `0x14014c952` | `[rsi+0x3ca0]` low dword `== -1` |
| `0x14014c95e` | `[rsi+0x16a8]` low dword `== 2` |
| `0x14014c96a` | `[rsi+0x1720]` low dword `== 2` |
| `0x14014c976` | `cmp byte ptr [rsi + 0x6068], 0xff` |

Success / failure:

```
0x14014c97f  mov byte ptr [rsi + 0x3791], 1
0x14014c986  lea rdx, [rip + 0x1df2d87]     ; 0x141f3f714 "Saving before switching realms…"
0x14014c98d  mov r8d, 0x21
0x14014c993  jmp 0x14014c9a2
0x14014c995  lea rdx, [rip + 0x1df2d99]     ; 0x141f3f735 "Finish the current action before using /test."
0x14014c99c  mov r8d, 0x2d
0x14014c9a2  mov rcx, rsi
0x14014c9a5  call 0x14021c670               ; toast
```

Both arms then set the recent-notification timer (`0x14014c9b6-0x14014c9c4`, entry stride `0xb8`, float `0x41a00000` = 20.0 at `-8`).

## 3. Owner gate `client+0x3790` and the PBTEST event consumer (verified; mapping still inferred)

A disp32 byte-pattern scan of `.text` for `0x3790` produced 4 hits; 3 decode as real accesses and 1 is a false positive:

```
0x140069999  cmp byte ptr [rcx + 0x3790], 0     ; /help "Owner:" line
0x14014c86c  cmp byte ptr [rcx + 0x3790], 0     ; /test gate
0x1402acc49  mov byte ptr [rax + 0x3790], 1     ; only writer
```

The help line is printed only when the byte is non-zero:

```
0x140069999  cmp byte ptr [rcx + 0x3790], 0
0x1400699a0  je 0x1400699db
0x1400699a2  lea rdx, [rip + 0x1ed9fe4]        ; 0x141f4398d
0x1400699a9  mov r8d, 0x56
0x1400699af  call 0x14021c670
```

The writer is reached from the event-dispatch compare chain:

```
0x1402a9cbe  movabs rcx, 0x5042544553540004    ; bytes 04 00 'PBTEST'
0x1402a9cc8  cmp rax, rcx
0x1402a9ccb  je 0x1402acc44
0x1402acc44  mov rax, qword ptr [rsp + 0x70]
0x1402acc49  mov byte ptr [rax + 0x3790], 1
```

The adjacent marker `0x5042544945520004` (`PBTIER` + 4) is compared right after at `0x1402a9cd1`.

Status: the byte and its single writer are proven. That `PBTEST.4` is produced by the server message `test_realm_changing` is **inferred only** (tag-to-JSON-name mapping never recovered), consistent with prior research:

> `.opencode-findings/owner-identity-gates.md:11-12` - "`client+0x3790` is a single byte that gates `/test` and the `Owner:` help line. It is **not** compared against a username, player GUID, account id or server-owner id anywhere."

> `.opencode-findings/home-command-1207.md:147-149` - "`0x5042544553540004` read as bytes is `PBTEST` plus a u16 version `4`. **Inferred: `PBTEST` is the dispatch tag for the server message `test_realm_changing`.**"

## 4. Tick integration and observable effects (verified)

### 4.1 Leave path

The client tick consumes `0x3794`:

```
0x1402b06af  cmp qword ptr [r14 + 0x3788], 0
0x1402b06b7  je 0x1402b06dc
0x1402b06b9  cmp byte ptr [r14 + 0x3794], 0
0x1402b06c1  je 0x1402b08db
0x1402b06c7  mov rcx, r14
0x1402b06ca  call 0x14014e7a0
0x1402b06cf  mov rcx, r14
0x1402b06d2  call 0x14014c860
```

`0x14014e7a0` tears the test-realm state down: it clears `0x3788` (`0x14014e7c3 mov qword ptr [rcx + 0x3788], 0`), copies/saves the realm state, and at `0x14014d5a8` restores the previous realm object:

```
0x14014d5a8  mov qword ptr [r14 + 0x3788], r15
0x14014d5af  lea rdx, [rip + 0x1df21f2]        ; 0x141f3f7a8
0x14014d5b6  mov r8d, 0x41
0x14014d5bf  call 0x14021c670
```

The printed text is `Local test scenario. /test returns to your previous server realm.` - direct evidence that the test scenario is **client-local** and the previous realm was a **server** realm.

### 4.2 Enter path

When a test realm is active and no leave was requested, the tick calls the scenario setup routine:

```
0x1402b08db  mov rcx, r14
0x1402b08de  call 0x14014ca20
```

`0x14014ca20` checks the realm key at `0x3768` and prints on failure:

```
0x14014ca98  lea rdx, [rip + 0x1df2cc3]        ; 0x141f3f762
0x14014ca9f  mov r8d, 0x29
0x14014caa8  call 0x14021c670
```

Text: `The test scenario could not be generated.` (`0x141f3f762`, length `0x29`).

Immediately after, the tick builds and sends a 0x48-tagged message:

```
0x1402b092c  movabs rax, 0x4649585455524501
0x1402b0936  mov qword ptr [rsp + 0x8e8], rax
0x1402b093e  mov qword ptr [rsp + 0x8e0], 0x48
0x1402b095a  call 0x1411a1a70
```

The payload qword bytes are `01 45 52 55 54 58 49 46` - `0x01` followed by `FIXTURE` reversed. The message identity (variant `0x48`) and whether it is the `switch_test_realm` wire message are **UNKNOWN**.

### 4.3 Flag summary

- `0x3791`: written `1` at `0x14014c97f`; blocks realm joins (`0x14029be8a cmp byte ptr [rcx + 0x3791], 0` ... `jne 0x14029bf42`), blocks the live-creative give (`0x1402f2dd1`), and gates other actions (`0x140307a4e test byte ptr [rdi + 0x3791], 1`).
- `0x3794`: exactly one direct writer (`0x14014c87f`) and one reader (`0x1402b06b9`) were found. No direct clear was located in `.text`; whether teardown clears it through a wide struct copy is **UNKNOWN**.
- `0x3795`: small state enum (writers seen: `0x14014c8f9 = 2`, `0x14014cbfc = 2`, `0x14014ccab = 2 if 1`, `0x14014cd03 = 0`); exact meaning **UNKNOWN**.
- `0x2780`: set to `2` at `0x14014c8ee`; exact enum meaning **UNKNOWN**.

## 5. Messages - exact addresses (verified)

File offset -> VA conversion in `.rdata` is `VA = 0x140000000 + file_offset + 0x2400` (verified via `peoff` section mapping).

| text | file offset | VA | length | referenced from |
|---|---|---|---|---|
| `Owner: /test switches between your private creative test world and your current realm.` | `0x1f4158d` | `0x141f4398d` | `0x56` | `0x1400699a2` (help, gated by `0x3790`) |
| `Leave the private test realm with /test first.` | `0x1f42d7c` | `0x141f4517c` | `0x2e` | `0x140069d42` |
| `Use /test to leave before entering a world portal` | **`0x1f40fe3`** | `0x141f433e3` | `0x31` | `0x14028ea4c`, `0x14028ea75` |
| `The private test realm is only available to the server owner.` | `0x1f3d2d7` | `0x141f3f6d7` | `0x3d` | `0x14014c88b` |
| `Saving before switching realms…` | - | `0x141f3f714` | `0x21` | `0x14014c986` |
| `Finish the current action before using /test.` | - | `0x141f3f735` | `0x2d` | `0x14014c995` |
| `The test scenario could not be generated.` | - | `0x141f3f762` | `0x29` | `0x14014ca98` |
| `Local test scenario. /test returns to your previous server realm.` | - | `0x141f3f7a8` | `0x41` | `0x14014d5af` |
| `Could not save the private test realm before starting the scenario. Try again.` | - | `0x141f3f7e9` | - | `0x14032fbe8` (role unverified) |
| `That command is unavailable in the connected test realm. /test returns you to your previous realm.` | - | `0x141f439e3` | `0x62` | `0x140069478` |

**Correction to the task brief:** at `0x1f40fe7` the bytes are `/test to leave before entering a world portal`; the string starts 4 bytes earlier at `0x1f40fe3` (`Use /test ...`), which is the address both `lea` sites reference.

## 6. Command restrictions inside test realms (partially decoded)

- In a test-realm state, a 3-char command chain allows `/gm` and `/tp` and otherwise prints `Leave the private test realm with /test first.`:

```
0x140069d12  movzx eax, word ptr [rdi]
0x140069d15  xor eax, 0x672f            ; "/g"
0x140069d1e  xor ecx, 0x6d              ; "m"
...
0x140069d2a  movzx eax, word ptr [rdi]
0x140069d2d  xor eax, 0x742f            ; "/t"
0x140069d36  xor ecx, 0x70              ; "p"
...
0x140069d42  lea rdx, [rip + 0x1edb433] ; 0x141f4517c
0x140069d49  mov r8d, 0x2e
```

  A 9-char chain (`/gamemode`, `/teleport`) is handled at `0x140069354-0x14006939a`.
- `That command is unavailable in the connected test realm. /test returns you to your previous realm.` is printed at `0x140069478`, reached from a permission lookup (`0x1400693e6 call 0x1411e3780`, mask `0x1400693f0 and al, 0x38`). The exact allowlist and the state byte that selects this branch are **not fully decoded**.
- `/test` itself is dispatched earlier (`0x140068f13-0x140069013`), so it remains available inside both kinds of test realm.

## 7. Local vs multiplayer routing

- **Local (verified):** `/test` builds a client-local test scenario and restores the previous server realm on leave (`Local test scenario. /test returns to your previous server realm.`, `0x141f3f7a8`). The scenario object is `client+0x3788`; the save/swap machinery is at `0x14014d4e0-0x14014d5d0`.
- **Connected test realm (verified to exist):** the join routine recognises the realm-key prefix `.creative-test:` (`0x14029bebf-0x14029bed7` XOR constants; also `.opencode-findings/home-command-1207.md:62-71`, quote: "discriminant `2` as a keyed dimension/test realm, recognised by the 15-byte prefix `.creative-test:`"). `docs/WORLD.md:354` classifies test realms as server state: "| `editable` flag, test realms, mirror | server | ... `switch_test_realm` / `test_realm_changing` messages (`PROTOCOL.md:99`, `:130`) |".
- **Wire tags (verified present):** `switch_test_realm` tag string at file offset `0x220d548` (client tag table region `0x14220f948` per `home-command-1207.md:166`), `test_realm_changing` at `0x220ed35`, `test_realm_rejected` at `0x220ed48`.
- **Routing of `/test` itself:** the verified path is local. Whether the `0x48`-tagged `FIXTURE` message sent at `0x1402b095a` is `switch_test_realm`, and whether a connected session ever routes `/test` through the server, is **UNKNOWN**.
- **Unlocking in multiplayer:** only the `PBTEST.4` event consumer writes the owner byte (`0x1402acc49`); no username, player id or handshake field was found to influence it.

## 8. Prior research status

| prior claim | status |
|---|---|
| `/test` gated by `client+0x3790`, message `The private test realm is only available to the server owner.` (`.opencode-findings/owner-identity-gates.md:44-45`: "The message is `The private test realm is only available to the server owner.` (`0x141f3f6d7`, length `0x3d`). No name or id is read before this branch.") | **confirmed** against 1207 |
| only writer `0x1402acc49` from `PBTEST.4` (`.opencode-findings/owner-identity-gates.md:31-33`) | **confirmed** |
| `/test` handler "first checks the owner byte, then a long precondition list, then sets the test flag" (`.opencode-findings/creative-middle-click-server-options.md:157-158`) | **confirmed and extended**: 12 preconditions, plus the leave branch via `0x3788`/`0x3794` |
| test realm does not bypass the creative whitelist (`.opencode-findings/creative-middle-click-server-options.md:25-27`: "`/test` sets `0x3791 = 1` (`0x14014c97f`), and the creative gate requires `0x3791 == 0`") | **confirmed** |
| `0x3791`/`0x3793` meanings (`.opencode-findings/creative-middle-click-server-options.md:137-138`) | confirmed as gates; exact meanings still unknown |
| `Leave the private test realm with /test first.` at `Pebble.exe:0x141f45076` (`.opencode-findings/live-creative-1207.md:32`) | **corrected**: actual VA is `0x141f4517c` (file offset `0x1f42d7c`, length `0x2e`); `0x141f45076` is `Couldn't request that stack. Try again.` |
| `PBTEST` = `test_realm_changing` (`.opencode-findings/home-command-1207-addendum.md:42-44`: "Inferred, NOT verified: `PBTEST` is the dispatch tag for `test_realm_changing`") | **still unverified**; unchanged |
| `/test` requires the owner gate but no server config grants it (`.opencode-findings/home-command-1207.md:154-162`) | **confirmed**; the local `operator` message does not write `0x3790` |

## 9. Remaining unknowns

1. `PBTEST.4` -> `test_realm_changing`: unmapped. Resolve by capturing the official server's `test_realm_changing` and observing whether `0x3790` flips.
2. Whether `test_realm_changing` alone unlocks `/test`, or must follow a `switch_test_realm` request. Resolve in a disposable local session.
3. Identity of the `0x48`-tagged `FIXTURE` message sent at `0x1402b095a` (possibly `switch_test_realm`). Resolve by mapping the client tag enum to discriminants or by capture.
4. Whether `0x3794` is ever cleared (only one direct writer found). Resolve dynamically by entering and leaving a test scenario twice.
5. Exact meanings of `0x3795`, `0x2780`, `0x3788` object type, and the realm state copied at `0x14014d536`.
6. Exact permission allowlist of the connected test realm (`0x1411e3780` result mask `0x38`).
7. Whether the official server can move a player into a connected `.creative-test:` realm without the client's local scenario.

No player data, credentials or private captures were read for this report.
