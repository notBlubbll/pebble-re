# World size / horizontal wrap (experimental, 2026121602)

Status: **static analysis only, not yet live-verified.** This is an opt-in
experiment; it is not in the default mod roster.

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
(`client/README.md`). Our servers do not send the official `joined.home_size`
field (`"streamed"` in every official capture); both servers omit it.

## Option

`mods/clientside/src/launcher.py` gained an opt-in flag:

```powershell
python -m mods.clientside.src.launcher --launch --local --world-size 32
```

`--world-size BLOCKS` is a multiple of 16 in 16..4096 blocks (1..256 chunks).
It appends a `world-size` mod that patches every layout-mode immediate that
differs from the requested value. Without the flag the roster is untouched
(15 mods / 91 patches).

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
