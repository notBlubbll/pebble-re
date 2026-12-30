# client + 0x1a55b — readers/writers (build 2301)

Binary: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` (image base 0x140000000)
Working directory: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble`
Repo helpers: `_re\field_funcs.py`, `_re\zd.ps1`, `_re\disx_window.py`, `%LOCALAPPDATA%\Temp\opencode\user-launch\fnlabel.py`.

## Executive summary

- `client + 0x1a55b` is a single byte with four observed values, 0..3. It is read by 29 functions (74 `[reg+disp32]` uses) but **written in only ONE function**, `0x1402d2700` (`.pdata` range `0x1402d2700..0x1402eb2d5`), at exactly two instructions:
  - `0x1402db67c` `mov byte ptr [rsi + 0x1a55b], cl` — runs when key byte `0xa3` is present in the key list. Transition: **0→1, 1→2, 2→0, 3→0**.
  - `0x1402db6a4` `mov byte ptr [rsi + 0x1a55b], al` — runs when key byte `0x24` is present in the key list. Transition: **0→3, 1→3, 2→3, 3→0**.
- Therefore the byte is set to **1 only** by the `0xa3` key when it was 0. It is set to **0 only** from value 2 or 3 by the `0xa3` key, or from value 3 by the `0x24` key.
- The writer is the first argument (`rcx` → `rsi`) of `0x1402d2700`; the key-code list comes from the second argument (`rdx`): pointer at `rdx+0x08`, length at `rdx+0x10` (see pseudocode `v1675[1]`, `v1675[2]`). The look-ray function `0x140312ae0` (`game.rs:5820`) rejects anything but 1 at `0x140312b55` (`cmp byte ptr [rdx + 0x1a55b], 1`).
- No field-specific initializer or reset-on-focus-loss write exists: the only stores to the byte in the whole executable are those two.

## STEP 1 — every function that reads or writes `0x1a55b` (verbatim, `--uses 8`)

Command:
```
$py -m _re.field_funcs $exe 0x1a55b --uses 8
```
Saved to `%LOCALAPPDATA%\Temp\opencode\user-launch\field_1a55b.txt` (101 lines).

