# Experimental local server

`_re/server.py` and `_re/local_auth.py` implement a partial independent local
Pebble server and password-login endpoint. They are **not production services**:
bind them to loopback only, use synthetic local credentials, and back up any
existing profiles and worlds before testing. Never reuse an official password.
See [`LOGIN.md`](LOGIN.md) for the launcher and account flow, and
[`../PROTOCOL.md`](../PROTOCOL.md) for implemented and unverified protocol behavior.

Client and server state, captured packets, login tokens, webhook configuration,
and real player appearances must remain private. The client can make writes
outside its configured save root; complete isolation is not established.

## Geometry and isolated tests

The experimental server defaults to reading `_re/snapshot_cells.txt` and
`_re/hall_cells.txt`. These are private captured geometry, intentionally not
distributed. `PEBBLE_HOME_CELLS` and `PEBBLE_HALL_CELLS` can point to other
base64-encoded cell snapshots. Do not substitute test fixtures for existing
world geometry: that would change what a client sees.

The protocol, account and webhook tests generate small **synthetic** geometry
and use disposable directories and loopback ports; they do not require those
private geometry files. The optional real-capture test is skipped if its
private capture is absent.

```powershell
python -m unittest _re.test_ground_items _re.test_server_protocol _re.test_accounts _re.test_friends _re.test_discord_webhook _re.test_local_auth
```

## Ground-item experiment (disposable profiles only)

Ground transactions are **disabled by default**; their mutation packets are
ignored as in the earlier server, which is not a promise of client-side safety.
For a separate test server with an explicitly configured, disposable
`PEBBLE_STATE_DIR`, `PEBBLE_EXPERIMENTAL_GROUND=1` enables a
non-authoritative prototype. It stores ground items in `ground-items.sqlite3`
under the state directory, with SQLite WAL and full-sync commits. For a running
database, use SQLite's online backup API rather than copying files independently;
otherwise take a consistent backup while the server is stopped. Database files
and sidecars contain private game data; never copy them into the repository. The
experiment refuses to start with a state directory that overlaps the default,
but cannot verify that a different directory or client profile is disposable.

The prototype accepts client-reported drops and throws, lists items by realm in
bounded pages, sends realm-scoped updates, and handles only full-stack pickups.
It preserves opaque stack and carried-object metadata. Drop receipts prevent an
identical retransmission from spawning a second copy; pickup records retain an
audit of the removed item. They are not an automatic recovery mechanism.
In particular, a repeated pickup after a successful removal receives a failure
response, not a replay of the original success; a lost acknowledgement cannot
be resolved from the wire alone. Drop IDs are single-use per realm, even after
pickup. Pagination also has no stable snapshot across concurrent mutations.
Settlement and release update position/velocity and held state based on captured
examples. Partial pickup is rejected; `lost:true` is left unchanged and receives
no pickup reply. Actual mining authority, expiration and destruction are not
implemented. The persistent audit tables grow over time and are not bounded by
the active-item limit. Clients in a realm can request updates to its items; this
experiment does not enforce ownership or validate whether a drop is legitimate.

**Durable ground storage is not an atomic inventory transfer.** The client owns
and uploads progress separately; a crash, disconnect, untrusted client or lost
acknowledgement can still lose or duplicate an item. Client behavior on the
captured drop-rejection form is also unverified. Do not test with existing saves
or valuable items. No unmodified-client drop/pickup test has been completed
against this prototype, and even a configured
client save root may not fully isolate the installed profile. When storage is
disabled but its database already exists, ground snapshots report an error
instead of pretending the saved ground items are absent.

## Existing legacy worlds

Older versions used a shared player ID and home seed. Those values are private
and no longer belong in the source. An existing installation can place them in
the gitignored `_re/private-legacy.json`, or point `PEBBLE_LEGACY_CONFIG` at a
private JSON file. Example values below are synthetic, **not** a replacement
for an existing installation's values:

```json
{"player_id":"00000000000000000000000000000002","home_seed":42}
```

The ID must be 32 lowercase hexadecimal characters and the seed an unsigned
64-bit integer. If an older profile has no saved home seed and no legacy seed
is configured, the server refuses that login instead of silently assigning a
different world. Fresh profiles get separate persisted seeds. Do not change an
existing world's ID or seed merely to match this example.

## Known limitations

- Untagged chat is rejected by default because it does not reveal the selected
  audience. `PEBBLE_UNTAGGED_CHAT=global` is only a test override and can expose
  private intent. Friends and world chat need multi-client verification.
- The ground-item experiment is disabled by default and cannot guarantee safe
  inventory transfers; see the detailed warning above.
- Current movement, teleports, notices, appearance and simulation behavior are
  partial; the real client may enforce its own checks. See the protocol notes.
- The optional Discord bridge forwards only explicit global chat and is disabled
  without private configuration; see [`DISCORD.md`](DISCORD.md). The optional
  control API is described in [`LOCAL_API.md`](LOCAL_API.md).
