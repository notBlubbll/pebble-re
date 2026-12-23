# Build drift report

- target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`
- build: `2301`
- sha256: `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`
- size: 54,808,064 bytes
- PE timestamp: 1798014926 (2026-12-23 08:35:26 UTC)
- image base: `0x140000000`
- plan build: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2103\Pebble\Pebble.exe` (`3781888abfc968a8…`)
- mods: 19  native hooks: 20
- summary: `ambiguous=12` `cave=70` `moved=65` `not_found=11` `unchanged=15`

## Byte patches

| mod | patch | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| creative-unlocker | operator-block-creative | 0x14040066f | moved | 0x1403ff93f | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | operator-block-flag | 0x140400678 | moved | 0x1403ff948 | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | day-night-creative | 0x140400c2b | moved | 0x1403ffefb | 8 normalized matches; context k-mer vote 7/10 placed it here |
| creative-unlocker | time-weather-mode | 0x140400c59 | moved | 0x1403fff29 | 8 normalized matches; context k-mer vote 8/10 placed it here |
| creative-unlocker | time-weather-permission | 0x140400c62 | moved | 0x1403fff32 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| creative-unlocker | visit-mirror | 0x140400e6d | moved | 0x14040013d | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | local-dispatch-in-test-realm | 0x140400c82 | moved | 0x1403fff52 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| creative-unlocker | creative-inventory-gate-1 | 0x14046d93e | moved | 0x14046c76e | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-2 | 0x14046d94b | moved | 0x14046c77b | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-3 | 0x14046d958 | moved | 0x14046c788 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-4 | 0x14046d965 | moved | 0x14046c795 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-5 | 0x14046d975 | moved | 0x14046c7a5 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-6 | 0x14046d985 | moved | 0x14046c7b5 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-7 | 0x14046d995 | moved | 0x14046c7c5 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-8 | 0x14046d99e | moved | 0x14046c7ce | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-9 | 0x14046d9a7 | moved | 0x14046c7d7 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-10 | 0x14046d9bc | moved | 0x14046c7ec | 8 normalized matches; context k-mer vote 6/10 placed it here |
| creative-unlocker | creative-inventory-gate-11 | 0x14046d9cb | moved | 0x14046c7fb | 8 normalized matches; context k-mer vote 6/10 placed it here |
| creative-unlocker | creative-inventory-gate-12 | 0x14046d9da | moved | 0x14046c80a | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-13 | 0x14046d9e5 | moved | 0x14046c815 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-14 | 0x14046d9ee | moved | 0x14046c81e | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-gate-15 | 0x14046d9f7 | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta -0x11d0 is not a candidate |
| creative-unlocker | creative-inventory-gate-16 | 0x14046da00 | moved | 0x14046c830 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | creative-inventory-hard-deny-1 | 0x14046da6c | moved | 0x14046c89c | unique normalized match with ±16-byte context |
| creative-unlocker | creative-inventory-hard-deny-2 | 0x14046da55 | moved | 0x14046c885 | unique normalized match with ±16-byte context |
| test-realm | test-realm-owner-gate | 0x1401a3430 | ambiguous | 0x140001067, 0x1400011db, 0x1400011ea | 8 normalized matches, no anchor disambiguated them |
| tp-command | stub | 0x143463a00 | cave | 0x143463f80 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| tp-command | player-stub | 0x143021780 | cave | 0x143021d00 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143021d00 is not zero |
| tp-command | player-data | 0x1431a7890 | cave | 0x1431a7e10 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1431a7e10 is not zero |
| tp-command | hook | 0x140078982 | moved | 0x140078f02 | unique normalized match with ±16-byte context |
| god-mode | stub | 0x143463b10 | cave | 0x143464090 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| god-mode | chat-hook | 0x140078a46 | moved | 0x140078fc6 | unique normalized match with ±16-byte context |
| god-mode | damage-hook | 0x1403079b0 | moved | 0x140306950 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| god-mode | local-row-godmode | 0x142ec53ac | cave | 0x142ec592c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec592c is not zero |
| god-mode | local-row-god | 0x142ec53bc | cave | 0x142ec593c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec593c is not zero |
| god-mode | local-row-heal | 0x142ec53cc | cave | 0x142ec594c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec594c is not zero |
| slash-prefix | map-xdata-padding | 0x140000230 | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | xdata-executable | 0x14000024c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | stub | 0x143432868 | cave | 0x143432868 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143432868 is not zero |
| slash-prefix | map-idata-padding | 0x140000280 | ambiguous | 0x1402d5ff3, 0x14323f666 | 2 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| slash-prefix | idata-executable | 0x14000029c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | spawn-stub | 0x143439318 | cave | 0x143439318 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143439318 is not zero |
| slash-prefix | gold-stub | 0x143439378 | cave | 0x143439378 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143439378 is not zero |
| slash-prefix | map-rsrc-padding | 0x1400002d0 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | rsrc-executable | 0x1400002ec | unchanged |  | original bytes at the recorded VA |
| slash-prefix | pdata-executable | 0x140000224 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | local-command-scan | 0x143246c40 | cave | 0x143246c40 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143246c40 is not zero |
| slash-prefix | local-miss-router | 0x143246d00 | cave | 0x143246d00 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143246d00 is not zero |
| slash-prefix | local-command-router | 0x1434328e8 | cave | 0x1434328e8 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434328e8 is not zero |
| slash-prefix | chat-route-stub | 0x143432902 | cave | 0x143432902 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143432902 is not zero |
| slash-prefix | chat-route-hook | 0x14004ce90 | moved | 0x14004d230 | unique normalized match with ±16-byte context |
| slash-prefix | decline-mark-stub | 0x143463e60 | cave | 0x143463e60 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| slash-prefix | decline-mark-hook | 0x140078a4e | moved | 0x140078fce | unique normalized match with ±16-byte context |
| slash-prefix | decline-call-stub | 0x143463e98 | cave | 0x143463e98 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| slash-prefix | decline-call-hook | 0x14004cea3 | moved | 0x14004d243 | unique normalized match with ±16-byte context |
| slash-prefix | dispatch-decline-stub | 0x14343a1d0 | cave | 0x14343a1d0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14343a1d0 is not zero |
| slash-prefix | dispatch-decline-hook | 0x1404000b0 | moved | 0x1403ff380 | unique normalized match with ±16-byte context |
| slash-prefix | worldedit-stub | 0x143449580 | cave | 0x143449580 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143449580 is not zero |
| slash-prefix | slash-we-replace | 0x143463d98 | cave | 0x143463d98 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| slash-prefix | slash-we-replace-hook | 0x14007898b | moved | 0x140078f0b | unique normalized match with ±16-byte context |
| slash-prefix | hub-trampoline | 0x143463e27 | cave | 0x143463e27 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| slash-prefix | clear-stub | 0x143463d00 | cave | 0x143463d00 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| slash-prefix | spawn-helper-0 | 0x143463ee8 | cave | 0x143463ee8 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address is not mapped |
| slash-prefix | spawn-helper-1 | 0x143432918 | cave | 0x143432918 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143432918 is not zero |
| slash-prefix | spawn-helper-2 | 0x1426de940 | cave | 0x1426de940 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1426de940 is not zero |
| slash-prefix | spawn-helper-3 | 0x142ec548c | cave | 0x142ec548c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec548c is not zero |
| slash-prefix | spawn-helper-4 | 0x1434393d8 | cave | 0x1434393d8 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434393d8 is not zero |
| slash-prefix | spawn-helper-5 | 0x143246d06 | cave | 0x143246d06 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143246d06 is not zero |
| slash-prefix | spawn-helper-6 | 0x1434495df | cave | 0x1434495df | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434495df is not zero |
| slash-prefix | spawn-helper-7 | 0x142645970 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| slash-prefix | spawn-helper-8 | 0x142ec541c | cave | 0x142ec541c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec541c is not zero |
| slash-prefix | tick-hook | 0x1403434ef | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | hook | 0x14007896d | moved | 0x140078eed | unique normalized match with ±16-byte context |
| pose-motion | pose-motion-branch | 0x1403ffea4 | moved | 0x1403ff174 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| tpa-unlocker | tpa-mirror-gate | 0x140104f3e | moved | 0x1401053ce | 8 normalized matches; context k-mer vote 7/10 placed it here |
| tpa-unlocker | tpa-send-helper-mirror-gate | 0x140105452 | moved | 0x1401058e2 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| tpa-unlocker | visit-helper-mirror-gate | 0x1401055fd | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | home-mirror-gate | 0x140401d4b | moved | 0x14040101b | 8 normalized matches; context k-mer vote 8/10 placed it here |
| tpa-unlocker | friends-panel-mirror-flag | 0x14040f92c | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | friends-panel-mirror-gate | 0x140412ecb | not_found |  | no normalized match in the new image (bytes changed) |
| chat-channels | channel-chat-send-branch | 0x14004f08a | moved | 0x14004f42a | 8 normalized matches; context k-mer vote 8/10 placed it here |
| styled-chat-format | rdata-executable | 0x1400001fc | unchanged |  | original bytes at the recorded VA |
| styled-chat-format | stub | 0x142ec3a48 | cave | 0x142ec3a48 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec3a48 is not zero |
| styled-chat-format | stub-extra | 0x142ec3e38 | cave | 0x142ec3e38 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec3e38 is not zero |
| styled-chat-format | hook | 0x14038eb0b | moved | 0x14038dd4b | unique normalized match (0 relocating field(s)); disambiguated by string anchor |
| styled-chat-format | color-parse | 0x140ee1618 | moved | 0x140d2c2e8 | unique normalized match with ±16-byte context |
| styled-chat-format | gradient-style-hook | 0x140d504ae | moved | 0x140c8d2fe | unique normalized match with ±16-byte context |
| styled-chat-format | gradient-color-hook | 0x1406b2276 | moved | 0x1406b7ee6 | unique normalized match with ±16-byte context |
| styled-chat-format | gradient-selector | 0x14343a1ff | cave | 0x14343a1ff | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14343a1ff is not zero |
| styled-chat-format | gradient-code | 0x1430213ff | cave | 0x1430213ff | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1430213ff is not zero |
| styled-chat-format | printer-plain-style | 0x14032bfbf | moved | 0x14032b2af | 8 normalized matches; context k-mer vote 5/10 placed it here |
| styled-chat-format | printer-trampoline | 0x142e5f07a | cave | 0x142e5f07a | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e5f07a is not zero |
| summon-1602 | stub | 0x142ec3c68 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| summon-1602 | name-table | 0x142ec5793 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| summon-1602 | local-row-summon | 0x142ec53fc | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| summon-1602 | local-row-s | 0x142ec540c | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| back-command | stub | 0x14313fd33 | cave | 0x1431402b3 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1431402b3 is not zero |
| back-command | data | 0x1430216c0 | cave | 0x143021c40 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143021c40 is not zero |
| back-command | chat-hook | 0x14007899f | moved | 0x140078f1f | unique normalized match with ±16-byte context |
| back-command | local-row-back | 0x142ec53dc | cave | 0x142ec595c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec595c is not zero |
| back-command | local-row-kill | 0x142ec53ec | cave | 0x142ec596c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec596c is not zero |
| no-splash | hide-splash-window | 0x140d84b06 | moved | 0x140ccd936 | unique normalized match with ±16-byte context |
| chat-notice | map-reloc-padding | 0x1400002f8 | ambiguous | 0x1400c5fd2, 0x1400c6079, 0x1401a3ebb | 7 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| chat-notice | reloc-executable | 0x140000314 | unchanged |  | original bytes at the recorded VA |
| chat-notice | stub | 0x142e5f010 | cave | 0x142e5f010 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e5f010 is not zero |
| chat-notice | helper | 0x142ec3f88 | cave | 0x142ec3f88 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec3f88 is not zero |
| chat-notice | marker-ret-stub | 0x142e3c658 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-17 | 0x142e3c610 | cave | 0x142e3c610 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c610 is not zero |
| chat-notice | marker-table-18 | 0x142e3c618 | cave | 0x142e3c618 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c618 is not zero |
| chat-notice | marker-table-19 | 0x142e3c620 | cave | 0x142e3c620 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c620 is not zero |
| chat-notice | marker-table-1a | 0x142e3c628 | cave | 0x142e3c628 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c628 is not zero |
| chat-notice | marker-table-1b | 0x142e3c630 | cave | 0x142e3c630 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c630 is not zero |
| chat-notice | marker-table-1c | 0x142e3c638 | cave | 0x142e3c638 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c638 is not zero |
| chat-notice | marker-table-1d | 0x142e3c640 | cave | 0x142e3c640 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c640 is not zero |
| chat-notice | marker-table-1e | 0x142e3c648 | cave | 0x142e3c648 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c648 is not zero |
| chat-notice | marker-table-1f | 0x142e3c650 | cave | 0x142e3c650 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c650 is not zero |
| chat-notice | hook | 0x1403d4c51 | ambiguous | 0x141b333ef, 0x141baa09c, 0x141d4f2e0 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | data-executable | 0x1400001d4 | unchanged |  | original bytes at the recorded VA |
| hub-night-vision | bss-state-space | 0x140000258 | unchanged |  | original bytes at the recorded VA |
| hub-night-vision | max-effect-duration | 0x1426ebf38 | moved | 0x1426cd028 | 8 normalized matches; context k-mer vote 6/10 placed it here |
| hub-night-vision | stub | 0x142e5f0a0 | cave | 0x142e5f0a0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e5f0a0 is not zero |
| hub-night-vision | hook | 0x1403434e6 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | wrapper | 0x142ec5908 | cave | 0x142e02758 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e02758 is not zero |
| hub-online-list-style | call-hook | 0x1400b9b29 | moved | 0x1400b99c9 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| hub-online-list-style | main-color | 0x140d50397 | moved | 0x140c8d1e7 | unique normalized match with ±16-byte context |
| hub-online-list-style | shadow-color | 0x140d5040c | moved | 0x140c8d25c | unique normalized match with ±16-byte context |
| hub-online-list-style | color-globals | 0x14343a1e8 | cave | 0x143377038 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143377038 is not zero |
| hub-potlings | stub | 0x143140038 | cave | 0x143140038 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143140038 is not zero |
| hub-potlings | marker-11 | 0x142e3c5e0 | cave | 0x142e3c5e0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c5e0 is not zero |
| hub-potlings | marker-12 | 0x142e3c5e8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-potlings | marker-16 | 0x142e3c608 | cave | 0x142e3c608 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3c608 is not zero |
| hub-potlings | spawn-stub | 0x143439400 | cave | 0x143439400 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143439400 is not zero |
| hub-signs | hall-signs-realm | 0x140e37686 | moved | 0x140c79466 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| hub-signs | hall-signs-request | 0x140e3768e | moved | 0x140c7946e | 8 normalized matches; context k-mer vote 8/10 placed it here |
| hub-snowman | marker-10 | 0x142e3c5d8 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-gate | 0x142e3c660 | cave | 0x142e3b890 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3b890 is not zero |
| hub-snowman | snowman-handler | 0x142ec4048 | cave | 0x142ec3278 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec3278 is not zero |
| hub-snowman | marker-13 | 0x142e3c5f0 | cave | 0x142e3b820 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3b820 is not zero |
| hub-snowman | marker-14 | 0x142e3c5f8 | cave | 0x142e3b828 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3b828 is not zero |
| hub-snowman | marker-15 | 0x142e3c600 | cave | 0x142e3b830 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142e3b830 is not zero |
| hub-snowman | steer-handler | 0x143432a00 | cave | 0x143431c30 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143431c30 is not zero |
| hub-snowman | immune-stub | 0x142ec4118 | cave | 0x142ec3348 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec3348 is not zero |
| hub-snowman | snowman-immune | 0x14038c352 | moved | 0x14038b582 | unique normalized match with ±16-byte context |
| hub-snowman | rightclick-stub | 0x142ec3fee | cave | 0x142ec321e | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ec321e is not zero |
| hub-snowman | snowman-rightclick-nop | 0x14038cb42 | moved | 0x14038bd72 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| hub-speed | map-tls-padding | 0x1400002a8 | unchanged |  | original bytes at the recorded VA |
| hub-speed | tls-executable | 0x1400002c4 | unchanged |  | original bytes at the recorded VA |
| hub-speed | stub | 0x14343a010 | cave | 0x14343a010 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14343a010 is not zero |
| hub-speed | chat-hook | 0x14007899a | moved | 0x140078f1a | unique normalized match with ±16-byte context |
| hub-speed | stat-hook | 0x1403434dd | not_found |  | no normalized match in the new image (bytes changed) |