```
0x1a55b  74 uses in 29 functions
  1402d2700..1402eb2d5      10
        1402d43b1  85 aa 00 00 00 80 be 5b a5 01 00 00 0f 85 9d
        1402d71ea  00 00 02 75 4d 80 be 5b a5 01 00 03 0f 85 0b
        1402daebe  a1 01 00 b0 01 80 bb 5b a5 01 00 03 0f 84 32
        1402db660  75 f1 eb 21 0f b6 86 5b a5 01 00 3c 01 0f 94
        1402db67a  00 00 0f 45 c8 88 8e 5b a5 01 00 31 c0 41 80
        1402db695  f1 eb 15 31 c0 80 be 5b a5 01 00 03 0f 95 c0
        1402db6a2  95 c0 8d 04 40 88 86 5b a5 01 00 31 c0 41 80
        1402e40b1  24 78 03 00 00 80 be 5b a5 01 00 00 0f 84 e0
  14007da20..1400cdbdb       9
        14007e8ed  48 8b 54 24 68 80 ba 5b a5 01 00 03 44 8b 8c
        1400821c4  0a 00 00 31 f6 80 bb 5b a5 01 00 00 0f 85 29
        1400a7248  00 00 02 75 57 80 ba 5b a5 01 00 01 75 4e f3
        1400a7637  02 0f 96 c0 0f b6 8a 5b a5 01 00 84 c9 41 0f
        1400abe63  48 8b 4c 24 68 80 b9 5b a5 01 00 00 0f 85 2d
        1400ac3ab  8b 44 24 68 0f b6 88 5b a5 01 00 88 4c 24 70
        1400bb1b9  85 e0 00 00 00 80 be 5b a5 01 00 00 74 19 48
        1400c518a  85 e3 00 00 00 80 b9 5b a5 01 00 03 44 0f 28
  1400e1c60..1400e653c       7
        1400e301f  11 6c 24 38 0f b6 87 5b a5 01 00 84 c0 0f 84
        1400e39fd  11 6c 24 38 0f b6 87 5b a5 01 00 f3 45 0f 10
        1400e3d64  84 2c 02 00 00 80 bf 5b a5 01 00 00 0f 85 1f
        1400e41b9  5c 24 38 44 0f b6 bf 5b a5 01 00 45 0f 57 db
        1400e4428  54 24 68 44 0f b6 bf 5b a5 01 00 45 84 ff 0f
        1400e4869  02 44 0f 28 d0 80 bf 5b a5 01 00 02 75 0d f3
        1400e5325  85 ab 03 00 00 80 bf 5b a5 01 00 00 0f 85 9e
  14032fcf0..140370528       5
        14033018d  35 d1 53 3a 02 80 be 5b a5 01 00 03 75 65 48
        1403324cd  f0 02 00 00 41 80 bf 5b a5 01 00 00 41 0f 94
        1403448f3  48 8b 6c 24 48 80 bd 5b a5 01 00 00 41 0f 94
        14035ee13  48 8b 44 24 48 80 b8 5b a5 01 00 00 0f 84 46
        14036a94a  48 8b 7c 24 48 80 bf 5b a5 01 00 00 0f 94 c0
  14037d1a0..14038d230       5
        14037d366  00 02 0f 94 c0 80 b9 5b a5 01 00 00 41 0f 95
        14037d4a3  48 8b 5c 24 50 80 bb 5b a5 01 00 03 0f 85 ae
        14037e38c  ab dc 30 00 00 80 bb 5b a5 01 00 03 0f 85 f1
        14037e618  85 ba 00 00 00 80 ba 5b a5 01 00 00 0f 85 ad
        140387f7d  24 e0 01 00 00 80 b9 5b a5 01 00 00 0f 94 44
  14005e590..140063b6f       4
        14005e8b3  02 75 20 31 db 80 be 5b a5 01 00 01 75 17 83
        14005e8d4  eb 02 31 db 0f b6 be 5b a5 01 00 40 80 ff 03
        14005ec56  f9 6c cd 00 0f b6 be 5b a5 01 00 f3 44 0f 10
        14005f681  84 a2 02 00 00 80 be 5b a5 01 00 03 75 29 80
  14010fa40..1401103e7       3
        14010ff30  24 10 01 00 00 80 bb 5b a5 01 00 00 41 0f 94
        140110085  24 10 01 00 00 80 bb 5b a5 01 00 00 41 0f 94
        140110204  83 f1 9f 01 00 80 bb 5b a5 01 00 00 41 0f 94
  140377330..14037c6a2       3
        1403798d5  a5 01 00 41 0f b6 bd 5b a5 01 00 89 f8 34 03
        14037998e  a5 01 00 41 0f b6 bd 5b a5 01 00 41 0f b6 9d
        14037a5f0  02 75 1b 41 0f b6 85 5b a5 01 00 49 8d 8d c4
  1402016c0..140201992       2
        140201756  48 89 44 24 40 80 be 5b a5 01 00 00 41 0f 94
        1402018f4  86 f1 9f 01 00 80 be 5b a5 01 00 00 41 0f 94
  140202820..14020a8c8       2
        14020524b  05 00 00 31 c0 80 bf 5b a5 01 00 00 0f 94 c0
        14020a2ee  9a 01 00 31 c0 80 bf 5b a5 01 00 00 0f 94 c0
  140370b40..140371464       2
        140370f6c  48 89 44 24 60 80 be 5b a5 01 00 00 41 0f 94
        1403711ad  48 89 44 24 60 80 be 5b a5 01 00 00 41 0f 94
  1403a39a0..1403a4bcf       2
        1403a3a88  84 e7 03 00 00 80 be 5b a5 01 00 00 0f 85 da
        1403a4243  00 00 01 75 24 80 be 5b a5 01 00 03 75 1b 4c
  1403ce880..1403fef17       2
        1403f1719  48 8b 7c 24 40 80 bf 5b a5 01 00 00 41 0f 94
        1403f1a47  86 b4 00 00 00 80 bf 5b a5 01 00 00 0f 94 44
  140432e20..14043993a       2
        140432f34  02 00 00 41 0f b6 8f 5b a5 01 00 31 c0 88 8c
        140434e65  9f 01 00 41 0f b6 97 5b a5 01 00 45 0f b7 8f
  1407a63f0..1407abc50       2
        1407a64dd  83 fe ff 74 6f 80 bb 5b a5 01 00 03 75 1c 80
        1407a71c8  ab d8 88 01 00 80 bb 5b a5 01 00 03 0f 94 c0
  1400e8640..1400e8a71       1
        1400e86ec  00 00 02 75 0d 80 bf 5b a5 01 00 00 0f 84 51
  1400fdf60..1400fe34c       1
        1400fe0e7  24 d0 00 00 00 80 be 5b a5 01 00 00 41 0f 94
  140197f10..14019950d       1
        1401980a6  c0 44 0f 58 c1 80 be 5b a5 01 00 03 0f 85 9e
  140202250..14020278c       1
        1402025c7  24 80 00 00 00 80 be 5b a5 01 00 00 41 0f 94
  140241cf0..1402421e4       1
        140241ec7  48 89 44 24 38 80 bb 5b a5 01 00 03 75 2b 44
  1402c5fb0..1402c873a       1
        1402c6b4d  48 8b 4c 24 38 80 b9 5b a5 01 00 00 0f 94 c0
  140312ae0..140313528       1
        140312b53  44 88 4c 24 42 80 ba 5b a5 01 00 01 0f 85 05
  14032b680..14032c0e4       1
        14032c05f  24 a0 00 00 00 80 be 5b a5 01 00 00 41 0f 94
  14038e220..14038efad       1
        14038e36d  00 00 02 75 09 80 be 5b a5 01 00 00 74 3a f3
  1403a4bd0..1403a547e       1
        1403a5155  0f 28 cf 75 2d 80 bf 5b a5 01 00 03 75 24 f3
  1404436a0..140444eb7       1
        140443be9  00 02 75 1a 0f b6 81 5b a5 01 00 fe c8 48 8b
  1404c4070..1404c4569       1
        1404c4098  d7 48 89 ce 0f b6 9a 5b a5 01 00 41 0f b6 40
  1404c4750..1404c4798       1
        1404c4753  56 48 83 ec 20 80 b9 5b a5 01 00 03 75 32 80
  1404c4920..1404c5043       1
        1404c494a  24 40 01 00 00 80 ba 5b a5 01 00 03 0f 85 79
```

