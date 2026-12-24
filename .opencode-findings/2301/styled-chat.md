# styled-chat-format: 2103 -> 2301 pins

Exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
54,808,064 bytes, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
ImageBase 0x140000000.  Files: `mods/clientside/src/styled_chat_1207.py`,
`_re/test_styled_chat_1207.py`.

Every byte string below was read from the pristine 2301 exe (pefile RVA ->
file offset), never copied from an older table.

## Pins (2301 VA, bytes there, how found)

| name | VA | bytes at VA | how |
|---|---:|---|---|
| HOOK | 0x14038DD4B | `49 8d 54 24 01` = `lea rdx,[r12+1]` | entry-append block matched from 2103 (drift "hook" -> 0x14038dd4b, unique normalized match); surrounding block is `imul rcx,r12,0xb8; add rcx,[r14+0x192C8]; lea rdx,[rsp+0x40]; mov r8d,0xb8; call 0x1426253A0` |
| RESUME | 0x14038DD50 | `49 89 96 d0 92 01 00` = `mov [r14+0x192D0],rdx` | next instruction after HOOK |
| STUB_ADDRESS | 0x142ED5350 | 544 x `00` | rdata_block (0x142ED5319) + 0x37; cave map slot, whole range zero |
| STUB_EXTRA_ADDRESS | 0x142ED5740 | 258 x `00` | rdata_block + 0x427; zero |
| ALLOC | 0x141AE8C80 | `e9 ab 46 ab 00` -> `jmp 0x14259D330` | see "allocator" below |
| DEALLOC | 0x141AE8C70 | `e9 8b 46 ab 00` -> `jmp 0x14259D300` | see "allocator" below |
| MEMCPY | 0x1426253A0 | `ff 25 da 76 df 00 90 90` -> `jmp [0x14341CA80]` (memcpy) | call target at 0x14038DD46 and at the printer copy |
| ROUNDF | 0x1426254F0 | `ff 25 22 75 df 00 90 90` -> `jmp [0x14341CA18]` (roundf) | resolved by import name |
| COLOR_PARSE_VA | 0x140D2C2E8 | `74 16` (`je +0x16`) | preceded by `80 bc 24 10 02 00 00 00` (`cmp byte [rsp+0x210],0`), followed by `41 81 f9 a7 00 00 00` (`cmp r9d,0xa7`); unique 2103 match. ORIGINAL `74 16`, PATCH `90 90` |
| GRADIENT_STYLE_HOOK_VA | 0x140C8D2FE | `c7 44 24 68 00 00 00 00` | chat_style.rs function 0x140C8CCB0; unique normalized match |
| STYLE_RESUME | 0x140C8D306 | `4e 8d 3c 37` (`lea r15,[rdi+r14]`) | next instruction |
| GRADIENT_COLOR_HOOK_VA | 0x1406B7EE6 | `c6 44 24 2e ff` | 2301 gradient interpolator 0x1406B78C0; unique normalized match. ORIGINAL is the 4 bytes, PATCH is the 5-byte jmp (same convention as 2103) |
| PALETTE_RESUME | 0x1406B7F64 | `48 83 c4 68` (`add rsp,0x68`) then `c3` | epilogue after the colour-stop call 0x140CDFBB0 and `shl eax,8; inc eax` |
| PRINTER_COPY_HOOK | 0x14032B2AF | `e8 ec a0 2f 02` (`call 0x1426253A0`) | printer 0x14032B0A0: `lea rdx,[rsp+0x40]` at 0x14032B2AA, `mov r8d,0xb8` at 0x14032B2A4, `call memcpy` here, `inc r13` / `mov [rsi+0x192D0],r13` after |
| PRINTER_TRAMPOLINE_ADDRESS | 0x142ED5EE2 | 28 x `00` | rdata_chat_notice (0x142ED5E78) + 0x6A; zero |
| GRADIENT_CAVE_ADDRESS | 0x14300743F | 697 x `00` | rdata_gradient + 0; zero (gradient code is 0x2B9 = 697 bytes) |
| GRADIENT_SELECTOR_ADDRESS | 0x1434211FF | `00` | last byte of tls_padding (0x143421010 + 0x1F0 - 1 = +0x1EF); writable .tls |

