# Build 2103 drift report (from 2001)

> Derived from the 2103 exe SHA-256 `3781888a...`, 2026-12-21. This is the
> generated `_re.build_drift` report for 2001 -> 2103, lightly edited: 2103 was
> not yet registered when it ran, so the identity line said `unknown` and the
> plan SHA was truncated. It is the porting hand-off, not a verdict: `moved`
> rows are byte-matched candidates, `cave` rows cannot be matched by bytes (a
> zero run has no identity) and need the mod delta plus a runtime check, and
> `ambiguous`/`not_found` rows need a port agent to re-derive them.

- target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe`
- build: `2103` (2026122103)
- sha256: `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`
- size: 54,910,976 bytes
- PE timestamp: 1797845317 (2026-12-21 09:28:37 UTC)
- image base: `0x140000000`
- plan build: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe` (`25bc18548ba0c130...`)
- mods: 19  native hooks: 13
- summary: `ambiguous=13` `cave=42` `moved=60` `not_found=9` `unchanged=32`

## Byte patches

| mod | patch | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| creative-unlocker | operator-block-creative | 0x1403f690f | moved | 0x14040066f | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | operator-block-flag | 0x1403f6918 | moved | 0x140400678 | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | day-night-creative | 0x1403f6ecb | moved | 0x140400c2b | 8 normalized matches; context k-mer vote 7/10 placed it here |
| creative-unlocker | time-weather-mode | 0x1403f6ef9 | moved | 0x140400c59 | 8 normalized matches; context k-mer vote 8/10 placed it here |
| creative-unlocker | time-weather-permission | 0x1403f6f02 | moved | 0x140400c62 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| creative-unlocker | visit-mirror | 0x1403f710d | moved | 0x140400e6d | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | local-dispatch-in-test-realm | 0x1403f6f22 | moved | 0x140400c82 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| creative-unlocker | creative-inventory-gate-1 | 0x14046269e | moved | 0x14046d93e | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-2 | 0x1404626ab | moved | 0x14046d94b | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-3 | 0x1404626b8 | moved | 0x14046d958 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-4 | 0x1404626c5 | moved | 0x14046d965 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-5 | 0x1404626d5 | moved | 0x14046d975 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-6 | 0x1404626e5 | moved | 0x14046d985 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-7 | 0x1404626f5 | moved | 0x14046d995 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-8 | 0x1404626fe | moved | 0x14046d99e | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-9 | 0x140462707 | moved | 0x14046d9a7 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-10 | 0x14046271c | moved | 0x14046d9bc | 8 normalized matches; context k-mer vote 6/10 placed it here |
| creative-unlocker | creative-inventory-gate-11 | 0x14046272b | moved | 0x14046d9cb | 8 normalized matches; context k-mer vote 6/10 placed it here |
| creative-unlocker | creative-inventory-gate-12 | 0x14046273a | moved | 0x14046d9da | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-13 | 0x140462745 | moved | 0x14046d9e5 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-14 | 0x14046274e | ambiguous | 0x1400016e0, 0x1400016d7, 0x1400016d1 | 8 normalized matches, no anchor disambiguated them; mod delta +0xb2a0 is not a candidate |
| creative-unlocker | creative-inventory-gate-15 | 0x140462757 | ambiguous | 0x1400016e6, 0x1400015ed, 0x1400015e8 | 8 normalized matches, no anchor disambiguated them; mod delta +0xb2a0 is not a candidate |
| creative-unlocker | creative-inventory-gate-16 | 0x140462760 | moved | 0x14046da00 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-hard-deny-1 | 0x1404627cc | moved | 0x14046da6c | unique normalized match with ±16-byte context |
| creative-unlocker | creative-inventory-hard-deny-2 | 0x1404627b5 | moved | 0x14046da55 | unique normalized match with ±16-byte context |
| test-realm | test-realm-owner-gate | 0x14019ffb0 | moved | 0x1401a3430 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| tp-command | stub | 0x1433f6800 | cave | 0x1433f5de0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433f5de0 is not zero |
| tp-command | player-stub | 0x142fbc800 | cave | 0x142fbbde0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142fbbde0 is not zero |
| tp-command | player-data | 0x14313f8d0 | cave | 0x14313eeb0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14313eeb0 is not zero |
| tp-command | hook | 0x1400793a2 | moved | 0x140078982 | unique normalized match with ±16-byte context |
| god-mode | stub | 0x1433f6910 | cave | 0x1433f5ef0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433f5ef0 is not zero |
| god-mode | chat-hook | 0x140079466 | moved | 0x140078a46 | unique normalized match with ±16-byte context |
| god-mode | damage-hook | 0x140300760 | moved | 0x1403079b0 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| god-mode | local-row-godmode | 0x142e0aab0 | cave | 0x142e0a090 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e0a090 is not zero |
| god-mode | local-row-god | 0x142e0aac0 | cave | 0x142e0a0a0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e0a0a0 is not zero |
| god-mode | local-row-heal | 0x142e0aad0 | cave | 0x142e0a0b0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e0a0b0 is not zero |
| slash-prefix | map-xdata-padding | 0x140000230 | ambiguous | 0x1404c30ce, 0x1409e0528, 0x1424c1270 | 4 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| slash-prefix | xdata-executable | 0x14000024c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | stub | 0x1433c5b54 | cave | 0x1433c5b54 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433c5b54 is not zero |
| slash-prefix | map-idata-padding | 0x140000280 | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | idata-executable | 0x14000029c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | spawn-stub | 0x1433cc2fc | cave | 0x1433cc2fc | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433cc2fc is not zero |
| slash-prefix | gold-stub | 0x1433cc3b3 | cave | 0x1433cc3b3 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433cc3b3 is not zero |
| slash-prefix | map-rsrc-padding | 0x1400002d0 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | rsrc-executable | 0x1400002ec | unchanged |  | original bytes at the recorded VA |
| slash-prefix | pdata-executable | 0x140000224 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | local-command-scan | 0x1431dd710 | cave | 0x1431dd710 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1431dd710 is not zero |
| slash-prefix | local-miss-router | 0x1431dd7e4 | cave | 0x1431dd7e4 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1431dd7e4 is not zero |
| slash-prefix | local-command-router | 0x1433c5bd4 | cave | 0x1433c5bd4 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433c5bd4 is not zero |
| slash-prefix | chat-route-stub | 0x1433c5bee | cave | 0x1433c5bee | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433c5bee is not zero |
| slash-prefix | chat-route-hook | 0x14004d9ac | moved | 0x14004ce90 | unique normalized match (1 relocating field(s)) |
| slash-prefix | decline-mark-stub | 0x1425e2172 | cave | 0x1425e2172 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1425e2172 is not zero |
| slash-prefix | decline-mark-hook | 0x14007946e | moved | 0x140078a4e | unique normalized match with ±16-byte context |
| slash-prefix | decline-call-stub | 0x1425e21b0 | cave | 0x1425e21b0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1425e21b0 is not zero |
| slash-prefix | decline-call-hook | 0x14004d9bf | moved | 0x14004cea3 | unique normalized match with ±16-byte context |
| slash-prefix | dispatch-decline-stub | 0x1433cd1d0 | cave | 0x1433cd1d0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433cd1d0 is not zero |
| slash-prefix | dispatch-decline-hook | 0x1403f6350 | moved | 0x1404000b0 | 8 normalized matches; context k-mer vote 9/10 placed it here |
| slash-prefix | worldedit-stub | 0x1433dc580 | cave | 0x1433dc580 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433dc580 is not zero |
| slash-prefix | slash-we-replace | 0x1433f6b38 | cave | 0x1433f6b38 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433f6b38 is not zero |
| slash-prefix | slash-we-replace-hook | 0x1400793ab | moved | 0x14007898b | unique normalized match with ±16-byte context |
| slash-prefix | hub-trampoline | 0x1433f6baa | cave | 0x1433f6baa | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433f6baa is not zero |
| slash-prefix | clear-stub | 0x1433f6ab0 | cave | 0x1433f6ab0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433f6ab0 is not zero |
| slash-prefix | spawn-helper | 0x1433f6bd0 | cave | 0x1433f6bd0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433f6bd0 is not zero |
| slash-prefix | tick-hook | 0x14033b87f | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | hook | 0x14007938d | moved | 0x14007896d | unique normalized match with ±16-byte context |
| pose-motion | pose-motion-branch | 0x1403f6144 | moved | 0x1403ffea4 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| tpa-unlocker | tpa-mirror-gate | 0x14010447e | moved | 0x140104f3e | 8 normalized matches; context k-mer vote 7/10 placed it here |
| tpa-unlocker | tpa-send-helper-mirror-gate | 0x140104992 | moved | 0x140105452 | 8 normalized matches; context k-mer vote 6/10 placed it here |
| tpa-unlocker | visit-helper-mirror-gate | 0x140104b3d | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | home-mirror-gate | 0x1403f7feb | moved | 0x140401d4b | 8 normalized matches; context k-mer vote 9/10 placed it here |
| tpa-unlocker | friends-panel-mirror-flag | 0x140405c9a | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | friends-panel-mirror-gate | 0x1404090eb | not_found |  | no normalized match in the new image (bytes changed) |
| chat-channels | channel-chat-send-branch | 0x14004fbbc | moved | 0x14004f08a | 8 normalized matches; context k-mer vote 3/10 placed it here |
| styled-chat-format | rdata-executable | 0x1400001fc | unchanged |  | original bytes at the recorded VA |
| styled-chat-format | stub | 0x14270fd60 | cave | 0x14270fd60 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14270fd60 is not zero |
| styled-chat-format | stub-extra | 0x142710150 | cave | 0x142710150 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142710150 is not zero |
| styled-chat-format | hook | 0x14038761b | moved | 0x14038eb0b | unique normalized match (0 relocating field(s)); disambiguated by string anchor |
| styled-chat-format | color-parse | 0x140d8ef58 | moved | 0x140ee1618 | unique normalized match with ±16-byte context |
| styled-chat-format | gradient-style-hook | 0x140ae58fb | ambiguous | 0x141d79d3a, 0x141d7b620, 0x141edec22 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | gradient-color-hook | 0x1406a9718 | moved | 0x1406b2276 | 8 normalized matches; context k-mer vote 6/10 placed it here |
| styled-chat-format | gradient-selector | 0x1433cd1ff | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| styled-chat-format | gradient-code | 0x142fbc47f | cave | 0x142fbc47f | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142fbc47f is not zero |
| styled-chat-format | printer-plain-style | 0x1403245df | moved | 0x14032bfbf | 8 normalized matches; context k-mer vote 5/10 placed it here |
| styled-chat-format | printer-trampoline | 0x14276c862 | cave | 0x14276c862 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14276c862 is not zero |
| summon-1602 | stub | 0x14270ff80 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| summon-1602 | name-table | 0x142e0ae97 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| summon-1602 | local-row-summon | 0x142e0ab00 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| summon-1602 | local-row-s | 0x142e0ab10 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| back-command | stub | 0x1430dae73 | cave | 0x1430da453 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1430da453 is not zero |
| back-command | data | 0x142fbc740 | cave | 0x142fbbd20 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142fbbd20 is not zero |
| back-command | chat-hook | 0x1400793bf | moved | 0x14007899f | unique normalized match with ±16-byte context |
| back-command | local-row-back | 0x142e0aae0 | cave | 0x142e0a0c0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e0a0c0 is not zero |
| back-command | local-row-kill | 0x142e0aaf0 | cave | 0x142e0a0d0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e0a0d0 is not zero |
| no-splash | hide-splash-window | 0x14098f526 | moved | 0x140d84b06 | unique normalized match with ±16-byte context |
| chat-notice | map-reloc-padding | 0x1400002f8 | ambiguous | 0x140377c4b, 0x1403c415d, 0x1403c4172 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| chat-notice | reloc-executable | 0x140000314 | unchanged |  | original bytes at the recorded VA |
| chat-notice | stub | 0x14276c7f8 | cave | 0x14276c7f8 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14276c7f8 is not zero |
| chat-notice | helper | 0x1427102a0 | cave | 0x1427102a0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1427102a0 is not zero |
| chat-notice | marker-ret-stub | 0x1426cf328 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-13 | 0x1426cf2c0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-14 | 0x1426cf2c8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-15 | 0x1426cf2d0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-16 | 0x1426cf2d8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-17 | 0x1426cf2e0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-18 | 0x1426cf2e8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-19 | 0x1426cf2f0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1a | 0x1426cf2f8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1b | 0x1426cf300 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1c | 0x1426cf308 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1d | 0x1426cf310 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1e | 0x1426cf318 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1f | 0x1426cf320 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | hook | 0x1403cc65b | ambiguous | 0x1424f8fd0, 0x142502e3e, 0x14251bbd3 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | data-executable | 0x1400001d4 | unchanged |  | original bytes at the recorded VA |
| hub-night-vision | bss-state-space | 0x140000258 | ambiguous | 0x142dfc880, 0x142f1b1b8, 0x142f4d180 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | max-effect-duration | 0x142688ee8 | moved | 0x1426ebf38 | 8 normalized matches; context k-mer vote 6/10 placed it here |
| hub-night-vision | stub | 0x14267b948 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-night-vision | hook | 0x14033b876 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | wrapper | 0x1425e2110 | cave | 0x14284ccc3 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14284ccc3 is not zero |
| hub-online-list-style | call-hook | 0x1400b9c59 | moved | 0x1400b9b29 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| hub-online-list-style | main-color | 0x140ae57e4 | moved | 0x140d50397 | unique normalized match with ±16-byte context |
| hub-online-list-style | shadow-color | 0x140ae5859 | moved | 0x140d5040c | unique normalized match with ±16-byte context |
| hub-online-list-style | color-globals | 0x14267b940 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-potlings | stub | 0x1430db178 | cave | 0x1430db178 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1430db178 is not zero |
| hub-potlings | marker-11 | 0x1426cf2b0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-potlings | marker-12 | 0x1426cf2b8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-signs | hall-signs-realm | 0x140926376 | moved | 0x140e37686 | 8 normalized matches; context k-mer vote 10/10 placed it here |
| hub-signs | hall-signs-request | 0x14092637e | moved | 0x140e3768e | 8 normalized matches; context k-mer vote 10/10 placed it here |
| hub-snowman | marker-10 | 0x1426cf2a8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-gate | 0x1426cf330 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-handler | 0x142710360 | cave | 0x142710360 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142710360 is not zero |
| hub-snowman | immune-stub | 0x142710430 | cave | 0x142710430 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142710430 is not zero |
| hub-snowman | snowman-immune | 0x140384e62 | moved | 0x14038c352 | unique normalized match with ±16-byte context |
| hub-snowman | rightclick-stub | 0x142710306 | cave | 0x142710306 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142710306 is not zero |
| hub-snowman | snowman-rightclick-nop | 0x140385652 | moved | 0x14038cb42 | unique normalized match with ±16-byte context |
| hub-speed | map-tls-padding | 0x1400002a8 | unchanged |  | original bytes at the recorded VA |
| hub-speed | tls-executable | 0x1400002c4 | unchanged |  | original bytes at the recorded VA |
| hub-speed | stub | 0x1433cd010 | cave | 0x1433cd010 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1433cd010 is not zero |
| hub-speed | chat-hook | 0x1400793ba | moved | 0x14007899a | unique normalized match with ±16-byte context |
| hub-speed | stat-hook | 0x14033b86d | not_found |  | no normalized match in the new image (bytes changed) |

