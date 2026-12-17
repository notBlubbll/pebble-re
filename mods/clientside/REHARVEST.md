# Re-harvesting offsets after a client update

The current target is **Pebble 2026121602** (`Pebble.exe`, SHA-256
`ddda72d416682befdc914a4129c1613493b32eb7446acd2ac88463ab206f23bd`). Build
2026121207 (`8ade0046...5610`) is only the historical baseline: mod filenames
still end `_1207.py`, and `EXPECTED_1207` / `--verify-1207` remain as
compatibility aliases, but every patcher, constant and test now describes
2026121602. `_re/harvest_offsets.py` only reads the executable; it never patches
it.

## Quick start

From the repository root:

```powershell
# inspect any Pebble.exe (defaults to PEBBLE_EXE or the newest install)
python _re/harvest_offsets.py --exe "C:\path\to\Pebble.exe"

# write the complete report as JSON
python _re/harvest_offsets.py --exe PATH --json report.json

# require the 2026121602 build and every EXPECTED_1602 value
python _re/harvest_offsets.py --exe PATH --verify-1602
```

`--exe` defaults to `PEBBLE_EXE`, then the newest
`%APPDATA%\Pebble\updates\<build>\Pebble\Pebble.exe`, then
`%LOCALAPPDATA%\Programs\Pebble\Pebble.exe`. `--verify-1207` is accepted as an
alias of `--verify-1602`.

Exit status is 0 when every anchor resolves uniquely. With `--verify-1602` it is
0 only when the SHA-256 matches the 1602 reference and every anchor equals its
`EXPECTED_1602` value. Anchors print as `OK`, `CHANGED` or `ERROR`
(`ok`/`changed`/`error` in JSON); `CHANGED` is expected on a new build and only
fails under verification.

## How anchors are derived

The harvester is semantic, not address-based:

- PE64 parsing supplies the image base, section map, and each section's cave
  (`VA + VirtualSize`) and spare bytes (`SizeOfRawData - VirtualSize`).
- `.pdata` RUNTIME_FUNCTION entries give exact function boundaries, so anchors
  are reported from the function that contains them.
- Instruction patterns are wildcarded byte patterns (`??` for displacements and
  relative operands), so stack and struct-layout changes do not break them.
- String literals are located in `.rdata` and followed through RIP-relative
  xrefs (for example the unknown-command fallback template).
- String tables are found structurally as contiguous 16-byte `(ptr, len)` pairs
  and filtered by content and shape (membership sets, identifier syntax), never
  by a fixed entry count.
- Capstone disassembly enumerates the creative-inventory gate branches and
  selects the deny block with the most local incoming branches.
- Struct field offsets come from the displacement of the matched instruction
  (for example `cmp dword [rax+0x8328],-1` gives
  `field.connection_state = 0x8328`).

Every anchor in the JSON report carries `value`, `expected_1207` (the key name
is kept for compatibility; it holds the 1602 reference value), `status`,
`method` and `detail`.

## EXPECTED_1602

`EXPECTED_1602` in `_re/harvest_offsets.py` is the reference table mapping each
anchor name to its 2026121602 value. `--verify-1602` compares a harvest against
it, and `_re/test_harvest_offsets.py` asserts it. `EXPECTED_1207` is an alias for
the same dict, not the old 1207 values. The current build resolves 118 anchors
(including the four table VA/count pairs) and harvests 4 string tables; one
reference entry, `field.operator_latch`, is not emitted by the current harvest.

## Section caves

| cave | VA | spare |
|---|---:|---:|
| `.text` | `0x1422A3F70` | `0x90` |
| `.data` | `0x14233B3B0` | `0x50` |
| `.rdata` | `0x1429105B0` | `0x50` |
| `.pdata` | `0x1429A25CC` | `0x34` |
| `.xdata` | `0x142B5E640` | `0x1C0` |
| `.idata` | `0x142B6525C` | `0x1A4` |
| `.tls` | `0x142B66010` | `0x1F0` |
| `.rsrc` | `0x142B75580` | `0x80` |
| `.reloc` | `0x142B8E794` | `0x6C` |
| `.reloc` mapped zero tail | `0x142B8E800` | `0x800` |

The `.reloc` tail is mapped zero memory past the end of the file, so it is
usable in memory mode only. Every reported spare region is verified to be zero
and must fit its stub.

## Anchor groups

