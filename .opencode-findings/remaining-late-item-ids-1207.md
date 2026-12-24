# Late item IDs in Pebble 2026121207 (static)

Target: `%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe`, 40,893,440 bytes,
SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`
(re-hashed during this pass). Registry initialiser: `sub_1410ad700`
(`0x1410ad700`-`0x1410b94aa`). All addresses are 1207 image-base VAs (`0x140000000`).

Constraints honoured: read-only static analysis. No Binary Ninja full re-analysis,
no running client or services, no asset/save/tracked-file changes. Tools used:
`_re/item_catalog.py` PE helpers, Capstone disassembly of the pinned function,
and the existing HLIL listing
`%LOCALAPPDATA%\Temp\opencode\sub_1410ad700.hlil.txt`.

This report does **not** claim any gap is "reserved". A range absent from the
direct-record table is only "not statically named by that extractor". In this
build several such ranges are actively constructed by loops (512-549, 574-586,
600-608, 632-643), so the earlier "357..487 wholly reserved" style of claim is
not valid reasoning.

---

## 1. Record layout used below

`sub_1410ad700` appends 0x38-byte records to a Vec (element index in `r13`/`rbp`/`rsi`):

| offset | field | evidence |
|---|---|---|
| +0x00 | token pointer | `0x1410b4c85 mov qword ptr [rax+rdx], r14` |
| +0x08 | token length | `0x1410b4c89` |
| +0x10 | display-name pointer | `0x1410b4c8e` |
| +0x18 | display-name length | `0x1410b4c93` |
| +0x20 | byte flags | `0x1410b4c98 mov byte ptr [rax+rdx+0x20], 1` |
| +0x21 | byte | e.g. `0x1410b7021` |
| +0x22 | word (icon/material) | `0x1410b4ca4 mov word ptr [rax+rdx+0x22], cx` |
| +0x28 | item id (qword, or word store) | `0x1410b4cb0`, `0x1410b506d`, ... |
| +0x2a | word/dword | `0x1410b4cb5` |
| +0x2c | word | `0x1410b4cbb` |
| +0x2e | word | `0x1410b4cc2` |
| +0x30 | registry lookup result (word) | `0x1410b4cc7` |

The numeric item id is the **low 16 bits** of the value stored at +0x28; several
records write only a 16-bit word there.

---

## 2. 512-549 (0x200-0x225) - 38 loop-constructed records, names unknown

### 2.1 Control flow (static)

The loop is entered from the record-511 tail. Evidence:

- `0x1410b4c5f mov cx, 0x200` - first id.
- `0x1410b4c63 xor r8d, r8d` - offset into the material list.
- `0x1410b4ce8 lea rax, [rip+0x114fffb]` -> `0x142204cea` (38-entry u16 material list).
- `0x1410b4cef movzx esi, word ptr [r8+rax]` - material `m`.
- `0x1410b4cf4 mov dword ptr [rsp+0x90], ecx` - current id.
- `0x1410b4cfb call 0x140b6ef90` - id -> optional material override.
- `0x1410b4d02 shl esi, 6`; `0x1410b4d05 test al, 1`;
  `0x1410b4d07 cmove ebp, esi` - if no override, encoded material = `m << 6`.
- `0x1410b4d0c call 0x1410c11b0` - encoded material -> descriptor.
- `0x1410b4d14 movzx eax, byte ptr [rax+0x33]` - descriptor subtype.
- `0x1410b4cb0 mov word ptr [rax+rdx+0x28], cx` - **ID store (16-bit)**.
- `0x1410b4cb5` (+0x2a), `0x1410b4cbb` (+0x2c = 0), `0x1410b4cc2` (+0x2e).
- `0x1410b4c78 add r8, 2`; `0x1410b4cd6 cmp r8, 0x4c`; `0x1410b4cda je ...`
  -> exactly 38 iterations (offsets 0,2,...,0x4a), IDs `0x200..0x225`.

### 2.2 Material list (verbatim, file data)

`0x142204cea`, 38 u16:

```
0b 00 0c 00 0d 00 0e 00 13 00 14 00 15 00 16 00 17 00 18 00 19 00 1a 00
1b 00 1c 00 1d 00 1e 00 1f 00 20 00 21 00 91 00 92 00 93 00 94 00 95 00
96 00 97 00 98 00 99 00 9a 00 9b 00 9c 00 9d 00 9e 00 9f 00 a0 00 a1 00
a2 00 a3 00
```

The identical 38 words also sit at `0x141faaff6` and are read by
`sub_140b6ef90` for ids `0x200..0x225`:

- `0x140b6f11a add ecx, -0x200`; `0x140b6f120 cmp cx, 0x26`;
- `0x140b6f129 lea rcx, [rip+0x143bec6]` -> `0x141faaff6`;
- `0x140b6f134 call 0x140b6f550`.

`sub_140b6f550(m)` encodes the material:

| m range | ax | encoded value x | resulting rbp = ((x_low32>>10)&0xffc0) \| (x>>32) |
|---|---|---|---|
| 0x0b-0x0e | 1 | low32 `0x000a0001`, high `(m-0xb)*8+8` | `0x280 \| ((m-0xb)*8+8)` |
| 0x13-0x21 | 1 | low32 `0x00120001`, high `(m*4+0xb8)&0xff` | `0x480 \| ((m*4+0xb8)&0xff)` |
| 0x91-0xa3 | 1 | low32 `(T[m]<<16)\|1`, high `0x20` | `((T[m]&0x3ff)<<6) \| 0x20` |

`T[m]` = u16 at `0x141faaf20 + 2*m` (0x3f,0x40,0x41,0x46,0x81..0x8f for
m=0x91..0xa3). For every one of the 38 materials the override path returns
`ax = 1`, so the `m << 6` fallback is never used in this loop.

### 2.3 Descriptor index returned by `sub_1410c11b0`

`sub_1410c11b0(rbp)` returns `r8` at `0x1410c15db` (the descriptor table base is
`[0x141e82eb0]`, length `[0x141e82eb8]`, entries 0x40 bytes:
`0x1410c15e0 shl r8, 6; 0x1410c15e4 add rax, r8`). Following its branches for the
38 inputs gives:

| ids | material m | +0x22 (= rbp>>6) | final descriptor index |
|---|---|---|---|
| 512-515 | 0x0b-0x0e | 0xa | 0x100, 0x101, 0x102, 0x103 |
| 516-530 | 0x13-0x21 | 0x16 | 0x107 (all 15) |
| 531 | 0x91 | 0x3f | 0x3f |
| 532 | 0x92 | 0x40 | 0x40 |
| 533 | 0x93 | 0x41 | 0x41 |
| 534 | 0x94 | 0x46 | 0x46 |
| 535-549 | 0x95-0xa3 | 0x81-0x8f | 0x117-0x125 |

Branch facts used: `0x1410c1525 cmp r8d,0xa`; `0x1410c154e` (subtype split,
`shr cl,3` + `0x100`); `0x1410c1597`; `0x1410c1641`; `0x1410c1675`; jump table at
`0x1421c6c84` for `dx-0x46`.

### 2.4 Per-ID rows

`name` is the descriptor token/display pair. It is **unknown**: the descriptor
table is a runtime-populated Vec whose pointer/length at `0x141e82eb0` /
`0x141e82eb8` are both **0 in the pinned file** (no static initialiser was found
in `.text` for that global; the strings are therefore not in the file at a known
address).

| id | m | rbp | +0x22 | desc idx | name |
|---|---|---|---|---|---|
| 512 (0x200) | 0x0b | 0x288 | 0xa | 0x100 | unknown |
| 513 (0x201) | 0x0c | 0x290 | 0xa | 0x101 | unknown |
| 514 (0x202) | 0x0d | 0x298 | 0xa | 0x102 | unknown |
| 515 (0x203) | 0x0e | 0x2a0 | 0xa | 0x103 | unknown |
| 516 (0x204) | 0x13 | 0x584 | 0x16 | 0x107 | unknown |
| 517 (0x205) | 0x14 | 0x588 | 0x16 | 0x107 | unknown |
| 518 (0x206) | 0x15 | 0x58c | 0x16 | 0x107 | unknown |
| 519 (0x207) | 0x16 | 0x590 | 0x16 | 0x107 | unknown |
| 520 (0x208) | 0x17 | 0x594 | 0x16 | 0x107 | unknown |
| 521 (0x209) | 0x18 | 0x598 | 0x16 | 0x107 | unknown |
| 522 (0x20a) | 0x19 | 0x59c | 0x16 | 0x107 | unknown |
| 523 (0x20b) | 0x1a | 0x5a0 | 0x16 | 0x107 | unknown |
| 524 (0x20c) | 0x1b | 0x5a4 | 0x16 | 0x107 | unknown |
| 525 (0x20d) | 0x1c | 0x5a8 | 0x16 | 0x107 | unknown |
| 526 (0x20e) | 0x1d | 0x5ac | 0x16 | 0x107 | unknown |
| 527 (0x20f) | 0x1e | 0x5b0 | 0x16 | 0x107 | unknown |
| 528 (0x210) | 0x1f | 0x5b4 | 0x16 | 0x107 | unknown |
| 529 (0x211) | 0x20 | 0x5b8 | 0x16 | 0x107 | unknown |
| 530 (0x212) | 0x21 | 0x5bc | 0x16 | 0x107 | unknown |
| 531 (0x213) | 0x91 | 0xfc0 | 0x3f | 0x3f | unknown |
| 532 (0x214) | 0x92 | 0x1000 | 0x40 | 0x40 | unknown |
| 533 (0x215) | 0x93 | 0x1040 | 0x41 | 0x41 | unknown |
| 534 (0x216) | 0x94 | 0x1180 | 0x46 | 0x46 | unknown |
| 535 (0x217) | 0x95 | 0x2060 | 0x81 | 0x117 | unknown |
| 536 (0x218) | 0x96 | 0x20a0 | 0x82 | 0x118 | unknown |
| 537 (0x219) | 0x97 | 0x20e0 | 0x83 | 0x119 | unknown |
| 538 (0x21a) | 0x98 | 0x2120 | 0x84 | 0x11a | unknown |
| 539 (0x21b) | 0x99 | 0x2160 | 0x85 | 0x11b | unknown |
| 540 (0x21c) | 0x9a | 0x21a0 | 0x86 | 0x11c | unknown |
| 541 (0x21d) | 0x9b | 0x21e0 | 0x87 | 0x11d | unknown |
| 542 (0x21e) | 0x9c | 0x2220 | 0x88 | 0x11e | unknown |
| 543 (0x21f) | 0x9d | 0x2260 | 0x89 | 0x11f | unknown |
| 544 (0x220) | 0x9e | 0x22a0 | 0x8a | 0x120 | unknown |
| 545 (0x221) | 0x9f | 0x22e0 | 0x8b | 0x121 | unknown |
| 546 (0x222) | 0xa0 | 0x2320 | 0x8c | 0x122 | unknown |
| 547 (0x223) | 0xa1 | 0x2360 | 0x8d | 0x123 | unknown |
| 548 (0x224) | 0xa2 | 0x23a0 | 0x8e | 0x124 | unknown |
| 549 (0x225) | 0xa3 | 0x23e0 | 0x8f | 0x125 | unknown |

Other stored fields: +0x20 byte = 1; +0x2a = 1 if descriptor byte +0x33 == 3,
else 0x40 (`0x1410b4dd7 cmp al,3` / `0x1410b4ddb mov r12d,0x40`);
+0x2c = 0; +0x2e = 0 on the non-subtype-3 path (`0x1410b4dc6 xor ebp,ebp`).

`unverified: the descriptor names for indices 0x3f,0x40,0x41,0x46,0x81..0x8f,
0x100-0x103,0x107,0x117-0x125 - they live in the runtime table at
0x141e82eb0, zero in the file.`

---

## 3. 550-552 (0x226-0x228) - exact IDs, names from runtime Vec

Three records, each copying four qwords from a runtime table entry.

| id | movabs / store | packed +0x28 | table entry |
|---|---|---|---|
| 550 (0x226) | `0x1410b5063 movabs rdx, 0x1000000400226`; `0x1410b506d mov [rax+rcx+0x28], rdx` | 0x1000000400226 | `[0x141e82eb0][0x126]` |
| 551 (0x227) | `0x1410b517b movabs rdx, 0x1000000400227`; `0x1410b5185` store | 0x1000000400227 | `[0x141e82eb0][0x127]` |
| 552 (0x228) | `0x1410b5293 movabs rdx, 0x1000000400228`; `0x1410b529d` store | 0x1000000400228 | `[0x141e82eb0][0x128]` |

Evidence for the table read (550): `0x1410b4f75 mov rax,[0x141e82eb0]`,
`0x1410b4f7c mov rcx,[0x141e82eb8]`, `0x1410b4f83 cmp rcx,0x126`,
`0x1410b4f8c add rax,0x4980` (=0x126*0x40), then `0x1410b4f9d..0x1410b4fa8`
load token ptr/len/name ptr/len into `rbx/r14/r15/r12`, stored at
`0x1410b5044..0x1410b5052`. 551 uses `cmp rcx,0x127` / `add rax,0x49c0`;
552 uses `cmp rcx,0x128` / `add rax,0x4a00`.

Structural fact: the entry index equals `id - 0x100` (0x126=550-0x100, etc.).
The table is zero in the pinned file, so the token/name strings are **unknown**.

The literal immediately following the 38-material blob is
`torch_pinktorch_orangetorch_cyanempty_jarempty_bottleEmpty Bottle...`
(`0x142204...` region). That is adjacency only - it is **not** proof that
550-552 are those torch items, and no such claim is made here.

---

## 4. 561/562 (0x231/0x232) - named token, explicitly empty display name

Both records have a real token and a **zero-length display name** (name pointer 1):

| id | token | token len | name ptr | name len | store |
|---|---|---|---|---|---|
| 561 (0x231) | `retired_red_shell_cart` (`0x142204df6`) | 0x16 | 1 | 0 | `0x1410b5a69 mov [rax+rcx+0x28], rdx` with `0x1410b5a5f movabs rdx, 0x1000000010231` |
| 562 (0x232) | `retired_green_shell_cart` (`0x142204e0c`) | 0x18 | 1 | 0 | `0x1410b5b41` store with `0x1410b5b37 movabs rdx, 0x1000000010232` |

Field stores: token ptr at `0x1410b5a34` / `0x1410b5b0c` (lea rdx),
token length `0x1410b5a3f` (0x16) / `0x1410b5b17` (0x18), name pointer
`0x1410b5a48` / `0x1410b5b20` (=1), name length `0x1410b5a51` / `0x1410b5b29`
(=0), +0x20 byte `0x1410b5a5a` / `0x1410b5b32` (=0).
These are explicitly-empty-name records, not usable display items.

---

## 5. 574-586 (0x23e-0x24a) - 13 named records from a static table

Loop: `0x1410b6338 xor r14d,r14d`; `0x1410b6350 add r15,0x60`;
`0x1410b6358 add r14d,0x23e`; `0x1410b635f imul rdx, rbp, 0x38`;
`0x1410b6387 mov word ptr [rcx+rdx+0x28], r14w` (ID store);
`0x1410b638d mov dword ptr [rcx+rdx+0x2a], 0x40`;
`0x1410b63b1 mov r14, rax`; `0x1410b63b4 cmp r15,0x4e0`;
`0x1410b63bb je exit` -> 0x4e0/0x60 = 13 iterations, IDs 0x23e..0x24a.

Token/name come from `data_142205080 + 0x60*k` (4 qwords per entry, read at
HLIL lines 3429-3432):

| id | token | name | token len | name len |
|---|---|---|---|---|
| 574 (0x23e) | `poppy` | Poppy | 5 | 5 |
| 575 (0x23f) | `emberspire` | Emberspire | 0xa | 0xa |
| 576 (0x240) | `mintfrost` | Mintfrost | 9 | 9 |
| 577 (0x241) | `velvet_spur` | Velvet Spur | 0xb | 0xb |
| 578 (0x242) | `flower` | Flower | 6 | 6 |
| 579 (0x243) | `oasis_crown` | Oasis Crown | 0xb | 0xb |
| 580 (0x244) | `meadow_freckles` | Meadow Freckles | 0xf | 0xf |
| 581 (0x245) | `duskcap` | Duskcap | 7 | 7 |
| 582 (0x246) | `ambercap` | Ambercap | 8 | 8 |
| 583 (0x247) | `peachplume` | Peachplume | 0xa | 0xa |
| 584 (0x248) | `butter_ruffle` | Butter Ruffle | 0xd | 0xd |
| 585 (0x249) | `nightbriar` | Nightbriar | 0xa | 0xa |
| 586 (0x24a) | `sunflower` | Sunflower | 9 | 9 |

`+0x2e` is the registry lookup result (1 if found, else 0); `+0x2a` = 0x40.
The paired texture table at `0x1421b54b0` (0x60 stride) is used for the
`items/bog_` lookup, not for the names.

---

## 6. 600-608 (0x258-0x260) - 9 named tool records

Loop store: `0x1410b704c movq qword ptr [rax+rcx+0x28], xmm0`, with
`xmm0` built at `0x1410b7025-0x1410b7042`:
lane0 = id, lane1 = 1, lane2 = word at stack `+0x90`, lane3 = 1.
`+0x21` byte and `+0x22` byte come from the stack descriptors
(`0x1410b7021`, `0x1410b7047`). The descriptors are 0x28-byte stack entries
`[token ptr, token len, name ptr, name len, id dword, extra word]` starting at
`rsp+...` (HLIL lines 3642-3697).

| id | token | name | packed +0x28 (derived) |
|---|---|---|---|
| 600 (0x258) | `crude_pickaxe` | Crude Pickaxe | 0x0001000000010258 |
| 601 (0x259) | `crude_axe` | Crude Axe | 0x0001000000010259 |
| 602 (0x25a) | `bone_pickaxe` | Bone Pickaxe | 0x000100000001025a |
| 603 (0x25b) | `bone_axe` | Bone Axe | 0x000100000001025b |
| 604 (0x25c) | `copper_pickaxe` | Copper Pickaxe | 0x000100910001025c |
| 605 (0x25d) | `copper_axe` | Copper Axe | 0x000100910001025d |
| 606 (0x25e) | `copper_shovel` | Copper Shovel | 0x000100910001025e |
| 607 (0x25f) | `copper_sword` | Copper Sword | 0x000100910001025f |
| 608 (0x260) | `copper_hoe` | Copper Hoe | 0x0001009100010260 |

Packed value derivation: low16 = id; bits16-31 = 1; bits32-47 = lane2
(0 for 600-603, 0x91 for 604-608); bits48-63 = 1. The +0x22 byte is
1 for 600-603 and 2 for 604-608 (from the descriptor word at +0x22).

---

## 7. 632-643 (0x278-0x283) - 11 named records, 637 explicitly skipped

Descriptor table `data_142208fc0` (12 pointers, `0x141fbde18`...). The loop:
`0x1410b8550 lea rdi, [0x142208fc0]`; `0x1410b85cc mov edx, 0xfdf`;
`0x1410b85d3 shr edx, cl`; `0x1410b85d5 test al, dl`; `0x1410b85d7 je 0x1410b8690`.
`0xfdf` = bits 0-4,6-11 set, **bit 5 clear**: entry 5 (a NULL pointer at
`data_142208fc0+0x28`) is skipped. `0x1410b85bb cmp bx, 0xc` ends after 12.

For each accepted entry: `0x1410b85dd mov rax,[rdi]`;
`0x1410b85e0 movzx ecx, word [rax+0x58]` -> `[rsp+0x90]`;
`0x1410b85eb..f7` load token ptr/len (`+0x18`,`+0x20`) and name ptr/len
(`+0x28`,`+0x30`); stores at `0x1410b8575-0x1410b8583`;
`0x1410b8594 mov word [rax+rcx+0x28], dx` (ID store);
`0x1410b8599` (+0x2a = 1); `0x1410b85a1` (+0x2e = 1).

| id | token | name | token len | name len | desc VA |
|---|---|---|---|---|---|
| 632 (0x278) | `santa_hat` | Santa Hat | 9 | 9 | 0x141fbde18 |
| 633 (0x279) | `reindeer_antlers` | Reindeer Antlers | 0x10 | 0x10 | 0x141fbde78 |
| 634 (0x27a) | `christmas_jumper` | Christmas Jumper | 0x10 | 0x10 | 0x141fbded8 |
| 635 (0x27b) | `elf_boots` | Elf Boots | 9 | 9 | 0x141fbdf38 |
| 636 (0x27c) | `candy_cane_pickaxe` | Candy Cane | 0x12 | 0xa | 0x141fbdf98 |
| 637 (0x27d) | - | - | - | - | NULL (skipped) |
| 638 (0x27e) | `wizard_hat` | Wizard Hat | 0xa | 0xa | 0x141fbdff8 |
| 639 (0x27f) | `snowman_hat` | Snowman Hat | 0xb | 0xb | 0x141fbe058 |
| 640 (0x280) | `snowman_scarf` | Snowman Scarf | 0xd | 0xd | 0x141fbe0b8 |
| 641 (0x281) | `snow_head` | Snowman Head | 9 | 0xc | 0x141fbe118 |
| 642 (0x282) | `snow_body` | Snowman Body | 9 | 0xc | 0x141fbe178 |
| 643 (0x283) | `snow_boots` | Snowman Base | 0xa | 0xc | 0x141fbe1d8 |

637 is not a "reserved" hole: the descriptor pointer is NULL and the bitmask
test at `0x1410b85d5` rejects it before any dereference.

---

## 8. Summary of what is established vs unknown

Established (static, exact):

- 512-549: 38 records exist, IDs exactly 0x200..0x225, 16-bit ID store at
  `0x1410b4cb0`; exact material list and exact descriptor-index mapping above.
- 550-552: IDs exactly 0x226..0x228 with packed values 0x1000000400226..228.
- 561/562: IDs 0x231/0x232, tokens `retired_red_shell_cart` /
  `retired_green_shell_cart`, display names explicitly empty.
- 574-586: 13 records, IDs 0x23e..0x24a, names in the table above.
- 600-608: 9 records, IDs 0x258..0x260, names and packed values above.
- 632-643: 11 records with the IDs/names above; 637 skipped (NULL descriptor).

Unknown / not established:

- Display names for 512-549 and 550-552: their strings come from the runtime
  table at `0x141e82eb0` (zero in the file). No static copy was found.
- Whether any of 512-549 are empty-name records: depends on the same runtime
  descriptors; not claimed.
- Slot/equipment membership for every row: not established here (names alone do
  not prove a slot binding).
- No claim is made that any unlisted ID is unused or reserved. In particular,
  the 512-549 block is actively constructed, which contradicts a
  "reserved range" interpretation.

---

## 9. Reproduce

1. `Get-FileHash -Algorithm SHA256 "$env:APPDATA\Pebble\updates\2026121207\Pebble\Pebble.exe"`
   must equal `8ADE0046...535610`.
2. Section map + VA->file offset: `_re/item_catalog.py` (`pe_sections`, `va_to_off`).
3. Disassemble `0x1410ad700-0x1410b94aa` with Capstone and inspect:
   - `0x1410b4c5f`-`0x1410b4ce0` (material list, 0x200 start, `add r8,2`);
   - `0x1410b4cb0` (16-bit ID store);
   - `0x140b6ef90` / `0x140b6f550` (override encoder);
   - `0x1410c11b0` (descriptor lookup; returns `r8` at `0x1410c15db`);
   - `0x1410b4f75`, `0x1410b5063/6d` (550 and Vec[0x126]);
   - `0x1410b5a34-0x1410b5b41` (561/562);
   - `0x1410b6350-0x1410b63b4` (574-586);
   - `0x1410b6ff0-0x1410b7052` (600-608);
   - `0x1410b8550-0x1410b85d7` (632-643 bitmask).
4. Tables: `0x142204cea` (38 u16), `0x141faaff6` (38 u16),
   `0x141faaf20` (material words), `0x142205080` (13 x 0x60 name entries),
   `0x142208fc0` (12 descriptor pointers).