## Native hook sites

| mod | hook | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| back-command | back_command.chat | 0x14003fb82 | moved | 0x14003fc82 | unique normalized match with ±16-byte context |
| god-mode | god_mode.damage | 0x1402a2bd0 | moved | 0x1402a9c80 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| god-mode | god_mode.chat | 0x14003fb6d | moved | 0x14003fc6d | unique normalized match with ±16-byte context |
| slash-prefix | slash_prefix.router | 0x1400416a9 | moved | 0x1400417a9 | unique normalized match with ±16-byte context |
| slash-prefix | slash_prefix.tick | 0x1402d92b9 | moved | 0x1402e03d9 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| styled-chat-format | styled_chat_format.format | 0x14031e4a1 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| summon-1602 | summon_1602.dot_s | 0x14003fb7c | moved | 0x14003fc7c | unique normalized match with ±16-byte context |
| tp-command | tp_command.chat | 0x14003fb60 | not_found |  | no normalized match in the new image (bytes changed) |
| v-trigger | v_trigger.vanish | 0x14006cf7c | moved | 0x14006c45c | unique normalized match with ±16-byte context |
| chat-notice | chat_notice.dispatch | 0x1403cc65b | ambiguous | 0x14258e65f, 0x14258cfe3, 0x14258bc53 | 8 normalized matches, no anchor disambiguated them |
| hub-night-vision | hub_night_vision.hall_effect | 0x1402d92b1 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | hub_online_list_style.self_name | 0x1400ae255 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| hub-snowman | hub_snowman.hall_gate | 0x1426cf330 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity); resume 0x1426cf370 = hook+64 |

