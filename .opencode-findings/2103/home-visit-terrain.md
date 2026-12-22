# Home visit terrain: visitor and owner see different worlds

Build 2103, dev server znw main `6e03e6b`, pebble-re main `3645a98`
(2026-12-22). User report, verbatim: "btw both playrs are in the same realm rn but
see different terrain. fix." and later "also respawning seems broken" / "no i was
able to respawn after rejoin".

Landed: znw_pb-server `fix/home-visit-terrain`, pebble-re `fix/home-visit-terrain`.

## Evidence (dev log `server-20261222-045619-671.log`)

| time | frame | fact |
|---|---|---|
| 10:33:33.919 | S>C `joined` home d493, seed 6430357113538533821, terrain 8, rev 59 | owner `test2` enters its own home; the client then sends `join` for it (10:33:33.982) |
| 10:35:40.956 | C>S `.go test2` | visitor `test` (a4ba) was in its own home (seed 9463094174888386366) |
| 10:35:41.022 | S>C `joined` home d493, seed 6430357113538533821, terrain 8, rev 84 | pushed by the server, **no client `join`** |
| 10:35:41.087 | C>S `get_block_snapshot` home d493 | the client applies the destination metadata/snapshot |
| 10:35:45.854-10:41 | C>S `peek_realm` request 20 **home a4ba** (hundreds of pages) | the client keeps streaming **its own** home, not the destination |
| 10:35:49.034 | S>C `teleported` [145.71927, 64, 184.92459] | `.tp test2`; the server's realm says both are in d493's home |
| 10:35:49.061 | C>S `hello` | the visitor's client reconnected right after the teleport |
| 10:35:50.328 | C>S `join` home d493 | first client-initiated join, on the new connection |
| 10:37:01.357 | C>S `died` cause `fall` | visitor dead, camera inside blocks |

While the visitor was nominally in d493's home, its client uploaded blocks there
as edits with `by: a4ba...` (`edit_blocks` at scattered cells, e.g.
[98,71,173] state 256 `o:192`, [79,76,154] 256, [185,15,151] 4544): these are
world-generation cells with the client's previous state in `o`, not player
edits. The owner's joined and the visitor's joined carried the same seed and the
server served the owner's edits (rev 84), so the seed/snapshot are not the
problem: the visitor's client was still rendering its own generated world.

## Root cause

A server-pushed `joined` only makes the 2103 client rebuild its world when the
realm **kind** changes. Hall -> Home works (the Home portal flow at 10:33 did).
Home -> another Home keeps the same kind, so the client keeps its old terrain,
keeps operating on the old home (the peek stream above) and applies the
destination's snapshot on top. The realm discriminant the client keys on is at
`client+0x6D00` (`docs/tooling/OFFSETS.md`), 0 for Home on both sides; only the
realm key String changes.

The exact client branch was not decompiled: `FUN_1403cf4c0` (the ServerMessage
dispatcher containing the `joined` tag) fails in Ghidra and Tarnish with
"Bad instruction count exceeded / instruction overlaps", and Binary Ninja
returns no HLIL for it. The mechanism above is inferred from the live client's
observable behavior (peek stream, edit uploads, unchanged terrain), not from a
decompiled branch.

Consequences:
- the visitor was teleported into test2's coordinates while still in its own
  world -> inside solid blocks -> fall death at 10:37;
- the visitor's client synced its own terrain into the owner's home, corrupting
  both worlds (the owner later fell into the void in its own home at 10:39:53);
- the death screen's Respawn is client-side and did nothing for ~4.5 minutes
  (no server frames between `died` and `respawned`); a client whose realm switch
  is incomplete is stuck there. Fixing the switch fixes the respawn path.

## Fix

znw_pb-server and the Python parity server (`_re/server.py`):

1. `JoinRealm(..., serverPush: true)` for command-driven realm changes
   (`.go`, `.visit`, `.home`, `.dim`, `.random`, `.hub`, `.edit`, `.hall`,
   `.realm`, `.flat`). When the previous realm is a Home and the destination is
   a different Home, the server stores `pending_realm` and reconnects the client
   instead of pushing `joined`. The client reconnects, sends its own `join`,
   and `pending_realm` redirects it to the destination - the same mechanism the
   Creative Home slot swap already uses. Hall -> Home stays a direct push.
2. `ClientJoinConfirmed`: a pushed realm is unconfirmed until the client sends
   its own `join` (or the join is redirected from `pending_realm`). `.tp
   <player>` refuses to move an unconfirmed session (`Your client is still
   loading this world; wait a moment and try again.`).
3. `.tp <player>` lands on the target's pose instead of one block beside it:
   the target's cell is walkable by definition, the offset cell can be a wall
   or a hole.
4. `grave_owned` is only resent when the owned grave set changes. The client
   retries its edit batch until acknowledged, and every retry called
   `SendGraveOwned` again (92 identical frames for cell [123,59,176] in the dev
   log; the visitor's client alternated state 15173/3392 while the server hid
   the grave from it as air, a fight loop that only ends when the visitor is in
   the right world).
5. On the redirected join, the first pose in the visited Home is answered with
   a normal `teleported` to the owner's pose: the client restores its own last
   position, which belongs to the old world, and would otherwise land in
   unknown terrain. Waiting for the pose (not sending right after `joined`)
   keeps the 2103 client's "unsolicited bare teleport" hazard out of the
   loading path.

The Home edit stream itself is normal client behavior: a client inside a Home
syncs its generated world to the server as edits (the owner's Home is at
revision 1652 for the same reason). It is only harmful when the client is in
the wrong world, so the fix is the world switch, not rejecting edits.

## Tests

- znw `tests/ZnwPbServer.Tests`: `home switch: ...` (pushed Home -> Home
  reconnects, the reconnect join is redirected with the owner's seed, `.tp`
  lands on the owner pose, Hall -> Home stays direct). 507 passed, 0 failed.
- pebble-re `_re/test_server_protocol.py` (parity server): full suite.
- In-game two-client proof: see the report (the user's live screenshots
  `user-now.png` / `second-now.png` are the "before").

## Open

- Exact client branch for the same-kind switch (tooling above) - the reconnect
  route is a protocol-level fix that does not need it.
- `home_size: streamed` semantics (unchanged by this fix).
