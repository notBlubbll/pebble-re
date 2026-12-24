# `/wear <item>` - Pebble 2026121207 (deeper pass)

Target: `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`, 40,893,440 bytes,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`. The repo-root `Pebble.exe` is
the older 2026121206 build; every address below is for 1207, image-base VAs (`0x140000000`).

Method: read-only static analysis. No Binary Ninja session was started (none was running and a fresh
full analysis is out of scope); the already documented handler was re-read with targeted capstone/pefile
disassembly of small ranges and static-data dumps over the 1207 file. No client attached, no file
written except this report. This extends `.opencode-findings/command-1207-wear-trim.md` (which covers
both `/wear` and `/trim` at handler level) and does not repeat it.

## Executive summary

`/wear <item>` (help entry 23, dispatcher `cmp dword [r14], 'wear'` -> `sub_140080220`) is a purely
local client command with no privilege, gamemode, realm or mirror check. It has three hard-coded cape
shortcuts (`gold_cape`, `pebble_cape`, `early_days_cape`) that write the local "wearing" record at
`client+0x6de8`, a ring-creator path for item id `0x255`, and a general path that resolves the item
token, asks `sub_1410760c0(item_id)` for candidate slot keys, prefers an empty candidate slot, else
overwrites the first candidate, moves any displaced stack back into the inventory and prints
`§7Wearing §f<name>§7.` with the `inv_equip` sound. The slot-key classes returned by `sub_1410760c0`
resolve (via `sub_14107c5e0`) to fixed `Inventory` fields: class 2 -> `+0x98` (backpack), 3 -> `+0x178`,
4 -> armor array `+0xd8`, 5 -> `+0x158`, 6 -> container map `+0x278`. The item-record byte at `+0x20`
(and `+0x21` for armor index) selects those classes through a jump table; the enum meanings and the
name of `+0x158`/`+0x178` remain unproven.

## 1. Dispatch and help entry

- Help entry 23 string at `0x141f38614` (len 22): `b'/wear <item>'` followed by `put on arm...`
  (quoted from the 1207 file). Recorded in `.opencode-findings/command-inventory-1207.md:69`:
  `23 /wear <item>  - put on armor, a ring or a bag`.
- Dispatcher (`command-inventory-1207.md:54`): `file 0x69aec  41 81 3e 77 65 61 72  0f 84 e9 18 00 00
  cmp dword [r14], 'wear' ; je 0x14006bfe2`, stub `0x14006bfe2 mov rcx, rsi ; call 0x140080220`.
- Only caller: the dispatcher (single `call rel32` site), per `command-1207-wear-trim.md:67-69`.

## 2. Handler `sub_140080220` - verified control flow

Entry: `140080220 push r15` ... `140080231 mov rsi, rcx` (client), `140080234 test r8, r8` /
`140080237 je 0x1400802c2` (argc == 0 -> usage). Argument 1 is split by `0x141e59b20`:
`14008025d call 0x141e59b20`, then `140080262 mov rcx, [rsp+0x48]` (ptr), `140080267 mov rax, [rsp+0x50]` (len).

### 2.1 Cape shortcuts (before any item lookup)

`14008026c cmp rax, 9` -> `0x140080478` (`gold_cape`, variant 0), `140080276 cmp rax, 0xb` ->
`0x1400802e8` (`pebble_cape`, variant 2), `14008027c cmp rax, 0xf` / `140080280 jne 0x140080496`
(`early_days_cape`, variant 1). All three converge on `0x140080326`:

```
14008035f mov qword ptr [rsi + 0x6de8], 0
14008036a mov dword ptr [rsi + 0x6df0], edi     ; cape variant 0/1/2
140080370 mov dword ptr [rsi + 0x6df4], 6       ; slot field = 6
14008037a mov qword ptr [rsi + 0x6df8], 0x10129 ; packed {id:0x129, n:1}
```

then, if the previous cape stack was non-empty (`14008038c test cx, cx` / `140080391 test ax, ax`), it is
inserted back with `1400803d9 call 0x14107b930` and refreshed via `140080402 call 0x1401cd440`. Display
name tables: length bytes at `0x141f49fc0`, pointers at `0x141f4aef0` (Gold Cape / Early Days Cape /
Pebble Cape). Chat: format `0x141f3a234` `b'\x0e\xc2\xa77Wearing \xc2\xa7f\xc0'` (`§7Wearing §f<name>§7.`),
printed at `0x14008046e call 0x14021c670`.

### 2.2 Ring path (item id `0x255`)

`1400804bf cmp ebp, 0x255` / `1400804c5 jne 0x140080556`. It parses the remaining words as an adjective
(`1400804e3 call 0x141317960`), builds the ring with `0x14013f2f0`, stores it at `client+0x6ea8`,
plays `inv_equip` and prints `§7Wearing §d<name>§7.` (format `0x141f3e866`
`b'\x0e\xc2\xa77Wearing \xc2\xa7d\xc0'`, print at `0x1400808da`). Fallback usage string at
`0x141f3e850`: `b'/wear ring [adjective]'`.

### 2.3 General item path

```
140080556 mov ecx, edi
140080558 call 0x1410760c0        ; item id -> candidate slot keys (16-byte entries)
14008055d lea rbx, [rsi + 0x6d50]  ; Inventory
140080564 test rdx, rdx           ; count
140080567 je 0x1400805b6
```

Loop `0x140080596` (over `count` entries of 16 bytes): `14008059f call 0x14107c5e0` reads the slot stack;
`1400805a4 cmp word ptr [rsp + 0x52], 0` (count field) and `1400805ac cmp word ptr [rsp + 0x50], 0`
(id field). An empty candidate is used immediately (`0x140080580 cmp eax, -1` / `0x140080586 jne
0x140080913`; class `-1` keys are skipped). If no candidate is empty, `1400805b6` calls
`sub_1410760c0` again and takes the first key unless its class is `-1` (`1400805cd cmp dword [rsp+0x80],
-1` / `1400805d5 jne 0x140080931`); otherwise it prints `§c<name> isn't something you wear.`
(string `0x141f3a24a` `b"\x03\xc2\xa7c\xc0\x1a isn't something you wear."`).