Note on the byte strings: `80 8x 5b a5 01 00 xx` is `cmp byte ptr [reg+0x1a55b], imm8`; `0f b6 8x 5b a5 01 00` is `movzx ..., byte ptr [reg+0x1a55b]`. The only stores are `88 8e 5b a5 01 00` (at printed `1402db67a`) and `88 86 5b a5 01 00` (at printed `1402db6a2`). (`field_funcs` prints the address 4 bytes before the disp32; `disx_window` instruction addresses below are the true instruction starts.)

Independent check of the whole `.text` section for the 4-byte displacement `5b a5 01 00`: 75 occurrences, all listed above (the 75th is `1400c69e8  ff 74 3a 41 0f b6 81 5b a5 01 00 04 fd 3c fe` = `movzx eax, byte ptr [r9 + 0x1a55b]`, the 9th use of `14007da20..1400cdbdb` hidden by `--uses 8`). None is a store other than the two in `0x1402d2700`. Displacements 0x1a540..0x1a55a were also checked for wider stores overlapping the byte: only byte/word stores confined to 0x1a540..0x1a55a exist (e.g. `66 41 c7 85 50 a5 01 00 01 01` writes 0x1a550-0x1a551; `c7 81 48 ...` writes 0x1a548-0x1a54b); none covers 0x1a55b.

## STEP 2/3 — decompilation of the writer (`0x1402d2700`)

Status line (verbatim):
```
C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\_re\decompiled\zword\2301\w1a55b_1402d2700.c  11549 lines  status partial/partial  confidence 
```

Decompiled files are also at `_re\decompiled\zword\2301\w1a55b_1402d2700.c` (11549 lines), `_re\decompiled\zword\2301\lookray_140312ae0.c` (320 lines), `_re\decompiled\zword\2301\caller_14037d1a0.c` (9373 lines).

First 40 lines of `w1a55b_1402d2700.c`:
```
struct s_1402d2700_1 {
    uint8_t pad_0[0x4548];
    uint64_t field_4548;
    uint64_t field_4550;
};
struct s_1402d2700_2 {
    uint8_t field_0;
    uint8_t pad_1[1];
    uint16_t field_2;
    uint8_t pad_4[4];
    uint64_t field_8;
};
struct s_1402d2700_3 {
    uint8_t pad_0[0x33];
    uint8_t field_33;
    uint8_t pad_34[2];
    uint8_t field_36;
};
struct s_1402d2700_4 {
    uint8_t pad_0[0x4548];
    uint64_t field_4548;
    uint64_t field_4550;
};
struct s_1402d2700_5 {
    uint8_t field_0;
    uint8_t pad_1[1];
    uint16_t field_2;
    uint8_t pad_4[4];
    uint64_t field_8;
};
struct s_1402d2700_6 {
    uint8_t pad_0[0x33];
    uint8_t field_33;
    uint8_t pad_34[2];
    uint8_t field_36;
};
struct s_1402d2700_7 {
    uint8_t pad_0[0x33];
    uint8_t field_33;
    uint8_t pad_34[2];
    uint8_t field_36;
};
```

Function signature (line 196):
```
uint64_t sub_1402d2700(uint32_t *rcx, uint32_t *rdx, uint128_t xmm2) {
```
Prologue (`disx_window`): `1402d276f mov rbx, rdx`, `1402d2772 mov rsi, rcx`; the byte stores use `[rsi + 0x1a55b]`, i.e. the first argument (`rcx`) is the struct being written.

Key list setup (lines 4927-4928, `v1675` = second argument `rdx`, stored at line 299 `*(uint64_t*)(rsp - 0x7c0) = (uint64_t)rdx;`):
```
4927:                                 uint64_t v1726 = v1675[1];
4928:                                 v1727 = v1675[2];
```

