# Game mode and Spectator chat (2103)

Build `2026122103` (`3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`).
Full evidence: `.opencode-findings/2103/spectator-chat-gate.md`.

## Client numbering

The client's own parser (`0x141224480`) maps names to numbers:
`survival = 0`, `creative = 1`, `spectator = 2`. The local `/gamemode` handler accepts
`0|1|2`, `s|c|sp`, and `survival|creative|spectator`. Both servers use the same mapping
(`znw_pb-server` `GameServer.Handle.cs` and `GameServer.Social.cs`;
`_re/server.py` `set_player_mode`), covered by
`_re/test_server_protocol.py` and `tests/ZnwPbServer.Tests`.

## What the server `game_mode` frame sets

The S>C `game_mode` apply arm (`0x1403E8208`, variant `0x89`, tag decoded at
`0x14121FC77` / stored at `0x141221212`) does:

```
[client+0xB295] = (mode == 2)
[client+0xB296] = (mode == 1)
0x14038EC40(client, mode != 0, mode == 2)   ; [0x1A389] = fly capability, [0x1A38A] = fly toggle
[client+0x19D90] = clamp(camera, 1, 2)
```

`/c` and `/s` (slash-prefix, mode apply `0x14038EC40` with `arg3 = 0`) clear the fly
toggle but do **not** touch `0xB295`, `0xB296` or `0x19D90`.

## Spectator chat

Spectator alone does not block chat: the dev-server log shows `channel_chat` from the
2103 client while the server had it in spectator (`hello probe` at 09:15:03,
`.gamemode creative` at 09:15:12, `.gamemode 1` at 09:33:33 on 2026-12-23). The silence
starts after the spectator falls, dies and respawns (respawned at 09:38-09:44), and
`/c`/`/s` and respawn do not clear it. The exact stuck field was **not** proven, so no
client hook was shipped.

Chat send anchors: route `0x14004CE90`; plain entry `0x14004D371`; `[0x6728]` branch
`0x14004D3C1`; channel_chat send `0x14004F0EE` (tag `0x4C`); untagged chat
`0x14005130E` (tag `0x49`); channel latch branch `0x14004F08A` (`[0xC969]`); outgoing
dispatcher `0x1407A1AF0`.
