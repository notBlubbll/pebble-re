# Archived clientside mods

Mods in this folder are kept available for opt-in use but are **not** part of
the default mod roster (`build_pbmod.default_mods`). The normal launch does not
apply them.

| mod | version | patches | status |
|---|---|---:|---|
| `full-illumination` | 0.1.0 | 1 | archived; fullbright/Hall illumination disabled by default |

## Opt in

```powershell
# list / launch with archived mods appended to the default roster
mods\launch.cmd --list --archived
mods\launch.cmd --launch --local --archived

# export default + archived .pbmod packages
python -m mods.clientside.src.build_pbmod --archived --out D:\tmp\pbmods
```

The archived `full-illumination` patch targets the embedded Hall terrain WGSL
`curve` at `0x1425F6FAB` (same 161-byte in-place replacement). See
[`../PATCHES.md`](../PATCHES.md#archived-full-illumination---hall-only-terrain-illumination).
