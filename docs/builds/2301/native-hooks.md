# 2301 native hook table

Ported by the native-hooks agent from the 2103 roster (18 hooks in
`--native-mods all`, plus the explicit-only `profile_save.*` group, which is
documented as pending).  2301 exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
54,808,064 bytes, ImageBase `0x140000000`.

Every `original` below was read from the 2301 exe at the 2301 VA (except
`look.command`, whose hook lives inside the slash-prefix stub written at launch -
its `original` is the generated scan bytes, verified by importing
`slash_prefix_1207._LOCAL_SCAN_2301`: offset 0x5B = `e9 14 00 00 00`).
`jmp`/`function` entries pass `native_mods.check_displaced` (launcher dry run).

| hook | 2103 VA | 2301 VA | entry | 2301 original | resume | skip | how found |
|---|---:|---:|---|---:|---:|---:|---|
| `back_command.chat` | 0x14007899F | **0x140078F1F** | jmp | `84c00f8541040000` | 0x140078F27 | 0x140079368 | drift `moved` (unique); jne target = 2301 epilogue |
| `god_mode.damage` | 0x1403079B0 | **0x140306950** | function | `415741564155` | 0x140306956 | - | drift `moved` (8 matches, k-mer 7/10); identical prologue + 0x3E8 frame |
| `god_mode.chat` | 0x140078A46 | **0x140078FC6** | jmp | `488d842490010000` | 0x140078FCE | 0x140079368 | drift `moved` (unique); same `lea` before the mark hook |
| `hub_portal.record_a` | 0x1402FC922 | **0x1402FB77C** | jmp | `c70068616c6c` | 0x1402FB782 | 0x1402FB782 | drift `ambiguous` (8 generic hits); same portal-block function as B, A > B, continuation `mov rax,[rsp+0x48]; mov [rsp+0x650],rax` = 2103 A's, and `lea r8,[rsp+0x640]` feeds the call at 0x1402FB7FD |
| `hub_portal.record_b` | 0x1402FA102 | **0x1402F8EE2** | jmp | `c70068616c6c` | 0x1402F8EE8 | 0x1402F8EE8 | drift `moved` (k-mer 3/10); continuation `e9c7000000; mov r12,-1` = 2103 B's, len word later passed as `lea rcx/rdx,[rsp+0x140]` |
| `hub_portal.preview_hall` | 0x1404835B1 | **0x140481D83** | jmp | `813968616c6c` | 0x140481D89 | 0x140481D8F | drift `ambiguous`; right after the resolver call at 0x140481D6B (resolver = 2301 twin 0x1401E83E0 of 2103 0x1401E9660), same `cmp [rcx],"hall"; je; mov rdx,[rsp+X]; test; je; mov rcx,[rsp+X+8]; mov r8d,1; call` block |
| `look.command` | 0x143246C9B | **0x14322C45B** | jmp | `e914000000` | 0x14322C460 | 0x140079368 | scan stub 2301 = `pdata_padding` 0x14322C390 + 0x70 = 0x14322C400; identical scan code to 2103, hook at +0x5B, miss router at 0x14322C474 |
| `slash_prefix.router` | 0x14007898B | **0x140078F0B** | jmp | `4889c64889d7` | 0x140078F11 | 0x140078FC6 | drift `moved` (unique) |
| `slash_prefix.tick` | 0x1403434EF | **0x14034281F** | jmp | `498b8f50190000` | 0x140342826 | 0x140342826 | drift `not_found`; the anchored speed sequence 0x140342803 (`mov rcx,r15; mov dl,1; call; movss [r15+0x19F90],xmm0; movss [r15+0x19F94],xmm1; mov rcx,[r15+0x1950]`) |
| `styled_chat_format.format` | 0x14038EB06 | **0x14038DD46** | call | `e855762902` | 0x14038DD4B | - | drift `moved` (k-mer 5/10); entry-copy call, same chat Vec code 0x14038DD34 |
| `tp_command.chat` | 0x140078982 | **0x140078F02** | jmp | `4885d20f845d040000` | 0x140078F0B | 0x140079368 | drift `moved` (unique); je target = 2301 epilogue |
| `chat_notice.dispatch` | 0x1403D4C51 | **0x1403D3E31** | jmp | `4c8bac24d8000000` | 0x1403D3E39 | 0x1403D2612 | drift `ambiguous`; same arm load + `cmp [r13],-1` + `mov r15/r12/rsi,[rsp+0x258/0x260/0x268]` (2103 0x268/0x270/0x278); skip block is the exact 2103 skip-loop twin (frame +0x20) |
| `hub_night_vision.hall_effect` | 0x1403434E6 | **0x140342816** | jmp | `f3410f118f949f0100` | 0x14034281F | 0x14034281F | drift `not_found`; `movss [r15+0x19F94],xmm1` right after the speed-stat store |
| `hub_online_list_style.self_name` | 0x1400B9B29 | **0x1400B99C9** | call | `e8d233bd00` | 0x1400B99CE | - | drift `moved` (k-mer 3/10); call target 0x140C8CDA0 |
| `hub_snowman.hall_gate` | 0x142E3C660 | **0x1427188A0** | function | 64 zero bytes | 0x1427188E0 | - | `rdata_markers` cave (pins) + 0x88; the cave is zero |
| `hub_snowman.rightclick` | 0x14038CB42 | **0x14038BD72** | call | `e829674000` | 0x14038BD77 | - | drift `moved` (k-mer 4/10); call target 0x1407924A0 |
| `hub_speed.chat` | 0x14007899A | **0x140078F1A** | jmp | `e861643800` | 0x140078F1F | 0x140079368 | drift `moved` (unique); call target 0x1403FF380 |
| `hub_speed.stat` | 0x1403434DD | **0x14034280D** | jmp | `f3410f1187909f0100` | 0x140342816 | 0x140342816 | drift `not_found`; `movss [r15+0x19F90],xmm0` before the night-vision store |
| `sprint.speed` | - (new) | **0x140342808** | call | `e8b398fdff` | 0x14034280D | - | the game's own `call 0x14031c0c0` (its speed function) right before the `hub_speed.stat` store; the handler makes that call and answers it (section below) |
| `sprint.walk` | - (new) | **0x140078301** | call | `f30f10059fa66402` | 0x140078309 | - | `movss xmm0, [rip+0x264a69f]` (4.4 at 0x1426c29a8) in the walking function 0x140076a90, client in `rsi`; the handler loads 4.4 itself, scales it and returns to the 3-byte nop padding (section below) |
| `sprint.fly` | - (new) | **0x1403489CC** | call | `f30f100dfccb3802` | 0x1403489D4 | - | `movss xmm1, [rip+0x238cbfc]` (1/60 at 0x1426d55d0) in the fly branch of the tick, client in `rdi`; the handler loads dt itself, scales it and returns to the 3-byte nop padding (section below) |

