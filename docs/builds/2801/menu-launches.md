# 2801 menu launches (verification ladder, rung 2)

Six patched 2801 clients started by the launcher (memory mode) on 2026-12-31 between 06:40 and 06:45, each watched 40 s on the title screen; a crash dump (`*.dmp`) next to the exe or under the ladder root counts as a failure. Three launches used the default launch configuration (the one a plain `mods\launch.cmd --launch --local` selects) and three used `--native-mods all`. The patch and hook counts are read from each launch's launcher log and the watch from the driver's log (`%LOCALAPPDATA%\Temp\opencode\2801-ladder`).

| configuration | launch | pid | patches | native hooks | alive after the watch | crash dumps |
|---|---:|---:|---:|---:|---|---:|
| default | 1 | 9952 | 138 | 15 | yes | 0 |
| default | 2 | 25816 | 138 | 15 | yes | 0 |
| default | 3 | 30988 | 138 | 15 | yes | 0 |
| all | 1 | 27676 | 131 | 49 | yes | 0 |
| all | 2 | 30628 | 131 | 49 | yes | 0 |
| all | 3 | 32852 | 131 | 49 | yes | 0 |

**Result: PASS - 6 of 6 launches alive after 40 s with no dump** (three with 138 patches / 15 hooks, three with 131 patches / 49 hooks).

Driver: `%LOCALAPPDATA%\Temp\opencode\2801-ladder\menu_launches.py` (holds `%LOCALAPPDATA%\Temp\opencode\game-launch.lock`; closes each client and any updater copy it started).
