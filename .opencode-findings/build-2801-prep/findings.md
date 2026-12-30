# Build 2801 prep - findings

Date: 2026-12-30. Repository: `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble` (pebble-re).
No game was started, no long build was run, nothing was committed.
One project file changed: `mods/clientside/src/builds.py`.
New docs folder: `docs/builds/2801/` (`drift.md`, `README.md`).

## Executive summary

- **SHA-256 check: PASS.** The extracted 2801 exe matches
  `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2` and is 64,183,808 bytes.
- **2801 PE identity:** TimeDateStamp `1798602158` (2026-12-30 03:42:38 UTC), ImageBase
  `0x140000000`, 10 sections. **2301:** TimeDateStamp `1798014926` (2026-12-23 08:35:26 UTC),
  ImageBase `0x140000000`, 10 sections. Image base is the same; timestamp, size and all section
  raw/virtual sizes grew (`.text` 39,999,824 -> 48,022,736 virtual bytes).
- **Registry:** added `"2801": Build("2801", 2026122801, "bd189af2...d8d2", 1798602158, 64183808)`
  in `mods/clientside/src/builds.py` (only positional fields id, number, sha256, pe_timestamp, size -
  the dataclass has exactly those 5 fields; there are no build-independent extra args to copy).
  `DEFAULT_ID` stays `"2301"`, `BASE_ID` stays `"1602"`.
- **identify():** `2801 2026122801 64183808` for the 2801 exe and
  `2301 2026122301 54808064` for the 2301 exe.
- **Tests:** pytest is not installed (`No module named pytest`); ran with the built-in unittest.
  `_re/test_builds.py`: 25 tests, 6 failures + 1 error - **the identical 6 failures + 1 error occur
  with the HEAD `builds.py`** (machine state: the installed exe at
  `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` is 2301 while 1602/2001/2103 tests
  expect the old exes), so pre-existing and not caused by this change.
  `_re/test_launcher_build_switch.py`: 11 tests, 1 failure + 7 errors at HEAD and after the change
  (same set).
- **Drift tool:** ran successfully. Overall summary
  `ambiguous=43 cave=67 moved=63 not_found=20 unchanged=21` over 162 rows
  (mods: 21, native hooks: 49). Per kind:
  - byte patches / rows (162): `moved=44` `ambiguous=20` `cave=66` `unchanged=21` `not_found=11`
  - native hooks (49): `moved=19` `ambiguous=20` `not_found=9` `cave=1`
  - named data pins (3): `ambiguous=3`
- **Launcher dry-run (`--native-mods all`):** it identifies `Build 2801 (2026122801)` and prints all
  22 `skipped <mod>: no table for build 2801` lines, then FAILS in
  `native_mods.verify_sites` with a `NativeModError` listing 8 hook-site mismatches (it does not
  reach the `Verified 0 patches ...` line). The same dry-run without `--native-mods all` prints
  `Verified 0 patches from 0 mod(s), skipped 22` and exits 0. Cause: `--native-mods all` selects
  all 49 hooks in the manifests; `native_mods.hook_applies` (mods/clientside/src/native_mods.py:405)
  lets a hook without a `"builds"` field apply to every build, and there are no `manifest-2801.json`
  / `manifest-<mod>-2801.json` overrides, so every hook's 2301 site is checked against the 2801
  exe. Not changed (out of scope: only the registry was to be edited).
- **Drift report saved:** `docs/builds/2801/drift.md` (39,287 bytes, copied from the `--md` output
  `%LOCALAPPDATA%\Temp\opencode\user-launch\drift-2801.md`; JSON kept at
  `%LOCALAPPDATA%\Temp\opencode\user-launch\drift-2801.json`, 112,827 bytes).

## 1. Extraction and SHA-256 check