## Pinned data / caves

| mod | pin | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| chat_notice | EXT_MARKER_TABLE | 0x14262e818 | ambiguous | 0x142645970, 0x1426472f9, 0x142647541 | zero runs exist but none at the delta-shifted address 0x14262e818 (nearest 0x142645970) |
| chat_notice | EXT_MARKER_RET | 0x14262e898 | ambiguous | 0x142645970, 0x1426472f9, 0x142647541 | zero runs exist but none at the delta-shifted address 0x14262e898 (nearest 0x142645970) |
| hub_snowman | HALL_GATE | 0x14262e8a0 | ambiguous | 0x142645970, 0x1426472f9, 0x142647541 | zero runs exist but none at the delta-shifted address 0x14262e8a0 (nearest 0x142645970) |

## Protocol

- message-name pool: the pool locator was seeded from the 1602 hint
  `0x14237db46`, which is not the pool in the 2001 plan image (it expands to a
  2-character run), so it reported `None` for 2103. Re-run against the known
  2001 pool VA: client pool `0x142E56420` -> `0x142E2B460`, server tag pool
  `0x142E597A0` -> `0x142E2D278` (see `name_pools_2103.md`).

- build strings 1602: `2026122001` @ `0x142eb33f6`, `2026122001` @ `0x142f3e0e9`
- build strings new: `2026122103` @ `0x142e3c84e`, `2026122103` @ `0x142fa2fc9`

