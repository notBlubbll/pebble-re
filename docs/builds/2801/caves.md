# 2801 cave map

Static derivation of `mods/clientside/src/caves.py` for build 2801
(`bd189af2…`, 64,183,808 bytes, image base `0x140000000`, PE timestamp
1798602158).  Every family below is **proposed**: none is runtime-verified
until the live audit (`_re/cave_audit.py`) has read it zero from a running
client at several moments.  The launcher `--dry-run` prints
`caves 2801: 0 runtime-verified, 23 proposed`.

## Method

The same rules the 1602/2001/2103/2301 maps satisfy:

* the whole range is mapped and reads zero in the pristine exe (file-backed
  padding, a mapped zero page tail, or `.bss`);
* no base relocation targets it, and no pointer-sized value in the image points
  into it (the first is checked at runtime by `_re/cave_audit.py`, both static
  checks and `.pdata` are in `_re/cave_map_2801.py`);
* it is not covered by `.pdata`;
* two caves of one build never overlap.

The derivation and the checks are reproducible with the new tool
`_re/cave_map_2801.py` (its docstring documents every command):

```powershell
python _re\cave_map_2801.py sections   --exe C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
python _re\cave_map_2801.py search     --source 2301 --source-exe C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe --exe C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
python _re\cave_map_2801.py check      --build 2801 --exe C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
python _re\cave_map_2801.py report     --build 2801
python _re\cave_map_2801.py neighbours --build 2801
```

(The updater copy at
`C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe`
has the same SHA-256, so the default `builds.find_exe()` path yields identical
results.)  `check` verifies every family of `caves.CAVES["2801"]`: mapped,
zero in the file-backed bytes, width-aware base relocations (every non-zero
entry in 2801 is DIR64, 8 bytes wide; 58,860 of them in 751 blocks), 8-byte
pointer scan of the whole image file at all 8 byte alignments, `.pdata` overlap
(61,640 function ranges), slot fit and family overlap.
`python _re/cave_map_2801.py check --build 2801` ends with `0 failure(s)`.

Section spares of the 2801 image (VA + VirtualSize .. raw end / page end):

| Section | VA | VirtualSize | RawSize | spare | notes |
|---|---:|---:|---:|---:|---|
| .headers | - | - | - | 0xE8 | `0x140000318..0x140000400`, SizeOfHeaders 0x400 |
| .text | 0x140001000 | 0x2DCC4D0 | 0x2DCC600 | 0x130 + 0xA00 tail | zero run `0x142DCD4D0..0x142DCE000` (0xB30) |
| .data | 0x142DCE000 | 0x9A770 | 0x9A800 | 0x90 + 0x800 tail | zero run `0x142E68761..0x142E69000` |
| .rdata | 0x142E69000 | 0xBAFFD0 | 0xBB0000 | 0x30 | raw end = mapped end `0x143A19000`; many zero runs (below) |
| .pdata | 0x143A19000 | 0xB4960 | 0xB4A00 | 0xA0 + 0x600 tail | zero run starts exactly at VirtualSize end `0x143ACD960` |
| .xdata | 0x143ACE000 | 0x237DE4 | 0x237E00 | 0x1C + 0x200 tail | zero run `0x143D05DE1..0x143D06000` |
| .bss | 0x143D06000 | 0x640 | 0 | page 0x1000 | mapped zero, no raw data |
| .idata | 0x143D07000 | 0x52FC | 0x5400 | 0x104 + 0xC00 tail | zero run `0x143D0C2FA..0x143D0D000` |
| .tls | 0x143D0D000 | 0x10 | 0x200 | 0x1F0 | zero run covers the whole page |
| .rsrc | 0x143D0E000 | 0xE580 | 0xE600 | 0x80 | zero run continues to page end (0xA80) |
| .reloc | 0x143D1D000 | 0x1E61C | 0x1E800 | 0x1E4 + 0x800 tail | zero run starts exactly at VirtualSize end `0x143D3B61C` |

## Families

`relocs` = base relocations inside the range (must be 0), `ptr` =
pointer-sized values pointing into the range (must be 0).  All were checked
against the 2801 exe.  `hosts` lists the 2301 slots that live at the same
offsets in this layout (the 2301 map has no slot tuples in `caves.py`; the
offsets are from `docs/builds/2301/pins.md` and every one fits - see below).

