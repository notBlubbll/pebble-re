# Build drift report

- target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
- build: `2801`
- sha256: `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`
- size: 64,183,808 bytes
- PE timestamp: 1798602158 (2026-12-30 03:42:38 UTC)
- image base: `0x140000000`
- plan build: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` (`ec7ed14379ee84d9…`)
- mods: 21  native hooks: 49
- summary: `ambiguous=43` `cave=67` `moved=63` `not_found=20` `unchanged=21`

## Byte patches

| mod | patch | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| creative-unlocker | operator-block-creative | 0x1403ff93f | moved | 0x1404b05df | 8 normalized matches; context k-mer vote 6/10 placed it here |
| creative-unlocker | operator-block-flag | 0x1403ff948 | moved | 0x1404b05e8 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| creative-unlocker | day-night-creative | 0x1403ffefb | moved | 0x1404b14a8 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | time-weather-mode | 0x1403fff29 | ambiguous | 0x1400016e6, 0x140001601, 0x1400015fc | 8 normalized matches, no anchor disambiguated them; mod delta +0xb7660 is not a candidate |
| creative-unlocker | time-weather-permission | 0x1403fff32 | moved | 0x1404b14df | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | visit-mirror | 0x14040013d | moved | 0x1404b0e02 | 8 normalized matches; context k-mer vote 10/10 placed it here |
| creative-unlocker | local-dispatch-in-test-realm | 0x1403fff52 | moved | 0x1404b14ff | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-1 | 0x14046c76e | moved | 0x140523dce | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-2 | 0x14046c77b | moved | 0x140523ddb | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-3 | 0x14046c788 | moved | 0x140523de8 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-4 | 0x14046c795 | moved | 0x140523df5 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-5 | 0x14046c7a5 | moved | 0x140523e05 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-6 | 0x14046c7b5 | moved | 0x140523e15 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-7 | 0x14046c7c5 | moved | 0x140523e25 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-8 | 0x14046c7ce | moved | 0x140523e2e | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-9 | 0x14046c7d7 | moved | 0x140523e37 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-10 | 0x14046c7ec | moved | 0x140523e4c | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-11 | 0x14046c7fb | moved | 0x140523e5b | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | creative-inventory-gate-12 | 0x14046c80a | moved | 0x140523e6a | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-13 | 0x14046c815 | moved | 0x140523e75 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-14 | 0x14046c81e | moved | 0x140523e7e | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-15 | 0x14046c827 | moved | 0x140523e87 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-gate-16 | 0x14046c830 | moved | 0x140523e90 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-hard-deny-1 | 0x14046c89c | moved | 0x140523efc | 8 normalized matches; context k-mer vote 3/10 placed it here |
| creative-unlocker | creative-inventory-hard-deny-2 | 0x14046c885 | moved | 0x140523ee5 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| test-realm | test-realm-owner-gate | 0x1401a2970 | moved | 0x1401f0f50 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| test-realm | test-realm-owner-pong | 0x1403e645c | ambiguous | 0x140491554, 0x140491567, 0x14049158b | 8 normalized matches, no anchor disambiguated them; mod delta +0x4e5e0 is not a candidate |
| tp-command | stub | 0x14344ac00 | cave | 0x14345c0a0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14345c0a0 is not zero |
| tp-command | player-stub | 0x1430077c0 | cave | 0x143018c60 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143018c60 is not zero |
| tp-command | player-data | 0x14318c810 | cave | 0x14319dcb0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14319dcb0 is not zero |
| tp-command | hook | 0x140078f02 | moved | 0x14008a3a2 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| god-mode | stub | 0x142626cd0 | cave | 0x142626cd0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142626cd0 is not zero |
| god-mode | chat-hook | 0x140078fc6 | moved | 0x140072536 | unique normalized match (0 relocating field(s)); disambiguated by string anchor |
| god-mode | damage-hook | 0x140306950 | moved | 0x1403aa320 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| god-mode | local-row-godmode | 0x142e392b4 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| god-mode | local-row-god | 0x142e392c4 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| god-mode | local-row-heal | 0x142e392d4 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| slash-prefix | map-xdata-padding | 0x140000230 | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | xdata-executable | 0x14000024c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | stub | 0x143419eb8 | cave | 0x143419eb8 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143419eb8 is not zero |
| slash-prefix | map-idata-padding | 0x140000280 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | idata-executable | 0x14000029c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | spawn-stub | 0x1434202fc | cave | 0x1434202fc | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434202fc is not zero |
| slash-prefix | gold-stub | 0x14342035c | cave | 0x14342035c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14342035c is not zero |
| slash-prefix | map-rsrc-padding | 0x1400002d0 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | rsrc-executable | 0x1400002ec | unchanged |  | original bytes at the recorded VA |
| slash-prefix | pdata-executable | 0x140000224 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | local-command-scan | 0x14322c400 | cave | 0x14322c400 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14322c400 is not zero |
| slash-prefix | local-miss-router | 0x14322c474 | cave | 0x14322c474 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14322c474 is not zero |
| slash-prefix | local-command-router | 0x143419f38 | cave | 0x143419f38 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143419f38 is not zero |
| slash-prefix | chat-route-stub | 0x143419f52 | cave | 0x143419f52 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143419f52 is not zero |
| slash-prefix | chat-route-hook | 0x14004d230 | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | decline-mark-stub | 0x14344aaee | cave | 0x14344aaee | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344aaee is not zero |
| slash-prefix | decline-mark-hook | 0x140078fce | moved | 0x14008a46e | 8 normalized matches; context k-mer vote 2/10 placed it here |
| slash-prefix | decline-call-stub | 0x14344ab26 | cave | 0x14344ab26 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344ab26 is not zero |
| slash-prefix | decline-call-hook | 0x14004d243 | ambiguous | 0x14000117b, 0x14000116c, 0x140001160 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| slash-prefix | dispatch-decline-stub | 0x1434211d0 | cave | 0x1434211d0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434211d0 is not zero |
| slash-prefix | dispatch-decline-hook | 0x1403ff380 | moved | 0x1404b0020 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| slash-prefix | worldedit-stub | 0x143430580 | cave | 0x143430580 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143430580 is not zero |
| slash-prefix | slash-we-replace | 0x14344af38 | cave | 0x14344af38 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344af38 is not zero |
| slash-prefix | slash-we-replace-hook | 0x140078f0b | moved | 0x14008a3ab | unique normalized match (0 relocating field(s)); disambiguated by string anchor |
| slash-prefix | hub-trampoline | 0x14344afaa | cave | 0x14344afaa | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344afaa is not zero |
| slash-prefix | clear-stub | 0x14344aeb0 | cave | 0x14344aeb0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344aeb0 is not zero |
| slash-prefix | spawn-helper-0 | 0x1434204fc | cave | 0x1434204fc | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434204fc is not zero |
| slash-prefix | spawn-helper-1 | 0x143419f64 | cave | 0x143419f64 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143419f64 is not zero |
| slash-prefix | spawn-helper-2 | 0x14344ab76 | cave | 0x14344ab76 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344ab76 is not zero |
| slash-prefix | spawn-helper-3 | 0x143420361 | cave | 0x143420361 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143420361 is not zero |
| slash-prefix | spawn-helper-4 | 0x1426bf990 | cave | 0x1426bf990 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1426bf990 is not zero |
| slash-prefix | spawn-helper-5 | 0x142e39394 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| slash-prefix | spawn-helper-6 | 0x14322c480 | cave | 0x14322c480 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14322c480 is not zero |
| slash-prefix | spawn-helper-7 | 0x1434305df | cave | 0x1434305df | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434305df is not zero |
| slash-prefix | spawn-helper-8 | 0x142626cb0 | cave | 0x142626cb0 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142626cb0 is not zero |
| slash-prefix | spawn-helper-9 | 0x14344acec | cave | 0x14344acec | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14344acec is not zero |
| slash-prefix | spawn-helper-10 | 0x142e39324 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| slash-prefix | tick-hook | 0x14034281f | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | hook | 0x140078eed | ambiguous | 0x14000117b, 0x14000116c, 0x140001160 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| pose-motion | pose-motion-branch | 0x1403ff174 | moved | 0x1404afe14 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| tpa-unlocker | tpa-mirror-gate | 0x1401053ce | ambiguous | 0x1400016e6, 0x140001601, 0x1400015fc | 8 normalized matches, no anchor disambiguated them; mod delta +0x2eb30 is not a candidate |
| tpa-unlocker | tpa-send-helper-mirror-gate | 0x1401058e2 | moved | 0x140134412 | 8 normalized matches; context k-mer vote 6/10 placed it here |
| tpa-unlocker | visit-helper-mirror-gate | 0x140105a8d | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | home-mirror-gate | 0x14040101b | ambiguous | 0x1400016e6, 0x140001601, 0x1400015fc | 8 normalized matches, no anchor disambiguated them; mod delta +0x2eb30 is not a candidate |
| tpa-unlocker | friends-panel-mirror-flag | 0x14040ec9c | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | friends-panel-mirror-gate | 0x14041223b | not_found |  | no normalized match in the new image (bytes changed) |
| chat-channels | channel-chat-send-branch | 0x14004f42a | ambiguous | 0x14006193b, 0x14006192d, 0x1400618b9 | 8 normalized matches, no anchor disambiguated them |
| styled-chat-format | rdata-executable | 0x1400001fc | unchanged |  | original bytes at the recorded VA |
| styled-chat-format | stub | 0x142ed5350 | cave | 0x142ed5350 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ed5350 is not zero |
| styled-chat-format | stub-extra | 0x142ed5740 | cave | 0x142ed5740 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ed5740 is not zero |
| styled-chat-format | hook | 0x14038dd4b | moved | 0x1404344cb | 8 normalized matches; context k-mer vote 8/10 placed it here |
| styled-chat-format | color-parse | 0x140d2c2e8 | ambiguous | 0x1400016e6, 0x140001601, 0x1400015fc | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | gradient-style-hook | 0x140c8d2fe | moved | 0x141a366be | 8 normalized matches; context k-mer vote 5/10 placed it here |
| styled-chat-format | gradient-color-hook | 0x1406b7ee6 | moved | 0x14083b986 | unique normalized match with ±16-byte context |
| styled-chat-format | gradient-selector | 0x1434211ff | cave | 0x1434211ff | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1434211ff is not zero |
| styled-chat-format | gradient-code | 0x14300743f | cave | 0x14300743f | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14300743f is not zero |
| styled-chat-format | name-limit-1 | 0x1403dced9 | ambiguous | 0x14003a681, 0x14003a3a4, 0x140007f34 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | name-limit-2 | 0x1403dd15b | ambiguous | 0x14003a681, 0x14003a3a4, 0x140007f34 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | name-limit-3 | 0x1403dd418 | ambiguous | 0x14003a681, 0x14003a3a4, 0x140007f34 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | name-limit-4 | 0x1403dd9f9 | ambiguous | 0x14003a681, 0x14003a3a4, 0x140007f34 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | printer-plain-style | 0x14032b2af | moved | 0x1403c616f | 8 normalized matches; context k-mer vote 5/10 placed it here |
| styled-chat-format | printer-trampoline | 0x142ed5ee2 | cave | 0x142ed5ee2 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ed5ee2 is not zero |
| summon-1602 | stub | 0x142ed5570 | cave | 0x142ed5570 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ed5570 is not zero |
| summon-1602 | name-table | 0x142e3969b | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| summon-1602 | local-row-summon | 0x142e39304 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| summon-1602 | local-row-s | 0x142e39314 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| back-command | stub | 0x143127703 | cave | 0x143127703 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143127703 is not zero |
| back-command | data | 0x143007700 | cave | 0x143007700 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143007700 is not zero |
| back-command | chat-hook | 0x140078f1f | moved | 0x14008a3bf | unique normalized match with ±16-byte context |
| back-command | local-row-back | 0x142e392e4 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| back-command | local-row-kill | 0x142e392f4 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| no-splash | hide-splash-window | 0x140ccd936 | moved | 0x141e412d6 | unique normalized match (0 relocating field(s)) |
| auto-reconnect | retry-never-expires | 0x1403d1756 | moved | 0x140475317 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| auto-reconnect | disconnect-never-expires | 0x1403ed398 | moved | 0x140497206 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| chat-notice | map-reloc-padding | 0x1400002f8 | not_found |  | no normalized match in the new image (bytes changed) |
| chat-notice | reloc-executable | 0x140000314 | unchanged |  | original bytes at the recorded VA |
| chat-notice | stub | 0x142ed5f08 | cave | 0x142ed5f08 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ed5f08 is not zero |
| chat-notice | helper | 0x142ed5890 | cave | 0x142ed5890 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142ed5890 is not zero |
| chat-notice | marker-ret-stub | 0x142718898 | cave | 0x142718898 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718898 is not zero |
| chat-notice | marker-table-17 | 0x142718850 | cave | 0x142718850 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718850 is not zero |
| chat-notice | marker-table-18 | 0x142718858 | cave | 0x142718858 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718858 is not zero |
| chat-notice | marker-table-19 | 0x142718860 | cave | 0x142718860 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718860 is not zero |
| chat-notice | marker-table-1a | 0x142718868 | cave | 0x142718868 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718868 is not zero |
| chat-notice | marker-table-1b | 0x142718870 | cave | 0x142718870 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718870 is not zero |
| chat-notice | marker-table-1c | 0x142718878 | cave | 0x142718878 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718878 is not zero |
| chat-notice | marker-table-1d | 0x142718880 | cave | 0x142718880 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718880 is not zero |
| chat-notice | marker-table-1e | 0x142718888 | cave | 0x142718888 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718888 is not zero |
| chat-notice | marker-table-1f | 0x142718890 | cave | 0x142718890 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142718890 is not zero |
| chat-notice | hook | 0x1403d3e31 | ambiguous | 0x1422d9fbf, 0x142350c6c, 0x1424f5ed0 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | data-executable | 0x1400001d4 | unchanged |  | original bytes at the recorded VA |
| hub-night-vision | bss-state-space | 0x140000258 | ambiguous | 0x143b6bb26, 0x143b835de, 0x143ba4da7 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | max-effect-duration | 0x1426cd028 | moved | 0x142e782c8 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| hub-night-vision | stub | 0x1426bf948 | cave | 0x1426bf948 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1426bf948 is not zero |
| hub-night-vision | hook | 0x140342816 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | wrapper | 0x142626950 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-online-list-style | call-hook | 0x1400b99c9 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| hub-online-list-style | main-color | 0x140c8d1e7 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | shadow-color | 0x140c8d25c | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | color-globals | 0x1434211e8 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-potlings | stub | 0x143127a08 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-potlings | marker-11 | 0x142718820 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-potlings | marker-12 | 0x142718828 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-potlings | marker-16 | 0x142718848 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-potlings | spawn-stub | 0x1434203e4 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-potlings | spawn-stub-tail | 0x143420400 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-signs | hall-signs-realm | 0x140c79466 | ambiguous | 0x14000102c, 0x140001031, 0x140001039 | 8 normalized matches, no anchor disambiguated them |
| hub-signs | hall-signs-request | 0x140c7946e | ambiguous | 0x14273e41a, 0x14273c9af, 0x14170e9af | 6 normalized matches, no anchor disambiguated them |
| hub-snowman | marker-10 | 0x142718818 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | snowman-gate | 0x1427188a0 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | snowman-handler | 0x142ed5950 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | marker-13 | 0x142718830 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | marker-14 | 0x142718838 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | marker-15 | 0x142718840 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | steer-handler | 0x142626a00 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | immune-stub | 0x142ed5a20 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | snowman-immune | 0x14038b582 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| hub-snowman | rightclick-stub | 0x142ed58f6 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | snowman-rightclick-nop | 0x14038bd72 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| hub-speed | map-tls-padding | 0x1400002a8 | unchanged |  | original bytes at the recorded VA |
| hub-speed | tls-executable | 0x1400002c4 | unchanged |  | original bytes at the recorded VA |
| hub-speed | stub | 0x143421010 | cave | 0x143421010 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x143421010 is not zero |
| hub-speed | chat-hook | 0x140078f1a | moved | 0x14008a3ba | unique normalized match with ±16-byte context |
| hub-speed | stat-hook | 0x14034280d | not_found |  | no normalized match in the new image (bytes changed) |
| superflat-plain | plain-flat-builder | 0x1407fd660 | ambiguous | 0x140004a60, 0x140004930, 0x140004790 | 8 normalized matches, no anchor disambiguated them; mod delta +0x84c820 is not a candidate |
| superflat-plain | no-back-sign | 0x1417beef6 | moved | 0x14200b716 | 8 normalized matches; context k-mer vote 2/10 placed it here |

## Native hook sites

| mod | hook | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| back-command | back_command.chat | 0x140078f1f | moved | 0x14008a3bf | unique normalized match with ±16-byte context |
| god-mode | god_mode.damage | 0x140306950 | moved | 0x1403aa320 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| god-mode | god_mode.chat | 0x140078fc6 | moved | 0x14008a466 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| hub_portal | hub_portal.record_a | 0x1402fb77c | ambiguous | 0x141ffdf35, 0x141ffdca7, 0x141ffda09 | 8 normalized matches, no anchor disambiguated them |
| hub_portal | hub_portal.record_b | 0x1402f8ee2 | moved | 0x140389d92 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| hub_portal | hub_portal.preview_hall | 0x140481d83 | ambiguous | 0x141107721, 0x1411065fc, 0x141105174 | 8 normalized matches, no anchor disambiguated them |
| instant_pickup | instant_pickup.mine_ground_item | 0x1401b0808 | not_found |  | no normalized match in the new image (bytes changed) |
| intro_skip | intro_skip.escape | 0x14037a7c4 | ambiguous | 0x142d021f4, 0x142cf8a86, 0x142ce7eeb | 8 normalized matches, no anchor disambiguated them |
| look | look.command | 0x14322c45b | ambiguous | 0x140001012, 0x14000110e, 0x140001135 | 8 normalized matches, no anchor disambiguated them |
| slash-prefix | slash_prefix.router | 0x140078f0b | ambiguous | 0x142da9e9f, 0x142d82ac6, 0x142d82813 | 8 normalized matches, no anchor disambiguated them |
| slash-prefix | slash_prefix.tick | 0x14034281f | not_found |  | no normalized match in the new image (bytes changed) |
| sprint | sprint.speed | 0x140342808 | moved | 0x1403e6286 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| sprint | sprint.walk | 0x140078301 | moved | 0x1400897a5 | 8 normalized matches; context k-mer vote 7/10 placed it here |
| sprint | sprint.fly | 0x1403489cc | moved | 0x1403e852d | 8 normalized matches; context k-mer vote 2/10 placed it here |
| styled-chat-format | styled_chat_format.format | 0x14038dd46 | moved | 0x1404344c6 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| summon-1602 | summon_1602.dot_s | 0x14003fb7c | moved | 0x14004b6dc | unique normalized match with ±16-byte context |
| tp-command | tp_command.chat | 0x140078f02 | moved | 0x14008a3a2 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| v-trigger | v_trigger.vanish | 0x14006cf7c | not_found |  | no normalized match in the new image (bytes changed) |
| arena-keep-inventory | arena_keep_inventory.no_grave | 0x14030a124 | ambiguous | 0x142dc055d, 0x142db2661, 0x142db261b | 8 normalized matches, no anchor disambiguated them |
| arena-keep-inventory | arena_keep_inventory.no_drain | 0x14030a192 | ambiguous | 0x142cf6a16, 0x142c5ffff, 0x142c5ffeb | 8 normalized matches, no anchor disambiguated them |
| chat-notice | chat_notice.dispatch | 0x1403d3e31 | ambiguous | 0x142c075e5, 0x1429928a3, 0x14293d83f | 8 normalized matches, no anchor disambiguated them |
| creative-keep-inventory | creative_keep_inventory.test_entry | 0x1403bd96e | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| creative-keep-inventory | creative_keep_inventory.restore | 0x1403bedb9 | not_found |  | no normalized match in the new image (bytes changed) |
| entry-landing | entry_landing.place | 0x1403150f3 | not_found |  | no normalized match in the new image (bytes changed) |
| entry-landing | entry_landing.facing | 0x1403151fc | not_found |  | no normalized match in the new image (bytes changed) |
| flat-world | flat_world.seed_stream | 0x1412258c0 | moved | 0x141ae9270 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| flat-world | flat_world.flatten_full | 0x14110ddeb | ambiguous | 0x142cf70c2, 0x142c3c05d, 0x142c3be63 | 8 normalized matches, no anchor disambiguated them |
| flat-world | flat_world.flatten_stream | 0x1412289bc | moved | 0x14156d993 | unique normalized match (0 relocating field(s)) |
| flat-world | flat_world.dims_flatten | 0x1412080cf | ambiguous | 0x142d0f245, 0x142d0f04f, 0x142d0ee55 | 8 normalized matches, no anchor disambiguated them |
| flat-world | flat_world.biome_plain | 0x141046430 | moved | 0x1419851a0 | unique normalized match with ±16-byte context |
| flat-world | flat_world.no_creatures | 0x14035cd52 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| flat-world | flat_world.superflat_size | 0x1417aa3ba | ambiguous | 0x140001aeb, 0x140002f7c, 0x14000352a | 8 normalized matches, no anchor disambiguated them |
| flat-world | flat_world.superflat_header | 0x1417aa496 | ambiguous | 0x140002eb3, 0x140004c2d, 0x140004d34 | 8 normalized matches, no anchor disambiguated them |
| flat-world | flat_world.superflat_centre | 0x1417aa4b7 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-arena-pvp | hub_arena_pvp.sender | 0x14036b088 | ambiguous | 0x140001175, 0x140001233, 0x1400012a5 | 8 normalized matches, no anchor disambiguated them |
| hub-arena-pvp | hub_arena_pvp.receiver | 0x14010c087 | ambiguous | 0x140001053, 0x140001078, 0x140001085 | 8 normalized matches, no anchor disambiguated them |
| hub-arena-pvp | hub_arena_pvp.target | 0x14010ab29 | moved | 0x14013ae29 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| hub-backdrop | hub_backdrop.cells | 0x140d8db8f | moved | 0x140c4b04f | 8 normalized matches; context k-mer vote 5/10 placed it here |
| hub-backdrop | hub_backdrop.frame | 0x140377330 | moved | 0x14041a840 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| hub-night-vision | hub_night_vision.hall_effect | 0x140342816 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | hub_online_list_style.self_name | 0x1400b99c9 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| hub-snowman | hub_snowman.hall_gate | 0x1427188a0 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| hub-snowman | hub_snowman.rightclick | 0x14038bd72 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| hub-speed | hub_speed.chat | 0x140078f1a | moved | 0x14008a3ba | unique normalized match with ±16-byte context |
| hub-speed | hub_speed.stat | 0x14034280d | not_found |  | no normalized match in the new image (bytes changed) |
| superflat-plain | superflat_plain.park_setup_creative | 0x1401d3b50 | moved | 0x14022c290 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| superflat-plain | superflat_plain.wipe_test_world | 0x1417bed3a | ambiguous | 0x14000102c, 0x140001031, 0x140001039 | 8 normalized matches, no anchor disambiguated them |
| superflat-plain | superflat_plain.quiet_test_realm | 0x1403bda61 | moved | 0x140462466 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| superflat-plain | superflat_plain.quiet_tick | 0x14032fcf0 | ambiguous | 0x140cf5e30, 0x140cf5730, 0x140cf4090 | 8 normalized matches, no anchor disambiguated them |

## Pinned data / caves

| mod | pin | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| chat_notice | EXT_MARKER_TABLE | 0x14262e818 | ambiguous | 0x142dcd4d0, 0x142dce129, 0x142dce451 | zero runs exist but none at the delta-shifted address 0x14262e818 (nearest 0x142dcd4d0) |
| chat_notice | EXT_MARKER_RET | 0x14262e898 | ambiguous | 0x142dcd4d0, 0x142dce129, 0x142dce451 | zero runs exist but none at the delta-shifted address 0x14262e898 (nearest 0x142dcd4d0) |
| hub_snowman | HALL_GATE | 0x14262e8a0 | ambiguous | 0x142dcd4d0, 0x142dce129, 0x142dce451 | zero runs exist but none at the delta-shifted address 0x14262e8a0 (nearest 0x142dcd4d0) |

## Protocol

- message-name pool: 1602 `{'va': '0x14237db46', 'length': 2}` -> new `None`

- build strings 1602: `2026122301` @ `0x142e6502e`
- build strings new: `2026122801` @ `0x143744a76`

## String inventory

- common: 102914
- only in 1602: 6653
- only in the new build: 14763
- sample removed: `                                                                                                                                /cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/smol_str-0.2.2/src/lib.rs`, `                                manually configured proxy/cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/ureq-3.6.0/src/unversioned/transport/mod.rs`, `                    col = in_pigment(col, layer);`, `                    col = mix(col, in_pigment(col, mc & 31u), smoothstep(0.085, 0.115, lum) * (1.0 - keep));`, `                    col = vec4<f32>(pigment_ink(col.rgb, mc & 31u), col.a);`, `                    spark += fade * 0.45;`, `                    spark += fade;`, `                  + (high-mid)*clamp((t-.56)/.36,0.,1.);`, `                // the lower right edge in shade`, `                /cargo-target/cargo/registry/src/index.crates.io-1949cf8c6b5b557f/rustls-pki-types-1.16.0/src/pem.rs`, `                R$`, `                col = in_pigment(col, grass);`, `                col = in_pigment(col, mc & 31u);`, `                col = in_pigment(col, soil);`, `                col = stem_green(col, code);`, `                col = vec4<f32>(pigment_ink(col.rgb, mc & 31u), col.a);`, `                col=tinted(grass,lawn_code);`, `                col=tinted(tile_load(px,EDGE_GRASS),ink);`, `                coverage = pow(mix(mix(a,b,w.x),mix(c,d,w.x),w.y),0.8);`, `                else { col = in_pigment(col, mc & 31u); }`, `                fwC`, `                if (code&3u)==1u {col=tinted(col,code);}`, `                if (e.x + e.y < 0.5) {`, `                if (masked_tool) {`, `                let a = h.x * TAU + t * 0.05 * (h.w - 0.5);`
- sample added: `                                                                                                                                /deps/registry/src/index.crates.io-1949cf8c6b5b557f/smol_str-0.2.2/src/lib.rs`, `                                manually configured proxy/deps/registry/src/index.crates.io-1949cf8c6b5b557f/ureq-3.6.0/src/unversioned/transport/mod.rs`, `                    col = mix(col, warm, sun_up * seen);`, `                    if (leaf != 0u) { ink = leaf_pigment(leaf); much = PIGMENT_K; }`, `                    ink = layer;`, `                    keep = true;`, `                    let leaf = leaf_of(((code >> 2u) & 3u) | ((code >> 3u) & 28u));`, `                    let warm = select(vec3<f32>(1.0, 0.78, 0.48), vec3<f32>(1.0, 0.94, 0.72), k > 1.5);`, `                    much = PIGMENT_K;`, `                &`, `                && abs(dot(normalize(cube_dir(c.x, uvb)), vec3<f32>(0.36, 0.48, 0.80))) < 0.15;`, `                * (0.82 + 0.4 * flame_noise(vec2<f32>(c.y * 4.0 - t * 2.8, s)));`, `                + (OAK_HIGH-OAK_MID)*clamp((c.g-.56)/.36,0.,1.);`, `                // (one that knows its tree's leaves: they are of that very`, `                // colour and its stem is as drawn, as in a slot)`, `                /deps/registry/src/index.crates.io-1949cf8c6b5b557f/rustls-pki-types-1.16.0/src/pem.rs`, `                col = mix(col, mix(m.rgb, col, pale), m.a * seen);`, `                col = vec4<f32>(select(dyed, mix(col.rgb, cloth * (luma * 1.4), 0.86), mc == 0xC2u), col.a);`, `                col=tile_load(pixel,EDGE_GRASS);`, `                col=tile_load(px,EDGE_GRASS);`, `                dye=0u;`, `                dye=ink;`, `                dye=lawn_code;`, `                else if (!keep && crown) {`, `                else if ((in.light.y & 0x2000000u) != 0u) { keep = keep || !crown; }`

