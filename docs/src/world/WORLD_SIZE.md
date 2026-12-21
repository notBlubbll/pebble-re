# World size / horizontal wrap (experimental, 2026121602)

Status: **static analysis only, not yet live-verified.** This is an opt-in
experiment; it is not in the default mod roster.

## Build 2001

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

In build `2026122001` the width field moved from `World+0x1724` to
**`World+0x1814`** (the `World` struct grew by `0xF0`), and the layout builder
moved to `0x140CCCF80`. The **layout widths are unchanged**: mode 0 = 78 chunks
(1248 blocks), mode 1 = 24 (384), modes 2/3 = 156 (2496), so the default
network world is still **2496 blocks** wide with the same PBW1 1..256 limit.
Details: [`docs/builds/2001/world-dimensions.md`](../../builds/2001/world-dimensions.md).

## Mechanism

A client world stores its horizontal chunk-grid width `S` at `World+0x1724`
(16 blocks per chunk). The world constructor `0x1416fbb50` writes its `edx`
argument there, and the horizontal wrap period is `S * 16` blocks. The layout
builder `0x14171bf00` hard-codes one width per layout mode:

| mode | selected when | immediate | width |
|---|---|---|---|
| 0 | `PEBBLE_LAYOUT=normal` | `0x14171bf75  mov edx, 0x4e` | 78 chunks = 1248 blocks |
| 1 | legacy flag set | `0x14171c10f` / `0x14171c1d3  mov edx, 0x18` | 24 chunks = 384 blocks |
| 2 | - | `0x14171bfa6  mov edx, 0x9c` | 156 chunks = 2496 blocks |
| 3 | `PEBBLE_LAYOUT=streamed` (also the default) | `0x14171bfee  mov r8d, 0x9c` | 156 chunks = 2496 blocks |

Modes 0/1/2 forward the value to `0x140e816f0`, which passes it to the world
constructor (`0x140e8176f`, call `0x140e81788`); mode 3 goes through
`0x1417190a0` (`0x1417190e3`, call `0x1417190e5`). The selector is
`0x14171f4e0` (jump table `0x142680d6c`).

**Default:** with no `PEBBLE_LAYOUT` and no legacy flag, mode 3 is selected, so
the default network world is **2496 blocks** wide and wraps there. The legacy
path is **384 blocks**, which is also the Python GUI client's default wire wrap
(`client/README.md`). Both servers now send the official `joined.home_size`
field (default `streamed`); see the parity section below.

## Option

`mods/clientside/src/launcher.py` gained an opt-in flag:

```powershell
python -m mods.clientside.src.launcher --launch --local --world-size 128
```

`--world-size BLOCKS` is a multiple of 16 in 112..4096 blocks (7..256 chunks).
It appends a `world-size` mod that patches every layout-mode immediate that
differs from the requested value. Without the flag the roster is untouched
(15 mods / 93 patches).

### Minimum safe size

`--world-size 32` made the 1602 client fail with "Could not build that
realm." and `crash.txt` showed `empty range: Included(48)..Excluded(-16)` from
fastrand. In `0x141150a80` (called by the layout builder at `0x14171cdd1`)
the structure-placement range is `gen_range(48 .. S*16 - 48)`:
`0x141150aee mov r11d,[rdx+0x1724]`, `0x141150af5 shl r11d,4`,
`0x141150b41 lea r10d,[r11-0x30]`, `0x141150b4d cmp r10d,0x31` /
panic `0x141150b7d`. It needs `S*16-48 > 48`, i.e. `S >= 7` (**112 blocks**);
at S=2 the range is exactly `48..-16`. A second site in `0x14119ce50`
(`0x14119db07 mov ecx,[r14+0x1724]; shl ecx,4` then range `24..S*16-24` at
`0x1411a051c`) needs only `S >= 4`. A third site in `0x1411ae010` uses
`(rax+6)..(S*16-rax-6)`; `rax` is a half-span not fully recovered, so 112 is
the proven floor from the first site and 128 is the recommended value.

`--layout streamed|normal|none` controls `PEBBLE_LAYOUT` for the launched
client. The default is `streamed`, the proven mode-3 lever (2496-block wrap)
regardless of the client's legacy flag; `normal` selects mode 0 (1248) and
`none` leaves the variable unset (the pre-option behaviour).

## `joined.home_size` parity

Official captures always send `home_size` on `joined` (13/13 are
`"streamed"`), while an absent value parses as `HomeSize::legacy`. Both
servers now send the field on Home, Hall and dimension joins:

- Python `_re/server.py`: `PEBBLE_HOME_SIZE` (default `streamed`; allowed
  `legacy`, `wide`, `streamed`; empty or `none` omits the field).
- C# `znw_pb-server`: profile key `homeSize` (same default and allowed
  values, validated in `ServerProfile.Validate`).

This is protocol parity only: the HomeSize -> layout mapping above remains
**unproven**.

## `home_size` evidence (static follow-up)

`joined.home_size` is field 5 of the Joined message: the field-name
visitor `0x140643960` compares the 9-byte name (`0x1406439f6 mov rcx,
0x7a69735f656d6f68` then `xor r9, 0x65`) and tags it 5. The value parser
`0x140a48014` stores the parsed enum in a slot initialised to `0xff`, and
struct assembly replaces `0xff` with 0 (`0x140a4841a`-`0x140a4844e`):
**an ABSENT `home_size` is HomeSize::legacy (0)**. The variant table at
`0x14237ec70` lists `legacy`, `wide`, `streamed` in that order (indices 0-2).

The layout selector `0x14171f4e0` does not read HomeSize directly; its third
argument (`arg3`) and `PEBBLE_LAYOUT` select the mode:

| arg3 | `PEBBLE_LAYOUT` | mode | S | wrap |
|---|---|---|---|---|
| 0 | unset / `streamed` / other | 3 | 156 | 2496 |
| 0 | `normal` | 0 | 78 | 1248 |
| nonzero | `streamed` | 3 | 156 | 2496 |
| nonzero | unset / `normal` / other | 1 | 24 | 384 |

The link HomeSize -> `arg3` is **unproven**. In the 1602 image `arg3` is read
from `Client+0x14df9` (`0x1402afb51`, `0x1402afbf9`) and `[rsi+0x1c]`
(`0x1405fc43e`); a byte scan of `.text` found no direct store to `0x14df9`
(reads only), so any value must arrive through a bulk copy or a neighbouring
field whose origin was not established. `home_layout` exists in the player
save record (`0x142684f9b`) and is field tag 15 in its deserializer
(`0x14163778c`), but its runtime use was not traced. Rows mapping
absent/legacy/wide/streamed to a mode are therefore unproven; only the
`arg3` table above is proven. The launcher now defaults `PEBBLE_LAYOUT` to
`streamed`, which forces mode 3 whatever the client flag is; that is not
evidence for how HomeSize maps to `arg3`.

## Risks

- **Saves:** world saves and edit stores are keyed by coordinates. A different
  world size makes existing saves mismatched, so use a throwaway
  `--saves` root and a throwaway account.
- **Small values:** with 1-2 chunks the whole world repeats every 16-32 blocks;
  spawn placement, structures, mobs and collision across the seam are
  unverified.
- **Large values:** memory grows as `S*S*8` chunks of 32 bytes (16 MiB at
  `S=256`); the PBW1 loader only accepts `S` in 1..256, and larger values are
  outside the only proven range.
- **Not covered:** the Hall's fixed 128x128 template and offline PBW1 saves
  (their header carries its own `S`).

