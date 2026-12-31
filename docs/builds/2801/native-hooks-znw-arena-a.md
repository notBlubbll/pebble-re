# 2801 native hook table - znw arena-a (`hub_arena_pvp`, `entry_landing`)

The 7 hooks of the two server-owned native-only mods in the znw_pb-server
checkout (`C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods`):
`hub_arena_pvp` (5) and `entry_landing` (2).  Target build 2801
(`2026122801`): `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`,
64,183,808 bytes, ImageBase `0x140000000`.  Ported from 2301
(`ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`).

Every `original` below was read from the 2801 exe at the 2801 VA and is
byte-identical there; `native_mods.check_displaced` accepts every displaced
stream and `native_mods.verify_sites` checks all 7 sites against the raw 2801
image (`verify_sites checked 7 hooks on 2801`).  All 7 hooks keep their 2301
hook ids and are selected for 2801 through `manifest-2801.json` (`"builds":
["2801"]`), which replaces the 2301 manifest for that build.

| mod | patch | 2301 VA | drift | 2801 VA | 2801 bytes | function | evidence |
|---|---|---:|---|---:|---|---|---|
| hub_arena_pvp | `hub_arena_pvp.sender` | 0x14036B088 | `ambiguous` (0x140001175, 0x140001233, 0x1400012A5; generic pattern, no anchor) | **0x14039DCED** | `0f8500160000` (`jne 0x14039F2F3`) | `0x140390E30..0x1403A018E` (2301 `0x140330CF0..0x140371528`) | Function matched by the 2301 sequence `lea rdi,[rcx+0x40d0]` / `mov rcx,rdi` / `call 0x141fd2d70` / `cmp qword ptr [rdi],1` / `sete cl` / `or al,cl` / `jne`: `0x14039DCD5 lea rdi,[rcx+0x40d0]`, `0x14039DCD5..0x14039DCDF call 0x141fd2d70`, `0x14039DCE4 cmp qword ptr [rdi],1`, `0x14039DCE8 sete cl`, `0x14039DCEB or al,cl`, `0x14039DCED jne 0x14039F2F3`; taken target `0x14039F2F3` is the merge (`test r14b,r14b`), resume `0x14039DCF3` is `mov rcx,[rsp+0x2e8]` (the hit resolution). Client at the site: `rdi = client + 0x40D0` (2801; `rsi = client + 0xB510` on 2301) - `PEBBLE_HUB_ARENA_PVP_SENDER_CLIENT_SLOT = 0x40` |
| hub_arena_pvp | `hub_arena_pvp.receiver` | 0x14010C087 | `ambiguous` (0x140001053, 0x140001078, 0x140001085; generic pattern, no anchor) | **0x14013C040** | `4183fb01752a` (`cmp r11d,1; jne 0x14013C070`) | `0x14013BF60..0x14013C725` (the 2801 `player_hurt` helper, called from dispatcher `0x14013CD40` case 0x1c at `0x14013CFEB`) | 2801 split the 2301 dispatcher case 0x1b into the helper `0x14013BF60`: Zword `_re/decompiled/zword/2801/dispatcher_2801__14013cd40.c:96-100` (`case 0x1c: ... v3 = sub_14013bf60(rcx, rdx + 6, ...)`) and `player_hurt_2801__14013bf60.c:16-41`. In the helper `0x14013C010 mov r11,[rcx+0x40d0]`, `0x14013C040 cmp r11d,1`, `0x14013C044 jne 0x14013C070`, `0x14013C046 jmp 0x14013C6A6` (drop). The 2801 hook displaces compare + short `jne`; `ACTION_CONTINUE` replays them (Hall -> fall-through drop), `ACTION_SKIP` lands on `0x14013C070` (the `jne`'s taken target, the non-Hall path; key check at `+0x40E0/+0x40E8`, then the frame applies). Client: `rcx` (the helper's first argument; 2301 `r9`) - `PEBBLE_HUB_ARENA_PVP_RECEIVER_CLIENT_SLOT = 0x18` |
| hub_arena_pvp | `hub_arena_pvp.target` | 0x14010AB29 | `moved` -> 0x14013AE29 (8 normalized matches; context k-mer vote 2/10) | **0x14013AE29** | `833e01740d` (`cmp dword ptr [rsi],1; je 0x14013AE3B`) | `0x14013ADB0..0x14013B01A` (2301 `0x14010AAB0..0x14010AD1A`) | Same 5-byte shape and control flow: `0x14013AE07 lea rsi,[rdx+0x40d0]`, `0x14013AE1A mov r15,rdx`, `0x14013AE1D call 0x141fd2d70`, `0x14013AE27 jne 0x14013AE3B`, `0x14013AE29 cmp dword ptr [rsi],1`, `0x14013AE2C je 0x14013AE3B`; resume/fall-through `0x14013AE2E mov rdx,r15`; taken `0x14013AE3B mov qword ptr [rcx],0xffffffffffffffff`. Client: `r15` (unchanged) - `PEBBLE_HUB_ARENA_PVP_TARGET_CLIENT_SLOT = 0x80` |
| hub_arena_pvp | `hub_arena_pvp.scan` | 0x14038269B | no row in `docs/builds/2801/drift.md` (drift lists 3 of the 5 `hub_arena_pvp` hooks); found from the 2301 shot update twin | **0x140426657** | `0f84fbfeffff` (`je 0x140426558`) | `0x140420C00..0x140433975` (2301 shot update `0x14037D1A0`) | The same 6-byte `je` in the shot update: `0x140426628 mov rdx,[rsp+0x50]`, `0x14042662D cmp qword ptr [rdx+0x40d0],-1`, `0x140426647 cmp byte ptr [rdx+0x42f8],0` (editable), `0x14042664E jne 0x1404264EA`, `0x140426654 test sil,sil`, `0x140426657 je 0x140426558`; resume/fall-through `0x14042665D mov rax,[rsp+0x328]`; taken `0x140426558 mov rax,[rsp+0xf0]` (the Hall's name check / no target). Client: `rdx` (unchanged) - `PEBBLE_HUB_ARENA_PVP_SCAN_CLIENT_SLOT = 0x20` |
| hub_arena_pvp | `hub_arena_pvp.no_mine` | 0x14038B931 | no row in `docs/builds/2801/drift.md`; found from the 2301 shot update twin | **0x14043143E** | `0f847f070000` (`je 0x140431BC3`) | `0x140420C00..0x140433975` (2301 shot update `0x14037D1A0`) | The same block-hit branch: `0x140431432 mov rcx,[rsp+0x50]`, `0x140431437 cmp byte ptr [rcx+0x105bc],0xff`, `0x14043143E je 0x140431BC3`; resume/fall-through `0x140431444 mov rax,[rsp+0x440]` (builds the direction and calls the block-hit producer); taken `0x140431BC3 movzx eax,[rcx+0x1b7de]` / `mov byte ptr [rcx+0x1b7de],0xff` (the stock "nothing targeted" path; 2301 `0x14038C137 movzx eax,[rcx+0x19b06]`). Client: `rcx` (unchanged) - `PEBBLE_HUB_ARENA_PVP_NO_MINE_CLIENT_SLOT = 0x18`. Arena action is the branch TAKEN (`skip_va != resume_va`) |
| entry_landing | `entry_landing.place` | 0x1403150F3 | `not_found` (bytes changed) | **0x1403B94E6** | `8b8424d8310000` (`mov eax,[rsp+0x31d8]`) | `0x1403B8620..0x1403BA581`, block `0x1403B94CA..0x1403B9603` (2301 world update `0x140314300`, block `0x1403150C7..0x140315206`) | The 2301 realm-entry placement block's twin. 2801: `0x1403B94CA mov eax,[rsp+0x31d8]`, `0x1403B94D1 mov [rdi+0x1bd74],eax`, `0x1403B94D7 mov rax,[rsp+0x31d0]`, `0x1403B94DF mov [rdi+0x1bd6c],rax` (spawn field, before the hook), `0x1403B94E6 mov eax,[rsp+0x31d8]` (**hook**), `0x1403B94ED mov [rsp+0xac],eax`, `0x1403B94F4 mov rax,[rsp+0x31d0]`, `0x1403B94FC mov [rsp+0xa4],rax`, then the position block at `0x1403B9504` (`+0x1bc48` sentinel, `+0x1bc4c` pitch, `+0x1bc50` position, `+0x1bc5c` previous, `+0x1bc68` velocity). Client: `rdi` on both builds. Slots `PEBBLE_ENTRY_LANDING_REALM = 0x40D0`, `SLOT_X = 0x31D0`, `SLOT_Z = 0x31D8`, resume = skip `0x1403B94ED` |
| entry_landing | `entry_landing.facing` | 0x1403151FC | `not_found` (bytes changed) | **0x1403B95F9** | `c78774bc0100db0f4940` (`mov dword [rdi+0x1bc74],0x40490fdb`) | `0x1403B8620..0x1403BA581`, block `0x1403B94CA..0x1403B9603` | Unique 2801 hit of `c7 87 74 bc 01 00 db 0f 49 40` (the 2301 `c7 87 18 9f 01 00 db 0f 49 40` has 0 hits). `0x1403B95F9 mov dword ptr [rdi+0x1bc74],0x40490fdb`, resume/skip `0x1403B9603 mov r14b,1`. Client: `rdi` on both builds. Slots `PEBBLE_ENTRY_LANDING_YAW = 0x1BC74`, `PEBBLE_ENTRY_LANDING_FACING = 0x3FC90FDB` |

## Register differences (one shared DLL for 2301 and 2801)

At the 2801 sites the client lives in different saved registers than on 2301
for two of the five `hub_arena_pvp` hooks:

| hook | 2301 register | 2801 register | how the code knows |
|---|---|---|---|
| `hub_arena_pvp.sender` | `rsi = client + 0xB510` | `rdi = client + 0x40D0` | `PEBBLE_HUB_ARENA_PVP_SENDER_CLIENT_SLOT` slot: `0x38` / `0x40` |
| `hub_arena_pvp.receiver` | `r9` | `rcx` | `PEBBLE_HUB_ARENA_PVP_RECEIVER_CLIENT_SLOT` slot: `0x50` / `0x18` |
| `hub_arena_pvp.target` | `r15` | `r15` | `PEBBLE_HUB_ARENA_PVP_TARGET_CLIENT_SLOT`: `0x80` both |
| `hub_arena_pvp.scan` | `rdx` | `rdx` | `PEBBLE_HUB_ARENA_PVP_SCAN_CLIENT_SLOT`: `0x20` both |
| `hub_arena_pvp.no_mine` | `rcx` | `rcx` | `PEBBLE_HUB_ARENA_PVP_NO_MINE_CLIENT_SLOT`: `0x18` both |
| `entry_landing.place` / `.facing` | `rdi` | `rdi` | fixed in the handler; no slot needed |

Mechanism chosen: **a per-hook manifest `slots` entry naming the byte offset of
the client register inside the `JmpContext` frame** (`mods/native/pebble_native/src/context.rs`:
`rcx` 0x18, `rdx` 0x20, `rsi` 0x38, `rdi` 0x40, `r9` 0x50, `r15` 0x80).
The launcher writes each hook's slots into the DLL's exported `AtomicU64`
statics (`memory_patch.py:400-406`), so one compiled DLL serves both builds.
`register_at` in `znw_pb-server/mods/hub_arena_pvp/native/mod.rs:633`
accepts only those six offsets; an unwritten/unknown slot returns
`ACTION_CONTINUE` (fail closed). The 2301 manifests carry the original
registers (`manifest.json` and `manifest-2301.json`, e.g.
`manifest-2301.json`: `"PEBBLE_HUB_ARENA_PVP_SENDER_CLIENT_SLOT": "0x38"`,
`"PEBBLE_HUB_ARENA_PVP_RECEIVER_CLIENT_SLOT": "0x50"`), so 2301 behaviour is
unchanged; the 2801 manifest carries `"0x40"` / `"0x18"` plus
`"PEBBLE_HUB_ARENA_PVP_REALM": "0x40D0"` and
`"PEBBLE_HUB_ARENA_PVP_POS": "0x1BC50"`.

The test seam `pebble_test_hub_arena_pvp_action` gained an explicit
`client_slot` argument (mod.rs:938) so `native_check.py` can exercise both
build layouts and both register maps.

## The receiver's 2801 shape (why this branch)

On 2301 the receiver hook displaced the `je 0x14010D19F` at `0x14010C087` in
the dispatcher case `0x1b`; skipping it landed on the fall-through
(`0x14010C08D`) and applied the frame.  On 2801 the same case became the helper
`0x14013BF60` called from dispatcher `0x14013CD40` case `0x1c` at
`0x14013CFEB` (`mov rcx,rbp; mov rdx,rax; call 0x14013bf60`), with the client
in `rcx`.  Inside the helper:

```text
14013c010  mov  r11, qword ptr [rcx + 0x40d0]     ; the realm tag (kind in r11d)
...
14013c040  cmp  r11d, 1                          ; Hall?
14013c044  jne  0x14013c070                      ; not Hall -> the rest of the case (area 0x14013C070)
14013c046  jmp  0x14013c6a6                      ; Hall -> drop the frame (the helper's exit)
```

`0x14013C070` is `cmp r11d, dword ptr [rdx]` (the message's realm id), then the
realm key length at `[rcx+0x40E8]` and pointer at `[rcx+0x40E0]` (2801 drift
rows `0xB528 -> 0x40E8`, `0xB520 -> 0x40E0`, support 31 each), then the rest
of the `player_hurt` body (`0x14013C0BF cmp byte ptr [rcx+0x1c299],0`,
`0x14013C11B cmp byte ptr [rcx+0x1bd14],0` = dead, `0x14013C128 movss
xmm0,[rcx+0x1bcb4]` = hurt timer, etc.).  That is the 2801 equivalent of the
2301 non-Hall continuation (`0x14010C08D` onwards, where 2301 had done its key
check earlier at `0x14010BFE5..0x14010C033`).  Hooking the 2-byte `jne` alone
is impossible (the launcher writes a 5-byte `jmp`), so the hook displaces the
three-byte compare and the short `jne` (6 bytes, `41 83 fb 01 75 2a`) and
`ACTION_SKIP` lands on `0x14013C070` - the branch's taken target, i.e. exactly
the non-Hall path, not the resume address.  `ACTION_CONTINUE` replays
`cmp r11d,1; jne` with the launcher's short-jcc widening (`_widenable`
accepts opcode `0x75`), so a Hall outside the arena still falls through to the
`jmp 0x14013C6A6` drop and every other realm goes on as before.  This mirrors
the 2301 receiver's decision (Hall outside the arena drops, arena Hall applies),
and the same pattern as `hub_arena_pvp.no_mine` (`skip_va != resume_va`).

## Verification

- Rust unit tests (with `PEBBLE_EXTRA_MODS` = the znw_pb-server mods root):
  - `cargo test --release hub_arena_pvp`: **18 passed, 0 failed** (includes
    `the_2801_register_slots_serve_the_same_five_handlers`,
    `the_2801_constants_are_self_consistent`,
    `the_2801_manifest_carries_every_hook_and_slot`; the existing 2301 tests
    `the_sender_takes_the_client_from_rsi_minus_the_realm_offset`,
    `the_receiver_takes_the_client_from_r9`, `the_target_takes_the_client_from_r15`,
    `the_scan_takes_the_client_from_rdx`,
    `the_no_mine_takes_the_client_from_rcx`, `without_the_slots_every_site_answers_the_stock_game`,
    `the_seams_agree_with_the_rule`, `registry_displaces_exactly_the_five_branches`
    all pass unchanged as the 2301 regression test).
  - `cargo test --release entry_landing`: **15 passed, 0 failed** (includes
    `the_2801_manifest_carries_the_hook_and_the_slots`,
    `the_2801_constants_are_self_consistent`; the 2301 `documented_addresses`
    and `the_manifests_carry_the_hook_and_the_slots` still pass).
- `python -m _re.native_check` on all 46 hook entries of these two mods
  (`hub_arena_pvp.*` / `entry_landing.*` for 2301 and `...@2801` for 2801):
  **340 field comparisons, 0 FAIL** (236 cases: 18 geometry cases per hook for
  both builds, plus no-slots, no-client and null-context for each).  The 2301
  ids run the 2301 realm `+0xB510`, position `+0x19EF4` and registers (`rsi`,
  `r9`, `r15`, `rdx`, `rcx`); the `@2801` ids run 2801 realm `+0x40D0`,
  position `+0x1BC50`, sender `rdi`, receiver `rcx`, and for `entry_landing`
  slots `0x31D0/0x31D8`, realm `0x40D0`, yaw `0x1BC74`.
- 2801 site check via `native_mods.load_manifest`/`select(build="2801")`:
  all 7 hooks selected, `verify_sites` returned 7, every `hook_va`'s bytes
  match `original`, every slot export exists in the built DLL, and
  `check_displaced` passes every `original` (including the short `jne`
  widened from `4183fb01752a`).
- 2301 dry run (default build, `PEBBLE_EXTRA_MODS` set):
  `Verified 131 patches from 21 mod(s), skipped 1`,
  `native: 49 hooks from 22 mods; byte patches: 131`, with all 7 hooks listed
  at their 2301 VAs - exit 0.
- Full 2801 dry run command
  (`python -m mods.clientside.src.launcher --dry-run --game <2801 exe> --native-mods all`)
  could not reach native-site verification because the `slash_prefix` Python
  mod (another group) raises `ValueError: slash-prefix stub does not fit .xdata
  padding` while building its 2801 table (before native hooks are checked).
  `native_mods.verify_sites` was therefore run directly on the raw 2801 image
  for the 7 hooks of these two mods, as above.

## Unverified / unresolved

- **Not run in game on 2801** (the task forbids launching the game).  Live
  behaviour on 2801 (sender hit block, receiver damage, picker/scan/mining
  branches, entry landing and facing) is therefore unverified; the symbols
  and offsets are verified statically only.
- The full 2801 launcher dry run is blocked by other groups' mods
  (`slash_prefix` first); once their 2801 tables land, the 7 hooks here should
  be listed at the 2801 VAs above.
- `docs/builds/2801/drift.md` has no rows for `hub_arena_pvp.scan` and
  `hub_arena_pvp.no_mine` (only 3 of the 5 `hub_arena_pvp` hooks appear in
  it); they were located from the 2301 shot-update twin and verified by the
  exact 2801 bytes at the 2801 VAs.

## Changed files (znw_pb-server)

- `mods/hub_arena_pvp/native/manifest-2801.json` (new): 5 hooks, 2801 VAs,
  originals, resume/skip, realm `0x40D0`, position `0x1BC50`, client-slot
  values `0x40/0x18/0x80/0x20/0x18`.
- `mods/hub_arena_pvp/native/manifest.json` and
  `mods/hub_arena_pvp/native/manifest-2301.json`: added the five
  `PEBBLE_HUB_ARENA_PVP_*_CLIENT_SLOT` slots with the 2301 register offsets
  (`0x38/0x50/0x80/0x20/0x18`); every hook id and other slot unchanged.
- `mods/hub_arena_pvp/native/mod.rs`: 2801 constants, the five
  `*_CLIENT_SLOT` exports, `register_at` + slot-based client accessors,
  `pebble_test_hub_arena_pvp_action`'s `client_slot` argument, the 2801
  manifest/register/constant tests, and the 2801 section in the module docs.
- `mods/hub_arena_pvp/native/native_check.py`: 2301 + 2801 layouts and
  register slots (`*@2801` entries); 2301 entries kept.
- `mods/hub_arena_pvp/native/README.md`, `mods/hub_arena_pvp/README.md`:
  2801 table, receiver branch explanation, register-slot mechanism.
- `mods/entry_landing/native/manifest-2801.json` (new): 2 hooks, 2801 VAs,
  originals, resume/skip, realm `0x40D0`, slots `0x31D0/0x31D8`, yaw `0x1BC74`.
- `mods/entry_landing/native/mod.rs`: 2801 constants and manifest/constant
  tests; 2301 constants and registry unchanged.
- `mods/entry_landing/native/native_check.py`: 2301 + 2801 layouts (`*@2801`
  entries); 2301 entries kept.
- `mods/entry_landing/native/README.md`, `mods/entry_landing/README.md`:
  2801 table and slots.

## Changed files (pebble-re)

- `docs/builds/2801/native-hooks-znw-arena-a.md` (this file, new).
- `docs/builds/2801/native-constants-znw-arena-a.md` (new).