Extracted `C:\Users\User\Downloads\Pebble-Windows-x64_2026122801.zip` to
`C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\` with

```powershell
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory($zip, $dest)
```

Command:

```powershell
(Get-Item "$dest\Pebble\Pebble.exe").Length
(Get-FileHash "$dest\Pebble\Pebble.exe" -Algorithm SHA256).Hash.ToLower()
(Get-ChildItem "$dest\Pebble\assets" -Recurse -File).Count
```

Output (verbatim):

```
64183808
bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2
4907
```

The SHA-256 equals the expected value `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`.
The updater copy `C:\Users\User\AppData\Roaming\Pebble\updates\2026122801\Pebble\Pebble.exe`
exists (`Test-Path` -> `True`). Assets: 4,907 files (zip has 4,910 entries).

## 2. PE identity (pefile, fast_load=True) vs 2301

Command (Python `C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe`):

```python
import pefile, hashlib
for label, p in [("2801", r"C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe"),
                  ("2301", r"C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe")]:
    data = open(p, "rb").read()
    pe = pefile.PE(data=data, fast_load=True)
    print("==", label, p)
    print("size", len(data))
    print("sha256", hashlib.sha256(data).hexdigest())
    print("TimeDateStamp", pe.FILE_HEADER.TimeDateStamp)
    print("ImageBase", hex(pe.OPTIONAL_HEADER.ImageBase))
    print("num_sections", pe.FILE_HEADER.NumberOfSections)
    for s in pe.sections:
        print("  ", s.Name.rstrip(b"\x00").decode("ascii", "replace"),
              hex(s.VirtualAddress), s.Misc_VirtualSize, s.SizeOfRawData)
```

Output (verbatim):

```
== 2801 C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
size 64183808
sha256 bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2
TimeDateStamp 1798602158
ImageBase 0x140000000
num_sections 10
   .text 0x1000 48022736 48023040
   .data 0x2dce000 632688 632832
   .rdata 0x2e69000 12255184 12255232
   .pdata 0x3a19000 739680 739840
   .xdata 0x3ace000 2325988 2326016
   .bss 0x3d06000 1600 0
   .idata 0x3d07000 21244 21504
   .tls 0x3d0d000 16 512
   .rsrc 0x3d0e000 58752 58880
   .reloc 0x3d1d000 124444 124928
== 2301 C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe
size 54808064
sha256 ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9
TimeDateStamp 1798014926
ImageBase 0x140000000
num_sections 10
   .text 0x1000 39999824 40000000
   .data 0x2627000 624960 625152
   .rdata 0x26c0000 11323408 11323904
   .pdata 0x318d000 652176 652288
   .xdata 0x322d000 2019000 2019328
   .bss 0x341a000 1504 0
   .idata 0x341b000 21244 21504
   .tls 0x3421000 16 512
   .rsrc 0x3422000 58752 58880
   .reloc 0x3431000 105200 105472
```

Comparison: both have ImageBase `0x140000000` and 10 sections in the same order.
2801 TimeDateStamp `1798602158` vs 2301 `1798014926`; size 64,183,808 vs 54,808,064
(+9,375,744 bytes). `.text` grew from 39,999,824 to 48,022,736 virtual bytes (+8,022,912);
`.data` 624,960 -> 632,688; `.rdata` 11,323,408 -> 12,255,184; `.pdata` 652,176 -> 739,680;
`.xdata` 2,019,000 -> 2,325,988; `.bss` 1,504 -> 1,600; `.idata`, `.tls`, `.rsrc` unchanged;
`.reloc` 105,200 -> 124,444.

## 3. Registry edit

`mods/clientside/src/builds.py`, `Build` dataclass fields (lines 59-63):
`id, number, sha256, pe_timestamp, size` - five fields only, so the 2301 entry's remaining
arguments are just the PE timestamp and size, computed from the new exe via pefile and
`Get-Item`. No extra build-independent arguments exist. `DEFAULT_ID` (line 45) stays `"2301"`,
`BASE_ID` (line 48) stays `"1602"`; other entries untouched.

`git diff -- mods/clientside/src/builds.py` (verbatim):

```diff
diff --git a/mods/clientside/src/builds.py b/mods/clientside/src/builds.py
index eb6cc02..a45a7ab 100644
--- a/mods/clientside/src/builds.py
+++ b/mods/clientside/src/builds.py
@@ -118,6 +118,11 @@ REGISTRY = {
     "2301": Build("2301", 2026122301,
                   "ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9",
                   1798014926, 54808064),
+    # 2801 (2026-12-30, from Pebble-Windows-x64_2026122801.zip): registered,
+    # drift report only - no mod has a 2801 table yet; 2301 stays the default.
+    "2801": Build("2801", 2026122801,
+                  "bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2",
+                  1798602158, 64183808),
 }
