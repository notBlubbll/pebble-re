# Experimental proxy features

The independent-server experiment and the official-server proxy are separate.
The proxy has an **opt-in, client-view-only** filter for noisy incoming ground
item announcements. It has synthetic tests, but has **not** been validated with
an actual game client. Use only with a disposable profile and no valuable items;
partial client/server ground state can have unverified effects on inventory and
saves. A copied local profile does not isolate an official online account/world.

For a future proxy launch, opt in in the proxy's own PowerShell environment:

```powershell
$env:PEBBLE_PROXY_GROUND_VIEW_FILTER = '1'
python _re/proxy.py
```

The setting is off by default and ignored when `PEBBLE_PROXY_TRANSPARENT=1`.
Existing proxy processes do not reload code or environment changes; enabling it
requires a separate future launch, not a modification of the running client.

The filter forwards at most one **newly visible** ground item per five seconds
per connection and suppresses other new items at exactly the same coordinates
as a currently visible item in the same realm. It filters `ground_news` and
`ground_items` pages, preserving pagination cursors. Suppressed IDs remain hidden
until the server sends their removal, or the proxy connection ends. It does not
queue suppressed items for later display. Valid updates to an already visible ID
pass through; if two visible items later move together, the filter does not
fabricate a removal. It also cannot hide items the client independently created
before an announcement.

This is not an authoritative despawn or a drop-rate limit: server items remain
unchanged and may reappear on reconnect. Client-to-server drop, pickup and
`lost` requests, acknowledgements and server `gone` notices are forwarded
unchanged. The original private capture still contains unfiltered traffic. A
tracking limit disables filtering and forwards subsequent frames unchanged;
malformed or unknown messages also pass unchanged. Do not assume filtering
prevents outgoing spam, duplicates, inventory loss, or server-side clutter.

Run the synthetic unit and proxy-pump tests with:

```powershell
python -m unittest _re.test_ground_display_filter
```

## Experimental `/v`: split local creative and server spectator

This is an **unverified experiment, not a guarantee of invisibility**. With the
opt-in proxy and the version-specific client bridge below, `/v` asks the server
to set the player's mode to `spectator`, while the proxy keeps the client in
`creative`. A second `/v` asks the server to switch to an explicitly chosen
return mode, while leaving the client in creative. The request is not a
broadcast to peers: only the server decides whether to accept the request and
whether or how other players see you. The official server may reject it. A
client-side operator flag is not server authorization. The proxy does **not**
send false coordinates or suppress position updates.

The normal 1207 client consumes unknown `/v` locally before any proxy can see
it. `_re/v_bridge_1207.py` creates a **separate** patched executable from the
exact 2026121207 build (SHA-256 `8ade0046db32508823d699e5fdaf936ad945e6850a4a7be91f7b71146d535610`).
It refuses other builds or an existing output file and never edits the original.
It uses executable section padding and sends the existing mode-2 client event;
it does not create a new protocol type. The bridge requires Python `pefile`.
It has instruction-emulator tests, but has **not** been run in a real client.
The executable's normal runtime assets may also need to be present in a
disposable isolated runtime directory. Do not replace an installed executable.

```powershell
# Choose a non-existing output path in a disposable runtime, not your install.
python _re/v_bridge_1207.py $source1207 $newDisposableExe

# For a separate future proxy launch; select the server-side return mode YOU
# want. This is not automatically the previous server-side mode.
$env:PEBBLE_PROXY_SPLIT_SPECTATOR = '1'
$env:PEBBLE_PROXY_VANISH_RETURN_MODE = 'survival' # or 'creative'
python _re/proxy.py
```

Do not use this patched client without that non-transparent, opted-in proxy:
otherwise `/v` becomes an ordinary spectator request and will **not** toggle.
In transparent mode the trigger goes straight upstream unchanged. In the
opted-in proxy, `/gamemode 2` produces the same indistinguishable client message,
so it **also toggles** this experiment. A manually sent chat `/v` is supported
for custom clients, but is not reachable through the normal 1207 client. Other
local gamemode commands retain their local-only behavior and can change the
local mode after a toggle.

Each toggle displays a senderless error-style notice that a request was made,
not that it succeeded. Server errors are passed through; a `game_mode` response,
if any, is logged in the private capture before being rewritten locally, but is
not proof of invisibility. Original `C>S` captures contain the client's trigger;
separate `P>S` entries record the actual requests generated by this feature.
The requested toggle state is per connection and does not prove server state.
If disconnected before switching back, no return request is automatically
sent and the server may retain spectator mode. Reconnect state is unknown.
Only test with disposable accounts/profiles/worlds and an independent observer;
a copied local profile alone does **not** isolate the official account or
world. Do not use valuable inventory or builds during testing.

The active client and proxy are not reloaded or restarted by these changes.
Offline validation (the bridge emulation tests require `unicorn`):

```powershell
python -m unittest _re.test_spectator_toggle _re.test_v_bridge_1207 _re.test_proxy
```

## Client-side command unlocks (mods/clientside)

`mods/clientside/unlock_1207.py` builds a separate patched copy of the exact
2026121207 executable. It removes specific **client-side** gates:

- the operator command block entry (`/tp`, `/op`, `/deop`, `/kick`, `/ban`, `/unban`)
- the `/day`, `/night` creative check and the `/time`, `/weather` mode and
  permission checks
- the `/visit` mirror requirement
- the 14-condition creative-inventory gate and the item lookup in
  `sub_1402f3010` (replaced with a jump straight to the give arm)

It does **not** grant server permissions: `/tp`, `/op` and the rest still send
the same request and the server still decides. It leaves the
`That command is unavailable in this session.` emitter (`0x140069a01`)
untouched, because that message is the unknown-local-command fallback and
redirecting it would run the wrong command. `/give` needs no patch in 1207; its
handler is ungated. `/test` also stays gated: its owner byte `client+0x3790` is
only written by the internal `PBTEST.4` event, and forcing it would enter an
unverified local realm switch.

Honest limits: the patched gates can run without the state they normally
expect, so an inventory or save inconsistency, or a crash, is possible.
Launch the patched copy with an isolated `PEBBLE_SAVES` root and
`PEBBLE_HANDED_OFF=1`, otherwise the updater may hand off to the installed
build and silently discard the patch. See `mods/clientside/README.md` for the
per-site address evidence and the tests.
