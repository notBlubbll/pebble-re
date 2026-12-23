# unlock_1207: 2301 port (creative-unlocker, test-realm, tpa-unlocker)

Source of truth: 2301 `Pebble.exe`
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
ImageBase 0x140000000. Every `original` byte string below was read out of that exe
(never copied from an older table) and re-checked byte-for-byte by
`_re/test_clientside_unlock_1207.py::Build2301Tables`.

2103 reference exe:
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`,
SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`.

## How the sites were found

1. Disassembled each drift candidate (and the brief's anchors) with capstone
   (`disx.py`) and read the branch plus the `cmp`/`mov` operand in front of it.
2. For the creative inventory, walked the whole gate chain of the 2301 function
   from its prologue down to the silent deny block, so gate-15 (which the drift
   report called *ambiguous*) falls naturally between gate-14 and gate-16.
3. For the tpa sites the drift report said *not_found*, so confirmed the exact
   byte string with a masked scan (`myscan.py`) - each is a single hit:
   - `80b908b5000001` -> 0x140105A8D (visit helper)
   - `440fb6b808b50000` -> 0x14040EC9C (friends-panel flag)
   - `80b808b5000000` -> 0x14041223B (friends-panel gate)
   - `83bb10b5000001` -> 0x140401014 (home gate cmp)
   - `80b940af000001` -> 0x1401A2969 (test owner cmp)

No client was launched or debugged.

## Client field shifts (2103 -> 2301), each proven at its own instruction

| field | 2103 | 2301 | delta | instruction that proves it |
|---|---:|---:|---:|---|
| mirror capability (`.tpa`, `/visit`, friends) | 0x6CF8 | **0xB508** | +0x4810 | `cmp byte [rbx+0xB508],0` @ 0x140400136; `[rcx+0xB508]` @ 0x1401053C7, 0x1401058DB, 0x140105A8D; `[rax+0xB508]` @ 0x14040EC9C, 0x14041223B |
| home mirror state | 0x6D00 | **0xB510** | +0x4810 | `cmp dword [rbx+0xB510],1` @ 0x140401014; `[rdx+0xB510]` @ 0x14046C800/0x14046C80E |
| test owner byte | 0x6730 | **0xAF40** | +0x4810 | `cmp byte [rcx+0xAF40],1` @ 0x1401A2969 |
| test owner pointer | 0x6728 | **0xAF38** | +0x4810 | `cmp qword [rcx+0xAF38],0` @ 0x1401A2975 |
| test owner latch | 0x6735 | **0xAF45** | +0x4810 | `mov byte [rsi+0xAF45],1` @ 0x1401A297F |
| creative mode | 0xB294 | **0xFB9C** | +0x4908 | `movzx eax,[rbx+0xFB9C]` @ 0x1403FF936; `[rbx+0xFB9C]` @ 0x1403FFEF4, 0x1403FFF22; `[r14+0xFB9C]` @ 0x14046C766 |
| operator flag | 0xB297 | **0xFB9F** | +0x4908 | `cmp byte [rbx+0xFB9F],0` @ 0x1403FF941 |
| creative latch | 0xB295 | **0xFB9D** | +0x4908 | `cmp byte [rdx+0xFB9D],1` @ 0x14046C7D9 |
| creative extra | 0xB298 | **0xFBA0** | +0x4908 | `cmp byte [rdx+0xFBA0],0` @ 0x14046C829 |
| time permission | 0x6852 | **0xB062** | +0x4810 | `cmp byte [rbx+0xB062],1` @ 0x1403FFF2B |
| fly capability | 0x1A389 | **0x1A541** | +0x1B8 | `cmp byte [rdx+0x1A541],0` @ 0x14046C774 |
| fly toggle | 0x1A38A | **0x1A542** | +0x1B8 | `cmp byte [rdx+0x1A542],0` @ 0x14046C781 |
| (creative gate 4 field) | 0xBFA8 | **0x108E0** | +0x4938 | `cmp byte [rdx+0x108E0],0` @ 0x14046C78E |
| (creative gate 5 field) | 0x6F28 | **0xB768** | +0x4840 | `mov rax,[rdx+0xB768]` @ 0x14046C79B; also 0x140412221 |
| (creative gate 6 field) | 0x6EE8 | **0xB728** | +0x4840 | `mov rax,[rdx+0xB728]` @ 0x14046C7AB |
| (creative gate 7 field) | 0x6F08 | **0xB748** | +0x4840 | `mov rax,[rdx+0xB748]` @ 0x14046C7BB; also 0x14040ECD2 |
| (creative gate 14 field) | 0x6EE0 | **0xB720** | +0x4840 | `cmp byte [rdx+0xB720],1` @ 0x14046C817 |
| (creative gate 15 field) | 0x4AF8 | **0x92D8** | +0x47E0 | `cmp byte [rdx+0x92D8],0` @ 0x14046C820 |
| connection object | 0x6A48 | **0xB258** | +0x4810 | `lea rax,[rdx+0xB258]` @ 0x14046C7E2 |

The patches that encode a field inside their own original bytes are the
visit-helper and friends-panel ones (`0xB508`), so those shifts are load-bearing;
the rest are context documented for the next port.

## creative-unlocker

### command dispatcher (drift candidates, confirmed by disassembly)

| patch | 2301 VA | 2301 bytes | 2103 VA |
|---|---|---:|---:|
| operator-block-creative | 0x1403FF93F | `75 48` (jne after `cmp al,1` on `[rbx+0xFB9C]`) | 0x14040066F |
| operator-block-flag | 0x1403FF948 | `74 3F` (je after `cmp [rbx+0xFB9F],0`) | 0x140400678 |
| day-night-creative | 0x1403FFEFB | `74 2E` (je after `cmp [rbx+0xFB9C],1`) | 0x140400C2B |
| time-weather-mode | 0x1403FFF29 | `74 2D` (je after `cmp [rbx+0xFB9C],0`) | 0x140400C59 |
| time-weather-permission | 0x1403FFF32 | `75 24` (jne after `cmp [rbx+0xB062],1`) | 0x140400C62 |
| visit-mirror | 0x14040013D | `0F 84 2C 1F 00 00` (je after `cmp [rbx+0xB508],0`) | 0x140400E6D |
| local-dispatch-in-test-realm | 0x1403FFF52 | `0F 84 D8 00 00 00` (je 0x140400030) | 0x140400C82 |

The `local-dispatch` replacement `E9 D9 00 00 00 90` jumps to the same
0x140400030 (0x1403FFF57 + 0xD9).

### creative inventory function 0x14046C6F0 (2103 0x14046D8C0, -0x11D0)

Deny block: 0x14046C845 (`mov byte [rcx+0x1C],0xFF; jmp 0x14046C74F`).

| patch | 2301 VA | 2301 bytes |
|---|---|---:|
| gate-1 | 0x14046C76E | `0F 85 D1 00 00 00` |
| gate-2 | 0x14046C77B | `0F 84 C4 00 00 00` |
| gate-3 | 0x14046C788 | `0F 85 B7 00 00 00` |
| gate-4 | 0x14046C795 | `0F 85 AA 00 00 00` |
| gate-5 | 0x14046C7A5 | `0F 85 9A 00 00 00` |
| gate-6 | 0x14046C7B5 | `0F 85 8A 00 00 00` |
| gate-7 | 0x14046C7C5 | `75 7E` |
| gate-8 | 0x14046C7CE | `75 75` |
| gate-9 | 0x14046C7D7 | `75 6C` |
| gate-10 | 0x14046C7EC | `74 57` |
| gate-11 | 0x14046C7FB | `74 48` |
| gate-12 | 0x14046C80A | `75 0B` |
| gate-13 | 0x14046C815 | `74 2E` |
| gate-14 | 0x14046C81E | `75 25` |
| gate-15 | 0x14046C827 | `74 1C` (drift said ambiguous; fixed by the chain: gate-14 -> gate-15 -> gate-16) |
| gate-16 | 0x14046C830 | `74 13` |
| hard-deny-1 (MINECART 0x13A) | 0x14046C89C | `74 A7` |
| hard-deny-2 (WIZARD_HAT 0x27D bitmap) | 0x14046C885 | `48 BA 01 00 58 01 82 00 00 00` |

Catalogue: the function does `lea r8,[rip+0x29BAA20]` at 0x14046C859, next
instruction 0x14046C860, so the table base is **0x142E27280**. In 2103 the same
`lea r8` resolves to 0x142EB1E90, which is exactly the value the 2103 table
pins - so 0x142E27280 is the correct 2301 equivalent. (The brief's
0x142E2727D is 3 bytes lower, i.e. inside the preceding name strings; it does
not match any instruction.) The table holds 755 contiguous 0x60-byte entries
(id field at `base + id*0x60 - 0x10`, ids 1..755), same count as 2103.

## test-realm

/test handler **0x1401A2960** (2103 0x1401A3420):

```
0x1401a2969  80b940af000001     cmp byte ptr [rcx + 0xaf40], 1
0x1401a2970  7514               jne 0x1401a2986
```

Patch `test-realm-owner-gate` at **0x1401A2970**, original `75 14` -> `90 90`.

## tpa-unlocker

| patch | 2301 VA | 2301 bytes | how found |
|---|---|---:|---|
| tpa-mirror-gate | 0x1401053CE | `74 0A` (je after `cmp [rcx+0xB508],0` @ 0x1401053C7) | drift candidate, disasm |
| tpa-send-helper-mirror-gate | 0x1401058E2 | `75 18` (jne after `cmp [rcx+0xB508],0` @ 0x1401058DB) | drift candidate, disasm |
| visit-helper-mirror-gate | 0x140105A8D | `80 B9 08 B5 00 00 01 75 22` | masked scan, unique hit |
| home-mirror-gate | 0x14040101B | `74 18` (je after `cmp dword [rbx+0xB510],1` @ 0x140401014) | drift candidate, disasm |
| friends-panel-mirror-flag | 0x14040EC9C | `44 0F B6 B8 08 B5 00 00` | masked scan, unique hit |
| friends-panel-mirror-gate | 0x14041223B | `80 B8 08 B5 00 00 00` | masked scan, unique hit |

## Verification

- 2301 dry-run: `Verified 39 patches from 7 mod(s), skipped 13`; none of
  creative-unlocker / test-realm / tpa-unlocker is skipped, and `--list --build
  2301` prints all three with `target build 2026122301`.
- 2103 dry-run: `Verified 115 patches from 19 mod(s), skipped 1` (only
  v-trigger, unrelated).
- `python -m unittest _re.test_clientside_unlock_1207 -v`: 19 tests, OK
  (7 skipped: no installed 1602 exe, plus two intentional build skips).