| family | 2801 VA | size | section | zero run | relocs | ptr | hosts |
|---|---:|---:|---|---:|---:|---:|---|
| `header_slack` | 0x140000318 | 0xE8 | .headers | 0xE8 | 0 | 0 | v-trigger |
| `text_padding` | 0x142DCD4D0 | 0xB30 | .text | 0xB30 | 0 | 0 | hub-snowman steer-handler +0xB0, slash-prefix spawn-helper-8 +0x360, god-mode stub +0x380 |
| `data_padding` | 0x142E68770 | 0x890 | .data | 0x89F | 0 | 0 | slash-prefix spawn-helper-4 +0x50 |
| `rdata_block` | 0x143745391 | 0x787 | .rdata | 0xACF | 0 | 0 | styled-chat stub +0x37, summon stub +0x257, styled-chat stub-extra +0x427, chat-notice helper +0x577, hub-snowman rightclick-stub +0x5DD, snowman-handler +0x637, immune-stub +0x707 |
| `rdata_markers` | 0x1437446F8 | 0x140 | .rdata | 0x140 | 0 | 0 | hub-potlings markers +0x8/+0x30, hub-snowman markers +0x18/+0x20/+0x28, chat-notice markers +0x38..+0x78, hub-snowman snowman-gate +0x88 |
| `rdata_gradient` | 0x143895B3F | 0x2B9 | .rdata | 0x501 | 0 | 0 | styled-chat gradient-code +0 |
| `rdata_tp_player_stub` | 0x143895EC0 | 0x180 | .rdata | (same 0x501) | 0 | 0 | tp-command player-stub +0 |
| `rdata_potlings` | 0x1439B4878 | 0x3CC | .rdata | 0x3CC | 0 | 0 | hub-potlings stub +0 |
| `rdata_back_stub` | 0x1439B4573 | 0x303 | .rdata | 0x303 | 0 | 0 | back-command stub +0 |
| `rdata_back_data` | 0x143895E00 | 0xC0 | .rdata | (same 0x501) | 0 | 0 | back-command data +0 |
| `rdata_tp_player_data` | 0x143A18FD0 | 0x30 | .rdata | 0x4B | 0 | 0 | tp-command player-data +0 (0x29 bytes) |
| `rdata_summon_table` | 0x14372E238 | 0x1F4 | .rdata | 0x212 | 0 | 0 | summon-1602 name-table +0xB, hub-online-list-style wrapper +0x180 |
| `pdata_padding` | 0x143ACD960 | 0x6A0 | .pdata | 0x6A0 | 0 | 0 | slash-prefix local-command-scan +0x70, local-miss-router +0xE4, spawn-helper-6 +0xF0 |
| `rdata_padding` | 0x14372DE5C | 0x130 | .rdata | 0x187 | 0 | 0 | god-mode local rows +0/+0x10/+0x20, back-command local rows +0x30/+0x40, summon-1602 local rows +0x50/+0x60, slash-prefix spawn-helper-5 +0xE0 |
| `xdata_padding` | 0x143D05DE4 | 0x21C | .xdata | 0x21F | 0 | 0 | slash-prefix stub +0, local-command-router +0x80, chat-route-stub +0x9A, spawn-helper-1 +0xAC |
| `bss_head` | 0x143D06A40 | 0x5C0 | .bss | mapped | 0 | 0 | - |
| `bss_nv_state` | 0x143D06A00 | 0x40 | .bss | mapped | 0 | 0 | hub-night-vision state +0x20 |
| `idata_padding` | 0x143D0C2FC | 0xD04 | .idata | 0xD06 | 0 | 0 | slash-prefix spawn-stub +0, gold-stub +0x60, spawn-helper-3 +0x65, hub-potlings spawn-stub +0xE8, spawn-helper-0 +0x200 |
| `tls_padding` | 0x143D0D010 | 0x1F0 | .tls | 0x1000 | 0 | 0 | hub-speed stub +0, slash-prefix dispatch-decline-stub +0x1C0, hub-online-list-style color-globals +0x1D8, styled-chat gradient-selector +0x1EF |
| `rsrc_padding` | 0x143D1C580 | 0x80 | .rsrc | 0xA80 | 0 | 0 | slash-prefix worldedit-stub +0 |
| `reloc_padding` | 0x143D3B61C | 0x1E4 | .reloc | 0x9E4 | 0 | 0 | slash-prefix decline-mark-stub +0, decline-call-stub +0x38, spawn-helper-2 +0x88 |
| `reloc_tail` | 0x143D3B800 | 0x800 | .reloc | (same 0x9E4) | 0 | 0 | tp-command stub +0, slash-prefix clear-stub +0x2B0, slash-we-replace +0x338, hub-trampoline +0x3AA |
| `rdata_chat_notice` | 0x1437488D8 | 0x140 | .rdata | 0x140 | 0 | 0 | styled-chat printer-trampoline +0x6A, hub-night-vision stub +0x90, chat-notice stub +0x90 |

## How each .rdata family was recognised

The 2301 zero run's left/right context bytes were searched in 2801
(`_re/cave_map_2801.py search`); the longest unique hit locates the same slack.
All 2801 matches are unique in the whole image.

