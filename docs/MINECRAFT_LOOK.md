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
current 1207 build and Minecraft 26.3 convert 324 block files and 61 item files;
those include animation frames and repeated connected-glass variants. Many
Pebble-specific blocks, models, UI elements, effects and sounds retain their
original appearance. This is not a full Minecraft conversion.

## Tracked Pebble-to-MC pack

The user-supplied `PebbletoMCTexturePack.zip` is tracked under
`texturepacks/` and can be merged directly over the installed Pebble assets
(including fonts, models, UI and sounds) with `python _re/apply_texturepack.py`;
see `texturepacks/README.md`. Restart Pebble after applying or restoring.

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