## Native hook sites

| mod | hook | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| back-command | back_command.chat | 0x14007899f | moved | 0x140078f1f | unique normalized match with ±16-byte context |
| god-mode | god_mode.damage | 0x1403079b0 | moved | 0x140306950 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| god-mode | god_mode.chat | 0x140078a46 | moved | 0x140078fc6 | unique normalized match with ±16-byte context |
| hub_portal | hub_portal.record_a | 0x1402fc922 | ambiguous | 0x140db35c6, 0x140d79be4, 0x14075c6dc | 8 normalized matches, no anchor disambiguated them |
| hub_portal | hub_portal.record_b | 0x1402fa102 | moved | 0x1402f8ee2 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| hub_portal | hub_portal.preview_hall | 0x1404835b1 | ambiguous | 0x141994cd1, 0x141993b7c, 0x141992d34 | 8 normalized matches, no anchor disambiguated them |
| look | look.command | 0x143246c9b | ambiguous | 0x140001012, 0x14000110e, 0x140001135 | 8 normalized matches, no anchor disambiguated them |
| slash-prefix | slash_prefix.router | 0x14007898b | moved | 0x140078f0b | unique normalized match with ±16-byte context |
| slash-prefix | slash_prefix.tick | 0x1403434ef | not_found |  | no normalized match in the new image (bytes changed) |
| styled-chat-format | styled_chat_format.format | 0x14038eb06 | moved | 0x14038dd46 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| summon-1602 | summon_1602.dot_s | 0x14003fb7c | moved | 0x14003fc1c | 8 normalized matches; context k-mer vote 10/10 placed it here |
| tp-command | tp_command.chat | 0x140078982 | moved | 0x140078f02 | unique normalized match with ±16-byte context |
| v-trigger | v_trigger.vanish | 0x14006cf7c | not_found |  | no normalized match in the new image (bytes changed) |
| chat-notice | chat_notice.dispatch | 0x1403d4c51 | ambiguous | 0x142460a65, 0x1421ebd23, 0x142196cbf | 8 normalized matches, no anchor disambiguated them |
| hub-night-vision | hub_night_vision.hall_effect | 0x1403434e6 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | hub_online_list_style.self_name | 0x1400b9b29 | moved | 0x1400b99c9 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| hub-snowman | hub_snowman.hall_gate | 0x142e3c660 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | hub_snowman.rightclick | 0x14038cb42 | moved | 0x14038bd72 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| hub-speed | hub_speed.chat | 0x14007899a | moved | 0x140078f1a | unique normalized match with ±16-byte context |
| hub-speed | hub_speed.stat | 0x1403434dd | not_found |  | no normalized match in the new image (bytes changed) |