## OPEN field: CHAT_VEC_PTR

The styled chat Vec in the 2301 entry-append block:

```
0x14038DD15  4d 8b a6 d0 92 01 00   mov r12, [r14+0x192D0]    ; len
0x14038DD1C  4d 3b a6 c0 92 01 00   cmp r12, [r14+0x192C0]    ; cap
0x14038DD34  49 03 8e c8 92 01 00   add rcx, [r14+0x192C8]    ; ptr  <-- CHAT_VEC_PTR
0x14038DD50  49 89 96 d0 92 01 00   mov [r14+0x192D0], rdx    ; len = n+1
```

Also `lea r15,[r14+0x192C0]` at 0x14038DCB1, and the printer at 0x14032B27A/281/29D/B7
uses the same `[rsi+0x192C0/C8/D0]`.  So **CHAT_VEC_PTR = 0x192C8**.

Field shift: 2103 vec cap/ptr/len = 0x19108/0x19110/0x19118 ->
2301 0x192C0/0x192C8/0x192D0 = **+0x1B8** (same shift as the player block).

## Allocator: the thunk roles are SWAPPED vs the brief

The brief/task listed `ALLOC=0x141AE8C70, DEALLOC=0x141AE8C80`.  The code says the
opposite:

* 0x141AE8C70 -> `jmp 0x14259D300`: `push rbp; push rsi; sub rsp,0x28; mov rsi,rcx;
  cmp r8,0x11; jb; mov rsi,[rsi-8]; call 0x14253A010` - a deallocator (frees
  `[ptr-8]`), the same shape as 2103's DEALLOC target 0x1425BC330.
* 0x141AE8C80 -> `jmp 0x14259D330`: `... call 0x1425C93A0` (malloc), stores the
  header at `ptr-8`, returns the pointer in rax, `call 0x1426253A0` (memcpy) -
  an allocator.
* Call-site proof: the styled_chat function calls **0x141AE8C70** at
  0x14038DDBC (`mov rcx,rbx; mov rdx,rdi; mov r8d,1`) right after the hook, to
  free the old text buffer - exactly where 2103 calls its DEALLOC 0x141AE7E40.

So the 2301 table uses **ALLOC = 0x141AE8C80, DEALLOC = 0x141AE8C70**.  Using the
brief's values would make the stub call the deallocator for its two allocations.

## Other derived details

* STYLE_SLOT (read) = **0x1F0**: 0x140C8CE29 `0f b6 84 24 f0 01 00 00`
  (`movzx eax, byte [rsp+0x1F0]`), and 0x140C8CE3C `jne 0x140C8D2FE` reaches the
  hook when the style != 1.
* STYLE_WRITE_SLOT = **0x68**: the hook site's own `c7 44 24 68 00...`.
  (Both slots equal the 2103 ones - no shift.)
* Palette stub: the 2103 hand-assembled stub is re-linked field by field
  (`_relink_palette_stub`), sharing its field descriptor with the verifier
  (`_palette_fields`): 1.0f cave+0x1F, 255.0f cave+0x23 (x3), selector
  0x1434211FF, table cave+0x241, roundf 0x1426254F0 (x3), resume 0x1406B7F64.
  `_verify_palette_stub_2103` is kept as a wrapper over the build-parameterised
  `_verify_palette_stub`.
* The task's parenthetical `tls_padding+0x19F` for the selector does not add up
  (0x143421010 + 0x19F = 0x1434211AF); 0x1434211FF is tls_padding + 0x1EF, the
  last byte of the 0x1F0-byte padding.  The absolute VA is used as given.

## Verification

`python -m unittest _re.test_styled_chat_1207` -> `Ran 11 tests ... OK`
(all four builds: 1602, 2001, 2103, 2301).

Dry-run 2301:
`Verified 18 patches from 5 mod(s), skipped 15` (was 7/4/16 before; no
`skipped styled-chat-format`).

Dry-run 2103:
`Verified 115 patches from 19 mod(s), skipped 1` (unchanged behaviour; the
native `styled_chat_format.format` hook still supersedes stub/stub-extra/hook).