The two writes (lines 5877-5897, verbatim with line numbers):
```
5877:                                 v1999 = 0;
5878:                                 while (true) {
5879:                                     if (*(uint8_t*)(v1726 + v1999) == 0xa3) {
5880:                                         uint8_t *v2000 = v1738 + 0x1a55b;
5881:                                         uint8_t v2001 = *v2000 == 1;
5882:                                         *v2000 = (uint8_t)(*v2000 != 0 ? (uint32_t)(uint8_t)(v2001 + v2001) : 1);
5883:                                         break;
5884:                                     }
5885:                                     v1999 = v1999 + 1;
5886:                                     if (v1727 == v1999) break;
5887:                                 }
5888:                                 v2002 = 0;
5889:                                 while (true) {
5890:                                     if (*(uint8_t*)(v1726 + v2002) == 0x24) {
5891:                                         uint8_t *v2003 = v1738 + 0x1a55b;
5892:                                         uint64_t v2004 = *v2003 != 3;
5893:                                         *v2003 = v2004 + v2004 * 2;
5894:                                         break;
5895:                                     }
5896:                                     v2002 = v2002 + 1;
```

Matching disassembly (`disx_window`, verbatim):
```
1402db620  mov      rcx, rsi
1402db623  call     0x1402d0ad0
1402db628  jmp      0x1402ea0c0
1402db62d  xor      byte ptr [rsi + 0x1a549], 1
1402db634  xor      eax, eax
1402db636  cmp      byte ptr [r12 + rax], 0xa1
1402db63b  je       0x1402db647
1402db63d  inc      rax
1402db640  cmp      rbp, rax
1402db643  jne      0x1402db636
1402db645  jmp      0x1402db64e
1402db647  xor      byte ptr [rsi + 0x1a548], 1
1402db64e  xor      eax, eax
1402db650  cmp      byte ptr [r12 + rax], 0xa3
1402db655  je       0x1402db661
1402db657  inc      rax
1402db65a  cmp      rbp, rax
1402db65d  jne      0x1402db650
1402db65f  jmp      0x1402db682
1402db661  movzx    eax, byte ptr [rsi + 0x1a55b]
1402db668  cmp      al, 1
1402db66a  sete     cl
1402db66d  add      cl, cl
1402db66f  test     al, al
1402db671  movzx    eax, cl
1402db674  mov      ecx, 1
1402db679  cmovne   ecx, eax
1402db67c  mov      byte ptr [rsi + 0x1a55b], cl
1402db682  xor      eax, eax
1402db684  cmp      byte ptr [r12 + rax], 0x24
1402db689  je       0x1402db695
1402db68b  inc      rax
1402db68e  cmp      rbp, rax
1402db691  jne      0x1402db684
1402db693  jmp      0x1402db6aa
1402db695  xor      eax, eax
1402db697  cmp      byte ptr [rsi + 0x1a55b], 3
1402db69e  setne    al
1402db6a1  lea      eax, [rax + rax*2]
1402db6a4  mov      byte ptr [rsi + 0x1a55b], al
1402db6aa  xor      eax, eax
1402db6ac  cmp      byte ptr [r12 + rax], 0x23
1402db6b1  je       0x1402db6c0
1402db6b3  inc      rax
1402db6b6  cmp      rbp, rax
1402db6b9  jne      0x1402db6ac
1402db6bb  jmp      0x1402e8969
1402db6c0  mov      dword ptr [rsp + 0x48], r13d
1402db6c5  mov      qword ptr [rsp + 0xb0], r15
1402db6cd  mov      rcx, r14
1402db6d0  call     0x1409e4fe0
1402db6d5  mov      r13, qword ptr [rsi + 0x1950]
1402db6dc  mov      rdx, qword ptr [rsi + 0x1580]
1402db6e3  cmp      r13, rdx
1402db6e6  jae      0x1402ea5d3
1402db6ec  mov      r9, qword ptr [rsi + 0x1578]
1402db6f3  mov      rsi, r13
1402db6f6  shl      rsi, 5
1402db6fa  movzx    r15d, word ptr [r9 + rsi + 0x16]
1402db700  test     r15w, r15w
1402db704  je       0x1402e894f
1402db70a  movzx    r10d, word ptr [r9 + rsi + 0x14]
1402db710  test     r10w, r10w
1402db714  je       0x1402e894f
1402db71a  mov      r14d, eax
1402db71d  mov      r8, qword ptr [r9 + rsi]
```

Other `0x1a55b` mentions in the writer function (contexts verbatim, with line numbers):

Around line 1476:
```
1470:     uint128_t v522 = (uint128_t)v3[0x6716];
1471:     uint128_t v523 = (uint128_t)v3[0x6717];
1472:     __opaque("instruction semantics are not implemented");
1473:     uint128_t v524 = *(uint128_t*)0x1426d3220;
1474:     __opaque("instruction semantics are not implemented");
1475:     *(uint64_t*)(v3 + 0x61db /* 0x1876c bytes */) = (uint64_t)unknown_xmm0_1402d438f;
1476:     if (*(uint8_t*)(v3 + 0xd7c /* 0x35f0 bytes */) != 0xff || *(uint8_t*)(v3 + 0xd4a /* 0x3528 bytes */) != 2 || *(uint8_t*)((uint64_t)v3 + 0x1a55b) != 0 || v3[0x675e] != 2) {
1477:         uint32_t v525 = v5[0x26];
1478:         uint32_t v526 = v5[0x27];
1479:         sub_1400e1c60(rsp - 0x758, /*xmm1*/ 0, v525 + (v525 < 1), v526 + (v526 < 1)) /* arguments inferred */;
1480:         v527 = (uint128_t)*(uint64_t*)(rsp - 0x740);
1481:         v528 = (uint128_t)*(uint32_t*)(rsp - 0x738);
1482:     } else {
1483:         uint128_t v529 = (uint128_t)v3[0x67cd];
```