## Pinned data / caves

| mod | pin | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| chat_notice | EXT_MARKER_TABLE | 0x14262e818 | ambiguous | 0x14262c175, 0x14262bf61, 0x14262bed9 | zero runs exist but none at the delta-shifted address 0x14262e818 (nearest 0x14262c175) |
| chat_notice | EXT_MARKER_RET | 0x14262e898 | ambiguous | 0x14262c175, 0x14262bf61, 0x14262bed9 | zero runs exist but none at the delta-shifted address 0x14262e898 (nearest 0x14262c175) |
| hub_snowman | HALL_GATE | 0x14262e8a0 | ambiguous | 0x14262c175, 0x14262bf61, 0x14262bed9 | zero runs exist but none at the delta-shifted address 0x14262e8a0 (nearest 0x14262c175) |

## Protocol

- message-name pool: 1602 `{'va': '0x14237db47', 'length': 1}` -> new `None`

- build strings 1602: `2026122103` @ `0x142e3c84e`, `2026122103` @ `0x142fa2fc9`
- build strings new: `2026122301` @ `0x142e6502e`

## String inventory

- common: 106402
- only in 1602: 3179
- only in the new build: 3165
- sample removed: `                                                                                                                                /deps/registry/src/index.crates.io-1949cf8c6b5b557f/smol_str-0.2.2/src/lib.rs`, `                                manually configured proxy/deps/registry/src/index.crates.io-1949cf8c6b5b557f/ureq-3.6.0/src/unversioned/transport/mod.rs`, `                (e`, `                /deps/registry/src/index.crates.io-1949cf8c6b5b557f/rustls-pki-types-1.16.0/src/pem.rs`, `                0`, `                Rv`, `                yb1`, `        .     ...  .+.   .+... ...   ... .....    .     .    ....  ...   `, `     +  .     .  . .     .               .  +   0`, `     xx       xo     xxxo     xooo   xxxooo   xooooo   xxxxxo  `, `    ..        ..  .. .   ..+   .. .           ..`, `    x      xooox    xo#oox  xoo##ox  xoo#oox   xxxxx   xxoxoxx  xxxxxxx @`, `   ...      ..    ..           ....       .     X`, `   ....      ..    .              .      .....  `, `   xxxx    xo##ox  xo#  #ox xo    ox`, `  /deps/registry/src/index.crates.io-1949cf8c6b5b557f/ureq-proto-0.7.2/src/util.rs`, `  gzip header field too longincomplete deflate streamcorrupt deflate streameventssrc/multiplayer/launch.rs`, ` !"#$%&'()*+-./01`, ` !"#$%/deps/registry/src/index.crates.io-1949cf8c6b5b557f/symphonia-codec-aac-0.5.5/src/adts.rs`, ` A/deps/registry/src/index.crates.io-1949cf8c6b5b557f/rodio-0.23.0/src/buffer.rs`, ` B33s?`, ` H;\$@`, ` HcL$tH1`, ` L9d$ tSC`, ` L;l$@u`
- sample added: `                                                                                                                                /cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/smol_str-0.2.2/src/lib.rs`, `                                manually configured proxy/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/ureq-3.6.0/src/unversioned/transport/mod.rs`, `                /cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/rustls-pki-types-1.16.0/src/pem.rs`, `                R$`, `                fwC`, `        .     ...  .+.   .+... ...   ... .....    .     .    ....  ...  `, `     +  .     .  . .     .               .  +   `, `    ..        ..  .. .   ..+   .. .           ..8sqB`, `    output.len()%A`, `   ...      ..    ..           ....       .     `, `   ....      ..    .              .      .....  XtqB`, `  /cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/ureq-proto-0.7.2/src/util.rs`, `  gzip header field too longa scoped thread panickedsrc/signs/appearance.rs`, ` !"#$%&'()*+-./01src/dims/deck.rs`, ` !"#$%/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/symphonia-codec-aac-0.5.5/src/adts.rs`, ` 9D$0tmffff.`, ` Aassertion failed: self.filled >= old_filled/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/png-0.18.1/src/decoder/unfiltering_buffer.rs`, ` H9l$Xt-f`, ` H;\$X`, ` H;l$``, ` HcL$hH1`, ` L9d$ tHC`, ` L9d$Hu`, ` L;L$X`, ` L;l$0u`

