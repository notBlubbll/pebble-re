# The server-list probe and what the real server answers (captured 2026-12-23)

Evidence note for `docs/protocol/SERVER_LIST.md` sections 2, 3, 6, 7 and `PROTOCOL.md`
("Ping and pong", "Pre-login `ping`"). Supersedes every earlier note that says the
probe is answered with a pong or that `ServerStatus` never crosses the wire.

## 1. Capture

A throwaway build-2103 client (fresh saves dir, no sign-in) was parked on its
`Servers` screen with `PEBBLE_SERVER=127.0.0.1:28443`. A recording relay
(`cc-verify/official_probe_relay.py`: plain TCP in, verified TLS to
`pebbleworlds.com:28443`, bytes forwarded unchanged, frames decoded for the log)
stood in between. 28 connections in ~2.5 minutes; nothing but the anonymous
probe was ever sent. Verbatim, first three rounds (`cc-verify/official-probe.log`):

```
22:52:48.018 relay listening on 127.0.0.1:28443 -> pebbleworlds.com:28443 (TLS)
22:53:12.961 accept 127.0.0.1:60854
22:53:13.466   upstream pebbleworlds.com:28443 TLS TLSv1.3 TLS_AES_256_GCM_SHA384 (504 ms)
22:53:13.468   C>S 43 bytes: {"type":"ping","nonce":5783276492835541761}
22:53:13.662   S>C 59 bytes: {"players_7d":160,"dimensions":5513,"blocks_mined":2565111}
22:53:13.664 S>C closed
22:53:13.664 C>S closed
22:53:13.668   connection done (+706 ms)
22:53:18.960 accept 127.0.0.1:60860
22:53:19.404   upstream pebbleworlds.com:28443 TLS TLSv1.3 TLS_AES_256_GCM_SHA384 (443 ms)
22:53:19.406   C>S 43 bytes: {"type":"ping","nonce":5783276492835541761}
22:53:19.599   S>C 59 bytes: {"players_7d":160,"dimensions":5513,"blocks_mined":2565121}
22:53:19.600 C>S closed
22:53:19.600 S>C closed
22:53:19.601   connection done (+640 ms)
22:53:23.963 accept 127.0.0.1:60867
22:53:24.387   upstream pebbleworlds.com:28443 TLS TLSv1.3 TLS_AES_256_GCM_SHA384 (423 ms)
22:53:24.388   C>S 43 bytes: {"type":"ping","nonce":5783276492835541761}
22:53:24.571   S>C 59 bytes: {"players_7d":160,"dimensions":5513,"blocks_mined":2565126}
22:53:24.572 S>C closed
22:53:24.572 C>S closed
```

Over the whole log: every client frame is the same 43-byte body
(`nonce` `0x5042535441545301` = `PBSTATS\x01`); every server frame is the same
three-key object with no `type` field; `blocks_mined` rose from 2565111 to
2566448 while the client sat on the screen; the server closes right after the
record. The client's entry then read `620 ms`, four bars, `Active players 160`,
`Dimensions 5.5K`, `Blocks mined 2.6M` (screenshot taken through the F2 key).

## 2. Reproduction on a local listener (throwaway clients, no real server)

`cc-verify/exp_server.py` on `127.0.0.1:28555`, one mode at a time, a parked
client on the `Servers` screen:

| listener behaviour | entry shows |
|---|---|
| `pong` (nonce + 1), connection kept | `-- ms`, no bars, no columns |
| pong then close | `-- ms` |
| read the ping and close silently | `-- ms` |
| reset | `-- ms` |
| never answer | `-- ms` |
| close on accept | `-- ms` |
| garbage bytes | `-- ms` |
| pong plus a second frame | `-- ms` |
| the 59-byte record, then close | `1 ms`, five bars, the three columns (2103 and 2301) |
| the 59-byte record, connection held open | same; the client closes by itself 1-2 ms after the record |

Our dev server answered the pong (58 such pairs in its log that day), so every
2103 and 2301 client showed `-- ms` for it until the fix below.

