# Build 2103 - folk tracks to actors: what `mob_frame` `folk` records can and cannot drive

> Derived from the 2103 exe (`Pebble.exe`, 54,910,976 bytes, SHA-256
> `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`, image
> base `0x140000000`), 2026-12-21. Static analysis only; no 2103 client was
> launched for this note. All VAs are preferred-base VAs
> (`RVA = VA - 0x140000000`).
>
> Methods: Ghidra 12.2 headless decompilation of the named functions, a
> whole-program scalar-operand scan of the Ghidra database for the folk-map
> field offsets (`_re/scripts/FindScalar.java`), bounded capstone
> disassembly of call sites, and the 2103 Rust source map
> (`rust_source_map_2103.json`) to name the source files of the functions.
> Claims not directly observed are marked **inferred**.

Companion notes: [`mob-frame-schemas.md`](mob-frame-schemas.md) (the wire
codec and frame fields), [`mob-ai-framework.md`](mob-ai-framework.md) (the AI
update loop), [`mob-ai-snowfolk.md`](mob-ai-snowfolk.md) (the snowman actor
record and state machine).

---

## 0. Verdict in one table

| question | answer |
|---|---|
| Does a `folk` record move an existing actor? | **No.** The folk applier only writes the folk map (`client+0xF10`) and the shop vector. |
| Does an unknown folk id spawn an actor? | **No.** It allocates a track (0x140 bytes) and inserts it as a 0xB0-byte map entry; the actor vector is never consulted. |
| Is there any function between "folk inserted" and "actor moved"? | **No such function exists in the 2103 client.** The only bridge between the two systems is actor -> folk, on the sending side. |
| Can the actor id be made to match a folk id? | Actor ids are `u32` at `+0x2D8` (position hash, uniquified). The sender builds the folk id as `actor_id \| 0x100000000` (u64). Nothing on the receive side compares them. |
| Do local AI and look-at keep running on a folk-tracked actor? | They are not even aware of folk records; they run as for any actor. Look-at runs while alive (`+0x2E5`) and not speaking (`+0x2EC != 5`). |
| Can the server move the snowman through `folk`? | **No.** Server-side steering needs the marker -> actor path specified in section 6 (a clientside change, not a frame field). |

The rest of this note is the evidence, the field semantics, and the prototype
spec that follows from it.

---

## 1. Folk map -> actor (question 1)

### 1.1 The folk map and its entries

`FUN_1404CA620` is the `folk` applier (Ghidra entry; the Rust source map places
it in `src/multiplayer/shared_folk.rs:296/407`, called from the `ServerMessage`
dispatcher `FUN_14023A0E0` at `0x14023C2F5`). It is gated on `town:true`
(line 118 `if (*(char *)(param_3 + 0xdd) == '\x01')`), decodes the base64 blob
(`FUN_1415FB470`, line 121), applies the `full` latch (lines 134-137), and then
for each 0x48-byte record:

- looks the `u64` id (`record+0x18`) up in the hash map whose control/data
  pointer is `client+0xF10` (mask `+0xF18`, item count `+0xF28`, hasher
  `+0xF30`; entry stride `0xB0`);
- on a hit calls `FUN_1409188E0(track, record, time, ...)` (line 238);
- on a miss allocates a `0x140`-byte track object (line 285), fills it, and
  inserts it with `FUN_1419E2100(..., param_1 + 0xF10, id, value)` (line 315).

`folk_gone` ids are removed from the same map (lines 346-366). The `shops`
blob is applied to the shop vector at `client+0x16468` (lines 374-469) and
matches a shop to a folk entry by name and position.

The track value stores the record's list at `+0x30/+0x38`, the id at `+0x48`,
position/yaw at `+0x50..+0x60`, and a 16-entry interpolation ring at
`+0x18` (see `FUN_1409188E0`).

### 1.2 The only code in the binary that touches the folk map

