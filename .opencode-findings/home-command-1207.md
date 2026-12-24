# /home, /test, /tpa and /hall in Pebble build 2026121207

Target: installed client `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`
(40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
Method: read-only static analysis with Binary Ninja HLIL and PE/capstone disassembly of that exact
binary; no binary, save, account or server state was modified. All VAs below are for this 1207 build,
not for the older `Pebble.exe` in the repo root (which is build 2026121206).

## Executive summary

- `/home` is gated by exactly two client checks: **(a) the current realm key is a Home**
  (`RealmKey` discriminant `1`), or **(b) the inventory contains item id `0x1f4`** (500). If neither
  holds, the client prints `§cYou can't use /home here unless you have a magic mirror.` and returns.
  No server capability boolean is consulted on this path.
- `0x1f4` is the item id checked by the inventory counter while the same command text names the
  magic mirror; `magic_mirror` is the only mirror item in the catalogue
  (`docs/ITEMS.md:259`). **Inferred (high confidence): `0x1f4` = `magic_mirror`.**
- A server can therefore enable `/home` without touching the binary by (1) keeping the player in a
  Home realm, or (2) putting a `magic_mirror` stack into the player's inventory/progress. The
  `welcome.mirror` bool is a separate server flag and is not checked by the `/home` arm.
- `/test` is gated by `client+0x3790`. The only direct writer of that byte in `.text` is a handler
  arm for the 6-byte protocol tag `PBTEST` (readable constant `0x5042544553540004`). **Inferred:
  `PBTEST` = `test_realm_changing`.** The local emulator never sends that message, so its
  `operator` message does not unlock `/test`.
- `/tpa` is intercepted locally when the target name is not in the client roster, before any
  `teleport_request` is queued. The queue helper also requires the mirror flag/item.
- The 1207 client has no `/hall` command; `/hall` is a server-side chat command in the local
  emulator. The client-supported equivalent is `/dim hall`, and the wire equivalent is a
  `join` for realm `{"kind":"hall"}`.

## 1. `/home` - exact trigger condition

Chat dispatcher function, `Pebble.exe+0x1400685e0`. The `/home` arm (`0x140069d61`):

```
if (*(result_12 + 0x3bc8) == 1)
  result = sub_1402c1c80(result_12)
...
if (sub_14107cd10(&result_12[0x6d50], 0x1f4) == 0)
  sub_14021c670(result_14, &data_141f43877, 0x3b)
```

- `0x140069d61`: `cmp dword [rsi+0x3bc8], 1` (capstone).
- `0x141f43877` is the string `§cYou can't use /home here unless you have a magic mirror.`
  (length `0x3b` = 59, passed as the third HLIL argument).
- If the realm check fails and the item count returns 0, the function prints that string and returns
  (`goto label_140069a1b`); otherwise it calls `sub_1402c1c80` (the join-home action).
- `sub_1402c1c80` itself reads the current/home realm key and calls `sub_14029be80` (join realm);
  it performs no mirror check:
  `if (*(arg1 + 0x39c8) == 0xffffffff) return ... sub_14029be80(arg1, &var_28)`.

### 1.1 What `0x3bc8` is

`0x3bc8` is the current `Option<RealmKey>` used by the realm-join routine
(`sub_14029be80`, quote below), not a server boolean:

```
uint64_t result = *(arg1 + 0x3bc8)
if (result != -1 && result.d == 2 && *(arg1 + 0x3be0) u> 0xe)
```

The join routine treats discriminant `1` as "already in this realm"
(`if (rsi.d == 1) return 0`) and discriminant `2` as a keyed dimension/test realm, recognised by
the 15-byte prefix `.creative-test:`:

```
((0x3a747365742d6576 ^ *(rax_1 + 7)) | (0x766974616572632e ^ *rax_1)) == 0
```

`0x766974616572632e` = `.creative`, `0x3a747365742d6576` = `ve-test:`, i.e. `.creative-test:`.
The standalone string `creative-test:` also exists at `0x142218e09`.

Because the `/home` action builds *your home* key and the join routine returns early for
discriminant `1`, the /home arm's `0x3bc8 == 1` means "current realm is a Home realm". The exact
enum order is not printed anywhere, but this chain fixes `1 = Home`; `2 = dimension/test`.
**Confidence: high, not a formal proof.**

### 1.2 What `0x1f4` is

`sub_14107cd10(inventory, item_id)` counts matching item stacks. It initialises 0x24 slot records,
walks the inventory containers (including the type `0x109` container), and accumulates matches:

```
if (var_78.w == arg2)
  rax_2 = var_78:2.w
...
rdi_1 += zx.d(rax_2)
```

The `/home` arm calls it with `0x1f4` = 500. The only mirror-named item is `magic_mirror`
(`docs/ITEMS.md:259`: "`magic_mirror` - "Magic Mirror""). The item-name table in the binary contains
`magic_mirrorMagic Mirror` and the welcome/help text separately contains `Magic Mirror: /home`.
**Inference: `0x1f4` is the registration id of `magic_mirror`; the numeric registry order itself was
not recovered, so this is not independently proven.**

## 2. Legitimate server packet/config or safe local progress item

- **No server packet toggles the `/home` gate directly.** The arm checks realm kind and inventory
  only. `welcome.mirror` (`PROTOCOL.md:53`, and the Welcome field-name blob
  `versionplayerreconnecthome_seedhome_terrainmirror` at `0x141f64e48`) is a server bool, but it is
  not read in the `/home` arm. `docs/WORLD.md:351` classifies `mirror` as server-side; nothing in
  this analysis shows it granting `/home`.
- **Wire-only/server-side ways to satisfy the gate:**
  1. Join the player into a Home realm (`{"kind":"home","owner":"<player id>"}`, `PROTOCOL.md:182`);
     then `0x3bc8 == 1`.
  2. Deliver a `magic_mirror` stack in the player's inventory. Inventory is part of progress
     (`PROTOCOL.md:79`: progress includes `inventory`), so a server can seed it through the
     `progress` / `save_progress` pages, a shop grant, a chest, or a ground item. This is the
     "safe local progress item" route; it does not require any client patch.
- `/dim home` is also client-supported (`/dim homereturn Home`, string `0x141f38401`), but it is
  subject to the same realm/mirror logic if invoked through the same join path.

## 3. `/test` and the private creative realm

`/test` handler `sub_14014c860` (function `0x14014c860`). The owner gate is the first check:

```
if (*(arg1 + 0x3790) == 0)
  rdx_1 = &data_141f3f6b1[0x26]
  r8_1 = 0x3d
...
  sub_14021c670(arg1, rdx_1, r8_1)
  ... return
```

The message at `0x141f3f6d7` is `The private test realm is only available to the server owner.`
(0x3d = 61 bytes). The same `0x3790` byte gates the `Owner:` help line
(`if (result_57[0x3790] != 0) sub_14021c670(..., &data_141f4397a[0x13], 0x56)`).

### 3.1 What sets `0x3790`

A byte-pattern scan of `.text` for displacement `0x3790` found exactly one write:

```
0x1402acc44  mov rax, qword [rsp+0x70]
0x1402acc49  mov byte [rax+0x3790], 0x1
```

It is reached from:

```
0x1402a9cbe  mov rcx, 0x5042544553540004
0x1402a9cc8  cmp rax, rcx
0x1402a9ccb  je  0x1402acc44
```

`0x5042544553540004` read as bytes is `PBTEST` plus a u16 version `4`. **Inferred:
`PBTEST` is the dispatch tag for the server message `test_realm_changing`.** Supporting evidence:
the server tag table contains `test_realm_changing` (`0x142211135`), and no
`TestRealmChanging with N elements` metadata exists (only
`TestRealmRejected with 1 element`, `0x141f652d6`), so `test_realm_changing` is plausibly a unit
variant whose handler only flips a flag. **The tag-to-JSON-name mapping itself is not proven.**

### 3.2 Why the local session refuses `/test`

The local emulator sends `{"type":"operator","op":true}` on hello
(`_re/server.py` lines 352, 485, 665; also the source backup `_re/binaries/source-backup-.../server.py:204`).
It never sends `test_realm_changing`. Since `operator` is not the `0x3790` writer found above, the
owner gate stays closed even though the server calls the player an operator. There is no verified
server config field in the handshake that grants `0x3790`; the only identified wire path is the
`PBTEST`-tagged message. **Unverified: whether sending `{"type":"test_realm_changing"}` alone is
accepted by the 1207 client, or whether it must follow a `switch_test_realm` request.**

### 3.3 `switch_test_realm` / `test_realm_changing` schema

- Client tag table contains `switch_test_realm` (`PROTOCOL.md:229`; tag table `0x14220f948`).
- Server tag table contains `test_realm_changing` and `test_realm_rejected`
  (`PROTOCOL.md:260`; table `0x142211135`).
- Recovered metadata: `TestRealmRejected with 1 element` (`0x141f652d6`). No
  `SwitchTestRealm with N elements` or `TestRealmChanging with N elements` string was found, so
  **both are most likely unit variants**:
  `{"type":"switch_test_realm"}` and `{"type":"test_realm_changing"}`.
  `{"type":"test_realm_rejected", ...}` carries one field (name/type unverified).
- Realm key format: `{"kind":"hall"}`, `{"kind":"home","owner":"<player id>"}`
  (`PROTOCOL.md:182`, `_re/captures` examples). The test realm is the keyed dimension form whose
  key string begins `.creative-test:` (constant in `sub_14029be80`), i.e. a realm key of the
  `{"kind":<dimension>,"key":".creative-test:<...>"}` family. Exact field names for that variant
  were not recovered.

### 3.4 Does `/test` bypass the live-inventory whitelist and mirror gate?

- `/test` itself is not gated on the magic mirror; it is gated on `0x3790` and action-state fields.
- Inside the test realm the current `RealmKey` discriminant is `2`, so `/home` still takes the
  mirror-item branch unless the player carries `magic_mirror`.
- Strings `This item can't be created in a live world.` (blob `0x141f4509d`) and
  `Live creative inventory is unavailable right now.` (`0x141f450c8`) show the creative
  inventory has a live-world restriction. Whether the private test realm is exempt from that
  whitelist was **not verified**; it is the realm's apparent purpose, but no code path was
  decompiled to prove it.

## 4. `/tpa` interception

`/tpa` handler `sub_1400df810` and queue helper `sub_1400dfee0`.

- Mirror gate in the queue helper:

```
if (*(arg1 + 0x3bc0) == 0)
  arg2.w = 0x1f4
  rax_1 = sub_14107cd10(arg1 + 0x6d50, arg2.w)
if (*(arg1 + 0x3bc0) != 0 || rax_1 != 0)
  ... queue the request ...
return nullptr
```

  So the same mirror item (`0x1f4`) or the `0x3bc0` server flag is required.
- Target resolution in the handler walks two roster-like collections at `0x55a8/0x55b0` and
  `0x55c0/0x55c8`, comparing the target name case-insensitively
  (`r14_1[9] == arg3`, then `sub_140003120`). If the name is not present it prints
  `That friend is offline. Use /visit <friend> to enter their Home.`
  (blob `0x141f3c2e8` at offset `+0x100`) and no `teleport_request` is queued.
- Therefore `/tpa OfflineTest2` is intercepted locally because `OfflineTest2` is not in the roster
  the client received, not because of a session flag. **Wire-only fix: have the server include the
  target in `roster` (and keep `poses`/realm data consistent), and ensure the mirror flag/item is
  present.** The exact roster struct layout was not re-decompiled here; the local server currently
  sends a roster containing only the current player.

## 5. `/hall`

- The 1207 client contains no `/hall` command. `bn.strings("/hall")` returns only the source path
  `/hall_home.rs`; the command table has `/dim ... hall ...` instead:
  `/dim <random | seed number | legacy words | hub | hall | home>` and
  `/dim hallvisit the Hallway and its discovered worlds` (`0x141f37b47`, `0x141f38415`).
- `/hall` exists only as a server-side chat command in the local emulator test:
  `_re/test_hall.py:85-92` - "`/hall` opens a portal on the player and teleports them onto it";
  the server replies `portal_opened` + `portal_lead` for realm `{"kind":"hall"}`. The current
  local server instead tells the client `Use the world's Hallway menu or /dim hall to switch.`
  (`_re/server.py:487`).
- Network replacement: a `join` for the Hall realm
  `{"type":"join","realm":{"kind":"hall"}}` (the client itself sends this when it steps into a
  Hall portal; `_re/test_hall.py` does exactly that). A server can also emit
  `portal_opened`/`portal_lead` for a hall portal. Both are legitimate server messages; `/dim hall`
  is the client UI equivalent.

## 6. Uncertainty

| Claim | Status |
|---|---|
| `/home` gate = realm discriminant 1 OR inventory item `0x1f4` | verified from HLIL |
| `0x1f4` is `magic_mirror` | inferred (high); registry order not recovered |
| `0x3bc8` is `Option<RealmKey>`, `1` = Home | high confidence from join routine |
| `PBTEST` = `test_realm_changing` | inferred; tag name not independently mapped |
| Sending `test_realm_changing` unlocks `/test` | unverified |
| `switch_test_realm` / `test_realm_changing` are unit variants | inferred from missing field metadata |
| `welcome.mirror` affects `/tpa` or `/home` | unverified; `/home` does not read it |
| Test realm bypasses creative live-inventory whitelist | unverified |

No credentials, tokens, account files or private player progress were read or reproduced for this report.