`profile_save.capture`, `.send` and the five `.probe.*` hooks are explicit-only
on 2103 and are still being repaired there; another agent owns
`profile_save.rs` / `profile_save.json`, so they are **pending**, not ported.

## Client-field constants ported

2103 -> 2301, per `docs/tooling/OFFSETS.md` "Client field shifts (2103 -> 2301)"
and the 2301 hub fields.  Each file carries its own `_2301` table; the 2103
tables are untouched.

| file | fields |
|---|---|
| `back_command.rs` | DeathOrigin 0x197A0 / realm len 0x197B0 / ptr 0x197B8; current realm tag 0x29E0, ptr 0x2A00, len 0x2A08; position 0x19EF4, previous 0x19F00, velocity 0x19F0C; health 0x19F48, hurt 0x19F50, dead 0x19FB0; fly cap/toggle 0x1A541/0x1A542; kill frame arg offset 0x40 |
| `god_mode.rs` | realm 0xB510; flag = god stub 0x142E68755 + 0x19B |
| `god_mode_chat.rs` | health 0x19F48; flag 0x142E688F0; max-health 0x1400E93F0; printer 0x14032B0A0 |
| `hub_portal.rs` | realm 0xB510; client stack slot 0x40 |
| `look.rs` | yaw 0x19F18, pitch 0x19F1C, position 0x19EF4; client/site slots 0x1434211BA / 0x1434211C2; send cleanup 0x140050318 |
| `slash_prefix.rs` | realm 0xB510, key ptr/len 0xB520/0xB528; position 0x19EF4, previous 0x19F00, velocity 0x19F0C, yaw 0x19F18, pitch 0x19F1C; helper data 0x142E39324 (+0x00/+0x0C/+0x0E) |
| znw `hub_speed` | creative 0xFB9C, realm 0xB510, printer 0x14032B0A0 |
| znw `hub_night_vision` | realm 0xB510, apply 0x140202250 |
| znw `hub_snowman` | realm 0xB510, actor vector 0x18A90, player 0x19EF4, spawn 0x140793970 |
| znw `chat_notice` | message String 0x258/0x260/0x268, client 0x40, table 0x142718818, printer 0x14032B0A0, dealloc 0x141AE8C70 |
| znw `hub_online_list_style` | name-style 0x140C8CDA0, colour globals 0x1434211E8/0x1434211EC |