The map lives inside the client struct, so it has no absolute address to take
xrefs on. Instead a Ghidra script walked every instruction of the 2103 program
and reported scalar operands equal to `0xF10`, `0xF18`, `0xF28` or `0xF30`
(`_re/scripts/FindScalar.java`, run through `analyzeHeadless -postScript` with
the offsets as arguments). 269
operands matched; almost all are stack-frame displacements (`[RSP+0xF10]`,
`[RBP+0xF30]`) or fields of unrelated objects. The matches that are relative to
the client object are exactly:

| address | function | instruction |
|---|---|---|
| `0x1404C9B6F` | `FUN_1404C9B40` | `LEA RCX,[RSI+0xF10]` (map clear, line 37) |
| `0x1404CA965` | `FUN_1404CA620` | `CMP qword ptr [RSI+0xF28],0x0` |
| `0x1404CA98A` | `FUN_1404CA620` | `MOV RCX,qword ptr [RSI+0xF10]` |
| `0x1404CA991` | `FUN_1404CA620` | `MOV RDX,qword ptr [RSI+0xF18]` |
| `0x1404CAAD0` | `FUN_1404CA620` | `LEA RDX,[RSI+0xF10]` (insert) |
| `0x1404CAC37` | `FUN_1404CA620` | `LEA RDX,[RSI+0xF10]` (folk_gone) |

No actor function, no renderer and no AI function appears in the list. In
particular `FUN_140797900` (the per-frame actor pass), `FUN_140330A00` (the main
tick), `FUN_1407902F0` (look-at) and `FUN_140798900` (the actor constructor)
contain no reference to the folk map.

`FUN_1404C9B40` is the realm-transition teardown, not a synchroniser: it clears
the folk map (line 37), resets the `full` latches at `+0xE28/+0xE38`
(lines 54-55), clears the actor vector in one realm-transition branch
(`FUN_1405E86B0(param_1 + 0x18868)`, line 71), resets every actor's pose byte
`+0x2E9` to 2 (lines 75-104), and drains the shop-interaction map at `+0xF70`
through `FUN_1404CB0D0` (a shop UI routine that reads the shop vector at
`+0x16468`, not the actor vector).

### 1.3 The actor -> folk direction exists; the reverse does not

On the authority client, `FUN_14022FE60` (the `mob_frame` builder) calls
`FUN_140852220(&client+0x18868, ...)` (line 3479). That function iterates the
actor vector (stride `0x2F0`), and for each actor:

```c
uStack_1b4 = *(uint *)(lVar6 + 0x2d8 + lVar18);   // actor id (u32)
...
uStack_1f8 = (ulonglong)uStack_1b4 | 0x100000000; // folk id = actor id | bit 32
...
FUN_1419E26E0(&lStack_130, lStack_1f0, uStack_1f8, &uStack_178); // send cache
```

(lines 153 and 176, insertion at 491). The resulting 0x48-byte records are
appended to the frame's `folk` blob (lines 501-512). A second loop builds folk
records from the shop vector (id `shop+0x70`, position `shop+0x78`, table value
`shop+0x88`, lines 3502-3737).

Consistency check from the captures: the `folk_gone` id `4506774022` is
`0x100000000 | 211806726`, i.e. high dword 1, exactly the actor-sourced shape.
The `folk` record id `16214091156` (`0x3C63BDBD94`) has a different high dword,
consistent with the other (shop/persisted) id source.

So the data flow proven by the code is:

```text
actor Vec (+0x18868) ──FUN_140852220──> folk records ──FUN_1415FAD90──> wire
shop  Vec (+0x16468) ──FUN_140236... ──┘

wire ──FUN_1415FB470──> folk map (+0xF10) ──FUN_1409188E0──> interpolation track
                                                    └─> shops UI (+0x16468)
```

There is no arrow back into the actor vector. `folk` is a registry/mirror of
NPC and shop state, not a spawn or movement channel.

### 1.4 How an actor gets its id

