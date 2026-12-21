# Build 2103 - consolidated findings

Static re-derivation of build **2026122103** against the documented build
**2026122001** (the previous port target) and the 1602 baseline. No 2103 client
was launched for this note; every address below was confirmed against the
pristine 2103 image's bytes and disassembly.

## Build identity

| | value |
|---|---|
| build number | `2026122103` (docs call it "2103") |
| `Pebble.exe` size | 54,910,976 bytes (`0x345E000`) |
| SHA-256 | `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada` |
| PE timestamp | 2026-12-21 09:28:37 UTC (`0x6B28F145`) |
| image base | `0x140000000` |
| `SizeOfImage` | `0x3464000` |
| baseline | build `2026122001`, 54,460,928 bytes, SHA-256 `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |

`caves.md` in this directory is the runtime-audited cave map (see
`mods/clientside/src/caves.py`). The 2001 -> 2103 drift report is in
`.opencode-findings/2103/drift.md` / `drift.json`.

## Client field shifts (2001 -> 2103)

| field | 2001 | 2103 |
|---|---:|---:|
| creative mode | `0xB354` | `0xB294` |
| operator flag | `0xB357` | `0xB297` |
| creative latch | `0xB358` | `0xB295` |
| time permission | `0x6912` | `0x6852` |
| test owner | `0x67F0` | `0x6730` |
| mirror capability | `0x6DB8` | `0x6CF8` |
| home mirror state | `0x6DC0` | `0x6D00` |
| fly capability | `0x1A3E9` | `0x1A389` |
| pose latch | `0xC68A` | `0xC69A` |

## Ported mods

Ported and verified against the 2103 image in this tree:

| mod | patches | key 2103 sites |
|---|---:|---|
| `creative-unlocker` | 25 | dispatcher `0x14040066F`, `0x140400678`, `0x140400C2B`, `0x140400C59`, `0x140400C62`, `0x140400E6D`, `0x140400C82`; creative inventory `0x14046D8C0` (16 gates `0x14046D93E`..`0x14046DA00`, hard denies `0x14046DA55` / `0x14046DA6C`, catalogue `0x142EB1E90`, 755 entries) |
| `test-realm` | 1 | `0x1401A3430` (`/test` handler `0x1401A3420`, owner byte `0x6730`) |
| `tpa-unlocker` | 6 | `0x140104F3E`, `0x140105452`, `0x1401055FD`, `0x140401D4B`, `0x14040F92C`, `0x140412ECB` |
| `pose-motion` | 1 | `0x1403FFEA4` (pose builder `0x1403FFC50`) |
| `no-splash` | 1 | `0x140D84B06` (`mov r9d, 0x90800000` -> `0x80800000`) |

The znw-owned Hub extra mods (`znw_pb-server/mods`, ported in the same round):

| mod | patches | key 2103 sites |
|---|---:|---|
| `hub-snowman` | 7 + native `hub_snowman.hall_gate` | marker `0x10` at `0x142E3C5D8`, gate `0x142E3C660`, handler `0x142EC4048`, right-click stub `0x142EC3FEE` (hook `0x14038CB42`, `call 0x140797430`), immunity stub `0x142EC4118` (hook `0x14038C352`, `call 0x14077D030`) |
| `hub-potlings` | 3 | stub `0x143140038`, marker claims `0x142E3C5E0` / `0x142E3C5E8` |
| `hub-signs` | 2 | `0x140E37686`, `0x140E3768E` |

The `bglogin` driver treats 2103 like 2001 (sign-in form, `T` opens chat).

Still 1602-only at this commit: `v-trigger`, `tp-command`, `god-mode`,
`slash-prefix`, `chat-channels`, `styled-chat-format`, `summon-1602`,
`back-command` (the launcher skips them for 2103).

Details and per-patch tables are in `mods/clientside/PATCHES.md` and
`docs/tooling/OFFSETS.md`.
