# Private-server command mods

`v.py` is the emulator's opt-in spectator visibility policy
(`PEBBLE_MOD_PRIVATE_VANISH=1`). It treats the reserved ping nonce
`0x504256414E495348` from the `/v` client bridge as the toggle and never
answers it with a pong. A vanished player stays in spectator on the server
while the client is told to render creative, and roster/pose/outfit broadcasts
are reduced. This cannot guarantee that a client discards an already rendered
avatar or that every other information channel hides the player; it is not
complete invisibility. See `docs/server/PROXY.md`.

`test_realm.py` is the opt-in `/test` realm-switch policy. The default is
fail-closed: snapshot pages are rejected so a client cannot be moved into a
realm this server does not implement. With `PEBBLE_MOD_TEST_REALM=1` well-formed snapshot-page batches are accepted and one `test_realm_changing`
is sent after the last page, which lets the client's own local `/test`
scenario run. The flag also makes the server answer the sign-in `PBTEST\0\x03`
ping with nonce+1 (`PBTEST\0\x04`, the client's `/test` owner signal; not yet
proven live). It is still not a hosted test world: nothing is stored, no realm
is created, and the return path relies on the client restoring the realm it
saved before the switch. It does not inject into client memory.
