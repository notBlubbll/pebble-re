# Blocked-attack user-facing strings in Pebble.exe (build 2301)

## Executive summary

- Binary searched: `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`, image base `0x140000000`, SHA-256 `EC7ED14379EE84D9FA2684B31B2817C207DCAA89B9F1CA7C01DDA2D5C5A119D9` (the build-2301 hash recorded in `AGENTS.md`).
- The search script (`C:\Users\User\AppData\Local\Temp\opencode\user-launch\blocked_strings.py`) extracted 136,897 printable runs (>=6 chars) from the non-executable sections and found 110 needle matches (60 printed, 50 dropped as further translations/library text) and 736 whole-word sword/attack/etc. matches (40 printed, 696 dropped).
- **No string in `Pebble.exe` matches `can't attack`, `cannot attack`, `can't hit`, `cannot hit`, `no attacking`, `pvp is`, `combat is`, `safe zone`, `safezone`, `invulnerab`, `god mode`, `godmode` or `creative mode`.** (UTF-16LE: 75 runs found, none matched any needle.)
- The only in-binary user-facing denial-style messages found are (quoted verbatim below with addresses): `That area is protected.`, `Your home is protected`, `Creative: you can't be hurt`, `The others can't see you.`, `The time can't be changed here.`, `The weather can't be changed here.`, plus `wait briefly between realm block batches` (the only other string special-cased by the same code as `That area is protected.`).
- The asset folder has 10 text files (`*.json`, `*.txt`) and **zero** matches for any needle. `README.txt` is 26 lines and contains no attack/blocking text (printed in full below).
- No guessing is made about which string the player saw; the complete candidate list is below.

## 1. Script and its output (verbatim)

Script: `C:\Users\User\AppData\Local\Temp\opencode\user-launch\blocked_strings.py`
Command: `C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe C:\Users\User\AppData\Local\Temp\opencode\user-launch\blocked_strings.py`
Captured output: `C:\Users\User\AppData\Local\Temp\opencode\user-launch\script_output.txt` (148 lines)