Write-out at `0x140080931`-`0x140080987`: new stack `{id, n=1, trim=0}` built at `[rsp+0x40]`
(`140080946 mov word ptr [rsp + 0x50], di` / `14008094b mov dword ptr [rsp + 0x52], 1`), and
`140080967 cmp ebp, 0x256` / `14008096f mov dword ptr [rsp + 0x48], 1` sets an extra flag for
`world_trim`; `140080987 call 0x14107c8a0` stores it. The displaced stack is then put back into the
inventory (`1400809c0 call 0x14107b930`) and the UI refreshed. Sound `inv_equip` at
`140080858 call 0x1411c1e60`, chat `§7Wearing §f<name>§7.` at `0x14008046e`.

Unknown item: `0x1410b9680` token lookup fails (`1400804b8 je 0x14008050d`) ->
`§cUnknown item '<name>'.` (string `0x141f37fa8` `b"\x11\xc2\xa7cUnknown item '\xc0\x02'."`).

## 3. Item resolution - `sub_1410760c0(item_id)`

Returns a slice of 16-byte slot keys `{class: u32, 0, index: u32, 0}` (rax = ptr, edx = count).

- Hard-coded ids: `1410760cf cmp edi, 0x129` (cape) -> record path `0x141076121`; `1410760de cmp edi,
  0x133` and `1410760ea cmp edi, 0x1f0` -> return the default key `{5,0}` (`0x1421cc090`).
  `141076169 cmp edi, 0x263` -> `0x1421cc010`, count 1.
- Otherwise `call 0x1410ace70` (item record, stride 0x38) and `0x1410f26d0(record+0x20,
  0x142208568)`; if the byte at `[record+0x20]` matches the static value (`08 00 00 00 ...`, i.e. class 8)
  the default key `{5,0}` (`0x1421cc090`) is returned.
- Else `141076189 movzx r8d, byte ptr [rcx + 0x20]` / `141076195 add r8d, -5` / `141076199 cmp r8d, 7`
  selects a jump-table arm at `0x1421c46e0`:

| class | arm | returned keys |
|---|---|---|
| 5, 6 | `0x1410761b0` | `{2,0}` (`0x1421cc020`), count 1 |
| 7 | `0x1410761b9` | armor by `[record+0x21]`: `0x142208d10[0..2]` -> `{4,0}`, `{4,1}`, `{4,2}`; `>=3` -> `{4,3}` (`0x1421cc050`), count 1 |
| 8, 9, 11 | `0x1410761f3` | empty (count 0) |
| 10 | `0x1410761d0` | `{3,0}` (`0x1421cc060`), count 1 |
| 12 | `0x1410761d9` | `{2,0},{5,0}` (`0x1421cc070`), count 2 |

