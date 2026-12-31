# 2801 native constants audit - flat_world, hub_backdrop, hub_preview

The per-build values the 2801 manifests of `flat_world` and `hub_backdrop` set.
Rule for both mods: a value is a manifest `slots` key read by the Rust handler
through an exported `AtomicU64`, and **slot 0 means the 2301 constant** (the
2301 manifests carry none of these keys, so the 2301 behaviour is unchanged).

## flat_world (`native/manifest-2801.json` slots)

| slot / constant | 2301 | 2801 | evidence |
|---|---:|---:|---|
| world size | 0x1844 | **0x1784** | `_re/offset_drift_2801.json` (353 sites) |
| world sections ptr / len | 0xac8 / 0xad0 | **0x8a8 / 0x8b0** | the 2801 finish and writer functions and the stream generator |
| world spawn | 0x1948 | **0x1888** | the superflat wrapper stores x/y at `rsp+0x18c8` = `rsp+0x40+0x1888` |
| full-world stack offset | 0x3e8 | **0x3b8** | `lea r8,[rsp+0x3b8]` in the 2801 whole-world generator |
| full seed stack offset | 0x210 | **0x1e0** | `mov [rsp+0x1e0],r14` at `0x141a81805` (2301 `mov [rsp+0x210],r14` at `0x14110c42a`) |
| stream world stack offset | 0x2208 | **0x2128** | 2801 stream generator reads the World at `rsp+0x2128` |
| dims world stack offset | - | **0x280** | 2801 dims generator hand-off `lea rdx,[rsp+0x280]` |
| descriptor seed | 0x140 | **0x190** | read at descriptor `+0x190` in the 2801 dims generator `0x141ac9870` |
| descriptor kind | 0x175 | **0x1c5** | `_re/offset_drift_2801.json` (11 sites) |
| descriptor tag / legacy seed / key ptr / key len | 0x00 / 0x08 / 0x20 / 0x28 | unchanged | 2801 dispatcher `0x141fad241` / `0x141fad26a` |
| client descriptor | 0x29e0 | **0xfd00** | drift map (36 sites) |
| client test flag | 0xaf40 | **0xb4d0** | drift map |
| client realm tag / ptr / len | 0xb510 / 0xb520 / 0xb528 | **0x40d0 / 0x40e0 / 0x40e8** | drift map (74 / 31 / 31 sites) |
| client critter vec length | 0x18938 | **0x19bd8** | same `mov reg,[rsi+..]; test; je` shape in the 2801 tick `0x1403d5ca4` |
| allocator / deallocator | 0x141ae8c60 / 0x141ae8c70 | **0x14228f830 / 0x14228f840** | `0x14228f830 jmp 0x142d43e10`, `0x14228f840 jmp 0x142d43e80` |
| allocator (realloc, 2301 `0x141ae8ca0`) | - | 0x14228f870 | `0x14228f870` is a `ret` shim on 2801 |
| superflat World mode | 0 (`rsi` = the World) | **0x40** (`rsp+0x40`) | the 2801 wrapper's World copy; `rsi` is the wrapper's own object there |
| no-creatures site | 0x14035cd52 | **0x1403fd156** | the tick's critter update call |
| critter tick callee | 0x1403001c0 | **0x1403a0190** | call target at `0x1403fd156` (function `0x1403a0190..0x1403a98c9`) |

## hub_backdrop (`native/manifest-2801.json` slots)

| slot / constant | 2301 | 2801 | evidence |
|---|---:|---:|---|
| finish function | 0x141912e10 | **0x141007860** | call target at the `cells` hook; reads world `+0x8a8` / `+0x8b0` (2301 `+0xac8` / `+0xad0`) |
| writer function | 0x141923c50 | **0x141003150** | same `(world, &cell, state)` writer; world size `+0x1784`, wrap flag `+0x17a5` (2301 `+0x1844` / `+0x1860`) |
| apply function | 0x140202250 | **0x14026e530** | `(client, effect id)` jump-table dispatch (0x142e78328) |
| spawn offset | 0x19ffc | **0x1bd6c** | 2801 title init `*(v8 + 0x1bd6c)` (2301 `0x140065cd0` twin `0x1400739d0`) |
| camera offset | 0x164bc | **0x17154** | same title init function |
| joined-Hall Plan builder | - | **0x141ffbd00** (range `0x141ffbd00..0x141ffe679`) | kind-3/Hall branch of dims dispatch `0x140c37f80` and Hall join jobs `0x141eb04d0` / `0x141eb41e0`; 2301 twin `0x140db1780` (4,519 cells). Reads the gzip JSON `Plan` at **0x1436db3cc** (length `0xcdf4`, SHA-256 `196d69a1e62bdb72c0069bae1b2e190483966e6dee86c3ddcc3cf2f84ecb9c78`) |
| `hub_backdrop.hall_plan` | - | **0x141ffbe63** (`e8e87200ff`, `call 0x141003150`; resume `0x141ffbe68`) | the Plan builder's main cell-writer call (151,332 calls in the live trace); handler returns `ACTION_RETURN`, skipping the stock cell write |
| `hub_backdrop.hall_plan_lights` | - | **0x141ffc618** (`e8336b00ff`, `call 0x141003150`; resume `0x141ffc61d`) | the Plan builder's second cell-writer call (17 calls); handler returns `ACTION_RETURN` |
| realm kind (not used for these hooks) | 0xb510 | **0x40d0** | at `0x141ffbd00` entry the client is still in the previous realm (`client+0x40d0 == 0`, traced live); the new hooks are 2801-only instead of gating on this field at build time |

## hub_preview

Ported to 2801 on 2026-12-31: five slots (`PEBBLE_HUB_PREVIEW_START`,
`PEBBLE_HUB_PREVIEW_END`, `PEBBLE_HUB_PREVIEW_WORLD_COLUMN`,
`PEBBLE_HUB_PREVIEW_WORLD_COLUMN_NEAR`, `PEBBLE_HUB_PREVIEW_WORLD_SECTION`) carry
the 2801 values `0x140254610`, `0x14025798F`, `0x140155600`, `0x1416DE7B0`,
`0x141003090` (0 = the 1602 constant); see
[`native-hooks-znw-preview.md`](native-hooks-znw-preview.md).

## Verification

- `cargo test --release hub_backdrop`: **11 passed** (0 failed).
- `cargo test --release flat_world`: 33 passed.
- `_re.native_check --hook hub_backdrop.hall_plan@2801 --hook hub_backdrop.hall_plan_lights@2801 --hook hub_backdrop.cells@2801 --hook hub_backdrop.frame@2801`: **result: PASS** (new hooks 2 cases each; they compare `action`, `hook_va`, `manifest_original`, `exe_original` from the 2801 exe, `counter_delta`).
- Launcher dry run `--native-mods all` on 2801: exit 0, `native: 56 hooks from 23 mods; byte patches: 131`.
- The flat_world 2801 entries are part of the final sweep.