```

The new entry is at `mods/clientside/src/builds.py:124-127` after the edit.

## 4. Registry verification and tests

Commands:

```powershell
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$py='C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe'
& $py -c "from mods.clientside.src import builds; from pathlib import Path; b = builds.identify(Path(r'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe').read_bytes()); print(b.id, b.number, b.size)"
& $py -c "from mods.clientside.src import builds; from pathlib import Path; b = builds.identify(Path(r'C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe').read_bytes()); print(b.id, b.number, b.size)"
```

Output (verbatim):

```
2801 2026122801 64183808
2301 2026122301 54808064
```

### Tests

There is no `mods/clientside/tests` directory. Test modules mentioning `builds`:
`_re/test_builds.py` and `_re/test_launcher_build_switch.py` (also references in
`_re/test_pbmod.py` via a mock of `builds.DEFAULT_ID`, and `_re/test_summon_1602.py` via
unrelated `REGISTRY` names).

pytest check:

```
python.exe : C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe: No module named pytest
```

So ran with unittest:

```powershell
$env:PYTHONPATH='.'
& $py -m unittest _re.test_builds -v
```

Result (verbatim summary lines):

```
test_1602_slots_match_the_builtin_plan (_re.test_builds.CaveMapTests.test_1602_slots_match_the_builtin_plan) ... FAIL
test_caves_are_mapped_zero_space_in_the_exe (_re.test_builds.CaveMapTests.test_caves_are_mapped_zero_space_in_the_exe) ... FAIL
test_1602_builtin_plan_is_unchanged (_re.test_builds.PlanTests.test_1602_builtin_plan_is_unchanged) ... ERROR
test_2001_plan_builds_only_ported_mods (_re.test_builds.PlanTests.test_2001_plan_builds_only_ported_mods) ... FAIL
test_2103_plan_builds_the_ported_mods (_re.test_builds.PlanTests.test_2103_plan_builds_the_ported_mods) ... FAIL
test_a_declared_table_with_wrong_bytes_still_hard_fails (_re.test_builds.PlanTests.test_a_declared_table_with_wrong_bytes_still_hard_fails) ... FAIL
test_identify (_re.test_builds.RegistryTests.test_identify) ... FAIL
Ran 25 tests in 2.691s
FAILED (failures=6, errors=1)
```

Pre-existing check: ran the same test module with the HEAD version of `builds.py`
(`git show HEAD:mods/clientside/src/builds.py` loaded in memory, no repo edit):

```
Ran 25 tests in 2.540s
FAILED (failures=6, errors=1)
HEAD summary: ran 25 failures 6 errors 1
failing: ['_re.test_builds.CaveMapTests.test_1602_slots_match_the_builtin_plan', '_re.test_builds.CaveMapTests.test_caves_are_mapped_zero_space_in_the_exe', '_re.test_builds.PlanTests.test_2001_plan_builds_only_ported_mods', '_re.test_builds.PlanTests.test_2103_plan_builds_the_ported_mods', '_re.test_builds.PlanTests.test_a_declared_table_with_wrong_bytes_still_hard_fails', '_re.test_builds.RegistryTests.test_identify']
errors: ['_re.test_builds.PlanTests.test_1602_builtin_plan_is_unchanged']
```

Same 6 failures + 1 error at HEAD, e.g. `test_identify` says
`Build(id='2301', ...) is not Build(id='1602', ...)` because the installed exe at
`C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` is 2301 while the test expects 1602's
exe. Pre-existing, not caused by the 2801 entry.

`_re/test_launcher_build_switch.py` (run because it loops over `builds.ids()`):

```
Ran 11 tests in 4.422s
FAILED (failures=1, errors=7)
```

Same at HEAD (`Ran 11 tests in 4.122s`, `FAILED (failures=1, errors=7)`), same cause (1602 tests
resolve to the installed 2301 exe: `'Build 1602 (2026121602)' not found in 'Build 2301 ...`).
Pre-existing.

