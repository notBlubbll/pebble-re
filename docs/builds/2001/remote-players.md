# Remote players on build 2001

Research notes for the `.tp <player>` player form: where the 2001 client keeps
the online player list, what the 0x180-record directory at `client+0xD9B0`
really is, and what is still missing (the remote-player pose entry list the
1602 stub reads at `client+0x1180`).

Everything below is for the exact 2001 build
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`
(image base `0x140000000`).  Addresses are preferred-base VAs.

## The Vec layout of this build

This build lays out `Vec`-like fields as **capability, pointer, length** (not
the usual pointer/capability/length): the destructor frees
`free(ptr, capacity, align)`, e.g. `free([record+0x40], [record+0x38], 1)` for
the roster name.  When reading a field, `+0x8` from the header start is the
pointer and `+0x10` the length.

## Online player roster - `client+0xB728`

The `/tpa` handler `0x140104460` walks it; the same list is read by the id
lookup helper `0x1403c4010` and written in the initial-state builder
`0x1403F9980..0x1403FA5CA`.

| field | offset |
|---|---|
| Vec header (cap / ptr / len) | `0xB728` / `0xB730` / `0xB738` |
| record stride | `0x50` |
| string A header (cap / ptr / len) | `+0x00` / `+0x08` / `+0x10` |
| u64 field | `+0x18` |
| id header (cap / ptr / len) | `+0x20` / `+0x28` / `+0x30` |
| name header (cap / ptr / len) | `+0x38` / `+0x40` / `+0x48` |

Evidence:

- `0x1401044BB` `mov rdi, [rsi+0xb730]`, `0x1401044AB`
  `mov rax, [rsi+0xb738]`, the record loop `add rdi, 0x50`, the name compare
  `[rdi+0x48]` (length) / `[rdi+0x40]` (pointer) via `memcmp`, and the id clone
  `lea rdx, [rdi+0x20]` at `0x14010456C` (the clone reads pointer `+0x28`,
  length `+0x30`).
- `0x1403FA012..0x1403FA04C` in the state builder frees the old buffer with
  `size = cap * 0x50` and stores `cap = 4`, `ptr`, `len = 4`.
- Live client (2001, local parity server, two accounts): record 0
  id `b165e208d37e7a9839c561ffca1e55f1` name `tpdiscov`, record 1
  id `01bd5d9305cd240478b644bbbbc68180` name `ZzzPeer` - exactly the two
  accounts' ids/names from the server's `roster` frame.

## Dimension directory - `client+0xD9B0`

A second 0x50-record list exists at `0xB740` and a third at `0xB758` (same
record type, walked by `0x1403c4010` and by the realm audio handler
`0x140473930`); both were empty in the live client.

`client+0xD9B0` is a vector of **0x180-byte dimension records**, not players:

| field | offset |
|---|---|
| Vec header (cap / ptr / len) | `0xD9B0` / `0xD9B8` / `0xD9C0` |
| stride | `0x180` |
| watched-pose / player Vec (cap / ptr / len) | `+0x00` / `+0x08` / `+0x10` |
| key string header (cap / ptr / len) | `+0x18` / `+0x20` / `+0x28` |
| name string header (cap / ptr / len) | `+0x30` / `+0x38` / `+0x40` |
| third string header (cap / ptr / len) | `+0x48` / `+0x50` / `+0x58` |
| `Vec<u64>` header (cap / ptr / len) | `+0x60` / `+0x68` / `+0x70` |
| option tag byte | `+0x120` |
| floats used by the display converter | `+0x148`, `+0x150`, `+0x154`, `+0x15c` |

Evidence:

- Destructor `0x140015220` frees `+0x20` with size `+0x18`, `+0x38` with
  `+0x30`, `+0x50` with `+0x48`, `+0x68` with `+0x60 << 3` (align 4) and drops
  the option at `+0x120` when its tag is not `0xff`.
- The join path `0x14038E2E0` copies one record into `client+0xEB50` and later
  tests `[client+0xEB78]` length 4 with key `'hall'` - the realm key is the
  record's `+0x20/+0x28` string.
- Live client: one record, key `r-dd219a3a31f8d960`, name
  `Your Creative Home` - the name comes from the server's
  `dimension_directory` frame, so the record is a realm/dimension.

## Missing: the remote-player pose entry list

The 1602 player-form stub reads `client+0x1180` (pointer) / `+0x1188` (count),
entry id at `+0x58/+0x60`, pose at `entry-0x10`.  No 2001 counterpart is
established yet:

- the dimension record's watched-pose Vec (`+0x00`) stayed empty in the live
  client even with a second player posing in the same realm (the server log
  shows the client receiving two-player `poses_moving` frames);
- a scan for `[reg+0x60..0x70]` store triples, `lea reg,[reg+reg*2]; shl reg,3`
  (0x18-element) pushes and `imul reg, reg, 0x18` found no candidate that also
  touches the player or dimension vectors;
- live memory does contain transient 0x38-byte records `{id: String,
  position: Vec3, yaw: f32, 0.0, 1.0}` for every avatar (they carry the exact
  positions the server relays), but their addresses do not survive a second
  (a stack/scratch buffer), and no stable container pointing at them was found
  from `client+0`.

`.tp <player>` on 2001 is therefore a **server-side** command.  The client
stub only recognizes the one-token name form and hands the line back to the
dispatcher; the server already knows every player's pose and realm (it relays
`poses_moving`), resolves the name like `.tpa`, and - same realm only - sends
the requester a `teleported` frame to the target's pose plus one block to the
side.  It never sends a `teleport_request`, never moves the target and never
joins another realm.  The coordinate form `.tp x y z` stays client-side and
works as before.
