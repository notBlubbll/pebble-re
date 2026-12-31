# Block protection / dungeon edit refusal - part A (build 2301, 2026-12-31)

Written by the primary agent from the research agent's report (its tools stopped before it
could save). Decompiler outputs it left under `_re/decompiled/zword/2301/`:
`block_edit_apply_1404d2230.c`, `block_edit_apply_1403b27e0.c`, `realm_block_tick_1403addd0.c`,
`block_batch_gate_141776630.c`, `block_send_1417b43f0.c`, `quick_cross_reset_1404d06c0.c`,
`edit_blocks_edits_serializer_141562940.c`, `dungeon_sync_1404c9c40.c`,
`dungeon_attack_1404cbd10.c`, `deadline_1425d8580.c`.

## Q1 - the two places that compare a server rejection text with "That area is protected."

- `0x1404d2230` (function `0x1404d2230..0x1404d23fa`, `src/multiplayer/quick_cross.rs:262`) and
  `0x1403b27e0` (`0x1403b27e0..0x1403b2a7d`, `src/multiplayer/realms.rs:1100`).
- Both are reached from the handlers of two SERVER frames: `blocks_rejected` (tag 45,
  `sub_1403ba580`, which calls them at `0x1403ba62f` / `0x1403ba6b8`) and `block_flush_rejected`
  (tag 48, `sub_1403cb830`, calls at `0x1403cb8fa` / `0x1403cb98e`).
- Behaviour on the exact text `"That area is protected."` (23 bytes, compared with two
  `pcmpeqb` against `"That area is pro"` and `"ea is protected."`): the client only sets a
  1-second deadline on its block-sync state (`sub_1417784c0(obj, now, 1 s)` with
  `obj = client+0x6e48` or `client+0xb510`), which delays the next block batch flush
  (`sub_141776630`), and returns. It does NOT store the text, does NOT reset the realm, does
  NOT revert the local block.
- `"wait briefly between realm block batches"` is the only other special text: the same with an
  80 ms deadline (`0x4c4b400` ns).
- ANY OTHER text triggers a disruptive reset: `sub_1404d06c0` (a whole client world/realm
  rebuild, 394 lines) on the quick_cross path, and a `client+0x6450/0xb748/0xaf41` reset on the
  realms path.
- "Your home is protected" (`0x1426e9063`) is a static HUD text of `sub_14005b520`, unrelated.

## Q2 - the `edit_blocks` client frame and its gates

- ClientMessage discriminant 28 = `edit_blocks` (serializer `0x14152d3f8`; the `edits` slice
  has 28-byte elements).
- Batch builder `sub_1417b43f0` (`src/multiplayer/client.rs:477`), called from the per-frame
  tick `sub_1403addd0` at `0x1403adeb3` (object `client+0x6e48`, not gated by `editable`) and
  at `0x1403ae3f0` (object `client+0xb510`), where `0x1403adecb cmp byte ptr [rdi+0xb720],0`
  / `0x1403aded2 je 0x1403ae3f5` skips the batch when `editable == 0`.
- Single-cell builder `sub_140156690` (`src/world.rs:371`): requires
  `*(u32*)(client+0xf610) == 1` (`0x1401566a9 jne 0x14015674b`) and
  `*(u64*)(client+0x5280) == 0` (`0x1401566b7 jne 0x14015674b`); no `editable` read.
- Mining: `sub_14047d410` builds `block_damage` (tag 0xb2) and `sub_14047d640` builds
  `block_motion` (tag 0xb3, early return at `0x14047d64d` when `client[0x10f11] != 1`,
  `b728/b768 != -1`, flying, or no realm).
- The block-damage/break accumulation is gated in the caller (`fn_14032c3b0`, `0x14032e54e`):
  `realm kind != 1` AND `editable == 1`, else `jne 0x14032e9ce` (skip). So in OUR Hall-kind
  Hub with `editable 0` the client never accumulates block damage - it only plays the "Mine"
  motion (matches the dev log: `block_motion` frames only, no `block_damage`, no `edit_blocks`).

## Q3 - dungeons

- `dungeon` = ServerMessage tag 156 (`0x9c`), handled by `sub_140238ce0` `case 0x24`
  (`handler_140238ce0.c:138`). It writes only dungeon state: `client+0x5828..0x585c`,
  `client+0x5860..0x5878` (realm id + key), `client+0x5968`, and the mode bytes
  `client+0x5ab8..0x5abb`.
- None of the edit/mining gates above read those fields. No dungeon-specific "no block edits"
  gate was found in the client's edit path: edits are gated by `editable` (`0xb720`) and the
  realm id/kind only. (Not established: how the official client stops edits in a dungeon.)

## Q4 - recommendation for OUR arena

- Server side: when rejecting an edit, never send `blocks_rejected`/`block_flush_rejected`
  with a free text other than the two official ones (a free text makes the client rebuild its
  world). Today's path - `blocks_changed` restoring the cell plus a chat notice
  (`RejectReadOnlyEdits`) - is safe. If a `blocks_rejected` frame is ever used, its text must
  be exactly `"That area is protected."` and the correction must still be sent, because the
  handler does not revert the local block.
- Client side (to stop the mining MOTION in the arena, which is what the user sees): the
  motion is driven by the block-target fields the shot update writes after our scan hook let
  the target path run (`L_140382b17`, `client[0x7d0]`, `client[0xfb]`, `client[0xbc0]`,
  `client[0x355c]`). The candidate refuse gates on the send side are
  `0x1403aded2 je 0x1403ae3f5` (realm batch, already skipped when `editable == 0`),
  `0x1401566a9`/`0x1401566b7 jne 0x14015674b` (single-cell edits) and
  `0x14032e56e jne 0x14032e9ce` (block damage; already skipped in a Hall). The smallest fix is
  part B's: keep the picker's player answer, drop the block-target stores.

Unverified: whether any UI shows the stored rejection text; the exact JSON field names of
`blocks_rejected`/`block_flush_rejected` beyond realm + reason; all of it is static (no game).
