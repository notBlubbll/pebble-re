# 2103 - how a MOB travels through a portal (client side)

> Build 2103 `Pebble.exe` (SHA-256 `3781888a...`), image base `0x140000000`.
> Methods: the running Binary Ninja server (`bn_hlil` / `bn_disasm` / `bn_xrefs` /
> `bn_strings`), Tarnish 2103 on `0x14022FE60`
> (`_re/decompiled/2103/tarnish/sub_14022fe60__0x14022fe60.c`), raw byte reads of
> the exe, and the existing 2103 notes. Static only - no client was run.

## Executive summary

There is **no mob-initiated portal entry anywhere in the client**: the mob AI chain
(the per-mob update `sub_140B91810` including the potling arm `0x140B95308`, the shared
dimmob AI `0x140AD1C10`, and the mob update driver `0x140B732D0`) never reads the portal
vector (`client+0xD8C0`), the portal record, `PortalLead` fields (`open_both`), or the
client's portal-transit state; and the portal use/preview function `sub_1404825E0`
(`online_portals.rs` / `portal_use.rs`) never touches the mob vector or a mob record
(no `+0x4C0/+0x4D8/+0x4E0`, no `+0x355`, no `0x360` stride in 8,600 instructions).
What does exist is on the **player's** transit, inside the shared-mobs tick
`FUN_14022FE60`: when the player is close to a portal destination it sets a transit
state (`+0x165E = 2`) and **drains the pending mob records out of the local mob vector
into a pending Vec at `client+0x12A8`**; after arrival the same function **moves them
back into the mob vector and re-registers them into the destination realm's track map
`client+0x1528`**, then sends a `full` `mob_frame` from the new realm. The client
message is `ClientMessage::MobFrame{ frame }` (no realm field): its `frame` carries the
base64 `mobs` records and the `sent` id array, and the realm is implicit (the realm the
sender is in). Destination clients apply `mobs` into tracks (`0x140005BB0`) and `sent`
reconciles their presence maps. In vanilla only the realm's simulation authority
sends `mob_frame`; in OUR Hub there is no authority and no relay. What remains
unproven: the exact meaning of the mob flags (`+0x352`) that select which mobs are
carried, and whether the drain/merge is a true inter-realm transfer or a re-seat of
the same realm (both readings fit the code found).

---

## 1. What makes a mob enter a portal

### 1.1 The mob AI chain has no portal input

`sub_140B91810` (the per-kind AI entry; the potling arm is `0x140B95308`, resolved by
BN to its containing function, 126 KB of HLIL) was scanned for portal/transit fields
`0x165*`, `0xFA8`, `0xFC0`, `0x6D00`, `0x6D18`: **no hits**. The same scan over
`0x140AD1C10` (shared dimmob AI) and `0x140B732D0` (mob update driver): **no hits**.
Call-target extraction from all three functions shows **no call into any portal-use
function** (`0x1404825E0`, `0x14045DA70`, `0x1401E9660`, `0x1404605C0`,
`0x1402F2440`, `0x140228F50`, `0x140460F70`, `0x1403AE6C0`, `0x1407A18A0`).

The potling arm is only a one-shot effect emitter; there is no movement/portal logic in
it - `docs/builds/2103/mob-ai-potling.md:42`:

> So the potling has **no bespoke movement/attack AI of its own** in the client;
> all of it is the shared dimmob AI (`0x140AD1C10`) plus the shared per-mob update
> (`0x140B91810`), parameterised by the record state.

### 1.2 The dimmob state `+0x355` is a life-cycle/behaviour enum, not a portal state

`+0x355` is the dimmob state byte (`docs/builds/2103/mob-ai-framework.md:20`:
`identity | kind +0x356, variant +0x355, id +0x338`). The AI writes it and the driver
uses other record bytes to retire dead records. BN HLIL of `0x140AD1C10` (state 7):

