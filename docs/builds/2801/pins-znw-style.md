# 2801 pin table - znw style group (`hub_online_list_style`, `hub_night_vision`, `hub_speed`, `superflat_plain`)

Port of the four server-owned clientside mods in `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`
from build 2301 (`2026122301`) to build 2801 (`2026122801`).  This is the byte-patch (Python
table) half; the native hook half is in `docs/builds/2801/native-hooks-znw-style.md`.

Target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, PE timestamp 1798602158, ImageBase `0x140000000`.
Ported from: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
54,808,064 bytes.

Every 2801 `original` below was read from the 2801 exe at the 2801 VA (or PE header offset)
with pefile; the 2301/2103/1602 tables were not changed.  The 2801 entries live in each
module's `BUILDS["2801"]`; each mod's `mods(source)` builds the same patch list that a direct
`patch_image(source)` applies.

## Byte patches

`2801 bytes` is the 2801 original at the 2801 site; the 2801 patch is named in the evidence
column (full bytes for the long cave patches are in the appendix).

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| hub-online-list-style | wrapper | 0x142626950 | cave | **0x142DCD4D0** | `00` x 98 (0x62) | no .pdata function (text_padding + 0) | 2801 `text_padding` + 0 (`caves.py`); 98-byte wrapper relinked for 2801: calls name-style `0x141A36160` and stores to `0x143D0D1E8` / `+4`. The previous 2801 table had the four RIP-relative `mov dword [rip+disp], imm32` displacements 4 bytes too high (they targeted `GLOBALS+4`/`+8`); corrected to `e3fcf300`, `ddfcf300`, `cafcf300`, `c4fcf300`. Patch in appendix. |
| hub-online-list-style | call-hook | 0x1400B99C9 | ambiguous (0x14000105A, 0x1400010B9, 0x1400010D5; generic `e8`) | **0x1400CB280** | `e8dbae9601` (`call 0x141A36160`) | `0x14008EBB0..0x1400EA1EB` (Online-list row loop) | 2801 call at `0x1400CB280`, resume `0x1400CB285` (`mov rdx,[rsp+0xca0]`); its target `0x141A36160` is the 2801 twin of the 2301 name-style `0x140C8CDA0`; patch `e84b22d002` = call `0x142DCD4D0` (the 2801 wrapper). |
| hub-online-list-style | main-color | 0x140C8D1E7 | not_found | **0x141A365A7** | `418daeffffff00` (`lea ebp,[r14+0xffffff]`) | `0x141A36160..0x141A36C5B` (name-style) | Patch `8b2d3b6c2d0290` = `mov ebp,[rip+0x143D0D1E8]`; target computed as `0x141A365A7 + 6 + 0x022D6C3B = 0x143D0D1E8`. |
| hub-online-list-style | shadow-color | 0x140C8D25C | not_found | **0x141A3661C** | `4181ce3f3f3f00` (`or r14d,0x3f3f3f`) | `0x141A36160..0x141A36C5B` (name-style) | Patch `448b35c96b2d02` = `mov r14d,[rip+0x143D0D1EC]`; target `0x141A3661C + 7 + 0x022D6BC9 = 0x143D0D1EC`. |
| hub-online-list-style | color-globals | 0x1434211E8 | cave | **0x143D0D1E8** | `0000000000000000` (8 bytes) | no .pdata function (tls_padding + 0x1D8) | 2801 `tls_padding` + 0x1D8; patch `ffffffff3f3f3fff`: little-endian u32 `0xFFFFFFFF` (main, opaque white) followed by u32 `0xFF3F3F3F` (shadow, opaque dark gray). |
| hub-night-vision | data-executable | off 0x1D4 | unchanged | **off 0x1D4** | `400000c0` | PE section header `.data` Characteristics | Patch `400000e0` (sets `IMAGE_SCN_MEM_EXECUTE`, same bytes as 2301). |
| hub-night-vision | bss-state-space | off 0x258 | ambiguous (0x143B6BB26, 0x143B835DE, 0x143BA4DA7) | **off 0x258** | `40060000` (.bss VirtualSize 0x640) | PE section header `.bss` | Patch `80060000` (.bss VirtualSize 0x680); the state word lives at `0x143D06A20` = `bss_nv_state + 0x20` (2301 `0x14341AA20`, 2103 `0x143433A20`). |
| hub-night-vision | max-effect-duration | 0x1426CD028 | moved -> 0x142E782C8 (**wrong**) | **0x142E78324** | `00000041` (8.0f) | data constant read by apply routine `0x14026E530` | Patch `00007042` (60.0f). `0x142E782C8` is `9a99193f` = 0.6f, not the ceiling; `0x142E78324` is `00000041` = 8.0f, the 2801 twin of the 2301 constant. |
| hub-night-vision | stub | 0x1426BF948 | cave | **0x142E68778** | `00` x 61 (0x3D) | no .pdata function (data_padding + 8) | 2801 `data_padding` + 8; 61-byte stub (the 2301 stub rebased: displaced store, realm byte `0x40D0`, 16-bit state `0x143D06A20`, interval 400, one apply call `0x14026E530` with id 4, resume `0x1403E629D`). Full stub in appendix. |
| hub-night-vision | hook | 0x140342816 | not_found | **0x1403E6294** | `f3410f118ff8bc0100` (`movss [r15+0x1BCF8],xmm1`) | `0x1403D5970..0x140413049` (simulation tick) | Patch `e9df24a80290909090` = jmp `0x142E68778` (stub). It sits immediately after the speed stat store `0x1403E628B` (`movss [r15+0x1BCF4],xmm0`); resume `0x1403E629D` (`mov rcx,[r15+0x19b48]`). |
| hub-speed | map-tls-padding | off 0x2A8 | unchanged | **off 0x2A8** | `10000000` (.tls VirtualSize 0x10) | PE section header `.tls` | Patch `00020000` (.tls VirtualSize 0x200). |
| hub-speed | tls-executable | off 0x2C4 | unchanged | **off 0x2C4** | `400000c0` | PE section header `.tls` Characteristics | Patch `400000e0` (sets `IMAGE_SCN_MEM_EXECUTE`). |
| hub-speed | stub | 0x143421010 | cave | **0x143D0D010** | `00` x 409 (0x199) | no .pdata function (tls_padding + 0) | 2801 `tls_padding` + 0 (file offset `0x3D08E10`); the 0x199-byte 2801 stub is the 2301 stub relinked: dispatcher `0x1404B0020`, resume `0x14008A3BF`, epilogue `0x14008A808`, stat resume `0x1403E6294`, printer `0x1403C5F60`, creative byte `0xD814`, realm `0x40D0`, speed stat `0x1BCF4`. Full stub in appendix. |
| hub-speed | chat-hook | 0x140078F1A | moved -> 0x14008A3BA | **0x14008A3BA** | `e8615c4200` (`call 0x1404B0020`) | `0x14008A310..0x14008CA0D` (chat-submit) | Patch `e9512cc803` = jmp `0x143D0D010` (stub). Resume `0x14008A3BF` (`test al,al`); `jne 0x14008A808` at `0x14008A3C1` gives the success epilogue `0x14008A808`. The 2301 chat chain moved as a block (+0x114A0: 2301 `0x140078F1A` -> 2801 `0x14008A3BA`). |
| hub-speed | stat-hook | 0x14034280D | not_found | **0x1403E628B** | `f3410f1187f4bc0100` (`movss [r15+0x1BCF4],xmm0`) | `0x1403D5970..0x140413049` (simulation tick) | Patch `e9c06e920390909090` = jmp `0x143D0D150` (stub + 0x140). Resume `0x1403E6294` (`movss [r15+0x1BCF8],xmm1`, the night-vision hook). |
| superflat-plain | plain-flat-builder | 0x1407FD660 | ambiguous (0x140004A60, 0x140004930, 0x140004790; generic prologue) | **0x141A94F90** | `415741564155` (`push r15; push r14; push r13`) | `0x141A94F90..0x141A96D20` (flat_world_with_features) | Patch `e9fbe6ffff90` = jmp `0x141A93690; nop` (`flat_world` 2801). The 2801 dims builder calls `0x141A94F90` at `0x14200B19E`; `0x141A94F90` calls `0x141A93690` at `0x141A9501A`. |
| superflat-plain | no-back-sign | 0x1417BEEF6 | moved -> 0x14200B716 | **0x14200B716** | `48c786a817000001000000` (`mov qword [rsi+0x17A8],1`) | `0x14200B0E0..0x14200B8AD` (dims preview builder) | Patch `48c786a817000000000000` (zeros the result's sign-entry Vec length). 2301 field `+0x1868`, 2801 field `+0x17A8` (`mov qword ptr [rsi+0x17a8], 1` at `0x14200B716`). |

## Appendix - long 2801 patches

`hub_online_list_style` wrapper (98 bytes at `0x142DCD4D0`, `text_padding + 0`):

```text
807c24380275564883ec488b442470894424208a442478884424288b84248800000089442438c644243000c705e3fcf300ff8c00ffc705ddfcf3003f2300ffe84c8cc6fec705cafcf300ffffffffc705c4fcf3003f3f3fff4883c448c3e92e8cc6fe
```

`hub_night_vision` stub (61 bytes at `0x142E68778`, `data_padding + 8`):

```text
f3410f118ff8bc01004c8d1d98e2e9004180bfd04000000175186641ff0b79186641c70390014c89f9b204e8885d40fdeb0631c066418903e9e8da57fd
```

`hub_speed` stub (409 bytes at `0x143D0D010`, `tls_padding + 0`):

```text
4883ff080f82810000008a063c2e74043c2f75778b46010d202020203d7370656575680fb6460583c8203c64755d807e06207557807e07317251807e0735774b4883ff08740b8a46083c2074043c09753a80bb14d800000074310fb6460783e830f30f2ac04c8d1d84000000f3410f1103488d158000000041b80d0000004889d9e8ca8e6bfce96dd737fc4889d94889f24989f8e8772f7afce911d337fc0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000803fffffffffc2a7615370656564207365742e000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000415241534c8d1da5ffffff458b97d0400000453b5304741f458953044c8d1d8dffffff41c7030000803f4183fa01750741c703000000404c8d1d72fffffff3410f1013415b415af30f59d0f3410f1197f4bc0100e9eb906dfc
```

## Notes on the 2801 table fixes

- `hub_online_list_style_1602.py`: besides the 2801 `BUILDS` entry, the
  per-build `MAIN_COLOR_ORIGINAL` (`418daeffffff00`) / `SHADOW_COLOR_ORIGINAL`
  (`4181ce3f3f3f00`) were added and `patch_image()` / `mods()` now read them
  through `table` (the 2301/1602 values stay the module defaults). The 2801
  wrapper's RIP-relative stores were corrected to reach `GLOBALS` and
  `GLOBALS+4` exactly.
- `hub_night_vision_1602.py`: the 2801 table's `.bss` VirtualSize patch is
  `0x640 -> 0x680` (`40060000 -> 80060000`); the state address
  `0x143D06A20` is `bss_nv_state + 0x20`, and the stub is the 61-byte 2301
  layout rebased to `0x142E68778`.
- `hub_speed_1602.py`: the 2801 table is the 2301 stub relinked at
  `0x143D0D010` (same 0x199-byte layout, stat part at `+0x140`, factor at
  `+0xF0`, last realm at `+0xF4`).
- `superflat_plain_1602.py`: the 2801 `PATCHES` are the 2801 twins of the two
  byte patches; the 2801 dims builder is `0x14200B0E0`, and the camp builder
  call before the wipe hook is `0x141007860` (the 2801 twin of the 2301
  `0x141912e10`).

## Verification

- Rust crate test (pebble_native, `PEBBLE_EXTRA_MODS` = the znw_pb-server
  `mods` root): `cargo test --release` -> `test result: ok. 426 passed; 0
  failed; 0 ignored` for the lib tests, `2 passed; 0 failed` for the contract
  test, `0 passed; 1 ignored` for doc-tests.
- znw tests (`PYTHONPATH` = the pebble-re root, each mod's `tests/test_<mod>.py`):
  - `mods/hub_online_list_style/tests/test_hub_online_list_style.py`:
    `Ran 3 tests ... OK` (includes the 2801 wrapper layout and both colour
    patches).
  - `mods/hub_night_vision/tests/test_hub_night_vision.py`:
    `Ran 6 tests ... OK (skipped=3)` (the skips are the absent 1602/2001/2103
    executables).
  - `mods/hub_speed/tests/test_hub_speed.py`: `Ran 13 tests ... OK`.
  - `mods/superflat_plain/tests/test_superflat_plain.py`:
    `Ran 5 tests ... OK (skipped=1)` (2301 exe absent).
- `python -m _re.native_check` for all 8 hooks and their `@2801` twins
  (172 cases, 1226 field comparisons): **1226 PASS, 0 FAIL**, see
  `docs/builds/2801/native-hooks-znw-style.md`.
- Launcher dry run (from pebble-re, with `PEBBLE_EXTRA_MODS` = the znw
  `mods` root):

  ```powershell
  $env:PEBBLE_EXTRA_MODS='C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'
  python -m mods.clientside.src.launcher --dry-run --game 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe' --native-mods all
  ```

  `pbmod.apply_mods` accepted every 2801 byte patch (all four mods built and
  applied).  The run then stops in `native_mods.verify_sites` on other
  groups' rows only: `chat_notice.dispatch` at `0x140341aa1` (still using
  2301 bytes) and `hub_potlings.immune` at `0x140ce211f` (still using 2301
  bytes) - neither is part of this group.  The 8 hooks of this group pass
  `verify_sites` (checked directly: `verify_sites checked 8 hooks on 2801`).

## Unverified / unresolved

- No live client was launched (per the brief); in-game behaviour on 2801
  remains for the primary's live ladder.
- The full launcher dry run cannot print its final `Verified ...` line until
  the `chat_notice` and `hub_potlings` groups finish their 2801 manifests.