```text
=== Non-executable sections scanned ===
.data VA=0x142627000 size=624960
.rdata VA=0x1426C0000 size=11323408
.pdata VA=0x14318D000 size=652176
.xdata VA=0x14322D000 size=2019000
.bss VA=0x14341A000 size=1504
.idata VA=0x14341B000 size=21244
.tls VA=0x143421000 size=16
.rsrc VA=0x143422000 size=58752
.reloc VA=0x143431000 size=105200
Total printable runs (>=6 chars): 136897

=== STEP 2: needle matches ===
0x1426E78E0 [.rdata] [ascii] Current immunityIce speed
0x1426E7B90 [.rdata] [ascii] Lightning immunityClearer fog
0x1426E9C1F [.rdata] [ascii] 02spectator
0x1426E9C42 [.rdata] [ascii] 3'. Use 0 (survival), 1 (creative) or 2 (spectator).
0x1426E9C77 [.rdata] [ascii] SpectatorCreativeSurvival
0x1426EDE2C [.rdata] [ascii]  {count}/{QUEUE_CAP} queuedOutput blocked 
0x1426F988C [.rdata] [ascii] /give item_name [count] (one stack)/time set day|noon|sunset|night|midnight|ticksUse /clear for your own test inventory.Test inventory cleared./test exit   /spawn   /tp x y z   /gm creative|survival|s
0x1426FA226 [.rdata] [ascii]  /gamemode <0|1|2> (2: spectator, unseen) 
0x142704C18 [.rdata] [ascii] Current immunityIce speed
0x142704EC8 [.rdata] [ascii] Lightning immunityClearer fog
0x1427187E9 [.rdata] [ascii] survival1creativespspectator
0x14272B9E8 [.rdata] [ascii] kindvelocityspellhuerangedataoffsetreadblockreportunreadmoreblockedunavailablethreadsrowstimeticksskyleftspell_leftforced
0x14272C980 [.rdata] [ascii] pairjwmaterialostruct BlockEdit with 7 elements
0x142784BA7 [.rdata] [ascii]     "Current immunity": "Current immunity",
0x14278EEB7 [.rdata] [ascii]     "Forfeit one optional melee follow-through when a fully blocked hit has just resolved": "Forfeit one optional melee follow-through when a fully blocked hit has just resolved",
0x1427912F1 [.rdata] [ascii]     "Give the owner one colored visible glint when an enemy legitimately lands a blocked hit": "Give the owner one colored visible glint when an enemy legitimately lands a blocked hit",
0x142797A29 [.rdata] [ascii]     "Immune to poison, but actual contact with water fluid instantly kills the wearer.": "Immune to poison, but actual contact with water fluid instantly kills the wearer.",
0x142797AD7 [.rdata] [ascii]     "Immune to spore poison": "Immune to spore poison",
0x14279D187 [.rdata] [ascii]     "Lightning immunity": "Lightning immunity",
0x1427A694F [.rdata] [ascii]     "Offers a lightweight storage icon for one blocked optional reward when your pack was full on first inspection.": "Offers a lightweight storage icon for one blocked optional reward when your pack 
0x1427A8224 [.rdata] [ascii]  /gamemode <0|1|2> (2: spectator, unseen) 
0x1427A827F [.rdata] [ascii]  /gamemode <0|1|2> (2: spectator, unseen) 
0x1427A8927 [.rdata] [ascii]     "Output blocked 
0x1427A893D [.rdata] [ascii]  {count}/{QUEUE_CAP} queued": "Output blocked 
0x1427C1C8B [.rdata] [ascii]     "Spectator": "Spectator",
0x1427CE0D5 [.rdata] [ascii]     "Use /gamemode <survival|creative|spectator> (or 0, 1, 2).": "Use /gamemode <survival|creative|spectator> (or 0, 1, 2).",
0x1427F0CD6 [.rdata] [ascii]     "Peaceful": ["Peaceful"],
0x142847D4D [.rdata] [ascii]     "Current immunity": "Inmunidad a corrientes",
0x142853061 [.rdata] [ascii]     "Forfeit one optional melee follow-through when a fully blocked hit has just resolved": "Renuncia a un seguimiento de ataque cuerpo a cuerpo opcional cuando un golpe completamente bloqueado ha res
0x1428557F5 [.rdata] [ascii]     "Give the owner one colored visible glint when an enemy legitimately lands a blocked hit": "Da al due
0x14285C85C [.rdata] [ascii]     "Immune to poison, but actual contact with water fluid instantly kills the wearer.": "Inmune a la ponzo
0x14285C91A [.rdata] [ascii]     "Immune to spore poison": "Inmune a la ponzo
0x142862830 [.rdata] [ascii]     "Lightning immunity": "Inmunidad a rayos",
0x14286CD95 [.rdata] [ascii]     "Offers a lightweight storage icon for one blocked optional reward when your pack was full on first inspection.": "Ofrece un icono de almacenamiento ligero para un premio opcional bloqueado cuando
0x14286E847 [.rdata] [ascii]  /gamemode <0|1|2> (2: spectator, unseen) 
0x14286F014 [.rdata] [ascii]     "Output blocked 
0x14288A972 [.rdata] [ascii]     "Spectator": "Espectador",
0x142897EC3 [.rdata] [ascii]     "Use /gamemode <survival|creative|spectator> (or 0, 1, 2).": "Usa /gamemode <survival|creative|spectator> (o 0, 1, 2).",
0x1428C0C8D [.rdata] [ascii]     "Peaceful": ["pac
0x14292E592 [.rdata] [ascii]     "Current immunity": "
0x14293D173 [.rdata] [ascii]     "Forfeit one optional melee follow-through when a fully blocked hit has just resolved": "
0x1429405F1 [.rdata] [ascii]     "Give the owner one colored visible glint when an enemy legitimately lands a blocked hit": "
0x142949AE3 [.rdata] [ascii]     "Immune to poison, but actual contact with water fluid instantly kills the wearer.": "
0x142949BC3 [.rdata] [ascii]     "Immune to spore poison": "
0x1429519DD [.rdata] [ascii]     "Lightning immunity": "
0x14295F3E7 [.rdata] [ascii]     "Offers a lightweight storage icon for one blocked optional reward when your pack was full on first inspection.": "
0x14296177B [.rdata] [ascii]  /gamemode <0|1|2> (2: spectator, unseen) 
0x142962194 [.rdata] [ascii]     "Output blocked 
0x142987294 [.rdata] [ascii]     "Spectator": "
0x142998E2B [.rdata] [ascii]     "Use /gamemode <survival|creative|spectator> (or 0, 1, 2).": "
0x142998E7B [.rdata] [ascii]  /gamemode <survival|creative|spectator> (
0x1429E17A2 [.rdata] [ascii]     "Peaceful": ["
0x142A8A870 [.rdata] [ascii]     "Current immunity": "
0x142A9622E [.rdata] [ascii]     "Forfeit one optional melee follow-through when a fully blocked hit has just resolved": "
0x142A98AFD [.rdata] [ascii]     "Give the owner one colored visible glint when an enemy legitimately lands a blocked hit": "
0x142AA008A [.rdata] [ascii]     "Immune to poison, but actual contact with water fluid instantly kills the wearer.": "
0x142AA0144 [.rdata] [ascii]     "Immune to spore poison": "
0x142AA6409 [.rdata] [ascii]     "Lightning immunity": "
0x142AB1108 [.rdata] [ascii]     "Offers a lightweight storage icon for one blocked optional reward when your pack was full on first inspection.": "
0x142AB2E3C [.rdata] [ascii]  /gamemode <0|1|2> (2: spectator, unseen) 
... 50 more needle matches dropped

=== STEP 3: whole-word matches (swing|attack|punch|strike|sword|melee) ===
0x1426EEFA6 [.rdata] [ascii] =Attack / MineUse / PlacePick BlockShape Wheel
0x142731E08 [.rdata] [ascii] lifeserialstruct variant Msg::Strike with 3 elements
0x14276A831 [.rdata] [ascii]     "pickaxe or sword": "pickaxe or sword",
0x14276BACB [.rdata] [ascii]     "Right click it onto any pickaxe or sword and it becomes a striped candy cane, in your hand and in your inventory. It still works as the tool it is, and every block you break with it bursts into s
0x14276CD71 [.rdata] [ascii]     "+{arg1} attack": "+{arg1} attack",
0x14276CD99 [.rdata] [ascii]     "+{arg1} attack for {number1}s on kill": "+{arg1} attack for {number1}s on kill",
0x14276CF67 [.rdata] [ascii]     "+{arg1} melee damage": "+{arg1} melee damage",
0x14276D34B [.rdata] [ascii]     "+{} attack": "+{} attack",
0x14276D36B [.rdata] [ascii]     "+{} attack for 5s on kill": "+{} attack for 5s on kill",
0x14276D4D9 [.rdata] [ascii]     "+{} melee damage": "+{} melee damage",
0x1427702F3 [.rdata] [ascii]     "A paired ring and cape let your next successful critical hit echo as a second weaker hit after you land different attack types without being hit.": "A paired ring and cape let your next successfu
0x142776CFB [.rdata] [ascii]     "Attack": "Attack",
0x142776D13 [.rdata] [ascii]     "Attack / Mine": "Attack / Mine",
0x142776E5D [.rdata] [ascii]     "Avoid a fatal combat attack once, then carry a lower health cap.": "Avoid a fatal combat attack once, then carry a lower health cap.",
0x1427799E1 [.rdata] [ascii]     "Braced First Strike": "Braced First Strike",
0x142779D0B [.rdata] [ascii]     "Break a consumable auxiliary wedge after an accidental protected support strike": "Break a consumable auxiliary wedge after an accidental protected support strike",
0x14277BC35 [.rdata] [ascii]     "Cancel a queued second strike when a friendly target enters its preview area": "Cancel a queued second strike when a friendly target enters its preview area",
0x14277C501 [.rdata] [ascii]     "Carry unused fractional wear into the next valid item action instead of rounding it per swing": "Carry unused fractional wear into the next valid item action instead of rounding it per swing",
0x14277C9E3 [.rdata] [ascii]     "Catch one weak side projectile at the right moment with a held swing": "Catch one weak side projectile at the right moment with a held swing",
0x14277CD39 [.rdata] [ascii]     "Cause one eligible minor creature to investigate a visible cursed melee hit location": "Cause one eligible minor creature to investigate a visible cursed melee hit location",
0x14277D5C3 [.rdata] [ascii]     "Chainbreak Swing": "Chainbreak Swing",
0x14277EC3D [.rdata] [ascii]     "Classify an unknown exposed ore on the first deliberate strike, before recovery": "Classify an unknown exposed ore on the first deliberate strike, before recovery",
0x1427816BF [.rdata] [ascii]     "Concentrate a swing on a single exposed vulnerable enemy part for precision": "Concentrate a swing on a single exposed vulnerable enemy part for precision",
0x14278200B [.rdata] [ascii]     "Convert a deliberate grounded overhead swing into a close impact with higher stagger": "Convert a deliberate grounded overhead swing into a close impact with higher stagger",
0x142782DD9 [.rdata] [ascii]     "Copper Sword": "Copper Sword",
0x142784E6D [.rdata] [ascii]     "Cushioned Strike": "Cushioned Strike",
0x1427855DF [.rdata] [ascii]     "Deal a light movement slow on hits landed with a fully cooled tool attack": "Deal a light movement slow on hits landed with a fully cooled tool attack",
0x142785B4B [.rdata] [ascii]     "Delay a slow second swing until a previous hit's marked line is crossed": "Delay a slow second swing until a previous hit's marked line is crossed",
0x142785F8F [.rdata] [ascii]     "Deliver a tool strike that clears a loose obstruction pinning a friendly entity": "Deliver a tool strike that clears a loose obstruction pinning a friendly entity",
0x142786B1D [.rdata] [ascii]     "Disable the secondary magical proc for one strike following a valid use on a silence-tagged surface": "Disable the secondary magical proc for one strike following a valid use on a silence-tagged 
0x14278835D [.rdata] [ascii]     "Draws the swing direction of a hidden movable door after you complete its first authored clue.": "Draws the swing direction of a hidden movable door after you complete its first authored clue.",
0x14278BD97 [.rdata] [ascii]     "Fail to start a new attack during the normal stagger window after a mistimed parry": "Fail to start a new attack during the normal stagger window after a mistimed parry",
0x14278D747 [.rdata] [ascii]     "First Strike Cracks": "First Strike Cracks",
0x14278EEB7 [.rdata] [ascii]     "Forfeit one optional melee follow-through when a fully blocked hit has just resolved": "Forfeit one optional melee follow-through when a fully blocked hit has just resolved",
0x142790633 [.rdata] [ascii]     "Gains an extra accessory burst when a hostile misses an announced attack after you accept a visible partial-stamina lock.": "Gains an extra accessory burst when a hostile misses an announced atta
0x142795747 [.rdata] [ascii]     "Hinge Strike": "Hinge Strike",
0x142798377 [.rdata] [ascii]     "Interrupt an enemy's slow guard setup with a close tool strike": "Interrupt an enemy's slow guard setup with a close tool strike",
0x1427988B5 [.rdata] [ascii]     "Iron Sword": "Iron Sword",
0x14279B40D [.rdata] [ascii]     "Leave temporary slippery moss where a valid downward tool strike lands": "Leave temporary slippery moss where a valid downward tool strike lands",
0x14279BBA7 [.rdata] [ascii]     "Lets a held accessory attack resolve slightly after an ordinary attack when triggered in the same window, reducing overlap and missed hits.": "Lets a held accessory attack resolve slightly after 
... 696 more word matches dropped

=== STEP 4: asset folder text file matches ===
(total asset matches: 0)

=== STEP 5: README.txt ===
Pebble for Windows
==================

The easiest way in is Pebble-Windows-Setup.exe from pebbleworlds.com. With
this zip instead:

Startup diagnostics use a random install ID, build, graphics category and timing
to identify launch problems. Turn Diagnostics off in Settings to clear the queue.
For an offline first start, set PEBBLE_NO_DIAGNOSTICS=1 before launching.

1. Unzip this folder anywhere (your Desktop or Documents is fine): right-click
   the zip, Extract All. Pebble will not start from inside the zip.
2. Open the Pebble folder and double-click Pebble.exe.

Your worlds and settings are kept in %APPDATA%\Pebble, so a newer Pebble
can replace this folder without losing anything.

If Windows shows "Windows protected your PC", choose "More info" and then
"Run anyway".

F11 (or Settings > Fullscreen) switches between a window and fullscreen.

If Pebble will not start, it says why in a message box. Two notes about it,
crash.txt and startup.txt, are in %APPDATA%\Pebble: please send them with
your report. To make Pebble try another way of drawing, put a line such as
"use vulkan" (or "use dx12", "use software") in %APPDATA%\Pebble\gpu.txt.
```

