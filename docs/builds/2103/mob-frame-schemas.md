# Build 2103 - `mob_frame` wire schemas (`mobs`, `folk`, `folk_gone`, `shops`, `noises`)

> Derived from the 2103 exe (`Pebble.exe`, 54,910,976 bytes, SHA-256
> `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`, image
> base `0x140000000`), 2026-12-21. Static analysis of the client plus the
> captured frames in `_re/captures/`; no 2103 client was launched for this
> note. All VAs are preferred-base VAs (`RVA = VA - 0x140000000`).
>
> Methods: Ghidra 12.2 headless decompilation of the named functions, the
> 2103 Rust source map (`_re/rust_panic_map.py --exe <2103 exe>`) to locate the
> `shared_folk.rs` / `shared_mobs.rs` / `wire.rs` functions, `_re/xrefs_rip.py`
> for cross references, and the official-server captures for real frames.
> Every codec statement below is checked against **27,420 distinct captured
> blobs** that decode and re-encode byte for byte
> (`.opencode-findings/2103/mob-frame/roundtrip.py`).

Companion files: [`mob-ai-framework.md`](mob-ai-framework.md) (the AI update
loop and the frame's JSON key writer), [`mob-ai-snowfolk.md`](mob-ai-snowfolk.md)
(the snowman actor AI), [`mob-frame-snowman-example.json`](mob-frame-snowman-example.json)
(the prototype frames), [`../2001/protocol-formats-saves.md`](../2001/protocol-formats-saves.md)
(the message tables).

---

## 1. Summary

- `mob_frame` is a JSON message. Its `frame` object has **12 fields**: `t`,
  `full`, `mobs`, `sent`, `shots`, `landed`, `notes`, `town`, `folk`,
  `folk_gone`, `shops`, `noises`.
- `mobs` and `folk` are **not JSON arrays**. They are JSON **strings holding
  base64**, which decodes to a custom LEB128 binary stream of fixed 0x48-byte
  records (one record per entity, up to 64 records per frame).
- `mobs` and `folk` use the **same record type and the same encoder/decoder**
  (one wire record struct), but different appliers on the client.
- A record carries: an entity id, a position (1/64 block fixed point), a yaw
  (u16 fraction of a turn), three opaque bytes, a u32, three signed ints and a
  short `u32` list. The position and yaw semantics are proven; the remaining
  fields are proven to exist and travel, but their game meaning is **open**
  (section 11).
- `sent` and `folk_gone` are JSON arrays of decimal u64 ids. `shops` is a
  third binary blob. `noises` is a JSON array of objects
  `{n, p:[x,y,z], v, f}`.
- Follower clients apply the frame into per-entity **tracks** and a **16-entry
  timestamped history** per entity; the renderer interpolates between the
  history entries. The actor/mob AI keeps running locally on every entity
  (look-at and wandering are client-local), so a relayed folk record is a
  *registry sync*, not a puppet.

---

## 2. The frame envelope

`Frame` is a Rust struct with 12 serde fields (`struct Frame with 12 elements`,
string at `0x142EEE040` in 2103). The server-to-client writer is
`FUN_14155B7A0` (inside `sub_1415565C0`); the client-to-server writers are
`0x1417699A0`, `0x1417747E0`, `0x141782D80`, `0x141785D00`.

Field storage in the frame struct (each list field is 0x18 bytes: a Rust
`Vec`/`String` laid out in this build as **cap at +0, data pointer at +8, len at
+0x10**):

| field | offset | JSON type | writer helper | notes |
|---|---:|---|---|---|
| `mobs` | `+0x00` | string (base64) | `FUN_14128E0E0` | 0x48-byte records, section 4 |
| `sent` | `+0x18` | array of u64 | `FUN_14127EAC0` | decimal ids |
| `shots` | `+0x30` | array | `FUN_141277BB0` | 0x40-byte entries in the receiver |
| `landed` | `+0x48` | array | `FUN_14127E7F0` | u32 entries |
| `notes` | `+0x60` | array | `FUN_14127B740` | relayed separately by our server |
| `folk` | `+0x78` | string (base64) | `FUN_14128E0E0` | same record type as `mobs` |
| `folk_gone` | `+0x90` | array of u64 | `FUN_14127EAC0` | ids removed |
| `shops` | `+0xA8` | string (base64) | `FUN_141277F90` | section 6 |
| `noises` | `+0xC0` | array of objects | `FUN_141277DA0` | `{n,p,v,f}` |
| `t` | `+0xD8` | u32 | `FUN_141296B50` | milliseconds |
| `full` | `+0xDC` | bool | `FUN_141296140` | full-frame marker |
| `town` | `+0xDD` | bool | `FUN_141296140` | gates `folk`, section 5 |

`t` is milliseconds: the receiver computes `t / 1000.0`
(`FUN_14023A0E0`, `dVar4 = (double)*(uint *)(param_2 + 0xe0) / _DAT_1426ED6E8`
with `_DAT_1426ED6E8 = 1000.0` as an f64) and uses it as the timestamp of every
sample it records.

Captured real frame (official server, `_re/captures/server-20261217-011157-444481.log`):

```json
{"type":"mob_frame","realm":{"kind":"home","owner":"d493bb4d02501f2e9a3a21108e6cc971"},
 "frame":{"t":42483,"full":true,
          "mobs":"nP+d7AgDAP/AngGAQsCRAqItgIAQAAAAEMgByAEAAADHAQAAAAAAyAEAAADIAQ",
          "town":true,
          "folk":"lMu9szwDAADAMIBCwN4BD4IAAAAABMAwgELA3gEA"},"notes":[]}
```

---

## 3. The inner binary codec

### 3.1 Functions

| direction | function | VA | evidence |
|---|---|---|---|
| encode `mobs`/`folk` | `FUN_1415FAD90` | `0x1415FAD90` | src `shared_folk.rs`; writes the LEB128 stream then calls base64 `FUN_140853100` with engine `&DAT_142EDB7B8` |
| decode `mobs`/`folk` | `FUN_1415FB470` | `0x1415FB470` | same engine `&DAT_142EDB7B8`; base64 decode `FUN_140852FA0`; length guard `param_3 < 0x3C01` |
| encode `sent`/`folk_gone` | `FUN_14127EAC0` | `0x14127EAC0` | writes `[` id `,` id `]`, each id via `FUN_1423E3CB0` (decimal) |
| base64 encode | `FUN_140853100` | `0x140853100` | called at `0x1415FB3CE` from the packer |
| base64 decode | `FUN_140852FA0` | `0x140852FA0` | called at `0x1415FB4A8` from the unpacker |

The encoder reads the record fields in exactly the reverse order of the
decoder's stores, so the two together are a complete specification of the
format. A record is **0x48 bytes in memory**:

| offset | size | field |
|---|---:|---|
| `+0x00` | 8 | `u32` list capacity (`-1` = decode-error sentinel) |
| `+0x08` | 8 | `u32` list data pointer |
| `+0x10` | 8 | `u32` list length |
| `+0x18` | 8 | `id` (u64) |
| `+0x20` | 4 | `x` (i32) |
| `+0x24` | 4 | `y` (i32) |
| `+0x28` | 4 | `z` (i32) |
| `+0x2C` | 4 | `f` (u32) |
| `+0x30` | 2 | yaw (u16) |
| `+0x32` | 1 | `b0` |
| `+0x33` | 1 | `b1` |
| `+0x34` | 1 | `b2` |
| `+0x35` | 3 | padding (never on the wire) |
| `+0x38` | 4 | `g` (i32) |
| `+0x3C` | 4 | `h` (i32) |
| `+0x40` | 4 | `i` (i32) |

### 3.2 Wire order and encoding

From the encoder `FUN_1415FAD90` (record base `param_2`, cursor `lStack_50`)
and the decoder `FUN_1415FB470` (cursor `uStack_e8`):

| # | field | wire encoding | encoder lines | decoder lines |
|---|---|---|---|---|
| 1 | `id` | unsigned LEB128 of u64 | `+0x18` -> `uVar11` loop | `0x1415FB5xx` (first varint) |
| 2 | `b0` | raw u8 | `+0x32` | after 3-byte copy |
| 3 | `b1` | raw u8 | `+0x33` | |
| 4 | `b2` | raw u8 | `+0x34` | |
| 5 | `x` | **zigzag** LEB128 (i32) | `+0x20` -> `(v>>31)^(v*2)` | zigzag of varint |
| 6 | `y` | zigzag LEB128 | `+0x24` | |
| 7 | `z` | zigzag LEB128 | `+0x28` | |
| 8 | yaw | raw u16 little-endian | `+0x30` | 2-byte copy |
| 9 | `f` | unsigned LEB128 of u32 | `+0x2C` | |
| 10 | `g` | zigzag LEB128 | `+0x38` | |
| 11 | `h` | zigzag LEB128 | `+0x3C` | |
| 12 | `i` | zigzag LEB128 | `+0x40` | |
| 13 | list length | raw u8, `min(len, 16)` | `min(+0x10, 0x10)` | rejected if `> 0x10` |
| 14 | list | `n` zigzag LEB128 u32s | elements from `+0x08` | `FUN_14063F1F0` |

The wire string is `base64(stream)` with the standard `+/` alphabet and no
trailing `=` padding (the decoder accepts unpadded input; the captured strings
are unpadded).

Decoder failure paths (all set the out record's first qword to `-1`): a
truncated stream, a varint longer than 64 bits, a decoded u32 that does not fit
in 32 bits, a list length `> 16`, a list element that does not fit u32, or a
base64 error. The appliers check `entry[0] == -1` and stop (e.g.
`FUN_1404CA620` line 170 `if (lVar32 == -1) goto LAB_1404cab52;`).

### 3.3 Units

| value | raw | scale | blocks / radians | evidence |
|---|---|---|---|---|
| `x`,`y`,`z` | i32 | `1/64` | block | `FUN_140005BB0` lines 149-157: `(float)v * DAT_1426DF150`; `0x1426DF150 = 0x3C800000 = 0.015625` |
| yaw | u16 | `2*pi/65536` | rad | `FUN_140005BB0` line 205: `(float)(ushort)v * DAT_1426DF178 * DAT_1426DF17C`; `0x1426DF178 = 1/65536`, `0x1426DF17C = 2*pi` |
| `noises.p` | i32 | `1/64` | block | `FUN_14022C5F0` lines 88-90 with `0x1426ED320/330/334 = 0.015625` |

A captured folk record decodes to `x = 3104`, `y = 4224`, `z = 14240`, i.e.
`(48.5, 66.0, 222.5)` blocks - a plausible standing NPC position (y is the
feet height, an integer block height in the captures).

### 3.4 Captured samples, decoded

`folk` (home realm, one record):

```
raw  94 cb bd b3 3c 03 00 00 c0 30 80 42 c0 de 01 0f 82 00 00 00 00 04 c0 30 80 42 c0 de 01 00
id   16214091156 (0x3C63BDBD94)
b0 b1 b2   3 0 0
xyz  3104, 4224, 14240   -> (48.50, 66.00, 222.50)
yaw  33295              -> 0.508 turns -> 3.19 rad (33295/65536*2*pi)
f    0
g h i  0 0 0
vec  [3104, 4224, 14240, 0]
```

`mobs` (same frame, one record):

```
raw  9c ff 9d ec 08 03 00 ff c0 9e 01 80 42 c0 91 02 a2 2d 80 80 10 00 00 00 10 c8 01 c8 01 00 00
     00 c7 01 00 00 00 00 00 c8 01 00 00 00 c8 01
id   2374467484
b0 b1 b2   3 0 255
xyz  10144, 4224, 17504  -> (158.50, 66.00, 273.50)
yaw  11682              -> 1.120 rad
f    262144
g h i  0 0 0
vec  [100, 100, 0, 0, 0, -100, 0, 0, 0, 0, 0, 100, 0, 0, 0, 100]  (16 elements)
```

### 3.5 Reference codec (Python)

```python
import base64, struct

def leb(out, v):
    while v > 0x7F:
        out.append((v & 0x7F) | 0x80); v >>= 7
    out.append(v)

def zig(out, v):            # i32 zigzag
    leb(out, ((v << 1) ^ (v >> 31)) & 0xFFFFFFFF)

def encode(recs):
    out = bytearray()
    for r in recs:
        leb(out, r["id"]); out += bytes((r["b0"], r["b1"], r["b2"]))
        for k in ("x", "y", "z"): zig(out, r[k])
        out += struct.pack("<H", r["w16"]); leb(out, r["f"])
        for k in ("g", "h", "i"): zig(out, r[k])
        vec = r["vec"][:16]; out.append(len(vec))
        for v in vec: zig(out, v)
    return base64.b64encode(bytes(out)).decode().rstrip("=")
```

The full decoder is the inverse and is validated against the captures by
re-encoding every blob.

---

## 4. `mobs`

### 4.1 Apply path (`full`, `sent`)

`FUN_14023A0E0` (the ServerMessage dispatcher, case `0x99`) decodes the
`mobs` string with `FUN_1415FB470`, then calls `FUN_140005BB0(client, ...,
frame_time_s, &records, sent_ptr, sent_len)`.

`FUN_140005BB0`:

- iterates the records (stride 0x48), looking each `id` (`+0x18`) up in a
  hash map at `client+0x1528` (hash `FUN_14129A9F0`):
  - existing track: `FUN_1409188E0(track, record, time, &pos, yaw, &pitch, t)`
    updates it;
  - new id: allocates a 0x140-byte object, fills it from the record and inserts
    it with `FUN_1419E2100(out, client+0x1528, id, value)`.
- afterwards loops the `sent` ids (8 bytes each) and touches two maps:
  `FUN_141382E60(&tmp, client+0x1438, hash, id)` and
  `FUN_14137FF30(&tmp, client+0x1528, hash, id)`. This is the authority's
  presence list used to reconcile the follower's set; which of the two calls
  inserts a "seen" marker and which removes stale tracks is **open** (the
  functions are hashbrown internals without symbols).

`full` is not read by `FUN_140005BB0`; the client-side sender sets it when
the frame carries the whole current list (the sender chunks a list over 64
records into several frames, `FUN_14022FE60` lines 4110-4249). Our Hub relay
drops `full` and `mobs` from relayed frames (`GameServer.Features.cs`
`RelaySim`), so in the Hub the follower's mob list is client-local.

### 4.2 Materialisation into the mob record

The track holds the record fields and a 16-entry history; the mob record
(0x360 bytes, kind `+0x356`, variant `+0x355`, id `+0x338`, position
`+0x1D0/+0x1D4/+0x1D8`) is created from it. The exact copy `track -> mob
record` is **open**; the wire fields' consumers are proven (section 3, table
record offsets), not their final names.

### 4.3 Sender side

`FUN_14022FE60` (shared_mobs) builds the frame: for every live mob it fills a
0x48 record, compares it with the previously sent copy (field-by-field at
lines 3319-3332) and appends only when it changed; the list is chunked into
64-record frames, each encoded by `FUN_1415FAD90`, with `t`, `full` and
`town` copied into the frame and the `sent` ids attached to the first frame.

---

## 5. `folk`

### 5.1 Apply path (`town` gate, `folk_gone`)

`FUN_1404CA620(client, realm_id, frame)` (src `shared_folk.rs:296/407`):

- line 118: `if (*(char *)(param_3 + 0xdd) == 1)` - **`folk` is only applied when
  `town` is true.** A `folk` field in a frame with `town:false` is decoded and
  dropped.
- decodes `frame+0x80/+0x88` (the `folk` blob) with `FUN_1415FB470`.
- `frame+0xdc` (`full`): if set and `client+0xE38 == 0`, sets
  `client+0xE38 = 1` and `client+0xE40 = realm token` - a once-per-realm
  reconciliation latch.
- per record: look up `id` (`+0x18`) in the folk map at `client+0xF10`; on a
  hit update the track, on a miss insert one. The record's `u32` list, `id`,
  position, yaw and the 3 bytes are copied into the track (`FUN_1409188E0`).
- `folk_gone` (`frame+0x98/+0xA0`, array of u64): for each id,
  `FUN_14137FF30(... client+0xF10 ...)` and `FUN_1419E2920(client+0xF40, id)` -
  removes the entry.
- `shops` (`frame+0xB0/+0xB8`, stride 0x20) is applied separately: a shop is
  matched by its name/position to the folk entry, then its flags update a
  0x28-byte per-entry boolean list (`[+0x24] = bit i of the u32 at shop+0x18`).

The folk applier touches the folk map and the shop vector only; it does **not**
touch the actor vector (`client+0x18868`). Actors are created/updated from
that map elsewhere by the actor manager.

### 5.2 Captured folk population

Aggregated over three official captures (`.opencode-findings/2103/mob-frame/aggregate.py`):

| group (`b0,b1,b2`) | records | position range (blocks) | yaw | list length |
|---|---:|---|---|---:|
| `1,0,8` | 1356 | x 31.7..64.9, y 65.0..65.3, z 50.3..68.6 | always 0 | 8 |
| `1,4,8` | 116 | same NPCs, different byte | 0 | 8 |
| `2,0,8` | 3774 | x 25.5..40.5, y 65.0, z 61.5..67.5 | always 49152 (270 deg) | 8 |
| `1,0,0` | 186 | x 18.7..225.5, y 78..100 | varies | 4 |
| `3,0,0` | 706 | large area, y 40..70 | varies | 4 |
| `3,1,0` | 1590 | large area, y 57..68.5 | varies | 4 |

The `y = 65` groups match the Hall floor height and the `vec` of those records
repeats `[x,y,z,0]` twice (two anchors equal to the position). The `y = 78..100`
group has a 4-element list - it moves through the air.

`folk_gone` sample from the captures (ids removed):

```json
{"type":"mob_frame","frame":{"t":..., "folk_gone":[4506774022]}}
```

---

## 6. `shops`

Decoded by `FUN_1404C9FC0` (src `shared_folk.rs:442`), 0x20-byte records:

| offset | type | meaning | evidence |
|---|---:|---|---|
| `+0x00` | u64 | shop/entity id | compared against the folk map |
| `+0x08`, `+0x0C` | i32 x2 | x, y (1/64 block) | multiplied by `0.015625` (`FUN_1404CA620` lines 379-380) |
| `+0x10` | i32 | z (1/64 block) | line 381 |
| `+0x14` | u32 | table/hash value compared to `+0x88` of the shop entry | line 435 |
| `+0x18` | u32 | flags bitmask: bit i -> entry i's bool at `+0x24` | line 457 |
| `+0x1C` | u8 | shop kind (`== 5` selects the "open shop" branch) | line 418 |

The in-memory shop entries (`client+0x16468`, stride 0x90, cap/ptr/len
`+0x16460/+0x16468/+0x16470`) hold a name string at `+0x08/+0x10` and a position
at `+0x78/+0x7C/+0x80`.

---

## 7. `noises`, `shots`, `landed`, `notes`

- `noises`: JSON array of 0x28-byte `Noise` records (`struct Noise with 4
  elements`): `n` name string (`+0x08` ptr, `+0x10` len), `p` three i32 at
  `+0x18/+0x1C/+0x20` (1/64 block), `v` u16 at `+0x24`, `f` u16 at `+0x26`
  (`FUN_14022C5F0`). Applied to the sound system after a distance/audibility
  check (`0x1426ED340 = 1600.0`, radius 40 blocks; volume/pitch divided by
  `0x1426ED350 = 100.0`).
  Real sample: `{"n":"drop_splash","p":[10208,4073,19936],"v":22,"f":130}`.
- `shots`: 0x40-byte entries in the receiver (`FUN_14023A0E0` lines 785-971):
  u32 id at `+0x00`, six f32 at `+0x04..+0x1C` (position and direction), and
  kind/state bytes at `+0x1C/+0x1D/+0x1E/+0x1F` (kind `< 3`). Applied as
  projectiles (`bow_shoot`, `wand_cast`).
- `landed`: u32 entries; bit `0x40000000` marks a special case (lines 975-1082).
- `notes`: relayed by our server as a separate top-level `notes` array; the
  client frame field is not decoded here (see `docs/protocol/PROTOCOL.md`: notes
  are not decoded and are omitted by the relay).

---

## 8. Follower materialisation and interpolation

A follower is a client that received `clock` with `lead:false` and applies the
authority's frames.

- **Registry, not simulation.** `folk`/`mobs` frames update per-id registries
  (`client+0xF10` folk, `client+0x1528` mob tracks). The actor vector
  (`client+0x18868`) and mob vector are owned by each client; the AI passes run
  on every record in them (`FUN_140797900` for actors, `FUN_140B732D0` for
  mobs), regardless of who created the entity. There is no "remote" flag that
  disables local AI.
- **Look-at** is client-local and unconditional for alive, non-speaking actors
  (`FUN_1407902F0`, called from the main tick). A server-created snowman still
  turns toward nearby players.
- **Wandering** is client-local too: in state 0 the actor picks a point from the
  shared anchor list, and `if (points_count == 0) return` - with no anchors it
  does not wander. The walk flag `+0x2DC` and the anchors decide it, not the
  frame.
- **Interpolation.** `FUN_1409188E0` records a sample per entity per frame into
  a ring of 16 entries (0x28 bytes: pitch/yaw pair, timestamp f64, position, yaw)
  and blends the rendered pose at a `0.25` smoothing factor per call, with a
  `0.5 s` clamp window and a `0.02 s` lead tolerance (`1e-6 s` epsilon),
  resetting the visual offset when it exceeds `4.0` blocks
  (`0x14273E760 = 1e-6`, `0x14273E768 = 0.02`, `0x14273E770 = 0.5`,
  `0x14273E778 = 0.25`, `0x14273E7A0 = 4.0` as f64/f32).
- **Official cadence.** From the server captures, `mob_frame` is sent at up to
  **10 Hz** (median `t` delta 100 ms, wall delta 0.10-0.11 s, `t` in ms). Frames
  are suppressed when nothing changed, so idle gaps of seconds are normal
  (`_re/captures/server-20261217-011157-444481.log` has both 100 ms and ~2 s
  deltas).

Consequence for a server-steered snowman: a relayed folk record gives the
client the *identity/position/yaw/appearance* of the NPC, but the client AI
then owns its motion (wander, gravity, collision). The server can only steer it
by sending frequent position overrides, which the client AI integrates against
- it is a correction stream, not a puppet. To make it stand still the server
would need the walk flag or the anchor list to be empty, and neither is a
proven frame field (**open**).

---

## 9. The server as the sender

Constraints established from the code and captures:

1. **Direction.** `mob_frame` is a `ServerMessage`, so the server may send it to
   any joined client. Our Hub relay's strip (`folk`, `folk_gone`, `shops`,
   `mobs`, `full`) applies only to frames **relayed from a client** in
   `RelaySim`; a frame the server originates itself can carry them.