## 3. Why the record is the only accepted answer (build 2103, Binary Ninja)

- Probe `0x1414a6420`: `sub_1414dc850` trims the address, `sub_1414cd660`
  parses it (tag 0 plain, 1 `tls://`, 2 unusable), two `(sock, 3, 0)` calls
  (`0x1425bd530`, `0x1425bd610`) set the 3 s timeouts, then one frame is read by
  `0x14120a560` (`0x14120a2c0` on the TLS path).
- The ping is the static at `0x142e5f000`: qwords `0x69`, `0x5042535441545301`;
  the probe loads it at `0x1414a65e6` and `0x1414a6752` (`bn xrefs`).
- The reader parses the body **as `ServerStatus`**: `0x14120a560` calls
  `0x1417bc710`, which calls the visitor `0x1418cb880`. There:
  `if (var_88 == 0xa)` with the inline compares `*rax_3 ^ 0x5f73726579616c70`
  (`players_`) and `^ 0x64656e69` / `0x6d5f736b636f6c62` (`blocks_mined`),
  and twice `sub_14192e960(rax_3, var_88, &data_142e2c1f0, 3)` - the `FIELDS`
  array, read from the image as
  `[0x142e2c1cc len 10 'players_7d', 0x142e2c1d6 len 10 'dimensions',
  0x142e2c1e0 len 12 'blocks_mined']`. The expected-struct slice at
  `0x142efea88` is `struct ServerStatus with 3 elements` (35 bytes).
  A pong has none of the three fields, so the parse fails: reader tag 2.
- The probe accepts only tag 1 with under 3 s elapsed:
  `if (r14_2 == 2) goto label_1414a68ae` and
  `if ((r14_2.b & rax_12.b) == 0) rdi_3 = 0x1600000003`.
- `0x140e6a3a0` / `0x1411ec2e0`: `mulu.dp.q(0x3e8, var_18)` plus
  `var_20 u/ 0xf4240`, minimum 1, failed flag when the probe returned
  `0xffffffff`.
- Entry draw `0x140e67e20`: `rdi_1 = *(arg7 + 0x10)`; odd -> `"-- ms"`,
  colour `0xff6070e8`, `var_138 = 0` bars; otherwise
  `var_188[0] = *(arg7 + 0x14)`, formatted with the template at `0x142deaf58`
  (loaded at `0x140e68454`; the bytes there are `<arg> ms\0-- msKMBTQQi`),
  colour `0xff88a1b4`, bars 5 / 4 / 3 / 2 / 1 at under 150 / 300 / 600 / 1000 /
  else. Labels from the pool: `"Active playersDimensionsBlocks mined"`.

## 4. Fix (landed)

- znw `42704fb`: `src/ZnwPbServer.Core/Server/GameServer.Handle.cs:83-99` - a
  pre-login `ping` with nonce `ServerStatusProbeNonce` gets
  `ServerStatusFrame()` and `return false` (close); any other pre-login ping
  keeps the pong. `GameServer.World.cs` counts removed blocks into
  `kv_store` key `server_status.blocks_mined`; profile `serverStatus`
  (`players7d`, `dimensions`, `blocksMined`; `null` = live).
- pebble-re `c6402ab`: `_re/server.py:6763-6772`
  (`SERVER_STATUS_PROBE_NONCE` -> `server_status_record()`); env overrides
  `PEBBLE_SERVER_STATUS_PLAYERS_7D` / `_DIMENSIONS` / `_BLOCKS_MINED`.

## 5. Limits

- Only the anonymous probe was captured; the real server was contacted for
  those 28 probe connections and nothing else. The relay log stays out of the
  repository (`_re/captures/` is ignored).
- Not checked: whether the 2001 and 1602 clients read the reply as
  `ServerStatus` too (they send the same pre-login `ping`; our servers answer
  them with the record whatever the build).
- Where the client's `Online · Guests · Bots` counts come from is still
  unknown.
