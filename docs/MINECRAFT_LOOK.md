# Minecraft-style textures for Pebble

This is a private, reversible **asset override**, not a Minecraft resource pack
that Pebble can load directly. Pebble's `assets/packs/README.md` describes
support for selected external models and effects, not arbitrary block textures.
The converter instead maps Minecraft Java textures to Pebble filenames, splits
animated water, lava and magma into 16×16 frames, and bakes representative
plains-biome tint into grass, leaves and water. It preserves all unmatched
Pebble assets, models, audio and settings in a separate copy.

No Minecraft or Pebble assets are shipped in this repository. Mojang's
[usage guidelines](https://www.minecraft.net/en-us/usage-guidelines) say not to
redistribute game files; the generated textures and copied Pebble assets must
remain private. The CurseForge default-template pack is another source of vanilla
assets, not evidence that redistributing those assets for Pebble is permitted.

## Prepare the private copy

From the repository root on Windows, install Python and Pillow, then run:

```powershell
python -m pip install Pillow
python _re/fetch_minecraft_client.py --version 26.3 --output _re/minecraft-source/client-26.3.jar
python _re/build_minecraft_look.py `
  --source-assets "$env:APPDATA\Pebble\updates\2026121207\Pebble\assets" `
  --minecraft-jar _re/minecraft-source/client-26.3.jar `
  --output _re/minecraft-assets
```

The example above uses the 1207 update path; for the current 2026121602
install, point `--source-assets` at its installed `assets` directory (for
example `$env:LOCALAPPDATA\Programs\Pebble\assets`).

The downloader fetches the client from Mojang and verifies it using Mojang's
published metadata, size and SHA-1; it never executes the JAR. You may instead
supply a suitable resource-pack ZIP with `assets/minecraft/textures/block` and
`item` at its root. The converter requires 16×16 textures or 16-wide animation
strips, refuses existing or overlapping output directories, and does not modify
the source. A failed copy may leave an incomplete new output; inspect it before
choosing a new output directory. The source download and generated copy are
gitignored and contain copyrighted or private files. Use a similarly private
location if choosing different paths.

Use the asset directory from the same Pebble build as your executable. The
1207 build and Minecraft 26.3 converted 324 block files and 61 item files;
those include animation frames and repeated connected-glass variants. The
current build is **2026121602**: `Pebble.exe` is 45,645,824 bytes with image
base `0x140000000` and SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`. Its
installed `assets` tree (2,774 files) has 1,270 textures (672 blocks, 347 fx,
166 items, 47 ui, 38 gear), 297 models (296 `.bbmodel`), 932 sounds, 51 music
tracks, 199 paintings, 5 packs, 5 fishing assets, 11 fonts and 1 lab audio file.
The exact block/item conversion counts for 1602 are UNKNOWN until the converter
is rerun against that tree; the 1207 figures above are historical. Many
Pebble-specific blocks, models, UI elements, effects and sounds retain their
original appearance. This is not a full Minecraft conversion.

Relative to the documented 1207 baseline, 1602 adds item ids 650-749 (100 new
items, such as magnetic/steel machinery, a conveyor belt and fishing gear) and
changes the 159-entry model-key table (seven added keys: `horse`, `deer`,
`crusher`, `copper_pipe`, `stone_furnace`, `held_fishing_rod`,
`fishing_bobber`; nine absent keys such as `firefly`, `candle`, `keg` and
`wreath`). New block tokens include `conveyor`, `magnet`, `assembly_table`,
`steam_battery`, `pressure_plate`, `magnetic_fuse`, `gold_block`,
`copper_pipe`, `copper_operator` and `crusher`, with `jelly_red` and
`jelly_green` renamed. New creatures include `horse`, `deer` and `dwarf`
(the latter has no `dwarf.bbmodel`); `mawkin`, `paintling`, `kin` and
`snowfolk` are present in the binary but whether they are new is UNKNOWN. The
1207 summon completion table is gone in 1602, so the new spawn-name set is
UNKNOWN.

## Tracked Pebble-to-MC pack

The user-supplied `PebbletoMCTexturePack.zip` is tracked under
`texturepacks/` and can be merged directly over the installed Pebble assets
(including fonts, models, UI and sounds) with `python _re/apply_texturepack.py`;
see `texturepacks/README.md`. Restart Pebble after applying or restoring. Caveat:
this pack is a partial, 1207-era sample rather than a complete snapshot - it has
1,400 files against 2,774 installed for 1602 (only 24 sounds and 71 models) - so
it cannot be used to prove that an asset was removed from the current build.

## Start, or go back

The launcher sets `PEBBLE_ASSETS` for the new process only and leaves the
installed files untouched. It inherits the usual server configuration and uses
your normal Pebble profile, which may be modified by gameplay. Back it up first.
The launcher refuses to start if another `Pebble` client is already running;
close that client normally yourself, then run:

```powershell
powershell -ExecutionPolicy Bypass -File _re/start_minecraft_look.ps1
```

Optional `-GameExe` and `-AssetDir` choose another executable or generated asset
tree. To go back to normal, launch Pebble normally without this launcher and
without a `PEBBLE_ASSETS` override. No client or service is automatically stopped
or restarted by installation. The override and its appearance have **not yet
been verified in a live client**, and your profile isolation is not guaranteed.

Synthetic, asset-free checks:

```powershell
python -m unittest _re.test_minecraft_look _re.test_fetch_minecraft_client
```