2. **`town: true` is mandatory** for `folk` to be applied (`FUN_1404CA620`
   line 118).
3. **`t`** is a u32 millisecond timestamp; it timestamps the samples for
   interpolation, so send monotonically increasing values (e.g. the realm
   clock or `Environment.TickCount64`). `t` need not match wall time exactly,
   but a jump forward snaps the interpolation.
4. **`full`** should be true on the first frame a joining client receives (and
   whenever the list is complete), false for pure deltas. The folk applier arms
   its reconciliation latch on the first full frame per realm.
5. **`sent`** lists the ids present; a first frame should include every id it
   wants kept.
6. **Size limits.** Each blob string is limited to `0x3C01` = 15,361 characters
   of base64 at decode (`FUN_1415FB470` line 61), and the sender chunks at 64
   records per frame. Keep frames well under that; one snowman is ~50 chars.
7. **Ids** are u64 and must be stable across frames and unique in the realm.
   The captured ids are large random-looking values; the Hub potlings use
   deterministic ids (`0x70000000 | ...`), so a snowman could use a reserved
   tag of its own.
8. **Authority.** A client that is the realm authority also sends frames; the
   server relaying both would duplicate entities. Our Hub keeps creatures
   client-owned, so a server-driven snowman should be sent directly to clients
   and the relay's authority frames should not carry the same id.

