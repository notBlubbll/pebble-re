# 2301 port: pins, caves and client field offsets

- 2301 exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2301\Pebble\Pebble.exe`,
  SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
  54,808,064 bytes, ImageBase 0x140000000.
- Drift summary (2103 plan vs 2301): `unchanged=15 moved=65 ambiguous=12 not_found=11 cave=70`
  (173 rows: 150 byte patches, 20 native hook sites, 3 data pins).
- Pin resolutions (`docs/builds/2301/pins.md`): **96 rows resolved directly**
  (15 unchanged, 65 moved, 16 ambiguous/not-found re-derived by hand), **46 cave
  rows placed** (family mapping + the helper re-split), **0 still open**. The 20
  native hook sites are the native agent's scope; the same sites appear here as
  byte patches.
- Ported roster: every default mod and every znw Python mod has a 2301 table
  except `v-trigger` (skipped on 2103 too).
- Cave map (`docs/builds/2301/caves.md`): 23 families runtime-verified in the
  2301 live audit (2026-12-23, one vanilla client through sign-in, Home and
  `.hub`), 0 proposed.  `rdata_god_stub` (0x142E68755) was NOT free - a DIR64
  relocation at 0x142E68750 covers its first bytes - so god-mode's stub moved
  to `text_padding + 0x380` (0x142626CD0, inside the audited text_padding
  range) as a memory-mode patch.  Audit report:
  `docs/builds/2301/cave-audit.md`.
- Client fields: see `docs/tooling/OFFSETS.md` "Client field shifts
  (2103 -> 2301)". The struct grew and its blocks moved by different amounts
  (+0x1B8 player block, +0x4810 mirror block, +0x4908 creative block, +0x4938
  chat/permission block, +0x4840 mob-ish block, +0x4260 world Vec block,
  +0x228 actor block); every value is proven at its own instruction.

## Verification

- 2301 dry-run: `Verified 153 patches from 19 mod(s), skipped 1` (v-trigger);
  with `--native-mods all` `Verified 148 patches from 19 mod(s), skipped 1`.
- 2301 cave line: `caves 2301: 23 runtime-verified, 0 proposed` (the live audit
  of 2026-12-23, `docs/builds/2301/cave-audit.md`).
- 2103 dry-run: `Verified 122 patches from 19 mod(s), skipped 1`;
  `caves 2103: 23 runtime-verified, 0 proposed`.
- Unit tests of the touched mods: 248 tests OK (skipped 7) across
  `_re.test_builds`, `test_god_mode_1207`, `test_back_command_1207`,
  `test_styled_chat_1207`, `test_slash_prefix_1207`,
  `test_clientside_unlock_1207`, `test_tp_bridge_1207`, `test_tp_player_1207`,
  `test_summon_1602`, `test_no_splash`; the znw suites (chat_notice 20,
  hub_potlings 26, hub_snowman 89) were run by the hub-mod port.  After the
  god-stub move the subset `test_builds + test_god_mode_1207 +
  test_slash_prefix_1207 + test_back_command_1207` is 170 tests OK.

## Cave audit (to run)

```powershell
& 'C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe' _re\cave_audit.py `
    --build 2301 --pid <pid> --saves <throwaway saves root> `
    --interval 0.5 --out docs\builds\2301\cave-audit.md
```

Start it right after launching one vanilla 2301 client (launch lock held), keep
it running through sign-in, Home and the Hub, then Ctrl-C. Only families that
read `zero` at every sample may be added to `caves.RUNTIME_VERIFIED`.