`FUN_140798900` is the actor constructor (4 arguments: `&actor_vec`,
`appearance u64`, `&position`, `yaw`). It:

1. quantises the spawn position (`floor(pos * 64.0)`, lines 379-383);
2. hashes the three integers (lines 405-408) into `iStack_f0`, forcing it
   non-zero (line 409);
3. makes it unique by scanning the existing vector's `+0x2D8` fields and
   incrementing (lines 410-419);
4. appends the 0x2F0-byte record and returns its index (lines 517-518).

The id is therefore a `u32` derived from the spawn position, stored at
`+0x2D8`. It is not an argument and not a frame field. A spawn stub that wants a
server-chosen id can overwrite `+0x2D8` after the constructor returns (the
handler already recomputes the record pointer from the vector data and the
returned index), but doing so makes no folk record match, because the receive
side never compares them.

---

## 2. Track application vs local AI (question 2)

### 2.1 There is no track application to an actor

`FUN_1409188E0` is an interpolation-track updater: it appends a 0x28-byte sample
(position, yaw, timestamp) to a 16-entry ring, clamps the sample window
(`0.5 s`), blends a visual offset at `0.25` per call, and resets the offset when
it exceeds `4.0` blocks (`0x14273E760 = 1e-6`, `0x14273E768 = 0.02`,
`0x14273E770 = 0.5`, `0x14273E778 = 0.25`, `0x14273E7A0 = 4.0`). Its output is
the folk track used by the folk/shop consumers. It never takes an actor
pointer, and its caller `FUN_1404CA620` has no actor access.

Consequence: a folk record cannot fight the wander AI, because it never writes
`+0x1EC/+0x1F4` (physics position), `+0x210/+0x214` (yaw), `+0x2DC` (walk),
`+0x98` (anchor) or `+0x2EC` (state).

### 2.2 What actually stops a snowman from wandering

From [`mob-ai-snowfolk.md`](mob-ai-snowfolk.md) (HLIL of `FUN_140799E00`) and
the constructor/teleport code:

| brake | field | evidence |
|---|---|---|
| kind-0 point-list wander needs a non-empty shared point list | `+0x98` anchor block, copied by the manager into the shared list; `if (points_count == 0) return` | `mob-ai-snowfolk.md` section 4.1 |
| social wander (kinds 1..5 only) | requires `+0x2DC == 1` | `0x14079BC67 cmp byte ptr [rsi+0x2dc],1`, section 4.2 |
| a live wander target | `+0x148` target node, `+0x14C/+0x154` target position | section 2 |
| walking state | `+0x2EC` state 0..7 | section 3 |

The shared point list is built from **every** actor's `+0x98` anchor, so
clearing our snowman's anchor is necessary but not sufficient if other Hall
actors have anchors. With the walk flag at 0 the kinds 1..5 branch is off, but
the kind-0 branch's own walk gate is not shown in the extracted HLIL (**open**,
not re-extracted here). The reliable brake for a server-steered snowman is the
10 Hz position write itself (section 6), with anchors and walk cleared as
best-effort.

Look-at is independent: `FUN_1407902F0` runs for alive actors
(`+0x2E5`) that are not speaking (`+0x2EC != 5`) and writes the look target
`+0x1A8..+0x1B8`, timer `+0x1C0` and latch `+0x1A4`. Keeping those conditions
true preserves look-at while position is driven from outside.

### 2.3 Teleport, not lead

The client's own teleport helper `FUN_140247DB0(actor_data, len, index, &pos, yaw)`
writes position `+0x1EC/+0x1F4` and its copy `+0x1F8/+0x200`, zeroes horizontal
velocity `+0x204/+0x20C`, sets yaw `+0x210/+0x214`, and clears motion state
(`+0x28`, `+0x30`, `+0x40`, `+0x48`, `+0x5C`, `+0x78`, `+0x7C`, `+0x7E`,
`+0x280..+0x290`, lines 21-41). It is called from the main tick at
`0x1403397C7`. A server-driven client that calls this can place the snowman
exactly; it does not have to lead it at the AI speed of 1.6 blocks/s.