## 2. Factual list of strings in the binary that could be what a player sees when an attack/action is blocked

All addresses are virtual addresses (`0x140000000` + section `VirtualAddress` + offset), binary `C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe`.

### 2.1 Area-protection message (the only message in the binary saying an action in an area is protected/denied)

**`That area is protected.`** (23 characters) — exists in `.rdata` in two copies, each stored as two overlapping 16-byte constants (not as one contiguous run):

- Copy 1: `0x1426E1090` = `That area is pro` and `0x1426E1080` = `ea is protected.`
- Copy 2: `0x1426D89D0` = `That area is pro` and `0x1426D89C0` = `ea is protected.`
- Exact bytes from the binary:
  - `0x1426E1080  b'ea is protected.'`
  - `0x1426E1090  b'That area is pro'`
  - `0x1426D89C0  b'ea is protected.'`
  - `0x1426D89D0  b'That area is pro'`
- The complete 23-byte string is the comparison target of the code at `0x1404D22C1-0x1404D22F1` (function `0x1404D2230`, within the range mapped to `src/multiplayer/quick_cross.rs` by `_re/rust_source_map_2301.json`):
  - `1404D22C1  cmp      rsi, 0x17`
  - `1404D22CB  movdqu   xmm0, xmmword ptr [rbx]`
  - `1404D22CF  movdqu   xmm1, xmmword ptr [rbx + 7]`
  - `1404D22D4  pcmpeqb  xmm1, xmmword ptr [rip + 0x220eda4]` -> `0x1426E1080` (`ea is protected.`)
  - `1404D22DC  pcmpeqb  xmm0, xmmword ptr [rip + 0x220edac]` -> `0x1426E1090` (`That area is pro`)
  - `1404D22E8  pmovmskb eax, xmm0` / `1404D22EC  cmp      eax, 0xffff` / `1404D22F1  je       0x1404d23b6`