## 5. Drift tool

Command (timeout 590000 ms):

```powershell
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$env:PEBBLE_EXTRA_MODS = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'
$outDir = Join-Path $env:LOCALAPPDATA 'Temp\opencode\user-launch'
$drift = Join-Path $outDir 'drift-2801.md'
$json = Join-Path $outDir 'drift-2801.json'
& $py -m _re.build_drift 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe' --json $json --md $drift 2>&1 | Select-Object -First 60 | ForEach-Object { [string]$_ }
```

Output (verbatim, first 60 lines):

```
skipped v-trigger: no table for build 2301
target: C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe  [build 2801]
  sha256 bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2  size 64,183,808  PE timestamp 1798602158 (2026-12-30 03:42:38 UTC)  image base 0x140000000
plan: C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe  [build 2301]
  sha256 ec7ed14379ee84d9fa2684b31b2817c207dcaa89b9f1ca7c01dda2d5c5a119d9  size 54,808,064  PE timestamp 1798014926 (2026-12-23 08:35:26 UTC)  image base 0x140000000
mods: 21  native hooks: 49  rows: 162
summary: ambiguous=43  cave=67  moved=63  not_found=20  unchanged=21

== byte patches ==
  moved      creative-unlocker/operator-block-creative       0x1403ff93f delta +0xb0ca0
      8 normalized matches; context k-mer vote 6/10 placed it here -> 0x1404b05df
  moved      creative-unlocker/operator-block-flag           0x1403ff948 delta +0xb0ca0
      8 normalized matches; context k-mer vote 5/10 placed it here -> 0x1404b05e8
  moved      creative-unlocker/day-night-creative            0x1403ffefb delta +0xb15ad
      8 normalized matches; context k-mer vote 4/10 placed it here -> 0x1404b14a8
  ambiguous  creative-unlocker/time-weather-mode             0x1403fff29 delta -0x3fee7e
      8 normalized matches, no anchor disambiguated them; mod delta +0xb7660 is not a candidate -> 0x1400016e6, 0x140001601, 0x1400015fc, 0x1400013da
  moved      creative-unlocker/time-weather-permission       0x1403fff32 delta +0xb15ad
      8 normalized matches; context k-mer vote 4/10 placed it here -> 0x1404b14df
  moved      creative-unlocker/visit-mirror                  0x14040013d delta +0xb0cc5
      8 normalized matches; context k-mer vote 10/10 placed it here -> 0x1404b0e02
  moved      creative-unlocker/local-dispatch-in-test-realm  0x1403fff52 delta +0xb15ad
      8 normalized matches; context k-mer vote 4/10 placed it here -> 0x1404b14ff
  moved      creative-unlocker/creative-inventory-gate-1     0x14046c76e delta +0xb7660
      8 normalized matches; context k-mer vote 2/10 placed it here -> 0x140523dce
  moved      creative-unlocker/creative-inventory-gate-2     0x14046c77b delta +0xb7660
      8 normalized matches; context k-mer vote 2/10 placed it here -> 0x140523ddb
  moved      creative-unlocker/creative-inventory-gate-3     0x14046c788 delta +0xb7660
      8 normalized matches; context k-mer vote 4/10 placed it here -> 0x140523de8
  moved      creative-unlocker/creative-inventory-gate-4     0x14046c795 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523df5
  moved      creative-unlocker/creative-inventory-gate-5     0x14046c7a5 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e05
  moved      creative-unlocker/creative-inventory-gate-6     0x14046c7b5 delta +0xb7660
      8 normalized matches; context k-mer vote 2/10 placed it here -> 0x140523e15
  moved      creative-unlocker/creative-inventory-gate-7     0x14046c7c5 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e25
  moved      creative-unlocker/creative-inventory-gate-8     0x14046c7ce delta +0xb7660
      8 normalized matches; context k-mer vote 2/10 placed it here -> 0x140523e2e
  moved      creative-unlocker/creative-inventory-gate-9     0x14046c7d7 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e37
  moved      creative-unlocker/creative-inventory-gate-10    0x14046c7ec delta +0xb7660
      8 normalized matches; context k-mer vote 4/10 placed it here -> 0x140523e4c
  moved      creative-unlocker/creative-inventory-gate-11    0x14046c7fb delta +0xb7660
      8 normalized matches; context k-mer vote 4/10 placed it here -> 0x140523e5b
  moved      creative-unlocker/creative-inventory-gate-12    0x14046c80a delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e6a
  moved      creative-unlocker/creative-inventory-gate-13    0x14046c815 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e75
  moved      creative-unlocker/creative-inventory-gate-14    0x14046c81e delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e7e
  moved      creative-unlocker/creative-inventory-gate-15    0x14046c827 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e87
  moved      creative-unlocker/creative-inventory-gate-16    0x14046c830 delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523e90
  moved      creative-unlocker/creative-inventory-hard-deny-1  0x14046c89c delta +0xb7660
      8 normalized matches; context k-mer vote 3/10 placed it here -> 0x140523efc
  moved      creative-unlocker/creative-inventory-hard-deny-2  0x14046c885 delta +0xb7660
      8 normalized matches; context k-mer vote 2/10 placed it here -> 0x140523ee5
  moved      test-realm/test-realm-owner-gate         0x1401a2970 delta +0x4e5e0
```

