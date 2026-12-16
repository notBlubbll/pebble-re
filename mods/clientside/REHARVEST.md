# Re-harvesting offsets after a client update

Every patcher in this folder is pinned to build 2026121207 and image-base VAs.
After an update, re-derive all patch sites, section caves, client-field offsets
and documented string tables with:

```powershell
python _re/harvest_offsets.py --exe "$env:APPDATA\Pebble\updates\<build>\Pebble\Pebble.exe" `
    --json _re/harvested_<build>.json
```

The report marks every anchor `OK`, `CHANGED` or `ERROR`; see
[`docs/OFFSETS.md`](../../docs/OFFSETS.md) for how each offset was originally
derived, the mod-constant mapping, and the update checklist.

Remember to update `SOURCE_SHA256` in the patchers (including
`full_illumination_1207.py`), the section-cave constants, any field offsets
embedded in stub byte arrays, and `target_build` in `build_pbmod.py`. The
launcher loads the Python mod definitions directly, so no `.pbmod` rebuild is
required; if you also export optional packages, write them to a fresh output
directory (`build_pbmod.py` refuses to overwrite existing `.pbmod` files).
`python _re/harvest_offsets.py --verify-1207` checks the current reference
build, and `mods\launch.cmd --dry-run` verifies the live installed build.
