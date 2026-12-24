# Ground-item client trace, Pebble 2026121207

Scope: static Binary Ninja analysis of the installed 1207 client only. No client, server or proxy was started or attached; one isolated BN headless server was used and stopped. No state was changed.

Target identity (verified): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`, 40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`; `%APPDATA%\Pebble\updates\2026121207\.ready` contains `2026121207` and `%APPDATA%\Pebble\startup.txt` says `[  0.00s] Pebble 0.1.0 build 2026121207 on windows x86_64`. The repo copy is a different build and was not used for this trace:

`_re/FINDINGS.md:6-7`
```
The current `Pebble.exe`, copied from installed build `2026121206`, has SHA256
`7749E10C25CD3F271E0388AF6E32D9B91C95DB97CBBCF4F077E4B72F370A7DCA`.
```

## Executive summary

The 1207 wire schema for ground items is confirmed: `ground_dropped` carries only `realm,id,seq`; `ground_taken` carries `realm,request,id,stack,seq` (a second 6-field variant adding `carried` also exists and is not yet attributed). The inventory-apply path is `sub_1400cf880` (`0x1400cf880`), which moves a stack from a world container slot into the player inventory, rejects with "This world is full. The item is still on the shelf." / "Make room in your inventory first.", and is called from the giant update function `sub_14025aac0` at `0x140264abe`. Saved cauldron drops (`SavedDrop`/`SavedDrops`, including `InTransit`) are serde-persisted 64-byte records. Whether a `ground_dropped` ack commits an inventory removal, how `ground_taken.request` is correlated with a pending take, what `lost:true` does, and how saved in-transit drops are reconciled after crash/reconnect were **not** resolved by static analysis in this pass; they remain unverified.

## Facts (static, verified)

### 1. Server tag indices, 1207

`ServerMessage` tag records are 16-byte `[str_ptr, str_len]` pairs at `0x142211400`. Decoded records:

- index 110 at `0x142211ae0`: `0x1422112e4`, len `0xb` -> `ground_news`
- index 111 at `0x142211af0`: `0x1422112ef`, len `0xe` -> `ground_dropped`
- index 112 at `0x142211b00`: `0x1422112fd`, len `0xc` -> `ground_taken`

Verbatim string at those addresses (BN `/strings`):
```
0x1422112ef  'ground_droppedground_takenhung_pictureshung_picture_changedhung_picture_rejectedrealm_propsrealm_prop_changedvehiclesvehicle_newsvehicle_placedvehicle_ridevehicle_movedvehicl'
0x1422112fd  'ground_takenhung_pictureshung_picture_changedhung_picture_rejectedrealm_propsrealm_prop_changedvehiclesvehicle_newsvehicle_placedvehicle_ridevehicle_movedvehicl'
```

The tag matcher `sub_14112f6e0` returns the same index (`_re/decompiled/sub_14112f6e0__141130968.c:323-326`):
```
            if (((zx.q(*(arg2 + 8)) ^ 0x6e656b61) | (0x745f646e756f7267 ^ *arg2)) == 0)
                arg1[1] = 0x70
                *arg1 = 0
                return arg1
```
and `ground_dropped` -> `0x6f` (`_re/decompiled/sub_14112f6e0__141130968.c:468-471`):
```
            if (((0x646570706f72645f ^ *(arg2 + 6)) | (0x645f646e756f7267 ^ *arg2)) == 0)
                arg1[1] = 0x6f
                *arg1 = 0
                return arg1
```

### 2. GroundDropped and GroundTaken field layouts

`GroundDropped` FIELDS table at `0x142212cb0` (3 entries: `realm,id,seq`). Its field visitor `sub_14113f060` at `0x14113f0c8` maps:
```
if (arg3 == 2)
if (*arg2 == 0x6469)
arg1[1] = 1
...
if (arg3 == 3 && ((zx.w(arg2[1].b) ^ 0x71) | (*arg2 ^ 0x6573)) == 0)
arg1[1] = 2
...
if (((zx.d(arg2[2].b) ^ 0x6d) | (0x6c616572 ^ *arg2)) == 0)
arg1[1] = 0
```
i.e. `realm`->0, `id`->1, `seq`->2. No stack field exists on `ground_dropped`.

`GroundTaken` FIELDS table at `0x142212d58` (5 entries: `realm,request,id,stack,seq`). Its field visitor `sub_14113f450` at `0x14113f56c` maps:
```
case 2
if (*arg2 != 0x69 || arg2[1] != 0x64)
*rax = 0x200
case 3
if (*arg2 != 0x73 || arg2[1] != 0x65 || arg2[2] != 0x71)
*rax = 0x400
case 5
...
*rax = 0
...
*rax = 0x300
case 7
if (*arg2 != 0x72 || ... != 0x74)
*rax = 0x100
```
i.e. `realm`->0, `request`->1, `id`->2, `stack`->3, `seq`->4.

### 3. Inventory apply path

