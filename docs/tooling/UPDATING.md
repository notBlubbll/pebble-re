# Updating the client mods to a new Pebble build

Everything clientside in pebble-re (and the extra mods in znw_pb-server) is
pinned to one exact `Pebble.exe` build: byte-patch addresses and their original
bytes, native hook manifests (`hook_va` / `original` / `resume_va`), cave and
data addresses, the Rust source map and the per-module pseudocode. A new build
invalidates all of it. This runbook is the order to re-derive it in.

The **current build is 2801** (`2026122801`) since 2026-12-31 - the updater copy
`%APPDATA%\Pebble\updates\2026122801\Pebble\Pebble.exe` or the working copy
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`,
SHA-256 `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`, 64,183,808 bytes -
and every port targets it (`docs/builds/2801/verification.md`).
**2301** (`2026122301`, SHA-256 `ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9`,
the installed launcher copy `%LOCALAPPDATA%\Programs\Pebble\Pebble.exe`) is the
**previous** build and stays fully ported (`--build 2301`), **2103** (`2026122103`, SHA-256 `3781888abfc968a89b1eeaa43f3a27d2b63b80897593bba526ce0ab693fadada`)
the one before it and **2001** (`2026122001`, SHA-256
`25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`) the one before
that; 1602 is the base: their tables stay in the code
because each mod's own constants are the 1602 base table, and `--build 2301` / `--build 2103` / `--build 2001` / `--build 1602` still run the old sets for tests
(a non-default build with `--local` needs an explicit `--saves`). The 2001 port
remains the worked example at the end; the 2103 and 2301 ports followed it and
their per-mod evidence lives in `docs/builds/2103/`, `docs/builds/2301/` and
`.opencode-findings/2103/`. Nothing here
launches the game until the verification ladder says so.

**2801 (2026-12-31):** the whole ladder passed on it - dry run in three modes
(`131 patches / 49 hooks` with every native mod, `138 / 15` on a plain launch,
`162` with `--no-native`), the runtime cave audit (23 of 23 families zero), six
menu launches with no dump and `verify_ingame --build 2801` with the default
flags and with `--native-mods all` - and `DEFAULT_ID` is **2801**. The live
runs found one defect a table-level check cannot see: a stub that carried the
2301 stack-frame slots into 2801 dropped every dot command (and crashed the
client); `_re/test_build_2801.py` and the per-build tables now encode the
frame and register changes (`docs/builds/2801/verification.md`). Per-build
material: the verification record
[`docs/builds/2801/verification.md`](../builds/2801/verification.md), the drift report
[`docs/builds/2801/drift.md`](../builds/2801/drift.md), the pin tables
(`pins-*.md`), the cave map [`caves.md`](../builds/2801/caves.md) and its audit,
the offset audit [`offsets.md`](../builds/2801/offsets.md), the protocol records
([`protocol.md`](../builds/2801/protocol.md), [`protocol-deserializer.md`](../builds/2801/protocol-deserializer.md)),
and the 2801 Rust source map (`_re/rust_source_map_2801.json` / `_re/rust_module_map_2801.json`).
Mods without a 2801 table are skipped, not built from another build's constants.

The 2103 roster is complete: every default mod has a 2103 table except
`v-trigger` (`skipped v-trigger: no table for build 2103`). Tooling:
`docs/builds/2103/` (drift report, analysis pack, cave map), Ghidra
`_re/ghidra_proj_2103` (`python _re\ghidra.py --build 2103 ...`), the Binary
Ninja working set under `%TEMP%\opencode\bn-2103\` and the Rust source map.

**2301 (2026-12-23):** the whole ladder passed on it - dry-run (122 patches / 18
hooks with `--native-mods all`, 129 / 11 on a plain launch), runtime cave audit,
three menu launches, `verify_ingame` plain and with the snowman marker and the
Hub potling cycle injected - and `DEFAULT_ID` is **2301**. The live runs found three
stale addresses that table-level checks cannot see (the god flag, two allocator
thunks, the potlings registry - the last one crashed the client), so
`_re/offset_drift.py` now compares every 2301 struct offset with the game code
(`docs/builds/2301/offsets.md`); re-run it for the next build. Per-build material:
the verification record
[`docs/builds/2301/verification.md`](../builds/2301/verification.md), the drift report
[`docs/builds/2301/drift.md`](../builds/2301/drift.md), the port table
[`pins.md`](../builds/2301/pins.md), the cave map
[`caves.md`](../builds/2301/caves.md), the 2301 Rust source map
(`_re/rust_source_map_2301.json` / `_re/rust_module_map_2301.json`, regenerated
with `python _re\rust_panic_map.py --build 2301` and
`python _re\rust_module_map.py --build 2301`), and the live cave audit tool
`_re/cave_audit.py --build 2301 --pid <pid>`.  Mods without a 2301 table are
skipped, not built from another build's constants.

## 0. Pins you will be touching

| pin | where |
|---|---|
| build registry (id, number, SHA-256, timestamp, size, install paths) | `mods/clientside/src/builds.py` |
| per-build cave map | `mods/clientside/src/caves.py` (see [the cave map](#per-build-tables-the-build-registry-and-the-cave-map)) |
| build number, installed exe path | `mods/clientside/src/launcher.py` (`BUILD`, `DEFAULT_GAME`, derived from the registry) |
| exe SHA-256 per mod | `SOURCE_SHA256` in `mods/clientside/src/*.py` (per-build tables below) |
| patch VAs, original bytes, caves/stubs | `mods/clientside/src/*.py` (`HOOK`, `STUB_ADDRESS`, ... and their `BUILDS` overrides) |
| native hook sites | `mods/native/pebble_native/manifest/*.json` and znw `mods/<mod>/native/manifest.json` (per-build `manifest-<build>.json` overrides) |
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
First, register the build in `mods/clientside/src/builds.py` (id, build number,
SHA-256, PE timestamp, size): every tool identifies the exe through it, and an
unregistered hash is a hard error naming the SHA.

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

The launcher dry-run is now meaningful on an unported build: it identifies the
build by SHA-256 and skips every mod without a table for it
(`skipped <mod>: no table for build 2001`), so it prints
`Verified 0 patches from 0 mod(s), skipped 20` against 2001 instead of aborting.
Per-patch status for porting still comes from the drift tool.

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
- `resume_va` must point right after the overwritten instruction(s).
- The Rust handler may read hardcoded offsets from the client struct; those are
  *not* in the manifest. Check the mod's `src/mods/<mod>.rs` for pinned offsets
  and re-derive them from the new struct layout.
- The trampoline contract (5-byte call -> thunk -> trampoline, stack alignment)
  does not depend on the build; see `docs/tooling/NATIVE_MODS.md`.

Hook metadata that selects behaviour (all optional, all backward compatible):

- `"builds": ["1602"]` - the hook's Rust constants only exist for those
  builds; the launcher hides it elsewhere and errors if asked explicitly.
- `"default": true` - the hook is enabled without `--native-mods`;
  `--no-native` restores the Python stubs. Set it only after the port is
  verified in game.
- `"entry": "function"` - a function-entry hook: `original` is the displaced
  prologue prefix (5+ bytes), the launcher writes a `jmp` and a continuation
  sled, and `original_export` names the `AtomicU64` slot that receives the sled
  address. `"entry": "call"` is unchanged.
- `"entry": "jmp"` - a mid-function hook: `original` is the displaced
  instruction stream (5+ bytes, position independent), `resume_va` follows it,
  `original_export` receives the continuation sled address, and `skip_va` +
  `skip_export` describe the `ACTION_SKIP` target (the function's epilogue).
  The trampoline aligns dynamically; `NATIVE_MODS.md` section 6.4 has the
  contract. Relocating it means re-checking that the displaced instructions
  are still complete, position-independent and not a branch target.

Per-build overrides: `manifest-<build>.json` next to `manifest.json` (or
`manifest/<mod>-<build>.json` next to `manifest/<mod>.json`) REPLACES the base
file for that build - keep every hook id the build still needs. `build.rs`
merges only the base manifests, so override files must never be treated as
separate mod manifests (it skips build-suffixed names).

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

### Runtime cave audit (required before a cave is trusted)

A zero run in the file is only half the evidence. The loader applies base
relocations and fills the IAT before the first thread runs, and the client uses
its `.data`/`.bss` afterwards - a run can start five bytes into a relocated
pointer (zero in the file, non-zero in memory) and still look clean statically.
The launcher's memory-mode check (it re-reads every patch's original bytes from
the suspended process, fail-closed) catches that only as a launch failure.

Do this once per build, with the machine-wide game-launch lock held and ONE
throwaway client:

1. Launch a **vanilla** client (no mods) for the build, on a throwaway saves
   root and a throwaway account (`bglogin join --dry-run` seeds settings and
   the 2001 account latch; the sign-in form is driven with `bglogin login`).
2. At several moments - right after the first frame, after sign-in, in Home,
   in the Hub - read EVERY cave range (and every zero-origin patch site) with
   `ReadProcessMemory`, and record `VirtualQueryEx` state/protection.
3. A region is free only if it is zero at every moment. Classify each one:
   `zero` / `non-zero (first bytes)` / protection. Watch for the three
   sources of non-zero bytes: relocations (check them width-aware: an 8-byte
   DIR64 entry covers 8 bytes), IAT/TLS-index writes, and the client's own
   `.bss`/`.data` use.
4. Record the verified families in `caves.RUNTIME_VERIFIED`; the launcher
   `--dry-run` prints `caves <build>: N runtime-verified, M proposed` and names
   the proposed ones.
5. Relocate anything that is not free, then repeat the audit for the new VAs
   (the old snapshots can be intersected if the run was complete).

On 2001 this found four "proposed" families sitting on relocated pointers
(`rdata_back_stub`, `rdata_back_data`, `rdata_tp_player_data`,
`rdata_summon_table`) and a `.bss` head the client uses; all were moved.

On 2103 (2026-12-21) the same audit ran one vanilla client with **0 patches**
(no mod has a 2103 table yet), throwaway saves and account, on the dev server,
with the launch lock held. The image was ASLR-relocated (`DYNAMICBASE`, base
`0x7ff6a9270000` from the PEB), so every range was read as `base + RVA`, and it
was sampled every ~0.7 s from process creation through sign-in, the first
realm, `.hub` and `.home`. 22 families read zero at every sample;
`bss_nv_state` did not - the client stores `d0 07 00 02` at `.bss + 0x5C0` (the
2103 `.bss` VirtualSize grew to `0x5E0`) - so it moved to `.bss + 0xA00` and
was re-audited free. Full table: [`docs/builds/2103/caves.md`](../builds/2103/caves.md).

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
   should show no `not_found` for that mod family. With `--build <id>` the
   unported mods are listed as `skipped <mod>: no table for build <id>` instead
   of failing, so a partially ported build still gets a clean dry run.
2. Three launches to the main menu (patched, no gameplay).
3. `verify_ingame` runs (see `docs/tooling/INGAME_VERIFICATION.md`), always
   with a throwaway account and saves root:
   `python -m mods.clientside.src.verify_ingame --build <id> --user <throwaway>`.
   On 2001 the driver signs in through the form (the account latch forces it)
   and the run only continues after the server log shows `hello` for that
   throwaway name; a `hello` for any other name is a failure.
4. The user in game - the final gate for anything the scripts cannot see.

Do not skip 1; a bad `original` byte is caught there, not in game.

## Per-build tables, the build registry and the cave map

Every mod is pinned to one exact build, so every pin is now organised per
build instead of one shared 1602 set:

- `mods/clientside/src/builds.py` - the **registry**, one entry per build
  (`id`, build number, SHA-256, PE timestamp, size). The SHA-256 is the only
  identity: the launcher, `build_pbmod` and `_re/build_drift.py` call
  `builds.identify(exe_bytes)`, and an unknown hash raises `UnknownBuild`
  naming the SHA. `PEBBLE_BUILD` / `--build` force an id for tests only.
- `mods/clientside/src/caves.py` - the **cave map** (below), one entry per
  cave family per build.

### Porting a mod to a new build

A mod module (`slash_prefix_1207.py`, `unlock_1207.py`, ...) keeps its own
constants as the **1602** table. To declare another build, add a module-level
`BUILDS` dict of overrides:

```python
BUILDS = {
    "2001": {
        "SOURCE_SHA256": "<the 2001 exe sha>",
        "STUB_ADDRESS": 0x...,
        "HOOK": 0x...,
        # only the names that differ; the rest falls back to the 1602 constant
    },
}
```

When one module backs several mods (`unlock_1207.py` serves creative-unlocker,
test-realm and tpa-unlocker), nest one table per mod name:

```python
BUILDS = {"2001": {"creative-unlocker": {...}, "test-realm": {...}}}
```

The builder in `build_pbmod.py` resolves the table with
`builds.mod_table(module, target.id, "<mod-name>")`. No table for the target
build means the loader **skips** the mod with exactly one line:

```text
skipped slash-prefix: no table for build 2001
```

so a partially ported roster still runs and every port is verified
incrementally (against 2103 today with the full roster: `Verified 148 patches
from 19 mod(s), skipped 1` - v-trigger has no 2103 table; 2001 gives `140` from
19). A table that exists but whose
`original` bytes do not match still hard-fails in `pbmod.apply_mods`: never edit
`original` to make it apply.

Rules:

- `target_build` is set by the loader from the resolved build - do not hardcode it.
- `target_sha256` must come from the table's `SOURCE_SHA256`, never from another build.
- Extra mods (znw_pb-server): the entry module declares `BUILD = "2001"` or
  `BUILD_IDS = ("1602", "2001", "2103")`; without a declaration the filename
  suffix decides (`_1602` / `_1207` -> 1602, `_2001` -> 2001). Same skip line.
- Native manifests: `manifest-<build>.json` next to `manifest.json` (or
  `manifest/<mod>-<build>.json` next to `manifest/<mod>.json`) replaces it for
  that build - keep every hook id the new build still needs.
- `merge_superseded_patches` (the `claim` rule) runs after the build filter,
  so it never sees another build's patches.

### The 2001 cave map

`mods/clientside/src/caves.py` holds both maps. The 2001 column was derived
with the same rules the 1602 regions satisfy: a zero run in the pristine exe
(file-backed padding, a mapped page tail, or `.bss`), no base relocation
targeting it, no pointer-sized value in the image pointing into it, no
`.pdata` coverage, and the same relative slot order as 1602. Every 2001 entry is
`runtime-verified` (`RUNTIME_VERIFIED` lists the families that were read zero
from a live client at several moments, see the runtime audit above), and the
launcher `--dry-run` reports both counts: `caves 2001: 23 runtime-verified, 0
proposed`.

The 2103 column is the same map re-derived for build 2103 and audited at
runtime the same way (`caves 2103: 23 runtime-verified, 0 proposed`); its own
report is [`docs/builds/2103/caves.md`](../builds/2103/caves.md).

| family | 1602 VA (size) | 2001 VA (size) | 2103 VA (size) | 2001 hosts |
|---|---|---|---|---|
| `header_slack` | `0x140000318` (0xE8) | `0x140000318` (0xE8) | `0x140000318` (0xE8) | v-trigger |
| `text_padding` | `0x1422A3F70` (0x90) | `0x1425E2110` (0xF0) | `0x142645970` (0xF0) | hub-online-list-style |
| `data_padding` | `0x14233B3B0` (0x50) | `0x14267B940` (0xC0) | `0x1426DE940` (0xC0) | hub-online-list-style, hub-night-vision, styled-chat-format |
| `rdata_block` | `0x14262DEC9` (0x757) | `0x14270FD29` (0x787) | `0x142EC3A11` (0x787) | styled-chat-format, summon-1602, chat-notice, hub-snowman |
| `rdata_markers` | `0x14262E818` (0x120) | `0x1426CF2A8` (0x140) | `0x142E3C5D8` (0x140) | hub-snowman, hub-potlings, chat-notice |
| `rdata_gradient` | `0x14278ED7F` (0x501) | `0x142FBC47F` (0x2B9) | `0x1430213FF` (0x2B9) | styled-chat-format |
| `rdata_tp_player_stub` | `0x1428ACB33` (0x303) | `0x142FBC800` (0x180) | `0x143021780` (0x180) | tp-command |
| `rdata_potlings` | `0x1428ACE38` (0x3CC) | `0x1430DB178` (0x3CC) | `0x143140038` (0x3CC) | hub-potlings |
| `rdata_back_stub` | `0x1427B5275` (0x303) | `0x1430DAE73` (0x303) | `0x14313FD33` (0x303) | back-command |
| `rdata_back_data` | `0x1427B58DD` (0x2DB) | `0x142FBC740` (0xC0) | `0x1430216C0` (0xC0) | back-command |
| `rdata_tp_player_data` | `0x1427B564D` (0x24B) | `0x14313F8D0` (0x130) | `0x1431A7890` (0x130) | tp-command |
| `rdata_summon_table` | `0x14266A3B5` (0x1F3) | `0x142E0AE8C` (0x1F4) | `0x142EC5788` (0x1F4) | summon-1602 |
| `pdata_padding` | `0x1429A25CC` (0x34) | `0x1431DD710` (0xF0) | `0x143246C40` (0xF0) | - |
| `rdata_padding` | `0x1429105B0` (0x50) | `0x142E0AAB0` (0x130) | `0x142EC53AC` (0x130) | - |
| `xdata_padding` | `0x142B5E640` (0x1C0) | `0x1433C5B54` (0x4AC) | `0x143432868` (0x4AC) | slash-prefix |
| `bss_head` | `0x142B5F000` (0x560) | `0x1433C6A40` (0x5C0) | `0x143433A40` (0x5C0) | - |
| `bss_nv_state` | - | `0x1433C65C0` (0x40) | `0x143433A00` (0x40) | hub-night-vision |
| `idata_padding` | `0x142B6525C` (0x1A4) | `0x1433CC2FC` (0xD04) | `0x143439318` (0xCE8) | slash-prefix |
| `tls_padding` | `0x142B66010` (0x1F0) | `0x1433CD010` (0x1F0) | `0x14343A010` (0x1F0) | hub-speed |
| `rsrc_padding` | `0x142B75580` (0x80) | `0x1433DC580` (0x80) | `0x143449580` (0x80) | slash-prefix |
| `reloc_padding` | `0x142B8E794` (0x6C) | `0x1433F67E0` (0x20) | `0x143463990` (0x20) | - |
| `reloc_tail` | `0x142B8E800` (0x800) | `0x1433F6800` (0x800) | `0x143463A00` (0x600) | tp-command, god-mode, slash-prefix |

Where the 1:1 mapping needs a decision:

- `.xdata` spare shrank to 0xAC; the slash main stub (0x19B) starts there and
  continues into the 0x400 mapped page tail (up to `0x1433C6000`). The mapped
  tail is only zero *at runtime* - its file bytes are `.idata` raw data - so a
  `--copy` build would overwrite `.idata` there; keep the file-backed part of a
  stub within the spare when the build must also work as `--copy`.
- `.idata` has 0x104 file-backed plus a 0xC00 mapped tail up to
  `0x1433CD000`: the spawn stub fits at the spare and the gold stub goes
  directly after it (`icave + len(spawn)`), not at `+0x104` - `build_pbmod`
  requires `len(spawn) + len(gold) <= 0x104` and appends gold to spawn.
- `.reloc` padding is only 0x20, so chat-notice's 0x6A stub cannot sit right
  before the mapped tail any more; allocate it in a `.rdata` run (e.g.
  `0x14276C7F8`, 0x140 zero bytes) and re-check its `rel32` fields.
- The `.reloc` mapped tail keeps the 1602 internal layout byte for byte
  (`tp +0`, `god +0x110`, `clear +0x300`, router `+0x398`, trampoline
  `+0x427`, helper `+0x460..+0x800`).
- Every `.rdata`/`.data` family moved to the zero run with the same size and
  neighbours; keep the 1602 offset inside the run (e.g. `rdata_block` slots at
  `+0x37`, `+0x257`, `+0x427`, `+0x577`, `+0x5DD`, `+0x637`, `+0x707`).
- **2103 only:** `text_padding` is `0xF0` at `.text` VirtualSize but only `0x90`
  of it is file-backed (the rest is the mapped page tail - runtime zero, not
  writable by a `--copy` build). `reloc_tail` is `0x600` (2001: `0x800`), so the
  helper slot that ends at `+0x7F0` on 2001 must shrink, and `idata_padding` is
  `0xCE8` (2001: `0xD04`). `bss_nv_state` moved from `.bss + 0x5C0` to
  `.bss + 0xA00` (the client uses the first 4 bytes at `0x5C0`). The exe has
  `DYNAMICBASE` and is ASLR-relocated: read the image base from the child's PEB
  (`memory_patch.module_base`) and treat every VA here as preferred-base only.

The page-permission patches keep their section-header **offsets** (the section
table has the same 10 entries in the same order) but most of their original
values changed: `.xdata` VirtualSize `0x1BB640` -> `0x1E7B54`, `.idata`
`0x525C` -> `0x52FC`, `.reloc` `0x18794` -> `0x197E0`; `.rsrc` (`0xE580`) and
`.tls` (`0x10`) are unchanged, and every section's `Characteristics` is
identical, so only the `map-*-padding` originals need re-deriving.

## 10. Worked example - build 2001

- exe: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2001\Pebble\Pebble.exe`,
  54,460,928 bytes, SHA-256
  `25bc18548ba0c130d618c311aba2b50355cc73df886ff77835ede2fb35581816`,
  PE timestamp 2026-12-20 21:16:46 UTC, image base `0x140000000` (51.9 MiB,
  +8.4 MB over 1602).
- 2001 assets: 3261 files under the same `Pebble\assets\` layout.
- drift over the merged plan (20 mods, 121 byte patches, 8 native hooks,
  3 data pins): `unchanged=39 moved=26 ambiguous=33 not_found=12 cave=21`
  (recorded before `god_mode.damage` was added; its row is not in those
  classification counts).
  `no-splash/hide-splash-window` (`0x140600d86`) is the one new `not_found`
  after the no-splash mod landed on main.
- native hooks: `hub_preview` 5 moved, `hub_snowman` 1 moved, `hub_potlings`
  1 ambiguous.
- data pins: the three 1602 VAs are still zero at the same address, but that is
  weak evidence for a cave - re-find the 128-byte block before claiming it.
- launcher dry-run against 2001 (initial port state) built a plan:
  `Build 2001 (2026122001)`, 20 `skipped` lines and `Verified 0 patches from 0
  mod(s), skipped 20` - nothing verified until mods were ported. Today the same
  command prints `Verified 115 patches from 18 mod(s), skipped 2`; against the
  previous build (`--build 1602`) it prints `Verified 119 patches from 20
  mod(s)`.
- protocol: pool `0x14237d8a0` -> `0x142e56420`; `hello` build
  `2026121602` -> `2026122001`; string inventory 35,857 common, 4,574 only in
  1602, 73,664 only in 2001.
- consolidated findings: [`docs/builds/2001/`](../builds/2001/README.md) - the
  full drift report with every per-patch status is
  [`drift.md`](../builds/2001/drift.md); [`offsets.md`](../builds/2001/offsets.md)
  has the relocated anchors and client-field shifts,
  [`commands-anchors.md`](../builds/2001/commands-anchors.md) the chat-submit chain
  and command-family anchors, and
  [`analysis-pack.md`](../builds/2001/analysis-pack.md) the shared Binary Ninja
  pack summary.

Port agents are assigned per mod family from the drift report. Do not port a
mod and change a launcher default in the same change.