---

## 3. Record field semantics (question 3)

The wire codec is fully proven in [`mob-frame-schemas.md`](mob-frame-schemas.md)
section 3 and round-trips against 27,420 captured blobs. What is proven about
the meaning of each field:

| field | meaning | evidence |
|---|---|---|
| `id` (+0x18, u64) | folk entry key. Actor-sourced entries are `actor_id \| 0x100000000`; shop-sourced entries are `shop+0x70` | `FUN_140852220:176` (key), `:491` (cache insert), `:427-433` (record `+0x18` equals that key), `FUN_14022FE60:3723` (shop) |
| `x,y,z` (+0x20..0x28) | position, 1/64 block | `FUN_140005BB0` (schema section 3.3) |
| yaw (+0x30, u16) | turn fraction, `2*pi/65536` | schema section 3.3 |
| list (+0x08 ptr, +0x10 len) | 4-u32 groups. `FUN_140A92F60` starts the list with one group and, when the flag at the start of its input struct is 1, appends the anchor `(x, y, z, yaw)` from that struct (lines 89-139). In the captured folk sample the two groups are identical to the record position, i.e. the first group is the NPC's own position (**inferred** from the capture, not from names) | `FUN_140A92F60:89-139`, schema section 3.4 |
| `b0,b1,b2` (+0x32..0x34) | three consecutive bytes of the sender's record view, compared for change detection. Their meaning is **not proven**; the decompiler's stack-slot mapping inside the inlined sender is not reliable enough to assert which actor offsets they come from | `FUN_140A92F60:232-243`, `FUN_140852220:427-437` |
| `f` (+0x2C, u32) | sender-side view field; the shop path writes `shop+0x88` (the table/hash value the shops applier also compares) | `FUN_14022FE60:508`, schema section 6 |
| `g,h,i` (+0x38..0x40) | sender-side view fields (a scaled direction vector appears among the inputs); **not proven** | `FUN_140A92F60:244-246` |

Captured correlations (official server, schema section 5.2) are the best
empirical guide for the unproven bytes: grounded Hall NPCs at `y = 65` are
`(b0,b1,b2) = (1,0,8)`, `(1,4,8)` or `(2,0,8)` with an 8-element list, while
airborne NPCs at `y = 78..100` are `(1,0,0)` or `(3,0,0)` with a 4-element list.
`b2 = 8` correlates with "standing on the floor"; `b2 = 0` with "no floor
anchor".

**What makes a record a plain kind-0 snowman:** no value is proven to do that,
because the record has no actor-kind field. The actor kind `+0x2E2` is local to
the client and is never written by the folk applier. For a registry entry that
looks like a grounded NPC, use a real captured grounded record shape
(`b0,b1,b2 = 1,0,8`, two list groups) - as the prototype frame in
[`mob-frame-snowman-example.json`](mob-frame-snowman-example.json) already does -
and treat the model it may render as **unverified**.

---

## 4. Ids and the marker (question 4)

### 4.1 What the id can be

- Actor record id: `u32` at `+0x2D8` (constructor, section 1.4).
- Folk id: `u64`; for actors `actor_id | 0x100000000`, for shops an arbitrary
  persisted u64.
- Mob record id: `u32` at `+0x338` (the potling mod already writes it).

Because no receive-side code compares a folk id with an actor id, the marker id
is only useful as **our own** handle for the snowman. Use the actor id space
(u32) so a future folk entry can be `0x100000000 | id` if that ever becomes
meaningful.

### 4.2 Marker payload

`chat_notice` dispatches `0x01 0x10..0x1F` through a table of table-relative
offsets and calls the handler with `rcx = client`, `r10 = message text`,
`r9 = message length` (`chat_notice_1602.py` lines 29-44). `hub_potlings`
already parses text payloads in exactly this ABI: `0x01 0x11 C<A-Z>#<8 hex>` and
`0x01 0x12 k<8 hex>*` (`hub_potlings_1602.py` lines 285-296, stub lines
107-129).