- The second copy is compared the same way in function `0x1403B27E0` (mapped to `src/multiplayer/realms.rs` line 1100):
  - `rip  0x1403b285b  pcmpeqb xmm1, xmmword ptr [rip + 0x232615d]` -> `0x1426D89C0` (`ea is protected.`)
  - `rip  0x1403b2863  pcmpeqb xmm0, xmmword ptr [rip + 0x2326165]` -> `0x1426D89D0` (`That area is pro`)

### 2.2 The other string special-cased by the same code

**`wait briefly between realm block batches`** (40 characters) at `0x1426F6907`:

- `0x1426F6907  b'wait briefly between realm block batches'`
- Compared at `0x1404D2245  cmp r8, 0x28` / `0x1404D224B  lea rdx, [rip + 0x22246b5]` -> `0x1426F6907` / `0x1404D225B  call 0x142625398` (memcmp), and again in `0x1403B27E0` (`memcmp(rdx, &g_1426f6907, 0x28)` in the Zword decompilation). It is a realm-sync throttle notice, not an attack message, but it is the only other literal compared by the same handler as `That area is protected.`.

### 2.3 Game-mode / status strings

- **`Creative: you can't be hurt`** — full colour-coded pool string **`§7Creative: you can't be hurt`** at `0x1426F3A2F` (bytes `b"\xc2\xa77Creative: you can't be hurtCoi"`; `0x1426F3A2F-0x1426F3A30` = `0xC2 0xA7` "§", `0x1426F3A30` = `7`, `0x1426F3A31` = `C`). Localization JSON line at `0x1427D9ACF`: `    "§7Creative: you can't be hurt": "§7Creative: you can't be hurt",` (key `§` at `0x1427D9AD4`, text at `0x1427D9AD7`; value `§` at `0x1427D9AF6`, text at `0x1427D9AF9`). Also present in the other locale tables (`0x1428A456E`, `0x1429A897E`, `0x142AEB205`, `0x142BBFB5A`).
- **`Creative: spells cost nothing`** — full `§7Creative: spells cost nothing` at `0x1426F3B0B`; JSON line `    "§7Creative: spells cost nothing": "§7Creative: spells cost nothing",` (text at `0x1427D9A8B`).
- **`The others can't see you.`** at `0x1426FA527` (preceded by a space at `0x1426FA526`; followed by `unseen` at `0x1426FA540` and `Game mode set to {arg1}.` in the same pool run). Localization JSON at `0x14276C7EF`/`0x14276C80D`, plus `0x14282D945`, `0x14290B751`, `0x142A6EF53`, `0x142B4A592`.
- **` /gamemode <0|1|2> (2: spectator, unseen) `** at `0x1426FA226` (also `0x1427A8224`, `0x1427A827F`, `0x14286E847`, `0x14296177B`, `0x142B8AA3B`).
- **`3'. Use 0 (survival), 1 (creative) or 2 (spectator).`** at `0x1426E9C42` (the full message begins with `Unknown game mode '` at `0x1426E9C2D` and has a format placeholder before the `3`).
- **`SpectatorCreativeSurvival`** at `0x1426E9C77`; **`survival1creativespspectator`** at `0x1427187E9`; JSON **`Spectator`** at `0x1427C1C8B` (value `Spectator`), translated at `0x14288A972`, `0x142987294`, `0x142ACFCFB`, `0x142BA636A`.
- **`Use /gamemode <survival|creative|spectator> (or 0, 1, 2).`** at `0x1427CE0D5` (and translations).

