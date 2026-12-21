# Build 2001 drift report (from 1602)

> Derived from the 2001 exe SHA-256 `25bc1854...`, 2026-12-21.

Generated with `python -m _re.build_drift` on 2026-12-21. This report is the
porting hand-off: it says where every 1602 pin is in the 2001 image, or that it
could not be placed automatically. No mod was ported and no launcher default
was changed.

## Executables

| | 1602 (plan build) | 2001 (target) |
|---|---|---|
| path | `Pebble.exe (build 1602 baseline)` | `Pebble.exe (build 2001 install)` |
| SHA-256 | `ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd` | `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816` |
| size | 45,645,824 | 54,460,928 (+8,815,104) |
| PE timestamp | 2026-12-17 06:33:51 UTC | 2026-12-20 21:16:46 UTC |
| image base | `0x140000000` | `0x140000000` |

The 2001 archive is `Pebble-Windows-x64.zip` (left
untouched); the extracted copy has the same layout as 1602 (`Pebble.exe`,
`assets\` with 3261 files, `README.txt`, `portable.txt`).

## Reproduce

```powershell
$env:PEBBLE_EXTRA_MODS = '<znw_pb-server>\mods'
python -m _re.build_drift 'Pebble.exe (build 2001 install)' --json drift.json --md drift.md
```

Merged plan: 19 mods (12 built-in pebble-re + 7 znw extra mods), 120 byte
patches, 7 native hooks (znw manifests), 3 named data pins.

## Launcher dry-run against 2001

`python -m mods.clientside.src.launcher --dry-run --game <2001 exe> --assets <2001 assets>`
aborts while building the plan:

```
ValueError: slash-prefix stub does not fit .xdata padding
```

So **0 patches verify as-is through the launcher**: `--dry-run` constructs the
stubs from the exe it is given, and the 2001 section layout no longer matches
the 1602 cave assumptions. Against 1602 the same command prints
`Verified 120 patches from 19 mod(s)`. Per-patch status comes from the drift
tool instead (below).

## Summary

`unchanged=39  moved=26  ambiguous=33  not_found=11  cave=21` (130 rows:
120 patches + 7 native hooks + 3 data pins).

- `unchanged` - original bytes still at the recorded VA.
- `moved` - one normalized candidate; the candidate VA is listed.
- `ambiguous` - several normalized matches, no anchor/delta/k-mer vote broke
  the tie. A port agent must decide from the pseudocode.
- `not_found` - the bytes changed; re-derive from the new function.
- `cave` - zero-fill cave; no byte identity, so only the mod delta could place
  it. Re-find manually.

## Per-mod counts

| mod | unchanged | moved | ambiguous | not_found | cave |
|---|---:|---:|---:|---:|---:|
| creative-unlocker | 0 | 5 | 19 | 0 | 0 |
| test-realm | 0 | 1 | 0 | 0 | 0 |
| v-trigger | 1 | 0 | 0 | 1 | 0 |
| tp-command | 0 | 0 | 0 | 1 | 3 |
| god-mode | 0 | 1 | 1 | 0 | 1 |
| slash-prefix | 4 | 1 | 2 | 2 | 8 |
| pose-motion | 0 | 0 | 1 | 0 | 0 |
| tpa-unlocker | 0 | 2 | 1 | 3 | 0 |
| chat-channels | 0 | 0 | 1 | 0 | 0 |
| styled-chat-format | 3 | 3 | 1 | 0 | 2 |
| summon-1602 | 2 | 0 | 1 | 0 | 0 |
| back-command | 0 | 0 | 1 | 0 | 2 |
| chat-notice | 16 | 0 | 1 | 1 | 1 |
| hub-night-vision | 1 | 0 | 2 | 1 | 1 |
| hub-online-list-style | 0 | 4 | 0 | 0 | 1 |
| hub-potlings | 2 | 0 | 0 | 0 | 1 |
| hub-signs | 0 | 2 | 0 | 0 | 0 |
| hub-snowman | 5 | 1 | 1 | 0 | 0 |
| hub-speed | 2 | 0 | 0 | 2 | 1 |
| native hooks | 0 | 6 | 1 | 0 | 0 |
| data pins | 3 | 0 | 0 | 0 | 0 |

## BYTE PATCHES

| mod | id | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| creative-unlocker | operator-block-creative | 0x14006d25d | ambiguous | 0x1400fe4b0, 0x1400fe33f, 0x1400fe2e2 | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | operator-block-flag | 0x14006d266 | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | day-night-creative | 0x14006d532 | moved | 0x1403f6ec5 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | time-weather-mode | 0x14006d562 | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | time-weather-permission | 0x14006d56d | moved | 0x1403f6f06 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | visit-mirror | 0x14006d8ef | moved | 0x1403f7128 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| creative-unlocker | local-dispatch-in-test-realm | 0x14006d58f | moved | 0x1403f6f28 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | time-set-permission | 0x1400e4984 | moved | 0x14016f0c2 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| creative-unlocker | creative-inventory-gate-1 | 0x1403b7135 | ambiguous | 0x1400018e4, 0x1400018bf, 0x1400015a9 | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-2 | 0x1403b7142 | ambiguous | 0x14000128a, 0x14000127a, 0x1400011f5 | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-3 | 0x1403b714f | ambiguous | 0x1400018e4, 0x1400018bf, 0x1400015a9 | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-4 | 0x1403b715c | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-5 | 0x1403b7168 | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-6 | 0x1403b7174 | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-7 | 0x1403b7180 | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-8 | 0x1403b7189 | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-9 | 0x1403b7192 | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-10 | 0x1403b719e | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-11 | 0x1403b71aa | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-12 | 0x1403b71b3 | ambiguous | 0x1400015c6, 0x140001501, 0x1400014dc | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-13 | 0x1403b71bc | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-gate-14 | 0x1403b71c5 | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-hard-deny-1 | 0x1403b722d | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| creative-unlocker | creative-inventory-hard-deny-2 | 0x1403b7236 | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x389999 is not a candidate |
| test-realm | test-realm-owner-gate | 0x14016b790 | moved | 0x14019ffb0 | 8 normalized matches; context k-mer vote 3/10 placed it here |
| v-trigger | stub | 0x140000318 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| v-trigger | hook | 0x14006cf7c | not_found |  | no normalized match in the new image (bytes changed) |
| tp-command | stub | 0x142b8e800 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| tp-command | player-stub | 0x1428acb33 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| tp-command | player-data | 0x1427b5650 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| tp-command | hook | 0x14003fb60 | not_found |  | no normalized match in the new image (bytes changed) |
| god-mode | stub | 0x142b8e910 | cave | 0x142bec490 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142bec490 is not zero |
| god-mode | chat-hook | 0x14003fb6d | ambiguous | 0x1425be907, 0x1425bec7f, 0x1425bed73 | 8 normalized matches, no anchor disambiguated them; mod delta +0x5db80 is not a candidate |
| god-mode | damage-hook | 0x1402a2bd0 | moved | 0x140300750 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| slash-prefix | map-xdata-padding | 0x140000230 | not_found |  | no normalized match in the new image (bytes changed) |
| slash-prefix | xdata-executable | 0x14000024c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | stub | 0x142b5e640 | cave | 0x142b5e640 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b5e640 is not zero |
| slash-prefix | map-idata-padding | 0x140000280 | moved | 0x1403ce5e4 | unique normalized match (0 relocating field(s)) |
| slash-prefix | idata-executable | 0x14000029c | unchanged |  | original bytes at the recorded VA |
| slash-prefix | spawn-stub | 0x142b6525c | cave | 0x142b6525c | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b6525c is not zero |
| slash-prefix | gold-stub | 0x142b65359 | cave | 0x142b65359 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b65359 is not zero |
| slash-prefix | map-rsrc-padding | 0x1400002d0 | unchanged |  | original bytes at the recorded VA |
| slash-prefix | rsrc-executable | 0x1400002ec | unchanged |  | original bytes at the recorded VA |
| slash-prefix | worldedit-stub | 0x142b75580 | cave | 0x142b75580 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b75580 is not zero |
| slash-prefix | slash-we-replace | 0x142b8eb98 | cave | 0x142b8eb98 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b8eb98 is not zero |
| slash-prefix | slash-we-replace-hook | 0x1400416a9 | ambiguous | 0x1424b2bcd, 0x1424b89ad, 0x1424f0e41 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| slash-prefix | hub-trampoline | 0x142b8ec27 | cave | 0x142b8ec27 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b8ec27 is not zero |
| slash-prefix | clear-stub | 0x142b8eb00 | cave | 0x142b8eb00 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b8eb00 is not zero |
| slash-prefix | spawn-helper | 0x142b8ec60 | cave | 0x142b8ec60 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b8ec60 is not zero |
| slash-prefix | tick-hook | 0x1402d92b9 | ambiguous | 0x141fcf1dd, 0x141fcf57d, 0x141fcf5a8 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| slash-prefix | hook | 0x14003fb58 | not_found |  | no normalized match in the new image (bytes changed) |
| pose-motion | pose-motion-branch | 0x1403b786d | ambiguous | 0x140001067, 0x1400011db, 0x1400011ea | 8 normalized matches, no anchor disambiguated them |
| tpa-unlocker | tpa-mirror-gate | 0x1400e655e | moved | 0x14010447e | 8 normalized matches; context k-mer vote 2/10 placed it here |
| tpa-unlocker | tpa-send-helper-mirror-gate | 0x1400e6a72 | moved | 0x140104992 | 8 normalized matches; context k-mer vote 6/10 placed it here |
| tpa-unlocker | visit-helper-mirror-gate | 0x1400e6c1d | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | home-mirror-gate | 0x14006e1f7 | ambiguous | 0x1400014ec, 0x1400014d4, 0x1400014cb | 8 normalized matches, no anchor disambiguated them; mod delta +0x1df20 is not a candidate |
| tpa-unlocker | friends-panel-mirror-flag | 0x14036ddae | not_found |  | no normalized match in the new image (bytes changed) |
| tpa-unlocker | friends-panel-mirror-gate | 0x1403717cb | not_found |  | no normalized match in the new image (bytes changed) |
| chat-channels | channel-chat-send-branch | 0x140047cfd | ambiguous | 0x140123d3a, 0x140123cd3, 0x140123c3d | 8 normalized matches, no anchor disambiguated them |
| styled-chat-format | rdata-executable | 0x1400001fc | unchanged |  | original bytes at the recorded VA |
| styled-chat-format | stub | 0x14262df00 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| styled-chat-format | stub-extra | 0x14262e2f0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| styled-chat-format | hook | 0x14031e4a6 | moved | 0x14038761b | unique normalized match (0 relocating field(s)); disambiguated by string anchor |
| styled-chat-format | color-parse | 0x140b90578 | ambiguous | 0x14000128a, 0x14000127a, 0x1400011f5 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| styled-chat-format | gradient-style-hook | 0x1407f28eb | moved | 0x140ae58fb | unique normalized match with ±16-byte context |
| styled-chat-format | gradient-color-hook | 0x1404c0c78 | moved | 0x1406a9718 | 8 normalized matches; context k-mer vote 10/10 placed it here |
| styled-chat-format | gradient-selector | 0x14233b3ff | cave | 0x14233b3ff | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14233b3ff is not zero |
| styled-chat-format | gradient-code | 0x14278ed7f | cave | 0x14278ed7f | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14278ed7f is not zero |
| summon-1602 | stub | 0x14262e120 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| summon-1602 | name-table | 0x14266a3c0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| summon-1602 | hook | 0x14003fb7c | ambiguous | 0x1423fb400, 0x14245fc7f, 0x14247795c | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| back-command | stub | 0x1427b5278 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| back-command | data | 0x1427b58e0 | cave |  | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta |
| back-command | chat-hook | 0x14003fb82 | ambiguous | 0x14000105a, 0x1400010b9, 0x1400010d5 | 8 normalized matches, no anchor disambiguated them |
| chat-notice | map-reloc-padding | 0x1400002f8 | not_found |  | no normalized match in the new image (bytes changed) |
| chat-notice | reloc-executable | 0x140000314 | unchanged |  | original bytes at the recorded VA |
| chat-notice | stub | 0x142b8e794 | cave | 0x142b8e794 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b8e794 is not zero |
| chat-notice | helper | 0x14262e440 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-ret-stub | 0x14262e898 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-13 | 0x14262e830 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-14 | 0x14262e838 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-15 | 0x14262e840 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-16 | 0x14262e848 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-17 | 0x14262e850 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-18 | 0x14262e858 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-19 | 0x14262e860 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1a | 0x14262e868 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1b | 0x14262e870 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1c | 0x14262e878 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1d | 0x14262e880 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1e | 0x14262e888 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | marker-table-1f | 0x14262e890 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| chat-notice | hook | 0x140341aa1 | ambiguous | 0x141ef6ace, 0x141f3f693, 0x141f40ac9 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | data-executable | 0x1400001d4 | unchanged |  | original bytes at the recorded VA |
| hub-night-vision | bss-state-space | 0x140000258 | ambiguous | 0x14258a632, 0x14258a946, 0x14258a9ce | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | max-effect-duration | 0x1423470e0 | ambiguous | 0x140002bad, 0x140002b49, 0x1400028cd | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-night-vision | stub | 0x14233b3b8 | cave | 0x14233b3b8 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x14233b3b8 is not zero |
| hub-night-vision | hook | 0x1402d92b1 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-online-list-style | wrapper | 0x1422a3f70 | cave | 0x142596f80 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142596f80 is not zero |
| hub-online-list-style | call-hook | 0x1400ae255 | moved | 0x1400b91a1 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| hub-online-list-style | main-color | 0x1407f27d4 | moved | 0x140ae57e4 | unique normalized match (0 relocating field(s)) |
| hub-online-list-style | shadow-color | 0x1407f2849 | moved | 0x140ae5859 | unique normalized match with ±16-byte context |
| hub-online-list-style | color-globals | 0x14233b3b0 | moved | 0x14262e3c0 | zero-fill cave placed by the mod delta +0x2f3010 (not byte-matched) |
| hub-potlings | stub | 0x1428ace38 | cave | 0x1428ace38 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x1428ace38 is not zero |
| hub-potlings | marker-11 | 0x14262e820 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-potlings | marker-12 | 0x14262e828 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-signs | hall-signs-realm | 0x1415b0866 | moved | 0x140926376 | 8 normalized matches; context k-mer vote 10/10 placed it here |
| hub-signs | hall-signs-request | 0x1415b086e | moved | 0x14092637e | 8 normalized matches; context k-mer vote 10/10 placed it here |
| hub-snowman | marker-10 | 0x14262e818 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-gate | 0x14262e8a0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-handler | 0x14262e500 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | immune-stub | 0x14262e5d0 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-immune | 0x14031b44e | moved | 0x140384e62 | 8 normalized matches; context k-mer vote 2/10 placed it here |
| hub-snowman | rightclick-stub | 0x14262e4a6 | unchanged |  | zero-fill cave: still mapped and still zero (weak: bytes carry no identity) |
| hub-snowman | snowman-rightclick-nop | 0x14031c544 | ambiguous | 0x14000117b, 0x14000116c, 0x140001160 | 8 normalized matches, no anchor disambiguated them; mod delta +0x0 is not a candidate |
| hub-speed | map-tls-padding | 0x1400002a8 | unchanged |  | original bytes at the recorded VA |
| hub-speed | tls-executable | 0x1400002c4 | unchanged |  | original bytes at the recorded VA |
| hub-speed | stub | 0x142b66010 | cave | 0x142b66010 | zero-fill cave is no longer free at the recorded VA; cannot be byte-matched - use the mod delta; the shifted address 0x142b66010 is not zero |
| hub-speed | chat-hook | 0x14003fb72 | not_found |  | no normalized match in the new image (bytes changed) |
| hub-speed | stat-hook | 0x1402d92a9 | not_found |  | no normalized match in the new image (bytes changed) |

## NATIVE HOOKS

| mod | id | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| hub-potlings | hub_potlings.immune | 0x140ce211f | ambiguous | 0x142339d6b, 0x1422f9b20, 0x1415dc457 | 7 normalized matches, no anchor disambiguated them |
| hub-preview | hub_preview.section_count | 0x1401976d2 | moved | 0x1401e0982 | 8 normalized matches; context k-mer vote 5/10 placed it here |
| hub-preview | hub_preview.section_draw | 0x140197a73 | moved | 0x1401e0d13 | 8 normalized matches; context k-mer vote 4/10 placed it here |
| hub-preview | hub_preview.section_block | 0x140197acb | moved | 0x1401e0d6b | 8 normalized matches; context k-mer vote 6/10 placed it here |
| hub-preview | hub_preview.section_fog_near | 0x14019834d | moved | 0x1401e161d | 8 normalized matches; context k-mer vote 10/10 placed it here |
| hub-preview | hub_preview.section_fog_far | 0x14019840c | moved | 0x1401e16dc | 8 normalized matches; context k-mer vote 7/10 placed it here |
| hub-snowman | hub_snowman.immune | 0x14031b44e | moved | 0x140384e62 | 8 normalized matches; context k-mer vote 2/10 placed it here |

## DATA PINS

| mod | pin | old VA | status | new VA candidate | evidence |
|---|---|---:|---|---|---|
| chat_notice | EXT_MARKER_TABLE | 0x14262e818 | unchanged |  | same bytes at the recorded VA (cave: weak identity) |
| chat_notice | EXT_MARKER_RET | 0x14262e898 | unchanged |  | same bytes at the recorded VA (cave: weak identity) |
| hub_snowman | HALL_GATE | 0x14262e8a0 | unchanged |  | same bytes at the recorded VA (cave: weak identity) |

The three data pins are zero-run caves: "still zero at the same VA" is not proof
the block is still free for the same purpose. Re-find the 128-byte table block
by zero run before porting chat_notice/hub_snowman.

## Protocol diff (1602 -> 2001)

- Message/field name pool: `0x14237d8a0` (2361 chars) -> `0x142e56420`
  (3069 chars). It is one flattened printable run (names are concatenated with
  no separators), so alignment segments are evidence, not exact boundaries.
- `hello` build number: `2026121602` at `0x142507654` and `0x1427109f6` (1602)
  -> `2026122001` at `0x142eb33f6` and `0x142f3e0e9` (2001).
- Documented 1602 vocabulary: 238 of 411 names from
  `docs/protocol/PROTOCOL.md` are still found in the 2001 pool. Names reported
  gone from the pool: `data`, `open_book`, `pages`, `publish_painting`,
  `send_bottle`, `site`, `title`; names that appeared: `home`, `revision`,
  `state`, `world`. (`open_book`, `publish_painting` and `send_bottle` are also
  absent from the whole 2001 image as snake_case strings, while the panic
  messages still name `ClientMessage::OpenBook`, `PublishPainting` and
  `SendBottle` - do not treat that as frame removal until the serializer is
  re-enumerated.)
- Pool alignment inserts (new in 2001): `operator_realm`, `key`, `get_market`,
  `gallery`, `pantry_stock`, `fair_clay`, `revision`, `state`, `put_work`,
  `local`, `fetch_work`, `work`, `open_work`, `create...`,
  `_traveler`, `send_work`, `publish_work`, `fetch_painting`, `fetch_book`,
  `tower_book`, `fetch_letter`, `reset_profile_scoped`, `checkpoint`,
  `get_homes`, `switch_home`, `world`, `make_home`, `mailbox`, `view`, `motion`,
  `token`, `op_teleport_player`, `op_give`, `op_new_dimension`, `op_samples`,
  `op_heal`, `op_clear`, `op_where`, `op_summon`, `op_inv`, `op_inv_set`,
  `op_inv_show`, `operator`, `slots`, `player_lead`, `following`, `portal_shot`,
  `entity`, `hostile`, `fish_cast`, `habitat`, `bait`, `fish_hook`, `fish_reel`,
  `trace`, `take_built_picture`, `projectile`, `edit_built_prop`, `built`,
  `break_realm_prop`, `broken`, `hitch_creature`, `dungeon_floor`, `fan`.
- Alignment deletes include `request`, `height`, `item`, `index`, `total`,
  `data`, `count`, `maker`, `reverse`, `coins` - most reappear elsewhere in the
  new pool (reordering), so only whole-image absence is strong evidence.
- String inventory: 35,857 strings common, 4,574 only in 1602, 73,664 only in
  2001 (most are new shader/source text; the exe grew 8.4 MB).

Both servers' wire handling must be diffed against this before updating
`docs/protocol/PROTOCOL.md`.

## Pinned-artifact inventory

| file | kind | how it is regenerated / re-derived |
|---|---|---|
| `mods/clientside/src/launcher.py` (`BUILD`, `DEFAULT_GAME`, installed root) | tool default | set the new build number and installed exe/assets path after porting |
| `mods/clientside/src/*.py` (`SOURCE_SHA256`, `HOOK`, `STUB_ADDRESS`, table/cave VAs, original bytes) | byte patch / cave | `_re.build_drift` rows per patch; port agent re-derives from the new pseudocode |
| `mods/clientside/src/*.py` stubs (`make_stub`, branches inside stubs) | cave + code | re-find a zero run, then fix internal addresses; dry-run verifies |
| `mods/clientside/src/native_mods.py` (thunk/call helpers) | native contract | address-independent; no pin, only the manifests change |
| `mods/native/pebble_native/src/trampoline.rs` | native contract | address-independent; re-check struct offsets read by handlers |
| `mods/native/pebble_native/manifest/*.json` | native hook manifest | none in pebble-re today; regenerate entries from the drift report if added |
| znw `mods/chat_notice/chat_notice_1602.py` (`EXT_MARKER_TABLE` `0x14262E818`, `EXT_MARKER_RET` `0x14262E898`) | data cave | re-find the zero block; drift lists it as a weak unchanged cave |
| znw `mods/hub_snowman/hub_snowman_1602.py` (`SNOWMAN_GATE` `0x14262E8A0`, handler/stub VAs) | cave + byte patch | same zero-run re-find |
| znw `mods/hub_potlings/hub_potlings_1602.py` (`stub`, marker slots 0x11/0x12) | cave | zero-run re-find |
| znw `mods/hub_preview/native/manifest.json` (5 hooks) | native hook manifest | port `hook_va`, `original`, `resume_va`; keep ids/exports |
| znw `mods/hub_snowman/native/manifest.json` (immune hook) | native hook manifest | port hook site and original call bytes |
| znw `mods/hub_potlings/native/manifest.json` (immune hook, `0x140CE211F`) | native hook manifest | port; currently ambiguous in drift |
| znw `mods/*_1602.py` (hub_signs, hub_speed, hub_online_list_style, hub_night_vision) | byte patch / cave | drift rows + port |
| `_re/rust_source_map.json` + `_re/bn_name_from_map.py` | derived data / tool | regenerate from the new panic strings (`rust_panic_map.py`, `rust_module_map.py`); kept for now because tools/tests still consume it |
| `docs/tooling/OFFSETS.md` | doc / address map | re-derive anchors for the new build |
| `docs/mods/PATCHES.md`, `docs/mods/MOD_COMMANDS.md` | doc | update after the port |
| `docs/tooling/INGAME_VERIFICATION.md`, `AGENTS.md` | doc pin | update exe path/SHA/build after the port |
| `_re/decode_pbw.py`, `_re/decode_progress.py` + wire schema docs | derived schema | diff against the new pool/serializer and update |
| `_re/server.py`, `_re/proxy.py`, `_re/local_auth.py`, znw wire handling | runtime protocol | diff message/field names, then update both servers |
| `mods/znw/mods/hub_preview/native/hub_preview_cells.bin` | derived data | baked from the SERVER's Hall cells, not from `Pebble.exe` - a client update does not invalidate it |
| `_re/ghidra_proj` | derived database | holds `C:/Users/User/Desktop/EXPERIMENTS/PEBBLE/Pebble/Pebble.exe`, i.e. build 2026121206 (repo-root exe, SHA `7749e10c...`) - NOT the 1602 database; stale but left in place |
| `_re/captures` | ground truth | official-server protocol captures - never delete |

## Decompilation removal

`_re/decompiled/` (264 tracked files: 260 `.c`, 3 `.rs`, generated
`rust/INDEX.md`) was removed. Every file is decompiler output: 250 HLIL files
with the Binary Ninja banner, 4 files headed by a `Pebble-<build>` temp path,
1 by the repo-root exe, and the generated index. No hand-written notes were
found. The per-build tree is regenerated with
`docs/tooling/UPDATING.md`; `_re/rust_decompile_modules.py check` now prints
"not generated for this build" instead of failing.

## Addendum: no-splash (after `origin/main` moved to 2904288)

`origin/main` moved to `2904288` ("mods: add no-splash to hide the native
startup window") after the main report was generated. Re-running the same
command on the merged plan now that the no-splash mod is a built-in:

- plan: 20 mods, 121 byte patches, 7 native hooks, 3 data pins
- summary: `unchanged=39 moved=26 ambiguous=33 not_found=12 cave=21`
- the only new row: `no-splash/hide-splash-window` at `0x140600d86` -
  `not_found` (no normalized match in the 2001 image; the bytes changed).

All other rows are unchanged from `build-2001-drift.md` because the plan image
is still the 1602 exe, so adding a mod does not move another mod's patches.
The no-splash mod must be re-derived against 2001 like every other 1602 pin
before it can be part of a 2001 plan.