## Verification

- 2301 dry run: `Verified 153 patches from 19 mod(s), skipped 1` (no native).
  With `--native-mods all`: **`native: 18 hooks from 12 mods; byte patches: 122`**.
  The 122 (not 153/148) is the 153 plan minus every patch the 18 hooks
  supersede; the pins agent's 148 was measured when only the eleven
  pebble-re hooks had 2301 manifests.
- 2103 dry run stays `Verified 122 patches from 19 mod(s), skipped 1`
  (`--native-mods all`: `native: 18 hooks from 12 mods`, `Verified 115`).
- `cargo test -j 2 --release` (with `PEBBLE_EXTRA_MODS`): 222 passed, 0 failed.
- `python -m unittest _re.test_native_mods`: 62 tests OK without
  `PEBBLE_EXTRA_MODS`. With the znw extra root set, one pre-existing test
  (`test_fallback_decoder_agrees_with_capstone_on_the_merged_manifest`,
  hook `hub_snowman.hall_gate` on **2103**) errors: the 64 zero displaced bytes
  cannot be decoded by the minimal fallback decoder. That manifest is
  unchanged by this port and the failure reproduces on the 2103 data.
- `python -m _re.native_check --all`: PASS for the existing 1602/2103 checks.
  No 2301-specific differential case was added to the check files; the 2301
  handlers are covered by the crate unit tests and the documented-address
  tests.

## `sprint` (2026-12-27, a new native-only mod)

`mods/native/pebble_native/src/mods/sprint.rs`, `manifest/sprint.json`,
`_re/native_checks/sprint.py`, `_re/sprint_live.py`. It has no Python
counterpart: nothing is superseded and no byte patch changes.

Every world tick computes the local player's speed with one call and stores
the result:

```text
140342803  mov  rcx, r15               ; the client
140342806  mov  dl, 1
140342808  call 0x14031c0c0            ; fn(client, true) -> (speed, second)
14034280d  movss [r15+0x19f90], xmm0   ; speed[0]  <- hub_speed.stat
140342816  movss [r15+0x19f94], xmm1   ; speed[1]
```

`0x14031c0c0` (Zword): base `0x1426d4ea8`, changed by the effect list at
`client+0x196b0` (kind 2 selects `0x1426d4eac`, kind `0xf` multiplies by
`[0x1426d4eb0]`), plus item and terrain bonuses, floored at
`[0x1426d4eb4]`; two floats come back in `xmm0`/`xmm1`. The three stores
after the call were already hooked (`hub_speed.stat`, `hub_night_vision`,
`slash_prefix.tick`), so `sprint.speed` is an `Entry::Call` hook on the call
itself: the handler makes the game's call (Rust ABI
`unsafe fn(*mut u8, bool) -> (f32, f32)`, reached through `game::va`), scales
the speed on a sprint tick, writes the pair into the saved `xmm0`/`xmm1` and
returns `ACTION_RETURN`. The client's own compiler (rustc 1.100.1,
`20ddd0171`, the crate's pin) compiles such a call site as
`call; movss %xmm0, +0x19F90; movss %xmm1, +0x19F94`, the game's shape.