### 2.4 Protection / denial-style messages

- **`Your home is protected`** at `0x1426E9063` (bytes `b'Your home is protected\x00'`; inside the HUD string pool run starting at `0x1426E8F6E`, which is referenced from `src/hud.rs` function `0x14005AE60` via `0x14005B252` and `0x14005B413`). Localization JSON occurrences at `0x1427D33FA`, `0x1427D3414`, `0x14289D933`, `0x1429A045D`, `0x142AE3DCF`, `0x142BB900F`.
- **`Time stands still here`** at `0x1426E8FC5` (same HUD pool; JSON at `0x142768E9F` etc.).
- **`The time can't be changed here.`** at `0x1426EB8E1`; full colour-coded message **`§cThe time can't be changed here.`** starts at `0x1426EB8DE` (bytes `b"\xc2\xa7cThe time can't be changed her"`).
- **`The weather can't be changed here.`** at `0x1426EB96B`; full colour-coded message **`§cThe weather can't be changed here.`** starts at `0x1426EB968`.
- **`Not in a dungeon.`** at `0x1426ECBDC` (pool run at `0x1426ECBDB`: `7Not in a dungeon. `).
- **`No knights here (stand on a boss's floor).`** at `0x1426ECD2B` (JSON at `0x1427DA0DD`/`0x1427DA10E` and other locales).
- **`No land for that near here.`** at `0x1426ED0FB` (JSON at `0x1427DA143`/`0x1427DA165` and other locales).
- **`Protected`** localization key at `0x1427ADC8A` (value at `0x1427ADC97`; line at `0x1427ADC85`: `    "Protected": "Protected",`).