---

## 10. Prototype

`mob-frame-snowman-example.json` holds the concrete frames. Everything in this
section marked **proposal** is a design choice, not observed protocol.

### 10.1 Standing snowman

```json
{"type":"mob_frame","frame":{"t":123450,"full":true,"town":true,
 "folk":"58vO/B0BAAjARoBBwEAAANGMAgAAAAjARoBBwEAAwEaAQcBAAA"}}
```

The `folk` blob is a real captured NPC record (id `8045962727`, `b0,b1,b2 =
1,0,8`, `f = 34385`, two anchors) re-encoded at the Hall spawn cell centre
`(70.5, 65.0, 64.5)`, yaw 0. The Hall spawn is `(70.7, 65, 64.5)`
(`znw_pb-server/docs/HUB_POTLINGS.md:40`), a walkable cell.

**Unverified:** whether `b0 = 1` is the snowman model. The three bytes are the
only appearance/kind candidates in the record (open, section 11); the blob is a
valid real record, and the in-game check is to send it and see which model
appears, then vary `b0`/`b2` over the observed values (`0..3`, `8/0`) to find
kind 0.

### 10.2 Late joiner

1. Client joins the Hall (`joined`).
2. Server sends one `mob_frame` with `full:true`, `town:true`, `t` = now, and
   a `folk` blob containing every snowman (the id is stable), plus
   `folk_gone` empty.
