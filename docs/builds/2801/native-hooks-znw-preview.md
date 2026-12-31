# 2801 native hook table - hub_preview

The five hooks of the znw_pb-server-owned native mod `hub_preview`
(`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods\hub_preview\native`),
ported from 1602 to build 2801 (`2026122801`):
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`. The 2301 reference is
`C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`, SHA-256
`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
54,808,064 bytes.

Every 2801 `original` was read from the 2801 exe at the 2801 VA;
`native_mods.verify_sites` checks all five against the raw 2801 image and
`native_mods.check_displaced` accepts the one displaced non-call stream (the
7-byte `section_block` site). The hooks keep their 1602 ids and are selected
for 2801 through `native/manifest-2801.json` (`"builds": ["2801"]`), which
replaces the base `manifest.json` for that build. The 1602 manifest is
untouched: one compiled DLL serves every build, and every per-build value is a
manifest `slots` key with the rule **slot 0 = the 1602 constant**.

## Function pairing (verified, corrects the earlier candidate notes)

| what | 1602 | 2301 | 2800 -> 2801 |
|---|---|---|---|
| preview function | `0x140196E40..0x140199C64` (two functions) | `0x1401E4FB0..0x1401E6DD4` + `0x1401E6DE0..0x1401E802C` | **`0x140254610..0x140256414` + `0x140256420..0x14025798F`** |
| column presence accessor | `sub_1400F1180` (in `0x1400F0F90..0x1400F1598`) | `0x140119F60..0x14011A09E` (0x13E bytes) | **`0x140155600..0x14015573E`** (0x13E bytes) + identical copy **`0x1416DE7B0..0x1416DE8EE`** |
| section-record accessor | `0x1417009F0` (in `0x141700930..0x141700A1D`) | `0x141923B60..0x141923C4B` (0xEB bytes) | **`0x141003090..0x14100314D`** (0xBD bytes) - **not called** by the 2801 preview (inlined) |
| modified-section check | - | `0x1418B8380..0x1418B8516` | `0x1410179E0..0x141017B76` (called at `0x14025525C`) |

Corrections to the earlier notes:

- On 2301 the preview is **not** `0x140196DF0..0x1401978E6` /
  `0x140197F10..0x14019950D`; it is the function the 2301 source map labels
  `src/multiplayer/portal_preview.rs:200` (`0x1401E699A`), and it makes the four
  column calls and the one section-record call listed below. The 2301
  section-column accessor is `0x140119F60` (`src/world/streamed.rs`, verified
  by decompilation: reads world `+0x1320`, `+0x1860`, `+0x1844`, `+0x1330`,
  `+0x1328`), not `0x1400F0F90` (on 2301 that is a `portal_use.rs` function);
  the 2301 section-record accessor is `0x141923B60` (reads world `+0xAC8` /
  `+0xAD0`, `+0x1844`, `+0x1860`), not `0x141700930` (a save parser on 2301).
- The shape-pair candidate `0x1401E5C00..0x1401E7131` is the twin of the
  unrelated 2301 function `0x140197F10` (math/panic callees, no world accessor
  - 0.596 overlap), not the preview. The real 2801 preview pairs with 2301
  `0x1401E4FB0..0x1401E6DD4` at 0.633 overlap, is 0x1E04 + 0x156F bytes, and
  has the identical three-map-lookup / budget / draw / fog structure in Zword.
- The 2801 column accessor twin is `0x140155600` (+ duplicate `0x1416DE7B0`),
  not `0x140115680..0x140115CC8` (an inventory-related function).

The world offsets behind the 2801 accessors are the drift values in
[`offsets.md`](offsets.md) / `_re/offset_drift_2801.json`:
`0x1844 -> 0x1784` (353 sites), `0x1860 -> 0x17A5` (299),
`0x1320 -> 0x1108` (24), `0x1328 -> 0x1110` (15), `0x1330 -> 0x1118` (14),
`0xAC8/0xAD0 -> 0x8A8/0x8B0` (the 2801 section accessor and the inlined preview read).

## Per hook