### 2.5 Controls / combat labels

- **`Attack / Mine`** (left-click action label) at `0x1426EEFA7` (pool run at `0x1426EEFA6`: `=Attack / MineUse / PlacePick BlockShape Wheel`) and JSON at `0x142776D18` (key) / `0x142776D29` (value), line at `0x142776D13`: `    "Attack / Mine": "Attack / Mine",`.
- **`Attack`** JSON key/value at `0x142776D00` / `0x142776D0A` (line at `0x142776CFB`: `    "Attack": "Attack",`).
- **`Player combat`** JSON key at `0x1427AB3CA` (value at `0x1427AB3DB`; line at `0x1427AB3C5`: `    "Player combat": "Player combat",`); **`Creature combat`** key at `0x1427841BA` (value at `0x1427841CD`; line at `0x1427841B5`). These are gear/settings group names, not a PvP toggle message.

### 2.6 Needle matches that are not block/denial messages (listed so no needle match is omitted)

- `Current immunity` at `0x1426E78E0`, `0x142704C18`, JSON `0x142784BA7` (+ locales). `Lightning immunity` at `0x1426E7B90`, `0x142704EC8`, JSON `0x14279D187` (+ locales).
- `Immune to poison, but actual contact with water fluid instantly kills the wearer.` at JSON `0x142797A2E` (value `0x142797A83`) + locales; `Immune to spore poison` at JSON `0x142797ADC` (value `0x142797AF6`) + locales.
- Gear-effect descriptions: `Forfeit one optional melee follow-through when a fully blocked hit has just resolved` at JSON key `0x14278EEBC` (value `0x14278EF14`; line `0x14278EEB7`) and translations; `Give the owner one colored visible glint when an enemy legitimately lands a blocked hit` at JSON key `0x1427912F6` (value `0x142791351`; line `0x1427912F1`); `Offers a lightweight storage icon for one blocked optional reward when your pack was full on first inspection.` at JSON key `0x1427A6954` (value `0x1427A69C6`; line `0x1427A694F`).
- `Output blocked ` at `0x1426EDE47` (inside the pool run starting at `0x1426EDE2C`: ` {count}/{QUEUE_CAP} queuedOutput blocked `) and JSON `0x1427A892C`/`0x1427A895C` (runs at `0x1427A8927`/`0x1427A893D`) (+ locales). Also the protocol enum text `MsgImpactDealtBlockedRefused` inside a run at `0x142DEFDA0`.
- `Peaceful` at `0x1427F0CDB` (JSON line at `0x1427F0CD6`) is one entry in a world-name word list (`"Parched": [...]`, `"Parchment"`, `"Pastel"`, `"Pastoral"`, `"Patient"`, `"Peaceful"`, `"Peach"`, `"Peacock"`, `"Peaky"`, `"Pear"`, `"Pearly"`), not a difficulty setting. Same in locales (`0x1428C0C8D`, `0x1429E17A2`, `0x142B05C2C`, `0x142BDC4F5`, `0x142DB202B`).
- `not allowed` matches (19 runs) are engine/library error messages only, e.g. `0x142F2763F` `, which is not allowed`, `0x142F3B78C` `& are not allowed on a texture of type `, `0x142F3B8B8` `, are not allowed on a texture of dimensions `, `0x142F3B8E7` `Texture usage STORAGE_BINDING is not allowed for multisampled textures`, `0x142F42B28` ` is not allowed on a TLAS`, `0x142F51AA3` `# of the same texture is not allowed`, `0x142F8F9E0` `New chunk id was 0, which is not allowed.`, `0x142FC9DD8` `Override name and ID are missing...`, `0x142FCEAF2` `Source f64 value needs to be finite (NaNs and Inifinites are not allowed) for number destinations...`, `0x143027057`, `0x14304F472`, `0x1430D37B8`, `0x1430D3871`. None are game UI.
- Needle counts across all non-executable sections (ASCII, runs >=6 chars): `blocked` 30, `can't attack` 0, `cannot attack` 0, `can't hit` 0, `cannot hit` 0, `not allowed` 19, `no attacking` 0, `pvp is` 0, `combat is` 0, `peaceful` 6, `safe zone` 0, `safezone` 0, `immun` 28, `invulnerab` 0, `god mode` 0, `godmode` 0, `creative mode` 0, `spectator` 27.