3. Every 100 ms while the snowman moves, send a delta frame (`full` omitted)
   with the updated `folk` blob (same id).
4. On removal, send `folk_gone:[<id>]`.

Because the Hub relay does not forward `folk`, the server must send these
frames itself to every client in the Hall (not through `RelaySim`).

### 10.3 Walkability on the planks

Measured from `znw_pb-server/worlds/hub/hall_cells.txt` (675,629 cells,
`<HHBH>` x,z,y,state): the feet height in the Hall is 65, so a cell is
standable when the block at `y = 64` is solid and `y = 65`, `y = 66` are air.
That yields **899 cells**, of which **815** are one connected component
`x 41..80, z 41..69` containing the spawn; the supporting block is state 256
(block id 4) for 843 of them and state 64 (block id 1, "planks") for only 6.
This corrects the earlier y=65-state-64 predicate in
[`mob-ai-framework.md`](mob-ai-framework.md) section 3.3: at the spawn the
column is `64@63, 256@64, air@65..` - the y=65 state-64 cells are not the
floor. Solidity of individual block states still needs the block registry
(**open**), so treat non-air as solid.

### 10.4 Wander algorithm (proposal)

On the server, per snowman:

```
every 0.1 s:
    if no path: pick target
        BFS from current cell over walkable cells, depth <= 16
        candidates = reachable cells with 2.5 <= path length <= 16
        target = random candidate        # uniform; or bias to short hops
        path = BFS parent chain          # avoid re-picking for 8 s
    next = next waypoint on path
    d = distance(pos, next)
    if d < 0.15: advance waypoint
    yaw = atan2(next.x - pos.x, next.z - pos.z)   # client heading convention
    pos += normalize(next - pos) * 1.6 * 0.1       # 1.6 blocks/s (client AI speed)
    send folk record: x,y,z * 64, w16 = yaw / (2*pi) * 65536
```

