# Updating the client mods to a new Pebble build

Everything clientside in pebble-re (and the extra mods in znw_pb-server) is
pinned to one exact `Pebble.exe` build: byte-patch addresses and their original
bytes, native hook manifests (`hook_va` / `original` / `resume_va`), cave and
data addresses, the Rust source map and the per-module pseudocode. A new build
invalidates all of it. This runbook is the order to re-derive it in.

The 1602 build is the last fully pinned one; build 2001 is the worked example
at the end. Nothing here launches the game until the verification ladder says
so.

## 0. Pins you will be touching

| pin | where |
|---|---|
| build number, installed exe path | `mods/clientside/src/launcher.py` (`BUILD`, `DEFAULT_GAME`) |
| exe SHA-256 per mod | `SOURCE_SHA256` in `mods/clientside/src/*.py` |
| patch VAs, original bytes, caves/stubs | `mods/clientside/src/*.py` (`HOOK`, `STUB_ADDRESS`, ...) |
| native hook sites | `mods/native/pebble_native/manifest/*.json` and znw `mods/<mod>/native/manifest.json` |
| marker table / shared ret / Hall gate | znw `mods/chat_notice`, `mods/hub_snowman` (`0x14262E818`, `0x14262E898`, `0x14262E8A0` in 1602) |
| Rust module map | `_re/rust_source_map.json`, consumed by `_re/bn_name_from_map.py` |
| pseudocode | `_re/decompiled/rust/` (regenerated, not checked in) |
| address docs | `docs/tooling/OFFSETS.md`, `docs/mods/PATCHES.md`, `docs/mods/MOD_COMMANDS.md` |
| verification notes | `docs/tooling/INGAME_VERIFICATION.md`, `AGENTS.md` |

## 1. Obtain and record the build