The process exit code was 1 (the run had `not_found` rows) but both output files were written:
`drift-2801.md` 39,287 bytes, `drift-2801.json` 112,827 bytes.

Per-kind counts read from the JSON (`%LOCALAPPDATA%\Temp\opencode\user-launch\drift-2801.json`):

```
summary: {"moved": 63, "ambiguous": 43, "cave": 67, "unchanged": 21, "not_found": 20}
rows 162 {'moved': 44, 'ambiguous': 20, 'cave': 66, 'unchanged': 21, 'not_found': 11}
native 49 {'moved': 19, 'ambiguous': 20, 'not_found': 9, 'cave': 1}
data 3 {'ambiguous': 3}
```

Drift report header (verbatim from `drift-2801.md`):

```
# Build drift report

- target: `C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe`
- build: `2801`
- sha256: `bd189af2a4daf80ffc9438abb5ca89fd76e6cafe72d05a10aeab9f0f7aa7d8d2`
- size: 64,183,808 bytes
- PE timestamp: 1798602158 (2026-12-30 03:42:38 UTC)
- image base: `0x140000000`
- plan build: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe` (`ec7ed14379ee84d9…`)
- mods: 21  native hooks: 49
- summary: `ambiguous=43` `cave=67` `moved=63` `not_found=20` `unchanged=21`
```

Protocol/strings section of the drift report (verbatim tail of that section):

```
## Protocol

- message-name pool: 1602 `{'va': '0x14237db46', 'length': 2}` -> new `None`

- build strings 1602: `2026122301` @ `0x142e6502e`
- build strings new: `2026122801` @ `0x143744a76`

## String inventory

- common: 102914
- only in 1602: 6653
- only in the new build: 14763
```

(The report also lists the 3 named data pins: `chat_notice/EXT_MARKER_TABLE` 0x14262e818,
`chat_notice/EXT_MARKER_RET` 0x14262e898, `hub_snowman/HALL_GATE` 0x14262e8a0 - all
`ambiguous`, no zero run at the delta-shifted address.)

## 6. Launcher dry-run

Command (exact, timeout 300000 ms):

```powershell
Set-Location 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble'
$env:PEBBLE_EXTRA_MODS = 'C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\znw_pb-server\mods'
& $py -m mods.clientside.src.launcher --dry-run --game 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe' --assets 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\assets' --native-mods all 2>&1 | Select-Object -Last 40 | ForEach-Object { [string]$_ }
```

Output (verbatim, last 40 lines; exit code 1):

```
Traceback (most recent call last):
  File "<frozen runpy>", line 198, in _run_module_as_main
  File "<frozen runpy>", line 88, in _run_code
  File "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\clientside\src\launcher.py", line 419, in <module>
    raise SystemExit(main())
                     ~~~~^^
  File "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\clientside\src\launcher.py", line 287, in main
    native_mods.verify_sites(_patched, mods, native_hooks)
    ~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\Pebble\mods\clientside\src\native_mods.py", line 713, in verify_sites
    raise NativeModError("native hook site(s) do not match this build: "
                         + "; ".join(problems))