The speed `1.6` and the accept window `2.5..16` are the client's own constants
(`mob-ai-snowfolk.md` section 4.1, `mob-ai-framework.md`); using them keeps the
server-driven motion visually identical to the client's AI. The client AI's
state 1/2/4 (walk / turn / arrived) correspond to: walking with a live target,
turning when the yaw error is large, and a short pause at the destination
(`+0x228 = 1.1 s`).

To make it stand still (**proposal**): stop sending position changes and send
one record with the final position. If the client's local AI still wanders
(because the actor has anchors and walk=1), the only proven local brake is an
empty anchor list - which is not a frame field. This is the main open risk of
the folk path for a steered NPC.

---

## 11. Open items

- Game meaning of `b0`, `b1`, `b2` (kind / variant / flags candidates), of
  `f`, of `g/h/i`, and of the `u32` list. All are fully decoded at the wire
  level and round-trip against 27,420 captured blobs; only their consumer
  semantics are unresolved.
- Whether the folk record can set the actor kind (and therefore spawn a
  snowman) or only updates an actor that already exists locally.
- Exact `sent` reconciliation primitive (insert "seen" vs remove stale).
- Whether a relayed folk actor keeps wandering locally; the walk flag and the
  anchor list are set at actor creation, not in the frame.
- Solidity of the non-air Hall block states (block registry flags).
- `notes` payload schema (the server relays it separately).
