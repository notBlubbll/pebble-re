# Experimental proxy features

The independent-server experiment and the official-server proxy are separate.
The proxy offers two local-only conveniences: the `/g` drop command and the
split `/v` toggle below. Use only with a disposable profile; a copied local
profile does not isolate an official online account or world.

## `/g <item> [count]`, `/drop` and `/d`

These are **proxy-local** commands: `/g`, `/drop` and `/d`. The chat frame is
consumed at the proxy and never forwarded upstream, and the proxy answers with
one local acknowledgement. Unless `PEBBLE_PROXY_DROP_UPSTREAM=0`, it also emits
exactly one synthetic `drop_ground_item` for that item id at the player's last
reported position (`pose` or `pose_motion`), in the last joined realm.

```powershell
python _re/proxy.py
# /g 1        -> Dropped 1(stone)
# /d 1        -> Dropped 1(stone)
# /drop 256 3 -> Dropped 3(stick)
```

The stock client never sends an unknown slash command, so a vanilla session can
only reach this with the plain form. Set `PEBBLE_PROXY_DROP_PLAIN=1` to accept
`g 1` / `drop 1` / `d 1` as ordinary chat (off by default; it swallows any chat
that starts with those words).

The acknowledgement shape is selectable so it can be compared in a real client:

| `PEBBLE_PROXY_DROP_REPLY` | message |
|---|---|
| `styled` | senderless `styled_chat` line (the emulator's notice shape) |
| `error` | the client's red notice line |
| `self` | a `styled_chat` attributed to your own player, with `look` if known |
| `all` (default) | sends all three, to see which the client renders best |

Names are only known for the ids in `DROP_NAMES` in `_re/proxy.py`; anything
else prints `item <id>`. The `1 -> stone` mapping is the operator's naming, not
a static decode of the client catalogue.

Honest limits: the synthetic drop has no `carried` record (the client normally
attaches the serialized stack), so the server may reject or ignore it. The reply
means "request sent", not "the server accepted it". And the client has to send
the `/g` frame at all; the stock dispatcher consumes unknown slash commands
locally, so this fires for clients that forward them (a synthetic client, or a
future forward patch) rather than a vanilla 1207 session.

Run the synthetic tests with:

```powershell
python -m unittest _re.test_proxy _re.test_spectator_toggle
```

## `.c` - local creative toggle

Plain chat `.c` flips the proxy's local view between `creative` and `survival`
and answers with a local `game_mode` frame, so the client prints
"Game mode set to Creative." / "... Survival." The frame is consumed at the
proxy; the server keeps whatever mode it already had. Note the direction: the
proxy starts in `creative`, so the first `.c` switches to `survival` and the
second switches back.

A slash command cannot do this from a stock client: every unknown `/` token is
eaten by the dispatcher before the proxy sees it, which is why this is plain
text.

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