All values are image-base VAs unless named as a field offset. The authoritative
complete list is `EXPECTED_1602`.

### Chat submit path

| anchor | 1602 |
|---|---:|
| `chat.slash_hook` | `0x14003FB58` |
| `chat.tp_hook` | `0x14003FB60` |
| `chat.tp_offline` | `0x140041696` |
| `chat.tp_connected` / `chat.god_hook` | `0x14003FB6D` |
| `chat.speed_hook` | `0x14003FB72` |
| `chat.slash_target` | `0x1400416A9` |
| `chat.summon_dot_hook` | `0x14003FB7C` |
| `chat.formatter` | `0x14071B1A0` |
| `chat.summon_dot_resume` | `0x14003FB87` |
| `chat.epilogue` | `0x140046DB7` |
| `chat.unavailable_emitter` | `0x14006EC8A` |
| `chat.printer` | `0x1402C37B0` |
| `field.connection_state` | `0x8328` |

The cluster starts `mov rdi,[rsp+0x680]; cmp dword [rax+0x8328],-1`.
`chat.slash_target` starts `mov rcx,[rsp+0x70]; mov rdx,r15; mov r8,rdi` and
calls the dispatcher, which is why `dispatcher.entry = 0x14006CF30` and
`command.help_handler` is the same function.

### Dispatcher and command gates

| anchor | 1602 |
|---|---:|
| `dispatcher.entry` | `0x14006CF30` |
| `dispatcher.epilogue` | `0x14006E870` |
| `dispatcher.v_done` | `0x14006ECD5` |
| `dispatcher.v_hook` | `0x14006CF7C` |
| `dispatcher.v_connected` | `0x14006CF8B` |
| `dispatcher.v_offline` | `0x14006E238` |
| `unlock.operator_block_creative` | `0x14006D25D` |
| `unlock.operator_block_flag` | `0x14006D266` |
| `unlock.day_night_creative` | `0x14006D532` |
| `unlock.time_weather_mode` | `0x14006D562` |
| `unlock.time_weather_permission` | `0x14006D56D` |
| `unlock.local_dispatch_in_test_realm` | `0x14006D58F` |
| `unlock.visit_mirror` | `0x14006D8EF` |
| `unlock.time_set_permission` | `0x1400E4984` |
| `time.set_function` | `0x1400E4610` |
| `test_realm.function` / `test_realm.owner_gate` | `0x14016B780` / `0x14016B790` |

### Mirror gates

| anchor | 1602 |
|---|---:|
| `tpa.handler` / `tpa.handler_mirror_gate` | `0x1400E6540` / `0x1400E655E` |
| `tpa.send_helper` / `tpa.send_helper_mirror_gate` | `0x1400E6A40` / `0x1400E6A72` |
| `visit.helper` / `visit.helper_mirror_gate` | `0x1400E6C10` / `0x1400E6C1D` |
| `tpa.home_mirror_gate` | `0x14006E1F7` |
| `friends.panel_flag` | `0x14036DDAE` |
| `friends.panel_gate` | `0x1403717CB` |
| `field.mirror_capability` | `0x8568` |
| `field.home_mirror_state` | `0x8570` |
| `field.test_owner` | `0x8030` |

### Local handlers and hooks

| anchor | 1602 |
|---|---:|
| `tp.teleport_routine` | `0x14006F1C0` |
| `heal.max_health` | `0x1400CF400` |
| `god.damage_hook` / `god.damage_resume` | `0x1402A2BD0` / `0x1402A2BD6` |
| `speed.stat_hook` / `speed.stat_resume` | `0x1402D92A9` / `0x1402D92B1` |
| `tick.hook` / `tick.resume` | `0x1402D92B9` / `0x1402D92C1` |
| `slash.mode_apply` | `0x14031E5D0` |
| `slash.clearchat_string` | `0x1425119E8` |
| `v.send` | `0x1406BF720` |

### Special clientside mods

| anchor | 1602 |
|---|---:|
| `chat_channels.branch` | `0x140047CFD` |
| `pose_motion.branch` | `0x1403B786D` |
| `full_illumination.curve` | `0x1425F6FAB` |

### Struct field offsets