Proposed extension of the existing snowman marker (`0x01 0x10`, byte 2 is the
command; unknown/short payloads keep today's "spawn at player+3" behaviour):

```text
01 10 53 <8 hex id>                                   S  spawn (idempotent)
01 10 4D <8 hex id> <8 hex x> <8 hex y> <8 hex z> <4 hex yaw>   M  move
01 10 52 <8 hex id>                                   R  remove
```

- id: u32 hex, the value written to actor `+0x2D8`.
- x/y/z: signed i32 hex in 1/64 block units, the same fixed point as the folk
  record, so the server can reuse its position integers unchanged.
- yaw: u16 hex, the same turn fraction as the folk record.

The payload is ASCII, 2-39 bytes; the error-message channel already carries
longer text.

### 4.3 Handler changes (spec only - no mod code changed here)

On `S`:

1. Find a live kind-0 actor with `+0x2D8 == id` (scan the vector at
   `client+0x18868`, cap/ptr/len `+0x18868/+0x18870/+0x18878`, stride
   `0x2F0`). If found, do nothing (idempotent).
2. Otherwise call the constructor `0x140798900(&client+0x18868, 2, &pos, yaw)`.
3. On the returned record: `+0x2D8 = id`, `+0x2DC = 0` (walk off),
   `+0x2E2 = 0` (kind 0), `+0x2E5 = 1` (alive), `+0x2E7 = 0` (not dead),
   `+0x2EC = 0` (state idle), `+0x148 = 0` (no target), `+0x190 = 0` (no anchor),
   zero the `+0x98` anchor block and empty the `+0x18` point-list Vec.
4. Call the teleport helper `FUN_140247DB0(data, len, index, &pos, yaw)` so the
   actor is at the server position with the server yaw.

On `M`: find the actor by `+0x2D8 == id` (kind 0, not dead) and call
`FUN_140247DB0` with the decoded position and yaw. This overwrites the local
physics result every tick; the local AI still runs between ticks but cannot
accumulate more than one tick of drift.

On `R`: set `+0x2E7 = 1` (dead) so the manager reaps it, or run the game's own
removal path for the vector entry.

Implementation options: extend the existing assembly handler (it is a stub in
an `.rdata` cave; the potling stub shows the hex parser pattern), or add a
native Rust function to the `hub_snowman` mod (the mod already ships native
slots such as `hub_snowman.hall_gate`). The native route is preferable for the
parser and the actor scan.

---

## 5. Timing (question 5)

### 5.1 Official cadence

The official server sends `mob_frame` at up to 10 Hz (median `t` delta 100 ms,
`t` in milliseconds), and suppresses frames when nothing changed
([`mob-frame-schemas.md`](mob-frame-schemas.md) section 8). `t` timestamps the
interpolation samples, so it must be monotonic per stream.

### 5.2 Interpolation facts

Per folk track: a 16-entry ring of 0x28-byte samples, a 0.5 s clamp window, a
0.02 s lead tolerance, a 0.25 per-call blend of the visual offset, and a 4.0
block reset (`FUN_1409188E0`; constants in schema section 8). This smooths
*rendering* of the registry; it does not smooth actor physics.

### 5.3 Recommended streams for the prototype

- **Steering (the authoritative stream):** one `M` marker per snowman every
  100 ms while it moves, with position and yaw. Each marker teleports, so two
  clients that receive the same markers show the same position (the only
  divergence is one tick of local AI between markers, bounded by 1.6 blocks/s x
  0.1 s = 0.16 blocks and reset every tick). While standing, send nothing
  (markers are also suppressed when nothing changed) or repeat the last `M`
  once per second as a keep-alive.
- **Registry (`folk`, optional/cosmetic):** one `mob_frame` with
  `town:true`, `full:true`, `t` = current ms and the snowman's folk record when
  a client joins, then a delta at 10 Hz only if its record fields change. This
  drives shops/dialogue bookkeeping, not the snowman.
- **Late joiner:** send `S` (spawn) followed by the first `M` (position) and,
  if desired, the full folk frame. Spawning at the player offset first and
  teleporting immediately avoids a one-frame pop at the default position.
- **`sent`:** list the ids present on the first frame of a stream; the exact
  reconciliation primitive is **open** (schema section 11) and it does not
  affect the marker path.
- **Sizing:** a `folk` blob is capped at 15,361 base64 characters and chunked
  at 64 records per frame; one snowman record is ~50 characters.

---

## 6. Prototype spec (summary)

Server:

1. Simulate the snowman on the Hub deck (walkable cells; 1.6 blocks/s or any
   speed, since the client is teleported).
2. On a client joining the Hall: `S<id>` then `M<id><pos><yaw>`.
3. Every 100 ms while moving: `M<id><pos><yaw>` to every Hall client.
4. On removal: `R<id>`.
5. Optionally send the `folk` registry frame once with `full:true, town:true`.

Client (`hub_snowman`):

1. Parse the payload after `0x01 0x10` (section 4.2).
2. Keep an id set; `S` constructs once with walk 0, kind 0, anchors cleared,
   alive, idle; `M` teleports by id; `R` kills.
3. Look-at is left untouched (`+0x2E5 = 1`, `+0x2EC != 5`).
4. The existing Hall gate becomes "no live kind-0 actor with this id" instead
   of "no live kind-0 snowman at all".

Open risks: the marker channel is a text `error` message per tick (10 msgs/s
per snowman - fine for one, needs batching for many); the handler must preserve
non-volatile registers and return with `ret` (ABI in `chat_notice_1602.py`
lines 29-44); the shared point list can still pull the actor between teleports
if other actors have anchors.

---

## 7. Evidence index

| claim | function / address | key lines |
|---|---|---|
| folk apply, `town` gate, map insert | `FUN_1404CA620` (`0x1404CA620`) | 118, 121, 134-137, 170, 238, 285, 315, 346-366 |
| dispatcher call | `FUN_14023A0E0` | 1084 |
| realm teardown clears folk map and actors | `FUN_1404C9B40` (`0x1404C9B40`) | 32-37, 54-55, 71, 75-104, 167-196 |
| shop UI map reader | `FUN_1404CB0D0` | 62-63, 72-108 |
| actor constructor / id | `FUN_140798900` | 379-419, 517-518 |
| actor -> folk record | `FUN_140852220` | 153, 176, 491, 501-512 |
| frame builder | `FUN_14022FE60` | 3479, 3502-3737 |
| record view from actor block | `FUN_140A92F60` | 89-139, 232-246 |
| interpolation track | `FUN_1409188E0` | 66-93, 156-160 |
| teleport helper | `FUN_140247DB0` | 21-41 |
| marker ABI | `chat_notice_1602.py` | 29-44 |
| marker payload precedent | `hub_potlings_1602.py` | 285-296, 107-129 |
| snowman 2103 constants | `hub_snowman_1602.py` | 161-213, 225-232 |
| AI brakes | `mob-ai-snowfolk.md` | sections 3, 4.1, 4.2 |

## 8. Open items

- Semantic of `b0/b1/b2`, `f`, `g/h/i` beyond the sender-side origins above;
  a live A/B test (vary one byte) is the only way to settle them.
- Whether the kind-0 point-list wander is also gated by the walk flag
  `+0x2DC` (the existing extraction only shows the gate for kinds 1..5).
- The exact `sent` reconciliation primitive.
- Whether a folk entry ever has a rendering consumer outside the shop UI
  (no client-relative reader exists beyond the two shared_folk functions, so
  any such consumer would have to receive the map by reference from them).
