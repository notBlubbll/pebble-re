# 2801 pin table - chat_notice, hub_potlings

Port of the znw clientside mods `chat_notice` and `hub_potlings` from build
2301 (`2026122301`) to build 2801 (`2026122801`), 2026-12-31.

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. Ported from 2301
(`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`).
Every `original` was read from the 2801 exe with pefile at the 2801 VA.

## Pin table

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function / cave | evidence |
|---|---|---:|---|---:|---|---|---|
| chat-notice | map-reloc-padding | 0x1400002f8 | not_found | 0x1400002f8 | `1ce60100` -> `00e80100` | `.reloc` section header (file offset 0x2f0) | `.reloc` VA `0x143d1d000`, VirtualSize `0x1e61c`, RawSize `0x1e800`; header +8 = VirtualSize, +0x24 = Characteristics |
| chat-notice | reloc-executable | 0x140000314 | unchanged | 0x140000314 | `40000042` -> `40000062` | `.reloc` Characteristics | sets `IMAGE_SCN_MEM_EXECUTE` |
| chat-notice | stub | 0x142ed5f08 | cave | 0x143748968 | 119-byte stub | `rdata_chat_notice` `0x1437488d8` + 0x90 | zero run `0x143748968..0x143748a18` (`network_timeout` at +0x140) |
| chat-notice | helper | 0x142ed5890 | cave | 0x143745908 | 101-byte helper | `rdata_block` `0x143745391` + 0x577 | zero run `0x66`; `lea r11 -> 0x1437446f8`, `call 0x14228f840`, `jmp stub+0x6a` |
| chat-notice | marker-ret-stub | 0x142718898 | cave | 0x143744778 | `00` -> `c3` | `rdata_markers` + 0x80 | inside the 0x140-byte zero run |
| chat-notice | marker-table-10..1f | 0x142718818 + i*8 | cave | 0x1437446f8 + i*8 | `8000000000000000` | `rdata_markers` + i*8 | 16 slots, table-relative offsets |
| chat-notice | hook | 0x1403d3e31 | ambiguous | 0x14048061b | `488b842468010000` (`mov rax,[rsp+0x168]`) | dispatch function `0x140473bf0..0x1404afbb9` | resume `0x140480623` (`8338ff`); next message `0x140476358` (`lea rax,[rdi+0x160]`, message stride `0x150 -> 0x160`); the message cap/ptr/len slots `0x2c8/0x2d0/0x2d8` are read right after |
| hub-potlings | stub | 0x143127a08 | cave | 0x1439b4878 | 922-byte stub | `rdata_potlings` + 0 | zero run `0x3cc` |
| hub-potlings | marker-11 | 0x142718820 | cave | 0x143744700 | `8001270000000000` | `rdata_markers` + 0x08 | table-relative offset to the stub `0x1439b4878` |
| hub-potlings | marker-12 | 0x142718828 | cave | 0x143744708 | `8001270000000000` | `rdata_markers` + 0x10 | same stub |
| hub-potlings | marker-16 | 0x142718848 | cave | 0x143744728 | `ec7c5c0000000000` | `rdata_markers` + 0x30 | table-relative offset to the spawn stub `0x143d0c3e4` |
| hub-potlings | spawn-stub | 0x1434203e4 | cave | 0x143d0c3e4 | 277-byte stub | `idata_padding` `0x143d0c2fc` + 0xe8 | `0x1c` bytes file-backed, the rest is the mapped tail |
| hub-potlings | spawn-stub-tail | 0x143420400 | cave | 0x143d0c400 | 249 bytes | `idata_padding` + 0x104 | `mapped: true` (memory mode only) |

## Client offsets and addresses, 2301 -> 2801

| role | 2301 | 2801 |
|---|---:|---:|
| realm kind | 0xb510 | 0x40d0 |
| registry | 0x3a80 | 0x10af0 |
| mob container / ptr / len | 0x4c0 / 0x4d8 / 0x4e0 | **unchanged** (`0x4c0` / `0x4d8` / `0x4e0`) |
| record stride / kind / id | 0x360 / 0x356 / 0x338 | 0x390 / 0x37f / 0x360 |
| record y / z | 0x1d4 / 0x1d8 | 0x1f8 / 0x1fc |
| dispatch hook / resume / next message | 0x1403d3e31 / 0x1403d3e39 / 0x1403d2612 | 0x14048061b / 0x140480623 / 0x140476358 |
| message cap / ptr / len | 0x258 / 0x260 / 0x268 | 0x2c8 / 0x2d0 / 0x2d8 |
| client slot / arm slot / displaced register | 0x40 / 0xd8 / `r13` | 0x40 / 0x168 / `rax` (volatile, so `SKIP_R13_SLOT` is 0) |
| printer / deallocator | 0x14032b0a0 / 0x141ae8c70 | 0x1403c5f60 / 0x14228f840 |
| stub / helper / marker table / ret | 0x142ed5f08 / 0x142ed5890 / 0x142718818 / 0x142718898 | 0x143748968 / 0x143745908 / 0x1437446f8 / 0x143744778 |
| mob spawner / record drop | 0x140aeb110 / 0x14061e7f0 | 0x1411bac70 / 0x140774a00 |

The mob Vec header did not move on 2801. The drift report's `0x4d8 -> 0x590`
and `0x4e0 -> 0x598` rows are float fields, not the Vec. The 2801 spawn caller
(`0x14017f760..0x14018066a`, the twin of 2301 `0x14013de30..0x14013ed03`) reads:

```text
0x14017fcf3  lea rcx, [rbx + 0x4c0]              ; container
0x14017fcfa  lea rdx, [rbx + 0x10af0]            ; registry
0x14017fd07  call 0x1411bac70                    ; spawner
0x14017fd0c  mov rdx, qword ptr [rbx + 0x4e0]    ; len
0x14017fd1c  mov rcx, qword ptr [rbx + 0x4d8]    ; ptr
0x14017fd23  imul rax, rax, 0x390                ; stride
0x14017fd2a  mov ebp, dword ptr [rcx + rax + 0x360]  ; id
0x140774bb3  call 0x140774a00                    ; per-record drop
0x140774bb8  add rbx, 0x390
```

## Verification

- znw tests: chat_notice 23 tests OK; hub_potlings 27 tests OK (8 skipped: the
  older builds are not installed).
- `cargo test --release chat_notice`: 19 passed; `hub_potlings`: 9 passed.
- Launcher dry run on 2801: `--native-mods all` `Verified 131 patches from 21 mod(s)`,
  `native: 49 hooks from 22 mods`; `--no-native` `Verified 162 patches`.
