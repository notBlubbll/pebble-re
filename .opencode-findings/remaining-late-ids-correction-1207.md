# Correction to `remaining-late-item-ids-1207.md` (Pebble 2026121207)

Read-only re-check of the pinned binary
`%APPDATA%\Pebble\updates\2026121207\Pebble\Pebble.exe` (SHA256
`8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`).
The original findings file is unchanged; this file supersedes only the two
claims below.

---

## 1. ID 637 (0x27d) is appended as an explicitly empty record - not skipped

Original claim: "637 skipped (NULL descriptor)". **Wrong.** The NULL descriptor
is never dereferenced, but a record is appended.

Exact control flow:

- `0x1410b85cc mov edx, 0xfdf`; `0x1410b85d1 mov ecx, ebx`;
  `0x1410b85d3 shr edx, cl`; `0x1410b85d5 test al, dl`;
  `0x1410b85d7 je 0x1410b8690` - entry 5 takes the branch.
- `0x1410b8690 lea rax, [rip+0x114bd61]` -> `0x1422043f8` (item-table start);
  `0x1410b869c mov qword ptr [rsp+0x58], 5` - literal `stick`, length 5.
- `0x1410b86ec call 0x140e8a9a0` - registry lookup; result in `ebp`.
- `0x1410b870e lea eax, [rbx+0x278]` - with `rbx = 5` this is `0x27d` (637).
- `0x1410b8714 mov dword ptr [rsp+0x90], eax` - id word.
- `0x1410b8720 mov r14d, 1`; `0x1410b8726 cmp rsi, [rsp+0x38]`;
  `0x1410b872b jne 0x1410b8560` (or grows the vector at `0x1410b8736` and
  `0x1410b873b jmp 0x1410b8560`).
- Append tail `0x1410b8560-0x1410b85ad`:
  `0x1410b8560 xor r15d, r15d`; `0x1410b8563 mov r12d, 1`;
  `0x1410b8569 xor r13d, r13d`;
  `0x1410b8575 mov [rax+rcx], r14` (token ptr = 1);
  `0x1410b8579 mov [rax+rcx+8], r15` (token len = 0);
  `0x1410b857e mov [rax+rcx+0x10], r12` (name ptr = 1);
  `0x1410b8583 mov [rax+rcx+0x18], r13` (name len = 0);
  `0x1410b8588 mov byte [rax+rcx+0x20], 0`;
  `0x1410b858d`/`0x1410b8594 mov word [rax+rcx+0x28], dx` with `dx = 0x27d`;
  `0x1410b8599 mov dword [rax+rcx+0x2a], 1`;
  `0x1410b85a1 mov word [rax+rcx+0x2e], 1`;
  `0x1410b85a8 mov word [rax+rcx+0x30], bp`.
- `0x1410b85ad inc rsi` then `0x1410b85b5 inc ebx` / `0x1410b85bb cmp bx, 0xc`.

Exact row:

| id | token | name | +0x28 | +0x2a | +0x2e | +0x30 |
|---|---|---|---|---|---|---|
| 637 (0x27d) | empty (ptr 1, len 0) | empty (ptr 1, len 0) | 0x27d | 1 | 1 | `stick` registry lookup |

Therefore the 632-643 block has **12** records: 632-636 and 638-643 named from
`data_142208fc0`, and 637 explicitly empty. The descriptor at
`data_142208fc0+0x28` is NULL and is not read.

---

## 2. 600-603: +0x28 lane2 is 0x30/0x40, not 0

Original table said lane2 = 0 for 600-603. **Wrong.** The stack descriptors set
the word at +4 explicitly:

- HLIL: `var_248:4.w = 0x30` (600), `var_21c = 0x30` (601),
  `var_1f4 = 0x40` (602), `var_1cc = 0x40` (603), `var_1a4..var_104 = 0x91`
  (604-608).
- Disassembly of those stores:
  `0x1410b6d76 mov word ptr [rsp+0xd4], 0x30`,
  `0x1410b6dc1 mov word ptr [rsp+0xfc], 0x30`,
  `0x1410b6e0c mov word ptr [rsp+0x124], 0x40`,
  `0x1410b6e57 mov word ptr [rsp+0x14c], 0x40`,
  `0x1410b6ea2 mov word ptr [rsp+0x174], 0x91`, ... .
- The loop loads this word with `0x1410b70be movzx eax, word ptr [r12]`
  (`[r12]` = descriptor +4), stores it at `[rsp+0x90]`
  (`0x1410b70c3`), and pins it into lane 2:
  `0x1410b7038 pinsrw xmm0, word ptr [rsp+0x90], 2`;
  the qword is stored at `0x1410b704c movq [rax+rcx+0x28], xmm0`.

Corrected packed +0x28 values (lane0 id, lane1 1, lane2 as above, lane3 1):

| id | token | name | packed +0x28 |
|---|---|---|---|
| 600 (0x258) | `crude_pickaxe` | Crude Pickaxe | 0x0001003000010258 |
| 601 (0x259) | `crude_axe` | Crude Axe | 0x0001003000010259 |
| 602 (0x25a) | `bone_pickaxe` | Bone Pickaxe | 0x000100400001025a |
| 603 (0x25b) | `bone_axe` | Bone Axe | 0x000100400001025b |
| 604 (0x25c) | `copper_pickaxe` | Copper Pickaxe | 0x000100910001025c |
| 605 (0x25d) | `copper_axe` | Copper Axe | 0x000100910001025d |
| 606 (0x25e) | `copper_shovel` | Copper Shovel | 0x000100910001025e |
| 607 (0x25f) | `copper_sword` | Copper Sword | 0x000100910001025f |
| 608 (0x260) | `copper_hoe` | Copper Hoe | 0x0001009100010260 |

Secondary correction: the +0x22 byte is descriptor byte +2
(`0x1410b7078 movzx r15d, byte ptr [r12-2]`, stored at `0x1410b7047`), i.e.
1,2,1,2,1,2,3,4,5 for 600-608 - not "1 for 600-603 and 2 for 604-608".

---

## 3. 512-549 ID store and loop increment - original claim confirmed

- `0x1410b4c5f mov cx, 0x200` (first id); `0x1410b4c63 xor r8d, r8d`
  (first material-list offset).
- Body reads `0x1410b4cef movzx esi, word ptr [r8+rax]` with
  `rax = 0x142204cea`.
- `0x1410b4cb0 mov word ptr [rax+rdx+0x28], cx` - 16-bit ID store.
- `0x1410b4cd4 inc ecx` - id increments after each store.
- Back edge `0x1410b4c78 add r8, 2`; `0x1410b4cd6 cmp r8, 0x4c`;
  `0x1410b4cda je 0x1410b4f62` - 38 iterations (0,2,...,0x4a).
- `0x1410b4ccc inc r13` - one record per iteration, no skip branch around the
  store.

So the IDs are exactly 0x200..0x225 in order, one record each. That part of the
original report stands; only the 637 and 600-603 statements are corrected here.