The client self-updates into `%APPDATA%\Pebble\updates\<build>\Pebble\`
(`Pebble.exe`, `assets\`, `README.txt`, `portable.txt`). Official release
packages are also distributed as `Pebble-Windows-x64.zip` (and older
`updates.7z` archives); keep the archive untouched and extract a working copy.

Keep one directory per build outside the repo, e.g.
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-<build>\Pebble\`, and record
the identity before touching anything:

```powershell
Get-FileHash .\Pebble.exe -Algorithm SHA256
(Get-Item .\Pebble.exe).Length
python -c "import pefile; pe=pefile.PE(r'.\Pebble.exe', fast_load=True); print(pe.FILE_HEADER.TimeDateStamp, hex(pe.OPTIONAL_HEADER.ImageBase))"
(Get-ChildItem .\assets -Recurse -File).Count
```

Write the SHA, size, PE timestamp and image base into `docs/tooling/OFFSETS.md`
and into each mod's `SOURCE_SHA256` only when that mod is actually ported.

## 2. Run the drift tool first

`_re/build_drift.py` loads the merged patch plan exactly as the launcher
`--dry-run` does (built-in mods + znw extra mods through
`mods/clientside/src/build_pbmod.py` and `native_mods.py`) from the **pinned
build**, then classifies every patch, native hook and named data pin against
the new image:

```powershell
$env:PEBBLE_EXTRA_MODS = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'
python -m _re.build_drift 'C:\...\Pebble-2001\Pebble\Pebble.exe' --json drift.json --md drift.md
```

- `unchanged` - the original bytes are still at the recorded VA.
- `moved` - exactly one normalized match in the new image, with the candidate
  VA. `rel32`/`rel8` targets, rip-relative displacements and 64-bit immediates
  are normalized, and a ±16-byte context (plus surviving k-mer votes, string
  anchors and the mod's own delta) disambiguates.
- `ambiguous` - several normalized matches and no anchor picked one. The
  candidates are listed; a port agent has to decide with the pseudocode.
- `not_found` - the bytes changed. Re-derive from the new function.
- `cave` - a zero-fill cave that cannot be byte-matched; the mod delta is the
  only placement evidence. Re-find it manually.

The tool also prints the exe identity, the message-name pool diff and the
string-inventory delta. It never writes to the executables.

The launcher dry-run itself is only meaningful once a build is pinned: it
aborts while *building* the plan on a different build (the mod builders read
the PE they patch) or at the `target_sha256` check. Record that result, but use
the drift tool for per-patch status.

## 3. Relocate byte patches

Per mod, in this order:

1. Find the function in the new pseudocode (step 5) or Binary Ninja.
2. Update `HOOK` / stub / cave addresses and every literal VA the mod encodes
   (`STUB_ADDRESS`, table addresses, branch targets inside stubs).
3. Recompute the `original` bytes from the pristine new exe - never copy the
   old originals.
4. Keep the stub layout stable where possible; internal `rel32` fields are
   patched by the mod's own builder, so only the addresses it hardcodes move.
5. Update `SOURCE_SHA256` last, after the patch verifies.

Re-run `python -m _re.build_drift <new exe>` after each mod family and drive
`not_found` / `ambiguous` down. `unchanged` rows need no edit.

## 4. Relocate native hooks

Native hooks are the same problem with a different container: each manifest
entry has `hook_va`, `original`, `resume_va` (normally `hook_va + 5`) and a
`trampoline_export` name that must exist in the Rust DLL.

- Update hook site and original bytes from the new exe; keep the entry's `id`.
- `resume_va` must point right after the overwritten call.
- The Rust handler may read hardcoded offsets from the client struct; those are
  *not* in the manifest. Check the mod's `src/mods/<mod>.rs` for pinned offsets
  and re-derive them from the new struct layout.
- The trampoline contract (5-byte call -> thunk -> trampoline, stack alignment)
  does not depend on the build; see `docs/tooling/NATIVE_MODS.md`.

## 5. Re-find caves

A cave is free space that the patch overwrites. Rules:

- The image maps a section's last page even past `VirtualSize`; the bytes
  between `SizeOfRawData`/`VirtualSize` and the page boundary are zero and
  usable in memory mode (`pbmod._patch_offset` handles the mapped tail).
- Section padding (`.xdata`, `.idata`, `.rsrc`, `.reloc` tails) must still be
  all zero in the new exe and large enough for the stub. `build_pbmod` asserts
  this; a new build may grow the section and shrink the padding.
- Prefer the same section and the same relative position. Verify with
  `python -m _re.build_drift` (`cave` rows) and by re-checking that the run is
  zero at the chosen VA.
- Never move a cave into another mod's cave. The launcher rejects overlaps.

## 6. Regenerate the Rust source map and pseudocode

```powershell
# 1. rebuild the panic/source map for the new exe (see RUST_SOURCE_MAP.md)
python _re\rust_panic_map.py --exe <new exe>          # writes the panic anchors
python _re\rust_module_map.py                          # function VA -> source file
python _re\bn_name_from_map.py --db <new>.bndb         # apply names in Binary Ninja

