# Pebble texture packs

## PebbletoMCTexturePack

User-supplied Minecraft-style Pebble asset pack, tracked here as
`PebbletoMCTexturePack.zip` (SHA-256
`a4ffbdbba2d82d58ad952faa65e3e1c41539a26ed158cb3710f611f43226c848`).

Source: <https://www.mediafire.com/file/y5kkx3dccbhmsjq/PebbletoMCTexturePack.zip/file>

The archive is a Pebble asset tree (`assets/textures/...`, `assets/models/...`,
`assets/fonts/...`, `assets/sounds/...`) meant to be merged over Pebble's
installed `assets` folder. It is not a Minecraft resource pack and is not read
from `assets/packs/local/`.

### Apply / restore

```powershell
python _re/apply_texturepack.py
```

This merges the tracked zip into the newest installed
`%APPDATA%\Pebble\updates\<build>\Pebble\assets`, replacing matching files and
adding the pack's extra files. Before writing, the original versions of every
replaced file are saved to
`_re/minecraft-source/pebble-assets-before-texturepack.zip` (gitignored).

```powershell
python _re/apply_texturepack.py --restore
```

restores the replaced files and removes files that the pack added.

Pebble loads assets at startup, so restart the client after applying or
restoring. The applied files live in the installed game directory and will be
replaced again if the updater reinstalls that build.