Armor clamp in the lookup: `14107c629 cmp rax, 3` / `14107c633 cmovb r8, rax`.

## 4. Slot-key class -> `Inventory` field (`sub_14107c5e0`)

Key layout: `[r8]` = class, `[r8+8]` = index/value (`14107c5e9 mov eax, dword ptr [r8]`; jump table
`0x1421c4850`):

| class | arm | Inventory access (proven instruction) |
|---|---|---|
| 0 | `0x14107c5fc` | first Vec: `14107c600 mov r9, [rdx+0x10]` (len), `14107c60d mov rdx, [rdx+8]` (ptr) |
| 1 | `0x14107c67e` | if stack at `+0x98` has id `0x109`: `14107c67e cmp word ptr [rdx + 0xa8], 0x109`, then map `+0x278` keyed by `[rdx+0xa0]` (bag contents) |
| 2 | `0x14107c654` | stack `14107c654 movdqu xmm0, [rdx+0x98]` / `[rdx+0xa8]` |
| 3 | `0x14107c669` | stack `14107c669 movdqu xmm0, [rdx+0x178]` |
| 4 | `0x14107c625` | armor array `14107c63b movdqu xmm0, [rdx + r8 + 0xd8]` (index clamped to 3) |
| 5 | `0x14107c759` | stack `14107c759 movdqu xmm0, [rdx+0x158]` |
| 6 | `0x14107c76e` | map `+0x278` keyed by `[r8+4]` |

Field names are **inferred**, not proven: `docs/ITEMS.md:137` lists the declaration run `main backpack
quiver armor ring shield cape ...`; with `armor` at `+0xd8` (4 x 32 bytes) the next stack fields are
`+0x158` (ring), `+0x178` (shield), `+0x198` (cape), and `+0x98` is the backpack (the `0x109` check at
`0x14107c67e`; `docs/ITEMS.md:464` `265 (0x109) | backpack`). The help text `put on armor, a ring or a
bag` matches classes 4/5 and 2. That class 8 -> `{5,0}` and class 12 -> `{2,0},{5,0}` is consistent
with a ring/trinket slot (`docs/ITEMS.md:230` tab label `Ring or trinket`), but this is inference.

## 5. Gates

| gate | result | evidence |
|---|---|---|
| privilege/operator | none | no branch on any operator field in `sub_140080220` |
| gamemode | none | no gamemode read in the handler |
| realm | none | no realm check in the handler |
| mirror | none | no mirror capability byte access |
| arg count | usage if 0 | `0x140080237` |

Dispatcher-level gating before the `wear` arm was not inspected - **UNKNOWN**.

## 6. Observable effects

- Equipment/inventory: writes `{id, n=1}` into the resolved slot (`0x14107c8a0`), or the hard-coded
  cape wearing-record `client+0x6de8` (slot 6, id `0x129`, variant 0/1/2), or a generated ring at
  `client+0x6ea8`; any displaced stack is re-inserted (`0x14107b930`).
- Feedback: `§7Wearing §f<name>§7.`, `§7Wearing §d<name>§7.`, `§cUnknown item '<name>'.`,
  `§c<name> isn't something you wear.`, `§cUsage: /wear <item>` (`0x141f3a215`
  `b'\xc2\xa7cUsage: /wear <item>'`), `/wear ring [adjective]`.
- Sound: `inv_equip` (`0x141f3a22b`).

## 7. Unknowns

1. Meaning of the item-record class byte `[record+0x20]` and sub-index `[record+0x21]` (which item ids
   belong to which class) - the enum definition was not recovered.
2. Exact identity of `Inventory+0x158` and `+0x178` (ring vs shield): inferred from declaration order
   only. Class 7's jump-table target `0x14107c8be` lands mid-instruction, so class 7 is unproven.
3. Why classes 5/6 map to the backpack slot and 12 to backpack+ring; whether `+0x98` is a generic back
   slot (conflict with `/trim`'s `cape` selector seen in `command-1207-wear-trim.md:242`).
4. Meaning of the `world_trim` extra flag (`0x140080967`).
5. Server synchronisation of the changed inventory - no network call in the handler.
6. Any dispatcher-level global gate.