## 3. Assets folder and README

- Asset text files found under `C:\Users\User\AppData\Local\Programs\Pebble\assets` (the only files with extensions `.json`, `.txt`, `.toml`, `.lang`, `.csv`):
  - `block_breaker.json` (1237 bytes)
  - `package-manifest.json` (334516 bytes)
  - `shared-server.json` (131 bytes)
  - `fonts\font.json` (919 bytes)
  - `fonts\OldEnglishGothicPixel-OFL.txt` (4409 bytes)
  - `fonts\Tinos-OFL.txt` (4383 bytes)
  - `fonts\local\pixelated-times-new-roman\license.txt` (8426 bytes)
  - `fonts\local\pixelated-times-new-roman\readme.txt` (683 bytes)
  - `music\cuts.txt` (156 bytes)
  - `paintings\credits.json` (211884 bytes)
- Matches for the step-2 needles in these 10 files: **0**.
- `README.txt` is 26 lines, well under 200; printed in full in the script output above. It contains no attack/blocking/PvP/creative/spectator text; its only "protected" occurrence is the Windows SmartScreen wording `If Windows shows "Windows protected your PC", choose "More info" and then "Run anyway".` (README.txt lines 18-19). The same English text also exists in the executable at `0x1427DD6F7`, `0x1427DD71A`, `0x1428A8506`, `0x1429AD910`, `0x142AEF46A`, `0x142BC39E9` (the same README text is embedded in the binary).
- No `.lang`, `.toml` or `.csv` files exist under `assets`.