## String inventory

- common: 106496
- only in 1602: 3025
- only in the new build: 3085
- sample removed: `            coverage = pow(mix(mix(a,b,w.x),mix(c,d,w.x),w.y),0.8);`, `            let a = tile_load(cell,layer)[channel];`, `            let b = tile_load(vec2<i32>(next.x,cell.y),layer)[channel];`, `            let c = tile_load(vec2<i32>(cell.x,next.y),layer)[channel];`, `            let cell = vec2<i32>(floor(xy));`, `            let d = tile_load(next,layer)[channel];`, `            let next = min(cell + 1, vec2<i32>(15));`, `            let w = fract(xy);`, `            let xy = clamp(pt - 0.5, vec2<f32>(0.), vec2<f32>(15.));`, `            return vec4<f32>(distance_fog(fill,in.wpos),1.);`, `        .     ...  .+.   .+... ...   ... .....    .     .    ....  ...  h`, `        // Keep the original channel detail and unlit crust.`, `        // Match the distance travelled per second on the surface and down its sides.`, `        // the Pebble Cape's wearer, the void all over (tier_capes.rs)`, `        c=vec4f(mix(c.rgb,vec3f(.17,.49,.64),.32),c.a);`, `        gel.uv.y -= 110.0 + family * 2.0;`, `        glass.uv.y -= band;`, `        glyph.uv = fract(uv);`, `        if (coverage < 0.42) {discard;}`, `        if (g.water.x > 0.0) { discard; }`, `        if (reflected.a < 0.3) { discard; }`, `        if (smooth_font) {`, `        jar.uv = uv;`, `        let brightness = select(select(0.,1.,band > 82.),(band-90.)*0.1,ramp);`, `        let channel = i32(floor(uv.x) + floor(uv.y)*2.);`
- sample added: `                (e`, `                0`, `                Rv`, `                coverage = pow(mix(mix(a,b,w.x),mix(c,d,w.x),w.y),0.8);`, `                let a = tile_load(cell,layer)[channel];`, `                let b = tile_load(vec2<i32>(next.x,cell.y),layer)[channel];`, `                let c = tile_load(vec2<i32>(cell.x,next.y),layer)[channel];`, `                let cell = vec2<i32>(floor(xy));`, `                let d = tile_load(next,layer)[channel];`, `                let next = min(cell + 1, vec2<i32>(15));`, `                let w = fract(xy);`, `                let xy = clamp(pt - 0.5, vec2<f32>(0.), vec2<f32>(15.));`, `                yb1`, `            // Keep the original channel detail and unlit crust.`, `            // the Pebble Cape's wearer, the void all over (tier_capes.rs)`, `            c = surface_tint(c);`, `            glyph.uv = fract(uv);`, `            if (coverage < 0.42) {discard;}`, `            if (smooth_font) {`, `            let channel = i32(floor(uv.x) + floor(uv.y)*2.);`, `            let dark = in.uv.y > 105.9;`, `            let ink = select(vec3<f32>(62.,35.,22.),vec3<f32>(132.,100.,66.),shadow_ink)/255.;`, `            let ink = vec3<f32>(lava.r * 0.48, lava.g * 0.25, lava.r * 0.85);`, `            let lava = lava_texel(surface.uv).rgb;`, `            let layer = i32(in.tex & 0x7fffu);`