Around line 4735:
```
4726:                                                 v1651 = v1650 + 0x1a54a;
4727:                                                 *v1651 = 0;
4728:                                                 v1652 = 0;
4729:                                                 break;
4730:                                             }
4731:                                             v1653 = v1656 + v1638 + 0x10;
4732:                                             v1638 = v1638 + 0x10;
4733:                                         }
4734:                                     }
4735:                                     if (v1650[0x1a55b] != 3) {
4736:                                         __opaque("instruction semantics are not implemented");
4737:                                         __opaque("instruction semantics are not implemented");
4738:                                         __opaque("instruction semantics are not implemented");
4739:                                         v1650 = *(uint8_t **)(rsp - 0x808);
4740:                                         __opaque("instruction semantics are not implemented");
4741:                                         *(uint64_t*)(v1650 + 0x19c98) = (uint64_t)unknown_xmm1_1402daff5;
4742:                                     }
4743:                                     v1673 = 0;
4744:                                 } else {
4745:                                     v1649 = 0;
4746:                                     v1650 = *(uint8_t **)(rsp - 0x808);
4747:                                     v1651 = v1650 + 0x1a54a;
4748:                                     *v1651 = 0;
```

Around line 5450:
```
5438:                                             v1880 = v1869 & v1877;
5439:                                             v1881 = __x86_float_bits32_multiply__xmm0(mxcsr=mxcsr, xmm0=v1876, src=(uint32_t)v1880);
5440:                                             v1882 = __x86_float_bits32_add__xmm0(mxcsr=mxcsr, xmm0=v1881, src=(uint32_t)v1879);
5441:                                             v1867 = __x86_float_bits32_add__xmm8(mxcsr=mxcsr, xmm8=v1867, src=(uint32_t)v1882);
5442:                                             v1883 = __x86_float_bits32_multiply__xmm11(mxcsr=mxcsr, xmm11=v1878, src=(uint32_t)unknown_xmm1_1402e9a8f);
5443:                                             v1884 = __x86_float_bits32_multiply__xmm6(mxcsr=mxcsr, xmm6=v1880, src=(uint32_t)unknown_xmm1_1402e9ab6);
5444:                                             v1885 = __x86_float_bits32_add__xmm6(mxcsr=mxcsr, xmm6=v1884, src=(uint32_t)v1883);
5445:                                             v1886 = __x86_float_bits32_add__xmm7(mxcsr=mxcsr, xmm7=unknown_xmm1_1402e9a40, src=(uint32_t)v1885);
5446:                                         } else {
5447:                                             v1886 = unknown_xmm1_1402e9a40;
5448:                                         }
5449:                                     }
5450:                                     if (v1865[0x1a55b] == 3 && *(uint32_t*)(v1865 + 0x3130) == 2 && *(uint64_t*)(v1865 + 0x16528) == 0 && *(uint32_t*)(v1865 + 0x19eec) == 0xffffffff) {
5451:                                         uint128_t v1888 = __x86_float_bits32_add__xmm0(mxcsr=mxcsr, xmm0=(uint128_t)*(uint32_t*)(v1865 + 0x1a064), src=*(uint32_t*)0x1426d31a4);
```

Around line 7442:
```
7439:         sub_140a77b30(v2265, *(uint64_t*)(rsp - 0x7f8), /*float*/ (uint32_t)v778) /* arguments inferred */;
7440:         v2266 = *(uint8_t **)(rsp - 0x808);
7441:         v1675 = *(uint64_t **)(rsp - 0x7c0);
7442:         if (*(uint8_t*)(rsp - 0x7e8) == 0 || *(uint8_t*)((uint64_t)v1675 + 0xd7) == 0 || v2266[0x35f0] != 0xff || v2266[0x3528] != 2 || v2266[0x1a55b] == 3 || *(uint32_t*)(v2266 + 0x3130) != 2 || *(uint64_t*)(v2266 + 0x16528) != 0 || *(uint32_t*)(v2266 + 0x3110) != 0 || *(v2310 = v2265 + 0x24 /* 0x90 bytes */) != 0xffffffff) {
7443:             v1727 = v583;
7444:         } else {
7445:             uint128_t v2311 = __x86_float_bits32_multiply__xmm3(mxcsr=mxcsr, xmm3=(uint128_t)*(uint32_t*)(v2266 + 0x188b4), src=*(uint32_t*)0x1426d33a8);
```

