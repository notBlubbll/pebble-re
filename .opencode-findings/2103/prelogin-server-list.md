# Pre-login server listing: picture, ping, players

Follow-up to `.opencode-findings/2103/real-server-emulation.md`. The user
corrected one conclusion: the listing *before* login shows a picture, a ping
and (probably) players. Findings for the 2103 exe (`3781888a...`), the
shipped assets, and the pre-login captures.

## 1. The screen

The title-screen `Servers` entry is drawn by the giant menu function in
`src/artgame.rs` (source map: `0x1400b931d`, `0x1400b94fc`, `0x1400ba225` all
resolve to `src/artgame.rs:151`). The `Servers` button (`0x1400ba225`) sets
`[client+0x6a98] = -1`, `[client+0x6aa8] = 2`, `[client+0x6ad0] = -1` and jumps
to the screen code at `0x1400b931d`.

## 2. Picture

- Shipped asset: `assets/textures/ui/server_pebble.png`, listed in
  `assets/package-manifest.json` with SHA-256
  `d2019442b66e9bd113bcb97928a025240d807b3bfe985bbf5cbfb7403a9f3bb0`
  (`"textures/ui/server_pebble.png": "d2019442..."`).
- The client's string pool at `0x142deaf4b` holds `ui/server_pebble` directly
  followed by ` ms` and `-- ms` (dump: `ui/server_pebble\xc0\x03 ms\x00-- ms`).
- It is never downloaded: the 2103 client's HTTP surface is nine JSON routes
  (`/api/latest`, `/api/device/start|poll|download`, `/api/game-login`,
  `/api/startup/v1`, `/api/game-start|crash|report`, strings at
  `0x142e34ad1`..`0x142e3c97b`), with no image route.
- Operator action: replace `assets/textures/ui/server_pebble.png`.

## 3. Ping

- Labels ` ms` and `-- ms` (same string pool as the picture) = measured and
  not-yet-measured.
- The only pre-login traffic is the probe connection: `accept`, `ping`
  `PBSTATS\x01`, `pong` `PBSTATS\x02`, `close`, repeated about every 5 s
  (`server-20261222-115103-115940.log`; the whole file is a sequence of these
  until the user signs in). The RTT of that exchange is the displayed ping;
  the server contributes only the pong.
- No latency field exists in `Pong` (`Pong with 1 element`, `0x142ef09b3`).

## 4. Players

- The label `Online ({arg1})` is at `0x142715c00`, formatted at
  `0x1400b94fc` (`0x14159fa20(out, n, fmt, 15, args, 1)`), with the argument
  taken from `mov eax, dword [rax+0xb678]` at `0x1400b9467`.
- `field_xrefs.py 0xb678` shows that dword is read as a Vec length: entries of
  0x50 bytes at `+0xb670` (`0x1404759e0` iterates `[r15+0xb670]` count
  `[r15+0xb678]`, each entry with a name at `+0x28`/`+0x30`). The only direct
  writes in the image are constants: `0` at `0x1401a3f87` and `0x1401a5a62`,
  `4` at `0x140403dab` (right after building a 4-entry registry whose localized
  names are Moss/Wren/Birch/Fern, HLIL of `0x1404036e0`, `src/world.rs`).
  No write from network data exists.
- Therefore the pre-login listing's player number cannot come from the
  server: pre-login the wire carries only `ping`/`pong`, and the pong is an
  echo or `nonce+1` with no payload.
- Exact meaning of that registry is unresolved (candidates are an asset/name
  registry; blocks were ruled out because Birch/Wren are not block names in
  `docs/src/blocks/BLOCKS.md`).

## 5. The real pre-login wire protocol

Both directions, 2103 client against our C# stack (and identical against
Python, `pong_nonce`):

```
C>S {"type":"ping","nonce":5783276492835541761}    # PBSTATS\x01
S>C {"type":"pong","nonce":5783276492835541762}    # PBSTATS\x02
(client closes; repeats every ~5 s)
```

Then a fresh connection: `hello` -> `welcome` -> ... (see
`real-server-emulation.md`). The older official captures (2026121207 clients)
send `hello` first and start the PB record burst after login; the record
protocol is the same (odd -> `+1`, even -> echo, keepalive set echoed).

## 6. Our servers

- C# (`GameServer.Features.cs` `HandlePing`/`PongNonce`) and Python
  (`_re/server.py:6123-6131`, `pong_nonce`) both answer the pre-login probe
  before `hello` and never reply `Log in first.` for it.
- Implemented in this pass: a Python protocol test for the exact captured
  probe (`test_prelogin_probe_is_answered`) and the same assertion in the C#
  suite's probe test (real `PBSTATS` nonce, next-version pong).
- No server-side change is needed for the picture or the player label: the
  picture is a local file and the label is client-fed.

## 7. Open

- What the `Online ({arg1})` registry actually is.
- Whether the listing shows `Online (N)` at all when disconnected (the field
  is 0 in that path).