`sub_1400cf880` (`0x1400cf880`) removes a 32-byte slot from a container entry (`memmove(rcx_6, &rcx_6[4], ...)`, `*(rbp_4 - 0xa0) = r12_2 - 1`), then tries to add it to the player's inventory with `sub_140fffbb0(rsi + 0x6d50, ...)`; on failure it prints the two module messages and returns:
```
if (sub_140fffbb0(rsi + 0x6d50, &result_1, &var_1b8) == 0)
return sub_140204f00(rsi, "Make room in your inventory first.kept", 0x22)
```
Exact message references (BN `/disasm`):
```
0x1400d056e  lea     rdx, [rel 0x141f3f888]
0x1400d0575  mov     r8d, 0x33
0x1400d057b  jmp     0x1400d058a
0x1400d057d  lea     rdx, [rel 0x141f3f8bb]
0x1400d0584  mov     r8d, 0x22
0x1400d058a  mov     rcx, rsi
0x1400d058d  call    0x140204f00
```
On success it also plays `inv_pick`: `return sub_1411c8aa0(rsi + 0x6550, "inv_pick", 8, 0x3f000000, ...)`.

Callers of `sub_1400cf880`: `0x1400c70c4`, `0x1400cdc98`, `0x1400ce05f`, `0x140264abe`. The last is in the giant update function `sub_14025aac0` (1524 blocks; confirmed by BN dump name `sub_14025aac0__140264abe.c`):
```
0x140264ab3  lea     rdx, [rsp+0x110]
0x140264abb  mov     r8, r14
0x140264abe  call    0x1400cf880
```
This is consistent with a server-awarded stack being applied to inventory, but the message that feeds it was not proven statically.

### 4. Saved drops are persisted serde records

Field-name literals in 1207:
```
0x141fc71b0  'SavedDropstackposvelcauldron_dropInTransititemfromyawto'
0x141fc7228  'SavedDropsrestingin_transit'
0x141f540a8  'struct InTransit with 4 elements'
0x141f540d8  'struct SavedDrop with 4 elements'
```
So `SavedDrop { stack, pos, vel, cauldron_drop }`, `InTransit { item, from, yaw, to }`, and `SavedDrops { resting, in_transit }`.

The `SavedDrop` sequence deserializer `sub_140a0e500` allocates 64-byte elements (`j_sub_141df6cb0(var_e0, rdx_3 << 6, 8)`), proving a persisted fixed-size record. The `SavedDrops` Debug formatter `sub_140d3a0f0` uses the 2-field table:
```
void** const var_18 = &data_141fc7248
int64_t var_10 = 2
...
sub_1404bfb70(arg1, arg2, "SavedDropsrestingin_transit", 0xa, r14, arg3)
```
`cauldron_drops` also appears in the save-layer field run at `0x141f52486` (`cauldron_dropsstatebox_idsharedpublished...`), tying this structure to world-save data. Existing docs describe the same save fields:

`docs/SAVES.md:358`
```
  `locks`, `props`, `boats`, `cauldron_drops`, `state`, `box_id` at `0x1f360f6`;
```

`docs/ITEMS.md:504-505`
```
Saved drops (`%TEMP%\pebble_strings.txt:93016`):
`SavedDropstackvelcauldron_dropInTransititemfromyawto`.
```

Consequence: pending drops can survive a crash by design because they are serialized into the save. Whether a reload restores them to inventory, re-sends them, or resolves them at `to` is not established.

## Existing capture evidence (not re-derived here)

`PROTOCOL.md:116-117` records the observed request/reply pair:
```
{"type":"take_ground_item","realm":{"kind":"hall"},"request":1,"id":123,"n":1,"lost":false}
{"type":"ground_taken","realm":{"kind":"hall"},"request":1,"id":123,"stack":{"id":3,"n":1},"seq":3}
```

`.opencode-findings/official-vs-local-poses-moving-and-ground-items.md:133-134`
```
- `seq` is one realm-scoped monotonic counter shared by `ground_dropped` and successful
  `ground_taken` (consecutive values observed, e.g. 493–502). A rejected take uses `seq: 0`.
```

`.opencode-findings/official-vs-local-poses-moving-and-ground-items.md:115`
```
`lost:true` was never observed.
```

`PROTOCOL.md:122-124` still states the limits:
```
ordering, sequence-number and partial-pickup rules remain unverified. The local
server currently returns an empty list and does **not** implement item drop/pickup;
do not assume the examples constitute a working transaction.
```

## Uncertainty (not resolved statically)

- **`ground_dropped` ack vs held inventory.** `ground_dropped` has no stack field (`realm,id,seq` only), so it cannot itself deliver an item. Whether its `id` releases a held/pending inventory stack (commit) or is ignored was not located; no handler for it was identified in this pass.
- **`ground_taken` pending-request correlation.** The `request` field mapping is exact (field 1), and captures echo the client-generated request. No static pending-request map or mismatch/rejection branch was identified. The 6-field `GroundTaken` variant (table `0x142212e98`, visitor `sub_14113fe80`, includes `carried`->0x500) versus the 5-field variant (`0x142212d58`, visitor `sub_14113f450`) is also unresolved; Debug says `GroundTaken with 6 elements` (`0x141f6663e`), while captures show no `carried`.
- **`lost:true`.** The field is present in the take request schema and was never observed in captures. The 4-char tag `lost` is also matched as a separate variant name at `0x1412267ad` (`cmp dword [rdx], 0x74736f6c`), so the field and the tag must not be conflated. Its client-side meaning was not recovered.
- **Crash/reconnect reconciliation.** Persistence of `SavedDrops { resting, in_transit }` is proven; the reload/reconnect policy for `InTransit` entries is not.

Method limits: the relevant client logic is inside `sub_14025aac0` (1524 blocks) and other multi-thousand-block functions for which BN provides no HLIL/MLIL in this setup, so only disassembly-level inspection was possible. No live client or server was used, by design.