```
int64_t rcx_47 = r12[3]
result = rax_94 * 0x360
if (*(rcx_47 + result + 0x355) != 7)
goto label_140ad45b4
*(rcx_47 + result + 0x353) = 1
```

and the driver `0x140B732D0` treats `+0x353 == 1` as a removal flag:

```
void* r15_5 = r12_3 * 0x360 + r13
if (*(r15_5 + 0x353) != 1)
memcpy(rbx_2 * 0x360 + r13, r15_5, 0x360)
rbx_2 += 1
sub_140618ca0(r15_5)
```

The mob update also tests state `+0x355` against many values (e.g. `== 0xe`,
`- 2 < 0x12`, `== 0x12`, transitions `*(rsi + 0x355) = 0x11` / `= 0x12`). No portal
record, portal id or realm key is ever passed to this state machine, so **there is no
evidence that any `+0x355` value means "entering a portal"**; the enum's names are not
recovered.

### 1.3 The portal-use code `sub_1404825E0` has no mob input

`sub_1404825E0` is the player's portal preview/use path -
`_opencode-findings/2103/funcs_2103.txt:490`:

> `0x1404825e0  sub_1404825e0  [src/multiplayer/online_portals.rs:484; src/multiplayer/portal_use.rs:120, 125, 126, 290; src/portalwand/shared.rs:263]`

It walks the portal record vector at `client+0xD8C0` (ptr `+0xD8C8`, len `+0xD8D0`,
stride `0x128`, id at `+0xF0`) - Tarnish
`_re/decompiled/bn2103/sub_1404825e0__1404825e0.c:27` and `:34`:

> `int64_t rcx_1 = *(r12 + 0xd8d0)`
> `while ((*(*(r12 + 0xd8c8) + r8_1 + 0xf0) & 0x4000000000000000) == 0)`

A linear disassembly of the whole function (`0x1404825E0 .. 0x14048C22A`, 8,600
instructions; the source-mapped body ends by `0x14048B24F`) contains **zero** matches
for the mob container (`+0x4C0/+0x4D0/+0x4D8/+0x4E0`), the mob state `+0x355`, or the
`0x360` record stride, and only four callees in the mob module range
(`0x140B9BC70` `portalgame.rs:207`, plus `0x140B20920`, `0x140B17AB0`, `0x140B1E600`
RNG/geometry helpers). The only mob-adjacent string it uses is the sound name
`portal_through` (`0x140488CA6`):

> `0x140488ca6  lea     rdx, [rel 0x14270cfb0]`  (`"portal_through"`)
> `0x140488cbb  call    0x140d4ddc0`  (sound emitter)

### 1.4 `open_both`, lead, anchors

`PortalLead` is a server message with fields `realm`, `exit`, `open_both`,
`exit_open_both` - field-name blob at `0x142ED2B50`:
`'PortalLeadrealmexitopen_bothexit_open_both'`. It is consumed by the player
preview/join path (`sub_1404825E0`, `docs/builds/2103/hub-as-dimension-research.md:56`),
never by mob code (section 1.1). Mob records do carry a small `u32` list
(`+0x08` ptr / `+0x10` len, elements at the record's list; the closest thing to
"anchors") but no portal meaning is attached to it in any code found - the shared-mobs
tick only folds those list ids into its sent-id set (`sub_14022fe60.c:696`):
`sub_1419e2920(iVar82,(u64)*(u32 *)(iVar52 + 8 + iVar100) | 0x100000000);`

### 1.5 What actually exists: the PLAYER's portal transit

The transit is driven by a distance test in `FUN_14022FE60` (Tarnish
`sub_14022fe60.c:592-604`):

```
592:     fVar105 = SQRT(fVar105 * fVar105 + fVar151 * fVar151 + fVar114 * fVar114);
593:     if (*(c_char *)(param_1 + 0x165b) == '\0') {
594:       fVar114 = 112.0;
...
599:     *(bool *)(param_1 + 0x165b) = fVar114 < fVar105;
600:     if (fVar114 < fVar105) goto code_r0x000140230494;
601:     cVar12 = *(c_char *)(param_1 + 0x165e);
602:     *(undef1 *)(param_1 + 0x165e) = 2;
603:     cVar33 = '\x02';
604:     iStack_840._0_1_ = '\x01';
```