- Rule: "100 = 150, 200 = 250" - half the game's own speed is added to what
  the tick stores. `hub_speed` stores `speed x F` (F = 2 in the Hall, else
  1); the hook answers `speed x (1 + 0.5 / F)` (`sprint_factor`), so the
  stored speed is `speed x F + 0.5 x speed`. The realm is read through the
  `PEBBLE_SPRINT_REALM_OFFSET` slot (`0xB510`, as `hub_speed` does).
  `PEBBLE_SPRINT_MODE = 1` is "+50 % of the stored speed" (200 = 300 in the
  Hall); `PEBBLE_SPRINT_ENABLED = 0` passes every speed through unchanged.
- **Real movement** is the other two hooks, each scaling only a speed
  constant (never stored velocity, never jump power `client+0x19f94`):
  - `sprint.walk` at `0x140078301` (`movss xmm0, dword ptr [rip+0x264a69f]`,
    original `f3 0f 10 05 9f a6 64 02`, resume `0x140078309`): the walking
    target speed `4.4` at `0x1426c29a8`, inside `0x140076a90`, client in
    `rsi`. The handler reads the constant from the loaded executable and
    writes `4.4 x PEBBLE_SPRINT_MOVE_FACTOR` (`6.6` by default) into `xmm0`
    on a sprint tick, `4.4` otherwise, then resumes.
  - `sprint.fly` at `0x1403489cc` (`movss xmm1, dword ptr [rip+0x238cbfc]`,
    original `f3 0f 10 0d fc cb 38 02`, resume `0x1403489d4`): the per-step
    fly `dt` `1/60` at `0x1426d55d0`, inside the fly branch of the tick,
    client in `rdi`. The handler writes `dt x PEBBLE_SPRINT_MOVE_FACTOR`
    (`0.025` by default) into `xmm1` on a sprint tick while
    `PEBBLE_SPRINT_FLY != 0`, `dt` otherwise, then resumes; that scales the
    whole x/y/z fly displacement.
  - Both loads are RIP-relative, so the handlers re-do them themselves.
    `native_mods.check_displaced` refuses RIP-relative displaced streams for
    `jmp` entries, so these two use the `call` shape with the full 8-byte
    original: the launcher writes a 5-byte `call` and three `nop`s, the
    trampoline's `ret` returns to the padding and reaches `resume_va =
    hook_va + 8` without replaying the load. `rsp % 16 == 0` at both sites
    (`0x140076a90`: 8 pushes + `sub rsp,0x188`;
    `0x14032fcf0`: 8 pushes + `sub rsp,0x1bc8`), so the call trampoline's
    fixed frame is aligned.
- Double tap (`observe_forward`): two press starts within 300 ms
  (`GetTickCount64`) start a sprint, holding forward keeps it, the release
  ends it. It is fed with the game's own forward input (`f32` at
  `client+0x3370`, > 0.0), never the keyboard; all three hooks share that one
  state machine.
- Fails closed: while the forward state is not pinned for the build
  (`PEBBLE_SPRINT_FORWARD_OFFSET = 0`) nothing is observed and no sprint can
  start; an unknown client gets `ACTION_CALL_ORIGINAL` (the original function
  answers the call).
- Counters and switches are exported (`PEBBLE_SPRINT_DBG_*`,
  `PEBBLE_SPRINT_*`): `PEBBLE_SPRINT_DBG_WALK_CALLS/TAKEN/PASSED`,
  `PEBBLE_SPRINT_DBG_FLY_CALLS/TAKEN/PASSED`, `PEBBLE_SPRINT_DBG_ACTIVE_TICKS`,
  `PEBBLE_SPRINT_DBG_WALK_LAST`/`FLY_LAST` (f32 bits), plus the stat hook's
  counters. Switches: `PEBBLE_SPRINT_MOVE_FACTOR` (f32 bits, default `1.5`),
  `PEBBLE_SPRINT_FLY` (default `1`), `PEBBLE_SPRINT_ENABLED` (default `1`),
  `PEBBLE_SPRINT_MODE` (stat hook). `python -m _re.sprint_live [--watch N]
  [--mode 0|1] [--enabled 0|1] [--move-factor F] [--fly 0|1]` reads them from
  the running game and can flip the switches; its watch line prints the walk /
  fly taken / passed counters and the forward input.
- Offline: `cargo test -j 2 --release` 317 passed (+2 contract tests);
  `python -m _re.native_check --hook sprint.speed@2301 --hook
  sprint.walk@2301 --hook sprint.fly@2301 --hook sprint.addresses@2301` PASS
  (19 stat sequences, 11 walk and 11 fly sequences against the DLL's seams,
  and Rust constants = manifest = executable bytes + RIP targets + xmm
  registers); dry run `--native-mods all`: `native: 36 hooks from 17 mods;
  byte patches: 125` (32 from 15 before sprint and instant_pickup, +3 sprint,
  +1 instant_pickup).
- Not `default`: it joins a launch through `--native-mods all` (or named)
  until the in-game proof is on record.

## `instant_pickup` (2026-12-27, a new native-only mod)

`mods/native/pebble_native/src/mods/instant_pickup.rs`,
`manifest/instant_pickup.json`, `_re/native_checks/instant_pickup.py`. It has
no Python counterpart: nothing is superseded and no byte patch changes.

When the player breaks a block, the client makes a local ground-item entry
(`sub_1402ce8b0`, `+0x1e8 == 1`) and waits for `blocks_changed` to confirm the
edit. Only after confirmation (the edit journal at `client+0xb510+0x178` no
longer holds the cell) does the per-frame ground-item update `sub_1401aea00`
build a `mine_ground_item` (`ClientMessage` tag `0x94`) and send it:

```text
1401b07f0  lea  rbx, [rsp + 0x160]     ; the 0x150-byte message copy
1401b0803  call 0x1426253a0            ; memcpy(message -> rbx)
1401b0808  lea  rcx, [rsi + 0x53d0]    ; <- the hook (7 bytes)
1401b080f  mov  rdx, rbx
1401b0812  call 0x14079e380            ; queue the ClientMessage -> bool in al
1401b0817  test al, al
1401b0819  je   0x1401b0a54
```

| item | value |
|---|---|
| hook | `instant_pickup.mine_ground_item`, `jmp` @ **`0x1401B0808`**, resume `0x1401B080F`, skip `0x1401B0817` |
| original | `48 8d 8e d0 53 00 00` = `lea rcx, [rsi + 0x53d0]` (7 bytes, position independent; re-verified in the 2301 exe by `_re/native_checks/instant_pickup.py`) |
| resume | `48 89 da` = `mov rdx, rbx`, then `e8 69 db 5e 00` = `call 0x14079e380` |
| skip | `0x1401b0817` = `84 c0 0f 84 35 02 00 00` = `test al, al; je 0x1401b0a54` |
| registers | `rsi` = client, `rbx` = message (`rsp+0x160`), `r14` = current ground-item index |
| message | tag `u64` at `+0x00`; `ItemStack` (32 bytes) at `+0x60` (`+0x14` item id `u16`, `+0x16` count `u16`); `cell [i32;3]` at `+0xa0`; `state u16` at `+0xac` |
| local entry | `*(u64*)(client+0x18930) + index * 0x408`; count at `*(u64*)(client+0x18938)`; skip flag `+0x3fe` |

What the handler does:

1. Tag != `0x94` (tags `0x95` and `0x8d` share the same send site) or
   `PEBBLE_INSTANT_PICKUP_ENABLED = 0` (the `instant_pickup.enabled` switch,
   default 1): `ACTION_CONTINUE`, the continuation sled replays the displaced
   `lea`.
2. Otherwise it copies the 32-byte `ItemStack` from `rbx+0x60` (the add
   routines mutate the stack they receive), and calls the game's own pickup
   wrapper `sub_1402ee0f0(out, client, &copy)` (inventory add + `"coin"` sound
   + HUD note, the same function the `ground_taken` handler calls). The
   leftover count is `u16` at `out+0x16`.
3. Leftover 0: the local ground-item entry is marked with the skip flag
   `entry[0x3fe] = 1` (every ground-item loop tests `+0x3fe == 0`), `rax = 1`
   and `ACTION_SKIP` to `0x1401b0817`, so the send is skipped and the game's
   post-send bookkeeping still runs.
4. Leftover >= original count (inventory full): nothing is marked,
   `ACTION_CONTINUE` sends the message unchanged; the drop stays in the world.
5. Partial add: the leftover count is written back into the message copy at
   `rbx+0x76`, then `ACTION_CONTINUE` reports only the remainder.

The current index is `r14`: the loop head at `0x1401af67e` does
`mov r14, [r12]` (then `add r12, 8`) and never writes `r14` again up to the hook
(callee-saved across the calls in between; the Zword decompile's `v74`). The
mark is best-effort and bound-checked: `index < count`, non-null vector base,
checked multiply/add; failures are counted and never write out of bounds.

- Switch and counters: `PEBBLE_INSTANT_PICKUP_ENABLED` (default 1) and
  `PEBBLE_INSTANT_PICKUP_DBG_*` - `HITS`, `OTHER_TAG`, `DISABLED`, `FULL`,
  `PARTIAL`, `ADDED`, `MARKED`, `MARK_FAILED`, `ADD_FAILED`, `LAST_ITEM`,
  `LAST_COUNT`, `LAST_LEFTOVER`, `LAST_TAG`, `LAST_INDEX`.
- Offline: `cargo test -j 2 --release` -> 311 passed, 0 failed (plus the
  2 contract tests); `python -m _re.native_check --hook
  instant_pickup.mine_ground_item@2301 --hook instant_pickup.addresses@2301`
  -> PASS (16 cases: full add / mark, mark out of bounds, full inventory,
  partial, other tags, off switch; plus Rust constants = manifest = executable
  bytes, including the queue call target `0x14079e380`); dry run
  `--native-mods all`: `native: 33 hooks from 16 mods; byte patches: 125`.
- **UNVERIFIED:** whether a marked local entry (`+0x3fe = 1`) is still rendered
  by the renderer (the game's update loops skip it; the live check settles
  this), and the exact server-correction branch of `blocks_changed`
  (`sub_141775760` / `sub_141777f00`): the hook fires only on tag `0x94`, which
  is built only after the gate has cleared (the server confirmed the break).
- Not `default`: it joins a launch through `--native-mods all` (or named) until
  the in-game proof is on record.

## `intro_skip` (2026-12-30, a new native-only mod)

`mods/native/pebble_native/src/mods/intro_skip.rs`,
`manifest/intro_skip.json`, `_re/native_checks/intro_skip.py`. No Python
counterpart; nothing superseded, no byte patch changed. The user (2026-12-30):
"when doing /hub, cant we completely skip the portal loading scene and just
load into the world?".

The portal loading scene a realm entry shows is the client's new-world intro
(`src/newworld_intro.rs`), run by the player update `0x140377330` while the
intro's struct exists: the camera on the portal stand, the stand lighting, the
portal opening at 2.3 s (`portal_open`, `portal_form`), the way through
(`portal_through`; the sound names led here: `zword find-string`). The intro
is a 0x1cd8-byte struct that lives in the game struct at `+0x14628`; every
call the update takes it out (the game struct's copy becomes -2), copies it to
its frame at `[rsp+0x1fc0]` and runs the scene on the copy, which the step
`0x14016d910` stores back. The client's own way out is the Pause key (key code
`0x72`: the keybind table at `0x1426ef338` pairs "Pause" with it; `0x26` is
Chat, which opens the chat from the intro - state 14 there is no intro state):

```text
14037a7c4  mov  rax, [rsp+0x80]        ; <- the hook (8 bytes, resume 0x14037a7cc)
14037a7cc  mov  rax, [rax+0x10]        ; the pressed keys' length
14037a7d0  test rax, rax
14037a7d3  je   0x14037b29c            ; no key: on with the frame
14037a7e7  cmp  byte [rcx+rdx], 0x72   ; Pause
14037a7eb  je   0x14037b217            ; log "skipped with Escape at Ns", flag = 1
14037a7f9  jmp  0x14037b29c
14037b28f  mov  byte [rsp+0x3c92], 1   ; what the Pause branch leaves behind
14037b297  mov  rsi, [rsp+0x40]        ; the game struct
14037b29c  mov  rcx, [rsp+0x1fd0]      ; <- the skip target: the scene gate
14037b2a4  cmp  rcx, -1
14037b2a8  setne al                    ; a stand spot exists
14037b2ab  test byte [rsp+0x3c92], al
14037b2b2  je   0x14037b2f5            ; the scene
14037b2b4  ...  memcpy; tag 2; call 0x14016d910   ; skipped: straight in
```

| item | value |
|---|---|
| hook | `intro_skip.escape`, `jmp` @ **`0x14037A7C4`**, resume `0x14037A7CC`, skip `0x14037B29C` |
| original | `48 8b 84 24 80 00 00 00` = `mov rax, [rsp+0x80]` (8 bytes, rsp-relative, re-verified in the 2301 exe by `_re/native_checks/intro_skip.py`) |
| skip | `0x14037B29C` = `mov rcx,[rsp+0x1fd0]; cmp rcx,-1; setne al; test byte [rsp+0x3c92], al; je 0x14037b2f5` - reads no register the check leaves (`rax`, `rcx`, `rdx`): the game reaches it from a `je` with `rax = 0`, from the `jmp` after the loop and from the Pause branch after a call |
| frame | `rsp` at the site: game struct pointer `[rsp+0x40]` (`mov [rsp+0x40], r13` at `0x140377b0c`, `r13` = the entry `rcx`); the intro copy at `[rsp+0x1fc0]` (its first qword the discriminant, -2 = none); skipped byte `[rsp+0x3c92]` (`+0x1cd2` in the struct, which `0x14016d910` writes back as 1 with tag 2, so the skip is sticky); stand spot `[rsp+0x1fd0]` |

What the handler does: no intro in the frame (`[rsp+0x1fc0] == -2`), no frame
to read, or `PEBBLE_INTRO_SKIP` off (`0`, `off`, `false`, `no`, `never`; read
once from the environment): `ACTION_CONTINUE`, the sled replays the displaced
`mov`. Otherwise it writes `[rsp+0x3c92] = 1` where it is 0 and returns
`ACTION_SKIP` to `0x14037B29C` - the Pause branch without its log line.

Not touched: the first 0.35 s of the intro (the game takes no Pause there; the
gate `ucomiss xmm0, [0.35]` at `0x14037a943`), the "Opening ..." panel, and a
world without a stand spot (the gate then runs the scene whatever the byte
says; the game's own "the stand would not light: straight in once the world is
there" takes over at 2.3 s).

- Offline: `cargo test` 377 passed (7 `intro_skip`); `python -m _re.native_check
  --hook intro_skip.escape --hook intro_skip.addresses` PASS (69 frame cases x 4
  fields against the DLL seam; the address tie manifest = Rust = exe bytes =
  both branches into the gate = the Pause store = the skipped path's copy);
  dry run `--native-mods all`: `native: 42 hooks from 20 mods`, the hook listed.
- **Live (2026-12-30 01:37, throwaway account `znwtest2`, parked window,
  `--native-mods all`):** `PEBBLE_INTRO_SKIP_DBG_SKIPS = 1`, `_PASSED = 0`,
  `_STATE_MASK = 4` (game state 2 during the intro). Home join 01:38:34.35 ->
  `got_control` 01:38:44.51 = **10.2 s**; the unskipped sign-in of 00:59 took
  21.7 s (join 00:59:31.74 -> first pose 00:59:53.47). No crash dump, no
  `crash.txt`.
- A first version keyed on game state 14 and never fired (two live runs, 754
  frames passed): the state does not gate the intro; the frame's discriminant
  does.
- **Limit:** a typed `/hub` (Home -> Hall on one connection) never reaches the
  Pause check (`SKIPS` stayed 1 through it): 18.5 s to control there, all but
  0.6 s after the Hall snapshot (660 pages in 0.25 s) had arrived. What the
  client does in those 18 s is not identified.
- Not `default`: it joins a launch through `--native-mods all` (or named).