# 2. dump per-module HLIL (needs a running bn_server on the new exe)
python _re\rust_decompile_modules.py plan --all
python _re\rust_decompile_modules.py dump --modules src/world.rs,src/dims.rs
python _re\rust_decompile_modules.py check             # "not generated" until dumped
python _re\angr_tool.py rust-decompile --exe <new exe> --addr 0x...   # Oxidizer cross-check
```

The module mapping (`module_filename`) is the recipe and stays; only its
function addresses change. Delete the old `_re/decompiled/` cache before a new
build (it is keyed by VA) so stale HLIL cannot be reused.

## 7. Diff the wire protocol

The client's message/field name pool is a flattened printable run in `.rdata`
(1602: `0x14237d8a0`, 2361 chars; 2001: `0x142e56420`, 3069 chars). The drift
report shows the aligned insert/delete segments, the `hello` build string and
the string-inventory delta.

- `hello` build: 1602 sends `"build":2026121602`; 2001 sends `2026122001`
  (string sites `0x142507654` / `0x1427109f6` in 1602, `0x142eb33f6` /
  `0x142f3e0e9` in 2001).
- Names new in the 2001 pool include `operator_realm`, `key`, `get_market`,
  `gallery`, `pantry_stock`, `fair_clay`, `revision`, `state`, `put_work`,
  `fetch_work`, `reset_profile_scoped`, `checkpoint`, `get_homes`,
  `switch_home`, `world`, `make_home`, `mailbox`, `view`, `motion`, `token`,
  `op_teleport_player`, `op_give`, `op_new_dimension`, `op_samples`,
  `op_heal`, `op_clear`, `op_where`, `op_summon`, `op_inv`, `op_inv_set`,
  `op_inv_show`, `operator`, `slots`, `player_lead`, `following`, `portal_shot`,
  `entity`, `hostile`, `fish_cast`, `habitat`, `bait`, `fish_hook`, `fish_reel`,
  `trace`, `take_built_picture`, `projectile`, `edit_built_prop`, `built`,
  `break_realm_prop`, `broken`, `hitch_creature`, `dungeon_floor`, `fan`.
- `open_book`, `publish_painting` and `send_bottle` are gone from the 2001
  image as snake_case strings while the panic messages still name
  `ClientMessage::OpenBook` / `PublishPainting` / `SendBottle` - treat that as
  a name-storage change, not proof that the frames were removed, until the
  serializer is re-enumerated.

Then update both servers' wire handling (`znw_pb-server` and pebble-re's
`_re/server.py` / `_re/proxy.py` / `_re/local_auth.py`), `docs/protocol/PROTOCOL.md`
and `docs/protocol/FORMATS.md`. `_re/captures/` is official-server ground truth
and must never be deleted.

## 8. Update the docs

- `docs/tooling/OFFSETS.md` - anchor reference for the new build.
- `docs/mods/PATCHES.md`, `docs/mods/MOD_COMMANDS.md` - patch and command lists.
- `README.md` - the build notes section.
- `docs/src/<module>/...` - anything whose address or count changed.
- `AGENTS.md` - the pinned exe path/SHA if it changed.

## 9. Verification ladder

Only after the drift report is clean enough to port:

1. `python -m mods.clientside.src.launcher --dry-run --game <new exe>` ->
   `Verified N patches from M mod(s)`. Every patch must verify; the drift tool
   should show no `not_found` for that mod family.
2. Three launches to the main menu (patched, no gameplay).
3. `verify_ingame` runs (see `docs/tooling/INGAME_VERIFICATION.md`).
4. The user in game - the final gate for anything the scripts cannot see.

Do not skip 1; a bad `original` byte is caught there, not in game.

## 10. Worked example - build 2001

- exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe`,
  54,460,928 bytes, SHA-256
  `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
  PE timestamp 2026-12-20 21:16:46 UTC, image base `0x140000000` (51.9 MiB,
  +8.4 MB over 1602).
- 2001 assets: 3261 files under the same `Pebble\assets\` layout.
- drift over the merged plan (20 mods, 121 byte patches, 7 native hooks,
  3 data pins): `unchanged=39 moved=26 ambiguous=33 not_found=12 cave=21`.
  `no-splash/hide-splash-window` (`0x140600d86`) is the one new `not_found`
  after the no-splash mod landed on main.
- native hooks: `hub_preview` 5 moved, `hub_snowman` 1 moved, `hub_potlings`
  1 ambiguous.
- data pins: the three 1602 VAs are still zero at the same address, but that is
  weak evidence for a cave - re-find the 128-byte block before claiming it.
- launcher dry-run against 2001 aborts while building the plan
  (`ValueError: slash-prefix stub does not fit .xdata padding`), so it verifies
  0 patches until the mods are ported. That is expected: `--dry-run` builds
  stubs from the exe it is given.
- protocol: pool `0x14237d8a0` -> `0x142e56420`; `hello` build
  `2026121602` -> `2026122001`; string inventory 35,857 common, 4,574 only in
  1602, 73,664 only in 2001.

Port agents are assigned per mod family from the drift report. Do not port a
mod and change a launcher default in the same change.