with the portal destination realm on one side (`+0xFA8`, `+0xFC0`) and the current
realm key on the other (`+0x6D00`, `+0x6D18`, `+0x6A48`, `+0x6A68`), lines 542-557:

```
542:     if ((*(i64 *)(param_1 + 0xfa8) == -1) || ((*(u8 *)(param_1 + 0x1658) & 1) == 0))
...
551:     if ((i32)*(i64 *)(param_1 + 0x6d00) != iVar35) goto code_r0x000140230494;
```

Note the gate at line 542: the transit only starts when **bit 0 of `client+0x1658`**
is set. That byte's identity is not established; if it is the clock `lead` /
authority flag this would make the transit authority-only, but that is **inferred
only** (see section 4).

---

## 2. What happens on the crossing (client that simulates it)

### 2.1 The mob list is drained, not destroyed

On the transit frame the mob vector (`client+0x4C0`, cap `+0x4D0`, ptr `+0x4D8`,
len `+0x4E0`) is emptied into a pending Vec at `client+0x12A8`
(Tarnish `sub_14022fe60.c:4563-4581`):

```
4563:       uStack_748 = (undef1 (*) [16])(param_1 + 0x4d0);
4564:       uVar66 = *(undef8 *)(param_1 + 0x4e0);
4565:       *(undef8 *)(param_1 + 0x4e0) = 0;
...
4581:       sub_1406022f0(param_1 + 0x12a8,&uStack_748);
```

`sub_1406022F0` (BN HLIL) copies each selected `0x360` record into the pending Vec and
compacts it out of the source vector:

```
memcpy(r14_2 * 0x360 + arg1[1], &var_388, 0x360)
arg1[2] = r14_2 + 1
...
result = memmove((rcx_4 - rbx) * 0x360 + rax_1, rcx_4 * 0x360 + rax_1, (rsi_1 - rcx_4) * 0x360)
*(rdi_1 + 0x10) = rsi_1 - rbx
```

The selection is `sub_140E84CC0`: a record is taken only if `+0x352 == 0`,
`+0x353 == 0`, `+0x204 <= 0`, `+0x1FC (health) > 0`, and its id (`+0x338`) is in the
set passed in. That set is built a few lines earlier from mobs with `+0x352 != 0`
(`sub_14022fe60.c:681-690`):

```
681:         iVar38 = *(i64 *)(param_1 + 0x4e0);
...
687:             iVar83 = iVar52 + 0x360;
688:             if (*(c_char *)(iVar52 + 0x352) != '\0') {
689:               sub_1419e2920(iVar82,(u64)*(u32 *)(iVar52 + 0x338) | 0x100000000);
690:               sub_1419e2920(iVar82,(u64)*(u32 *)(iVar52 + 0x338) | 0x200000000);
```

So the carried mobs are exactly the ones flagged `+0x352` (a byte the 2001 notes call
the probable hit byte, unverified: `docs/builds/2001/entities.md:176`), not the ones
nearest the aperture. **The `+0x352` writer was not found** (`grep` over
`_re/decompiled` finds no store to it), so what marks a mob for carrying is
**unproven**.

### 2.2 They are put back after arrival

After the transit (`iStack_840 == 0` and the previous state `cVar12 == 2`, line 656:
`if (bVar102 && (c_char)iStack_840 == '\0') {`), the pending records are appended
back into the (now destination-realm) mob vector (`sub_14022fe60.c:723-732`):