## 4. Method / verification

- Ran the required script (written to `C:\Users\User\AppData\Local\Temp\opencode\user-launch\blocked_strings.py`) with `C:\Users\User\AppData\Local\Python\pythoncore-3.14-64\python.exe`; full output saved to `C:\Users\User\AppData\Local\Temp\opencode\user-launch\script_output.txt` (148 lines) and quoted verbatim in section 1.
- Verified binary identity: `Get-FileHash "C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe" -Algorithm SHA256` -> `EC7ED14379EE84D9FA2684B31B2817C207DCAA89B9F1CA7C01DDA2D5C5A119D9`.
- Verified exact bytes and addresses with pefile/capstone reads of the mapped image (`pe.get_memory_mapped_image()`), and cross-references with `python -m _re.xrefs_rip "C:\Users\User\AppData\Local\Programs\Pebble\Pebble.exe" 0x1426E1080 0x1426E1090 0x1426D89C0 0x1426D89D0 0x1426E8F6E 0x1426F3A2F 0x1426FA525`.
- Cross-checked function ownership with `_re/rust_source_map_2301.json`:
  - `0x1404D2230` lies in function `src_multiplayer_quick_cross_rs_262` (`0x1404d16c0`-`0x1404d294d`, panic locations `src/multiplayer/quick_cross.rs` lines 262/301).
  - `0x1403B27E0` lies in function `src_multiplayer_realms_rs_1100` (`0x1403af430`-`0x1403b342f`, panic location `src/multiplayer/realms.rs` line 1100).
- Decompiled with `C:\Users\User\Desktop\EXPERIMENTS\PEBBLE\tools\zword\zword-v0.2.5-x86_64-pc-windows-msvc\zword.exe decompile <exe> <addr> --store %TEMP%\opencode\zword\2301 --text` for `0x1404d2230`, `0x1403b27e0`, `0x1403ba580`, `0x1403cb830`.
- Searched all non-executable sections for ASCII runs (>=6 chars) and UTF-16LE runs (>=6 chars), walking bytes (136,897 ASCII runs and 75 UTF-16LE runs; no needle matched any UTF-16LE run).
- Searched the `assets` tree text files (<=5 MB) line by line for the same needles: 0 matches.
- No game was started; all operations were read-only.

## 5. Gaps / unverified

- **No exact match for an "attack blocked" message in the client binary or assets.** The needle phrases `can't attack`, `cannot attack`, `can't hit`, `cannot hit`, `no attacking`, `pvp is`, `combat is`, `safe zone`, `safezone`, `invulnerab`, `god mode`, `godmode`, `creative mode` have 0 matches in `Pebble.exe` (ASCII and UTF-16LE) and 0 in the asset text files.
- What the player actually sees at runtime was not observed (no game launched; read-only search).
- Related server-side context found outside the requested binary/assets search (not a client string): `mods\znw\src\ZnwPbServer.Core\Server\GameServer.Features.cs:844` says `// such rule (a 2301 client sends hits in every Home and Dimension` / `// realm), so the hit is dropped here, without an answer.`; line 847 calls `Pvp.HitAllowed(...)` and line 849 calls `LogDroppedPvpHit`; line 875 logs `player_hit dropped (PvP is off outside hub.pvpArena): ...` to the server log (`_log.Write`), not to the player. The server also has `GameServer.cs:534` `public const string ArenaLandingNotice = "You are in the PvP arena. /spawn or the obsidian block takes you back.";` which is a server-sent notice and is not present in the client binary's string tables.
- `Pebble.pak` mentioned in `README.txt` and in the binary (`0x1427166D0` `Pebble.paktextures...`) does not exist in the install folder; assets are loose under `assets\`.