Around line 7776:
```
7771:     } else if ((uint8_t)v2262 == 0) {
7772:         uint8_t v2421 = v2266[0x35f0];
7773:         bool v2422 = v2421 != 0xff;
7774:         if (!v2422) {
7775:             if (v2266[0x3528] != 2) goto L_1402d7239;
7776:             if (v2266[0x1a55b] == 3) {
7777:                 uint64_t v2462 = v1675[1];
7778:                 uint64_t v2463 = v1675[2];
7779:                 bool v2464 = v2463 == 0;
7780:                 if (v2464) {
7781:                     v2465 = 0;
7782:                 } else {
7783:                     v2466 = 0;
7784:                     while (true) {
7785:                         if (*(uint8_t*)(v2462 + v2466) == 0x50) {
7786:                             v2465 = 1;
7787:                             break;
7788:                         }
```

## STEP 4 — source-map labels (verbatim)

Command:
```
& $py fnlabel.py $exe '_re\rust_source_map_2301.json' 0x1402d2700
```
Output:
```
   0x1402d2700..0x1402eb2d5 (size 0x18bd5)  collections/btree/navigate.rs:164/552; cracks.rs:161/169/183; dungeon/haunt.rs:74; game.rs:519/2558/2802/2830/3206/3225; inventory.rs:871; player_villages.rs:314/501/514/528/537; shopview.rs:381/421/438/456; thread/local.rs:429; world.rs:353/371/404/413
```

For the look-ray function and its caller:
```
   0x140312ae0..0x140313528 (size 0xa48)  game.rs:5820; inventory.rs:871
   0x14037d1a0..0x14038d230 (size 0x10090)  collections/btree/navigate.rs:164/552; dungeon/view.rs:141/143/182; game.rs:5841/5845/5883/6065/6095/6101; inventory.rs:871; num/f32.rs:1665; portalwand/pencil.rs:1065; propgame.rs:266/307/321; vec/mod.rs:2990; world.rs:371
```