mods.clientside.src.native_mods.NativeModError: native hook site(s) do not match this build: chat_notice.dispatch: bytes at 0x140341aa1 are 014885c00f844c0a, expected 488b8424c0010000; hub_potlings.immune: bytes at 0x140ce211f are c04889f10f85a7fdff, expected 440f299c24c0030000; hub_preview.section_count: bytes at 0x1401976d2 are d9f30f59c3, expected e8a99af5ff; hub_preview.section_draw: bytes at 0x140197a73 are 15e0a7cf02, expected e80897f5ff; hub_preview.section_block: bytes at 0x140197acb are 0f84dd0100, expected e8208f5601; hub_preview.section_fog_near: bytes at 0x14019834d are cd02f3440f, expected e82e8ef5ff; hub_preview.section_fog_far: bytes at 0x14019840c are a601000fb6, expected e86f8df5ff; hub_snowman.hall_gate: bytes at 0x14262e8a0 are 780400004c8d99480100004c898424800400004889b42488040000488db1500100004c898424900400004c899c24980400004c8d99540100004c898424a00400, expected 00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000
Build 2801 (2026122801) from C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
skipped creative-unlocker: no table for build 2801
skipped test-realm: no table for build 2801
skipped v-trigger: no table for build 2801
skipped tp-command: no table for build 2801
skipped god-mode: no table for build 2801
skipped slash-prefix: no table for build 2801
skipped pose-motion: no table for build 2801
skipped tpa-unlocker: no table for build 2801
skipped chat-channels: no table for build 2801
skipped styled-chat-format: no table for build 2801
skipped summon-1602: no table for build 2801
skipped back-command: no table for build 2801
skipped no-splash: no table for build 2801
skipped auto-reconnect: no table for build 2801
skipped chat_notice_1602: no table for build 2801
skipped hub_night_vision_1602: no table for build 2801
skipped hub_online_list_style_1602: no table for build 2801
skipped hub_potlings_1602: no table for build 2801
skipped hub_signs_1602: no table for build 2801
skipped hub_snowman_1602: no table for build 2801
skipped hub_speed_1602: no table for build 2801
skipped superflat_plain_1602: no table for build 2801
```

The registry hash IS accepted: the line `Build 2801 (2026122801) from ...` proves 2801 was
identified by SHA-256, and all 22 mods were skipped with `no table for build 2801`.
The failure is solely `native_mods.verify_sites` checking the 49 native hooks selected by
`--native-mods all` (hooks without a `"builds"` field apply to every build:
`mods/clientside/src/native_mods.py:412-413` `builds = hook.get("builds")` /
`return not builds or build_id is None or build_id in builds`; manifests are merged with
`manifest-<build>.json` overrides at `native_mods.py:524-535`, none exists for 2801).

For comparison, the same dry-run without `--native-mods all`:

```powershell
& $py -m mods.clientside.src.launcher --dry-run --game 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe' --assets 'C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\assets'
```

Output (verbatim, last lines; exit code 0):

```
Build 2801 (2026122801) from C:\Users\User\AppData\Local\Temp\opencode\Pebble-2801\Pebble\Pebble.exe
skipped creative-unlocker: no table for build 2801
...
skipped superflat_plain_1602: no table for build 2801
Verified 0 patches from 0 mod(s), skipped 22
WorldEdit routing: server
caves 2801: 0 runtime-verified, 0 proposed
Nothing written; no game process started.
```

(All 22 skip lines were printed; elided here only after the first and last, full list in section 6's
first output.)

## 7. Files created / changed

- CHANGED: `mods/clientside/src/builds.py` (added the `"2801"` entry only).
- NEW: `docs/builds/2801/drift.md` (39,287 bytes: the drift tool's `--md` output).
- NEW: `docs/builds/2801/README.md` (build identity table, paths, status).
- NEW: `.opencode-findings/build-2801-prep/findings.md` (this report).
- Not committed. `DEFAULT_ID` remains `"2301"`, `BASE_ID` remains `"1602"`.