| mod | hook | 1602 VA | 2301 VA | 2301 original | 2801 VA | 2801 original | 2801 resume | function | evidence |
|---|---|---|---:|---:|---|---:|---|---:|---|---|
| hub_preview | `hub_preview.section_count` | 0x1401976D2 | 0x1401E5842 | `e81947f3ff` (`call 0x140119f60`) | **0x140254EC7** | `e83407f0ff` (`call 0x140155600`) | 0x140254ECC | `0x140254610..0x140256414` | budget loop: `mov edx,[rax+r13*4]` / `mov r8d,[rax+r13*4+8]` / `mov rcx,[rsp+0x48]` / `call 0x140155600` / `test al,al; je ...`; 2301 twin `0x1401E5842` in `src/multiplayer/portal_preview.rs:200`, 1602 `0x1401976D2` (`call 0x1400F1180`, `manifest.json`) |
| hub_preview | `hub_preview.section_draw` | 0x140197A73 | 0x1401E5BE3 | `e87843f3ff` (`call 0x140119f60`) | **0x140255230** | `e8cb03f0ff` (`call 0x140155600`) | 0x140255235 | `0x140254610..0x140256414` | column read before the drawn-block lookup: `mov edx,edi` / `mov r8d,ebp` / `mov rcx,[rsp+0x48]` / `call 0x140155600` / `test al,al; je 0x140255210`; 2301 twin `0x1401E5BE3`, 1602 `0x140197A73` |
| hub_preview | `hub_preview.section_block` | 0x140197ACB | 0x1401E5C3B | `e820df7301` (`call 0x141923b60`) | **0x1402552D1** | `438d04c64863c8` (`lea eax,[r14+r8*8]; movsxd rcx,eax`) | 0x1402552D8, skip 0x1402552F8 | `0x140254610..0x140256414` | see below - the 2801 preview inlines the record lookup, so this is an **`Entry::Jmp`** hook |
| hub_preview | `hub_preview.section_fog_near` | 0x14019834D | 0x1401E64BD | `e89e3af3ff` (`call 0x140119f60`) | **0x140255B9B** | `e8108c4801` (`call 0x1416de7b0`) | 0x140255BA0 | `0x140254610..0x140256414` | near fog probe in the `if flag != 0` branch: `mov edx,[rdi]` / `mov r8d,[rdi+8]` / `mov rcx,[rsp+0x48]` / `call 0x1416de7b0` (identical second copy of the column accessor); 2301 twin `0x1401E64BD`, 1602 `0x14019834D`; 2001 near `0x1401E161D` |
| hub_preview | `hub_preview.section_fog_far` | 0x14019840C | 0x1401E657C | `e8df39f3ff` (`call 0x140119f60`) | **0x140255B00** | `e8fbfaefff` (`call 0x140155600`) | 0x140255B05 | `0x140254610..0x140256414` | far fog probe in the `else` branch: `mov edx,[r13]` / `mov ecx,[r13+4]` / `mov r8d,[r13+8]`, the abs-diff <= 1 test, `mov rcx,[rsp+0x48]` at `0x140255AFB`, `call 0x140155600` / `test al,al; jne ...`; 2301 twin `0x1401E657C`, 1602 `0x14019840C`; 2001 far `0x1401E16DC` |

Note on the near/far naming: on 2001 and 2301 the near call precedes the far
call (`0x1401E16DC - 0x1401E161D = 0xbf`,
`0x1401E657C - 0x1401E64BD = 0xbf`). On 2801 the basic-block order is flipped,
so the near twin is the higher address `0x140255B9B` (the
`if flag != 0` branch, matching 2301 `0x1401E64BD`) and the far twin is
`0x140255B00` (the `else` branch, matching 2301 `0x1401E657C`). Both are the
same `sub_1400f1180`/`sub_140119f60`-style column presence read.

### `section_block` on 2801 (inlined lookup -> `Entry::Jmp`)

The 2301 preview at `0x1401E5C0F`/`0x1401E5C3B` calls the modified-section
check `0x1418B8380` and then the section-record accessor
`0x141923B60(world, &pos)`; the result is tested with `cmp byte ptr [rax],0;
jne ...; cmp word ptr [rax+2],0; je ...` (`0x1401E5C40..0x1401E5C4A`).

The 2801 preview makes the same check at `0x14025525C` (`call 0x1410179E0`,
twin of `0x1418B8380`) and then inlines the record lookup:

```text
140255265  mov rax, [rsp+0x48]          ; rax = world
14025526a  mov ecx, [rax+0x1784]        ; ecx = world size
140255270  cmp byte ptr [rax+0x17a5], 0 ; wrap flag
...
1402552d1  lea eax, [r14 + r8*8]        ; <- the 2801 hook (rdi=x, r14=y, rbp=z)
1402552d5  movsxd rcx, eax
1402552d8  mov rax, [rsp+0x48]          ; resume
1402552dd  mov rdx, [rax+0x8b0]         ; sections len
1402552e4  cmp rdx, rcx
1402552e7  jbe 0x1402560b3              ; bounds panic
1402552ed  mov rax, [rax+0x8a8]         ; sections ptr
1402552f4  shl rcx, 5                    ; 32-byte record stride
1402552f8  cmp byte ptr [rax+rcx], 0    ; <- skip target: kind
1402552fc  jne 0x14025530a
1402552fe  cmp word ptr [rax+rcx+2], 0  ; state
140255304  je 0x140255210               ; empty -> next section
```

`manifest-2801.json` therefore hooks `0x1402552D1` as `Entry::Jmp`,
`original` = `438d04c64863c8` (7 bytes, both position-independent),
`resume_va` = `0x1402552D8`, `skip_va` = `0x1402552F8`, with
`original_export` `PEBBLE_SLED_HUB_PREVIEW_SECTION_BLOCK_2801`,
`skip_export` `PEBBLE_SKIP_HUB_PREVIEW_SECTION_BLOCK_2801` and trampoline export
`PEBBLE_TRAMP_HUB_PREVIEW_SECTION_BLOCK_2801` (the base 1602 entry keeps
`PEBBLE_TRAMP_HUB_PREVIEW_SECTION_BLOCK` and the call handler). The handler
`pebble_handler_hub_preview_section_block_2801` reads x from `rdi`, y from
`r14`, z from `rbp` (set at `0x14025521D..0x140255223` and preserved across the
`0x1410179E0` call), computes OUR record with `decide_section_record`, and when
covered writes `rax` = our record pointer, `rcx` = 0 and returns `ACTION_SKIP`.
The jump lands on the stock `cmp byte ptr [rax+rcx],0` /
`cmp word ptr [rax+rcx+2],0`; a non-empty OUR section then falls into
`0x14025530A` and pushes `(x, y, z)` into the preview list. Everywhere else it
returns `ACTION_CONTINUE` and the continuation sled replays the displaced
instructions. No branch target lies inside `0x1402552D1..0x1402552D8` (the only
target at `0x1402552D1` is the `jmp 0x1402552D1` at `0x1402552C7`).

## Slots

`manifest-2801.json` sets these exported `AtomicU64` statics on every hook;
all are 0 (the 1602 constant) in the base manifest.

| export | 0 means (1602) | 2801 value | evidence |
|---|---|---|---|
| `PEBBLE_HUB_PREVIEW_START` | `PREVIEW_START` `0x140196E40` | `0x140254610` | 2801 preview function entry (`push r15..`) |
| `PEBBLE_HUB_PREVIEW_END` | `PREVIEW_END` `0x140199C64` | `0x14025798F` | end of the 2801 preview second `.pdata` function `0x140256420..0x14025798F` |
| `PEBBLE_HUB_PREVIEW_WORLD_COLUMN` | `module_base + 0x00F1180` | `0x140155600` | callee at count `0x140254EC7`, draw `0x140255230`, fog_far `0x140255B00` |
| `PEBBLE_HUB_PREVIEW_WORLD_COLUMN_NEAR` | falls back to `PEBBLE_HUB_PREVIEW_WORLD_COLUMN`, then the 1602 RVA | `0x1416DE7B0` | callee at fog_near `0x140255B9B`; identical 0x13E-byte column accessor |
| `PEBBLE_HUB_PREVIEW_WORLD_SECTION` | `module_base + 0x17009F0` | `0x141003090` | 2801 twin of the section-record accessor `sub_141923B60`; the 2801 preview inlines it, so the 2801 jmp handler does not resolve it |

`PREVIEW_START` / `PREVIEW_END` are documentation and unit-test range
constants: the module docs and the existing test `every_hook_site_is_inside_the_preview_function`
use them, and the handlers do **not** test the caller's return address (the
module doc says explicitly that the hooks are not Hall-gated and only test the
section coordinates).

## Verification (2026-12-31)

