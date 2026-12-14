# /painting - Pebble build 2026121207

Target (read only): `C:\Users\User\AppData\Roaming\Pebble\updates\2026121207\Pebble\Pebble.exe`,
40,893,440 bytes, SHA256 `8ADE0046DB32508823D699E5FDAF936AD945E6850A4A7BE91F7B71146D535610`.

## Provenance

The original worker (session `ses_d8bfeb4a6ffeMb45pqFNlHJU9W`) exhausted its step limit
before it could call `write_findings`. This report is a reconstruction by the dispatcher
from the observations that worker returned. The dispatcher re-checked, read-only, only the
string/immediate evidence under "Independent re-checks" - it did NOT re-trace the control
flow. Everything marked *reported* is the worker's claim, not independently confirmed.

## Existence and dispatch (*reported*, address corrected)

- An 8-byte command compare lives inside dispatcher `FUN_1400685e0`
  (`.pdata` range `0x1400685e0-0x140073d0d`), comparing the 8-byte immediate for
  `"painting"` (`0x676e69746e696170`) and jumping to a stub at `0x14006c1a7`.
- **CORRECTION (dispatcher):** the worker cited `0x14006a955 movabs rax, 0x676e69746e696170`.
  That address does not hold the immediate: bytes at `0x14006a955` are
  `88 01 00 00 4c 8b 28 4c 8b 60 08 49 83 fc 04 0f`. The only `painting` immediate in
  `.text` in this region is at file `0x69d57` / VA `0x14006c157`, which is adjacent to the
  cited stub `0x14006c1a7` and consistent with it. The exact compare address is UNKNOWN.

## Gate (*reported*)

- Stub `0x14006c1a7-0x14006c1c5` calls session gate `sub_1411b0390`
  (`0x1411b0390-0x1411b04f3`) with `client+0x680`. On failure (`je 0x14006b039`) it falls
  back to the `"Unknown command: /{}. Try /help."` toast (template `0x141f3753d`); if the
  gate passes it calls handler `FUN_1400740e0` (`0x1400740e0-0x140074418`).
- Gate conditions reported: `client+0x3790 == 1` (`0x1411b0399`), `client+0x3791 == 0`
  (`0x1411b03da`), `client+0x3793 == 0` (`0x1411b03e7`), realm key `client+0x3bc8 != -1`
  and `== 2` (`0x1411b0404`, `0x1411b0489`), and the realm name at
  `client+0x39d8/0x39e0` equal to `".creative-test:" + suffix`
  (`0x1411b049d-0x1411b04bb`, suffix length at `client+0x39f8`). This matches other
  workers' reports (`command-1207-testsave.md`, `command-1207-gamemode.md`).

## Syntax (*reported*, string verified)

- `FUN_1400740e0`: `0x1400740f6 test rdx, rdx; je 0x14007410d`. Any argument prints
  `"§cUsage: /painting"` (`0x141f37693`, length `0x13`) at `0x1400740fb/0x140074102`.

## Effect (*reported*)

- No arguments: advances the client RNG at `client+0xea20` (`0x140074121-0x140074140`),
  picks a rejection-sampled random index (range 187) into a 187-entry, stride-`0x28`
  painting table at `0x141fbaf28` (`0x14007419a`), resolves the entry with `0x140d03210`,
  wrapping around the table if needed (`0x1400741c0-0x14007421b`).
- If nothing resolves: `"§cNo painting assets are available."` (`0x141f376a6`, len `0x24`).
- Otherwise it builds the painting item (`0x140ce34f0` with `client+0xe910` at
  `0x1400742b0`), inserts it into the inventory vector at `client+0x6d50`
  (`0x14107b930` at `0x140074305`), optionally does the overflow ground drop
  `0x1401cd440` (`0x140074325`), and toasts the `"§7Gave §f{}§7."` template
  (`0x141f376ca`, at `0x14007433b`).
- No network send appears in the handler; the painting wire messages
  (`publish_painting`, `painting_shared`, `painting_rejected`, `recent_paintings`) are
  not used by this command. Whether the server accepts the locally granted item: UNKNOWN.

## Help entry (*reported*, strings verified)

- The help renderer `FUN_14007d9c0` inserts `("/painting", "get a random signed painting to
  hang")` (`0x141f39ed0` / `0x141f39ed9`, lengths 9 / `0x24`) only when the same gate
  passes (`0x14007d9f7` call, `0x14007da41 je 0x14007dc40` skip; insert at
  `0x14007dafc-0x14007db1a`).

## Independent re-checks (dispatcher, read-only, 1207 image)

- `0x141f37693` -> `c2 a7 63 "Usage: /painting"` (i.e. `§cUsage: /painting`)
- `0x141f376a6` -> `c2 a7 63 "No painting assets are available."`
- `0x141f376ca` -> length-prefixed `0b c2 a7 37 "Gave " c2 a7 66 c0 04 c2 a7 ...`
  (the `§7Gave §f{}§7.` template with placeholder markers)
- `0x141f3753d` -> length-prefixed `15 c2 a7 63 "Unknown command: /" c0 0c ...`
- `0x141f39ed0` -> `"/painting"`; `0x141f39ed9` -> `"get a random signed painting to hang"`
- `.text` occurrences of the `painting` bytes: `0x14006c157` (file `0x69d57`),
  `0x1402e57a0`, `0x1409112c1`, `0x140947095`, `0x141131426`, `0x1411425c8`
- bytes at `0x14006a955` -> `88 01 00 00 4c 8b 28 4c 8b 60 08 49 83 fc 04 0f`

## UNKNOWN

- Exact dispatch compare address (see correction) and the indirect entry into the chain.
- The message argument (a String field of the resolved painting record at `out+0x30`).
- Meaning of the table's u16 field (`entry+0x20` -> stack `+0x10`).
- Server acceptance of the locally granted painting.

## Recommended follow-up

A fresh worker can re-trace the compare at `0x14006c157`, decompile `FUN_1400740e0` and
`0x140d03210` for the message field, and settle the u16 field - all with targeted reads,
no full disassembly.