| family | 2301 run | 2801 run | evidence |
|---|---:|---:|---|
| `rdata_block` | 0x142ED5319 | 0x143745391 | 32-byte left context `0000000000000008000000000000000000000000000000000000000000000002` unique at 0x143745371; run starts at +32; right of run starts `ffffffff00000000` too (the `fatal runtime error…` string moved to 0x143746228) |
| `rdata_markers` | 0x142718818 | 0x1437446F8 | left 12-byte context `00000000000154534555474250` (`…TSEUGBP`, -7) unique at 0x1437446EC; right `test-guest.json` at +0x140 - exactly the 2301 neighbours |
| `rdata_gradient` / `rdata_tp_player_stub` / `rdata_back_data` | 0x14300743F | 0x143895B3F | 64-byte left context `00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000035353535353535353535353535353535353535353541` unique at 0x143895AFF; the shared run is still 0x501 and ends at 0x143896040 |
| `rdata_potlings` | 0x143127A08 | 0x1439B4878 | 64-byte left context ending `8082` unique at 0x1439B4838; right starts `80062bbebe16b0fe0c100800ca29…` |
| `rdata_back_stub` | 0x143127703 | 0x1439B4573 | 64-byte left context `000042608f00944040d2afd7d1db00a098b27b0652209816c83d09000001000000010ab2088000000004882014104c00000400a14410004101000840f0df4f02` unique at 0x1439B4533; right `8082` then 2 zero-filled bytes before `rdata_potlings` (same adjacency as 2301) |
| `rdata_summon_table` | 0x142E39690 | 0x14372E238 | 64-byte left context `00000000000000000000000000000000000000000000403f0000000000000000000000000000404100000000000000000000084200000000000000000000f041` unique at 0x14372E1F8 |
| `rdata_padding` | 0x142E392B4 | 0x14372DE5C | 64-byte left context `0000000000000000000000000000403f00000000000000000000000000000000000000000000000000000000000000000000003f00000000000000000000003f` unique at 0x14372DE1C; run 0x187, right starts `40 00…` |
| `rdata_chat_notice` | 0x142ED5E78 | 0x1437488D8 | right 48-byte context `6e6574776f726b5f74696d656f7574746865207365727665722073746f7070656420616e73776572696e670000000000` (`network_timeoutthe server stopped answering\0\0\0\0\0`) unique at 0x143748A18; left ends `RAEHBP` at -6; run 0x140 |
| `rdata_tp_player_data` | 0x14318C810 | 0x143A18FD0 | same relative slack at the `.rdata` end: the zero run starts 0x1B before VirtualSize end in both builds (2301 `0x14318C7F5` = VS end - 0x1B; 2801 `0x143A18FB5` = VS end - 0x1B), but the 2801 run is only 0x4B long (0x30 from VirtualSize end) - see below |

## Where the 2301 map had to change

Every 2301 family name is kept and every 2301 slot offset still fits its 2801
family, so **no mod's pieces had to be re-split** between families.  The
differences from 2301:

* **`rdata_tp_player_data` shrank 0x130 -> 0x30.**  In 2301 the family sat at
  the end of `.rdata`: VA = `.rdata` VA + VirtualSize = `0x14318C810`, inside
  a 0x20B run that started 0x1B before VirtualSize end (`0x14318C7F5`) and
  reached the page end (`0x14318D000`), including a 0x600 mapped tail.  In
  2801 the same relative slack is still the last zero run, and again it starts
  0x1B before VirtualSize end (`0x143A18FB5` = `0x143A18FD0` - 0x1B), but
  `.rdata` has no mapped tail (raw end = page end = `0x143A19000`) and the
  run is only 0x4B long (`0x143A18FB5..0x143A19000`); the section spare from
  VirtualSize end to page end is 0x30.  The 2301 right context (the pointer
  table after the run) changed, so the neighbour evidence is this run geometry
  plus the zero/reloc/ptr/pdata checks.  The family is placed at the same
  relative position, `.rdata` VA + VirtualSize = `0x143A18FD0`, size 0x30.
  tp-command's only slot here (`player-data`, 0x29 bytes at +0) still fits at
  offset 0.  If it needs more than 0x30, use a free .rdata run (e.g.
  `0x1438BC44D` 0x24B, `0x1438BC6DD` 0x2DB, `0x1438BCB55` 0x183,
  `0x1438CFCB1` 0x1C9, `0x143A0ABB5` 0x1B3, all zero in 2801).