(Note: `.pdata` gives the writer function range as `0x1402d2700..0x1402eb2d5`; the source map's own entry for the same code is `0x1402d3700..0x1402ec2d5`, named `src_cracks_rs_161`, with locations `src/cracks.rs:161/169/183`, `src/dungeon/haunt.rs:74`, `src/game.rs:519/2558/2802/2830/3206/3225`, `src/inventory.rs:871`, `src/player_villages.rs:314/501/514/528/537`, `src/shopview.rs:381/421/438/456`, `src/thread/local.rs:429`, `src/world.rs:353/371/404/413`.)

## STEP 5 — look-ray function 0x140312ae0 and its caller at 0x14037e4f0

`0x140312ae0` check (from `_re\decompiled\zword\2301\lookray_140312ae0.c:20`):
```
20:     if (rdx[0x1a55b] != 1 || rdx[0x1a542] != 0 || rdx[0x35f0] != 0xff || rdx[0x3528] != 2) {
21:         *(uint8_t*)(rcx + 0x2c) = 2;
22:         return;
23:     }
```
Disassembly at the start of `0x140312ae0`:
```
140312ae0  push     r15
140312ae2  push     r14
140312ae4  push     r13
140312ae6  push     r12
140312ae8  push     rsi
140312ae9  push     rdi
140312aea  push     rbp
140312aeb  push     rbx
140312aec  sub      rsp, 0x208
140312af3  movaps   xmmword ptr [rsp + 0x1f0], xmm15
140312afc  movaps   xmmword ptr [rsp + 0x1e0], xmm14
140312b05  movaps   xmmword ptr [rsp + 0x1d0], xmm13
140312b0e  movaps   xmmword ptr [rsp + 0x1c0], xmm12
140312b17  movaps   xmmword ptr [rsp + 0x1b0], xmm11
140312b20  movaps   xmmword ptr [rsp + 0x1a0], xmm10
140312b29  movaps   xmmword ptr [rsp + 0x190], xmm9
140312b32  movaps   xmmword ptr [rsp + 0x180], xmm8
140312b3b  movaps   xmmword ptr [rsp + 0x170], xmm7
140312b43  movaps   xmmword ptr [rsp + 0x160], xmm6
140312b4b  mov      byte ptr [rsp + 0x41], r8b
140312b50  mov      byte ptr [rsp + 0x42], r9b
140312b55  cmp      byte ptr [rdx + 0x1a55b], 1
140312b5c  jne      0x140312d67
140312b62  mov      rsi, rdx
140312b65  cmp      byte ptr [rdx + 0x1a542], 0
140312b6c  jne      0x140312d67
140312b72  cmp      byte ptr [rsi + 0x35f0], 0xff
140312b79  jne      0x140312d67
140312b7f  cmp      byte ptr [rsi + 0x3528], 2
140312b86  jne      0x140312d67
140312b8c  mov      qword ptr [rsp + 0x118], rcx
140312b94  movzx    ebp, byte ptr [rsp + 0x270]
140312b9c  lea      rcx, [rsp + 0x120]
140312ba4  mov      rdx, rsi
```

Caller disassembly, 200 bytes from `0x14037e4f0` (verbatim, `_re\disx_window.py $exe 0x14037e4f0 200`):
```
14037e4f0  test     al, 0x12
14037e4f2  add      dword ptr [rax], eax
14037e4f4  add      byte ptr [rbp + 0x56], dh
14037e4f7  movaps   xmm1, xmmword ptr [rip + 0x2359432]
14037e4fe  movaps   xmm0, xmm7
14037e501  xorps    xmm0, xmm1
14037e504  xorps    xmm1, xmm9
14037e508  call     0x142625400
14037e50d  movss    dword ptr [rbx + 0x19f18], xmm0
14037e515  movaps   xmm0, xmm7
14037e518  movaps   xmm1, xmm9
14037e51c  call     0x1426255e0
14037e521  movaps   xmm1, xmm0
14037e524  movaps   xmm0, xmm8
14037e528  call     0x142625400
14037e52d  movss    xmm1, dword ptr [rip + 0x23594df]
14037e535  maxss    xmm1, xmm0
14037e539  movss    xmm0, dword ptr [rip + 0x23594d7]
14037e541  minss    xmm0, xmm1
14037e545  movss    dword ptr [rbx + 0x19f1c], xmm0
14037e54d  movzx    r8d, byte ptr [rsp + 0x5f]
14037e553  mov      byte ptr [rsp + 0x20], 0
14037e558  lea      rcx, [rsp + 0x7e0]
14037e560  mov      rdx, rbx
14037e563  mov      r9d, r13d
14037e566  call     0x140312ae0
14037e56b  mov      edi, ebp
14037e56d  movzx    eax, byte ptr [rsp + 0x80c]
14037e575  mov      byte ptr [rsp + 0x35f], al
14037e57c  cmp      al, 2
14037e57e  jne      0x14037e5a6
14037e580  test     sil, sil
14037e583  jne      0x14037e5cf
14037e585  movzx    eax, byte ptr [rsp + 0x35e]
14037e58d  mov      byte ptr [rsp + 0xde], al
14037e594  movzx    eax, word ptr [rsp + 0x35c]
14037e59c  mov      word ptr [rsp + 0xdc], ax
14037e5a4  jmp      0x14037e5fb
14037e5a6  movzx    eax, byte ptr [rsp + 0x7fc]
14037e5ae  movsd    xmm14, qword ptr [rsp + 0x800]
```
The call at `0x14037e566` passes `rcx = rsp + 0x7e0`, `rdx = rbx` (the client struct), `r8b = byte [rsp+0x5f]`, `r9d = r13d`, and `[rsp+0x20] = 0`.

## STEP 6 — neighbours 0x1a55a and 0x1a55c (verbatim)

`0x1a55a` (`_re.field_funcs $exe 0x1a55a --uses 8`):
```
0x1a55a  2 uses in 1 functions
  14007da20..1400cdbdb       2
        14007dd08  00 00 00 44 0f b6 87 5a a5 01 00 44 3a 87 f2
        14007dda1  87 f2 88 01 00 88 87 5a a5 01 00 0f 57 d2 80
```
(Disassembly of the interpreted instructions: `14007dd08 movzx r8d, byte ptr [rdi + 0x1a55a]` / `14007dd10 cmp r8b, byte ptr [rdi + 0x188f2]` / `14007dda1 mov byte ptr [rdi + 0x1a55a], al` where `al` is loaded from `[rdi+0x188f2]` at `14007dd9c`. Label of `0x14007da20`: `0x14007da20..1400cdbdb (size 0x501bb)  artgame.rs:151/158; assembly.rs:403/404/407/408/416; balloons.rs:506; blocks.rs:1638/1657; bottle.rs:222/269; bound.rs:625; cart.rs:1307/1315/1318/1342/1922/1923; collections/btree/navigate.rs:164/552; dungeon/draw.rs:218/243/261/267/269/298; dungeon/knights.rs:301/377; dungeon/mechanisms.rs:93/256/257/260/264; dungeon/mist.rs:71; dungeon/mod.rs:465; dungeon/victory.rs:186; fishing.rs:47; gamedraw.rs:427/482/485/501/666/712; hud.rs:1302; inventory.rs:871; itemmesh.rs:626; magnet.rs:1112; multiplayer.rs:3336/3337/3344; multiplayer/portal_peers.rs:207/216/235/240; num/f32.rs:1665; portalgame.rs:2043/2123/2148; thread/local.rs:429/487; title.rs:457/853; vec/mod.rs:2990; weather.rs:1250; world.rs:353/371/404/413`.)

`0x1a55c` (`_re.field_funcs $exe 0x1a55c --uses 8`):
```
0x1a55c  3 uses in 1 functions
  14032fcf0..140370528       3
        140351c1e  8b 54 24 48 0f b6 82 5c a5 01 00 fe c0 0f b6
        140351c37  6b c9 3c 28 c8 88 82 5c a5 01 00 74 10 0f b6
        140351c5d  62 fe e8 ff 0f b6 86 5c a5 01 00 4c 8b a4 24
```
(Disassembly: `140351c1f movzx eax, byte ptr [rdx + 0x1a55c]` / `140351c26 inc al` / `140351c2b imul ecx, eax, 0x89` / `140351c31 shr ecx, 0xd` / `140351c34 imul ecx, ecx, 0x3c` / `140351c37 sub al, cl` / `140351c39 mov byte ptr [rdx + 0x1a55c], al` — an increment modulo 0x3c (60); plus a read at `140351c5e movzx eax, byte ptr [rsi + 0x1a55c]`. Label of `0x14032fcf0`: `0x14032fcf0..140370528 (size 0x40838)  balloons.rs:292/300/432/464/465; blocks.rs:1638/1657; bound.rs:497/512/565/568/571; cart.rs:993/1040/1042; game.rs:4308/4646/5212/5219/5237; gear_game.rs:526/532; gear_roll.rs:703; greeter.rs:723/807/819/838/843/850; infopanel.rs:288; inventory.rs:871; jellygut.rs:43/59/61; mineshaft.rs:117; multiplayer/ground_items.rs:1472/1513/1539/1559/1560/1566; multiplayer/pvp.rs:299; num/f64.rs:1643; portalcombat.rs:285/297/298; portalgame.rs:1323/1327/1684/1728/1731; portalwand.rs:952; propgame.rs:1460/1469/1475/1479; snowfolk.rs:740/745; spores.rs:141; sync/once.rs:227; thread/local.rs:429/487; train.rs:127/128/172; wandaim.rs:198; world.rs:353/371/387/391/404/413; world/streamed.rs:45/57/74`.)

## Factual interpretation (from the code only)

- **Which functions write the byte**: only `0x1402d2700` (`uint64_t sub_1402d2700(uint32_t *rcx, uint32_t *rdx, uint128_t xmm2)`, `.pdata` `0x1402d2700..0x1402eb2d5`, source-map label `cracks.rs:161/169/183` plus the inlined locations listed above). The stores are at `0x1402db67c` and `0x1402db6a4`.
- **To what values**: the byte is a 4-state value 0..3. At `0x1402db67c` (triggered by key byte `0xa3` in the list at `rdx+0x08` of length `rdx+0x10`): 0 → 1, 1 → 2, 2 → 0, 3 → 0. At `0x1402db6a4` (triggered by key byte `0x24`): any value != 3 → 3, 3 → 0.
- **Setting to 1**: only `0x1402db67c` with old value 0, i.e. when the key list `[v1726 .. v1726+v1727)` contains `0xa3`. Verbatim pseudocode (`w1a55b_1402d2700.c:5879-5882`):
  ```
  5879:                                     if (*(uint8_t*)(v1726 + v1999) == 0xa3) {
  5880:                                         uint8_t *v2000 = v1738 + 0x1a55b;
  5881:                                         uint8_t v2001 = *v2000 == 1;
  5882:                                         *v2000 = (uint8_t)(*v2000 != 0 ? (uint32_t)(uint8_t)(v2001 + v2001) : 1);
  ```
- **Setting to 0**: either `0x1402db67c` when the old value is 2 or 3 (same `0xa3` branch: `v2001` is false, so `v2001 + v2001` is 0, and `*v2000 != 0`), or `0x1402db6a4` when the old value is 3 (`0x24` branch, lines 5890-5893):
  ```
  5890:                                     if (*(uint8_t*)(v1726 + v2002) == 0x24) {
  5891:                                         uint8_t *v2003 = v1738 + 0x1a55b;
  5892:                                         uint64_t v2004 = *v2003 != 3;
  5893:                                         *v2003 = v2004 + v2004 * 2;
  ```
- **Where the look-ray guard reads it**: `0x140312ae0` (`game.rs:5820`) at `0x140312b55` `cmp byte ptr [rdx + 0x1a55b], 1; jne 0x140312d67`, called from `0x14037d1a0` (`game.rs:5841/5845/5883/...`) at `0x14037e566` with `rdx = rbx` (the client) and `[rsp+0x20] = 0`.
- **In a parked/unfocused window**: no write of 0 on focus loss exists in the binary. The only code that can move the byte off 0 requires the second argument's key list to contain `0xa3` (to reach 1) or `0x24` (to reach 3). If the key list never contains `0xa3`, the byte stays at 0 (the value the struct holds when no store has run) and `0x140312ae0` returns early with `*(uint8_t*)(rcx + 0x2c) = 2`. `unverified: whether `rdx`/`rcx` of `0x1402d2700` is the same client pointer as `rdx` of `0x140312ae0` was established by the offset match `client+0x1a55b` and the question's statement, not by tracing the call chain into `0x1402d2700` (no caller of `0x1402d2700` was decompiled).
- **Neighbours**: `0x1a55a` is a separate byte written at `0x14007dda3` from `[rdi+0x188f2]` (`0x14007da20..1400cdbdb`); `0x1a55c` is a separate byte incremented modulo 60 at `0x140351c39` (`0x14032fcf0..140370528`). Neither shares a store width with `0x1a55b`.