```
723:         iVar91 = *(i64 *)(param_1 + 0x4e0);
724:         if ((u64)(*(i64 *)(param_1 + 0x4d0) - iVar91) < uVar40) {
725:           sub_140ceab70(iVar39,iVar91,uVar40,0x10,0x360);
...
728:           sub_1426443d0(iVar91 * 0x360 + *(i64 *)(param_1 + 0x4d8),uVar66,uVar40 * 0x360);
...
732:         *(u64 *)(param_1 + 0x4e0) = iVar91 + uVar40;
```

and re-seated into the realm's mob-track map `client+0x1528` with the realm key
tokens (`+0xFA8/+0xFE8/+0xFF0/+0x6A48/+0x6A70/+0x6A78`), line 760:

```
760:       sub_140ab36a0(iVar38,iVar61,uVar96,uVar66,uVar90,uVar75);
```

`sub_140AB36A0` (BN HLIL) walks the mob vector and, for records with
`*(rdi_1 + 0x352) == 1`, looks the id up in the track map and copies the track's
health/appearance back into the record (`*(rdi_1 + 0x1fc) = rax_13;`, `+0x300`,
`+0x304`, `+0x200`, `+0x2c8`, `+0x2d0`). That is the destination-side materialisation
step for these records.

### 2.3 Which message is sent

The client message is `ClientMessage::MobFrame` with **one** field, `frame` - the
variant/field name table at `0x142E2BCD6` reads
`'mob_frameframefolk_buybymob_bottlebottle...'`. There is no realm field on the
client message: the realm is implicit in which realm the sender is in.

The sender (`FUN_14022FE60`, `shared_mobs.rs:1172-1173`,
`funcs_2103.txt:256`) builds the `Frame` and writes its fields
(`sub_14022fe60.c:3583-3599`):

```
3583:           *(u32 *)(iVar38 + 0xd8) = uVar70;
3584:           *(bool *)(iVar38 + 0xdc) = bVar102;
3585:           *(undef1 *)(iVar38 + 0xdd) = 1;
...
3599:             sub_1415fad90(&uStack_748,iStack_4d8);
```

(`t` at frame `+0xD8`, `full` at `+0xDC`, `town` at `+0xDD`, and the `mobs` blob encoded by
`sub_1415FAD90`). The `sent` array is the Vec at frame `+0x18/+0x20/+0x28`
(`sub_14022fe60.c:3633-3635`):

```
3633:               *(u64 *)(iVar91 + 0x18) = uVar95;
3634:               *(i64 *******)(iVar91 + 0x20) = ppppppiStack_848;
3635:               *(u64 *)(iVar91 + 0x28) = uVar95;
```

Field layout confirmed by `docs/builds/2103/mob-frame-schemas.md:64-65`:

> `mobs` | `+0x00` | string (base64) ... `sent` | `+0x18` | array of u64 | `FUN_14127EAC0` | decimal ids

So on a crossing the sender emits a `mob_frame` whose `mobs` holds the carried records
and whose `sent` holds their ids, and - because the transit sets the full flag,
`sub_14022fe60.c:655` `bVar102 = cVar12 == '\x02';` and `:787` `bVar102 = true;` - that
frame is `full:true` (frame `+0xDC`, line 3584). The same `Frame` struct (same
`t/full/mobs/sent/town` offsets) is what the server-to-client writer emits
(`docs/builds/2103/mob-frame-schemas.md:27-29`).

**Caveat**: whether the sender really addresses the *destination* realm depends on
whether the realm tokens at `+0xFA8` are the destination and on the transit changing
the client's realm between the drain and the merge; both are consistent with the code
(the merge re-registers with the current tokens) but not proven end-to-end.

---

## 3. How destination-realm clients materialise it

`ServerMessage::MobFrame` has three fields (`struct variant ServerMessage::MobFrame
with 3 elements`, `0x142EF1AAC`) and its `frame` is applied by the dispatcher
`0x14023A0E0` -> mobs applier `0x140005BB0`
(`docs/builds/2103/mob-frame-schemas.md:240-259`).

BN HLIL of `0x140005BB0` shows the two outcomes per `0x48`-byte record: update an
existing track through `sub_1409188E0`, or insert a new one:

```
sub_1419e2100(&var_190, rcx_2, r14_1, &var_248)
...
zmm7_1, zmm8, zmm11, zmm12, zmm13 = sub_1409188e0(&rcx_8[neg.q((zx.q(_tzcnt_u32(r9)) + rax_2) & rdx_3) * 0xb][-0x2a], &var_248, zx.o(var_2d0_1), &var_2dc, zmm8[0], &var_2c0, var_2c8_1)
```

and the `sent` ids reconcile the presence maps:

```
rax_23, zmm1_2 = sub_14129a9f0(arg1 + 0x1458, rdi)
sub_141382e60(&var_248, arg1 + 0x1438, rax_23, rdi, zmm1_2)
...
rax_24, zmm1_3 = sub_14129a9f0(arg1 + 0x1548, rdi)
result = sub_14137ff30(&var_248, arg1 + 0x1528, rax_24, rdi, zmm1_3)
```

The track (`client+0x1528`, entries `0xB0` bytes - `sub_140ab36a0` indexes them with
`* 0xb0`) is then consumed by the materialiser `sub_140AB36A0` (section 2.2), which
writes the track's data into a mob record flagged `+0x352 == 1`.

**Open**: the creation path of a *brand-new* mob record for an id that has no local
record is not established. In `FUN_14022FE60` the mob vector only grows from the
pending Vec (lines 723-732); the track -> record copy is via `sub_140AB36A0`, which
only updates existing records. `docs/builds/2103/mob-frame-schemas.md:263-267` says the
same: "The exact copy `track -> mob record` is **open**".

---

## 4. Does the transfer depend on being the realm simulation authority?

Documented model (`docs/protocol/PROTOCOL.md:711-718`):

> The first joined client is the authority; while it remains an active (non-spectator)
> peer it keeps authority ... Every authority change sends a `clock` snapshot with the
> new `lead` flag to all peers

and Hub exception (`PROTOCOL.md:719-721`):

> In OUR Hub there is no authority at all: `mob_roles` never names a player, a
> Hub client's `clock`/`mob_frame` is ignored (the server authors the Hub clock
> and owns the creatures)

`mob_roles` is a `ServerMessage` with fields `realm`, `authority`, `peers`
(`0x142EF122C` `'MobRoles with 3 elements'`, field blob `'authoritypeers'`).

Statics: the `mob_frame` sender is a client message builder, and the transit code that
carries mobs sits in it; the gate at `sub_14022fe60.c:542` requires bit 0 of
`client+0x1658`, and the frame is only emitted for a realm key the client holds
(`+0x6A48` etc.). Which bit/field `+0x1658` is could not be resolved - if it is the
`lead` flag the carry is authority-only, but that is **not proven**. What is proven is
that followers receive the results: they apply the authority's `mobs`/`sent` into their
tracks (section 3), and the AI then runs locally on every client regardless of origin
(`docs/builds/2103/mob-ai-framework.md:22`):

> driven by | the realm's simulation authority (a client), relayed by the server | each client locally

---

## 5. Explicitly unproven

- The meaning and writer of mob byte `+0x352` (the carry predicate). The 2001 note
  calls it the probable hit byte, unverified (`docs/builds/2001/entities.md:176`).
- Whether the drain/merge is a true inter-realm transfer. It is proven that mob
  records are removed from the vector into `client+0x12A8` during the transit and
  re-inserted and re-registered after it; whether the realm changed in between is
  inferred from the transit state `+0x165E` and the realm tokens, not observed.
- How a destination client creates a mob record for a track id it has never had
  (section 3).
- Names of the `+0x355` dimmob states and of `+0x1658` bits.
- Whether any potling-specific behaviour (e.g. the `0x11` cycle,
  `docs/protocol/PROTOCOL.md:650-653`) interacts with portals: no such code was
  found; the Hub potling/portal-bank policy is server/mod-owned
  (`docs/builds/2103/mob-ai-potling.md:249-260`).
