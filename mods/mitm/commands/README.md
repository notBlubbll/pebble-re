# Private-emulator proxy command mods

`v.py` implements the opt-in per-connection `/v` request state used by the
proxy. It only accepts a private upstream that is an explicit IPv4 loopback
endpoint, and it tracks requests, not invisibility: the server may reject them,
and a matching `game_mode` reply does not establish what other players see.

`v_bridge_1207.py` builds a separate, version-locked client executable that
emits the proxy trigger as the reserved ping nonce `0x504256414E495348`
(`/v` and `/V` exactly; `/v more` is left alone). The `_1207` filename suffix
is historical - like the other mod modules it now targets build `2026121602`
(SHA-256 `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`).

- PE header slack: 102-byte stub at `0x318` (VA `0x140000318`);
  `SizeOfHeaders` is `0x400`, leaving 232 zero bytes.
- Dispatcher hook `0x14006CF7C`, original 15 bytes
  `41 83 bc 24 28 83 00 00 ff 0f 84 ad 12 00 00`
  (`cmp dword [r12+0x8328],-1; je 0x14006E238`); connected resume
  `0x14006CF8B`, offline target `0x14006E238`. `0x8328` is the client
  connection-state field.
- `v.send = 0x1406BF720`, `dispatcher.v_done = 0x14006ECD5`.
- It never edits the installed executable or a running process: it reads one
  source file, refuses an existing output path, and writes a new executable.
  The same stub is packaged by the clientside `v-trigger` mod for memory
  patching.

```powershell
python -m mods.mitm.commands.v_bridge_1207 <Pebble.exe> <new-output.exe>
```

Slash-prefix interaction: with the `slash-prefix` clientside mod installed,
single-slash `/v` is rewritten to `.v` before the dispatcher runs, so use
`//v` to reach the stock dispatcher and the `v-trigger` hook. `/gamemode 2`
produces the same client message and also toggles the opt-in proxy experiment.