- `cargo test --release hub_preview` in pebble-re `mods/native/pebble_native`
  with `PEBBLE_EXTRA_MODS=C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`:
  **12 passed, 0 failed** (baseline before the port: 8 passed). New tests:
  `build_2301_sites_match_the_twins`, `build_2801_sites_match_the_twins`,
  `per_build_slots_default_to_1602_and_select_2801`,
  `section_block_2801_answers_from_our_hub`.
- `python -m _re.native_check --hook hub_preview.section_count@2801 --hook hub_preview.section_draw@2801 --hook hub_preview.section_block@2801 --hook hub_preview.section_fog_near@2801 --hook hub_preview.section_fog_far@2801`:
  **PASS** (section_count 5 cases, section_draw 5, section_block 4,
  section_fog_near 5, section_fog_far 5). The five base 1602 ids also PASS.
- `native_mods.verify_sites` against the raw 2801 image: **5 hooks checked,
  all matched** (selected 5: `section_count` `0x140254EC7` `e83407f0ff` call,
  `section_draw` `0x140255230` `e8cb03f0ff` call, `section_block` `0x1402552D1`
  `438d04c64863c8` jmp, `section_fog_near` `0x140255B9B` `e8108c4801` call,
  `section_fog_far` `0x140255B00` `e8fbfaefff` call).
- Launcher dry run on 2801 with the five hooks named: exit 0,
  `Verified 162 patches from 21 mod(s), skipped 1`,
  `native: 5 hooks from 1 mods; byte patches: 162`; all five hub_preview hooks
  listed (the byte-patch count is higher than the `all` run because the other
  native hooks' byte patches are not omitted).
- Launcher dry run `--native-mods all` on 2801: exit 0,
  `Verified 131 patches from 21 mod(s), skipped 1`,
  `caves 2801: 23 runtime-verified, 0 proposed`,
  `native: 54 hooks from 23 mods; byte patches: 131`. The pre-port baseline
  was 49 hooks from 22 mods (the 5 hub_preview hooks add the fifth hook and
  the 23rd mod); the 131 byte patches are unchanged.
- Transient external build failure observed during verification:
  pebble-re `mods/native/pebble_native/src/mods/profile_save.rs:1013`
  (`upload_one_page(writer)` missing `&SendConfig`) was mid-edit by another
  agent; the last built DLL was used for `native_check --dll`, and the build
  was green again for the final runs above.

## Not verified

- No game launch (per instructions). The 2801 preview's in-game output, and in
  particular the runtime effect of the `section_block` mid-function jmp hook at
  `0x1402552D1`, were not executed live; only static evidence, unit tests and
  the ctypes/native_check runner were used.
- The 2801 preview's second function `0x140256420..0x14025798F` was decompiled
  and holds no world section reads; whether every preview path goes through the
  `0x140254610` function is the same open question the 1602 module documents
  (the stand-portal surface is known not to run these hooks).
- The 1602/2301 links for the non-default builds are static only; the 1602
  handler behaviour is unchanged when the slots are 0 (W0 unit test +
  native_check base ids PASS).

## Changed files

- znw_pb-server:
  - `mods/hub_preview/native/mod.rs`
  - `mods/hub_preview/native/manifest-2801.json`
  - `mods/hub_preview/native/native_check.py`
  - `mods/hub_preview/native/README.md`
- pebble-re:
  - `docs/builds/2801/native-hooks-znw-preview.md` (new)
  - `_re/decompiled/zword/2801/hub_preview_2801__140254610.c` (derived)
  - `_re/decompiled/zword/2801/hub_preview_2801__140256420.c` (derived)
  - `_re/decompiled/zword/2801/hub_preview_column_2801__140155600.c` (derived)
  - `_re/decompiled/zword/2801/hub_preview_column_alt_2801__1416de7b0.c` (derived)
  - `_re/decompiled/zword/2801/hub_preview_section_2801__141003090.c` (derived)
  - `_re/decompiled/zword/2301/hub_preview_2301__1401e4fb0.c` (derived)
  - `_re/decompiled/zword/2301/hub_preview_2301__1401e6de0.c` (derived)
  - `_re/decompiled/zword/2301/hub_preview_column_2301__140119f60.c` (derived)
  - `_re/decompiled/zword/2301/hub_preview_section_2301__141923b60.c` (derived)