* **`pdata_padding` shrank 0xC70 -> 0x6A0.**  The 2301 zero run started 0x70
  bytes before VirtualSize end (`0x14322C390`); in 2801 the zero run starts
  exactly at VirtualSize end `0x143ACD960` and runs to the page end
  `0x143ACE000` (0xA0 file-backed + 0x600 mapped tail; `.xdata` starts at
  `0x143ACE000`).  The 2301 slots end at +0x10D (`spawn-helper-6`), and even
  the uninstalled `SEND_REPLAY_ADDRESS` / `SEND_STUB_ADDRESS` at +0x600 /
  +0x610 still fit in 0x6A0, so the same order works unchanged.
* **`xdata_padding` grew 0x148 -> 0x21C.**  In 2301 `.xdata` raw data ended on
  a page boundary, so there was no mapped tail.  In 2801 raw data ends
  0x200 bytes before the page end, so the family covers the whole mapped zero
  run from VirtualSize end `0x143D05DE4` to `0x143D06000` (0x1C file-backed +
  0x200 mapped tail).  The 2301 slots (slash stub +0, router +0x80,
  chat-route +0x9A, spawn-helper-1 +0xAC..+0x148) still fit unchanged.
* **`text_padding` grew 0x6B0 -> 0xB30** (VirtualSize end `0x142DCD4D0` to
  page end `0x142DCE000`: 0x130 file-backed + 0xA00 mapped tail; 2301's raw
  end was page-aligned).  Every 2301 slot fits (they end at +0x521, including
  god-mode's stub at +0x380).
* **`data_padding` grew 0xC0 -> 0x890** (VirtualSize end `0x142E68770` to
  `.rdata` start `0x142E69000`: 0x90 file-backed + 0x800 mapped tail;
  `spawn-helper-4` at +0x50..+0x78 fits).
* **`idata_padding` grew 0xCE8 -> 0xD04** (the whole VirtualSize end .. page
  end run: 0x104 file-backed + 0xC00 tail; 2301 slots end at +0x317).
* **`reloc_padding` grew 0x112 -> 0x1E4** (`.reloc` VirtualSize end
  `0x143D3B61C` .. raw end `0x143D3B800`; 2301's run started 2 bytes before
  VirtualSize end) and **`reloc_tail` grew 0x400 -> 0x800** (raw end
  .. page end `0x143D3C000`).  The 2301 slots (decline stubs +0..+0x70,
  spawn-helper-2 +0x88..+0x112; tp stub +0, clear +0x2B0, slash-we-replace
  +0x338, hub-trampoline +0x3AA..+0x3DA) fit with room to spare.
* **`.bss` VirtualSize is 0x640** (2301: 0x5E0).  `bss_head` / `bss_nv_state`
  keep the 2301 scheme: page end - 0x5C0 = `0x143D06A40` and page end - 0x600
  = `0x143D06A00`; both are still past the VirtualSize end (`0x143D06640`).
* **All .rdata families moved** (the whole section grew from 0xACC810 to
  0xBAFFD0) and keep their 2301 sizes, relative positions and neighbour
  evidence, as listed above.  `rdata_block`'s run grew from 0x7B7 to 0xACF;
  the family still has its 2301 size 0x787 so every 2301 slot offset is valid.
  `rdata_padding`'s run is still 0x187, `rdata_summon_table`'s still 0x212,
  the gradient run still 0x501, and the back-stub/potlings pair keeps its
  2-byte gap.

## Runtime audit

Run 2026-12-31 (reports: [`cave-audit.md`](cave-audit.md) - pass 2 - and
[`cave-audit-pass1.md`](cave-audit-pass1.md)): one vanilla 2801 client
(`%LOCALAPPDATA%\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`, 0 patches,
throwaway account `audit2801a`, fresh saves root, dev server
127.0.0.1:28444, `PEBBLE_HANDED_OFF=1`), ASLR-relocated image (every range
read as PEB base + RVA), sampled every 0.5 s by `_re/cave_audit.py`.

| pass | seconds | moments | result |
|---|---:|---|---|
| 1 | 210 | process start, first frame, password-form sign-in, first Home | 23 of 23 families `zero` |
| 2 | 170 | the same, then `.hub` (Hall roster with the sparring dummy served to the client) and `.home` | 23 of 23 families `zero` |

Every family read zero at every sample (`MEM_COMMIT`, protection RW / R /
RX as its section dictates); no family had to move and no stub was re-split.
The 23 families are in `caves.RUNTIME_VERIFIED["2801"]`; the launcher prints
`caves 2801: 23 runtime-verified, 0 proposed`.

Driver: `%LOCALAPPDATA%\Temp\opencode\cave-audit-2801\audit.py` (launches the
client under `%LOCALAPPDATA%\Temp\opencode\game-launch.lock`, starts the
audit, drives sign-in / `.hub` / `.home` with `bglogin`, closes the client -
and the updater copy the vanilla client starts under `<saves>\updates\<build>`
when it is still running).