`field.creative_mode 0xB550`, `field.operator_flag 0xB552`,
`field.time_permission 0x8130`, `field.spectator 0xB551`,
`field.health 0x145A4`, `field.coins 0x12F68`,
`field.position 0x14550`, `field.prev_position 0x1455C`,
`field.velocity 0x14568`, `field.cleared_state_offset 0x80`,
`field.cleared_state_length 0x348`, `field.spawn_point 0x1474C`,
`field.spawn_point_respawn 0x14404`, `field.speed_stat 0x145EC`,
`field.speed_stat_companion 0x145F0`, `field.fly_capability 0x14DF5`,
`field.fly_toggle 0x1460B`, `field.on_ground 0x14606`,
`field.chat_channel_latch 0xB982`, `field.pose_latch 0xB94A`.

## String tables

Only four string tables are harvested in 1602:

| table | VA | count |
|---|---:|---:|
| `multiplayer` | `0x1425119F8` | 13 |
| `death_cause` | `0x14255FCD0` | 43 |
| `model_keys` | `0x1425A6F58` | 159 |
| `mob_rules` | `0x142532C70` | 9 |

The 1207 **help** table (78 pairs) and **summon** table (36 names) no longer
exist in 1602, and their predicates were removed from the harvester. `/help` is
printed from inline literals in the dispatcher (`0x14006DFD8`, plus the operator
lines at `0x1403B6FD0`). The native `/summon` command and handler are gone, but
the 27 current monster mob kinds `0..26` are recovered from the mob-kind name
getter `0x140C79D10` (jump table `0x14258EDDC`); the `summon-1602` mod supplies
`/summon <mob>` through `.s <mob>` using spawn routine `0x140CD6670`.
`table.item_names` is a marker for the packed item name/token pool at
`0x1425689C8`, not a table.

## Creative inventory rewrite

The 1207 creative path was a 206-entry relative jump table behind a whitelist
range check (`id-1 <= 205`) with 14 gates. In 1602 the feature still exists but
was rewritten in `0x1403B70E0` (`.pdata 0x1403B70E0..0x1403B74D0`):

- 14 local-state gates at `0x1403B7135`..`0x1403B71C5`, all branching to the
  silent deny block `0x1403B71DC` (`mov byte [rsi+0x1C], 0xFF`);
- the item check is a range check over the whole catalogue:
  `lea eax,[r15-0x2EE]` (750), `cmp eax,0xFD13`, so ids 1..749 pass;
  `creative_inventory.item_count = 749`;
- the catalogue is at `0x142576F98` (0x60-byte records, id word at
  `0x142576F88 + id*0x60`);
- two hard denies remain: MINECART id 314 at `0x1403B722D` and WIZARD_HAT id
  637 at `0x1403B7236`;
- the early success branch is `0x1403B7119`.

There is no 1602 equivalent of the old item-arm/whitelist patch; the
`creative-unlocker` mod NOPs the 14 gate branches and the two hard denies.

## Re-deriving anchors for the next build

1. Run `python _re/harvest_offsets.py --exe <new Pebble.exe> --json report.json`.
2. Read the report. `ERROR` means a locator must be repaired (pattern, table
   predicate or function assumption); `CHANGED` means it resolved uniquely but
   moved. Inspect `method`/`detail` for each.
3. Update the reference: `BUILD_1602_SHA256` and the `EXPECTED_1602` values
   (rename the dict and flag for the new build, keeping the old values only as
   historical notes), then restore the `EXPECTED_1207 = EXPECTED_1602` alias.
4. Propagate to the mods: `SOURCE_SHA256`, every VA and field offset, including
   offsets embedded in stub byte arrays and baked relative call/jump
   displacements (`summon_1602.py`, `styled_chat_1207.py` and `chat_notice_1207.py`
   are part of the default set; `chat-notice` resumes at `0x14033E290`, not the
   loop-top poll `0x14033E27D`).
5. Re-run `python _re/test_harvest_offsets.py`, the mod tests, and
   `mods\launch.cmd --dry-run`.

## Tests

`_re/test_harvest_offsets.py` targets the **installed 2026121602 build**: it
looks for `%LOCALAPPDATA%\Programs\Pebble\Pebble.exe` first, then
`%APPDATA%\Pebble\updates\2026121602\Pebble\Pebble.exe`, and skips the binary
tests unless the SHA-256 equals `BUILD_1602_SHA256`. It asserts every anchor
matches, checks key sites/fields and the table contents, checks the JSON report,
and runs the CLI `--verify-1602`.